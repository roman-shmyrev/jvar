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
_K_SYM = re.compile(r"^\s*k(?!J|cal|g\b|m\b|Pa\b)(?=[\s_(\[,/:0-9₀-₉A-Z]|$)")  # case-sensitive: "k (min-1)", "kT"; not "kJ", "kinetic"
_K_WORD = re.compile(r"rate\s+constant|константа\s+скорост", re.I)
_EA_HEAD = re.compile(r"activation\s+energ|энерги\w*\s+активац|^\s*E\s*_?\s*a\b|\bEa\b|^\s*E\s*\(", re.I)
_EA_TEXT = re.compile(r"activation\s+energ\w*|энерги\w*\s+активац\w*|\bE\s*_?\s*a\b", re.I)
_UNIT = re.compile(r"(kJ|J|kcal|cal|кДж|Дж|ккал|кал)\s*(?:[/·.\s]\s*)?(?:mol|моль)(?:\s*\^?\s*-\s*1)?", re.I)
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


def split_groups(table: list[list[str]]) -> list[tuple[str, list[list[str]]]]:
    """A long table (Sample | Packaging | T | k, the samples one under another) as one sub-table per sample.
    A label column is a column of text that repeats; rows are grouped by the values of all label columns."""
    if len(table) < 4:
        return [("", table)]
    head, rows = table[0], table[1:]
    if not any(_is_temp(h) for h in head):
        return [("", table)]
    labels = []
    for j, h in enumerate(head):
        if _is_temp(h) or _is_k(h):
            continue
        col = [r[j] if j < len(r) else "" for r in rows]
        texts = [c for c in col if c.strip() and parse_number(c) is None]
        if len(texts) >= 0.8 * len(col) and 1 < len(set(texts)) < len(col):
            labels.append(j)
    if not labels:
        return [("", table)]
    groups: dict[tuple, list[list[str]]] = {}
    for r in rows:
        groups.setdefault(tuple(r[j] if j < len(r) else "" for j in labels), []).append(r)
    return [(" / ".join(k), [head] + g) for k, g in groups.items() if len(g) >= 2]


def series_from_table(table: list[list[str]]) -> tuple[list[dict], list[tuple[float, str]]]:
    """Temperature/rate-constant series and reported Ea values (J/mol, source text) found in one table."""
    found: list[dict] = []
    reported: list[tuple[float, str]] = []
    for orient in ("row", "col"):
        temps, ks = None, []
        for o, head, cells in _lines(table):
            if o != orient:
                continue
            if _is_temp(head) and temps is None:
                vals = [parse_number(c) for c in cells]
                if sum(v is not None for v in vals) >= 2:
                    temps = (head, vals)
            elif _is_k(head):
                vals = [parse_number(c) for c in cells]
                if sum(v is not None and v[0] > 0 for v in vals) >= 2:
                    ks.append((head, vals))
            elif _EA_HEAD.search(_clean(head)):
                for c in cells:
                    v = parse_number(c)
                    f = _unit_factor(head) or _unit_factor(c)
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
                v = parse_number(p)
                if v and v[0] > 0 and not abs(v[0] * f - R_GAS) < 0.01:  # "R = 8.314 J/mol(·K)" is the gas constant
                    out.append((v[0] * f, (m.group(0) + win[:u.end()]).strip()[:160]))
    return out


# ---------------------------------------------------------------- arithmetic
def _fit(x: list[float], y: list[float]) -> tuple[float, float | None]:
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((v - mx) ** 2 for v in x)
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
    out = {"ea": ea, "lo": lo, "hi": hi, "n": len(T), "T_K": TK}
    if unit == "C":
        out["ea_celsius_slip"] = -_fit([1 / t for t in T], y)[0] * R_GAS if all(t > 0 for t in T) else None
    return out


def _agrees(value: float, fit: dict, tol: float = 0.02) -> bool:
    return fit["lo"] <= value <= fit["hi"] or abs(value - fit["ea"]) <= tol * abs(fit["ea"])


def explain(value: float, fit: dict) -> list[tuple[str, str]]:
    """Which common slip would turn the recalculated Ea into the reported one (possible explanations only)."""
    out = []
    if _agrees(value / 1000, fit):
        out.append(("the reported number matches if its unit is J/mol rather than kJ/mol",
                    "заявленное число совпадает, если его единица — Дж/моль, а не кДж/моль"))
    if _agrees(value * 1000, fit):
        out.append(("the reported number matches if its unit is kJ/mol rather than J/mol",
                    "заявленное число совпадает, если его единица — кДж/моль, а не Дж/моль"))
    if _agrees(value * LN10, fit, 0.03):
        out.append(("it matches a fit of log10 k (instead of ln k) without the factor 2.303",
                    "оно совпадает с наклоном по lg k (вместо ln k) без множителя 2,303"))
    if fit["ea"] < 0 and _agrees(-value, fit):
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
    # activation energies printed in any table: a table of rate constants often has its Ea in the next table
    other_reported = [r for t in tables for g, sub in split_groups(t) for r in series_from_table(sub)[1]]
    any_series = False
    for ti, table in enumerate(tables, 1):
        series, table_reported = [], []
        for group, sub in split_groups(table):
            ser, rep_ = series_from_table(sub)
            for x in ser:
                x["group"] = group
            series += ser
            table_reported += rep_
        for s in series:
            any_series = True
            name = s["k_head"] + (f" ({s['group']})" if s.get("group") else "")
            label = f"Table {ti}: {name} at {len(s['T'])} temperatures"
            label_ru = f"Таблица {ti}: {name} при {len(s['T'])} температурах"
            if s["unit"] is None:
                chk.add(INFO, label, f"The temperature unit of '{s['t_head']}' could not be determined; Ea not recalculated.", MANUAL,
                        f"Не удалось определить единицу температуры в «{s['t_head']}»; Ea не пересчитывалась.", label_ru)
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
            if table_reported:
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
            if match:
                chk.add(PASS, label, calc_en + f" Agrees with the value reported {where_en}: {match[0][1]}.", CHECKED,
                        calc_ru + f" Совпадает со значением, заявленным {where_ru}: {match[0][1]}.", label_ru)
                continue
            vals = ", ".join(f"{_kj(r[0])}" for r in reported[:6])
            note_en = calc_en + f" Reported {where_en}: {vals} kJ/mol (as printed: {reported[0][1]}). None agrees with the recalculation."
            note_ru = calc_ru + f" Заявлено {where_ru}: {_ru(vals)} кДж/моль (как напечатано: {reported[0][1]}). Ни одно не совпадает с пересчётом."
            hints = {h for r in reported for h in explain(r[0], fit)}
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
