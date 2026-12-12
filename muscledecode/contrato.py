"""Objetos que pasan de un bloque a otro, siempre en memoria (descripcion_tecnica_v2.md)."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Volumen:
    """Una serie axial T1 cargada. Sale de la ingesta (§1) y entra en la segmentación (§2)."""

    datos: np.ndarray            # intensidades float32, ejes (z, y, x)
    spacing_mm: tuple            # (x, y, z)
    origen_mm: tuple             # posición del primer vóxel, en coordenadas del paciente (LPS)
    direccion: tuple             # matriz 3×3 de cosenos directores, aplanada
    descripcion: str             # SeriesDescription
    avisos: tuple = ()


@dataclass(frozen=True)
class Descartada:
    """Serie que la curación no deja pasar, con el motivo."""

    descripcion: str
    motivo: str
