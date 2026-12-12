import numpy as np

from muscledecode.contract import Mask
from muscledecode.ingestion import ingest
from muscledecode.quantification import quantify
from muscledecode.quantification.signs import grade_signs
from tests import synthetic

VASTUS_LATERALIS_L, VASTUS_INTERMEDIUS_L, FEMUR_L = 7101, 7111, 6171


def test_synthetic_thigh_grades(dicom_case):
    [volume], _ = ingest(dicom_case)
    labels = np.zeros(volume.data.shape, np.int16)
    labels[volume.data == synthetic.MUSCLE] = VASTUS_LATERALIS_L             # healthy: 0 % fat
    labels[volume.data == synthetic.INFILTRATED] = VASTUS_INTERMEDIUS_L      # halfway muscle → fat: 50 %
    labels[np.isin(volume.data, (synthetic.CORTEX, synthetic.MARROW))] = FEMUR_L
    results, _ = quantify([volume], [Mask(labels, 2.0, "fake")])
    by = {(r.muscle, r.side): r for r in results}

    assert by["vastus_lateralis", "L"].grade == 0
    assert by["vastus_intermedius", "L"].grade == 2
    assert abs(by["vastus_intermedius", "L"].fat_pct - 50) < 5
    assert by["rectus_femoris", "L"].not_evaluable           # expected in the thigh, not found
    assert by["vastus_lateralis", "L"].region == "thigh"     # from the femur


def test_grade_signs():
    signs = grade_signs({"rectus_femoris": 0, "vastus_lateralis": 3, "vastus_intermedius": 2, "vastus_medialis": 3})
    assert signs["S9"] is True
    assert signs["S4"] is None                               # hamstrings missing: not computable
