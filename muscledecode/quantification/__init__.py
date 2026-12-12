"""§3 Quantification: volumes + masks of one patient → one result per muscle and side, and signs S1–S11."""

from collections import defaultdict

import numpy as np

from muscledecode import labels
from muscledecode.contract import MuscleResult
from muscledecode.quantification import mercuri, regions, signs
from muscledecode.quantification.fat import fat_map, n4_correct

NO_FAT_REFERENCE = "no fat reference in this series"
# S1: fatty border of the vastus lateralis · S2: central shadow of the rectus femoris (centre fatter)
BORDER_SIGNS = {"vastus_lateralis": ("S1", 1), "rectus_femoris": ("S2", -1)}


def fat_maps(volumes, masks):
    """Fat fraction map (z, y, x) of each series, or None where there is no fat reference."""
    return [fat_map(n4_correct(v), m.labels) for v, m in zip(volumes, masks)]


def worst_by_muscle(results):
    """{muscle: grade of its most affected evaluable side}."""
    worst = {}
    for r in results:
        if r.grade is not None:
            worst[r.muscle] = max(worst.get(r.muscle, 0), r.grade)
    return worst


def quantify(volumes, masks, fat=None):
    """Return (results, signs). Volumes and masks are the series of one patient, in the same order.

    `fat`: the maps from `fat_maps` when the caller already has them (the viewer shows them).
    """
    fat = fat_maps(volumes, masks) if fat is None else fat
    slice_regions = [[regions.slice_region(z) for z in m.labels] for m in masks]
    keep = regions.single_stack(volumes, slice_regions)
    z_mm = [regions.slice_z_mm(v) for v in volumes]

    found = defaultdict(list)                # label → [(z_mm, k, z)]
    for k, mask in enumerate(masks):
        for z in sorted(keep[k]):
            for label in np.unique(mask.labels[z]):
                if labels.is_lower_limb_muscle(int(label)):
                    found[int(label)].append((z_mm[k][z], k, z))

    results, central = [], {}
    for label, where in sorted(found.items()):
        name, side = labels.name(label), labels.side(label)
        central[label] = [(k, z) for _, k, z in mercuri.central_half(sorted(where)) if fat[k] is not None]
        if not central[label]:
            results.append(MuscleResult(name, side, labels.body_part(label), None, None, None, NO_FAT_REFERENCE))
            continue
        fraction = mercuri.muscle_fat([(fat[k][z], masks[k].labels[z] == label) for k, z in central[label]])
        area, k, z = max(((masks[k].labels[z] == label).sum(), k, z) for k, z in central[label])
        region = slice_regions[k][z][side] or labels.body_part(label)
        pixel_mm2 = volumes[k].spacing_mm[0] * volumes[k].spacing_mm[1]
        results.append(MuscleResult(name, side, region, round(100 * fraction, 1), mercuri.grade(fraction),
                                    mercuri.is_stable(fraction), None, k, z, round(float(area * pixel_mm2), 1)))

    measured = {(r.muscle, r.side) for r in results}
    used = [slice_regions[k][z] for k in range(len(masks)) for z in keep[k]]
    results += [MuscleResult(m, s, r, None, None, None, regions.NOT_FOUND)
                for m, s, r in regions.missing_expected(used, measured)]
    return results, _signs(results, central, fat, masks)


def _signs(results, central, fat, masks):
    differences = {"S1": [], "S2": [], "S3": []}
    for label, slices in central.items():
        name = labels.name(label)
        for k, z in slices:
            mask, f = masks[k].labels[z], fat[k][z]
            if name in BORDER_SIGNS:
                sign, direction = BORDER_SIGNS[name]
                d = signs.border_minus_centre(mask == label, f)
                if d is not None:
                    differences[sign].append(direction * d)
            elif name == "soleus":
                gastrocnemii = np.isin(mask, [label + 10, label + 20])      # medial/lateral, same side
                d = signs.interface_minus_rest(mask == label, gastrocnemii, f)
                if d is not None:
                    differences["S3"].append(d)
    return {**signs.image_signs(differences), **signs.grade_signs(worst_by_muscle(results))}
