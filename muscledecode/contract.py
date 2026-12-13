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


@dataclass(frozen=True)
class Finding:
    """One cell of a disease sheet compared with the patient, with its citation."""

    item: str                    # muscle name or sign id (S1–S11)
    expected: str                # sheet value: affected / spared / variable, or yes / no for a sign
    observed: object             # patient's grade (most affected side) or sign value
    agreement: float             # 1 = fits, 0.5 = partly, 0 = against
    weight: float
    citation: str
    page: object


@dataclass(frozen=True)
class Candidate:
    disease: str
    label: str
    compat: float | None         # 0–100 compatibility, not a probability
    supports: tuple              # Findings that fit
    against: tuple               # Findings that penalise
    findings: tuple = ()         # every Finding that counted, heaviest first (the viewer explains the score)
    chance: float | None = None  # "chance" strategy only: mean compat of the same grades shuffled among the muscles
    chance_sd: float | None = None
    z: float | None = None       # (compat − chance) / sd: what the "chance" strategy orders by


@dataclass(frozen=True)
class Comparison:
    """Output of the comparator (§4): top candidates and whether the ranking is conclusive."""

    top: tuple
    conclusive: bool
    gap: float                   # 1st minus 2nd: compat points ("compat") or z ("chance")
    fits: bool = True            # False: no sheet stands out from chance ("cap fitxa destaca"; "chance" only)
    z_needed: float | None = None
    strategy: str = "compat"
