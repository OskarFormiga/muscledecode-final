"""El único caso sintético de toda la pipeline: un muslo esquemático en T1, escrito como DICOM.

Corte axial (de fuera a dentro): grasa subcutánea brillante, músculo oscuro, un sector de músculo
infiltrado (brillo intermedio) y el fémur (cortical negra, médula brillante). Los bloques siguientes
reutilizan este mismo caso.
"""

import numpy as np
import SimpleITK as sitk

FORMA = (8, 64, 64)                 # (z, y, x)
SPACING_MM = (0.8, 0.8, 6.0)        # (x, y, z)
ORIGEN_MM = (-25.6, -25.6, -400.0)
GRASA, MUSCULO, INFILTRADO, CORTICAL, MEDULA = 1000, 300, 650, 30, 900


def volumen():
    """Intensidades del caso, ejes (z, y, x)."""
    y, x = np.mgrid[:FORMA[1], :FORMA[2]] - (FORMA[1] - 1) / 2
    r = np.hypot(x, y)
    corte = np.zeros(FORMA[1:], np.int16)
    corte[r < 30] = GRASA
    corte[r < 25] = MUSCULO
    corte[(r < 25) & (x > 6) & (y > 6)] = INFILTRADO
    corte[r < 7] = CORTICAL
    corte[r < 4] = MEDULA
    return np.repeat(corte[None], FORMA[0], axis=0)


def escribir_dicom(carpeta, descripcion="t1_tse_ax"):
    """Una serie axial, un fichero por corte. Nombres desordenados e InstanceNumber al revés,
    para comprobar que la carga ordena por posición física."""
    img = sitk.GetImageFromArray(volumen())
    img.SetSpacing(SPACING_MM)
    img.SetOrigin(ORIGEN_MM)
    escritor = sitk.ImageFileWriter()
    escritor.KeepOriginalImageUIDOn()
    comunes = {
        "0008|0016": "1.2.840.10008.5.1.4.1.1.4",   # MR Image Storage
        "0008|0060": "MR",
        "0008|103e": descripcion,
        "0020|000e": "1.2.826.0.1.3680043.2.1125.1",
        "0020|0052": "1.2.826.0.1.3680043.2.1125.2",
        "0020|0037": "1\\0\\0\\0\\1\\0",
        "0018|0050": str(SPACING_MM[2]),
    }
    n = FORMA[0]
    for i, nombre in zip(range(n), np.random.default_rng(0).permutation(n)):
        corte = img[:, :, i]
        for clave, valor in comunes.items():
            corte.SetMetaData(clave, valor)
        corte.SetMetaData("0020|0032", "\\".join(f"{v:g}" for v in img.TransformIndexToPhysicalPoint((0, 0, i))))
        corte.SetMetaData("0020|0013", str(n - i))
        corte.SetMetaData("0008|0018", f"1.2.826.0.1.3680043.2.1125.3.{i}")
        escritor.SetFileName(str(carpeta / f"img{nombre:03d}.dcm"))
        escritor.Execute(corte)
    return carpeta
