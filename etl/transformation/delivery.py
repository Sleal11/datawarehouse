"""Transformación de los datos de la app de DELIVERY (MongoDB) al modelo dimensional.

Homologaciones principales respecto a la app de viajes:
  - Fechas UTC  -> hora local de Venezuela.
  - Códigos de pago y estados en inglés -> catálogo común.
  - Ciudad/sector en texto libre -> ubicación oficial (ciudad, zona).
  - Arreglo embebido "detalles" -> filas de fact_detalle_pedido.
  - Pagos y entregas (colecciones separadas) -> medidas del pedido.
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from etl.config import SISTEMA_DELIVERY
from etl.transformation.homologacion import (ESTADO_PAGO, ESTADO_PEDIDO, METODO_PAGO, CatalogoUbicaciones,
                                             homologar_ciudad)
from etl.transformation.incidencias import Incidencias
from etl.transformation.limpieza import (a_decimal, espacios, fecha_key, hora_key, minutos_entre,
                                         nombre_propio, utc_a_local)

CERO = Decimal("0.00")
TOLERANCIA = Decimal("0.02")


def dim_comercios(docs: list[dict], catalogo: CatalogoUbicaciones) -> list[dict]:
    salida = []
    for d in docs:
        direccion = d.get("direccion") or {}
        ubic = catalogo.resolver(direccion.get("ciudad"), direccion.get("sector"), SISTEMA_DELIVERY)
        salida.append({
            "comercio_id_origen": str(d["_id"]),
            "codigo": d.get("codigo"),
            "nombre": espacios(d["nombre"]),
            "categoria": d.get("categoria"),
            "tipo_cocina": nombre_propio(d.get("tipo_cocina")),
            "ciudad": ubic[0] if ubic else None,
            "zona": ubic[1] if ubic else None,
            "calificacion": a_decimal(d.get("calificacion")),
            "comision_pct": a_decimal(d.get("comision_pct")),
        })
    return salida


def dim_productos(docs: list[dict], comercios: list[dict]) -> list[dict]:
    por_id = {c["_id"]: c for c in comercios}
    salida = []
    for d in docs:
        comercio = por_id.get(d.get("comercio_id"), {})
        salida.append({
            "producto_id_origen": str(d["_id"]),
            "codigo": d.get("codigo"),
            "nombre": espacios(d["nombre"]),
            "categoria": espacios(d.get("categoria")),
            "comercio_nombre": comercio.get("nombre"),
            "comercio_categoria": comercio.get("categoria"),
            "precio_actual": a_decimal(d.get("precio")),
        })
    return salida


def dim_repartidores(docs: list[dict]) -> list[dict]:
    return [{
        "repartidor_id_origen": str(d["_id"]),
        "codigo": d.get("codigo"),
        "nombre_completo": nombre_propio(d["nombre_completo"]),
        "tipo_vehiculo": (d.get("vehiculo") or {}).get("tipo"),
        "ciudad": homologar_ciudad(d.get("ciudad")),
        "calificacion": a_decimal(d.get("calificacion")),
        "estado": d.get("estado"),
        "fecha_ingreso": (utc_a_local(d["fecha_ingreso"]).date() if d.get("fecha_ingreso") else None),
    } for d in docs]


def hechos_pedidos(pedidos: list[dict], pagos: list[dict], entregas: list[dict], comercios: list[dict],
                   catalogo: CatalogoUbicaciones, inc: Incidencias) -> tuple[list[dict], list[dict]]:
    """Devuelve (hechos de pedido, hechos de detalle de pedido)."""
    pagos_por_pedido = defaultdict(list)
    for p in pagos:
        pagos_por_pedido[p["pedido_id"]].append(p)
    entrega_por_pedido = {e["pedido_id"]: e for e in entregas}
    comercio_por_id = {c["_id"]: c for c in comercios}

    hechos, detalles = [], []
    for p in pedidos:
        pid = p["_id"]
        fecha_local = utc_a_local(p.get("fecha_pedido"))
        if fecha_local is None:
            inc.rechazo(SISTEMA_DELIVERY, "pedidos", pid, "Pedido sin fecha", p)
            continue
        estado = ESTADO_PEDIDO.get(p.get("estado"))
        if estado is None:
            inc.rechazo(SISTEMA_DELIVERY, "pedidos", pid, f"Estado desconocido: {p.get('estado')}", p)
            continue
        lineas = p.get("detalles") or []
        if not lineas:
            inc.rechazo(SISTEMA_DELIVERY, "pedidos", pid, "Pedido sin productos", p)
            continue
        costo_envio = a_decimal(p.get("costo_envio"), CERO)
        descuento = a_decimal(p.get("descuento"), CERO)
        propina = a_decimal(p.get("propina"), CERO)
        total = a_decimal(p.get("total"), CERO)
        if min(total, costo_envio, descuento, propina) < 0:
            inc.rechazo(SISTEMA_DELIVERY, "pedidos", pid, f"Importe negativo (total={total})", p)
            continue

        # Detalles: el subtotal se recalcula desde las líneas (fuente más confiable)
        lineas_ok = []
        for i, linea in enumerate(lineas, start=1):
            cantidad = int(linea.get("cantidad") or 0)
            precio = a_decimal(linea.get("precio_unitario"), CERO)
            if cantidad <= 0 or precio < 0:
                inc.advertencia(SISTEMA_DELIVERY, "pedidos.detalles", f"{pid}#{i}", "Línea inválida; se omite", linea)
                continue
            lineas_ok.append((i, linea, cantidad, precio, (precio * cantidad).quantize(Decimal("0.01"))))
        subtotal = sum((x[4] for x in lineas_ok), CERO)
        subtotal_origen = a_decimal(p.get("subtotal"), CERO)
        if abs(subtotal - subtotal_origen) > TOLERANCIA:
            inc.advertencia(SISTEMA_DELIVERY, "pedidos", pid,
                            f"subtotal {subtotal_origen} no coincide con las líneas ({subtotal}); se usa el de las líneas")

        # Pagos: monto aprobado y método efectivamente usado
        pagos_p = sorted(pagos_por_pedido.get(pid, []), key=lambda x: x["fecha"])
        monto_pagado = sum((a_decimal(x["monto"], CERO) for x in pagos_p
                            if ESTADO_PAGO.get(x["estado"]) == "APROBADO"), CERO)
        validos = [x for x in pagos_p if ESTADO_PAGO.get(x["estado"]) != "RECHAZADO"]
        metodo = METODO_PAGO.get(validos[-1]["metodo"], "SIN_PAGO") if validos else "SIN_PAGO"

        # Entrega
        entrega = entrega_por_pedido.get(pid) or {}
        fecha_entrega = utc_a_local(entrega.get("fecha_entrega"))

        comercio = comercio_por_id.get(p.get("comercio_id"), {})
        dir_com = comercio.get("direccion") or {}
        dir_ent = p.get("direccion_entrega") or {}
        monto_total = subtotal + costo_envio - descuento + propina
        if abs(monto_total - total) > TOLERANCIA:
            inc.advertencia(SISTEMA_DELIVERY, "pedidos", pid,
                            f"total {total} no coincide con el recalculado ({monto_total}); se usa el recalculado")
        completado = estado == "COMPLETADO"
        comision = a_decimal(comercio.get("comision_pct"), CERO) / Decimal(100)
        ingreso = ((subtotal * comision).quantize(Decimal("0.01")) + costo_envio) if completado else CERO

        base = {
            "pedido_id_origen": str(pid),
            "fecha_key": fecha_key(fecha_local),
            "cliente_ref": (SISTEMA_DELIVERY, str(p.get("cliente_id"))),
            "comercio_ref": str(p.get("comercio_id")),
            "entrega_ref": catalogo.resolver(dir_ent.get("ciudad"), dir_ent.get("sector"), SISTEMA_DELIVERY),
            "_fecha": fecha_local.date(),
        }
        hechos.append({
            **base,
            "codigo_pedido": p.get("codigo"),
            "hora_key": hora_key(fecha_local),
            "repartidor_ref": str(entrega["repartidor_id"]) if entrega.get("repartidor_id") else None,
            "comercio_ubic_ref": catalogo.resolver(dir_com.get("ciudad"), dir_com.get("sector"), SISTEMA_DELIVERY),
            "metodo_pago": metodo,
            "estado": estado,
            "estado_origen": p.get("estado"),
            "estado_entrega_origen": entrega.get("estado"),
            "es_completado": 1 if completado else 0,
            "es_cancelado": 1 if estado == "CANCELADO" else 0,
            "cantidad_items": sum(x[2] for x in lineas_ok),
            "cantidad_lineas": len(lineas_ok),
            "subtotal": subtotal,
            "costo_envio": costo_envio,
            "descuento": descuento,
            "propina": propina,
            "monto_total": monto_total,
            "monto_pagado": monto_pagado,
            "ingreso_plataforma": ingreso,
            "distancia_km": a_decimal(entrega.get("distancia_km")),
            "tiempo_entrega_min": minutos_entre(fecha_local, fecha_entrega),
            "calificacion_repartidor": entrega.get("calificacion_repartidor"),
        })
        for i, linea, cantidad, precio, monto in lineas_ok:
            detalles.append({
                **base,
                "linea": i,
                "producto_ref": str(linea.get("producto_id")),
                "estado_pedido": estado,
                "cantidad": cantidad,
                "precio_unitario": precio,
                "monto_linea": monto,
            })
    return hechos, detalles
