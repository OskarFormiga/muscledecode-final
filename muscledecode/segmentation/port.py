"""Segmentation port: any model plugs in by implementing `Segmenter`."""

from typing import Protocol

import numpy as np

from muscledecode.contract import Mask, Volume
from muscledecode.segmentation.pediatric_scale import choose_scale


class Segmenter(Protocol):
    name: str

    def segment(self, volume: Volume, scale: float) -> np.ndarray:
        """Label array on the same grid as volume.data. `scale` multiplies the in-plane pixel size."""


def segment_volume(segmenter: Segmenter, volume: Volume) -> Mask:
    """Pick the pediatric scale on a few test slices, then segment the whole series once."""
    scale, warnings = choose_scale(segmenter, volume)
    return Mask(segmenter.segment(volume, scale), scale, segmenter.name, warnings)
