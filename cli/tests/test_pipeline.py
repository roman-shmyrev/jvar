"""Full pipeline on the demo manuscript (registry answers replayed, no network).
Covers: citation matching, structure, AI-disclosure evidence levels (spec P2-9), report rendering."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from replay import Replay  # noqa: E402

from jvar_verify import checks, run  # noqa: E402
from jvar_verify.report import render  # noqa: E402

from paths import DEMO, REPO  # noqa: E402
import pytest  # noqa: E402


def _res():
    return run(DEMO, fetch=Replay())


def _check(res, key):
    return next(c for c in res["checks"] if c["key"] == key)


def test_references_use_shared_status_model():
    res = _res()
    ev = res["reference_evidence"]
    cats = [r["category"] for r in ev["records"]]
    assert cats == ["match", "mismatch", "match", "match", "manual", "match", "manual", "match"]
    fake = ev["records"][4]
    assert fake["registry"]["outcome"] == "not_found"
    notes = " ".join(i["note"] for i in _check(res, "references")["items"])
    assert "This does not mean the DOI does not exist" in notes
    assert "does not exist in Crossref (possible" not in notes


def test_citations_found_missing_and_uncited():
    c = _check(_res(), "citations")
    items = {i["label"]: i for i in c["items"]}
    assert "Smith et al. 2021" in items["Citations without a matching reference (author + year)"]["note"]
    assert "Uncited Author X" in items["References never cited in the text"]["note"]


def test_structure_sections_found():
    c = _check(_res(), "structure")
    assert all(i["status"] == "pass" for i in c["items"] if i["label"].startswith("Section:"))


def test_ai_statement_is_found_not_fully_checked():
    c = _check(_res(), "disclosure")
    stmt = next(i for i in c["items"] if i["label"] == "AI-use statement")
    assert stmt["level"] == "found" and "Completeness of the disclosure needs checking" in stmt["note"]
    assert any(i["level"] == "manual" and i["status"] == "warn" for i in c["items"])
    code = next(i for i in c["items"] if i["label"] == "Calculations / code shared")
    assert code["note_ru"].startswith("В тексте упомянуты приложенные или открытые данные или код.")


def test_attached_spreadsheet_counts_as_shared_data():
    # found in the editorial dry run: "attached ... gab_fit.xlsx" was reported as "no link to data or code"
    chk = checks.disclosure("Data availability\nThe data and the fit are in gab_fit.xlsx, attached to the submission.", {})
    item = next(i for i in chk.items if i.label == "Calculations / code shared")
    assert item.status == "info"


def test_reference_note_reads_as_sentences():
    from jvar_verify.refs import _sentences
    assert _sentences(["Discrepancies found: year", "DOI found in Crossref", "Co-authors were not checked."]) == \
        "Discrepancies found: year. DOI found in Crossref. Co-authors were not checked."


def test_reviewer_input_keeps_whole_notes():
    from jvar_verify.ai_review import user_message
    note = "No record found in Crossref. " + "x" * 500 + " This does not mean that the DOI does not exist."
    msg = user_message("text", [{"status": "warn", "title": "References", "summary": "",
                                 "items": [{"status": "warn", "label": "ref", "note": note}]}])
    assert "This does not mean that the DOI does not exist." in msg


def test_heading_alone_is_not_a_statement():
    chk = checks.disclosure("Use of AI\nResults are below.", {})
    assert chk.items[0].status == "fail"


def test_report_renders_and_escapes():
    res = _res()
    res["title"] = "<script>alert(1)</script>"
    html = render(res)
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html
    assert "Требуется ручная проверка" in html
    assert "Расчёт воспроизведён" not in html  # no recalculation was run, so no reproducibility claim


@pytest.mark.skipif(REPO is None, reason="working copy only")
def test_bundled_assets_match_site():
    """The installed CLI uses copies of shared assets; they must equal the site's single source
    (run `python tools/sync_cli_assets.py` after editing them)."""
    root = Path(__file__).resolve().parents[2]
    for name in ("refcheck-i18n.js", "jvar.css"):
        site = (root / "site" / "assets" / name).read_bytes()
        bundled = (root / "verify" / "jvar_verify" / "assets" / name).read_bytes()
        assert site == bundled, f"{name}: run python tools/sync_cli_assets.py"


@pytest.mark.skipif(REPO is None, reason="working copy only")
def test_published_cli_matches_source():
    """site/cli/ is what authors install; it must be an exact copy (run `python tools/publish_cli.py`)."""
    import pytest
    root = Path(__file__).resolve().parents[2]
    pub = root / "site" / "cli" / "jvar_verify"
    if not pub.exists():
        pytest.skip("site/cli not present")
    src = root / "verify" / "jvar_verify"
    names = lambda d: sorted(p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    assert names(src) == names(pub)
    for n in names(src):
        assert (src / n).read_bytes() == (pub / n).read_bytes(), f"{n}: run python tools/publish_cli.py"


def test_self_contained_report_requests_nothing():
    """The embedded stylesheet must not point at font files or other URLs: a saved report is opened offline."""
    html = render(_res())
    style = html.split("<style>", 1)[1].split("</style>", 1)[0]
    assert "@font-face" not in style and "url(" not in style and "@import" not in style


def test_report_carries_file_fingerprints():
    import hashlib
    res = run(DEMO, fetch=Replay())
    assert res["fingerprints"] == {DEMO.name: hashlib.sha256(DEMO.read_bytes()).hexdigest()}


def test_source_parses_on_python_3_10():
    """f-strings must not use Python 3.12-only syntax (PEP 701): no backslash,
    comment or enclosing quote character inside a replacement field.
    The package declares requires-python >= 3.10."""
    import io
    import tokenize
    if not hasattr(tokenize, "FSTRING_START"):
        pytest.skip("on Python < 3.12 such code would not even import")
    pkg = Path(__file__).resolve().parents[1] / "jvar_verify"
    problems = []
    for f in sorted(pkg.rglob("*.py")):
        stack = []
        for t in tokenize.generate_tokens(io.StringIO(f.read_text(encoding="utf-8")).readline):
            if t.type == tokenize.FSTRING_START:
                q = t.string.lstrip("fFrRbBuU")
                if stack and q[0] == stack[-1][0]:
                    problems.append(f"{f.name}:{t.start[0]} nested f-string reuses its quote")
                stack.append(q)
            elif t.type == tokenize.FSTRING_END:
                stack.pop()
            elif stack and t.type == tokenize.STRING:
                if t.string.lstrip("rRbBuU")[0] == stack[-1][0]:
                    problems.append(f"{f.name}:{t.start[0]} string inside f-string reuses its quote")
                if "\\" in t.string:
                    problems.append(f"{f.name}:{t.start[0]} backslash inside f-string expression")
            elif stack and t.type == tokenize.COMMENT:
                problems.append(f"{f.name}:{t.start[0]} comment inside f-string")
    assert not problems, problems
