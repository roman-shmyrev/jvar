"""Style estimate for Russian text: how much of a work reads like the output of an AI chat model.

This is a statistical estimate, not evidence. A logistic model on style features scores windows of 150 words taken
every 50 words; each word gets the mean score of the windows that cover it, and the work's figure is the share of
words above a fixed threshold. Features: sentence and word statistics, endings, short words and word stems, pairs
of words reduced to their endings, sentence openings (all hashed). Punctuation marks are not a feature block of
their own: they give away how a file was made (PDF, Word), not who wrote it.

Trained in detector/ (README there) on Russian abstracts of 2012-2021, introductions of articles of 2016-2021 and
739 graduation theses of 2016-2021 (people), and on texts of Claude, YandexGPT, GigaChat and an OpenAI model (AI). Every figure in ERRORS was
measured on works, topics and requests the shipped model has not seen; it was not retrained afterwards.

What it cannot do: text of a person and an AI alternating sentence by sentence is overestimated; AI text rewritten
by a person by hand was not tested. Only Russian text of at least 120 words is scored. "ё" is treated as "е".
"""
from __future__ import annotations

import json
import math
import re
import zlib
from pathlib import Path

from .lookalike import fold

WORD = re.compile(r"[A-Za-zА-Яа-яЁё]+(?:-[A-Za-zА-Яа-яЁё]+)*")
SENT = re.compile(r"(?<=[.!?…])\s+(?=[A-ZА-ЯЁ0-9«\"(])")
DIM = 4096
BLOCKS = ("end", "word", "bi", "start")

# Connectives and stock phrases that chat assistants overuse in Russian scientific prose.
STOCK = [
    "является", "позволяет", "обеспечивает", "играет важную роль", "играет ключевую роль", "особое внимание",
    "в частности", "кроме того", "таким образом", "в целом", "в свою очередь", "данный", "данная", "данное",
    "данных", "комплексн", "ключев", "важн", "значительн", "эффективн", "оптимальн", "перспективн",
    "актуальн", "существенн", "что свидетельствует", "что позволяет", "что обусловлено", "в рамках",
    "с учетом", "с учётом", "на основе", "направлен", "подчеркива", "демонстриру", "открывает",
    "необходимость", "представляет собой", "широкий спектр", "различных", "многочислен",
]


def sentences(text):
    return [s for s in SENT.split(text.strip()) if s]


def norm(text):
    # "ё" is spelled by AI models and dropped by journal editors: it must not decide anything.
    # Letters swapped for Latin or Greek look-alikes are put back first (lookalike.py).
    return fold(text).replace("ё", "е").replace("Ё", "Е")


def stylometry(text):
    text = norm(text)
    words = WORD.findall(text)
    n = max(1, len(words))
    sents = sentences(text) or [text]
    sl = [len(WORD.findall(s)) for s in sents]
    mean = sum(sl) / len(sl)
    sd = math.sqrt(sum((x - mean) ** 2 for x in sl) / len(sl))
    low = text.lower()
    chars = max(1, len(text))
    f = {
        "sent_mean": mean / 25,
        "sent_cv": sd / mean if mean else 0,
        "sent_max": max(sl) / 60,
        "word_len": sum(len(w) for w in words) / n / 8,
        "long_words": sum(len(w) >= 12 for w in words) / n,
        "ttr": len({w.lower() for w in words}) / n,
        "comma": text.count(",") / n,
        "colon": text.count(":") / n,
        "semicolon": text.count(";") / n,
        "dash": (text.count("–") + text.count("—")) / n,
        "paren": text.count("(") / n,
        "quote": (text.count("«") + text.count('"')) / n,
        "digits": sum(c.isdigit() for c in text) / chars,
        "percent": text.count("%") / n,
        "stock": sum(low.count(s) for s in STOCK) / n,
        "dannyi": len(re.findall(r"\bданн(?:ый|ая|ое|ых|ого|ой|ом|ые)\b", low)) / n,
        "passive": len(re.findall(r"\b(?:установлено|показано|выявлено|определено|изучено|исследовано|"
                                  r"разработан\w*|представлен\w*|приведен\w*|предложен\w*)\b", low)) / n,
        "we": len(re.findall(r"\b(?:мы|нами|нас)\b", low)) / n,
        "abbr": len(re.findall(r"\b[А-ЯA-Z]{2,}\b", text)) / n,
        "ellipsis_typo": text.count("…") / n,
    }
    return f


def vector(text: str) -> dict[int, float]:
    """Feature index -> value. Blocks of DIM hashed features in the order of BLOCKS, then the stylometry."""
    t = re.sub(r"\d+", "0", norm(text))
    words = WORD.findall(t.lower())
    short = [w if len(w) <= 4 else "~" + w[-3:] for w in words]   # grammar, not topic
    blocks: dict[str, dict[int, int]] = {b: {} for b in BLOCKS}

    def add(block, s):
        k = zlib.crc32(s.encode()) % DIM
        blocks[block][k] = blocks[block].get(k, 0) + 1

    for w in words:
        tok = " " + (w if len(w) <= 4 else w[-4:]) + " "
        for k in (3, 4, 5):
            for i in range(len(tok) - k + 1):
                add("end", tok[i:i + k])
        add("word", w if len(w) <= 5 else w[:6])
    for a, b in zip(short, short[1:]):
        add("bi", a + "_" + b)
    for s in sentences(t):
        w = WORD.findall(s.lower())
        if w:
            add("start", w[0])
            add("start", " ".join(w[:2]))
    out = {}
    for j, b in enumerate(BLOCKS):
        n = math.sqrt(sum(blocks[b].values())) or 1
        for k, c in blocks[b].items():
            out[j * DIM + k] = math.sqrt(c) / n
    m = _model()
    sty = stylometry(text)
    for j, name in enumerate(sorted(sty)):
        out[len(BLOCKS) * DIM + j] = max(-5.0, min(5.0, (sty[name] - m["mu"][j]) / m["sd"][j])) * 0.1
    return out


# ------------------------------------------------------------------ model
_MODEL = None
WINDOW = 150         # words per scored window
STEP = 50
MIN_WORDS = 120

# measured by detector/judge6.py and short6.py with this very model on data it has not seen (detector/report6.json)
ERRORS = {
    "human_words_marked": 0.008,             # 271 theses of 2016-2021: 117 food/biology/chemistry, 154 of other fields
    "human_works_over_15": 0,                # of the same 271; the highest share 11 %
    "human_introductions_marked": 0.019,     # 500 pieces of journal introductions; 15 of them at 15 % or more
    "mixed_error_points": 3.5,               # mean |shown - true|, 366 works of up to 4,000 words with 0-100 % AI text
    "mixed_within_10_points": 0.92,
    "mixed_short_error_points": 5.2,         # works of 1,200 words, all fields
    "mixed_other_fields_error_points": 3.6,  # 372 works in economics, law, teaching, engineering...
    "mixed_other_fields_within_15_points": 0.99,
    "ai_thesis_text_marked": 0.97,           # 36 sections by three Claude models, new topics, all fields
    "ai_other_fields_text_marked": 0.95,     # 18 of these 36 sections: law, accounting, teaching, literature, engineering
    "ai_imitating_a_student_marked": 0.71,   # 18 passages by Claude Haiku (98 %) and Sonnet (44 %) told to copy a student
}
MARGIN = 0.15        # 99 % of the mixed works were within it


def _model() -> dict:
    global _MODEL
    if _MODEL is None:
        _MODEL = json.loads((Path(__file__).parent / "assets" / "aistyle.json").read_text(encoding="utf-8"))
    return _MODEL


def logit(text: str) -> float:
    m = _model()
    return m["b"] + sum(m["w"][i] * x for i, x in vector(text).items())


def score(text: str) -> float:
    """0..1: how strongly the style of one window resembles the AI texts of the training set (0.5 = the threshold)."""
    return 1 / (1 + math.exp(-max(-40.0, min(40.0, logit(text) - _model()["threshold"]))))


def _russian(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum("а" <= c.lower() <= "я" or c in "ёЁ" for c in letters) / len(letters) > 0.6


def windows(n: int) -> list[tuple[int, int]]:
    """Word ranges to score: WINDOW words every STEP words, the last one ending with the text."""
    starts = list(range(0, max(1, n - WINDOW + 1), STEP))
    if starts[-1] + WINDOW < n:
        starts.append(n - WINDOW)
    return [(a, min(n, a + WINDOW)) for a in starts]


def marked(words: list[str]) -> list[bool]:
    """For every word: does the text around it read like AI output?"""
    num, den = [0.0] * len(words), [0] * len(words)
    for a, b in windows(len(words)):
        z = logit(" ".join(words[a:b]))
        for i in range(a, b):
            num[i] += z
            den[i] += 1
    t = _model()["threshold"]
    return [x / d > t for x, d in zip(num, den)]


def estimate(paragraphs: list[str]) -> dict:
    """Share of the running text whose style resembles AI output, with the passages that make it up.
    Each passage carries the index of the paragraph it starts in; "per_paragraph" is [words, flagged words] for every
    paragraph given, so that a caller can sum them by chapter."""
    words = " ".join(paragraphs).split()
    n = len(words)
    owner = [i for i, p in enumerate(paragraphs) for _ in p.split()]
    if n < MIN_WORDS:
        return {"applies": False, "reason": "short", "words": n, "errors": ERRORS}
    if not _russian(fold(" ".join(words))):
        return {"applies": False, "reason": "language", "words": n, "errors": ERRORS}
    m = marked(words)
    runs, i = [], 0
    while i < n:
        j = i
        while j < n and m[j] == m[i]:
            j += 1
        if m[i]:
            runs.append((i, j))
        i = j
    k = sum(m)
    per = [[0, 0] for _ in paragraphs]
    for i, f in enumerate(m):
        per[owner[i]][0] += 1
        per[owner[i]][1] += f
    return {"applies": True, "per_paragraph": per, "share": round(k / n, 3),
            "range": [round(max(0.0, k / n - MARGIN), 3), round(min(1.0, k / n + MARGIN), 3)], "words": n, "flagged_words": k, "flagged_pieces": len(runs),
            "flagged": [{"text": " ".join(words[a:b]), "words": b - a, "paragraph": owner[a]} for a, b in runs], "errors": ERRORS}
