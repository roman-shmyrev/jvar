"""Traces of a chat assistant left in a text (jvar_verify.aisigns). Signs only, never a score."""
import pytest

from jvar_verify import aisigns


@pytest.mark.parametrize("text,kind", [
    ("Certainly! Here is a revised version of the introduction that is more concise.", "chatbot_reply"),
    ("As an AI language model, I cannot verify the exact values reported in 2019.", "chatbot_reply"),
    ("I hope this helps with your thesis on dough rheology.", "chatbot_reply"),
    ("Конечно! Вот переработанный вариант раздела «Методы».", "chatbot_reply"),
    ("Как языковая модель, я не могу проверить эти данные.", "chatbot_reply"),
    ("Надеюсь, это поможет в работе над курсовой.", "chatbot_reply"),
    ("На момент моего обучения таких данных не было.", "chatbot_reply"),
    ("See https://www.fao.org/statistics?utm_source=chatgpt.com for the data.", "chat_marker"),
    ("Wheat yields rose by 3 % in 2020 :contentReference[oaicite:2]{index=2}.", "chat_marker"),
    ("Урожайность выросла на 3 % 【4†source】.", "chat_marker"),
    ("The price index rose citeturn0search3 in 2021.", "chat_marker"),
    ("As shown by [Insert reference], the model is valid.", "placeholder"),
    ("Автор: [Ваше имя], группа 241.", "placeholder"),
    ("Согласно [вставьте источник], метод точен.", "placeholder"),
    ("**Results** The model fitted the data well.", "markdown"),
    ("### Методы", "markdown"),
])
def test_sign_is_found(text, kind):
    found = aisigns.find([text])
    assert [s.kind for s in found] == [kind]
    assert found[0].paragraph == 0 and found[0].quote


@pytest.mark.parametrize("text", [
    "The GAB model describes the sorption of starch powders well (Timmermann 2003).",
    "Language models such as ChatGPT (OpenAI, GPT-4o) were used to edit the English; the author checked every number.",
    "Here we report the kinetics of drying at three temperatures.",
    "Of course, the model has limits above aw = 0.9.",
    "Source: FAO statistics [Source: FAO 2020].",
    "Конечно, модель не учитывает усадку образца.",
    "Как и в работе [12], энергия активации составила 35 кДж/моль.",
    "В табл. 2 приведены значения; см. [1, 3–5].",
    "We thank the reviewers; let us note that the fit is descriptive.",
    "Ассистент кафедры провёл измерения.",
])
def test_ordinary_scientific_text_has_no_sign(text):
    assert aisigns.find([text]) == []


def test_one_sign_per_kind_and_paragraph_with_place():
    found = aisigns.find(["Обычный абзац.", "Конечно! Вот текст. Надеюсь, это поможет."])
    assert [(s.kind, s.paragraph) for s in found] == [("chatbot_reply", 1)]


def test_ai_named_as_a_tool_is_not_a_chatbot_speaking():
    ok = ["Новые цифровые инструменты, такие как искусственный интеллект, машинное обучение, помогают технологу.",
          "Технологии, как ИИ, меняют производство.", "Рассмотрим систему как языковая модель и как классификатор."]
    bad = ["Как языковая модель, я не имею доступа к базам.", "Текст готов. Как искусственный интеллект, я не могу проверить источники.",
           "Я, как языковая модель, не могу это подтвердить."]
    assert not [p for p in ok if aisigns.find([p])]
    assert all(aisigns.find([p]) for p in bad)
