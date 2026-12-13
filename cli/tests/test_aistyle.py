"""Style estimate (jvar_verify.aistyle): a labelled estimate with its error rates, Russian text only."""
from jvar_verify import aistyle, teach

# Written for this test, plainly, with numbers and short sentences: the kind of human abstract the model saw.
HUMAN = ("Исследовали сушку яблочных чипсов при 60, 70 и 80 °C. Толщина ломтиков 3 мм. Влажность измеряли "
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
    e = aistyle.estimate([HUMAN])
    assert e["applies"] and 0.0 <= e["share"] <= 1.0
    assert e["pieces"] >= 1 and e["flagged_pieces"] == len(e["flagged"])
    assert set(e["errors"]) >= {"false_alarm_abstracts", "caught_claude_texts"}


def test_pieces_cover_the_text_without_a_tiny_tail():
    words = ["слово"] * 450
    ps = aistyle.pieces([" ".join(words)])
    assert sum(len(p.split()) for p in ps) == 450
    assert all(len(p.split()) >= aistyle.MIN_WORDS for p in ps)


def test_score_is_deterministic_and_bounded():
    s = aistyle.score(HUMAN)
    assert 0.0 <= s <= 1.0 and s == aistyle.score(HUMAN)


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
