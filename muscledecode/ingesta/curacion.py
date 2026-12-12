"""Reglas de curación de series (§1.2). Cada regla es una función pura y pequeña."""

import numpy as np

from muscledecode.contrato import Descartada

# Decisiones técnicas propias, sin calibrar (ver docs/DECISIONES.md)
MIN_COSENO_AXIAL = 0.8      # |normal · z| ≥ 0,8: admite series oblicuas hasta ~37° (contracturas)
MIN_CORTES = 5
MIN_SOLAPE_DUPLICADO = 0.8  # fracción de la serie más corta que cubre la otra
TI_SUPRESION_MS = (80.0, 300.0)                     # tiempo de inversión típico de STIR/TIRM
NOMBRES_SUPRESION = ("TIRM", "STIR", "SPAIR", "SPIR", "FATSAT", "FAT SAT")


def es_axial(orientacion):
    normal = np.cross(orientacion[:3], orientacion[3:])
    return abs(normal[2]) / np.linalg.norm(normal) >= MIN_COSENO_AXIAL


def cortes_suficientes(n_cortes):
    return n_cortes >= MIN_CORTES


def suprime_grasa(descripcion, tiempo_inversion_ms):
    """Secuencia con la grasa anulada: no es una T1 y no sirve para estimar grasa."""
    nombre = descripcion.upper().replace("_", " ").replace("-", " ")
    por_nombre = any(n in nombre for n in NOMBRES_SUPRESION)
    por_ti = tiempo_inversion_ms is not None and TI_SUPRESION_MS[0] <= tiempo_inversion_ms <= TI_SUPRESION_MS[1]
    return por_nombre or por_ti


def solape(rango_a, rango_b):
    """Fracción de la serie más corta que queda dentro de la otra (0–1)."""
    comun = min(rango_a[1], rango_b[1]) - max(rango_a[0], rango_b[0])
    corta = min(rango_a[1] - rango_a[0], rango_b[1] - rango_b[0])
    return max(comun, 0.0) / corta if corta > 0 else 0.0


def _motivo_descarte(serie):
    if serie.modalidad != "MR":
        return "no es una RM"
    if not es_axial(serie.orientacion):
        return "no es axial"
    if not cortes_suficientes(len(serie.cortes)):
        return f"menos de {MIN_CORTES} cortes"
    if suprime_grasa(serie.descripcion, serie.tiempo_inversion):
        return "secuencia con supresión grasa (no es T1)"
    return None


def seleccionar(series):
    """Aplica las reglas. Entre duplicadas (misma estación y zona) se queda la de píxel más fino."""
    validas, descartadas = [], []
    for s in series:
        motivo = _motivo_descarte(s)
        if motivo:
            descartadas.append(Descartada(s.descripcion, motivo))
        else:
            validas.append(s)

    elegidas = []
    for s in sorted(validas, key=lambda s: (s.pixel_mm, -len(s.cortes))):
        original = next((e for e in elegidas
                         if e.marco == s.marco and solape(e.rango_z, s.rango_z) >= MIN_SOLAPE_DUPLICADO), None)
        if original:
            descartadas.append(Descartada(s.descripcion, f"duplicada de «{original.descripcion}»"))
        else:
            elegidas.append(s)
    elegidas.sort(key=lambda s: -s.rango_z[1])     # de la cabeza a los pies
    return elegidas, descartadas
