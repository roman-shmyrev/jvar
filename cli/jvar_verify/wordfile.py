"""What a .docx keeps about how it was made. Facts of the file, not a judgement of who wrote the text.

Word stores, besides the text:
  - the name of the style of a pasted paragraph. Text copied from a web page brings the name of the page's own style
    along, and two chat services name theirs after themselves: "ds-markdown-paragraph" (DeepSeek) and
    "font-claude-..." (Claude). The name stays in the file after the text is reformatted. "ng-star-inserted" is left by
    Gemini, but by other sites built with Angular as well, so it is reported as pasted from the web, not as a sign;
  - the target of a link, which can carry "utm_source=chatgpt.com" while the visible text of the link does not;
  - editing sessions: Word gives every period between two savings a random number (rsid) and marks the text entered in
    it. A text put together over weeks has many; a text pasted at once has one. Two files with text from the same
    session grew out of one file: Word gives inserted text a new number, so only a copy of the file keeps the old ones;
  - minutes the file was open for editing, the number of savings, the dates, the author and who saved it last.

Checked on files made with Word 16; the tests repeat their XML. The number of the paragraph
mark (w:rsidR of w:p) is not used: it can come from the template and be the same in unrelated files.

What it cannot do: Google Docs, LibreOffice and many converters write no sessions, saving under a new name or sending
through a messenger can reset the minutes, and all of it is missing when a student moves the text into a new file. A
single session is not a fault: people paste their own chapters into the final file.
"""
from __future__ import annotations

import re
from pathlib import Path

from .aisigns import _MARKER_RX

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
BOT_STYLES = (("DeepSeek", re.compile(r"^ds-markdown", re.I)), ("Claude", re.compile(r"^font-claude", re.I)))
WEB_STYLE = re.compile(r"^ng-star-inserted", re.I)
TYPING = 100         # words a minute nobody types for long
MIN_SHARED = 40      # words from common sessions, in each of two works


def _style_names(d) -> dict[str, str]:
    return {s.get(W + "styleId"): (s.find(W + "name").get(W + "val") if s.find(W + "name") is not None else "")
            for s in d.styles.element.iter(W + "style")}


def _session(run, par) -> str | None:
    """The session a run was typed in: its own number, else the default of its paragraph."""
    v = run.get(W + "rsidR") or par.get(W + "rsidRDefault")
    return v if v and v.strip("0") else None


def _int(x) -> int | None:
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def _app(d) -> dict:
    """Application and TotalTime from docProps/app.xml."""
    for part in d.part.package.iter_parts():
        if str(part.partname) == "/docProps/app.xml":
            t = part.blob.decode("utf-8", "replace")
            get = lambda k: (re.search(rf"<{k}>([^<]*)</{k}>", t) or [None, None])[1]  # noqa: E731
            return {"application": get("Application"), "minutes": _int(get("TotalTime"))}
    return {"application": None, "minutes": None}


def trace(path: str | Path, body: list[int] | None = None) -> dict | None:
    """Facts of one .docx (None for other files). `body`: numbers of the running-text paragraphs, counted over the
    non-empty ones as extract.load does; sessions are counted in them only, so a title page from a form is left out."""
    if Path(path).suffix.lower() != ".docx":
        return None
    import docx

    d = docx.Document(str(path))
    names = _style_names(d)
    pars = [p for p in d.paragraphs if p.text.strip()]
    keep = set(range(len(pars)) if body is None else body)
    sessions: dict[str, int] = {}
    words = 0
    styles: dict[str, dict] = {}
    signs: list[dict] = []
    for i, p in enumerate(pars):
        el = p._p
        used = {names.get(s.get(W + "val"), "") for s in el.iter(W + "pStyle", W + "rStyle")}
        n = len(p.text.split())
        for name in used:
            bot = next((b for b, rx in BOT_STYLES if rx.match(name)), None)
            if bot or WEB_STYLE.match(name):
                s = styles.setdefault(name, {"style": name, "bot": bot, "words": 0, "paragraph": i, "quote": p.text.strip()[:160]})
                s["words"] += n
        for h in el.iter(W + "hyperlink"):
            rel = d.part.rels.get(h.get(R_ID) or "")
            if rel is not None and rel.is_external and _MARKER_RX.search(rel.target_ref) and rel.target_ref not in p.text:
                signs.append({"kind": "word_link", "quote": rel.target_ref[:200], "paragraph": i})
        if i in keep:
            words += n
            got: dict[str, int] = {}
            for r in el.iter(W + "r"):
                s = _session(r, el)
                if s:
                    got[s] = got.get(s, 0) + sum(len(t.text or "") for t in r.iter(W + "t"))
            total = sum(got.values())
            for s, c in got.items():
                sessions[s] = sessions.get(s, 0) + n * c / total if total else sessions.get(s, 0)
    for name in names.values():        # pasted, then given another style: the name is still in the file
        bot = next((b for b, rx in BOT_STYLES if rx.match(name)), None)
        if bot and name not in styles:
            styles[name] = {"style": name, "bot": bot, "words": 0, "paragraph": None, "quote": ""}
    for s in styles.values():
        if s["bot"]:
            signs.append({"kind": "word_style", "bot": s["bot"], "quote": s["quote"], "style": s["style"],
                          "words": s["words"], "paragraph": s["paragraph"]})
    c = d.core_properties
    app = _app(d)
    real = {k: round(v) for k, v in sessions.items() if round(v) > 0}
    top = max(real.values(), default=0)
    known = sum(real.values())
    fast = bool(app["minutes"] and words >= 1000 and "word" in (app["application"] or "").lower() and words / app["minutes"] > TYPING)
    return {
        **app, "author": (c.author or "").strip(), "last_saved_by": (c.last_modified_by or "").strip(),
        "created": c.created.strftime("%Y-%m-%d") if c.created else None,
        "modified": c.modified.strftime("%Y-%m-%d") if c.modified else None,
        "savings": c.revision or None, "words": words, "fast": fast,
        "sessions": len(real), "largest_session": {"words": top, "share": round(top / known, 3)} if known else None,
        "web_styles": [{"style": s["style"], "words": s["words"]} for s in styles.values() if not s["bot"]],
        "signs": signs, "_sessions": real,
    }


def same_file(works: list[tuple[str, dict[str, int]]], common: list[dict[str, int]] | None = None) -> list[dict]:
    """Pairs of works with text from the same editing sessions: they grew out of one file. `common`: the sessions of
    a form given to the whole group, left out."""
    skip = {k for c in (common or []) for k in c}
    out = []
    for i, (a, sa) in enumerate(works):
        for b, sb in works[i + 1:]:
            both = (set(sa) & set(sb)) - skip
            wa, wb = sum(sa[k] for k in both), sum(sb[k] for k in both)
            if min(wa, wb) >= MIN_SHARED:
                out.append({"a": a, "b": b, "sessions": len(both), "a_words": wa, "b_words": wb})
    return out
