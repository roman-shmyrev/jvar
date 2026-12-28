"""Printed totals in tables re-added from their components.

What it does:
  1. finds tables with a row (or a column) labelled only as a total: "Total", "Sum", "Итого", "Всего", "Сумма"
     (with at most a unit, as in "Total, %"); "Total phenolics" is a quantity, not a total, and is not read;
  2. for every sample column (or row) adds up the components printed above the total and compares the sum with
     the printed total, allowing for the rounding of every printed number;
  3. leaves out rows in other units (energy, pH, mg, ...) and rows marked as parts of another row
     ("of which", "в т. ч.", "Subtotal"); a column with a missing or unreadable cell is not added up and is reported as such;
  4. decides whether the row looks like a sum at all: means, rates, shares, nested groups and items counted in several
     rows go to manual check. A sum below the total is reported only when most other columns of the row add up.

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
_PART = re.compile(r"^\s*(?:[-–—•·*Σ∑]|sub-?\s*total|промежуточный\s+итог|of\s+which|including|incl\.|thereof|в\s*т\.\s*ч\.|в\s+том\s+числе|из\s+них)", re.I)
_OTHER_UNIT = re.compile(r"kcal|\bkJ\b|ккал|кДж|energy|энерг|\bpH\b|\ba\s*_?w\b|water\s+activity|активност\w*\s+вод|"
                         r"\bmg\b|\bмг\b|µg|\bug\b|мкг|ppm|\bratios?\b|соотношени|index|индекс|°|\bIU\b|\bМЕ\b", re.I)
# statistical output (ANOVA, regression): its sums are nested (model, terms, residual, lack of fit, pure error), not parts
_ANOVA = re.compile(r"sum\s+of\s+squares|mean\s+squares?|source\s+of\s+variation|degrees\s+of\s+freedom|\bSS\b|\bMS\b|"
                    r"^\s*d\.?f\.?\s*\d*\s*$|mean\s+sq|F[- ]?value|Pr\s*\(>|standard\s+error|upper\s+95|lower\s+95|\bt\s+stat|"
                    r"сумма\s+квадратов|средний\s+квадрат|источник\s+(?:изменчивости|вариации)", re.I)
# columns of statistics next to the values: they are not amounts and do not add up
_STAT_COL = re.compile(r"^\s*(?:SEM?|SD|s\.?e\.?m?\.?|p(?:[- ]?value)?|sig\.?|F(?:[- ]?value)?|CV(?:,?\s*%)?|LSD|HSD|"
                       r"t(?:[- ]?value)?|χ2|df|r|R2|n|R\.?S\.?D|(?:SEM|R?SD|p[- ]?value)\s*\d)\s*$", re.I)
_DASH = re.compile(r"^\s*[-–—]\s*$")
_EMPTY = re.compile(r"^\s*(?:|[-–—]|n\.?\s*d\.?|nd|н\.?\s*о\.?|tr\.?|traces?|следы|not\s+detected|не\s+обнаружен\w*|"
                    r"[<˂]\s*(?:LOD|LOQ)|b\.?\s*d\.?\s*l\.?|below\s+(?:LOD|LOQ|detection\s+limit))\s*$", re.I)
# "none" in a cell: a dash, or a compound not detected; read as zero only when that makes the sum agree
_ZERO_LIKE = re.compile(r"^\s*(?:[-–—]|n\.?\s*d\.?|nd|н\.?\s*о\.?|not\s+detected|не\s+обнаружен\w*|[<˂]\s*(?:LOD|LOQ)|"
                        r"b\.?\s*d\.?\s*l\.?|below\s+(?:LOD|LOQ|detection\s+limit))\s*$", re.I)
# group rows that are sums of other rows when the table lists both: fatty-acid classes, amino-acid groups
_GROUP = re.compile(r"^\s*(?:total\s+)?(?:SFAs?|MUFAs?|PUFAs?|USFAs?|UFAs?|TFAs?|LC-?PUFAs?|HUFAs?|n-?[36]\s*(?:PUFAs?)?|"
                    r"ω-?[36]\s*(?:PUFAs?)?|omega-?[36]|EAAs?|NEAAs?|TEAAs?|TNEAAs?|BCAAs?|AAAs?|"
                    r"(?:non-?)?essential\s+amino\s+acids|saturated|(?:mono|poly)?unsaturated|"
                    r"НЖК|МНЖК|ПНЖК|(?:не)?заменимые\s+аминокислоты)\b[^\d]{0,25}$", re.I)
# tables of scores and indices: a "Total" score is not the sum of the rows ("AAS | Thr | Val ... | Total")
_SCORE = re.compile(r"\bscores?\b|\bAAS\b|\bPDCAAS\b|\bDIAAS\b|\bCS\b|\bEAAI\b|\bindex\b|\bratios?\b|скор|индекс", re.I)


_COMMA = re.compile(r"(?<![\d.,])\d+(?:,\d+)+(?![\d,])")
_THOUSANDS = re.compile(r"[1-9]\d{0,2}(?:,\d{3})+$")


def _plain_thousands(table: list[list[str]]) -> list[list[str]]:
    """"1,283" next to "50" or "29.28" is 1283, not 1.283: commas are removed when every comma of the table can be a
    thousands separator and the table shows, by a decimal point or by whole numbers without a comma, that it is one."""
    cells = [c or "" for r in table for c in r[1:]]
    commas = [m for c in cells for m in _COMMA.findall(c)]
    if not any(m.count(",") > 1 and _THOUSANDS.match(m) for m in commas):  # "1,505,625" settles it
        if not commas or not all(_THOUSANDS.match(m) for m in commas):
            return table
        if not any(re.search(r"\d\.\d|^\s*\d{1,3}\s*$", c) for c in cells):
            return table
    plain = lambda m: m.group(0).replace(",", "") if _THOUSANDS.match(m.group(0)) else m.group(0)  # noqa: E731
    return [r[:1] + [_COMMA.sub(plain, c or "") for c in r[1:]] for r in table]


def _fmt(v: float) -> str:
    return f"{v:.4g}" if abs(v) < 1000 else f"{v:.0f}"


_SHARE = re.compile(r"\(\s*(\d+(?:\.\d+)?)\s*%?\s*\)")
_SHARE_ROW = re.compile(r"^\s*(?:share|proportion|percent(?:age)?|дол[яи])\s+(?:of\b|\w)|\(\s*%\s*\)\s*$", re.I)
_TWO_NUMBERS = re.compile(r"\s*\d+\.\d+\.\d")  # "0.500.40": two cells run together
_EXCLUDING = re.compile(r"\b(?:excluding|except|without|excl\.|без|кроме)\s+(?:the\s+)?([^\W\d_]{3,})", re.I)
# columns whose figure for the whole sample is not the sum of the rows
_NOT_ADDED = re.compile(r"(?-i:\bM\b)|\bmean|median|average|\bavg|range|\bmin\b|\bmax\b|minimum|maximum|percentile|\bages?\b|\brates?\b|\bper\b|"
                        r"prevalence|\bchange\b|z-?score|\bshare|\bratios?\b|\bindex|\bpercent(?:age)?\s+of\b|\bCI\b|\bS\.?[DE]\.?\b|incidence|yield|efficien|density|"
                        r"средн|медиан|диапазон|возраст|дол[яи]\b|коэффициент|индекс", re.I)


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
    # a header cell merged down ("Ingredient" over "Ingredient") makes the row a header even when it holds levels: "0 | 10 | 20"
    stub = re.sub(r"\s+", " ", table[0][0] or "").strip()
    while nhead < len(table) and (not any(data(c) for c in table[nhead][1:])
                                  or (stub and re.sub(r"\s+", " ", table[nhead][0] or "").strip() == stub)):
        nhead += 1
    if nhead >= len(table):
        return found
    heading = lambda r: len({(c or "").strip() for c in r if (c or "").strip()}) <= 1  # noqa: E731
    # columns of names further right ("Ingredients | % | Nutrients | %": two tables side by side); a total in the first
    # column does not belong to the columns after a second column of names
    body = [r for r in table[nhead:] if not heading(r)]
    text_cols = set()
    for k in range(1, len(table[0])):
        cells = [(r[k] or "").strip() for r in body if k < len(r)]
        cells = [c for c in cells if c and not _EMPTY.match(c)]
        if cells and sum(not numeric(c.lstrip("( ")) for c in cells) >= 0.6 * len(cells):
            text_cols.add(k)
    block, sections = nhead, []  # components: the rows after the header or a previous total; section headings inside
    for ti in range(nhead, len(table)):
        row = table[ti]
        # a section heading ("Coconut oil"), merged across the row (the same text in every cell), or an empty row
        if heading(row) and not _TOTAL.match(row[0] if row else ""):
            sections.append(ti + 1)
            continue
        if not row or not _TOTAL.match(row[0] or ""):
            continue
        # the total may close the last section or several ("Essential | ... | Non-essential | ... | Total" adds up every
        # section): the start that makes the most columns agree is taken, the last section when none does better
        heads_section = bool(sections) and sections[-1] == ti  # "Relative contribution | Total | Wheat | SBM": parts below
        starts = list(dict.fromkeys([st for st in reversed(sections)] + [block]))
        first_last = {starts[0], starts[-1]}
        block, sections = ti + 1, []
        if heads_section:
            continue
        best = None
        for st in starts:
            segment = [r for r in table[st:ti] if not heading(r)]
            # merged cells shift the columns of some rows; such a block cannot be aligned, so it is not read at all
            if len(table[0]) != len(row) or any(len(r) != len(row) for r in segment):
                continue
            # group rows ("SFA", "PUFA") are left out when the rows they sum are listed too, and kept when only they are
            # or the total is the sum of the group rows alone
            for drop in ("", "groups", "parts", "units"):
                lines = _lines_for(table, nhead, row, segment, numeric, text_cols, drop)
                if not lines:
                    continue
                key = (sum(_agrees(x) for x in lines), -_distance(lines))
                if not key[0] and st not in first_last:
                    continue  # a sum that starts at a middle section is believed only when it agrees
                if best is None or key > best[0]:
                    best = (key, lines)
        if best:
            found.extend(best[1])
    return found


def _whole_rounding(vals: list[tuple[float, float]]) -> float:
    """Extra rounding of large whole numbers kept to a few digits: 10,400 next to 905 and 67.2 is good to 50, not to 0.5."""
    extra = 0.0
    for v, h in vals:
        if h == 0.5 and v >= 1000 and v % 10 == 0:
            z = len(str(int(v))) - len(str(int(v)).rstrip("0"))
            extra += 0.5 * 10 ** z
    return extra


def _distance(lines: list[dict]) -> float:
    """How far the sums are from the printed totals, relative; with no agreement, the nearest reading is reported."""
    d = [abs(sum(v for v, _ in x["vals"]) - x["total"][0]) / max(abs(x["total"][0]), 1e-9) for x in lines if not x["unread"]]
    return sum(d) / len(d) if d else float("inf")


def _agrees(ln: dict) -> bool:
    s = sum(v for v, _ in ln["vals"])
    tol = sum(h for _, h in ln["vals"]) + ln["total"][1] + 1e-9
    return (not ln["unread"] or ln["only_dashes"]) and abs(s - ln["total"][0]) <= tol


def _subtotal_sets(vals: list[tuple[float, float]], total: tuple[float, float], zeros: bool = False) -> set[frozenset[int]]:
    """Choices of rows that, read as sums of the rows right below them ("Bacterial" over the species), make the total
    come out. A choice counts only with a row of two or more parts. Many small numbers fit by chance, so one column
    proves nothing: the caller asks for the same rows in two columns."""
    n = len(vals)
    if n > 60:
        return set()
    # kids[i]: ends j such that row i is the sum of rows i+1..j-1, where a row inside may itself stand for the rows below it
    kids: list[list[int]] = [[] for _ in range(n)]
    for i in range(n - 1, -1, -1):
        v, tol = vals[i]
        if v < 0 or (v == 0 and not zeros):  # zero rows as subtotals of zeros multiply the choices: a second pass
            continue
        ends, seen, todo = set(), set(), [(i + 1, 0.0, 0.0)]
        while todo and len(seen) < 3000:
            j, s, h = todo.pop()
            if j > i + 1 and abs(s - v) <= h + tol + 1e-9:
                ends.add(j)
            if j >= n or s - h > v + tol:
                continue
            for e in (j + 1, *kids[j]):
                st = (e, round(s + vals[j][0], 9), round(h + vals[j][1], 9))
                if st not in seen:
                    seen.add(st)
                    todo.append(st)
        kids[i] = sorted(ends)
    states: list[set] = [set() for _ in range(n + 1)]
    states[0].add((0.0, 0.0, frozenset(), False))
    count = 0
    for i in range(n):
        for s, h, rows, real in states[i]:
            s2, h2 = round(s + vals[i][0], 9), round(h + vals[i][1], 9)
            if s2 - h2 > total[0] + total[1]:
                continue
            states[i + 1].add((s2, h2, rows, real))
            for e in kids[i]:
                states[e].add((s2, h2, rows | {i}, real or e - i > 2))
            count += 1 + len(kids[i])
        if count > 50000:
            return set()
    return {rows for s, h, rows, real in states[n] if real and abs(s - total[0]) <= h + total[1] + 1e-9}


def _lines_for(table, nhead, row, segment, numeric, text_cols, drop="") -> list[dict]:
    """The totals of one total row, re-added from the rows of one segment."""
    out = []
    # a second label column ("Taste | % of correct answers"): only rows with the same second label are parts
    lab = 2 if len(row) > 2 and (row[1] or "").strip() and not numeric(row[1]) else 1
    comps = [r for r in segment if (r[0] or "").strip() and (lab == 1 or r[1] == row[1])]
    if drop == "units" and not any(_OTHER_UNIT.search(r[0]) or _SHARE_ROW.search(r[0]) for r in comps):
        return out
    # "Energy" may be a cost or an impact like the other rows: tried last, taken only when more columns then agree
    comps = [r for r in comps if not _PART.match(r[0]) and (drop == "units" or not _OTHER_UNIT.search(r[0])) and not _TOTAL.match(r[0])]
    m = _EXCLUDING.search(row[0])
    if m:  # "Total (excluding histidine)"
        left = [r for r in comps if m.group(1).lower()[:6] not in r[0].lower()]
        if len(left) == len(comps):
            return out
        comps = left
    # shares next to amounts: "Share of flour expenditure" between sums of money, "Hydrophobic (%)" under rows in mg/g
    shares = [r for r in comps if _SHARE_ROW.search(r[0])]
    if 0 < len(shares) <= len(comps) / 2 and drop != "units":
        comps = [r for r in comps if not _SHARE_ROW.search(r[0])]
    if drop in ("groups", "parts"):
        if not any(_GROUP.match(r[0]) for r in comps):
            return out
        comps = [r for r in comps if bool(_GROUP.match(r[0])) == (drop == "parts")]
    if len(comps) < 2:
        return out
    labels = [re.sub(r"\s+", " ", r[0]).strip().lower() for r in comps]
    repeated = 2 * sum(labels.count(x) > 1 for x in labels) >= len(labels)
    for j in range(lab, len(row)):
        if any(lab <= k < j for k in text_cols):
            break
        tot = parse_number(row[j]) if numeric(row[j]) else None
        if tot is None:
            continue
        names = []
        for h in range(nhead):
            if h and len({(c or "").strip() for c in table[h]}) == 1:
                continue  # a section heading right under the header, not a part of the column's name
            c = (table[h][j] or "").strip()
            if c and c not in names:
                names.append(c)
        col = " ".join(names) or f"column {j + 1}"
        if any(_STAT_COL.match(x) for x in names[-2:]):
            continue
        vals, unread, zeros = [], [], []
        for r in comps:
            cell = r[j] if j < len(r) else ""
            p = parse_number(cell) if numeric(cell) else None
            if p is None or _EMPTY.match(cell) or _TWO_NUMBERS.match(cell):
                unread.append(r[0].strip())
                zeros.append("dash" if _DASH.match(cell) else "nd" if _ZERO_LIKE.match(cell) else "")
            else:
                vals.append(p)
        # "406 (65.5) ... Total 620 (100.0)": shares that miss the total's share by the same factor as the counts miss the
        # total mean that one item may be in several rows
        inner = [_SHARE.search(r[j] or "") for r in comps] if _SHARE.search(row[j]) else []
        inner = [float(m.group(1)) for m in inner if m]
        whole, s = float(_SHARE.search(row[j]).group(1)) if inner else 0, sum(v for v, _ in vals)
        overlap = (len(inner) == len(vals) > 1 and whole > 0 and tot[0] > 0 and s > 1.03 * tot[0]
                   and abs((sum(inner) / whole) / (s / tot[0]) - 1) < 0.02)
        percent_cells = "%" in row[j] and "(" not in row[j] and abs(tot[0] - 100) > 0.5
        out.append({"overlap": overlap or (percent_cells and s > 1.03 * tot[0]), "total_label": row[0].strip(), "col": col, "total": tot, "vals": vals,
                    "unread": unread, "n": len(comps), "only_dashes": bool(zeros) and all(zeros),
                    "nd": "nd" in zeros, "repeated": repeated})
    return out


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
        if _SCORE.search(table[0][0] or ""):
            continue
        table = _plain_thousands(table)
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
                elif ln["only_dashes"] and s > ln["total"][0] + tol:
                    # the other rows alone exceed the total: whatever the dashes stand for can only add to the sum
                    ln["sum"], ln["tol"], ln["over"] = s, tol, True
                    bad.append(ln)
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
            elif all(v >= 0 for v, _ in ln["vals"]) and max(v - h for v, h in ln["vals"]) > ln["total"][0] + ln["total"][1]:
                ln["notsum"] = True  # one row alone exceeds the total: a mean, a share or a count, not a sum
                skipped.append(ln)
            else:
                bad.append(ln)
        for x in [x for x in bad if len(x["vals"]) > 2 and abs(x["sum"] - 2 * x["total"][0]) <= x["tol"] + x["total"][1]]:
            x["nested"] = True  # exactly twice the total: every component is listed again in a class ("saturated", "yes")
            bad.remove(x)
            skipped.append(x)
        # columns with an unreadable cell are no totals to check, but they too show which rows are sums of the rows below them
        over = [x for x in bad if not x["unread"]] + [x for x in skipped if x["unread"] and sum(v for v, _ in x["vals"]) > x["total"][0]]
        if len(over) > 1:
            sets = [_subtotal_sets(x["vals"], x["total"]) | _subtotal_sets(x["vals"], x["total"], True) for x in over]
            common = [r for r in set().union(*sets) if sum(r in g for g in sets) > 1]
            for x, g in zip(over, sets):
                if x in bad and any(r in g for r in common):
                    x["nested"] = True  # the same rows are sums of the rows below them in two or more columns
                    bad.remove(x)
                    skipped.append(x)
        # the same rows at the end left out in every column make every total agree: classes listed after the components
        full = [x for x in lines if not x["unread"]]
        if len(bad) > 1 and len(full) == len(lines):
            for m in range(2, lines[0]["n"]):
                if all(abs(sum(v for v, _ in x["vals"][:m]) - x["total"][0]) <= sum(h for _, h in x["vals"][:m]) + x["total"][1] + 1e-9
                       and any(v for v, _ in x["vals"][m:]) for x in bad):
                    for x in bad:
                        x["nested"] = True
                    skipped, bad = skipped + bad, []
                    break
        # the first row is no part when leaving it out makes three or more totals agree ("2025 deficit" over the regions)
        if len(bad) > 2 and not ok and all(len(x["vals"]) > 3 and abs(x["sum"] - x["vals"][0][0] - x["total"][0]) <= x["tol"] for x in bad):
            for x in bad:
                x["nested"] = True
            skipped, bad = skipped + bad, []
        repeated = lines[0]["repeated"]
        # A sum above the total is reported only when the row does look like a sum: it misses the total by little, or other
        # columns of the same row do add up. Means, shares of a class, logarithms and the like miss it by a multiple.
        whole = [x for x in ok if sum(v != 0 for v, _ in x["vals"]) > 1 and not _NOT_ADDED.search(x["col"])]
        for x in list(bad):
            total = x["total"][0]
            if x["overlap"]:
                bad.remove(x)
                skipped.append(x)
                x["notsum"] = True
                continue
            near = x["sum"] / total if total > 0 and all(v >= 0 for v, _ in x["vals"]) else float("inf")
            percent = abs(total - 100) < 0.5 or abs(total - 1000) < 0.5
            most = len(whole) > 1 and 2 * len(whole) >= len(lines)
            looks = near <= (2.5 if most else 1.5 if whole or len(x["vals"]) >= 8 else 1.1) and (percent or not _NOT_ADDED.search(x["col"]))
            if repeated or not looks:
                x["notsum"] = True
                bad.remove(x)
                skipped.append(x)
        if not whole and any(x.get("notsum") for x in skipped):
            for x in bad:  # no column adds up and one is clearly no sum: neither are its neighbours
                x["notsum"] = True
            skipped, bad = skipped + bad, []
        # A sum below the total is reported when the same rows give the total in most other columns: nothing is unlisted then
        for x in [x for x in skipped if x.get("short") and not x["unread"]]:
            if (not repeated and len(whole) > 1 and 2 * len(whole) >= len(lines) and x["sum"] >= 0.85 * x["total"][0]
                    and not _NOT_ADDED.search(x["col"])):
                del x["short"]
                skipped.remove(x)
                bad.append(x)
        # numbers added up by the authors before rounding, or in steps, may miss by a little more than the rounding shown
        for x in [x for x in bad if not x["unread"] and abs(x["sum"] - x["total"][0]) <= max(
                min(2 * x["tol"], 0.001 * abs(x["total"][0])), min(x["tol"] + _whole_rounding(x["vals"]), 0.005 * abs(x["total"][0])))]:
            x["slight"] = True
            bad.remove(x)
            skipped.append(x)
        label = f"Table {ti}: row '{lines[0]['total_label']}'"
        label_ru = f"Таблица {ti}: строка «{lines[0]['total_label']}»"
        n_comp = lines[0]["n"]
        n_done = len(ok) + len(bad) + sum(1 for x in skipped if x.get("short") or x.get("mean") or x.get("notsum") or x.get("nested") or x.get("slight"))  # "over" ones are in bad
        en = f"{n_done} of {len(lines)} totals re-added from {n_comp} components (with the rounding of every printed number)."
        ru = f"Пересчитано итогов: {n_done} из {len(lines)}, по {n_comp} составляющим (с учётом округления каждого числа)."
        if bad:
            det_en = "; ".join(f"{b['col']}: sum {_fmt(b['sum'])}, printed {_fmt(b['total'][0])}" for b in bad[:6])
            det_ru = "; ".join(f"{b['col']}: сумма {_ru(_fmt(b['sum']))}, напечатано {_ru(_fmt(b['total'][0]))}" for b in bad[:6])
            en += (f" Do not agree: {det_en}. If some rows are parts of others (subtotals), this is expected; otherwise a "
                   "number may be mistyped.")
            ru += (f" Не совпадают: {det_ru}. Если часть строк входит в другие (промежуточные итоги), это ожидаемо; иначе "
                   "одно из чисел может быть опечаткой.")
            if any(b.get("over") for b in bad):
                en += (" Where a cell is a dash or 'not detected', the sum is of the other rows: they alone exceed the total, "
                       "and any value in place of the dash would only add to it.")
                ru += (" Где в ячейке прочерк или «не обнаружено», сложены остальные строки: они одни уже больше итога, а любое "
                       "значение на месте прочерка только увеличит сумму.")
        elif ok and len(ok) == len(lines):
            en += " All agree."
            ru += " Все совпадают."
        dashed = [x for x in skipped if x.get("only_dashes") and not x.get("notsum") and not x.get("short") and not x.get("mean")]
        if dashed:
            det_en = "; ".join(f"{x['col']}: {_fmt(sum(v for v, _ in x['vals']))} against {_fmt(x['total'][0])}" for x in dashed[:6])
            det_ru = "; ".join(f"{x['col']}: {_ru(_fmt(sum(v for v, _ in x['vals'])))} при итоге {_ru(_fmt(x['total'][0]))}" for x in dashed[:6])
            en += (f" If the dashes or 'not detected' mean zero, the sums do not agree ({det_en}); if they mean 'not determined',"
                   " the sums cannot be checked.")
            ru += (f" Если прочерк или «не обнаружено» означает ноль, суммы не сходятся ({det_ru}); если «не определяли», сумму"
                   " проверить нельзя.")
        if any(x.get("dash_zero") for x in ok):
            if any(x.get("dash_zero") and x["nd"] for x in ok):
                en += " Cells marked 'not detected' (or a dash) were read as zero, which makes these sums agree."
                ru += " Ячейки «не обнаружено» (или прочерк) прочитаны как ноль; при этом суммы сходятся."
            else:
                en += " Dashes were read as zero (no such ingredient), which makes these sums agree."
                ru += " Прочерки прочитаны как ноль (компонента нет); при этом суммы сходятся."
        elif ok:
            en += f" Agree: {len(ok)}."
            ru += f" Совпадают: {len(ok)}."
        nested = [x for x in skipped if x.get("nested")]
        if nested:
            names_ = ", ".join(x["col"] for x in nested[:6])
            en += f" The sums agree only if some rows are read as subtotals of others ({names_}); check by hand that they are."
            ru += f" Суммы сходятся, только если часть строк прочитать как промежуточные итоги других строк ({names_}); проверьте вручную, так ли это."
        slight = [x for x in skipped if x.get("slight")]
        if slight:
            det_en = "; ".join(f"{x['col']}: sum {x['sum']:.6g}, printed {x['total'][0]:.6g}" for x in slight[:6])
            det_ru = "; ".join(f"{x['col']}: сумма {_ru(format(x['sum'], '.6g'))}, напечатано {_ru(format(x['total'][0], '.6g'))}" for x in slight[:6])
            en += f" Slightly more than the rounding of the printed numbers explains ({det_en}); probably rounding in steps."
            ru += f" Чуть больше, чем объясняет округление напечатанных чисел ({det_ru}); вероятно, округляли в несколько шагов."
        notsum = [x for x in skipped if x.get("notsum")]
        if notsum:
            names_ = ", ".join(x["col"] for x in notsum[:6])
            en += (f" Not a sum of the listed rows, so not checked as one ({names_}): a row alone exceeds the printed total, the row "
                   "labels repeat, one item may be counted in several rows, or another column of the row is clearly no sum. The row probably holds means, shares or counts for the whole sample; if it should be a sum, a number is wrong.")
            ru += (f" Не сумма перечисленных строк, поэтому как сумма не проверялось ({names_}): одна строка уже больше итога, подписи "
                   "строк повторяются, один объект может входить в несколько строк или другой столбец этой строки явно не сумма. Вероятно, в строке средние, доли или численность всей выборки; если это должна быть сумма, одно из чисел неверно.")
        shorts = [x for x in skipped if x.get("short")]
        if shorts:
            det_en = "; ".join(f"{x['col']}: sum {_fmt(x['sum'])}, printed {_fmt(x['total'][0])}" for x in shorts[:6])
            det_ru = "; ".join(f"{x['col']}: сумма {_ru(_fmt(x['sum']))}, напечатано {_ru(_fmt(x['total'][0]))}" for x in shorts[:6])
            en += (f" The listed rows add up to less than the printed total ({det_en}). Unlisted minor components may account for "
                   "the rest; if every component is listed, a number is wrong.")
            ru += (f" Перечисленные строки дают меньше напечатанного итога ({det_ru}). Остаток могут составлять неперечисленные "
                   "минорные компоненты; если перечислены все, одно из чисел неверно.")
        skipped = [x for x in skipped if not x.get("short")]
        unread = [x for x in skipped if not x.get("nested") and not x.get("slight") and not x.get("notsum") and not x.get("mean") and not x.get("only_dashes")]
        means = [x for x in skipped if x.get("mean")]
        if unread:
            en += f" Not re-added because a component is missing or unreadable: {', '.join(x['col'] for x in unread[:6])}."
            ru += f" Не пересчитаны, потому что составляющая пропущена или не читается: {', '.join(x['col'] for x in unread[:6])}."
        if means:
            en += f" The printed total equals the mean of the rows, not their sum, so it was not checked as a sum: {', '.join(x['col'] for x in means[:6])}."
            ru += f" Напечатанный итог равен среднему по строкам, а не сумме, поэтому как сумма не проверялся: {', '.join(x['col'] for x in means[:6])}."
        status = WARN if bad else (INFO if shorts or notsum or nested or slight else (PASS if ok else INFO))
        chk.add(status, label, en, CHECKED if (ok or bad) and not ((shorts or notsum or nested or slight) and not bad) else MANUAL, ru, label_ru)
    if not chk.items:
        return None
    n_ok, n_bad = (sum(i.status == s for i in chk.items) for s in (PASS, WARN))
    n_info = len(chk.items) - n_ok - n_bad
    chk.summary = (f"{len(chk.items)} tables with a printed total: {n_ok} agree, {n_bad} do not agree"
                   + (f", {n_info} not re-added" if n_info else ""))
    chk.summary_ru = (f"таблиц с напечатанным итогом: {len(chk.items)}; совпадает: {n_ok}, не совпадает: {n_bad}"
                      + (f", не пересчитано: {n_info}" if n_info else ""))
    return chk.settle()
