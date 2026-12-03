"""Extracción desde la base operativa de DELIVERY (MongoDB).

- Las fechas de MongoDB llegan en UTC (datetime sin zona); la conversión a hora
  local se hace en la fase de transformación.
- Un pedido se vuelve a extraer si cambió el propio documento o si cambió
  alguno de sus pagos o su entrega (colecciones separadas).
- Los comercios se extraen siempre completos (catálogo pequeño que además se
  necesita para calcular la comisión y la zona de origen de cada pedido).
"""
from __future__ import annotations

import logging
from datetime import datetime

log = logging.getLogger(__name__)


def _filtro(desde: datetime | None) -> dict:
    return {} if desde is None else {"actualizado_en": {"$gt": desde}}


def extraer_coleccion(db, nombre: str, desde: datetime | None = None) -> list[dict]:
    return list(db[nombre].find(_filtro(desde)))


def extraer_pedidos(db, marcas: dict) -> tuple[list[dict], list[dict], list[dict], dict]:
    """Devuelve (pedidos, pagos, entregas, marcas_vistas) de los pedidos afectados."""
    desde_ped, desde_pag, desde_ent = (marcas.get("delivery.pedidos"), marcas.get("delivery.pagos"),
                                       marcas.get("delivery.entregas"))
    completo = desde_ped is None and desde_pag is None and desde_ent is None

    if completo:
        pedidos = list(db.pedidos.find())
        pagos = list(db.pagos.find())
        entregas = list(db.entregas.find())
    else:
        # Pedidos cuyo documento, pago o entrega cambió desde la última carga
        ids = {p["_id"] for p in db.pedidos.find(_filtro(desde_ped), {"_id": 1})}
        ids |= {p["pedido_id"] for p in db.pagos.find(_filtro(desde_pag), {"pedido_id": 1})}
        ids |= {e["pedido_id"] for e in db.entregas.find(_filtro(desde_ent), {"pedido_id": 1})}
        ids = list(ids)
        pedidos = list(db.pedidos.find({"_id": {"$in": ids}})) if ids else []
        pagos = list(db.pagos.find({"pedido_id": {"$in": ids}})) if ids else []
        entregas = list(db.entregas.find({"pedido_id": {"$in": ids}})) if ids else []

    def maximo(docs):
        valores = [d["actualizado_en"] for d in docs if d.get("actualizado_en")]
        return max(valores) if valores else None

    marcas_vistas = {"delivery.pedidos": maximo(pedidos), "delivery.pagos": maximo(pagos),
                     "delivery.entregas": maximo(entregas)}
    return pedidos, pagos, entregas, marcas_vistas


def extraer_todo(db, marcas: dict) -> dict:
    """Ejecuta todas las extracciones de la app de delivery."""
    pedidos, pagos, entregas, marcas_pedidos = extraer_pedidos(db, marcas)
    datos = {
        "comercios": extraer_coleccion(db, "comercios"),
        "clientes": extraer_coleccion(db, "clientes", marcas.get("delivery.clientes")),
        "productos": extraer_coleccion(db, "productos", marcas.get("delivery.productos")),
        "repartidores": extraer_coleccion(db, "repartidores", marcas.get("delivery.repartidores")),
        "pedidos": pedidos,
        "pagos": pagos,
        "entregas": entregas,
        "_marcas_pedidos": marcas_pedidos,
    }
    for entidad, docs in datos.items():
        if not entidad.startswith("_"):
            log.info("  [Mongo delivery] %-12s %6d documentos extraídos", entidad, len(docs))
    return datos


def nuevas_marcas(datos: dict) -> dict:
    def maximo(docs):
        valores = [d["actualizado_en"] for d in docs if d.get("actualizado_en")]
        return max(valores) if valores else None

    marcas = {
        "delivery.clientes": maximo(datos["clientes"]),
        "delivery.productos": maximo(datos["productos"]),
        "delivery.repartidores": maximo(datos["repartidores"]),
    }
    marcas.update(datos["_marcas_pedidos"])
    return marcas
