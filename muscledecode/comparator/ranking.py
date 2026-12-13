"""§4.2–4.3 Whitelist, compatibility score, top 3 and "no concloent". Fixed weights, nothing fitted on cases."""

from muscledecode.comparator.sheets import load_sheets
from muscledecode.contract import Candidate, Comparison, Finding

SPARED_MAX, AFFECTED_MIN = 1, 2
SIGN_WEIGHT = 3.0           # a sign counts like a key muscle (weight 3 in the sheets)
NOT_CONCLUSIVE_GAP = 5.0    # compat points between 1st and 2nd below which the ranking is "no concloent"
TOP = 3


def worst_grades(results, sheets):
    """§4.2 Whitelist: only the sheet muscles, each with its most affected evaluable side."""
    allowed = {m["id"] for m in sheets["muscles"]}
    grades = {}
    for r in results:
        if r.muscle in allowed and r.grade is not None:
            grades[r.muscle] = max(grades.get(r.muscle, 0), r.grade)
    return grades


def agree_muscle(status, grade):
    if status == "spared":
        return 1.0 if grade <= SPARED_MAX else 0.5 if grade == AFFECTED_MIN else 0.0
    if status == "affected":
        return 1.0 if grade >= AFFECTED_MIN else 0.5 if grade == SPARED_MAX else 0.0
    return 0.5 if status == "variable" else None


def agree_sign(expected, observed):
    if observed is None or expected not in ("yes", "no", "variable"):
        return None
    return 0.5 if expected == "variable" else float((expected == "yes") == observed)


def _findings(disease, grades, signs, sheets):
    discriminativeness = {m["id"]: m["discriminativeness"] for m in sheets["muscles"]}
    citation = {r["id"]: r["cite"] for r in sheets["refs"]}
    for c in sheets["cells"]:
        if c["disease"] == disease and c["weight"] and c["muscle"] in grades:
            a = agree_muscle(c["status"], grades[c["muscle"]])
            if a is not None:
                weight = c["weight"] * (0.5 + discriminativeness[c["muscle"]])
                yield Finding(c["muscle"], c["status"], grades[c["muscle"]], a, weight,
                              citation.get(c["ref"], c["ref"]), c["page"])
    for c in sheets["sign_cells"]:
        if c["disease"] == disease:
            a = agree_sign(c["value"], signs.get(c["sign"]))
            if a is not None:
                yield Finding(c["sign"], c["value"], signs[c["sign"]], a, SIGN_WEIGHT,
                              citation.get(c["ref"], c["ref"]), c["page"])


def candidates(results, signs, sheets):
    """Every disease with its compat and findings, unsorted. Shared by every ranking strategy."""
    grades = worst_grades(results, sheets)
    out = []
    for d in sheets["diseases"]:
        found = list(_findings(d["id"], grades, signs, sheets))
        total = sum(f.weight for f in found)
        exact = 100 * sum(f.weight * f.agreement for f in found) / total if total else None
        by_weight = sorted(found, key=lambda f: -f.weight)
        out.append((exact, Candidate(d["id"], d["label_ca"], None if exact is None else round(exact, 1),
                                     tuple(f for f in by_weight if f.agreement == 1 and f.expected != "variable"),
                                     tuple(f for f in by_weight if f.agreement == 0), tuple(by_weight))))
    return out


class RankingStrategy:
    """How the sheets are ordered and when the result is conclusive (Strategy pattern).

    Every strategy shares the compat score and the findings; it decides only the order and the verdict."""

    name = ""
    gap_unit = ""                # what `Comparison.gap` is measured in, for the viewer and the sentences

    def rank(self, results, signs, sheets):
        raise NotImplementedError

    def compare(self, results, signs, sheets):
        raise NotImplementedError


class CompatRanking(RankingStrategy):
    """Default: most compatible first; "no concloent" if the first two are within NOT_CONCLUSIVE_GAP points."""

    name, gap_unit = "compat", "punts"

    def rank(self, results, signs, sheets):
        ranking = [c for _, c in candidates(results, signs, sheets)]
        return sorted(ranking, key=lambda c: -1 if c.compat is None else -c.compat)

    def compare(self, results, signs, sheets):
        ranking = self.rank(results, signs, sheets)
        first, second = (c.compat or 0 for c in ranking[:2])
        gap = round(first - second, 1)
        return Comparison(tuple(ranking[:TOP]), gap >= NOT_CONCLUSIVE_GAP, gap, strategy=self.name)


STRATEGIES = {"compat": CompatRanking}
_active = CompatRanking()


def use(name):
    """Select the ranking strategy for the whole process (CLI flag --ranking)."""
    global _active
    if name not in STRATEGIES:
        from muscledecode.comparator import chance  # noqa: F401  registers "chance"
    _active = STRATEGIES[name]()
    return _active


def active():
    return _active


def rank(results, signs, sheets=None, strategy=None):
    """Every disease, ordered by the active strategy."""
    return (strategy or _active).rank(results, signs, sheets or load_sheets())


def compare(results, signs, sheets=None, strategy=None):
    """Top 3 with supporting and penalising findings, and the verdict of the active strategy."""
    return (strategy or _active).compare(results, signs, sheets or load_sheets())
