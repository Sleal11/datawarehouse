from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from etl.config import UTC_OFFSET_HORAS

_PALABRAS_MINUSCULA = {"de", "del", "la", "las", "los", "y", "e"}
_RE_EMAIL = re.compile(r"^[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}$")
_CENTAVO = Decimal("0.01")


def espacios(texto) -> str | None:
    if texto is None:
        return None
    limpio = " ".join(str(texto).split())
    return limpio or None


def sin_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def clave_texto(texto) -> str:
    return sin_acentos(espacios(texto) or "").lower()


def nombre_propio(texto) -> str | None:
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


def normalizar_email(email) -> str | None:
    email = espacios(email)
    if email is None:
        return None
    email = email.lower().replace(" ", "")
    return email if _RE_EMAIL.match(email) else None


def normalizar_telefono(telefono) -> str | None:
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
    cedula = espacios(cedula)
    if cedula is None:
        return None
    cedula = cedula.upper()
    nacionalidad = cedula[0] if cedula[0] in "VEJP" else "V"
    digitos = re.sub(r"\D", "", cedula)
    if not 6 <= len(digitos) <= 9:
        return None
    return f"{nacionalidad}-{int(digitos)}"


def a_decimal(valor, defecto: Decimal | None = None) -> Decimal | None:
    if valor is None:
        return defecto
    if hasattr(valor, "to_decimal"):
        valor = valor.to_decimal()
    try:
        return Decimal(str(valor)).quantize(_CENTAVO, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        return defecto


def utc_a_local(momento: datetime | None) -> datetime | None:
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
