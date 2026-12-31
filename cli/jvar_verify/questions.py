"""Questions for the talk with the student, one work at a time.

A share or a trace says where to look; only the student can say how the work was done. Every question here is tied to
a place in the work: the quote, the chapter and paragraph, and, for the teacher, why it is asked. Two groups:

  content   asked of every work, whatever was found: a statement from the conclusion, a figure, a definition and the
            source cited most often. They also keep the list from being an accusation in itself.
  finding   asked because of what the checks found: a reference that is not in the registries, a passage shared with
            another work, a trace of a chat, a passage that reads like AI, swapped letters, a total that does not add up.

The wording is fixed and neutral, chosen by rules, with no language model: the same work gets the same questions. The
question never says what the check suspects; that is in `why`, for the teacher.

What it cannot do: judge whether the picked sentence is important for the subject. The teacher strikes out and adds.
"""
from __future__ import annotations

import re

MAX_FINDINGS = 6
SENT = re.compile(r"(?<=[^\W\d_]{2}[.!?…])\s+(?=[A-ZА-ЯЁ«])|(?<=[\d%)\]»][.!?…])\s+(?=[A-ZА-ЯЁ«])")
_ABBR = re.compile(r"\b(?:рис|табл|см|др|пр|стр|гл|ред|изд|им|al|fig|vol|проф|доц)\.$", re.I)
_CITE = re.compile(r"\[\s*(\d{1,3}(?:\s*[,;–-]\s*\d{1,3})*)(?:\s*,\s*[сcp]\.[^\]]*)?\s*\]")
_UNIT = re.compile(r"(?<![\w.,\d-])\d+(?:[.,]\d+)?\s*(?:[–-]\s*\d+(?:[.,]\d+)?\s*)?(?:%|°\s?[CС]|мг|мкг|кг|г/|г\b|мл|мм|см\b|мкм|нм|"
                   r"кДж|ккал|МПа|кПа|моль|мин\b|суток|сут\b|час|руб|тыс|млн|раза?\b|ед\b|mg|kg|ml|mL|mm|µm|nm|kJ|min\b|h\b|days|times)")
_CLAIM = re.compile(r"\b(?:установлен\w*|показан\w*|выявлен\w*|определен\w*|определён\w*|доказан\w*|разработан\w*|предложен\w*|увелич\w*|"
                    r"сни[жз]\w*|повы[шс]\w*|уменьш\w*|возр[ао]с\w*|зависит|завис\w*|превыша\w*|состав(?:ил|ля)\w*|лучш\w*|наибольш\w*|наименьш\w*|"
                    r"оптимальн\w*|следовательно|we (?:found|showed)|increased?|decreased?|higher|lower|depends?|showed)\b", re.I)
# "X – это ...", "X представляет собой ...", or "X – ..." with a short X
_DEF = re.compile(r"^[А-ЯЁA-Z][\w«»\s,()-]{2,70}?\s+(?:[–—-]\s+это\s|представля(?:ет|ют) собой|называ(?:ют|ется)\s|is defined as|refers to|"
                  r"is an? (?:class|type|kind|form|group|method|process|measure|set|ratio) of)|"
                  r"^[А-ЯЁ][\w«»-]+(?:\s+[\w«»()-]+){0,2}\s+[–—]\s+(?!это)[а-яё]")
# "Другая сторона проблемы – ...", "Их главная функция – ...": a dash, but not a definition of a term
_NOT_TERM = re.compile(r"^(?:друг|их\b|его\b|её\b|ее\b|эт[оаи]|так|важн|главн|основн|цель|задач|перв|втор|трет|следующ|последн|кажд|"
                       r"результат|вывод|например|[^–—]{2,70}[–—] (?:один|одна|одно|основн|важн|главн)|пример|наш|данн|при\b|в\b|на\b|для\b|по\b)", re.I)
_SELF = re.compile(r"\b(?:данн(?:ая|ой) (?:глав|работ)|в (?:настоящей|данной) работе|цел(?:ь|ью) работы|рисун\w+|таблиц\w+|приложени\w+|"
                   r"figure|table|fig\.)", re.I)


_FRONT = re.compile(r"\b(?:министерство|содержание введение|оглавление|выполнил\w*|научный руководитель|кафедра)\b", re.I)   # a title page or a contents list


def _short(t: str, n: int = 260) -> str:
    t = re.sub(r"\s+", " ", t.replace("\xad ", "").replace("\xad", "")).strip()
    t = re.sub(r"(?<=[^\W\d_])- (?!(?:и|или|and|or)\b)(?=[a-zа-яё])", "", t)      # words broken at the end of a line in a PDF
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(" ,;:–-") + " …"


def sentences(par: str) -> list[str]:
    out: list[str] = []
    for s in SENT.split(par):
        if out and _ABBR.search(out[-1]):
            out[-1] += " " + s
        else:
            out.append(s)
    return [s.strip() for s in out if s.strip()]


def _good(s: str) -> bool:
    """A whole sentence of prose, not a heading, a formula or a piece of a table."""
    n = len(s.split())
    letters = sum(c.isalpha() for c in s)
    return 9 <= n <= 45 and s[-1] in ".!?…" and s[0].isupper() and letters > 0.68 * len(s) and "http" not in s \
        and not re.search(r"\d+\s+\d+\s+\d+|[=∑√{}|]|\.{3,}", s)


def _best(pool: list[tuple[int, str]], score) -> tuple[int, str] | None:
    """The first sentence with the highest positive score."""
    top = max(((score(s), -k, i, s) for k, (i, s) in enumerate(pool)), default=None)
    return (top[2], top[3]) if top and top[0] > 0 else None


def _cited(body: list[str]) -> dict[int, int]:
    n: dict[int, int] = {}
    for p in body:
        for m in _CITE.finditer(p):
            for x in re.split(r"[,;]", m.group(1)):
                if (v := x.strip()).isdigit():
                    n[int(v)] = n.get(int(v), 0) + 1
    return n


def content(paragraphs: list[str], bidx: list[int], chapters: list[dict], conclusion: list[str], refs: dict[int, str]) -> list[dict]:
    """The questions about what the work says; `refs`: number -> reference."""
    end = {p.strip() for p in conclusion}
    first = chapters[0]["end"] if len(chapters) > 2 else 0          # the introduction tells what others did
    pool = [(i, s) for i in bidx for s in sentences(paragraphs[i]) if _good(s)]
    fin = [(i, s) for i, s in pool if paragraphs[i].strip() in end]
    mid = [(i, s) for i, s in pool if paragraphs[i].strip() not in end and i >= first]
    out, used = [], set()

    def add(hit, kind, en, ru, why_en, why_ru):
        if hit and hit[1] not in used:
            used.add(hit[1])
            out.append({"group": "content", "kind": kind, "paragraph": hit[0], "quote": _short(hit[1]), "en": en, "ru": ru,
                        "why_en": why_en, "why_ru": why_ru})

    # a sentence that starts with a pronoun is not clear without the one before it
    own = lambda s: not (_CITE.search(s) or _SELF.search(s) or re.match(r"(?:Его|Её|Ее|Их|Он|Она|Они|Оно|Эт\w+|It|They|This|These)\b", s))  # noqa: E731
    add(_best(fin, lambda s: (2 * bool(_CLAIM.search(s)) + bool(_UNIT.search(s))) * own(s)), "conclusion",
        "Which data in your work does this conclusion rest on? Show the place.",
        "На каких данных вашей работы держится этот вывод? Покажите это место.",
        "A statement from the conclusion.", "Утверждение из заключения.")
    add(_best(mid, lambda s: (2 * bool(_UNIT.search(s)) + bool(_CLAIM.search(s))) * own(s) * bool(_UNIT.search(s))), "figure",
        "Where does this figure come from, and what would change it?",
        "Откуда взялось это значение и от чего оно зависит?",
        "A figure given without a reference.", "Значение, приведённое без ссылки на источник.")
    add(_best(mid, lambda s: 2 * (bool(_DEF.search(s)) and not _NOT_TERM.search(s)) * (not _SELF.search(s)) - bool(_UNIT.search(s))), "term",
        "Explain this in your own words and give an example from your work.",
        "Объясните это своими словами и приведите пример из своей работы.",
        "A definition the work uses.", "Определение, которым пользуется работа.")
    n = {k: v for k, v in _cited([paragraphs[i] for i in bidx]).items() if k in refs}
    if n:
        k = min(n, key=lambda x: (-n[x], x))
        out.append({"group": "content", "kind": "source", "ref": k, "quote": _short(refs[k]),
                    "en": "What did you take from this source, and why this one?",
                    "ru": "Что вы взяли из этого источника и почему выбрали именно его?",
                    "why_en": f"The source cited most often ({n[k]}).", "why_ru": f"Источник, на который работа ссылается чаще всего ({n[k]})."})
    return out


def findings(work: dict, pairs: list[dict] | None = None, files: list[dict] | None = None) -> list[dict]:
    """The questions that follow from what was found, the firmest first, at most MAX_FINDINGS."""
    out: list[dict] = []
    me = work["name"]

    def add(kind, en, ru, why_en, why_ru, quote="", at=None, **extra):
        where = {k: at[k] for k in ("paragraph", "part", "n") if at and k in at}
        out.append({"group": "finding", "kind": kind, "en": en, "ru": ru, "why_en": why_en, "why_ru": why_ru,
                    "quote": _short(quote), **where, **extra})

    for f in (files or [])[:]:
        if me in (f["a"], f["b"]) and sum(q["kind"] == "same_file" for q in out) < 1:
            other = f["b"] if f["a"] == me else f["a"]
            add("same_file", "Which file did you start this work from, and who gave it to you?",
                "С какого файла вы начинали эту работу и откуда он у вас?",
                f"The file grew out of the same file as {other}.", f"Файл вырос из одного файла с работой {other}.")
    mine = []
    for m in pairs or []:
        side = "a" if m["a"] == me else "b" if m["b"] == me else None
        if side:
            other = m["b" if side == "a" else "a"]
            mine += [(p["words"], p[side], p[side + "_where"], other) for p in m["passages"] if p["words"] >= 25]
    for words, text, at, other in sorted(mine, key=lambda x: -x[0])[:2]:
        add("match", "How was this passage written? What did you rely on?", "Как появился этот фрагмент? На что вы опирались, когда писали его?",
            f"{words} words match {other}.", f"Совпадает с {other}, слов: {words}.", text, at)
    signs = work.get("ai_signs", [])
    for s in [s for s in signs if s["kind"] == "doi_not_registered"][:2]:
        add("doi_not_registered", "Where did you find this source? Open it, please.", "Где вы нашли этот источник? Откройте его, пожалуйста.",
            "Its DOI is not registered anywhere: a typo or an invented reference.", "Его DOI нигде не зарегистрирован: опечатка или выдуманная ссылка.",
            s["quote"], ref=s["n"])
    for s in [s for s in signs if s["kind"] == "doi_other_work"][:2]:
        add("doi_other_work", "What is this work about? Open it by its DOI, please.", "О чём эта работа? Откройте её по DOI, пожалуйста.",
            "The DOI leads to a work with another title, author or year.", "DOI ведёт на работу с другим названием, автором или годом.",
            s["quote"], ref=s["n"])
    seen: set[str] = set()
    for s in signs:
        if s["kind"] in ("chat_marker", "chatbot_reply", "placeholder", "word_link", "word_style") and s["quote"] and s["kind"] not in seen and len(seen) < 2:
            seen.add(s["kind"])
            b = f" ({s['bot']})" if s.get("bot") else ""
            add("chat_trace", "How did you work on this part? Which programs did you use?", "Как вы работали над этим местом? Какими программами пользовались?",
                f"A trace of a chat assistant{b}.", f"След чат-ассистента{b}.", s["quote"], s)
    made = work.get("word_file") or {}
    if made.get("fast"):
        add("fast", "Show the drafts or notes this file was put together from.", "Покажите черновики или записи, из которых собран этот файл.",
            f"{made['words']} words in {made['minutes']} minutes of editing.", f"Слов {made['words']}, минут правки {made['minutes']}.")
    if (work.get("lookalike") or {}).get("notable"):
        add("letters", "In which program was the text typed, and was it converted?", "В какой программе набран текст и не переводили ли его из другого формата?",
            "Russian letters are replaced with look-alikes, or there are hidden characters.", "Русские буквы заменены похожими, или в тексте есть скрытые символы.",
            ", ".join((work["lookalike"].get("mixed_examples") or work["lookalike"].get("invisible_examples") or [])[:5]))
    for c in work.get("numbers", []):
        for it in [i for i in c["items"] if i["status"] == "fail"][:1]:
            add("numbers", "How was this calculated? Do it again on paper or in a spreadsheet.", "Как это посчитано? Повторите расчёт на бумаге или в таблице.",
                it["note"], it["note_ru"] or it["note"], it["label"])
    st = work.get("ai_style") or {}
    if st.get("applies") and st["share"] >= 0.15:
        for f in sorted((f for f in st["flagged"] if not _FRONT.search(f["text"])), key=lambda f: -f["words"])[:2]:
            add("style", "Tell in your own words what this passage says and why it is needed here.",
                "Расскажите своими словами, о чём этот фрагмент и зачем он здесь нужен.",
                "The passage reads like AI by style; an estimate, it can be wrong.", "Фрагмент по стилю похож на текст ИИ; это оценка, она может ошибаться.",
                f["text"], f)
    return out[:MAX_FINDINGS]


def make(work: dict, pairs: list[dict] | None = None, files: list[dict] | None = None) -> list[dict]:
    """Content questions first: the talk starts from the work, not from the suspicion."""
    return work.get("_content", []) + findings(work, pairs, files)
