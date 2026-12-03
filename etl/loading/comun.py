"""UPSERT genérico e idempotente para dimensiones y hechos.

INSERT ... ON CONFLICT (clave natural) DO UPDATE ... WHERE <hay cambios>
  - Si la fila no existe            -> se inserta.
  - Si existe y algún valor cambió  -> se actualiza.
  - Si existe y es idéntica         -> no se toca (no genera duplicados ni
                                       escrituras innecesarias).
`RETURNING (xmax = 0)` permite distinguir inserciones de actualizaciones.
"""
from __future__ import annotations

from psycopg2.extras import execute_values


def upsert(cur, tabla: str, claves: tuple[str, ...], filas: list[dict],
           sin_actualizar: tuple[str, ...] = (), sin_comparar: tuple[str, ...] = ()) -> dict:
    """Inserta o actualiza `filas` (lista de dicts con las mismas columnas) en `tabla`.

    claves:          columnas de la restricción UNIQUE (clave natural)
    sin_actualizar:  columnas que solo se escriben al insertar (p. ej. 'fuente')
    sin_comparar:    columnas que se actualizan pero no cuentan como "cambio"
                     (p. ej. etl_ejecucion_id)
    """
    if not filas:
        return {"insertadas": 0, "actualizadas": 0}
    # Evita "ON CONFLICT DO UPDATE command cannot affect row a second time"
    unicas = {tuple(f[c] for c in claves): f for f in filas}
    filas = list(unicas.values())

    columnas = list(filas[0].keys())
    actualizables = [c for c in columnas if c not in claves and c not in sin_actualizar]
    comparables = [c for c in actualizables if c not in sin_comparar]
    asignaciones = ", ".join(f"{c} = EXCLUDED.{c}" for c in actualizables)
    sentencia = (
        f"INSERT INTO {tabla} AS t ({', '.join(columnas)}) VALUES %s "
        f"ON CONFLICT ({', '.join(claves)}) DO UPDATE SET {asignaciones}, fecha_actualizacion = now() "
        f"WHERE ({', '.join('t.' + c for c in comparables)}) "
        f"IS DISTINCT FROM ({', '.join('EXCLUDED.' + c for c in comparables)}) "
        f"RETURNING (xmax = 0) AS insertada"
    )
    resultado = execute_values(cur, sentencia, [tuple(f[c] for c in columnas) for f in filas],
                               page_size=1000, fetch=True)
    insertadas = sum(1 for (ins,) in resultado if ins)
    return {"insertadas": insertadas, "actualizadas": len(resultado) - insertadas}


def mapa_claves(cur, tabla: str, columna_origen: str, columna_key: str) -> dict:
    """Devuelve {clave_natural: clave_sustituta} de una dimensión."""
    cur.execute(f"SELECT {columna_origen}, {columna_key} FROM {tabla} WHERE {columna_key} <> -1")
    return dict(cur.fetchall())
