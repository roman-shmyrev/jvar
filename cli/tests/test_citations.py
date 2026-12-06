"""In-text citations against the reference list. The cases come from the field test on published
open-access papers (docs/field-test/citfield.py): each one was a false report before 0.6.3."""
from jvar_verify import citations, refs


def _check(body, ref_paras, order_text=None):
    c = citations.check(body, refs.parse(ref_paras), order_text=order_text)
    return {i.label: i for i in c.items}, c


def _status(items, start):
    return next(i.status for label, i in items.items() if label.startswith(start))


NUMBERED = [f"{n}. Author{n} A. Title of paper {n}. J. Food Sci. 2020;{n}:1–9." for n in range(1, 6)]


def test_numeric_all_cited_in_order():
    items, c = _check("Text [1]. More [2,3] and [4–5].", NUMBERED)
    assert {i.status for i in items.values()} == {"pass"}
    assert "5 distinct" in c.summary


def test_numeric_missing_and_uncited():
    items, _ = _check("Text [1]. More [2,3] and [7].", NUMBERED)
    assert _status(items, "Citations pointing") == "fail"
    assert "7" in items["Citations pointing to non-existent references"].note
    assert items["References never cited in the text"].note == "4, 5"


def test_numeric_statistics_in_brackets_are_not_citations():
    body = "Text [1–5]. Trust differed (F[1, 114] = 4.64, p = 0.033)."
    items, _ = _check(body, NUMBERED)
    assert _status(items, "Citations pointing") == "pass"


def test_numeric_intervals_grants_and_symbols_are_not_citations():
    body = ("Text [1–5]. Data were normalised to the [0, 1] range. Funding: grant QJHKY [2021] 002. "
            "The net symbol is [4181]; channels along [001].")
    items, _ = _check(body, NUMBERED)
    assert _status(items, "Citations pointing") == "pass"
    assert _status(items, "Numbering follows") == "pass"


def test_numeric_short_numbered_reference_is_kept():
    paras = NUMBERED[:4] + ["5. Sorghum 2024."]
    items, _ = _check("Text [1–5].", paras)
    assert _status(items, "Citations pointing") == "pass"


def test_numeric_order_ignores_references_first_cited_in_tables():
    running = "Intro [1,2]. Results [4]. Discussion [5]."
    tables = "Sample Ref A [3] B [4]"
    items, _ = _check(running + "\n" + tables, NUMBERED, order_text=running)
    assert _status(items, "Numbering follows") == "pass"


def test_numeric_order_names_the_jump():
    items, _ = _check("Intro [1,2]. Then [4]. Later [3]. End [5].", NUMBERED)
    assert _status(items, "Numbering follows") == "warn"
    assert "reference 4 is cited before reference 3" in items["Numbering follows order of first citation"].note


AY = [
    "Crowe‐White, K. M. , S. E. Jung , and A. Bragg . 2023. “Functional foods.” Nutrients 15: 1.",
    "Soleymani Majd, N. , S. Coe , and P. Thondre . 2023. “Gum.” Foods 12: 3.",
    "Felix da Silva, D. , D. Tziouri , and L. Ahrné . 2020. “Powders.” J. Food Eng. 4: 5.",
    "Al Hagbani, T. , and S. Nazzal . 2018a. “Chewing gums.” Int. J. Pharm. 1: 2.",
    "Al Hagbani, T. , and S. Nazzal . 2018b. “Texture.” Int. J. Pharm. 2: 3.",
    "Ozturkoglu‐Budak, S. , C. Akal , and A. Yetisemiyen . 2016. “Nuts.” Food Chem. 3: 4.",
    "De La Hera, E. , B. Oliete , and M. Gómez . 2013. “Batter.” Food Bioprocess Tech. 6: 7.",
    "Food and Agriculture Organization (FAO) . 2003. Human Energy Requirements. FAO.",
    "National Institutes of Health (NIH) . n.d.‐b. “Food Record at a Glance (2020 update).” NIH.",
    "Daniel, J. B. , H. Van Laar , and D. Sauvant . 2020. “Rations evaluated by NRC (2001) and INRA.” Animal 14: 1.",
    "GBD 2015 Obesity Collaborators , A. Afshin , et al. 2017. “Health effects of overweight.” NEJM 377: 13.",
    "Janhøj, T. , M. B. Frøst , and R. Ipsen . (2008). Sensory characteristics. Food Hydrocoll. 22: 798.",
    "O’Brien, R. D. 2008. Fats and Oils. CRC Press.",
    "Nawawi N.I.M., Ijod G., Abas F. Influence of drying. Food Chem. 2023;1:2.",
]
AY_BODY = (
    "Functional foods matter (Crowe‐White et al. 2023). Colour was darker (Soleymani Majd et al. 2023). "
    "Particle density (Felix da Silva et al. 2020). Gums (Al Hagbani and Nazzal 2018a; Al Hagbani and Nazzal 2018b). "
    "Consistent with Öztürkoğlu Budak et al. (2016). Batter rose (De La Hera, Oliete, and Gómez 2013). "
    "Energy needs (Food and Agriculture Organization (FAO) 2003). A food record (National Institutes of Health (NIH) n.d.‐b). "
    "Protein (Daniel et al. 2020). Obesity (GBD 2015 Obesity Collaborators 2017). "
    "Texture (Janhoj et al., 2008). Oils (O'Brien, 2008). Drying (Nawawi et al., 2023a). "
    "In 2023, apple output rose. Analyses ran between August and December 2023 (UV 1900i, Shimadzu). "
    "Procedures followed Directive 2010/63/UE and certificate TR 2023 003533. Graphs: (Version 2025b, Origin)."
)


def test_author_year_field_cases_all_match():
    items, c = _check(AY_BODY, AY)
    assert _status(items, "Citations without") == "pass", items["Citations without a matching reference (author + year)"].note
    assert _status(items, "References never cited") == "pass", items["References never cited in the text"].note
    assert f"{len(AY)} of {len(AY)}" in c.summary


def test_author_year_real_mismatches_still_found():
    body = AY_BODY + " Earlier work (Sharme et al., 2019; Ning et al., 2022)."
    paras = AY + ["Sharma S., Cheng S.F. Efficacy of encapsulation. Food Chem. 2019;3:4.",
                  "Ning J., Hou G.G. Effect of green tea powder. Food Chem. 2017;5:6."]
    items, _ = _check(body, paras)
    note = items["Citations without a matching reference (author + year)"].note
    assert "Sharme et al., 2019" in note and "Ning et al., 2022" in note
    assert _status(items, "References never cited") == "warn"


def test_year_of_publication_is_parsed_from_the_right_place():
    r = refs.parse([
        "Daniel, J. B. , H. Van Laar . 2020. “Evaluated by NRC (2001).” Animal 14: 1.",
        "GBD 2015 Obesity Collaborators , A. Afshin , et al. 2017. “Health effects.” NEJM 377: 13.",
        "Codex Alimentarius, FAO. Standard for named vegetable oils CXS 210-1999 2023.",
        "Frankel E.N. In: Lipid oxidation. Woodhead Publishing; Cambridge: 2012. Methods to determine.",
        "National Institutes of Health (NIH) . n.d.‐a. “Recall (2020 update).” NIH.",
        "Gurdian, C. E. , D. D. Torrico . 2021a. “Insects.” Foods 10: 1.",
    ])
    assert [x.year for x in r] == ["2020", "2017", "2023", "2012", "n.d.-a", "2021a"]
    assert [x.first_author for x in refs.parse(["Öztürkoğlu Budak, S. 2016. Nuts. Food Chem. 3: 4.",
                                                "Al Hagbani, T. 2018. Gums. Int. J. Pharm. 1: 2."])] == ["Öztürkoğlu", "Hagbani"]


# --- second field sample (0.6.15): numbers in parentheses, odd brackets, Vancouver years, organisations


def test_numbers_in_parentheses_are_citations():
    body = ("Earlier studies (1, 2) found this. Tables (3) and reviews (4-5) agree. "
            "As in Eq. (2), r (65) = 0.41 and n = (3).")
    items, c = _check(body, NUMBERED)
    assert "parentheses" in c.summary
    assert _status(items, "References never cited") == "pass", items["References never cited in the text"].note


def test_numbers_in_parentheses_uncited_reference_is_found():
    items, c = _check("Earlier studies (1, 2) found this. Later (3). Also (4) and Eq. (5).", NUMBERED)
    assert "parentheses" in c.summary
    assert items["References never cited in the text"].note == "5"


def test_odd_brackets_and_table_ranges():
    body = "Text [1,]. More [2,,3] and [4]. Mean 17.9 ± 9.15 [5, 53]. ANKOM[220] analyser. Also [5]."
    items, _ = _check(body, NUMBERED)
    assert _status(items, "Citations pointing") == "pass"
    assert _status(items, "References never cited") == "pass"


def test_year_after_vancouver_journal_and_at_the_end():
    r = refs.parse(["Millward DJ. Protein requirements 2050 scenarios. Br J Nutr 2012;108:S3–21.",
                    "Grand View Research. Plant-based meat market report 2030. 2023. https://example.org"])
    assert [x.year for x in r] == ["2012", "2023"]


def test_organisation_acronyms_and_sharp_s():
    paras = ["Intergovernmental Panel on Climate Change. 2023. Climate Change 2023. IPCC, Geneva.",
             "Food and Agriculture Organization of the United Nations, World Health Organization. 2019. Sustainable diets. Rome.",
             "United States Department of Agriculture. 2020. FoodData Central. USDA.",
             "Reißner, A. M. , and S. Al-Hamimi . 2019. “Composition.” Food Funct. 10: 1.",
             "Russo, V. , L. Fontanesi , E. Scotti , F. Tazzoli , S. Dall'Olio , and R. Davoli . 2007. “Genes.” J. Anim. Sci. 1: 2."]
    body = ("Emissions (IPCC 2023). Diets (FAO and WHO 2019). Data (USDA 2020). Fibre (Reiβner et al. 2019). "
            "Genes (Russo, Fontanesi, Scotti, Tazzoli, & Stefania Dall'Olio, and Roberta Davoli., 2007).")
    items, _ = _check(body, paras)
    assert _status(items, "Citations without") == "pass", items["Citations without a matching reference (author + year)"].note
    assert _status(items, "References never cited") == "pass", items["References never cited in the text"].note


# --- superscript citations and Word's automatic numbering (.docx); cases from the field test (0.6.4)

from jvar_verify import extract, run  # noqa: E402


def _j(*pieces):
    return extract.cite_join(pieces)


def test_superscript_citations_are_bracketed():
    T, F = True, False
    assert _j(("Rice is a staple food", F), ("1,2", T), (". Starch", F), ("3–5", T), (".", F)) == \
        "Rice is a staple food[1,2]. Starch[3–5]."
    # after numbers, short names and symbols, after a space, a group with a plain comma, alone in a cell
    assert _j(("at 37 °C", F), ("39", T), ("; by 2045", F), ("1", T), ("; vitamin E", F), ("14", T),
              ("; HEI2020", F), ("25", T), ("; about 10%", F), ("59,60", T), ("; peptides ", F), ("44", T),
              ("; livestock.", F), ("4", T), (", ", F), ("7", T)) == \
        "at 37 °C[39]; by 2045[1]; vitamin E[14]; HEI2020[25]; about 10%[59,60]; peptides[44]; livestock.[4], [7]"
    assert _j(("98", T)) == "[98]"


def test_superscripts_that_are_not_citations_stay():
    T, F = True, False
    text = _j(("density 1.2 g/cm", F), ("3", T), (", area 2 m", F), ("2", T), (", R", F), ("2", T),
              (" = 0.99, 10", F), ("5", T), (" CFU, 2.1 × 10", F), ("12", T), (", s", F), ("−1", T),
              (", Fe", F), ("3+", T), (", ", F), ("129", T), ("Xe and ", F), ("13", T), ("C NMR", F))
    assert "[" not in text


def _docx(path):
    import docx
    d = docx.Document()
    d.add_paragraph("Superscript citations in a food study")
    p = d.add_paragraph("Anna Ivanova")
    p.add_run("1").font.superscript = True
    p.add_run(", Petr Petrov")
    p.add_run("2").font.superscript = True
    d.add_paragraph("Introduction")
    p = d.add_paragraph("Rice is a staple food")
    p.add_run("1,2").font.superscript = True
    p.add_run(". Starch was studied at 37 °C")
    p.add_run("3").font.superscript = True
    p.add_run("; density 1.2 g/cm")
    p.add_run("3").font.superscript = True
    p.add_run(" and 10")
    p.add_run("6").font.superscript = True
    p.add_run(" CFU/g.")
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text = "Sample", "Ref."
    t.cell(1, 0).text, t.cell(1, 1).text = "Rice flour", "5"
    t2 = d.add_table(rows=1, cols=2)
    t2.cell(0, 0).text = "Moisture"
    t2.cell(0, 1).paragraphs[0].add_run("4").font.superscript = True
    d.add_paragraph("References")
    for i in range(1, 6):
        d.add_paragraph(f"Author{i} A, Writer B. Title of paper number {i}. Food Chem. 2020;{i}:1-9.",
                        style="List Number")
    d.save(path)


def test_docx_superscripts_and_automatic_numbering(tmp_path):
    f = tmp_path / "sup.docx"
    _docx(f)
    ms = extract.load(f)
    assert ms.paragraphs[-1].startswith("5. Author5")  # Word's numbering is part of the text
    assert "food[1,2]" in " ".join(ms.cite_paragraphs) and "g/cm3" in " ".join(ms.cite_paragraphs)
    assert "food1,2" in " ".join(ms.paragraphs)  # other checks read the text as it is
    c = next(c for c in run(f, online=False)["checks"] if c["key"] == "citations")
    assert c["summary"] == "Numeric style: 5 distinct references cited, 5 listed"
    assert {i["status"] for i in c["items"]} == {"pass"}  # affiliation marks 1, 2 are not citations


def test_reference_column_of_a_table():
    tables = [[["Sample", "Value", "Ref."], ["A", "120", "12"], ["B", "240", "3, 5"]],
              [["Source", "df"], ["Error", "120"]]]
    assert citations.table_citations(tables) == "[12] [3, 5]"
