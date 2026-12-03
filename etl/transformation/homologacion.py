"""Reglas de homologación: llevan los códigos y estructuras distintas de cada
aplicación a un vocabulario común del Data Warehouse."""
from __future__ import annotations

from etl.transformation.limpieza import clave_texto, espacios, nombre_propio

# ---------------------------------------------------------------------------
# Estados del servicio (viaje / pedido) -> estado homologado
# ---------------------------------------------------------------------------
ESTADO_VIAJE = {
    "completado": "COMPLETADO",
    "cancelado_cliente": "CANCELADO",
    "cancelado_conductor": "CANCELADO",
    "solicitado": "EN_PROCESO",
    "en_curso": "EN_PROCESO",
}
ESTADO_PEDIDO = {
    "entregado": "COMPLETADO",
    "cancelado": "CANCELADO",
    "rechazado_comercio": "CANCELADO",
    "pendiente": "EN_PROCESO",
    "preparando": "EN_PROCESO",
    "en_camino": "EN_PROCESO",
}

# ---------------------------------------------------------------------------
# Métodos de pago: viajes usa códigos en español, delivery en inglés
# ---------------------------------------------------------------------------
METODO_PAGO = {
    # App de viajes (PostgreSQL)
    "EFECTIVO": "EFECTIVO",
    "TARJETA_CREDITO": "TARJETA_CREDITO",
    "TARJETA_DEBITO": "TARJETA_DEBITO",
    "PAGO_MOVIL": "PAGO_MOVIL",
    "BILLETERA": "BILLETERA",
    # App de delivery (MongoDB)
    "cash": "EFECTIVO",
    "credit_card": "TARJETA_CREDITO",
    "debit_card": "TARJETA_DEBITO",
    "mobile_payment": "PAGO_MOVIL",
    "wallet": "BILLETERA",
}

# Estados de pago homologados
ESTADO_PAGO = {
    "aprobado": "APROBADO", "approved": "APROBADO",
    "rechazado": "RECHAZADO", "declined": "RECHAZADO",
    "reembolsado": "REEMBOLSADO", "refunded": "REEMBOLSADO",
    "pendiente": "PENDIENTE", "pending": "PENDIENTE",
}

# ---------------------------------------------------------------------------
# Geografía
# ---------------------------------------------------------------------------
# Alias de ciudad (texto libre escrito por usuarios de delivery) -> nombre oficial
ALIAS_CIUDAD = {
    "maracaibo": "Maracaibo", "mcbo": "Maracaibo",
    "san francisco": "San Francisco", "sn francisco": "San Francisco", "sf": "San Francisco",
    "caracas": "Caracas", "ccs": "Caracas",
}
ESTADO_POR_CIUDAD = {"Maracaibo": "Zulia", "San Francisco": "Zulia", "Caracas": "Distrito Capital"}


def homologar_ciudad(texto) -> str | None:
    if espacios(texto) is None:
        return None
    return ALIAS_CIUDAD.get(clave_texto(texto), nombre_propio(texto))


class CatalogoUbicaciones:
    """Resuelve (ciudad, zona) escritos de cualquier forma a su nombre oficial.

    Se alimenta con las zonas "maestras" (tabla ubicaciones de la app de viajes y
    las que ya existen en dim_ubicacion). Una zona que no existe en el catálogo se
    acepta con formato de nombre propio y se registra como nueva ubicación.
    """

    def __init__(self):
        self._zonas: dict[tuple[str, str], dict] = {}

    def registrar(self, ciudad: str, zona: str, estado: str | None = None, latitud=None,
                  longitud=None, fuente: str = "SQL_VIAJES") -> None:
        ciudad_ok = homologar_ciudad(ciudad)
        clave = (ciudad_ok, clave_texto(zona))
        if clave not in self._zonas:
            self._zonas[clave] = {
                "ciudad": ciudad_ok, "zona": espacios(zona),
                "estado": estado or ESTADO_POR_CIUDAD.get(ciudad_ok, "Desconocido"),
                "latitud": latitud, "longitud": longitud, "fuente": fuente,
            }

    def resolver(self, ciudad, zona, fuente: str) -> tuple[str, str] | None:
        """Devuelve (ciudad, zona) oficiales; registra la zona si es nueva."""
        ciudad_ok = homologar_ciudad(ciudad)
        if ciudad_ok is None or espacios(zona) is None:
            return None
        clave = (ciudad_ok, clave_texto(zona))
        if clave not in self._zonas:
            self.registrar(ciudad_ok, nombre_propio(zona), fuente=fuente)
        registro = self._zonas[clave]
        return registro["ciudad"], registro["zona"]

    def todas(self) -> list[dict]:
        return list(self._zonas.values())
