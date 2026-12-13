"""Style estimate for Russian text: how much of a work reads like the output of an AI chat model.

This is a statistical estimate, not evidence. A small logistic model on style features scores each piece of
about 200 words of the running text; the work's figure is the share of its words in pieces scored above a
threshold chosen so that about 1 % of pieces of human text pass it. Trained and measured in detector/ (README
there): human text is abstracts and introductions of Russian food-science articles published up to 2021, AI
text was written by Claude models (Opus, Sonnet, Haiku) for this purpose, plus 19 texts of YandexGPT (Alice),
14 of GigaChat (free web versions) and 23 of an OpenAI model (via Codex, not the ChatGPT site). Measured error
rates are in ERRORS and travel with every result. Student writing: 113 graduation theses of 2016-2017 from the
open repository of Siberian Federal University (detector/student.py). AI text rewritten "like a student" by another
chatbot: 10 texts. Not measured: theses of other universities and subjects, AI text rewritten by a person by hand;
the figure says nothing reliable about those cases and the page says so.

Only Russian text of at least 120 words is scored. Features: sentence-length mean and spread, word length,
punctuation rates, stock connectives, type-token ratio, digits; hashed character 3-5-grams of short words and
word endings. "ё" is treated as "е": AI models spell it and journal editors drop it.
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


def grams(text):
    low = re.sub(r"\d+", "0", norm(text).lower())
    low = re.sub(r"\s+", " ", low)
    out = {}
    for w in WORD.findall(low):
        if len(w) > 4:
            w = w[-4:]          # endings: style, not topic
        tok = " " + w + " "
        for k in (3, 4, 5):
            for i in range(len(tok) - k + 1):
                h = zlib.crc32(tok[i:i + k].encode()) % DIM
                out[h] = out.get(h, 0) + 1
    tot = sum(out.values()) or 1
    return {h: v / tot for h, v in out.items()}


def vector(text):
    """Sparse feature dict: names for stylometry, ints for hashed grams."""
    v = dict(stylometry(text))
    v.update(grams(text))
    return v

# ------------------------------------------------------------------ model
_MODEL = None
PIECE = 200          # words per scored piece
MIN_WORDS = 120

# measured in detector/report.json (out-of-fold, 2743 human abstracts, 416 AI texts; 227 pieces of introductions)
ERRORS = {
    "false_alarm_abstracts": 0.01,       # by construction of the threshold
    "false_alarm_unseen_journal": 0.025,
    "false_alarm_introductions": 0.004,
    "caught_claude_texts": 0.80,
    "caught_yandexgpt_texts": 0.84,      # 16 of 19, out-of-fold
    "caught_gigachat_texts": 0.86,       # 12 of 14, out-of-fold
    "caught_openai_texts": 0.96,         # 22 of 23, out-of-fold (OpenAI model via Codex)
    "caught_yandexgpt_unseen_bot": 0.47, # 9 of 19 by a model that had seen no YandexGPT text (0.6.47)
    "caught_gigachat_unseen_bot": 0.93,  # 13 of 14 by a model that had seen no GigaChat text
    "caught_openai_unseen_bot": 0.93,    # 28 of 30 by a model that had seen no OpenAI text
    "false_alarm_student_pieces": 0.018, # 62 of 3,388 pieces of 113 theses of 2016-2017 (SFU), none trained on
    "student_works_over_15": 0.0,        # 0 of 113 theses at 15 % or more; the highest share 11 %
    "caught_rewritten_by_chatbot": 1.0,  # 10 of 10 GigaChat/OpenAI texts rewritten "like a student" by Alice
}


def _model() -> dict:
    global _MODEL
    if _MODEL is None:
        _MODEL = json.loads((Path(__file__).parent / "assets" / "aistyle.json").read_text(encoding="utf-8"))
    return _MODEL


def score(text: str) -> float:
    """0..1: how strongly the style of one piece resembles the AI texts of the training set."""
    m = _model()
    names = m["names"]
    z = m["b"]
    for k, x in vector(text).items():
        i = names.get(k) if isinstance(k, str) else len(names) + k
        if i is not None:
            z += m["w"][i] * x
    return 1 / (1 + math.exp(-max(-40.0, min(40.0, z))))


def _russian(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum("а" <= c.lower() <= "я" or c in "ёЁ" for c in letters) / len(letters) > 0.6


def pieces(paragraphs: list[str]) -> list[str]:
    """The running text cut into pieces of about PIECE words; a short tail joins the last piece."""
    words = " ".join(paragraphs).split()
    out = [words[i:i + PIECE] for i in range(0, len(words), PIECE)]
    if len(out) > 1 and len(out[-1]) < MIN_WORDS:
        tail = out.pop()
        out[-1] = out[-1] + tail
    return [" ".join(p) for p in out if len(p) >= MIN_WORDS or len(out) == 1]


def estimate(paragraphs: list[str]) -> dict:
    """Share of the running text whose style resembles AI output, with the pieces that drove it."""
    text = " ".join(paragraphs)
    n = len(text.split())
    if n < MIN_WORDS:
        return {"applies": False, "reason": "short", "words": n, "errors": ERRORS}
    if not _russian(fold(text)):
        return {"applies": False, "reason": "language", "words": n, "errors": ERRORS}
    thr = _model()["threshold"]
    ps = pieces(paragraphs)
    scored = [(p, score(p)) for p in ps]
    flagged = [(p, s) for p, s in scored if s >= thr]
    total = sum(len(p.split()) for p in ps) or 1
    share = sum(len(p.split()) for p, _ in flagged) / total
    return {"applies": True, "share": round(share, 3), "pieces": len(ps), "flagged_pieces": len(flagged),
            "words": n, "flagged": [{"text": p, "score": round(s, 3)} for p, s in flagged],
            "errors": ERRORS}
