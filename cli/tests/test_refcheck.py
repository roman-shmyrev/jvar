"""Reference checker: control set (spec), labelled calibration set, and unit rules.
Run:  cd verify && python -m pytest -q tests"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from replay import CONTROL, Replay, fixed_now  # noqa: E402

from jvar_verify import refcheck  # noqa: E402

CONTROL_SET = json.loads(CONTROL.read_text(encoding="utf-8"))
from paths import LABELED as _LABELED_PATH  # noqa: E402
LABELED = json.loads(_LABELED_PATH.read_text(encoding="utf-8"))["cases"] if _LABELED_PATH else []  # private set, not published
I18N = refcheck.load_i18n()


def run(text: str, replay: Replay | None = None, search: bool = False) -> dict:
    return refcheck.check_text(text, replay or Replay(), fixed_now, search=search)


def assert_record(rec: dict, exp: dict, text: str) -> None:
    for key in ("category", "doiFormat", "doi", "dupOf", "partial"):
        if key in exp:
            assert rec.get(key) == exp[key], (key, rec.get(key), exp[key])
    if "outcome" in exp:
        assert (rec.get("registry") or {}).get("outcome") == exp["outcome"]
    if "headline" in exp:
        assert rec["headline"]["code"] == exp["headline"]
    for code in exp.get("notHeadline", []):
        assert rec["headline"]["code"] != code
    for f, st in (exp.get("fields") or {}).items():
        assert rec["fields"][f]["status"] == st, (f, rec["fields"][f]["status"], st, rec["fields"][f]["explanation"])
    codes = [m["code"] for m in rec["messages"]] + [rec["headline"]["code"]]
    for code in exp.get("messages", []):
        assert code in codes, (code, codes)
    if "notChecked" in exp:
        assert rec["notChecked"] == exp["notChecked"]
    if exp.get("rawIsInput"):
        assert rec["raw"] == text.strip() and len(rec["raw"]) > 500


@pytest.mark.parametrize("case", CONTROL_SET["cases"], ids=[c["id"] for c in CONTROL_SET["cases"]])
def test_control_case(case):
    rp = Replay()
    res = run(case["input"], rp, search=case.get("search", False))
    recs = res["records"]
    assert len(recs) == len(case["expect"])
    for rec, exp in zip(recs, case["expect"]):
        assert_record(rec, exp, case["input"])
    if "requests" in case:
        assert len(rp.calls) == case["requests"], rp.calls
    for k, v in (case.get("summary") or {}).items():
        assert res["summary"][k] == v
    # exclusive categories always add up to the number of records
    assert sum(res["summary"]["counts"].values()) == res["summary"]["records"] == len(recs)


def test_no_text_ever_says_does_not_exist():
    """Release criterion: a valid DOI is never declared non-existent; no message claims non-existence at all."""
    for lang in ("ru", "en"):
        for code, text in I18N[lang]["msg"].items():
            low = text.lower()
            if "не существует" in low:
                assert "не означает, что doi не существует" in low, code
            if "does not exist" in low:
                assert "does not mean the doi does not exist" in low, code


def test_positive_text_is_limited_to_checked_fields():
    rec = run(CONTROL_SET["cases"][0]["input"])["records"][0]
    text = " ".join(refcheck.render_message(m, "ru", I18N) for m in [rec["headline"]] + rec["messages"])
    assert "Совпали проверяемые поля" in text
    assert "Соавторы, журнал, том и страницы не проверялись. Содержание работы не оценивалось." in text
    assert "Подтвержд" not in text and "вся запись" not in text


def test_retry_after_failure_updates_without_duplicates():
    text = "Krieger IM, Dougherty TJ (1959) A mechanism for non-Newtonian flow in suspensions of rigid spheres. https://doi.org/10.1122/1.548848"
    url = refcheck.crossref_url("10.1122/1.548848")
    first = run(text, Replay(extra={url: {"status": 503}}))
    assert first["records"][0]["category"] == "incomplete"
    second = run(text, Replay())
    assert len(second["records"]) == 1 and second["records"][0]["category"] == "match"


def test_network_exception_is_technical_and_run_continues():
    def boom(url):
        if "1.548848" in url:
            raise OSError("socket closed")
        return Replay()(url)
    text = CONTROL_SET["cases"][0]["input"] + "\n" + "Leiper JB (2015) Fate of ingested fluids: factors affecting gastric emptying and intestinal absorption of beverages in humans. https://doi.org/10.1093/nutrit/nuv032"
    res = refcheck.check_text(text, boom, fixed_now)
    assert [r["category"] for r in res["records"]] == ["incomplete", "match"]


@pytest.mark.parametrize("raw,doi", [
    ("x https://doi.org/10.1016/S0927-7757(03)00059-1.", "10.1016/S0927-7757(03)00059-1"),
    ("(see https://doi.org/10.1093/nutrit/nuv032)", "10.1093/nutrit/nuv032"),
    ("doi:10.1000/182;", "10.1000/182"),
    ("https://doi.org/10.1002%2F(SICI)1097-0258", "10.1002/(SICI)1097-0258"),
    ("10.1234/abc[1]x.", "10.1234/abc[1]x"),
])
def test_doi_cleaning(raw, doi):
    assert refcheck.find_doi(raw)["doi"] == doi


def test_split_rules():
    sp = refcheck.split_records("\n\n  \nA one\n\n")
    assert sp["records"] == []          # empty lines and junk never become sources
    sp = refcheck.split_records("Список литературы\nKrieger IM (1959) Title words here. https://doi.org/10.1122/1.548848\n"
                                "Krieger IM (1959) Title words here. https://doi.org/10.1122/1.548848")
    assert len(sp["records"]) == 2     # duplicates kept, order kept
    assert sp["records"][0]["n"] == 1 and sp["records"][1]["n"] == 2


def test_typography_does_not_create_false_differences():
    base = "Krieger IM, Dougherty TJ (1959) A mechanism for non‐Newtonian flow in suspensions of rigid spheres. https://doi.org/10.1122/1.548848"
    for variant in (base, base.upper().replace("HTTPS://DOI.ORG/10.1122/1.548848", "https://doi.org/10.1122/1.548848"),
                    base.replace("A mechanism", "«A mechanism").replace("spheres.", "spheres»."),
                    base.replace("non‐Newtonian", "non–Newtonian")):
        rec = run(variant)["records"][0]
        assert rec["fields"]["title"]["status"] == "match", variant


# ---------------------------------------------------------------- labelled calibration set
SAFE = {"positive", "negative", "missing", "unchecked"}


@pytest.mark.parametrize("case", [c for c in LABELED if c["kind"] in SAFE], ids=lambda c: c["id"])
def test_labeled_exact(case):
    rec = run(case["input"])["records"][0]
    for f in ("title", "firstAuthor", "year"):
        assert rec["fields"][f]["status"] == case["expect"][f], (f, rec["fields"][f])
    assert rec["category"] == case["expect"]["category"]


@pytest.mark.skipif(not LABELED, reason="labelled set is private (working copy only)")
def test_labeled_partial_title_corruption_never_differs_falsely_and_rarely_matches():
    """Partly replaced titles must not be called 'match' once 40% or more of the words are replaced."""
    for c in LABELED:
        if c["kind"] in ("partial40", "partial60"):
            rec = run(c["input"])["records"][0]
            assert rec["fields"]["title"]["status"] != "match", c["id"]
            assert rec["category"] != "match", c["id"]


# ------------------------------------------------------------------ field test of styles, 0.6.19 (docs/field-test/stylemanual.py)
@pytest.mark.parametrize("raw, author, title", [
    # APA: the last co-author after ", &" with a hyphenated surname was taken for the title
    ("de Carlos Fraile, L., Crespo-Cebada, E., Mirón-Sanguino, Á. S., & Díaz-Caro, C. (2023). Is Investor Behavior on "
     "Sustainable Products Heterogeneous? Econ. Bus. Lett., 12, 115–120.", "de Carlos Fraile",
     "Is Investor Behavior on Sustainable Products Heterogeneous?"),
    ("Romero-del-Castillo, J. A., Mendoza-Hurtado, M. (2022). Local-based k values. Eng. Appl., 116, 1.",
     "Romero-del-Castillo", "Local-based k values"),
    ("Hebling e Tavares, J. P., da Silva Medeiros, M. L., & Barbin, D. F. (2022). Near-infrared techniques. "
     "J Food Sci, 87, 1943.", "Hebling e Tavares", "Near-infrared techniques"),
    ("Smith, J., & Lee-Wong, K. (2020). Drying of apples. J Food Eng, 1, 1.", "Smith", "Drying of apples"),
])
def test_compound_surnames_and_the_title_after_them(raw, author, title):
    a = refcheck.parse_author(raw)
    assert a["parsed"] == author
    assert refcheck.title_segment(raw, a) == title


@pytest.mark.parametrize("parsed, registry, status, code", [
    ("Özelmas", "�zelmas", "unrecognized", "a_garbled"),        # the registry lost "Ö" to a broken encoding
    ("Andrulionyte", "Andrulionyt�", "unrecognized", "a_garbled"),
    ("Smith", "�ones", "differs", "a_differs"),                  # the other letters do not agree: still another author
    ("Özelmas", "Özelmas", "match", "a_match"),
])
def test_a_surname_garbled_in_the_registry_is_not_another_author(parsed, registry, status, code):
    f = refcheck.compare_author({"state": "ok", "parsed": parsed, "source": parsed}, {"firstAuthor": registry})
    assert (f["status"], f["explanation"]["code"]) == (status, code)


@pytest.mark.parametrize("raw, year", [
    ("Debessa, T., and E. Negera. 2023. “Complementary Food Feeding in Mettu Town, Southwest Ethiopia, 2022.” "
     "BMC Nutrition 9, no. 1: 118.", "2023"),
    ("Anger, H. 1977. “Food Colorimetry. Westport, the Avi Publishing Company, 1975.” Food/Nahrung 21, no. 1: 90–91.", "1977"),
    ('Smith J. "Survey 2019" Foods 2021, 3, 4.', "2021"),
    ("Müller A. „Lebensmittel 2010“ Zeitschrift 2012, 5, 1.", "2012"),   # German quotes close with “: not taken for an opening
])
def test_a_year_inside_a_quoted_title_is_not_the_date(raw, year):
    assert refcheck.parse_year(raw)["parsed"] == year


def test_the_year_right_after_the_authors_wins_over_a_year_ending_the_title():
    raw = "Abebe, L., Yimer, S., 2022. Breakfast Skipping in Ethiopian School-Aged Children, 2019. BMC Nutr. 8, 34."
    assert refcheck.parse_year(raw)["parsed"] == "2022"


@pytest.mark.parametrize("raw, author, title", [
    ("Adcock EW 3rd, Teasdale T, August CS, et al. Human chorionic gonadotropin: its role in lymphocyte suppression. "
     "Science. 1973;181:845-847.", "Adcock", "Human chorionic gonadotropin: its role in lymphocyte suppression"),
    ("Jacobs DR Jr, Mebane IL, Muldoon MF . Report of the conference on low blood cholesterol. Circulation. (1992) 86:1046.",
     "Jacobs", "Report of the conference on low blood cholesterol"),
    ("Peng H-y, Man C-f, Xu J, Fan Y. Elevated homocysteine levels and cardiovascular mortality. J Zhejiang Univ. 2015;16:78.",
     "Peng", "Elevated homocysteine levels and cardiovascular mortality"),
    ("Deepika, Dakal TC, Sharma NK, Maurya PK. Naringenin regulates the reactive oxygen species pathways. Biogerontology. "
     "2022;23:1.", "Deepika", "Naringenin regulates the reactive oxygen species pathways"),
    # initials in capitals are not the second part of a co-author's surname ("Jones AB" is not "Jones AB" + "B")
    ("Smith J, Jones AB, Brown C. A study of browning in stored apples. J. Food Sci. 2020;1:2.",
     "Smith", "A study of browning in stored apples"),
])
def test_suffixes_hyphenated_initials_and_single_names(raw, author, title):
    a = refcheck.parse_author(raw)
    assert a["parsed"] == author
    assert refcheck.title_segment(raw, a) == title


@pytest.mark.parametrize("registry, title", [
    ("REVIEW ARTICLE: The Immune System in Pregnancy: A Unique Complexity", "The Immune System in Pregnancy: A Unique Complexity"),
    ("ORIGINAL ARTICLE: Imbalance of T-cell Transcription Factors", "Imbalance of T-cell Transcription Factors"),
    ("Experimental immunology<br>The influence of vitamin B<sub>12</sub> supplementation on white blood cells",
     "The influence of vitamin B 12 supplementation on white blood cells"),
    ("RETRACTED ARTICLE: Solutions for the sustainability of food production",     # a retraction is kept for the reader
     "RETRACTED ARTICLE: Solutions for the sustainability of food production"),
    ("COVID-19: a review of food safety", "COVID-19: a review of food safety"),
])
def test_section_headings_and_article_type_labels_are_not_the_title(registry, title):
    assert refcheck.registry_title(registry) == title


def test_markup_escaped_twice_in_a_registry_title():
    raw = "Experimental immunology&lt;br&gt;The influence of vitamin B&lt;sub&gt;12&lt;/sub&gt; supplementation on rats"
    assert refcheck.registry_title(raw) == "The influence of vitamin B 12 supplementation on rats"
    assert refcheck.registry_title("Growth at p &lt; 0.05 and n &gt; 3 in yeast") == "Growth at p < 0.05 and n > 3 in yeast"


def test_registry_notices_most_serious_first_and_corrections_left_out():
    m = {"DOI": "10.1/a", "updated-by": [
        {"type": "correction", "DOI": "10.1/c", "source": "publisher", "updated": {"date-parts": [[2020, 1, 2]]}},
        {"type": "expression_of_concern", "DOI": "10.1/e", "source": "publisher", "updated": {"date-parts": [[2021]]}},
        {"type": "retraction", "DOI": "10.1/r", "source": "retraction-watch", "updated": {"date-parts": [[2022, 11, 6]]}}]}
    ups = refcheck.meta_crossref(m)["updates"]
    assert [u["type"] for u in ups] == ["retraction", "expression_of_concern"]
    assert ups[0] == {"type": "retraction", "doi": "10.1/r", "date": "2022-11-06", "source": "retraction-watch"}
    assert ups[1]["date"] == "2021"


def test_a_notice_filed_under_the_works_own_doi_is_not_a_notice_for_another_work():
    m = {"DOI": "10.1007/X-1", "updated-by": [{"type": "retraction", "DOI": "10.1007/x-1", "source": "publisher"}],
         "update-to": [{"type": "retraction", "DOI": "10.1007/x-1"}]}
    meta = refcheck.meta_crossref(m)
    assert meta["noticeFor"] == [] and meta["updates"][0]["type"] == "retraction"


@pytest.mark.parametrize("raw, year", [
    ("Bantle JP, Wylie-Rosett J. Nutrition recommendations for diabetes. Diabetes Care. (2008) 31(Suppl 1):S61–78. "
     "doi: 10.2337/dc08-S061. Erratum in: Diabetes Care. 2010 Aug;33(8):1911.", "2008"),
    ("Ramsden CE, Zamora D. Re-evaluation of the diet-heart hypothesis. BMJ. (2016) 353:i1246. doi: 10.1136/bmj.i1246. "
     "Erratum in: BMJ. 2024 Jun 28;385:q1450.", "2016"),
    ("Smith J. A comment in passing on bread. Foods. 2019;8:1.", "2019"),   # "comment in" inside a title stays
])
def test_a_pubmed_note_about_another_record_is_not_part_of_the_reference(raw, year):
    assert refcheck.parse_year(refcheck.strip_ids(raw))["parsed"] == year


@pytest.mark.parametrize("parsed, authors, status, code", [
    ("O'Gara", [{"name": "WRITING COMMITTEE MEMBERS*", "sequence": "first"},
                {"given": "Patrick T.", "family": "O’Gara", "sequence": "additional"}], "match", "a_after_group"),
    ("Smith", [{"name": "WRITING COMMITTEE MEMBERS*", "sequence": "first"},
               {"given": "Patrick T.", "family": "O’Gara", "sequence": "additional"}], "differs", "a_differs"),
    ("Bouchon", [{"given": "P. B", "family": "OUCHON", "sequence": "first"}], "match", "a_match"),   # a letter moved
    ("Ali", [{"given": "K A", "family": "LI", "sequence": "first"}], "differs", "a_differs"),        # too short to tell
    ("Bouchon", [{"given": "P. B", "family": "Ouchon", "sequence": "first"}], "differs", "a_differs"),  # not in capitals
    # the corresponding author listed first in the registry: the cited first author is second there
    ("Ebrahimpour", [{"given": "H.", "family": "Hosseinzadeh", "sequence": "first"},
                     {"given": "S.", "family": "Ebrahimpour", "sequence": "additional"}], "unrecognized", "a_later"),
    # an organisation and a second author marked first: the cited first author is third
    ("Detchewa", [{"name": "King Mongkut's University of Technology North Bangkok", "sequence": "first"},
                  {"family": "PRASAJAK", "sequence": "first"}, {"family": "DETCHEWA", "sequence": "additional"}],
     "unrecognized", "a_later"),
    # the fourth author: a record listed in reverse is possible, so the author check alone holds it for a person;
    # analyse() turns it back into a difference unless the title is the same work (control cases
    # registry_authors_reversed and registry_authors_reversed_other_title)
    ("Kim", [{"family": "Choi", "sequence": "first"}, {"family": "Han"}, {"family": "Chun"}, {"family": "Kim"}],
     "unrecognized", "a_later"),
    ("Kim", [{"family": "Choi", "sequence": "first"}, {"family": "Han"}, {"family": "Chun"}, {"family": "Park"}],
     "differs", "a_differs"),
])
def test_a_group_listed_first_and_a_letter_moved_into_the_given_names(parsed, authors, status, code):
    f = refcheck.compare_author({"state": "ok", "parsed": parsed, "source": parsed}, refcheck.meta_crossref({"author": authors}))
    assert (f["status"], f["explanation"]["code"]) == (status, code)


def test_the_position_of_a_later_author_is_named():
    meta = refcheck.meta_crossref({"author": [{"family": "Hupperts", "sequence": "first"}, {"family": "Smolders"}]})
    f = refcheck.compare_author({"state": "ok", "parsed": "Smolders", "source": "Smolders"}, meta)
    assert f["explanation"]["params"] == {"position": 2, "first": "Hupperts"}
    dc = refcheck.meta_datacite({"data": {"attributes": {"creators": [{"name": "Hupperts, R."}, {"name": "Smolders, J."}]}}})
    assert dc["families"] == ["Hupperts", "Smolders"]


@pytest.mark.parametrize("seg, registry, code", [
    # the registry has the title only in the language of the paper
    ("The Effect of the Use of Fresh Fruits on Sourdough in Bread Production",
     "EKMEK ÜRETİMİNDE EKŞİ MAYA ÜZERİNE TAZE MEYVELERİN KULLANIMI", "t_translated"),
    ("Variables associated with the consumption of unhealthy foods by children aged from 6 to 23 months",
     "VARIÁVEIS ASSOCIADAS AO CONSUMO DE ALIMENTOS NÃO SAUDÁVEIS POR CRIANÇAS DE 6 A 23 MESES", "t_translated"),
    ("Effect of marination using andaliman fruit extract on total plate count and acceptability of pork",
     "Pengaruh Marinasi Ekstrak Buah Andaliman terhadap Jumlah Total Bakteri dan Daya Terima Daging Babi", "t_translated"),
    # another English work (a DOI of the wrong paper) stays a difference
    ("Food, nutrition, and the prevention of cancer: a global perspective",
     "ABC of Parenteral Nutrition by Pharmacia and Upjohn", "t_differs"),
    # an English registry title without function words is not taken for another language ("Vitamin E")
    ("The role of vitamin D in the immune response of the elderly", "Vitamin E Supplementation Trials Revisited", "t_differs"),
])
def test_a_title_cited_in_english_translation(seg, registry, code):
    rest = "Smith J. " + seg + ". J Food Sci. 2021;10:1-9."
    f = refcheck.compare_title(rest, seg, refcheck.meta_crossref({"title": [registry]}))
    assert f["explanation"]["code"] == code
    assert f["status"] == ("unrecognized" if code == "t_translated" else "differs")


@pytest.mark.parametrize("seg, registry, code", [
    ("Formulation Considerations of Medicated Chewing Gum: A Review",
     "Formulation Consideration of Medicated Chewing Gum: A Review", "t_match_forms"),          # the plural
    ("Recommendations for the use of standardized abbreviations for the former Lactobacillus genera, reclassified in 2020",
     "Recommendations for the use of standardised abbreviations for the former Lactobacillus genera, reclassified in the year 2020",
     "t_match_forms"),                                                                          # British spelling
    ("Antioxidants and Physical Peformance", "Antioxidants and physical performance", "t_match_forms"),  # a letter dropped
    ("Ecosystem services provided by amphibian and reptlies in Neotropical ecosystems",
     "Ecosystem services provided by amphibians and reptiles in Neotropical ecosystems", "t_match_forms"),  # swapped letters
    # short words are not forgiven a letter ("diet" / "dirt"), and other words stay other words
    ("Effects of dirt on growth of rats", "Effects of diet on growth of rats", "t_uncertain"),
    ("Physical activity questionnaire", "Development and Validation of a Pregnancy Physical Activity Questionnaire", "t_differs"),
])
def test_the_same_words_in_another_form(seg, registry, code):
    rest = "Smith J. " + seg + ". J Food Sci. 2021;10:1-9."
    f = refcheck.compare_title(rest, seg, refcheck.meta_crossref({"title": [registry]}))
    assert f["explanation"]["code"] == code


@pytest.mark.parametrize("a, b, near", [
    ("performance", "peformance", True), ("reptiles", "reptlies", True), ("standardised", "standardized", True),
    ("hydrolysis", "hydrolysate", False), ("diet", "dirt", False), ("protein", "proteins", True),
])
def test_one_letter_in_a_long_word(a, b, near):
    assert refcheck._near1(a, b) is near


def test_the_reference_may_give_the_translated_title_of_the_record():
    m = {"title": ["Antalya Ekolojik Koşullarında Bazı Avokado Çeşitlerinin Meyve Özellikleri",
                   "Fruit characteristics of some avocado cultivars in Antalya ecological conditions"]}
    meta = refcheck.meta_crossref(m)
    rest = "Celik C. Fruit characteristics of some avocado cultivars in Antalya ecological conditions. Anadolu J Agr Sci. 2022;37:1."
    f = refcheck.compare_title(rest, None, meta)
    assert (f["status"], f["explanation"]["code"]) == ("match", "t_match_alt")
    assert f["registry"].startswith("Fruit characteristics")
    # a title that matches neither stays a difference
    other = "Celik C. Protein of bee pollen across harvest seasons and storage. Anadolu J Agr Sci. 2022;37:1."
    assert refcheck.compare_title(other, None, meta)["status"] == "differs"


def test_datacite_translated_titles_but_not_subtitles():
    body = {"data": {"attributes": {"titles": [{"title": "Haltbarkeit von Brot"}, {"title": "Shelf life of bread", "titleType": "TranslatedTitle"},
                                               {"title": "a study", "titleType": "Subtitle"}]}}}
    assert refcheck.meta_datacite(body)["altTitles"] == ["Shelf life of bread"]


@pytest.mark.parametrize("parsed, created, status, code", [
    ("2024", 2024, "unrecognized", "y_created"),   # online in 2024, the issue in 2026
    ("2023", 2024, "differs", "y_differs"),        # neither the issue nor the registration year
    ("2024", None, "differs", "y_differs"),
])
def test_a_year_of_online_publication_ahead_of_the_issue(parsed, created, status, code):
    m = {"published-print": {"date-parts": [[2026, 3]]}, "issued": {"date-parts": [[2026, 3]]}}
    if created:
        m["created"] = {"date-parts": [[created, 12, 23]]}
    f = refcheck.compare_year({"state": "ok", "parsed": parsed, "source": parsed}, refcheck.meta_crossref(m))
    assert (f["status"], f["explanation"]["code"]) == (status, code)


@pytest.mark.parametrize("rest, group, ok", [
    ("EFSA PPR Panel (EFSA Panel on Plant Protection Products and their Residues), 2013. Guidance on tiered risk.",
     "EFSA Panel on Plant Protection Products and their Residues (PPR)", True),
    # the panel by its abbreviation, the rest of the name written another way
    ("EFSA (CONTAM). Scientific opinion on arsenic in food. EFSA J. (2009) 7:1351.",
     "EFSA Panel on Contaminants in the Food Chain (CONTAM)", True),
    ("EFSA NDA Panel. Scientific opinion on health benefits of seafood. EFSA J. (2014) 12:3761.",
     "EFSA Dietetic Products, Nutrition, and Allergies (NDA)", True),
    ("European Food Safety Authority Panel on Food Additives and Nutrient Sources Added to Food (ANS) . 2010. Opinion.",
     "EFSA Panel on Food Additives and Nutrient Sources added to Food (ANS)", True),
    # another panel of the same body: the abbreviation differs
    ("EFSA (CONTAM). Scientific opinion on dietary reference values for molybdenum. EFSA J. (2013) 11:3333.",
     "EFSA Panel on Dietetic Products, Nutrition, and Allergies (NDA)", False),
    # the abbreviation alone, with no other word of the name, is not enough
    ("NDA 2013. Scientific opinion on dietary reference values.", "EFSA Panel on Dietetic Products, Nutrition, and Allergies (NDA)", False),
    ("EFSA (European Food Safety Authority), 2007. Opinion of the Scientific Panel.", "European Food Safety Authority (EFSA)", True),
    ("American Diabetes Association, Bantle JP, Wylie-Rosett J. Nutrition recommendations.", "American Diabetes Association", True),
    ("OECD 219 . Sediment-Water Chironomid Toxicity Using Spiked Water. 2004.", "OECD", True),
    # a word of the name is missing ("Novel Foods"): not the same organisation for sure
    ("EFSA Panel on Nutrition , Allergens, F., D. Turck, et al. 2021a. Safety of dried yellow mealworm.",
     "EFSA Panel on Nutrition, Novel Foods and Food Allergens (NDA)", False),
    # the words are in the title, far from the start
    ("WHO Child Growth Standards based on length/height. Weight and age. Acta Paediatr Suppl. 2006.",
     "WHO Multicentre Growth Reference Study Group", False),
    ("Smith J. The OECD in food policy. Foods. 2020.", "OECD", False),   # one word must open the reference
])
def test_an_organisation_as_the_first_author(rest, group, ok):
    meta = refcheck.meta_crossref({"author": [{"name": group, "sequence": "first"}]})
    assert meta["firstGroup"] == group
    f = refcheck.compare_author({"state": "unrecognized"}, meta, rest)
    assert (f["status"] == "match") is ok
    assert f["explanation"]["code"] == ("a_group" if ok else "a_unrecognized")


def test_a_person_first_is_not_an_organisation():
    assert refcheck.meta_crossref({"author": [{"given": "J", "family": "Smith", "sequence": "first"}]})["firstGroup"] is None
    body = {"data": {"attributes": {"creators": [{"name": "World Health Organization", "nameType": "Organizational"}]}}}
    assert refcheck.meta_datacite(body)["firstGroup"] == "World Health Organization"


def test_the_retracted_label_is_not_part_of_the_title_when_the_registry_has_the_notice():
    rest = "Lei T, Xie P. Fostering enterprise innovation: the impact of China's pilot free trade zones. J Knowl Econ. 2024;15:10412."
    m = {"title": ["RETRACTED ARTICLE: Fostering Enterprise Innovation: The Impact of China's Pilot Free Trade Zones"]}
    f = refcheck.compare_title(rest, None, refcheck.meta_crossref({**m, "updated-by": [{"type": "retraction", "DOI": "10.1/r"}]}))
    assert f["status"] == "match" and f["registry"].startswith("RETRACTED ARTICLE:")
    # without a notice in the registry the label stays part of the title, and the reader sees it
    assert refcheck.compare_title(rest, None, refcheck.meta_crossref(m))["status"] != "match"


@pytest.mark.parametrize("doi, trimmed", [
    ("10.3389/FNUT.2023.1121717/FULL", ["10.3389/FNUT.2023.1121717"]),
    ("10.3390/NU15112456/S1", ["10.3390/NU15112456"]),
    ("10.1186/1476-511X-10-181/FIGURES/6", ["10.1186/1476-511X-10-181"]),
    ("10.1000/xyz.123/abstract", ["10.1000/xyz.123"]),
    ("10.18637/jss.v050.i1225317082", ["10.18637/jss.v050.i12"]),       # a PubMed number glued to the end
    ("10.1016/j.cofs.2019.10.00336764652", ["10.1016/j.cofs.2019.10.003"]),
    ("10.1038/s41598018290322", []),        # hyphens lost: no tail to cut
    ("10.1007/s1116501494386", []),
    ("10.1016/j.foodres.2006.11.01", []),
    ("10.1002/(sici)1097-019319964:13.0.Co;2-o", []),
])
def test_a_tail_copied_with_the_doi(doi, trimmed):
    assert refcheck.trimmed_dois(doi) == trimmed


@pytest.mark.parametrize("doi, first", [
    ("10.1016/b978\u20130\u201312\u2013815251\u20135.00002\u20135", "10.1016/b978-0-12-815251-5.00002-5"),
    ("10.1007/s00000\u2012020\u201300001\u22121/METRICS", "10.1007/s00000-020-00001-1/METRICS"),
    ("10.1007/s00000-020-00001-1#citeas", "10.1007/s00000-020-00001-1"),
    ("10.1007/s00000-020-00001-1?utm_source=x", "10.1007/s00000-020-00001-1"),
])
def test_dashes_and_tails_repaired(doi, first):
    assert refcheck.repaired_dois(doi)[0] == first
    assert refcheck.repaired_dois(doi)[-1] == first.replace("/METRICS", "")


def test_a_dash_in_the_doi_is_a_hint_not_a_positive_result():
    good = "10.1000/abc-1"
    msg = {"DOI": good, "title": ["Drying of apples at three temperatures"], "author": [{"family": "Smith", "given": "J."}],
           "issued": {"date-parts": [[2020]]}, "type": "journal-article"}

    def fetch(url):
        if "doiRA" in url:
            return {"status": 200, "body": [{"DOI": "x", "status": "DOI does not exist"}]}
        return {"status": 200, "body": {"message": msg}} if url == refcheck.crossref_url(good) else {"status": 404, "body": None}
    r = refcheck.check_text("Smith J. Drying of apples at three temperatures. Foods. 2020;1:1. https://doi.org/10.1000/abc\u20131", fetch)["records"][0]
    codes = [m["code"] for m in r["messages"]]
    assert r["category"] == "manual" and "doi_dashes" in codes and "doi_trimmed_agree" in codes and "doi_trimmed" not in codes


def test_the_trimmed_doi_is_tried_only_when_the_doi_does_not_exist():
    calls = []

    def fetch(url):
        calls.append(url)
        if "doiRA" in url:
            return {"status": 200, "body": [{"DOI": "x", "RA": "CNKI"}]}
        return {"status": 404, "body": None}
    ev = refcheck.lookup("10.3389/FNUT.2023.1121717/FULL", fetch)
    assert ev["outcome"] == "other_ra" and len(calls) == 2 and "trimmed" not in ev


@pytest.mark.parametrize("raw, surname", [
    ("do Valle Calomeni A, de Souza VB, Tulini FL. Characterization of extracts. Food Bioprod Process. 2017;105:215.", "do Valle Calomeni"),
    ("van 't Erve, T. J., Kadiiska, M. B., & Mason, R. P. (2017). Classifying oxidative stress. Redox Biology, 12, 582.", "van 't Erve"),
    ("Gouvêa F de J, de Oliveira VS, Mariano BJ. Natural antioxidants. Food Chem. 2023;1:1.", "Gouvêa"),
    ("Do T, Nguyen V. A title about rice. Foods. 2020;9:2.", "Do"),             # a surname, not a particle
    ("Doe J, Smith A. A title about rice. Foods. 2020;9:2.", "Doe"),
])
def test_particles_in_surnames_and_initials(raw, surname):
    assert refcheck.parse_author(raw)["parsed"] == surname


@pytest.mark.parametrize("doi, parts", [
    ("10.21769/BioProtoc.191310.21769/BioProtoc.4752", ["10.21769/BioProtoc.1913", "10.21769/BioProtoc.4752"]),
    ("10.5187/jast.2020.62.2.11110.5187/jast.2020.62.2.111", ["10.5187/jast.2020.62.2.111", "10.5187/jast.2020.62.2.111"]),
    ("10.1002/(SICI)1097-0010(199808)77:4<1::AID>3.0.CO;2-1", ["10.1002/(SICI)1097-0010(199808)77:4<1::AID>3.0.CO;2-1"]),
    ("10.1016/j.foodchem.2010.10.1016", ["10.1016/j.foodchem.2010.10.1016"]),   # "10.1016" without the slash is not a prefix
])
def test_two_dois_glued_together(doi, parts):
    assert refcheck.split_glued(doi) == parts


def test_a_doi_glued_to_its_own_copy_counts_once():
    f = refcheck.find_doi("Ismail I. Meat analog. J Anim Sci Technol. 2020;62:111. 10.5187/jast.2020.62.2.11110.5187/jast.2020.62.2.111")
    assert (f["doi"], f["doiCount"]) == ("10.5187/jast.2020.62.2.111", 1)


@pytest.mark.parametrize("rest, group, ok", [
    ("EFSA Panel on Biological Hazards (2011). Scientific opinion.", "EFSA Panel on Biological Hazards (BIOHAZ)", True),
    ("EFSA Panel on Additives and Products or Substances used in Animal Feed Rychen G., Aquilina G.",
     "EFSA Panel on Additives and Products or Substances used in Animal Feed (FEEDAP)", True),
    ("Health Organization (2011). Something.", "World Health Organization (WHO)", False),    # a word of the name is missing
    ("Panel Hazards (2011). Something.", "EFSA Panel (BIOHAZ)", False),                     # fewer than three words left
    ("Smith J. A study of the panel on hazards.", "EFSA Panel on Biological Hazards (BIOHAZ)", False),
])
def test_organisation_without_its_abbreviation(rest, group, ok):
    assert refcheck.group_at_start(rest, group) is ok


@pytest.mark.parametrize("doi, cands", [
    ("10.1016/j.foodchem.2019.1252602019", ["10.1016/j.foodchem.2019.12", "10.1016/j.foodchem.2019.125260"]),
    ("10.18637/jss.v050.i1225317082", ["10.18637/jss.v050.i12"]),
    ("10.3390/foods13030379", []),
    ("10.1016/j.lwt.2020", []),
])
def test_year_glued_to_a_doi(doi, cands):
    assert refcheck.trimmed_dois(doi) == cands


@pytest.mark.parametrize("cited, meta, code", [
    ("2018", {"years": [2016], "hasPrint": False, "volume": None}, "y_no_issue"),
    ("2019", {"years": [2016], "hasPrint": False, "volume": None}, "y_no_issue"),
    ("2020", {"years": [2016], "hasPrint": False, "volume": None}, "y_differs"),   # too far
    ("2018", {"years": [2016], "hasPrint": False, "volume": "58"}, "y_differs"),   # the record has its issue
    ("2018", {"years": [2016], "hasPrint": True, "volume": None}, "y_differs"),
    ("2024", {"years": [2013], "hasPrint": False, "volume": "9"}, "y_differs"),
])
def test_online_record_never_given_its_issue(cited, meta, code):
    f = refcheck.compare_year({"state": "ok", "parsed": cited, "source": cited}, meta)
    assert f["explanation"]["code"] == code


@pytest.mark.parametrize("raw, surname", [
    ("Campos de ACLP, Puño-Sarmineto JJ (2018) Virulence genes in cheese.", "de Campos"),
    ("Silva da JM, Souza RA (2018) A title about cheese.", "da Silva"),
    ("Campos de Souza A, Lima B. 2019. A title about cheese.", "Campos de Souza"),   # a compound surname stays
    ("Smith J, de Campos A (2018) A title about cheese.", "Smith"),
])
def test_particle_after_the_surname(raw, surname):
    assert refcheck.parse_author(raw)["parsed"] == surname


@pytest.mark.parametrize("registry, ok", [
    ("Chapter 1 Fish‐Induced Keriorrhea", True),
    ("Chapter XII: Fish-induced keriorrhea", True),
    ("Chapters on fish-induced keriorrhea in history", False),
])
def test_chapter_number_in_the_registry_title(registry, ok):
    rest = "Ling K, Nichols P, But P, 2009. Fish-induced keriorrhea. Adv Food Nutr Res 57:1-52."
    a = refcheck.parse_author(rest)
    f = refcheck.compare_title(rest, refcheck.title_segment(rest, a), {"title": registry})
    assert (f["status"] == "match") is ok
    if ok:
        assert f["registry"] == registry


def test_a_word_of_the_title_is_not_a_co_author_with_an_initial():
    """"Antimicrobial R" + "esistance" is not a co-author "Antimicrobial R." (an initial is never followed by a letter)."""
    s = "McEwen S. A. and Collignon P. J., Antimicrobial Resistance: A One Health Perspective, Microbiology Spectrum. (2018) 6, 521–547."
    assert refcheck.title_segment(s, refcheck.parse_author(s)).startswith("Antimicrobial Resistance")


def test_a_registry_surname_of_signs_only():
    """A registry family name "-" (10.36948/ijfmr.2023.v05i04.4595) once stopped the Python run."""
    a = refcheck.parse_author("Kumar R, Singh P. Host preference of rice weevil. 2023.")
    f = refcheck.compare_author(a, {"firstAuthor": "-", "firstNames": ["Ravi -"]})
    assert f["status"] != "match"


@pytest.mark.parametrize("seg, title, ok", [
    ("Production of Instant Soymilk Powders by Ultrafiltration, Spray Drying and Fluidized Bed Agglomeration, Journal of Food Engineering",
     "Production of instant soymilk powders by ultrafiltration, spray drying and fluidized bed agglomeration", True),
    ("Formulation development and evaluation of medicated chewing gum of anti-emetic drug",
     "Medicated chewing gum: a review of formulation", False),
])
def test_search_needs_the_title_of_the_reference_in_the_record(seg, title, ok):
    assert refcheck.covers(seg, {"title": title, "container": ["Journal of Food Engineering"]}) is ok


def test_meta_csl_shapes():
    # CSL JSON from mEDRA, KISTI and the EU Publications Office: strings or lists, authors as parts or one string
    m = refcheck.meta_csl({"title": ["A title"], "author": [{"given": "N.", "family": "Alberici"}, {"literal": "Spigno Giorgia"}],
                    "issued": {"date-parts": [[2020, 5]]}, "published-online": {"date-parts": [[2019]]},
                    "container-title": ["Chem Eng Trans"], "volume": "79", "page": "1-5", "type": "article-journal"})
    assert m["title"] == "A title" and m["firstAuthor"] == "Alberici" and m["firstGroup"] is None
    assert m["families"] == ["Alberici", "Spigno Giorgia"] and m["years"] == [2020, 2019]
    assert m["container"] == ["Chem Eng Trans"] and m["volume"] == "79"
    o = refcheck.meta_csl({"title": "Report", "author": [{"literal": "European Environment Agency."}]})
    assert o["firstAuthor"] == o["firstGroup"] == "European Environment Agency." and o["years"] == []
    e = refcheck.meta_csl({})
    assert e["title"] == "" and e["firstAuthor"] is None and e["authors"] == [] and e["container"] == []


def test_csl_accept_header_only_for_csl_agencies(monkeypatch):
    seen = []

    class Resp:
        status = 200
        def read(self): return b"{}"
        def __enter__(self): return self
        def __exit__(self, *a): return False

    monkeypatch.setattr(refcheck.urllib.request, "urlopen", lambda req, timeout: seen.append(req.get_header("Accept")) or Resp())
    refcheck.http_fetch(refcheck.csl_url("mEDRA", "10.3303/CET2079030"))
    refcheck.http_fetch(refcheck.crossref_url("10.1122/1.548848"))
    assert seen == [refcheck.CSL_ACCEPT, "application/json"]


@pytest.mark.parametrize("text, surname", [
    ("Al haj OA, Al Kanhal HA. X.", "Al haj"),
    ("El harfi S, Y. Z.", "El harfi"),
    ("Al haj, O. A., & Al Kanhal, H. A. (2010). X.", "Al haj"),
    ("Al Kanhal HA. X.", "Al Kanhal"),
    ("Al and colleagues reported. X.", None),
    ("El niño events in 2015. X.", None),
])
def test_arabic_surname_with_a_lower_case_part(text, surname):
    assert refcheck.parse_author(text)["parsed"] == surname


@pytest.mark.parametrize("text, surname", [
    ("Klein G L. Aluminum toxicity to bone.", "Klein"),
    ("Ramezani A T, Rabiei R. A new probe.", "Ramezani"),
    ("Silva CN da, Carmo JR do, Nunes BV. Thermosonication.", "Silva"),
    ("Smith A Study of things. X.", None),
])
def test_initials_apart_and_a_particle_after_them(text, surname):
    assert refcheck.parse_author(text)["parsed"] == surname


def test_title_after_coauthors_with_a_particle():
    t = "Silva CN da, Carmo JR do, Nunes BV, Souza VR de, Bastos SC. Thermosonication of blackberry juice. Foods (2025) 14:901."
    assert refcheck.title_segment(t, refcheck.parse_author(t)) == "Thermosonication of blackberry juice"


@pytest.mark.parametrize("registry, title", [
    ("Editorial: Immune Modulation by Flavonoids", "Immune Modulation by Flavonoids"),
    ("Review Article: Sarcopenia: Causes and Preventions", "Sarcopenia: Causes and Preventions"),
    ("Microwave-Assisted Extraction of Bioactive Compounds (Review)", "Microwave-Assisted Extraction of Bioactive Compounds"),
    ("Editorial: Flavonoids", "Editorial: Flavonoids"),  # too little left: kept
    ("Opinion leaders in food choice", "Opinion leaders in food choice"),
])
def test_genre_label_of_a_registry_title(registry, title):
    assert refcheck.registry_title(registry) == title


@pytest.mark.parametrize("s, folded", [
    ("Abelbaevi\u0441h", "abelbaevich"), ("\u0418\u0432a\u043d\u043e\u0432", "\u0438\u0432\u0430\u043d\u043e\u0432"),
    ("CO2 \u0438 \u0441\u0430\u0445\u0430\u0440", "co2 \u0438 \u0441\u0430\u0445\u0430\u0440"), ("pH 7", "ph 7"),
])
def test_letters_of_the_other_script_in_one_word(s, folded):
    assert refcheck.fold(s) == folded


def test_next_authors():
    t = "Pan A, Sun Q, Bernstein AM (2012). Red meat."
    assert refcheck.next_authors(t, refcheck.parse_author(t)) == ["Sun", "Bernstein"]


def test_pubmed_number_after_a_six_digit_article_number():
    assert refcheck.trimmed_dois("10.1016/j.still.2023.10595940829224") == ["10.1016/j.still.2023.105959"]


@pytest.mark.parametrize("s, folded", [
    ("Roeßler", "roessler"), ("MÃ©dicis", "medicis"), ("Ã la carte", "a la carte"), ("Müller", "muller"),
])
def test_sharp_s_and_mojibake(s, folded):
    assert refcheck.fold(s) == folded


@pytest.mark.parametrize("text, year", [
    ("Beaumont, M., Batejat, D. (2004, January). Caffeine effects. J X, 1.", "2004"),
    ("Smith J (2015, March 3). Title. J.", "2015"),
])
def test_year_with_a_month_in_parentheses(text, year):
    assert refcheck.parse_year(text)["parsed"] == year


@pytest.mark.parametrize("registry, title", [
    ("Review. Recent advances in lipid oxidation", "Recent advances in lipid oxidation"),
    ("Review Degradation of microbial polyesters", "Degradation of microbial polyesters"),
    ("Review of non-enzymatic browning", "Review of non-enzymatic browning"),
])
def test_review_label_without_a_colon(registry, title):
    assert refcheck.registry_title(registry) == title


def test_eighth_sample_rules():
    # a title cited in English, the registry's in Spanish: one English function word and two shared stems
    assert refcheck._translated("Dual energy X-ray absorptimetry: fundamentals, methodology, and clinical applications",
                                "Absorciometría con rayos X de doble energía. Fundamentos, metodología y aplicaciones clínicas")
    # one function word and no shared stems: not taken for a translation
    assert not refcheck._translated("Protein and muscle", "Efectos de la dieta en ratas")
    # a surname in capitals before the initials; an organisation in capitals is not a person
    assert refcheck.parse_author("CORNBLEET T. Should we limit sugar in acne?")["parsed"] == "CORNBLEET"
    assert refcheck.parse_author("UNICEF. The state of the world's children")["state"] == "unrecognized"
    assert refcheck.parse_author("WHO. Guideline on sugars")["state"] == "unrecognized"
    # capitals with no vowel are a garbled signature ("JJNN S"), not a surname
    assert refcheck.parse_author("JJNN S. Deep learning in neural networks")["state"] == "unrecognized"
    # a space after the slash of a DOI
    assert refcheck.find_doi("2024;7(3):e243604. 10.1001/ jamanetworkopen.2024.3604.")["doi"] == "10.1001/jamanetworkopen.2024.3604"
    # numeric references and the modifier apostrophe in registry text
    assert refcheck.clean_registry("&#x201C;Metabolic Reprogramming&#x201D; in &#8220;cells&#8221;") == "“Metabolic Reprogramming” in “cells”"
    assert refcheck.fold("Crohnʼs") == refcheck.fold("crohn’s")


def test_ninth_sample_rules():
    # scripts other than Latin and Cyrillic
    assert refcheck._script(["سنتز", "نانوالیاف"]) == "oth"
    assert refcheck._script(["chitosan", "nanofibers"]) == "lat"
    # the number of a reference glued to the author; a DOI at the start is not a number
    assert refcheck.NUM_RX.sub("", "10.Shui LM,Chen K") == "Shui LM,Chen K"
    assert refcheck.NUM_RX.sub("", "10.1016/j.x.2020.1") == "10.1016/j.x.2020.1"
    # a particle inside PubMed initials; "EdS" still read
    assert refcheck.parse_author("Sampaio AdaG, Chiappim W (2022) Effect")["parsed"] == "Sampaio"
    assert refcheck.parse_author("Smith EdS, Jones A. Title")["parsed"] == "Smith"
    # a joined registry name needs the cited initial at its start
    meta = refcheck.meta_crossref({"author": [{"family": "Shipradeep", "sequence": "first"}]})
    f = refcheck.compare_author({"state": "ok", "parsed": "Deep", "source": "Deep S"}, meta)
    assert f["explanation"]["code"] == "a_joined"
    f = refcheck.compare_author({"state": "ok", "parsed": "Deep", "source": "Deep K"}, meta)
    assert f["status"] == "differs"
    # the last letter missing in the registry ("Noguch"): a manual check; two letters missing is still a difference
    meta = refcheck.meta_crossref({"author": [{"family": "Noguch", "sequence": "first"}]})
    f = refcheck.compare_author({"state": "ok", "parsed": "Noguchi", "source": "Noguchi T"}, meta)
    assert f["explanation"]["code"] == "a_short"
    meta = refcheck.meta_crossref({"author": [{"family": "Nogu", "sequence": "first"}]})
    assert refcheck.compare_author({"state": "ok", "parsed": "Noguchi", "source": "Noguchi T"}, meta)["status"] == "differs"


def test_tenth_sample_rules():
    # ACS: a volume that looks like a year right after the year
    assert refcheck.parse_year("Methods Mol. Biol. 2019, 1965, 139–153.")["parsed"] == "2019"
    assert refcheck.parse_year("Biochim. Biophys. Acta 2020, 1865 (3), 158678")["parsed"] == "2020"
    # a lower-case Arabic article; "et al" untouched
    assert refcheck.parse_author("al Theyab A.; Almutairi T. Epigenetic")["parsed"] == "al Theyab"
    assert refcheck.parse_author("Smith J, et al. Title")["parsed"] == "Smith"
    # a title marked "(in Spanish)" with a registry title that is not English
    assert refcheck._translated("Food consumption frequency methods (in Spanish)", "Métodos de frecuencia de consumo alimentario")
    assert not refcheck._translated("Food consumption frequency methods (in Spanish)", "Food frequency methods in the elderly")
    # one or two letters more in the registry surname; three is a difference
    meta = refcheck.meta_crossref({"author": [{"family": "Amadoubr", "sequence": "first"}]})
    assert refcheck.compare_author({"state": "ok", "parsed": "Amadou", "source": "Amadou I."}, meta)["explanation"]["code"] == "a_long"
    meta = refcheck.meta_crossref({"author": [{"family": "Amadouxyz", "sequence": "first"}]})
    assert refcheck.compare_author({"state": "ok", "parsed": "Amadou", "source": "Amadou I."}, meta)["status"] == "differs"
