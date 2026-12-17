"""Matching passages between student works, and between a work and texts the teacher supplies (earlier years'
works, published sources). Finds text copied word for word or with small edits of case, punctuation and "ё", and through letters swapped for look-alikes from another alphabet (lookalike.py).
Text edited by hand is found too: endings changed, words replaced, dropped or added (see `_edited`).

It does not search the internet (opensources.py looks in Wikipedia and open papers): a work can only be matched
against the texts given to it. Text in quotation marks and the reference list are left out, since quoting with a citation and listing the
same sources are not copying. Text every work shares by design (the assignment, a template) can be given as
`common` and is left out too.

Share of matching text = words of the work inside matching passages / all words compared. A match is shown side by
side; whether it is copying, a shared source or a quotation without marks is for the teacher to judge.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from .lookalike import fold

N = 8           # words in a shingle: shorter runs repeat by chance in technical writing ("the results of the study")
MIN_WORDS = 12  # a passage shorter than this is not reported

_WORD = re.compile(r"\w[\w\u200b\u200c\u200d\u2060\ufeff\u00ad]*", re.U)  # invisible characters stay inside the word
_QUOTED = re.compile(r"«[^»]{0,600}»|“[^”]{0,600}”|„[^“”]{0,600}[“”]|\"[^\"]{0,600}\"")


@dataclass
class Doc:
    name: str
    words: list[str]                 # as printed, for showing passages
    norm: list[str]                  # normalised, for matching
    breaks: set[int] = field(default_factory=set)  # word positions after which a quotation or paragraph was cut
    _sh: dict | None = field(default=None, repr=False)
    _seeds: dict | None = field(default=None, repr=False)
    paras: list[str] = field(default_factory=list, repr=False)   # the paragraphs as given
    spans: list[tuple[int, int, int]] = field(default_factory=list, repr=False)  # (paragraph, start, end) per word

    @property
    def size(self) -> int:
        return len(self.norm)


@dataclass
class Passage:
    a_start: int
    a_end: int      # exclusive
    b_start: int
    b_end: int
    exact: bool = True   # False: found through the stems of the words, so the copy was edited

    @property
    def words(self) -> int:
        return self.a_end - self.a_start


@dataclass
class Match:
    a: str
    b: str
    share_a: float   # 0..1 of a's words in passages
    share_b: float
    passages: list[Passage]


def _norm(w: str) -> str:
    return fold(w).lower().replace("ё", "е")


def prepare(name: str, paragraphs: list[str]) -> Doc:
    """Words of the running text; quotations are cut out and each cut stops a shingle from spanning it."""
    words: list[str] = []
    spans: list[tuple[int, int, int]] = []
    breaks: set[int] = set()
    for pi, par in enumerate(paragraphs):
        pos = 0
        for piece in _QUOTED.split(par):
            at = par.find(piece, pos) if piece else pos
            for m in _WORD.finditer(piece):
                words.append(m.group())
                spans.append((pi, at + m.start(), at + m.end()))
            pos = at + len(piece)
            if words:
                breaks.add(len(words))
    return Doc(name, words, [_norm(w) for w in words], breaks, paras=list(paragraphs), spans=spans)


def _shingles(d: Doc) -> dict[tuple[str, ...], list[int]]:
    if d._sh is not None:
        return d._sh
    out: dict[tuple[str, ...], list[int]] = {}
    cut = sorted(d.breaks)
    j = 0
    for i in range(len(d.norm) - N + 1):
        while j < len(cut) and cut[j] <= i:
            j += 1
        if j < len(cut) and cut[j] < i + N:   # a break inside the window
            continue
        out.setdefault(tuple(d.norm[i:i + N]), []).append(i)
    d._sh = out
    return out


def _covered(starts: list[int]) -> list[tuple[int, int]]:
    """Merge shingle start positions into word ranges."""
    ranges: list[tuple[int, int]] = []
    for s in sorted(starts):
        if ranges and s <= ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], max(ranges[-1][1], s + N))
        else:
            ranges.append((s, s + N))
    return ranges


# ---- edited copies. A student who changes endings and a word here and there breaks every run of 8 equal words, so
# the words are also compared by their first STEM letters, in seeds of SEED stems; seeds that follow each other on one
# diagonal (the same offset in both texts, give or take DRIFT words, no more than GAP words apart) form a passage.
# Measured on 106 theses of 2016-2017 with copied paragraphs edited by program (detector/plag_edit.py): one word in
# ten edited, 97 % of the copied words found (59 % by exact runs alone); one in five, 87 % (22 %); honest theses
# matching each other: 95 pairs of 5565 instead of 78, the new ones paraphrased shared text when read.
STEM, SEED, GAP, DRIFT = 5, 4, 12, 4
EDITED_MIN, EDITED_SEEDS, EDITED_DENSITY = 15, 3, 0.5
COMMON_SEED = 3     # a seed found in more places than this is a stock phrase of the text, not a copy


def _seeds(d: Doc) -> dict[tuple[str, ...], list[int]]:
    if d._seeds is None:
        st = [w if len(w) <= STEM else w[:STEM] for w in d.norm]
        cut, out = d.breaks, {}
        for i in range(len(st) - SEED + 1):
            if any(j in cut for j in range(i + 1, i + SEED)):
                continue
            out.setdefault(tuple(st[i:i + SEED]), []).append(i)
        d._seeds = out
    return d._seeds


def _masked(d: Doc, common) -> set[int]:
    """Word positions inside common text (the assignment, a template)."""
    if not common:
        return set()
    return {i + t for k, ps in _shingles(d).items() if k in common for i in ps for t in range(N)}


def _edited(a: Doc, b: Doc, common) -> list[Passage]:
    sa, sb = _seeds(a), _seeds(b)
    ma, mb = _masked(a, common), _masked(b, common)
    small, big = (sa, sb) if len(sa) <= len(sb) else (sb, sa)
    keys = [k for k in small if k in big and len(sa[k]) <= COMMON_SEED and len(sb[k]) <= COMMON_SEED]
    hits = sorted((i, j) for k in keys for i in sa[k] for j in sb[k]
                  if not ma.intersection(range(i, i + SEED)) and not mb.intersection(range(j, j + SEED)))
    chains: list[list[tuple[int, int]]] = []
    for i, j in hits:
        for c in chains[-6:]:
            pi, pj = c[-1]
            # a chain stays inside one paragraph: short lines of a title page must not add up to a passage
            if 0 < i - pi <= GAP and j > pj and abs((j - i) - (pj - pi)) <= DRIFT \
                    and not any(x in a.breaks for x in range(pi + 1, i + 1)):
                c.append((i, j))
                break
        else:
            chains.append([(i, j)])
    out = []
    for c in chains:
        a0, a1 = c[0][0], c[-1][0] + SEED
        if len(c) >= EDITED_SEEDS and a1 - a0 >= EDITED_MIN \
                and len({i + t for i, _ in c for t in range(SEED)}) >= EDITED_DENSITY * (a1 - a0):
            out.append(Passage(a0, a1, min(j for _, j in c), max(j for _, j in c) + SEED, exact=False))
    return out


def _merge(ps: list[Passage]) -> list[Passage]:
    out: list[Passage] = []
    for p in sorted(ps, key=lambda p: (p.a_start, -p.a_end)):
        if out and p.a_start <= out[-1].a_end:
            q = out[-1]
            out[-1] = Passage(q.a_start, max(q.a_end, p.a_end), min(q.b_start, p.b_start), max(q.b_end, p.b_end),
                              q.exact and p.exact and p.a_end <= q.a_end)
        else:
            out.append(p)
    return out


def compare(a: Doc, b: Doc, common: set[tuple[str, ...]] | None = None) -> Match:
    exact = _exact(a, b, common)
    ps = [p for p in _merge(exact.passages + _edited(a, b, common)) if p.words >= MIN_WORDS]
    if len(ps) == len(exact.passages) and all(p.exact for p in ps):
        return exact
    b_cov: set[int] = set()
    for p in ps:
        b_cov.update(range(p.b_start, p.b_end))
    return Match(a.name, b.name, sum(p.words for p in ps) / a.size if a.size else 0.0,
                 len(b_cov) / b.size if b.size else 0.0, ps)


def _exact(a: Doc, b: Doc, common: set[tuple[str, ...]] | None = None) -> Match:
    sa, sb = _shingles(a), _shingles(b)
    small, big = (sa, sb) if len(sa) <= len(sb) else (sb, sa)
    shared = [k for k in small if k in big and not (common and k in common)]
    a_ranges = _covered([i for k in shared for i in sa[k]])
    passages = []
    for s, e in a_ranges:
        if e - s < MIN_WORDS:
            continue
        first = tuple(a.norm[s:s + N])
        bs = sb[first][0]
        # extend in b as far as the words keep matching
        be = bs + N
        while be < b.size and s + (be - bs) < e and b.norm[be] == a.norm[s + (be - bs)]:
            be += 1
        passages.append(Passage(s, e, bs, be))
    b_ranges = _covered([i for k in shared for i in sb[k]])
    in_a = sum(p.words for p in passages)
    in_b = sum(e - s for s, e in b_ranges if e - s >= MIN_WORDS)
    return Match(a.name, b.name, in_a / a.size if a.size else 0.0, in_b / b.size if b.size else 0.0, passages)


def common_shingles(docs: list[Doc]) -> set[tuple[str, ...]]:
    """Shingles of the shared text (assignment, template), to leave out of every comparison."""
    out: set[tuple[str, ...]] = set()
    for d in docs:
        out |= set(_shingles(d))
    return out


def group(works: list[Doc], sources: list[Doc] | None = None, common: list[Doc] | None = None,
          threshold: float = 0.0) -> list[Match]:
    """Every pair of works, and every work against every source; pairs with any reported passage, largest first.
    Text found in most works of a group (at least 3 works and 60 % of them) is a template: the title page of the
    university, the assignment. It is subtracted like a common text, so students who all copied the template do not
    all match each other; a passage two or three students share is still reported."""
    cs = common_shingles(common or []) | template_shingles(works)
    out: list[Match] = []
    for i, a in enumerate(works):
        for b in works[i + 1:] + (sources or []):
            m = compare(a, b, cs)
            if m.passages and max(m.share_a, m.share_b) >= threshold:
                out.append(m)
    return sorted(out, key=lambda m: -max(m.share_a, m.share_b))


def template_shingles(works: list[Doc]) -> set[tuple[str, ...]]:
    n = len(works)
    if n < 3:
        return set()
    need = max(3, math.ceil(0.6 * n))
    df: dict[tuple[str, ...], int] = {}
    for d in works:
        for k in _shingles(d):
            df[k] = df.get(k, 0) + 1
    return {k for k, c in df.items() if c >= need}


_TRAIL = re.compile(r"[.,;:!?)\]»”%°]*")


def passage_text(d: Doc, start: int, end: int) -> str:
    """The passage as printed, punctuation included; a passage over several paragraphs keeps its breaks."""
    if not d.spans:
        return " ".join(d.words[start:end])
    out: list[str] = []
    i = start
    while i < end:
        pi = d.spans[i][0]
        j = i
        while j + 1 < end and d.spans[j + 1][0] == pi:
            j += 1
        par = d.paras[pi]
        stop = d.spans[j][2]
        stop += len(_TRAIL.match(par, stop).group())
        out.append(par[d.spans[i][1]:stop])
        i = j + 1
    return "\n".join(out)


def body(paragraphs: list[str]) -> list[str]:
    """The running text without the reference list: shared sources are not copying."""
    from . import sections
    sec = sections.split(paragraphs)
    keep = [p for k, ps in sec.items() if k not in ("references", "tables", "front") for p in ps]
    # the title page and the table of contents stand before the first heading; they are left out when the work has
    # running text after them (a paper whose headings are not recognised keeps everything)
    if sum(len(p.split()) for p in keep) >= 150:
        return keep
    return [p for k, ps in sec.items() if k not in ("references", "tables") for p in ps]
