"""§5 Final check, sentence by sentence: a sentence is removed if it cites a passage that was not given,
gives a muscle a grade different from the table, says no muscles were assessed when some were, or reads as
a diagnosis."""

import re

SENTENCE = re.compile(r"(?<=[.!?])\s+")
CITATION = re.compile(r"\[(\d+)\]")
GRADE = re.compile(r"\bgrau\s*([0-4])\b", re.IGNORECASE)
NONE_ASSESSED = re.compile(r"\b(no s'avalu\w*|no s'han avaluat|cap múscul|no hi ha (cap )?músculs?|sense músculs)\b",
                           re.IGNORECASE)
DIAGNOSIS = re.compile(r"\b(diagn[oò]stic\w*|pateix|t[ée] (una|la) (malaltia|miopatia|distr[oò]fia))\b", re.IGNORECASE)


def problem(sentence, n_passages, grades):
    """Why the sentence must go, or None. `grades`: {muscle name as written in the report: grade}."""
    if any(not 1 <= int(n) <= n_passages for n in CITATION.findall(sentence)):
        return "cites a passage that was not given"
    if DIAGNOSIS.search(sentence):
        return "diagnostic language"
    if grades and NONE_ASSESSED.search(sentence):
        return "says no muscles were assessed, but the table has grades"
    named = [m for m in grades if m.lower() in sentence.lower()]
    stated = {int(g) for g in GRADE.findall(sentence)}
    if len(named) == 1 and stated and stated != {grades[named[0]]}:
        return f"grade of {named[0]} does not match the table"
    return None


def check(text, n_passages, grades):
    """(kept text, [(removed sentence, reason)])."""
    kept, removed = [], []
    for sentence in SENTENCE.split(text.strip()):
        reason = problem(sentence, n_passages, grades)
        (removed.append((sentence, reason)) if reason else kept.append(sentence))
    return " ".join(kept), removed
