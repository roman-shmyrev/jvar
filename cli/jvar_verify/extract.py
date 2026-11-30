"""Load a manuscript (docx / pdf / md / txt) into a list of paragraphs."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Manuscript:
    path: Path
    paragraphs: list[str]
    tables: list[list[list[str]]] = field(default_factory=list)
    # tables of a Markdown/text manuscript; kept apart from `tables` because their text is already in the paragraphs
    md_tables: list[list[list[str]]] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(self.paragraphs)


def _from_docx(path: Path) -> Manuscript:
    import docx  # python-docx

    d = docx.Document(str(path))
    paras = [p.text.strip() for p in d.paragraphs if p.text.strip()]
    tables = [[[c.text.strip() for c in row.cells] for row in t.rows] for t in d.tables]
    return Manuscript(path, paras, tables)


def _from_pdf(path: Path) -> Manuscript:
    import pymupdf

    doc = pymupdf.open(str(path))
    lines: list[str] = []
    for page in doc:
        for block in page.get_text("blocks"):
            txt = re.sub(r"\s+", " ", block[4]).strip()
            # drop bare line numbers / page numbers
            if txt and not re.fullmatch(r"[\d\s]+", txt):
                lines.append(txt)
    return Manuscript(path, lines)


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
