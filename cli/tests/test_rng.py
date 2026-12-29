"""Numbers reproduced by a seeded generator (rng.py). Reference values are the ones the programs themselves print."""
import csv
import random

import pytest

np = pytest.importorskip("numpy")
from jvar_verify import rng  # noqa: E402


def seq(x, d, name="x"):
    return rng.sequence(name, [f"{v:.{d}f}" for v in x])


def test_reference_values():
    assert rng._r_uniform(np, 42, 2) == pytest.approx([0.9148060, 0.9370754], abs=1e-7)       # R: set.seed(42); runif(2)
    assert rng._r_normal(np, 42, 3) == pytest.approx([1.37095845, -0.56469817, 0.36312841], abs=1e-8)
    assert rng._r_normal(np, 123, 3) == pytest.approx([-0.56047565, -0.23017749, 1.55870831], abs=1e-8)
    assert rng._vba(np, 2) == pytest.approx([0.7055475, 0.533424], abs=1e-6)                   # VBA: Rnd, fresh session
    assert np.random.RandomState(5489).random_sample(2) == pytest.approx([0.8147, 0.9058], abs=1e-4)  # MATLAB: rand


@pytest.mark.parametrize("name,x,d,code", [
    ("numpy", np.random.RandomState(42).normal(3.58, .25, 20), 2, "np.random.seed(42)"),
    ("r, later draws, negative scale", 30 - 6 * rng._r_normal(np, 123, 70)[40:], 1, "set.seed(123)"),
    ("column of a table filled by rows", np.random.default_rng(7).normal(10, 2, (15, 5))[:, 2], 3, "default_rng(7)"),
    ("log-normal", np.exp(np.random.RandomState(1).normal(2, .4, 25)), 2, "seed(1)"),
    ("python", 1 + 8 * rng._py(np, 2024, 20, "u"), 3, "random.seed(2024)"),
    ("full precision, 8 values", np.random.RandomState(0).normal(7, 1, 8), 12, "seed(0)"),
])
def test_found(name, x, d, code):
    hits, weak = rng.screen([seq(x, d, name)])
    assert len(hits) == 1 and weak == 0
    assert code in hits[0].code and hits[0].n == hits[0].of == len(x)
    assert rng.describe(hits[0])[1]


def test_group_inside_a_column():
    x = np.r_[[4.1, 5.3, 4.8, 5.9, 5.05, 4.4, 5.21, 4.93, 5.6], np.random.RandomState(0).normal(7, 1, 40)]
    (h,), _ = rng.screen([seq(x, 2)])
    assert h.n == 40 and h.first == 10 and h.a == pytest.approx(7, abs=.01) and h.b == pytest.approx(1, abs=.01)


def test_ordinary_numbers_are_not_reported():
    g = random.SystemRandom()
    seqs = [seq([g.gauss(5, 1) for _ in range(30)], d) for d in (1, 2, 4, 9) for _ in range(15)]
    seqs += [seq([k * .5 for k in range(40)], 1), seq([k ** 2 for k in range(40)], 0),
             seq([.1, .1, .2, .1, .3, .1, .2, .1, .4, 1000, .2, .5], 1), seq([1, 2, 3, 4, 5] * 8, 0)]
    assert rng.screen(seqs)[0] == []


def test_one_huge_value_does_not_widen_the_tolerance():
    """First run on published files: a row with values near 2 and one near 1e8 "matched" with errors of 0.07."""
    g = random.SystemRandom()
    seqs = [rng.sequence("row", [g.gauss(2, 1) for _ in range(8)] + [g.gauss(1, .3) * 1e8 for _ in range(8)]) for _ in range(150)]
    assert rng.screen(seqs)[0] == []
    x = [*np.random.RandomState(19).normal(2, 1, 12), 1e8, 3e8, 2e8, 1.5e8]
    (h,), _ = rng.screen([rng.sequence("row", x)])
    assert h.n == 12 and h.examples[0][0] == pytest.approx(h.examples[0][1], abs=1e-7)


def test_too_little_information_is_said():
    hits, weak = rng.screen([seq(np.random.RandomState(42).normal(20, 3, 8), 1)])
    assert hits == [] and weak == 1


def test_files(tmp_path):
    import openpyxl
    x = np.random.RandomState(42).normal(12, 1.5, 24)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Raw"
    ws.append(["sample", "moisture, %"])
    for i, v in enumerate(x):
        ws.append([f"s{i}", round(float(v), 2)])
    ws["D1"] = "=NORM.INV(RAND(),5,1)"
    ws["D2"] = '=IF(A1="RAND()",1,2)'
    wb.save(tmp_path / "data.xlsx")
    with open(tmp_path / "d.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["n", "влажность"])
        w.writerows([i, f"{v:.2f}".replace(".", ",")] for i, v in enumerate(x))
    chk = rng.check([tmp_path / "data.xlsx", tmp_path / "d.csv", tmp_path / "model.py"])
    labels = [i.label for i in chk.items if i.status == "warn"]
    assert labels == ["data.xlsx: Raw!B (column)", "data.xlsx: cells calculated with RAND", "d.csv: B (column)"]
    assert "Raw!D1." in chk.items[1].note and all(i.note_ru for i in chk.items if i.status == "warn")
    assert rng.check([tmp_path / "model.py"]) is None


def test_words_do_not_accuse():
    (h,), _ = rng.screen([seq(np.random.RandomState(42).normal(12, 1.5, 24), 3)])
    text = " ".join(rng.describe(h)).lower()
    assert not any(w in text for w in ("fraud", "fabricat", "fake", "поддел", "фальсиф", "обман"))
