"""Russian text of a PDF whose font map is broken: every letter comes out shifted by the same number.

Such a file looks right on screen and in print, but its text layer reads "ȼȼȿȾȿɇɂȿ" instead of "ВВЕДЕНИЕ". It is a
fault of the program that made the PDF, not a trick of the author, and it is common: most of the theses of 2017-2021
fetched on 26.12.2026 from one university repository had it. Unrepaired, the check found no reference list and no
AI-use statement in them. The same rule is written in site/assets/teach.js (unshift); change both.
"""
from __future__ import annotations

import re

# added number, first and last (exclusive) code of the shifted А..я, least share of all letters. The last was found on
# 29.12.2026 in 83 of 144 articles of one Russian food journal; its files also hold correct Cyrillic, so the share is low
SHIFTS = ((0x1D6, 0x23A, 0x27A, 0.05), (0x3C, 0x3D4, 0x414, 0.05), (0x2C7, 0x149, 0x189, 0.01),
          (0x2C9, 0x147, 0x187, 0.01))   # the last two differ by two places: told apart by the last letters, "ю" and "я"
# the letters follow the order of glyphs in the font: Ё stands 14 places before А, ё right after я (seen in real files)
_CONTROL = {c: chr(c + 29) for c in (0x0B, 0x0C, *range(0x0F, 0x1F))}   # ( ) , - . / digits : ; come out as these
_EXTRA = {0x1D6: {0x22C: "Ё", 0x27A: "ё"}, 0x3C: {0x3C6: "Ё", 0x414: "ё"},
          0x2C7: _CONTROL, 0x2C9: _CONTROL}
_COMMON = set("оеаинтОЕАИНТ")
# in some files of the third kind only the rarer letters are shifted, inside words that are otherwise correct
_MIXED = re.compile("[А-яЁё][\u0147-\u0188]|[\u0147-\u0188][А-яЁё]")


def shift_map(text: str) -> dict[int, str] | None:
    """The table that puts the letters back, or None when the text is not shifted.

    Judged on the whole document: at least 200 letters, 20 different ones, and 5 % of all letters (1 % for the last
    two) in the shifted range; Czech or Turkish use only a few letters of it. After the repair the commonest Russian letters are as common as in Russian (a page of phonetic symbols is left alone).
    """
    letters = sum(c.isalpha() for c in text)
    for d, lo, hi, share in SHIFTS:
        # the second range overlaps real Cyrillic capitals: only its part outside the Cyrillic block is counted
        n = sum(lo <= ord(c) < min(hi, 0x400) for c in text)
        if n < 200 or n < share * letters or len({c for c in text if lo <= ord(c) < hi}) < 20:
            continue
        if d == 0x2C7 and sum(c in "\u0187\u0188" for c in text) < 0.01 * n:
            continue
        table = {c: chr(c + d) for c in range(lo, hi)}
        fixed = [table[ord(c)] for c in text if lo <= ord(c) < hi]
        if sum(c in _COMMON for c in fixed) > 0.35 * len(fixed) or d >= 0x2C7 and len(_MIXED.findall(text)) >= 100:
            return {**table, **_EXTRA[d]}
    return None


def unshift(text: str, table: dict[int, str] | None) -> str:
    """Words with a shifted letter are put back; correct Cyrillic words of the same file are left as they are."""
    if not table:
        return text
    if 0x149 in table:
        text = text.translate({c: v for c, v in table.items() if c < 0x20})
        # the range of "Š", "ő", "ş": a name with more plain Latin letters than shifted ones is left
        return re.sub(r"\S+", lambda m: m.group() if len(re.findall("[A-Za-z]", m.group()))
                      > sum(0x147 <= ord(c) < 0x189 for c in m.group()) else m.group().translate(table), text)
    if min(table) >= 0x400 or max(table) < 0x400:       # the shifted range holds no Cyrillic: letter by letter
        return text.translate(table)
    # U+03F6, the shifted "в", is not a letter in Unicode
    return re.sub(r"(?:[^\W\d_]|\u03f6)+", lambda m: m.group().translate(table)
                  if not any(0x416 <= ord(c) <= 0x44F for c in m.group()) else m.group(), text)
