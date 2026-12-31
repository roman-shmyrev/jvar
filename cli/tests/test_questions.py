"""questions.py: questions for the talk with the student, tied to places in the work."""
from jvar_verify import questions as q, teach

WORK = """Хранение сушёных яблок

Введение

Сушёные яблоки представляют собой продукт с низкой активностью воды, который хранят в сухом помещении [1].

Методы

Навеску высушивали при температуре 105 °С до постоянной массы и взвешивали на весах три раза подряд.

Результаты

Влажность образцов после девяноста суток хранения составила 18,4 % и превысила исходное значение [2]. Содержание витамина C снизилось на 32 % за всё время хранения образцов в бумажной упаковке при комнатной температуре.

Выводы

Установлено, что бумажная упаковка не защищает сушёные яблоки от увлажнения при хранении дольше шестидесяти суток.

Список литературы

1. Иванов И. И. Сушка плодов. М.: Колос, 2010. 200 с.
2. Петров П. П. Хранение плодов. М.: Колос, 2012. 180 с.
"""


def _work(tmp_path):
    (tmp_path / "w.txt").write_text(WORK, encoding="utf-8")
    return teach.analyse(tmp_path / "w.txt", online=False)


def test_content_questions_quote_the_work(tmp_path):
    w = _work(tmp_path)
    by = {x["kind"]: x for x in w["questions"]}
    assert by["conclusion"]["quote"].startswith("Установлено, что бумажная упаковка")
    assert by["figure"]["quote"].startswith("Содержание витамина C")       # the other figure has a reference
    assert by["term"]["quote"].startswith("Сушёные яблоки представляют собой")
    assert by["source"]["ref"] == 1 and "Иванов" in by["source"]["quote"]
    assert all(x["group"] == "content" and x["en"] and x["why_ru"] for x in w["questions"])


def test_nothing_found_gives_no_finding_questions(tmp_path):
    assert q.findings(_work(tmp_path)) == []


def test_findings_are_limited_and_do_not_accuse():
    w = {"name": "a", "ai_signs": [{"kind": "doi_not_registered", "n": i, "quote": f"DOI {i}"} for i in range(5)]
         + [{"kind": "chat_marker", "quote": "текст", "bot": "ChatGPT", "paragraph": 3}],
         "word_file": {"fast": True, "words": 5000, "minutes": 3}, "lookalike": {"notable": True}, "numbers": [],
         "ai_style": {"applies": True, "share": 0.5, "flagged": [{"text": "абзац", "words": 60, "paragraph": 4}] * 3}}
    pairs = [{"a": "b", "b": "a", "passages": [{"words": 40, "a": "x", "b": "мой", "a_where": {}, "b_where": {"paragraph": 2}},
                                              {"words": 9, "a": "x", "b": "оборот", "a_where": {}, "b_where": {}}]}]
    files = [{"a": "a", "b": "b", "a_words": 50, "b_words": 50, "sessions": 2}]
    out = q.findings(w, pairs, files)
    assert len(out) == q.MAX_FINDINGS
    assert [x["kind"] for x in out[:4]] == ["same_file", "match", "doi_not_registered", "doi_not_registered"]
    assert out[1]["quote"] == "мой" and out[1]["paragraph"] == 2
    # the suspicion stays in `why`: the sheet given to the student does not carry it
    assert not any(s in x["ru"] + x["en"] for x in out for s in ("ИИ", "AI", "ChatGPT", "списа"))


def test_style_below_the_threshold_asks_nothing():
    w = {"name": "a", "ai_style": {"applies": True, "share": 0.05, "flagged": [{"text": "абзац", "words": 60, "paragraph": 4}]}}
    assert q.findings(w) == []
    w["ai_style"].update(share=0.5, flagged=[{"text": "Министерство науки. Курсовая работа. Выполнил студент", "words": 60, "paragraph": 0}])
    assert q.findings(w) == []          # a title page is not a passage to ask about


def test_words_broken_at_line_ends_are_joined_in_quotes():
    assert q._short("при тем- пературе, кисло- и щёлочестойкий") == "при температуре, кисло- и щёлочестойкий"
