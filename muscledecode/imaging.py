"""Small image helpers shared by several blocks."""

import numpy as np
from scipy import ndimage

BODY_THRESHOLD = 0.12       # fraction of the slice's 99th percentile that separates body from background


def body_mask(image2d):
    """Pixels inside the body on one axial slice (background noise excluded)."""
    positive = image2d[image2d > 0]
    if not positive.size:
        return np.zeros(image2d.shape, bool)
    body = ndimage.binary_opening(image2d > BODY_THRESHOLD * np.percentile(positive, 99), iterations=2)
    return ndimage.binary_fill_holes(body)
