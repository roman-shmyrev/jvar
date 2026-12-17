"""Style estimate (jvar_verify.aistyle): a labelled estimate with its error rates, Russian text only."""
from jvar_verify import aistyle, teach

# Plain text with numbers, made up for this test by an AI: says nothing about human writing.
SAMPLE = ("Исследовали сушку яблочных чипсов при 60, 70 и 80 °C. Толщина ломтиков 3 мм. Влажность измеряли "
         "каждые 15 мин до постоянной массы. При 80 °C продолжительность сушки составила 140 мин, при 60 °C — 260 мин. "
         "Кривые описаны моделью Пейджа (R2 = 0,991–0,997). Эффективный коэффициент диффузии влаги вырос "
         "с 2,1·10-10 до 4,6·10-10 м2/с. Энергия активации 34,2 кДж/моль. Цвет оценивали по L*a*b*; при 80 °C "
         "потемнение заметнее (ΔE = 9,4). Рекомендуемый режим — 70 °C, 3 мм. ") * 3


def test_short_and_foreign_text_is_not_estimated():
    assert aistyle.estimate(["Короткий текст."])["applies"] is False
    assert aistyle.estimate(["short"])["reason"] == "short"
    en = ["This is a long English paragraph about drying apple chips at several temperatures. " * 20]
    assert aistyle.estimate(en)["reason"] == "language"


def test_estimate_is_a_share_with_pieces_and_errors():
    e = aistyle.estimate([SAMPLE])
    assert e["applies"] and 0.0 <= e["share"] <= 1.0
    assert e["flagged_pieces"] == len(e["flagged"]) and e["flagged_words"] == sum(f["words"] for f in e["flagged"])
    assert e["range"][0] <= e["share"] <= e["range"][1]
    assert set(e["errors"]) >= {"human_words_marked", "mixed_error_points"}


def test_windows_cover_every_word_and_are_never_short():
    for n in (120, 150, 151, 199, 450, 1003):
        ws = aistyle.windows(n)
        assert set().union(*(range(a, b) for a, b in ws)) == set(range(n))
        assert all(b - a == min(n, aistyle.WINDOW) for a, b in ws)


# Written by Claude for this test: the ordinary prose of a chat assistant about the same subject.
AI = ("Сушка представляет собой один из наиболее распространённых способов переработки плодового сырья, поскольку она "
      "позволяет существенно увеличить срок хранения продукции и сократить расходы на её транспортировку. Вместе с тем "
      "качество готовых чипсов во многом определяется температурой процесса: при повышении температуры влага удаляется "
      "быстрее, однако одновременно усиливается потемнение поверхности и теряются термолабильные вещества. Полученные "
      "данные свидетельствуют о том, что умеренный режим обеспечивает разумный компромисс между продолжительностью "
      "обработки и сохранностью цвета. Кроме того, толщина ломтика оказывает заметное влияние на скорость влагоотдачи, "
      "и этот фактор следует учитывать при выборе оборудования. Таким образом, сочетание подходящей температуры и "
      "толщины позволяет получить продукт со стабильными свойствами, а дальнейшие исследования целесообразно направить "
      "на оценку изменений при хранении и на поиск упаковки, которая защитит чипсы от увлажнения и окисления.")


def test_ordinary_chatbot_prose_is_marked():
    """Human writing is measured on real theses in detector/measure.py; none may be copied into this public test."""
    assert aistyle.score(AI) > 0.5


def test_score_is_deterministic_and_bounded():
    s = aistyle.score(SAMPLE)
    assert 0.0 <= s <= 1.0 and s == aistyle.score(SAMPLE)


def test_chat_service_named_only_when_the_marker_says_so():
    assert teach.bot("https://example.org/?utm_source=chatgpt.com") == "ChatGPT"
    assert teach.bot(":contentReference[oaicite:0]{index=0}") == "ChatGPT"
    assert teach.bot("utm_source=perplexity") == "Perplexity"
    assert teach.bot("Надеюсь, это поможет!") is None


def test_shares_count_overlapping_matches_once():
    pairs = [{"a": "x", "b": "y", "a_words": 100, "b_words": 50, "a_spans": [[0, 20]], "b_spans": [[0, 20]]},
             {"a": "x", "b": "z", "a_words": 100, "b_words": 80, "a_spans": [[10, 30]], "b_spans": [[5, 25]]}]
    sh = teach.shares(pairs)
    assert sh["x"] == 0.3 and sh["y"] == 0.4 and sh["z"] == 0.25
