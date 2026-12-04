"""Pruebas automáticas del proceso ETL: compara las bases operativas con el
Data Warehouse (reconciliación), verifica que no haya duplicados, la integridad
referencial, la homologación horaria, la idempotencia y la carga incremental.

    python scripts/validate_etl.py                   # pruebas sobre el estado actual
    python scripts/validate_etl.py --con-actividad   # además simula actividad nueva y
                                                     # prueba la carga incremental

Termina con código 0 si todas las pruebas pasan y 1 si alguna falla.
"""
from __future__ import annotations

import argparse
import logging
import subprocess
import sys
from datetime import timedelta
from decimal import Decimal

import _bootstrap  # noqa: F401

from etl import main as etl_main
from etl.config import RAIZ_PROYECTO, UTC_OFFSET_HORAS
from etl.db import conectar_delivery, conectar_dwh, conectar_viajes
from etl.transformation.limpieza import a_decimal, normalizar_cedula, normalizar_email

resultados: list[tuple[bool, str]] = []
_numero_seccion = 0


def seccion(titulo: str) -> None:
    global _numero_seccion
    _numero_seccion += 1
    print(f"\n{_numero_seccion}. {titulo}")


def comprobar(condicion: bool, descripcion: str, detalle: str = "") -> None:
    resultados.append((condicion, descripcion))
    marca = "PASA " if condicion else "FALLA"
    print(f"  [{marca}] {descripcion}" + (f"  ({detalle})" if detalle else ""))


def uno(conn, sql: str, params=None):
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()[0]


# ---------------------------------------------------------------------------
# Reconciliación origen vs. DWH
# ---------------------------------------------------------------------------
def pedidos_validos(db) -> list[dict]:
    """Pedidos que el ETL debe cargar (mismas reglas de rechazo documentadas)."""
    return [p for p in db.pedidos.find()
            if p.get("fecha_pedido") and p.get("detalles") and (p.get("total") or 0) >= 0]


def reconciliar(conn_v, db, conn_dwh) -> None:
    seccion("Reconciliación de la app de VIAJES (PostgreSQL -> fact_viaje)")
    n_src = uno(conn_v, "SELECT COUNT(*) FROM viajes")
    n_dwh = uno(conn_dwh, "SELECT COUNT(*) FROM dwh.fact_viaje WHERE sistema_origen = 'SQL_VIAJES'")
    comprobar(n_src == n_dwh, "Cantidad de viajes origen = DWH", f"{n_src} vs {n_dwh}")
    s_src = uno(conn_v, "SELECT COALESCE(SUM(monto_total), 0) FROM viajes")
    s_dwh = uno(conn_dwh, "SELECT COALESCE(SUM(monto_total), 0) FROM dwh.fact_viaje")
    comprobar(s_src == s_dwh, "Suma de monto_total origen = DWH", f"{s_src} vs {s_dwh}")
    p_src = uno(conn_v, "SELECT COALESCE(SUM(monto), 0) FROM pagos WHERE estado = 'aprobado'")
    p_dwh = uno(conn_dwh, "SELECT COALESCE(SUM(monto_pagado), 0) FROM dwh.fact_viaje")
    comprobar(p_src == p_dwh, "Suma de pagos aprobados origen = DWH (monto_pagado)", f"{p_src} vs {p_dwh}")
    c_src = uno(conn_v, "SELECT COUNT(*) FROM viajes WHERE estado = 'completado'")
    c_dwh = uno(conn_dwh, "SELECT SUM(es_completado) FROM dwh.fact_viaje")
    comprobar(c_src == c_dwh, "Viajes completados origen = DWH (estado homologado)", f"{c_src} vs {c_dwh}")

    seccion("Reconciliación de la app de DELIVERY (MongoDB -> fact_pedido / fact_detalle_pedido)")
    validos = pedidos_validos(db)
    total_docs = db.pedidos.count_documents({})
    n_dwh = uno(conn_dwh, "SELECT COUNT(*) FROM dwh.fact_pedido WHERE sistema_origen = 'MONGO_DELIVERY'")
    comprobar(len(validos) == n_dwh, "Pedidos válidos origen = DWH",
              f"{len(validos)} válidos de {total_docs} documentos vs {n_dwh}")
    ids_validos = [p["_id"] for p in validos]
    pagado_src = sum((a_decimal(x["monto"]) for x in db.pagos.find({"pedido_id": {"$in": ids_validos},
                                                                     "estado": "approved"})), Decimal("0"))
    pagado_dwh = uno(conn_dwh, "SELECT COALESCE(SUM(monto_pagado), 0) FROM dwh.fact_pedido")
    comprobar(pagado_src == pagado_dwh, "Suma de pagos aprobados origen = DWH", f"{pagado_src} vs {pagado_dwh}")
    lineas_src = sum(len(p["detalles"]) for p in validos)
    lineas_dwh = uno(conn_dwh, "SELECT COUNT(*) FROM dwh.fact_detalle_pedido")
    comprobar(lineas_src == lineas_dwh, "Líneas de detalle (arreglo embebido) origen = DWH",
              f"{lineas_src} vs {lineas_dwh}")
    unidades_src = sum(d["cantidad"] for p in validos for d in p["detalles"])
    unidades_dwh = uno(conn_dwh, "SELECT COALESCE(SUM(cantidad), 0) FROM dwh.fact_detalle_pedido")
    comprobar(unidades_src == unidades_dwh, "Unidades vendidas origen = DWH", f"{unidades_src} vs {unidades_dwh}")
    entregados_src = sum(1 for p in validos if p["estado"] == "entregado")
    entregados_dwh = uno(conn_dwh, "SELECT SUM(es_completado) FROM dwh.fact_pedido")
    comprobar(entregados_src == entregados_dwh, "Pedidos entregados origen = DWH (estado homologado)",
              f"{entregados_src} vs {entregados_dwh}")

    seccion("Integración de clientes (cédula normalizada; correo si no hay cédula)")
    with conn_v.cursor() as cur:
        cur.execute("SELECT cedula, email FROM clientes")
        viajes = cur.fetchall()
    claves_viajes = {f"CED:{normalizar_cedula(c)}" for c, _ in viajes}
    correo_a_clave = {normalizar_email(e): f"CED:{normalizar_cedula(c)}" for c, e in viajes}
    claves_delivery = set()
    for d in db.clientes.find():
        ced = normalizar_cedula(d.get("documento_identidad"))
        email = normalizar_email(d.get("correo"))
        claves_delivery.add(f"CED:{ced}" if ced else correo_a_clave.get(email, f"EMAIL:{email}"))
    esperados = len(claves_viajes | claves_delivery)
    ambos = len(claves_viajes & claves_delivery)
    n_dim = uno(conn_dwh, "SELECT COUNT(*) FROM dwh.dim_cliente WHERE cliente_key <> -1")
    n_ambos = uno(conn_dwh, "SELECT COUNT(*) FROM dwh.dim_cliente WHERE tipo_cliente = 'Ambos servicios'")
    cuentas = len(viajes) + db.clientes.count_documents({})
    comprobar(esperados == n_dim, "Clientes únicos integrados = personas distintas en ambas apps",
              f"{cuentas} cuentas -> {esperados} personas; DWH {n_dim}")
    comprobar(ambos == n_ambos, "Clientes que usan ambos servicios", f"esperados {ambos}, DWH {n_ambos}")
    n_mapa = uno(conn_dwh, "SELECT COUNT(*) FROM dwh.map_cliente_origen")
    comprobar(n_mapa == cuentas, "Cada cuenta de origen tiene trazabilidad en map_cliente_origen",
              f"{n_mapa} de {cuentas}")

    seccion("Homologación de fechas (MongoDB UTC -> hora local)")
    horas_dwh = {}
    with conn_dwh.cursor() as cur:
        cur.execute("SELECT pedido_id_origen, fecha_key, hora_key FROM dwh.fact_pedido")
        horas_dwh = {pid: (fk, hk) for pid, fk, hk in cur.fetchall()}
    errores = 0
    for p in validos:
        local = p["fecha_pedido"] + timedelta(hours=UTC_OFFSET_HORAS)
        if horas_dwh.get(str(p["_id"])) != (int(local.strftime("%Y%m%d")), local.hour):
            errores += 1
    comprobar(errores == 0, "fecha_key y hora_key de cada pedido corresponden a la hora local",
              f"{errores} diferencias")


# ---------------------------------------------------------------------------
# Calidad del DWH
# ---------------------------------------------------------------------------
def calidad_dwh(conn_dwh) -> None:
    seccion("Duplicados e integridad referencial en el DWH")
    claves_naturales = {
        "dwh.fact_viaje": "sistema_origen, viaje_id_origen",
        "dwh.fact_pedido": "sistema_origen, pedido_id_origen",
        "dwh.fact_detalle_pedido": "sistema_origen, pedido_id_origen, linea",
        "dwh.dim_cliente": "clave_integracion",
        "dwh.dim_ubicacion": "ciudad, zona",
        "dwh.dim_conductor": "conductor_id_origen",
        "dwh.dim_producto": "producto_id_origen",
    }
    for tabla, clave in claves_naturales.items():
        dup = uno(conn_dwh, f"SELECT COUNT(*) FROM (SELECT {clave} FROM {tabla} GROUP BY {clave} "
                            "HAVING COUNT(*) > 1) d")
        comprobar(dup == 0, f"Sin duplicados en {tabla}", f"{dup} claves repetidas")
    huerfanos = uno(conn_dwh, """
        SELECT COUNT(*) FROM dwh.fact_detalle_pedido d
        LEFT JOIN dwh.fact_pedido p ON p.sistema_origen = d.sistema_origen AND p.pedido_id_origen = d.pedido_id_origen
        WHERE p.pedido_key IS NULL""")
    comprobar(huerfanos == 0, "Toda línea de detalle pertenece a un pedido cargado", f"{huerfanos} huérfanas")
    desconocidos = uno(conn_dwh, """
        SELECT (SELECT COUNT(*) FROM dwh.fact_viaje  WHERE cliente_key = -1 OR ubicacion_origen_key = -1)
             + (SELECT COUNT(*) FROM dwh.fact_pedido WHERE cliente_key = -1 OR comercio_key = -1
                                                       OR ubicacion_entrega_key = -1)""")
    advertencias = uno(conn_dwh, """
        SELECT COUNT(DISTINCT id_origen) FROM etl_control.etl_rechazo
        WHERE tipo = 'ADVERTENCIA' AND entidad IN ('viajes', 'pedidos') AND motivo LIKE '%%Desconocido%%'""")
    comprobar(desconocidos == advertencias,
              "Hechos con miembro 'Desconocido' (-1) = advertencias registradas por el ETL",
              f"{desconocidos} hechos, {advertencias} advertencias")


# ---------------------------------------------------------------------------
# Idempotencia e incremental
# ---------------------------------------------------------------------------
def foto(conn_dwh) -> dict:
    """Conteos y sumas de control de las tablas del DWH."""
    consultas = {
        "fact_viaje": "SELECT COUNT(*), SUM(monto_total), SUM(monto_pagado), SUM(ingreso_plataforma) FROM dwh.fact_viaje",
        "fact_pedido": "SELECT COUNT(*), SUM(monto_total), SUM(monto_pagado), SUM(ingreso_plataforma) FROM dwh.fact_pedido",
        "fact_detalle_pedido": "SELECT COUNT(*), SUM(cantidad), SUM(monto_linea) FROM dwh.fact_detalle_pedido",
        "dim_cliente": "SELECT COUNT(*), COUNT(*) FILTER (WHERE tipo_cliente = 'Ambos servicios') FROM dwh.dim_cliente",
        "dim_ubicacion": "SELECT COUNT(*) FROM dwh.dim_ubicacion",
        "dim_producto": "SELECT COUNT(*) FROM dwh.dim_producto",
        "max_keys": "SELECT (SELECT MAX(viaje_key) FROM dwh.fact_viaje), (SELECT MAX(pedido_key) FROM dwh.fact_pedido)",
    }
    resultado = {}
    with conn_dwh.cursor() as cur:
        for nombre, sql in consultas.items():
            cur.execute(sql)
            resultado[nombre] = cur.fetchone()
    conn_dwh.rollback()
    return resultado


def idempotencia(conn_dwh) -> None:
    seccion("Idempotencia: ejecutar de nuevo el ETL COMPLETO no debe cambiar nada")
    antes = foto(conn_dwh)
    resumen = etl_main.ejecutar(completo=True)
    despues = foto(conn_dwh)
    cambios = sum(r["insertadas"] + r["actualizadas"] for r in resumen["cargadas"].values())
    comprobar(cambios == 0, "El ETL repetido no inserta ni actualiza filas", f"{cambios} cambios")
    comprobar(antes == despues, "Conteos, sumas y claves máximas idénticos antes y después")


def atomicidad(conn_dwh) -> None:
    seccion("Atomicidad: si el ETL falla a mitad de la carga, el DWH no cambia")
    antes = foto(conn_dwh)
    original = etl_main.hechos.cargar_detalles

    def falla_simulada(*_args, **_kwargs):
        raise RuntimeError("falla simulada durante la carga de fact_detalle_pedido")

    etl_main.hechos.cargar_detalles = falla_simulada  # los viajes y pedidos ya se habrán escrito
    try:
        etl_main.ejecutar(completo=True)
        fallo = False
    except RuntimeError:
        fallo = True
    finally:
        etl_main.hechos.cargar_detalles = original
    despues = foto(conn_dwh)
    estado = uno(conn_dwh, "SELECT estado FROM etl_control.etl_ejecucion ORDER BY ejecucion_id DESC LIMIT 1")
    conn_dwh.rollback()
    comprobar(fallo, "La falla se propaga y el proceso termina con error")
    comprobar(antes == despues, "Rollback total: el DWH quedó exactamente como estaba")
    comprobar(estado == "FALLIDO", "La ejecución quedó registrada como FALLIDO en la bitácora", estado)


def incremental(conn_dwh) -> None:
    seccion("Carga incremental: actividad nueva en ambas apps + ETL incremental")
    antes = foto(conn_dwh)
    subprocess.run([sys.executable, str(RAIZ_PROYECTO / "scripts" / "generate_new_activity.py"),
                    "--viajes", "10", "--pedidos", "8"], check=True, capture_output=True)
    resumen = etl_main.ejecutar(completo=False)
    despues = foto(conn_dwh)
    comprobar(resumen["modo"] == "INCREMENTAL", "La ejecución fue incremental (usa marcas de agua)")
    comprobar(resumen["extraidas"]["viajes.viajes"] < antes["fact_viaje"][0],
              "Solo se extrajeron los viajes nuevos o modificados",
              f"{resumen['extraidas']['viajes.viajes']} extraídos")
    comprobar(despues["fact_viaje"][0] >= antes["fact_viaje"][0] + 10, "Se incorporaron los viajes nuevos",
              f"{antes['fact_viaje'][0]} -> {despues['fact_viaje'][0]}")
    comprobar(despues["fact_pedido"][0] >= antes["fact_pedido"][0] + 8, "Se incorporaron los pedidos nuevos",
              f"{antes['fact_pedido'][0]} -> {despues['fact_pedido'][0]}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Pruebas de reconciliación e idempotencia del ETL")
    parser.add_argument("--con-actividad", action="store_true",
                        help="simula actividad nueva y prueba la carga incremental")
    args = parser.parse_args()

    # El log detallado del ETL (incluida la falla simulada) va a logs/validacion.log
    consola = logging.StreamHandler(sys.stdout)
    consola.setLevel(logging.CRITICAL)
    logging.getLogger().addHandler(consola)
    (RAIZ_PROYECTO / "logs").mkdir(exist_ok=True)
    archivo = logging.FileHandler(RAIZ_PROYECTO / "logs" / "validacion.log", encoding="utf-8")
    logging.getLogger().addHandler(archivo)

    seccion("Conexiones")
    conn_v = conectar_viajes()
    comprobar(True, "PostgreSQL de viajes responde")
    cliente_mongo, db = conectar_delivery()
    comprobar(True, "MongoDB de delivery responde")
    conn_dwh = conectar_dwh()
    comprobar(True, "PostgreSQL del Data Warehouse responde")
    try:
        if args.con_actividad:
            incremental(conn_dwh)
        reconciliar(conn_v, db, conn_dwh)
        calidad_dwh(conn_dwh)
        conn_dwh.rollback()
        idempotencia(conn_dwh)
        atomicidad(conn_dwh)
    finally:
        conn_v.close()
        cliente_mongo.close()
        conn_dwh.close()

    fallas = [d for ok, d in resultados if not ok]
    print("\n" + "=" * 70)
    print(f"RESULTADO: {len(resultados) - len(fallas)} de {len(resultados)} pruebas superadas")
    for d in fallas:
        print(f"  FALLA: {d}")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
