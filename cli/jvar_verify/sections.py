"""Detect manuscript sections from short heading-like paragraphs."""
from __future__ import annotations

import re

HEADINGS = {
    "abstract": r"abstract|summary|аннотация|реферат",
    "keywords": r"key ?words?|ключевые слова",
    "abbreviations": r"abbreviations|сокращения",
    "highlights": r"highlights",
    "introduction": r"introduction|background|введение",
    # variants found in published papers (docs/field-test/structfield.py)
    "methods": r"((materials?|materiel) (and|&) (experimental )?(methods?|methodology)|methods? and materials?|methods?|methodology|"
               r"((research )?subjects|patients|participants|samples?) (and|&) methods?|"
               r"methods? (and|&) (study population|participants|data|subjects)|"
               r"experimental( (section|details|part|procedures?|setup|materials and methods?))?|experiments?|"
               r"computational (methods?|details|procedures?)( and models?)?|computation and methodology|"
               r"(simulation|modell?ing) (details|methods?|approach|procedures?)|models? (description|and methods?)|"
               r"theoretical (methods?|calculations?|calculation methods?)|research design|study design|"
               r"материалы и методы|методы( исследования)?|методика|экспериментальная часть|объекты и методы( исследования)?)",
    "results": r"(results?( (and|&) (their |the )?discussions?( of [\w ,()-]{1,60})?)?|results?\s*/\s*discussions?|"
               r"result analysis|results? (and|&) analys[ie]s|findings( (and|&) discussion)?|"
               r"результаты( и (их )?обсуждение)?|результаты исследования)",
    "discussion": r"discussions?|general discussion|обсуждение( результатов)?",
    # "Conclusions, Limitations, Future Direction", "Discussion, Conclusions, and Perspectives" (field test)
    "conclusion": r"(conclusions?(,? (and |& )?[\w ,-]{1,60})?|discussions?,? (and |& )?conclusions?([\w ,&-]{1,50})?|"
                  r"concluding remarks|final (remarks|considerations)|"
                  r"summary and conclusions?|future prospects? and conclusions?|заключение|выводы)",
    "references": r"references|bibliography|literature cited|литература|список литературы|список источников",
    # "Disclosure" (Dove Medical Press) holds the conflict-of-interest statement, sometimes funding: a declaration
    # section whose wording decides what it states
    "declarations": r"declarations?|disclosures?",
    "data": r"(availability of data( and materials?)?|data availability( statement)?|(data and )?code availability"
            r"( statement)?|data and code availability( statement)?|data sharing( statement)?|доступность данных( и кода)?)",
    "ai_use": r"(use of (generative )?ai.*|ai (use|disclosure).*|.*generative ai.*|"
              r"декларация об использовании искусственного интеллекта)",
    "funding": r"(funding( statement| information| sources?| details)?|sources? of funding|financial support|"
               r"финансирование|источник финансирования)",
    "competing": r"(conflicts? of interests?.*|competing interests?.*|(declaration of )?(competing|conflicting) interests?.*|"
                 r"declaration of interests?|disclosure statement|конфликт интересов)",
    "acknowledgements": r"acknowledge?ments?|благодарности",
    # back matter that is neither body text nor a JVAR declaration; recognised so its text is not counted
    # with the section before it
    "contributions": r"(credit )?authors?'? contributions?( statement)?|credit authorship contribution statement|"
                     r"вклад авторов",
    "ethics": r"(ethics|ethical) (statement|approval|considerations?)|institutional review board statement|"
              r"informed consent statement|этическое заявление",
    "supplementary": r"supplementary (materials?|information|data)|supporting information|associated data|"
                     r"дополнительные материалы",
    "tables": r"tables?|figure captions",
}

_COMPILED = {k: re.compile(rf"^\s*(\d+(\.\d+)*\.?\s*)?({v})\s*[:.]?\s*$", re.I) for k, v in HEADINGS.items()}


def classify(par: str) -> str | None:
    """Return the section key if the paragraph looks like a heading."""
    if len(par) > 120 or len(par.split()) > 12:
        return None
    # a sentence is not a heading: "The authors did not use generative AI tools in preparing this work." matched
    # ".*generative ai.*" and the statement was lost (field test, docs/field-test/aifield.py)
    if par.rstrip().endswith(".") and len(par.split()) > 6 and ":" not in par:
        return None
    for key, rx in _COMPILED.items():
        if rx.match(par):
            return key
    return None


_BODY = {"introduction", "methods", "results", "discussion", "conclusion"}
# headings that are a subsection when numbered as one inside the body: "2. Methods", "2.1. Ethical Considerations"
# took the whole of the methods into an ethics statement and Methods was reported missing (field test)
_SUBSECTION_ONLY = {"ethics", "supplementary", "abbreviations", "tables"}


def split(paragraphs: list[str]) -> dict[str, list[str]]:
    """Map section key -> paragraphs (first occurrence wins; 'front' = before first heading)."""
    out: dict[str, list[str]] = {"front": []}
    cur = "front"
    for par in paragraphs:
        key = classify(par)
        if key in _SUBSECTION_ONLY and cur in _BODY and re.match(r"^\s*\d+\.\d+", par):
            key = None
        # inline "Keywords: a; b" or "Abstract. text" forms
        m = re.match(r"^\s*(abstract|key ?words?|abbreviations)\s*[:.]?\s+(.+)$", par, re.I)
        if m and (len(par) > 40 or ":" in par):
            k = {"abs": "abstract", "key": "keywords"}.get(m.group(1).lower()[:3], "abbreviations")
            out.setdefault(k, []).append(m.group(2))
            cur = k
            continue
        if key:
            cur = key
            out.setdefault(cur, [])
            # "Conflicts of Interest: The authors declare no conflicts of interest." is the heading and the statement
            m = re.match(r"^[^:]{3,80}:\s+(\S+(\s+\S+){2,})$", par)
            if m:
                out[cur].append(m.group(1))
            continue
        # tables/figures captions end the reference list
        if cur == "references" and re.match(r"^(table|fig\.?|figure)\s+\d", par, re.I):
            cur = "tables"
            out.setdefault(cur, [])
        out.setdefault(cur, []).append(par)
    return out
