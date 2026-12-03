"""Prepara todo el proyecto con un solo comando.

    python scripts/preparar_proyecto.py

Pasos (todos idempotentes; puede ejecutarse más de una vez):
  1. Comprueba la conexión con PostgreSQL y MongoDB (datos del archivo .env).
  2. Crea bases, tablas, colecciones, validadores e índices   (init_databases.py)
  3. Genera los datos de prueba si las bases están vacías      (seed_data.py)
  4. Ejecuta el ETL hacia el Data Warehouse                    (python -m etl.main)

Funciona igual con PostgreSQL y MongoDB instalados en el equipo o con Docker.
"""
from __future__ import annotations

import subprocess
import sys

import _bootstrap  # noqa: F401
import psycopg2

from etl.config import RAIZ_PROYECTO, ConfigPostgres, config_delivery, config_dwh, config_viajes
from etl.db import cliente_mongo, conectar_postgres


def paso(numero: int, texto: str) -> None:
    print(f"\n[{numero}/4] {texto}")


def ejecutar(*argumentos: str) -> None:
    resultado = subprocess.run([sys.executable, *argumentos], cwd=RAIZ_PROYECTO)
    if resultado.returncode != 0:
        raise SystemExit(f"\nEl paso «{' '.join(argumentos)}» terminó con error (ver mensajes anteriores).")


def comprobar_postgres(nombre: str, cfg: ConfigPostgres) -> None:
    # Se usa la base de mantenimiento "postgres": la del proyecto puede no existir todavía
    servidor = ConfigPostgres(cfg.host, cfg.port, "postgres", cfg.user, cfg.password)
    try:
        conectar_postgres(servidor).close()
    except UnicodeDecodeError:
        # PostgreSQL en español para Windows envía el error de autenticación en otra codificación
        raise SystemExit(
            f"\nPostgreSQL ({nombre}: {cfg.host}:{cfg.port}) rechazó la conexión del usuario {cfg.user}.\n"
            "  Lo más probable es que la contraseña del archivo .env no sea la del usuario postgres.")
    except psycopg2.OperationalError as exc:
        detalle = str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__
        raise SystemExit(
            f"\nNo se pudo conectar a PostgreSQL ({nombre}: {cfg.host}:{cfg.port}, usuario {cfg.user}).\n"
            f"  Detalle: {detalle}\n"
            "  - ¿Está instalado y en ejecución el servicio de PostgreSQL?\n"
            "  - ¿Coinciden el puerto y la contraseña con los del archivo .env?")
    print(f"  PostgreSQL ({nombre}) responde en {cfg.host}:{cfg.port}")


def comprobar_mongo() -> None:
    cfg = config_delivery()
    try:
        cliente_mongo(cfg).close()
    except Exception as exc:  # noqa: BLE001 - mensaje claro para el usuario
        raise SystemExit(
            f"\nNo se pudo conectar a MongoDB ({cfg.host}:{cfg.port}).\n"
            f"  Detalle: {type(exc).__name__}\n"
            "  - ¿Está instalado y en ejecución el servicio de MongoDB?\n"
            "  - ¿Coincide el puerto con el del archivo .env?")
    print(f"  MongoDB (delivery) responde en {cfg.host}:{cfg.port}")


def bases_operativas_vacias() -> bool:
    conn = conectar_postgres(config_viajes())
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT EXISTS (SELECT 1 FROM clientes)")
            hay_viajes = cur.fetchone()[0]
    finally:
        conn.close()
    cfg = config_delivery()
    cliente = cliente_mongo(cfg)
    try:
        hay_delivery = cliente[cfg.dbname].clientes.estimated_document_count() > 0
    finally:
        cliente.close()
    return not hay_viajes and not hay_delivery


def main() -> int:
    paso(1, "Comprobando conexiones")
    comprobar_postgres("viajes", config_viajes())
    comprobar_postgres("data warehouse", config_dwh())
    comprobar_mongo()

    paso(2, "Creando estructuras de las bases de datos")
    ejecutar("scripts/init_databases.py")

    paso(3, "Datos de prueba")
    if bases_operativas_vacias():
        ejecutar("scripts/seed_data.py")
    else:
        print("  Las bases operativas ya tienen datos: se conservan.")

    paso(4, "Ejecutando el ETL hacia el Data Warehouse")
    ejecutar("-m", "etl.main")

    print("\nListo. Para abrir el panel web ejecute:\n"
          "    python dashboard/server.py\n"
          "y abra http://127.0.0.1:8000 en el navegador.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
