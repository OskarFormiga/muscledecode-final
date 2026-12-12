"""Series curation rules (§1.2). Each rule is a small pure function."""

import numpy as np

from muscledecode.contract import SkippedSeries

# Our own technical decisions, not calibrated (see docs/DECISIONES.md)
MIN_AXIAL_COSINE = 0.8      # |normal · z| ≥ 0.8: accepts oblique series up to ~37° (contractures)
MIN_SLICES = 5
MIN_DUPLICATE_OVERLAP = 0.8  # fraction of the shorter series covered by the other one
FAT_SUPPRESSION_TI_MS = (80.0, 300.0)               # typical STIR/TIRM inversion time
FAT_SUPPRESSION_NAMES = ("TIRM", "STIR", "SPAIR", "SPIR", "FATSAT", "FAT SAT")
FAT_SUPPRESSED = "fat-suppressed sequence (not T1)"


def is_axial(orientation):
    normal = np.cross(orientation[:3], orientation[3:])
    return abs(normal[2]) / np.linalg.norm(normal) >= MIN_AXIAL_COSINE


def has_enough_slices(n_slices):
    return n_slices >= MIN_SLICES


def is_fat_suppressed(description, inversion_time_ms):
    """Sequence with fat signal nulled: not a T1, useless to estimate fat."""
    name = description.upper().replace("_", " ").replace("-", " ")
    by_name = any(n in name for n in FAT_SUPPRESSION_NAMES)
    by_ti = (inversion_time_ms is not None
             and FAT_SUPPRESSION_TI_MS[0] <= inversion_time_ms <= FAT_SUPPRESSION_TI_MS[1])
    return by_name or by_ti


def overlap(range_a, range_b):
    """Fraction of the shorter series that lies inside the other one (0–1)."""
    common = min(range_a[1], range_b[1]) - max(range_a[0], range_b[0])
    shorter = min(range_a[1] - range_a[0], range_b[1] - range_b[0])
    return max(common, 0.0) / shorter if shorter > 0 else 0.0


def _skip_reason(series):
    if series.modality != "MR":
        return "not an MRI"
    if not is_axial(series.orientation):
        return "not axial"
    if not has_enough_slices(len(series.slices)):
        return f"fewer than {MIN_SLICES} slices"
    if is_fat_suppressed(series.description, series.inversion_time):
        return FAT_SUPPRESSED
    return None


def view_only(series):
    """Axial fat-suppressed series (TIRM/STIR), head to feet: they can be shown, never graded."""
    shown = [s for s in series if s.modality == "MR" and is_axial(s.orientation)
             and has_enough_slices(len(s.slices)) and is_fat_suppressed(s.description, s.inversion_time)]
    return sorted(shown, key=lambda s: -s.z_range[1])


def select(series):
    """Apply the rules. Among duplicates (same station and region) keep the finest pixel."""
    valid, skipped = [], []
    for s in series:
        reason = _skip_reason(s)
        if reason:
            skipped.append(SkippedSeries(s.description, reason))
        else:
            valid.append(s)

    kept = []
    for s in sorted(valid, key=lambda s: (s.pixel_mm, -len(s.slices))):
        original = next((k for k in kept
                         if k.frame == s.frame and overlap(k.z_range, s.z_range) >= MIN_DUPLICATE_OVERLAP), None)
        if original:
            skipped.append(SkippedSeries(s.description, f"duplicate of '{original.description}'"))
        else:
            kept.append(s)
    kept.sort(key=lambda s: -s.z_range[1])     # head to feet
    return kept, skipped
