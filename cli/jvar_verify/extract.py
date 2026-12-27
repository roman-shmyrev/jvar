"""Load a manuscript (docx / pdf / md / txt) into a list of paragraphs."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from . import pdffont


@dataclass
class Manuscript:
    path: Path
    paragraphs: list[str]
    tables: list[list[list[str]]] = field(default_factory=list)
    # tables of a Markdown/text manuscript; kept apart from `tables` because their text is already in the paragraphs
    md_tables: list[list[list[str]]] = field(default_factory=list)
    # the paragraphs as the citation check reads them: superscript citation numbers of a .docx written as "[3]";
    # None when they are the paragraphs themselves
    cite_paragraphs: list[str] | None = None
    cite_tables: list[list[list[str]]] | None = None  # the same for table cells

    @property
    def text(self) -> str:
        return "\n".join(self.paragraphs)


_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
# a superscript that is a citation: "1", "2,3", "4-6", "1, 3–5" (not "0", "-1", "3+", "2a")
_SUP_CITE = re.compile(r"\d{1,3}(?:\s*[,–\-]\s*\d{1,3})*")
# units and one-letter variables that are squared or cubed: m², cm³, µm³, R², x²
_UNITS = {"m", "cm", "mm", "dm", "km", "nm", "um", "μm", "µm", "ft", "in", "ml", "mL", "dl", "dL", "L", "s", "g"}
_VARIABLES = set("abcdefghijklmnopqrstuvwxyz") | set("RXYZKχσ")


def _numbering(d) -> dict[tuple[str, str], str]:
    """(numId, ilvl) -> number format ("decimal", "bullet", ...) from the numbering part of a .docx."""
    try:
        root = d.part.numbering_part.element
    except (KeyError, NotImplementedError, AttributeError):
        return {}
    abstract = {}
    for a in root.iter(_W + "abstractNum"):
        for lvl in a.iter(_W + "lvl"):
            fmt = lvl.find(_W + "numFmt")
            abstract[(a.get(_W + "abstractNumId"), lvl.get(_W + "ilvl"))] = fmt.get(_W + "val") if fmt is not None else ""
    out = {}
    for n in root.iter(_W + "num"):
        ref = n.find(_W + "abstractNumId")
        if ref is None:
            continue
        for (aid, ilvl), fmt in abstract.items():
            if aid == ref.get(_W + "val"):
                out[(n.get(_W + "numId"), ilvl)] = fmt
    return out


def _num_pr(p):
    """numPr of a paragraph, its own or its style's (Word's "List Number" style)."""
    ppr = p._p.pPr
    if ppr is not None and ppr.numPr is not None:
        return ppr.numPr
    st = p.style
    while st is not None:
        sppr = st.element.pPr
        if sppr is not None and sppr.numPr is not None:
            return sppr.numPr
        st = st.base_style
    return None


def _superscript(run) -> bool:
    if run.font.superscript:
        return True
    st = run.style
    while st is not None:
        if getattr(st.font, "superscript", None):
            return True
        st = st.base_style
    return False


def cite_join(segments) -> str:
    """Text from (text, is_superscript) pieces, superscript citation numbers in brackets: "as reported³⁻⁵." ->
    "as reported[3-5].". A superscript of digits is a citation unless it is
    - a power of ten: 10⁵, 1.2 × 10¹²;
    - the square or cube of a unit or a one-letter variable: m², cm³, µm³, R², x²;
    - the mass number of an isotope, written before the symbol: ¹²⁹Xe, ¹³C;
    signs ("cm⁻¹", "Fe³⁺") never match. Citations may follow a word, a number ("37 °C³⁹", "in 2045¹"),
    punctuation or a space ("as in peptides ⁴⁴")."""
    pieces: list[list] = []  # adjacent pieces of the same kind joined: Word may split "1,2" into three runs
    for t, sup in segments:
        if not t:
            continue
        if pieces and pieces[-1][1] == bool(sup):
            pieces[-1][0] += t
        else:
            pieces.append([t, bool(sup)])
    out = ""
    for i, (t, sup) in enumerate(pieces):
        num = t.strip()
        if sup and _SUP_CITE.fullmatch(num):
            after = pieces[i + 1][0] if i + 1 < len(pieces) else ""
            m = re.search(r"(\S+)\s*$", out)
            last = m.group(1) if m else ""
            word = re.search(r"([^\W\d_]+|\d+)\W*$", last)
            word = word.group(1) if word else ""
            power = re.fullmatch(r"(?:.*[×x·*∙])?10", last) is not None and not out[-1:].isspace()
            square = num in ("2", "3") and not out[-1:].isspace() and (word in _UNITS or word in _VARIABLES)
            isotope = re.match(r"[^\W\d_]", after) is not None
            if not (power or square or isotope):  # alone in a table cell: a citation too
                out = (out.rstrip() if not re.search(r"\][,;]\s*$", out) else out) + "[" + num + "]"
                continue
        out += t
    return out


def _cite_text(p) -> str:
    return cite_join((r.text, _superscript(r)) for r in p.runs)


def _from_docx(path: Path) -> Manuscript:
    import docx  # python-docx

    d = docx.Document(str(path))
    fmts = _numbering(d)
    counters: dict[tuple[str, str], int] = {}
    paras, cites = [], []
    for p in d.paragraphs:
        text, cite = p.text, None
        if not text.strip():
            continue
        # an automatically numbered list ("1." made by Word) has no number in its text: a reference list
        # numbered this way would not be read as numbered
        npr = _num_pr(p)
        if npr is not None and npr.numId is not None:
            key = (str(npr.numId.val), str(npr.ilvl.val if npr.ilvl is not None else 0))
            if fmts.get(key) == "decimal" and not re.match(r"\s*\[?\d{1,3}[\].)]\s", text):
                counters[key] = counters.get(key, 0) + 1
                text = f"{counters[key]}. {text.strip()}"
        if any(_superscript(r) for r in p.runs):
            cite = _cite_text(p)
            if text != p.text:
                cite = text[: len(text) - len(p.text.strip())] + cite.strip()
        paras.append(text.strip())
        cites.append((cite if cite is not None else text).strip())
    tables = [[[c.text.strip() for c in row.cells] for row in t.rows] for t in d.tables]
    cite_tables = [[["\n".join(_cite_text(q) for q in c.paragraphs).strip() for c in row.cells] for row in t.rows]
                   for t in d.tables]
    return Manuscript(path, paras, tables, cite_paragraphs=cites if cites != paras else None,
                      cite_tables=cite_tables if cite_tables != tables else None)


def _from_pdf(path: Path) -> Manuscript:
    import pymupdf

    doc = pymupdf.open(str(path))
    lines: list[str] = []
    pages = [page.get_text("dict")["blocks"] for page in doc]
    spans = [sp for blocks in pages for b in blocks for ln in b.get("lines", ()) for sp in ln["spans"]]
    table = pdffont.shift_map("".join(sp["text"] for sp in spans))    # a broken font map: letters shifted
    for sp in spans if table else ():
        sp["text"] = pdffont.unshift(sp["text"], table)
    for blocks in pages:
        first = True
        for block in blocks:
            if block.get("type", 0) != 0:          # an image block
                continue
            rows = [("".join(sp["text"] for sp in ln["spans"]), _style(ln["spans"])) for ln in block["lines"]]
            for part in _split_block(rows):
                txt = re.sub(r"\s+", " ", part).strip()
                # drop bare line numbers / page numbers
                if not txt or re.fullmatch(r"[\d\s\-–—]+", txt):
                    continue
                if lines and _continues(lines[-1], txt, first):
                    prev = lines[-1]
                    lines[-1] = (prev[:-1] + txt if re.search(r"[A-Za-zА-Яа-яЁё]-$", prev) and txt[:1].islower()
                                 else prev + " " + txt)
                else:
                    lines.append(txt)
                first = False
    return Manuscript(path, lines)


_END = re.compile(r"[.!?:;»\")]$")


def _style(spans: list) -> tuple[str, float] | None:
    """The font and size of most letters on a line; None when the line has no letters."""
    count: dict[tuple[str, float], int] = {}
    for sp in spans:
        n = len(re.sub(r"[^A-Za-zА-Яа-яЁё]", "", sp.get("text", "")))
        if n:
            key = (sp.get("font", ""), round(float(sp.get("size", 0)), 1))
            count[key] = count.get(key, 0) + n
    return max(count, key=count.get) if count else None


def _split_block(rows: list[tuple[str, tuple[str, float] | None]]) -> list[str]:
    """Split a PDF block where a heading sits on top of its paragraph.

    Word often puts a heading and the paragraph under it into one block; read as one
    line, "Список литературы Labuza TP …" hid the reference list and the AI-use
    statement from the section search (18.12.2026). A run of lines in bold or in a
    larger size than the rest of the block, at most 200 characters, is a paragraph of
    its own; everything else in the block stays together.
    """
    runs: list[list] = []                      # [style, [texts]]
    for text, style in rows:
        if not text.strip():
            continue
        if runs and (style is None or runs[-1][0] is None or style == runs[-1][0]):
            runs[-1][1].append(text)
            runs[-1][0] = runs[-1][0] or style
        else:
            runs.append([style, [text]])
    if len(runs) < 2:
        return [" ".join(t for r in runs for t in r[1])]
    body = min(r[0][1] for r in runs if r[0])

    def heading(r) -> bool:
        font, size = r[0] or ("", body)
        return len(" ".join(r[1])) <= 200 and (size > body + 0.5 or bool(re.search(r"bold|black|heavy|semibold", font, re.I)))

    parts: list[str] = []
    glue = False                               # may the next run join the last part?
    for r in runs:
        text = " ".join(r[1])
        if heading(r):
            parts.append(text)
            glue = False
        elif glue:
            parts[-1] += " " + text
        else:
            parts.append(text)
            glue = True
    return parts


def _continues(prev: str, txt: str, page_start: bool) -> bool:
    """Is this block the rest of the previous one?

    A paragraph carried over to the next page comes as two blocks; so does a heading
    or a title over two lines. Without joining them the second half looks like a new
    paragraph, and a chapter would seem to start at every page (18.12.2026).
    """
    if _END.search(prev) or re.search(r"(\.{4,}|…{2,}|_{4,})\s*\d{1,3}$", prev):
        return False
    if txt[:1].islower():                          # the sentence goes on
        return True
    letters = lambda t: re.sub(r"[^A-Za-zА-Яа-яЁё]", "", t)
    upper = lambda t: len(letters(t)) >= 4 and letters(t).isupper()
    numbered = re.match(r"\s*(\d+(\.\d+)*\.?\s+[А-ЯЁA-Z]|(глава|chapter|приложение|appendix)\b)", txt, re.I)
    if page_start:                                 # a long paragraph broken by the page, not a heading
        return len(prev) > 200 and not numbered and not upper(txt) and len(txt) > 80
    # a heading typed in capitals over two lines; a new numbered heading starts afresh
    return upper(prev) and upper(txt) and len(prev) > 40 and not numbered


def _md_tables(raw: str) -> list[list[list[str]]]:
    """Markdown pipe tables (| a | b |), without the |---| separator line."""
    tables, cur = [], []
    for line in raw.splitlines() + [""]:
        t = line.strip()
        if t.startswith("|") and t.count("|") >= 2:
            cells = [c.strip() for c in t.strip("|").split("|")]
            if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                cur.append(cells)
        elif cur:
            tables.append(cur)
            cur = []
    return [t for t in tables if len(t) >= 2]


def _from_text(path: Path) -> Manuscript:
    raw = path.read_text(encoding="utf-8", errors="replace")
    # paragraphs separated by blank lines; strip markdown heading marks
    paras = [re.sub(r"^#+\s*", "", p.strip()) for p in re.split(r"\n\s*\n", raw) if p.strip()]
    return Manuscript(path, [re.sub(r"\s*\n\s*", " ", p) for p in paras], md_tables=_md_tables(raw))


def load(path: str | Path) -> Manuscript:
    p = Path(path)
    ext = p.suffix.lower()
    if ext == ".docx":
        return _from_docx(p)
    if ext == ".pdf":
        return _from_pdf(p)
    if ext in (".md", ".txt"):
        return _from_text(p)
    raise ValueError(f"Unsupported file type: {ext} (use .docx, .pdf, .md or .txt)")
