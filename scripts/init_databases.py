"""Crea (o recrea) las estructuras de las tres bases de datos del proyecto.

    python scripts/init_databases.py            # crea lo que falte (idempotente)
    python scripts/init_databases.py --reset    # BORRA todo y lo vuelve a crear
    python scripts/init_databases.py --solo dwh # solo una base: viajes | delivery | dwh

- Viajes (PostgreSQL):   databases/sql_travel/schema.sql
- Delivery (MongoDB):    databases/mongodb_delivery/schema.json (validadores + índices)
- Data Warehouse (PG):   databases/data_warehouse/schema.sql
"""
from __future__ import annotations

import argparse
import json
import sys

import _bootstrap  # noqa: F401
import psycopg2
from psycopg2 import sql

from etl.config import RAIZ_PROYECTO, ConfigPostgres, config_delivery, config_dwh, config_viajes
from etl.db import cliente_mongo, conectar_postgres

DIR_BD = RAIZ_PROYECTO / "databases"


def asegurar_base_postgres(cfg: ConfigPostgres) -> None:
    """Crea la base de datos si no existe (útil con PostgreSQL instalado localmente).
    Con Docker la base ya la crea el contenedor y esta función no hace nada."""
    try:
        conectar_postgres(cfg).close()
        return
    except psycopg2.OperationalError as exc:
        if "does not exist" not in str(exc) and "no existe" not in str(exc):
            raise
    print(f"  La base '{cfg.dbname}' no existe; creándola...")
    admin = ConfigPostgres(cfg.host, cfg.port, "postgres", cfg.user, cfg.password)
    conn = conectar_postgres(admin)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(cfg.dbname)))
    conn.close()


def ejecutar_sql(cfg: ConfigPostgres, ruta, sentencias_previas: list[str] | None = None) -> None:
    asegurar_base_postgres(cfg)
    conn = conectar_postgres(cfg)
    try:
        with conn, conn.cursor() as cur:
            for s in sentencias_previas or []:
                cur.execute(s)
            cur.execute(ruta.read_text(encoding="utf-8"))
    finally:
        conn.close()


def init_viajes(reset: bool) -> None:
    print("[viajes] PostgreSQL - aplicando databases/sql_travel/schema.sql")
    previas = []
    if reset:
        previas.append(
            "DROP TABLE IF EXISTS pagos, viajes, vehiculos, tarifas, conductores, "
            "clientes, ubicaciones CASCADE"
        )
    ejecutar_sql(config_viajes(), DIR_BD / "sql_travel" / "schema.sql", previas)
    print("[viajes] OK")


def init_dwh(reset: bool) -> None:
    print("[dwh] PostgreSQL - aplicando databases/data_warehouse/schema.sql")
    previas = ["DROP SCHEMA IF EXISTS dwh CASCADE", "DROP SCHEMA IF EXISTS etl_control CASCADE"] if reset else []
    ejecutar_sql(config_dwh(), DIR_BD / "data_warehouse" / "schema.sql", previas)
    print("[dwh] OK")


def init_delivery(reset: bool) -> None:
    print("[delivery] MongoDB - aplicando databases/mongodb_delivery/schema.json")
    cfg = config_delivery()
    cliente = cliente_mongo(cfg)
    try:
        if reset:
            cliente.drop_database(cfg.dbname)
        db = cliente[cfg.dbname]
        definicion = json.loads((DIR_BD / "mongodb_delivery" / "schema.json").read_text(encoding="utf-8"))
        existentes = set(db.list_collection_names())
        for nombre, conf in definicion["colecciones"].items():
            if nombre in existentes:
                # Actualiza el validador de una colección ya existente
                db.command("collMod", nombre, validator=conf["validador"],
                           validationLevel="strict", validationAction="error")
            else:
                db.create_collection(nombre, validator=conf["validador"],
                                     validationLevel="strict", validationAction="error")
            for indice in conf["indices"]:
                db[nombre].create_index([tuple(c) for c in indice["campos"]], unique=indice["unico"])
            print(f"  colección '{nombre}' lista ({len(conf['indices'])} índices)")
    finally:
        cliente.close()
    print("[delivery] OK")


def main() -> int:
    parser = argparse.ArgumentParser(description="Inicializa las bases de datos de MoviGo")
    parser.add_argument("--reset", action="store_true", help="borra y recrea las estructuras (¡pierde los datos!)")
    parser.add_argument("--solo", choices=["viajes", "delivery", "dwh"], help="inicializa solo una base")
    args = parser.parse_args()

    tareas = {"viajes": init_viajes, "delivery": init_delivery, "dwh": init_dwh}
    seleccion = [args.solo] if args.solo else list(tareas)
    try:
        for nombre in seleccion:
            tareas[nombre](args.reset)
    except Exception as exc:  # noqa: BLE001 - mensaje claro para el usuario
        print(f"\nERROR al inicializar: {exc}", file=sys.stderr)
        print("Verifique que los contenedores estén activos (docker compose ps) y el archivo .env.", file=sys.stderr)
        return 1
    print("\nBases de datos inicializadas correctamente.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
