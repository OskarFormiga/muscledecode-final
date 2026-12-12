"""§2.1 Pediatric scale adapter: show the child's anatomy to an adult model at a larger pixel size."""

from dataclasses import replace

import numpy as np

from muscledecode.labels import is_lower_limb_muscle

SCALES = (1.25, 1.5, 1.75, 2.0, 2.4)
N_TEST_SLICES = 5


def test_slices(volume):
    """The same volume reduced to N_TEST_SLICES evenly spaced slices."""
    idx = np.unique(np.linspace(0, len(volume.data) - 1, N_TEST_SLICES).round().astype(int))
    return replace(volume, data=volume.data[idx])


def muscle_voxels(labels):
    values, counts = np.unique(labels, return_counts=True)
    return int(sum(c for v, c in zip(values, counts) if is_lower_limb_muscle(int(v))))


def choose_scale(segmenter, volume):
    """Return (scale, warnings): the factor that finds most lower-limb muscle on the test slices."""
    sample = test_slices(volume)
    scores = [muscle_voxels(segmenter.segment(sample, s)) for s in SCALES]
    if max(scores) == 0:
        return SCALES[0], ("no muscle found at any scale",)
    return SCALES[int(np.argmax(scores))], ()
