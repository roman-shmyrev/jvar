"""AI first-pass review (ai_review.py) with a fake Claude API client: no network, no API credits.

Covers what the code does with the model's answer: parsing the structured review, mapping checklist verdicts,
keeping the review advisory (it never fails a submission on its own), and every failure path (refusal,
truncation, unreadable output, bad credentials, rate limit, network). It does not test the model's judgement;
that needs real API runs.
"""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pytest

anthropic = pytest.importorskip("anthropic")
httpx2 = pytest.importorskip("httpx2")  # anthropic's HTTP library; current SDK versions need Python 3.11+

sys.path.insert(0, str(Path(__file__).parent))
from paths import DEMO  # noqa: E402

from jvar_verify import ai_review  # noqa: E402
from jvar_verify.model import FAIL, INFO, PASS, WARN  # noqa: E402
from jvar_verify.report import render  # noqa: E402

KEYS = [k for k, _ in ai_review.CHECKLIST]


def _review(**over):
    data = {
        "summary": "The manuscript fits a sorption model to six points. The fit is described honestly.",
        "recommendation": "minor_revision",
        "checklist": [{"item": k, "verdict": "meets", "comment": f"ok: {k}"} for k in KEYS],
        "major_issues": [],
        "minor_issues": ["Report parameter uncertainties."],
        "questions_for_authors": ["Were the data points measured or taken from a source?"],
    }
    data.update(over)
    return data


def _message(text="", stop_reason="end_turn", stop_details=None, model="claude-opus-5-5"):
    return types.SimpleNamespace(
        content=[types.SimpleNamespace(type="thinking", thinking=""), types.SimpleNamespace(type="text", text=text)],
        stop_reason=stop_reason, stop_details=stop_details, model=model,
        usage=types.SimpleNamespace(input_tokens=3000, output_tokens=6000, cache_read_input_tokens=0),
    )


class FakeClient:
    def __init__(self, result):
        self.result, self.calls = result, []
        self.beta = types.SimpleNamespace(messages=types.SimpleNamespace(stream=self._stream))

    def _stream(self, **kwargs):
        self.calls.append(kwargs)
        result = self.result

        class Ctx:
            def __enter__(self):
                if isinstance(result, Exception):
                    raise result
                return types.SimpleNamespace(get_final_message=lambda: result)

            def __exit__(self, *a):
                return False
        return Ctx()


@pytest.fixture
def client(monkeypatch):
    holder = {}

    def install(result):
        holder["c"] = FakeClient(result)
        monkeypatch.setattr(anthropic, "Anthropic", lambda *a, **k: holder["c"])
        return holder["c"]
    return install


def _run():
    return ai_review.review("Manuscript text.", [{"status": "pass", "title": "Structure", "summary": "ok", "items": []}])


def _err(cls, status):
    req = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    return cls("error", response=httpx2.Response(status, request=req), body=None)


# ---------------------------------------------------------------- the request
def test_request_uses_documented_parameters(client):
    c = client(_message(json.dumps(_review())))
    _run()
    kw = c.calls[0]
    assert kw["model"] == "claude-opus-5-5"
    assert kw["thinking"] == {"type": "adaptive"}
    assert kw["output_config"]["effort"] == "high"
    assert kw["output_config"]["format"] == {"type": "json_schema", "schema": ai_review.SCHEMA}
    assert kw["betas"] == ["server-side-fallback-2026-07-01"] and kw["fallbacks"] == "default"
    assert "<manuscript>\nManuscript text.\n</manuscript>" in kw["messages"][0]["content"]


# ---------------------------------------------------------------- parsing a review
def test_review_is_parsed_and_mapped(client):
    data = _review(checklist=[{"item": k, "verdict": v, "comment": k} for k, v in
                              zip(KEYS, ["meets", "partly", "does_not_meet", "not_applicable"] + ["meets"] * 7)])
    client(_message(json.dumps(data)))
    chk, out = _run()
    by_label = {i.label: i.status for i in chk.items}
    names = dict(ai_review.CHECKLIST)
    assert [by_label[names[k]] for k in KEYS[:4]] == [PASS, WARN, FAIL, INFO]
    assert chk.summary.startswith("Recommendation (advisory): minor revision.")
    assert out["_usage"]["output_tokens"] == 6000 and out["_usage"]["model"] == "claude-opus-5-5"


def test_review_never_fails_the_submission_on_its_own(client):
    client(_message(json.dumps(_review(recommendation="reject", major_issues=["Conclusion not supported."]))))
    chk, _ = _run()
    assert any(i.status == FAIL for i in chk.items)   # the issue itself is shown as serious
    assert chk.status == WARN                          # but the check is advisory: the editor decides


def test_served_by_fallback_model_is_recorded(client):
    client(_message(json.dumps(_review()), model="claude-opus-4-8"))
    _, out = _run()
    assert out["_usage"]["model"] == "claude-opus-4-8"


# ---------------------------------------------------------------- failure paths
def test_refusal(client):
    client(_message("", stop_reason="refusal", stop_details=types.SimpleNamespace(category="bio")))
    chk, out = _run()
    assert out is None and chk.items[0].label == "Model declined to review" and "bio" in chk.items[0].note
    assert chk.status == WARN


def test_truncated_output(client):
    client(_message('{"summary": "cut', stop_reason="max_tokens"))
    chk, out = _run()
    assert out is None and chk.items[0].label == "Review truncated"


def test_unreadable_output(client):
    client(_message("not json"))
    chk, out = _run()
    assert out is None and chk.items[0].label == "Unreadable review"


@pytest.mark.parametrize("exc, label", [
    (lambda: _err(anthropic.AuthenticationError, 401), "Skipped"),
    (lambda: _err(anthropic.RateLimitError, 429), "Not completed"),
    (lambda: _err(anthropic.InternalServerError, 500), "Not completed"),
    (lambda: anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.anthropic.com")), "Not completed"),
])
def test_api_errors_do_not_break_the_report(client, exc, label):
    client(exc())
    chk, out = _run()
    assert out is None and chk.items[0].label == label
    assert chk.status in (INFO, PASS, WARN)


def test_missing_sdk(monkeypatch):
    monkeypatch.setitem(sys.modules, "anthropic", None)
    chk, out = _run()
    assert out is None and "not installed" in chk.items[0].note


# ---------------------------------------------------------------- report
def test_report_marks_the_review_as_advisory(client):
    from jvar_verify import run
    client(_message(json.dumps(_review(recommendation="reject", major_issues=["Conclusion not supported."]))))
    demo = DEMO
    res = run(demo, online=False, ai_review=True)
    html = render(res)
    assert "AI first-pass review (advisory; the editor decides)" in html
    assert "Recommendation (advisory): reject." in html
    rc = next(c for c in res["checks"] if c["key"] == "ai_review")
    assert rc["status"] == WARN


# ---------------------------------------------------------------- stand-in reviews of the validation manuscripts
STAND_IN = Path(__file__).parent / "ai_review_cases" / "stand_in_reviews"
needs_stand_in = pytest.mark.skipif(not STAND_IN.exists(), reason="stand-in reviews are kept in the working copy")


@needs_stand_in
@pytest.mark.parametrize("name", ["demo_flawed", "sound", "flawed_science"])
def test_stand_in_reviews_parse_and_stay_advisory(client, name):
    """Reviews written blind (system prompt + schema + manuscript only) by a Claude stand-in, not by an API run.
    They check that realistic answers parse into the report; they say nothing about the API model itself."""
    data = json.loads((STAND_IN / f"{name}.json").read_text(encoding="utf-8"))
    assert sorted(r["item"] for r in data["checklist"]) == sorted(KEYS)
    client(_message(json.dumps(data)))
    chk, out = _run()
    assert out is not None and chk.status == WARN
    # "sound" recommends minor revision with a major issue: the report says the review contradicts itself
    extra = [i for i in chk.items if i.label == "The review contradicts itself"]
    assert len(extra) == (1 if name == "sound" else 0)
    assert len(chk.items) - len(extra) == (len(KEYS) + len(data["major_issues"]) + len(data["minor_issues"])
                                           + len(data["questions_for_authors"]))


@needs_stand_in
def test_stand_in_review_caught_the_planted_arithmetic_error():
    data = json.loads((STAND_IN / "flawed_science.json").read_text(encoding="utf-8"))
    assert data["recommendation"] in ("major_revision", "reject")
    assert any("0.74" in s for s in data["major_issues"])


# ---------------------------------------------------------------- review written in an editorial session (--ai-review-file)
def test_review_file_is_validated_and_marked(tmp_path):
    f = tmp_path / "review.json"
    f.write_text(json.dumps(_review(recommendation="reject", major_issues=["Unsupported claim."])), encoding="utf-8")
    chk, out = ai_review.from_file(f)
    assert chk.items[0].label == "How this review was produced" and "not through the API" in chk.items[0].note
    assert chk.status == WARN and out["_usage"]["source"] == "file"


@pytest.mark.parametrize("content, label", [
    ("not json", "Review file not read"),
    (json.dumps({"summary": "x"}), "Review file does not match the schema"),
    (json.dumps(_review(recommendation="publish")), "Review file does not match the schema"),
    (json.dumps(_review(checklist=[])), "Review file does not match the schema"),
    (json.dumps(dict(_review(), extra=1)), "Review file does not match the schema"),
])
def test_bad_review_file_is_rejected_not_used(tmp_path, content, label):
    f = tmp_path / "review.json"
    f.write_text(content, encoding="utf-8")
    chk, out = ai_review.from_file(f)
    assert out is None and chk.items[0].label == label and chk.status == WARN


def test_review_file_in_the_pipeline_report(tmp_path):
    from jvar_verify import run
    demo = DEMO
    f = tmp_path / "review.json"
    f.write_text(json.dumps(_review()), encoding="utf-8")
    html = render(run(demo, online=False, ai_review_file=str(f)))
    assert "Как получена рецензия" in html and "Recommendation (advisory): minor revision." in html
