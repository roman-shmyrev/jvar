"""Reference list: parsing for the citation check, and verification through the shared status model (refcheck)."""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import refcheck
from .model import CHECKED, FAIL, INFO, MANUAL, PASS, WARN, Check

DOI_RX = refcheck.DOI_RX


@dataclass
class Ref:
    raw: str
    number: int | None
    doi: str | None
    year: str | None
    first_author: str | None



def _sentences(parts) -> str:
    """Join messages into one note. Headlines are written as headings (no final full stop) for the
    browser; in a single line of text each one must end as a sentence or the note runs together."""
    out = []
    for p in parts:
        p = (p or "").strip()
        if p:
            out.append(p if p[-1] in ".!?…:;" else p + ".")
    return " ".join(out)

# hyphens of typeset text (U+2010, U+2011, U+2012) as the ASCII hyphen: "Crowe‐White" is one surname
HYPHENS = str.maketrans({"‐": "-", "‑": "-", "‒": "-"})


def parse(ref_paras: list[str]) -> list[Ref]:
    refs: list[Ref] = []
    for raw in ref_paras:
        raw = raw.strip()
        m = re.match(r"^\s*\[?(\d{1,3})[\].)]\s+", raw)
        # a short line is kept when it is numbered: "47. Sorghum 2024." is still reference 47
        if len(raw) < 20 and not (m and len(raw) > m.end() + 2):
            continue
        number = int(m.group(1)) if m else None
        body = (raw[m.end():] if m else raw).translate(HYPHENS)
        d = refcheck.find_doi(body)
        # the year of publication: "(2020)" or a year set off by punctuation (". 2020.", "Journal. 2017;52",
        # "Cambridge: 2012."), whichever comes first: a year in a title ("by NRC (2001)") comes later, and
        # "GBD 2015 Obesity Collaborators ... 2017." is not a year of publication
        # A Vancouver-style "Journal 2012;108:1-10" is a year of publication too: without it the first year anywhere
        # was taken, "A critique of the 2007 WHO/FAO/UNU report. Br J Nutr 2012;108" gave 2007 (field test,
        # docs/field-test/citfield.py)
        found = [m for m in (re.search(r"\((\d{4}[a-z]?|n\.d\.)\)", body),
                             re.search(r"(?<=[.,:;)]\s)\(?((?:19|20)\d{2}[a-z]?)\)?(?=[.,;:)]|$)", body),
                             re.search(r"(?<=\s)((?:19|20)\d{2}[a-z]?)(?=;\s?\d)", body),
                             # "Journal of Food 2023. doi: ...": the year closes the entry
                             re.search(r"(?<=\s)((?:19|20)\d{2}[a-z]?)(?=\.?\s*(?:doi\b|https?:|$))", body)) if m]
        y = min(found, key=lambda m: m.start()) if found else None
        nd = re.match(r"[^\d]{0,150}?\bn\.d\.(?:-[a-z]\b)?", body)  # "National Institutes of Health (NIH). n.d.-b."
        if nd and (y is None or nd.end() <= y.start()):
            year = re.search(r"n\.d\.(?:-[a-z]\b)?", nd.group(0)).group(0)
        elif y:
            year = y.group(1)
        elif nd:
            year = re.search(r"n\.d\.(?:-[a-z]\b)?", nd.group(0)).group(0)
        else:
            y2 = re.search(r"(?<![\d\-–/:])\b(?:19|20)\d{2}(?:[a-z]\b)?(?!\d)", body)  # not "CXS 210-1999"; "2021a" kept
            year = y2.group(0) if y2 else None
        fa = re.match(r"^\s*(?:(?i:de|van|von|da|del|di|le|la|der|den|al|el|dos|das|du)\s+)*([^\W\d_][\w'’\-]+)", body)
        fa = fa if fa and fa.group(1)[0].isupper() else None  # "Öztürkoğlu", "Ávila-Gámiz", "Çalışkan"
        refs.append(Ref(raw, number, d["doi"], year, fa.group(1) if fa else None))
    return refs


STATUS = {"match": PASS, "mismatch": FAIL, "manual": WARN, "incomplete": WARN, "lookup": INFO}


def verify(refs: list[Ref], online: bool = True, fetch=None, search: bool = False) -> tuple[Check, dict | None]:
    """Returns the check for the report and the full evidence run (same JSON shape as the browser report)."""
    chk = Check("references", "References: DOI lookup and checked fields")
    if not refs:
        chk.add(FAIL, "No reference list found", "Add a 'References' section.")
        return chk.settle(), None
    text = "\n\n".join(re.sub(r"^\s*\[?\d{1,3}[\].)]\s+", "", r.raw) for r in refs)
    if not online:
        for r in refs:
            chk.add(INFO, r.raw, "offline mode: registries not queried", "", "офлайн-режим: реестры не запрашивались")
        chk.summary, chk.summary_ru = "not checked (offline)", "не проверялось (офлайн)"
        return chk.settle(), None
    i18n = refcheck.load_i18n()
    run = refcheck.check_text(text, fetch or refcheck.http_fetch, delay=0.2, search=search)
    for rec in run["records"]:
        en = _sentences(refcheck.render_message(m, "en", i18n) for m in [rec["headline"]] + rec["messages"])
        ru = _sentences(refcheck.render_message(m, "ru", i18n) for m in [rec["headline"]] + rec["messages"])
        for f in refcheck.CHECKED:
            fd = rec["fields"][f]
            if fd["status"] == "differs":
                en += f" {i18n['en']['field'][f]}: in the reference “{fd['source'] or fd['parsed']}”, in the registry “{fd['registry']}”."
                ru += f" {i18n['ru']['field'][f]}: в записи «{fd['source'] or fd['parsed']}», в реестре «{fd['registry']}»."
        level = CHECKED if rec["category"] in ("match", "mismatch") else MANUAL
        chk.add(STATUS[rec["category"]], rec["raw"], (f"DOI {rec['doi']}. " if rec["doi"] else "") + en, level,
                (f"DOI {rec['doi']}. " if rec["doi"] else "") + ru)
    s = run["summary"]
    c = s["counts"]
    chk.summary = (f"{s['records']} references: checked fields match {c['match']}, discrepancies {c['mismatch']}, "
                   f"manual check {c['manual']}, registry check not completed {c['incomplete']}, metadata only {c['lookup']}"
                   + (f"; retracted, withdrawn or with an expression of concern {s['retracted']}" if s.get("retracted") else ""))
    chk.summary_ru = (f"Записей {s['records']}: проверяемые поля совпали {c['match']}, расхождения {c['mismatch']}, "
                      f"ручная проверка {c['manual']}, проверка реестра не завершена {c['incomplete']}, только метаданные {c['lookup']}"
                      + (f"; отозванных, снятых или с выражением обеспокоенности {s['retracted']}" if s.get("retracted") else ""))
    return chk.settle(), run
