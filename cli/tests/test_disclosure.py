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


# ----------------------------------------------------------------------------------------- third field test (0.6.17)
# discfield.py on 555 new papers: funding stated only in the Methods was not found.

@pytest.mark.parametrize("sentence", [
    "Written consent was obtained from all adolescents and their parents. The study was supported by the Scientific "
    "Research Projects Unit of Erciyes University (project no: TDK-2022-12042).",
    "This work was financially supported by the National Natural Science Foundation of China.",
    "Sampling was funded in part by the Ministry of Agriculture under grant No. 2021-AB-117.",
])
def test_funding_in_the_main_text_is_found(sentence):
    it = _items(_paper(body=[sentence]))
    assert it["Funding statement"].status == "pass"
    assert "main text" in it["Funding statement"].note


@pytest.mark.parametrize("sentence", [
    "This finding is supported by the literature on the acceptance of insects in animal feed.",
    "Participants were informed about the study, with no financial incentives provided.",
    "The model is supported by the data in Table 2 (2019).",
    "Ethical approval was granted by the committee (No. 09/71).",
    "The hypothesis was supported by the results of experiment 2 (n = 12345).",
])
def test_words_in_the_main_text_are_still_not_a_funding_statement(sentence):
    assert _items(_paper(body=[sentence]))["Funding statement"].status == "warn"


def test_data_sharing_and_disclosure_headings_after_the_conclusions():
    # Dove Medical Press: the statements stood inside the Conclusions and were not found
    back = ["Data Sharing Statement",
            "The datasets generated and used in this current study are available from the corresponding author on "
            "reasonable request.",
            "Disclosure", "The authors have no conflicts of interest with respect to this study."]
    it = _items(_paper(back=back))
    assert it["Data availability statement"].status == "pass"
    assert it["Competing interests statement"].status == "pass"


def test_funding_in_a_reference_title_is_not_a_statement():
    refs = ["1. Smith J. This study was supported by the national grant programme: lessons. J Food Sci. 2020;1:1."]
    assert _items(_paper(refs=refs))["Funding statement"].status == "warn"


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


# ----------------------------------------------------------------------------------------- second field test (0.6.14)
# docs/field-test/aifield.py: 123 papers with an AI-use statement, a statement that no AI was used, or AI as a topic.

@pytest.mark.parametrize("sentence", [
    "As AI technology has obvious advantages over traditional chemical sensors, this paper will focus on the research "
    "progress of AI technology-assisted food freshness detection methods.",
    "We aimed to explore the potential role of AI in predicting the risk for malnutrition in cancer survivors.",
    "With the launch of ChatGPT in recent years, this subject has gained popularity and is now often discussed "
    "globally and is being implemented in a variety of sectors, including academia.",
    "We developed a rapid process that used colorimetric methods and artificial intelligence image preprocessing.",
    "A Gemini C18 (Phenomenex, USA), 5 μm, 150 mm × 4.6 mm chromatographic column was applied.",
])
def test_ai_as_a_research_topic_or_a_column_name_is_not_a_statement(sentence):
    assert _items(_paper(body=[sentence]))["AI-use statement"].status == "fail"


@pytest.mark.parametrize("sentence", [
    "The authors did not use generative AI tools in preparing this work.",
    "We did not use any types of AI and AI-assisted technologies in the writing process.",
    "No generative AI was used writing this text.",
])
def test_statement_that_no_ai_was_used(sentence):
    backs = [["Declaration of generative AI in scientific writing", sentence]]
    if len(sentence) > 60:  # a shorter paragraph without a heading of its own is not taken for a statement
        backs.append(["Acknowledgements", sentence])
    for back in backs:
        it = _items(_paper(back=back))
        assert it["AI-use statement"].status == "pass", back
        assert "no AI tool was used" in it["AI-use statement"].note
        assert it["Tools / models named"].status == "info"
        assert "Role of AI described" not in it and "Human accountability stated" not in it


def test_a_short_statement_is_not_taken_for_a_heading():
    from jvar_verify import sections
    assert sections.classify("The authors did not use generative AI tools in preparing this work.") is None
    assert sections.classify("Declaration of generative AI in scientific writing") == "ai_use"


def test_not_used_except_is_a_use():
    s = ("During the preparation of this work, the authors did not use any generative AI or AI-assisted technologies, "
         "except for a language editor (Paper Pal).")
    it = _items(_paper(back=["Use of AI tools", s]))
    assert "no AI tool was used" not in it["AI-use statement"].note
    assert it["Tools / models named"].status == "pass" and it["Tools / models named"].note == "Paper Pal"


@pytest.mark.parametrize("sentence, names", [
    ("During the preparation of this work the author used AI service in order to improve the language quality.", ""),
    ("During the preparation of this work, the authors used DeepL (DeepL SE, Cologne, Germany) to improve readability "
     "and language.", "DeepL"),
    ("During the preparation of this manuscript, the authors used Wordvice AI for grammar checking.", "Wordvice AI"),
    ("During the preparation of this work the authors used OpenAI (https://chat.openai.com) in order to improve "
     "language.", "OpenAI"),
    ("The authors used chatGPT and deepseek to polish the English of the manuscript.", "chatGPT, deepseek"),
])
def test_only_real_names_count_as_named_models(sentence, names):
    it = _items(_paper(back=["Acknowledgements", sentence]))
    assert it["AI-use statement"].status == "pass"
    tools = it["Tools / models named"]
    if names:
        assert tools.status == "pass" and tools.note == names
    else:
        assert tools.status == "warn" and tools.note.startswith("no model named")


def test_reviewed_by_the_authors_is_accountability():
    s = ("Generative AI was used to assist with language editing during manuscript revision. All text produced by the "
         "AI was critically reviewed by the authors.")
    assert _items(_paper(back=["Use of AI", s]))["Human accountability stated"].status == "pass"
