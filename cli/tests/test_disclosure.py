"""Disclosure statements. The cases come from the field test on 318 published papers
(docs/field-test/discfield.py): before 0.6.6, 25 papers were reported as having an AI-use statement they do not have
("Codex Alimentarius", "artificial intelligence" as a research topic or in a reference title), and words in the body
("financial losses", CRediT "Funding acquisition") were taken for a funding statement."""
import pytest

from jvar_verify import checks, sections


def _items(paras):
    sec = sections.split(paras)
    chk = checks.disclosure("\n".join(paras), sec)
    return {i.label: i for i in chk.items}


def _paper(body=(), back=(), refs=("1. Smith J. Title. J Food Sci. 2020;1:1.",)):
    return ["A study of drying", "Abstract", "We dried apples.", "Keywords: drying; kinetics; apples",
            "1. Introduction", *body, "2. Materials and Methods", "Samples were dried at 60 °C.",
            "3. Results", "Rates are in Table 1.", "4. Conclusions", "Drying is fast.", *back, "References", *refs]


@pytest.mark.parametrize("sentence", [
    "The acid value should not exceed 4 mg KOH/g according to the Codex Alimentarius [38], which was used as reference.",
    "Samples were analysed by AOAC 2002.02 and Codex Type 2 methods, as used in earlier studies.",
    "They concluded that artificial intelligence models effectively predict the drying kinetics of stevia leaves.",
    "Llama milk was used as the control sample in all runs.",
    "Claude Bernard used the term milieu intérieur in 1865.",
])
def test_ai_as_a_topic_or_a_false_name_is_not_a_statement(sentence):
    it = _items(_paper(body=[sentence]))
    assert it["AI-use statement"].status == "fail"


def test_ai_in_a_reference_title_is_not_a_statement():
    refs = ["1. Lumakso F. Artificial intelligence in fat and oil products: quality control was used. Foods 2025;1:1.",
            "2. Sun Q. Combined LF-NMR and artificial intelligence. Food Chem. 2024;2:2."]
    it = _items(_paper(refs=refs))
    assert it["AI-use statement"].status == "fail"


@pytest.mark.parametrize("sentence", [
    "During the preparation of this work, the authors used GPT-v.5 (OpenAI) in order to improve the readability and "
    "language of the manuscript. After using this tool, the authors reviewed the content and take full responsibility.",
    "The language model Claude (Anthropic, claude-opus-5-5) was used to check the spreadsheet formulas and to edit the "
    "English; the author re-derived the equation, checked every number, and is responsible for the content.",
    "In this work we used a large language model to write the Python code that fits the rate constants; every result "
    "was checked by the authors.",
])
def test_ai_use_statement_is_found(sentence):
    it = _items(_paper(back=["Use of AI tools", sentence]))
    assert it["AI-use statement"].status == "pass"
    # also without a heading of its own
    it = _items(_paper(back=["Acknowledgements", "We thank the technicians.", sentence]))
    assert it["AI-use statement"].status == "pass"


def test_words_in_the_body_are_not_declarations():
    body = ["One of the main challenges remains the financial losses caused by microbial spoilage.",
            "Partnerships with governments and innovative funding models are essential.",
            "There is little data available to predict the outcome a priori."]
    back = ["Author Contributions", "A.B.: Conceptualization, Funding acquisition, Writing – original draft."]
    it = _items(_paper(body=body, back=back))
    assert it["Funding statement"].status == "warn"
    assert it["Data availability statement"].status == "warn"


@pytest.mark.parametrize("back", [
    ["Funding", "The authors have nothing to report."],
    ["Funding: This research received no external funding."],
    ["Acknowledgements", "The authors acknowledge support from the Zhejiang Provincial Natural Science Foundation of "
                         "China (LTGN23C200008)."],
    ["Acknowledgements", "This study was financially supported by the United Arab Emirates University."],
])
def test_funding_statement_is_found(back):
    assert _items(_paper(back=back))["Funding statement"].status == "pass"


@pytest.mark.parametrize("back", [
    ["Data Availability Statement", "Not applicable."],
    ["Data Availability Statement", "Data are contained within the article."],
    ["Data Availability Statement: The original contributions presented in the study are included in the article."],
])
def test_data_statement_is_found(back):
    assert _items(_paper(back=back))["Data availability statement"].status == "pass"


def test_inline_conflict_statement_after_the_conclusions():
    it = _items(_paper(back=["Conflicts of Interest: The authors declare no conflicts of interest."]))
    assert it["Competing interests statement"].status == "pass"
