"""§1 Ingesta: carpeta DICOM → volúmenes axiales T1 en memoria."""

from muscledecode.ingesta.carga import cargar
from muscledecode.ingesta.curacion import seleccionar
from muscledecode.ingesta.lectura import leer_series


def ingerir(carpeta):
    """Devuelve (volúmenes, descartadas). No escribe nada en disco."""
    series, descartadas = seleccionar(leer_series(carpeta))
    return [cargar(s) for s in series], descartadas
