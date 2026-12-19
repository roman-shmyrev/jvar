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


def test_table_of_contents_with_dot_leaders_is_not_a_heading(tmp_path):
    """A PDF saved from Word keeps the leaders of the contents: «Введение ........ 3» (18.12.2026)."""
    filler = "Расчёт выполнен по методике, приведённой в нормативном документе, для двух вариантов здания. " * 15
    paras = ["Содержание", "Введение ........................ 3", "1 Обзор литературы ............... 5",
             "ВВЕДЕНИЕ", filler, "1 ОБЗОР ЛИТЕРАТУРЫ", filler]
    w = teach.analyse(_work(tmp_path, paras), online=False)
    assert w["composition"]["headings"] == ["Содержание", "ВВЕДЕНИЕ", "1 ОБЗОР ЛИТЕРАТУРЫ"]
    assert [p["title"] for p in w["parts"]] == ["ВВЕДЕНИЕ", "1 ОБЗОР ЛИТЕРАТУРЫ"]


def test_title_over_two_lines_of_a_pdf():
    paras = ["Кафедра пищевой технологии", "Оценка пожарной безопасности производственного здания предприятия",
             "молочной промышленности", "Выполнил: студент"]
    assert teach.title_of(paras, "x") == "Оценка пожарной безопасности производственного здания предприятия молочной промышленности"


def test_pdf_blocks_carried_over_a_page_are_joined():
    from jvar_verify.extract import _continues
    long = "Расчёт выполнен по методике, приведённой в нормативном документе, " * 4
    assert _continues(long + "для двух", "вариантов здания и трёх сценариев пожара.", True)          # lower case
    assert _continues(long.strip(), "Расчёт выполнен по методике, приведённой в нормативном документе, для двух вариантов здания.", True)
    assert not _continues(long + "конец.", "Новый абзац начинается здесь и идёт дальше по странице.", True)
    assert not _continues(long.strip(), "ГЛАВА 2. МЕТОДЫ ОЦЕНКИ ПОЖАРНОГО РИСКА", True)           # a chapter at the top
    assert not _continues(long.strip(), "2 Методы оценки пожарного риска и результаты расчёта для здания", True)
    assert _continues("ГЛАВА 2. МЕТОДЫ ОЦЕНКИ ПОЖАРНОГО РИСКА И РЕЗУЛЬТАТЫ", "РАСЧЁТА ДЛЯ ЗДАНИЯ", False)
    assert not _continues("Введение ........ 3", "глава", False)


def test_heading_in_one_pdf_block_with_its_paragraph():
    """0.6.60: Word puts a heading and its paragraph in one PDF block; the reference list and the
    AI-use statement were not found in a PDF saved from Word (end-to-end editorial trial, 18.12.2026)."""
    from jvar_verify.extract import _split_block
    body, bold = ("Cambria", 11.0), ("Calibri-Bold", 13.0)
    assert _split_block([("Список литературы ", bold), ("Labuza TP, Riboh D (1982) Theory and ", body),
                         ("application of Arrhenius kinetics.", body)]) == [
        "Список литературы ", "Labuza TP, Riboh D (1982) Theory and  application of Arrhenius kinetics."]
    # a bold word or a formula inside a paragraph does not split it; a line without letters is glued
    assert len(_split_block([("Текст абзаца продолжается", body), ("12,5 ± 0,3", None), ("и дальше.", body)])) == 1
    assert len(_split_block([("Обычный текст", body), ("Cambria Math строка", ("CambriaMath", 11.0)),
                             ("конец абзаца.", body)])) == 1
    # one style only
    assert _split_block([("Одна строка", body)]) == ["Одна строка"]
