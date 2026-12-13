"""§4 Optional ranking strategy "chance" (from the comparator-chance-explain branch): order the sheets by how
much their compat beats the same grades shuffled among the muscles, and say when no sheet stands out.

The raw compat is biased by the sheet whatever the pattern (on random, mostly affected grades TK2 came first
66 % of the time). Thresholds were fixed on synthetic profiles only, never on the cases.
"""

import random
from dataclasses import replace
from functools import lru_cache

import numpy as np

from muscledecode.comparator.ranking import (SIGN_WEIGHT, STRATEGIES, TOP, RankingStrategy, agree_muscle, agree_sign,
                                             candidates, worst_grades)
from muscledecode.contract import Comparison
from muscledecode.quantification import worst_by_muscle
from muscledecode.quantification.signs import grade_signs

N_SHUFFLES = 500
SEED = 0                    # fixed: the same input always gives the same numbers
SD_FLOOR = 1.0              # compat points; avoids dividing by ~0 when all grades are equal
FIT_QUANTILE = 0.95         # a sheet fits only if its z beats this quantile of the best z in the patient's shuffles
Z_GAP = 1.0                 # z of the 1st minus the 2nd below this: "no concloent"
MIN_GRADED_MUSCLES = 6      # fewer graded sheet muscles: no sheet fits
GRADE_SIGNS = frozenset(grade_signs({}))    # S4–S11; the others (S1–S3) are measured on the image


def _tables(sheets):
    """Scored cells of each sheet, hashable so the chance level can be memoised."""
    disc = {m["id"]: m["discriminativeness"] for m in sheets["muscles"]}
    return tuple((d["id"],
                  tuple((c["muscle"], c["status"], c["weight"] * (0.5 + disc[c["muscle"]]))
                        for c in sheets["cells"] if c["disease"] == d["id"] and c["weight"]
                        and agree_muscle(c["status"], 0) is not None),
                  tuple((c["sign"], c["value"]) for c in sheets["sign_cells"] if c["disease"] == d["id"]))
                 for d in sheets["diseases"])


def _compat(cells, sign_cells, grades, signs):
    total = score = 0.0
    for muscle, weight, agreement in cells:
        if muscle in grades:
            total += weight
            score += weight * agreement[grades[muscle]]
    for sign, value in sign_cells:
        a = agree_sign(value, signs.get(sign))
        if a is not None:
            total += SIGN_WEIGHT
            score += SIGN_WEIGHT * a
    return 100 * score / total if total else None


@lru_cache(maxsize=64)
def chance_levels(sheet_items, fixed_items, image_items, tables):
    """({disease: (mean, sd)}, z_needed) over N_SHUFFLES permutations of the grades among the graded sheet
    muscles. S4–S11 are recomputed per shuffle; S1–S3 keep the observed value. `z_needed`: FIT_QUANTILE of the
    best z over all sheets in each shuffle (max-statistic permutation test)."""
    if not sheet_items:
        return {}, None
    muscles, values = [m for m, _ in sheet_items], [g for _, g in sheet_items]
    fixed, image = dict(fixed_items), dict(image_items)
    fast = [(d, [(m, w, [agree_muscle(status, g) for g in range(5)]) for m, status, w in cells], sign_cells)
            for d, cells, sign_cells in tables]
    rng = random.Random(SEED)
    null = {disease: [] for disease, _, _ in fast}
    for _ in range(N_SHUFFLES):
        rng.shuffle(values)
        grades = {**fixed, **dict(zip(muscles, values))}
        signs = {**image, **grade_signs(grades)}
        for disease, cells, sign_cells in fast:
            c = _compat(cells, sign_cells, grades, signs)
            if c is not None:
                null[disease].append(c)
    kept = {d: v for d, v in null.items() if len(v) == N_SHUFFLES}
    if not kept:
        return {}, None
    matrix = np.array(list(kept.values()))
    mean, sd = matrix.mean(axis=1), matrix.std(axis=1)
    best = ((matrix - mean[:, None]) / np.maximum(sd, SD_FLOOR)[:, None]).max(axis=0)
    return {d: (float(m), float(s)) for d, m, s in zip(kept, mean, sd)}, float(np.quantile(best, FIT_QUANTILE))


def null_model(results, signs, sheets):
    sheet_grades = worst_grades(results, sheets)
    fixed = {m: g for m, g in worst_by_muscle(results).items() if m not in sheet_grades}
    image = {s: v for s, v in signs.items() if s not in GRADE_SIGNS}
    return chance_levels(tuple(sorted(sheet_grades.items())), tuple(sorted(fixed.items())),
                         tuple(sorted(image.items())), _tables(sheets))


class ChanceRanking(RankingStrategy):
    """Sheets ordered by z = (compat − chance) / sd. Verdicts: "cap fitxa destaca", "no concloent", conclusive."""

    name, gap_unit = "chance", "z"

    def rank(self, results, signs, sheets):
        chance, _ = null_model(results, signs, sheets)
        ranking = []
        for exact, c in candidates(results, signs, sheets):
            if exact is not None and c.disease in chance:
                mean, sd = chance[c.disease]
                c = replace(c, chance=round(mean, 1), chance_sd=round(sd, 1),
                            z=round((exact - mean) / max(sd, SD_FLOOR), 2))
            ranking.append(c)
        return sorted(ranking, key=lambda c: (c.z is None, -(c.z or 0), -1 if c.compat is None else -c.compat))

    def compare(self, results, signs, sheets):
        ranking = self.rank(results, signs, sheets)
        _, z_needed = null_model(results, signs, sheets)
        z_needed = None if z_needed is None else round(z_needed, 2)
        first, second = (c.z or 0 for c in ranking[:2])
        fits = (len(worst_grades(results, sheets)) >= MIN_GRADED_MUSCLES and z_needed is not None
                and ranking[0].z is not None and ranking[0].z > z_needed)
        gap = round(first - second, 2)
        return Comparison(tuple(ranking[:TOP]), fits and gap >= Z_GAP, gap, fits, z_needed, self.name)


STRATEGIES["chance"] = ChanceRanking
