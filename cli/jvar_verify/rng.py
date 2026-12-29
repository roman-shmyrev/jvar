"""Numbers in data files that a seeded random-number generator reproduces.

A generator started from the same seed always gives the same numbers: np.random.seed(42); np.random.normal(3.6, 0.25, 20)
is the same column on every computer. When a column presented as measurements is, value for value, the output of such a
call, the numbers were generated, and the paper has to say so.

What it does:
  1. reads the numbers typed into the attached .xlsx/.xlsm/.csv/.tsv files, by column and by row (results of formulas
     are left out: they are calculated, not entered);
  2. compares every sequence, up to shift and scale (mean and SD, or the limits of a uniform draw), also after a
     logarithm, with the first numbers of common generators at the seeds people type (0-100, 123, 1234, 2024, ...):
     NumPy (old and new), Python's random, R, MATLAB's rand, Excel VBA's Rnd;
  3. reports a match only when chance is ruled out: the agreement must be 2**20 times less likely than one chance hit
     over everything compared in this run. Sequences too short or too coarsely rounded for that are counted as
     "too little information", not as passed;
  4. lists workbook cells calculated with RAND, RANDBETWEEN or RANDARRAY.

What it does not do: a match shows where the numbers came from, not why. Declared simulations, jitter added to a plot,
imputed values and a forgotten placeholder all look the same; a person decides. No match is not proof of measurement:
other seeds and generators (MATLAB's randn, Stata, SPSS), numbers sorted or edited by hand, and numbers made up by a
person or a chatbot are not found.

The approach was shown in a PubPeer comment (2026) and scaled up by Blacklight Science and by the Metascience
Observatory (rngdetect, Apache 2.0). This is an independent, much smaller implementation without their code.
"""
from __future__ import annotations

import csv
import math
import random
import re
from dataclasses import dataclass
from pathlib import Path

from .model import CHECKED, INFO, MANUAL, PASS, WARN, Check

LENGTH = 1000            # numbers taken from the start of every stream
STRIDES = range(1, 9)    # a table filled row by row puts every c-th number into a column
WINDOW = 8               # shortest run of values compared
MARGIN = 20              # bits of evidence required above the number of comparisons
MAX_SEQUENCES = 400      # per file; the report says when a file has more
MAX_CELLS = 400_000
SEEDS = sorted(set(range(101)) | set(range(1990, 2031)) | {
    110, 111, 120, 123, 128, 200, 222, 256, 300, 314, 321, 333, 400, 404, 420, 444, 500, 512, 555, 600, 666, 700, 777,
    800, 888, 900, 987, 999, 1000, 1024, 1111, 1234, 1337, 2222, 3141, 3407, 4242, 4321, 5000, 5489, 5555, 6666, 7777,
    8888, 9999, 10000, 12345, 31415, 42424, 54321, 100000, 123456, 314159, 654321, 1234567, 12345678, 123456789})

_RANDOM_FN = re.compile(r"\b(?:RANDBETWEEN|RANDARRAY|RAND)\s*\(", re.I)
DATA_SUFFIXES = (".xlsx", ".xlsm", ".csv", ".tsv")


# ---------------------------------------------------------------- generators
def _r_uniform(np, seed: int, n: int):
    """R: set.seed(seed); runif(n) (Mersenne-Twister with R's own scrambling of the seed)."""
    s = seed & 0xFFFFFFFF
    for _ in range(50):
        s = (69069 * s + 1) & 0xFFFFFFFF
    key = np.empty(625, dtype=np.uint32)
    for j in range(625):
        s = (69069 * s + 1) & 0xFFFFFFFF
        key[j] = s
    mt = np.random.MT19937()
    mt.state = {"bit_generator": "MT19937", "state": {"key": key[1:], "pos": 624}}
    return mt.random_raw(n).astype(np.float64) * 2.3283064365386963e-10


def _qnorm(np, p):
    """Wichura's AS 241, the inverse normal distribution R uses (about 1e-16)."""
    def poly(c, x):
        y = np.zeros_like(x)
        for k in reversed(c):
            y = y * x + k
        return y
    a = (3.3871328727963666080, 133.14166789178437745, 1971.5909503065514427, 13731.693765509461125,
         45921.953931549871457, 67265.770927008700853, 33430.575583588128105, 2509.0809287301226727)
    b = (1.0, 42.313330701600911252, 687.18700749205790830, 5394.1960214247511077, 21213.794301586595867,
         39307.895800092710610, 28729.085735721942674, 5226.4952788528545610)
    c = (1.42343711074968357734, 4.63033784615654529590, 5.76949722146069140550, 3.64784832476320460504,
         1.27045825245236838258, .241780725177450611770, .0227238449892691845833, 7.74545014278341407640e-4)
    d = (1.0, 2.05319162663775882187, 1.67638483018380384940, .689767334985100004550, .148103976427480074590,
         .0151986665636164571966, 5.47593808499534494600e-4, 1.05075007164441684324e-9)
    e = (6.65790464350110377720, 5.46378491116411436990, 1.78482653991729133580, .296560571828504891230,
         .0265321895265761230930, .00124266094738807843860, 2.71155556874348757815e-5, 2.01033439929228813265e-7)
    f = (1.0, .599832206555887937690, .136929880922735805310, .0148753612908506148525, 7.86869131145613259100e-4,
         1.84631831751005468180e-5, 1.42151175831644588870e-7, 2.04426310338993978564e-15)
    q = p - 0.5
    r = 0.180625 - q * q
    mid = q * poly(a, r) / poly(b, r)
    r = np.sqrt(-np.log(np.clip(np.where(q < 0, p, 1 - p), 1e-300, None)))
    tail = np.where(r <= 5, poly(c, r - 1.6) / poly(d, r - 1.6), poly(e, r - 5) / poly(f, r - 5))
    return np.where(np.abs(q) <= 0.425, mid, np.where(q < 0, -tail, tail))


def _r_normal(np, seed: int, n: int):
    """R: set.seed(seed); rnorm(n) (inversion, two uniforms per value)."""
    u = _r_uniform(np, seed, 2 * n)
    big = 134217728.0
    return _qnorm(np, (np.floor(big * u[0::2]) + u[1::2]) / big)


def _py(np, seed: int, n: int, what: str):
    g = random.Random(seed)
    f = g.random if what == "u" else lambda: g.gauss(0.0, 1.0)
    return np.array([f() for _ in range(n)])


def _vba(np, n: int):
    x, out = 327680, []
    for _ in range(n):
        x = (x * 1140671485 + 12820163) % 16777216
        out.append(x / 16777216)
    return np.array(out)


# key: (code in words, "n" normal or "u" uniform, function of numpy, seed and length)
KINDS = {
    "np_normal": ("np.random.seed({s}); np.random.normal", "n", lambda np, s, n: np.random.RandomState(s).standard_normal(n)),
    "np_uniform": ("np.random.seed({s}); np.random.uniform (also MATLAB rng({s}); rand)", "u",
                   lambda np, s, n: np.random.RandomState(s).random_sample(n)),
    "pcg_normal": ("np.random.default_rng({s}).normal", "n", lambda np, s, n: np.random.default_rng(s).standard_normal(n)),
    "pcg_uniform": ("np.random.default_rng({s}).uniform", "u", lambda np, s, n: np.random.default_rng(s).random(n)),
    "py_gauss": ("random.seed({s}); random.gauss", "n", lambda np, s, n: _py(np, s, n, "n")),
    "py_uniform": ("random.seed({s}); random.uniform", "u", lambda np, s, n: _py(np, s, n, "u")),
    "r_normal": ("R: set.seed({s}); rnorm", "n", _r_normal),
    "r_uniform": ("R: set.seed({s}); runif", "u", _r_uniform),
}

_CACHE: dict = {}


def _streams():
    """(names, matrix streams x LENGTH). Built once per process, a second or two."""
    if "z" not in _CACHE:
        import numpy as np
        names, rows = [], []
        for key, (_, _, f) in KINDS.items():
            for s in SEEDS:
                names.append((key, s))
                rows.append(f(np, s, LENGTH))
        names.append(("vba", None))
        rows.append(_vba(np, LENGTH))
        _CACHE["z"] = names, np.array(rows, dtype=np.float64)
    return _CACHE["z"]


def _code(key: str, seed) -> str:
    return "Excel VBA: Rnd in a fresh session" if key == "vba" else KINDS[key][0].format(s=seed)


# ---------------------------------------------------------------- sequences of a file
@dataclass
class Sequence:
    where: str            # "Sheet1!C (column)"
    values: list[float]
    step: float           # the last printed decimal place, 0.01 for 3.71


@dataclass
class Hit:
    where: str
    n: int                # values reproduced
    of: int               # values in the sequence
    first: int            # position of the first reproduced value in the sequence, from 1
    code: str
    seed: int | None
    skip: int             # numbers of the stream before the first one used
    stride: int
    a: float              # mean of the normal draw, lower limit of the uniform one
    b: float              # SD, or width
    log: bool
    normal: bool
    bits: float           # evidence above the number of comparisons
    examples: list[tuple[float, float]]


def _decimals(v) -> int:
    t = v.strip() if isinstance(v, str) else repr(float(v))
    m = re.fullmatch(r"[-+−]?\d*[.,]?(\d*)(?:[eE]([-+]?\d+))?", t)
    if not m:
        return 0
    frac = m.group(1) if re.search(r"[.,]", t) else ""
    if not isinstance(v, str):
        frac = frac.rstrip("0")
    return max(0, len(frac) - int(m.group(2) or 0))


def sequence(where: str, cells: list) -> Sequence | None:
    """Numbers (or their printed text) as one sequence; None for constants and for fewer than 8 numbers."""
    vals = [float(c.replace(",", ".").replace("−", "-")) if isinstance(c, str) else float(c) for c in cells]
    if len(vals) < WINDOW or len(set(vals)) < 5:
        return None
    return Sequence(where, vals, 10.0 ** -max(_decimals(c) for c in cells))


_NUM = re.compile(r"\s*[-+−]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][-+]?\d+)?\s*$")


def _col(n: int) -> str:
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _grid_sequences(sheet: str, cells: dict[tuple[int, int], object]) -> list[Sequence]:
    cols: dict[int, list] = {}
    rows: dict[int, list] = {}
    for (r, c), v in sorted(cells.items()):
        cols.setdefault(c, []).append(v)
        rows.setdefault(r, []).append(v)
    pre = f"{sheet}!" if sheet else ""
    out = [sequence(f"{pre}{_col(c)} (column)", v) for c, v in sorted(cols.items())]
    out += [sequence(f"{pre}{r} (row)", v) for r, v in sorted(rows.items())]
    return [s for s in out if s]


def read(path: str | Path) -> tuple[list[Sequence], list[str], bool]:
    """(sequences of typed numbers, cells calculated with RAND, whether the file was read to the end)."""
    path = Path(path)
    seqs, rand, whole, count = [], [], True, 0
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        from .repro import _cells, _formula_text
        sheets: dict[str, dict] = {}
        for sheet, coord, v in _cells(path, False):
            f = _formula_text(v)
            if f:
                if _RANDOM_FN.search(re.sub(r'"[^"]*"', "", f)):
                    rand.append(f"{sheet}!{coord}")
                continue
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                continue
            count += 1
            if count > MAX_CELLS:
                whole = False
                break
            m = re.match(r"([A-Z]+)(\d+)$", coord)
            c = 0
            for ch in m.group(1):
                c = c * 26 + ord(ch) - 64
            sheets.setdefault(sheet, {})[int(m.group(2)), c] = v
        for sheet, cells in sheets.items():
            seqs += _grid_sequences(sheet, cells)
    else:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        head = text[:5000]
        sep = "\t" if "\t" in head else ";" if head.count(";") > head.count(",") / 2 and ";" in head else ","
        cells = {}
        for r, row in enumerate(csv.reader(text.splitlines(), delimiter=sep), 1):
            for c, v in enumerate(row, 1):
                if _NUM.match(v) and math.isfinite(float(v.replace(",", ".").replace("−", "-"))):
                    cells[r, c] = v.strip()
            if len(cells) > MAX_CELLS:
                whole = False
                break
        seqs = _grid_sequences("", cells)
    return seqs, rand, whole


# ---------------------------------------------------------------- matching
def _bits_per_value(np, x, tol) -> float:
    """How much one agreement within the rounding tells, from the middle half of the values (an outlier must not make
    ordinary values look informative)."""
    q1, q3 = np.percentile(x, [25, 75])
    spread = 2.6 * (q3 - q1)
    return min(30.0, math.log2(spread / (2 * tol))) if spread > 2 * tol else 0.0


_BINS, _UNIT, _PLACES = 128, 2 ** 30, 21


def _index(np, stride: int):
    """All runs of four values (z[i], z[i+stride], ...) of all streams, sorted by what shift and scale leave unchanged:
    which two of the first three are the extremes, where the third lies between them (in 128 steps), and where the
    fourth value falls on the scale of the extremes."""
    if stride not in _CACHE:
        _, z = _streams()
        w = LENGTH - 3 * stride
        kind, u, v = _shape(np, *(z[:, k * stride:k * stride + w].ravel() for k in range(4)))
        # everything packed into one integer: sorting integers is several times faster than argsort
        packed = _pack(np, kind * _BINS + np.minimum((u * _BINS).astype(np.int64), _BINS - 1), v) << _PLACES
        packed |= np.arange(w * len(z))
        packed.sort()
        _CACHE[stride] = packed
    return _CACHE[stride]


def _pack(np, cell, v):
    return cell * 2 * _UNIT + (np.clip((v + 4) / 8, 0, 1) * _UNIT).astype(np.int64)


def _shape(np, t0, t1, t2, t3):
    """(which of the first three is the middle one, its place between the extremes 0..1, place of the fourth)."""
    with np.errstate(divide="ignore", invalid="ignore"):
        lo, hi = np.minimum(np.minimum(t0, t1), t2), np.maximum(np.maximum(t0, t1), t2)
        size = hi - lo
        kind = np.where((t0 - t1) * (t2 - t1) <= 0, 1, np.where((t1 - t0) * (t2 - t0) <= 0, 0, 2))
        # measured from the earlier extreme to the later one, so that a negative scale gives the same shape
        e0, e1 = np.where(kind == 0, t1, t0), np.where(kind == 2, t1, t2)
        mid = np.where(kind == 0, t0, np.where(kind == 1, t1, t2))
        d = np.where(size > 0, e1 - e0, 1.0)
        return kind.astype(np.int64), np.clip((mid - e0) / d, 0, 1), (t3 - e0) / d


def _anchor(np, x, tol, st: int, m: int):
    """The four consecutive values in the window that narrow the search best: (position, ranges of the index)."""
    t = [x[st + k:st + m - 3 + k] for k in range(4)]
    size = np.maximum(np.maximum(t[0], t[1]), t[2]) - np.minimum(np.minimum(t[0], t[1]), t[2])
    kind, u, v = _shape(np, *t)
    near = np.maximum(np.maximum(tol[st:st + m - 3], tol[st + 1:st + m - 2]), np.maximum(tol[st + 2:st + m - 1], tol[st + 3:st + m]))
    e = 2 * near / np.where(size > 0, size, np.inf) + 1e-9
    # near the border the order of two values may be an effect of rounding; a far fourth value is not in the index
    bad = (size <= 0) | (u < e) | (u > 1 - e) | (np.abs(v) > 3)
    k = int(np.argmin(np.where(bad, np.inf, e * (1 + np.abs(v)))))
    if bad[k]:
        return None
    ev = float(e[k]) * (1 + 2 * abs(float(v[k])))
    ranges = []
    for c in range(int(max(0.0, u[k] - e[k]) * _BINS), min(_BINS - 1, int((u[k] + e[k]) * _BINS)) + 1):
        cell = int(kind[k]) * _BINS + c
        ranges += [int(_pack(np, cell, v[k] - ev)) << _PLACES, (int(_pack(np, cell, v[k] + ev)) + 1) << _PLACES]
    return st + k, ranges


def screen(seqs: list[Sequence], comparisons: float | None = None) -> tuple[list[Hit], int]:
    """(matches, sequences with too little information to tell). `comparisons`: all sequences of a larger scan, when
    several files are screened together; the threshold rises with it."""
    import numpy as np
    names, z = _streams()
    trials = math.log2(z.size * len(STRIDES) * 10 * max(1, comparisons or len(seqs)))
    need = trials + MARGIN
    weak, jobs = 0, []   # jobs: (sequence, values, tolerances, bits per value, window, logarithm, place, ranges)
    for si, s in enumerate(seqs):
        raw = np.array(s.values)
        usable = False
        for log in (False, True):
            if log and (raw <= 0).any():
                continue
            x = np.log(raw) if log else raw
            tol = np.full(len(x), 0.75 * s.step)
            if log:
                tol = tol / raw
            tol = np.maximum(tol, 1e-9 if log else 1e-9 * np.abs(raw))
            bpv = _bits_per_value(np, x, float(np.median(tol)))
            if bpv <= 0.5:
                continue
            m = max(WINDOW, math.ceil(need / bpv) + 2)
            if m > len(x):
                continue
            usable = True
            last = len(x) - m
            for st in sorted({0, last, min(last, m), min(last, 2 * m), last // 2}):
                # a window of near-equal values beside an outlier agrees with thousands of streams and proves nothing
                if (m - 2) * _bits_per_value(np, x[st:st + m], float(np.median(tol[st:st + m]))) < 0.6 * need:
                    continue
                anchor = _anchor(np, x, tol, st, m)
                if anchor:
                    jobs.append((si, x, tol, bpv, st, m, log, *anchor))
        weak += not usable
    best: dict[int, Hit] = {}
    if jobs:
        ends = np.array([v for j in jobs for v in j[8]], dtype=np.int64)
        owner = np.repeat(np.arange(len(jobs)), [len(j[8]) // 2 for j in jobs])
        for stride in STRIDES:
            index = _index(np, stride)
            cut = np.searchsorted(index, ends)
            lo, hi = cut[0::2], cut[1::2]
            some = np.nonzero(hi > lo)[0]
            k = 0
            while k < len(some):  # the ranges of one job stand next to each other
                j, places = owner[some[k]], []
                while k < len(some) and owner[some[k]] == j:
                    places.append(index[lo[some[k]]:hi[some[k]]])
                    k += 1
                h = _follow(np, names, z, np.concatenate(places), stride, need, *jobs[j][1:8])
                si = jobs[j][0]
                if h and (si not in best or h.n > best[si].n):
                    best[si] = h
    for si, h in best.items():
        v = seqs[si].values
        h.where, h.of = seqs[si].where, len(v)
        h.examples = [(v[h.first - 1 + i], e) for i, e in enumerate(h.examples)]
    return [best[k] for k in sorted(best)], weak


def _follow(np, names, z, places, stride, need, x, tol, bpv, st, m, log, at) -> Hit | None:
    """Candidates of the index, compared with every value of the window."""
    flat = z.ravel()
    before, after = at - st, st + m - at
    ext = x[at:at + 3]
    p, q = int(np.argmin(ext)), int(np.argmax(ext))
    row, col = np.divmod(places & ((1 << _PLACES) - 1), LENGTH - 3 * stride)
    inside = (col - before * stride >= 0) & (col + (after - 1) * stride < LENGTH)
    base = row[inside] * LENGTH + col[inside]
    zp, zq = flat[base + p * stride], flat[base + q * stride]
    b = (ext[q] - ext[p]) / (zq - zp)
    a = ext[p] - b * zp
    for k in sorted((k for k in range(-before, after) if k not in (0, 1, 2)), key=abs):
        if not len(base):
            return None
        v = flat[base + k * stride]
        # two rounded points fix the line; away from them its error grows with the distance
        loose = tol[at + k] + max(tol[at + p], tol[at + q]) * (1 + 2 * np.abs((v - zp) / (zq - zp)))
        keep = np.abs(a + b * v - x[at + k]) <= loose
        base, a, b, zp, zq = base[keep], a[keep], b[keep], zp[keep], zq[keep]
    if len(base) > 1:  # least squares for all that are left at once
        g = flat[base[:, None] + stride * np.arange(-before, after)]
        g = g - g.mean(axis=1, keepdims=True)
        w = x[st:st + m] - x[st:st + m].mean()
        slope = (g @ w) / (g * g).sum(axis=1)
        base = base[(np.abs(slope[:, None] * g - w) <= 1.001 * tol[st:st + m]).all(axis=1)]
    for f in base.tolist():
        h = _confirm(np, names, z, f // LENGTH, f % LENGTH - before * stride, stride, x, tol, bpv, st, m, log, need)
        if h:
            return h
    return None


def _confirm(np, names, z, row, skip, stride, x, tol, bpv, start, m, log, need) -> Hit | None:
    """Fit shift and scale on the window in double precision, then follow the match to both sides."""
    stream = z[row]
    lo, hi = start, start + m

    def fit(lo, hi):
        g = stream[skip + stride * (np.arange(lo, hi) - start)]
        b, a = np.polyfit(g, x[lo:hi], 1)
        return a, b, bool((np.abs(a + b * g - x[lo:hi]) <= tol[lo:hi]).all())
    a, b, ok = fit(lo, hi)
    if not ok:
        return None
    grown = True
    while grown:
        grown = False
        for i, new in ((hi, (lo, hi + 1)), (lo - 1, (lo - 1, hi))):
            p = skip + stride * (i - start)
            if 0 <= i < len(x) and 0 <= p < LENGTH and abs(a + b * stream[p] - x[i]) <= 2 * tol[i]:
                a2, b2, ok = fit(*new)
                if ok:
                    a, b, (lo, hi), grown = a2, b2, new, True
                    break
    # the evidence is that of the reproduced run: values elsewhere in the sequence must not lend it their spread
    bpv = min(bpv, _bits_per_value(np, x[lo:hi], float(np.median(tol[lo:hi]))))
    bits = (hi - lo - 2) * bpv - need + MARGIN
    if bits < MARGIN:
        return None
    key, seed = names[row]
    first = skip + stride * (lo - start)
    calc = [a + b * stream[first + stride * i] for i in range(min(5, hi - lo))]
    if log:
        calc = [math.exp(v) for v in calc]
    normal = key != "vba" and KINDS[key][1] == "n"
    return Hit("", hi - lo, len(x), lo + 1, _code(key, seed), seed, first, stride, float(a), float(b), log, normal,
               float(bits), [float(v) for v in calc])


# ---------------------------------------------------------------- check
def _g(v: float) -> str:
    return f"{v:.5g}"


def describe(h: Hit) -> tuple[str, str]:
    par = (f"mean {_g(h.a)}, SD {_g(abs(h.b))}" if h.normal else f"from {_g(min(h.a, h.a + h.b))} to {_g(max(h.a, h.a + h.b))}")
    par_ru = (f"среднее {_g(h.a)}, SD {_g(abs(h.b))}" if h.normal else f"от {_g(min(h.a, h.a + h.b))} до {_g(max(h.a, h.a + h.b))}")
    if h.log:
        par, par_ru = par + ", then exp()", par_ru + ", затем exp()"
    ex = "; ".join(f"{_g(p)} / {_g(c)}" for p, c in h.examples[:3])
    en = (f"{h.n} of {h.of} values in a row are reproduced by {h.code}, {par}, starting at number {h.skip + 1} of the stream"
          + (f", every {h.stride}th number" if h.stride > 1 else "") + f". In the file / recalculated: {ex}. "
          "The numbers were generated, not typed from an instrument. This does not show why: a declared simulation, jitter for a "
          "plot, imputed values or a forgotten placeholder look the same. Ask the authors")
    ru = (f"{h.n} из {h.of} значений подряд воспроизводит {h.code}, {par_ru}, начиная с {h.skip + 1}-го числа последовательности"
          + (f", каждое {h.stride}-е число" if h.stride > 1 else "") + f". В файле / пересчёт: {ex}. "
          "Числа получены генератором, а не прибором. Почему — по ним не видно: описанная симуляция, сдвиг точек на графике, "
          "заполнение пропусков и забытая заготовка выглядят одинаково. Спросите авторов")
    return en, ru


def check(files: list[str | Path]) -> Check | None:
    """None when no data file is attached."""
    files = [f for f in map(Path, files or []) if f.suffix.lower() in DATA_SUFFIXES]
    if not files:
        return None
    chk = Check("rng", "Data compared with random-number generators")
    try:
        import numpy  # noqa: F401
    except ImportError:
        chk.add(INFO, "Not run", "needs numpy: pip install \"jvar-verify[calc]\"", MANUAL,
                "нужен пакет numpy: pip install \"jvar-verify[calc]\"", "Не выполнено")
        chk.summary, chk.summary_ru = "not run", "не выполнено"
        return chk.settle()
    total = hits_n = weak_n = 0
    for f in files:
        try:
            seqs, rand, whole = read(f)
        except Exception as e:
            chk.add(INFO, f.name, f"could not be read ({type(e).__name__})", MANUAL, f"не удалось прочитать ({type(e).__name__})")
            continue
        n_all = len(seqs)
        # columns come first within a sheet; of a larger file the longest sequences are compared
        if n_all > MAX_SEQUENCES:
            seqs = sorted(seqs, key=lambda s: -len(s.values))[:MAX_SEQUENCES]
        hits, weak = screen(seqs) if seqs else ([], 0)
        total, hits_n, weak_n = total + len(seqs), hits_n + len(hits), weak_n + weak
        for h in hits:
            en, ru = describe(h)
            chk.add(WARN, f"{f.name}: {h.where}", en, MANUAL, ru)
        if rand:
            shown = ", ".join(rand[:6]) + (" …" if len(rand) > 6 else "")
            chk.add(WARN, f"{f.name}: cells calculated with RAND", f"{len(rand)}: {shown}. Their values are random and change at every "
                    "recalculation; the manuscript has to say what they stand for", MANUAL,
                    f"{len(rand)}: {shown}. Эти значения случайны и меняются при каждом пересчёте; в рукописи должно быть сказано, что это",
                    f"{f.name}: ячейки с функцией RAND (СЛЧИС)")
        left = []
        if n_all > len(seqs):
            left.append((f"only the {len(seqs)} longest of {n_all} sequences were compared", f"сравнены только {len(seqs)} самых длинных последовательностей из {n_all}"))
        if not whole:
            left.append((f"only the first {MAX_CELLS} numbers were read", f"прочитаны только первые {MAX_CELLS} чисел"))
        if left:
            chk.add(INFO, f"{f.name}: not everything was compared", "; ".join(x[0] for x in left), MANUAL,
                    "; ".join(x[1] for x in left), f"{f.name}: сравнено не всё")
    if total and not hits_n:
        chk.add(PASS if total > weak_n else INFO, "No sequence reproduced by a generator", "common generators and seeds only; this does not show that the numbers were measured",
                CHECKED, "только распространённые генераторы и начальные числа; это не доказывает, что числа измерены",
                "Последовательностей, которые воспроизводит генератор, нет")
    if weak_n:
        chk.add(INFO, "Too short or too rounded to tell", f"{weak_n} of {total} rows and columns", MANUAL,
                f"{weak_n} из {total} строк и столбцов", "Слишком коротки или округлены, чтобы судить")
    if not chk.items:
        chk.add(INFO, "No columns or rows of eight or more numbers", "", CHECKED, "", "Нет столбцов и строк из восьми и более чисел")
    chk.summary = f"{hits_n} of {total - weak_n} comparable rows and columns reproduced by a generator"
    chk.summary_ru = f"генератор воспроизводит {hits_n} из {total - weak_n} строк и столбцов, которые можно сравнить"
    return chk.settle()
