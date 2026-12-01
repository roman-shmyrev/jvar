"""Structure and disclosure checks."""
from __future__ import annotations

import re

from .model import CHECKED, FAIL, FOUND, INFO, MANUAL, PASS, WARN, Check

AI_RX = re.compile(r"\b(large language models?|LLMs?|ChatGPT|GPT-?\d|Claude|Gemini|Copilot|Llama|Mistral|DeepSeek|"
                   r"Codex|generative AI|artificial intelligence|языков\w+ модел\w+|искусственн\w+ интеллект\w*)\b", re.I)
ROLE_RX = re.compile(r"\b(used|employed|assist\w*|draft\w*|edit\w*|translat\w*|implement\w*|calculat\w*|"
                     r"использовал\w*|применял\w*|перевод\w*|редактир\w*)\b", re.I)
RESP_RX = re.compile(r"\b(responsib\w+|verified|checked|takes full|несёт ответственность|проверил)\b", re.I)


def _words(paras: list[str]) -> int:
    return sum(len(re.findall(r"\S+", p)) for p in paras)


def structure(sec: dict[str, list[str]], abstract_limit: int = 250, word_limit: int = 8000) -> Check:
    chk = Check("structure", "Manuscript structure")
    for key, label in [("abstract", "Abstract"), ("introduction", "Introduction"), ("methods", "Methods"),
                       ("results", "Results"), ("conclusion", "Conclusions"), ("references", "References")]:
        present = key in sec and bool(sec[key]) or (key == "results" and "discussion" in sec)
        chk.add(PASS if present else (WARN if key in ("conclusion",) else FAIL), f"Section: {label}",
                "present" if present else "missing", FOUND)
    if sec.get("abstract"):
        n = _words(sec["abstract"])
        chk.add(PASS if n <= abstract_limit else WARN, "Abstract length", f"{n} words (limit {abstract_limit})", CHECKED)
    body_keys = [k for k in sec if k not in ("front", "references", "tables", "declarations", "data", "ai_use",
                                             "funding", "competing", "acknowledgements", "keywords",
                                             "abbreviations", "highlights", "contributions", "ethics",
                                             "supplementary")]
    total = _words([p for k in body_keys for p in sec[k]]) + _words(sec.get("references", []))
    chk.add(PASS if total <= word_limit else WARN, "Length (text + references)", f"{total} words (limit {word_limit})", CHECKED)
    kw = sec.get("keywords")
    if kw:
        n = len([k for k in re.split(r"[;,]", " ".join(kw)) if k.strip()])
        chk.add(PASS if 3 <= n <= 8 else WARN, "Keywords", f"{n} keywords", CHECKED)
    else:
        chk.add(WARN, "Keywords", "not found", FOUND)
    chk.summary = f"{total} words; {len(sec.get('references', []))} reference entries"
    return chk.settle()


def disclosure(text: str, sec: dict[str, list[str]], extra_texts: list[str] | None = None) -> Check:
    """AI-use statement, data availability, competing interests, funding.

    extra_texts: e.g. the title page, where double-blind journals keep declarations."""
    chk = Check("disclosure", "Transparency and disclosure")
    full = "\n".join([text] + (extra_texts or []))
    # a heading alone ("Use of AI") is not a statement: the paragraph must say something (> 60 characters)
    ai_pars = [p for p in full.split("\n") if AI_RX.search(p) and len(p) > 60]
    if not ai_pars:
        chk.add(FAIL, "AI-use statement", "No statement on the use of AI tools found (JVAR requires one)", FOUND)
    else:
        best = max(ai_pars, key=lambda p: len(AI_RX.findall(p)) * 1000 + len(p))
        sentences = [s for s in re.split(r"(?<=[.!?])\s+", best) if AI_RX.search(s)]
        quote = " ".join(sentences) or best
        models = sorted({m.group(0) for m in AI_RX.finditer(best)})
        has_role = bool(ROLE_RX.search(best))
        has_resp = bool(RESP_RX.search(best))
        chk.add(PASS, "AI-use statement",
                "AI-use statement found. Completeness of the disclosure needs checking. Quote: " + quote, FOUND,
                "Раздел об использовании ИИ найден. Полнота раскрытия требует проверки. Цитата: " + quote)
        chk.add(PASS if models else WARN, "Tools / models named", ", ".join(models) or "no model named", CHECKED)
        chk.add(PASS if has_role else WARN, "Role of AI described", "yes" if has_role else "describe what the AI did", CHECKED)
        chk.add(PASS if has_resp else WARN, "Human accountability stated",
                "yes" if has_resp else "state that a human verified the content and is responsible", CHECKED)
        chk.add(WARN, "Completeness and accuracy of the AI disclosure",
                "requires a manual check: keywords show that the statement exists, not that it is complete or true", MANUAL,
                "требуется ручная проверка: ключевые слова показывают, что заявление есть, но не что оно полное и верное",
                "Полнота и достоверность раскрытия ИИ")
    for rx, label in [(r"data availab|availability of data|data and materials|доступност\w+ данных", "Data availability statement"),
                      (r"competing interest|conflicts? of interest|конфликт интересов", "Competing interests statement"),
                      (r"\bfunding\b|financ|финансирован", "Funding statement")]:
        found = re.search(rx, full, re.I)
        chk.add(PASS if found else WARN, label, "found" if found else "not found", FOUND)
    code = re.search(r"\b(supplementary|online resource|github|zenodo|figshare|workbook|notebook|code|spreadsheet|attached|"
                     r"приложен\w*)\b|\.(xlsx|xlsm|csv|py|ipynb)\b", full, re.I)
    if code:
        chk.add(INFO, "Calculations / code shared",
                "The text mentions shared or attached data or code. Availability and execution not checked here.", FOUND,
                "В тексте упомянуты приложенные или открытые данные или код. Доступность и запуск здесь не проверялись.")
    else:
        chk.add(WARN, "Calculations / code shared", "no link to data or code", FOUND)
    return chk.settle()
