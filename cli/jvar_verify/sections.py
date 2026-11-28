"""Detect manuscript sections from short heading-like paragraphs."""
from __future__ import annotations

import re

HEADINGS = {
    "abstract": r"abstract|summary|аннотация",
    "keywords": r"key ?words?|ключевые слова",
    "abbreviations": r"abbreviations|сокращения",
    "highlights": r"highlights",
    "introduction": r"introduction|background|введение",
    "methods": r"(materials? and )?methods?|methodology|материалы и методы|методы",
    "results": r"results?( and discussion)?|результаты( и обсуждение)?",
    "discussion": r"discussion|обсуждение",
    "conclusion": r"conclusions?|заключение|выводы",
    "references": r"references|bibliography|literature cited|литература|список литературы",
    "declarations": r"declarations?",
    "data": r"(availability of data( and materials?)?|data availability( statement)?)",
    "ai_use": r"(use of (generative )?ai.*|ai (use|disclosure).*|.*generative ai.*|"
              r"декларация об использовании искусственного интеллекта)",
    "funding": r"funding|финансирование",
    "competing": r"(conflicts? of interest.*|competing interests?.*|конфликт интересов)",
    "acknowledgements": r"acknowledge?ments?|благодарности",
    "tables": r"tables?|figure captions",
}

_COMPILED = {k: re.compile(rf"^\s*(\d+(\.\d+)*\.?\s*)?({v})\s*[:.]?\s*$", re.I) for k, v in HEADINGS.items()}


def classify(par: str) -> str | None:
    """Return the section key if the paragraph looks like a heading."""
    if len(par) > 120 or len(par.split()) > 12:
        return None
    for key, rx in _COMPILED.items():
        if rx.match(par):
            return key
    return None


def split(paragraphs: list[str]) -> dict[str, list[str]]:
    """Map section key -> paragraphs (first occurrence wins; 'front' = before first heading)."""
    out: dict[str, list[str]] = {"front": []}
    cur = "front"
    for par in paragraphs:
        key = classify(par)
        # inline "Keywords: a; b" or "Abstract. text" forms
        m = re.match(r"^\s*(abstract|key ?words?|abbreviations)\s*[:.]?\s+(.+)$", par, re.I)
        if m and (len(par) > 40 or ":" in par):
            k = {"abs": "abstract", "key": "keywords"}.get(m.group(1).lower()[:3], "abbreviations")
            out.setdefault(k, []).append(m.group(2))
            cur = k
            continue
        if key:
            cur = key
            out.setdefault(cur, [])
            continue
        # tables/figures captions end the reference list
        if cur == "references" and re.match(r"^(table|fig\.?|figure)\s+\d", par, re.I):
            cur = "tables"
            out.setdefault(cur, [])
        out.setdefault(cur, []).append(par)
    return out
