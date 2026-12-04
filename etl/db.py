from __future__ import annotations

import psycopg2
import psycopg2.extras
from pymongo import MongoClient

from etl.config import ConfigMongo, ConfigPostgres, config_delivery, config_dwh, config_viajes


def conectar_postgres(cfg: ConfigPostgres):
    try:
        conn = psycopg2.connect(**cfg.como_dict(), connect_timeout=10)
    except UnicodeDecodeError:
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
    cliente.admin.command("ping")
    return cliente


def conectar_delivery():
    cfg = config_delivery()
    cliente = cliente_mongo(cfg)
    return cliente, cliente[cfg.dbname]


def cursor_dict(conn):
    return conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
