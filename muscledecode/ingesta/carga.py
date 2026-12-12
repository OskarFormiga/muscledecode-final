"""Carga una serie en memoria, ordenada por posición física (§1.3)."""

import numpy as np
import SimpleITK as sitk

from muscledecode.contrato import Volumen

FACTOR_HUECO = 1.5   # un salto mayor que 1,5 × el espaciado mediano indica cortes que faltan


def cargar(serie):
    """Serie → Volumen float32. Ordena por ImagePositionPatient, no por InstanceNumber."""
    cortes = sorted(serie.cortes, key=lambda c: float(c.posicion @ serie.normal))
    lector = sitk.ImageSeriesReader()
    lector.SetImageIO("GDCMImageIO")
    lector.SetOutputPixelType(sitk.sitkFloat32)
    lector.SetFileNames([str(c.ruta) for c in cortes])
    try:
        imagen = lector.Execute()
    except RuntimeError:
        raise RuntimeError(f"no se pudo cargar la serie «{serie.descripcion}»") from None   # sin rutas

    z = np.array([float(c.posicion @ serie.normal) for c in cortes])
    pasos = np.diff(z)
    avisos = ("faltan cortes: hay saltos en z",) if pasos.size and pasos.max() > FACTOR_HUECO * np.median(pasos) else ()
    return Volumen(
        datos=sitk.GetArrayFromImage(imagen),
        spacing_mm=imagen.GetSpacing(),
        origen_mm=imagen.GetOrigin(),
        direccion=imagen.GetDirection(),
        descripcion=serie.descripcion,
        avisos=avisos,
    )
