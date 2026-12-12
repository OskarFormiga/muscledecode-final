"""Lee solo las cabeceras DICOM necesarias y agrupa los cortes por serie."""

import os
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import SimpleITK as sitk

# Lista blanca: solo se leen estas etiquetas. Nada que identifique al paciente.
UID_SERIE = "0020|000e"
UID_MARCO = "0020|0052"        # FrameOfReferenceUID: misma estación = mismo sistema de coordenadas
DESCRIPCION = "0008|103e"
MODALIDAD = "0008|0060"
ORIENTACION = "0020|0037"
POSICION = "0020|0032"
TAMANO_PIXEL = "0028|0030"
TIEMPO_INVERSION = "0018|0082"


@dataclass(frozen=True)
class Corte:
    ruta: Path
    posicion: np.ndarray       # ImagePositionPatient (mm)


@dataclass
class Serie:
    descripcion: str
    modalidad: str
    marco: str
    orientacion: np.ndarray    # ImageOrientationPatient: 6 cosenos (fila, columna)
    pixel_mm: float
    tiempo_inversion: float | None
    cortes: list

    @property
    def normal(self):
        return np.cross(self.orientacion[:3], self.orientacion[3:])

    @property
    def rango_z(self):
        """Extensión de la serie a lo largo de su normal (mm)."""
        z = [float(c.posicion @ self.normal) for c in self.cortes]
        return min(z), max(z)


def _numeros(texto):
    return np.array([float(v) for v in texto.split("\\")]) if texto else None


def _cabecera(ruta):
    """Etiquetas de la lista blanca, o None si el fichero no es un corte DICOM con geometría."""
    lector = sitk.ImageFileReader()
    lector.SetImageIO("GDCMImageIO")
    lector.SetFileName(str(ruta))
    try:
        lector.ReadImageInformation()
    except RuntimeError:
        return None
    leer = lambda clave: lector.GetMetaData(clave).strip() if lector.HasMetaDataKey(clave) else ""
    if not (leer(UID_SERIE) and leer(ORIENTACION) and leer(POSICION)):
        return None
    return {clave: leer(clave) for clave in
            (UID_SERIE, UID_MARCO, DESCRIPCION, MODALIDAD, ORIENTACION, POSICION, TAMANO_PIXEL, TIEMPO_INVERSION)}


def leer_series(carpeta):
    """Recorre la carpeta y devuelve una Serie por SeriesInstanceUID."""
    carpeta = Path(carpeta)
    if not carpeta.is_dir():
        raise FileNotFoundError("la carpeta de entrada no existe")   # sin la ruta: puede llevar el nombre
    grupos = defaultdict(list)
    for raiz, _, ficheros in os.walk(carpeta):
        for nombre in ficheros:
            ruta = Path(raiz) / nombre
            cab = _cabecera(ruta)
            if cab:
                grupos[cab[UID_SERIE]].append((ruta, cab))

    series = []
    for cortes in grupos.values():
        cab = cortes[0][1]
        pixel = _numeros(cab[TAMANO_PIXEL])
        ti = cab[TIEMPO_INVERSION]
        series.append(Serie(
            descripcion=cab[DESCRIPCION],
            modalidad=cab[MODALIDAD],
            marco=cab[UID_MARCO],
            orientacion=_numeros(cab[ORIENTACION]),
            pixel_mm=float(pixel[0]) if pixel is not None else float("nan"),
            tiempo_inversion=float(ti) if ti else None,
            cortes=[Corte(ruta, _numeros(c[POSICION])) for ruta, c in cortes],
        ))
    return series
