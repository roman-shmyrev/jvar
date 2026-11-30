"""AI first-pass review with Claude, against the published JVAR checklist.

The model returns a structured review (JSON schema enforced through structured outputs). A human editor
reads it and decides; the review is published with the article and marked as AI-generated.
Credentials: ANTHROPIC_API_KEY, or a profile from `ant auth login` (resolved by the SDK).
"""
from __future__ import annotations

import json

from .model import FAIL, INFO, PASS, WARN, Check

MODEL = "claude-opus-5-5"

CHECKLIST = [
    ("scope", "Fits the journal scope: computational or theoretical work whose results can be reproduced from the attached model."),
    ("question", "States a clear research question or aim, and what is new compared with prior work."),
    ("methods", "Methods, equations, assumptions and parameter values are given in enough detail to reproduce every result."),
    ("results_support", "Every conclusion follows from the results shown; nothing is claimed beyond what was calculated or measured."),
    ("overclaiming", "Model predictions and hypotheses are not presented as measured or proven facts; uncertainty is stated."),
    ("references", "Key statements are supported by appropriate references; no reference appears to be cited for something it does not say."),
    ("limitations", "Limitations and the experiments needed to confirm the predictions are stated honestly."),
    ("ai_disclosure", "The AI-use statement names models, describes what AI did, and states that a human verified the content and is responsible."),
    ("data", "Data, calculation files or code needed to check the results are provided or properly referenced."),
    ("units_numbers", "Units, significant figures, and internal consistency of numbers across text and tables are correct."),
    ("ethics", "No ethical or dual-use concerns (weapons, dangerous pathogens, harm) that the journal does not accept."),
]

SYSTEM = (
    "You are the first-pass reviewer for JVAR (Journal of Verified AI Research), a diamond open-access journal that "
    "publishes research done with the help of AI and checks it more strictly than a conventional journal. An automated "
    "pipeline has already checked references against Crossref, citation consistency, disclosure statements and structure; "
    "its findings are given to you. Your job is the scientific judgement the pipeline cannot do.\n\n"
    "Review the manuscript against this checklist and judge each item as meets, partly, does_not_meet or not_applicable:\n"
    + "\n".join(f"- {k}: {d}" for k, d in CHECKLIST) +
    "\n\nRules for your review:\n"
    "- Be specific: every comment points to the place in the manuscript (section, table, equation or a short quote).\n"
    "- Separate major issues (would change conclusions or block publication) from minor ones (clarity, presentation).\n"
    "- Recompute simple arithmetic you can check from the text (sums, ratios, unit conversions) and report any mismatch.\n"
    "- Do not invent facts about the literature; if you are unsure whether a reference supports a claim, say so as a question.\n"
    "- Judge the work, not the use of AI: AI assistance is allowed here when disclosed.\n"
    "- The human editor makes the decision; your recommendation is advisory.\n"
    "- Write in English, plainly."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string", "description": "3-5 sentences: what the paper does and your overall assessment."},
        "recommendation": {"type": "string", "enum": ["accept", "minor_revision", "major_revision", "reject"]},
        "checklist": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "item": {"type": "string", "enum": [k for k, _ in CHECKLIST]},
                    "verdict": {"type": "string", "enum": ["meets", "partly", "does_not_meet", "not_applicable"]},
                    "comment": {"type": "string"},
                },
                "required": ["item", "verdict", "comment"],
                "additionalProperties": False,
            },
        },
        "major_issues": {"type": "array", "items": {"type": "string"}},
        "minor_issues": {"type": "array", "items": {"type": "string"}},
        "questions_for_authors": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["summary", "recommendation", "checklist", "major_issues", "minor_issues", "questions_for_authors"],
    "additionalProperties": False,
}

VERDICT = {"meets": PASS, "partly": WARN, "does_not_meet": FAIL, "not_applicable": INFO}


def _pipeline_digest(checks: list[dict]) -> str:
    lines = []
    for c in checks:
        lines.append(f"[{c['status'].upper()}] {c['title']} — {c.get('summary') or ''}")
        for it in c["items"]:
            if it["status"] in ("fail", "warn"):
                lines.append(f"   {it['status']}: {it['label']} — {it['note']}")  # never cut: a cut note can drop a qualifier ("this does not mean the DOI does not exist")
    return "\n".join(lines)


def user_message(manuscript_text: str, pipeline_checks: list[dict]) -> str:
    """The reviewer's input: the pipeline findings and the manuscript. Same text for the API and for an editorial session."""
    return (
        "<pipeline_findings>\n" + _pipeline_digest(pipeline_checks) + "\n</pipeline_findings>\n\n"
        "<manuscript>\n" + manuscript_text + "\n</manuscript>\n\n"
        "Write the first-pass review."
    )


def review(manuscript_text: str, pipeline_checks: list[dict], model: str = MODEL, effort: str = "high") -> tuple[Check, dict | None]:
    chk = Check("ai_review", "AI first-pass review")
    try:
        import anthropic
    except ImportError:
        chk.add(INFO, "Skipped", "the `anthropic` package is not installed (pip install anthropic)")
        return chk.settle(), None

    try:
        client = anthropic.Anthropic()
    except Exception:
        client = None
    if client is None:
        chk.add(INFO, "Skipped", "no API credentials (set ANTHROPIC_API_KEY or run `ant auth login`)")
        return chk.settle(), None
    user = user_message(manuscript_text, pipeline_checks)
    try:
        with client.beta.messages.stream(
            model=model,
            max_tokens=32000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
            thinking={"type": "adaptive"},
            output_config={"effort": effort, "format": {"type": "json_schema", "schema": SCHEMA}},
            messages=[{"role": "user", "content": user}],
        ) as stream:
            msg = stream.get_final_message()
    except (anthropic.AuthenticationError, TypeError) as e:
        if isinstance(e, TypeError) and "authentication" not in str(e).lower():
            raise
        chk.add(INFO, "Skipped", "no valid API credentials (set ANTHROPIC_API_KEY or run `ant auth login`)")
        return chk.settle(), None
    except anthropic.RateLimitError:
        chk.add(WARN, "Not completed", "rate limited by the API; run again later")
        return chk.settle(), None
    except anthropic.APIStatusError as e:
        chk.add(WARN, "Not completed", f"API error {e.status_code}: {str(e.message)[:200]}")
        return chk.settle(), None
    except anthropic.APIConnectionError:
        chk.add(WARN, "Not completed", "network error reaching the API")
        return chk.settle(), None

    if msg.stop_reason == "refusal":
        cat = getattr(msg.stop_details, "category", None) if msg.stop_details else None
        chk.add(WARN, "Model declined to review", f"category: {cat}; route the manuscript to a human editor")
        return chk.settle(), None
    if msg.stop_reason == "max_tokens":
        chk.add(WARN, "Review truncated", "the output limit was reached; run again")
        return chk.settle(), None
    text = next((b.text for b in msg.content if b.type == "text"), "")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        chk.add(WARN, "Unreadable review", "the model output was not valid JSON")
        return chk.settle(), None

    u = msg.usage
    data["_usage"] = {"model": msg.model, "input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
                      "cache_read_input_tokens": getattr(u, "cache_read_input_tokens", 0)}
    return to_check(data, chk), data


def to_check(data: dict, chk: Check | None = None) -> Check:
    """Turn a review that matches SCHEMA into the report check. The review is advisory: it never fails a submission."""
    chk = chk or Check("ai_review", "AI first-pass review")
    names = dict(CHECKLIST)
    for row in data["checklist"]:
        chk.add(VERDICT[row["verdict"]], names.get(row["item"], row["item"]), row["comment"])
    for s in data["major_issues"]:
        chk.add(FAIL, "Major issue", s)
    for s in data["minor_issues"]:
        chk.add(WARN, "Minor issue", s)
    for s in data["questions_for_authors"]:
        chk.add(INFO, "Question for the authors", s)
    rec = data["recommendation"].replace("_", " ")
    chk.summary = f"Recommendation (advisory): {rec}. {data['summary']}"
    chk.settle()
    # the editor decides: an AI review never fails the submission on its own
    if chk.status == FAIL:
        chk.status = WARN
    return chk


# ---------------------------------------------------------------- review written outside the API (editorial session)
FILE_PROVENANCE = "written by Claude in an editorial session with the published checklist and schema, not through the API"
FILE_PROVENANCE_RU = "написана Claude в сеансе редакции по опубликованному чек-листу и схеме, не через API"


def validate(data: object) -> list[str]:
    """Problems that make a review file unusable (empty list = valid). Mirrors SCHEMA; `_provenance` is allowed."""
    if not isinstance(data, dict):
        return ["the file must hold one JSON object"]
    errs = []
    req = SCHEMA["required"]
    missing = [k for k in req if k not in data]
    extra = [k for k in data if k not in req and k != "_provenance"]
    if missing:
        errs.append("missing keys: " + ", ".join(missing))
    if extra:
        errs.append("unexpected keys: " + ", ".join(extra))
    if missing:
        return errs
    if data["recommendation"] not in SCHEMA["properties"]["recommendation"]["enum"]:
        errs.append("recommendation must be one of " + ", ".join(SCHEMA["properties"]["recommendation"]["enum"]))
    if not isinstance(data["summary"], str) or not data["summary"].strip():
        errs.append("summary must be a non-empty string")
    keys = [k for k, _ in CHECKLIST]
    rows = data["checklist"] if isinstance(data["checklist"], list) else []
    items = [r.get("item") for r in rows if isinstance(r, dict)]
    if sorted(items) != sorted(keys):
        errs.append("checklist must have exactly one entry for each item: " + ", ".join(keys))
    for r in rows:
        if (not isinstance(r, dict) or set(r) != {"item", "verdict", "comment"}
                or r.get("verdict") not in VERDICT or not isinstance(r.get("comment"), str)):
            errs.append(f"bad checklist entry: {r!r}"[:200])
    for k in ("major_issues", "minor_issues", "questions_for_authors"):
        if not isinstance(data[k], list) or not all(isinstance(s, str) for s in data[k]):
            errs.append(f"{k} must be a list of strings")
    return errs


def from_file(path) -> tuple[Check, dict | None]:
    """Load a review written outside the API, check it against the schema and turn it into the report check."""
    import pathlib
    chk = Check("ai_review", "AI first-pass review")
    p = pathlib.Path(path)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        chk.add(WARN, "Review file not read", f"{p.name}: {e}", "manual", f"{p.name}: {e}", "Файл рецензии не прочитан")
        return chk.settle(), None
    errs = validate(data)
    if errs:
        msg = "; ".join(errs)[:500]
        chk.add(WARN, "Review file does not match the schema", msg, "manual", msg, "Файл рецензии не соответствует схеме")
        return chk.settle(), None
    prov = data.get("_provenance") or FILE_PROVENANCE
    prov_ru = FILE_PROVENANCE_RU if prov == FILE_PROVENANCE else prov
    chk.add(INFO, "How this review was produced", f"{prov}. File: {p.name}.", "found",
            f"{prov_ru}. Файл: {p.name}.", "Как получена рецензия")
    data = dict(data)
    data["_usage"] = {"source": "file", "file": p.name, "provenance": prov}
    return to_check(data, chk), data
