"""Letters swapped for look-alikes from another alphabet, and invisible characters, in a Russian text.

A known way to get past plagiarism checkers: Cyrillic "о", "а", "е", "р", "с" are replaced by Latin or Greek letters
that look the same, or zero-width characters are put inside words. The text reads normally, but a checker that
compares words no longer finds the copied ones. What is shown is the count and the words themselves: whether it was
done on purpose is for the teacher to ask. A few mixed words are usually typos made with the wrong keyboard layout.

`fold` puts the Cyrillic letters back, so that matching passages and the style estimate see the text as it reads.
"""
from __future__ import annotations

import re

# Latin and Greek letters that look like Cyrillic ones
_MAP = {
    "a": "а", "c": "с", "e": "е", "o": "о", "p": "р", "x": "х", "y": "у",
    "A": "А", "B": "В", "C": "С", "E": "Е", "H": "Н", "K": "К", "M": "М", "O": "О", "P": "Р", "T": "Т", "X": "Х",
    "\u03bf": "о", "\u03b1": "а", "\u03c1": "р", "\u03c7": "х", "\u03ba": "к",
    "\u039f": "О", "\u0391": "А", "\u0392": "В", "\u0395": "Е", "\u0397": "Н", "\u039a": "К", "\u039c": "М",
    "\u03a1": "Р", "\u03a4": "Т", "\u03a7": "Х",
}
_INVISIBLE = "\u200b\u200c\u200d\u2060\ufeff"   # zero-width characters
_INVIS_RX = re.compile(f"[{_INVISIBLE}]")
_DROP_RX = re.compile(f"[{_INVISIBLE}\u00ad]")    # a soft hyphen is common in PDFs: removed, not reported
_WORD = re.compile(r"[^\W\d_]+", re.U)
_CYR = re.compile(r"[а-яё]", re.I)
_ODD = re.compile("[" + "".join(_MAP) + "]")
_RUN = "[" + "".join(_MAP) + "]+"
MIN_WORDS = 10  # fewer mixed words are typos or layout slips as a rule (113 theses of 2016-2017: 1-9 in 12)


def _any(word: str) -> bool:
    """Any word of Cyrillic and look-alike letters: put back by `fold`, also when too short to be counted."""
    return bool(_ODD.search(word)) and bool(_CYR.search(word)) and all(c in _MAP or _CYR.match(c) for c in word)


def _mixed(word: str) -> bool:
    """A Russian word with a look-alike letter from another alphabet inside.

    Not counted: short words and abbreviations glued to Latin ones, which technical texts write on purpose or
    which come from a wrong layout ("оС" for °C, "CoA-синтетаза", "НАДН", "рН"): a word of four or more letters with
    at least two lowercase Cyrillic letters, and no run of two foreign letters with a capital at its edge.
    """
    if len(word) < 4 or not _ODD.search(word):
        return False
    if not all(c in _MAP or _CYR.match(c) for c in word):
        return False
    if sum(1 for c in word if _CYR.match(c) and c.islower()) < 2:
        return False
    for run in (re.match(_RUN, word), re.search(_RUN + "$", word)):
        if run and len(run.group()) >= 2 and any(c.isupper() for c in run.group()):
            return False
    return True


def fold(text: str) -> str:
    """The text with look-alike letters inside Cyrillic words put back to Cyrillic and invisible characters removed."""
    text = _DROP_RX.sub("", text)
    return _WORD.sub(lambda m: "".join(_MAP.get(c, c) for c in m.group()) if _any(m.group()) else m.group(), text)


def find(paragraphs: list[str]) -> dict:
    """Mixed words and invisible characters, with up to five examples of each as printed."""
    mixed: list[str] = []
    n_mixed = invisible = 0
    inv_examples: list[str] = []
    for par in paragraphs:
        k = len(_INVIS_RX.findall(par))
        if k:
            invisible += k
            for m in re.finditer(rf"\S*[{_INVISIBLE}]\S*", par):
                if len(inv_examples) < 5:
                    inv_examples.append(_INVIS_RX.sub("·", m.group()))
        for m in _WORD.finditer(_DROP_RX.sub("", par)):
            w = m.group()
            if _mixed(w):
                n_mixed += 1
                if len(mixed) < 5 and w not in mixed:
                    mixed.append(w)
    marked = [_mark(w) for w in mixed]
    return {"mixed_words": n_mixed, "mixed_examples": marked, "invisible": invisible,
            "invisible_examples": inv_examples, "notable": n_mixed >= MIN_WORDS or invisible >= MIN_WORDS}


def _mark(word: str) -> str:
    """The word with each foreign letter in square brackets: «пр[o]верка»."""
    return "".join(f"[{c}]" if c in _MAP else c for c in word)
