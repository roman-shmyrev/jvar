"""In-text citations vs reference list (numeric [1–3] or author–year styles)."""
from __future__ import annotations

import datetime
import re
import unicodedata

from .model import FAIL, INFO, PASS, WARN, Check
from .refs import HYPHENS, Ref

# "[3]", "[1–4, 7]"; not a statistic with its degrees of freedom in brackets, "F[1, 114] = 4.64"
NUM_CIT = re.compile(r"\[(\d+(?:\s*(?:[–\-]|,+)\s*\d+)*),?\](?!\s*=)")
_NAME = r"[^\W\d_][\w'’\-]*"
AY_CIT = re.compile(
    rf"({_NAME}(?:\s\([^\W\d_]+\))?(?:\s(?:and|&)\s{_NAME}|\set\sal\.)?)"
    # the year is not a part of a number ("Directive 2010/63", "certificate TR 2023 003533") or of a name
    # ("GBD 2015 Obesity Collaborators 2017")
    r",?\s\(?((?:19|20)\d{2}[a-z]?\b(?!\s*[/\d])(?! [A-Z][a-z])|n\.d\.(?:-[a-z]\b)?)\)?"
)
# capitalised words before a year that are not authors: "In 2023, ...", "August and December 2023", "Version 2025b"
_NOT_NAMES = {"january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
              "november", "december", "spring", "summer", "autumn", "winter", "between", "since", "until", "from",
              "in", "by", "during", "before", "after", "of", "the", "for", "to", "version", "year", "years"}
_FOLD_EXTRA = str.maketrans({"’": "'", "ø": "o", "Ø": "O", "æ": "ae", "Æ": "Ae", "œ": "oe", "ß": "ss", "ł": "l",
                             "Ł": "L", "đ": "d", "Đ": "D", "ı": "i", "þ": "th", "β": "ss"})


def _fold(s: str) -> str:
    s = s.translate(_FOLD_EXTRA)  # O’Brien and O'Brien, Janhøj and Janhoj
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def _tokens(s: str) -> set[str]:
    """Words of a name, folded: "Ladrón de Guevara-Miranda" -> {ladron, de, guevara, miranda}."""
    return {t for t in re.split(r"[^a-z']+", _fold(s)) if len(t) > 1}


def _authors(r: Ref) -> tuple[str, str]:
    """The first author's surname as printed (text before the first comma) and the whole author block
    (text before the year)."""
    body = re.sub(r"^\s*\[?\d{1,3}[\].)]\s+", "", r.raw).translate(HYPHENS)
    first = body.split(",")[0]
    block = body
    if r.year:
        i = body.find(r.year)
        block = body[:i] if i > 0 else body[:200]
    return first, block


_STOP = {"of", "on", "and", "the", "for", "in", "de", "la", "et", "du", "des", "&"}


def _org_acronyms(block: str) -> set[str]:
    """Acronyms an organisation is cited by when the list does not print them: "Intergovernmental Panel on Climate
    Change" -> IPCC, "Food and Agriculture Organization of the United Nations" -> FAO (the name up to "of the ...")
    and FAOUN, "United States Department of Agriculture" -> USDA (field test: "IPCC 2023" reported as citing nothing)."""
    out = set()
    for part in re.split(r"\s*[,;/]\s*", block):
        words = re.findall(r"[^\W\d_][\w'’\-]*", part)
        if len(words) < 2 or not all(w[0].isupper() or w.lower() in _STOP for w in words):
            continue
        for ws in (words, re.split(r"\s+of\s+", part)[0].split()):
            ac = "".join(w[0] for w in ws if w.lower() not in _STOP and w[0].isupper())
            if len(ac) >= 3:
                out.add(ac.lower())
    return out


_REF_COLUMN = re.compile(r"(?i)^\s*(refs?\.?|references?|литература|ссылк[аи])\s*$")


def table_citations(tables: list[list[list[str]]]) -> str:
    """Numbers in a table column headed "Ref." / "References" ("12", "3, 5", "7–9") written as citations "[12]":
    tables that list their sources in such a column print the numbers as plain digits."""
    out = []
    for t in tables:
        if not t:
            continue
        for j, h in enumerate(t[0]):
            if _REF_COLUMN.match(h or ""):
                for row in t[1:]:
                    cell = (row[j] if j < len(row) else "").strip().strip("[]")
                    if re.fullmatch(r"\d{1,3}(?:\s*[,–\-]\s*\d{1,3})*", cell):
                        out.append(f"[{cell}]")
    return " ".join(out)


# "(1, 2)", "(3-5)": numbers in parentheses, the style of Frontiers and some other journals (field test: 46 papers
# where no citation was read and every reference was reported uncited). Used only when square brackets cite few
# references and parentheses cite most. Not citations: equation numbers ("Eq. (2)"), a number after "=" or "<",
# degrees of freedom before "=" ("r (65) = 0.31"). Citations: "tables (10)", "the second step (17, 62)",
# "Cochran's formula (21)", "in R (65)" (field test).
PAR_CIT = re.compile(r"(?<![\w.])\((\d{1,3}(?:\s*[–\-,]\s*\d{1,3})*)\)")
_NOT_PAR_BEFORE = re.compile(r"(?i)(\b(eqs?|equations?|schemes?|no)\.?|[=<>≤≥±×])\s*$")


def _paren_citations(text: str, nums: set[int]) -> list[int]:
    out: list[int] = []
    for m in PAR_CIT.finditer(text):
        if _not_citation(m.group(1)) or _NOT_PAR_BEFORE.search(text[max(0, m.start() - 25):m.start()]) \
                or re.match(r"\s*=", text[m.end():m.end() + 3]):
            continue
        out += _expand(m.group(1))
    return out


def _not_citation(spec: str) -> bool:
    """Square brackets that hold something else: an interval "[0, 1]", a direction "[001]", a grant number
    "[2021] 002", a symbol "[4181]". References are numbered from 1 and a list of a thousand is not written."""
    return any(n == "0" or n.startswith("0") or len(n) >= 4 for n in re.findall(r"\d+", spec))


def _expand(spec: str) -> list[int]:
    out: list[int] = []
    for part in re.split(r"\s*,+\s*", spec):
        if re.search(r"[–\-]", part):
            a, b = [int(x) for x in re.split(r"\s*[–\-]\s*", part)]
            out += list(range(a, b + 1))
        elif part.strip().isdigit():
            out.append(int(part))
    return out


def check(body: str, refs: list[Ref], order_text: str | None = None) -> Check:
    """order_text: the running text without tables. A .docx gives its tables apart from the paragraphs,
    so a citation in a table cannot be placed in the order of first citation."""
    chk = Check("citations", "In-text citations match the reference list")
    body = body.translate(HYPHENS)
    if not refs:
        chk.add(WARN, "Skipped", "No reference list found")
        return chk.settle()
    numeric = sum(1 for r in refs if r.number) > len(refs) / 2

    if numeric:
        cited: list[int] = []
        for m in NUM_CIT.finditer(body):
            # "17.9 ± 9.15 [5, 53]": a range after a mean and SD in a table, not citations (field test)
            if _not_citation(m.group(1)) or re.search(r"±\s*[\d.,]+\s*$", body[max(0, m.start() - 20):m.start()]):
                continue
            cited += _expand(m.group(1))
        nums = {r.number for r in refs if r.number}
        paren = False
        if len(set(cited) & nums) < 0.3 * len(nums):
            pc = _paren_citations(body, nums)
            if len(set(pc) & nums) >= 0.5 * len(nums) and len(set(pc) & nums) > len(set(cited) & nums):
                paren, cited = True, [n for n in pc if n in nums]
        if paren:
            uncited = sorted(nums - set(cited))
            chk.add(INFO, "Citations pointing to non-existent references",
                    "not checked: the citations are numbers in parentheses, and a number beyond the list may be "
                    "something else", "",
                    "не проверялось: ссылки — числа в круглых скобках, и число больше длины списка может быть не ссылкой")
            chk.add(WARN if uncited else PASS, "References never cited in the text",
                    ", ".join(map(str, uncited)) or "none")
            chk.add(INFO, "Numbering follows order of first citation",
                    "not checked for citations in parentheses (equation and item numbers look the same)", "",
                    "для ссылок в круглых скобках не проверялось (номера уравнений и пунктов выглядят так же)")
            chk.summary = (f"Numeric style, numbers in parentheses: {len(set(cited))} distinct references cited, "
                           f"{len(nums)} listed")
            return chk.settle()
        # a number more than twice the length of the list is something else: "ANKOM[220] Fiber Analyzer" with a
        # superscript model number, "[7, 168]" as a range (field test); a reference cited by mistake is a few past the end
        missing = sorted(n for n in set(cited) - nums if not nums or n <= 2 * max(nums))
        uncited = sorted(nums - set(cited))
        first_seen: list[int] = []
        running = [n for m in NUM_CIT.finditer(order_text if order_text is not None else body)
                   if not _not_citation(m.group(1)) for n in _expand(m.group(1)) if not nums or n <= 2 * max(nums)]
        # a reference also cited in a table may first appear there: its place in the order is unknown
        elsewhere = {n for n in set(cited) if cited.count(n) > running.count(n)}
        for n in running:
            if n not in first_seen and n not in elsewhere:
                first_seen.append(n)
        jump = next((n for i, n in enumerate(first_seen) if i and n < max(first_seen[:i])), None)
        chk.add(FAIL if missing else PASS, "Citations pointing to non-existent references",
                ", ".join(map(str, missing)) or "none")
        chk.add(WARN if uncited else PASS, "References never cited in the text", ", ".join(map(str, uncited)) or "none")
        if jump is not None:
            before = first_seen[:first_seen.index(jump)]
            later = min(n for n in before if n > jump)
            note = f"out of order: reference {later} is cited before reference {jump} first appears"
        else:
            note = "yes"
        chk.add(WARN if jump is not None else PASS, "Numbering follows order of first citation", note)
        chk.summary = f"Numeric style: {len(set(cited))} distinct references cited, {len(nums)} listed"
        return chk.settle()

    # author–year
    keyed = [r for r in refs if r.first_author and r.year]
    info = {id(r): (_tokens(_authors(r)[0]), _tokens(_authors(r)[1])) for r in keyed}
    # "World Health Organization (WHO). 2020." is cited as "WHO 2020"
    acronyms = {id(r): {a.lower() for a in re.findall(r"\(([A-Z]{2,})\)", _authors(r)[1])} | _org_acronyms(_authors(r)[1])
                for r in keyed}
    by_year: dict[str, list[Ref]] = {}
    for r in keyed:
        by_year.setdefault(r.year, []).append(r)
    ref_surnames = {t for r in keyed for t in info[id(r)][0]}
    used: set[int] = set()
    missing = []
    for m in AY_CIT.finditer(body):
        shown = m.group(0).rstrip(")").replace(" (", " ").strip()
        name = re.split(r"\s(?:and|&|et)\s?", m.group(1))[0]
        name = re.sub(r"\s\([^\W\d_]+\)$", "", name)
        if not name[0].isupper() or _fold(name) in _NOT_NAMES:
            continue
        want, year = _tokens(name), m.group(2)
        # a year still to come is part of a name: "FOSS-Soxtec 2050", "Agenda 2063" (field test)
        if not want or (year[:4].isdigit() and int(year[:4]) > datetime.date.today().year + 1):
            continue
        # the cited surname is (part of) the first author's surname: "Majd" for "Soleymani Majd", "Budak" for
        # "Ozturkoglu-Budak"; else one of the other authors, as in "De La Hera, Oliete, and Gómez 2013"
        same = by_year.get(year, [])
        if re.fullmatch(r"\d{4}[a-z]", year):  # "2023a" against a list that prints the year without its letter
            same = same + by_year.get(year[:4], [])
        hit = [r for r in same if want <= info[id(r)][0]] or [r for r in same if want <= info[id(r)][1]] or \
              [r for r in same if name.isupper() and _fold(name) in acronyms[id(r)]]
        if hit:
            used.update(id(r) for r in hit)
            continue
        # flag if the surname is a known first author, or the match clearly has citation shape
        # ("et al.", "X and Y", or inside parentheses) — avoids ordinary capitalised words + years.
        # An acronym ("UV 1900i", "UE 2015") counts only as a known author.
        pos = m.start()
        prev = body[max(0, pos - 2):pos]
        acronym = name.isupper() and len(name) <= 4
        shaped = "et al." in shown or " and " in shown or " & " in shown or \
            (not acronym and ("(" in prev or "; " in prev))
        if (want & ref_surnames) or shaped:
            missing.append(shown)
    fbody = _fold(body)
    for r in keyed:
        if id(r) in used:
            continue
        first, block = _authors(r)
        yr = re.escape(r.year)
        words = [t for t in re.split(r"[^a-z']+", _fold(first)) if len(t) > 1]
        acr = re.findall(r"\(([A-Z]{2,})\)", block) + sorted(acronyms[id(r)])  # "Food and Agriculture Organization (FAO)"
        if any(re.search(rf"\b{re.escape(w)}\b[^()]{{0,120}}?\(?{yr}", fbody) for w in words[:3]) \
                or any(re.search(rf"\b{re.escape(a.lower())}\b\)?[\s,]*\(?{yr}", fbody) for a in acr) \
                or re.search(rf"{re.escape(_fold(block).strip(' .'))}\s*\(?{yr}", fbody):
            used.add(id(r))
    uncited = [r.raw[:80] for r in keyed if id(r) not in used]
    chk.add(FAIL if missing else PASS, "Citations without a matching reference (author + year)",
            "; ".join(sorted(set(missing))) or "none")
    chk.add(WARN if uncited else PASS, "References never cited in the text", " | ".join(uncited) or "none")
    chk.summary = f"Author–year style: {len(keyed) - len(uncited)} of {len(keyed)} references cited in the text"
    return chk.settle()
