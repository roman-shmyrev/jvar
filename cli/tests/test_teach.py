"""Conclusions for teachers (jvar_verify.teach): composition, signs with quotes, matching passages."""
import docx

from jvar_verify import teach

SHARED = ("Изотермы сорбции пищевых порошков обычно описывают уравнением GAB, которое связывает равновесную влажность "
          "продукта с активностью воды через три параметра и хорошо работает в диапазоне активности воды до 0,9 [1].")
REF = ("1. Timmermann E. O. Multilayer sorption parameters: BET or GAB values? // Colloids and Surfaces A. 2003. "
       "Vol. 220. P. 235–260. DOI: 10.1016/S0927-7757(03)00059-1")


def _work(path, intro, extra=()):
    d = docx.Document()
    for p in ("Министерство науки и высшего образования Российской Федерации", "Курсовая работа",
              "Описание изотерм сорбции крахмала моделью GAB", "Выполнил студент группы 241"):
        d.add_paragraph(p)
    d.add_heading("Содержание", 1)
    d.add_paragraph("Введение 3")
    d.add_paragraph("Глава 1. Обзор литературы 4")
    d.add_heading("Введение", 1)
    for p in intro:
        d.add_paragraph(p)
    d.add_heading("Глава 1. Обзор литературы", 1)
    d.add_paragraph(SHARED)
    d.add_paragraph("Таблица 1 – Параметры модели")
    d.add_paragraph("Рисунок 1 – Изотерма сорбции")
    for p in extra:
        d.add_paragraph(p)
    d.add_heading("Заключение", 1)
    d.add_paragraph("Модель описывает данные.")
    d.add_heading("Список использованных источников", 1)
    d.add_paragraph(REF)
    d.save(path)
    return path


def test_composition_of_a_student_work(tmp_path):
    w = teach.analyse(_work(tmp_path / "a.docx", ["Цель работы – подобрать параметры модели [1]."]), online=False)
    c = w["composition"]
    assert w["title"] == "Описание изотерм сорбции крахмала моделью GAB"
    assert c["headings"] == ["Содержание", "Введение", "Глава 1. Обзор литературы", "Заключение",
                             "Список использованных источников"]
    assert c["has"]["introduction"] and c["has"]["conclusion"] and c["has"]["references"]
    assert (c["tables"], c["figures"], c["references"], c["references_with_doi"]) == (1, 1, 1, 1)
    assert c["years"] == {"min": 2003, "max": 2003, "median": 2003}
    assert w["ai_signs"] == [] and not w["ai_use"]["found"]


def test_chatbot_traces_are_signs_with_quotes(tmp_path):
    w = teach.analyse(_work(tmp_path / "b.docx", ["Конечно! Вот переработанный вариант введения для курсовой."],
                            ["Данные: https://www.fao.org/statistics?utm_source=chatgpt.com"]), online=False)
    assert [s["kind"] for s in w["ai_signs"]] == ["chatbot_reply", "chat_marker"]
    assert "Конечно! Вот" in w["ai_signs"][0]["quote"]


def test_ai_use_statement_is_reported(tmp_path):
    w = teach.analyse(_work(tmp_path / "c.docx", ["Цель работы [1]."], [
        "Использование ИИ. Для правки текста использовался ChatGPT (OpenAI, GPT-4o); все числа автор проверил сам."]),
        online=False)
    assert w["ai_use"]["found"]


def test_copied_paragraph_between_works_and_shared_template(tmp_path):
    a = teach.analyse(_work(tmp_path / "a.docx", ["Цель работы – подобрать параметры модели GAB для порошка [1]."]),
                      online=False)
    b = teach.analyse(_work(tmp_path / "b.docx", ["Работа посвящена кинетике сушки яблочных чипсов [1]."]),
                      online=False)
    ms = teach.compare([a, b])
    assert len(ms) == 1 and ms[0]["passages"][0]["a"].startswith("Изотермы сорбции")
    assert not teach.compare([a, b], common=[[SHARED]])
    assert "_paragraphs" not in teach.public(a)


def test_reference_signs_from_the_registry_run():
    run = {"records": [
        {"raw": "Kumar R. Sorption... DOI: 10.1016/j.foodchem.2021.999999", "doi": "10.1016/j.foodchem.2021.999999",
         "category": "manual", "headline": {"code": "not_in_doi_system"}, "fields": {}},
        {"raw": "Smith J. Neural network models... DOI: 10.1038/nature14539", "doi": "10.1038/nature14539",
         "category": "mismatch", "headline": {"code": "fields_differ"},
         "fields": {"title": {"status": "differs", "registry": "Deep learning"}, "author": {"status": "differs"},
                    "year": {"status": "differs"}}},
        {"raw": "Timmermann E. O. ...", "doi": "10.1016/S0927-7757(03)00059-1", "category": "match",
         "headline": {"code": "checked_fields_match"}, "fields": {}},
    ]}
    signs = teach._ref_signs(run)
    assert [(s["kind"], s["n"]) for s in signs] == [("doi_not_registered", 1), ("doi_other_work", 2)]
    assert signs[1]["registry_title"] == "Deep learning"


def test_site_bundle_is_current():
    """site/assets/py/jvar_verify.zip (the teachers' page) holds the same package: python tools/build_teach_bundle.py"""
    import zipfile
    from pathlib import Path

    import pytest

    pkg = Path(teach.__file__).parent
    zp = pkg.parents[1] / "site" / "assets" / "py" / "jvar_verify.zip"
    if not zp.exists():
        pytest.skip("not in the working copy")
    with zipfile.ZipFile(zp) as z:
        packed = {n: z.read(n) for n in z.namelist()}
    here = {str(p.relative_to(pkg.parent)).replace("\\", "/"): p.read_bytes()
            for p in pkg.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    assert packed == here, "run: python tools/build_teach_bundle.py"


def test_heading_in_the_line_of_its_text():
    """"Аннотация. В работе ..." is one paragraph in most journal PDFs; the check stopped with an error on them."""
    text = "В работе представлены результаты изучения состава. " * 40
    pars = ["Название статьи", "Аннотация. " + text.strip(), "Введение", ("Растительное сырьё содержит много калия. " * 40).strip()]
    body, idx = teach.body_index(pars)
    assert len(body) == len(idx) and all(pars[i].endswith(b) for b, i in zip(body, idx))
