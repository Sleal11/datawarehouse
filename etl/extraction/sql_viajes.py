"""Extracción desde la base operativa de VIAJES (PostgreSQL).

Extracción incremental: cada consulta recibe la marca de agua (última fecha
`actualizado_en` procesada). Con marca None se extrae todo (carga completa).
Los catálogos pequeños (ubicaciones, tarifas) se extraen siempre completos.
"""
from __future__ import annotations

import logging
from datetime import datetime

from etl.db import cursor_dict

log = logging.getLogger(__name__)


def _consultar(conn, sql: str, params: dict | None = None) -> list[dict]:
    with cursor_dict(conn) as cur:
        cur.execute(sql, params or {})
        return [dict(r) for r in cur.fetchall()]


def extraer_ubicaciones(conn) -> list[dict]:
    return _consultar(conn, """
        SELECT ubicacion_id, ciudad, zona, estado, latitud, longitud, actualizado_en
        FROM ubicaciones ORDER BY ubicacion_id""")


def extraer_tarifas(conn) -> list[dict]:
    return _consultar(conn, """
        SELECT tarifa_id, categoria, tarifa_base, precio_km, precio_minuto, tarifa_minima,
               comision_pct, vigente_desde, vigente_hasta, actualizado_en
        FROM tarifas ORDER BY tarifa_id""")


def extraer_clientes(conn, desde: datetime | None) -> list[dict]:
    return _consultar(conn, """
        SELECT c.cliente_id, c.cedula, c.nombre, c.apellido, c.email, c.telefono,
               c.fecha_nacimiento, c.fecha_registro, c.activo, c.actualizado_en,
               u.ciudad AS residencia_ciudad, u.zona AS residencia_zona
        FROM clientes c
        LEFT JOIN ubicaciones u ON u.ubicacion_id = c.ubicacion_id
        WHERE %(desde)s IS NULL OR c.actualizado_en > %(desde)s
        ORDER BY c.cliente_id""", {"desde": desde})


def extraer_conductores(conn, desde: datetime | None) -> list[dict]:
    return _consultar(conn, """
        SELECT conductor_id, cedula, nombre, apellido, telefono, licencia, fecha_ingreso,
               calificacion_promedio, estado, actualizado_en
        FROM conductores
        WHERE %(desde)s IS NULL OR actualizado_en > %(desde)s
        ORDER BY conductor_id""", {"desde": desde})


def extraer_vehiculos(conn, desde: datetime | None) -> list[dict]:
    return _consultar(conn, """
        SELECT vehiculo_id, conductor_id, placa, marca, modelo, anio, color, tipo_vehiculo, actualizado_en
        FROM vehiculos
        WHERE %(desde)s IS NULL OR actualizado_en > %(desde)s
        ORDER BY vehiculo_id""", {"desde": desde})


def extraer_viajes(conn, desde_viajes: datetime | None, desde_pagos: datetime | None) -> list[dict]:
    """Viajes nuevos o modificados, o cuyos pagos cambiaron, con sus pagos ya
    resumidos (monto aprobado y método de pago efectivo) y las ubicaciones
    de origen/destino desnormalizadas (ciudad, zona)."""
    return _consultar(conn, """
        SELECT v.viaje_id, v.cliente_id, v.conductor_id, v.vehiculo_id, v.tarifa_id,
               v.fecha_solicitud, v.fecha_inicio, v.fecha_fin, v.distancia_km, v.duracion_min,
               v.monto_tarifa, v.propina, v.monto_total, v.estado, v.calificacion_cliente,
               v.actualizado_en,
               t.comision_pct,
               uo.ciudad AS origen_ciudad,  uo.zona AS origen_zona,
               ud.ciudad AS destino_ciudad, ud.zona AS destino_zona,
               pg.metodo_pago, pg.monto_pagado, pg.cantidad_pagos, pg.pagos_actualizado_en
        FROM viajes v
        JOIN tarifas t      ON t.tarifa_id = v.tarifa_id
        JOIN ubicaciones uo ON uo.ubicacion_id = v.origen_ubicacion_id
        JOIN ubicaciones ud ON ud.ubicacion_id = v.destino_ubicacion_id
        LEFT JOIN LATERAL (
            SELECT (ARRAY_AGG(p.metodo_pago ORDER BY p.fecha_pago DESC, p.pago_id DESC)
                        FILTER (WHERE p.estado <> 'rechazado'))[1]          AS metodo_pago,
                   COALESCE(SUM(p.monto) FILTER (WHERE p.estado = 'aprobado'), 0) AS monto_pagado,
                   COUNT(*)                                                 AS cantidad_pagos,
                   MAX(p.actualizado_en)                                    AS pagos_actualizado_en
            FROM pagos p
            WHERE p.viaje_id = v.viaje_id
        ) pg ON TRUE
        WHERE (%(desde_v)s IS NULL AND %(desde_p)s IS NULL)
           OR v.actualizado_en > %(desde_v)s
           OR pg.pagos_actualizado_en > %(desde_p)s
        ORDER BY v.viaje_id""", {"desde_v": desde_viajes, "desde_p": desde_pagos})


def extraer_todo(conn, marcas: dict) -> dict:
    """Ejecuta todas las extracciones de la app de viajes."""
    m = marcas.get
    datos = {
        "ubicaciones": extraer_ubicaciones(conn),
        "tarifas": extraer_tarifas(conn),
        "clientes": extraer_clientes(conn, m("viajes.clientes")),
        "conductores": extraer_conductores(conn, m("viajes.conductores")),
        "vehiculos": extraer_vehiculos(conn, m("viajes.vehiculos")),
        "viajes": extraer_viajes(conn, m("viajes.viajes"), m("viajes.pagos")),
    }
    for entidad, filas in datos.items():
        log.info("  [SQL viajes] %-12s %6d filas extraídas", entidad, len(filas))
    return datos


def nuevas_marcas(datos: dict) -> dict:
    """Calcula las marcas de agua a partir de lo extraído (máximo actualizado_en)."""
    def maximo(filas, campo="actualizado_en"):
        valores = [f[campo] for f in filas if f.get(campo) is not None]
        return max(valores) if valores else None

    return {
        "viajes.clientes": maximo(datos["clientes"]),
        "viajes.conductores": maximo(datos["conductores"]),
        "viajes.vehiculos": maximo(datos["vehiculos"]),
        "viajes.viajes": maximo(datos["viajes"]),
        "viajes.pagos": maximo(datos["viajes"], "pagos_actualizado_en"),
    }
