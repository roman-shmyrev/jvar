"""p-values recalculated from the reported test statistics (jvar_verify.pvalues).

Reference p-values were computed independently with SciPy 1.18 (scipy.stats.*.sf) and are written here as numbers,
so the tests need no SciPy. The results in the texts are synthetic, in the notations used in food-science papers."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from jvar_verify import pvalues as P  # noqa: E402
from jvar_verify.model import INFO, PASS, WARN  # noqa: E402


@pytest.mark.parametrize("test, value, df1, df2, expected", [
    ("t", 2.228, 10, None, 0.0500118),          # 2 * t.sf(2.228, 10)
    ("t", 2.10, 8, None, 0.0689375),
    ("t", 0.5, 1000, None, 0.617185),
    ("F", 4.965, 1, 10, 0.0499924),
    ("F", 5.30, 2, 12, 0.0224097),
    ("F", 1.21, 2, 27, 0.313859),
    ("F", 25.3, 1, 40, 1.0763e-5),
    ("chi2", 3.841, 1, None, 0.0500137),
    ("chi2", 12.0, 4, None, 0.0173513),
    ("z", 1.96, None, None, 0.0499958),
    ("r", 0.32, 48, None, 0.0234855),
])
def test_distributions_match_reference(test, value, df1, df2, expected):
    assert P.p_value(test, value, df1, df2) == pytest.approx(expected, rel=1e-5)


def test_reading_notations():
    text = ("t(8) = 2.10, p = .03; F(2, 12) = 5,30; р < 0,05; F(2; 27) = 1.21, p = 0.04; "
            "χ2(1, N = 120) = 3.84, p = .050; r(48) = .32, p = .02; z = 1.96, p < .05; F(1, 40) = 25.3, p = 3.2 × 10⁻⁵")
    res = P.find_results(text)
    assert [r["test"] for r in res] == ["t", "F", "F", "chi2", "r", "z", "F"]
    assert res[1]["df2"] == 12 and res[1]["value"] == pytest.approx(5.30) and res[1]["prel"] == "<"
    assert res[3]["p_half"] == pytest.approx(0.0005)  # ".050" keeps its third digit
    assert res[6]["p"] == pytest.approx(3.2e-5)


def test_incomplete_results_are_not_read():
    # no degrees of freedom, a bound instead of a value, p without a statistic, letters of significance
    text = "t = 2.1, p = .04; F < 1, p > .05; differences were significant (p < 0.05); means with different letters differ"
    assert P.find_results(text) == []
    assert P.check(text) is None
    # p as pressure, t as time, z as a depth, R² for a fit
    units = "t = 30 min, p = 0.1 MPa; z = 3, p = 0.5 atm; R2 = 0.99, p < 0.001; t(1) = 0.5 h; p = 0.2"
    assert P.find_results(units) == []


def test_agreeing_results_pass():
    chk = P.check("Moisture differed, F(2, 12) = 5.30, p = .022, and so did aw, t(10) = 2.228, p = .05.")
    assert chk.status == PASS and len(chk.items) == 2 and all(i.status == PASS for i in chk.items)


def test_rounding_of_the_statistic_is_allowed():
    # t(10) = 2.2 covers 2.15..2.25: p from 0.048 to 0.057, so a reported p = .05 agrees
    chk = P.check("t(10) = 2.2, p = .05")
    assert chk.items[0].status == PASS


def test_disagreement_and_changed_conclusion():
    chk = P.check("The effect of storage was significant, F(2, 27) = 1.21, p = 0.04.")
    item = chk.items[0]
    assert chk.status == WARN and item.status == WARN
    assert "0.312–0.315" in item.note and "conclusion changes" in item.note
    assert "Меняется вывод" in item.note_ru and "0,312–0,315" in item.note_ru
    assert "changed conclusion" in chk.summary


def test_disagreement_without_changed_conclusion():
    chk = P.check("t(30) = 3.10, p = .02")  # recalculated 0.004: wrong, but on the same side of 0.05
    assert chk.items[0].status == WARN and "conclusion changes" not in chk.items[0].note


def test_bounds():
    assert P.check("F(2, 12) = 5.30, p < .05").items[0].status == PASS
    assert P.check("F(2, 12) = 5.30, p < .01").items[0].status == WARN
    assert P.check("t(20) = 1.2, p > .05").items[0].status == PASS
    assert P.check("t(20) = 3.2, p > .05").items[0].status == WARN


def test_p_zero_is_read_as_a_bound():
    chk = P.check("F(1, 40) = 25.3, p = 0.000")
    assert chk.items[0].status == PASS and "p = 0 is not possible" in chk.items[0].note


def test_one_tailed():
    near = P.check("A one-tailed test was used: t(15) = 2.5, p = .012.")
    assert near.items[0].status == PASS and "one-tailed" in near.items[0].note
    far = P.check("Hypotheses were tested one-tailed where stated.\n\n" + "Filler sentence. " * 30 + "t(15) = 2.5, p = .012.")
    assert far.items[0].status == INFO and far.items[0].level == "manual"
    none = P.check("t(15) = 2.5, p = .012.")
    assert none.items[0].status == WARN and "one-tailed test, which the text does not mention" in none.items[0].note


def test_repeats_are_counted_once():
    chk = P.check("Abstract: F(2, 12) = 5.30, p = .022.\n\nResults: F(2, 12) = 5.30, p = .022.")
    assert len(chk.items) == 1


def test_russian_text():
    chk = P.check("Различия между образцами значимы: F(3; 16) = 4,12; р = 0,024.")
    assert chk.items[0].status == PASS and "Совпадает" in chk.items[0].note_ru


def test_pipeline_and_report_show_the_check(tmp_path):
    from jvar_verify import run
    from jvar_verify.report import render
    md = tmp_path / "m.md"
    md.write_text("# Storage of dried apples\n\n## Results\n\nStorage time affected hardness, F(2, 27) = 1.21, p = 0.04.\n",
                  encoding="utf-8")
    res = run(md, online=False)
    pv = next(c for c in res["checks"] if c["key"] == "pvalues")
    assert pv["status"] == "warn"
    html = render(res)
    assert "p-значения, пересчитанные по статистикам критериев" in html and "F(2, 27) = 1.21" in html


def test_p_below_zero_bound_is_read_as_half_unit():
    chk = P.check("F(5, 6) = 611.20; p < 0.00")  # found in a published paper: p < 0.00 means p < 0.005
    assert chk.items[0].status == PASS and "p = 0 is not possible" in chk.items[0].note


def test_other_bracket_forms_met_in_published_papers():
    text = "F(2/15) = 24.1, p < 0.001; F[3, 190] = 10.51, p < 0.001, ηp2 = 0.14; (F 2, 138 = 46.264; p < 0.0001)"
    res = P.find_results(text)
    assert [(r["df1"], r["df2"]) for r in res] == [(2, 15), (3, 190), (2, 138)]
    assert P.find_results("F(8) = 373.4, p < 0.01") == []  # one df for F: cannot be recalculated


def test_small_differences_are_called_small():
    item = P.check("F(3, 66) = 3.31; p = 0.026").items[0]  # recalculated 0.025: last digit
    assert item.status == WARN and "difference is small" in item.note
    big = P.check("F(2, 24) = 5.027, p = 0.008").items[0]  # recalculated 0.015
    assert "difference is small" not in big.note


def test_named_df_correction_goes_to_manual_check():
    near = P.check("Welch's ANOVA was used: F(2, 24) = 5.027, p = 0.008.")
    assert near.items[0].status == INFO and "correction" in near.items[0].note
    assert P.check("Welch's ANOVA was used: F(2, 24) = 5.027, p = 0.015.").items[0].status == PASS  # agreement stays a pass


def test_notations_found_in_the_second_field_run():
    # degrees of freedom before the superscript 2, "df = 6" given apart, "df =" inside the brackets, a plus sign
    text = ("( χ(1)2 = 194, p < 0.001); (t = 3.242, df = 6, p = 0.0176); χ2 = 12.9, df = 2, p = 0.002; "
            "χ2(df=33) = 41.01, p-value = 0.159; r(30) = +0.45, p = .01")
    res = P.find_results(text)
    assert [(r["test"], r["df1"]) for r in res] == [("chi2", 1), ("t", 6), ("chi2", 2), ("chi2", 33), ("r", 30)]
    assert res[0]["shown"] == "χ(1)2 = 194, p < 0.001"  # shown as printed
    assert res[1]["shown"].startswith("t = 3.242, df = 6")
    assert all(i.status == PASS for i in P.check(text).items)


def test_sample_size_formula_is_not_a_result():
    # "95% confidence interval, z = 1.96, p = 0.5": the critical value and an expected proportion
    text = "Based on standard sample size assumptions (95% confidence interval, z = 1.96, p = 0.5), the minimum was 385."
    assert P.check(text) is None
    assert P.check("Steiger's test: z = 2.591, p = 0.001.").items[0].status == WARN  # a real z result is still read


def test_truncated_p_is_explained():
    item = P.check("F(3,34) = 0.39, p = 0.75").items[0]  # recalculated 0.757: cut off, not rounded
    assert item.status == WARN and "cut off" in item.note and "0.757 printed as 0.75" in item.note
    assert "обрезано" in item.note_ru and "0,75)" in item.note_ru
    assert "cut off" not in P.check("F(3,34) = 1.10, p = 0.29").items[0].note  # recalculated 0.36


# ---- false alarms of the held-out sample (0.6.62)
def _item(text):
    from jvar_verify import pvalues
    return pvalues.check(text).items[0]


def test_p_adjusted_for_multiple_comparisons_goes_to_manual_check():
    said = "Post hoc comparisons used the Bonferroni correction. "
    item = _item(said + "Liking was higher in group A (t(40) = 2.90, p = 0.036).")  # 0.0060 x 6
    assert item.status == "info" and "adjust" in item.note
    assert _item("Liking was higher in group A (t(40) = 2.90, p = 0.036).").status == "warn"  # no adjustment named
    assert _item(said + "Liking was higher in group A (t(40) = 2.90, p = 0.001).").status == "warn"  # an adjustment only raises p
    assert _item(said + "The effect was tested, F(2, 40) = 5.30, p = 0.09.").status == "warn"  # an omnibus F is not adjusted
    assert _item(said + "The two did not differ (t(39) = 0.12, p = 1.00).").status == "info"  # an adjusted p stops at 1


def test_swapped_f_and_df():
    item = _item("The effect was significant, F(2, 2.985) = 59, p = 0.058.")
    assert item.status == "info" and "place" in item.note


def test_permutation_p_is_not_taken_from_f():
    assert _item("PERMANOVA showed a difference (F(2, 27) = 1.90, p = 0.004).").status == "info"
