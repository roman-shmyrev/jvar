"""Section headings. The variants come from the field test on 318 published papers
(docs/field-test/structfield.py): each one was reported as a missing section before 0.6.5."""
import pytest

from jvar_verify import checks, sections


@pytest.mark.parametrize("heading,key", [
    ("2. Experimental Section", "methods"),
    ("3. Experimental", "methods"),
    ("3. Experiment", "methods"),
    ("3. Experimental Details", "methods"),
    ("Materials & methods", "methods"),
    ("Materiel and methods", "methods"),
    ("3. Materials and Experimental Methods", "methods"),
    ("2. Computational Methods and Models", "methods"),
    ("3. Computation and Methodology", "methods"),
    ("2. Simulation Details", "methods"),
    ("Theoretical calculation method", "methods"),
    ("3. Research Design", "methods"),
    ("Экспериментальная часть", "methods"),
    ("2. Results and Discussions", "results"),
    ("RESULTS AND DISCUSSIONS", "results"),
    ("Results & discussion", "results"),
    ("2. Results/Discussions", "results"),
    ("2. Results and Their Discussion", "results"),
    ("2. Results and Discussion of the Developed Mechanisms for n-Alkanes", "results"),
    ("4. Discussions", "discussion"),
    ("4. Conclusions and Future Perspectives", "conclusion"),
    ("5. Conclusions and Limitations", "conclusion"),
    ("8. Conclusions and Prospects for Future Research", "conclusion"),
    ("4. Concluding Remarks", "conclusion"),
    ("Future Prospect and Conclusion", "conclusion"),
    ("Funding Statement", "funding"),
    ("Declaration of competing interest", "competing"),
    ("Conflict of Interest Statement", "competing"),
    ("Code availability", "data"),
    ("Data and code availability", "data"),
    ("Author Contributions", "contributions"),
    ("CRediT authorship contribution statement", "contributions"),
    ("Ethics Statement", "ethics"),
    ("Institutional Review Board Statement", "ethics"),
    ("Supplementary Materials", "supplementary"),
    ("Declaration of generative AI and AI-assisted technologies in the writing process", "ai_use"),
    # second field sample (0.6.16)
    ("2. Materials and Methodology", "methods"),
    ("Research subjects and methods", "methods"),
    ("Methods and study population", "methods"),
    ("Results and Analysis", "results"),
    ("4. Findings and Discussion", "results"),
    ("6. Conclusions, Limitations, Future Direction", "conclusion"),
    ("4. Conclusions, Recommendations, and Future Studies", "conclusion"),
    ("4. Discussion, Conclusions, and Perspectives", "conclusion"),
])
def test_heading_variants(heading, key):
    assert sections.classify(heading) == key


@pytest.mark.parametrize("text", [
    "Conclusions: the model reproduces the measured rates within 5%.",
    "Experimental design was a full factorial with three replicates per run",
    "Results of the sensory panel",
    "Statistical methods",
])
def test_sentences_and_subsections_are_not_headings(text):
    assert sections.classify(text) is None


def test_back_matter_is_not_counted_with_the_conclusions():
    paras = ["Title", "Abstract", "A short abstract.", "Introduction", "Text " * 10, "Methods", "Text " * 10,
             "Results", "Text " * 10, "Conclusions", "Short conclusion.",
             "Author Contributions", "Contrib " * 300, "Funding Statement", "Fund " * 300,
             "Supplementary Materials", "Supp " * 300, "References", "1. Ref A. Title. J. 2020;1:1."]
    sec = sections.split(paras)
    assert sec["conclusion"] == ["Short conclusion."]
    chk = checks.structure(sec, word_limit=100)
    assert next(i for i in chk.items if i.label.startswith("Length")).status == "pass"


def test_numbered_ethics_subsection_stays_in_the_methods():
    paras = ["Title", "Abstract", "A short abstract.", "1. Introduction", "Text " * 10, "2. Methods",
             "2.1. Ethical Considerations", "The protocol was approved by the board.", "2.2. Study Design",
             "Cross-sectional survey.", "3. Results", "Text " * 10, "4. Conclusions", "Short.",
             "Ethics Statement", "Approved.", "References", "1. Ref A. Title. J. 2020;1:1."]
    sec = sections.split(paras)
    assert "The protocol was approved by the board." in sec["methods"]
    assert sec["ethics"] == ["Approved."]
    assert all(i.status == "pass" for i in checks.structure(sec).items if i.label.startswith("Section:"))
