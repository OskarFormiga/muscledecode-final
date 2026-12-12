"""§3.2 steps 4–6: fat per muscle and Mercuri grade."""

import numpy as np
from scipy import ndimage

THRESHOLDS = (0.10, 0.30, 0.60, 0.90)   # 30/60 from the literature, 10/90 our documented decision
STABILITY = 0.10
MIN_ERODED_PX = 5


def grade(fat_fraction, factor=1.0):
    """Mercuri 0–4 (0 = normal)."""
    return sum(fat_fraction >= t * factor for t in THRESHOLDS)


def is_stable(fat_fraction):
    """True if the grade does not change when the thresholds move ±10 %."""
    return grade(fat_fraction, 1 - STABILITY) == grade(fat_fraction) == grade(fat_fraction, 1 + STABILITY)


def central_half(items):
    """Middle half of an ordered list (all of it if shorter than 4)."""
    n = len(items)
    return items[n // 4: n - n // 4] if n >= 4 else items


def eroded(mask2d):
    """The muscle without its 1 px border (unchanged if it would almost vanish)."""
    inner = ndimage.binary_erosion(mask2d)
    return inner if inner.sum() >= MIN_ERODED_PX else mask2d


def muscle_fat(samples):
    """Pixel-weighted mean fat fraction of [(fat2d, mask2d), ...] taken from the central half of slices."""
    values = [fat[eroded(mask)] for fat, mask in samples]
    pixels = np.concatenate(values)
    return float(pixels.mean()) if pixels.size else None
