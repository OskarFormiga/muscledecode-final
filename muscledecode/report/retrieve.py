"""§5 Retrieval: a query built from the patient's findings, filtered by the top-3 diseases."""

PASSAGES = 12
QUERY_WORDS = "muscle MRI fatty infiltration involvement spared selective pattern"


def build_query(results, comparison):
    affected = {r.muscle for r in results if r.grade is not None and r.grade >= 2}
    spared = {r.muscle for r in results if r.grade is not None and r.grade <= 1}
    missing = {r.muscle for r in results if r.not_evaluable}
    muscles = " ".join(sorted(affected | spared | missing)).replace("_", " ")
    diseases = " ".join(c.disease for c in comparison.top)
    return f"{QUERY_WORDS} {diseases} {muscles}"


def retrieve(library, results, comparison, k=PASSAGES, question=""):
    """About k passages, shared among the top diseases. A chat question is added to the query."""
    query = f"{question} {build_query(results, comparison)}"
    per_disease = max(1, k // max(len(comparison.top), 1))
    passages = []
    for candidate in comparison.top:
        passages += [p for p in library.search(query, [candidate.disease], per_disease) if p not in passages]
    return passages[:k]
