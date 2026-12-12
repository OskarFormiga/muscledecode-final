import numpy as np
import pytest

from muscledecode.ingesta import curacion, ingerir
from tests import sintetico


def test_caso_sintetico_sale_como_un_volumen_identico(caso_dicom):
    volumenes, descartadas = ingerir(caso_dicom)
    assert descartadas == []
    [v] = volumenes
    assert v.datos.dtype == np.float32
    np.testing.assert_array_equal(v.datos, sintetico.volumen())   # mismo orden aunque los ficheros no lo estén
    np.testing.assert_allclose(v.spacing_mm, sintetico.SPACING_MM)
    np.testing.assert_allclose(v.origen_mm, sintetico.ORIGEN_MM)


@pytest.mark.parametrize("orientacion, axial", [
    ((1, 0, 0, 0, 1, 0), True),
    ((1, 0, 0, 0, np.cos(0.35), np.sin(0.35)), True),     # oblicua 20°
    ((1, 0, 0, 0, 0, -1), False),                          # coronal
])
def test_es_axial(orientacion, axial):
    assert curacion.es_axial(np.array(orientacion, float)) == axial


def test_reglas_de_curacion():
    assert curacion.suprime_grasa("t1_tirm_tra", None)
    assert curacion.suprime_grasa("t1 ax", 150.0)
    assert not curacion.suprime_grasa("t1_tse_ax", None)
    assert not curacion.cortes_suficientes(4)
    assert curacion.solape((0, 100), (10, 90)) == 1.0
    assert curacion.solape((0, 100), (200, 300)) == 0.0
