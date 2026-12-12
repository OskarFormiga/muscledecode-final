from muscledecode.comparator import compare
from muscledecode.report import make_report
from muscledecode.report.checker import check
from muscledecode.report.library import Library, Passage
from tests.test_comparator import textbook_case


def test_bm25_finds_the_relevant_passage():
    library = Library([
        Passage("A", 1, "lama2", "white matter changes on brain imaging"),
        Passage("B", 2, "lama2", "the vastus lateralis showed marked fatty infiltration"),
        Passage("C", 3, "col6", "the vastus lateralis rim sign"),
    ])
    assert [p.citation for p in library.search("vastus lateralis fatty", ["lama2"], 1)] == ["B"]


def test_checker_removes_invented_citation_wrong_grade_and_diagnosis():
    text = ("El vast lateral té grau 3 [1]. El sartori té grau 4. Es cita una font inexistent [7]. "
            "El pacient pateix una distròfia.")
    kept, removed = check(text, n_passages=2, grades={"vast lateral": 3, "sartori": 0})
    assert kept == "El vast lateral té grau 3 [1]."
    assert len(removed) == 3


class FakeLLM:
    def __call__(self, system, user):
        return "Patró compatible amb la fitxa LAMA2 [1]. Font inventada [99]."


def test_report_with_and_without_llm():
    results = textbook_case("lama2")
    comparison = compare(results, signs={})
    library = Library([Passage("Ref LAMA2", 4, "lama2", "lama2 adductor magnus vastus fatty infiltration spared")])
    without = make_report(results, {}, comparison)
    assert "[A completar per l'especialista]" in without
    report = make_report(results, {}, comparison, library, FakeLLM())
    assert "[1]" in report and "[99]" not in report.split("<details>")[0]
