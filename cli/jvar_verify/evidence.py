"""Checks on an AI review that do not depend on the model that wrote it.

  quotes          every passage the review quotes is looked up in the manuscript
  recalculations  every arithmetic check is written by the reviewer as an expression and evaluated here; the
                  reviewer's own arithmetic is never trusted
  consistency     the recommendation is compared with the issues and the checklist

None of this shows that a comment is right. It shows that the place exists and that the numbers are as stated.
"""
from __future__ import annotations

import ast
import math
import re
from decimal import Decimal, InvalidOperation

from . import lookalike

_DASH = str.maketrans({"–": "-", "—": "-", "−": "-", "‑": "-", "“": '"', "”": '"', "„": '"', "«": '"', "»": '"',
                       "’": "'", "‘": "'", "×": "x", "·": "*", "⋅": "*", " ": " ", " ": " ", " ": " "})


def _norm(s: str) -> str:
    s = lookalike.fold(s).translate(_DASH).lower()
    # markdown marks go on both sides alike; a lone "*" in CIELAB names (a*, ΔE*) was dropped
    # in the text before a full stop but kept at the end of a quote (18.12.2026)
    s = re.sub(r"[*_`]", "", s)
    return re.sub(r"[\s|]+", "", s).replace('"', "").replace("'", "")


def quote_found(quote: str, text: str) -> bool | None:
    """True / False; None when there is nothing to look up. "…" joins pieces that must follow one another."""
    parts = [p for p in (_norm(x).strip(".,;:") for x in re.split(r"…|\.{3}|\[\.\.\.\]", quote)) if p]
    if not parts:
        return None
    hay, pos = _norm(text), 0
    for p in parts:
        i = hay.find(p, pos)
        if i < 0:
            return False
        pos = i + len(p)
    return True


# ---------------------------------------------------------------- arithmetic
_FUNCS = {"exp": math.exp, "ln": math.log, "log10": math.log10, "sqrt": math.sqrt, "abs": abs}
_NAMES = {"pi": math.pi, "e": math.e}
_OPS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b,
        ast.Div: lambda a, b: a / b, ast.Pow: lambda a, b: _pow(a, b)}


def _pow(a: float, b: float) -> float:
    if abs(b) > 1000:
        raise ValueError("exponent too large")
    return float(a) ** float(b)


def evaluate(expression: str) -> float:
    """Value of an arithmetic expression: numbers, + - * / ** ( ), exp, ln, log10, sqrt, abs, pi, e. Nothing else runs."""
    if len(expression) > 4000:
        raise ValueError("expression too long")

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return float(n.value)
        if isinstance(n, ast.Name) and n.id in _NAMES:
            return _NAMES[n.id]
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            v = ev(n.operand)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS and len(n.args) == 1 and not n.keywords:
            return float(_FUNCS[n.func.id](ev(n.args[0])))
        raise ValueError("not plain arithmetic")

    try:
        v = ev(ast.parse(expression.strip(), mode="eval"))
        v = float(v)
    except (SyntaxError, ZeroDivisionError, OverflowError, TypeError, RecursionError, MemoryError) as err:
        raise ValueError(str(err) or type(err).__name__) from None
    if not math.isfinite(v):
        raise ValueError("no finite value")
    return v


_NUM = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)?(?:[eE][+-]?\d+)?")


def printed(s: str) -> Decimal | None:
    """The number as printed: "0.90", "0,90", "−12", "1.2e-3", "1 250"."""
    t = s.translate(_DASH).strip()
    t = re.sub(r"(?<=\d)[ ](?=\d{3}\b)", "", t).replace(",", ".")
    try:
        d = Decimal(t)
    except InvalidOperation:
        return None
    return d if d.is_finite() else None


def agrees(value: float, reported: Decimal, spread: float = 0.0) -> bool:
    """The value rounds or truncates to the printed number (one unit of its last digit), give or take how far it can
    move because the numbers in the expression are themselves rounded (spread, see rounding_spread)."""
    unit = Decimal(1).scaleb(reported.as_tuple().exponent)
    return abs(Decimal(repr(value)) - reported) <= unit + Decimal(repr(spread))


def rounding_spread(expression: str) -> float:
    """How far the result can move when every number written with decimals in the expression is off by half a unit
    of its last digit, as a printed table value is (first-order sum over the numbers; whole numbers are taken as exact).
    A slope from table values printed to 0.01 cannot be checked to 0.0001."""
    tree = ast.parse(expression.strip(), mode="eval")
    consts = [n for n in ast.walk(tree) if isinstance(n, ast.Constant) and type(n.value) is float]
    if not consts or len(consts) > 200:
        return 0.0
    src = expression.strip()
    base = evaluate(src)
    total = 0.0
    for n in consts:
        text = ast.get_source_segment(src, n) or repr(n.value)
        d = printed(text)
        if d is None:
            continue
        half = float(Decimal(1).scaleb(d.as_tuple().exponent)) / 2
        old = n.value
        try:
            n.value = old + half
            up = evaluate(ast.unparse(tree))
        except ValueError:
            up = base
        finally:
            n.value = old
        total += abs(up - base)
    return total


def _numbers(text: str) -> set[Decimal]:
    out = set()
    for m in _NUM.finditer(text.translate(_DASH)):
        d = printed(m.group())
        if d is not None:
            out.add(d.normalize())
    return out


def recalculate(row: dict, text: str) -> dict:
    """{"result": match | differs | unusable, "value", "not_in_text": [numbers], "why"} for one recalculation."""
    rep = printed(row["reported"])
    if rep is None:
        return {"result": "unusable", "why": "the reported value is not a single number"}
    try:
        v = evaluate(row["expression"])
    except ValueError as err:
        return {"result": "unusable", "why": f"the expression cannot be evaluated ({err})"}
    have = _numbers(text)
    # whole numbers up to 100, powers of ten and the usual constants are conversions, not data of the paper
    const = {Decimal(x).normalize() for x in ("1000", "10000", "100000", "1000000", "60", "3600", "86400", "8.314", "8.3145",
                                              "8.314462618", "273", "273.15", "298.15", "0.5", "0.05", "0.01", "0.001", "365")}

    def known(d: Decimal) -> bool:
        if d == d.to_integral_value() and d <= 100:
            return True
        # °C written in kelvin, and a change of unit by a power of ten (52.9 kJ -> 52900 J)
        forms = [d, abs(d - Decimal("273.15")), abs(d - 273)] + [d.scaleb(k) for k in (-6, -3, 3, 6)]
        return any(x.normalize() in const | have for x in forms)

    used = []
    for m in _NUM.finditer(row["expression"]):
        d = printed(m.group())
        if d is not None and not known(d):
            used.append(m.group())
    if rep.normalize() not in have and abs(rep).normalize() not in have:
        used.append(row["reported"].strip())
    try:
        spread = rounding_spread(row["expression"])
    except (ValueError, SyntaxError):
        spread = 0.0
    return {"result": "match" if agrees(v, rep, spread) else "differs", "value": v, "not_in_text": used,
            "spread": spread}


def fmt(v: float) -> str:
    return f"{v:.4g}"


def consistency(data: dict) -> list[tuple[str, str]]:
    """Contradictions inside a review, as (English, Russian)."""
    rec, out = data["recommendation"], []
    bad = [r["item"] for r in data["checklist"] if r["verdict"] == "does_not_meet"]
    if rec in ("accept", "minor_revision"):
        if data["major_issues"]:
            out.append((f"recommends {rec.replace('_', ' ')} but lists {len(data['major_issues'])} major issue(s)",
                        f"рекомендует «{rec.replace('_', ' ')}», но серьёзных замечаний: {len(data['major_issues'])}"))
        if bad:
            out.append((f"recommends {rec.replace('_', ' ')} but marks as not met: {', '.join(bad)}",
                        f"рекомендует «{rec.replace('_', ' ')}», но не выполнены пункты: {', '.join(bad)}"))
    elif not data["major_issues"]:
        out.append((f"recommends {rec.replace('_', ' ')} without a single major issue",
                    f"рекомендует «{rec.replace('_', ' ')}», но серьёзных замечаний нет"))
    return out
