"""MuscleMap wholebody label numbers. Odd = patient's left, even = right."""

LOWER_LIMB = range(6101, 8223)      # pelvis 61xx, thigh 71xx, leg 81xx
BONES = frozenset({
    6151, 6152, 6160,                # ilium L/R, sacrum
    6171, 6172, 7231, 7232,          # femur, patella
    8161, 8162, 8171, 8172,          # tibia, fibula
})


def is_lower_limb_muscle(label):
    return label in LOWER_LIMB and label not in BONES
