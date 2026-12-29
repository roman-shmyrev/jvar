"""Signs of unchecked AI use that can be shown with a quote: what a chatbot leaves behind in the text.

This is NOT an AI-text detector and gives no probability or percentage. Detectors of AI-written text are unreliable
and fail most often on people writing in a second language; a score cannot be shown to a student as evidence.
What can be shown is a concrete trace, each with the exact place in the text:

  chatbot_reply   the reply of a chat assistant pasted with the content ("Certainly! Here is...", "As an AI language
                  model...", "Конечно! Вот...", "Как языковая модель...")
  chat_marker     service markers that chat interfaces put into copied text ("utm_source=chatgpt.com",
                  "contentReference[oaicite:0]", "【4†source】", "citeturn0search3")
  placeholder     a template left unfilled ("[Insert reference]", "[Your Name]", "[Вставьте ...]")
  markdown        chat formatting pasted into a document ("**Results**", "### Methods", "```")

A sign says the text needs a conversation with the author, nothing more. Disclosed use of AI is allowed in many
courses; references that do not exist (refcheck) are the strongest sign and are reported by the reference check.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class Sign:
    kind: str
    quote: str       # the text around the sign, as printed
    paragraph: int   # 0-based index of the paragraph


# phrases of a chat assistant addressing the user; anchored on wording a paper never uses about itself
_REPLY = [
    r"as an ai(?: language)? model",
    r"as a large language model",
    r"i(?: am|'m) an ai\b",
    r"as of my (?:last )?(?:knowledge|training) (?:cutoff|update)",
    r"my knowledge cutoff",
    r"i (?:cannot|can't|do not|don't) (?:browse|access) (?:the internet|real-time|external)",
    r"(?:certainly|sure|absolutely|of course)[!,.] here(?: is|'s| are)",
    r"here(?: is|'s) (?:a|an|the) (?:revised|rewritten|updated|improved|expanded|more detailed|concise) (?:version|draft|text|paragraph)",
    r"i hope this helps",
    r"let me know if you (?:need|want|would like)",
    r"feel free to (?:ask|let me know|adjust|modify)",
    r"regenerate response",
    # the assistant about itself: "Как языковая модель, я ...", "Я, как ИИ, не могу ..."; not "такие инструменты, как
    # искусственный интеллект, ..." (an ordinary phrase, found in a published review)
    r"(?:^|(?<=[.!?…»\"]\s))как (?:ии|языковая модель|искусственный интеллект|модель искусственного интеллекта)[, ]",
    r"\bя, как (?:ии|языковая модель|искусственный интеллект|модель искусственного интеллекта)\b",
    r"\bкак (?:ии|языковая модель|искусственный интеллект|модель искусственного интеллекта),? я\b",
    r"я (?:—|-)? ?(?:языковая модель|искусственный интеллект|ии-ассистент)",
    r"(?:конечно|разумеется)[!,.] вот",
    r"вот (?:переработанн|исправленн|улучшенн|расширенн|сокращённ|сокращенн)\w* (?:вариант|версия|текст)",
    r"надеюсь,? (?:это|мой ответ) (?:поможет|было полезно)",
    r"если (?:нужно|хотите|потребуется),? (?:я )?(?:могу|могу также) ",
    r"дайте знать,? если",
    r"на момент (?:моего|последнего) обучения",
    r"у меня нет доступа к (?:интернету|актуальн)",
]
_REPLY_RX = re.compile("|".join(_REPLY), re.I)

_MARKER_RX = re.compile(
    r"utm_source=(?:chatgpt\.com|openai|copilot\.com|perplexity)|contentReference\[oaicite:?\d*\]|:contentReference|"
    r"\boaicite\b|【\d+(?::\d+)?†[^】]{0,40}】|\bciteturn\d+\w*|\bturn\d+(?:search|news|view)\d+\b|"
    r"\[\^\d+\^?\]|\(oai_citation[^)]*\)", re.I)

_PLACEHOLDER_RX = re.compile(
    # a bracket that asks the writer to fill something in; "[Source: FAO 2020]" in a table is not one
    r"\[(?:insert|add|your|author(?:'s)? name|citation needed|вставьте|вставить|добавьте|укажите|"
    r"ваше|ваш|ваша|имя автора|фио)\b[^\]]{0,60}\]", re.I)

# formatting of a chat answer: bold or heading marks that a word processor never shows as characters
# "**Results**" is one; significance stars ("*p < 0.05, **p < 0.01, ***p < 0.001") and footnote marks
# ("** DHB—Dihydroxy benzoic acid") are not: the bold text starts with a letter, ends with a word or stop, holds no
# comparison sign (field test, 1,578 published papers: 299 false signs before this rule, 0 after)
_MARKDOWN_RX = re.compile(r"(?:^|\s)\*\*(?=[^\W\d_])[^*\n<>=≤≥]{1,80}?[\w.):]\*\*(?=\s|$|[.,:;])|^#{2,4} \S|^```",
                          re.M)

_KINDS = (("chat_marker", _MARKER_RX), ("chatbot_reply", _REPLY_RX), ("placeholder", _PLACEHOLDER_RX),
          ("markdown", _MARKDOWN_RX))


def _quote(par: str, start: int, end: int, width: int = 70) -> str:
    a, b = max(0, start - width), min(len(par), end + width)
    return ("…" if a else "") + par[a:b].strip() + ("…" if b < len(par) else "")


def find(paragraphs: list[str]) -> list[Sign]:
    """Every sign in the text, in reading order; one sign per kind and paragraph."""
    out: list[Sign] = []
    for i, par in enumerate(paragraphs):
        for kind, rx in _KINDS:
            m = rx.search(par)
            if m:
                out.append(Sign(kind, _quote(par, m.start(), m.end()), i))
    return out
