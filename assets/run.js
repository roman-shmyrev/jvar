// The recorder: editor, run, summary, chart, result rows with full evidence, exports.
// Status logic lives in refcheck.js; this file only renders. User and registry text is always set via textContent.
(function () {
  "use strict";
  var C = window.JVARCheck, I = window.JVAR_I18N, DEMO = window.JVAR_DEMO;
  var $ = function (id) { return document.getElementById(id); };
  var svg = $("trace"), body = $("int-body"), input = $("refs"), key = $("run-key");
  if (!svg || !C || !I) return;
  var SVGNS = "http://www.w3.org/2000/svg";
  var CATS = ["match", "mismatch", "manual", "incomplete", "lookup"];

  var T = {
    en: {
      count: function (n, m, d) { return "References recognised: " + n + ". Unique DOIs: " + m + "." + (d ? " Repeated DOIs: " + d + "." : ""); },
      joined: function (k) { return " Lines joined into one reference: " + k + ". Check the split."; },
      countEmpty: "No references recognised yet.",
      split: { blank: "References are separated by blank lines; lines inside a block are joined.",
               numbered: "A new reference starts at each number (1., [1], 1)); unnumbered lines continue the previous one.",
               lines: "One reference per line. A line that starts in lower case, with a link or a DOI, or follows a broken link, is joined to the previous one." },
      noDoi: "no DOI", badDoi: "DOI not recognised",
      empty: "The list is empty. Paste at least one reference, one per line. Nothing was sent.",
      checking: function (i, n) { return "Checking " + i + " of " + n + "…"; },
      done: function (n, inc) { return "Done: " + n + " references processed." + (inc ? " Registry check not completed for " + inc + "; you can retry them." : ""); },
      run: "Check sources", running: "Checking…",
      demoRun: function (d) { return "DEMO · synthetic list with planted errors · registry responses recorded " + d; },
      yourRun: function (n) { return "YOUR RUN · " + n + " references"; },
      all: "All", extraUnique: "Unique DOIs", extraDup: "Repeated DOIs", extraRetracted: "Retracted, withdrawn or with an expression of concern", extraPartial: "Matched, but not every field could be compared",
      chartLabel: function (s) { return "Chart, one mark per reference: " + s; },
      legend: { match: "checked fields match", mismatch: "discrepancy", manual: "manual check", notfound: "not found in Crossref or the DOI system",
                incomplete: "registry check not completed", lookup: "metadata only" },
      peakMismatch: "discrepancy", peakNotFound: "not in DOI system",
      showFull: "Show in full", collapse: "Collapse", compare: "Compare fields", hideCompare: "Hide fields", openDoi: "Open DOI",
      copy: "Copy reference", copied: "Copied", copyFail: "Copy failed: select the text manually", retry: "Retry",
      cmpHead: ["Field", "In your reference", "Recognised", "In the registry", "Status", "Explanation"],
      queries: "Requests", rules: "Comparison rules",
      exportDemo: "The report is built from your own run. The demo is not downloadable.",
      exportRunning: "The report becomes available when the run finishes.",
      exportReady: function (t) { return "Report of the run finished " + t + "."; },
      wideOn: "Expand the field", wideOff: "Collapse the field",
      draftSaved: function (t) { return "Draft saved on this device (" + t + "). It stays only in this browser."; },
      draftRestored: function (t) { return "Restored a draft saved " + t + ". It is kept only in this browser."; },
      draftDeleted: "Local draft deleted.", draftNone: "Drafts are not saved unless you choose to.",
      draftBlocked: "This browser does not allow saving data on this device.",
      leave: "There is an unsaved reference list. Leave the page?",
      pending: "Waiting for check", copySum: "Copy summary",
      reportTitle: "JVAR reference check report", generated: "Generated", tool: "Tool", started: "Started", finished: "Finished",
      sources: "Data sources", scope: "Scope", scopeText: "Compared fields: title, first author, year. Not compared: co-authors, journal, volume, pages. The content of the works was not assessed. A metadata check does not confirm the scientific conclusions of a paper.",
      input: "Input list (full text)", summaryH: "Summary", recordsH: "References", thresholds: "Thresholds",
      registryRecord: "Registry record", notCheckedRow: "outside the comparison"
    },
    ru: {
      count: function (n, m, d) { return "Распознано записей: " + n + ". Уникальных DOI: " + m + "." + (d ? " Повторов DOI: " + d + "." : ""); },
      joined: function (k) { return " Объединено строк в записи: " + k + ". Проверьте разбиение."; },
      countEmpty: "Записи пока не распознаны.",
      split: { blank: "Записи разделены пустыми строками; строки внутри блока объединяются.",
               numbered: "Новая запись начинается с номера (1., [1], 1)); строки без номера продолжают предыдущую.",
               lines: "Одна запись на строку. Строка, которая начинается со строчной буквы, со ссылки или DOI либо продолжает разорванную ссылку, присоединяется к предыдущей." },
      noDoi: "без DOI", badDoi: "DOI не распознан",
      empty: "Список пуст. Вставьте хотя бы один источник, по одному на строку. Запросы не отправлялись.",
      checking: function (i, n) { return "Проверяю " + i + " из " + n + "…"; },
      done: function (n, inc) { return "Готово: обработано записей " + n + "." + (inc ? " Не завершена проверка реестра: " + inc + "; их можно повторить." : ""); },
      run: "Проверить источники", running: "Идёт проверка…",
      demoRun: function (d) { return "ДЕМО · синтетический список с заложенными ошибками · ответы реестров записаны " + d; },
      yourRun: function (n) { return "ВАШ ЗАПУСК · записей: " + n; },
      all: "Все", extraUnique: "Уникальных DOI", extraDup: "Повторов DOI", extraRetracted: "Отозванных, снятых или с выражением обеспокоенности", extraPartial: "Совпали, но не все поля удалось сравнить",
      chartLabel: function (s) { return "График, один знак на запись: " + s; },
      legend: { match: "проверяемые поля совпали", mismatch: "расхождение", manual: "ручная проверка", notfound: "не найден ни в Crossref, ни в системе DOI",
                incomplete: "проверка реестра не завершена", lookup: "только метаданные" },
      peakMismatch: "расхождение", peakNotFound: "нет в системе DOI",
      showFull: "Показать полностью", collapse: "Свернуть", compare: "Сравнить поля", hideCompare: "Скрыть поля", openDoi: "Открыть DOI",
      copy: "Скопировать запись", copied: "Скопировано", copyFail: "Не удалось скопировать: выделите текст вручную", retry: "Повторить",
      cmpHead: ["Поле", "В вашей записи", "Распознано", "В реестре", "Статус", "Пояснение"],
      queries: "Запросы", rules: "Правила сравнения",
      exportDemo: "Отчёт формируется по вашему запуску. Демо-пример не скачивается.",
      exportRunning: "Отчёт станет доступен после завершения проверки.",
      exportReady: function (t) { return "Отчёт о запуске, завершённом " + t + "."; },
      wideOn: "Развернуть поле", wideOff: "Свернуть поле",
      draftSaved: function (t) { return "Черновик сохранён на этом устройстве (" + t + "). Он хранится только в этом браузере."; },
      draftRestored: function (t) { return "Восстановлен черновик от " + t + ". Он хранится только в этом браузере."; },
      draftDeleted: "Локальный черновик удалён.", draftNone: "Черновик не сохраняется, пока вы не выберете это сами.",
      draftBlocked: "Браузер не разрешает сохранять данные на этом устройстве.",
      leave: "Есть несохранённый список источников. Уйти со страницы?",
      pending: "Ожидает проверки", copySum: "Скопировать сводку",
      reportTitle: "Отчёт JVAR о проверке источников", generated: "Сформирован", tool: "Инструмент", started: "Начало", finished: "Окончание",
      sources: "Источники данных", scope: "Границы проверки", scopeText: "Сравниваемые поля: название, первый автор, год. Не сравнивались: соавторы, журнал, том, страницы. Содержание работ не оценивалось. Проверка метаданных не подтверждает научные выводы статьи.",
      input: "Исходный список (полностью)", summaryH: "Сводка", recordsH: "Записи", thresholds: "Пороги",
      registryRecord: "Запись реестра", notCheckedRow: "не входит в сверку"
    }
  };
  function lang() { return window.JVAR_LANG ? window.JVAR_LANG() : "en"; }
  function t(k) { return (T[lang()] || T.en)[k]; }
  function L() { return I[lang()] || I.en; }
  function msg(m) { return C.renderMessage(m, lang(), I); }
  function fmt(iso) {
    if (!iso) return "";
    var d = new Date(iso);
    return isNaN(d) ? iso : d.toLocaleString(lang() === "ru" ? "ru-RU" : "en-GB", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
  }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

  // ---------------------------------------------------------------- state
  var token = 0;
  var S = { mode: "demo", records: [], split: null, startedAt: null, finishedAt: null, inputAtRun: null, cache: {}, running: false, filter: "all" };

  function catOf(r) { return r.category || "pending"; }
  function isNotFound(r) { return r.category === "manual" && r.registry && r.registry.outcome === "not_found"; }

  // ---------------------------------------------------------------- editor
  var prepTimer = null;
  function onEdit() {
    clearTimeout(prepTimer);
    prepTimer = setTimeout(updateEditor, 120);
    $("stale").hidden = !(S.mode === "run" && S.inputAtRun !== null && input.value !== S.inputAtRun);
  }
  function updateEditor() {
    var p = C.prepare(input.value || ""), recs = p.records;
    var dois = {}, dup = 0;
    recs.forEach(function (r) { if (r.doiKey) dois[r.doiKey] = 1; if (r.dupOf) dup++; });
    var c = $("ref-count");
    c.textContent = recs.length ? t("count")(recs.length, Object.keys(dois).length, dup) + (p.split.joined ? t("joined")(p.split.joined) : "") : t("countEmpty");
    c.classList.toggle("warn", !!p.split.joined);
    $("split-rule").textContent = t("split")[p.split.mode];
    var ol = $("split-list"); ol.textContent = "";
    recs.forEach(function (r) {
      var li = el("li"); li.appendChild(el("span", "sp-raw", r.raw));
      li.appendChild(el("span", "sp-doi" + (r.dupOf ? " warn" : ""), r.doi ? "DOI " + r.doi + (r.dupOf ? " · " + msg({ code: "dup", params: { n: r.dupOf } }) : "")
                                                                 : (r.doiFormat === "invalid" ? t("badDoi") : t("noDoi"))));
      ol.appendChild(li);
    });
  }

  // drafts: only on explicit request
  var DRAFT = "jvar-draft", saved = null;
  function readDraft() { try { var s = localStorage.getItem(DRAFT); return s ? JSON.parse(s) : null; } catch (e) { return null; } }
  function draftUi(textKey, at) {
    var st = $("draft-state");
    st.textContent = typeof textKey === "function" ? textKey(fmt(at)) : textKey;
    $("draft-del").hidden = !saved;
  }
  $("draft-save").addEventListener("click", function () {
    try {
      var d = { text: input.value, at: new Date().toISOString() };
      localStorage.setItem(DRAFT, JSON.stringify(d)); saved = d; draftUi(t("draftSaved"), d.at);
    } catch (e) { draftUi(t("draftBlocked")); }
  });
  $("draft-del").addEventListener("click", function () {
    try { localStorage.removeItem(DRAFT); } catch (e) { /* nothing stored */ }
    saved = null; draftUi(t("draftDeleted"));
    $("draft-save").focus();
  });
  window.addEventListener("beforeunload", function (e) {
    var v = input.value.trim();
    if (v && !(saved && saved.text === input.value)) { e.preventDefault(); e.returnValue = t("leave"); return t("leave"); }
  });

  $("wide-key").addEventListener("click", function () {
    var on = $("recorder").classList.toggle("wide");
    this.setAttribute("aria-pressed", String(on));
    setWideLabel(); if (on) input.focus();
  });
  function setWideLabel() {
    var on = $("recorder").classList.contains("wide"), b = $("wide-key");
    b.textContent = on ? t("wideOff") : t("wideOn");
  }
  $("example-key").addEventListener("click", function () {
    if (DEMO) { input.value = DEMO.text; onEdit(); updateEditor(); input.focus(); }
  });
  input.addEventListener("input", onEdit);
  input.addEventListener("keydown", function (e) { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") run(); });
  // test hook (site/tests/export-sample.html): run with recorded responses and read the exports
  window.JVAR_RECORDER = { run: function (fetchFn) { run(fetchFn); }, done: function () { return !!S.finishedAt && !S.running; },
                           html: function () { return htmlReport(); }, json: function () { return JSON.stringify(runObject(), null, 2); } };

  // ---------------------------------------------------------------- run
  function run(fetchFn) {
    if (S.running) return;
    var text = input.value || "";
    var prep = C.prepare(text);
    if (!prep.records.length) { $("run-status").textContent = t("empty"); input.focus(); return; }
    var my = ++token;
    S = { mode: "run", records: prep.records, split: prep.split, startedAt: C.nowIso(), finishedAt: null, inputAtRun: text,
          cache: {}, running: true, filter: "all", search: !!$("find-doi").checked };
    $("stale").hidden = true;
    setRunning(true);
    renderAll();
    var done = 0;
    $("run-status").textContent = t("checking")(1, prep.records.length);
    C.checkRecords(S.records, {
      cache: S.cache, delay: fetchFn ? 0 : 80, fetch: fetchFn, search: S.search,
      isCancelled: function () { return my !== token; },
      onRecord: function (r) {
        if (my !== token) return;
        done++; updateRecord(r);
        $("run-status").textContent = t("checking")(Math.min(done + 1, S.records.length), S.records.length);
      }
    }).then(function () {
      if (my !== token) return;
      S.finishedAt = C.nowIso(); setRunning(false);
      var inc = S.records.filter(function (r) { return r.category === "incomplete"; }).length;
      $("run-status").textContent = t("done")(S.records.length, inc);
      renderSummary(); renderExport();
    });
  }
  function setRunning(on) {
    S.running = on; key.disabled = on; key.textContent = on ? t("running") : t("run");
    key.setAttribute("aria-busy", String(on));
    renderExport();
  }
  function retry(recs) {
    if (S.running || S.mode !== "run") return;
    var my = token;
    recs.forEach(function (r) { r.category = null; updateRecord(r); });
    setRunning(true);
    C.checkRecords(recs, { cache: S.cache, search: S.search, isCancelled: function () { return my !== token; }, onRecord: updateRecord }).then(function () {
      if (my !== token) return;
      S.finishedAt = C.nowIso(); setRunning(false);
      var inc = S.records.filter(function (r) { return r.category === "incomplete"; }).length;
      $("run-status").textContent = t("done")(S.records.length, inc);
      renderSummary(); renderExport();
    });
  }
  key.addEventListener("click", function () { run(); });
  $("retry-all").addEventListener("click", function () {
    retry(S.records.filter(function (r) { return r.category === "incomplete"; }));
  });

  // ---------------------------------------------------------------- summary + filters
  function renderSummary() {
    var sum = C.summarize(S.records), box = $("summary");
    box.textContent = "";
    var items = [["all", t("all"), sum.records]];
    CATS.forEach(function (c) { if (c !== "lookup" || sum.counts.lookup) items.push([c, L().cat[c], sum.counts[c]]); });
    if (sum.counts.pending) items.push(["pending", L().cat.pending, sum.counts.pending]);
    items.forEach(function (it) {
      var b = el("button", "sum-btn sum-" + it[0]);
      b.type = "button"; b.dataset.filter = it[0];
      b.setAttribute("aria-pressed", String(S.filter === it[0]));
      if (it[0] !== "all" && it[0] !== "pending") b.appendChild(glyph(it[0]));
      b.appendChild(el("span", "sum-label", it[1]));
      b.appendChild(el("span", "sum-n", String(it[2])));
      box.appendChild(b);
    });
    var extra = [t("extraUnique") + ": " + sum.uniqueDois];
    if (sum.duplicates) extra.push(t("extraDup") + ": " + sum.duplicates);
    if (sum.retracted) extra.push(t("extraRetracted") + ": " + sum.retracted);
    if (sum.partialMatches) extra.push(t("extraPartial") + ": " + sum.partialMatches);
    $("sum-extra").textContent = extra.join(" · ");
    $("retry-all").hidden = !(S.mode === "run" && sum.counts.incomplete && !S.running);
    var parts = items.slice(1).map(function (it) { return it[1] + " " + it[2]; }).join(", ");
    svg.setAttribute("aria-label", t("chartLabel")(parts));
    applyFilter();
  }
  $("summary").addEventListener("click", function (e) {
    var b = e.target.closest(".sum-btn"); if (!b) return;
    S.filter = S.filter === b.dataset.filter && b.dataset.filter !== "all" ? "all" : b.dataset.filter;
    renderSummary();
  });
  function applyFilter() {
    var shown = 0;
    Array.prototype.forEach.call(body.rows, function (tr) {
      var on = S.filter === "all" || tr.dataset.cat === S.filter;
      tr.hidden = !on; if (on && !tr.classList.contains("cmp-row")) shown++;
    });
    $("filter-empty").hidden = shown > 0;
    Array.prototype.forEach.call(svg.querySelectorAll("[data-cat]"), function (p) {
      p.classList.toggle("dim", S.filter !== "all" && p.getAttribute("data-cat") !== S.filter);
    });
  }

  // ---------------------------------------------------------------- glyphs (status by stroke pattern, never colour alone)
  var STYLE = { match: { h: 1, cls: "" }, mismatch: { h: 0.58, cls: "dashdot" }, manual: { h: 0.3, cls: "dashed" },
                incomplete: { h: 0.12, cls: "dotted" }, lookup: { h: 0.45, cls: "longdash" }, pending: { h: 0, cls: "faint" } };
  function sv(name, attrs, parent) {
    var e = document.createElementNS(SVGNS, name);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function glyph(cat, notFound) {
    var s = sv("svg", { viewBox: "0 0 30 12", "aria-hidden": "true", "class": "glyph" });
    if (notFound) {
      sv("path", { d: "M1 9 H9", "class": "trace" }, s); sv("path", { d: "M21 9 H29", "class": "trace" }, s);
      sv("path", { d: "M13 13 L9 3", "class": "break-mark" }, s); sv("path", { d: "M21 13 L17 3", "class": "break-mark" }, s);
    } else if (cat === "pending" || cat === "all") sv("path", { d: "M1 9 H29", "class": "trace faint" }, s);
    else { var st = STYLE[cat]; sv("path", { d: "M1 10 C9 10 11 " + (10 - 9 * st.h) + " 15 " + (10 - 9 * st.h) + " S21 10 29 10", "class": "trace " + st.cls }, s); }
    return s;
  }
  function renderLegend() {
    var ul = $("legend"); ul.textContent = "";
    ["match", "mismatch", "manual", "notfound", "incomplete", "lookup"].forEach(function (c) {
      var li = el("li"); li.appendChild(glyph(c === "notfound" ? "manual" : c, c === "notfound"));
      li.appendChild(el("span", null, t("legend")[c])); ul.appendChild(li);
    });
  }

  // ---------------------------------------------------------------- chart
  var W = 1000, H = 326, X0 = 48, X1 = 980, BASE = 246, TOP = 34;
  var feedNow = 0, raf = null, nib = null;
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  function fit() { var cw = svg.clientWidth || 1000; W = Math.round(Math.max(520, Math.min(1000, cw * 1.55))); X1 = W - 20; }
  function noise(x) { return Math.sin(x * 0.21) * 0.9 + Math.sin(x * 0.047 + 1.3) * 1.4; }
  function base(a, b) { var d = "M" + a + " " + (BASE + noise(a)).toFixed(1); for (var x = a; x <= b; x += 4) d += " L" + x.toFixed(1) + " " + (BASE + noise(x)).toFixed(1); return d; }
  function draw() {
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    fit(); svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    var clip = sv("clipPath", { id: "feed" }, sv("defs", {}, svg));
    var feedRect = sv("rect", { x: 0, y: 0, width: 0, height: H }, clip);
    var n = S.records.length, step = (X1 - X0) / Math.max(n, 1), sigma = Math.min(16, step / 5.5);
    var g = sv("g", { "clip-path": "url(#feed)" }, svg), demo = S.mode === "demo" ? " demo" : "";
    sv("line", { x1: X0, y1: BASE + 18, x2: X1, y2: BASE + 18, "class": "axis" }, svg);
    var labelEvery = n > 40 ? Math.ceil(n / 20) : 1;
    for (var i = 0; i < n; i++) {
      var cx = X0 + (i + 0.5) * step;
      sv("line", { x1: cx, y1: BASE + 18, x2: cx, y2: BASE + 25, "class": "axis" }, svg);
      if (i % labelEvery === 0) sv("text", { x: cx, y: BASE + 42, "text-anchor": "middle", "class": "tick-label" }, svg).textContent = String(i + 1);
    }
    sv("text", { x: X1, y: H - 4, "text-anchor": "end", "class": "tick-label" }, svg).textContent = (lang() === "ru" ? "номер записи" : "reference no.") + " →";
    for (var j = 0; j < n; j++) {
      var r = S.records[j], cat = catOf(r), st = STYLE[cat] || STYLE.pending;
      var a = X0 + j * step, b = a + step, c = a + step / 2;
      var grp = sv("g", { "data-cat": cat }, g);
      var tip = sv("title", {}, grp); tip.textContent = "#" + r.n + " · " + (r.category ? L().cat[r.category] : L().cat.pending);
      if (isNotFound(r)) {
        var gap = Math.min(step * 0.32, 30);
        sv("path", { d: base(a, c - gap), "class": "trace" + demo }, grp);
        sv("path", { d: base(c + gap, b), "class": "trace" + demo }, grp);
        sv("line", { x1: c - gap + 4, y1: BASE + 9, x2: c - gap - 4, y2: BASE - 9, "class": "break-mark" }, grp);
        sv("line", { x1: c + gap + 4, y1: BASE + 9, x2: c + gap - 4, y2: BASE - 9, "class": "break-mark" }, grp);
        if (n <= 24) peak(grp, c, BASE - 26, t("peakNotFound"));
        continue;
      }
      var d = "M" + a + " " + (BASE + noise(a));
      for (var x = a; x <= b; x += 2) d += " L" + x.toFixed(1) + " " + (BASE + noise(x) - st.h * (BASE - TOP) * Math.exp(-Math.pow(x - c, 2) / (2 * sigma * sigma))).toFixed(1);
      sv("path", { d: d, "class": ("trace " + st.cls + demo).trim() }, grp);
      if (cat === "mismatch" && n <= 24) peak(grp, c, BASE - st.h * (BASE - TOP) - 12, t("peakMismatch"));
    }
    nib = sv("path", { d: "M0 -9 L6 0 L0 9 L-6 0 Z", "class": "nib" + (S.mode === "demo" ? "" : " live"), transform: "translate(" + feedNow + " " + BASE + ")" }, svg);
    feed(feedRect, n, step);
    applyFilter();
  }
  function peak(g, x, y, text) { sv("text", { x: x, y: y, "text-anchor": "middle", "class": "peak-label err" }, g).textContent = text; }
  function feed(rect, n, step) {
    var done = 0; for (var i = 0; i < n; i++) { if (S.records[i].category) done = i + 1; else break; }
    var target = done >= n ? W : X0 + done * step;
    if (reduce) { feedNow = target; rect.setAttribute("width", feedNow); if (nib) nib.style.display = "none"; return; }
    rect.setAttribute("width", feedNow); cancelAnimationFrame(raf);
    (function tick() {
      feedNow += (target - feedNow) * 0.09;
      if (Math.abs(target - feedNow) < 0.5) feedNow = target;
      rect.setAttribute("width", feedNow);
      if (nib) { nib.setAttribute("transform", "translate(" + Math.min(feedNow, X1) + " " + BASE + ")"); nib.style.display = feedNow >= W ? "none" : ""; }
      if (feedNow !== target) raf = requestAnimationFrame(tick);
    })();
  }

  // ---------------------------------------------------------------- rows
  function rowFor(r) {
    var tr = el("tr"); tr.id = "rec-" + r.n; tr.dataset.cat = catOf(r);
    tr.appendChild(el("td", "num", String(r.n)));
    var ref = el("td", "ref"), raw = el("div", "raw", r.raw); raw.id = "raw-" + r.n;
    var long = r.raw.length > 220; if (long) raw.classList.add("clamp");
    ref.appendChild(raw); tr.appendChild(ref);
    var dc = el("td", "doi");
    if (r.doi) { var a = el("a", null, r.doi); a.href = C.doiLink(r.doi); a.rel = "noopener noreferrer"; a.target = "_blank"; dc.appendChild(a); }
    else dc.textContent = r.doiFormat === "invalid" ? t("badDoi") : "—";
    tr.appendChild(dc);
    var res = el("td", "res"); tr.appendChild(res);
    if (!r.category) {
      var v0 = el("div", "verdict"); v0.appendChild(glyph("pending")); v0.appendChild(el("span", null, t("pending"))); res.appendChild(v0);
      return tr;
    }
    var err = r.category === "mismatch" || isNotFound(r);
    var v = el("div", "verdict" + (err ? " err" : "")); v.appendChild(glyph(r.category, isNotFound(r)));
    v.appendChild(el("strong", null, msg(r.headline))); res.appendChild(v);
    if (r.category !== "match" && r.category !== "mismatch") res.appendChild(el("p", "cat-line", L().cat[r.category]));
    // differing fields, spelled out
    C.CHECKED.forEach(function (f) {
      var fd = r.fields[f]; if (fd.status !== "differs") return;
      var box = el("div", "diff");
      box.appendChild(el("p", "diff-h", L().fhead.differs.replace("{field}", L().field[f])));
      var dl = el("dl");
      dl.appendChild(el("dt", null, L().msg.in_record)); dl.appendChild(el("dd", null, fd.source || fd.parsed || "—"));
      dl.appendChild(el("dt", null, L().msg.in_registry)); dl.appendChild(el("dd", null, fd.registry || "—"));
      box.appendChild(dl); res.appendChild(box);
    });
    r.messages.forEach(function (m) { res.appendChild(el("p", "note" + (m.tone === "warn" ? " warn" : ""), msg(m))); });
    var ev = r.registry;
    if (ev && ev.source) res.appendChild(el("p", "meta", msg({ code: "source_line", params: { source: ev.source } }) + " · " + msg({ code: "fetched_line", params: { at: fmt(ev.fetchedAt) } })));
    else if (ev && ev.queries && ev.queries.length) {
      res.appendChild(el("p", "meta", t("queries") + ": " + ev.queries.map(function (q) { return q.service + " — " + q.status; }).join(", ") + " · " + fmt(ev.queries[ev.queries.length - 1].at)));
    }
    // actions: Show in full · Compare fields · Open DOI · Copy reference (· Retry)
    var act = el("div", "actions"), cmpId = "cmp-" + r.n;
    if (long) {
      var sf = el("button", "link-btn", t("showFull")); sf.type = "button"; sf.setAttribute("aria-expanded", "false"); sf.setAttribute("aria-controls", raw.id);
      sf.addEventListener("click", function () { var open = raw.classList.toggle("clamp") === false; sf.setAttribute("aria-expanded", String(open)); sf.textContent = open ? t("collapse") : t("showFull"); });
      act.appendChild(sf);
    }
    var cb = el("button", "link-btn", t("compare")); cb.type = "button"; cb.setAttribute("aria-expanded", "false"); cb.setAttribute("aria-controls", cmpId);
    act.appendChild(cb);
    if (r.doi) { var od = el("a", "link-btn", t("openDoi")); od.href = C.doiLink(r.doi); od.rel = "noopener noreferrer"; od.target = "_blank"; act.appendChild(od); }
    var cp = el("button", "link-btn", t("copy")); cp.type = "button";
    cp.addEventListener("click", function () { copyText(r.raw, cp, t("copy")); });
    act.appendChild(cp);
    if (r.category === "incomplete" && S.mode === "run") {
      var rt = el("button", "link-btn retry", t("retry")); rt.type = "button";
      rt.addEventListener("click", function () { retry([r]); });
      act.appendChild(rt);
    }
    res.appendChild(act);
    var crow = el("tr", "cmp-row"); crow.id = cmpId; crow.dataset.cat = catOf(r);
    var ctd = el("td"); ctd.colSpan = 4; ctd.appendChild(compareTable(r)); crow.appendChild(ctd);
    cb.addEventListener("click", function () { var open = crow.classList.toggle("open"); cb.setAttribute("aria-expanded", String(open)); cb.textContent = open ? t("hideCompare") : t("compare"); });
    tr._cmpRow = crow;
    return tr;
  }
  function compareTable(r) {
    var wrap = el("div", "cmp"), tbl = el("table", "cmp-t"), thead = el("thead"), hr = el("tr");
    t("cmpHead").forEach(function (h) { hr.appendChild(el("th", null, h)); }); thead.appendChild(hr); tbl.appendChild(thead);
    var tb = el("tbody"), meta = r.registryRecord;
    C.CHECKED.forEach(function (f) {
      var fd = r.fields[f], tr = el("tr", "st-" + fd.status);
      [L().field[f], fd.source || "—", fd.parsed || "—", fd.registry || "—", L().fstate[fd.status], msg(fd.explanation)].forEach(function (v, i) {
        var td = el(i === 0 ? "th" : "td", null, v); if (i === 0) td.scope = "row"; else td.setAttribute("data-label", t("cmpHead")[i]); tr.appendChild(td);
      });
      tb.appendChild(tr);
    });
    var regNC = { coAuthors: meta && meta.authors ? meta.authors.slice(1).join("; ") : "", journal: meta && meta.container ? meta.container[0] || "" : "",
                  volume: meta && meta.volume || "", pages: meta && meta.pages || "" };
    C.NOT_CHECKED.forEach(function (f) {
      var tr = el("tr", "st-not_checked");
      [L().field[f], "—", "—", regNC[f] || "—", L().fstate.not_checked, L().msg.not_checked_scope].forEach(function (v, i) {
        var td = el(i === 0 ? "th" : "td", null, v); if (i === 0) td.scope = "row"; else td.setAttribute("data-label", t("cmpHead")[i]); tr.appendChild(td);
      });
      tb.appendChild(tr);
    });
    tbl.appendChild(tb); wrap.appendChild(tbl);
    var rules = el("p", "rules"); rules.textContent = t("rules") + ": " + ["rule_title", "rule_author", "rule_year"].map(function (k) { return L().msg[k]; }).join(" ");
    wrap.appendChild(rules);
    if (r.registry && r.registry.queries && r.registry.queries.length) {
      var q = el("p", "rules"); q.textContent = t("queries") + ": " + r.registry.queries.map(function (x) { return x.service + " " + x.url + " → " + x.status + " (" + fmt(x.at) + ")"; }).join("; ");
      wrap.appendChild(q);
    }
    return wrap;
  }
  function place(fresh, before) {
    body.insertBefore(fresh, before || null);
    if (fresh._cmpRow) body.insertBefore(fresh._cmpRow, fresh.nextSibling);
  }
  function updateRecord(r) {
    var old = document.getElementById("rec-" + r.n), oldCmp = document.getElementById("cmp-" + r.n), fresh = rowFor(r);
    var next = oldCmp ? oldCmp.nextSibling : (old ? old.nextSibling : null);
    if (oldCmp) body.removeChild(oldCmp);
    if (old) body.removeChild(old);
    place(fresh, next);
    renderSummary(); draw();
  }
  function renderRows() { body.textContent = ""; S.records.forEach(function (r) { place(rowFor(r)); }); }

  function copyText(text, btn, label) {
    function ok() { btn.textContent = t("copied"); setTimeout(function () { btn.textContent = label; }, 1600); }
    function fail() { btn.textContent = t("copyFail"); setTimeout(function () { btn.textContent = label; }, 2600); }
    if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(ok, fallback); else fallback();
    function fallback() {
      try { var ta = el("textarea"); ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
            document.body.appendChild(ta); ta.select(); var done = document.execCommand("copy"); document.body.removeChild(ta); if (done) { ok(); } else { fail(); } }
      catch (e) { fail(); }
    }
  }

  // ---------------------------------------------------------------- exports (standalone: no scripts, no dependency on this tab)
  function runObject() {
    var o = C.buildRun(S.inputAtRun, S.split, S.records, S.startedAt, S.finishedAt);
    o.language = lang();
    o.records.forEach(function (r) {
      r.text = {};
      ["ru", "en"].forEach(function (l) {
        r.text[l] = { category: I[l].cat[r.category], headline: C.renderMessage(r.headline, l, I),
                      messages: r.messages.map(function (m) { return C.renderMessage(m, l, I); }) };
      });
    });
    o.rules = { ru: {}, en: {} };
    ["rule_title", "rule_author", "rule_year"].forEach(function (k) { o.rules.ru[k] = I.ru.msg[k]; o.rules.en[k] = I.en.msg[k]; });
    return o;
  }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function htmlReport() {
    var o = runObject(), l = lang(), Ll = I[l], tt = T[l], s = o.summary;
    var rows = o.records.map(function (r) {
      var f = C.CHECKED.map(function (k) {
        var x = r.fields[k];
        return "<tr><th scope='row'>" + esc(Ll.field[k]) + "</th><td>" + esc(x.source || "—") + "</td><td>" + esc(x.parsed || "—") + "</td><td>" + esc(x.registry || "—") +
               "</td><td><b>" + esc(Ll.fstate[x.status]) + "</b></td><td>" + esc(C.renderMessage(x.explanation, l, I)) + "</td></tr>";
      }).join("") + C.NOT_CHECKED.map(function (k) { return "<tr><th scope='row'>" + esc(Ll.field[k]) + "</th><td colspan='3'>—</td><td>" + esc(Ll.fstate.not_checked) + "</td><td>" + esc(Ll.msg.not_checked_scope) + "</td></tr>"; }).join("");
      var q = (r.registry && r.registry.queries || []).map(function (x) { return "<li>" + esc(x.service) + " · " + esc(x.url) + " → " + esc(x.status) + " · " + esc(x.at) + "</li>"; }).join("");
      return "<section class='rec c-" + esc(r.category) + "'><h3>#" + r.n + " · " + esc(r.text[l].category) + "</h3>" +
        "<p class='raw'>" + esc(r.raw) + "</p>" +
        "<p><b>DOI:</b> " + (r.doi ? "<a href='" + esc(C.doiLink(r.doi)) + "'>" + esc(r.doi) + "</a>" : esc(r.doiFormat === "invalid" ? tt.badDoi : "—")) + "</p>" +
        "<p class='head'>" + esc(r.text[l].headline) + "</p>" + r.text[l].messages.map(function (m) { return "<p>" + esc(m) + "</p>"; }).join("") +
        (r.registry && r.registry.source ? "<p class='meta'>" + esc(C.renderMessage({ code: "source_line", params: { source: r.registry.source } }, l, I)) + " · " + esc(C.renderMessage({ code: "fetched_line", params: { at: r.registry.fetchedAt } }, l, I)) + "</p>" : "") +
        "<table><thead><tr>" + tt.cmpHead.map(function (h) { return "<th>" + esc(h) + "</th>"; }).join("") + "</tr></thead><tbody>" + f + "</tbody></table>" +
        (q ? "<p class='meta'>" + esc(tt.queries) + ":</p><ul class='meta'>" + q + "</ul>" : "") + "</section>";
    }).join("");
    var counts = CATS.map(function (c) { return "<li>" + esc(Ll.cat[c]) + ": <b>" + s.counts[c] + "</b></li>"; }).join("");
    var css = "body{font:16px/1.55 Literata,Georgia,serif;color:#14201a;background:#f5f8f2;margin:0;padding:24px 16px;}main{max-width:72rem;margin:0 auto}" +
      "h1,h2,h3{font-family:'Fira Sans Extra Condensed','Arial Narrow',sans-serif;line-height:1.15}h1{font-size:2rem}h2{margin-top:2em;border-top:2px solid #2f4a37;padding-top:.4em}" +
      "pre,.raw{white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.5 'PT Mono',Consolas,monospace;background:#fbfdfa;border:1px solid #c8d6c4;padding:8px}" +
      "table{border-collapse:collapse;width:100%;font-size:14px}th,td{border-bottom:1px solid #c8d6c4;padding:4px 6px;text-align:left;vertical-align:top;overflow-wrap:anywhere}" +
      ".rec{border-top:1px solid #2f4a37;margin-top:1.2em}.c-mismatch .head{color:#b8281f;font-weight:700}.head{font-weight:700}.meta{color:#3b4a40;font-size:14px}a{color:#1d3a8a;overflow-wrap:anywhere}" +
      "@media print{body{background:#fff}}";
    return "<!doctype html><html lang='" + l + "'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'>" +
      "<title>" + esc(tt.reportTitle) + "</title><style>" + css + "</style></head><body><main>" +
      "<h1>" + esc(tt.reportTitle) + "</h1>" +
      "<p>" + esc(tt.tool) + ": " + esc(o.tool + " " + o.version) + "<br>" + esc(tt.started) + ": " + esc(o.startedAt) + " · " + esc(tt.finished) + ": " + esc(o.finishedAt) + " (UTC)<br>" +
      esc(tt.generated) + ": " + esc(C.nowIso()) + "</p>" +
      "<h2>" + esc(tt.scope) + "</h2><p>" + esc(tt.scopeText) + "</p><p>" + esc(tt.thresholds) + ": " + esc(JSON.stringify(o.scope.thresholds)) + "</p>" +
      "<p>" + ["rule_title", "rule_author", "rule_year"].map(function (k) { return esc(Ll.msg[k]); }).join("<br>") + "</p>" +
      "<h2>" + esc(tt.sources) + "</h2><ul>" + o.sources.map(function (x) { return "<li>" + esc(x.name) + " — " + esc(x.url) + " (" + esc(x.when) + ")</li>"; }).join("") + "</ul>" +
      "<h2>" + esc(tt.summaryH) + "</h2><p>" + esc(T[l].count(s.records, s.uniqueDois, s.duplicates)) + "</p><ul>" + counts + "</ul>" +
      "<h2>" + esc(tt.recordsH) + "</h2>" + rows +
      "<h2>" + esc(tt.input) + "</h2><pre>" + esc(o.input.text) + "</pre>" +
      "</main></body></html>";
  }
  function download(name, type, data) {
    var blob = new Blob([data], { type: type }), url = URL.createObjectURL(blob), a = el("a");
    a.href = url; a.download = name; document.body.appendChild(a); a.click(); document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
  }
  function stamp() { return (S.finishedAt || C.nowIso()).replace(/[-:]/g, "").replace("T", "-").slice(0, 13); }
  $("dl-html").addEventListener("click", function () { if (canExport()) download("jvar-report-" + stamp() + ".html", "text/html;charset=utf-8", htmlReport()); });
  $("dl-json").addEventListener("click", function () { if (canExport()) download("jvar-report-" + stamp() + ".json", "application/json;charset=utf-8", JSON.stringify(runObject(), null, 2)); });
  $("copy-sum").addEventListener("click", function () {
    if (!canExport()) return;
    var s = C.summarize(S.records), l = lang(), lines = ["JVAR " + C.VERSION + " · " + fmt(S.finishedAt), T[l].count(s.records, s.uniqueDois, s.duplicates)];
    CATS.forEach(function (c) { if (s.counts[c]) lines.push(I[l].cat[c] + ": " + s.counts[c]); });
    S.records.forEach(function (r) { if (r.category !== "match") lines.push("#" + r.n + " " + msg(r.headline) + " — " + r.raw); });
    lines.push(I[l].msg.scope_note);
    copyText(lines.join("\n"), this, t("copySum"));
  });
  function canExport() { return S.mode === "run" && !S.running && !!S.finishedAt; }
  function renderExport() {
    var on = canExport();
    ["dl-html", "dl-json", "copy-sum"].forEach(function (id) { $(id).disabled = !on; });
    $("copy-sum").textContent = t("copySum");
    $("export-note").textContent = S.mode === "demo" ? t("exportDemo") : (S.running ? t("exportRunning") : t("exportReady")(fmt(S.finishedAt)));
  }

  // ---------------------------------------------------------------- whole render
  function renderHead() {
    var rid = $("run-id");
    rid.textContent = S.mode === "demo" ? t("demoRun")(fmt(DEMO && DEMO.recordedAt)) : t("yourRun")(S.records.length);
    rid.classList.toggle("demo", S.mode === "demo");
    $("run-stamp").textContent = "JVAR " + C.VERSION + (S.startedAt && S.mode === "run" ? " · " + fmt(S.startedAt) : "");
    key.textContent = S.running ? t("running") : t("run");
    document.querySelector(".int").classList.toggle("ink-glyphs", S.mode === "demo");
  }
  function renderAll() { renderHead(); renderRows(); renderSummary(); renderLegend(); draw(); renderExport(); }

  document.addEventListener("jvar:lang", function () {
    renderAll(); updateEditor(); setWideLabel();
    if (saved) draftUi(t("draftSaved"), saved.at); else draftUi(t("draftNone"));
    if (!S.running && S.mode === "run" && S.finishedAt) {
      var inc = S.records.filter(function (r) { return r.category === "incomplete"; }).length;
      $("run-status").textContent = t("done")(S.records.length, inc);
    }
  });
  var rz = null;
  window.addEventListener("resize", function () { clearTimeout(rz); rz = setTimeout(function () { feedNow = W; draw(); }, 150); });

  // ---------------------------------------------------------------- boot: restore an explicitly saved draft, replay the demo
  saved = readDraft();
  if (saved && typeof saved.text === "string") { input.value = saved.text; draftUi(t("draftRestored"), saved.at); }
  else { saved = null; draftUi(t("draftNone")); }
  updateEditor(); setWideLabel();
  if (DEMO) {
    var replay = function (url) { var r = DEMO.responses[url]; return Promise.resolve(r ? { status: r.status, body: r.body, ms: 0 } : { status: "network", body: null, ms: 0 }); };
    var prep = C.prepare(DEMO.text), my = token;
    S.records = prep.records; S.split = prep.split;
    C.checkRecords(S.records, { fetch: replay, now: function () { return DEMO.recordedAt; }, isCancelled: function () { return my !== token; } })
      .then(function () { if (my === token) renderAll(); });
  }
  renderAll();
})();
