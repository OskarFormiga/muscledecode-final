"""The single synthetic case for the whole pipeline: a schematic thigh in T1, written as DICOM.

Axial slice (outside in): bright subcutaneous fat, dark muscle, one sector of fat-infiltrated
muscle (intermediate signal) and the femur (black cortex, bright marrow). Later blocks reuse
this same case.
"""

import numpy as np
import SimpleITK as sitk

SHAPE = (8, 64, 64)                 # (z, y, x)
SPACING_MM = (0.8, 0.8, 6.0)        # (x, y, z)
ORIGIN_MM = (-25.6, -25.6, -400.0)
FAT, MUSCLE, INFILTRATED, CORTEX, MARROW = 1000, 300, 650, 30, 900


def volume():
    """Case intensities, axes (z, y, x)."""
    y, x = np.mgrid[:SHAPE[1], :SHAPE[2]] - (SHAPE[1] - 1) / 2
    r = np.hypot(x, y)
    image = np.zeros(SHAPE[1:], np.int16)
    image[r < 30] = FAT
    image[r < 25] = MUSCLE
    image[(r < 25) & (x > 6) & (y > 6)] = INFILTRATED
    image[r < 7] = CORTEX
    image[r < 4] = MARROW
    return np.repeat(image[None], SHAPE[0], axis=0)


def write_dicom(folder, description="t1_tse_ax"):
    """One axial series, one file per slice. Shuffled file names and reversed InstanceNumber,
    to check that loading sorts by physical position."""
    img = sitk.GetImageFromArray(volume())
    img.SetSpacing(SPACING_MM)
    img.SetOrigin(ORIGIN_MM)
    writer = sitk.ImageFileWriter()
    writer.KeepOriginalImageUIDOn()
    common = {
        "0008|0016": "1.2.840.10008.5.1.4.1.1.4",   # MR Image Storage
        "0008|0060": "MR",
        "0008|103e": description,
        "0020|000e": "1.2.826.0.1.3680043.2.1125.1",
        "0020|0052": "1.2.826.0.1.3680043.2.1125.2",
        "0020|0037": "1\\0\\0\\0\\1\\0",
        "0018|0050": str(SPACING_MM[2]),
    }
    n = SHAPE[0]
    for i, name in zip(range(n), np.random.default_rng(0).permutation(n)):
        slice_ = img[:, :, i]
        for key, value in common.items():
            slice_.SetMetaData(key, value)
        slice_.SetMetaData("0020|0032", "\\".join(f"{v:g}" for v in img.TransformIndexToPhysicalPoint((0, 0, i))))
        slice_.SetMetaData("0020|0013", str(n - i))
        slice_.SetMetaData("0008|0018", f"1.2.826.0.1.3680043.2.1125.3.{i}")
        writer.SetFileName(str(folder / f"img{name:03d}.dcm"))
        writer.Execute(slice_)
    return folder
