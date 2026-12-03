"""Integración de clientes de ambas aplicaciones en un único cliente analítico.

Regla de identidad (clave de integración):
  1. Cédula normalizada  -> 'CED:V-12345678'
  2. Si no hay cédula, el correo normalizado se compara con los correos ya
     conocidos (de la otra app o del DWH); si coincide se usa esa identidad.
  3. Si no hay coincidencia -> 'EMAIL:correo@dominio.com'
Regla de supervivencia (qué valor se conserva si las apps difieren):
  - Los datos de la app de VIAJES tienen prioridad (validados con restricciones SQL).
  - La app de DELIVERY solo completa los atributos que estén vacíos,
    salvo que el cliente exista únicamente en delivery.
  - fecha_registro = la más antigua; las banderas de uso se acumulan (OR).
"""
from __future__ import annotations

from etl.config import SISTEMA_DELIVERY, SISTEMA_VIAJES
from etl.transformation.homologacion import CatalogoUbicaciones
from etl.transformation.incidencias import Incidencias
from etl.transformation.limpieza import (como_fecha, nombre_propio, normalizar_cedula,
                                         normalizar_email, normalizar_telefono, utc_a_local)

ATRIBUTOS = ("cedula", "nombre_completo", "email", "telefono", "fecha_nacimiento",
             "ciudad_residencia", "zona_residencia", "fecha_registro",
             "es_cliente_viajes", "es_cliente_delivery", "fuente_principal")


def desde_viajes(filas: list[dict], catalogo: CatalogoUbicaciones, inc: Incidencias) -> list[dict]:
    salida = []
    for f in filas:
        cedula = normalizar_cedula(f["cedula"])
        email = normalizar_email(f["email"])
        if cedula is None and email is None:
            inc.rechazo(SISTEMA_VIAJES, "clientes", f["cliente_id"], "Cliente sin cédula ni correo válidos", f)
            continue
        ubic = catalogo.resolver(f["residencia_ciudad"], f["residencia_zona"], SISTEMA_VIAJES) \
            if f.get("residencia_ciudad") else None
        salida.append({
            "sistema_origen": SISTEMA_VIAJES, "id_origen": str(f["cliente_id"]),
            "cedula": cedula,
            "nombre_completo": nombre_propio(f"{f['nombre']} {f['apellido']}"),
            "email": email, "telefono": normalizar_telefono(f["telefono"]),
            "fecha_nacimiento": f["fecha_nacimiento"],
            "ciudad_residencia": ubic[0] if ubic else None,
            "zona_residencia": ubic[1] if ubic else None,
            "fecha_registro": como_fecha(f["fecha_registro"]),
            "es_cliente_viajes": True, "es_cliente_delivery": False, "fuente_principal": "VIAJES",
        })
    return salida


def desde_delivery(docs: list[dict], catalogo: CatalogoUbicaciones, inc: Incidencias) -> list[dict]:
    salida = []
    for d in docs:
        cedula = normalizar_cedula(d.get("documento_identidad"))
        email = normalizar_email(d.get("correo"))
        if cedula is None and email is None:
            inc.rechazo(SISTEMA_DELIVERY, "clientes", d["_id"], "Cliente sin cédula ni correo válidos", d)
            continue
        if d.get("documento_identidad") and cedula is None:
            inc.advertencia(SISTEMA_DELIVERY, "clientes", d["_id"],
                            f"Cédula con formato inválido: {d.get('documento_identidad')!r}")
        direcciones = d.get("direcciones") or []
        principal = next((x for x in direcciones if x.get("principal")), direcciones[0] if direcciones else None)
        ubic = catalogo.resolver(principal["ciudad"], principal["sector"], SISTEMA_DELIVERY) if principal else None
        salida.append({
            "sistema_origen": SISTEMA_DELIVERY, "id_origen": str(d["_id"]),
            "cedula": cedula,
            "nombre_completo": nombre_propio(d.get("nombre_completo")) or "Sin nombre",
            "email": email, "telefono": normalizar_telefono(d.get("telefono")),
            "fecha_nacimiento": None,  # la app de delivery no registra este dato
            "ciudad_residencia": ubic[0] if ubic else None,
            "zona_residencia": ubic[1] if ubic else None,
            "fecha_registro": como_fecha(utc_a_local(d.get("fecha_registro"))),
            "es_cliente_viajes": False, "es_cliente_delivery": True, "fuente_principal": "DELIVERY",
        })
    return salida


def asignar_claves(registros: list[dict], correos_conocidos: dict[str, str]) -> None:
    """Asigna 'clave_integracion' a cada registro.
    correos_conocidos: correo -> clave CED:... ya existente en el DWH."""
    correos = dict(correos_conocidos)
    for r in registros:  # primero los que tienen cédula, para conocer sus correos
        if r["cedula"]:
            r["clave_integracion"] = f"CED:{r['cedula']}"
            if r["email"]:
                correos.setdefault(r["email"], r["clave_integracion"])
    for r in registros:
        if not r["cedula"]:
            r["clave_integracion"] = correos.get(r["email"]) or f"EMAIL:{r['email']}"


def fusionar(actual: dict | None, nuevo: dict) -> dict:
    """Combina dos versiones del mismo cliente aplicando la regla de supervivencia."""
    if actual is None:
        return {k: nuevo[k] for k in ATRIBUTOS}
    prioridad_nuevo = nuevo["fuente_principal"] == "VIAJES" or actual["fuente_principal"] == "DELIVERY"
    preferido, secundario = (nuevo, actual) if prioridad_nuevo else (actual, nuevo)
    r = {}
    r["nombre_completo"] = preferido["nombre_completo"] or secundario["nombre_completo"]
    for campo in ("cedula", "email", "telefono", "fecha_nacimiento"):
        r[campo] = preferido[campo] if preferido[campo] is not None else secundario[campo]
    # ciudad y zona se toman juntas para no mezclar ubicaciones
    origen_ubic = preferido if preferido["ciudad_residencia"] else secundario
    r["ciudad_residencia"] = origen_ubic["ciudad_residencia"]
    r["zona_residencia"] = origen_ubic["zona_residencia"]
    fechas = [x for x in (actual["fecha_registro"], nuevo["fecha_registro"]) if x is not None]
    r["fecha_registro"] = min(fechas) if fechas else None
    r["es_cliente_viajes"] = bool(actual["es_cliente_viajes"] or nuevo["es_cliente_viajes"])
    r["es_cliente_delivery"] = bool(actual["es_cliente_delivery"] or nuevo["es_cliente_delivery"])
    r["fuente_principal"] = "VIAJES" if "VIAJES" in (actual["fuente_principal"], nuevo["fuente_principal"]) \
        else "DELIVERY"
    return r


def consolidar(registros: list[dict], existentes: dict[str, dict]) -> tuple[list[dict], list[tuple]]:
    """Agrupa por clave de integración y fusiona con lo que ya existe en el DWH.

    Devuelve:
      - filas de dim_cliente que cambiaron o son nuevas (con su clave)
      - pares (sistema_origen, id_origen, clave_integracion) para el mapa de trazabilidad
    """
    # Orden: delivery primero (cuentas más antiguas antes), luego viajes, que tiene prioridad
    ordenados = sorted(registros, key=lambda r: (r["fuente_principal"] == "VIAJES",
                                                 str(r["fecha_registro"] or "")))
    resultado: dict[str, dict] = {}
    mapa = []
    for r in ordenados:
        clave = r["clave_integracion"]
        base = resultado.get(clave, existentes.get(clave))
        resultado[clave] = fusionar(base, r)
        mapa.append((r["sistema_origen"], r["id_origen"], clave))

    cambios = []
    for clave, fila in resultado.items():
        previo = existentes.get(clave)
        if previo is None or any(previo.get(k) != fila[k] for k in ATRIBUTOS):
            cambios.append({"clave_integracion": clave, **fila})
    return cambios, mapa
