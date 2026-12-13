from muscledecode.comparator import compare
from muscledecode.report import make_report
from muscledecode.report.checker import check
from muscledecode.comparator.sheets import load_sheets
from muscledecode.report.library import Library, Passage, is_noise
from muscledecode.report.template import catalan_names, summary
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


def test_checker_removes_a_claim_that_no_muscle_was_assessed():
    kept, removed = check("No s'avaluen músculs en aquest estudi. El sartori està conservat.", 0, {"sartori": 0})
    assert kept == "El sartori està conservat." and len(removed) == 1


def test_latin_names_become_catalan_and_glossaries_are_not_passages():
    sheets = load_sheets()
    assert catalan_names("Biceps femoris and gluteus maximus", sheets) == "bíceps femoral and gluti major"
    assert catalan_names("the biceps femoris long head", sheets) == "the bíceps femoral (cap llarg)"
    glossary = "; ".join(f"{a}, {b}" for a, b in [("VL", "vastus lateralis"), ("VM", "vastus medialis"),
        ("RF", "rectus femoris"), ("SA", "sartorius"), ("GR", "gracilis"), ("AM", "adductor magnus"),
        ("ST", "semitendinosus"), ("SM", "semimembranosus"), ("BF", "biceps femoris")]) + ";"
    assert is_noise(glossary)
    assert not is_noise("The vastus lateralis showed marked fatty infiltration while the sartorius was spared.")


class FakeLLM:
    def __call__(self, system, user):
        return "Patró compatible amb la fitxa LAMA2 [1]. Font inventada [99]."


def test_report_with_and_without_llm():
    results = textbook_case("lama2")
    comparison = compare(results, signs={})
    library = Library([Passage("Ref LAMA2", 4, "lama2", "lama2 adductor magnus vastus fatty infiltration spared")])
    without = make_report(results, {}, comparison)
    assert "[A completar per l'especialista]" in without                # the interpretation
    assert summary(results, load_sheets()) in without and "afectats" in summary(results, load_sheets())
    report = make_report(results, {}, comparison, library, FakeLLM())
    assert "[1]" in report and "[99]" not in report.split("<details>")[0]


def test_the_result_in_words_comes_from_the_grades_and_the_ranking():
    from muscledecode.report.words import in_words
    sheets, results = load_sheets(), textbook_case("lama2")
    comparison = compare(results, signs={})
    words = {w["k"]: w["text"] for w in in_words(results, {}, comparison, sheets)}
    assert words["patro"].startswith("Afectació simètrica de predomini a la cuixa")
    assert "l'adductor major (3)" in words["patro"]                              # its grade in the table
    assert words["per_que"].startswith(f"El patró s'assembla més al descrit per a {comparison.top[0].label.split(' (')[0]}")
    assert ("Diferència clara" if comparison.conclusive else "No concloent") in words["confianca"]
    assert "no_avaluables" not in words                                         # every muscle has a grade
