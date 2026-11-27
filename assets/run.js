// The recorder: paste a reference list, every DOI is checked against Crossref in the browser,
// and the pen draws one peak per reference. Status is carried by stroke pattern, not colour alone.
(function () {
  var SVGNS = "http://www.w3.org/2000/svg";
  var W = 1000, H = 326, X0 = 48, X1 = 980, BASE = 246, TOP = 34;
  var runNo = 1, runAt = null, nib = null;
  // narrow screens get a narrower drawing so peaks and labels keep a readable size
  function fit() {
    var cw = svg.clientWidth || 1000;
    W = Math.round(Math.max(520, Math.min(1000, cw * 1.55)));
    X1 = W - 20;
  }
  var svg = document.getElementById("trace");
  var table = document.getElementById("int-body");
  var tally = document.getElementById("tally");
  var statusEl = document.getElementById("run-status");
  var runIdEl = document.getElementById("run-id");
  var input = document.getElementById("refs");
  var key = document.getElementById("run-key");
  if (!svg) return;

  var T = {
    en: {
      ok: "Confirmed", mismatch: "Metadata differ", nodoi: "No DOI", missing: "DOI does not exist",
      unreachable: "Crossref unreachable", pending: "Waiting",
      demoRun: "DEMO RUN · synthetic manuscript with planted errors",
      yourRun: "YOUR RUN · ", refs: " references",
      checking: function (i, n) { return "Checking " + i + " of " + n + " against Crossref…"; },
      done: function (ok, n) { return "Done: " + ok + " of " + n + " confirmed. Nothing you pasted left this page except the DOIs sent to Crossref."; },
      empty: "Paste at least one reference — one per line, or separated by blank lines.",
      tally: function (ok, n) { return ok + " / " + n + " confirmed"; },
      titleDiff: "title differs — Crossref has: ", yearDiff: "year differs — Crossref: ", authDiff: "first author differs — Crossref: ",
      noDoiNote: "check by hand: the pipeline can only verify references that carry a DOI",
      missingNote: "Crossref has no record of this DOI — a typical sign of a fabricated reference",
      unreachNote: "network or rate limit; run again in a minute",
      axis: "reference no.", run: "Run verification", running: "Running…"
    },
    ru: {
      ok: "Подтверждён", mismatch: "Данные не совпадают", nodoi: "Нет DOI", missing: "DOI не существует",
      unreachable: "Crossref недоступен", pending: "Ожидает",
      demoRun: "ДЕМО-ПРОГОН · синтетическая рукопись с заложенными ошибками",
      yourRun: "ВАШ ПРОГОН · ", refs: " источн.",
      checking: function (i, n) { return "Проверяю " + i + " из " + n + " по Crossref…"; },
      done: function (ok, n) { return "Готово: подтверждено " + ok + " из " + n + ". Со страницы ушли только DOI — запросом в Crossref."; },
      empty: "Вставьте хотя бы один источник — по одному на строку или через пустую строку.",
      tally: function (ok, n) { return "подтверждено " + ok + " / " + n; },
      titleDiff: "название не совпадает — в Crossref: ", yearDiff: "год не совпадает — в Crossref: ", authDiff: "первый автор не совпадает — в Crossref: ",
      noDoiNote: "проверьте вручную: автоматически проверяются только источники с DOI",
      missingNote: "в Crossref нет такого DOI — типичный признак выдуманного источника",
      unreachNote: "сеть или лимит запросов; повторите через минуту",
      axis: "номер источника", run: "Прогнать проверку", running: "Идёт прогон…"
    }
  };
  function t(k) { var L = T[window.JVAR_LANG ? window.JVAR_LANG() : "en"] || T.en; return L[k]; }

  // ---- demo run: precomputed results of examples/demo_flawed.md (+ real references), labelled DEMO ----
  var DEMO = [
    { raw: "Timmermann EO (2003) Multilayer sorption parameters: BET or GAB values? Colloids Surf A 220:235–260. https://doi.org/10.1016/S0927-7757(03)00059-1", doi: "10.1016/S0927-7757(03)00059-1", status: "ok", title: "Multilayer sorption parameters: BET or GAB values?" },
    { raw: "Karuppuchamy V, Heldman DR, Snyder AB (2024) Enzymatic browning of apples in modified atmosphere packaging. J Food Sci 89:793–810. https://doi.org/10.1111/1750-3841.16920", doi: "10.1111/1750-3841.16920", status: "mismatch", problems: [["titleDiff", "A review of food safety in low-moisture foods with current and potential dry-cleaning methods"]] },
    { raw: "Krieger IM, Dougherty TJ (1959) A mechanism for non-Newtonian flow in suspensions of rigid spheres. Trans Soc Rheol 3:137–152. https://doi.org/10.1122/1.548848", doi: "10.1122/1.548848", status: "ok", title: "A mechanism for non-Newtonian flow in suspensions of rigid spheres" },
    { raw: "Lin Z, Jiang S, Zwe YH, Zhang K, Li D (2024) Glycogen plays a key role in survival of Salmonella Typhimurium on dry surfaces and in low-moisture foods. Food Res Int 175:113714. https://doi.org/10.1016/j.foodres.2023.113714", doi: "10.1016/j.foodres.2023.113714", status: "ok", title: "Glycogen plays a key role in survival of Salmonella Typhimurium on dry surfaces and in low-moisture foods" },
    { raw: "Ivanov AA, Petrov BB (2023) Quantum water activity in edible pastes. J Imaginary Food Sci 12:1–10. https://doi.org/10.9999/jifs.2023.00001", doi: "10.9999/jifs.2023.00001", status: "missing" },
    { raw: "Takii H et al. (2005) Fluids containing a highly branched cyclic dextrin influence the gastric emptying rate. Int J Sports Med 26:314–319. https://doi.org/10.1055/s-2004-820999", doi: "10.1055/s-2004-820999", status: "ok", title: "Fluids containing a highly branched cyclic dextrin influence the gastric emptying rate" },
    { raw: "Uncited Author X (2020) A reference that nobody cites. Some Journal 1:1–2.", doi: null, status: "nodoi" },
    { raw: "Leiper JB (2015) Fate of ingested fluids: factors affecting gastric emptying and intestinal absorption of beverages in humans. Nutr Rev 73(Suppl 2):57–72. https://doi.org/10.1093/nutrit/nuv032", doi: "10.1093/nutrit/nuv032", status: "ok", title: "Fate of ingested fluids: factors affecting gastric emptying and intestinal absorption of beverages in humans" }
  ];

  var state = { refs: DEMO.slice(), demo: true, revealed: 1 };

  // ---------- verification logic (mirrors verify/jvar_verify/refs.py) ----------
  var DOI_RX = /10\.\d{4,9}\/[^\s"<>]+/i;
  function norm(s) { return s.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9 ]+/g, " "); }
  function coverage(title, raw) {
    var words = norm(title).split(/\s+/).filter(function (w) { return w.length > 3; });
    if (!words.length) return 1;
    var r = norm(raw); var hit = 0;
    words.forEach(function (w) { if (r.indexOf(w) >= 0) hit++; });
    return hit / words.length;
  }
  function parse(text) {
    var blocks = /\n\s*\n/.test(text) ? text.split(/\n\s*\n/) : text.split(/\n/);
    return blocks.map(function (b) { return b.replace(/\s*\n\s*/g, " ").trim(); })
      .filter(function (b) { return b.length > 15; })
      .map(function (b) {
        var raw = b.replace(/^\s*\[?\d{1,3}[\].)]\s+/, "");
        var m = raw.match(DOI_RX);
        return { raw: raw, doi: m ? m[0].replace(/[.,;)]+$/, "") : null, status: "pending" };
      });
  }
  function check(ref) {
    if (!ref.doi) { ref.status = "nodoi"; return Promise.resolve(ref); }
    return fetch("https://api.crossref.org/works/" + encodeURIComponent(ref.doi))
      .then(function (r) {
        if (r.status === 404) { ref.status = "missing"; return ref; }
        if (!r.ok) { ref.status = "unreachable"; return ref; }
        return r.json().then(function (j) {
          var m = j.message || {}; var problems = [];
          var title = (m.title || [""])[0]; ref.title = title;
          if (coverage(title, ref.raw) < 0.75) problems.push(["titleDiff", title]);
          var dp = (m["published-print"] || m["published-online"] || m.issued || {})["date-parts"];
          var yr = dp && dp[0] && dp[0][0];
          var years = (ref.raw.match(/\b(?:19|20)\d{2}\b/g) || []).map(Number);
          if (yr && years.indexOf(yr) < 0 && !years.some(function (y) { return Math.abs(y - yr) <= 1; })) problems.push(["yearDiff", String(yr)]);
          var fam = m.author && m.author[0] && m.author[0].family;
          if (fam && norm(ref.raw).indexOf(norm(fam).trim()) < 0) problems.push(["authDiff", fam]);
          ref.problems = problems; ref.status = problems.length ? "mismatch" : "ok";
          return ref;
        });
      })
      .catch(function () { ref.status = "unreachable"; return ref; });
  }

  // ---------- drawing ----------
  function el(name, attrs, parent) {
    var e = document.createElementNS(SVGNS, name);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function noise(x) { return Math.sin(x * 0.21) * 0.9 + Math.sin(x * 0.047 + 1.3) * 1.4; }
  var STYLE = { ok: { h: 1, cls: "" }, mismatch: { h: 0.58, cls: "dashdot" }, nodoi: { h: 0.26, cls: "dashed" },
                unreachable: { h: 0.18, cls: "dashed" }, missing: { h: 0, cls: "" }, pending: { h: 0, cls: "" } };

  function draw() {
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    fit();
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    var defs = el("defs", {}, svg);
    var clip = el("clipPath", { id: "feed" }, defs);
    var feedRect = el("rect", { x: 0, y: 0, width: 0, height: H }, clip);
    var n = state.refs.length; var step = (X1 - X0) / Math.max(n, 1);
    var sigma = Math.min(16, step / 5.5);
    var g = el("g", { "clip-path": "url(#feed)" }, svg);
    var demoCls = state.demo ? " demo" : "";

    // axis and ticks
    el("line", { x1: X0, y1: BASE + 18, x2: X1, y2: BASE + 18, class: "axis" }, svg);
    for (var i = 0; i < n; i++) {
      var cx = X0 + (i + 0.5) * step;
      el("line", { x1: cx, y1: BASE + 18, x2: cx, y2: BASE + 25, class: "axis" }, svg);
      var tl = el("text", { x: cx, y: BASE + 42, "text-anchor": "middle", class: "tick-label" }, svg);
      tl.textContent = String(i + 1);
    }
    var ax = el("text", { x: X1, y: H - 4, "text-anchor": "end", class: "tick-label" }, svg);
    ax.textContent = t("axis") + " →";

    // trace: one path per reference window so each can carry its own stroke pattern
    for (var j = 0; j < n; j++) {
      var r = state.refs[j]; var st = STYLE[r.status] || STYLE.pending;
      var a = X0 + j * step, b = a + step, c = a + step / 2;
      if (r.status === "missing") {
        // the trace breaks: pen lifts around the reference, red break marks
        var gap = Math.min(step * 0.32, 30);
        el("path", { d: base(a, c - gap), class: "trace" + demoCls }, g);
        el("path", { d: base(c + gap, b), class: "trace" + demoCls }, g);
        el("line", { x1: c - gap + 4, y1: BASE + 9, x2: c - gap - 4, y2: BASE - 9, class: "break-mark" }, g);
        el("line", { x1: c + gap + 4, y1: BASE + 9, x2: c + gap - 4, y2: BASE - 9, class: "break-mark" }, g);
        label(g, c, BASE - 26, t("missing"), true);
        continue;
      }
      var d = "M" + a + " " + (BASE + noise(a));
      for (var x = a; x <= b; x += 2) {
        var y = BASE + noise(x) - st.h * (BASE - TOP) * Math.exp(-Math.pow(x - c, 2) / (2 * sigma * sigma));
        d += " L" + x.toFixed(1) + " " + y.toFixed(1);
      }
      var p = el("path", { d: d, class: ("trace " + st.cls + demoCls).trim() }, g);
      if (r.status !== "pending") {
        var tip = el("title", {}, p); tip.textContent = "#" + (j + 1) + " · " + t(r.status) + (r.title ? " · " + r.title : "");
        if (r.status === "mismatch") label(g, c, BASE - st.h * (BASE - TOP) - 12, t("mismatch"), true);
      }
    }
    nib = el("path", { d: "M0 -9 L6 0 L0 9 L-6 0 Z", class: "nib" + (state.demo ? "" : " live"), transform: "translate(" + feedNow + " " + BASE + ")" }, svg);
    animateFeed(feedRect);
  }
  function base(a, b) {
    var d = "M" + a + " " + (BASE + noise(a)).toFixed(1);
    for (var x = a; x <= b; x += 4) d += " L" + x.toFixed(1) + " " + (BASE + noise(x)).toFixed(1);
    return d;
  }
  function label(g, x, y, text, err) {
    var tx = el("text", { x: x, y: y, "text-anchor": "middle", class: "peak-label" + (err ? " err" : "") }, g);
    tx.textContent = text;
  }

  // the paper feeds as results arrive: reveal up to the last finished reference
  var feedTarget = 0, feedNow = 0, raf = null;
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  function animateFeed(rect) {
    var n = state.refs.length; var step = (X1 - X0) / Math.max(n, 1);
    var done = 0; for (var i = 0; i < n; i++) { if (state.refs[i].status !== "pending") done = i + 1; else break; }
    feedTarget = done >= n ? W : X0 + done * step;
    if (reduce) { feedNow = feedTarget; rect.setAttribute("width", feedNow); if (nib) nib.style.display = "none"; return; }
    rect.setAttribute("width", feedNow);
    cancelAnimationFrame(raf);
    (function tick() {
      feedNow += (feedTarget - feedNow) * 0.09;
      if (Math.abs(feedTarget - feedNow) < 0.5) feedNow = feedTarget;
      rect.setAttribute("width", feedNow);
      if (nib) { nib.setAttribute("transform", "translate(" + Math.min(feedNow, X1) + " " + BASE + ")"); nib.style.display = feedNow >= W ? "none" : ""; }
      if (feedNow !== feedTarget) raf = requestAnimationFrame(tick);
    })();
  }

  // ---------- table (= integration report) ----------
  function sample(status) {
    var st = STYLE[status] || STYLE.pending;
    var s = '<svg viewBox="0 0 30 12" aria-hidden="true">';
    if (status === "missing") s += '<path d="M1 9 H9" class="trace"/><path d="M21 9 H29" class="trace"/><path d="M13 13 L9 3" class="break-mark"/><path d="M21 13 L17 3" class="break-mark"/>';
    else if (status === "pending") s += '<path d="M1 9 H29" class="trace" style="opacity:.35"/>';
    else s += '<path d="M1 10 C9 10 11 ' + (10 - 9 * st.h) + ' 15 ' + (10 - 9 * st.h) + ' S21 10 29 10" class="trace ' + st.cls + '"/>';
    return s + "</svg>";
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function render() {
    var ok = 0, n = state.refs.length, rows = "";
    state.refs.forEach(function (r, i) {
      if (r.status === "ok") ok++;
      var err = r.status === "missing" || r.status === "mismatch";
      var note = "";
      if (r.status === "mismatch") note = (r.problems || []).map(function (p) { return t(p[0]) + "“" + p[1] + "”"; }).join("; ");
      else if (r.status === "nodoi") note = t("noDoiNote");
      else if (r.status === "missing") note = t("missingNote");
      else if (r.status === "unreachable") note = t("unreachNote");
      else if (r.status === "ok" && r.title) note = r.title;
      rows += "<tr><td class='num'>" + (i + 1) + "</td><td class='ref'>" + esc(r.raw.length > 170 ? r.raw.slice(0, 168) + "…" : r.raw) +
        "</td><td class='doi'>" + (r.doi ? esc(r.doi) : "—") + "</td><td><span class='verdict" + (err ? " err" : "") + "'>" + sample(r.status) +
        esc(t(r.status)) + "</span>" + (note ? "<span class='note" + (err ? " err" : "") + "'>" + esc(note) + "</span>" : "") + "</td></tr>";
    });
    table.innerHTML = rows;
    table.closest("table").classList.toggle("ink-glyphs", !!state.demo);
    tally.textContent = t("tally")(ok, n);
    runIdEl.textContent = state.demo ? t("demoRun") : t("yourRun") + n + t("refs");
    var stamp = document.getElementById("run-stamp");
    if (stamp) stamp.textContent = "RUN " + String(runNo).padStart(2, "0") + (runAt ? " · " + runAt.toLocaleString(window.JVAR_LANG() === "ru" ? "ru-RU" : "en-GB", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "");
    runIdEl.classList.toggle("demo", state.demo);
    draw();
    return ok;
  }

  // ---------- run ----------
  function run() {
    var refs = parse(input.value || "");
    if (!refs.length) { statusEl.textContent = t("empty"); input.focus(); return; }
    state = { refs: refs, demo: false }; runNo++; runAt = new Date(); feedNow = 0;
    key.disabled = true; key.textContent = t("running");
    render();
    var i = 0;
    (function next() {
      if (i >= refs.length) {
        var ok = render();
        statusEl.textContent = t("done")(ok, refs.length);
        key.disabled = false; key.textContent = t("run");
        return;
      }
      statusEl.textContent = t("checking")(i + 1, refs.length);
      check(refs[i]).then(function () { i++; render(); setTimeout(next, 120); });
    })();
  }
  key.addEventListener("click", run);
  input.addEventListener("keydown", function (e) { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") run(); });
  var rz = null;
  window.addEventListener("resize", function () { clearTimeout(rz); rz = setTimeout(function () { feedNow = W; draw(); }, 150); });
  document.addEventListener("jvar:lang", function () { render(); key.textContent = key.disabled ? t("running") : t("run"); });
  render();
})();
