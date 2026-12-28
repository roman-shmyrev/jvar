"""Activation energy recalculated from the manuscript's own rate constants (jvar_verify.kinetics).

Real cases use the numbers printed in two published papers rechecked by JVAR (docs/rechecks/):
Sun et al. 2020, Foods 9, 397 (Tables 4 and 6) and Soceanu et al. 2021, Proceedings 70, 55 (Table 3, Abstract).
The expected values were computed independently (docs/rechecks/*/recheck.py)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from jvar_verify import kinetics as K  # noqa: E402
from jvar_verify.model import INFO, PASS, WARN  # noqa: E402

SUN_T4 = [["T (°C)", "25", "35", "45", "55", "65"],
          ["k (min−1)", "0.0102 ± 0.0021", "0.0125 ± 0.0012", "0.0159 ± 0.0037", "0.0192 ± 0.0033", "0.0257 ± 0.0113"],
          ["R2", "0.9685", "0.9761", "0.9623", "0.9864", "0.9763"],
          ["Ea (kJ/mol) (95% EI)", "4.756 (3.908, 5.604)", "", "", "", ""]]
SUN_T6 = [["T (°C)", "80", "90", "100", "110", "120"],
          ["k (10−2 min−1)", "0.0453 ± 0.0359", "0.0515 ± 0.0296", "0.0633 ± 0.0044", "0.0757 ± 0.0226", "0.0982 ± 0.2248"],
          ["Ea (kJ/mol) (95% EI)", "2.569 (1.721, 3.417)", "", "", "", ""]]
SOCEANU = [["Temperature (K)", "k sample 1 (min−1)", "k sample 2 (min−1)", "k sample 3 (min−1)", "k sample 4 (min−1)"],
           ["277", "5 × 10⁻⁴", "4 × 10⁻⁴", "3 × 10⁻⁴", "2.97 × 10⁻⁴"],
           ["295", "6 × 10⁻⁴", "5 × 10⁻⁴", "4 × 10⁻⁴", "4.5 × 10⁻⁴"]]
SOCEANU_TEXT = ("The activation energy values were between 7289.24 kJ mol−1 and 15689.54 kJ mol−1 "
                "for the four samples (R2 0.9986).")
GUIDE = [["T, °C", "20", "40"], ["k, d−1", "0.010", "0.045"]]  # the worked example of the site guide: Ea = 57.4 kJ/mol


def _items(text, tables):
    chk = K.check(text, tables)
    assert chk is not None
    return chk, chk.items


def test_parse_number_forms():
    assert K.parse_number("0.0102 ± 0.0021")[0] == pytest.approx(0.0102)
    assert K.parse_number("5 × 10⁻⁴")[0] == pytest.approx(5e-4)
    assert K.parse_number("2.97×10^-4")[0] == pytest.approx(2.97e-4)
    assert K.parse_number("1,5041")[0] == pytest.approx(1.5041)
    assert K.parse_number("57 400")[0] == pytest.approx(57400)
    assert K.parse_number("−0.5")[0] == pytest.approx(-0.5)
    v, half = K.parse_number("0.045")
    assert half == pytest.approx(0.0005)
    assert K.parse_number("n.d.") is None


def test_sun_2020_both_tables_disagree():
    chk, items = _items("", [SUN_T4, SUN_T6])
    assert chk.status == WARN and len(items) == 2
    assert all(i.status == WARN for i in items)
    assert "Ea = 19 kJ/mol" in items[0].note and "Reported in the same table: 4.76" in items[0].note
    assert "Ea = 22.2 kJ/mol" in items[1].note
    # none of the common slips explains these numbers, so no explanation is offered
    assert "Possible explanation" not in items[0].note and "Possible explanation" not in items[1].note


def test_soceanu_2021_unit_label():
    chk, items = _items(SOCEANU_TEXT, [SOCEANU])
    assert len(items) == 4 and all(i.status == WARN for i in items)
    assert all("unit is J/mol rather than kJ/mol" in i.note for i in items)
    assert "95% interval" in items[0].note and "Two points always lie on a line" in items[0].note
    # the value in parentheses (R2) is not taken for an activation energy
    assert not any(abs(v - 0.9986e3) < 1 for v, _ in K.reported_in_text(SOCEANU_TEXT))


def test_agreeing_value_passes_with_its_source():
    chk, items = _items("The activation energy was 57.4 kJ/mol (95% CI 50–65 kJ/mol).", [GUIDE])
    assert chk.status == PASS and items[0].status == PASS
    assert "Agrees with the value reported in the text" in items[0].note


@pytest.mark.parametrize("reported, hint", [
    ("Ea = 24.9 kJ/mol", "log10 k"),
    ("an activation energy of 0.50 kJ/mol", "temperature left in °C"),
    ("the activation energy was 57400 kJ/mol", "unit is J/mol rather than kJ/mol"),
    ("энергия активации составила 57,4 Дж/моль", "unit is kJ/mol rather than J/mol"),
])
def test_common_slips_are_named(reported, hint):
    chk, items = _items(reported, [GUIDE])
    assert items[0].status == WARN and hint in items[0].note
    assert "Check how Ea was obtained" in items[0].note


def test_columns_and_russian_headers():
    table = [["Температура, °C", "Константа скорости, сут⁻¹"], ["20", "0,010"], ["40", "0,045"]]
    chk, items = _items("Энергия активации равна 57,4 кДж/моль.", [table])
    assert items[0].status == PASS
    assert "кДж/моль" in items[0].note_ru


def test_kelvin_inferred_and_regression_interval():
    T = [298.15, 308.15, 318.15, 328.15]
    k = [round(1e8 * 2.718281828 ** (-60000 / (8.314462618 * t)), 8) for t in T]
    table = [["Temperature (K)"] + [str(t) for t in T], ["k (s-1)"] + [f"{v:.6g}" for v in k]]
    chk, items = _items("Ea = 60.0 kJ/mol", [table])
    assert items[0].status == PASS and "Ea = 60 kJ/mol" in items[0].note


def test_time_columns_and_other_k_like_headers_are_not_read():
    table = [["t (min)", "C (mg/L)", "kinetic order"], ["0", "10.0", "1"], ["30", "8.1", "1"], ["60", "6.6", "1"]]
    assert K.check("no energy here", [table]) is None
    kj = [["T (°C)", "20", "40"], ["kJ/kg", "1.0", "2.0"]]
    assert K.check("", [kj]) is None


def test_reported_without_table_goes_to_manual_check():
    chk, items = _items("The activation energy was 80 kJ/mol.", [])
    assert items[0].status == INFO and items[0].level == "manual"


def test_unknown_temperature_unit_is_not_guessed():
    table = [["Temperature", "160", "180"], ["k", "0.01", "0.02"]]  # 160-180: could be °C or a typo for K
    chk, items = _items("", [table])
    assert items[0].status == INFO and "could not be determined" in items[0].note


def test_no_kinetics_no_check():
    assert K.check("A study of sorption isotherms.", [[["a", "b"], ["1", "2"]]]) is None


def test_markdown_tables_are_read(tmp_path):
    from jvar_verify import extract
    md = tmp_path / "m.md"
    md.write_text("# Results\n\nThe activation energy was 57.4 kJ/mol.\n\n| T, °C | k, d−1 |\n|---|---|\n| 20 | 0.010 |\n| 40 | 0.045 |\n",
                  encoding="utf-8")
    ms = extract.load(md)
    assert ms.md_tables == [[["T, °C", "k, d−1"], ["20", "0.010"], ["40", "0.045"]]]
    assert ms.tables == []  # table text is already in the paragraphs; kept apart so nothing is counted twice
    chk = K.check(ms.text, ms.md_tables)
    assert chk.items[0].status == PASS


def test_pipeline_and_report_show_the_check(tmp_path):
    from jvar_verify import run
    from jvar_verify.report import render
    md = tmp_path / "m.md"
    md.write_text("# Kinetics of quality loss\n\n## Results\n\nThe activation energy was 24.9 kJ/mol.\n\n"
                  "| T, °C | k, d−1 |\n|---|---|\n| 20 | 0.010 |\n| 40 | 0.045 |\n", encoding="utf-8")
    res = run(md, online=False)
    kin = next(c for c in res["checks"] if c["key"] == "kinetics")
    assert kin["status"] == "warn" and "log10 k" in kin["items"][0]["note"]
    html = render(res)
    assert "Энергия активации, пересчитанная по константам скорости" in html and "lg k" in html


# ---- forms met in published open-access papers (docs/field-test)
def test_long_table_is_split_by_sample():
    table = [["Sample", "Temperature (°C)", "k (d-1)"],
             ["A", "20", "0.010"], ["A", "40", "0.045"], ["B", "20", "0.020"], ["B", "40", "0.090"]]
    chk, items = _items("The activation energy was 57.4 kJ/mol.", [table])
    assert len(items) == 2 and all(i.status == PASS for i in items)
    assert "(A)" in items[0].label and "(B)" in items[1].label


def test_gas_constant_is_not_an_activation_energy():
    assert K.reported_in_text("Ea was obtained from ln k = ln A − Ea/RT, where R is 8.314 J/mol·K.") == []


def test_value_in_another_table_counts_and_text_only_values_are_not_a_warning():
    ea_table = [["Sample", "Ea (kJ/mol)"], ["A", "57.4"], ["B", "60.1"]]
    chk, items = _items("", [GUIDE, ea_table])
    assert items[0].status == PASS and "another table" in items[0].note
    chk, items = _items("Adsorption had an activation energy of 12 kJ/mol.", [GUIDE])  # other data, no common slip
    assert items[0].status == INFO and "may belong to other data" in items[0].note


def test_sign_reversed_suggests_a_time_column():
    table = [["T (°C)", "20", "40"], ["k (h)", "0.045", "0.010"]]  # decreasing: a time, not a rate constant
    chk, items = _items("", [table, [["Oil", "Ea (kJ/mol)"], ["X", "57.4"], ["Y", "70.0"]]])
    assert items[0].status == WARN and "sign reversed" in items[0].note and "negative" in items[0].note


# ---- cases met in the second field run (262 papers reporting an activation energy)

def _k(ea_kj: float, t_c: float, a: float = 1e6) -> str:
    return f"{a * 2.718281828459045 ** (-ea_kj * 1000 / (8.314462618 * (t_c + 273.15))):.4g}"


def test_samples_one_under_another_with_digits_in_their_names_and_blank_cells():
    # "Sample 1" reads as a number; the name is printed once and the cells below are blank
    table = [["Sample No.", "Temperature (°C)", "Drying rate constant, k (h-1)"],
             ["Sample 1", "55", _k(40, 55)], ["", "60", _k(40, 60)], ["", "65", _k(40, 65)],
             ["Sample 2", "55", _k(60, 55)], ["", "60", _k(60, 60)], ["", "65", _k(60, 65)]]
    chk, items = _items("The activation energies were 40.0 and 60.0 kJ/mol.", [table])
    assert len(items) == 2 and all(i.status == PASS for i in items)
    assert "(Sample 1)" in items[0].label and "(Sample 2)" in items[1].label


def test_section_headings_carry_their_own_activation_energy():
    table = [["Incubation temperature", "Inactivation rate constant kd"], ["K", "min-1"],
             ["Wild type (Ea = 50.0 kcal mol-1)"] * 2] + [[str(t), _k(50 * 4.184, t - 273.15, 1e28)] for t in (353, 348, 343, 338)] + \
            [["Mutant (Ea = 35.0 kcal mol-1)"] * 2] + [[str(t), _k(35 * 4.184, t - 273.15, 1e19)] for t in (353, 348, 343, 338)]
    chk, items = _items("", [table])
    assert len(items) == 2 and all(i.status == PASS for i in items)
    assert "Mutant" in items[1].label and "for the same series" in items[1].note


def test_two_label_columns_and_restarting_temperatures():
    pair = [["Sample", "Packaging", "Storage temperature (°C)", "k (d-1)"]]
    for smp in ("Beans", "Roast"):
        for pk, ea in (("BT", 50), ("CC", 70)):
            pair += [[smp, pk, str(t), _k(ea, t)] for t in (15, 25, 40)]
    chk, items = _items("Ea = 50.0 kJ/mol; Ea = 70.0 kJ/mol", [pair])
    assert len(items) == 4 and all(i.status == PASS for i in items)
    restart = [["Treatment", "Frying temperature (°C)", "k (s-1)"],
               ["Non-PEF", "170", _k(100, 170)], ["(blanching only)", "180", _k(100, 180)], ["", "190", _k(100, 190)],
               ["PEF low", "170", _k(80, 170)], ["(1 kV/cm)", "180", _k(80, 180)], ["", "190", _k(80, 190)]]
    chk, items = _items("Ea of 100.0 and 80.0 kJ/mol", [restart])
    assert len(items) == 2 and all(i.status == PASS for i in items)


def test_repeated_temperatures_are_not_one_series():
    # a review table: k at 24, 20, 20, 20 °C from different studies; also no division by zero
    table = [["Matrix", "T (°C)", "k × 103"], ["zein", "20", "67"], ["zein", "20", "48"], ["chitosan", "20", "24"], ["zein", "20", "18"]]
    chk, items = _items("Ea = 50 kJ/mol", [table])
    assert any(i.status == INFO and "temperatures repeat" in i.note for i in items)


def test_label_rows_and_ranges_are_not_data_points():
    table = [["Temperature (°C)", "k × 10-2 (min-1)", "D value (min)"]] + \
            [[str(t), _k(55, t, 1e7), "1.0"] for t in (120, 130, 140, 150)] + \
            [["Ea 55.0 ± 6.8 kJ/mol (0.93)", "Ea 55.0 ± 6.8 kJ/mol (0.93)", "zT 61.7 °C"]]
    chk, items = _items("", [table])
    assert len(items) == 1 and items[0].status == PASS and "at 4 temperatures" in items[0].label
    ranges = [["Sample", "T, °C", "k150C, s-1"], ["10a", "160–180", "0.015"], ["10f", "110–120", "0.084"], ["10g", "80–105", "12"]]
    assert K.series_from_table(ranges)[0] == []


def test_ratio_of_rate_constants_and_unit_exponent_are_not_read():
    assert not K._is_k("kH/kD")
    table = [["Carotenoid", "Temperature", "k (days‒1)", "Ea (kJ·mol‒1)"],
             ["Z", "4 °C", _k(20, 4), "20.0"], ["Z", "25 °C", _k(20, 25), "-"], ["Z", "40 °C", _k(20, 40), "-"]]
    found, reported = K.series_from_table(table)
    assert [round(v) for v, _ in reported] == [20000]  # not the "1" of "mol‒1"


def test_activation_energy_over_r_in_kelvin():
    table = [["T (°C)", "20", "40"], ["k (d-1)", _k(57.4, 20), _k(57.4, 40)], ["Ea/R", "6904", ""]]
    chk, items = _items("", [table])
    assert items[0].status == PASS


def test_agreement_means_reproduced_not_inside_a_wide_interval():
    # three scattered points: 20 kJ/mol lies inside the 95% interval of the fit but does not come out of the printed k
    table = [["T (°C)", "50", "60", "70"], ["k (h-1)", "0.0100", "0.0180", "0.0220"]]
    chk, items = _items("", [table, [["Sample", "Ea (kJ/mol)"], ["A", "20.0"]]])
    assert items[0].status == INFO and "not reproduced" in items[0].note and "не воспроизводится" in items[0].note_ru


def test_printed_ea_of_another_series_in_the_table():
    # one Ea printed for the table; it comes from the zero-order series, the first-order series has none of its own
    table = [["Temperature (°C)", "Kinetic model", "k (h-1)", "Ea (kJ/mol)"]]
    for t in (60, 70, 80, 90):
        table += [[str(t), "0", _k(12, t, 10), "12.0"], [str(t), "1", _k(4, t, 10), "12.0"]]
    chk, items = _items("", [table])
    assert sorted(i.status for i in items) == [INFO, PASS]
    assert any("agrees with another series" in i.note for i in items)


def test_peleg_constants_are_not_rate_constants():
    table = [["Parameter", "Beans", "Beans", "Beans"], ["T", "18", "25", "32"], ["k1", "0.92", "1.16", "0.36"],
             ["k2", "0.83", "0.75", "0.81"], ["Ea/R", "6099", "", ""]]
    chk, items = _items("Hydration was described with the Peleg model.", [table])
    assert len(items) == 2 and all(i.status == INFO and "Peleg" in i.note for i in items)


# ---- false alarms of the held-out samples (0.6.62)
def _arrhenius_rows(ea_cell, extra_head=(), extra=()):
    import math
    ks = [f"{math.exp(20 - 60000 / 8.314 / t):.5g}" for t in (277, 283, 289, 295)]
    return [["T (K)", "k (1/day)", "Ea (J/mol)", *extra_head]] + [[str(t), k, ea_cell, *extra] for t, k in zip((277, 283, 289, 295), ks)]


def test_thousands_comma_in_joules():
    from jvar_verify import kinetics
    item = kinetics.check("", [_arrhenius_rows("60,000 ± 863")]).items[0]
    assert item.status == "pass", item.note


def test_a_table_with_references_is_not_one_series():
    from jvar_verify import kinetics
    rows = _arrhenius_rows("25,000", ("Ref.",), ("[12]",))
    item = kinetics.check("", [rows]).items[0]
    assert item.status == "info" and "references" in item.note


def test_ea_under_a_two_row_header():
    from jvar_verify import kinetics
    rows = _arrhenius_rows("60,000 ± 863")
    table = [["T (K)", "k (1/day)", "Arrhenius model"], *rows]
    assert kinetics.check("", [table]).items[0].status == "pass"


def test_the_ends_of_a_range_are_not_the_value_of_a_series():
    from jvar_verify import kinetics
    rows = [r[:2] for r in _arrhenius_rows("")]
    item = kinetics.check("The Ea values varied from 26,058 J/mol to 131,842 J/mol.", [rows]).items[0]  # 26.058 = 60 / 2.303
    assert item.status == "info", item.note
