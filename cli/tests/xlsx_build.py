"""Minimal .xlsx writer for the recalculation tests.

openpyxl cannot save a formula together with its cached result, and real files saved by Excel carry both.
This writer produces a valid workbook in which every formula cell has an explicit cached value (or none),
so a test controls exactly what "the value saved in the file" is.

    build(path, {"Data": {"A1": 2, "A2": ("=A1*3", 6), "A3": ("=A2+1", None), "B1": "label"}})
"""
from __future__ import annotations

import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

CT = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
{sheets}
</Types>"""
RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""
WB = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheets>{sheets}</sheets>
</workbook>"""
WB_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rels}</Relationships>"""
SHEET = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{rows}</sheetData></worksheet>"""


def _key(ref: str) -> tuple[int, int]:
    col, row = re.match(r"([A-Z]+)(\d+)$", ref).groups()
    n = 0
    for ch in col:
        n = n * 26 + ord(ch) - 64
    return int(row), n


def _cell(ref: str, v) -> str:
    if isinstance(v, tuple):
        formula, cached = v
        f = f"<f>{escape(formula.lstrip('='))}</f>"
        if cached is None:
            return f'<c r="{ref}">{f}</c>'
        if isinstance(cached, str):
            return f'<c r="{ref}" t="str">{f}<v>{escape(cached)}</v></c>'
        return f'<c r="{ref}">{f}<v>{cached!r}</v></c>'
    if isinstance(v, str):
        return f'<c r="{ref}" t="inlineStr"><is><t>{escape(v)}</t></is></c>'
    return f'<c r="{ref}"><v>{v!r}</v></c>'


def build(path: Path, sheets: dict[str, dict[str, object]]) -> Path:
    path = Path(path)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        names = list(sheets)
        z.writestr("[Content_Types].xml", CT.format(sheets="".join(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for i in range(1, len(names) + 1))))
        z.writestr("_rels/.rels", RELS)
        z.writestr("xl/workbook.xml", WB.format(sheets="".join(
            f'<sheet name="{escape(n, {chr(34): "&quot;"})}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(names, 1))))
        z.writestr("xl/_rels/workbook.xml.rels", WB_RELS.format(rels="".join(
            f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
            for i in range(1, len(names) + 1))))
        for i, n in enumerate(names, 1):
            rows: dict[int, list[str]] = {}
            for ref in sorted(sheets[n], key=_key):
                rows.setdefault(_key(ref)[0], []).append(_cell(ref, sheets[n][ref]))
            z.writestr(f"xl/worksheets/sheet{i}.xml", SHEET.format(rows="".join(
                f'<row r="{r}">{"".join(cs)}</row>' for r, cs in sorted(rows.items()))))
    return path
