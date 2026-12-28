"""Activation energy recalculated from the manuscript's own rate constants (Arrhenius).

What it does:
  1. finds tables that give a rate constant k at two or more temperatures (rows or columns headed
     "T (°C)" / "Temperature, K" and "k (min-1)" / "rate constant" / "константа скорости");
  2. fits ln k against 1/T (T in kelvin) and gives Ea with a 95% interval; the interval also covers the
     rounding of the printed k values (a k printed with one significant digit allows a wide range);
  3. compares the result with the activation energy the manuscript reports (in the same table, otherwise
     in the text near "activation energy" / "Ea");
  4. when they do not agree, says which common slip would turn one into the other: J and kJ swapped,
     log10 used as ln, temperature left in °C. These are possible explanations, not findings.

What it does not do: judge the kinetic model, the reaction order, the experiment or the choice of data.
A table it cannot read is reported as not recognised, never as correct.
"""
from __future__ import annotations

import math
import re

from .model import CHECKED, INFO, MANUAL, PASS, WARN, Check

R_GAS = 8.314462618  # J/(mol K)
LN10 = math.log(10)

# two-sided 95% Student t for 1..30 degrees of freedom; beyond that 1.96 is close enough
_T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131,
        2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]

_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
_NUM = re.compile(r"[-+]?(?:\d{1,3}(?:,\d{3})+(?=\.\d)|\d{1,3}(?:[   ]\d{3})+|\d+)(?:[.,]\d+)?(?:[eE][-+]?\d+)?")
_POW = re.compile(r"^\s*[×xX·*]\s*10\s*\^?\s*\(?\s*([-+]?\d+)\s*\)?")

_TEMP_WORD = re.compile(r"temperat|температур", re.I)
_TEMP_SYM = re.compile(r"^\s*(?:T|θ|t\s*\(\s*°)\s*(?:[(\[,/]|$|\s*\(|\s*,)")
_K_SYM = re.compile(r"^\s*k(?!J|cal|g\b|m\b|Pa\b)(?![A-Za-z0-9₀-₉]{0,3}\s*/\s*k)(?=[\s_(\[,/:0-9₀-₉A-Z]|$)")  # case-sensitive: "k (min-1)", "kT"; not "kJ", "kinetic"
_K_WORD = re.compile(r"rate\s+constant|константа\s+скорост", re.I)
_EA_HEAD = re.compile(r"activation\s+energ|энерги\w*\s+активац|^\s*E\s*_?\s*a\b|\bEa\b|^\s*E\s*\(", re.I)
_EA_TEXT = re.compile(r"activation\s+energ\w*|энерги\w*\s+активац\w*|\bE\s*_?\s*a\b", re.I)
_UNIT = re.compile(r"(kJ|J|kcal|cal|кДж|Дж|ккал|кал)\s*(?:[/·.\s]\s*)?(?:mol|моль)(?:\s*\^?\s*[-‒–—−]\s*1|⁻¹)?", re.I)
# "Ea/R" printed in kelvin (the slope of ln k against 1/T)
_EA_OVER_R = re.compile(r"\bE\s*_?a\s*/\s*R\b")
# the value after "Ea =" in a heading such as "Q274N GkHAL (Ea = 35.64 kcal mol-1)"
_EA_VALUE = re.compile(r"(?:\bE\s*_?a\b|activation\s+energ\w*|энерги\w*\s+активац\w*)\s*[=:≈]?\s*(?=[-+]?\d)", re.I)
# a data cell starts with a number ("2.28 ± 0.02 *", "4 °C", "(5.86 ± 0.12) × 10-4"); "Ea 55.75 kJ/mol" or
# "Wild-type (Ea = 49.42)" is a label, and "160–180" a range of temperatures, not a point
_DATA_START = re.compile(r"^\s*[(~≈<>]?\s*[-+−‒–]?\s*(?:\d|[.,]\d)")
_RANGE = re.compile(r"\d\s*[–—-]\s*\d+(?:[.,]\d+)?\s*(?:°|℃|K\b|$)")
_SPAN = re.compile(r"\b(?:varied|vary|varies|ranged?|ranging|between)\b|варьир\w+|в\s+(?:пределах|диапазоне)|составля\w+\s+от", re.I)
# a compilation of published values has a column of references: its rows are different studies, not one series
_REF_HEAD = re.compile(r"^\s*(?:refs?\.?|references?|sources?|literature|citations?|источник\w*|литература|ссылк\w*)\s*$", re.I)
_UNIT_J = {"kj": 1000.0, "j": 1.0, "kcal": 4184.0, "cal": 4.184, "кдж": 1000.0, "дж": 1.0, "ккал": 4184.0, "кал": 4.184}


# ---------------------------------------------------------------- parsing helpers
def _clean(s: str) -> str:
    return (s or "").replace("−", "-").replace("–", "-").replace("—", "-").translate(_SUP)


def parse_number(cell: str) -> tuple[float, float] | None:
    """First number in a cell and the half-unit of its last printed digit (rounding), with ×10^n applied.
    '0.0102 ± 0.0021' -> 0.0102; '5 × 10⁻⁴' -> 0.0005; '1,5041' -> 1.5041."""
    s = _clean(cell)
    m = _NUM.search(s)
    if not m:
        return None
    raw = re.sub(r"[   ]", "", m.group(0))
    if "," in raw and "." not in raw:
        raw = raw.replace(",", ".")
    raw = raw.replace(",", "")
    try:
        val = float(raw)
    except ValueError:
        return None
    mant = raw.split("e")[0].split("E")[0]
    dec = len(mant.split(".")[1]) if "." in mant else 0
    exp = int(raw.lower().split("e")[1]) if "e" in raw.lower() else 0
    half = 0.5 * 10 ** (exp - dec)
    p = _POW.match(s[m.end():])
    if p:
        f = 10 ** int(p.group(1))
        val, half = val * f, half * f
    return val, half


def data_number(cell: str) -> tuple[float, float] | None:
    """A number in a data cell, as parse_number; None for a label with a number in it or a range."""
    c = cell or ""
    bare = re.sub(r"[×xX·*]\s*10\s*\^?\s*\(?\s*[-+]?\s*\d+\s*\)?|[eE][-+]?\d+", "", _clean(c).split("±")[0])  # no "× 10-4"
    if not _DATA_START.match(c) or _RANGE.search(bare):
        return None
    return parse_number(c)


def _temp_unit(header: str, values: list[float]) -> str | None:
    h = _clean(header)
    if re.search(r"°\s*C|℃|º\s*C|\boC\b|°С|\bC\)|,\s*C\b", h):
        return "C"
    if re.search(r"\bK\b|кельвин|kelvin", h, re.I):
        return "K"
    if values and min(values) > 200:
        return "K"
    if values and max(values) <= 150:
        return "C"
    return None


def _is_temp(h: str) -> bool:
    h = _clean(h)
    if not h or _K_SYM.search(h) or _K_WORD.search(h) or _EA_HEAD.search(h):
        return False
    return bool(_TEMP_WORD.search(h) or _TEMP_SYM.match(h))


def _is_k(h: str) -> bool:
    h = _clean(h)
    return bool(h and (_K_SYM.search(h) or _K_WORD.search(h)) and not _EA_HEAD.search(h))


def _unit_factor(s: str) -> float | None:
    m = _UNIT.search(_clean(s))
    return _UNIT_J.get(m.group(1).lower()) if m else None


# ---------------------------------------------------------------- finding series in tables
def _lines(table: list[list[str]]):
    """Yield (header, cells) for every row and every column of a table."""
    rows = [r for r in table if any(c.strip() for c in r)]
    if not rows:
        return
    for r in rows:
        yield "row", r[0], r[1:]
    width = max(len(r) for r in rows)
    for j in range(width):
        col = [r[j] if j < len(r) else "" for r in rows]
        yield "col", col[0], col[1:]


def _cell(r: list[str], j: int) -> str:
    return (r[j] if j < len(r) else "") or ""


def _split_cols(table: list[list[str]]) -> list[tuple[str, list[list[str]]]] | None:
    """One sub-table per series when the temperature is a column and the series lie one under another; None when
    there is nothing to split (no temperature column, no rate-constant column, or no temperature repeats)."""
    tcol = next((j for hr in table[:2] for j, c in enumerate(hr) if _is_temp(c)), None)
    if tcol is None:
        return None
    merged = lambda r: len({c.strip() for c in r if (c or "").strip()}) <= 1  # noqa: E731  heading row or empty row
    hn = 1  # header rows: "Fermentation rate constant (k, h-1)" over "H+ | Titratable acidity"
    while hn < min(3, len(table)) and not merged(table[hn]) and data_number(_cell(table[hn], tcol)) is None:
        hn += 1
    width = max(len(r) for r in table)
    heads = [" ".join(dict.fromkeys(_cell(table[h], j).strip() for h in range(hn))) for j in range(width)]
    kcols = [j for j, h in enumerate(heads) if j != tcol and _is_k(h)]
    if not kcols:
        return None
    rows = table[hn:]
    data = [data_number(_cell(r, tcol)) is not None and any(data_number(_cell(r, j)) for j in kcols) for r in rows]
    temps = [data_number(_cell(r, tcol))[0] if d else None for r, d in zip(rows, data)]
    seen = [t for t in temps if t is not None]
    if len(seen) < 4 or len(set(seen)) == len(seen):
        return None
    # section headings: a row with one text across it ("Peroxidase (U/g)", "Wild-type GkHAL (Ea = 48.6 kJ/mol)")
    sec, cur = [], ""
    for r, d in zip(rows, data):
        if not d and merged(r):
            cur = next((c.strip() for c in r if (c or "").strip()), cur)
        sec.append(cur)

    def col_keys(j: int) -> list[str]:
        """The label in column j, carried down over blank cells; rows that are not data keep the label above."""
        out, last = [], ""
        for r, d in zip(rows, data):
            v = _cell(r, j).strip()
            if d and v:
                last = v
            out.append(last)
        return out

    others = [j for j in range(width) if j != tcol and j not in kcols]
    cands = [[(x,) for x in sec]] if any(sec) else []
    cols = [col_keys(j) for j in others]
    cands += [list(zip(sec, c)) for c in cols]
    cands += [list(zip(sec, cols[a], cols[b])) for a in range(len(cols)) for b in range(a + 1, len(cols))]

    def groups_of(keys: list[tuple]) -> dict:
        g: dict[tuple, list[int]] = {}
        for i, key in enumerate(keys):
            g.setdefault(key, []).append(i)
        return g

    def usable(g: dict) -> bool:
        good, covered = 0, 0
        for idx in g.values():
            ts = [temps[i] for i in idx if temps[i] is not None]
            if len(ts) != len(set(ts)):
                return False
            if len(ts) >= 2:
                good, covered = good + 1, covered + len(ts)
        return good >= 2 and covered >= 0.6 * len(seen)

    chosen = next((g for g in (groups_of(k) for k in cands) if usable(g)), None)
    if chosen is None:
        # the temperatures restart ("55, 60, 65, 55, 60, 65"): every run is a series
        for sign in (1, -1):
            keys, n, prev, last_sec = [], 0, None, None
            for t, sc in zip(temps, sec):
                if sc != last_sec or (t is not None and prev is not None and sign * (t - prev) <= 0):
                    n, prev = n + 1, None
                last_sec = sc
                if t is not None:
                    prev = t
                keys.append((sc, f"series {n}"))
            g = groups_of(keys)
            if usable(g):
                chosen = g
                break
    if chosen is None:
        return None
    out = []
    for key, idx in chosen.items():
        if sum(temps[i] is not None for i in idx) >= 2:
            label = " / ".join(dict.fromkeys(x[:60] for x in key if x))
            out.append((label, table[:hn] + [rows[i] for i in idx]))
    return out


def split_groups(table: list[list[str]]) -> list[tuple[str, list[list[str]]]]:
    """A long table (Sample | Packaging | T | k, the samples one under another, or under section headings) as one
    sub-table per series. A grouping is taken only if no temperature repeats inside a group: a label column (blank
    cells carry the label above), a pair of them, a section heading, or failing those the restart of the temperatures.
    The same for a table laid out across (T in a row, the samples side by side)."""
    if len(table) < 4 and max((len(r) for r in table), default=0) < 4:
        return [("", table)]
    for t in (table, _transpose(table)):
        if len(t) >= 4:
            sub = _split_cols(t)
            if sub:
                return sub
    return [("", table)]


def _transpose(table: list[list[str]]) -> list[list[str]]:
    w = max((len(r) for r in table), default=0)
    return [[(r[j] if j < len(r) else "") for r in table] for j in range(w)]


def _one_head(table: list[list[str]]) -> list[list[str]]:
    """Two header rows as one: "Arrhenius model | Arrhenius model" over "R2 | Ea (J/mol)", the first cell repeated."""
    while (len(table) > 2 and _cell(table[0], 0).strip() and _cell(table[0], 0).strip() == _cell(table[1], 0).strip()
           and not any(data_number(c) for c in table[1])):
        w = max(len(table[0]), len(table[1]))
        table = [[" ".join(dict.fromkeys(x for x in (_cell(table[0], j).strip(), _cell(table[1], j).strip()) if x)) for j in range(w)]] + table[2:]
    return table


def series_from_table(table: list[list[str]]) -> tuple[list[dict], list[tuple[float, str]]]:
    """Temperature/rate-constant series and reported Ea values (J/mol, source text) found in one table."""
    found: list[dict] = []
    reported: list[tuple[float, str]] = []
    table = _one_head(table)
    for orient in ("row", "col"):
        temps, ks = None, []
        for o, head, cells in _lines(table):
            if o != orient:
                continue
            if _is_temp(head) and temps is None:
                vals = [data_number(c) for c in cells]
                if sum(v is not None for v in vals) >= 2:
                    temps = (head, vals)
            elif _is_k(head):
                vals = [data_number(c) for c in cells]
                if sum(v is not None and v[0] > 0 for v in vals) >= 2:
                    ks.append((head, vals))
            elif _EA_HEAD.search(_clean(head)):
                for c in cells:
                    cc = _clean(c)
                    at = _EA_VALUE.search(cc)
                    v = parse_number(cc[at.end():] if at else _UNIT.sub(" ", cc))
                    f = _unit_factor(head) or _unit_factor(c)
                    if f is None and _EA_OVER_R.search(_clean(head)):
                        f = R_GAS  # "Ea/R | 6099 | [K]": the slope in kelvin (its only unit), Ea = 6099 K × 8.314 J/(mol·K)
                    if f:
                        v = parse_number(_thousands(cc[at.end():] if at else _UNIT.sub(" ", cc), f))
                    if v and f and v[0] > 0:
                        reported.append((v[0] * f, _clean(f"{head}: {c}").strip()))
                        break  # first value of an Ea line; the rest are usually its interval or R²
        if temps and ks:
            th, tv = temps
            for kh, kv in ks:
                pts = [(t, k) for t, k in zip(tv, kv) if t is not None and k is not None and k[0] > 0]
                if len(pts) >= 2:
                    unit = _temp_unit(th, [p[0][0] for p in pts])
                    found.append({"t_head": _clean(th).strip(), "k_head": _clean(kh).strip(), "unit": unit,
                                  "T": [p[0][0] for p in pts], "k": [p[1][0] for p in pts], "k_half": [p[1][1] for p in pts]})
            if found:
                break
    return found, reported


def _thousands(s: str, factor: float) -> str:
    """'118,544' in J/mol or cal/mol is 118 544: read with a decimal comma it would be an energy below 1 kJ/mol."""
    return re.sub(r"(?<![\d.,])(\d{1,3}),(\d{3})(?![\d.,])", r"\1\2", s) if factor in (1.0, 4.184) else s


def reported_in_text(text: str) -> list[tuple[float, str]]:
    """Activation energies stated in the text: numbers with an energy unit after 'activation energy' / 'Ea'.
    Numbers in parentheses (intervals, R²) are skipped."""
    out = []
    t = _clean(text)
    for m in _EA_TEXT.finditer(t):
        win = re.split(r"[.;]\s", t[m.end(): m.end() + 220])[0]  # this sentence only
        for u in _UNIT.finditer(win):
            f = _UNIT_J.get(u.group(1).lower())
            prev = max([0] + [x.end() for x in _UNIT.finditer(win) if x.end() <= u.start()])
            seg = win[prev:u.start()]
            # the numbers directly before the unit: "7289.24-15689.54 kJ/mol", "57.4 kJ/mol", "57 ± 4 kJ/mol"
            tail = re.search(r"((?:[-+]?\d[\d\s.,]*?)(?:\s*(?:-|to|до|±|and|и)\s*[-+]?\d[\d\s.,]*?)?)\s*$", seg)
            if not tail or not f:
                continue
            depth = seg[:tail.start()].count("(") - seg[:tail.start()].count(")")
            if depth > 0:
                continue
            parts = re.split(r"\s*(?:-|to|до|and|и)\s*", tail.group(1).strip())
            if "±" in tail.group(1):
                parts = [tail.group(1).split("±")[0]]
            for p in parts:
                v = parse_number(_thousands(p, f))
                if v and v[0] > 0 and not abs(v[0] * f - R_GAS) < 0.01:  # "R = 8.314 J/mol(·K)" is the gas constant
                    out.append((v[0] * f, (m.group(0) + win[:u.end()]).strip()[:160]))
    return out


# ---------------------------------------------------------------- arithmetic
def _fit(x: list[float], y: list[float]) -> tuple[float, float | None]:
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((v - mx) ** 2 for v in x)
    if sxx == 0:
        raise ValueError("all temperatures are equal")
    b = sum((u - mx) * (v - my) for u, v in zip(x, y)) / sxx
    if n < 3:
        return b, None
    a = my - b * mx
    sse = sum((v - (a + b * u)) ** 2 for u, v in zip(x, y))
    return b, math.sqrt(sse / (n - 2) / sxx)


def arrhenius(T: list[float], k: list[float], unit: str, k_half: list[float] | None = None) -> dict:
    """Ea (J/mol) from ln k vs 1/T, its 95% interval (regression and rounding of k), and the values the
    common slips would give."""
    TK = [t + 273.15 for t in T] if unit == "C" else list(T)
    x = [1 / t for t in TK]
    y = [math.log(v) for v in k]
    b, se = _fit(x, y)
    ea = -b * R_GAS
    lo = hi = ea
    rlo = rhi = ea  # what the rounding of the printed k alone allows
    if se is not None:
        tq = _T95[len(x) - 3] if len(x) - 2 <= 30 else 1.96
        lo, hi = ea - tq * se * R_GAS, ea + tq * se * R_GAS
    if k_half:
        # rounding of the printed k: tilt the data both ways (cold end up and hot end down, and the reverse)
        n = len(TK)
        rank = {i: r for r, i in enumerate(sorted(range(n), key=lambda i: TK[i]))}
        side = [1 if rank[i] < n // 2 else (-1 if rank[i] >= n - n // 2 else 0) for i in range(n)]  # cold half, hot half
        for sgn in (1, -1):
            kk = [max(v + sgn * s * h, v * 1e-6) for v, h, s in zip(k, k_half, side)]
            e2 = -_fit(x, [math.log(v) for v in kk])[0] * R_GAS
            lo, hi = min(lo, e2), max(hi, e2)
            rlo, rhi = min(rlo, e2), max(rhi, e2)
    out = {"ea": ea, "lo": lo, "hi": hi, "rlo": rlo, "rhi": rhi, "n": len(T), "T_K": TK}
    if unit == "C":
        out["ea_celsius_slip"] = -_fit([1 / t for t in T], y)[0] * R_GAS if all(t > 0 for t in T) else None
    return out


def _agrees(value: float, fit: dict, tol: float = 0.02) -> bool:
    """Reproduced: the author fitted the same printed constants, so the reported Ea must come out of them, within what
    the rounding of the printed k allows (and 2 %)."""
    lo, hi = fit.get("rlo", fit["ea"]), fit.get("rhi", fit["ea"])
    slack = tol * abs(fit["ea"])
    return lo - slack <= value <= hi + slack


def _within_scatter(value: float, fit: dict) -> bool:
    """Inside the 95 % interval of the fit: not contradicted by the data, but not reproduced either."""
    return fit["lo"] <= value <= fit["hi"]


def _loose(value: float, fit: dict, tol: float = 0.02) -> bool:
    """Reproduced, or inside a fit interval narrow enough to mean something (both ends of one sign, within a factor 3)."""
    lo, hi = fit["lo"], fit["hi"]
    informative = lo * hi > 0 and max(abs(lo), abs(hi)) <= 3 * min(abs(lo), abs(hi))
    return _agrees(value, fit, tol) or (informative and lo <= value <= hi)


def explain(value: float, fit: dict) -> list[tuple[str, str]]:
    """Which common slip would turn the recalculated Ea into the reported one (possible explanations only; the slip has to
    land inside a meaningful interval, not to reproduce the value)."""
    out = []
    if _loose(value / 1000, fit):
        out.append(("the reported number matches if its unit is J/mol rather than kJ/mol",
                    "заявленное число совпадает, если его единица — Дж/моль, а не кДж/моль"))
    if _loose(value * 1000, fit):
        out.append(("the reported number matches if its unit is kJ/mol rather than J/mol",
                    "заявленное число совпадает, если его единица — кДж/моль, а не Дж/моль"))
    if _loose(value * LN10, fit, 0.03):
        out.append(("it matches a fit of log10 k (instead of ln k) without the factor 2.303",
                    "оно совпадает с наклоном по lg k (вместо ln k) без множителя 2,303"))
    if fit["ea"] < 0 and _loose(-value, fit):
        out.append(("it matches with the sign reversed: the column may hold a time (induction period, half-life) rather than a rate constant",
                    "оно совпадает с обратным знаком: в столбце, возможно, время (индукционный период, период полураспада), а не константа скорости"))
    cs = fit.get("ea_celsius_slip")
    if cs and abs(value - cs) <= 0.05 * abs(cs):
        out.append(("it matches a fit with the temperature left in °C instead of kelvin",
                    "оно совпадает с расчётом, где температура оставлена в °C вместо кельвинов"))
    return out


def _kj(v: float) -> str:
    return f"{v / 1000:.3g}" if abs(v) < 1e5 else f"{v / 1000:.4g}"


def _ru(s: str) -> str:
    return s.replace(".", ",")


# ---------------------------------------------------------------- the check
def check(text: str, tables: list[list[list[str]]]) -> Check | None:
    """None when the manuscript neither reports an activation energy nor tabulates k at several temperatures."""
    chk = Check("kinetics", "Activation energy recalculated from the rate constants")
    text_reported = reported_in_text(text)
    peleg = bool(re.search(r"\bPeleg", text or ""))  # Peleg's k1 and k2 are not rate constants
    # activation energies printed in any table: a table of rate constants often has its Ea in the next table
    other_reported = [r for t in tables for g, sub in split_groups(t) for r in series_from_table(sub)[1]]
    any_series = False
    for ti, table in enumerate(tables, 1):
        series, table_reported = [], []
        compiled = any(_REF_HEAD.match(c or "") for r in table[:2] for c in r)
        for group, sub in split_groups(table):
            ser, rep_ = series_from_table(sub)
            for x in ser:
                x["group"] = group
                x["own"] = rep_ if group else []
            series += ser
            table_reported += rep_
        # the series of this table whose recalculation agrees with an Ea printed in the table
        fits_here = []
        for s in series:
            if s["unit"] is not None and len(set(s["T"])) == len(s["T"]):
                fits_here.append(arrhenius(s["T"], s["k"], s["unit"], s["k_half"]))
        matched_here = {r for r in table_reported for f in fits_here if _agrees(r[0], f)}
        for s in series:
            any_series = True
            name = s["k_head"] + (f" ({s['group']})" if s.get("group") else "")
            label = f"Table {ti}: {name} at {len(s['T'])} temperatures"
            label_ru = f"Таблица {ti}: {name} при {len(s['T'])} температурах"
            if s["unit"] is None:
                chk.add(INFO, label, f"The temperature unit of '{s['t_head']}' could not be determined; Ea not recalculated.", MANUAL,
                        f"Не удалось определить единицу температуры в «{s['t_head']}»; Ea не пересчитывалась.", label_ru)
                continue
            if peleg and re.match(r"^\s*k\s*_?\s*[12₁₂]\b", s["k_head"]):
                chk.add(INFO, label, "The text uses the Peleg model, whose k1 is inversely related to the rate (and k2 to the "
                        "capacity); its activation energy is fitted to 1/k1, so the column is not recalculated as a rate "
                        "constant. Check the calculation by hand.", MANUAL,
                        "В тексте используется модель Пелега: её k1 обратно пропорциональна скорости (а k2 связана с ёмкостью), "
                        "энергию активации подбирают по 1/k1, поэтому столбец не пересчитывается как константа скорости. "
                        "Проверьте расчёт вручную.", label_ru)
                continue
            if len(set(s["T"])) < len(s["T"]):
                chk.add(INFO, label, "The temperatures repeat in this column, so the rows are not one series (several samples "
                        "or conditions mixed, and they could not be told apart); Ea not recalculated. Check the table by hand.",
                        MANUAL, "Температуры в столбце повторяются, значит, строки — не одна серия (смешаны разные образцы или "
                        "условия, и разделить их не удалось); Ea не пересчитывалась. Проверьте таблицу вручную.", label_ru)
                continue
            fit = arrhenius(s["T"], s["k"], s["unit"], s["k_half"])
            calc_en = (f"Recalculated from the table (ln k vs 1/T, T in K, R = 8.314 J/(mol·K)): Ea = {_kj(fit['ea'])} kJ/mol, "
                       f"95% interval {_kj(fit['lo'])}–{_kj(fit['hi'])} (fit and rounding of the printed k).")
            calc_ru = (f"Пересчёт по таблице (ln k от 1/T, T в К, R = 8,314 Дж/(моль·К)): Ea = {_ru(_kj(fit['ea']))} кДж/моль, "
                       f"95 %-й интервал {_ru(_kj(fit['lo']))}–{_ru(_kj(fit['hi']))} (подбор и округление напечатанных k).")
            if fit["n"] == 2:
                calc_en += " Two points always lie on a line: the fit itself cannot be judged."
                calc_ru += " Через две точки прямая проходит всегда: качество подбора оценить нельзя."
            if fit["ea"] < 0:
                calc_en += " The printed k decreases as the temperature rises, so the recalculated Ea is negative."
                calc_ru += " Напечатанные k убывают с ростом температуры, поэтому пересчитанная Ea отрицательна."
            if s.get("own"):
                reported, where_en, where_ru = s["own"], "for the same series in the table", "для той же серии в таблице"
            elif table_reported:
                reported, where_en, where_ru = table_reported, "in the same table", "в той же таблице"
            else:
                reported = text_reported + [r for r in other_reported if r not in text_reported]
                where_en, where_ru = "in the text or another table", "в тексте или другой таблице"
            if not table_reported and reported and any(_agrees(r[0], fit) for r in reported):
                m = next(r for r in reported if _agrees(r[0], fit))
                where_en, where_ru = (("in the text", "в тексте") if m in text_reported else ("in another table", "в другой таблице"))
            if not reported:
                chk.add(INFO, label, calc_en + " No reported activation energy was found to compare with.", CHECKED,
                        calc_ru + " Заявленной энергии активации для сравнения не найдено.", label_ru)
                continue
            match = [r for r in reported if _agrees(r[0], fit)]
            near = [r for r in reported if _within_scatter(r[0], fit)]
            if not match and near:
                chk.add(INFO, label, calc_en + f" The value reported {where_en} ({near[0][1]}) lies inside the 95% interval of the fit, "
                        "but it is not reproduced from the printed rate constants: the difference is more than their rounding "
                        "explains. It may come from other data (replicates, unrounded values, another fit). Check how it was "
                        "obtained.", MANUAL,
                        calc_ru + f" Значение, заявленное {where_ru} ({near[0][1]}), лежит внутри 95 %-го интервала подбора, но из "
                        "напечатанных констант скорости не воспроизводится: разница больше, чем объясняет их округление. "
                        "Оно может быть получено по другим данным (повторности, неокруглённые значения, другой подбор). "
                        "Проверьте, как оно получено.", label_ru)
                continue
            if match:
                chk.add(PASS, label, calc_en + f" Agrees with the value reported {where_en}: {match[0][1]}.", CHECKED,
                        calc_ru + f" Совпадает со значением, заявленным {where_ru}: {match[0][1]}.", label_ru)
                continue
            if compiled:
                chk.add(INFO, label, calc_en + " The table has a column of references, so its rows may come from different studies and need "
                        "not form one series; not compared with a reported value. Check by hand.", MANUAL,
                        calc_ru + " В таблице есть столбец с источниками: строки могут быть из разных работ и не составлять одну серию; "
                        "с заявленным значением не сравнивается. Проверьте вручную.", label_ru)
                continue
            vals = ", ".join(f"{_kj(r[0])}" for r in reported[:6])
            note_en = calc_en + f" Reported {where_en}: {vals} kJ/mol (as printed: {reported[0][1]}). None agrees with the recalculation."
            note_ru = calc_ru + f" Заявлено {where_ru}: {_ru(vals)} кДж/моль (как напечатано: {reported[0][1]}). Ни одно не совпадает с пересчётом."
            if table_reported and all(r in matched_here for r in reported):
                chk.add(INFO, label, note_en + " The activation energy printed in this table agrees with another series in it; this "
                        "series may belong to another model, sample or condition that has no Ea of its own. Check which series "
                        "the printed Ea comes from.", MANUAL,
                        note_ru + " Напечатанная в таблице энергия активации совпадает с другой серией этой таблицы; эта серия "
                        "может относиться к другой модели, образцу или условию без собственной Ea. Уточните, по какой серии "
                        "получена напечатанная Ea.", label_ru)
                continue
            hints = {h for r in reported for h in explain(r[0], fit)}
            if not table_reported and all(_SPAN.search(r[1]) for r in reported):
                # "Ea varied from 27 to 132 kJ/mol": the ends of a range; only a slip of the unit (J, kJ) shows through them
                hints = {h for h in hints if "unit is" in h[0]}
            if hints:
                note_en += " Possible explanation: " + "; ".join(sorted(h[0] for h in hints)) + "."
                note_ru += " Возможное объяснение: " + "; ".join(sorted(h[1] for h in hints)) + "."
            elif not table_reported:
                # values from elsewhere in the paper may belong to other data (another product, process or model)
                chk.add(INFO, label, note_en + " These values may belong to other data; check which activation energy, if any, "
                        "was obtained from this table.", MANUAL,
                        note_ru + " Эти значения могут относиться к другим данным; проверьте, какая энергия активации "
                        "получена по этой таблице и получена ли.", label_ru)
                continue
            note_en += " Check how Ea was obtained: the calculation should be shown or attached."
            note_ru += " Проверьте, как получена Ea: расчёт должен быть показан или приложен."
            chk.add(WARN, label, note_en, CHECKED, note_ru, label_ru)
    if not any_series and text_reported:
        chk.add(INFO, "Activation energy reported",
                "An activation energy is reported, but no table of rate constants at different temperatures was recognised; check it by hand.",
                MANUAL, "Энергия активации заявлена, но таблица констант скорости при разных температурах не распознана; проверьте вручную.",
                "Заявлена энергия активации")
    if not chk.items:
        return None
    chk.summary = f"{sum(i.status == PASS for i in chk.items)} agree, {sum(i.status == WARN for i in chk.items)} do not agree, " \
                  f"{sum(i.status == INFO for i in chk.items)} not compared"
    chk.summary_ru = f"совпадает: {sum(i.status == PASS for i in chk.items)}, не совпадает: {sum(i.status == WARN for i in chk.items)}, " \
                     f"без сравнения: {sum(i.status == INFO for i in chk.items)}"
    return chk.settle()
