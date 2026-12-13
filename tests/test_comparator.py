from muscledecode.comparator import compare, rank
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


def test_ranking_strategies_share_the_score_and_differ_only_in_order_and_verdict():
    from muscledecode.comparator import ranking
    from muscledecode.comparator.chance import ChanceRanking
    from muscledecode.report.words import confidence, verdict
    sheets = load_sheets()
    case = textbook_case("lama2")
    default, chance = compare(case, {}), compare(case, {}, strategy=ChanceRanking())
    assert default.strategy == "compat" and chance.strategy == "chance"
    assert chance.top[0].disease == "lama2" and chance.top[0].chance < chance.top[0].compat
    assert {c.disease: c.compat for c in rank(case, {})}["lama2"] == chance.top[0].compat   # same compat
    assert compare(case, {}, strategy=ChanceRanking()) == chance                              # deterministic
    flat = [MuscleResult(c["muscle"], "L", "thigh", 50.0, 2, True, None)
            for c in sheets["cells"] if c["disease"] == "lama2" and c["status"] in BOOK_GRADE]
    from muscledecode.quantification import worst_by_muscle
    from muscledecode.quantification.signs import grade_signs
    none = compare(flat, grade_signs(worst_by_muscle(flat)), strategy=ChanceRanking())   # every grade equal
    assert not none.fits and verdict(none) == "cap_destaca"
    assert confidence(none, sheets).startswith("Cap fitxa destaca sobre l'atzar")
    assert ranking.use("chance").name == "chance" and ranking.active().name == "chance"
    ranking.use("compat")
