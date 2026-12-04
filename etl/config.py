"""Configuración centralizada leída desde variables de entorno (.env)."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ_PROYECTO / ".env")


def _requerida(nombre: str) -> str:
    valor = os.getenv(nombre)
    if valor is None or valor == "":
        raise RuntimeError(
            f"Falta la variable de entorno {nombre}. "
            "Copie .env.example como .env y complete los valores."
        )
    return valor


@dataclass(frozen=True)
class ConfigPostgres:
    host: str
    port: int
    dbname: str
    user: str
    password: str

    def como_dict(self) -> dict:
        return {
            "host": self.host,
            "port": self.port,
            "dbname": self.dbname,
            "user": self.user,
            "password": self.password,
        }


@dataclass(frozen=True)
class ConfigMongo:
    host: str
    port: int
    dbname: str
    user: str
    password: str
    auth_source: str


def config_viajes() -> ConfigPostgres:
    return ConfigPostgres(
        host=_requerida("VIAJES_DB_HOST"),
        port=int(_requerida("VIAJES_DB_PORT")),
        dbname=_requerida("VIAJES_DB_NAME"),
        user=_requerida("VIAJES_DB_USER"),
        password=_requerida("VIAJES_DB_PASSWORD"),
    )


def config_dwh() -> ConfigPostgres:
    return ConfigPostgres(
        host=_requerida("DWH_DB_HOST"),
        port=int(_requerida("DWH_DB_PORT")),
        dbname=_requerida("DWH_DB_NAME"),
        user=_requerida("DWH_DB_USER"),
        password=_requerida("DWH_DB_PASSWORD"),
    )


def config_delivery() -> ConfigMongo:
    return ConfigMongo(
        host=_requerida("DELIVERY_DB_HOST"),
        port=int(_requerida("DELIVERY_DB_PORT")),
        dbname=_requerida("DELIVERY_DB_NAME"),
        user=os.getenv("DELIVERY_DB_USER", ""),
        password=os.getenv("DELIVERY_DB_PASSWORD", ""),
        auth_source=os.getenv("DELIVERY_DB_AUTH_SOURCE", "admin"),
    )


# Desfase de la hora local respecto a UTC (Venezuela: UTC-4, sin horario de verano)
UTC_OFFSET_HORAS = int(os.getenv("ETL_UTC_OFFSET_HORAS", "-4"))
LOG_LEVEL = os.getenv("ETL_LOG_LEVEL", "INFO").upper()

# Identificadores de sistema de origen (trazabilidad en el DWH)
SISTEMA_VIAJES = "SQL_VIAJES"
SISTEMA_DELIVERY = "MONGO_DELIVERY"
