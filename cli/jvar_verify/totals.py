"""Printed totals in tables re-added from their components.

What it does:
  1. finds tables with a row (or a column) labelled only as a total: "Total", "Sum", "Итого", "Всего", "Сумма"
     (with at most a unit, as in "Total, %"); "Total phenolics" is a quantity, not a total, and is not read;
  2. for every sample column (or row) adds up the components printed above the total and compares the sum with
     the printed total, allowing for the rounding of every printed number;
  3. leaves out rows in other units (energy, pH, mg, ...) and rows marked as parts of another row
     ("of which", "в т. ч."); a column with a missing or unreadable cell is not added up and is reported as such.

What it does not do: decide which rows ought to add up, check totals that are not printed, or check that a
composition sums to 100 % when no total is given (carbohydrate "by difference", dry basis and the like make that
unsafe). A sum that does not agree is a reason to look, not proof of an error: a row may be a part of another.
"""
from __future__ import annotations

import re

from .kinetics import parse_number
from .model import CHECKED, INFO, MANUAL, PASS, WARN, Check

_TOTAL = re.compile(r"^\s*(?:total|sum|итого|всего|сумма)\s*(?:[(\[].*[)\]]|,?\s*(?:%|g|г|mg|мг|g/100\s*g|г/100\s*г|wt\s*%|мас\.?\s*%)\s*)?\s*:?\s*$",
                    re.I)
_PART = re.compile(r"^\s*(?:[-–—•·*]|of\s+which|including|incl\.|thereof|в\s*т\.\s*ч\.|в\s+том\s+числе|из\s+них)", re.I)
_OTHER_UNIT = re.compile(r"kcal|\bkJ\b|ккал|кДж|energy|энерг|\bpH\b|\ba\s*_?w\b|water\s+activity|активност\w*\s+вод|"
                         r"\bmg\b|\bмг\b|µg|\bug\b|мкг|ppm|ratio|соотношени|index|индекс|°|\bIU\b|\bМЕ\b", re.I)
_EMPTY = re.compile(r"^\s*(?:|[-–—]|n\.?\s*d\.?|nd|н\.?\s*о\.?|tr\.?|traces?|следы)\s*$", re.I)


def _fmt(v: float) -> str:
    return f"{v:.4g}" if abs(v) < 1000 else f"{v:.0f}"


def _ru(s: str) -> str:
    return re.sub(r"(\d)\.(\d)", r"\1,\2", s)


def _check_lines(table: list[list[str]]) -> list[dict]:
    """Totals in the row orientation: the first column labels the rows, every other column is a sample."""
    found = []
    for ti, row in enumerate(table):
        if not row or not _TOTAL.match(row[0] or ""):
            continue
        comps = [r for r in table[1:ti] if r and (r[0] or "").strip()]
        comps = [r for r in comps if not _PART.match(r[0]) and not _OTHER_UNIT.search(r[0]) and not _TOTAL.match(r[0])]
        if len(comps) < 2:
            continue
        head = table[0] if table else []
        for j in range(1, len(row)):
            tot = parse_number(row[j]) if j < len(row) else None
            if tot is None:
                continue
            col = head[j] if j < len(head) and head[j].strip() else f"column {j + 1}"
            vals, unread = [], []
            for r in comps:
                cell = r[j] if j < len(r) else ""
                p = parse_number(cell)
                if p is None or _EMPTY.match(cell):
                    unread.append(r[0].strip())
                else:
                    vals.append(p)
            found.append({"total_label": row[0].strip(), "col": col.strip(), "total": tot, "vals": vals,
                          "unread": unread, "n": len(comps)})
    return found


def _transpose(table: list[list[str]]) -> list[list[str]]:
    w = max((len(r) for r in table), default=0)
    return [[(r[j] if j < len(r) else "") for r in table] for j in range(w)]


def check(tables: list[list[list[str]]]) -> Check | None:
    """None when no table prints a total."""
    chk = Check("totals", "Printed totals re-added from their components")
    for ti, table in enumerate(tables, 1):
        if len(table) < 3:
            continue
        lines = _check_lines(table) or _check_lines(_transpose(table))
        if not lines:
            continue
        ok, bad, skipped = [], [], []
        for ln in lines:
            if ln["unread"]:
                skipped.append(ln)
                continue
            s = sum(v for v, _ in ln["vals"])
            tol = sum(h for _, h in ln["vals"]) + ln["total"][1] + 1e-9
            ln["sum"], ln["tol"] = s, tol
            (ok if abs(s - ln["total"][0]) <= tol else bad).append(ln)
        label = f"Table {ti}: row '{lines[0]['total_label']}'"
        label_ru = f"Таблица {ti}: строка «{lines[0]['total_label']}»"
        n_comp = lines[0]["n"]
        en = f"{len(ok) + len(bad)} of {len(lines)} totals re-added from {n_comp} components (with the rounding of every printed number)."
        ru = f"Пересчитано итогов: {len(ok) + len(bad)} из {len(lines)}, по {n_comp} составляющим (с учётом округления каждого числа)."
        if bad:
            det_en = "; ".join(f"{b['col']}: sum {_fmt(b['sum'])}, printed {_fmt(b['total'][0])}" for b in bad[:6])
            det_ru = "; ".join(f"{b['col']}: сумма {_ru(_fmt(b['sum']))}, напечатано {_ru(_fmt(b['total'][0]))}" for b in bad[:6])
            en += (f" Do not agree: {det_en}. If some rows are parts of others (subtotals), this is expected; otherwise a "
                   "number may be mistyped.")
            ru += (f" Не совпадают: {det_ru}. Если часть строк входит в другие (промежуточные итоги), это ожидаемо; иначе "
                   "одно из чисел может быть опечаткой.")
        elif ok:
            en += " All agree."
            ru += " Все совпадают."
        if skipped:
            en += f" Not re-added because a component is missing or unreadable: {', '.join(s['col'] for s in skipped[:6])}."
            ru += f" Не пересчитаны, потому что составляющая пропущена или не читается: {', '.join(s['col'] for s in skipped[:6])}."
        status = WARN if bad else (PASS if ok else INFO)
        chk.add(status, label, en, CHECKED if (ok or bad) else MANUAL, ru, label_ru)
    if not chk.items:
        return None
    n_ok, n_bad = (sum(i.status == s for i in chk.items) for s in (PASS, WARN))
    n_info = len(chk.items) - n_ok - n_bad
    chk.summary = (f"{len(chk.items)} tables with a printed total: {n_ok} agree, {n_bad} do not agree"
                   + (f", {n_info} not re-added" if n_info else ""))
    chk.summary_ru = (f"таблиц с напечатанным итогом: {len(chk.items)}; совпадает: {n_ok}, не совпадает: {n_bad}"
                      + (f", не пересчитано: {n_info}" if n_info else ""))
    return chk.settle()
