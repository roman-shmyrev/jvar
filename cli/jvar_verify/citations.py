"""In-text citations vs reference list (numeric [1–3] or author–year styles)."""
from __future__ import annotations

import re
import unicodedata

from .model import FAIL, PASS, WARN, Check
from .refs import Ref

NUM_CIT = re.compile(r"\[(\d+(?:\s*[–\-,]\s*\d+)*)\]")
AY_CIT = re.compile(
    r"([A-Z][A-Za-zÀ-ÿ'’\-]+(?:\s\(\w+\))?(?:\s(?:and|&)\s[A-Z][A-Za-zÀ-ÿ'’\-]+|\set\sal\.)?)"
    r",?\s\(?((?:19|20)\d{2}[a-z]?|n\.d\.)\)?"
)


def _fold(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def _expand(spec: str) -> list[int]:
    out: list[int] = []
    for part in re.split(r"\s*,\s*", spec):
        if re.search(r"[–\-]", part):
            a, b = [int(x) for x in re.split(r"\s*[–\-]\s*", part)]
            out += list(range(a, b + 1))
        elif part.strip().isdigit():
            out.append(int(part))
    return out


def check(body: str, refs: list[Ref]) -> Check:
    chk = Check("citations", "In-text citations match the reference list")
    if not refs:
        chk.add(WARN, "Skipped", "No reference list found")
        return chk.settle()
    numeric = sum(1 for r in refs if r.number) > len(refs) / 2

    if numeric:
        cited: list[int] = []
        for m in NUM_CIT.finditer(body):
            cited += _expand(m.group(1))
        nums = {r.number for r in refs if r.number}
        missing = sorted(set(cited) - nums)
        uncited = sorted(nums - set(cited))
        first_seen: list[int] = []
        for n in cited:
            if n not in first_seen:
                first_seen.append(n)
        out_of_order = first_seen != sorted(first_seen)
        chk.add(FAIL if missing else PASS, "Citations pointing to non-existent references",
                ", ".join(map(str, missing)) or "none")
        chk.add(WARN if uncited else PASS, "References never cited in the text", ", ".join(map(str, uncited)) or "none")
        chk.add(WARN if out_of_order else PASS, "Numbering follows order of first citation",
                "out of order" if out_of_order else "yes")
        chk.summary = f"Numeric style: {len(set(cited))} distinct references cited, {len(nums)} listed"
        return chk.settle()

    # author–year
    keys: dict[str, Ref] = {}
    for r in refs:
        if r.first_author and r.year:
            keys[f"{_fold(r.first_author)}|{r.year}"] = r
    cited_keys: dict[str, str] = {}
    for m in AY_CIT.finditer(body):
        name = re.split(r"\s(?:and|&|et)\s?", m.group(1))[0]
        name = re.sub(r"\s\(\w+\)$", "", name)
        cited_keys[f"{_fold(name)}|{m.group(2)}"] = m.group(0).rstrip(")").strip()
    ref_surnames = {k.split("|")[0] for k in keys}
    missing = []
    for k, shown in cited_keys.items():
        if k in keys:
            continue
        sur = k.split("|")[0]
        # flag if the surname is a known first author, or the match clearly has citation shape
        # ("et al.", "X and Y", or inside parentheses) — avoids ordinary capitalised words + years
        pos = body.find(shown)
        prev = body[max(0, pos - 2):pos] if pos >= 0 else ""
        shaped = "et al." in shown or " and " in shown or " & " in shown or "(" in prev or "; " in prev
        if sur in ref_surnames or shaped:
            missing.append(shown)
    used = set()
    fbody = _fold(body)
    for k, r in keys.items():
        sur, yr = k.split("|")
        author_block = _fold(r.raw.split(" (")[0])  # e.g. "unicef supply division" for organisations
        if k in cited_keys or re.search(rf"\b{re.escape(sur)}\b[^()]{{0,60}}?\(?{re.escape(yr)}", fbody) \
                or re.search(rf"{re.escape(author_block)}\s*\(?{re.escape(yr)}", fbody):
            used.add(k)
    uncited = [keys[k].raw[:80] for k in keys if k not in used]
    chk.add(FAIL if missing else PASS, "Citations without a matching reference (author + year)",
            "; ".join(sorted(set(missing))) or "none")
    chk.add(WARN if uncited else PASS, "References never cited in the text", " | ".join(uncited) or "none")
    chk.summary = f"Author–year style: {len(used)} of {len(keys)} references cited in the text"
    return chk.settle()
