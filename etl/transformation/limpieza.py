"""Funciones puras de limpieza y normalización de datos.

Cada función recibe un valor "sucio" tal como llega de una base operativa y
devuelve el valor normalizado (o None si no es recuperable).
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from etl.config import UTC_OFFSET_HORAS

_PALABRAS_MINUSCULA = {"de", "del", "la", "las", "los", "y", "e"}
_RE_EMAIL = re.compile(r"^[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}$")
_CENTAVO = Decimal("0.01")


# ---------------------------------------------------------------------------
# Texto
# ---------------------------------------------------------------------------
def espacios(texto) -> str | None:
    """Quita espacios al inicio/fin y colapsa espacios internos múltiples."""
    if texto is None:
        return None
    limpio = " ".join(str(texto).split())
    return limpio or None


def sin_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def clave_texto(texto) -> str:
    """Forma canónica para comparar textos: sin acentos, minúsculas, espacios simples."""
    return sin_acentos(espacios(texto) or "").lower()


def nombre_propio(texto) -> str | None:
    """'maria  PEREZ de la rosa ' -> 'Maria Perez de la Rosa'.
    Respeta el texto si ya viene con mayúsculas y minúsculas mezcladas correctamente."""
    texto = espacios(texto)
    if texto is None:
        return None
    palabras = []
    for i, palabra in enumerate(texto.split(" ")):
        if i > 0 and palabra.lower() in _PALABRAS_MINUSCULA:
            palabras.append(palabra.lower())
        elif palabra.isupper() or palabra.islower():
            palabras.append(palabra[:1].upper() + palabra[1:].lower())
        else:
            palabras.append(palabra)
    return " ".join(palabras)


# ---------------------------------------------------------------------------
# Datos de contacto e identidad
# ---------------------------------------------------------------------------
def normalizar_email(email) -> str | None:
    email = espacios(email)
    if email is None:
        return None
    email = email.lower().replace(" ", "")
    return email if _RE_EMAIL.match(email) else None


def normalizar_telefono(telefono) -> str | None:
    """Convierte cualquier formato venezolano a E.164: '+584141234567'.
    Acepta '0414-1234567', '+58 414 1234567', '(0414) 123 45 67', '584141234567'..."""
    if telefono is None:
        return None
    digitos = re.sub(r"\D", "", str(telefono))
    if digitos.startswith("58") and len(digitos) == 12:
        digitos = digitos[2:]
    elif digitos.startswith("0") and len(digitos) == 11:
        digitos = digitos[1:]
    if len(digitos) != 10:
        return None
    return f"+58{digitos}"


def normalizar_cedula(cedula) -> str | None:
    """'v-12.345.678', 'V12345678', '12345678', 'V 12345678' -> 'V-12345678'.
    La nacionalidad por defecto es V (venezolano)."""
    cedula = espacios(cedula)
    if cedula is None:
        return None
    cedula = cedula.upper()
    nacionalidad = cedula[0] if cedula[0] in "VEJP" else "V"
    digitos = re.sub(r"\D", "", cedula)
    if not 6 <= len(digitos) <= 9:
        return None
    return f"{nacionalidad}-{int(digitos)}"


# ---------------------------------------------------------------------------
# Números y fechas
# ---------------------------------------------------------------------------
def a_decimal(valor, defecto: Decimal | None = None) -> Decimal | None:
    """Convierte int/float/str/Decimal128 a Decimal con 2 decimales."""
    if valor is None:
        return defecto
    if hasattr(valor, "to_decimal"):  # bson.Decimal128
        valor = valor.to_decimal()
    try:
        return Decimal(str(valor)).quantize(_CENTAVO, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        return defecto


def utc_a_local(momento: datetime | None) -> datetime | None:
    """MongoDB guarda UTC; el DWH trabaja en hora local de Venezuela (UTC-4)."""
    if momento is None:
        return None
    if momento.tzinfo is not None:
        momento = momento.replace(tzinfo=None) - momento.utcoffset()
    return momento + timedelta(hours=UTC_OFFSET_HORAS)


def fecha_key(momento: date | datetime | None) -> int:
    return int(momento.strftime("%Y%m%d")) if momento else -1


def hora_key(momento: datetime | None) -> int:
    return momento.hour if isinstance(momento, datetime) else -1


def minutos_entre(desde: datetime | None, hasta: datetime | None) -> Decimal | None:
    if desde is None or hasta is None:
        return None
    return a_decimal((hasta - desde).total_seconds() / 60)


def como_fecha(valor) -> date | None:
    if valor is None:
        return None
    return valor.date() if isinstance(valor, datetime) else valor
