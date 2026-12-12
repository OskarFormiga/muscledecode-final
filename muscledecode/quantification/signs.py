"""§3.3 Orientative signs S1–S11. Numeric rules are our decision; meanings come from the disease sheets.

Each sign is True, False or None (not computable: a muscle is missing).
"""

import numpy as np
from scipy import ndimage

SPARED_MAX, AFFECTED_MIN = 1, 2
IMAGE_SIGN_DIFF = 0.15      # border vs centre fat fraction difference (technical decision)
MIN_DEPTH_PX = 4

THIGH_OTHERS = ("vastus_lateralis", "vastus_intermedius", "vastus_medialis", "rectus_femoris",
                "adductor_magnus", "semimembranosus", "biceps_femoris_long_head")


def grade_signs(g):
    """S4–S11 from {muscle: grade} (most affected side). Rules from the team repo (A)."""
    def rule(muscles, test):
        values = [g.get(m) for m in muscles]
        return None if None in values else bool(test(*values))

    others = [g[m] for m in THIGH_OTHERS if g.get(m) is not None]
    return {
        "S4": rule(("semitendinosus", "semimembranosus", "biceps_femoris_long_head"),
                   lambda st, sm, bf: st >= AFFECTED_MIN and st > max(sm, bf)),
        "S5": rule(("sartorius", "gracilis", "adductor_longus", "semitendinosus"),
                   lambda *spared: max(spared) <= SPARED_MAX and others and max(others) >= AFFECTED_MIN),
        "S6": rule(("medial_gastrocnemius", "lateral_gastrocnemius"), lambda gm, gl: gm - gl >= 2),
        "S7": rule(("soleus", "medial_gastrocnemius", "lateral_gastrocnemius"),
                   lambda sol, gm, gl: sol >= AFFECTED_MIN and sol > max(gm, gl)),
        "S8": rule(("adductor_magnus", "adductor_longus"), lambda am, al: am >= AFFECTED_MIN and al <= SPARED_MAX),
        "S9": rule(("rectus_femoris", "vastus_lateralis", "vastus_intermedius", "vastus_medialis"),
                   lambda rf, *vasti: rf <= SPARED_MAX and np.mean(vasti) >= AFFECTED_MIN),
        "S10": rule(("gluteus_medius", "gluteus_minimus", "gluteus_maximus"),
                    lambda med, mini, mx: max(med, mini) > mx),
        "S11": rule(("sartorius", "gracilis"), lambda sa, gr: sa >= AFFECTED_MIN and gr <= SPARED_MAX),
    }


def border_minus_centre(mask2d, fat2d):
    """Mean fat of the 2 px border minus the deep half of the muscle, or None if too thin. (S1, S2)"""
    depth = ndimage.distance_transform_edt(mask2d)
    if depth.max() < MIN_DEPTH_PX:
        return None
    border, centre = mask2d & (depth <= 2), mask2d & (depth >= depth.max() / 2)
    return float(fat2d[border].mean() - fat2d[centre].mean())


def interface_minus_rest(soleus2d, gastrocnemius2d, fat2d):
    """Fat of the soleus next to the gastrocnemii minus the rest of the soleus. (S3)"""
    near = soleus2d & ndimage.binary_dilation(gastrocnemius2d, iterations=3)
    rest = soleus2d & ~near
    return float(fat2d[near].mean() - fat2d[rest].mean()) if near.sum() >= 10 and rest.sum() >= 10 else None


def image_signs(differences):
    """S1–S3 from per-slice differences {sign: [diff, ...]}. Experimental: depends on mask borders.
    S2 is a central shadow, so its difference is centre minus border."""
    return {s: (bool(np.median(d) > IMAGE_SIGN_DIFF) if len(d) >= 2 else None) for s, d in differences.items()}
