"""Matching passages between works (jvar_verify.similarity)."""
from jvar_verify import similarity as sim

BASE = ("Изотермы сорбции пищевых порошков обычно описывают уравнением GAB, которое связывает равновесную "
        "влажность продукта с активностью воды через три параметра модели и хорошо работает до активности воды 0,9.")
OTHER = ("Мы измерили кинетику сушки яблочных чипсов при трёх температурах воздуха и подобрали эмпирическую "
         "модель Пейджа, коэффициенты которой зависят от температуры по закону Аррениуса с энергией активации.")


def test_copied_paragraph_is_found_with_its_share():
    a = sim.prepare("a", [BASE, OTHER])
    b = sim.prepare("b", ["Введение к работе студента второго курса.", BASE])
    m = sim.compare(a, b)
    assert len(m.passages) == 1
    p = m.passages[0]
    assert sim.passage_text(a, p.a_start, p.a_end).startswith("Изотермы сорбции")
    assert sim.passage_text(b, p.b_start, p.b_end).startswith("Изотермы сорбции")
    assert 0.4 < m.share_a < 0.6 and m.share_b > 0.7


def test_case_punctuation_and_yo_do_not_hide_copying():
    edited = BASE.upper().replace(",", "").replace("е", "ё")
    m = sim.compare(sim.prepare("a", [BASE]), sim.prepare("b", [edited]))
    assert m.passages and m.share_a > 0.9


def test_unrelated_texts_match_nothing():
    assert not sim.compare(sim.prepare("a", [BASE]), sim.prepare("b", [OTHER])).passages


def test_short_common_phrase_is_not_reported():
    a = sim.prepare("a", ["В данной работе результаты исследования показали что метод работает хорошо всегда"])
    b = sim.prepare("b", ["Мы видим что в данной работе результаты исследования показали обратное и иное"])
    assert not sim.compare(a, b).passages


def test_quotation_is_left_out():
    quoted = "Как пишет Тиммерман, «" + BASE + "» (Timmermann 2003)."
    m = sim.compare(sim.prepare("a", [BASE]), sim.prepare("b", [quoted]))
    assert not m.passages


def test_assignment_text_given_as_common_is_left_out():
    works = [sim.prepare("a", [BASE, OTHER]), sim.prepare("b", [BASE, "Совсем другой текст второго студента о "
                                                                      "реологии теста и вязкости суспензий крахмала."])]
    assert sim.group(works)
    assert not sim.group(works, common=[sim.prepare("task", [BASE])])


def test_reference_list_is_not_compared():
    refs = ["Список литературы", "1. Timmermann EO. Multilayer sorption parameters: BET or GAB values? "
            "Colloids Surf A. 2003;220:235–260."]
    assert sim.body(["Введение", BASE] + refs) == [BASE]


def test_group_orders_pairs_and_checks_sources():
    w1 = sim.prepare("w1", [BASE, OTHER])
    w2 = sim.prepare("w2", [OTHER])
    src = sim.prepare("source", [BASE])
    ms = sim.group([w1, w2], sources=[src])
    assert [(m.a, m.b) for m in ms] == [("w1", "w2"), ("w1", "source")] or \
           [(m.a, m.b) for m in ms] == [("w1", "source"), ("w1", "w2")]
    assert all(m.passages for m in ms)


def test_passage_is_shown_as_printed():
    text = ("Изотермы сорбции пищевых порошков обычно описывают уравнением GAB, которое связывает равновесную "
            "влажность продукта с активностью воды в диапазоне от 0,1 до 0,9 [1].")
    a = sim.prepare("a", ["Введение «цитата из учебника тут» и дальше.", text])
    b = sim.prepare("b", [text])
    p = sim.compare(a, b).passages[0]
    assert sim.passage_text(a, p.a_start, p.a_end) == text


TEMPLATE = ("Федеральное государственное бюджетное образовательное учреждение высшего образования Санкт-Петербургский "
            "государственный технологический институт технический университет кафедра технологии пищевых производств")


def _student(i, extra=""):
    own = " ".join(f"слово{i}_{k}" for k in range(60))
    return sim.prepare(f"s{i}.docx", [TEMPLATE, own, extra] if extra else [TEMPLATE, own])


def test_template_shared_by_most_of_the_group_is_not_a_match():
    copied = ("Кинетику сушки плодов чаще всего описывают эмпирическими моделями Ньютона Пейджа и Хендерсона Пабиса "
              "коэффициенты которых зависят от температуры воздуха и толщины слоя")
    group = [_student(1, copied), _student(2, copied)] + [_student(i) for i in range(3, 6)]
    ms = sim.group(group)
    assert [(m.a, m.b) for m in ms] == [("s1.docx", "s2.docx")]
    assert "Федеральное" not in sim.passage_text(group[0], ms[0].passages[0].a_start, ms[0].passages[0].a_end)


def test_two_works_keep_their_title_pages():
    assert sim.template_shingles([_student(1), _student(2)]) == set()


def test_body_leaves_out_the_title_page_when_there_is_running_text():
    text = " ".join(["Текст введения о сорбции крахмала и воде."] * 30)
    paras = ["Министерство науки", "Курсовая работа о сорбции крахмала", "Содержание", "Введение 3", "Введение", text,
             "Список использованных источников", "1. Источник."]
    assert sim.body(paras) == [text]
    assert sim.body(["Министерство науки", "Короткий текст без заголовков."]) == ["Министерство науки", "Короткий текст без заголовков."]


SOURCE = ("Отмирание растительных органов и их деструкция обусловливают формирование периодически обновляющегося "
          "органического вещества обладающего относительно постоянной величиной запаса в лесных экосистемах умеренного "
          "пояса где скорость разложения опада определяется температурой влажностью и составом почвенной биоты")
EDITED = ("Отмирание растительных органов и их интенсивная деструкция обуславливают формирование периодически "
          "обновляемого органического вещества которое обладает относительно постоянной величиной запасов в лесных "
          "экосистемах умеренного пояса где скорость разложения опада зависит от температуры влажности и состава почвенной биоты")


def test_an_edited_copy_is_found_and_marked():
    a = sim.prepare("a", [" ".join(f"своё{k}" for k in range(40)), EDITED])
    b = sim.prepare("b", [SOURCE, " ".join(f"другое{k}" for k in range(40))])
    m = sim.compare(a, b)
    assert len(m.passages) == 1 and not m.passages[0].exact and m.passages[0].words >= 30
    assert sim.passage_text(a, m.passages[0].a_start, m.passages[0].a_end).startswith("Отмирание")
    exact = sim.compare(a, sim.prepare("c", [SOURCE.split(" где ")[0], " ".join(f"другое{k}" for k in range(40))]))
    assert all(p.words < 40 for p in exact.passages)


def test_short_lines_of_a_title_page_do_not_add_up():
    lines = ["Министерство науки и высшего образования", "Российской Федерации федеральное учреждение",
             "Санкт Петербургский технологический институт", "кафедра технологии пищевых производств"]
    a = sim.prepare("a", lines + [" ".join(f"своё{k}" for k in range(60))])
    b = sim.prepare("b", lines + [" ".join(f"другое{k}" for k in range(60))])
    assert not sim.compare(a, b).passages
