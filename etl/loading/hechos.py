"""Carga de las tablas de hechos: sustitución de claves naturales por claves
sustitutas y UPSERT idempotente."""
from __future__ import annotations

from psycopg2.extras import execute_values

from etl.config import SISTEMA_DELIVERY, SISTEMA_VIAJES
from etl.loading.comun import upsert
from etl.transformation.incidencias import Incidencias

T = "dwh."
DESCONOCIDO = -1


class ResolvedorClaves:
    """Busca la clave sustituta de una referencia natural. Si la referencia no
    existe en la dimensión, devuelve -1 (miembro 'Desconocido') y registra una
    advertencia, para no perder el hecho (integridad referencial garantizada)."""

    def __init__(self, inc: Incidencias):
        self.inc = inc

    def __call__(self, mapa: dict, ref, sistema: str, entidad: str, id_hecho: str, dimension: str) -> int:
        if ref is None:
            return DESCONOCIDO
        clave = mapa.get(ref)
        if clave is None:
            if dimension == "Cliente":  # ref = (sistema, id_origen)
                texto = ref[1]
            else:
                texto = " / ".join(ref) if isinstance(ref, tuple) else ref
            self.inc.advertencia(sistema, entidad, id_hecho,
                                 f"{dimension} '{texto}' no existe en el origen; se asigna 'Desconocido' (-1)")
            return DESCONOCIDO
        return clave


def asegurar_fechas(cur, hechos: list[dict]) -> None:
    """Amplía dim_fecha si llegan hechos fuera del rango ya cargado."""
    fechas = [h["_fecha"] for h in hechos]
    if fechas:
        cur.execute(f"SELECT {T}poblar_dim_fecha(%s, %s)", (min(fechas), max(fechas)))


def cargar_viajes(cur, hechos: list[dict], mapas: dict, ejecucion_id: int, inc: Incidencias) -> dict:
    resolver = ResolvedorClaves(inc)
    filas = []
    for h in hechos:
        vid = h["viaje_id_origen"]
        filas.append({
            "sistema_origen": SISTEMA_VIAJES,
            "viaje_id_origen": vid,
            "fecha_key": h["fecha_key"],
            "hora_key": h["hora_key"],
            "cliente_key": resolver(mapas["cliente"], h["cliente_ref"], SISTEMA_VIAJES, "viajes", vid, "Cliente"),
            "conductor_key": resolver(mapas["conductor"], h["conductor_ref"], SISTEMA_VIAJES, "viajes", vid, "Conductor"),
            "vehiculo_key": resolver(mapas["vehiculo"], h["vehiculo_ref"], SISTEMA_VIAJES, "viajes", vid, "Vehículo"),
            "tarifa_key": resolver(mapas["tarifa"], h["tarifa_ref"], SISTEMA_VIAJES, "viajes", vid, "Tarifa"),
            "ubicacion_origen_key": resolver(mapas["ubicacion"], h["origen_ref"], SISTEMA_VIAJES, "viajes", vid, "Ubicación"),
            "ubicacion_destino_key": resolver(mapas["ubicacion"], h["destino_ref"], SISTEMA_VIAJES, "viajes", vid, "Ubicación"),
            "metodo_pago_key": mapas["metodo_pago"].get(h["metodo_pago"], DESCONOCIDO),
            **{k: h[k] for k in ("estado", "estado_origen", "es_completado", "es_cancelado", "distancia_km",
                                 "duracion_min", "tiempo_espera_min", "monto_tarifa", "propina", "monto_total",
                                 "monto_pagado", "ingreso_plataforma", "calificacion")},
            "etl_ejecucion_id": ejecucion_id,
        })
    return upsert(cur, f"{T}fact_viaje", ("sistema_origen", "viaje_id_origen"), filas,
                  sin_comparar=("etl_ejecucion_id",))


def cargar_pedidos(cur, hechos: list[dict], mapas: dict, ejecucion_id: int, inc: Incidencias) -> dict:
    resolver = ResolvedorClaves(inc)
    filas = []
    for h in hechos:
        pid = h["pedido_id_origen"]
        filas.append({
            "sistema_origen": SISTEMA_DELIVERY,
            "pedido_id_origen": pid,
            "codigo_pedido": h["codigo_pedido"],
            "fecha_key": h["fecha_key"],
            "hora_key": h["hora_key"],
            "cliente_key": resolver(mapas["cliente"], h["cliente_ref"], SISTEMA_DELIVERY, "pedidos", pid, "Cliente"),
            "comercio_key": resolver(mapas["comercio"], h["comercio_ref"], SISTEMA_DELIVERY, "pedidos", pid, "Comercio"),
            "repartidor_key": resolver(mapas["repartidor"], h["repartidor_ref"], SISTEMA_DELIVERY, "pedidos", pid, "Repartidor"),
            "ubicacion_entrega_key": resolver(mapas["ubicacion"], h["entrega_ref"], SISTEMA_DELIVERY, "pedidos", pid, "Ubicación"),
            "ubicacion_comercio_key": resolver(mapas["ubicacion"], h["comercio_ubic_ref"], SISTEMA_DELIVERY, "pedidos", pid, "Ubicación"),
            "metodo_pago_key": mapas["metodo_pago"].get(h["metodo_pago"], DESCONOCIDO),
            **{k: h[k] for k in ("estado", "estado_origen", "estado_entrega_origen", "es_completado", "es_cancelado",
                                 "cantidad_items", "cantidad_lineas", "subtotal", "costo_envio", "descuento",
                                 "propina", "monto_total", "monto_pagado", "ingreso_plataforma", "distancia_km",
                                 "tiempo_entrega_min", "calificacion_repartidor")},
            "etl_ejecucion_id": ejecucion_id,
        })
    return upsert(cur, f"{T}fact_pedido", ("sistema_origen", "pedido_id_origen"), filas,
                  sin_comparar=("etl_ejecucion_id",))


def cargar_detalles(cur, detalles: list[dict], mapas: dict, ejecucion_id: int, inc: Incidencias) -> dict:
    resolver = ResolvedorClaves(inc)
    filas, lineas_por_pedido = [], {}
    for d in detalles:
        pid = d["pedido_id_origen"]
        id_linea = f"{pid}#{d['linea']}"
        # La advertencia por cliente/ubicación ya se registró en el hecho del pedido
        filas.append({
            "sistema_origen": SISTEMA_DELIVERY,
            "pedido_id_origen": pid,
            "linea": d["linea"],
            "fecha_key": d["fecha_key"],
            "cliente_key": mapas["cliente"].get(d["cliente_ref"], DESCONOCIDO),
            "comercio_key": mapas["comercio"].get(d["comercio_ref"], DESCONOCIDO),
            "producto_key": resolver(mapas["producto"], d["producto_ref"], SISTEMA_DELIVERY,
                                     "pedidos.detalles", id_linea, "Producto"),
            "ubicacion_entrega_key": mapas["ubicacion"].get(d["entrega_ref"], DESCONOCIDO),
            "estado_pedido": d["estado_pedido"],
            "cantidad": d["cantidad"],
            "precio_unitario": d["precio_unitario"],
            "monto_linea": d["monto_linea"],
            "etl_ejecucion_id": ejecucion_id,
        })
        lineas_por_pedido.setdefault(pid, []).append(d["linea"])
    resumen = upsert(cur, f"{T}fact_detalle_pedido", ("sistema_origen", "pedido_id_origen", "linea"), filas,
                     sin_comparar=("etl_ejecucion_id",))
    # Si un pedido perdió líneas en el origen, se eliminan las que ya no existen
    eliminadas = 0
    if lineas_por_pedido:
        resultado = execute_values(cur, f"""
            DELETE FROM {T}fact_detalle_pedido f
            USING (VALUES %s) AS v(pedido_id_origen, lineas)
            WHERE f.sistema_origen = '{SISTEMA_DELIVERY}'
              AND f.pedido_id_origen = v.pedido_id_origen
              AND NOT (f.linea = ANY(v.lineas))
            RETURNING 1""", list(lineas_por_pedido.items()), template="(%s, %s::smallint[])",
            page_size=1000, fetch=True)
        eliminadas = len(resultado)
    resumen["eliminadas"] = eliminadas
    return resumen
