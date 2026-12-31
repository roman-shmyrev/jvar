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
  misspell      the same word spelled two ways in the work (misspell.py): slips put in on purpose to look human or to
                break matching look like this, and so do the slips of people who spell badly
  parts         the chapters of the work (top-level headings) with their words and the share that reads like AI;
                every quote (signs, pieces, matching passages, misspellings) says which chapter and paragraph it is in
  word_file     what a .docx keeps about its making (wordfile.py): editing sessions, minutes, dates, names, styles and
                links brought along from a chat; facts of the file, not a judgement
  questions     questions for the talk with the student, each tied to a place in the work (questions.py)
  numbers       p-values and table totals, where the work has them
Across works:   same_file(): works whose files grew out of one file (text from the same editing sessions);
                similarity.py (matching passages between works and against the texts the teacher adds) and
                shares(): the part of each work found in any other work or comparison text
On request:     opensources.py (open_search below): phrases of a work looked up in Wikipedia and in the full text of
                scientific papers; only then do short phrases of a work leave the computer

Nothing here says that a text was written by AI, or that a work is plagiarised: it shows what was found and where,
with estimates marked as estimates, and the teacher decides.
"""
from __future__ import annotations

import re
from pathlib import Path

from . import aisigns, aistyle, checks, citations, extract, lookalike, misspell, opensources, pvalues, questions, refs, sections, similarity, totals, wordfile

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
    for i, p in enumerate(paragraphs[:12]):
        if 20 < len(p) < 300 and not _TITLE_PAGE.match(p) and not _heading_like(p):
            # a title over two centred lines of a PDF comes as two paragraphs, the second in lower case
            nxt = paragraphs[i + 1] if i + 1 < len(paragraphs) else ""
            if nxt[:1].islower() and len(nxt) < 150 and not _TITLE_PAGE.match(nxt):
                return p + " " + nxt
            return p
    return fallback


def _heading_like(par: str) -> bool:
    if len(par) > 120 or len(par.split()) > 14 or par.rstrip().endswith((".", ";", ",")) and len(par.split()) > 6:
        return False
    return bool(sections.classify(par) or _HEADING.match(par))


def composition(ms: extract.Manuscript, sec: dict[str, list[str]], ref_list: list) -> dict:
    heads = [p for p in ms.paragraphs if _heading_like(p)]
    # a table of contents repeats the headings with page numbers: "Глава 1. Обзор литературы 4"
    # ... or with dot leaders: "Введение ........ 3"; those are dropped when the heading itself is found
    toc = re.compile(r"(?:\s|[.…_·]{2,})\s*\d{1,3}$")
    plain = {h.strip().lower() for h in heads if not toc.search(h)}
    heads = [h for h in heads if not toc.search(h) or toc.sub("", h).strip(" .…_·").lower() not in plain]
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


_SUBHEAD = re.compile(r"^\s*\d+\.\d+")
MIN_PART = 100   # words: a shorter "chapter" is a list or a stray heading and stays with the one before


def body_index(paragraphs: list[str]) -> tuple[list[str], list[int]]:
    """similarity.body() with, for each of its paragraphs, the index of that paragraph in the document."""
    body = similarity.body(paragraphs)
    idx, pos = [], {}
    for p in body:
        start = pos.get(p, 0)
        # a heading set in the line of its text ("Аннотация. В работе ...") is cut off by sections.split: such a
        # paragraph is found by its tail. One that is not found at all keeps the place of the one before it.
        i = next((i for i in range(start, len(paragraphs)) if paragraphs[i] == p), None)
        if i is None:
            i = next((i for i, q in enumerate(paragraphs) if q == p), None)
        if i is None:
            i = next((i for i, q in enumerate(paragraphs) if q.rstrip().endswith(p.strip())), idx[-1] if idx else 0)
        pos[p] = i + 1
        idx.append(i)
    return body, idx


def parts(paragraphs: list[str], body_idx: list[int]) -> list[dict]:
    """Chapters: runs of paragraphs under one top-level heading ("Введение", "Глава 1", "2 Методы", "Заключение";
    not "1.2 ..."), each with the document indices it covers. Only running text counts towards a chapter's words."""
    in_body = set(body_idx)
    heads = [i for i, p in enumerate(paragraphs) if _heading_like(p) and not _SUBHEAD.match(p)
             and not re.search(r"\d\s*$", p) and not p.rstrip().endswith((".", ";", ",", ":"))]
    out: list[dict] = []
    for k, h in enumerate(heads):
        end = heads[k + 1] if k + 1 < len(heads) else len(paragraphs)
        words = sum(len(paragraphs[i].split()) for i in range(h + 1, end) if i in in_body)
        if words < MIN_PART and out:
            out[-1]["end"] = end
            out[-1]["words"] += words
            continue
        if words < MIN_PART:
            continue
        out.append({"title": paragraphs[h].strip(), "start": h, "end": end, "words": words})
    return out


def where(i: int, chapters: list[dict], paragraphs: list[str]) -> dict:
    """{"paragraph": document index, "part": chapter title, "n": paragraph number in the chapter, headings not counted}."""
    for c in chapters:
        if c["start"] <= i < c["end"]:
            n = sum(1 for j in range(c["start"] + 1, i + 1) if not _heading_like(paragraphs[j]))
            return {"paragraph": i, "part": c["title"], "n": max(1, n)}
    return {"paragraph": i}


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
    body, bidx = body_index(ms.paragraphs)
    chapters = parts(ms.paragraphs, bidx)
    loc = lambda i: where(i, chapters, ms.paragraphs)  # noqa: E731
    signs = [{"kind": s.kind, "quote": s.quote, **loc(s.paragraph), **({"bot": b} if (b := bot(s.quote)) else {})}
             for s in aisigns.find(ms.paragraphs)]
    made = wordfile.trace(path, bidx)
    for s in (made.pop("signs") if made else []):
        signs.append({**s, **(loc(s["paragraph"]) if s["paragraph"] is not None else {}),
                      **({"bot": b} if not s.get("bot") and (b := bot(s["quote"])) else {})})
    style = aistyle.estimate(body)
    if style.get("applies"):
        for f in style["flagged"]:
            f.update(loc(bidx[f["paragraph"]]))
        per = style.pop("per_paragraph")
        by_part = []
        for c in chapters:
            w = sum(per[k][0] for k, i in enumerate(bidx) if c["start"] < i < c["end"])
            f = sum(per[k][1] for k, i in enumerate(bidx) if c["start"] < i < c["end"])
            if w:
                by_part.append({"title": c["title"], "words": w, "flagged": f, "share": round(f / w, 3)})
        style["by_part"] = by_part if len(by_part) >= 2 else []
    spell = misspell.find(body)
    for q in spell["pairs"]:
        q.update(loc(bidx[q["paragraph"]]))
    asked = questions.content(ms.paragraphs, bidx, chapters, sec.get("conclusion", []), 
                              {r.number: r.raw for r in ref_list if r.number} or {i: r.raw for i, r in enumerate(ref_list, 1)})
    for q in asked:
        if "paragraph" in q:
            q.update(loc(q["paragraph"]))
    from dataclasses import asdict
    work = {
        "name": name or Path(path).name,
        "title": title_of(ms.paragraphs, Path(path).stem),
        "composition": composition(ms, sec, ref_list),
        "references": asdict(ref_check),
        "reference_evidence": ref_run,
        "citations": asdict(cit),
        "ai_use": {"section": bool(sec.get("ai_use")), "found": bool(ai_item and ai_item.status == "pass"),
                   "item": asdict(ai_item) if ai_item else None},
        "ai_signs": signs + _ref_signs(ref_run),
        "ai_style": style,
        "lookalike": lookalike.find(ms.paragraphs),
        "misspell": spell,
        "parts": [{"title": c["title"], "words": c["words"]} for c in chapters],
        "numbers": [asdict(c) for c in numbers],
        "word_file": {k: v for k, v in made.items() if not k.startswith("_")} if made else None,
        "_sessions": made["_sessions"] if made else {},
        "_paragraphs": ms.paragraphs,
        "_content": asked,
    }
    work["questions"] = questions.make(work)
    return work


def compare(works: list[dict], sources: list[tuple[str, list[str]]] | None = None,
            common: list[list[str]] | None = None) -> list[dict]:
    """Matching passages between the analysed works and against (name, paragraphs) sources the teacher added."""
    docs, locs = [], {}
    for w in works:
        body, bidx = body_index(w["_paragraphs"])
        chapters = parts(w["_paragraphs"], bidx)
        docs.append(similarity.prepare(w["name"], body))
        locs[w["name"]] = (bidx, chapters, w["_paragraphs"])
    src = [similarity.prepare(n, similarity.body(p)) for n, p in (sources or [])]

    def at(d, word: int) -> dict:
        if d.name not in locs or not d.spans:
            return {}
        bidx, chapters, paras = locs[d.name]
        return where(bidx[d.spans[word][0]], chapters, paras)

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
                                  "b": similarity.passage_text(b, p.b_start, p.b_end),
                                  "a_where": at(a, p.a_start), "b_where": at(b, p.b_start)} for p in m.passages]})
    return out


def same_file(works: list[dict], common: list[str | Path] | None = None) -> list[dict]:
    """Works whose files grew out of one file; `common`: paths of the forms given to the whole group."""
    forms = [t["_sessions"] for p in (common or []) if (t := wordfile.trace(p))]
    return wordfile.same_file([(w["name"], w["_sessions"]) for w in works], forms)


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
