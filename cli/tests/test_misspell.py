"""Words spelled two ways in one work (misspell.py) and the chapters of a work in the teachers' check (teach.py)."""
from docx import Document

from jvar_verify import misspell, teach

TEXT = [
    "В пустом вестебюле он сел и достал карандаш. Ничего не случилось.",
    "Он прошёл через вестибюль, потом через второй вестибюль. Из оранжиреи выносили кадки.",
    "Старик кивнул на оранжерею, где стояла новая оранжерея. Он достал карандашь, потом карандаш.",
]


def test_the_same_word_spelled_two_ways():
    r = misspell.find(TEXT)
    got = {(p["written"], p["right"]) for p in r["pairs"]}
    assert ("вестебюле", "вестибюль") in got and ("карандашь", "карандаш") in got
    assert any(w == "оранжиреи" for w, _ in got)
    assert r["count"] == 3 and not r["notable"]          # six are needed before it is pointed out
    assert next(p for p in r["pairs"] if p["written"] == "вестебюле")["paragraph"] == 0


def test_grammar_is_not_a_misspelling():
    """Vowels that change with the grammar, at the end or before -ся, and two different short words."""
    text = ["Свойства вещества и свойство смеси. Выполнять расчёт и выполнить расчёт. Относится к первому, относятся ко второму.",
            "Данных нет, донных отложений нет. Являющиеся частью и являющееся частью. Распределились и распределялись."]
    assert misspell.find(text)["pairs"] == []


def test_enough_pairs_are_pointed_out():
    right = "оранжерея лаборатория температура концентрация экстракция фильтрация"
    wrong = "оранжирея лабаратория темпиратура концинтрация экстрокция фильтроция"
    r = misspell.find([right + ". " + right + ".", wrong + "."])
    assert r["count"] == 6 and r["notable"]


def _work(tmp_path, paragraphs):
    d = Document()
    for p in paragraphs:
        d.add_paragraph(p)
    f = tmp_path / "w.docx"
    d.save(f)
    return f


def test_chapters_and_where_quotes_stand(tmp_path):
    filler = ("Полученные значения сопоставлены с данными других авторов, расхождение не превышает погрешности "
              "измерения, что подтверждает выбранный подход к расчёту и подготовке образцов. ") * 8
    paras = ["Министерство образования", "Содержание", "Введение 3", "1 Обзор литературы 5", "Заключение 20",
             "Введение", filler, "1 Обзор литературы", "1.1 Общие сведения", filler, filler,
             "Как языковая модель, я не могу проверить эти данные.", "Заключение", filler,
             "Список литературы", "1. Иванов И. И. Книга. М., 2010."]
    w = teach.analyse(_work(tmp_path, paras), online=False)
    assert [p["title"] for p in w["parts"]] == ["Введение", "1 Обзор литературы", "Заключение"]
    sign = next(s for s in w["ai_signs"] if s["kind"] == "chatbot_reply")
    assert sign["part"] == "1 Обзор литературы" and sign["n"] == 3 and sign["paragraph"] == 11
    st = w["ai_style"]
    assert st["applies"] and [b["title"] for b in st["by_part"]] == ["Введение", "1 Обзор литературы", "Заключение"]
    assert "per_paragraph" not in st and "misspell" in w
