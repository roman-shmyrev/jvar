"""HTML verification report in the JVAR site style (self-contained by default)."""
from __future__ import annotations

import html
from pathlib import Path

import re

from .refcheck import asset_path

CSS_PATH = asset_path("jvar.css")

WORD = {"pass": ("Passed", "Пройдено"), "warn": ("Check by hand", "Проверить вручную"),
        "fail": ("Problem found", "Найдена проблема"), "info": ("For information", "Для сведения")}
LEVEL = {"found": ("Found automatically", "Найдено автоматически"), "checked": ("Checked automatically", "Проверено автоматически"),
         "manual": ("Requires manual check", "Требуется ручная проверка"), "human": ("Checked by a human", "Проверено человеком")}
TITLES = {
    "references": ("References: DOI lookup and checked fields", "Источники: поиск DOI и сверка проверяемых полей"),
    "citations": ("In-text citations match the reference list", "Ссылки в тексте совпадают со списком литературы"),
    "disclosure": ("Transparency and disclosure", "Прозрачность и раскрытие"),
    "structure": ("Manuscript structure", "Структура рукописи"),
    "reproducibility": ("Calculations reproduced and numbers traced", "Пересчёт расчётов и сверка чисел"),
    "rng": ("Attached data compared with random-number generators", "Приложенные данные, сверенные с генераторами случайных чисел"),
    "kinetics": ("Activation energy recalculated from the rate constants", "Энергия активации, пересчитанная по константам скорости"),
    "pvalues": ("p-values recalculated from the test statistics", "p-значения, пересчитанные по статистикам критериев"),
    "totals": ("Printed totals re-added from their components", "Итоги в таблицах, пересчитанные по составляющим"),
    "integrity": ("Hidden text, instructions to an AI reviewer and chatbot traces",
                  "Скрытый текст, инструкции для ИИ-рецензента и следы чат-бота"),
    "ai_review": ("AI first-pass review (advisory; the editor decides)", "Первичная ИИ-рецензия (рекомендательная; решает редактор)"),
}


def _L(en: str, ru: str) -> str:
    return f'<span lang="en">{en}</span><span lang="ru">{ru}</span>'


_RU = [
    (r'^(\d+) of (\d+) references confirmed by Crossref$', r'\1 из \2 источников подтверждены Crossref'),
    (r'^No reference list found$', 'Список литературы не найден'),
    (r"^Add a 'References' section\.$", 'Добавьте раздел «Список литературы».'),
    (r'^No DOI — web source, check manually \(URL given\)$', 'Нет DOI — веб-источник, проверьте вручную (ссылка указана)'),
    (r'^No DOI — cannot be verified automatically$', 'Нет DOI — автоматически проверить нельзя'),
    (r'^DOI (\S+) \(offline mode, not checked\)$', r'DOI \1 (офлайн-режим, не проверялся)'),
    (r'^DOI (\S+): Crossref unreachable, retry later$', r'DOI \1: Crossref недоступен, повторите позже'),
    (r'^DOI (\S+) does not exist in Crossref \(possible fabricated reference\)$', r'DOI \1 нет в Crossref (вероятно, выдуманный источник)'),
    (r'title differs \(Crossref: ', 'название не совпадает (в Crossref: '),
    (r'year differs \(Crossref: ', 'год не совпадает (в Crossref: '),
    (r'first author differs \(Crossref: ', 'первый автор не совпадает (в Crossref: '),
    (r'^Citations pointing to non-existent references$', 'Ссылки на несуществующие номера'),
    (r'^References never cited in the text$', 'Источники, на которые нет ссылок в тексте'),
    (r'^Numbering follows order of first citation$', 'Нумерация по порядку первого упоминания'),
    (r'^Citations without a matching reference \(author \+ year\)$', 'Ссылки в тексте без пары в списке (автор + год)'),
    (r'^Numeric style: (\d+) distinct references cited, (\d+) listed$', r'Числовой стиль: процитировано \1, в списке \2'),
    (r'^Author–year style: (\d+) of (\d+) references cited in the text$', r'Стиль «автор–год»: в тексте процитировано \1 из \2'),
    (r'^Skipped$', 'Пропущено'), (r'^none$', 'нет'), (r'^yes$', 'да'), (r'^out of order$', 'порядок нарушен'),
    (r'^AI-use statement$', 'Заявление об использовании ИИ'),
    (r'^No statement on the use of AI tools found \(JVAR requires one\)$', 'Заявление об использовании ИИ не найдено (в JVAR оно обязательно)'),
    (r'^found: ', 'найдено: '), (r'^found$', 'найдено'), (r'^not found$', 'не найдено'),
    (r'^Tools / models named$', 'Названы инструменты и модели'), (r'^no model named$', 'модель не названа'),
    (r'^no model named \(a generic term such as “AI” is not a name\)$', 'модель не названа (общее слово вроде «ИИ» — не название)'),
    (r'^Role of AI described$', 'Описана роль ИИ'), (r'^describe what the AI did$', 'опишите, что делал ИИ'),
    (r'^Human accountability stated$', 'Указана ответственность человека'),
    (r'^state that a human verified the content and is responsible$', 'укажите, что человек проверил содержание и отвечает за него'),
    (r'^Data availability statement$', 'Заявление о доступности данных'),
    (r'^Competing interests statement$', 'Заявление о конфликте интересов'),
    (r'^Funding statement$', 'Заявление о финансировании'),
    (r'^Calculations / code shared$', 'Расчёты и код приложены'), (r'^referenced$', 'есть ссылка'),
    (r'^no link to data or code$', 'нет ссылки на данные или код'),
    (r'^Section: Abstract$', 'Раздел: аннотация'), (r'^Section: Introduction$', 'Раздел: введение'),
    (r'^Section: Methods$', 'Раздел: методы'), (r'^Section: Results$', 'Раздел: результаты'),
    (r'^Section: Conclusions$', 'Раздел: заключение'), (r'^Section: References$', 'Раздел: список литературы'),
    (r'^present$', 'есть'), (r'^missing$', 'нет'),
    (r'^Abstract length$', 'Длина аннотации'), (r'^Length \(text \+ references\)$', 'Объём (текст + литература)'),
    (r'^(\d+) words \(limit (\d+)\)$', r'\1 слов (лимит \2)'), (r'^Keywords$', 'Ключевые слова'),
    (r'^(\d+) keywords$', r'\1 ключевых слов'), (r'^(\d+) words; (\d+) reference entries$', r'\1 слов; \2 записей в списке литературы'),
    (r'^No calculation files attached$', 'Файлы расчётов не приложены'),
    (r'^attach the workbook or scripts behind the results$', 'приложите таблицу или скрипты, по которым получены результаты'),
    (r'^nothing to reproduce$', 'нечего пересчитывать'),
    (r'^(.+): recalculation$', r'\1: пересчёт'),
    (r'^no engine available .*$', 'нет средства пересчёта (установите formulas или запустите на Windows с Excel); использованы сохранённые значения'),
    (r'^(.+): recalculated values differ from saved ones$', r'\1: пересчитанные значения не совпадают с сохранёнными'),
    (r'^(\d+) of (\d+) formula cells, e\.g\. ', r'\1 из \2 ячеек с формулами, например '),
    (r'^(.+): recalculated with (\w+)$', r'\1: пересчитано (\2)'),
    (r'^(\d+) formula cells, all match the saved values', r'\1 ячеек с формулами, все совпадают с сохранёнными'),
    (r'^Numbers in the results traced to the calculation files$', 'Числа из результатов найдены в файлах расчётов'),
    (r'^(\d+) of (\d+) \((\d+%)\); a match means .*$', r'\1 из \2 (\3); совпадение значит, что такое значение есть в файлах с той же точностью, но не доказывает, что это нужная ячейка'),
    (r'^Not found in the calculations: ', 'Нет в расчётах: '),
    (r'^may be a literature value, an input, or a typo — check$', 'это может быть значение из литературы, исходное данное или опечатка — проверьте'),
    (r'^(\d+) of (\d+) numbers traced$', r'найдено \1 из \2 чисел'),
    (r'^(.+): script not run$', r'\1: скрипт не запускался'),
    (r'^(.+): script run$', r'\1: скрипт запущен'),
    (r'^running submitted code needs --allow-code \(sandbox it\)$', 'для запуска кода нужен флаг --allow-code (запускайте в песочнице)'),
    (r'^Numbers in the results$', 'Числа в результатах'), (r'^no numbers found to trace$', 'чисел для сверки не найдено'),
    (r'^Major issue$', 'Серьёзное замечание'), (r'^Minor issue$', 'Мелкое замечание'),
    (r'^Question for the authors$', 'Вопрос к авторам'),
    (r'^Recommendation \(advisory\): ', 'Рекомендация (не решение): '),
    (r'^Not completed$', 'Не выполнено'),
    (r'^no API credentials .*$', 'нет доступа к API (задайте ANTHROPIC_API_KEY или выполните ant auth login)'),
    (r'^no valid API credentials .*$', 'нет действующего доступа к API'),
    (r'^Model declined to review$', 'Модель отказалась рецензировать'),
]


def _ru(s: str) -> str:
    import re as _re
    out = s
    for pat, rep in _RU:
        out = _re.sub(pat, rep, out)
    return out


def _B(s: str) -> str:
    """Bilingual span for a pipeline message (English source, Russian by pattern)."""
    e = html.escape
    return _L(e(s), e(_ru(s)))


def _stroke(status: str) -> str:
    """Status drawn as a stroke pattern (same grammar as the recorder), never colour alone."""
    if status == "differs":
        body = '<path d="M1 10 C9 10 11 4 15 4 S21 10 29 10" class="trace dashdot"/>'
    elif status == "fail":
        body = ('<path d="M1 9 H9" class="trace"/><path d="M21 9 H29" class="trace"/>'
                '<path d="M13 13 L9 3" class="break-mark"/><path d="M21 13 L17 3" class="break-mark"/>')
    elif status == "warn":
        body = '<path d="M1 10 C9 10 11 6 15 6 S21 10 29 10" class="trace dashed"/>'
    elif status == "info":
        body = '<path d="M1 9 H29" class="trace" style="opacity:.35"/>'
    else:
        body = '<path d="M1 10 C9 10 11 1 15 1 S21 10 29 10" class="trace"/>'
    return f'<svg viewBox="0 0 30 12" aria-hidden="true">{body}</svg>'


FIRST_MAX = 12


def _first_rows(res: dict) -> str:
    """"Start here": every problem found, program findings before the AI review's, then where else to look."""
    e = html.escape
    probs, hand = [], []
    for c in sorted(res["checks"], key=lambda c: c["key"] == "ai_review"):
        name = _L(*TITLES.get(c["key"], (c["title"], c["title"])))
        for it in sorted(c["items"], key=lambda i: i["label"] == "Major issue"):
            # the checklist repeats the issues in general terms: only the issues and recalculations are listed here
            if it["status"] == "fail" and (c["key"] != "ai_review" or it["label"].startswith(("Major", "Recalculated"))):
                label = _L(e(it["label"]), e(it["label_ru"])) if it.get("label_ru") else _B(it["label"])
                note = _L(e(_short(it["note"])), e(_short(it["note_ru"]))) if it.get("note_ru") else _B(_short(it["note"] or ""))
                probs.append(f'<li><a href="#{e(c["key"])}">{label}</a>' + (f": {note}" if it["note"] else "") + "</li>")
        n = sum(it["status"] == "warn" for it in c["items"])
        if n:
            hand.append(f'<li><a href="#{e(c["key"])}">{name}</a>: {n}</li>')
    if not probs and not hand:
        return ""
    out = [f'<h2 id="first">{_L("Start here", "С чего начать")}</h2>']
    if probs:
        out.append(f'<p>{_L(f"Problems found: {len(probs)}.", f"Найдено проблем: {len(probs)}.")}</p><ol>{"".join(probs[:FIRST_MAX])}</ol>')
        if len(probs) > FIRST_MAX:
            k = len(probs) - FIRST_MAX
            out.append(f'<p>{_L(f"{k} more in the sections below.", f"Ещё {k} — в разделах ниже.")}</p>')
    if hand:
        out.append(f'<p>{_L("To check by hand, by section:", "Проверить вручную, по разделам:")}</p><ul>{"".join(hand)}</ul>')
    return "\n".join(out)


def _short(s: str, n: int = 220) -> str:
    if len(s) <= n:
        return s
    return s[:n].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def render(res: dict, css_href: str | None = None) -> str:
    e = html.escape
    if css_href:
        style = f'<link rel="stylesheet" href="{e(css_href)}">'
    else:
        css = CSS_PATH.read_text(encoding="utf-8") if CSS_PATH.exists() else ""
        # a self-contained report has no font files next to it: drop @font-face so it makes no requests and uses system fonts
        css = re.sub(r"@font-face\s*\{[^}]*\}", "", css)
        style = f"<style>{css}</style>"
    overall = res["overall"]
    menu_btn = ('<button class="menu-btn" type="button" aria-expanded="false" aria-controls="site-nav" data-aria-en="Open menu" data-aria-ru="Открыть меню" data-aria-en-open="Close menu" data-aria-ru-open="Закрыть меню">' + _L("Journal sections", "Разделы журнала") + "</button>") if css_href else "<style>.channels{display:flex !important}</style>"
    sections = []
    rail = []
    for c in res["checks"]:
        en, ru = TITLES.get(c["key"], (c["title"], c["title"]))
        rows = []
        for it in c["items"]:
            err = it["status"] == "fail"
            label = _L(e(it["label"]), e(it["label_ru"])) if it.get("label_ru") else _B(it["label"])
            note = _L(e(it["note"]), e(it["note_ru"])) if it.get("note_ru") else _B(it["note"] or "")
            lvl = _L(*LEVEL[it["level"]]) if it.get("level") in LEVEL else "—"
            # Built outside the f-string: a backslash inside an f-string expression
            # is a syntax error before Python 3.12.
            note_html = (f'<span class="note{" err" if err else ""}">{note}</span>'
                         if it["note"] else "")
            rows.append(
                f"<tr><td><span class='verdict{' err' if err else ''}'>{_stroke(it['status'])}{_L(*WORD[it['status']])}</span></td>"
                f"<td class='lvl'>{lvl}</td><td class='ref'>{label}"
                f"{note_html}</td></tr>")
        cerr = c["status"] == "fail"
        summ = _L(e(c.get("summary") or ""), e(c["summary_ru"])) if c.get("summary_ru") else _B(c.get("summary") or "")
        sections.append(f"""
<h2 id="{e(c['key'])}">{_L(en, ru)}</h2>
<p class="verdict-line"><span class="verdict{' err' if cerr else ''}">{_stroke(c['status'])}{_L(*WORD[c['status']])}</span>
<span class="summary">{summ}</span></p>
<table class="int"><thead><tr><th>{_L('Result', 'Результат')}</th><th>{_L('Evidence level', 'Уровень')}</th><th>{_L('Item', 'Пункт')}</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>""")
        rail.append(f'<li><a href="#{e(c["key"])}">{_L(en, ru)}</a></li>')
    first = _first_rows(res)
    if first:
        sections.insert(0, first)
        rail.insert(0, f'<li><a href="#first">{_L("Start here", "С чего начать")}</a></li>')
    demo = "demo" in res.get("manuscript", "").lower()
    demo_note = (f'<div class="callout err"><p>{_L("DEMO: a synthetic manuscript with deliberately planted errors. It is not a real submission.", "ДЕМО: синтетическая рукопись с намеренно заложенными ошибками. Это не реальная подача.")}</p></div>'
                 if demo else "")
    return f"""<!doctype html>
<html lang="en" data-lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Verification report — {e(res.get('manuscript', ''))}</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' fill='%23f5f8f2'/%3E%3Cpath d='M2 25 L9 25 C12 25 13 6 16 6 S20 25 23 25 L30 25' fill='none' stroke='%231d3a8a' stroke-width='2.6'/%3E%3C/svg%3E">
{style}
<style>
.verdict-line {{ display:flex; flex-wrap:wrap; gap:6px 18px; align-items:center; }}
.verdict-line .verdict {{ font: 700 1.15rem var(--face-label); display:inline-flex; gap:8px; align-items:center; }}
.verdict-line .verdict svg {{ width: 34px; height: 14px; }}
.verdict-line .verdict.err {{ color: var(--err); }}
.verdict-line .summary {{ color: var(--ink-soft); }}
.overall {{ display:inline-flex; align-items:center; gap:8px; margin: 4px 0 16px; padding: 5px 12px; border:1px solid var(--line-strong, #ccc); border-radius:999px; font: 600 0.9rem/1.3 var(--face-label); }}
.overall::before {{ content:""; width:8px; height:8px; border-radius:50%; background: var(--accent, #2b50c8); }}
.overall.err {{ color: var(--err); }}
.overall.err::before {{ background: var(--err); }}
.meta {{ display:grid; grid-template-columns: 10rem minmax(0,1fr); border-top:1px solid var(--rule); max-width: var(--measure); }}
.meta > div {{ padding:7px 10px 7px 0; border-bottom:1px solid var(--grid-major); }}
.meta > div:nth-child(odd) {{ font: 600 1rem var(--face-label); }}
.meta > div {{ overflow-wrap: anywhere; }}
@media (max-width: 640px) {{ .chart-head {{ position: static; }} .meta {{ grid-template-columns: 1fr; }} .meta > div:nth-child(odd) {{ padding-bottom: 0; border-bottom: 0; }} }}
table.int td.lvl {{ font: 500 0.86rem var(--face-label); color: var(--ink-soft); width: 11rem; }}
table.int td.ref {{ overflow-wrap: anywhere; }}
</style>
</head>
<body>
<header class="chart-head">
  <a class="brand" href="index.html"><span class="brand-mark">JVAR</span><span class="brand-name">{_L('Verification report', 'Отчёт о проверке')}</span></a>
  {menu_btn}
  <nav class="channels" id="site-nav" aria-label="Journal sections"><a href="index.html">{_L('Journal home', 'Главная журнала')}</a><a href="verification.html">{_L('How verification works', 'Как устроена проверка')}</a></nav>
  <div class="lang" role="group" aria-label="Language"><button type="button" data-lang="en" aria-pressed="true">EN</button><button type="button" data-lang="ru" aria-pressed="false">RU</button></div>
</header>
<main class="doc">
  <aside class="doc-rail">
    <div class="overall{' err' if overall == 'fail' else ''}">{_L(*WORD[overall])}</div><ul>{''.join(rail)}</ul></aside>
  <article class="doc-body">
    <h1>{_L('Verification report', 'Отчёт о проверке')}</h1>
    {demo_note}
    <div class="meta">
      <div>{_L('Manuscript', 'Рукопись')}</div><div class="data">{e(res.get('manuscript', ''))}</div>
      <div>{_L('Title', 'Название')}</div><div>{e(res.get('title', ''))}</div>
      <div>{_L('Checked', 'Проверено')}</div><div class="data">{e(res.get('checked_at', ''))}</div>
      <div>{_L('Tool', 'Инструмент')}</div><div class="data">{e(res.get('tool', ''))}</div>
    </div>
    {''.join(sections)}
  </article>
</main>
<footer class="foot"><span>{_L('Generated automatically by jvar-verify. Items marked “Requires manual check” have not been checked by anyone yet. A metadata check does not confirm the scientific conclusions of a paper.', 'Сформировано автоматически jvar-verify. Пункты с отметкой «Требуется ручная проверка» пока никем не проверены. Проверка метаданных не подтверждает научные выводы статьи.')}</span></footer>
{'<script src="assets/jvar.js?v=0.3.6" defer></script>' if css_href else ''}<script>
(function(){{var r=document.documentElement;function a(l){{r.setAttribute('data-lang',l);r.setAttribute('lang',l);document.querySelectorAll('.lang button').forEach(function(b){{b.setAttribute('aria-pressed',String(b.dataset.lang===l))}})}}
var s=null;try{{s=localStorage.getItem('jvar-lang')}}catch(e){{}}a(s||((navigator.language||'en').toLowerCase().indexOf('ru')===0?'ru':'en'));
document.addEventListener('click',function(e){{var b=e.target.closest('.lang button');if(!b)return;try{{localStorage.setItem('jvar-lang',b.dataset.lang)}}catch(x){{}}a(b.dataset.lang)}});}})();
</script>
</body>
</html>
"""
