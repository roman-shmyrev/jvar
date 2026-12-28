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
    table[1][1] = "n.d."  # wheat flour: read as zero, the sum does not agree, so the column is not re-added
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


# ---- cases met in the second field run (238 papers with formulations, diets, fatty-acid and amino-acid tables)

def test_two_tables_side_by_side():
    # "Ingredients | % | Nutrients | %": the total belongs to the left half only
    table = [["Ingredients", "Contents %", "Nutrient levels", "Contents %"],
             ["Corn", "60.00", "CP", "15.09"], ["Soybean meal", "30.00", "Ca", "0.79"], ["Premix", "10.00", "NDF", "33.34"],
             ["Total", "100.00", "ADF", "19.79"]]
    item = T.check([table]).items[0]
    assert item.status == PASS and "1 of 1 totals" in item.note


def test_score_table_is_not_added_up():
    table = [["AAS", "Soybean meal", "Rapeseed meal"], ["Thr", "0.45", "0.24"], ["Val", "0.26", "0.13"],
             ["Lys", "0.66", "0.33"], ["Total", "0.66", "0.35"]]
    assert T.check([table]) is None


def test_total_over_several_sections():
    table = [["Amino acid (%)", "A", "B"], ["Essential", "Essential", "Essential"], ["Lys", "2.0", "3.0"], ["Leu", "3.0", "3.0"],
             ["Non-essential", "Non-essential", "Non-essential"], ["Ala", "1.0", "2.0"], ["Gly", "4.0", "2.0"],
             ["Total", "10.0", "10.0"]]
    item = T.check([table]).items[0]
    assert item.status == PASS and "4 components" in item.note
    raw = [["Ingredients (%)", "Contents"], ["Raw grain", ""], ["Corn", "50.0"], ["Pea", "20.0"], ["Pellets", ""],
           ["Soybean meal", "25.0"], ["Premix", "5.0"], ["Total", "100.0"]]
    assert T.check([raw]).items[0].status == PASS


def test_total_heading_its_section_is_not_read():
    # "Relative contribution | Total 100 | Wheat 100 | SBM -": the parts come below the total
    table = [["Item", "Wheat", "SBM"], ["Dry matter, %", "92.1", "92.7"], ["Crude protein, %", "9.03", "21.6"],
             ["Relative contribution, %", "", ""], ["Total", "100.0", "100.0"], ["Wheat", "100.0", "-"], ["Soybean meal", "-", "100.0"]]
    assert T.check([table]) is None


def test_group_rows_are_left_out_when_their_parts_are_listed():
    table = [["Fatty acid (%)", "A", "B"], ["C16:0", "20.0", "22.0"], ["C18:0", "5.0", "4.0"], ["C18:1", "30.0", "31.0"],
             ["C18:2", "45.0", "43.0"], ["SFA", "25.0", "26.0"], ["MUFA", "30.0", "31.0"], ["PUFA", "45.0", "43.0"],
             ["Total", "100.0", "100.0"]]
    assert T.check([table]).items[0].status == PASS
    only_groups = [["Class (%)", "A"], ["SFA", "25.0"], ["MUFA", "30.0"], ["PUFA", "45.0"], ["Total", "100.0"]]
    assert T.check([only_groups]).items[0].status == PASS


def test_not_detected_is_zero_when_the_sum_then_agrees():
    table = [["Compound (µg/g)", "WF1"], ["Gallic acid", "173.04 ± 4.24"], ["Vanillin", "ND"], ["Rutin", "89.73 ± 1.62 a"],
             ["Catechin", "Not detected"], ["Total", "262.77"]]
    item = T.check([table]).items[0]
    assert item.status == PASS and "not detected" in item.note and "не обнаружено" in item.note_ru


def test_rows_beside_dashes_that_exceed_the_total_disagree():
    # the other rows alone give 100.81: a dash can only add to that
    table = [["Ingredient (%)", "SO", "LO"], ["Corn", "99.81", "99.81"], ["Soybean oil", "1.00", "—"], ["Linseed oil", "—", "1.00"],
             ["Total", "100", "100"]]
    item = T.check([table]).items[0]
    assert item.status == WARN and "alone exceed the total" in item.note and "только увеличит" in item.note_ru


# ---- false alarms of the held-out sample (0.6.62), synthetic tables of the same shapes
def _one(table):
    return T.check([table]).items[0]


def test_total_row_of_means_is_not_a_sum():
    item = _one([["Group", "Energy, kcal (mean)", "Protein, g (mean)"], ["Women", "1850", "61.2"], ["Men", "2310", "80.4"],
                 ["Total", "2075", "70.6"]])
    assert item.status == INFO and "Not a sum" in item.note and "Do not agree" not in item.note


def test_a_mean_column_next_to_a_sum_clears_the_other_columns_but_is_not_a_pass():
    item = _one([["Region", "n", "Mean score", "Range width"], ["A", "10", "3.1", "4"], ["B", "20", "4.4", "5"], ["C", "30", "5.2", "5"],
                 ["Total", "60", "4.6", "7"]])
    assert item.status == INFO and "Do not agree" not in item.note


def test_subtotals_need_two_columns():
    rows = [["Agent", "Outbreaks", "Cases"], ["Bacterial", "30", "410"], ["Salmonella", "18", "290"], ["Listeria", "12", "120"],
            ["Viral", "11", "93"], ["Norovirus", "7", "60"], ["Hepatitis A", "4", "33"], ["Total", "41", "503"]]
    item = _one(rows)
    assert item.status == INFO and "subtotals" in item.note
    # in one column a few small numbers fit by chance: a formulation that adds up to 101 stays a disagreement
    one = _one([["Ingredient", "Diet, %"], ["Maize", "60.0"], ["Soybean", "38.0"], ["Salt", "1.0"], ["Lysine", "0.6"],
                ["Premix", "0.4"], ["Oil", "1.0"], ["Total", "100.0"]])
    assert one.status == WARN


def test_components_listed_again_by_class():
    item = _one([["Fatty acid", "Oil, %"], ["16:0", "11.0"], ["18:1", "25.0"], ["18:2", "64.0"], ["≤C16", "11.0"],
                 [">C16", "89.0"], ["Total", "100.0"]])
    assert item.status == INFO and "subtotals" in item.note


def test_repeated_row_labels_are_two_tables_in_one():
    item = _one([["Meal", "Fat, g"], ["Breakfast", "10"], ["Breakfast", "12"], ["Lunch", "20"], ["Lunch", "24"], ["Total", "36"]])
    assert item.status == INFO and "labels repeat" in item.note


# ---- 0.6.63: shapes met in the tuning half of the fourth run, synthetic tables
def test_header_row_of_levels_is_not_added():
    # "Ingredient" is merged down over "0 | 10 | 20": the levels are a header, not a component
    item = _one([["Ingredient", "Powder, %", "Powder, %", "Powder, %"], ["Ingredient", "0", "10", "20"],
                 ["Flour", "80", "70", "60"], ["Powder", "0", "10", "20"], ["Sugar", "20", "20", "20"], ["Total", "100", "100", "100"]])
    assert item.status == PASS and "3 components" in item.note


def test_thousands_with_a_comma():
    item = _one([["Food", "Outbreaks", "Cases"], ["Fish", "50", "1,283"], ["Meat", "21", "248"], ["Eggs", "1", "24"], ["Total", "72", "1,555"]])
    assert item.status == PASS and "All agree" in item.note
    # decimal commas stay decimal
    item = _one([["Состав, %", "A"], ["Белок", "1,283"], ["Жир", "2,5"], ["Вода", "96,217"], ["Итого", "100,0"]])
    assert item.status == PASS
    assert T._plain_thousands([["", "A"], ["x", "0,125"], ["y", "12"]])[1][1] == "0,125"
    assert T._plain_thousands([["", "A"], ["x", "1,505,625"], ["y", "2,16"]]) == [["", "A"], ["x", "1505625"], ["y", "2,16"]]


def test_subtotals_inside_subtotals():
    rows = [["Ingredient, %", "A", "B"], ["Meat", "70.0", "70.0"], ["Additives", "30.0", "30.0"], ["Salt", "2.0", "3.0"],
            ["Plant powder", "28.0", "27.0"], ["Pea", "20.0", "7.0"], ["Bean", "8.0", "20.0"], ["Total", "100.0", "100.0"]]
    item = _one(rows)
    assert item.status == INFO and "subtotals" in item.note


def test_total_of_the_group_rows_alone():
    # the acids do not add up to their classes (minor ones are not listed), the classes add up to the total
    item = _one([["Fatty acid, %", "A", "B"], ["C16:0", "20.0", "21.0"], ["SFA", "26.0", "27.0"], ["C18:1", "30.0", "31.0"],
                 ["MUFA", "33.0", "33.0"], ["C18:2", "39.0", "38.0"], ["PUFA", "41.0", "40.0"], ["Total", "100.0", "100.0"]])
    assert item.status == PASS


def test_total_excluding_a_row():
    item = _one([["Amino acid", "A"], ["Histidine", "31.1"], ["Leucine", "64.0"], ["Lysine", "69.0"],
                 ["Total (excluding histidine)", "133.0"], ])
    assert item is not None and item.status == PASS


def test_total_that_is_no_sum_of_the_rows_goes_to_manual_check():
    # shares add up to 100, the total is the amount of all fatty acids per 100 g
    item = _one([["Acid", "CON", "TRT"], ["C16:0", "40.0", "41.0"], ["C18:1", "35.0", "33.0"], ["C18:2", "25.0", "26.0"],
                 ["Total (g/100 g)", "61.3", "62.9"]])
    assert item.status == INFO and "Do not agree" not in item.note


def test_error_is_reported_next_to_a_column_of_means():
    item = _one([["Farm", "Cows", "Samples", "Mean age"], ["A", "30", "12", "3.1"], ["B", "45", "20", "4.4"], ["C", "25", "18", "5.0"],
                 ["Total", "100", "46", "4.2"]])
    assert item.status == WARN and "Samples: sum 50, printed 46" in item.note and "Mean age: sum" not in item.note


def test_a_sum_below_the_total_is_reported_when_the_other_columns_agree():
    rows = [["Oxide, %", "A", "B", "C"], ["SiO2", "60.0", "50.0", "55.0"], ["CaO", "30.0", "44.0", "40.0"], ["MgO", "9.0", "6.0", "5.0"],
            ["Total", "100.0", "100.0", "100.0"]]
    item = _one(rows)
    assert item.status == WARN and "A: sum 99, printed 100" in item.note
    rows[2][2] = "43.0"  # now one of three agrees: minor components may be unlisted
    assert _one(rows).status == INFO


def test_a_little_more_than_rounding():
    item = _one([["Acid, mg/g", "A"], ["Leu", "250.02"], ["Lys", "250.01"], ["Val", "250.01"], ["Total", "750.05"]])
    assert item.status == PASS
    item = _one([["Acid, mg/g", "A"], ["Leu", "250.02"], ["Lys", "250.01"], ["Val", "250.07"], ["Total", "750.07"]])
    assert item.status == INFO and "rounding in steps" in item.note and "250" not in item.label


def test_classes_listed_after_the_components():
    item = _one([["Amino acid", "mg/g", "%"], ["Asp", "60.0", "30.0"], ["Lys", "40.0", "20.0"], ["Leu", "100.0", "50.0"],
                 ["Acidic", "60.0", "30.0"], ["Basic", "40.0", "20.0"], ["Hydrophilic", "100.0", "50.0"], ["Total", "200.0", "100.0"]])
    assert item.status == INFO and "subtotals" in item.note


# ---- shapes met in the test half of the fourth run
def test_ratio_inside_a_word_is_not_a_ratio():
    rows = [["Way", "Concentration, mg/L", "Mass, t"], ["Landfill", "50.0", "20"], ["Incineration", "30.0", "30"], ["Other", "20.0", "10"],
            ["Total", "100.0", "60"]]
    assert _one(rows).status == PASS and "3 components" in _one(rows).note
    rows[1][1] = "53.0"
    assert _one(rows).status == WARN


def test_subtotal_rows_are_not_added():
    assert _one([["Kind", "Outbreaks"], ["Yes", "42"], ["No", "115"], ["Subtotal", "157"], ["Unknown", "245"], ["Total", "402"]]).status == PASS


def test_energy_as_a_cost_is_added_when_the_sum_then_agrees():
    assert _one([["Item", "EUR"], ["Energy", "300"], ["Labour", "500"], ["Water", "200"], ["Total", "1000"]]).status == PASS


def test_several_answers_per_respondent_are_not_a_sum():
    item = _one([["Symptom", "No. (%)"], ["Vomiting", "406 (65.5)"], ["Diarrhea", "410 (66.1)"], ["Jaundice", "165 (26.6)"], ["Total", "620 (100.0)"]])
    assert item.status == INFO and "several rows" in item.note
    # counts that add up to more than the total while the shares add up to 100 stay a disagreement
    item = _one([["Year", "n (%)"], ["2021", "54 (50.0)"], ["2022", "30 (30.0)"], ["2023", "20 (20.0)"], ["Total", "100 (100.0)"]])
    assert item.status == WARN


def test_percent_of_positive_samples_is_a_rate():
    item = _one([["Product", "Tested", "Percent of disqualified samples"], ["Meat", "100", "7.75%"], ["Poultry", "100", "15.66%"], ["Total", "200", "11.70%"]])
    assert item.status != WARN


def test_large_whole_numbers_rounded_to_three_digits():
    item = _one([["Stage", "Waste, kg"], ["Intake", "68.0"], ["Preparation", "2010"], ["Assembly", "10,400"], ["Despatch", "905"], ["Total", "13,337"]])
    assert item.status == INFO and "rounding in steps" in item.note


# ---- shapes met in the fifth run
def test_rounded_whole_numbers_do_not_hide_a_large_error():
    rows = [["Ingredient", "kcal A", "kcal B"], ["Casein", "800", "800"], ["Starch", "1600", "1660"], ["Sucrose", "1000", "1000"], ["Oil", "600", "600"], ["Total", "4000", "4000"]]
    assert _one(rows).status == WARN


def test_residual_sd_column_is_not_added():
    assert _one([["Acid", "Control", "RSD1"], ["Arg", "0.67", "0.06"], ["Cys", "0.15", "0.05"], ["His", "1.32", "0.12"], ["Sum", "2.14", "0.15"]]).status == PASS


def test_numbers_in_brackets_are_not_a_column_of_names():
    item = _one([["Source", "All No.", "All (%)", "Type A No.", "Type A (%)"], ["Food", "200", "(44)", "146", "(45)"], ["Beef", "126", "(63)", "124", "(85)"],
                 ["Fruit", "74", "(37)", "22", "(15)"], ["Person", "87", "(19)", "54", "(17)"], ["Unknown", "169", "(37)", "125", "(38)"], ["Total", "456", "(100)", "325", "(100)"]])
    assert item.status != WARN and "subtotals" in item.note


def test_shares_between_amounts_are_not_added():
    rows = [["Region", "Flour", "Share of flour", "Oil", "Share of oil", "Total"], ["Urban", "101683", "50.9", "15815", "10.9", "117498"], ["Rural", "77073", "46.6", "15906", "11.4", "92979"]]
    assert _one(rows).status == PASS
    rows = [["Acid", "A", "B"], ["Ser", "76.36", "52.26"], ["Gly", "27.76", "39.60"], ["Glu", "144.67", "219.12"], ["Hydrophobic (%)", "55.55", "64.99"], ["Total", "248.79", "310.98"]]
    assert _one(rows).status == PASS


def test_two_numbers_run_together_are_not_read():
    rows = [["Ingredient", "A", "B"], ["Maize", "60", "59.20"], ["Soy", "39.5", "39.50"], ["Salt, pollen", "0.50", "0.500.80"], ["Total", "100", "100"]]
    assert _one(rows).status != WARN


def test_no_agreement_adds_every_section():
    head = lambda t: [t] * 3  # noqa: E731
    item = _one([["Item", "A", "B"], head("Umami"), ["Asp", "10", "12"], ["Glu", "30", "35"], head("Sweet"), ["Ser", "50", "55"], ["Gly", "60", "61"],
                 head("Bitter"), ["His", "20", "21"], ["Tyr", "25", "24"], ["Total", "190", "200"]])
    assert "from 6 components" in item.note
