"""Ejecuta las consultas analíticas de sql/analytical_queries contra el Data Warehouse
y muestra los resultados como tablas.

    python scripts/run_queries.py                 # todas las consultas
    python scripts/run_queries.py 01 07 08        # solo algunas (por número o parte del nombre)
    python scripts/run_queries.py --markdown      # salida en tablas Markdown
    python scripts/run_queries.py --listar        # lista las consultas disponibles
"""
from __future__ import annotations

import argparse
import sys
from decimal import Decimal

import _bootstrap  # noqa: F401

from etl.config import RAIZ_PROYECTO
from etl.db import conectar_dwh

CARPETA = RAIZ_PROYECTO / "sql" / "analytical_queries"


def pregunta(sql: str) -> str:
    for linea in sql.splitlines():
        if linea.startswith("-- Pregunta:"):
            return linea.removeprefix("-- Pregunta:").strip()
    return ""


SIN_SEPARADOR = ("anio", "_key", "_id", "trimestre", "mes")


def formatear(valor, columna: str = "") -> str:
    if valor is None:
        return ""
    if any(s in columna for s in SIN_SEPARADOR):
        return str(valor)
    if isinstance(valor, (Decimal, int)) and not isinstance(valor, bool):
        return f"{valor:,}"
    return str(valor)


def tabla_texto(columnas, filas) -> str:
    celdas = [[formatear(v, columnas[i]) for i, v in enumerate(f)] for f in filas]
    anchos = [max([len(c)] + [len(f[i]) for f in celdas]) for i, c in enumerate(columnas)]
    numericas = [bool(filas) and all(isinstance(f[i], (int, float, Decimal)) or f[i] is None for f in filas)
                 for i in range(len(columnas))]

    def linea(valores):
        return " | ".join(v.rjust(anchos[i]) if numericas[i] else v.ljust(anchos[i]) for i, v in enumerate(valores))

    separador = "-+-".join("-" * a for a in anchos)
    return "\n".join([linea(columnas), separador] + [linea(f) for f in celdas])


def tabla_markdown(columnas, filas) -> str:
    celdas = [[formatear(v, columnas[i]) for i, v in enumerate(f)] for f in filas]
    alineacion = ["---:" if all(isinstance(f[i], (int, float, Decimal)) or f[i] is None for f in filas) else "---"
                  for i in range(len(columnas))]
    lineas = ["| " + " | ".join(columnas) + " |", "| " + " | ".join(alineacion) + " |"]
    lineas += ["| " + " | ".join(f) + " |" for f in celdas]
    return "\n".join(lineas)


def main() -> int:
    parser = argparse.ArgumentParser(description="Consultas analíticas del Data Warehouse MoviGo")
    parser.add_argument("filtros", nargs="*", help="números o partes del nombre de las consultas")
    parser.add_argument("--markdown", action="store_true", help="imprime tablas en formato Markdown")
    parser.add_argument("--listar", action="store_true", help="solo lista las consultas disponibles")
    args = parser.parse_args()

    archivos = sorted(CARPETA.glob("*.sql"))
    if args.filtros:
        archivos = [a for a in archivos if any(f in a.name for f in args.filtros)]
    if args.listar:
        for a in archivos:
            print(f"{a.name:<38} {pregunta(a.read_text(encoding='utf-8'))}")
        return 0
    if not archivos:
        print("No hay consultas que coincidan con el filtro.", file=sys.stderr)
        return 1

    conn = conectar_dwh()
    try:
        for archivo in archivos:
            sql = archivo.read_text(encoding="utf-8")
            with conn.cursor() as cur:
                cur.execute(sql)
                columnas = [d.name for d in cur.description]
                filas = cur.fetchall()
            conn.rollback()  # solo lectura
            if args.markdown:
                print(f"### {archivo.stem}\n\n**{pregunta(sql)}**\n")
                print(tabla_markdown(columnas, filas))
                print()
            else:
                print("=" * 100)
                print(f"{archivo.name}\n{pregunta(sql)}")
                print("=" * 100)
                print(tabla_texto(columnas, filas))
                print(f"({len(filas)} filas)\n")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
