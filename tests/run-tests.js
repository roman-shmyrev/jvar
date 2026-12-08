// Browser test runner for refcheck.js. Same control set and labelled set as verify/tests/test_refcheck.py.
(function () {
  "use strict";
  var C = window.JVARCheck, I18N = window.JVAR_I18N;
  var results = [], skipped = [];
  function now() { return "2026-11-27T12:00:00Z"; }
  function ok(name, pass, detail) { results.push({ name: name, pass: !!pass, detail: pass ? "" : String(detail || "") }); }

  function makeReplay(responses, extra, log) {
    var map = {};
    Object.keys(responses).forEach(function (k) { map[k.toLowerCase()] = responses[k]; });
    Object.keys(extra || {}).forEach(function (k) { map[k.toLowerCase()] = extra[k]; });
    return function (url) {
      if (log) log.push(url);
      var r = map[url.toLowerCase()];
      if (!r) return Promise.reject(new Error("no fixture: " + url));
      return Promise.resolve({ status: r.status, body: r.body || null, ms: 0 });
    };
  }
  function check(rec, exp, text) {
    var errs = [];
    ["category", "doiFormat", "doi", "dupOf", "partial"].forEach(function (k) {
      if (k in exp && rec[k] !== exp[k]) errs.push(k + ": " + rec[k] + " ≠ " + exp[k]);
    });
    if ("outcome" in exp && (rec.registry || {}).outcome !== exp.outcome) errs.push("outcome " + (rec.registry || {}).outcome);
    if ("headline" in exp && rec.headline.code !== exp.headline) errs.push("headline " + rec.headline.code);
    (exp.notHeadline || []).forEach(function (c) { if (rec.headline.code === c) errs.push("headline must not be " + c); });
    Object.keys(exp.fields || {}).forEach(function (f) {
      if (rec.fields[f].status !== exp.fields[f]) errs.push(f + ": " + rec.fields[f].status + " ≠ " + exp.fields[f]);
    });
    var codes = rec.messages.map(function (m) { return m.code; }).concat([rec.headline.code]);
    (exp.messages || []).forEach(function (c) { if (codes.indexOf(c) < 0) errs.push("no message " + c); });
    if (exp.notChecked && rec.notChecked.join() !== exp.notChecked.join()) errs.push("notChecked");
    if (exp.rawIsInput && !(rec.raw === text.trim() && rec.raw.length > 500)) errs.push("raw truncated");
    return errs;
  }

  function getJson(u, optional) {
    return fetch(u, { cache: "no-store" }).then(function (r) { if (!r.ok) throw new Error(u + " " + r.status); return r.json(); })
      .catch(function (e) { if (optional) return null; throw e; });
  }
  // The labelled calibration set is not published (it is built from an unpublished manuscript);
  // when it is absent, that part is reported as skipped and remains covered by verify/tests (Python).
  Promise.all([getJson("control_set.json"), getJson("fixtures/registry.json"), getJson("fixtures/labeled_set.json", true)]).then(function (arr) {
    var control = arr[0], fx = arr[1], labeled = arr[2] ? arr[2].cases : null;
    var responses = Object.assign({}, fx.responses, fx.synthetic || {}, control.synthetic || {});
    var chain = Promise.resolve();

    // ---- control set
    control.cases.forEach(function (c) {
      chain = chain.then(function () {
        var log = [];
        return C.checkText(c.input, { fetch: makeReplay(responses, null, log), now: now, search: !!c.search }).then(function (res) {
          var errs = [];
          if (res.records.length !== c.expect.length) errs.push("records " + res.records.length + " ≠ " + c.expect.length);
          else c.expect.forEach(function (e, i) { errs = errs.concat(check(res.records[i], e, c.input).map(function (x) { return "#" + (i + 1) + " " + x; })); });
          if ("requests" in c && log.length !== c.requests) errs.push("requests " + log.length + " ≠ " + c.requests);
          Object.keys(c.summary || {}).forEach(function (k) { if (res.summary[k] !== c.summary[k]) errs.push("summary." + k); });
          var sum = 0; for (var k in res.summary.counts) sum += res.summary.counts[k];
          if (sum !== res.records.length) errs.push("counters do not add up");
          ok("control: " + c.id + " — " + c.label, !errs.length, errs.join("; "));
        });
      });
    });

    // ---- messages never claim non-existence
    chain = chain.then(function () {
      var bad = [];
      ["ru", "en"].forEach(function (l) {
        Object.keys(I18N[l].msg).forEach(function (k) {
          var t = I18N[l].msg[k].toLowerCase();
          if (t.indexOf("не существует") >= 0 && t.indexOf("не означает, что doi не существует") < 0) bad.push(k);
          if (t.indexOf("does not exist") >= 0 && t.indexOf("does not mean the doi does not exist") < 0) bad.push(k);
        });
      });
      ok("тексты: нигде нет вывода «DOI не существует»", !bad.length, bad.join(", "));
    });

    // ---- a stale run never overwrites a newer one (run tokens)
    chain = chain.then(function () {
      var token = 1, applied = [];
      function slow(url) { return new Promise(function (res) { setTimeout(function () { res(makeReplay(responses)(url)); }, 60); }).then(function (p) { return p; }); }
      var prepA = C.prepare(control.cases[0].input), prepB = C.prepare(control.cases[3].input);
      var myA = token;
      var pA = C.checkRecords(prepA.records, { fetch: slow, now: now, isCancelled: function () { return myA !== token; },
                                               onRecord: function () { applied.push("A"); } });
      token = 2; var myB = token;
      var pB = C.checkRecords(prepB.records, { fetch: makeReplay(responses), now: now, isCancelled: function () { return myB !== token; },
                                               onRecord: function () { applied.push("B"); } });
      return Promise.all([pA, pB]).then(function () {
        ok("повторный запуск: старый ответ не подменяет новый", applied.join() === "B", applied.join());
      });
    });

    // ---- retry after a technical failure updates the same record
    chain = chain.then(function () {
      var prep = C.prepare(control.cases[0].input), cache = {};
      var url = C.crossrefUrl("10.1122/1.548848"), extra = {}; extra[url] = { status: 503 };
      return C.checkRecords(prep.records, { fetch: makeReplay(responses, extra), now: now, cache: cache }).then(function () {
        var first = prep.records[0].category;
        return C.checkRecords([prep.records[0]], { fetch: makeReplay(responses), now: now, cache: cache }).then(function () {
          ok("повтор после сбоя обновляет ту же запись", first === "incomplete" && prep.records[0].category === "match" && prep.records.length === 1,
             first + " → " + prep.records[0].category);
        });
      });
    });

    // ---- labelled set (exact for safe kinds, safety property for partial corruptions)
    if (!labeled) skipped.push("Размеченный набор (377 случаев) не публикуется: он построен из списка литературы неопубликованной рукописи. Он проверяется Python-тестами в verify/tests; браузерная реализация проходила его полностью при локальном прогоне 27.11.2026.");
    if (labeled) chain = chain.then(function () {
      var fails = [], n = 0, partialBad = [];
      return labeled.reduce(function (p, c) {
        return p.then(function () {
          return C.checkText(c.input, { fetch: makeReplay(responses), now: now }).then(function (res) {
            var r = res.records[0];
            if (/^partial(40|60)/.test(c.kind)) { if (r.fields.title.status === "match" || r.category === "match") partialBad.push(c.id); return; }
            if (/^partial/.test(c.kind)) return;
            n++;
            var e = c.expect, bad = ["title", "firstAuthor", "year"].filter(function (f) { return r.fields[f].status !== e[f]; });
            if (r.category !== e.category) bad.push("category");
            if (bad.length) fails.push(c.id + "(" + bad.join(",") + ")");
          });
        });
      }, Promise.resolve()).then(function () {
        ok("размеченный набор: " + n + " случаев совпадают с разметкой", !fails.length, fails.join(" "));
        ok("размеченный набор: замена 40–60% слов названия не даёт «совпадает»", !partialBad.length, partialBad.join(" "));
      });
    });
    return chain;
  }).catch(function (e) { ok("запуск тестов", false, e && e.stack || e); }).then(function () {
    var rows = document.getElementById("rows"), failed = results.filter(function (r) { return !r.pass; }).length;
    results.forEach(function (r) {
      var tr = document.createElement("tr");
      [r.name, r.pass ? "пройден" : "НЕ ПРОЙДЕН", r.detail].forEach(function (t, i) {
        var td = document.createElement("td"); td.textContent = t; if (i === 1) td.className = r.pass ? "pass" : "fail"; tr.appendChild(td);
      });
      rows.appendChild(tr);
    });
    var s = document.getElementById("summary");
    s.textContent = "Итог: " + (results.length - failed) + " из " + results.length + " тестов пройдено." + (failed ? " Не пройдено: " + failed + "." : "");
    s.className = failed ? "fail" : "pass";
    skipped.forEach(function (t) { var p = document.createElement("p"); p.textContent = "Пропущено: " + t; s.parentNode.insertBefore(p, s.nextSibling); });
    var pre = document.getElementById("result");
    pre.textContent = JSON.stringify({ total: results.length, failed: failed, skipped: skipped, results: results });
    document.documentElement.setAttribute("data-tests", failed ? "failed" : "passed");
  });
})();
