"""The same word spelled two ways in one Russian text: "оранжерея" in one place, "оранжирея" in another.

Misspellings put into a text on purpose are a known way past checkers: a matching phrase with a wrong letter is no
longer the same phrase, and a text full of small slips is taken for a person's. Such slips look alike: an unstressed
vowel swapped for the one it sounds like (о-а, е-и, е-я, и-я) or a soft sign after ш, ж, ч, щ ("карандашь"), in a
text that is otherwise clean, while the same word is spelled right elsewhere in the work.

No dictionary is used: a form counts only when the right spelling of the same word is in the work too (the same form,
or a form of the same stem). So a misspelled word that occurs once and nowhere else is not found; what is found is
what a reader of the work could check. The last three letters of a word are left alone, because there the vowels
change with the grammar ("свойства" and "свойство", "выполнять" and "выполнить").

What is shown is the number of such words and the pairs themselves. Some people simply spell badly; whether it was
done on purpose is for the teacher to ask.
"""
from __future__ import annotations

import re
from collections import Counter

from .lookalike import fold

_WORD = re.compile(r"(?<![\w-])[а-яё]+(?![\w-])", re.I)
_SWAP = {"а": "о", "о": "а", "е": "ия", "и": "ея", "я": "еи"}
_HUSH = "жшчщ"
MIN_LEN = 7          # shorter words differing by a vowel are too often two words ("данных" and "донных")
STEM_MIN = 7         # forms of the same stem are compared when the stem has this many letters
KEEP_END = 3         # letters at the end that grammar changes
STEM_CUT = 2         # a form of the same word: the same letters but the last two
RARE = 2             # a spelling seen this often or less can be the slip
MIN_PAIRS = 6        # pairs in one work before it is pointed out (see ERRORS)

# detector/misspell_eval.py, report_misspell.json: 205 Russian theses of 2016-2017 by people (data/student and
# student_other, 7,500 words on average), and the same theses with a sound-alike vowel swapped inside random words of
# 7 or more letters
ERRORS = {
    "human_works_with_any": 0.376,       # 77 of 205 theses by people have at least one such pair (mostly terms)
    "human_works_notable": 0.005,        # 1 of 205 has 6 or more; the most was 6
    # misspelled words per thesis: share of them found (the right spelling must be in the work), works pointed out
    "misspelled_68": {"found": 0.48, "works": 0.985},
    "misspelled_34": {"found": 0.66, "works": 0.98},
    "misspelled_17": {"found": 0.72, "works": 0.83},
    "misspelled_9": {"found": 0.73, "works": 0.55},
    # neither the style estimate (30 AI texts of set G: 91 % before, 91-92 % with about one word in 44 misspelled)
    # nor matching (copies found 99 / 98 / 95 % with about one word in 44 / 11 / 7 misspelled) is thrown off
}


def _words(paragraphs: list[str]) -> list[tuple[int, str]]:
    out = []
    for i, p in enumerate(paragraphs):
        for m in _WORD.finditer(fold(p)):
            out.append((i, m.group().lower().replace("ё", "е")))
    return out


def _variants(w: str):
    """Spellings one sound-alike vowel or one soft sign away: (variant, position changed).
    The reflexive "-ся", "-сь" is not counted in the end the grammar changes ("относится" and "относятся")."""
    core = len(w) - 2 if w.endswith(("ся", "сь")) else len(w)
    for i in range(1, core - KEEP_END):
        for c in _SWAP.get(w[i], ""):
            yield w[:i] + c + w[i + 1:], i
    if w.endswith("ь") and len(w) > 2 and w[-2] in _HUSH:
        yield w[:-1], len(w) - 1


def find(paragraphs: list[str]) -> dict:
    """Words spelled two ways in the text: count, and pairs (as written, the right spelling, paragraph, times).
    "unclear": both spellings occur equally often, so which one is the slip is not known."""
    words = _words(paragraphs)
    count = Counter(w for _, w in words)
    stems: Counter = Counter()
    for w, k in count.items():
        if len(w) >= STEM_MIN + STEM_CUT:
            stems[w[:-STEM_CUT]] += k
    first = {}
    for i, w in words:
        first.setdefault(w, i)
    pairs, seen = [], set()
    for w, k in count.items():
        if k > RARE or len(w) < MIN_LEN:
            continue
        own_stem = stems.get(w[:-STEM_CUT], 0) if len(w) >= STEM_MIN + STEM_CUT else k
        if own_stem > RARE:
            continue   # the stem is common as written: a word of its own, not a slip
        own = max(k, own_stem)   # the other spelling must be at least as common as this one, in all its forms
        best = None
        for v, _ in _variants(w):
            got = count.get(v, 0)
            if not got and len(v) >= STEM_MIN + STEM_CUT:
                got = stems.get(v[:-STEM_CUT], 0)
                if got:
                    v = max((f for f in count if f[:-STEM_CUT] == v[:-STEM_CUT] and len(f) == len(v)),
                            key=count.get, default=v)
            if got >= own and (best is None or got > best[1]):
                best = (v, got)
        if best and not (best[1] == own and (best[0], w) in seen):
            seen.add((w, best[0]))
            pairs.append({"written": w, "right": best[0], "times": k, "right_times": best[1], "paragraph": first[w],
                          "unclear": best[1] == own})
    pairs.sort(key=lambda p: p["paragraph"])
    n = sum(p["times"] for p in pairs)
    return {"words": n, "pairs": pairs[:40], "count": len(pairs), "notable": len(pairs) >= MIN_PAIRS}
