"""Bitácora del ETL: ejecuciones, marcas de agua e incidencias (esquema etl_control)."""
from __future__ import annotations

import json
from datetime import datetime

from psycopg2.extras import execute_values

from etl.transformation.incidencias import Incidencias


def iniciar_ejecucion(conn, modo: str) -> int:
    with conn.cursor() as cur:
        cur.execute("INSERT INTO etl_control.etl_ejecucion (modo) VALUES (%s) RETURNING ejecucion_id", (modo,))
        ejecucion_id = cur.fetchone()[0]
    conn.commit()
    return ejecucion_id


def finalizar_ejecucion(conn, ejecucion_id: int, estado: str, extraidas: dict | None,
                        cargadas: dict | None, mensaje: str | None) -> None:
    with conn.cursor() as cur:
        cur.execute("""UPDATE etl_control.etl_ejecucion
                       SET fin = now(), estado = %s, filas_extraidas = %s, filas_cargadas = %s, mensaje = %s
                       WHERE ejecucion_id = %s""",
                    (estado, json.dumps(extraidas) if extraidas else None,
                     json.dumps(cargadas) if cargadas else None, mensaje, ejecucion_id))
    conn.commit()


def leer_marcas(conn) -> dict:
    with conn.cursor() as cur:
        cur.execute("SELECT entidad, ultima_marca FROM etl_control.etl_marca_agua")
        return dict(cur.fetchall())


def guardar_marcas(cur, marcas: dict[str, datetime | None], ejecucion_id: int) -> None:
    """Guarda la marca de agua de cada entidad (nunca retrocede)."""
    filas = [(entidad, marca, ejecucion_id) for entidad, marca in marcas.items() if marca is not None]
    if filas:
        execute_values(cur, """
            INSERT INTO etl_control.etl_marca_agua AS m (entidad, ultima_marca, ejecucion_id) VALUES %s
            ON CONFLICT (entidad) DO UPDATE
               SET ultima_marca = GREATEST(m.ultima_marca, EXCLUDED.ultima_marca),
                   ejecucion_id = EXCLUDED.ejecucion_id, actualizado_en = now()""", filas)


def guardar_incidencias(cur, ejecucion_id: int, inc: Incidencias) -> None:
    if inc.registros:
        execute_values(cur, """
            INSERT INTO etl_control.etl_rechazo
                (ejecucion_id, tipo, sistema_origen, entidad, id_origen, motivo, registro) VALUES %s""",
            [(ejecucion_id, r["tipo"], r["sistema_origen"], r["entidad"], r["id_origen"], r["motivo"],
              r["registro"]) for r in inc.registros], page_size=1000)
