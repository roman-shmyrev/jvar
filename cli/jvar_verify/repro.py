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

import json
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
def _cells(path: Path, data_only: bool):
    """(sheet, coordinate, value) of every filled cell, streamed. A sheet's stated size is not trusted: a table of
    4781 cells declared as A1:XDI17061 (field test) would otherwise be walked as 279 million empty cells."""
    import openpyxl
    from openpyxl.cell.read_only import EmptyCell
    wb = openpyxl.load_workbook(path, read_only=True, data_only=data_only)
    try:
        for ws in wb.worksheets:
            if not hasattr(ws, "iter_rows"):  # chart sheets
                continue
            ws.reset_dimensions()
            for row in ws.iter_rows():
                for c in row:
                    if isinstance(c, EmptyCell) or c.value is None:
                        continue
                    yield ws.title, c.coordinate, c.value
    finally:
        wb.close()


def _formula_text(v) -> str | None:
    if isinstance(v, str):
        return v if v.startswith("=") else None
    text = getattr(v, "text", None)  # array formulas come as objects
    return text if isinstance(text, str) and text.startswith("=") else None


def _cached_values(path: Path) -> dict[str, float]:
    return {f"{sh}!{co}": float(v) for sh, co, v in _cells(path, True)
            if isinstance(v, (int, float)) and not isinstance(v, bool)}


def _cached_text(path: Path) -> dict[str, str]:
    """Text results saved in the file (error values such as #DIV/0! are left out: they are not results)."""
    return {f"{sh}!{co}": v for sh, co, v in _cells(path, True) if isinstance(v, str) and not v.startswith("#")}


def _formula_map(path: Path) -> dict[str, str]:
    return {f"{sh}!{co}".upper(): t for sh, co, v in _cells(path, False) if (t := _formula_text(v))}


def _formula_cells(path: Path) -> set[str]:
    return {f"{sh}!{co}" for sh, co, v in _cells(path, False) if _formula_text(v)}


ENGINE_TIMEOUT = 300  # seconds; JVAR_RECALC_TIMEOUT overrides

# Run in a separate process, so that a workbook that hangs the engine is stopped after a time limit instead of
# stopping the whole report. Prints one JSON line.
_ENGINE_CODE = r"""
import json, re, sys
try:
    import formulas
except ImportError:
    print(json.dumps({"__status__": "missing"}))
    sys.exit()
try:
    sol = formulas.ExcelModel().loads(sys.argv[1]).finish().calculate()
except Exception as e:
    why = (type(e).__name__ + ": " + " ".join(str(a) for a in getattr(e, "args", ()))).replace("\n", " ")
    print(json.dumps({"__status__": "failed", "__reason__": why[:300]}))
    sys.exit()
out = {}
for k, v in sol.items():
    m = re.match(r"'?\[.*?\](.+?)'?!([A-Z]+\d+)$", str(k))
    if not m:
        continue
    try:
        val = v.value[0][0]
    except Exception:
        continue
    key = m.group(1) + "!" + m.group(2)
    if isinstance(val, bool):
        continue
    if isinstance(val, (int, float)) or type(val).__name__.startswith(("int", "float")):
        try:
            out[key] = float(val)
        except Exception:
            pass
    elif isinstance(val, str) and str(val).startswith("#"):  # error values (#DIV/0!, #NUM!, ...)
        out[key] = {"err": str(val)}
    elif isinstance(val, str):
        out[key] = {"text": str(val)}
print(json.dumps({"__status__": "ok", "values": out}))
"""

# what the last run of the engine said about each workbook: status (ok, missing, failed, timeout), reason, text results
_DETAILS: dict[str, dict] = {}


_EMPTY_XML = [re.compile(rb"<c\s[^>]*/>"), re.compile(rb"<c\s[^>]*>\s*</c>"), re.compile(rb"<dimension\s[^>]*/>"),
              re.compile(rb"<row\s[^>]*/>"), re.compile(rb"<row\s[^>]*>\s*</row>")]


_SCI = re.compile(r"(?<![A-Za-z_$\d.])(\d+(?:\.\d*)?|\.\d+)[eE]([+-]?\d+)(?![\w(!])")
_FILTER_NAME = re.compile(rb'<definedName\s[^>]*name="_xlnm\._FilterDatabase"[^>]*>.*?</definedName>', re.S)
_FORMULA_XML = re.compile(rb"(<f\b[^>]*>)(.*?)(</f>)", re.S)


def _plain_numbers(formula: str) -> str:
    """=C40/1E9 -> =C40/1000000000, outside quoted text; the value is the same."""
    from decimal import Decimal
    parts = formula.split('"')
    for i in range(0, len(parts), 2):  # even parts are outside string literals
        parts[i] = _SCI.sub(lambda m: format(Decimal(m.group(0)).normalize(), "f"), parts[i])
    return '"'.join(parts)


PCT_STAND_IN = "\uff05"  # FULLWIDTH PERCENT SIGN: "%" in a sheet name breaks the engine (it formats strings with %)


def _slim_copy(path: Path, folder: Path) -> Path:
    """A copy without empty cells (formatting only, no value, no formula), empty rows and the declared sheet size.
    They change no result, but the engine walks them all: field test, a cell formatted at XDI17061 kept it busy
    for minutes. Numbers in scientific notation inside formulas are written out (the engine cannot parse 1E9).
    Cell addresses stay the same."""
    import zipfile
    out = folder / ("slim" + path.suffix.lower())
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        names = re.findall(rb'<sheet\s[^>]*name="([^"]*%[^"]*)"', zin.read("xl/workbook.xml")) if "xl/workbook.xml" in zin.namelist() else []
        renames = [(n, n.replace(b"%", PCT_STAND_IN.encode("utf-8"))) for n in sorted(set(names), key=len, reverse=True)]
        for item in zin.infolist():
            data = zin.read(item)
            if renames and (item.filename == "xl/workbook.xml" or item.filename.startswith("xl/worksheets/")):
                for old, new in renames:  # the sheet name in workbook.xml and in references to it
                    data = data.replace(b'name="' + old + b'"', b'name="' + new + b'"')
                    data = data.replace(b"'" + old + b"'!", b"'" + new + b"'!")
            if item.filename == "xl/workbook.xml":  # autofilter ranges change no result; on a sheet named "… (%)"
                data = _FILTER_NAME.sub(b"", data)  # they make the engine fail (field test)
            if item.filename.startswith("xl/worksheets/") and item.filename.endswith(".xml"):
                for rx in _EMPTY_XML:
                    data = rx.sub(b"", data)
                data = _FORMULA_XML.sub(lambda m: m.group(1) + _plain_numbers(m.group(2).decode("utf-8")).encode("utf-8")
                                        + m.group(3), data)
            zout.writestr(item, data)
    return out


def _recalc_formulas_pkg(path: Path, timeout: int | None = None) -> dict[str, float] | None:
    timeout = timeout or int(os.environ.get("JVAR_RECALC_TIMEOUT", ENGINE_TIMEOUT))
    info = {"status": "failed", "reason": "", "text": {}, "errors": {}}
    _DETAILS[str(path)] = info
    tmp = Path(tempfile.mkdtemp(prefix="jvar_formulas_"))  # empty working folder: nothing beside it is imported
    try:
        try:
            src = _slim_copy(Path(path), tmp)
        except Exception:  # not a zip we can rewrite: give the engine the file as it is
            src = Path(path).resolve()
        r = subprocess.run([sys.executable, "-c", _ENGINE_CODE, str(src)], cwd=tmp,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        lines = [ln for ln in r.stdout.splitlines() if ln.startswith("{")]
        if lines:
            res = json.loads(lines[-1])
        else:
            tail = (r.stderr or "").strip().splitlines()
            res = {"__status__": "failed", "__reason__": tail[-1][:300] if tail else
                   f"the engine process stopped with exit code {r.returncode} before reading the workbook; "
                   "the machine may be short of memory"}
    except subprocess.TimeoutExpired:
        info.update(status="timeout", reason=f"did not finish in {timeout} s")
        return None
    except Exception as e:  # an engine failure must not break the whole report; another engine or the cached values are used
        info["reason"] = type(e).__name__
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    info["status"], info["reason"] = res.get("__status__", "failed"), res.get("__reason__", "")
    if info["status"] != "ok":
        return None
    vals = {k.replace(PCT_STAND_IN, "%"): v for k, v in res.get("values", {}).items()}
    info["text"] = {k: v["text"] for k, v in vals.items() if isinstance(v, dict) and "text" in v}
    info["errors"] = {k: v["err"] for k, v in vals.items() if isinstance(v, dict) and "err" in v}
    out = {k: v for k, v in vals.items() if not isinstance(v, dict)}
    if not out and not info["text"]:
        info.update(status="failed", reason="the engine returned no values")
        return None
    return out


# Functions whose result in the `formulas` engine is known to differ from Excel's (checked against Excel):
# LINEST/LOGEST with statistics return the standard errors of slope and intercept in the opposite order.
ENGINE_DIFFERS = {"LINEST": "LINEST", "LOGEST": "LOGEST"}
# Functions that give a new value at every recalculation: a difference from the saved value is expected.
VOLATILE = {"RAND", "RANDBETWEEN", "RANDARRAY", "NOW", "TODAY"}

_REF = re.compile(r"(?<![\w.])(?:(?:'((?:[^']|'')+)'|([^\W\d][\w.]*))!)?\$?([A-Z]{1,3})\$?(\d+)"
                  r"(?::\$?([A-Z]{1,3})\$?(\d+))?(?![\w(])")
_FUNC = re.compile(r"([A-Z][A-Z0-9.]*)\(")


def _col(letters: str) -> int:
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n


_EXTERNAL = re.compile(r"\[\d+\]")  # =[1]Sheet!A1: a cell of another workbook


def _precedent_functions(cell: str, fmap: dict[str, str], limit: int = 20000) -> set[str]:
    """Functions used by a formula cell and by every formula cell it depends on (through references and ranges)."""
    return {fn for k in _precedents(cell, fmap, limit) for fn in _FUNC.findall(fmap[k].upper())}


def _uses_other_workbook(cell: str, fmap: dict[str, str]) -> bool:
    return any(_EXTERNAL.search(fmap[k]) for k in _precedents(cell, fmap))


def _precedents(cell: str, fmap: dict[str, str], limit: int = 20000) -> set[str]:
    """The formula cell and every formula cell it depends on (through references and ranges)."""
    by_sheet: dict[str, list[tuple[int, int, str]]] = {}
    for k in fmap:
        sh, ref = k.rsplit("!", 1)
        m = re.match(r"([A-Z]+)(\d+)$", ref)
        by_sheet.setdefault(sh, []).append((int(m.group(2)), _col(m.group(1)), k))
    seen, todo = set(), [cell.upper()]
    while todo and len(seen) < limit:
        k = todo.pop()
        if k in seen or k not in fmap:
            continue
        seen.add(k)
        f = fmap[k].upper()
        here = k.rsplit("!", 1)[0]
        for q, plain, c1, r1, c2, r2 in _REF.findall(f):
            sh = (q.replace("''", "'") or plain or here).upper()
            if not c2:
                todo.append(f"{sh}!{c1}{r1}")
                continue
            ra, rb = sorted((int(r1), int(r2)))
            ca, cb = sorted((_col(c1), _col(c2)))
            todo += [key for r, c, key in by_sheet.get(sh, ()) if ra <= r <= rb and ca <= c <= cb]
    return seen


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
        if vals or (vals is not None and name == "formulas" and _DETAILS.get(str(path), {}).get("text")):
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
            _DETAILS.pop(str(f), None)
            up = lambda d: {k.upper(): v for k, v in d.items()}  # engines differ in sheet-name case
            fcells = {k.upper() for k in _formula_cells(f)}
            # a workbook of values only is not sent to an engine: there is nothing to recalculate, and a large one
            # can take all the memory of the machine (field test: a 7.7 MB table of food codes)
            engine, vals = recalc(f) if fcells else ("none", _cached_values(f))
            vals, cached = up(vals), up(_cached_values(f))
            info = _DETAILS.get(str(f), {})
            if not fcells:
                chk.add(INFO, f"{f.name}: no formulas", "the workbook holds values only; there is nothing to recalculate",
                        "found", "в таблице только значения; пересчитывать нечего", f"{f.name}: формул нет")
            elif engine == "cached":
                if info.get("status") == "timeout":
                    why_en = f"the `formulas` engine {info['reason']} and was stopped"
                    why_ru = f"средство пересчёта formulas не закончило расчёт за {info['reason'].split(' in ')[-1].replace(' s', ' с')} и было остановлено"
                elif info.get("status") == "failed":
                    why_en = f"the `formulas` engine could not read this workbook ({info['reason']})"
                    why_ru = f"средство пересчёта formulas не смогло прочитать эту книгу ({info['reason']})"
                else:
                    why_en = "no engine available (install `formulas`, or run on Windows with Excel)"
                    why_ru = "нет средства пересчёта (установите formulas или запустите на Windows с Excel)"
                chk.add(WARN, f"{f.name}: recalculation not run", f"{why_en}; cached values used. Recalculate it in Excel to check.",
                        "manual", f"{why_ru}; использованы сохранённые значения. Пересчитайте книгу в Excel, чтобы проверить.",
                        f"{f.name}: пересчёт не запускался")
            else:
                text_new = up(info.get("text", {})) if engine == "formulas" else {}
                text_saved = up(_cached_text(f)) if text_new else {}
                text_same = {k for k in fcells if k in text_new and k in text_saved and text_new[k] == text_saved[k]}
                text_diff = sorted(k for k in fcells if k in text_new and k in text_saved and k not in text_same)
                compared = [k for k in fcells if k in cached and k in vals]
                diffs = [k for k in compared if not math.isclose(cached[k], vals[k], rel_tol=1e-6, abs_tol=1e-9)]
                volatile, engine_err, by_excel = [], [], []
                if diffs:
                    fmap = _formula_map(f)
                    real = []
                    for k in diffs:
                        used = _precedent_functions(k, fmap)
                        (volatile if used & VOLATILE else engine_err if used & set(ENGINE_DIFFERS) else real).append(k)
                    if real and engine == "formulas":
                        ex = _recalc_excel_com(f)  # Excel, where it is installed, settles what the engine got wrong
                        if ex:
                            ex = up(ex)
                            by_excel = [k for k in real if k in ex and math.isclose(ex[k], cached[k], rel_tol=1e-6, abs_tol=1e-9)]
                            real = [k for k in real if k not in by_excel]
                    diffs = real
                    engine_err += by_excel
                compared += sorted(text_same | set(text_diff))
                not_evaluated = sorted(k for k in fcells if k not in vals and k not in text_new)
                err_new = up(info.get("errors", {})) if engine == "formulas" else {}
                external = []
                if not_evaluated:  # a link to a file that is not attached comes first: the engine gives #REF! for it
                    fmap = fmap if diffs or volatile or engine_err else _formula_map(f)
                    external = [k for k in not_evaluated if _uses_other_workbook(k, fmap)]
                errors = sorted(k for k in not_evaluated if k in err_new and k not in external)
                saved_raw = {f"{sh}!{co}".upper(): v for sh, co, v in _cells(f, True)} if errors else {}
                # an error where the file saved a number is the engine's failure (e.g. #NAME? for a function it does
                # not know), not an error in the file: it stays "not evaluated"
                errors = [k for k in errors if not isinstance(saved_raw.get(k), (int, float))
                          and not (isinstance(saved_raw.get(k), str) and not saved_raw[k].startswith("#"))]
                same_err = [k for k in errors if saved_raw.get(k) == err_new[k]]
                not_evaluated = [k for k in not_evaluated if k not in errors and k not in external]
                no_saved = sorted(k for k in fcells if (k in vals and k not in cached) or (k in text_new and k not in text_saved))
                if diffs:
                    chk.add(FAIL, f"{f.name}: recalculated values differ from saved ones",
                            f"{len(diffs)} of {len(compared)} compared formula cells, e.g. " + ", ".join(sorted(diffs)[:5]))
                elif not_evaluated or no_saved or volatile or engine_err or text_diff or errors or external:
                    eg = lambda xs: ", ".join(sorted(xs)[:3])
                    unrel = sorted({fn for k in engine_err for fn in ENGINE_DIFFERS} & {fn for k in engine_err for fn in _precedent_functions(k, fmap)}) if engine_err and not by_excel else []
                    gaps_en = "; ".join(s for s in (
                        f"{len(not_evaluated)} not evaluated by the engine (e.g. {eg(not_evaluated)})" if not_evaluated else "",
                        f"{len(no_saved)} have no saved value to compare with (e.g. {eg(no_saved)})" if no_saved else "",
                        (f"{len(engine_err)} differ from the saved values because of the engine, not the file (e.g. {eg(engine_err)}): "
                         + ("Excel reproduces the saved values" if by_excel else
                            f"they depend on {', '.join(unrel)}, which the `formulas` engine computes differently from Excel")) if engine_err else "",
                        f"{len(volatile)} depend on RAND, NOW or TODAY, which change at every recalculation (e.g. {eg(volatile)})" if volatile else "",
                        f"{len(text_diff)} text results differ from the saved ones (e.g. {eg(text_diff)})" if text_diff else "",
                        (f"{len(errors)} give an error value (e.g. {errors[0]}: {err_new[errors[0]]})"
                         + (f", {'all' if len(same_err) == len(errors) else len(same_err)} the same as saved in the file" if same_err else "")) if errors else "",
                        f"{len(external)} depend on other workbooks ([1]…, links to files that are not attached) (e.g. {eg(external)})" if external else "") if s)
                    gaps_ru = "; ".join(s for s in (
                        f"{len(not_evaluated)} не вычислены средством пересчёта (например, {eg(not_evaluated)})" if not_evaluated else "",
                        f"у {len(no_saved)} нет сохранённого значения для сравнения (например, {eg(no_saved)})" if no_saved else "",
                        (f"{len(engine_err)} расходятся с сохранёнными из-за средства пересчёта, а не файла (например, {eg(engine_err)}): "
                         + ("Excel воспроизводит сохранённые значения" if by_excel else
                            f"они зависят от {', '.join(unrel)}, которые formulas считает иначе, чем Excel")) if engine_err else "",
                        f"{len(volatile)} зависят от СЛЧИС, ТДАТА или СЕГОДНЯ, значения которых меняются при каждом пересчёте (например, {eg(volatile)})" if volatile else "",
                        f"у {len(text_diff)} текстовый результат отличается от сохранённого (например, {eg(text_diff)})" if text_diff else "",
                        (f"{len(errors)} дают ошибку (например, {errors[0]}: {err_new[errors[0]]})"
                         + (f", {'все' if len(same_err) == len(errors) else len(same_err)} — ту же, что сохранена в файле" if same_err else "")) if errors else "",
                        f"{len(external)} зависят от других книг ([1]…, ссылки на файлы, которые не приложены) (например, {eg(external)})" if external else "") if s)
                    matched = len(compared) - len(volatile) - len(engine_err) - len(text_diff)
                    ok_en = f", {matched} matching" if (volatile or engine_err or text_diff) else ", all matching" if compared else ""
                    ok_ru = f", совпали {matched}" if (volatile or engine_err or text_diff) else ", все совпали" if compared else ""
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
