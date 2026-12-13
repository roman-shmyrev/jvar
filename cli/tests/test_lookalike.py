"""Letters swapped for look-alikes and invisible characters (jvar_verify.lookalike)."""
from jvar_verify import aistyle, lookalike, similarity as sim

TEXT = ("Изотермы сорбции пищевых порошков обычно описывают уравнением GAB, которое связывает равновесную "
        "влажность продукта с активностью воды через три параметра модели и хорошо работает до активности воды 0,9.")
LATIN = TEXT.replace("о", "o").replace("р", "p")          # Latin o and p
GREEK = TEXT.replace("о", "ο")                       # Greek omicron
HIDDEN = " ".join(w[:2] + "​" + w[2:] if len(w) > 4 else w for w in TEXT.split())


def test_swapped_letters_are_counted_and_marked():
    r = lookalike.find([LATIN])
    assert r["notable"] and r["mixed_words"] >= 10
    assert r["mixed_examples"][0] == "Из[o]те[p]мы"
    assert lookalike.find([GREEK])["mixed_words"] >= 10


def test_latin_words_and_formulas_are_not_swaps():
    r = lookalike.find(["Значение pH и содержание CaCO3, модель GAB и метод ANOVA; Fe-содержащий препарат."])
    assert r["mixed_words"] == 0 and not r["notable"]


def test_a_typo_is_not_notable():
    r = lookalike.find(["Мы измерили влажнoсть образцов."])
    assert r["mixed_words"] == 1 and not r["notable"]


def test_invisible_characters_are_counted_and_soft_hyphens_ignored():
    assert lookalike.find([HIDDEN])["invisible"] >= 10
    assert lookalike.find(["пере­нос мас­сы"])["invisible"] == 0


def test_fold_restores_the_text():
    assert lookalike.fold(LATIN) == TEXT
    assert lookalike.fold(GREEK) == TEXT
    assert lookalike.fold(HIDDEN) == TEXT


def test_swaps_do_not_hide_copying_or_change_the_estimate():
    for edited in (LATIN, GREEK, HIDDEN):
        m = sim.compare(sim.prepare("a", [TEXT]), sim.prepare("b", [edited]))
        assert m.passages and m.share_a > 0.9
        assert abs(aistyle.score(edited) - aistyle.score(TEXT)) < 1e-9
