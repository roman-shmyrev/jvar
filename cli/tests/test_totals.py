"""Printed totals re-added from their components (jvar_verify.totals). Synthetic tables in the forms used for
proximate composition, formulations and mass balances."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from jvar_verify import totals as T  # noqa: E402
from jvar_verify.model import INFO, PASS, WARN  # noqa: E402

FORMULATION = [["Ingredient, %", "Control", "F1", "F2"],
               ["Wheat flour", "60.0", "55.0", "50.0"],
               ["Pumpkin powder", "0.0", "5.0", "10.0"],
               ["Sugar", "20.0", "20.0", "20.0"],
               ["Butter", "19.0", "19.0", "19.0"],
               ["Salt", "1.0", "1.0", "1.0"],
               ["Total", "100.0", "100.0", "100.0"]]


def test_agreeing_totals_pass():
    chk = T.check([FORMULATION])
    assert chk.status == PASS and chk.items[0].status == PASS
    assert "3 of 3 totals" in chk.items[0].note and "All agree" in chk.items[0].note


def test_disagreeing_total_is_named():
    bad = [r[:] for r in FORMULATION]
    bad[2][3] = "12.0"  # F2 now adds up to 102
    chk = T.check([bad])
    item = chk.items[0]
    assert item.status == WARN and "F2: sum 102, printed 100" in item.note
    assert "F2: сумма 102, напечатано 100" in item.note_ru


def test_rounding_is_allowed():
    # three components printed to one decimal: each may be off by 0.05, the total by 0.5
    table = [["", "Sample"], ["Protein", "33.3"], ["Fat", "33.3"], ["Carbohydrate", "33.3"], ["Total, %", "100"]]
    assert T.check([table]).items[0].status == PASS
    table[4][1] = "98"  # the rows exceed the total: impossible for parts of a whole
    assert T.check([table]).items[0].status == WARN
    table[4][1] = "101"  # the rows fall short: unlisted minor components may make up the rest, so only a note
    item = T.check([table]).items[0]
    assert item.status == INFO and "add up to less" in item.note


def test_columns_and_russian_labels_and_sd():
    table = [["Образец", "Белок, %", "Жир, %", "Влага, %", "Зола, %", "Итого"],
             ["Контроль", "12,1 ± 0,2", "3,4 ± 0,1", "80,0 ± 0,5", "4,5 ± 0,1", "100,0"],
             ["Опыт", "13,0 ± 0,3", "3,1 ± 0,1", "79,2 ± 0,4", "4,7 ± 0,2", "100,0"]]
    chk = T.check([table])
    assert chk.items[0].status == PASS and "Итого" in chk.items[0].label_ru


def test_other_units_and_parts_are_left_out():
    table = [["Nutrient", "Bar"],
             ["Protein, g", "10.0"], ["Fat, g", "20.0"], ["- of which saturated, g", "8.0"],
             ["Carbohydrate, g", "60.0"], ["Sodium, mg", "300"], ["Energy, kcal", "460"], ["Fibre, g", "10.0"],
             ["Total", "100.0"]]
    assert T.check([table]).items[0].status == PASS


def test_missing_component_is_not_added_up():
    table = [r[:] for r in FORMULATION]
    table[2][1] = "n.d."
    chk = T.check([table])
    item = chk.items[0]
    assert item.status == PASS and "2 of 3 totals" in item.note and "Control" in item.note
    only = [["", "A"], ["x", "1.0"], ["y", "—"], ["Total", "2.0"]]
    chk = T.check([only])
    assert chk.items[0].status == INFO and chk.items[0].level == "manual"


def test_quantities_named_total_are_not_totals():
    table = [["", "A", "B"], ["Total phenolics, mg GAE/g", "12.1", "14.0"], ["Total flavonoids", "3.2", "4.1"],
             ["Sum of PUFA", "30.0", "31.2"]]
    assert T.check([table]) is None


def test_no_total_no_check():
    assert T.check([[["a", "b"], ["1", "2"], ["3", "4"]]]) is None


def test_pipeline_and_report_show_the_check(tmp_path):
    from jvar_verify import run
    from jvar_verify.report import render
    md = tmp_path / "m.md"
    md.write_text("# Biscuits with pumpkin powder\n\n## Methods\n\n| Ingredient, % | Control | F2 |\n|---|---|---|\n"
                  "| Flour | 60.0 | 52.0 |\n| Pumpkin | 0.0 | 10.0 |\n| Sugar | 40.0 | 40.0 |\n| Total | 100.0 | 100.0 |\n",
                  encoding="utf-8")
    res = run(md, online=False)
    tc = next(c for c in res["checks"] if c["key"] == "totals")
    assert tc["status"] == "warn" and "F2: sum 102" in tc["items"][0]["note"]
    html = render(res)
    assert "Итоги в таблицах, пересчитанные по составляющим" in html


# ---- cases met in published open-access papers (docs/field-test): forms that must not be read as sums
def test_stacked_blocks_each_add_up_to_their_own_total():
    table = [["", "A", "B"], ["Oil 1", "", ""], ["x", "60.0", "50.0"], ["y", "40.0", "50.0"], ["Total", "100.0", "100.0"],
             ["Oil 2", "", ""], ["x", "30.0", "20.0"], ["y", "70.0", "80.0"], ["Total", "100.0", "100.0"]]
    chk = T.check([table])
    assert chk.items[0].status == PASS and "2 components" in chk.items[0].note


def test_merged_cells_are_not_read():
    # an ANOVA table whose first column spans rows: the "Within Groups" rows are one cell short
    table = [["Criterion", "", "Sum of Squares", "df"], ["Visual", "Between Groups", "0.15", "2"],
             ["Within Groups", "5.82", "118"], ["Total", "6.97", "120"]]
    assert T.check([table]) is None


def test_sigma_subtotals_are_parts():
    table = [["Fatty acid", "Area, %"], ["C12:0", "50.0"], ["C18:1", "45.0"], ["C18:2", "5.0"],
             ["Σ SFA", "50.0"], ["Σ UFA", "50.0"], ["Total", "100.0"]]
    assert T.check([table]).items[0].status == PASS


def test_a_total_that_is_a_mean_is_not_a_disagreement():
    table = [["", "C1", "C2"], ["Taste, % correct", "50", "64"], ["Smell, % correct", "78", "72"], ["Total", "64", "68"]]
    item = T.check([table]).items[0]
    assert item.status == INFO and "mean of the rows" in item.note


def test_anova_tables_and_statistic_columns_are_not_added():
    anova = [["Source of variation", "Sum of Squares", "df"], ["Model", "2.02", "9"], ["A", "0.0005", "1"],
             ["Residual", "0.1133", "7"], ["Lack of Fit", "0.01", "3"], ["Pure Error", "0.1033", "4"], ["Total", "2.14", "16"]]
    assert T.check([anova]) is None
    fa = [["", "S1", "S2", "SEM", "p-Value"], ["16:0", "5,101.56", "4,600.45", "120.161", "0.055"],
          ["18:1", "8,607.16", "8,532.97", "203.468", "0.871"], ["Total", "13,708.72", "13,133.42", "317.98", "0.109"]]
    item = T.check([fa]).items[0]
    assert item.status == PASS and "2 of 2 totals" in item.note  # SEM and p are not summed; 13,708.72 is read with its thousands


def test_section_heading_merged_across_the_row():
    # python-docx repeats the text of a merged cell in every column it spans
    table = [["Acid", "A", "B"], ["Oil 1", "Oil 1", "Oil 1"], ["x", "60.0", "50.0"], ["y", "40.0", "50.0"], ["Total", "100.0", "100.0"]]
    assert T.check([table]).items[0].status == PASS


def test_two_header_rows_and_two_label_columns():
    table = [["Materials", "Formula 1", "Formula 1"], ["Materials", "(g)", "(%)"],
             ["Gelatin", "5.10", "4.00"], ["Juice", "39.60", "31.06"], ["Oil", "82.80", "64.94"], ["Total", "127.5", "100 *"]]
    item = T.check([table]).items[0]
    assert item.status == PASS and "2 of 2 totals" in item.note
    sens = [["", "", "C1"], ["Taste", "% correct", "50"], ["Taste", "p-value", "0.395"],
            ["Smell", "% correct", "78"], ["Smell", "p-value", "0.006"], ["Total", "% correct", "64"], ["Total", "p-value", "0.044"]]
    assert T.check([sens]).items[0].status == INFO  # the total of "% correct" is the mean of the two rows, not a sum


def test_dash_is_zero_only_if_the_sum_then_agrees():
    table = [["Item", "SO", "LO"], ["Corn", "99.00", "99.00"], ["Soybean oil", "1.00", "—"], ["Linseed oil", "—", "1.00"],
             ["Total", "100", "100"]]
    item = T.check([table]).items[0]
    assert item.status == PASS and "Dashes were read as zero" in item.note
    table[4] = ["Total", "100", "105"]
    item = T.check([table]).items[0]
    assert item.status != WARN and "If the dashes mean zero, the sums do not agree (LO: 105" not in item.note
    assert "LO: 100 against 105" in item.note  # a dash is not made into a disagreement; the sum it would give is shown


def test_statistical_output_tables_are_not_read():
    anova = [["Source", "IR", "IR", "IR"], ["Source", "Df", "SS", "MS"], ["Block", "2", "0.01", "0.005"],
             ["Treatment", "3", "0.20", "0.067"], ["Error", "6", "0.03", "0.005"], ["Total", "11", "0.24", "0.022"]]
    assert T.check([anova]) is None
    regression = [["", "Coefficients", "Standard Error", "Upper 95%"], ["Intercept", "0.5", "0.10", "0.7"],
                  ["X", "1.2", "0.20", "1.6"], ["Total", "1.7", "0.30", "2.3"]]
    assert T.check([regression]) is None
