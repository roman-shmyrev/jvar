"""Reference checker: status model shared with the browser (site/assets/refcheck.js).

Three independent questions per record:
  1. Is a DOI present and well-formed?                      -> doiFormat: ok | invalid | none
  2. Could the identifier be resolved to a metadata source? -> registry.outcome
  3. Do the checked fields (title, first author, year) agree with that metadata? -> fields[*].status

Rules that must hold (JVAR spec P1):
  * absence from Crossref never means "the DOI does not exist";
  * missing data is never a discrepancy;
  * an unchecked field never contributes to a positive result;
  * a network failure is never a verdict about the source.

The logic is a line-by-line port of refcheck.js; tests in verify/tests run both on the same control set.
"""
from __future__ import annotations

import json
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

VERSION = "0.3.2"
TOOL = "JVAR reference checker"
CHECKED = ("title", "firstAuthor", "year")
NOT_CHECKED = ("coAuthors", "journal", "volume", "pages")
TH = {"title_match": 0.85, "title_differ": 0.60, "foreign_min": 3, "timeout_s": 15}
SOURCES = [
    {"name": "Crossref REST API", "url": "https://api.crossref.org/works/{doi}", "when": "every DOI"},
    {"name": "DOI registration agency lookup (doi.org)", "url": "https://doi.org/doiRA/{doi}", "when": "DOI not found in Crossref"},
    {"name": "DataCite REST API", "url": "https://api.datacite.org/dois/{doi}", "when": "DOI registered with DataCite"},
    {"name": "Agency metadata in CSL JSON (mEDRA, KISTI, EU Publications Office)", "url": "https://data.medra.org/{doi}",
     "when": "DOI registered with mEDRA, KISTI or the EU Publications Office"},
]
# agencies that give their records in CSL JSON to anyone who asks (content negotiation), browsers included
CSL_RA = {"mEDRA": "https://data.medra.org/", "KISTI": "https://doi.or.kr/data/", "OP": "https://ra.publications.europa.eu/data/"}
CSL_ACCEPT = "application/vnd.citationstyles.csl+json"

def asset_path(name: str) -> Path:
    """Shared asset: the site copy (single source) inside the repository, otherwise the copy bundled with the package."""
    site = Path(__file__).resolve().parents[2] / "site" / "assets" / name
    return site if site.exists() else Path(__file__).resolve().parent / "assets" / name


I18N_PATH = asset_path("refcheck-i18n.js")


def load_i18n() -> dict:
    txt = I18N_PATH.read_text(encoding="utf-8")
    return json.loads(txt[txt.index("{"): txt.rindex("}") + 1])


# ------------------------------------------------------------------ character classes (identical in JS)
UP = "A-ZÀ-ÖØ-ÞĀ-ſƀ-ɏḀ-ỿА-ЯЁΑ-Ω"
LO = "a-zß-öø-ÿĀ-ſƀ-ɏḀ-ỿа-яёα-ως"
LET = UP + LO + "'’"
PART = r"(?:(?:[Vv]an|[Vv]on|[Dd]er|[Dd]en|[Dd]ella|[Dd]el|[Dd]e|[Dd]i|[Dd]a|[Dd]u|[Dd]os|[Dd]as|[Dd]o|[Ll]e|[Ll]a|[Tt]er|[Tt]en|['’]t|al|el)\s+)*"
SUR = rf"[{UP}][{LET}]+(?:-[{LET}]{{2,}}){{0,3}}"  # "Romero-del-Castillo"
INIT = rf"(?:(?:(?:[{UP}]\.\s?-?){{1,4}}|[{UP}](?:-?[{UP}]|-[a-z]|d(?:[aeo]s?(?=[{UP}]))?){{0,4}}(?:\s+d[aeo]s?\s+[{UP}])?|[{UP}](?:\s[{UP}]){{1,3}})(?:,?\s+(?:Jr|Sr|2nd|3rd|[4-9]th|III|II|IV)\b\.?)?)"
# "LTGF", "EdS", "S-M", "G-JE", "H-y" (PubMed), "G L" (initials apart); a suffix after the initials: "Adcock EW 3rd", "Jacobs DR Jr"
INITD = rf"(?:[{UP}]\.\s?-?){{1,4}}"
END = r"(?=\s*(?:[,;.(&]|and\s|и\s|et\s+al|$))"
RX_A = re.compile(rf"^\s*({PART})({SUR}),?\s+({INIT}){END}")
RX_B = re.compile(rf"^\s*({INITD})\s*({PART})({SUR}){END}")
RX_D = re.compile(rf"^\s*({PART})({SUR})\s+(?:et\s+al|и\s+др)")
ORG = r"(?:Organi[sz]ation|Institute|Association|Committee|Authority|Panel|Society|Council|Department|Agency|Foundation|University|Ministry|Commission|Office|Board|Cent(?:re|er)|Group|Consortium|Service|Bureau|Federation|Network|Union|Alimentarius)"
RX_A2 = re.compile(rf"^(?![^,.;]*\b{ORG}\b)\s*({PART})({SUR}(?:\s+(?:[eyi]\s+)?{PART}{SUR}){{1,2}}),?\s+({INIT}){END}")
# one name only, before a co-author in Vancouver form ("Deepika, Dakal TC, Sharma NK"); the comma stays for the co-authors
RX_E = re.compile(rf"^\s*()([{UP}][{LO}]{{2,}})(?=,\s+{PART}{SUR},?\s+{INIT}{END})")
# the particle after the surname, before the initials ("Campos de ACLP" for "de Campos"): read as "de Campos"
RX_F = re.compile(rf"^\s*({SUR})\s+((?:de|da|do|dos|das|del|della|di|du|van|von)\s+)({INIT}){END}")
# an Arabic surname whose second part is printed in lower case ("Al haj OA", "El harfi S"); with a capital it is RX_A2
RX_G = re.compile(rf"^\s*()((?:Al|El|al|el)\s+[{LO}]{{2,}}(?:-[{LET}]{{2,}})?),?\s+({INIT}){END}")
# a Portuguese particle put after the initials, as PubMed prints it ("Silva CN da", "Souza VR de")
RX_H = re.compile(rf"^\s*()({SUR})\s+({INIT})\s+(?:da|de|do|dos|das){END}")
RX_C = re.compile(rf"^\s*({PART})({SUR}),\s+([{UP}][{LO}]+)(?=\s*(?:[,;.(&]|[{UP}]\.|and\s|$))")
# the second part of a compound surname is not initials in capitals ("Mebane IL, Muldoon MF" is not "Mebane IL" + "M")
RX_TAIL = re.compile(rf"(?:\s*(?:,\s*(?:&|and)|,|;|&|and|и)\s*(?:{PART}{SUR}(?:\s+(?:[eyi]\s+)?{PART}(?![{UP}]+(?![{LET}])){SUR}){{0,2}}(?:\s*\([^)]*\))?,?\s+{INIT}(?![{LET}])(?:\s+(?:da|de|do|dos|das)(?![{LET}]))?|{INITD}\s*{PART}{SUR}))*"
                     rf"(?:,?\s*(?:et\s+al|и\s+др)\.?)?"
                     r"[\s.,:]*(?:\(\s*(?:[0-9]{4}[a-z]?(?:,\s*[A-Z][a-z]+\.?(?:\s+\d{1,2})?)?|n\.d\.)\s*\)|[0-9]{4}[a-z]?)?[\s.,:]*")
DOI_RX = re.compile(r"10\.[0-9]{4,9}(?:\.[0-9]+)*/[^\s\"]+", re.I)  # SICI DOIs contain < and >
URL_RX = re.compile(r"(?:https?://|www\.)\S+", re.I)
NUM_RX = re.compile(r"^\s*(?:\[[0-9]{1,3}\]|[0-9]{1,3}[.)])(?:\s+|(?=[^\W\d_]))")  # "10.Shui LM": glued to the author
HEADING_RX = re.compile(r"^\s*(references|bibliography|literature cited|список литературы|литература|список источников|библиография)\s*:?\s*$", re.I)
CYR = re.compile("[а-яё]")
LAT = re.compile("[a-z]")
# letters of the other scripts a title or a name can come in: Greek, Hebrew, Arabic and Persian, Thai, Japanese, Chinese,
# Korean
OTH = re.compile("[\u0370-\u03ff\u0590-\u06ff\u0750-\u077f\u0e00-\u0e7f\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\ufb50-\ufdff\ufe70-\ufeff]")

STOP = set("""the and for with from into onto its their are was were has have had this that these those via using use used
based between during under over after before upon about than then also not but our your can may new among within without
per versus toward towards какой для при как что его это или под над без про она они оно был была были быть все всех также так""".split())
META = set("""vol volume issue pp pages page suppl supplement doi https http org www accessed retrieved available online press
journal edn eds editor editors russian english chinese german french spanish ред под изд вып стр том журнал art article
january february march april may june july august september october november december jan feb mar apr jun jul aug sep sept
oct nov dec номер выпуск""".split())


FOLD_EXTRA = str.maketrans({"ł": "l", "Ł": "L", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D", "ı": "i", "æ": "ae", "Æ": "AE",
                            "œ": "oe", "Œ": "OE", "þ": "th", "Þ": "Th", "ß": "ss", "ẞ": "SS", "ʼ": "'"})


# Cyrillic and Latin letters that look the same; a word typed in one script with a few letters of the other
# ("Abelbaeviсh" with a Cyrillic "с" in a registry record) is read in the script of most of its letters
HOMO_C, HOMO_L = "авекмнорстухіјѕ", "abekmhopctyxijs"
C2L, L2C = str.maketrans(HOMO_C, HOMO_L), str.maketrans(HOMO_L[:12], HOMO_C[:12])


def _one_script(w: str) -> str:
    lat, cyr = len(re.findall("[a-z]", w)), len(re.findall("[а-яёіјѕ]", w))
    if not (lat and cyr):
        return w
    v = w.translate(C2L) if lat >= cyr else w.translate(L2C)
    return v if not (re.search("[а-яёіјѕ]", v) and re.search("[a-z]", v)) else w


def unmojibake(s: str) -> str:
    """UTF-8 read as Latin-1 in a registry record ("MÃ©dicis" for "Médicis"); left as it is if it does not decode."""
    if not re.search("[ÃÂÅÄ][-¿]", s):
        return s
    try:
        return s.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def fold(s: str | None) -> str:
    s = unicodedata.normalize("NFKD", unmojibake(s or "").translate(FOLD_EXTRA))
    s = re.sub("[̀-ͯ]", "", s).lower()
    return " ".join(_one_script(w) for w in "".join(c if c.isalnum() else " " for c in s).split())


def significant(s: str | None) -> list[str]:
    return [w for w in fold(s).split() if len(w) >= 3 and not re.fullmatch(r"[0-9]+", w) and w not in STOP]


def clean_registry(s: str | None) -> str:
    s = re.sub(r"<[^>]+>", " ", s or "")
    for a, b in (("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&#39;", "'")):
        s = s.replace(a, b)
    # numeric references left in a deposited title ("&#x201C;Metabolic Reprogramming&#x201D;")
    s = re.sub(r"&#(?:x([0-9a-fA-F]{1,6})|([0-9]{1,7}));",
               lambda m: chr(int(m.group(1), 16) if m.group(1) else int(m.group(2)))
               if (int(m.group(1), 16) if m.group(1) else int(m.group(2))) <= 0x10FFFF else m.group(0), s)
    return " ".join(s.split())


# a section heading before the title ("Experimental immunology<br>The influence of ...") and an article-type label
# ("REVIEW ARTICLE: The Immune System ...") are not part of the title; "RETRACTED ARTICLE:" stays, it matters to the reader
RX_TYPE_LABEL = re.compile(r"^(?:(?:REVIEW|ORIGINAL|RESEARCH|SHORT|BRIEF|RAPID|MINI|INVITED|FULL[- ]LENGTH)\s+)?"
                           r"(?:ARTICLE|PAPER|COMMUNICATION|REPORT|REVIEW)S?:\s+")


# the genre of a piece written before or after its title in the registry, in ordinary case ("Editorial: Immune Modulation
# by Flavonoids", "Review Article: Sarcopenia: …", "Microwave-Assisted Extraction of Bioactive Compounds (Review)")
RX_GENRE = re.compile(r"^(?:Editorial|Commentary|Perspective|Opinion|Correspondence|Mini[- ]?[Rr]eview|Review(?: [Aa]rticle)?"
                      r"|Letter(?: to the [Ee]ditor)?)\s*:\s+|^Review(?:\.\s+|\s+(?=[A-Z]))|\s*\((?:Review|Mini[- ]?[Rr]eview|Editorial)\)\s*$")


def registry_title(s: str | None) -> str:
    # markup escaped twice ("Experimental immunology&lt;br&gt;The influence of vitamin B&lt;sub&gt;12&lt;/sub&gt;")
    s = re.sub(r"&lt;(/?(?:br|sub|sup|i|b|em|strong|scp|span)\b[^&<>]*)&gt;", r"<\1>", s or "", flags=re.I)
    parts = re.split(r"<br\s*/?>", s, flags=re.I)
    if len(parts) > 1 and len(significant(clean_registry(parts[-1]))) >= 3:
        s = parts[-1]
    s = RX_TYPE_LABEL.sub("", clean_registry(s))
    t = RX_GENRE.sub("", s)
    return t if len(significant(t)) >= 2 else s


def enc(s: str) -> str:
    """== encodeURIComponent"""
    return urllib.parse.quote(s, safe="!*'()")


def crossref_url(doi: str) -> str:
    return "https://api.crossref.org/works/" + enc(doi)


def csl_url(ra: str, doi: str) -> str:
    return CSL_RA[ra] + enc(doi)


def ra_url(doi: str) -> str:
    return "https://doi.org/doiRA/" + "/".join(enc(p) for p in doi.split("/"))


def datacite_url(doi: str) -> str:
    return "https://api.datacite.org/dois/" + enc(doi)


def doi_link(doi: str) -> str:
    return "https://doi.org/" + "/".join(enc(p) for p in doi.split("/"))


# ------------------------------------------------------------------ splitting
def split_records(text: str) -> dict:
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n").replace(" ", " ")
    lines = text.split("\n")
    non_empty = [ln for ln in lines if ln.strip()]
    has_blank = bool(re.search(r"\n[ \t]*\n", text.strip()))
    numbered = sum(1 for ln in non_empty if NUM_RX.match(ln))
    blocks: list[list[str]] = []
    joined = 0
    if has_blank:
        mode = "blank"
        cur: list[str] = []
        for ln in lines:
            if ln.strip():
                cur.append(ln)
            elif cur:
                blocks.append(cur)
                cur = []
        if cur:
            blocks.append(cur)
    elif numbered >= 2:
        mode = "numbered"
        for ln in non_empty:
            if NUM_RX.match(ln) or not blocks:
                blocks.append([ln])
            else:
                blocks[-1].append(ln)
                joined += 1
    else:
        mode = "lines"
        for ln in non_empty:
            if blocks and _continues(blocks[-1][-1], ln, bool(DOI_RX.search(_join(blocks[-1])))):
                blocks[-1].append(ln)
                joined += 1
            else:
                blocks.append([ln])
    records, ignored = [], 0
    for b in blocks:
        raw = _join(b)
        raw = NUM_RX.sub("", raw, count=1).strip()
        if not raw or HEADING_RX.match(raw) or (not DOI_RX.search(raw) and len(fold(raw)) < 10):
            ignored += 1
            continue
        records.append({"n": len(records) + 1, "raw": raw})
    return {"mode": mode, "records": records, "joined": joined, "ignored": ignored}


def _continues(prev: str, line: str, block_has_doi: bool = False) -> bool:
    s = line.strip()
    if re.match(r"^(?:https?://|doi\s*:?\s*10\.|10\.[0-9]{4})", s, re.I):
        # a link or DOI on its own line belongs to the previous reference only if that one has no DOI yet
        return not block_has_doi or (_url_tail(prev.rstrip()) and not re.match(r"^(?:https?://|doi|10\.)", s, re.I))
    if re.match(f"^[{LO}]", s) and not (RX_A.match(s) or RX_D.match(s) or RX_C.match(s)):
        return True
    p = prev.rstrip()
    if _url_tail(p) and re.match(r"^[a-z0-9][\w.\-/()]*$", s.split(" ")[0]):
        return True
    return p.endswith("-") or p.endswith(",") or p.endswith("/")


def _join(lines: list[str]) -> str:
    out = ""
    for ln in lines:
        s = ln.strip()
        if not out:
            out = s
        elif _url_tail(out) and re.match(r"^[a-z0-9][\w.\-/()]*$", s.split(" ")[0] if s else ""):
            out += s  # a DOI or URL broken across lines
        else:
            out += " " + s
    return " ".join(out.split(" ")) if out else out


def _url_tail(s: str) -> bool:
    last = s.split(" ")[-1]
    return bool(re.search(r"(?:doi\.org/|https?://)\S*$", last, re.I) or re.search(r"10\.[0-9]{4,9}/\S*$", last)) \
        and bool(re.search(r"[/.\-]$", last))


# ------------------------------------------------------------------ DOI
def clean_doi(d: str) -> str:
    if re.search(r"%[0-9a-f]{2}", d, re.I):
        try:
            d = urllib.parse.unquote(d)
        except Exception:
            pass
    while d:
        last = d[-1]
        if last in ".,;:'\"»”’":
            d = d[:-1]
            continue
        if last == ")" and d.count("(") < d.count(")"):
            d = d[:-1]
            continue
        if last == "]" and d.count("[") < d.count("]"):
            d = d[:-1]
            continue
        if last == ">" and d.count("<") < d.count(">"):  # "<https://doi.org/10.1000/x>"
            d = d[:-1]
            continue
        break
    return d


def split_glued(d: str) -> list[str]:
    """Two DOIs written together without a space, as text copied from a PDF or a web page can have them
    ("10.21769/BioProtoc.191310.21769/BioProtoc.4752"): the DOI's own prefix does not come again inside a DOI."""
    m = re.match(r"10\.[0-9]{4,9}/", d)
    if not m:
        return [d]
    i = d.find(m.group(0), m.end())
    return [d[:i], *split_glued(d[i:])] if i > m.end() else [d]


# a space after the slash of a DOI, a line break in the PDF ("10.1001/ jamanetworkopen.2024.3604")
RX_DOI_BREAK = re.compile(r"(10\.[0-9]{4,9}/)\s+(?=[A-Za-z0-9])")


def find_doi(raw: str) -> dict:
    raw = re.sub(r"(10\.[0-9]{4,9})%2F", r"\1/", raw, flags=re.I)
    raw = RX_DOI_BREAK.sub(r"\1", raw)
    found = []
    for m in DOI_RX.finditer(raw):
        for d in split_glued(clean_doi(m.group(0))):
            if re.fullmatch(r"10\.[0-9]{4,9}(?:\.[0-9]+)*/\S+", d) and d.lower() not in [x.lower() for x in found]:
                found.append(d)
    if found:
        return {"doi": found[0], "doiKey": found[0].lower(), "doiFormat": "ok", "doiCount": len(found)}
    if re.search(r"\bdoi\b|doi\.org|\b10\.[0-9]", raw, re.I):
        return {"doi": None, "doiKey": None, "doiFormat": "invalid", "doiCount": 0}
    return {"doi": None, "doiKey": None, "doiFormat": "none", "doiCount": 0}


# a PubMed note about another record after the reference ("Erratum in: BMJ. 2024 Jun 28;385:q1450"): its year and
# title are not the reference's
RX_PM_NOTE = re.compile(r"\s(?:Erratum|Comment|Retraction|Update|Expression of concern|Corrected and republished|Republished)\s"
                        r"(?:in|for|of|from):.*$", re.S)


def strip_ids(raw: str) -> str:
    s = URL_RX.sub(" ", RX_PM_NOTE.sub("", RX_DOI_BREAK.sub(r"\1", raw)))
    s = DOI_RX.sub(" ", s)
    s = re.sub(r"\b(?:doi|DOI)\s*:?", " ", s)
    return " ".join(s.split())


# ------------------------------------------------------------------ parsing fields of the record
def parse_year(rest: str) -> dict:
    cands = []
    for m in re.finditer(r"[0-9]+", rest):
        s = m.group(0)
        if len(s) != 4 or not (1800 <= int(s) <= 2099):
            continue
        prev = rest[m.start() - 1] if m.start() > 0 else ""
        nxt = rest[m.end():m.end() + 2]
        if prev and prev in ":–-—/.":
            continue
        if re.match(r"^[–\-—][0-9]", nxt):
            continue
        # a year in parentheses is the date only when the bracket closes a part ("(2015). Title", "Smith J (2015) Title"),
        # not inside a title ("Lipid Oxidation (2005), 2nd edn")
        paren = prev == "(" and (m.start() < 2 or rest[m.start() - 2].isspace()) and \
            bool(re.match(r"[a-z]?(?:,\s*[A-Z][a-z]+\.?(?:\s+\d{1,2})?)?\)(?:[.:]|\s|$)", rest[m.end():]))
        after = bool(re.search(r"(^|[^\d])[.,]\s$", rest[:m.start()])) and bool(re.match(r"[a-z]?(?:[.,;)]|$)", nxt))
        vol = bool(re.match(r"[a-z]?\s*[,;]\s*(?!(?:19|20)\d\d\b)\d", rest[m.end():]))
        # a page or issue number after its label ("Vol. 12. No. 7. P. 1985" in GOST) is not a year
        page = bool(re.search(r"[.;]\s+(?:P|pp?|Pp|С|с|No|Art|№)\.?\s*$", rest[:m.start()]))
        # a volume that looks like a year right after the year (ACS: "Methods Mol. Biol. 2019, 1965, 139-153")
        page = page or bool(re.search(r"\b(?:1[89]|20)\d\d,\s$", rest[:m.start()])
                            and re.match(r"\s*(?:,\s*\d|\(\d)", rest[m.end():]))
        # a year inside a title in quotation marks ("“… in Southwest Ethiopia, 2022.” BMC Nutrition") belongs to the title
        pre, post = rest[:m.start()], rest[m.end():]
        quoted = any(pre.rfind(o) > pre.rfind(c) and c in post for o, c in (("“", "”"), ("«", "»"))) or \
            (pre.count('"') % 2 == 1 and '"' in post)
        # right after the author list ("Yimer, S., 2022. Title", Harvard as Elsevier prints it)
        auth = bool(re.search(r"\b[A-Z]\.?,\s$", pre))
        cands.append((s, paren, after or vol, vol, page or quoted, auth))
    if any(not c[4] for c in cands):
        cands = [c for c in cands if not c[4]]
    vals = list(dict.fromkeys(c[0] for c in cands))
    if not vals:
        return {"state": "missing", "parsed": None, "source": None, "candidates": []}
    if len(vals) == 1:
        return {"state": "ok", "parsed": vals[0], "source": vals[0], "candidates": vals}
    # the year before the volume ("BMC Nutr. 2022;8", "Foods 2020, 9, 1") wins over a year in the title
    # ("... School-Aged Children, 2019. BMC Nutr. 2022;8")
    vy = list(dict.fromkeys(c[0] for c in cands if c[3]))
    if len(vy) == 1:
        return {"state": "ok", "parsed": vy[0], "source": vy[0], "candidates": vals}
    par = list(dict.fromkeys(c[0] for c in cands if c[1]))
    if len(par) == 1:
        return {"state": "ok", "parsed": par[0], "source": "(" + par[0] + ")", "candidates": vals}
    au = list(dict.fromkeys(c[0] for c in cands if c[5]))
    if len(au) == 1:
        return {"state": "ok", "parsed": au[0], "source": au[0], "candidates": vals}
    aft = list(dict.fromkeys(c[0] for c in cands if c[2]))
    if len(aft) == 1:
        return {"state": "ok", "parsed": aft[0], "source": aft[0], "candidates": vals}
    return {"state": "ambiguous", "parsed": None, "source": None, "candidates": vals}


def parse_author(rest: str) -> dict:
    if not significant(rest) and not re.search(f"[{UP}{LO}]{{2,}}", rest):
        return {"state": "missing", "parsed": None, "source": None, "end": 0}
    for rx, part_i, sur_i in ((RX_A, 1, 2), (RX_A2, 1, 2), (RX_B, 2, 3), (RX_D, 1, 2), (RX_C, 1, 2), (RX_E, 1, 2), (RX_F, 2, 1), (RX_G, 1, 2), (RX_H, 1, 2)):
        m = rx.match(rest)
        if m and (re.search(f"[{LO}]", m.group(sur_i)) or rx is RX_A and re.fullmatch(f"[{UP}]{{4,}}", m.group(sur_i)) and re.search("[AEIOUY]", m.group(sur_i))):
            surname = (m.group(part_i) + m.group(sur_i)).strip()
            return {"state": "ok", "parsed": surname, "source": m.group(0).strip(), "end": m.end()}
    return {"state": "unrecognized", "parsed": None, "source": None, "end": 0}


def title_segment(rest: str, author: dict) -> str | None:
    q = re.search(r"[«“\"]([^»”\"]{10,})[»”\"]", rest)
    if q:
        return q.group(1).strip()
    if author["state"] != "ok":
        return None
    start = author["end"]
    t = RX_TAIL.match(rest, start)
    if t:
        start = t.end()
    seg = rest[start:]
    if " // " in seg:
        seg = seg[: seg.index(" // ")]
    m = re.search(rf"[.?!](?=\s+[{UP}0-9(]|\s*$)", seg)
    if m:
        seg = seg[: m.end()] if seg[m.start()] in "?!" else seg[: m.start()]
    seg = seg.strip(" .,;:")
    return seg if len(significant(seg)) >= 2 else None


# ------------------------------------------------------------------ registry
def http_fetch(url: str, timeout: float = TH["timeout_s"]) -> dict:
    t0 = time.monotonic()
    accept = CSL_ACCEPT if any(url.startswith(p) for p in CSL_RA.values()) else "application/json"
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": f"jvar-refcheck/{VERSION}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = json.loads(r.read().decode("utf-8"))
            return {"status": r.status, "body": body, "ms": int((time.monotonic() - t0) * 1000)}
    except urllib.error.HTTPError as e:
        return {"status": e.code, "body": None, "ms": int((time.monotonic() - t0) * 1000)}
    except (TimeoutError,) as e:  # noqa: F841
        return {"status": "timeout", "body": None, "ms": int((time.monotonic() - t0) * 1000)}
    except urllib.error.URLError as e:
        st = "timeout" if "timed out" in str(e.reason) else "network"
        return {"status": st, "body": None, "ms": int((time.monotonic() - t0) * 1000)}
    except Exception:
        return {"status": "network", "body": None, "ms": int((time.monotonic() - t0) * 1000)}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _tech(service: str, q: dict) -> dict:
    st = q["status"]
    if st == "timeout":
        return {"code": "tech_timeout", "params": {"service": service, "sec": TH["timeout_s"]}}
    if st == "network":
        return {"code": "tech_network", "params": {"service": service}}
    if st == 429:
        return {"code": "tech_429", "params": {"service": service}}
    return {"code": "tech_http", "params": {"service": service, "code": st}}


# a tail copied with the DOI from a publisher's page or from PubMed: "/full", "/S1", "/figures/6", a PubMed number
# glued to the end ("10.18637/jss.v050.i12" + "25317082"). Only tried when the DOI as written does not exist.
RX_DOI_PAGE_TAIL = re.compile(r"^(10\.[0-9]{4,9}/.+?)(?:/(?:full|abstract|pdf|epdf|meta|metrics|cover|html?|fulltext|s\d{1,2}|figures?/\d+|tables?/\d+)|[#?].*)$", re.I)
# dashes a page has in place of the hyphens of a DOI ("10.1016/b978–0–12–815251–5.00002–5"), put there by typesetting
RX_DOI_DASH = re.compile("[\u2010-\u2015\u2212]")


def trimmed_dois(doi: str) -> list[str]:
    m = RX_DOI_PAGE_TAIL.match(doi)
    if m:
        return [m.group(1)]
    # a PubMed number or the year of the reference glued to the end ("10.18637/jss.v050.i12" + "25317082",
    # "10.1016/j.foodchem.2019.125260" + "2019"); each is tried in turn. A five- or six-digit article number only after a
    # dot ("…2023.105959" + "40829224"): a DOI printed without its hyphens ("s41598018290322") is not cut
    out = []
    for rx in (r"^(10\.[0-9]{4,9}/.*(?:\D\d{2,4}|\.\d{5,6}))(\d{8})$", r"^(10\.[0-9]{4,9}/.*\D\d{3,8})((?:19|20)\d{2})$"):
        m = re.match(rx, doi)
        if m and m.group(1) not in out:
            out.append(m.group(1))
    return out


def repaired_dois(doi: str) -> list[str]:
    """What a DOI that does not exist may have been before typesetting or copying; most likely first."""
    d = RX_DOI_DASH.sub("-", doi)
    return ([d] if d != doi else []) + trimmed_dois(d)


def lookup(doi: str, fetch: Callable[[str], dict], now: Callable[[], str] = _now) -> dict:
    ev: dict = {"queries": [], "outcome": None, "source": None, "ra": None, "fetchedAt": None, "recordUrl": None,
                "crossref": None, "detail": None, "meta": None}

    def q(service: str, url: str) -> dict:
        r = fetch(url)
        ev["queries"].append({"service": service, "url": url, "status": r["status"], "ms": r.get("ms"), "at": now()})
        return r

    cr = q("Crossref", crossref_url(doi))
    if cr["status"] == 200 and cr.get("body"):
        ev.update(outcome="crossref", source="Crossref", ra="Crossref", fetchedAt=ev["queries"][-1]["at"],
                  recordUrl=crossref_url(doi), crossref="found", meta=meta_crossref(cr["body"].get("message") or {}))
        return ev
    if cr["status"] != 404:
        ev.update(outcome="technical", detail=_tech("Crossref", cr), crossref="error")
        return ev
    ev["crossref"] = "not_found"
    ra = q("doi.org", ra_url(doi))
    if ra["status"] != 200 or not isinstance(ra.get("body"), list) or not ra["body"]:
        ev.update(outcome="technical", detail=_tech("doi.org", ra))
        return ev
    info = ra["body"][0]
    agency = info.get("RA")
    status = (info.get("status") or "").lower()
    if not agency:
        if "does not exist" in status:
            ev["outcome"] = "not_found"
            # the same DOI with hyphens for dashes or without a copied tail: a hint for the reader, never a positive result
            for cand in repaired_dois(doi):
                r = q("Crossref", crossref_url(cand))
                if r["status"] == 200 and r.get("body"):
                    ev.update(trimmed=cand, recordUrl=crossref_url(cand), meta=meta_crossref(r["body"].get("message") or {}))
                    break
        elif "invalid" in status:
            ev["outcome"] = "invalid_ra"
        else:
            ev.update(outcome="technical", detail={"code": "tech_http", "params": {"service": "doi.org", "code": ra["status"]}})
        return ev
    ev["ra"] = agency
    if agency == "DataCite":
        dc = q("DataCite", datacite_url(doi))
        if dc["status"] == 200 and dc.get("body"):
            ev.update(outcome="datacite", source="DataCite", fetchedAt=ev["queries"][-1]["at"],
                      recordUrl=datacite_url(doi), meta=meta_datacite(dc["body"]))
        elif dc["status"] == 404:
            ev["outcome"] = "ra_inconsistent"
        else:
            ev.update(outcome="technical", detail=_tech("DataCite", dc))
        return ev
    if agency == "Crossref":
        ev["outcome"] = "ra_inconsistent"
        return ev
    if agency in CSL_RA:
        url = csl_url(agency, doi)
        r = q(agency, url)
        if r["status"] == 200 and isinstance(r.get("body"), dict):
            ev.update(outcome="csl", source=agency, fetchedAt=ev["queries"][-1]["at"], recordUrl=url, meta=meta_csl(r["body"]))
        else:
            ev.update(outcome="technical", detail=_tech(agency, r))
        return ev
    ev["outcome"] = "other_ra"
    return ev


def _years_cr(m: dict) -> list[int]:
    ys = []
    # the dates of the journal issue too: a digitised back issue keeps the year of print there
    iss = m.get("journal-issue") or {}
    for src, k in [(m, "published-print"), (m, "published-online"), (m, "issued"), (m, "published"),
                   (iss, "published-print"), (iss, "published-online")]:
        try:
            y = (src.get(k) or {}).get("date-parts")[0][0]
        except (TypeError, IndexError, KeyError):
            y = None
        if isinstance(y, int) and y not in ys:
            ys.append(y)
    return ys


def _year_of(parts) -> int | None:
    try:
        y = parts[0][0]
    except (TypeError, IndexError, KeyError):
        return None
    return y if isinstance(y, int) else None


def _has_print_cr(m: dict) -> bool:
    iss = m.get("journal-issue") or {}
    return bool(m.get("published-print") or iss.get("published-print") or iss.get("published-online"))


# notices the registry links to the work ("updated-by"), most serious first; corrections and errata are not listed
UPDATES = ("retraction", "partial_retraction", "withdrawal", "removal", "expression_of_concern")


def _date_cr(d: dict | None) -> str:
    try:
        return "-".join(f"{x:02d}" if i else str(x) for i, x in enumerate(d["date-parts"][0]))
    except (KeyError, IndexError, TypeError):
        return ""


def _updates_cr(m: dict) -> list[dict]:
    ups = [{"type": u.get("type"), "doi": u.get("DOI") or "", "date": _date_cr(u.get("updated")), "source": u.get("source") or ""}
           for u in m.get("updated-by") or [] if u.get("type") in UPDATES]
    return sorted(ups, key=lambda u: UPDATES.index(u["type"]))


def meta_crossref(m: dict) -> dict:
    authors = m.get("author") or []
    first = next((a for a in authors if a.get("sequence") == "first"), authors[0] if authors else None)
    fam = (first.get("family") or first.get("name")) if first else None
    return {
        "title": registry_title((m.get("title") or [""])[0]) if m.get("title") else "",
        "subtitle": clean_registry((m.get("subtitle") or [""])[0]) if m.get("subtitle") else "",
        # the other titles of the record, usually the English translation of a title in another language
        "altTitles": [t for t in (registry_title(x) for x in (m.get("title") or [])[1:]) if t],
        "firstAuthor": fam,
        # full names of the authors marked first (a record may list two, or swap given and family names)
        "firstNames": [" ".join(x for x in (a.get("given"), a.get("family") or a.get("name")) if x)
                       for a in authors if a is first or a.get("sequence") == "first"],
        "authors": [" ".join(x for x in (a.get("given"), a.get("family") or a.get("name")) if x) for a in authors],
        # family names of the first three authors in the order of the record
        "families": [a.get("family") or a.get("name") or "" for a in authors[:3]],
        # the registry lists a group first ("WRITING COMMITTEE MEMBERS*"): the first person after it
        "firstPerson": next((a.get("family") for a in authors if a.get("family")), None) if first and not first.get("family") else None,
        # the first author is an organisation (a name without a family name): "EFSA Scientific Committee"
        "firstGroup": first.get("name") if first and not first.get("family") and first.get("name") else None,
        "years": _years_cr(m),
        "hasPrint": _has_print_cr(m),
        # the year the DOI was registered: an article put online ahead of its issue is often cited by that year
        "created": _year_of((m.get("created") or {}).get("date-parts")),
        "container": [clean_registry(x) for x in (m.get("container-title") or []) + (m.get("short-container-title") or [])],
        "publisher": m.get("publisher") or "",
        "volume": m.get("volume"), "pages": m.get("page"), "type": m.get("type"),
        "updates": _updates_cr(m),
        # this DOI is itself the notice about another work (some publishers file the notice under the work's own DOI)
        "noticeFor": [u.get("DOI") or "" for u in m.get("update-to") or []
                      if u.get("type") in UPDATES and (u.get("DOI") or "").lower() != (m.get("DOI") or "").lower()],
    }


def meta_csl(m: dict) -> dict:
    """A record in CSL JSON. An author may be one string ("literal"): a person ("Alberici Noemi") or an organisation."""
    authors = [a for a in m.get("author") or [] if isinstance(a, dict)]
    first = authors[0] if authors else None

    def fam(a):
        return a.get("family") or a.get("literal") or a.get("name") or ""

    def one(v):
        return (v[0] if v else "") if isinstance(v, list) else (v or "")

    ys = []
    for k in ("issued", "published-print", "published-online"):
        y = _year_of((m.get(k) or {}).get("date-parts"))
        if y and y not in ys:
            ys.append(y)
    return {
        "title": registry_title(one(m.get("title"))) if one(m.get("title")) else "",
        "subtitle": clean_registry(one(m.get("subtitle"))),
        "altTitles": [],
        "firstAuthor": fam(first) or None if first else None,
        "firstNames": [" ".join(x for x in (first.get("given"), fam(first)) if x)] if first else [],
        "authors": [" ".join(x for x in (a.get("given"), fam(a)) if x) for a in authors],
        "families": [fam(a) for a in authors[:3]],
        "firstPerson": None,
        "firstGroup": first.get("literal") if first and not first.get("family") and first.get("literal") else None,
        "years": ys,
        "hasPrint": None,
        "created": None,
        "container": [clean_registry(one(m.get("container-title")))] if one(m.get("container-title")) else [],
        "publisher": m.get("publisher") or "",
        "volume": m.get("volume"), "pages": m.get("page"), "type": m.get("type"),
        "updates": [], "noticeFor": [],
    }


def meta_datacite(body: dict) -> dict:
    a = (body.get("data") or {}).get("attributes") or {}
    titles = a.get("titles") or []
    creators = a.get("creators") or []
    c0 = creators[0] if creators else None
    fam = None
    if c0:
        fam = c0.get("familyName") or (c0.get("name") or "").split(",")[0] or None
    pub = a.get("publisher")
    pub = pub.get("name") if isinstance(pub, dict) else (pub or "")
    cont = a.get("container") or {}
    y = a.get("publicationYear")
    try:
        y = int(y) if y is not None else None
    except (TypeError, ValueError):
        y = None
    return {
        "title": registry_title(titles[0].get("title")) if titles else "",
        "subtitle": "",
        "altTitles": [t for t in (registry_title(x.get("title")) for x in titles[1:]
                                  if x.get("titleType") in ("TranslatedTitle", "AlternativeTitle")) if t],
        "firstAuthor": fam,
        "firstNames": [c0.get("name") or ""] if c0 else [],
        "firstGroup": (c0.get("name") or None) if c0 and c0.get("nameType") == "Organizational" else None,
        "authors": [c.get("name") or "" for c in creators],
        "families": [c.get("familyName") or (c.get("name") or "").split(",")[0] for c in creators[:3]],
        "years": [y] if y else [],
        "container": [cont.get("title")] if cont.get("title") else [],
        "publisher": pub, "volume": None, "pages": None, "type": (a.get("types") or {}).get("resourceTypeGeneral"),
    }


# ------------------------------------------------------------------ comparison
def _explained_set(meta: dict) -> set[str]:
    words = set(fold(" ".join([meta.get("title") or "", meta.get("subtitle") or "", " ".join(meta.get("authors") or []),
                               " ".join(meta.get("container") or []), meta.get("publisher") or ""])).split())
    return words | META


def _explained(w: str, E: set[str]) -> bool:
    if w in E:
        return True
    for e in E:
        if len(w) >= 3 and e.startswith(w):
            return True
        if len(e) >= 4 and w.startswith(e):
            return True
    return False


def _script(words: list[str]) -> str:
    c = sum(1 for w in words if CYR.search(w))
    l_ = sum(1 for w in words if LAT.search(w))
    o = sum(1 for w in words if OTH.search(w))
    if o > max(c, l_):
        return "oth"
    return "cyr" if c > l_ else ("lat" if l_ else "")


def _f(field: str, status: str, source=None, parsed=None, registry=None, code: str = "", params: dict | None = None,
       score: dict | None = None) -> dict:
    rule = {"title": "rule_title", "firstAuthor": "rule_author", "year": "rule_year"}.get(field)
    return {"field": field, "status": status, "source": source, "parsed": parsed, "registry": registry,
            "explanation": {"code": code, "params": params or {}}, "rule": rule, "score": score}


# "RETRACTED ARTICLE:" before the title of a retracted work: the registry notice already warns about it, and the label
# is not part of the title the reference gives
RX_RETRACTED_LABEL = re.compile(r"^(?:RETRACTED|WITHDRAWN)(?:\s+ARTICLE)?\s*:\s*", re.I)
# the number of a chapter in a book series before its title ("Chapter 1 Fish-Induced Keriorrhea")
RX_CHAPTER_LABEL = re.compile(r"^(?:Chapter|CHAPTER)\s+(?:\d{1,3}|[IVXLC]{1,6})\b\s*[.:\u2013\u2014-]?\s*")


# function words: a title in English has some; a title in Portuguese, Spanish, French, German, Italian, Turkish,
# Indonesian or a Nordic language has its own and none of these (folded, so "üzerine" is "uzerine")
FW_EN = set("the of and in on for with to from by an at as is are its into under during between among".split())
FW_OTHER = set("de da do dos das em para por com ao aos del la el los las en con le les des du et pour sur dans und der die das von mit fur zur zum im ein eine di della delle dei il per nel nella y ve ile bir uzerine icin dan yang terhadap dengan pada untuk dari dalam och av og het een voor met".split())


RX_IN_LANGUAGE = re.compile(r"[(\[]\s*in\s+(?:Spanish|Portuguese|French|German|Italian|Russian|Ukrainian|Chinese|Japanese|Korean|"
                            r"Turkish|Persian|Farsi|Arabic|Polish|Czech|Slovak|Hungarian|Romanian|Serbian|Croatian|Slovenian|"
                            r"Bulgarian|Greek|Dutch|Swedish|Norwegian|Danish|Finnish|Indonesian|Malay|Thai|Vietnamese|Hebrew|"
                            r"Lithuanian|Latvian|Estonian)\b[^)\]]*[)\]]", re.I)


def _translated(seg: str | None, rt: str) -> bool:
    # the reference gives the title in English, the registry only in the language of the paper
    t, r = fold(seg).split(), fold(rt).split()
    # the reference says so ("... (in Spanish)", "[in Portuguese]") and the registry title is not English
    if RX_IN_LANGUAGE.search(seg or "") and len(r) >= 3 and not FW_EN.intersection(r):
        return True
    # one English function word is enough when two words share their first five letters with the registry's
    # ("absorptimetry" / "absorciometria", "clinical" / "clinicas"): the same title translated
    stems = {w[:5] for w in r if len(w) >= 6}
    cognates = len({w[:5] for w in t if len(w) >= 6 and w[:5] in stems})
    en = len(FW_EN.intersection(t))
    return (len(r) >= 3 and not FW_EN.intersection(r) and bool(FW_OTHER.intersection(r))
            and (en >= 2 or en == 1 and cognates >= 2) and not FW_OTHER.intersection(t))


# forms of one word: British and American spelling ("standardised" / "standardized", "colour" / "color") and the plural
FORMS = (("isation", "ization"), ("ised", "ized"), ("ises", "izes"), ("ising", "izing"), ("ise", "ize"), ("our", "or"))


def _form(w: str) -> str:
    for a, b in FORMS:
        if w.endswith(a):
            w = w[:-len(a)] + b
            break
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        return w[:-1]
    return w


def _near1(a: str, b: str) -> bool:
    # one letter added, dropped, changed, or two neighbours swapped ("Peformance", "reptlies"); long words only
    if a == b:
        return True
    if min(len(a), len(b)) < 6 or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        d = [i for i in range(len(a)) if a[i] != b[i]]
        return len(d) == 1 or (len(d) == 2 and d[1] == d[0] + 1 and a[d[0]] == b[d[1]] and a[d[1]] == b[d[0]])
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:]


def _forms_hits(rt: str, rest: str) -> tuple[int, int]:
    words = significant(rt) or fold(rt).split()
    rs = significant(rest)
    have, forms = set(rs), {_form(x) for x in rs}
    hits = sum(1 for w in words if w in have or _form(w) in forms
               or any(_near1(w, x) or _near1(_form(w), _form(x)) for x in rs))
    return hits, len(words)


def compare_title(rest: str, seg: str | None, meta: dict) -> dict:
    rt = meta.get("title") or ""
    if meta.get("updates") and RX_RETRACTED_LABEL.match(rt):
        res = compare_title(rest, seg, {**meta, "title": RX_RETRACTED_LABEL.sub("", rt), "updates": []})
        res["registry"] = rt
        return res
    res = _compare_title(rest, seg, meta)
    if res["status"] == "match":
        return res
    # the chapter number is part of the registry title and seldom of the reference; the registry title is still shown
    if RX_CHAPTER_LABEL.match(rt) and not RX_CHAPTER_LABEL.search(rest):
        r = _compare_title(rest, seg, {**meta, "title": RX_CHAPTER_LABEL.sub("", rt)})
        if r["status"] == "match":
            r["registry"] = rt
            return r
    # the reference gives another title of the record (the registry lists the original first, then the translation)
    for alt in meta.get("altTitles") or []:
        r = _compare_title(rest, seg, {**meta, "title": alt})
        if r["status"] == "match":
            r["explanation"] = {"code": "t_match_alt", "params": {"title": meta.get("title") or ""}}
            return r
    # the same words in another form: the plural, British spelling, one letter mistyped in a long word
    if res["explanation"]["code"] in ("t_uncertain", "t_differs"):
        h, n = _forms_hits(rt, rest)
        if n and h / n >= TH["title_match"]:
            return _f("title", "match", res["source"], res["parsed"], rt, "t_match_forms",
                      {"hits": h, "of": n, "pct": round(h / n * 100)}, res["score"])
    # the title cited in English translation (often in brackets): no words to compare, which is not a difference
    if res["status"] == "differs" and seg and _translated(seg, rt):
        return _f("title", "unrecognized", res["source"], res["parsed"], rt, "t_translated", {}, res["score"])
    return res


def _compare_title(rest: str, seg: str | None, meta: dict) -> dict:
    rt = meta.get("title") or ""
    if not rt:
        return _f("title", "unavailable", seg, None, None, "t_unavailable")
    words = significant(rt) or fold(rt).split()
    rest_sig = significant(rest)
    parsed = fold(seg) if seg else None
    if not rest_sig:
        return _f("title", "missing", seg, parsed, rt, "t_missing", {"hits": 0, "of": len(words)})
    recset = set(rest_sig)
    hits = sum(1 for w in words if w in recset)
    cov = hits / len(words)
    main = re.split(r"\s*[:?!]\s+|\s+[–—-]\s+|\.\s+", rt)[0]
    mw = significant(main)
    hm = sum(1 for w in mw if w in recset)
    E = _explained_set(meta)
    foreign = list(dict.fromkeys(w for w in rest_sig if not _explained(w, E)))
    score = {"hits": hits, "of": len(words), "coverage": round(cov, 3), "foreign": foreign}
    pct = round(cov * 100)
    if cov >= TH["title_match"]:
        return _f("title", "match", seg, parsed, rt, "t_match", {"hits": hits, "of": len(words), "pct": pct}, score)
    # the same letters spaced differently: "Crosscultural" / "Cross-Cultural", "M editerranean" in a registry title
    if len(words) >= 3 and fold(rt).replace(" ", "") in fold(rest).replace(" ", ""):
        return _f("title", "match", seg, parsed, rt, "t_match_letters", {}, score)
    if 3 <= len(mw) < len(words) and hm / len(mw) >= TH["title_match"]:
        return _f("title", "match", seg, parsed, rt, "t_match_main", {"hits": hm, "of": len(mw)}, score)
    if cov < TH["title_differ"]:
        if len(foreign) >= TH["foreign_min"]:
            sf, sr = _script(foreign), _script(words)
            if sf and sr and sf != sr:
                return _f("title", "unrecognized", seg, parsed, rt, "t_script", {}, score)
            return _f("title", "differs", seg, parsed, rt, "t_differs",
                      {"hits": hits, "of": len(words), "pct": pct, "foreign": ", ".join(foreign[:8])}, score)
        wset = set(words)
        title_like = [w for w in significant(seg) if w in wset or not _explained(w, E)] if seg else []
        if len(title_like) >= 3:  # a title is visibly present (not just the journal), so it cannot be "not given"
            return _f("title", "unrecognized", seg, parsed, rt, "t_uncertain", {"hits": hits, "of": len(words), "pct": pct}, score)
        return _f("title", "missing", seg, parsed, rt, "t_missing", {"hits": hits, "of": len(words)}, score)
    return _f("title", "unrecognized", seg, parsed, rt, "t_uncertain", {"hits": hits, "of": len(words), "pct": pct}, score)


GROUP_STOP = {"the", "of", "on", "and", "for", "in", "to", "their", "a", "an", "de"}


def group_at_start(rest: str, group: str | None) -> bool:
    """The organisation the registry lists first is named at the start of the reference, in any order of its words
    ("EFSA PPR Panel (EFSA Panel on Plant Protection Products and their Residues)" for "EFSA Panel on Plant Protection
    Products and their Residues (PPR)"). Every word of the name must be there; one word must open the reference."""
    words = [w for w in fold(group).split() if w not in GROUP_STOP]
    head = fold(rest).split()
    if not words or not head:
        return False
    if len(words) == 1:
        return len(words[0]) >= 3 and head[0] == words[0]
    near = set(head[:2 * len(words) + 3])
    if all(w in near for w in words):
        return True
    # the abbreviation the registry adds in brackets ("EFSA Panel on Biological Hazards (BIOHAZ)") is often left out
    # of the reference; the name without it must still have three words
    core = re.sub(r"\s*\([^()]*\)\s*$", "", group)
    words = [w for w in fold(core).split() if w not in GROUP_STOP]
    if core != group and len(words) >= 3 and all(w in near for w in words):
        return True
    # or the reference names the panel by that abbreviation and one more word of the name, the rest written out in
    # another way ("EFSA (CONTAM)", "EFSA NDA Panel", "European Food Safety Authority Panel on … (ANS)"); the
    # abbreviation tells the panels of one body apart
    m = re.search(r"\(([A-Za-z][A-Za-z-]{2,11})\)\s*$", group)
    acr = fold(m.group(1)).replace(" ", "") if m else ""
    return len(acr) >= 3 and acr in near and any(w in near for w in words)


def compare_author(author: dict, meta: dict, rest: str = "") -> dict:
    reg = meta.get("firstAuthor")
    if not reg:
        return _f("firstAuthor", "unavailable", author.get("source"), author.get("parsed"), None, "a_unavailable")
    # an organisation as the first author, named at the start of the reference
    if meta.get("firstGroup") and group_at_start(rest, meta["firstGroup"]):
        return _f("firstAuthor", "match", author.get("source"), author.get("parsed"), reg, "a_group", {"group": meta["firstGroup"]})
    if author["state"] == "missing":
        return _f("firstAuthor", "missing", None, None, reg, "a_missing")
    if author["state"] != "ok":
        return _f("firstAuthor", "unrecognized", None, None, reg, "a_unrecognized")
    a, b = fold(author["parsed"]), fold(reg)
    if a == b or a in b.split() or b in a.split() or a.replace(" ", "") == b.replace(" ", ""):
        return _f("firstAuthor", "match", author["source"], author["parsed"], reg, "a_match")
    # compound surnames written in part ("de González" / "Nuñez De González")
    # (a registry surname of signs only folds to nothing: "".split() is empty, as "".split(" ").pop() is "" in the browser)
    if len(a.split()[-1]) >= 3 and a.split()[-1] == (b.split() or [""])[-1]:
        return _f("firstAuthor", "match", author["source"], author["parsed"], reg, "a_match")
    # the surname in the full name of an author marked first: given and family names swapped in the registry
    # ("Saad" / given "Saad", family "M.S."), or two authors marked first
    if any(f" {a} " in f" {fold(n)} " for n in meta.get("firstNames") or []):
        return _f("firstAuthor", "match", author["source"], author["parsed"], reg, "a_match")
    # a letter of the surname moved into the given names of a registry record in capitals ("P. B" + "OUCHON" for Bouchon)
    if any(len(t) >= 2 and len(t[-2]) == 1 and t[-2] + t[-1] == a and n.split()[-1].isupper() and len(t[-1]) >= 4
           for n, t in ((n, fold(n).split()) for n in meta.get("firstNames") or [])):
        return _f("firstAuthor", "match", author["source"], author["parsed"], reg, "a_match")
    # the registry lists a group first and the reference starts with the first person after it
    fp = fold(meta.get("firstPerson"))
    if fp and (fp == a or fp.replace(" ", "") == a.replace(" ", "")):
        return _f("firstAuthor", "match", author["source"], author["parsed"], reg, "a_after_group", {"person": meta["firstPerson"]})
    # only initials where the registry should have the surname ("C", "S"): nothing to compare
    if all(len(t) <= 1 for t in b.split()):
        return _f("firstAuthor", "unavailable", author["source"], author["parsed"], reg, "a_initials")
    # letters the registry lost to a broken encoding ("\ufffdzelmas" for "Özelmas"): the rest agrees, compare by eye
    # (folded text has only letters, digits and spaces, so nothing to escape)
    # A "?" in place of the lost letter ("?lejkovec" for "\u0160lejkovec") counts the same
    rq = reg.replace("?", "\ufffd")
    if "\ufffd" in rq and re.fullmatch("[^ ]?".join(fold(p) for p in rq.split("\ufffd")), a):
        return _f("firstAuthor", "unrecognized", author["source"], author["parsed"], reg, "a_garbled")
    # ... or the first letter dropped where the reference has a letter outside ASCII ("LEJKOVEC" for "\u0160lejkovec")
    src = (author.get("parsed") or "").split()
    if b and src and ord(src[-1][0]) > 127 and a.split()[-1][1:] == b.split()[-1] and len(b.split()[-1]) >= 4:
        return _f("firstAuthor", "unrecognized", author["source"], author["parsed"], reg, "a_garbled")
    # ... or Latin letters with Chinese signs among them, UTF-8 read in a Chinese code page ("R\u8e8eTLER" for "R\u00dcTTLER")
    if re.search("[\u3400-\u9fff]", reg) and re.search("[A-Za-z]", reg):
        return _f("firstAuthor", "unrecognized", author["source"], author["parsed"], reg, "a_garbled")
    # a surname cut short at ten signs in the registry ("Hajimahmoo" for "Hajimahmoodi", "M. El-Mess"): some publishers
    # deposit names cut to that length
    rl = (b.split() or [""])[-1]
    if len(reg.strip()) == 10 and len(rl) >= 4 and a.split()[-1].startswith(rl) and a.split()[-1] != rl:
        return _f("firstAuthor", "unrecognized", author["source"], author["parsed"], reg, "a_cut", {"first": reg})
    # the last letter of the surname missing in the registry ("Noguch" for "Noguchi"): which one is right is for a person
    if len(rl) >= 5 and a.split()[-1] == rl + a.split()[-1][-1:] and len(a.split()[-1]) == len(rl) + 1:
        return _f("firstAuthor", "unrecognized", author["source"], author["parsed"], reg, "a_short", {"first": reg})
    # ... or one or two letters more in the registry ("Amadoubr" for "Amadou", markup left in a deposited name)
    al_ = a.split()[-1] if a.split() else ""
    if len(al_) >= 5 and rl.startswith(al_) and 1 <= len(rl) - len(al_) <= 2:
        return _f("firstAuthor", "unrecognized", author["source"], author["parsed"], reg, "a_long", {"first": reg})
    # the given name and the surname written as one word in the registry ("Shipradeep" for "Deep, S."): the registry
    # word ends with the cited surname and begins with the cited initial
    al = (a.split() or [""])[-1]
    ini = re.findall(f"[{UP}]", (author.get("source") or "")[len(author.get("parsed") or ""):])
    if ini and len(al) >= 4 and rl.endswith(al) and len(rl) - len(al) >= 3 and rl[0] == fold(ini[0]):
        return _f("firstAuthor", "unrecognized", author["source"], author["parsed"], reg, "a_joined", {"first": reg})
    # an address deposited as the first author ("Central Research Laboratory, ..., Chennai-600 078, India"): not a person
    # to compare with
    if reg.count(",") >= 2 and re.search(r"\b(?:University|Laboratory|Department|Faculty|College|Institute|Hospital|School)\b", reg):
        return _f("firstAuthor", "unrecognized", author["source"], author["parsed"], reg, "a_affiliation")
    sa, sb = _script([a]), _script([b])
    if sa and sb and sa != sb:
        return _f("firstAuthor", "unrecognized", author["source"], author["parsed"], reg, "a_script")
    # the surname of the second or third author of the record: some records put the corresponding author or an
    # organisation first, and which order is right cannot be told from the registry
    for i, n in enumerate((meta.get("families") or [])[1:3], start=2):
        fn = fold(n)
        if fn and (fn == a or fn.replace(" ", "") == a.replace(" ", "")):
            return _f("firstAuthor", "unrecognized", author["source"], author["parsed"], reg, "a_later", {"position": i, "first": reg})
    # further down the list (a record that lists the authors in reverse, after an organisation); kept only for the same
    # work, see analyse()
    for i, n in enumerate((meta.get("authors") or [])[3:], start=4):
        fn = fold(n.split(",")[0] if "," in n else n).split()
        if fn and len(fn[-1]) >= 3 and fn[-1] == a.split()[-1]:
            return _f("firstAuthor", "unrecognized", author["source"], author["parsed"], reg, "a_later", {"position": i, "first": reg})
    # the other way round: the first author of the record is the second or third author of the reference (a record
    # that lost the first authors, "Pan A, Sun Q" with Sun alone in the registry)
    for i, s in enumerate(next_authors(rest, author), start=2):
        if (fold(s).split() or [""])[-1] == (b.split() or [""])[-1] and len(b.split()[-1]) >= 2:
            return _f("firstAuthor", "unrecognized", author["source"], author["parsed"], reg, "a_cited_later", {"position": i, "first": reg})
    return _f("firstAuthor", "differs", author["source"], author["parsed"], reg, "a_differs")


def next_authors(rest: str, author: dict, n: int = 2) -> list[str]:
    """The surnames of the authors after the first one, as far as they can be read (at most n)."""
    out, pos = [], author.get("end") or 0
    while author.get("state") == "ok" and len(out) < n:
        m = re.match(r"\s*(?:[,;&]\s*(?:(?:and|и|&)\s+)?|(?:and|и)\s+)", rest[pos:])
        if not m:
            break
        nxt = parse_author(rest[pos + m.end():])
        if nxt["state"] != "ok":
            break
        out.append(nxt["parsed"])
        pos += m.end() + nxt["end"]
    return out


def compare_year(year: dict, meta: dict) -> dict:
    ys = meta.get("years") or []
    regs = ", ".join(str(y) for y in ys)
    if not ys:
        return _f("year", "unavailable", year.get("source"), year.get("parsed"), None, "y_unavailable")
    if year["state"] == "missing":
        return _f("year", "missing", None, None, regs, "y_missing")
    if year["state"] == "ambiguous":
        return _f("year", "unrecognized", None, None, regs, "y_ambiguous", {"candidates": ", ".join(year["candidates"])})
    if int(year["parsed"]) in ys:
        return _f("year", "match", year["source"], year["parsed"], regs, "y_match", {"years": regs})
    if any(abs(int(year["parsed"]) - y) == 1 for y in ys):
        return _f("year", "unrecognized", year["source"], year["parsed"], regs, "y_near", {"years": regs})
    # only the date it was put online (often a back issue digitised years later), and the reference is older
    if meta.get("hasPrint") is False and int(year["parsed"]) < min(ys):
        return _f("year", "unrecognized", year["source"], year["parsed"], regs, "y_online_only", {"years": regs})
    # the year the DOI was registered, before the issue: the article was online ahead of print
    if meta.get("created") == int(year["parsed"]) and meta["created"] < min(ys):
        return _f("year", "unrecognized", year["source"], year["parsed"], regs, "y_created", {"years": regs, "created": meta["created"]})
    # the record has only the date it went online and no volume: it was not updated when the article got its issue,
    # which is often a year or more later
    if meta.get("hasPrint") is False and not meta.get("volume") and 1 < int(year["parsed"]) - max(ys) <= 3:
        return _f("year", "unrecognized", year["source"], year["parsed"], regs, "y_no_issue", {"years": regs})
    return _f("year", "differs", year["source"], year["parsed"], regs, "y_differs", {"years": regs})


# ------------------------------------------------------------------ record
def analyse(rec: dict) -> dict:
    raw = rec["raw"]
    rec.update(find_doi(raw))
    rest = re.sub("[\u2010-\u2012]", "-", strip_ids(raw))  # typeset hyphens: "Crowe‐White" is one surname
    rec["_rest"] = rest
    rec["_author"] = parse_author(rest)
    rec["_year"] = parse_year(rest)
    rec["_seg"] = title_segment(rest, rec["_author"])
    rec.setdefault("dupOf", None)
    return rec


def compare(rec: dict, ev: dict | None) -> dict:
    rec["registry"] = {k: v for k, v in (ev or {}).items() if k != "meta"} if ev else None
    meta = ev.get("meta") if ev else None
    rec["registryRecord"] = meta
    if meta:
        rec["fields"] = {
            "title": compare_title(rec["_rest"], rec["_seg"], meta),
            "firstAuthor": compare_author(rec["_author"], meta, rec["_rest"]),
            "year": compare_year(rec["_year"], meta),
        }
        # another author order is forgiven only for the same work: with another title the DOI may be a co-author's
        # other paper, and the surname stays a discrepancy
        fa = rec["fields"]["firstAuthor"]
        if (fa["explanation"]["code"] == "a_cited_later" or fa["explanation"]["code"] == "a_later" and fa["explanation"]["params"]["position"] > 3)                 and rec["fields"]["title"]["status"] != "match":
            fa.update(status="differs", explanation={"code": "a_differs", "params": {}})
    else:
        a, y = rec["_author"], rec["_year"]
        rec["fields"] = {
            "title": _f("title", "not_checked", rec["_seg"], None, None, "nometa"),
            "firstAuthor": _f("firstAuthor", "not_checked", a.get("source"), a.get("parsed"), None, "nometa"),
            "year": _f("year", "not_checked", y.get("source"), y.get("parsed"), None, "nometa"),
        }
    rec["notChecked"] = list(NOT_CHECKED)
    classify(rec)
    return rec


def _m(code: str, tone: str = "", **params) -> dict:
    return {"code": code, "params": params, "tone": tone}


def classify(rec: dict) -> None:
    msgs: list[dict] = []
    ev = rec.get("registry") or {}
    out = ev.get("outcome")
    fields = rec["fields"]
    st = {k: v["status"] for k, v in fields.items()}
    rec["partial"] = False
    if rec["doiFormat"] == "none":
        cat, head = "manual", _m("no_doi")
        s = rec.get("search")
        if s:
            found = s["found"]
            if s["status"] != 200:
                msgs.append(_m("search_failed", status=s["status"]))
            elif len(found) == 1:
                msgs.append(_m("search_found", "warn", doi=found[0]))
                if s.get("nearYear"):
                    msgs.append(_m("search_year_near"))
                if s.get("preprints"):
                    msgs.append(_m("search_preprint", dois=", ".join(s["preprints"])))
            elif found:
                msgs.append(_m("search_many", count=len(found), dois=", ".join(found)))
            else:
                msgs.append(_m("search_none"))
    elif rec["doiFormat"] == "invalid":
        cat, head = "manual", _m("bad_format")
    elif out == "technical":
        cat, head = "incomplete", _m("technical")
        if ev.get("crossref") == "not_found":
            msgs.append(_m("cr_not_found"))
        if ev.get("detail"):
            msgs.append({**ev["detail"], "tone": ""})
    elif out == "other_ra":
        cat, head = "manual", _m("other_ra", ra=ev.get("ra"))
        msgs.append(_m("cr_not_found"))
    elif out == "not_found":
        cat, head = "manual", _m("not_in_doi_system", "err")
        msgs.append(_m("cr_not_found"))
        if ev.get("trimmed"):
            msgs.append(_m("doi_dashes" if RX_DOI_DASH.search(rec["doi"]) else "doi_trimmed", "warn", doi=ev["trimmed"]))
            other = [k for k in CHECKED if st[k] != "match"]
            msgs.append(_m("doi_trimmed_differ", fields=other) if other else _m("doi_trimmed_agree", doi=ev["trimmed"]))
    elif out == "ra_inconsistent":
        cat, head = "manual", _m("ra_inconsistent", ra=ev.get("ra"))
        msgs.append(_m("cr_not_found"))
    elif out == "invalid_ra":
        cat, head = "manual", _m("bad_format")
        msgs.append(_m("cr_not_found"))
    else:
        src = ev.get("source")
        msgs.append(_m("found_csl", ra=src) if out == "csl" else _m("found_" + (src or "").lower()))
        differ = [k for k in CHECKED if st[k] == "differs"]
        matched = [k for k in CHECKED if st[k] == "match"]
        unrec = [k for k in CHECKED if st[k] == "unrecognized"]
        if differ:
            cat, head = "mismatch", _m("fields_differ", "err", fields=differ)
        elif unrec:
            cat, head = "manual", _m("fields_uncertain", fields=unrec)
            if matched:
                msgs.append(_m("match_some", source=src, fields=matched))
        elif not matched and all(st[k] in ("missing", "unavailable") for k in CHECKED):
            cat, head = "lookup", _m("metadata_only")
            msgs.append(_m("metadata_only_body"))
        elif not matched:
            cat, head = "manual", _m("fields_unrecognized")
            msgs.append(_m("fields_unrecognized_body"))
        else:
            cat, head = "match", _m("checked_fields_match")
            if len(matched) == 3:
                msgs.append(_m("match_all", source=src))
            else:
                rec["partial"] = True
                msgs.append(_m("match_some", source=src, fields=matched))
        # a retracted or withdrawn work: the fields may agree, but the reference needs a human decision
        meta = rec.get("registryRecord") or {}
        ups = meta.get("updates") or []
        if ups:
            u = ups[0]
            note = _m("upd_" + u["type"], "warn", ref=", ".join(x for x in ("DOI " + u["doi"] if u["doi"] else "", u["date"]) if x))
            if cat in ("match", "lookup"):
                msgs.insert(0, head)
                cat, head = "manual", note
            else:
                msgs.insert(0, note)
            msgs.append(_m("upd_src_" + ("retraction_watch" if u["source"] == "retraction-watch" else "publisher")))
        if meta.get("noticeFor"):
            msgs.append(_m("is_notice", "warn", doi=meta["noticeFor"][0]))
        msgs.append(_m("scope_note"))
    if rec.get("dupOf"):
        msgs.append(_m("dup", "warn", n=rec["dupOf"]))
    if rec.get("doiCount", 0) > 1:
        msgs.append(_m("multi_doi", count=rec["doiCount"]))
    rec["category"] = cat
    rec["headline"] = head
    rec["messages"] = msgs


def public(rec: dict) -> dict:
    return {k: v for k, v in rec.items() if not k.startswith("_")}


def summarize(recs: list[dict]) -> dict:
    counts = {k: 0 for k in ("match", "mismatch", "manual", "incomplete", "lookup", "pending")}
    for r in recs:
        counts[r.get("category") or "pending"] += 1
    dois = [r["doiKey"] for r in recs if r.get("doiKey")]
    return {"records": len(recs), "counts": counts, "uniqueDois": len(set(dois)),
            "duplicates": sum(1 for r in recs if r.get("dupOf")),
            "retracted": sum(1 for r in recs if (r.get("registryRecord") or {}).get("updates")),
            "partialMatches": sum(1 for r in recs if r.get("category") == "match" and r.get("partial"))}


# the title of a notice about another work: a found record with it is not the work cited
RX_NOTICE_TITLE = re.compile(r"^\s*(?:correction|corrigendum|erratum|retraction(?:\s+note)?|retracted|expression\s+of\s+concern|"
                             r"reply\s+to|response\s+to|comment\s+on|peer\s+review)\b", re.I)


def search_url(rec: dict) -> str:
    q = " ".join(URL_RX.sub(" ", rec["_rest"]).split())[:300]
    return "https://api.crossref.org/works?query.bibliographic=" + enc(q) + "&rows=3"


def search_doi(rec: dict, fetch: Callable[[str], dict], now: Callable[[], str] = _now) -> dict:
    """A reference without a DOI, on request: Crossref's search by the text of the reference. A DOI is suggested only
    when exactly one of the first three records has the title, first author and year of the reference. A hint for the
    reader, never a positive result: the reference stays a manual check."""
    url = search_url(rec)
    r = fetch(url)
    ev = {"url": url, "status": r["status"], "at": now(), "found": [], "preprints": [], "nearYear": False}
    if r["status"] != 200 or not isinstance(r.get("body"), dict):
        return ev
    cands = []
    for h in ((r["body"].get("message") or {}).get("items") or [])[:3]:
        meta = meta_crossref(h)
        # a notice about the work (correction, reply, peer review report) is not the work, unless the reference cites one
        if h.get("type") == "peer-review" or (RX_NOTICE_TITLE.match(meta["title"]) and not RX_NOTICE_TITLE.match(rec["_seg"])):
            continue
        y = compare_year(rec["_year"], meta)
        # a year one off (online and print) is accepted when title and first author agree; the reader is told
        if (compare_title(rec["_rest"], rec["_seg"], meta)["status"] == "match" and covers(rec["_seg"], meta)
                and compare_author(rec["_author"], meta, rec["_rest"])["status"] == "match"
                and (y["status"] == "match" or y["explanation"]["code"] == "y_near") and h.get("DOI")):
            cands.append((h["DOI"], h.get("type") == "posted-content", y["status"] == "match"))
    # a year that agrees wins over a year one off; the published work wins over its preprint, which is named
    exact = [c for c in cands if c[2]]
    cands = exact or cands
    pub = [c for c in cands if not c[1]]
    main = pub or cands
    ev["found"] = [c[0] for c in main]
    ev["preprints"] = [c[0] for c in cands if c[1]] if pub else []
    ev["nearYear"] = bool(main) and not exact
    return ev


def covers(seg: str, meta: dict) -> bool:
    # the other way round too: the title of the reference is in the record ("Medicated chewing gum: a review of formulation"
    # is in "Formulation development and evaluation of medicated chewing gum…", but not the reverse)
    reg = set(significant((meta.get("title") or "") + " " + (meta.get("subtitle") or "")))
    # the journal after the title ("…, Journal of Food Engineering") is not counted against it
    journal = set(significant(" ".join(meta.get("container") or [])))
    words = [w for w in significant(seg) if w in reg or w not in journal]
    return bool(words) and sum(1 for w in words if w in reg) / len(words) >= TH["title_match"]


def searchable(rec: dict) -> bool:
    # all three checked fields must be read, or no record can agree with the reference
    return rec["doiFormat"] == "none" and rec["_author"]["state"] == "ok" and rec["_year"]["state"] == "ok" and bool(rec["_seg"])


def check_text(text: str, fetch: Callable[[str], dict] = http_fetch, now: Callable[[], str] = _now,
               delay: float = 0.0, search: bool = False) -> dict:
    started = now()
    sp = split_records(text)
    recs = [analyse(r) for r in sp["records"]]
    first_by_doi: dict[str, int] = {}
    cache: dict[str, dict] = {}
    for r in recs:
        k = r.get("doiKey")
        if k:
            if k in first_by_doi:
                r["dupOf"] = first_by_doi[k]
            else:
                first_by_doi[k] = r["n"]
    for r in recs:
        ev = None
        if r["doiFormat"] == "ok":
            k = r["doiKey"]
            if k not in cache:
                try:
                    cache[k] = lookup(r["doi"], fetch, now)
                except Exception:  # one bad record never stops the run
                    cache[k] = {"queries": [], "outcome": "technical", "detail": {"code": "tech_network", "params": {"service": "Crossref"}}}
                if delay:
                    time.sleep(delay)
            ev = cache[k]
        elif search and searchable(r):
            try:
                r["search"] = search_doi(r, fetch, now)
            except Exception:  # one bad record never stops the run
                r["search"] = {"url": search_url(r), "status": 0, "at": now(), "found": []}
            if delay:
                time.sleep(delay)
        compare(r, ev)
    return {
        "tool": TOOL, "version": VERSION, "startedAt": started, "finishedAt": now(),
        "scope": {"checkedFields": list(CHECKED), "notChecked": list(NOT_CHECKED),
                  "thresholds": {"titleMatch": TH["title_match"], "titleDiffer": TH["title_differ"], "foreignMin": TH["foreign_min"]}},
        "sources": SOURCES,
        "input": {"text": text, "split": {k: sp[k] for k in ("mode", "joined", "ignored")}},
        "summary": summarize(recs),
        "records": [public(r) for r in recs],
    }


def render_message(m: dict, lang: str, i18n: dict) -> str:
    L = i18n[lang]
    tpl = L["msg"].get(m["code"], m["code"])
    params = dict(m.get("params") or {})
    if isinstance(params.get("fields"), list):
        params["fields"] = ", ".join(L["fieldLower"][f] for f in params["fields"])
    for k, v in params.items():
        tpl = tpl.replace("{" + k + "}", str(v))
    return tpl
