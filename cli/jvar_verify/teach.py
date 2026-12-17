"""Checks for teachers: one conclusion per student work and the matching passages across a group.

Used by the teachers' page of the site (it runs this module in the browser with Pyodide, so the files never
leave the teacher's computer; only DOIs go to the registries) and by `python -m jvar_verify.teach`.

Per work:
  composition   headings found, words, tables and figures by caption, the reference list and its DOIs and years
  references    the reference check of jvar-verify: DOIs looked up, title, first author and year compared
  citations     in-text citations against the reference list
  ai_use        whether the work has a statement on the use of AI, and what it names
  ai_signs      traces a chat assistant leaves (aisigns.py) and references whose DOI is not registered or belongs
                to another work: each sign with its quote
  ai_style      a statistical estimate (aistyle.py): the share of the running text whose style resembles AI
                output, with the pieces behind it and the measured error rates; an estimate, not evidence
  lookalike     words with letters swapped for Latin or Greek look-alikes and invisible characters, a known way
                past plagiarism checkers (lookalike.py); matching and the estimate read the text with them put back
  numbers       p-values and table totals, where the work has them
Across works:   similarity.py (matching passages between works and against the texts the teacher adds) and
                shares(): the part of each work found in any other work or comparison text
On request:     opensources.py (open_search below): phrases of a work looked up in Wikipedia and in the full text of
                scientific papers; only then do short phrases of a work leave the computer

Nothing here says that a text was written by AI, or that a work is plagiarised: it shows what was found and where,
with estimates marked as estimates, and the teacher decides.
"""
from __future__ import annotations

import re
from pathlib import Path

from . import aisigns, aistyle, checks, citations, extract, lookalike, opensources, pvalues, refs, sections, similarity, totals

_CAPTION_TAB = re.compile(r"^\s*(?:таблица|табл\.|table)\s+[\dA-ZА-Я][\d.\-–]*", re.I)
_CAPTION_FIG = re.compile(r"^\s*(?:рисунок|рис\.|figure|fig\.)\s+[\dA-ZА-Я][\d.\-–]*", re.I)
_YEAR = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")
# headings of student works that the journal sections do not name: "Глава 1. ...", "1.2 Обзор литературы", "Содержание"
_HEADING = re.compile(r"^\s*(?:глава\s+\d+|chapter\s+\d+|\d+(?:\.\d+){0,2}\.?\s+[^\d\W]|содержание|оглавление|"
                      r"contents|приложени[ея]|appendix)", re.I)


# lines of a title page that are not the title of the work
_TITLE_PAGE = re.compile(r"^\s*(министерство|федеральное|государственное|университет|институт|академия|кафедра|факультет|"
                         r"(курсовая|выпускная|дипломная|квалификационная|контрольная|реферат|отч[её]т)\b|выполнил|"
                         r"проверил|руководитель|студент|группа|санкт|москва|ministry|university|department|faculty|"
                         r"(19|20)\d\d\s*$)", re.I)


def title_of(paragraphs: list[str], fallback: str) -> str:
    return next((p for p in paragraphs[:12] if 20 < len(p) < 300 and not _TITLE_PAGE.match(p)
                 and not _heading_like(p)), fallback)


def _heading_like(par: str) -> bool:
    if len(par) > 120 or len(par.split()) > 14 or par.rstrip().endswith((".", ";", ",")) and len(par.split()) > 6:
        return False
    return bool(sections.classify(par) or _HEADING.match(par))


def composition(ms: extract.Manuscript, sec: dict[str, list[str]], ref_list: list) -> dict:
    heads = [p for p in ms.paragraphs if _heading_like(p)]
    # a table of contents repeats the headings with page numbers: "Глава 1. Обзор литературы 4"
    plain = {h for h in heads if not re.search(r"\s\d{1,3}$", h)}
    heads = [h for h in heads if re.sub(r"\s+\d{1,3}$", "", h) not in plain or h in plain]
    body_words = sum(len(p.split()) for k, ps in sec.items() if k not in ("references", "tables") for p in ps)
    caps_t = sum(1 for p in ms.paragraphs if _CAPTION_TAB.match(p))
    caps_f = sum(1 for p in ms.paragraphs if _CAPTION_FIG.match(p))
    years = [int(r.year) for r in ref_list if r.year and r.year.isdigit()] or \
        [int(m.group(1)) for r in ref_list for m in [_YEAR.search(r.raw)] if m]
    has = {k: bool(sec.get(k)) for k in ("introduction", "conclusion", "references", "ai_use")}
    has["conclusion"] = has["conclusion"] or bool(sec.get("discussion"))
    return {
        "headings": heads[:60],
        "words": body_words,
        "tables": max(caps_t, len(ms.tables)),
        "figures": caps_f,
        "has": has,
        "references": len(ref_list),
        "references_with_doi": sum(1 for r in ref_list if getattr(r, "doi", None)),
        "years": {"min": min(years), "max": max(years), "median": sorted(years)[len(years) // 2]} if years else None,
    }


def _ref_signs(run: dict | None) -> list[dict]:
    """References whose DOI is not registered anywhere, or leads to another work: chatbots invent both."""
    out = []
    for i, rec in enumerate((run or {}).get("records", []), 1):
        code = (rec.get("headline") or {}).get("code")
        if code == "not_in_doi_system":
            out.append({"kind": "doi_not_registered", "n": i, "quote": rec["raw"], "doi": rec.get("doi")})
        elif rec.get("category") == "mismatch":
            diff = [f for f, v in rec["fields"].items() if v.get("status") == "differs"]
            reg = rec["fields"].get("title", {}).get("registry")
            out.append({"kind": "doi_other_work", "n": i, "quote": rec["raw"], "doi": rec.get("doi"),
                        "fields": diff, "registry_title": reg})
    return out


# service markers that name the chat service they come from; a reply phrase names none
_BOTS = (("ChatGPT", re.compile(r"chatgpt|openai|oaicite|contentReference|citeturn|turn\d+(?:search|news|view)|【\d", re.I)),
         ("Copilot", re.compile(r"copilot", re.I)),
         ("Perplexity", re.compile(r"perplexity", re.I)))


def bot(quote: str) -> str | None:
    """The chat service a marker belongs to, when the marker itself says so."""
    return next((name for name, rx in _BOTS if rx.search(quote)), None)


def analyse(path: str | Path, name: str | None = None, online: bool = True, fetch=None) -> dict:
    """The conclusion for one work, as plain data (JSON-ready)."""
    ms = extract.load(path)
    sec = sections.split(ms.paragraphs)
    ref_list = refs.parse(sec.get("references", []))
    ref_check, ref_run = refs.verify(ref_list, online=online, fetch=fetch)
    running = "\n".join(p for k, ps in sec.items() if k != "references" for p in ps)
    body = running + "\n" + "\n".join(" ".join(row) for t in ms.tables for row in t)
    cit = citations.check(body, ref_list, order_text=running)
    disc = checks.disclosure(ms.text, sec, [])
    ai_item = next((i for i in disc.items if i.label == "AI-use statement"), None)
    numbers = [c for c in (pvalues.check(ms.text + "\n" + "\n".join(" ".join(r) for t in ms.tables for r in t)),
                           totals.check(ms.tables + ms.md_tables)) if c is not None]
    signs = [{"kind": s.kind, "quote": s.quote, "paragraph": s.paragraph, **({"bot": b} if (b := bot(s.quote)) else {})}
             for s in aisigns.find(ms.paragraphs)]
    from dataclasses import asdict
    return {
        "name": name or Path(path).name,
        "title": title_of(ms.paragraphs, Path(path).stem),
        "composition": composition(ms, sec, ref_list),
        "references": asdict(ref_check),
        "reference_evidence": ref_run,
        "citations": asdict(cit),
        "ai_use": {"section": bool(sec.get("ai_use")), "found": bool(ai_item and ai_item.status == "pass"),
                   "item": asdict(ai_item) if ai_item else None},
        "ai_signs": signs + _ref_signs(ref_run),
        "ai_style": aistyle.estimate(similarity.body(ms.paragraphs)),
        "lookalike": lookalike.find(ms.paragraphs),
        "numbers": [asdict(c) for c in numbers],
        "_paragraphs": ms.paragraphs,
    }


def compare(works: list[dict], sources: list[tuple[str, list[str]]] | None = None,
            common: list[list[str]] | None = None) -> list[dict]:
    """Matching passages between the analysed works and against (name, paragraphs) sources the teacher added."""
    docs = [similarity.prepare(w["name"], similarity.body(w["_paragraphs"])) for w in works]
    src = [similarity.prepare(n, similarity.body(p)) for n, p in (sources or [])]
    com = [similarity.prepare("common", p) for p in (common or [])]
    by = {d.name: d for d in docs + src}
    out = []
    for m in similarity.group(docs, src, com):
        a, b = by[m.a], by[m.b]
        out.append({"a": m.a, "b": m.b, "b_is_source": any(m.b == s.name for s in src),
                    "share_a": round(m.share_a, 4), "share_b": round(m.share_b, 4),
                    "a_words": a.size, "b_words": b.size,
                    "a_spans": [[p.a_start, p.a_end] for p in m.passages],
                    "b_spans": [[p.b_start, p.b_end] for p in m.passages],
                    "passages": [{"words": p.words, "edited": not p.exact, "a": similarity.passage_text(a, p.a_start, p.a_end),
                                  "b": similarity.passage_text(b, p.b_start, p.b_end)} for p in m.passages]})
    return out


def shares(pairs: list[dict]) -> dict[str, float]:
    """Per work: the share of its words that match any other work or comparison text (overlaps counted once)."""
    cover: dict[str, set[int]] = {}
    size: dict[str, int] = {}
    for m in pairs:
        for side in ("a", "b"):
            name = m[side]
            size[name] = m[side + "_words"]
            got = cover.setdefault(name, set())
            for s, e in m[side + "_spans"]:
                got.update(range(s, e))
    return {n: round(len(c) / size[n], 4) if size[n] else 0.0 for n, c in cover.items()}


def open_search(work: dict, works: list[dict], common: list[list[str]] | None = None, key: str = ""):
    """Generator of addresses for opensources.search: one work, without the text given to the whole group."""
    docs = [similarity.prepare(w["name"], similarity.body(w["_paragraphs"])) for w in works]
    skip = similarity.common_shingles([similarity.prepare("common", p) for p in (common or [])]) \
        | similarity.template_shingles(docs)
    doc = similarity.prepare(work["name"], similarity.body(work["_paragraphs"]))
    return opensources.search(doc, skip, key)


def public(work: dict) -> dict:
    return {k: v for k, v in work.items() if not k.startswith("_")}
