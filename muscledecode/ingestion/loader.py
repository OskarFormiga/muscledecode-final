"""Load a series into memory, sorted by physical position (§1.3)."""

import numpy as np
import SimpleITK as sitk

from muscledecode.contract import Volume

GAP_FACTOR = 1.5   # a step larger than 1.5 × the median spacing means missing slices


def load(series):
    """Series → float32 Volume. Sorted by ImagePositionPatient, not by InstanceNumber."""
    slices = sorted(series.slices, key=lambda s: float(s.position @ series.normal))
    reader = sitk.ImageSeriesReader()
    reader.SetImageIO("GDCMImageIO")
    reader.SetOutputPixelType(sitk.sitkFloat32)
    reader.SetFileNames([str(s.path) for s in slices])
    try:
        image = reader.Execute()
    except RuntimeError:
        raise RuntimeError(f"could not load series '{series.description}'") from None   # no paths

    z = np.array([float(s.position @ series.normal) for s in slices])
    steps = np.diff(z)
    warnings = ("missing slices: gaps in z",) if steps.size and steps.max() > GAP_FACTOR * np.median(steps) else ()
    return Volume(
        data=sitk.GetArrayFromImage(image),
        spacing_mm=image.GetSpacing(),
        origin_mm=image.GetOrigin(),
        direction=image.GetDirection(),
        description=series.description,
        warnings=warnings,
    )
