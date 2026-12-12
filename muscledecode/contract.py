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


@dataclass(frozen=True)
class MuscleResult:
    """One muscle and side after quantification (§3). Input of the comparator (§4)."""

    muscle: str                  # MuscleMap name, e.g. "vastus_lateralis"
    side: str                    # "L" or "R" (patient's side)
    region: str                  # "pelvis", "thigh" or "leg"
    fat_pct: float | None        # T1 estimate, not a measured fat fraction
    grade: int | None            # Mercuri 0–4, None if not evaluable
    stable: bool | None          # same grade with thresholds moved ±10 %
    not_evaluable: str | None    # reason when the muscle could not be assessed
    series: int | None = None    # where to look: series index and slice of the representative cut
    slice: int | None = None
    area_mm2: float | None = None
