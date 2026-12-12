"""§3.2 steps 1–3: bias correction and fat % per pixel estimated from T1."""

import numpy as np
import SimpleITK as sitk
from scipy import ndimage

from muscledecode.imaging import body_mask
from muscledecode.labels import is_lower_limb_muscle

RING_PX = (2, 6)            # subcutaneous ring: 2–6 px under the skin
MIN_RING_PX = 50
MUSCLE_PERCENTILE = 10      # 0 % fat = the patient's own clean muscle


def n4_correct(volume):
    """Remove the coil shading (N4), estimated on a 4× reduced copy. Returns (z, y, x) float32."""
    image = sitk.GetImageFromArray(volume.data.astype(np.float32))
    image.SetSpacing(volume.spacing_mm)
    mask = sitk.OtsuThreshold(image, 0, 1, 200)
    n4 = sitk.N4BiasFieldCorrectionImageFilter()
    n4.SetMaximumNumberOfIterations([20, 20, 20])
    n4.Execute(sitk.Shrink(image, [4, 4, 1]), sitk.Shrink(mask, [4, 4, 1]))
    bias = sitk.Exp(n4.GetLogBiasFieldAsImage(image))
    return sitk.GetArrayFromImage(image / bias).astype(np.float32)


def subcutaneous_fat(image2d, labels2d):
    """100 % fat reference of one slice: median of the unlabelled ring under the skin (None if too small)."""
    body = body_mask(image2d)
    depth = ndimage.distance_transform_edt(body)
    ring = body & (depth >= RING_PX[0]) & (depth <= RING_PX[1]) & (labels2d == 0)
    return float(np.median(image2d[ring])) if ring.sum() >= MIN_RING_PX else None


def fat_map(image, labels3d):
    """Fat fraction 0–1 per pixel, linear between clean muscle (p10) and subcutaneous fat (per slice)."""
    muscle = np.isin(labels3d, [v for v in np.unique(labels3d) if is_lower_limb_muscle(int(v))])
    if not muscle.any():
        return None
    clean_muscle = float(np.percentile(image[muscle], MUSCLE_PERCENTILE))
    fat = np.array([subcutaneous_fat(image[z], labels3d[z]) for z in range(len(image))], dtype=float)
    if np.isnan(fat).all():
        return None
    fat = np.where(np.isnan(fat), np.nanmedian(fat), fat)
    span = np.maximum(fat - clean_muscle, 1e-3)[:, None, None]
    return np.clip((image - clean_muscle) / span, 0, 1).astype(np.float32)
