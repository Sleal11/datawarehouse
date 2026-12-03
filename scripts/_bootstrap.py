"""Permite ejecutar los scripts como `python scripts/<script>.py` desde la raíz
del proyecto: agrega la raíz al sys.path para poder importar el paquete `etl`."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
