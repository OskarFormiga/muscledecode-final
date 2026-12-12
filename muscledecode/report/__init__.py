"""§5 Report: deterministic Catalan template + two paragraphs written by a local LLM from retrieved literature."""

from muscledecode.comparator.sheets import load_sheets
from muscledecode.report.checker import check
from muscledecode.report.retrieve import retrieve
from muscledecode.report.template import muscle_name, render
from muscledecode.report.writer import write_paragraphs


def make_report(results, signs, comparison, library=None, llm=None, sheets=None):
    """Markdown report. Without a library or an LLM the two written paragraphs stay as gaps."""
    sheets = sheets or load_sheets()
    passages = retrieve(library, results, comparison) if library else []
    paragraphs, removed = {}, []
    if llm:
        worst = {}
        for r in results:
            if r.grade is not None:
                key = muscle_name(r.muscle, sheets)
                worst[key] = max(worst.get(key, 0), r.grade)
        facts = {"graus_pitjor_costat": worst,
                 "no_avaluables": sorted({muscle_name(r.muscle, sheets) for r in results if r.not_evaluable}),
                 "signes": {s: v for s, v in signs.items() if v is not None},
                 "fitxes_top3": [{"fitxa": c.label, "compatibilitat": c.compat} for c in comparison.top],
                 "concloent": comparison.conclusive}
        try:
            for slot, text in write_paragraphs(llm, facts, passages).items():
                paragraphs[slot], dropped = check(text, len(passages) if slot == "interpretation" else 0, worst)
                removed += dropped
        except OSError:
            paragraphs = {}                                   # LLM not reachable: gaps for the specialist
    return render(results, signs, comparison, paragraphs, passages, removed, sheets)
