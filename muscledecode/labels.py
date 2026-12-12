"""MuscleMap wholebody v1.4 lower-limb labels. Odd = patient's left, even = right (left + 1)."""

LOWER_LIMB = range(6101, 8223)      # pelvis 61xx–62xx, thigh 71xx–72xx, leg 81xx–82xx
SACRUM = 6160                       # the only label without side

# Left label → name. The right label is the left one + 1.
NAMES = {
    6101: "gluteus_minimus", 6111: "gluteus_medius", 6121: "gluteus_maximus",
    6131: "tensor_fasciae_latae", 6141: "iliacus", 6151: "ilium", SACRUM: "sacrum", 6171: "femur",
    6181: "piriformis", 6191: "pectineus", 6201: "obturator_internus", 6211: "obturator_externus",
    6221: "gemelli_and_quadratus_femoris",
    7101: "vastus_lateralis", 7111: "vastus_intermedius", 7121: "vastus_medialis", 7131: "rectus_femoris",
    7141: "sartorius", 7151: "gracilis", 7161: "semimembranosus", 7171: "semitendinosus",
    7181: "biceps_femoris_long_head", 7191: "biceps_femoris_short_head", 7201: "adductor_magnus",
    7211: "adductor_longus", 7221: "adductor_brevis", 7231: "patella",
    8101: "tibialis_anterior", 8111: "tibialis_posterior", 8121: "peroneus_longus", 8131: "soleus",
    8141: "medial_gastrocnemius", 8151: "lateral_gastrocnemius", 8161: "tibia", 8171: "fibula",
    8181: "flexor_hallucis_longus", 8191: "extensor_digitorum_longus", 8201: "flexor_digitorum_longus",
    8211: "popliteus", 8221: "plantaris",
}
BONE_NAMES = frozenset({"ilium", "sacrum", "femur", "patella", "tibia", "fibula"})
BONES = frozenset(l for left, n in NAMES.items() if n in BONE_NAMES for l in {left, left + 1} - {SACRUM + 1})


def name(label):
    return NAMES.get(label) or NAMES.get(label - 1)


def side(label):
    """'L', 'R', or None (sacrum)."""
    return None if label == SACRUM else ("L" if label % 2 else "R")


def body_part(label):
    return {6: "pelvis", 7: "thigh", 8: "leg"}.get(label // 1000)


def is_lower_limb_muscle(label):
    return label in LOWER_LIMB and label not in BONES and name(label) is not None

# §3.1 Thigh compartment of each muscle: 1 anterior, 2 medial, 3 posterior (the viewer draws their borders).
COMPARTMENT = {
    **dict.fromkeys(("vastus_lateralis", "vastus_intermedius", "vastus_medialis", "rectus_femoris", "sartorius"), 1),
    **dict.fromkeys(("gracilis", "adductor_magnus", "adductor_longus", "adductor_brevis"), 2),
    **dict.fromkeys(("semimembranosus", "semitendinosus", "biceps_femoris_long_head", "biceps_femoris_short_head"), 3),
}
