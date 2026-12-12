"""Objects passed between pipeline blocks, always in memory (descripcion_tecnica_v2.md)."""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Volume:
    """One loaded axial T1 series. Output of ingestion (§1), input of segmentation (§2)."""

    data: np.ndarray             # float32 intensities, axes (z, y, x)
    spacing_mm: tuple            # (x, y, z)
    origin_mm: tuple             # position of the first voxel, patient coordinates (LPS)
    direction: tuple             # flattened 3×3 direction cosine matrix
    description: str             # SeriesDescription
    warnings: tuple = ()


@dataclass(frozen=True)
class SkippedSeries:
    """A series rejected by curation, with the reason."""

    description: str
    reason: str


@dataclass(frozen=True)
class Mask:
    """Segmentation of one Volume. Output of segmentation (§2), input of quantification (§3)."""

    labels: np.ndarray           # int16 MuscleMap labels, same grid as Volume.data, 0 = background
    scale: float                 # pediatric scale factor used (§2.1), for traceability
    model: str
    warnings: tuple = ()
