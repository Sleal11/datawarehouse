"""Servidor del panel web de MoviGo.

Usa sólo la biblioteca estándar (http.server) y los mismos módulos de conexión
del ETL, así que no agrega dependencias al proyecto.

    python dashboard/server.py            # http://127.0.0.1:8000
    python dashboard/server.py --port 8080

Endpoints de lectura (JSON, todos sobre el Data Warehouse):
    GET  /api/filtros
    GET  /api/resumen?anio=&servicio=&ciudad=
    GET  /api/clientes?anio=&servicio=&ciudad=
    GET  /api/delivery?anio=&ciudad=
    GET  /api/viajes?anio=&ciudad=
    GET  /api/etl

Acciones (para demostrar la carga incremental en vivo):
    POST /api/acciones/simular       genera actividad nueva en las bases operativas
    POST /api/acciones/etl           ejecuta el ETL ({"completo": true} para recarga completa)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import logging
import os
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from dashboard import consultas  # noqa: E402
from dashboard.consultas import Filtros  # noqa: E402
from etl.db import conectar_delivery, conectar_dwh, conectar_viajes  # noqa: E402

ESTATICOS = Path(__file__).resolve().parent / "static"
TIPOS = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml", ".ico": "image/x-icon"}

log = logging.getLogger("dashboard")
# Una sola acción de escritura a la vez (simulación o ETL)
CANDADO_ACCIONES = threading.Lock()


class ErrorPeticion(Exception):
    """Parámetro inválido en la URL: se responde 400."""


def leer_filtros(query: dict, con_servicio: bool = True) -> Filtros:
    def valor(nombre):
        v = query.get(nombre, [""])[0].strip()
        return v or None

    anio = valor("anio")
    if anio is not None:
        if not anio.isdigit() or not 1900 < int(anio) < 2200:
            raise ErrorPeticion("anio inválido")
        anio = int(anio)
    servicio = valor("servicio") if con_servicio else None
    if servicio is not None and servicio not in consultas.SERVICIOS:
        raise ErrorPeticion("servicio inválido")
    ciudad = valor("ciudad")
    if ciudad is not None and len(ciudad) > 60:
        raise ErrorPeticion("ciudad inválida")
    return Filtros(anio=anio, servicio=servicio, ciudad=ciudad)


def _cargar_simulador():
    """Importa scripts/generate_new_activity.py (no es un paquete: usa _bootstrap y catalogos)."""
    carpeta = RAIZ / "scripts"
    if str(carpeta) not in sys.path:
        sys.path.append(str(carpeta))
    ruta = carpeta / "generate_new_activity.py"
    spec = importlib.util.spec_from_file_location("generate_new_activity", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def simular_actividad(n_viajes: int = 15, n_pedidos: int = 12) -> dict:
    sim = _cargar_simulador()
    conn = conectar_viajes()
    cliente_mongo, db = conectar_delivery()
    try:
        return {"viajes": sim.actividad_viajes(conn, n_viajes),
                "delivery": sim.actividad_delivery(db, conn, n_pedidos)}
    finally:
        conn.close()
        cliente_mongo.close()


def ejecutar_etl(completo: bool) -> dict:
    from etl import main as etl_main
    return etl_main.ejecutar(completo=completo)


class Manejador(BaseHTTPRequestHandler):
    server_version = "MoviGoPanel/1.0"

    # ------------------------------------------------------------- respuestas
    def _json(self, datos, estado: HTTPStatus = HTTPStatus.OK) -> None:
        cuerpo = json.dumps(datos, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(estado)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _error(self, estado: HTTPStatus, mensaje: str) -> None:
        self._json({"error": mensaje}, estado)

    def _estatico(self, ruta: str) -> None:
        relativa = "index.html" if ruta in ("", "/") else ruta.lstrip("/")
        archivo = (ESTATICOS / relativa).resolve()
        if not archivo.is_relative_to(ESTATICOS) or not archivo.is_file():
            self._error(HTTPStatus.NOT_FOUND, "no encontrado")
            return
        cuerpo = archivo.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", TIPOS.get(archivo.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:")
        self.end_headers()
        self.wfile.write(cuerpo)

    # ---------------------------------------------------------------- lectura
    def do_GET(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        if not url.path.startswith("/api/"):
            self._estatico(url.path)
            return
        query = parse_qs(url.query)
        rutas = {
            "/api/filtros": lambda c: consultas.opciones_filtros(c),
            "/api/resumen": lambda c: consultas.resumen(c, leer_filtros(query)),
            "/api/clientes": lambda c: consultas.clientes(c, leer_filtros(query)),
            "/api/delivery": lambda c: consultas.delivery(c, leer_filtros(query, con_servicio=False)),
            "/api/viajes": lambda c: consultas.viajes(c, leer_filtros(query, con_servicio=False)),
            "/api/etl": lambda c: consultas.etl(c),
        }
        funcion = rutas.get(url.path)
        if funcion is None:
            self._error(HTTPStatus.NOT_FOUND, "endpoint desconocido")
            return
        try:
            conn = conectar_dwh()
        except Exception as exc:  # base de datos apagada o credenciales erróneas
            log.error("Sin conexión al DWH: %s", exc)
            self._error(HTTPStatus.SERVICE_UNAVAILABLE,
                        "No se pudo conectar al Data Warehouse. ¿Están levantados los contenedores?")
            return
        try:
            conn.set_session(readonly=True)
            self._json(funcion(conn))
        except ErrorPeticion as exc:
            self._error(HTTPStatus.BAD_REQUEST, str(exc))
        except Exception:
            log.exception("Error en %s", url.path)
            self._error(HTTPStatus.INTERNAL_SERVER_ERROR, "Error al consultar el Data Warehouse")
        finally:
            conn.close()

    # --------------------------------------------------------------- acciones
    def do_POST(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        if url.path not in ("/api/acciones/simular", "/api/acciones/etl"):
            self._error(HTTPStatus.NOT_FOUND, "endpoint desconocido")
            return
        # El panel y la API comparten origen; se rechazan envíos desde otros sitios
        origen = self.headers.get("Origin")
        if origen and urlparse(origen).netloc != self.headers.get("Host"):
            self._error(HTTPStatus.FORBIDDEN, "origen no permitido")
            return
        try:
            largo = min(int(self.headers.get("Content-Length") or 0), 4096)
            cuerpo = json.loads(self.rfile.read(largo) or b"{}")
        except (ValueError, json.JSONDecodeError):
            self._error(HTTPStatus.BAD_REQUEST, "cuerpo JSON inválido")
            return
        if not CANDADO_ACCIONES.acquire(blocking=False):
            self._error(HTTPStatus.CONFLICT, "Ya hay una acción en curso; espere a que termine.")
            return
        try:
            if url.path.endswith("simular"):
                resultado = simular_actividad()
            else:
                resultado = ejecutar_etl(bool(cuerpo.get("completo")))
            self._json({"ok": True, "resultado": resultado})
        except Exception as exc:
            log.exception("Acción %s fallida", url.path)
            self._json({"ok": False, "error": f"{type(exc).__name__}: {exc}"},
                       HTTPStatus.INTERNAL_SERVER_ERROR)
        finally:
            CANDADO_ACCIONES.release()

    def log_message(self, formato, *args) -> None:
        log.info("%s %s", self.address_string(), formato % args)


def main() -> int:
    parser = argparse.ArgumentParser(description="Panel web del Data Warehouse MoviGo")
    parser.add_argument("--host", default=os.getenv("DASHBOARD_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("DASHBOARD_PORT", "8000")))
    args = parser.parse_args()
    # Logger propio (sin tocar el raíz): así el ETL lanzado desde el panel
    # configura su bitácora en logs/etl_AAAAMMDD.log igual que desde la consola.
    manejador = logging.StreamHandler(sys.stdout)
    manejador.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%H:%M:%S"))
    log.addHandler(manejador)
    log.setLevel(logging.INFO)
    log.propagate = False
    servidor = ThreadingHTTPServer((args.host, args.port), Manejador)
    print(f"Panel MoviGo disponible en http://{args.host}:{args.port}  (Ctrl+C para detener)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
