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

def parse(ref_paras: list[str]) -> list[Ref]:
    refs: list[Ref] = []
    for raw in ref_paras:
        raw = raw.strip()
        if len(raw) < 20:
            continue
        m = re.match(r"^\s*\[?(\d{1,3})[\].)]\s+", raw)
        number = int(m.group(1)) if m else None
        body = raw[m.end():] if m else raw
        d = refcheck.find_doi(body)
        y = re.search(r"\((\d{4}[a-z]?|n\.d\.)\)", body)
        if y:
            year = y.group(1)
        else:
            y2 = re.search(r"\b(?:19|20)\d{2}\b", body)
            year = y2.group(0) if y2 else None
        fa = re.match(r"^\s*(?:(?:de|van|von|da|del|di|le|la|der|den)\s+)*([A-ZА-ЯЁ][\w'’\-]+)", body)
        refs.append(Ref(raw, number, d["doi"], year, fa.group(1) if fa else None))
    return refs


STATUS = {"match": PASS, "mismatch": FAIL, "manual": WARN, "incomplete": WARN, "lookup": INFO}


def verify(refs: list[Ref], online: bool = True, fetch=None) -> tuple[Check, dict | None]:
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
    run = refcheck.check_text(text, fetch or refcheck.http_fetch, delay=0.2)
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
                   f"manual check {c['manual']}, registry check not completed {c['incomplete']}, metadata only {c['lookup']}")
    chk.summary_ru = (f"Записей {s['records']}: проверяемые поля совпали {c['match']}, расхождения {c['mismatch']}, "
                      f"ручная проверка {c['manual']}, проверка реестра не завершена {c['incomplete']}, только метаданные {c['lookup']}")
    return chk.settle(), run
