import numpy as np
import pytest

from muscledecode.ingestion import curation, ingest
from tests import synthetic


def test_synthetic_case_comes_out_as_an_identical_volume(dicom_case):
    volumes, skipped = ingest(dicom_case)
    assert skipped == []
    [v] = volumes
    assert v.data.dtype == np.float32
    np.testing.assert_array_equal(v.data, synthetic.volume())   # same order even though files are shuffled
    np.testing.assert_allclose(v.spacing_mm, synthetic.SPACING_MM)
    np.testing.assert_allclose(v.origin_mm, synthetic.ORIGIN_MM)


@pytest.mark.parametrize("orientation, axial", [
    ((1, 0, 0, 0, 1, 0), True),
    ((1, 0, 0, 0, np.cos(0.35), np.sin(0.35)), True),     # 20° oblique
    ((1, 0, 0, 0, 0, -1), False),                          # coronal
])
def test_is_axial(orientation, axial):
    assert curation.is_axial(np.array(orientation, float)) == axial


def test_curation_rules():
    assert curation.is_fat_suppressed("t1_tirm_tra", None)
    assert curation.is_fat_suppressed("t1 ax", 150.0)
    assert not curation.is_fat_suppressed("t1_tse_ax", None)
    assert not curation.has_enough_slices(4)
    assert curation.overlap((0, 100), (10, 90)) == 1.0
    assert curation.overlap((0, 100), (200, 300)) == 0.0
