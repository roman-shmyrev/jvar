"""jvar-verify: automated verification pipeline for JVAR submissions."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from . import checks, citations, extract, integrity, kinetics, pvalues, refs, repro, rng, sections, totals
from .model import Check

__version__ = "0.6.65"


def _sha256(path: str | Path) -> str:
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def review_text(manuscript: str | Path) -> str:
    """The manuscript text the AI reviewer reads (body and tables), without text a reader would not see."""
    ms = extract.load(manuscript)
    text = ms.text + "\n\n" + "\n".join(" | ".join(row) for t in ms.tables for row in t)
    return integrity.strip_hidden(text, integrity.hidden(manuscript))


def run(manuscript: str | Path, extra: list[str | Path] | None = None, online: bool = True,
        abstract_limit: int = 250, word_limit: int = 8000, calc: list[str | Path] | None = None,
        allow_code: bool = False, ai_review: bool = False, review_model: str | None = None, fetch=None,
        ai_review_file: str | None = None, find_doi: bool = False) -> dict:
    ms = extract.load(manuscript)
    extra_ms = [extract.load(p) for p in (extra or [])]
    sec = sections.split(ms.paragraphs)
    ref_list = refs.parse(sec.get("references", []))
    if ms.cite_paragraphs is None:
        running = "\n".join(p for k, ps in sec.items() if k not in ("references",) for p in ps)
    else:
        # superscript citation numbers read as "[n]"; the title block before the first heading is left out,
        # since its superscripts mark affiliations ("Ivanova¹, Petrov²")
        csec = sections.split(ms.cite_paragraphs)
        skip = {"references"} | ({"front"} if len(csec) > 1 else set())
        running = "\n".join(p for k, ps in csec.items() if k not in skip for p in ps)
    body = running + "\n" + "\n".join(" ".join(row) for t in (ms.cite_tables or ms.tables) for row in t)
    body += "\n" + citations.table_citations(ms.tables + ms.md_tables)
    ref_check, ref_run = refs.verify(ref_list, online=online, fetch=fetch, search=find_doi)
    results: list[Check] = [
        ref_check,
        citations.check(body, ref_list, order_text=running),
        checks.disclosure(ms.text, sec, [e.text for e in extra_ms]),
        checks.structure(sec, abstract_limit, word_limit),
        integrity.check(manuscript, ms.paragraphs + [" ".join(row) for t in ms.tables for row in t]),
    ]
    kin = kinetics.check(ms.text, ms.tables + ms.md_tables)
    if kin is not None:
        results.append(kin)
    # tables of a .docx are separate from its paragraphs; results printed in them are read too
    pv = pvalues.check(ms.text + "\n" + "\n".join(" ".join(row) for t in ms.tables for row in t))
    if pv is not None:
        results.append(pv)
    tot = totals.check(ms.tables + ms.md_tables)
    if tot is not None:
        results.append(tot)
    if calc is not None:
        results.append(repro.check(calc, sec, ms.tables, allow_code=allow_code))
        gen = rng.check(calc)
        if gen is not None:
            results.append(gen)
    review_data = None
    hid = "\n".join(t for _, t in integrity.hidden(manuscript)) if ai_review or ai_review_file else ""
    if ai_review_file:
        from . import ai_review as air
        rchk, review_data = air.from_file(ai_review_file, review_text(manuscript), hid)
        results.append(rchk)
    elif ai_review:
        from . import ai_review as air
        text = review_text(manuscript)
        kwargs = {"model": review_model} if review_model else {}
        rchk, review_data = air.review(text, [asdict(c) for c in results], hidden=hid, **kwargs)
        results.append(rchk)
    title = next((p for p in ms.paragraphs[:5] if 20 < len(p) < 300), Path(manuscript).stem)
    out = {
        "tool": f"jvar-verify {__version__}",
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "manuscript": Path(manuscript).name,
        "extra_files": [Path(p).name for p in (extra or [])],
        "calc_files": [Path(p).name for p in (calc or [])],
        "title": title,
        "overall": _overall(results),
        "checks": [asdict(c) for c in results],
        # SHA-256 of every file that was checked: a report can be matched to the exact version of the manuscript
        "fingerprints": {Path(p).name: _sha256(p) for p in [manuscript, *(extra or []), *(calc or [])]},
    }
    if review_data:
        out["ai_review"] = review_data
    if ref_run:
        out["reference_evidence"] = ref_run
    return out


def _overall(results: list[Check]) -> str:
    st = [c.status for c in results]
    return "fail" if "fail" in st else ("warn" if "warn" in st else "pass")
