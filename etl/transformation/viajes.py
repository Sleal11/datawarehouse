"""Transformación de los datos de la app de VIAJES al modelo dimensional."""
from __future__ import annotations

from decimal import Decimal

from etl.config import SISTEMA_VIAJES
from etl.transformation.homologacion import ESTADO_VIAJE, METODO_PAGO, CatalogoUbicaciones
from etl.transformation.incidencias import Incidencias
from etl.transformation.limpieza import (a_decimal, espacios, fecha_key, hora_key, minutos_entre,
                                         nombre_propio, normalizar_cedula)

CERO = Decimal("0.00")


def dim_conductores(filas: list[dict]) -> list[dict]:
    return [{
        "conductor_id_origen": str(f["conductor_id"]),
        "cedula": normalizar_cedula(f["cedula"]),
        "nombre_completo": nombre_propio(f"{f['nombre']} {f['apellido']}"),
        "licencia": espacios(f["licencia"]),
        "fecha_ingreso": f["fecha_ingreso"],
        "calificacion_promedio": a_decimal(f["calificacion_promedio"]),
        "estado": f["estado"],
    } for f in filas]


def dim_vehiculos(filas: list[dict]) -> list[dict]:
    return [{
        "vehiculo_id_origen": str(f["vehiculo_id"]),
        "placa": (espacios(f["placa"]) or "").upper().replace(" ", "") or None,
        "marca": nombre_propio(f["marca"]),
        "modelo": espacios(f["modelo"]),
        "anio": f["anio"],
        "color": nombre_propio(f["color"]),
        "tipo_vehiculo": f["tipo_vehiculo"],
    } for f in filas]


def dim_tarifas(filas: list[dict]) -> list[dict]:
    return [{
        "tarifa_id_origen": str(f["tarifa_id"]),
        "categoria": f["categoria"],
        "tarifa_base": a_decimal(f["tarifa_base"]),
        "precio_km": a_decimal(f["precio_km"]),
        "precio_minuto": a_decimal(f["precio_minuto"]),
        "tarifa_minima": a_decimal(f["tarifa_minima"]),
        "comision_pct": a_decimal(f["comision_pct"]),
        "vigente_desde": f["vigente_desde"],
        "vigente_hasta": f["vigente_hasta"],
    } for f in filas]


def hechos_viajes(filas: list[dict], catalogo: CatalogoUbicaciones, inc: Incidencias) -> list[dict]:
    """Una fila de hecho por viaje. Las referencias a dimensiones quedan como
    claves naturales; la fase de carga las sustituye por claves sustitutas."""
    hechos = []
    for f in filas:
        if f["fecha_solicitud"] is None:
            inc.rechazo(SISTEMA_VIAJES, "viajes", f["viaje_id"], "Viaje sin fecha de solicitud", f)
            continue
        estado = ESTADO_VIAJE.get(f["estado"])
        if estado is None:
            inc.rechazo(SISTEMA_VIAJES, "viajes", f["viaje_id"], f"Estado desconocido: {f['estado']}", f)
            continue
        monto_tarifa = a_decimal(f["monto_tarifa"], CERO)
        propina = a_decimal(f["propina"], CERO)
        monto_total = a_decimal(f["monto_total"], CERO)
        if min(monto_tarifa, propina, monto_total) < 0:
            inc.rechazo(SISTEMA_VIAJES, "viajes", f["viaje_id"], "Importe negativo", f)
            continue
        if monto_total != monto_tarifa + propina:
            inc.advertencia(SISTEMA_VIAJES, "viajes", f["viaje_id"],
                            f"monto_total {monto_total} != tarifa + propina; se recalcula")
            monto_total = monto_tarifa + propina

        completado = estado == "COMPLETADO"
        comision = a_decimal(f["comision_pct"], CERO) / Decimal(100)
        metodo = METODO_PAGO.get(f["metodo_pago"]) if f["metodo_pago"] else "SIN_PAGO"
        if metodo is None:
            inc.advertencia(SISTEMA_VIAJES, "viajes", f["viaje_id"], f"Método de pago desconocido: {f['metodo_pago']}")
            metodo = "SIN_PAGO"

        hechos.append({
            "viaje_id_origen": str(f["viaje_id"]),
            "fecha_key": fecha_key(f["fecha_solicitud"]),
            "hora_key": hora_key(f["fecha_solicitud"]),
            "cliente_ref": (SISTEMA_VIAJES, str(f["cliente_id"])),
            "conductor_ref": str(f["conductor_id"]) if f["conductor_id"] else None,
            "vehiculo_ref": str(f["vehiculo_id"]) if f["vehiculo_id"] else None,
            "tarifa_ref": str(f["tarifa_id"]),
            "origen_ref": catalogo.resolver(f["origen_ciudad"], f["origen_zona"], SISTEMA_VIAJES),
            "destino_ref": catalogo.resolver(f["destino_ciudad"], f["destino_zona"], SISTEMA_VIAJES),
            "metodo_pago": metodo,
            "estado": estado,
            "estado_origen": f["estado"],
            "es_completado": 1 if completado else 0,
            "es_cancelado": 1 if estado == "CANCELADO" else 0,
            "distancia_km": a_decimal(f["distancia_km"]),
            "duracion_min": a_decimal(f["duracion_min"]),
            "tiempo_espera_min": minutos_entre(f["fecha_solicitud"], f["fecha_inicio"]),
            "monto_tarifa": monto_tarifa,
            "propina": propina,
            "monto_total": monto_total,
            "monto_pagado": a_decimal(f["monto_pagado"], CERO),
            "ingreso_plataforma": (monto_tarifa * comision).quantize(Decimal("0.01")) if completado else CERO,
            "calificacion": f["calificacion_cliente"],
            "_fecha": f["fecha_solicitud"].date(),
        })
    return hechos
