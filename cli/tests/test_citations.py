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
