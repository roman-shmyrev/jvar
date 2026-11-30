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
    table[4][1] = "101"
    assert T.check([table]).items[0].status == WARN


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
