"""Consultas analíticas que alimentan el panel web.

Todas las cifras salen del Data Warehouse (esquemas `dwh` y `etl_control`);
el panel no lee las bases operativas. Los filtros llegan validados desde
`server.py` y siempre se pasan como parámetros de psycopg2 (nunca se
concatenan valores en el SQL).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

import psycopg2.extras

SERVICIOS = ("Viajes", "Delivery")


@dataclass(frozen=True)
class Filtros:
    anio: int | None = None
    servicio: str | None = None   # 'Viajes' | 'Delivery' | None
    ciudad: str | None = None

    def clausula(self, col_anio: str, col_ciudad: str, col_servicio: str | None = None) -> tuple[str, dict]:
        """Devuelve el WHERE (sin la palabra clave) y sus parámetros."""
        partes, params = ["TRUE"], {}
        if self.anio is not None:
            partes.append(f"{col_anio} = %(anio)s")
            params["anio"] = self.anio
        if self.ciudad is not None:
            partes.append(f"{col_ciudad} = %(ciudad)s")
            params["ciudad"] = self.ciudad
        if self.servicio is not None and col_servicio:
            partes.append(f"{col_servicio} = %(servicio)s")
            params["servicio"] = self.servicio
        return " AND ".join(partes), params


def _normalizar(valor):
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    return valor


def _filas(cur, sql: str, params: dict | None = None) -> list[dict]:
    cur.execute(sql, params or {})
    return [{k: _normalizar(v) for k, v in fila.items()} for fila in cur.fetchall()]


def _fila(cur, sql: str, params: dict | None = None) -> dict:
    filas = _filas(cur, sql, params)
    return filas[0] if filas else {}


def _cursor(conn):
    return conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)


# --------------------------------------------------------------------------
# Catálogos para los filtros
# --------------------------------------------------------------------------
def opciones_filtros(conn) -> dict:
    with _cursor(conn) as cur:
        anios = [f["anio"] for f in _filas(cur, """
            SELECT DISTINCT f.anio
            FROM dwh.vw_actividad_servicios a
            JOIN dwh.dim_fecha f ON f.fecha_key = a.fecha_key
            WHERE a.fecha_key <> -1
            ORDER BY f.anio""")]
        ciudades = [f["ciudad"] for f in _filas(cur, """
            SELECT DISTINCT ciudad FROM dwh.dim_ubicacion
            WHERE ubicacion_key <> -1 ORDER BY ciudad""")]
        rango = _fila(cur, """
            SELECT MIN(f.fecha) AS desde, MAX(f.fecha) AS hasta
            FROM dwh.vw_actividad_servicios a
            JOIN dwh.dim_fecha f ON f.fecha_key = a.fecha_key
            WHERE a.fecha_key <> -1""")
    return {"anios": anios, "ciudades": ciudades, "servicios": list(SERVICIOS), "rango": rango}


# --------------------------------------------------------------------------
# Resumen: ambos servicios a través de la vista de drill-across
# --------------------------------------------------------------------------
def _base_actividad(filtros: Filtros) -> tuple[str, dict]:
    where, params = filtros.clausula("f.anio", "u.ciudad", "a.servicio")
    cte = f"""
        WITH base AS (
            SELECT a.*, f.anio, f.anio_mes, f.dia_semana, f.nombre_dia, u.ciudad, u.zona
            FROM dwh.vw_actividad_servicios a
            JOIN dwh.dim_fecha f     ON f.fecha_key = a.fecha_key
            JOIN dwh.dim_ubicacion u ON u.ubicacion_key = a.ubicacion_key
            WHERE {where}
        )"""
    return cte, params


def resumen(conn, filtros: Filtros) -> dict:
    cte, p = _base_actividad(filtros)
    with _cursor(conn) as cur:
        kpis = _fila(cur, cte + """
            SELECT COUNT(*)                               AS servicios,
                   COALESCE(SUM(es_completado), 0)        AS completados,
                   COALESCE(SUM(es_cancelado), 0)         AS cancelados,
                   COALESCE(SUM(monto_pagado), 0)         AS monto_pagado,
                   COALESCE(SUM(ingreso_plataforma), 0)   AS ingreso_plataforma,
                   COUNT(DISTINCT cliente_key) FILTER (WHERE cliente_key <> -1) AS clientes
            FROM base""", p)
        por_servicio = _filas(cur, cte + """
            SELECT servicio, COUNT(*) AS servicios, SUM(es_completado) AS completados,
                   SUM(monto_pagado) AS monto_pagado, SUM(ingreso_plataforma) AS ingreso_plataforma
            FROM base GROUP BY servicio ORDER BY servicio DESC""", p)
        mensual = _filas(cur, cte + """
            SELECT anio_mes, servicio, COUNT(*) AS servicios, SUM(monto_pagado) AS monto_pagado
            FROM base WHERE fecha_key <> -1
            GROUP BY anio_mes, servicio ORDER BY anio_mes""", p)
        dia_semana = _filas(cur, cte + """
            SELECT dia_semana, nombre_dia, servicio, COUNT(*) AS servicios
            FROM base WHERE dia_semana BETWEEN 1 AND 7
            GROUP BY dia_semana, nombre_dia, servicio ORDER BY dia_semana""", p)
        hora = _filas(cur, cte + """
            SELECT hora_key AS hora, servicio, COUNT(*) AS servicios
            FROM base WHERE hora_key >= 0
            GROUP BY hora_key, servicio ORDER BY hora_key""", p)
        zonas = _filas(cur, cte + """
            , por_zona AS (
                SELECT ciudad, zona, servicio, SUM(monto_pagado) AS monto_pagado, COUNT(*) AS servicios
                FROM base WHERE ubicacion_key <> -1
                GROUP BY ciudad, zona, servicio
            ), top AS (
                SELECT ciudad, zona FROM por_zona GROUP BY ciudad, zona
                ORDER BY SUM(monto_pagado) DESC, zona LIMIT 10
            )
            SELECT z.* FROM por_zona z JOIN top t USING (ciudad, zona)""", p)
        metodos = _filas(cur, cte + """
            SELECT m.descripcion AS metodo, b.servicio, COUNT(*) AS servicios,
                   SUM(b.monto_pagado) AS monto_pagado
            FROM base b JOIN dwh.dim_metodo_pago m ON m.metodo_pago_key = b.metodo_pago_key
            GROUP BY m.descripcion, b.servicio""", p)
        estados = _filas(cur, cte + """
            SELECT estado, servicio, COUNT(*) AS servicios
            FROM base GROUP BY estado, servicio""", p)
    return {"kpis": kpis, "por_servicio": por_servicio, "mensual": mensual, "dia_semana": dia_semana,
            "hora": hora, "zonas": zonas, "metodos": metodos, "estados": estados}


# --------------------------------------------------------------------------
# Clientes: integración entre aplicaciones y segmentos
# --------------------------------------------------------------------------
def clientes(conn, filtros: Filtros) -> dict:
    cte, p = _base_actividad(filtros)
    with _cursor(conn) as cur:
        integracion = _fila(cur, """
            SELECT (SELECT COUNT(*) FROM dwh.map_cliente_origen)                                   AS cuentas_origen,
                   (SELECT COUNT(*) FROM dwh.map_cliente_origen WHERE sistema_origen = 'SQL_VIAJES') AS cuentas_viajes,
                   (SELECT COUNT(*) FROM dwh.map_cliente_origen WHERE sistema_origen = 'MONGO_DELIVERY') AS cuentas_delivery,
                   (SELECT COUNT(*) FROM dwh.dim_cliente WHERE cliente_key <> -1)                    AS clientes_unicos,
                   (SELECT COUNT(*) FROM dwh.dim_cliente WHERE es_cliente_viajes AND es_cliente_delivery) AS clientes_ambos,
                   (SELECT COUNT(*) FROM dwh.dim_cliente
                     WHERE cliente_key <> -1 AND clave_integracion LIKE 'CED:%%')                   AS por_cedula,
                   (SELECT COUNT(*) FROM dwh.dim_cliente
                     WHERE cliente_key <> -1 AND clave_integracion LIKE 'EMAIL:%%')                 AS por_email,
                   (SELECT COUNT(*) FROM (SELECT cliente_key FROM dwh.map_cliente_origen
                                          GROUP BY cliente_key, sistema_origen HAVING COUNT(*) > 1) d) AS cuentas_duplicadas""")
        segmentos = _filas(cur, cte + """
            SELECT c.tipo_cliente, b.servicio,
                   COUNT(DISTINCT c.cliente_key) AS clientes,
                   COUNT(*)                      AS servicios,
                   SUM(b.monto_pagado)           AS monto_pagado
            FROM base b JOIN dwh.dim_cliente c ON c.cliente_key = b.cliente_key
            WHERE c.cliente_key <> -1
            GROUP BY c.tipo_cliente, b.servicio""", p)
        segmentos_total = _filas(cur, cte + """
            SELECT c.tipo_cliente,
                   COUNT(DISTINCT c.cliente_key) AS clientes,
                   COUNT(*)                      AS servicios,
                   SUM(b.monto_pagado)           AS monto_pagado,
                   ROUND(SUM(b.monto_pagado) / NULLIF(COUNT(DISTINCT c.cliente_key), 0), 2) AS gasto_por_cliente
            FROM base b JOIN dwh.dim_cliente c ON c.cliente_key = b.cliente_key
            WHERE c.cliente_key <> -1
            GROUP BY c.tipo_cliente
            ORDER BY gasto_por_cliente DESC""", p)
        top = _filas(cur, cte + """
            SELECT c.nombre_completo, c.tipo_cliente, c.ciudad_residencia,
                   COUNT(*) FILTER (WHERE b.servicio = 'Viajes')   AS viajes,
                   COUNT(*) FILTER (WHERE b.servicio = 'Delivery') AS pedidos,
                   SUM(b.monto_pagado)                             AS monto_pagado
            FROM base b JOIN dwh.dim_cliente c ON c.cliente_key = b.cliente_key
            WHERE c.cliente_key <> -1
            GROUP BY c.cliente_key, c.nombre_completo, c.tipo_cliente, c.ciudad_residencia
            ORDER BY monto_pagado DESC, c.nombre_completo
            LIMIT 10""", p)
    return {"integracion": integracion, "segmentos": segmentos, "segmentos_total": segmentos_total, "top": top}


# --------------------------------------------------------------------------
# Delivery: fact_pedido y fact_detalle_pedido
# --------------------------------------------------------------------------
def delivery(conn, filtros: Filtros) -> dict:
    where, p = filtros.clausula("f.anio", "u.ciudad")
    base = f"""
        WITH base AS (
            SELECT p.*
            FROM dwh.fact_pedido p
            JOIN dwh.dim_fecha f     ON f.fecha_key = p.fecha_key
            JOIN dwh.dim_ubicacion u ON u.ubicacion_key = p.ubicacion_entrega_key
            WHERE {where}
        )"""
    with _cursor(conn) as cur:
        kpis = _fila(cur, base + """
            SELECT COUNT(*)                                                   AS pedidos,
                   COALESCE(SUM(es_completado), 0)                            AS completados,
                   COALESCE(SUM(es_cancelado), 0)                             AS cancelados,
                   COALESCE(SUM(monto_pagado), 0)                             AS monto_pagado,
                   COALESCE(SUM(ingreso_plataforma), 0)                       AS ingreso_plataforma,
                   ROUND(AVG(monto_total) FILTER (WHERE es_completado = 1), 2) AS ticket_promedio,
                   ROUND(AVG(tiempo_entrega_min) FILTER (WHERE es_completado = 1), 1) AS tiempo_entrega_min,
                   ROUND(AVG(calificacion_repartidor), 2)                     AS calificacion_repartidor
            FROM base""", p)
        categorias = _filas(cur, base + """
            SELECT COALESCE(NULLIF(c.categoria, ''), 'sin_categoria') AS categoria,
                   COUNT(*) AS pedidos, SUM(b.monto_pagado) AS monto_pagado
            FROM base b JOIN dwh.dim_comercio c ON c.comercio_key = b.comercio_key
            GROUP BY 1 ORDER BY monto_pagado DESC""", p)
        comercios = _filas(cur, base + """
            SELECT c.nombre, c.categoria, COUNT(*) AS pedidos,
                   SUM(b.monto_pagado) AS monto_pagado, c.calificacion
            FROM base b JOIN dwh.dim_comercio c ON c.comercio_key = b.comercio_key
            WHERE c.comercio_key <> -1
            GROUP BY c.comercio_key, c.nombre, c.categoria, c.calificacion
            ORDER BY monto_pagado DESC, c.nombre LIMIT 10""", p)
        productos = _filas(cur, f"""
            SELECT pr.nombre, pr.comercio_nombre, SUM(d.cantidad) AS unidades,
                   SUM(d.monto_linea) AS ventas
            FROM dwh.fact_detalle_pedido d
            JOIN dwh.dim_producto pr  ON pr.producto_key = d.producto_key
            JOIN dwh.dim_fecha f      ON f.fecha_key = d.fecha_key
            JOIN dwh.dim_ubicacion u  ON u.ubicacion_key = d.ubicacion_entrega_key
            WHERE {where} AND d.estado_pedido = 'COMPLETADO' AND pr.producto_key <> -1
            GROUP BY pr.producto_key, pr.nombre, pr.comercio_nombre
            ORDER BY unidades DESC, ventas DESC LIMIT 10""", p)
    return {"kpis": kpis, "categorias": categorias, "comercios": comercios, "productos": productos}


# --------------------------------------------------------------------------
# Viajes: fact_viaje
# --------------------------------------------------------------------------
def viajes(conn, filtros: Filtros) -> dict:
    where, p = filtros.clausula("f.anio", "u.ciudad")
    base = f"""
        WITH base AS (
            SELECT v.*
            FROM dwh.fact_viaje v
            JOIN dwh.dim_fecha f     ON f.fecha_key = v.fecha_key
            JOIN dwh.dim_ubicacion u ON u.ubicacion_key = v.ubicacion_origen_key
            WHERE {where}
        )"""
    with _cursor(conn) as cur:
        kpis = _fila(cur, base + """
            SELECT COUNT(*)                                                   AS viajes,
                   COALESCE(SUM(es_completado), 0)                            AS completados,
                   COALESCE(SUM(es_cancelado), 0)                             AS cancelados,
                   COALESCE(SUM(monto_pagado), 0)                             AS monto_pagado,
                   COALESCE(SUM(ingreso_plataforma), 0)                       AS ingreso_plataforma,
                   ROUND(AVG(distancia_km) FILTER (WHERE es_completado = 1), 1)  AS distancia_km,
                   ROUND(AVG(duracion_min) FILTER (WHERE es_completado = 1), 1)  AS duracion_min,
                   ROUND(AVG(tiempo_espera_min), 1)                           AS espera_min,
                   ROUND(AVG(calificacion), 2)                                AS calificacion
            FROM base""", p)
        categorias = _filas(cur, base + """
            SELECT t.categoria, COUNT(*) AS viajes, SUM(b.monto_pagado) AS monto_pagado,
                   ROUND(AVG(b.distancia_km) FILTER (WHERE b.es_completado = 1), 1) AS distancia_km
            FROM base b JOIN dwh.dim_tarifa t ON t.tarifa_key = b.tarifa_key
            GROUP BY t.categoria ORDER BY monto_pagado DESC""", p)
        conductores = _filas(cur, base + """
            SELECT c.nombre_completo, COUNT(*) FILTER (WHERE b.es_completado = 1) AS completados,
                   SUM(b.monto_pagado) AS monto_pagado, ROUND(AVG(b.calificacion), 2) AS calificacion
            FROM base b JOIN dwh.dim_conductor c ON c.conductor_key = b.conductor_key
            WHERE c.conductor_key <> -1
            GROUP BY c.conductor_key, c.nombre_completo
            ORDER BY completados DESC, monto_pagado DESC LIMIT 10""", p)
        rutas = _filas(cur, base + """
            SELECT o.zona AS origen, d.zona AS destino, o.ciudad, COUNT(*) AS viajes,
                   SUM(b.monto_pagado) AS monto_pagado
            FROM base b
            JOIN dwh.dim_ubicacion o ON o.ubicacion_key = b.ubicacion_origen_key
            JOIN dwh.dim_ubicacion d ON d.ubicacion_key = b.ubicacion_destino_key
            WHERE o.ubicacion_key <> -1 AND d.ubicacion_key <> -1
            GROUP BY o.zona, d.zona, o.ciudad
            ORDER BY viajes DESC, monto_pagado DESC LIMIT 10""", p)
    return {"kpis": kpis, "categorias": categorias, "conductores": conductores, "rutas": rutas}


# --------------------------------------------------------------------------
# ETL y calidad de datos
# --------------------------------------------------------------------------
TABLAS_DWH = ("dim_cliente", "map_cliente_origen", "dim_ubicacion", "dim_conductor", "dim_vehiculo",
              "dim_tarifa", "dim_comercio", "dim_producto", "dim_repartidor",
              "fact_viaje", "fact_pedido", "fact_detalle_pedido")


def etl(conn) -> dict:
    with _cursor(conn) as cur:
        ejecuciones = _filas(cur, """
            SELECT ejecucion_id, inicio, fin, modo, estado, mensaje,
                   ROUND(EXTRACT(EPOCH FROM (fin - inicio))::numeric, 1) AS duracion_s,
                   filas_extraidas, filas_cargadas
            FROM etl_control.etl_ejecucion
            ORDER BY ejecucion_id DESC LIMIT 15""")
        for e in ejecuciones:
            extraidas = e.pop("filas_extraidas") or {}
            cargadas = e.pop("filas_cargadas") or {}
            e["extraidas"] = sum(extraidas.values())
            e["insertadas"] = sum(v.get("insertadas", 0) for v in cargadas.values())
            e["actualizadas"] = sum(v.get("actualizadas", 0) for v in cargadas.values())
            e["eliminadas"] = sum(v.get("eliminadas", 0) for v in cargadas.values())
        marcas = _filas(cur, """
            SELECT entidad, ultima_marca, ejecucion_id
            FROM etl_control.etl_marca_agua ORDER BY entidad""")
        incidencias = _filas(cur, """
            SELECT tipo, sistema_origen, entidad, id_origen, motivo,
                   COUNT(*) AS ocurrencias, MAX(ejecucion_id) AS ultima_ejecucion
            FROM etl_control.etl_rechazo
            GROUP BY tipo, sistema_origen, entidad, id_origen, motivo
            ORDER BY tipo DESC, entidad, id_origen""")
        conteos = {}
        for tabla in TABLAS_DWH:   # nombres fijos, no provienen del usuario
            cur.execute(f"SELECT COUNT(*) AS n FROM dwh.{tabla}")
            conteos[tabla] = cur.fetchone()["n"]
    return {"ejecuciones": ejecuciones, "marcas": marcas, "incidencias": incidencias,
            "tablas": [{"tabla": t, "filas": n} for t, n in conteos.items()]}
