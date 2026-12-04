"""Conexiones a las tres bases de datos del proyecto."""
from __future__ import annotations

import psycopg2
import psycopg2.extras
from pymongo import MongoClient

from etl.config import ConfigMongo, ConfigPostgres, config_delivery, config_dwh, config_viajes


def conectar_postgres(cfg: ConfigPostgres):
    """Abre una conexión psycopg2 (sin autocommit: el llamador controla la transacción)."""
    try:
        conn = psycopg2.connect(**cfg.como_dict(), connect_timeout=10)
    except UnicodeDecodeError:
        # PostgreSQL en español para Windows envía los errores de conexión en WIN1252 y psycopg2
        # no puede leerlos. Las causas habituales son la contraseña o el nombre de la base.
        raise psycopg2.OperationalError(
            f"PostgreSQL rechazó la conexión a la base '{cfg.dbname}' en {cfg.host}:{cfg.port} con el "
            f"usuario '{cfg.user}'. Revise la contraseña y que la base exista "
            "(python scripts/init_databases.py la crea).") from None
    conn.set_client_encoding("UTF8")
    return conn


def conectar_viajes():
    return conectar_postgres(config_viajes())


def conectar_dwh():
    return conectar_postgres(config_dwh())


def cliente_mongo(cfg: ConfigMongo | None = None) -> MongoClient:
    cfg = cfg or config_delivery()
    kwargs = {"host": cfg.host, "port": cfg.port, "serverSelectionTimeoutMS": 8000}
    if cfg.user:
        kwargs.update(username=cfg.user, password=cfg.password, authSource=cfg.auth_source)
    cliente = MongoClient(**kwargs)
    cliente.admin.command("ping")  # falla rápido si el servidor no responde
    return cliente


def conectar_delivery():
    """Devuelve (cliente, base_de_datos) de MongoDB."""
    cfg = config_delivery()
    cliente = cliente_mongo(cfg)
    return cliente, cliente[cfg.dbname]


def cursor_dict(conn):
    """Cursor que devuelve cada fila como diccionario."""
    return conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
