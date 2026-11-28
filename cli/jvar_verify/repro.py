"""Reproducibility: recalculate attached workbooks / scripts and trace the manuscript's numbers to them.

Spreadsheets (.xlsx):
  1. recalculate every formula with an available engine (the `formulas` package, or Microsoft Excel via COM
     on Windows); without an engine only the values cached in the file are used, and the report says so;
  2. compare recalculated values with the cached ones (a mismatch means the file was saved with stale results);
  3. trace numbers quoted in the manuscript (abstract, results, conclusions, tables) to values in the workbook.
Scripts (.py): run only with allow_code=True, isolated (`python -I`) in a temporary copy, with a timeout;
numbers printed to stdout join the pool of traceable values.
"""
from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .model import FAIL, INFO, PASS, WARN, Check

NUM_RX = re.compile(r"(?<![\w.\-/])[−-]?\d{1,3}(?:[   ,]\d{3})+(?:[.,]\d+)?(?![\w/])|(?<![\w.\-/])[−-]?\d+(?:[.,]\d+)?(?![\w/])")


# ---------------------------------------------------------------- workbook values
def _cached_values(path: Path) -> dict[str, float]:
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    out = {}
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, (int, float)) and not isinstance(c.value, bool):
                    out[f"{ws.title}!{c.coordinate}"] = float(c.value)
    return out


def _formula_cells(path: Path) -> set[str]:
    import openpyxl
    wb = openpyxl.load_workbook(path)
    return {f"{ws.title}!{c.coordinate}" for ws in wb.worksheets for row in ws.iter_rows() for c in row
            if isinstance(c.value, str) and c.value.startswith("=")}


def _recalc_formulas_pkg(path: Path) -> dict[str, float] | None:
    try:
        import formulas  # type: ignore
    except ImportError:
        return None
    try:
        xl = formulas.ExcelModel().loads(str(path)).finish()
        sol = xl.calculate()
    except Exception:  # an engine failure must not break the whole report; another engine or the cached values are used
        return None
    out = {}
    for k, v in sol.items():
        m = re.match(r"'?\[.*?\](.+?)'?!([A-Z]+\d+)$", str(k))
        if not m:
            continue
        try:
            val = v.value[0][0]
        except Exception:
            continue
        if isinstance(val, (int, float)) and not isinstance(val, bool):
            out[f"{m.group(1)}!{m.group(2)}"] = float(val)
    return out or None


_EXCEL_PS = r"""
param([string]$In, [string]$Out)
$xl = New-Object -ComObject Excel.Application
$xl.Visible = $false; $xl.DisplayAlerts = $false
try { $wb = $xl.Workbooks.Open($In); $xl.CalculateFull(); $wb.SaveAs($Out, 51); $wb.Close($false); "ok" }
finally { $xl.Quit(); [System.Runtime.InteropServices.Marshal]::ReleaseComObject($xl) | Out-Null }
"""


def _recalc_excel_com(path: Path) -> dict[str, float] | None:
    if os.name != "nt" or not shutil.which("powershell"):
        return None
    tmp = Path(tempfile.mkdtemp(prefix="jvar_recalc_"))
    try:
        src = tmp / ("in" + path.suffix)
        shutil.copy2(path, src)
        out = tmp / "recalc.xlsx"
        ps = tmp / "recalc.ps1"
        ps.write_text(_EXCEL_PS, encoding="utf-8-sig")
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps),
                            "-In", str(src), "-Out", str(out)], capture_output=True, text=True, timeout=240)
        if r.returncode != 0 or not out.exists():
            return None
        return _cached_values(out)
    except Exception:
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def recalc(path: Path) -> tuple[str, dict[str, float]]:
    """Return (engine, values). Engine is 'formulas', 'excel' or 'cached' (no recalculation)."""
    for name, fn in (("formulas", _recalc_formulas_pkg), ("excel", _recalc_excel_com)):
        vals = fn(path)
        if vals:
            return name, vals
    return "cached", _cached_values(path)


# ---------------------------------------------------------------- scripts
def run_script(path: Path, timeout: int = 120) -> tuple[int, list[float], str]:
    tmp = Path(tempfile.mkdtemp(prefix="jvar_script_"))
    try:
        for f in path.parent.iterdir():  # the script may read data files beside it
            if f.is_file() and f.stat().st_size < 50_000_000:
                shutil.copy2(f, tmp / f.name)
        r = subprocess.run([sys.executable, "-I", str(tmp / path.name)], cwd=tmp, capture_output=True,
                           text=True, timeout=timeout)
        nums = [v for v, _ in (_parse_num(t, ".") for t in NUM_RX.findall(r.stdout)) if v is not None]
        return r.returncode, nums, (r.stderr or "")[-300:]
    except subprocess.TimeoutExpired:
        return -1, [], f"timeout after {timeout}s"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- numbers in the manuscript
def _decimal_mark(text: str) -> str:
    dot = len(re.findall(r"\d\.\d", text))
    comma = len(re.findall(r"\d,\d{1,2}(?!\d)", text))
    return "," if comma > dot else "."


def _parse_num(tok: str, dec: str) -> tuple[float | None, int]:
    t = tok.replace("−", "-").replace(" ", "").replace(" ", "").replace(" ", "")
    if dec == ".":
        t = t.replace(",", "")
    else:
        t = t.replace(".", "").replace(",", ".") if re.search(r",\d+$", t) else t.replace(",", "")
    try:
        v = float(t)
    except ValueError:
        return None, 0
    d = len(t.split(".")[1]) if "." in t else 0
    return v, d


def manuscript_numbers(sections: dict[str, list[str]], tables: list[list[list[str]]]) -> list[tuple[str, float, int]]:
    """Numbers worth tracing: from abstract, results, discussion, conclusions and tables."""
    keys = ("abstract", "results", "discussion", "conclusion")
    paras = [p for k in keys for p in sections.get(k, [])]
    paras += [" | ".join(r) for t in tables for r in t]
    text = "\n".join(paras)
    text = re.sub(r"\([^()]*\b(19|20)\d{2}[a-z]?\)", " ", text)     # author–year citations
    text = re.sub(r"\[[\d,\s–\-]+\]", " ", text)                     # numeric citations
    text = re.sub(r"\b(?:Eqs?\.|Table|Fig\.|Figure|Online Resource|Таблица|Рис\.)\s*\(?\d+\)?", " ", text)
    dec = _decimal_mark(text)
    out, seen = [], set()
    for tok in NUM_RX.findall(text):
        v, d = _parse_num(tok, dec)
        if v is None:
            continue
        if d == 0 and (abs(v) < 10 or (1900 <= v <= 2100)):
            continue                                                 # small counts and years
        key = (round(v, 6), d)
        if key in seen:
            continue
        seen.add(key)
        out.append((tok.strip(), v, d))
    return out


def _matches(v: float, d: int, pool: list[float]) -> bool:
    tol = 0.5 * 10 ** (-d) + 1e-9
    trailing = 0
    if d == 0:
        s = str(int(abs(v)))
        trailing = len(s) - len(s.rstrip("0"))
    for w in pool:
        if not math.isfinite(w):
            continue
        for cand in (w, w * 100):
            if abs(cand - v) <= tol:
                return True
            if trailing and abs(round(cand, -trailing) - v) < 1e-9 and abs(cand) >= 10 ** trailing:
                return True
    return False


# ---------------------------------------------------------------- check
def check(calc_files: list[str | Path], sections: dict[str, list[str]], tables: list[list[list[str]]],
          allow_code: bool = False) -> Check:
    chk = Check("reproducibility", "Calculations reproduced and numbers traced")
    if not calc_files:
        chk.add(WARN, "No calculation files attached", "attach the workbook or scripts behind the results")
        chk.summary = "nothing to reproduce"
        return chk.settle()
    pool: list[float] = []
    for f in map(Path, calc_files):
        if f.suffix.lower() in (".xlsx", ".xlsm"):
            engine, vals = recalc(f)
            up = lambda d: {k.upper(): v for k, v in d.items()}  # engines differ in sheet-name case
            vals, cached = up(vals), up(_cached_values(f))
            fcells = {k.upper() for k in _formula_cells(f)}
            if engine == "cached":
                chk.add(WARN, f"{f.name}: recalculation not run", "no engine available (install `formulas`, or run on Windows with Excel); cached values used",
                        "manual", "нет средства пересчёта (установите formulas или запустите на Windows с Excel); использованы сохранённые значения",
                        f"{f.name}: пересчёт не запускался")
            else:
                compared = [k for k in fcells if k in cached and k in vals]
                diffs = [k for k in compared if not math.isclose(cached[k], vals[k], rel_tol=1e-6, abs_tol=1e-9)]
                not_evaluated = sorted(k for k in fcells if k not in vals)
                no_saved = sorted(k for k in fcells if k in vals and k not in cached)
                if diffs:
                    chk.add(FAIL, f"{f.name}: recalculated values differ from saved ones",
                            f"{len(diffs)} of {len(compared)} compared formula cells, e.g. " + ", ".join(sorted(diffs)[:5]))
                elif not fcells:
                    chk.add(INFO, f"{f.name}: no formulas", "the workbook holds values only; there is nothing to recalculate",
                            "found", "в таблице только значения; пересчитывать нечего", f"{f.name}: формул нет")
                elif not_evaluated or no_saved:
                    gaps_en = "; ".join(s for s in (
                        f"{len(not_evaluated)} not evaluated by the engine (e.g. {', '.join(not_evaluated[:3])})" if not_evaluated else "",
                        f"{len(no_saved)} have no saved value to compare with (e.g. {', '.join(no_saved[:3])})" if no_saved else "") if s)
                    gaps_ru = "; ".join(s for s in (
                        f"{len(not_evaluated)} не вычислены средством пересчёта (например, {', '.join(not_evaluated[:3])})" if not_evaluated else "",
                        f"у {len(no_saved)} нет сохранённого значения для сравнения (например, {', '.join(no_saved[:3])})" if no_saved else "") if s)
                    ok_en = ", all matching" if compared else ""
                    ok_ru = ", все совпали" if compared else ""
                    chk.add(WARN, f"{f.name}: calculation not fully reproduced",
                            f"{len(compared)} of {len(fcells)} formula cells compared{ok_en}; {gaps_en}. Check the rest by hand.",
                            "manual",
                            f"Сравнено ячеек с формулами: {len(compared)} из {len(fcells)}{ok_ru}; {gaps_ru}. Остальное проверьте вручную.",
                            f"{f.name}: расчёт воспроизведён не полностью")
                else:
                    import hashlib
                    import platform
                    sha = hashlib.sha256(f.read_bytes()).hexdigest()[:16]
                    env = f"{engine} on {platform.system()} {platform.release()}, Python {platform.python_version()}"
                    detail = (f"{len(fcells)} formula cells, all recalculated and all match the saved values"
                              + f". Environment: {env}. File SHA-256: {sha}…. Tolerance: relative 1e-6, absolute 1e-9.")
                    detail_ru = (f"Ячеек с формулами: {len(fcells)}, все пересчитаны и совпадают с сохранёнными"
                                 + f". Среда: {env}. SHA-256 файла: {sha}…. Допуск: относительный 1e-6, абсолютный 1e-9.")
                    chk.add(PASS, f"{f.name}: calculation reproduced automatically", detail, "checked", detail_ru,
                            f"{f.name}: расчёт воспроизведён автоматически")
            pool += list(vals.values())
        elif f.suffix.lower() == ".py":
            if not allow_code:
                chk.add(INFO, f"{f.name}: script not run", "running submitted code needs --allow-code (sandbox it)")
                continue
            code, nums, err = run_script(f)
            chk.add(PASS if code == 0 else FAIL, f"{f.name}: script run", f"exit code {code}; {len(nums)} numbers printed" + (f"; {err}" if code else ""))
            pool += nums
        else:
            chk.add(INFO, f"{f.name}: not supported", "supported: .xlsx, .xlsm, .py")
    nums = manuscript_numbers(sections, tables)
    if not nums:
        chk.add(INFO, "Numbers in the results", "no numbers found to trace")
        chk.summary = "no quoted numbers"
        return chk.settle()
    traced = [n for n in nums if _matches(n[1], n[2], pool)]
    untraced = [n for n in nums if n not in traced]
    share = len(traced) / len(nums)
    chk.add(PASS if share >= 0.7 else WARN, "Numbers in the results traced to the calculation files",
            f"{len(traced)} of {len(nums)} ({share:.0%}); a match means the value occurs in the files at the quoted precision, not that it is the right cell")
    for tok, _, _ in untraced[:25]:
        chk.add(INFO, f"Not found in the calculations: {tok}", "may be a literature value, an input, or a typo — check")
    chk.summary = f"{len(traced)} of {len(nums)} numbers traced"
    return chk.settle()
