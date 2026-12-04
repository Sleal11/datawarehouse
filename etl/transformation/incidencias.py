"""Registro de incidencias de calidad de datos detectadas durante el ETL.

- RECHAZO:     el registro no se carga (p. ej. un importe negativo).
- ADVERTENCIA: el registro se carga, pero con un valor corregido o con una
               referencia al miembro "Desconocido" (-1) de una dimensión.
Las incidencias se guardan en etl_control.etl_rechazo para su revisión.
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime
from decimal import Decimal

log = logging.getLogger(__name__)


def _serializable(valor):
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, dict):
        return {k: _serializable(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_serializable(v) for v in valor]
    if isinstance(valor, (str, int, float, bool)) or valor is None:
        return valor
    return str(valor)  # ObjectId u otros tipos


class Incidencias:
    def __init__(self):
        self.registros: list[dict] = []

    def _agregar(self, tipo, sistema, entidad, id_origen, motivo, registro):
        self.registros.append({
            "tipo": tipo, "sistema_origen": sistema, "entidad": entidad,
            "id_origen": None if id_origen is None else str(id_origen), "motivo": motivo,
            "registro": json.dumps(_serializable(registro), ensure_ascii=False) if registro is not None else None,
        })
        nivel = logging.WARNING if tipo == "RECHAZO" else logging.INFO
        log.log(nivel, "  %s %s/%s %s: %s", tipo, sistema, entidad, id_origen, motivo)

    def rechazo(self, sistema, entidad, id_origen, motivo, registro=None):
        self._agregar("RECHAZO", sistema, entidad, id_origen, motivo, registro)

    def advertencia(self, sistema, entidad, id_origen, motivo, registro=None):
        self._agregar("ADVERTENCIA", sistema, entidad, id_origen, motivo, registro)

    def contar(self, tipo: str) -> int:
        return sum(1 for r in self.registros if r["tipo"] == tipo)
