"""CLI: python -m jvar_verify manuscript.docx [--extra title_page.docx] [--out report.html] [--json report.json]"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import review_text, run


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="jvar-verify", description="Verify a manuscript for JVAR")
    ap.add_argument("manuscript")
    ap.add_argument("--extra", action="append", default=[], help="additional file (e.g. title page with declarations)")
    ap.add_argument("--out", help="write HTML report to this path")
    ap.add_argument("--json", help="write JSON result to this path")
    ap.add_argument("--offline", action="store_true", help="skip Crossref lookups")
    ap.add_argument("--find-doi", action="store_true",
                    help="for references without a DOI, search Crossref by the text of the reference (the text is sent to "
                         "Crossref); a DOI is suggested when exactly one record has the same title, first author and year")
    ap.add_argument("--abstract-limit", type=int, default=250)
    ap.add_argument("--word-limit", type=int, default=8000)
    ap.add_argument("--calc", action="append", default=None,
                    help="calculation file behind the results (.xlsx/.xlsm/.py); repeatable")
    ap.add_argument("--allow-code", action="store_true",
                    help="run attached .py scripts (isolated, with timeout) — only for code you trust or in a sandbox")
    ap.add_argument("--ai-review", action="store_true",
                    help="add an AI first-pass review via the Claude API (uses API credits)")
    ap.add_argument("--review-model", default=None, help="model for the AI review (default claude-opus-5-5)")
    ap.add_argument("--ai-review-file", default=None,
                    help="JSON review written outside the API (editorial session), checked against the published schema")
    ap.add_argument("--print-review-prompt", action="store_true",
                    help="print the reviewer's instructions, schema and input for this manuscript, then exit")
    a = ap.parse_args(argv)

    res = run(a.manuscript, a.extra, online=not a.offline, abstract_limit=a.abstract_limit, word_limit=a.word_limit,
              calc=a.calc, allow_code=a.allow_code, ai_review=a.ai_review and not a.ai_review_file,
              review_model=a.review_model, ai_review_file=a.ai_review_file, find_doi=a.find_doi)
    if a.print_review_prompt:
        from . import ai_review as air
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stdout.write("=== SYSTEM ===\n" + air.SYSTEM + "\n\n=== SCHEMA ===\n" + json.dumps(air.SCHEMA, indent=1)
                         + "\n\n=== USER ===\n" + air.user_message(review_text(a.manuscript), res["checks"]) + "\n")
        return 0
    if a.json:
        Path(a.json).write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    if a.out:
        from .report import render
        Path(a.out).write_text(render(res), encoding="utf-8")
    sym = {"pass": "PASS", "warn": "WARN", "fail": "FAIL", "info": "INFO"}
    out = sys.stdout
    try:  # Windows consoles (cp1251, cp437...) cannot encode every character found in references
        out.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    out.write(f"{res['tool']} — {res['manuscript']} — overall: {sym[res['overall']]}\n")
    for c in res["checks"]:
        out.write(f"\n[{sym[c['status']]}] {c['title']}" + (f" — {c['summary']}" if c["summary"] else "") + "\n")
        for it in c["items"]:
            if it["status"] not in ("pass", "info"):
                out.write(f"   {sym[it['status']]}: {it['label']} — {it['note']}\n")
    return 0 if res["overall"] != "fail" else 1


if __name__ == "__main__":
    raise SystemExit(main())
