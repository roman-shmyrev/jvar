"""Structure and disclosure checks."""
from __future__ import annotations

import re

from .model import CHECKED, FAIL, FOUND, INFO, MANUAL, PASS, WARN, Check

# Named AI tools. Tested on 318 published food-science papers (docs/field-test/discfield.py): "Codex Alimentarius",
# "llama milk", "Claude Bernard" are not tools, so the names that are also ordinary words need context.
TOOL_RX = re.compile(r"\b((?i:ChatGPT)|GPT-?\d[\w.]*|OpenAI|Claude(?!\s+(?!(?:Opus|Sonnet|Haiku|Code|Fable|Mythos|AI)\b)"
                     r"[A-Z][a-z])|Gemini|(?:GitHub |Microsoft )?Copilot|LLaMA|Llama[ -]?\d[\w.]*|"
                     r"Mistral(?= (?:AI|Large|Small|\d))|(?i:DeepSeek)|Perplexity|(?i:Grammarly|QuillBot)|"
                     r"(?:OpenAI )?Codex(?= CLI| agent)|YandexGPT|GigaChat|"
                     # writing and translation tools named in published statements (docs/field-test/aifield.py)
                     r"DeepL|Writefull|Paper ?[Pp]al|Trinka|Wordvice(?: AI)?|Wordtune|SciSpace|Julius AI|Jenni AI|"
                     r"(?:Google )?Bard(?= \(|,| was| AI)|Bing Chat|Qwen[\w.-]*|ERNIE Bot|Doubao)\b")
# Generic terms: AI as a research topic ("artificial intelligence models predict drying kinetics") is not a statement,
# so a sentence with a generic term must also say that the authors used it for this work.
GENERIC_RX = re.compile(r"\b(large language models?|(?-i:LLMs?)|language models?|generative (?:AI|artificial intelligence)|"
                        r"(?-i:AI)(?:[- ](?:based|powered|assisted))?[- ](?:tools?|assistants?|models?|chatbots?|systems?)|"
                        r"artificial intelligence|(?-i:AI)|языков\w+ модел\w+|искусственн\w+ интеллект\w*|(?-i:ИИ))\b", re.I)
AI_RX = re.compile(TOOL_RX.pattern + "|" + GENERIC_RX.pattern, re.I)
ROLE_RX = re.compile(r"\b(used|use|employed|assist\w*|draft\w*|edit\w*|translat\w*|implement\w*|calculat\w*|"
                     r"wr[io]te|written|writing|generat\w*|help\w*|aid\w*|polish\w*|proofread\w*|"
                     r"использ\w*|применял\w*|перевод\w*|редактир\w*|написан\w*|помощ\w*)\b", re.I)
WORK_RX = re.compile(r"\b(the authors?|we|our|this (work|study|manuscript|paper|article|research|review)|"
                     r"(the )?preparation of|in preparing|автор\w*|мы|(в )?(этой|данной|настоящей) (работе|статье|рукописи))\b",
                     re.I)
RESP_RX = re.compile(r"\b(responsib\w+|verified|checked|reviewed|revised|takes full|несёт ответственность|проверил\w*)\b",
                     re.I)
# A generic term ("AI", "artificial intelligence") is also a research topic: outside a declaration, a sentence with one
# counts only if it is about writing this paper (field test: "this paper will focus on AI technology-assisted
# detection", "we aimed to explore the potential role of AI" were taken for statements).
WRITING_RX = re.compile(r"\b(manuscript|writing|written|language|grammar\w*|readability|wording|phrasing|proofread\w*|"
                        r"translat\w*|edit\w*|draft\w*|text|style|spelling|preparation of|preparing|"
                        r"рукопис\w*|текст\w*|язык\w*|перевод\w*|редактир\w*)\b", re.I)
# "The authors did not use AI or AI-assisted technologies in the writing process": a statement, but one that says no
# tool was used, so there is no model, role or check to name. "did not use AI ... except for improving readability"
# is a use.
NONE_RX = re.compile(r"\b(did|do|does|have|has|had|were|was|is|are)\s+not\b[^.]{0,40}?\b(use|used|using|employ\w*|utili[sz]\w*|"
                     r"involve\w*|assist\w*)\b|\bno\s+(?:generative\s+)?(?:AI|artificial intelligence|LLMs?|AI[- ]\w+ (?:tools?|"
                     r"technolog\w+))\b[^.]{0,60}\bused\b|\bwithout (?:the )?(?:use|help|assistance) of\b|\bне использ\w*",
                     re.I)
EXCEPT_RX = re.compile(r"\b(except|other than|apart from|besides|only (?:for|to)|but|however|кроме|за исключением)\b", re.I)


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


# body sections: a word found there ("financial losses", "funding models") is not a declaration
_BODY = {"abstract", "keywords", "abbreviations", "highlights", "introduction", "methods", "results", "discussion",
         "conclusion", "references", "tables", "contributions"}
# an inline label opens a declaration wherever it stands ("Funding: This work was supported by ...")
_LABEL = re.compile(r"^\s*(\d+(\.\d+)*\.?\s*)?(funding|financial support|financing|sources? of funding|acknowledge?ments?|"
                    r"data availability|availability of data|data and (code|materials?)|code availability|"
                    r"conflicts? of interests?|competing interests?|declaration of (competing )?interests?|"
                    r"conflicting interests?|disclosure|declarations?|use of (generative )?(ai|artificial intelligence)|"
                    r"ai (use|disclosure)|финансирование|благодарности|конфликт интересов|доступность данных)"
                    r"[^:\n]{0,60}:", re.I)
STATEMENTS = [
    ("Data availability statement",
     r"data availab|availability of data|data and (code|materials?) (are |is )?availab|"
     r"data (that support|supporting|underlying|used)|(data|datasets?|code) (are|is|were|will be) (openly |publicly |freely )?"
     r"(available|deposited|included|provided|contained)|available (from|upon|on) (the )?(corresponding )?(author|request)|"
     r"доступност\w+ данных|данные (доступны|приведены|представлены)"),
    ("Competing interests statement",
     r"competing (financial )?interests?|conflicts? of interests?|conflicting interests?|declaration of interests?|"
     r"конфликт\w* интересов"),
    ("Funding statement",
     r"\bfund(s|ed|ing)?\b(?!\s+acquisition)|financ\w* support|financially supported|"
     r"supported (in part |partly |partially |financially )?by|\bgrants?\b|sponsor\w*|финансирован\w*|\bгрант\w*|"
     # "The authors acknowledge support from the Zhejiang Provincial Natural Science Foundation (LTGN23C200008)"
     r"\bsupport\w*\b[^.]{0,120}\b(foundation|council|ministry|programme|program|agency|fund)\b|"
     r"\bsupport\w*\b[^.]{0,120}\([A-Z\d/.-]*\d{4,}[A-Z\d/.-]*\)|"
     r"при (финансовой )?поддержке"),
]


# Funding stated in the main text, not among the declarations ("Participants gave consent. The study was supported by
# the Scientific Research Projects Unit of Erciyes University (project no: TDK-2022-12042)."): only these explicit
# forms count there, never a word ("supported by the literature", "financial incentives", "Funding acquisition").
_BODY_FUNDING = re.compile(
    r"\b(this|the|our|present) (work|study|research|project|trial|survey|investigation) (was|is|has been) "
    r"(partly |partially |in part |financially |jointly )?(supported|funded|financed|sponsored) by\b|"
    r"\b(supported|funded|financed) (in part |partly |financially )?by\b[^.]{0,200}?"
    r"(\b(grants?|projects?|awards?|contracts?)\b[^.]{0,25}?(no\.?|number|nos\.?|#)?\s*[:.]?\s*[A-Z]{0,8}[-/]?\d[\w/-]{2,}|"
    r"\((?=[A-Z\d/.-]{6,}\))[A-Z\d/.-]*\d{4,}[A-Z\d/.-]*\))|"
    r"\bfinancial support (was |has been )?(provided |received )?(by|from)\b", re.I)


_STATEMENT_SECTIONS = {"Data availability statement": "data", "Competing interests statement": "competing",
                       "Funding statement": "funding"}


def _declaration_paragraphs(text: str, sec: dict[str, list[str]], extra_texts: list[str]) -> list[str]:
    """Paragraphs where declarations stand: back matter, the title page, and paragraphs that open with a label."""
    if not sec or set(sec) <= {"front"}:
        pars = text.split("\n")
    else:
        pars = [p for k, ps in sec.items() if k not in _BODY for p in ps]
        pars += [p for k, ps in sec.items() if k in _BODY - {"references"} for p in ps if _LABEL.match(p)]
    return pars + [p for t in extra_texts for p in t.split("\n")]


def _ai_sentences(par: str) -> list[str]:
    """Sentences saying that an AI tool was used for this work."""
    out = []
    for s in re.split(r"(?<=[.!?])\s+", par):
        if not ROLE_RX.search(s):
            continue
        if TOOL_RX.search(s) and (WORK_RX.search(s) or WRITING_RX.search(s)):
            out.append(s)
        elif GENERIC_RX.search(s) and WRITING_RX.search(s) and (WORK_RX.search(s) or NONE_RX.search(s)):
            out.append(s)
    return out


def disclosure(text: str, sec: dict[str, list[str]], extra_texts: list[str] | None = None) -> Check:
    """AI-use statement, data availability, competing interests, funding.

    extra_texts: e.g. the title page, where double-blind journals keep declarations."""
    chk = Check("disclosure", "Transparency and disclosure")
    extra_texts = extra_texts or []
    full = "\n".join([text] + extra_texts)
    # a heading alone ("Use of AI") is not a statement: the paragraph must say something (> 60 characters).
    # In a section on the use of AI every paragraph is the statement; elsewhere a sentence must say that an AI tool
    # was used for this work (not AI as a research topic, a reference title or "Codex Alimentarius").
    ai_sec = [p for p in sec.get("ai_use", []) if len(p) > 40]
    if ai_sec:
        ai_pars = ai_sec
    else:
        if sec and not set(sec) <= {"front"}:
            body = [p for k, ps in sec.items() if k not in ("references", "keywords", "abbreviations", "tables")
                    for p in ps]
            body += [p for t in extra_texts for p in t.split("\n")]
        else:
            body = full.split("\n")
        ai_pars = [p for p in body if len(p) > 60 and (_ai_sentences(p) or (_LABEL.match(p) and AI_RX.search(p)))]
    if not ai_pars:
        chk.add(FAIL, "AI-use statement", "No statement on the use of AI tools found (JVAR requires one)", FOUND)
    else:
        best = max(ai_pars, key=lambda p: len(_ai_sentences(p)) * 1000 + len(AI_RX.findall(p)) * 100 + len(p) / 1e4)
        sentences = _ai_sentences(best) or [s for s in re.split(r"(?<=[.!?])\s+", best) if AI_RX.search(s)]
        quote = " ".join(sentences) or best
        # named tools only: "AI" or "generative AI" is not a model name (field test: 'tools: AI' was a pass);
        # names inside a link (chat.openai.com) and the same name in another case are counted once
        names = {}
        for m in TOOL_RX.finditer(re.sub(r"https?://\S+", " ", best)):
            names.setdefault(m.group(0).lower(), m.group(0))
        models = sorted(names.values(), key=str.lower)
        none_used = bool(sentences) and all(NONE_RX.search(s) and not EXCEPT_RX.search(s) for s in sentences)
        has_role = bool(ROLE_RX.search(best))
        has_resp = bool(RESP_RX.search(best))
        if none_used:
            chk.add(PASS, "AI-use statement",
                    "AI-use statement found: it says that no AI tool was used. Quote: " + quote, FOUND,
                    "Заявление об использовании ИИ найдено: в нём сказано, что ИИ не использовался. Цитата: " + quote)
            chk.add(INFO, "Tools / models named", "not applicable: the statement says no AI tool was used", CHECKED,
                    "не требуется: по заявлению ИИ не использовался", "Названы инструменты и модели")
        else:
            chk.add(PASS, "AI-use statement",
                    "AI-use statement found. Completeness of the disclosure needs checking. Quote: " + quote, FOUND,
                    "Раздел об использовании ИИ найден. Полнота раскрытия требует проверки. Цитата: " + quote)
            chk.add(PASS if models else WARN, "Tools / models named",
                    ", ".join(models) or "no model named (a generic term such as \u201cAI\u201d is not a name)", CHECKED)
            chk.add(PASS if has_role else WARN, "Role of AI described", "yes" if has_role else "describe what the AI did",
                    CHECKED)
            chk.add(PASS if has_resp else WARN, "Human accountability stated",
                    "yes" if has_resp else "state that a human verified the content and is responsible", CHECKED)
        chk.add(WARN, "Completeness and accuracy of the AI disclosure",
                "requires a manual check: keywords show that the statement exists, not that it is complete or true", MANUAL,
                "требуется ручная проверка: ключевые слова показывают, что заявление есть, но не что оно полное и верное",
                "Полнота и достоверность раскрытия ИИ")
    decl = _declaration_paragraphs(text, sec, extra_texts)
    for label, rx in STATEMENTS:
        # a declaration under its own heading ("Data Availability Statement", then "Data are contained within the
        # article") is the statement, whatever its wording
        key = _STATEMENT_SECTIONS[label]
        found = any(len(p.strip()) > 2 for p in sec.get(key, [])) or any(re.search(rx, p, re.I) for p in decl)
        if not found and key == "funding":
            # sentences; "grant No. 2021-AB-117" is not split at "No."
            body = [s for p in full.split("\n") for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", p)
                    if _BODY_FUNDING.search(s)]
            refs = set(sec.get("references", []))
            body = [s for s in body if not any(s in r for r in refs)]
            if body:
                chk.add(PASS, label, "found in the main text, not among the declarations: " + body[0][:300], FOUND,
                        "найдено в основном тексте, а не среди заявлений: " + body[0][:300])
                continue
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
