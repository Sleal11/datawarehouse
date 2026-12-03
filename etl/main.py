"""Proceso ETL automático de MoviGo.

    python -m etl.main               # incremental: solo lo nuevo o modificado
    python -m etl.main --completo    # reprocesa todo el histórico (también idempotente)

Etapas:
  1. EXTRACCIÓN     SQL (viajes) y MongoDB (delivery), usando marcas de agua.
  2. TRANSFORMACIÓN limpieza, homologación e integración de clientes y ubicaciones.
  3. CARGA          UPSERT de dimensiones y luego de hechos, en UNA transacción:
                    si algo falla no se guarda nada y el DWH queda como estaba.
Cada ejecución queda registrada en etl_control.etl_ejecucion.
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from datetime import datetime
from pathlib import Path

if __package__ in (None, ""):  # permite también: python etl/main.py
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from etl.config import LOG_LEVEL, RAIZ_PROYECTO  # noqa: E402
from etl.db import conectar_delivery, conectar_dwh, conectar_viajes  # noqa: E402
from etl.extraction import mongo_delivery, sql_viajes  # noqa: E402
from etl.loading import control, dimensiones, hechos  # noqa: E402
from etl.transformation import clientes as tr_clientes  # noqa: E402
from etl.transformation import delivery as tr_delivery  # noqa: E402
from etl.transformation import viajes as tr_viajes  # noqa: E402
from etl.transformation.homologacion import CatalogoUbicaciones  # noqa: E402
from etl.transformation.incidencias import Incidencias  # noqa: E402

log = logging.getLogger("etl")
MARCA_INICIAL = datetime(1900, 1, 1)
ENTIDADES_MARCA = ("viajes.clientes", "viajes.conductores", "viajes.vehiculos", "viajes.viajes", "viajes.pagos",
                   "delivery.clientes", "delivery.productos", "delivery.repartidores", "delivery.pedidos",
                   "delivery.pagos", "delivery.entregas")


def configurar_log() -> None:
    carpeta = RAIZ_PROYECTO / "logs"
    carpeta.mkdir(exist_ok=True)
    formato = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S")
    raiz = logging.getLogger()
    raiz.setLevel(LOG_LEVEL)
    if not raiz.handlers:
        consola = logging.StreamHandler(sys.stdout)
        consola.setFormatter(formato)
        archivo = logging.FileHandler(carpeta / f"etl_{datetime.now():%Y%m%d}.log", encoding="utf-8")
        archivo.setFormatter(formato)
        raiz.addHandler(consola)
        raiz.addHandler(archivo)


def ejecutar(completo: bool = False) -> dict:
    """Ejecuta el ETL de punta a punta y devuelve un resumen de la ejecución."""
    configurar_log()
    inicio = time.perf_counter()
    conn_dwh = conectar_dwh()
    marcas_guardadas = {} if completo else control.leer_marcas(conn_dwh)
    modo = "COMPLETO" if completo or not marcas_guardadas else "INCREMENTAL"
    ejecucion_id = control.iniciar_ejecucion(conn_dwh, modo)
    log.info("=== ETL MoviGo - ejecución #%d (modo %s) ===", ejecucion_id, modo)

    # Con modo completo no hay filtros; en incremental, una entidad sin marca se lee desde el inicio
    marcas = {} if modo == "COMPLETO" else {e: marcas_guardadas.get(e, MARCA_INICIAL) for e in ENTIDADES_MARCA}
    extraidas, cargadas = {}, {}
    inc = Incidencias()
    conn_viajes = cliente_mongo = None
    try:
        # ------------------------------------------------------------ 1. EXTRACCIÓN
        log.info("[1/3] EXTRACCIÓN")
        conn_viajes = conectar_viajes()
        datos_v = sql_viajes.extraer_todo(conn_viajes, marcas)
        cliente_mongo, db_delivery = conectar_delivery()
        datos_d = mongo_delivery.extraer_todo(db_delivery, marcas)
        extraidas = {f"viajes.{k}": len(v) for k, v in datos_v.items()}
        extraidas.update({f"delivery.{k}": len(v) for k, v in datos_d.items() if not k.startswith("_")})

        # ------------------------------------------------------------ 2. TRANSFORMACIÓN
        log.info("[2/3] TRANSFORMACIÓN Y HOMOLOGACIÓN")
        cur = conn_dwh.cursor()
        catalogo = CatalogoUbicaciones()
        for u in datos_v["ubicaciones"]:  # catálogo maestro de zonas (app de viajes)
            catalogo.registrar(u["ciudad"], u["zona"], u["estado"], u["latitud"], u["longitud"], "SQL_VIAJES")
        dimensiones.leer_ubicaciones_existentes(cur, catalogo)

        clientes = (tr_clientes.desde_viajes(datos_v["clientes"], catalogo, inc)
                    + tr_clientes.desde_delivery(datos_d["clientes"], catalogo, inc))
        conductores = tr_viajes.dim_conductores(datos_v["conductores"])
        vehiculos = tr_viajes.dim_vehiculos(datos_v["vehiculos"])
        tarifas = tr_viajes.dim_tarifas(datos_v["tarifas"])
        comercios = tr_delivery.dim_comercios(datos_d["comercios"], catalogo)
        productos = tr_delivery.dim_productos(datos_d["productos"], datos_d["comercios"])
        repartidores = tr_delivery.dim_repartidores(datos_d["repartidores"])
        f_viajes = tr_viajes.hechos_viajes(datos_v["viajes"], catalogo, inc)
        f_pedidos, f_detalles = tr_delivery.hechos_pedidos(datos_d["pedidos"], datos_d["pagos"],
                                                           datos_d["entregas"], datos_d["comercios"], catalogo, inc)
        log.info("  %d clientes, %d viajes, %d pedidos, %d líneas de pedido transformados",
                 len(clientes), len(f_viajes), len(f_pedidos), len(f_detalles))

        # ------------------------------------------------------------ 3. CARGA
        log.info("[3/3] CARGA EN EL DATA WAREHOUSE")
        mapas = {"metodo_pago": dimensiones.mapa_metodos_pago(cur)}
        mapas["ubicacion"], cargadas["dim_ubicacion"] = dimensiones.cargar_ubicaciones(cur, catalogo)
        mapas["cliente"], cargadas["dim_cliente"] = dimensiones.cargar_clientes(cur, clientes)
        for nombre, tabla, col_origen, col_key, filas in (
                ("conductor", "dim_conductor", "conductor_id_origen", "conductor_key", conductores),
                ("vehiculo", "dim_vehiculo", "vehiculo_id_origen", "vehiculo_key", vehiculos),
                ("tarifa", "dim_tarifa", "tarifa_id_origen", "tarifa_key", tarifas),
                ("comercio", "dim_comercio", "comercio_id_origen", "comercio_key", comercios),
                ("producto", "dim_producto", "producto_id_origen", "producto_key", productos),
                ("repartidor", "dim_repartidor", "repartidor_id_origen", "repartidor_key", repartidores)):
            mapas[nombre], cargadas[tabla] = dimensiones.cargar_simple(cur, tabla, col_origen, col_key, filas)

        hechos.asegurar_fechas(cur, f_viajes + f_pedidos)
        cargadas["fact_viaje"] = hechos.cargar_viajes(cur, f_viajes, mapas, ejecucion_id, inc)
        cargadas["fact_pedido"] = hechos.cargar_pedidos(cur, f_pedidos, mapas, ejecucion_id, inc)
        cargadas["fact_detalle_pedido"] = hechos.cargar_detalles(cur, f_detalles, mapas, ejecucion_id, inc)

        control.guardar_incidencias(cur, ejecucion_id, inc)
        nuevas = {**sql_viajes.nuevas_marcas(datos_v), **mongo_delivery.nuevas_marcas(datos_d)}
        control.guardar_marcas(cur, nuevas, ejecucion_id)
        conn_dwh.commit()  # <- todo o nada
        cur.close()

        for tabla, r in cargadas.items():
            log.info("  %-22s insertadas: %6d  actualizadas: %6d%s", tabla, r["insertadas"], r["actualizadas"],
                     f"  eliminadas: {r['eliminadas']}" if r.get("eliminadas") else "")
        mensaje = (f"{inc.contar('RECHAZO')} rechazos, {inc.contar('ADVERTENCIA')} advertencias, "
                   f"{time.perf_counter() - inicio:.1f} s")
        control.finalizar_ejecucion(conn_dwh, ejecucion_id, "EXITOSO", extraidas, cargadas, mensaje)
        log.info("=== ETL #%d finalizado con ÉXITO: %s ===", ejecucion_id, mensaje)
        return {"ejecucion_id": ejecucion_id, "modo": modo, "extraidas": extraidas, "cargadas": cargadas,
                "rechazos": inc.contar("RECHAZO"), "advertencias": inc.contar("ADVERTENCIA")}
    except Exception as exc:
        conn_dwh.rollback()
        control.finalizar_ejecucion(conn_dwh, ejecucion_id, "FALLIDO", extraidas, None, f"{type(exc).__name__}: {exc}")
        log.exception("=== ETL #%d FALLIDO; no se guardó ningún cambio en el DWH ===", ejecucion_id)
        raise
    finally:
        if conn_viajes is not None:
            conn_viajes.close()
        if cliente_mongo is not None:
            cliente_mongo.close()
        conn_dwh.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="ETL MoviGo: viajes (SQL) + delivery (MongoDB) -> Data Warehouse")
    parser.add_argument("--completo", action="store_true",
                        help="ignora las marcas de agua y reprocesa todos los datos de origen")
    args = parser.parse_args()
    try:
        ejecutar(completo=args.completo)
    except Exception:  # noqa: BLE001 - el detalle ya quedó en el log
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
