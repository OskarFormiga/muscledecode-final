"""§3.1 What each slice shows: region from the bones found, single stack, "no avaluable"."""

import numpy as np

from muscledecode import labels

# The bone found decides the region of the slice; checked in this order (pelvis first).
REGION_BONES = (("pelvis", {"ilium", "sacrum"}), ("leg", {"tibia", "fibula"}), ("thigh", {"femur", "patella"}))
# Muscles expected in the central part of each region; if one is missing it is not assumed healthy.
EXPECTED = {
    "thigh": ("vastus_lateralis", "vastus_intermedius", "vastus_medialis", "rectus_femoris", "sartorius",
              "gracilis", "adductor_magnus", "semimembranosus", "semitendinosus", "biceps_femoris_long_head"),
    "leg": ("tibialis_anterior", "extensor_digitorum_longus", "peroneus_longus", "tibialis_posterior",
            "soleus", "medial_gastrocnemius", "lateral_gastrocnemius"),
}
MIN_REGION_SLICES = 3
MAX_OVERLAP_TO_TRIM = 0.8   # series overlapping more than this are separate stations, not a partial overlap
NOT_FOUND = "not found by segmentation: possible fatty replacement"


def slice_region(labels2d):
    """{'L': region or None, 'R': ...}. A side without bones takes the other side's thigh/leg."""
    present = {int(v) for v in np.unique(labels2d) if v}
    bones = {(labels.name(v), labels.side(v)) for v in present if v in labels.BONES}
    region = {}
    for side in ("L", "R"):
        region[side] = next((r for r, names in REGION_BONES
                             if any(n in names and s in (side, None) for n, s in bones)), None)
    for side, other in (("L", "R"), ("R", "L")):
        if region[side] is None and region[other] in ("thigh", "leg"):
            region[side] = region[other]
    return region


def slice_z_mm(volume):
    """Physical height of each slice (patient z axis, mm)."""
    step = volume.spacing_mm[2] * volume.direction[8]
    return volume.origin_mm[2] + step * np.arange(len(volume.data))


def single_stack(volumes, regions):
    """Slices to use per series: lower-limb slices only (no thorax, no foot), each height once.

    Where two series partly overlap, the one with the finer pixel keeps the shared heights.
    """
    keep = [{z for z, r in enumerate(rs) if any(r.values())} for rs in regions]
    z_mm = [slice_z_mm(v) for v in volumes]
    order = sorted(range(len(volumes)), key=lambda k: volumes[k].spacing_mm[0])
    for i, finer in enumerate(order):
        lo, hi = z_mm[finer].min(), z_mm[finer].max()
        for coarser in order[i + 1:]:
            c_lo, c_hi = z_mm[coarser].min(), z_mm[coarser].max()
            shared = min(hi, c_hi) - max(lo, c_lo)
            shorter = min(hi - lo, c_hi - c_lo) or 1.0
            if 0 < shared / shorter <= MAX_OVERLAP_TO_TRIM:
                margin = volumes[coarser].spacing_mm[2] / 2
                keep[coarser] -= {z for z in keep[coarser] if lo - margin <= z_mm[coarser][z] <= hi + margin}
    return keep


def missing_expected(regions, measured):
    """(muscle, side, region) expected in a region covered by ≥ 3 slices but never found."""
    count = {}
    for slice_regions in regions:
        for side, region in slice_regions.items():
            count[side, region] = count.get((side, region), 0) + 1
    return [(muscle, side, region)
            for (side, region), n in count.items() if region in EXPECTED and n >= MIN_REGION_SLICES
            for muscle in EXPECTED[region] if (muscle, side) not in measured]
