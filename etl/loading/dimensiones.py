"""Carga de las dimensiones del Data Warehouse (SCD tipo 1)."""
from __future__ import annotations

from psycopg2.extras import execute_values

from etl.loading.comun import mapa_claves, upsert
from etl.transformation import clientes as tr_clientes
from etl.transformation.homologacion import CatalogoUbicaciones

T = "dwh."


def leer_ubicaciones_existentes(cur, catalogo: CatalogoUbicaciones) -> None:
    """Agrega al catálogo las zonas que ya están en el DWH (cargas anteriores)."""
    cur.execute(f"SELECT ciudad, zona, estado, latitud, longitud, fuente FROM {T}dim_ubicacion "
                "WHERE ubicacion_key <> -1")
    for ciudad, zona, estado, lat, lon, fuente in cur.fetchall():
        catalogo.registrar(ciudad, zona, estado, lat, lon, fuente)


def cargar_ubicaciones(cur, catalogo: CatalogoUbicaciones) -> tuple[dict, dict]:
    filas = [{k: u[k] for k in ("ciudad", "zona", "estado", "latitud", "longitud", "fuente")}
             for u in catalogo.todas()]
    resumen = upsert(cur, f"{T}dim_ubicacion", ("ciudad", "zona"), filas, sin_actualizar=("fuente",))
    cur.execute(f"SELECT ciudad, zona, ubicacion_key FROM {T}dim_ubicacion WHERE ubicacion_key <> -1")
    return {(c, z): k for c, z, k in cur.fetchall()}, resumen


def cargar_clientes(cur, registros: list[dict]) -> tuple[dict, dict]:
    """Integra los clientes de ambas apps en dim_cliente y actualiza el mapa de trazabilidad."""
    # 1. Correos de clientes ya integrados por cédula (para clientes sin cédula)
    correos_sin_cedula = list({r["email"] for r in registros if not r["cedula"] and r["email"]})
    correos_conocidos = {}
    if correos_sin_cedula:
        cur.execute(f"SELECT email, clave_integracion FROM {T}dim_cliente "
                    "WHERE clave_integracion LIKE 'CED:%%' AND email = ANY(%s)", (correos_sin_cedula,))
        correos_conocidos = dict(cur.fetchall())
    tr_clientes.asignar_claves(registros, correos_conocidos)

    # 2. Versión actual en el DWH de los clientes afectados
    claves = list({r["clave_integracion"] for r in registros})
    existentes = {}
    if claves:
        cur.execute(f"SELECT clave_integracion, {', '.join(tr_clientes.ATRIBUTOS)} FROM {T}dim_cliente "
                    "WHERE clave_integracion = ANY(%s)", (claves,))
        nombres = ["clave_integracion", *tr_clientes.ATRIBUTOS]
        for fila in cur.fetchall():
            d = dict(zip(nombres, fila))
            existentes[d.pop("clave_integracion")] = d

    # 3. Fusión (regla de supervivencia) y escritura solo de lo que cambió
    cambios, mapa = tr_clientes.consolidar(registros, existentes)
    resumen = upsert(cur, f"{T}dim_cliente", ("clave_integracion",), cambios)

    # 4. Mapa de trazabilidad: (sistema, id de origen) -> cliente integrado
    if mapa:
        resultado = execute_values(cur, f"""
            INSERT INTO {T}map_cliente_origen AS m (sistema_origen, id_origen, cliente_key)
            SELECT v.sistema, v.id_origen, d.cliente_key
            FROM (VALUES %s) AS v(sistema, id_origen, clave)
            JOIN {T}dim_cliente d ON d.clave_integracion = v.clave
            ON CONFLICT (sistema_origen, id_origen) DO UPDATE SET cliente_key = EXCLUDED.cliente_key
            WHERE m.cliente_key <> EXCLUDED.cliente_key
            RETURNING 1""", mapa, page_size=1000, fetch=True)
        resumen["mapa_origen"] = len(resultado)
    cur.execute(f"SELECT sistema_origen, id_origen, cliente_key FROM {T}map_cliente_origen")
    return {(s, i): k for s, i, k in cur.fetchall()}, resumen


def cargar_simple(cur, tabla: str, columna_origen: str, columna_key: str, filas: list[dict]) -> tuple[dict, dict]:
    """Dimensiones con clave natural de una sola columna (conductor, vehículo, tarifa,
    comercio, producto, repartidor)."""
    resumen = upsert(cur, f"{T}{tabla}", (columna_origen,), filas)
    return mapa_claves(cur, f"{T}{tabla}", columna_origen, columna_key), resumen


def mapa_metodos_pago(cur) -> dict:
    cur.execute(f"SELECT codigo, metodo_pago_key FROM {T}dim_metodo_pago")
    return dict(cur.fetchall())
