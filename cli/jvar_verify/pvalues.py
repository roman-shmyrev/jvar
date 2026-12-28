"""p-values recalculated from the reported test statistics (the method of statcheck, Nuijten et al. 2016).

What it does:
  1. finds complete results in the text: t(df) = x, F(df1, df2) = x, χ²(df) = x, r(df) = x or z = x,
     followed by p = / < / > a number (English or Russian notation, decimal point or comma);
  2. recalculates p from the statistic and its degrees of freedom (two-tailed for t, r and z, upper tail
     for F and χ²); the statistic is taken with the rounding of its printed digits, so p is a range;
  3. compares the range with the reported p, also taken with its rounding;
  4. flags a decision change when the reported and the recalculated p lie on different sides of 0.05.

What it does not do: judge whether the test suits the data, check means, standard deviations or letters of
significance, undo an adjustment for multiple comparisons (a p that may be adjusted goes to manual check), or
read results that give no statistic or no degrees of freedom. A result it cannot read is
left out, never counted as correct. A disagreement is a reason to look, not proof of an error: one of the
three numbers may be mistyped, or the test may differ from the one named.

The distributions are computed here (regularised incomplete beta and gamma functions), with no extra package.
"""
from __future__ import annotations

import math
import re

from .model import CHECKED, INFO, MANUAL, PASS, WARN, Check

ALPHA = 0.05

# ---------------------------------------------------------------- distributions
_EPS, _TINY, _ITMAX = 1e-15, 1e-300, 1000


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for the incomplete beta function (modified Lentz)."""
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > _TINY else _TINY)
    h = d
    for m in range(1, _ITMAX + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > _TINY else _TINY)
        c = 1.0 + aa / c
        c = c if abs(c) > _TINY else _TINY
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > _TINY else _TINY)
        c = 1.0 + aa / c
        c = c if abs(c) > _TINY else _TINY
        de = d * c
        h *= de
        if abs(de - 1.0) < _EPS:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    """Regularised incomplete beta function I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    if x < (a + 1.0) / (a + b + 2.0):
        return math.exp(lbt) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lbt) * _betacf(b, a, 1.0 - x) / b


def gammaincc(a: float, x: float) -> float:
    """Regularised upper incomplete gamma function Q(a, x)."""
    if x <= 0.0:
        return 1.0
    lead = -x + a * math.log(x) - math.lgamma(a)
    if x < a + 1.0:  # series for P, then Q = 1 - P
        ap, s, delta = a, 1.0 / a, 1.0 / a
        for _ in range(_ITMAX):
            ap += 1.0
            delta *= x / ap
            s += delta
            if abs(delta) < abs(s) * _EPS:
                break
        return max(0.0, 1.0 - s * math.exp(lead))
    b = x + 1.0 - a  # continued fraction for Q
    c, d = 1.0 / _TINY, 1.0 / b
    h = d
    for i in range(1, _ITMAX + 1):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        d = 1.0 / (d if abs(d) > _TINY else _TINY)
        c = b + an / c
        c = c if abs(c) > _TINY else _TINY
        de = d * c
        h *= de
        if abs(de - 1.0) < _EPS:
            break
    return math.exp(lead) * h


def p_value(test: str, value: float, df1: float | None = None, df2: float | None = None) -> float | None:
    """Two-tailed p for t, r and z; upper-tail p for F and χ². None when the input is out of range."""
    v = abs(value)
    if test == "t":
        return betainc(df1 / 2.0, 0.5, df1 / (df1 + v * v)) if df1 and df1 > 0 else None
    if test == "r":
        if not df1 or df1 <= 0 or v >= 1.0:
            return None
        t = v * math.sqrt(df1 / (1.0 - v * v))
        return betainc(df1 / 2.0, 0.5, df1 / (df1 + t * t))
    if test == "z":
        return math.erfc(v / math.sqrt(2.0))
    if test == "F":
        if not df1 or not df2 or df1 <= 0 or df2 <= 0 or value < 0:
            return None
        return betainc(df2 / 2.0, df1 / 2.0, df2 / (df2 + df1 * value))
    if test == "chi2":
        return gammaincc(df1 / 2.0, value / 2.0) if df1 and df1 > 0 and value >= 0 else None
    return None


# ---------------------------------------------------------------- finding results in the text
_SPACES = str.maketrans({" ": " ", " ": " ", " ": " ", " ": " ", "−": "-", "–": "-", "—": "-",
                         "⁻": "-", "⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4", "⁵": "5", "⁶": "6",
                         "⁷": "7", "⁸": "8", "⁹": "9", "р": "p", "Р": "P", "≦": "≤", "≧": "≥"})
_DF = r"\d+(?:\.\d+)?"
_NUMS = r"[-+]?\s*\d*[.,]?\d+"
_PNUM = r"\d*[.,]?\d+(?:\s*[×x·*]\s*10\s*\^?\s*\(?-\s*\d+\)?|[eE]-\d+)?"
_RESULT = re.compile(
    r"(?<![A-Za-z0-9])(?P<test>t|F|r|z|Z|χ\s*\^?2|[Cc]hi[- ]?squared?|[Cc]hi\s*\^?2|X\s*\^?2)"
    rf"\s*(?:[(\[]\s*(?:d\.?f\.?\s*=\s*)?(?P<df1>{_DF})\s*(?:[,;/]\s*(?P<df2>{_DF}))?\s*(?:[,;]\s*[Nn]\s*=\s*\d+)?\s*[)\]]"
    rf"|(?<=F)\s*_?\s*(?P<df1s>\d+)\s*,\s*(?P<df2s>\d+)(?=\s*=))?"  # F(2, 12), F[2, 12], F(2/12), F 2, 12 (subscript lost)
    rf"\s*(?P<rel>=|<|>)\s*(?P<val>{_NUMS})"
    r"\s*[,;:]?\s*\(?\s*(?P<p>[pP])(?:\s*-?\s*value)?\s*(?P<prel><=|>=|=|<|>|≤|≥)"
    rf"\s*(?P<pval>{_PNUM})"
    r"(?![.,]?\d|\s*(?:[GMk]?Pa|bar|atm|mbar|mm|cm|m\b|%|°))"  # p as pressure or a length is not a p-value
)
_ONE_TAILED = re.compile(r"one[- ]tailed|one[- ]sided|односторонн", re.I)
# corrections that change the degrees of freedom; the printed df may be the uncorrected ones
_DF_CORRECTION = re.compile(r"Welch|Brown[- –]Forsythe|Greenhouse|Huynh|Satterthwaite|Kenward|Уэлч|Гринхаус", re.I)


def _num(s: str) -> tuple[float, float] | None:
    """Value and the half-unit of its last printed digit; '.03' and '0,03' are read as 0.03."""
    s = re.sub(r"\s+", "", s).replace(",", ".")
    m = re.fullmatch(r"([-+]?)(\d*)\.?(\d*)(?:[×x·*]10\^?\(?(-\d+)\)?|[eE](-\d+))?", s)
    if not m or not (m.group(2) or m.group(3)):
        return None
    mant = float(f"{m.group(2) or '0'}.{m.group(3) or '0'}")
    exp = int(m.group(4) or m.group(5) or 0)
    half = 0.5 * 10 ** (exp - len(m.group(3)))
    return (-1 if m.group(1) == "-" else 1) * mant * 10 ** exp, half


# notations rewritten to the usual form before reading, keeping the length so positions stay the same:
# "χ(1)2 = 19.4" (degrees of freedom written before the superscript 2) and "t = 3.24, df = 6, p = .02" (df given apart)
_CHI_DF_FIRST = re.compile(r"χ(\s*)([(\[][^()\[\]]{1,20}[)\]])(\s*\^?2)(?!\d)")
_DF_APART = re.compile(r"(?<![A-Za-z0-9])(t|r|χ\s*\^?2|[Cc]hi[- ]?squared?)(\s*=\s*[-+]?\s*\d*[.,]?\d+\s*[,;]\s*)"
                       r"(d\.?\s?f\.?\s*=\s*(\d+(?:\.\d+)?))(\s*[,;])")


# a sample-size formula: "95% confidence, z = 1.96, p = 0.5" gives the critical value and an expected proportion
_SAMPLE_SIZE = re.compile(r"sample\s+size|margin\s+of\s+error|confidence\s+(?:level|interval)|expected\s+proportion|"
                          r"prevalence|объ[её]м\w*\s+выборк|доверительн|погрешност", re.I)


# p adjusted for multiple comparisons is printed next to an unadjusted statistic: the pair need not agree
_ADJUSTED = re.compile(r"bonferroni|\bholm\b|tukey|\bdunn\b|\bdunn[’']s|dunnett|[sš]id[aá]k|scheff[eé]|games[-–—\s]+howell|hochberg|benjamini|"
                       r"newman[-–—\s]+keuls|false\s+discovery|multiple\s+(?:comparison|testing)|post[-–—\s]?hoc|"
                       r"множественн\w+\s+сравнен|апостериорн|бонферрони|тьюки|холма", re.I)
# an adjustment raises p, by at most about the number of comparisons; Holm leaves the last one as it is
_ADJUST_RANGE = (1.5, 100.0)
_PERMUTATION = re.compile(r"permanova|permutation|\badonis\b|\banosim\b|перестановочн", re.I)


def _pad(new: str, old: str) -> str:
    return new + " " * (len(old) - len(new))


def _normalise(s: str) -> str:
    s = _CHI_DF_FIRST.sub(lambda m: _pad("χ2" + m.group(2), m.group(0)), s)
    return _DF_APART.sub(lambda m: _pad(f"{m.group(1)}({m.group(4)}){m.group(2)}", m.group(0)), s)


def find_results(text: str) -> list[dict]:
    """Complete results (statistic, degrees of freedom where the test needs them, p) in the order they appear."""
    orig = (text or "").translate(_SPACES)
    s = _normalise(orig)
    out, seen = [], set()
    for m in _RESULT.finditer(s):
        raw = m.group("test")
        test = {"t": "t", "F": "F", "r": "r", "z": "z", "Z": "z"}.get(raw, "chi2")
        d1, d2 = m.group("df1") or m.group("df1s"), m.group("df2") or m.group("df2s")
        df1 = float(d1) if d1 else None
        df2 = float(d2) if d2 else None
        if test in ("t", "r", "chi2") and (df1 is None or df2 is not None):
            continue
        if test == "F" and (df1 is None or df2 is None):
            continue
        if test == "z" and df1 is not None:
            continue
        if m.group("rel") != "=":  # "t < 1" gives no value to recalculate from
            continue
        if test == "z" and _SAMPLE_SIZE.search(s[max(0, m.start() - 250):m.start()]):
            continue
        val, p = _num(m.group("val")), _num(m.group("pval"))
        if val is None or p is None or p[0] > 1:
            continue
        prel = {"<=": "≤", ">=": "≥"}.get(m.group("prel"), m.group("prel"))
        shown = re.sub(r"\s+", " ", orig[m.start():m.end()]).strip()  # as printed
        if shown.count("(") > shown.count(")"):
            shown += ")"
        key = re.sub(r"\s+", "", m.group(0))
        if key in seen:
            continue
        seen.add(key)
        out.append({"test": test, "df1": df1, "df2": df2, "value": val[0], "half": val[1],
                    "prel": prel, "p": p[0], "p_half": p[1], "shown": shown, "at": m.start()})
    return out


# ---------------------------------------------------------------- comparison
def _range(r: dict, one_tailed: bool = False) -> tuple[float, float]:
    """Recalculated p for the statistic at both ends of its rounding interval."""
    v, h = abs(r["value"]), r["half"]
    ends = [max(v - h, 0.0), v + h]
    if r["test"] == "r":
        ends = [min(e, 0.999999) for e in ends]
    ps = [p_value(r["test"], e if r["test"] not in ("F", "chi2") else e, r["df1"], r["df2"]) for e in ends]
    ps = [p for p in ps if p is not None]
    if one_tailed:
        ps = [p / 2 for p in ps]
    return min(ps), max(ps)


def agrees(r: dict, lo: float, hi: float) -> bool:
    p, h, rel = r["p"], r["p_half"], r["prel"]
    if rel == "=":
        if p == 0:  # "p = 0.000" is read as p < 0.0005
            return lo <= h
        return lo <= p + h and hi >= p - h
    if rel in ("<", "≤"):
        return lo <= (p if p > 0 else h)  # "p < 0.00" is read as p < 0.005
    return hi >= p  # ">", "≥"


def _reported_sig(r: dict) -> bool | None:
    p, rel = r["p"], r["prel"]
    if rel == "=":
        return None if p == ALPHA else p < ALPHA
    if rel in ("<", "≤"):
        return True if p <= ALPHA else None
    return False if p >= ALPHA else None


def _computed_sig(lo: float, hi: float) -> bool | None:
    if hi < ALPHA:
        return True
    if lo > ALPHA:
        return False
    return None


def _fmt(p: float) -> str:
    if p >= 0.001:
        return f"{p:.3f}"
    if p >= 1e-4:
        return f"{p:.4f}"
    return f"{p:.1e}".replace("e-0", "e-")


def _ru(s: str) -> str:
    return re.sub(r"(\d)\.(\d)", r"\1,\2", s)


def _rng(lo: float, hi: float) -> str:
    a, b = _fmt(lo), _fmt(hi)
    return a if a == b else f"{a}–{b}"


_TAIL = {"t": ("two-tailed", "двусторонний"), "r": ("two-tailed", "двусторонний"), "z": ("two-tailed", "двусторонний"),
         "F": ("upper tail", "правый хвост"), "chi2": ("upper tail", "правый хвост")}


def check(text: str) -> Check | None:
    """None when the text gives no complete result (statistic, degrees of freedom and p)."""
    results = find_results(text)
    if not results:
        return None
    flat = (text or "").translate(_SPACES)
    states_one_tailed = bool(_ONE_TAILED.search(flat))
    chk = Check("pvalues", "p-values recalculated from the reported test statistics")
    decisions = 0
    names_adjustment = bool(_ADJUSTED.search(flat))
    for r in results:
        if r["test"] == "F" and r["half"] == 0.5 and r["value"] > r["df2"] and r["df2"] % 1:
            # "F(2, 2.985) = 59": a whole-number F above a fractional second df; the two are probably in each other's place
            chk.add(INFO, r["shown"], "The value of F and the second degrees of freedom look as if they were printed in each other's place; "
                    "not recalculated, check by hand.", MANUAL,
                    "Значение F и вторые степени свободы, похоже, напечатаны одно на месте другого; не пересчитано, проверьте вручную.")
            continue
        lo, hi = _range(r)
        tail_en, tail_ru = _TAIL[r["test"]]
        calc_en = f"Recalculated p ({tail_en}, with the rounding of the printed statistic): {_rng(lo, hi)}."
        calc_ru = f"Пересчитанное p ({tail_ru}, с учётом округления напечатанной статистики): {_ru(_rng(lo, hi))}."
        if r["p"] == 0 and r["prel"] in ("=", "<", "≤"):
            calc_en += " p = 0 is not possible; read as p < " + _fmt(r["p_half"]) + "."
            calc_ru += " p = 0 невозможно; читается как p < " + _ru(_fmt(r["p_half"])) + "."
        if agrees(r, lo, hi):
            chk.add(PASS, r["shown"], calc_en + " Agrees with the reported p.", CHECKED,
                    calc_ru + " Совпадает с заявленным p.")
            continue
        one = r["test"] in ("t", "r", "z") and agrees(r, *_range(r, one_tailed=True))
        near = flat[max(0, r["at"] - 300):r["at"] + len(r["shown"]) + 100]
        if r["test"] in ("t", "F") and _DF_CORRECTION.search(near):
            chk.add(INFO, r["shown"], calc_en + " Does not agree with the reported p as printed, but a correction that changes the degrees "
                    "of freedom (Welch, Greenhouse–Geisser and the like) is named next to the result; check it by hand.", MANUAL,
                    calc_ru + " С напечатанным p не совпадает, но рядом с результатом названа поправка, меняющая степени свободы "
                    "(Уэлча, Гринхауса–Гейссера и т. п.); проверьте вручную.")
            continue
        if _PERMUTATION.search(near):
            chk.add(INFO, r["shown"], calc_en + " Does not agree with the reported p, but a permutation test is named next to the result: its p "
                    "is not taken from the F distribution. Check by hand.", MANUAL,
                    calc_ru + " С заявленным p не совпадает, но рядом с результатом назван перестановочный тест: его p берётся не из "
                    "распределения F. Проверьте вручную.")
            continue
        if (names_adjustment and r["test"] in ("t", "z", "r", "chi2") and r["prel"] == "=" and lo > 0
                and (r["p"] >= _ADJUST_RANGE[0] * hi or r["p"] >= 1) and (r["p"] <= _ADJUST_RANGE[1] * lo)):
            times = r["p"] / ((lo + hi) / 2)
            shown_times = f"{times:.1f}" if times < 10 else f"{times:.0f}"
            capped = " (or more: an adjusted p stops at 1)" if r["p"] >= 1 else ""
            capped_ru = " (или больше: p с поправкой не бывает выше 1)" if r["p"] >= 1 else ""
            chk.add(INFO, r["shown"], calc_en + f" The reported p is {shown_times} times larger{capped}. The text names post hoc tests or an "
                    "adjustment for multiple comparisons, which raises p and leaves the statistic as it is. Check by hand whether this "
                    "p is adjusted.", MANUAL,
                    calc_ru + f" Заявленное p больше в {_ru(shown_times)} раза{capped_ru}. В тексте названы апостериорные сравнения или "
                    "поправка на множественные сравнения: она увеличивает p, а статистику не меняет. Проверьте вручную, с поправкой ли это p.")
            continue
        if one and _ONE_TAILED.search(flat[max(0, r["at"] - 200):r["at"] + len(r["shown"]) + 60]):
            chk.add(PASS, r["shown"], calc_en + " Agrees with the reported p for a one-tailed test, which is stated next to the result.",
                    CHECKED, calc_ru + " Совпадает с заявленным p для одностороннего критерия, указанного рядом с результатом.")
            continue
        if one and states_one_tailed:
            chk.add(INFO, r["shown"], calc_en + " Agrees with the reported p only for a one-tailed test. The text mentions one-tailed "
                    "tests elsewhere; confirm that this result is one of them.", MANUAL,
                    calc_ru + " Совпадает с заявленным p только для одностороннего критерия. Односторонние критерии упомянуты в другом "
                    "месте текста; уточните, относится ли это к данному результату.")
            continue
        note_en, note_ru = calc_en + " Does not agree with the reported p.", calc_ru + " Не совпадает с заявленным p."
        rs, cs = _reported_sig(r), _computed_sig(lo, hi)
        if rs is not None and cs is not None and rs != cs:
            decisions += 1
            note_en += (" The conclusion changes at α = 0.05: the reported p says "
                        + ("significant" if rs else "not significant") + ", the recalculation says "
                        + ("significant." if cs else "not significant."))
            note_ru += (" Меняется вывод при α = 0,05: по заявленному p результат "
                        + ("значим" if rs else "не значим") + ", по пересчёту — " + ("значим." if cs else "не значим."))
        if one:
            note_en += " It would agree for a one-tailed test, which the text does not mention."
            note_ru += " Совпало бы для одностороннего критерия, но в тексте он не упомянут."
        elif r["prel"] == "=" and r["p"] > 0 and r["p"] < hi and lo < r["p"] + 2 * r["p_half"]:
            # "p = 0.75" for a recalculated 0.757: the digits after the last printed one were cut off, not rounded
            shown_p = f"{r['p']:.{max(0, round(-math.log10(2 * r['p_half'])))}f}"
            note_en += (" It agrees if the reported p was cut off after its last digit instead of rounded"
                        f" ({_fmt(lo)} printed as {shown_p}); rounding is the convention.")
            note_ru += (" Совпало бы, если заявленное p не округлено, а обрезано после последней цифры"
                        f" ({_ru(_fmt(lo))} напечатано как {_ru(shown_p)}); принято округлять.")
        elif r["prel"] == "=" and r["p"] > 0 and min(abs(r["p"] - lo), abs(r["p"] - hi)) <= 0.1 * r["p"]:
            note_en += " The difference is small (within 10% of the reported p); a slip in the last digit is the likely cause."
            note_ru += " Расхождение небольшое (в пределах 10 % от заявленного p); вероятнее всего, это ошибка в последней цифре."
        note_en += " Check the statistic, the degrees of freedom and p: one may be mistyped, or the test may differ from the one named."
        note_ru += " Проверьте статистику, степени свободы и p: одно из чисел может быть опечаткой или критерий может отличаться от названного."
        chk.add(WARN, r["shown"], note_en, CHECKED, note_ru)
    n_ok = sum(i.status == PASS for i in chk.items)
    n_bad = sum(i.status == WARN for i in chk.items)
    n_info = len(chk.items) - n_ok - n_bad
    chk.summary = (f"{len(chk.items)} results recalculated: {n_ok} agree, {n_bad} do not agree"
                   + (f" ({decisions} with a changed conclusion)" if decisions else "")
                   + (f", {n_info} to confirm by hand" if n_info else ""))
    chk.summary_ru = (f"пересчитано результатов: {len(chk.items)}; совпадает: {n_ok}, не совпадает: {n_bad}"
                      + (f" (из них с изменением вывода: {decisions})" if decisions else "")
                      + (f", уточнить вручную: {n_info}" if n_info else ""))
    return chk.settle()
