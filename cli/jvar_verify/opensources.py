"""Borrowing from open sources: is the text of a work found in Wikipedia or in the full text of scientific papers?

What is asked, and what leaves the computer: short phrases of 8 words, taken evenly from the running text (never the
title page, quotations, the reference list, whole paragraphs or anything with a capital letter, so no names), go to two open services:
  Wikipedia   articles that contain a phrase are fetched whole and compared word for word (similarity.py), so the
              passages and their share are exact;
  OpenAlex    its index of the full text of scientific papers answers which papers contain a phrase. The papers are
              not fetched, so the share is an estimate from the sample: phrases found / phrases asked.

Module `search` is a generator: it yields the address to ask next and is sent {"status", "body"} back. The caller does
the fetching, waiting and stopping (the teachers' page does it in JavaScript). Phrases that got no answer are counted
as not checked, never as clean. "Not found" means not found in these two places: student essay sites, CyberLeninka,
books and paid journals are not searched, and reworded text is not recognised.
"""
from __future__ import annotations

import math
import re
from urllib.parse import quote

from . import similarity
from .lookalike import fold

PHRASE = 8            # words in a phrase
PER_WORDS = 40        # one phrase for so many words of text: copied pieces in real theses are often 15-40 words long
MIN_PHRASES, MAX_PHRASES = 12, 240
OA_PER_WORDS, OA_PHRASES = 100, 80    # OpenAlex gets fewer of them: its free allowance is small
OA_GROUP = 10
WIKI_QUERY = 290      # Wikipedia refuses a search longer than 300 characters
MAX_ARTICLES = 25     # Wikipedia articles fetched for one work
MAX_OA = 40           # OpenAlex requests for one work (the free daily allowance is about 100)
STOCK = 12            # a phrase in more papers than this is a stock phrase, not a borrowing
MIN_WORDS = 120

_GAP = re.compile(r"[\s\-‐‑]+")


def phrases(d: similarity.Doc, common=frozenset()) -> list[tuple[int, str]]:
    """(position of the first word, phrase) taken evenly from the text: 8 words with no punctuation, digit,
    quotation or capital letter inside, and at least four words that carry meaning. Without capital letters no name of
    a person, university or company is ever sent."""
    n = d.size
    if n < MIN_WORDS:
        return []
    k = max(MIN_PHRASES, min(MAX_PHRASES, round(n / PER_WORDS)))
    cut, out = d.breaks, []

    def good(i):
        if i + PHRASE > n or any(j in cut for j in range(i + 1, i + PHRASE)):
            return None
        sp = d.spans[i:i + PHRASE]
        par = d.paras[sp[0][0]]
        if any(not _GAP.fullmatch(par[a[2]:b[1]]) for a, b in zip(sp, sp[1:])):
            return None
        ws = [fold(w) for w in d.words[i:i + PHRASE]]
        if any(not w.isalpha() or w != w.lower() for w in ws) or sum(len(w) > 5 for w in ws) < 4:
            return None
        if common and any(tuple(d.norm[j:j + similarity.N]) in common for j in range(max(0, i - 2), i + 3)):
            return None
        return " ".join(ws)

    for s in range(k):
        a, b = s * n // k, (s + 1) * n // k
        mid = (a + b) // 2
        for i in sorted(range(a, b), key=lambda i: abs(i - mid)):
            p = good(i)
            if p:
                out.append((i, p))
                break
    return out


def _groups(items: list, size: int) -> list[list]:
    """Groups that each spread over the whole text, so an interrupted search still samples all of it."""
    m = max(1, math.ceil(len(items) / size))
    return [items[i::m] for i in range(m)]


def _spread(items: list, k: int) -> list:
    """k of the items, evenly through the text: phrases to look up by hand in a search engine."""
    items = sorted(items)
    return items if len(items) <= k else [items[(2 * j + 1) * len(items) // (2 * k)] for j in range(k)]


def _query(ps) -> str:
    return " OR ".join(f'"{p}"' for _, p in ps)


def _or(ps) -> str:
    return quote(_query(ps), safe="")


def _by_length(items: list, limit: int) -> list[list]:
    size = 5
    while size > 1 and any(len(_query(g)) > limit for g in _groups(items, size)):
        size -= 1
    return _groups(items, size)


def _estimate(clean: int, suspect: int, asked: int, hits: int) -> tuple[float | None, float, float]:
    """Share of phrases found, with a 95 % interval. `clean` phrases stood in groups where nothing was found, `suspect`
    ones in groups where something was; `asked` of the suspect were asked one by one and `hits` of them found."""
    n = clean + suspect
    if not n:
        return None, 0.0, 1.0
    w = suspect / n
    if suspect and not asked:
        return None, 0.0, w
    p = w * hits / asked if suspect else 0.0
    if suspect:
        q = (hits + 1) / (asked + 2)
        s = w * q
        var = w * w * q * (1 - q) / asked * (1 - asked / suspect) + s * (1 - s) / n
        n = s * (1 - s) / var                       # the sample size that would give this spread
    z = 1.96
    d = 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def _language(words: list[str]) -> str:
    letters = [c for w in words for c in w if c.isalpha()]
    return "ru" if sum("а" <= c.lower() <= "я" for c in letters) > 0.5 * max(1, len(letters)) else "en"


def search(d: similarity.Doc, common=frozenset(), key: str = "", max_oa: int = MAX_OA):
    """Generator of addresses; its return value is the result (see `result` below)."""
    asked = phrases(d, common)
    lang = _language(d.words)
    if not asked:
        return {"applies": False, "reason": "short", "words": d.size}

    # ---- Wikipedia: find articles, fetch them, compare word for word
    api = f"https://{lang}.wikipedia.org/w/api.php?format=json&origin=*&action=query"
    rank: dict[int, list] = {}
    wiki_failed = 0
    groups = _by_length(asked, WIKI_QUERY)
    for g in groups:
        r = yield f"{api}&list=search&srlimit=5&srprop=&srsearch={_or(g)}"
        if r["status"] != 200 or not isinstance(r["body"], dict) or "query" not in r["body"]:
            wiki_failed += 1
            continue
        for h in r["body"]["query"].get("search", []):
            rank.setdefault(h["pageid"], [h["title"], 0])[1] += 1
    wiki, covered, unread = [], set(), 0
    best = sorted(rank.items(), key=lambda x: -x[1][1])
    for pid, (title, _) in best[:MAX_ARTICLES]:
        r = yield f"{api}&prop=extracts&explaintext=1&pageids={pid}"
        try:
            text = r["body"]["query"]["pages"][str(pid)]["extract"]
        except (KeyError, TypeError):
            unread += 1
            continue
        art = similarity.prepare(title, text.split("\n"))
        m = similarity.compare(d, art, common)
        if not m.passages:
            continue
        at = {i for p in m.passages for i in range(p.a_start, p.a_end)}
        covered |= at
        wiki.append({"at": at, "title": title, "url": f"https://{lang}.wikipedia.org/?curid={pid}",
                     "share": round(m.share_a, 4), "words": sum(p.words for p in m.passages),
                     "passages": [{"from": p.a_start, "words": p.a_end - p.a_start, "mine": similarity.passage_text(d, p.a_start, p.a_end),
                                   "theirs": similarity.passage_text(art, p.b_start, p.b_end)} for p in m.passages]})
    # the same sentence often stands in several articles: one that adds nothing to the fuller ones is not listed again
    seen: set[int] = set()
    for a in sorted(wiki, key=lambda x: -x["words"]):
        if len(a.pop("at") - seen) >= PHRASE:
            seen.update(i for p in a["passages"] for i in range(p["from"], p["from"] + p["words"]))
        else:
            wiki.remove(a)
    wiki.sort(key=lambda x: -x["words"])

    # ---- OpenAlex: which phrases stand in the full text of papers
    few = _spread(asked, max(MIN_PHRASES, min(OA_PHRASES, round(d.size / OA_PER_WORDS))))
    rest = [(i, p) for i, p in few if i + PHRASE // 2 not in covered]
    oa = "https://api.openalex.org/works?per-page=10&select=id,title,doi,publication_year,primary_location" \
         + (f"&api_key={quote(key, safe='')}" if key else "") + "&filter=fulltext.search:"
    papers: dict[str, dict] = {}
    used, stopped = 0, None
    clean: list[int] = []               # phrases of the groups where nothing was found
    dirty: list[list] = []              # groups where something was found
    state: dict[int, str] = {}          # phrases of those groups asked one by one: "no" | "hit" | "stock"

    def failed(r):
        if r["status"] == 200 and isinstance(r["body"], dict):
            return None
        if r["status"] in (401, 402, 403, 429):           # the daily allowance is used up, or a wrong key
            return "key" if r["status"] in (401, 403) and key else "limit"
        return "network"

    for g in (_groups(rest, OA_GROUP) if rest else []):
        if used >= max_oa:
            stopped = "cap"
            break
        r = yield oa + _or(g)
        used += 1
        stopped = failed(r)
        if stopped:
            break
        if (r["body"].get("meta") or {}).get("count"):
            dirty.append(g)
        else:
            clean += [i for i, _ in g]
    # one phrase of each such group in turn: wherever the search stops, the phrases asked are an even sample of them
    if not stopped:
        for i, p in [g[j] for j in range(OA_GROUP) for g in dirty if j < len(g)]:
            if used >= max_oa:
                stopped = "cap"
                break
            r = yield oa + _or([(i, p)])
            used += 1
            stopped = failed(r)
            if stopped:
                break
            count = (r["body"].get("meta") or {}).get("count") or 0
            state[i] = "no" if not count else "stock" if count > STOCK else "hit"
            if state[i] != "hit":
                continue
            for w in r["body"].get("results", []):
                loc = w.get("primary_location") or {}
                papers.setdefault(w["id"], {"title": w.get("title") or "", "year": w.get("publication_year"),
                                            "url": w.get("doi") or loc.get("landing_page_url") or w["id"],
                                            "source": ((loc.get("source") or {}).get("display_name")) or "",
                                            "phrases": []})["phrases"].append((i, p))
    return _result(d, asked, rest, clean, sum(map(len, dirty)), state, covered, wiki, papers, lang,
                   {"wiki_failed": wiki_failed, "wiki_groups": len(groups), "wiki_unread": unread,
                    "wiki_more": max(0, len(best) - MAX_ARTICLES), "openalex_requests": used, "stopped": stopped})


def _result(d, asked, rest, clean, suspect, state, covered, wiki, papers, lang, how) -> dict:
    text = dict(asked)
    hit = {i for i, v in state.items() if v == "hit"}
    checked = len(clean) + len(state)
    wiki_share = len(covered) / d.size
    found, lo, hi = _estimate(len(clean), suspect, len(state), len(hit))
    if not rest:
        found, lo, hi = 0.0, 0.0, 0.0
    mix = lambda x: round(wiki_share + (1 - wiki_share) * x, 3)
    # each phrase is credited to the paper that explains most phrases, so one borrowed source is not shown as ten
    left, chosen = set(hit), []
    pool = {k: {i for i, _ in v["phrases"]} for k, v in papers.items()}
    while left and pool:
        k = max(pool, key=lambda k: (len(pool[k] & left), len(pool[k])))
        got = pool.pop(k) & left
        if not got:
            break
        left -= got
        p = papers[k]
        chosen.append({"title": p["title"], "year": p["year"], "url": p["url"], "source": p["source"],
                       "phrases": [text[i] for i in sorted(got)],
                       "share": round((found or 0) * len(got) / len(hit) * (1 - wiki_share), 4)})
    return {
        "applies": True, "language": lang, "words": d.size,
        "share": None if found is None else mix(found), "range": [mix(lo), mix(hi)],
        "wikipedia": {"share": round(wiki_share, 4), "articles": wiki,
                      "checked": how["wiki_failed"] < how["wiki_groups"] and not (how["wiki_failed"] or how["wiki_unread"])},
        "papers": {"asked": len(rest), "checked": checked, "found": len(hit), "suspect": suspect,
                   "stock": sum(v == "stock" for v in state.values()), "list": chosen},
        "samples": [text[i] for i in _spread([i for i in clean] + [i for i, v in state.items() if v == "no"], 4)],
        "how": how,
    }


def run(d: similarity.Doc, fetch, common=frozenset(), key: str = "", max_oa: int = MAX_OA) -> dict:
    """The whole search with a plain fetch(url) -> {"status", "body"}."""
    g = search(d, common, key, max_oa)
    try:
        url = next(g)
        while True:
            url = g.send(fetch(url))
    except StopIteration as e:
        return e.value
