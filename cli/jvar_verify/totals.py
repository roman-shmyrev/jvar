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
_PART = re.compile(r"^\s*(?:[-–—•·*Σ∑]|of\s+which|including|incl\.|thereof|в\s*т\.\s*ч\.|в\s+том\s+числе|из\s+них)", re.I)
_OTHER_UNIT = re.compile(r"kcal|\bkJ\b|ккал|кДж|energy|энерг|\bpH\b|\ba\s*_?w\b|water\s+activity|активност\w*\s+вод|"
                         r"\bmg\b|\bмг\b|µg|\bug\b|мкг|ppm|ratio|соотношени|index|индекс|°|\bIU\b|\bМЕ\b", re.I)
# statistical output (ANOVA, regression): its sums are nested (model, terms, residual, lack of fit, pure error), not parts
_ANOVA = re.compile(r"sum\s+of\s+squares|mean\s+squares?|source\s+of\s+variation|degrees\s+of\s+freedom|\bSS\b|\bMS\b|"
                    r"^\s*d\.?f\.?\s*\d*\s*$|mean\s+sq|F[- ]?value|Pr\s*\(>|standard\s+error|upper\s+95|lower\s+95|\bt\s+stat|"
                    r"сумма\s+квадратов|средний\s+квадрат|источник\s+(?:изменчивости|вариации)", re.I)
# columns of statistics next to the values: they are not amounts and do not add up
_STAT_COL = re.compile(r"^\s*(?:SEM?|SD|s\.?e\.?m?\.?|p(?:[- ]?value)?|sig\.?|F(?:[- ]?value)?|CV(?:,?\s*%)?|LSD|HSD|"
                       r"t(?:[- ]?value)?|χ2|df|r|R2|n)\s*$", re.I)
_DASH = re.compile(r"^\s*[-–—]\s*$")
_EMPTY = re.compile(r"^\s*(?:|[-–—]|n\.?\s*d\.?|nd|н\.?\s*о\.?|tr\.?|traces?|следы)\s*$", re.I)


def _fmt(v: float) -> str:
    return f"{v:.4g}" if abs(v) < 1000 else f"{v:.0f}"


def _ru(s: str) -> str:
    return re.sub(r"(\d)\.(\d)", r"\1,\2", s)


def _check_lines(table: list[list[str]]) -> list[dict]:
    """Totals in the row orientation: the first column labels the rows, every other column is a sample."""
    found = []
    numeric = lambda c: bool(re.match(r"\s*[-+−]?(?:\d|[.,]\d)", c or ""))  # noqa: E731
    # header rows: the leading rows with no number outside the first column ("Formula 1" over "(g) | (%)")
    nhead = 1
    # a data cell is a number, perhaps with letters of significance, "± SD" or a mark: "36.62 ab", "100 *", "5.1 ± 0.2";
    # "75C:20P:5L" or "P25" is a label
    data = lambda c: bool(re.fullmatch(r"\s*[-+−]?(?:\d[\d\s,. ]*|[.,]\d+)\s*(?:[*a-z]{0,3}|±.*|\(.*\))\s*", c or ""))  # noqa: E731
    while nhead < len(table) and not any(data(c) for c in table[nhead][1:]):
        nhead += 1
    if nhead >= len(table):
        return found
    start = nhead  # components of a total are the rows after the header, a previous total or a section heading
    for ti in range(nhead, len(table)):
        row = table[ti]
        # a section heading ("Coconut oil"), merged across the row (the same text in every cell), or an empty row
        if len({(c or "").strip() for c in row if (c or "").strip()}) <= 1 and not _TOTAL.match(row[0] if row else ""):
            start = ti + 1
            continue
        if not row or not _TOTAL.match(row[0] or ""):
            continue
        segment, start = table[start:ti], ti + 1
        # merged cells shift the columns of some rows; such a block cannot be aligned, so it is not read at all
        if len(table[0]) != len(row) or any(len(r) != len(row) for r in segment):
            continue
        # a second label column ("Taste | % of correct answers"): only rows with the same second label are parts
        lab = 2 if len(row) > 2 and (row[1] or "").strip() and not numeric(row[1]) else 1
        comps = [r for r in segment if (r[0] or "").strip() and (lab == 1 or r[1] == row[1])]
        comps = [r for r in comps if not _PART.match(r[0]) and not _OTHER_UNIT.search(r[0]) and not _TOTAL.match(r[0])]
        if len(comps) < 2:
            continue
        for j in range(lab, len(row)):
            tot = parse_number(row[j]) if numeric(row[j]) else None
            if tot is None:
                continue
            names = []
            for h in range(nhead):
                c = (table[h][j] or "").strip()
                if c and c not in names:
                    names.append(c)
            col = " ".join(names) or f"column {j + 1}"
            if _STAT_COL.match(names[-1] if names else ""):
                continue
            vals, unread, dashes = [], [], []
            for r in comps:
                cell = r[j] if j < len(r) else ""
                p = parse_number(cell) if numeric(cell) else None
                if p is None or _EMPTY.match(cell):
                    unread.append(r[0].strip())
                    dashes.append(bool(_DASH.match(cell)))
                else:
                    vals.append(p)
            found.append({"total_label": row[0].strip(), "col": col, "total": tot, "vals": vals,
                          "unread": unread, "n": len(comps), "only_dashes": bool(dashes) and all(dashes)})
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
        if any(_ANOVA.search(c or "") for r in table[:3] for c in r) or any(_ANOVA.search(r[0] or "") for r in table if r):
            continue
        lines = _check_lines(table) or _check_lines(_transpose(table))
        if not lines:
            continue
        ok, bad, skipped = [], [], []
        for ln in lines:
            s = sum(v for v, _ in ln["vals"])
            tol = sum(h for _, h in ln["vals"]) + ln["total"][1] + 1e-9
            if ln["unread"]:
                # a dash in a formulation usually means "none"; it is read as zero only when that makes the sum agree
                if ln["only_dashes"] and abs(s - ln["total"][0]) <= tol:
                    ln["dash_zero"] = True
                    ln["sum"], ln["tol"] = s, tol
                    ok.append(ln)
                else:
                    skipped.append(ln)
                continue
            ln["sum"], ln["tol"] = s, tol
            if abs(s - ln["total"][0]) <= tol:
                ok.append(ln)
            elif s < ln["total"][0]:
                ln["short"] = True  # the listed rows add up to less: unlisted minor components may make up the rest
                skipped.append(ln)
            elif len(ln["vals"]) > 1 and abs(s / len(ln["vals"]) - ln["total"][0]) <= tol / len(ln["vals"]) + ln["total"][1]:
                ln["mean"] = True  # the printed "total" is the mean of the rows, not their sum: not a sum to check
                skipped.append(ln)
            else:
                bad.append(ln)
        label = f"Table {ti}: row '{lines[0]['total_label']}'"
        label_ru = f"Таблица {ti}: строка «{lines[0]['total_label']}»"
        n_comp = lines[0]["n"]
        n_done = len(ok) + len(bad) + sum(1 for x in skipped if x.get("short") or x.get("mean"))
        en = f"{n_done} of {len(lines)} totals re-added from {n_comp} components (with the rounding of every printed number)."
        ru = f"Пересчитано итогов: {n_done} из {len(lines)}, по {n_comp} составляющим (с учётом округления каждого числа)."
        if bad:
            det_en = "; ".join(f"{b['col']}: sum {_fmt(b['sum'])}, printed {_fmt(b['total'][0])}" for b in bad[:6])
            det_ru = "; ".join(f"{b['col']}: сумма {_ru(_fmt(b['sum']))}, напечатано {_ru(_fmt(b['total'][0]))}" for b in bad[:6])
            en += (f" Do not agree: {det_en}. If some rows are parts of others (subtotals), this is expected; otherwise a "
                   "number may be mistyped.")
            ru += (f" Не совпадают: {det_ru}. Если часть строк входит в другие (промежуточные итоги), это ожидаемо; иначе "
                   "одно из чисел может быть опечаткой.")
        elif ok and len(ok) == len(lines):
            en += " All agree."
            ru += " Все совпадают."
        dashed = [x for x in skipped if x.get("only_dashes") and not x.get("short") and not x.get("mean")]
        if dashed:
            det_en = "; ".join(f"{x['col']}: {_fmt(sum(v for v, _ in x['vals']))} against {_fmt(x['total'][0])}" for x in dashed[:6])
            det_ru = "; ".join(f"{x['col']}: {_ru(_fmt(sum(v for v, _ in x['vals'])))} при итоге {_ru(_fmt(x['total'][0]))}" for x in dashed[:6])
            en += f" If the dashes mean zero, the sums do not agree ({det_en}); if they mean 'not determined', the sums cannot be checked."
            ru += f" Если прочерк означает ноль, суммы не сходятся ({det_ru}); если «не определяли», сумму проверить нельзя."
        if any(x.get("dash_zero") for x in ok):
            en += " Dashes were read as zero (no such ingredient), which makes these sums agree."
            ru += " Прочерки прочитаны как ноль (компонента нет); при этом суммы сходятся."
        elif ok:
            en += f" Agree: {len(ok)}."
            ru += f" Совпадают: {len(ok)}."
        shorts = [x for x in skipped if x.get("short")]
        if shorts:
            det_en = "; ".join(f"{x['col']}: sum {_fmt(x['sum'])}, printed {_fmt(x['total'][0])}" for x in shorts[:6])
            det_ru = "; ".join(f"{x['col']}: сумма {_ru(_fmt(x['sum']))}, напечатано {_ru(_fmt(x['total'][0]))}" for x in shorts[:6])
            en += (f" The listed rows add up to less than the printed total ({det_en}). Unlisted minor components may account for "
                   "the rest; if every component is listed, a number is wrong.")
            ru += (f" Перечисленные строки дают меньше напечатанного итога ({det_ru}). Остаток могут составлять неперечисленные "
                   "минорные компоненты; если перечислены все, одно из чисел неверно.")
        skipped = [x for x in skipped if not x.get("short")]
        unread = [x for x in skipped if not x.get("mean") and not x.get("only_dashes")]
        means = [x for x in skipped if x.get("mean")]
        if unread:
            en += f" Not re-added because a component is missing or unreadable: {', '.join(x['col'] for x in unread[:6])}."
            ru += f" Не пересчитаны, потому что составляющая пропущена или не читается: {', '.join(x['col'] for x in unread[:6])}."
        if means:
            en += f" The printed total equals the mean of the rows, not their sum, so it was not checked as a sum: {', '.join(x['col'] for x in means[:6])}."
            ru += f" Напечатанный итог равен среднему по строкам, а не сумме, поэтому как сумма не проверялся: {', '.join(x['col'] for x in means[:6])}."
        status = WARN if bad else (INFO if shorts else (PASS if ok else INFO))
        chk.add(status, label, en, CHECKED if (ok or bad) and not (shorts and not bad) else MANUAL, ru, label_ru)
    if not chk.items:
        return None
    n_ok, n_bad = (sum(i.status == s for i in chk.items) for s in (PASS, WARN))
    n_info = len(chk.items) - n_ok - n_bad
    chk.summary = (f"{len(chk.items)} tables with a printed total: {n_ok} agree, {n_bad} do not agree"
                   + (f", {n_info} not re-added" if n_info else ""))
    chk.summary_ru = (f"таблиц с напечатанным итогом: {len(chk.items)}; совпадает: {n_ok}, не совпадает: {n_bad}"
                      + (f", не пересчитано: {n_info}" if n_info else ""))
    return chk.settle()
