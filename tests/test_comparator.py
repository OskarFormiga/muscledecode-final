from muscledecode.comparator import compare
from muscledecode.comparator.sheets import load_sheets
from muscledecode.contract import MuscleResult

BOOK_GRADE = {"affected": 3, "spared": 0, "variable": 1}
BOOK_FAT_PCT = {3: 70.0, 0: 5.0, 1: 20.0}


def textbook_case(disease):
    """Muscle results that follow one disease sheet exactly."""
    cells = [c for c in load_sheets()["cells"] if c["disease"] == disease and c["status"] in BOOK_GRADE]
    return [MuscleResult(c["muscle"], "L", "thigh", BOOK_FAT_PCT[BOOK_GRADE[c["status"]]], BOOK_GRADE[c["status"]], True, None) for c in cells]


def test_textbook_profile_ranks_its_disease_first():
    result = compare(textbook_case("lama2"), signs={})
    assert result.top[0].disease == "lama2"
    assert result.top[0].supports and result.top[0].supports[0].citation


def test_no_graded_muscles_is_not_conclusive():
    assert not compare([], signs={}).conclusive
