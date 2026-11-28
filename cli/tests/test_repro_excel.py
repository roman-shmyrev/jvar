"""Spreadsheet recalculation through Microsoft Excel (COM, Windows) on the same synthetic workbooks as
test_repro.py. Excel is slow to start (about 10–15 s per workbook), so these tests run only on request:

    set JVAR_EXCEL=1   (PowerShell: $env:JVAR_EXCEL = "1")
    python -m pytest -q tests/test_repro_excel.py

They are skipped when Excel is not available. The `formulas` engine is switched off so that Excel is used.
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from xlsx_build import build  # noqa: E402

from jvar_verify import repro  # noqa: E402
from jvar_verify.model import FAIL, PASS, WARN  # noqa: E402

pytestmark = pytest.mark.skipif(
    os.environ.get("JVAR_EXCEL") != "1" or os.name != "nt" or not shutil.which("powershell"),
    reason="Excel tests run only with JVAR_EXCEL=1 on Windows with Excel installed")


@pytest.fixture(autouse=True)
def excel_only(monkeypatch):
    monkeypatch.setattr(repro, "_recalc_formulas_pkg", lambda path: None)


def _item(tmp_path, sheets):
    p = build(tmp_path / "calc.xlsx", sheets)
    engine, _ = repro.recalc(p)
    if engine != "excel":
        pytest.skip("Excel could not be started")
    return repro.check([p], {"results": ["x"]}, []).items[0]


def test_consistent_workbook_is_reproduced(tmp_path):
    it = _item(tmp_path, {"Data": {"A1": 2.5, "A2": 4, "A3": ("=A1*A2", 10.0), "A4": ("=SUM(A1:A3)", 16.5),
                                   "A5": ("=ROUND(A4/3,2)", 5.5)}})
    assert it.status == PASS and "excel on" in it.note


def test_stale_saved_value_is_a_failure(tmp_path):
    it = _item(tmp_path, {"Data": {"A1": 2.5, "A2": 4, "A3": ("=A1*A2", 10.0), "A4": ("=SUM(A1:A3)", 17.0)}})
    assert it.status == FAIL and "DATA!A4" in it.note


def test_no_saved_values_is_not_reproduced(tmp_path):
    it = _item(tmp_path, {"Data": {"A1": 2.5, "A2": 4, "A3": ("=A1*A2", None)}})
    assert it.status == WARN and "no saved value" in it.note


def test_unknown_function_is_not_reproduced(tmp_path):
    it = _item(tmp_path, {"Data": {"A1": 1, "A2": ("=MYUDF(A1)", 7.0), "A3": ("=A1+1", 2.0)}})
    assert it.status == WARN and "not evaluated" in it.note


def test_cyrillic_sheet_names(tmp_path):
    it = _item(tmp_path, {"Входные данные": {"B2": 3}, "Calc sheet": {"C1": ("='Входные данные'!B2^2", 9.0)}})
    assert it.status == PASS
