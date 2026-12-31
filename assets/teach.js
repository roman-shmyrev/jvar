/* Teachers' page (teachers.html): student works are checked in this browser by jvar-verify running in a worker
   (assets/teach-worker.js, Pyodide). Nothing is uploaded; only DOIs from the reference lists go to the registries.
   The search in open sources starts only by its own button: short phrases of the works then go to Wikipedia and OpenAlex.
   What the page shows: per work, its composition, references, in-text citations, the AI-use statement, traces a chat
   assistant leaves and references whose DOI is not registered or belongs to another work, each with its quote;
   per group, passages that match between works and against texts the teacher adds. Never a score, never a verdict. */
(function () {
  "use strict";
  const SELF = document.currentScript ? document.currentScript.src : location.href;
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const L = (en, ru, tag) => `<${tag || "span"} lang="en">${en}</${tag || "span"}><${tag || "span"} lang="ru">${ru}</${tag || "span"}>`;
  const lang = () => document.documentElement.getAttribute("data-lang") === "ru" ? "ru" : "en";
  const approx = (x) => "≈ " + Math.round(x * 100) + " %";
  const pct = (x) => (Math.round(x * 1000) / 10).toLocaleString(lang() === "ru" ? "ru-RU" : "en-GB") + " %";
  const plural = (n, one, few, many) => { const a = n % 10, b = n % 100; return a === 1 && b !== 11 ? one : a >= 2 && a <= 4 && (b < 12 || b > 14) ? few : many; };

  const SIGN = {
    chat_marker: ["Chat assistant marker", "Метка чат-ассистента",
      "A tracking tag or citation token that a chat assistant adds to its answers (for example utm_source=chatgpt.com in a link). It stays when an answer is copied.",
      "Служебная метка, которую чат-ассистент добавляет к ответам (например, utm_source=chatgpt.com в ссылке). Она остаётся, когда ответ копируют."],
    word_style: ["Style of a chat page in the Word file", "Стиль страницы чата в файле Word",
      "Text copied from a chat page brings the name of its style into Word, and the name says which service it is. It stays after the text is reformatted. It shows that something was pasted from that chat, not how much of the work it is.",
      "Текст, скопированный со страницы чата, приносит в Word название её стиля, а в названии — имя сервиса. Оно остаётся и после смены оформления. Это значит, что из чата что-то вставляли, но не говорит, какая часть работы оттуда."],
    word_link: ["Chat assistant tag inside a link", "Метка чат-ассистента внутри ссылки",
      "The address behind the link carries a tag a chat assistant adds. The visible text of the link does not show it.",
      "В адресе, на который ведёт ссылка, есть метка чат-ассистента. В видимом тексте её нет."],
    chatbot_reply: ["Words addressed to a chat user", "Обращение чат-бота к пользователю",
      "A phrase a chat assistant says to the person asking (“Certainly! Here is…”, “I hope this helps”), not to the reader of a paper.",
      "Фраза, которую чат-ассистент говорит собеседнику («Конечно! Вот…», «Надеюсь, это поможет»), а не читателю работы."],
    placeholder: ["Unfilled placeholder", "Незаполненная заготовка",
      "Text in brackets left for the writer to fill in (“[insert data]”, “[укажите год]”).",
      "Текст в скобках, оставленный для заполнения («[вставьте данные]», «[укажите год]»)."],
    markdown: ["Markdown formatting", "Разметка Markdown",
      "Asterisks or hashes for bold text and headings: chat assistants write them, Word does not.",
      "Звёздочки или решётки для жирного шрифта и заголовков: так пишут чат-ассистенты, Word так не форматирует."],
    doi_not_registered: ["DOI not found in the DOI system", "DOI не найден в системе DOI",
      "No registration agency knows this DOI. It may be a typo; chat assistants also invent references. Ask to see the source.",
      "Этот DOI не знает ни одно агентство регистрации. Это может быть опечатка; чат-ассистенты тоже выдумывают ссылки. Попросите показать источник."],
    doi_other_work: ["DOI leads to another work", "DOI ведёт на другую работу",
      "The DOI exists, but the registry gives another title, first author or year. Invented references often borrow a real DOI.",
      "DOI существует, но в реестре другое название, первый автор или год. Выдуманные ссылки часто берут настоящий DOI."],
  };
  const FIELD = { title: ["title", "название"], firstAuthor: ["first author", "первый автор"], author: ["first author", "первый автор"], year: ["year", "год"] };

  let worker = null, ready = null, pumping = false, compareDue = false, seq = 0;
  // every file the teacher added, with its state: queued, running, done, failed
  const items = { works: [], sources: [], common: [] };
  const state = { results: [], matches: [], shares: {}, files: [], questions: {}, failed: [], checkedAt: "", sources: items.sources, open: {}, openKey: "", openRun: null };
  const PDFJS = "https://cdn.jsdelivr.net/npm/pdfjs-dist@6.5.438/build/";

  // ------------------------------------------------------------------ files
  function uniqueName(name) {
    const all = [...items.works, ...items.sources, ...items.common].map((x) => x.name);
    if (!all.includes(name)) return name;
    let k = 2;
    while (all.includes(`${name} (${k})`)) k++;
    return `${name} (${k})`;
  }

  function addFiles(list, kind) {
    const ok = /\.(docx|pdf|md|txt)$/i;
    const skipped = [];
    for (const f of list) {
      if (!ok.test(f.name)) { skipped.push(f.name); continue; }
      if (items[kind].some((x) => x.file.name === f.name && x.file.size === f.size)) continue;
      items[kind].push({ id: "f" + (++seq), file: f, name: uniqueName(f.name), pdf: /\.pdf$/i.test(f.name), status: "queued" });
    }
    $("t-files-note").innerHTML = skipped.length ? L(
      `Not added: ${esc(skipped.join(", "))}. Save .doc files in Word as .docx.`,
      `Не добавлены: ${esc(skipped.join(", "))}. Файлы .doc сохраните в Word как .docx.`) : "";
    renderFiles();
    pump();
  }

  const STATE_LABEL = {
    queued: ["waiting", "в очереди"], running: ["checking…", "проверяется…"], done: ["checked", "проверена"], failed: ["not read", "не прочитана"],
  };

  function renderFiles() {
    for (const kind of ["works", "sources", "common"]) {
      $("t-" + kind + "-list").innerHTML = items[kind].map((it) => {
        const st = kind === "works" || it.status !== "done" ? `<span class="t-fstate st-${it.status}">${L(...STATE_LABEL[it.status])}</span>` : "";
        return `<li><span class="t-fname">${esc(it.name)}</span>${st}`
          + `<button type="button" class="link-btn" data-kind="${kind}" data-id="${it.id}">${L("Remove", "Убрать")}</button></li>`;
      }).join("");
    }
    const n = items.works.length;
    $("t-works-count").innerHTML = n ? L(`${n} ${n === 1 ? "paper" : "papers"}`, `${n} ${plural(n, "работа", "работы", "работ")}`) : "";
  }

  function wireDrop(zone, input, kind) {
    input.addEventListener("change", () => { addFiles(input.files, kind); input.value = ""; });
    zone.addEventListener("dragover", (e) => { e.preventDefault(); zone.classList.add("over"); });
    zone.addEventListener("dragleave", () => zone.classList.remove("over"));
    zone.addEventListener("drop", (e) => { e.preventDefault(); zone.classList.remove("over"); addFiles(e.dataTransfer.files, kind); });
  }

  function remove(kind, id) {
    const i = items[kind].findIndex((x) => x.id === id);
    if (i < 0) return;
    const [it] = items[kind].splice(i, 1);
    it.removed = true;
    if (it.status !== "running" && worker) worker.postMessage({ type: "forget", key: it.id });
    compareDue = true;
    sync(); render(); renderFiles();
    pump();
  }

  // ------------------------------------------------------------------ PDF: text layer read with pdf.js, paragraphs rebuilt
  // a broken font map: every Russian letter shifted by the same number ("ȼȼȿȾȿɇɂȿ" for "ВВЕДЕНИЕ"); the same rule as
  // verify/jvar_verify/pdffont.py, change both. Returns a function that puts the letters back, or null.
  function unshift(text) {
    const letters = (text.match(/\p{L}/gu) || []).length;
    const ctl = Object.fromEntries([11, 12, ...Array.from({ length: 16 }, (_, i) => 15 + i)].map((c) => [c, String.fromCharCode(c + 29)]));   // ( ) , - . / digits : ;
    for (const [d, lo, hi, least, extra] of [[0x1D6, 0x23A, 0x27A, 0.05, { 0x22C: "Ё", 0x27A: "ё" }], [0x3C, 0x3D4, 0x414, 0.05, { 0x3C6: "Ё", 0x414: "ё" }], [0x2C7, 0x149, 0x189, 0.01, ctl], [0x2C9, 0x147, 0x187, 0.01, ctl]]) {
      let n = 0, all = 0, common = 0;
      const kinds = new Set();
      for (const ch of text) {
        const c = ch.codePointAt(0);
        if (c < lo || c >= hi) continue;
        all++; kinds.add(c);
        if (c < 0x400) n++;
        if ("оеаинтОЕАИНТ".includes(String.fromCharCode(c + d))) common++;
      }
      if (d === 0x2C7 && (text.match(/[\u0187\u0188]/g) || []).length < 0.01 * n) continue;
      if (n < 200 || n < least * letters || kinds.size < 20 || common <= 0.35 * all
        && !(d >= 0x2C7 && (text.match(/[А-яЁё][\u0147-\u0188]|[\u0147-\u0188][А-яЁё]/g) || []).length >= 100)) continue;
      const put = (w) => Array.from(w, (ch) => { const c = ch.codePointAt(0); return extra[c] || (c >= lo && c < hi ? String.fromCharCode(c + d) : ch); }).join("");
      if (d >= 0x2C7) return (t) => t.replace(/[\x0B\x0C\x0F-\x1E]/g, (ch) => extra[ch.charCodeAt(0)] || ch).replace(/\S+/gu, (w) => (w.match(/[A-Za-z]/g) || []).length > (w.match(/[\u0147-\u0188]/g) || []).length ? w : put(w));
      return hi < 0x400 ? put : (t) => t.replace(/[\p{L}\u03F6]+/gu, (w) => /[Ж-я]/.test(w) ? w : put(w));
    }
    return null;
  }
  async function pdfText(file) {
    const letters = (t) => (t.match(/[A-Za-zА-Яа-яЁё]/g) || []).length;
    const pdfjs = await import(PDFJS + "pdf.min.mjs");
    pdfjs.GlobalWorkerOptions.workerSrc = PDFJS + "pdf.worker.min.mjs";
    const doc = await pdfjs.getDocument({ data: new Uint8Array(await file.arrayBuffer()) }).promise;
    const paras = [];
    let cur = "", prev = null, chars = 0;
    const end = () => { if (cur.trim()) paras.push(cur.trim()); cur = ""; };
    const pages = [];
    for (let n = 1; n <= doc.numPages; n++) pages.push(await (await doc.getPage(n)).getTextContent());
    const fix = unshift(pages.map((p) => p.items.map((it) => it.str || "").join("")).join(""));
    if (fix) for (const p of pages) for (const it of p.items) if (it.str) it.str = fix(it.str);
    for (const tc of pages) {
      // lines: items on one baseline
      const lines = [];
      for (const it of tc.items) {
        if (!("str" in it)) continue;
        const x = it.transform[4], y = it.transform[5], h = Math.abs(it.transform[3]) || it.height || 10;
        const last = lines[lines.length - 1];
        if (last && Math.abs(last.y - y) < h * 0.5) {
          last.text += (it.str && !/\s$/.test(last.text) && !/^\s/.test(it.str) && x > last.right + h * 0.15 ? " " : "") + it.str; last.right = x + it.width;
          last.fonts[it.fontName] = (last.fonts[it.fontName] || 0) + letters(it.str);
        }
        else if (it.str.trim()) lines.push({ text: it.str, x, y, h, right: x + it.width, fonts: { [it.fontName]: letters(it.str) } });
      }
      // the font most of a line is set in: a bold heading differs from the text around it
      // (counted by letters: dot leaders and digits are often set in another font than the words)
      for (const l of lines) { const f = Object.entries(l.fonts).filter((e) => e[1] > 0).sort((a, b) => b[1] - a[1])[0]; l.font = f ? f[0] : null; }
      const body = lines.filter((l) => !/^\s*[-–—]?\s*\d{1,4}\s*[-–—]?\s*$/.test(l.text));   // page numbers
      if (!body.length) continue;
      const gaps = body.slice(1).map((l, i) => body[i].y - l.y).filter((g) => g > 0).sort((a, b) => a - b);
      const gap = gaps.length ? gaps[Math.floor(gaps.length / 2)] : 14;
      const left = Math.min(...body.map((l) => l.x)), right = Math.max(...body.map((l) => l.right));
      const width = right - left;
      // a centred line (a heading, a title page) and a line of a table of contents ("Введение ........ 3") stand alone
      const centred = (l) => l.x - left > width * 0.08 && right - l.right > width * 0.08
        && Math.abs((l.x + l.right) / 2 - (left + right) / 2) < width * 0.05;
      // the font of the running text on this page: a line in another font is a heading or a caption
      const share = {};
      for (const l of body) if (l.font) share[l.font] = (share[l.font] || 0) + l.text.length;
      const bodyFont = (Object.entries(share).sort((a, b) => b[1] - a[1])[0] || [null])[0];
      const otherFont = (a, b) => a.font && b.font && a.font !== b.font;
      const toc = (t) => /(\.{4,}|…{2,}|_{4,})\s*\d{1,3}$/.test(t);
      body.forEach((l, i) => {
        l.centred = centred(l);
        l.toc = toc(l.text.trim());
        const t = l.text.replace(/\s+/g, " ").trim();
        chars += t.length;
        const prevOnPage = i > 0 ? body[i - 1] : null;
        let brk = false;
        if (prevOnPage) {
          const g = prevOnPage.y - l.y;
          const hs = Math.min(l.h, prevOnPage.h);
          // a heading over two lines stays one: both centred, or both in the same font that is not the text's
          const heading = (l.centred && prevOnPage.centred || l.font && l.font !== bodyFont) && l.font === prevOnPage.font
            && Math.abs(l.h - prevOnPage.h) <= hs * 0.12 && !l.toc && !prevOnPage.toc
            && prevOnPage.right - prevOnPage.x > width * 0.6        // the first line was wrapped; short ones are lines of a title page
            && !/^\s*(\d+(\.\d+)*\.?\s|глава\b|chapter\b|приложение\b|appendix\b)/i.test(t) && !/[.:]$/.test(prevOnPage.text.trim());
          brk = g > gap * 1.45 || g < 0                                 // a wider gap, or a jump up (next column)
            || !heading && (
              Math.abs(l.h - prevOnPage.h) > hs * 0.12                      // another type size: a heading
              || prevOnPage.right < left + (right - left) * 0.6              // a short line: a heading or a paragraph's end
              || l.x > left + l.h * 0.8 && l.x - left < (right - left) * 0.3 // first-line indent
              || prevOnPage.right < left + (right - left) * 0.8 && /[.!?:»"”)]$/.test(prevOnPage.text.trim()) // a short last line
              || l.centred !== prevOnPage.centred || otherFont(l, prevOnPage) || prevOnPage.toc
              || l.toc && prevOnPage.right < left + width * 0.8);   // a contents line goes on from a wrapped one
        } else if (prev) {
          brk = /[.!?:]$/.test(cur.trim()) || prev.short                 // across pages: after a full stop, a short line
            || Math.abs(l.h - prev.h) > Math.min(l.h, prev.h) * 0.12       // or another type size
            || l.centred || prev.centred || otherFont(l, prev) || l.toc || prev.toc;   // a heading at the top of a page
        }
        if (brk) end();
        if (cur && /[A-Za-zА-Яа-яЁё]-$/.test(cur) && /^[a-zа-яё]/.test(t)) cur = cur.slice(0, -1) + t;  // hyphenated word
        else cur += (cur ? " " : "") + t;
        l.short = l.right < left + (right - left) * 0.6;
        prev = l;
      });
    }
    end();
    if (chars < 200) throw new Error("no text layer");
    return paras.join("\n\n");
  }

  async function readItem(it) {
    if (!it.pdf) return { bytes: await it.file.arrayBuffer(), as: null };
    let text;
    try { text = await pdfText(it.file); }
    catch (e) {
      throw new Error(e.message === "no text layer"
        ? (lang() === "ru" ? "в PDF нет текста (скан); нужен файл Word или PDF, сохранённый из Word" : "the PDF has no text (a scan); a Word file or a PDF saved from Word is needed")
        : (lang() === "ru" ? "PDF не прочитан: " : "PDF not read: ") + e.message);
    }
    return { bytes: new TextEncoder().encode(text).buffer, as: "txt" };
  }

  // ------------------------------------------------------------------ worker
  function status(en, ru, err) {
    const s = $("t-status");
    s.innerHTML = en ? L(en, ru) : "";
    s.classList.toggle("err", !!err);
  }

  function startWorker() {
    if (ready) return ready;
    worker = new Worker(new URL("teach-worker.js?v=0.6.66", SELF), { type: "module" });
    ready = new Promise((resolve, reject) => {
      const stages = {
        python: ["Preparing the check: loading Python for the browser (about 15 MB, only the first time)…", "Готовлю проверку: загружаю Python для браузера (около 15 МБ, только в первый раз)…"],
        packages: ["Preparing the check: loading the Word reader…", "Готовлю проверку: загружаю чтение файлов Word…"],
        verify: ["Preparing the check: loading jvar-verify…", "Готовлю проверку: загружаю jvar-verify…"],
      };
      worker.onmessage = (e) => {
        const m = e.data;
        if (m.type === "progress" && stages[m.stage]) status(...stages[m.stage]);
        else if (m.type === "ready") { $("t-version").textContent = "jvar-verify " + m.version; resolve(m.version); }
        else if (m.type === "error" && !m.key) reject(new Error(m.message));
      };
      worker.onerror = (e) => reject(new Error(e.message || "worker"));
    });
    worker.postMessage({ type: "init" });
    return ready;
  }

  function ask(msg, transfer) {
    return new Promise((resolve, reject) => {
      worker.onmessage = (e) => {
        const m = e.data;
        if (m.type === "error") reject(new Error(m.message));
        else if (m.type !== "progress") resolve(m);
      };
      worker.postMessage(msg, transfer || []);
    });
  }

  function sync() {
    state.results = items.works.filter((it) => it.status === "done").map((it) => it.work);
    state.failed = [...items.works, ...items.sources, ...items.common].filter((it) => it.status === "failed").map((it) => ({ name: it.name, message: it.error }));
  }

  // one file at a time; when the queue is empty the group is compared again
  async function pump(quiet) {
    if (pumping) return;
    if (quiet && !compareDue && !["works", "sources", "common"].some((k) => items[k].some((x) => x.status === "queued"))) return;
    pumping = true;
    $("t-status").classList.add("busy");
    try {
      await startWorker();
    } catch (e) {
      status(`Could not load the checker: ${esc(e.message)}. Check the connection and reload the page.`,
             `Не удалось загрузить проверку: ${esc(e.message)}. Проверьте подключение и обновите страницу.`, true);
      pumping = false; ready = null; $("t-status").classList.remove("busy"); return;
    }
    for (;;) {
      const kind = ["works", "sources", "common"].find((k) => items[k].some((x) => x.status === "queued"));
      if (kind) {
        const it = items[kind].find((x) => x.status === "queued");
        const total = items.works.length, pos = items.works.indexOf(it) + 1, online = $("t-online").checked;
        it.status = "running"; renderFiles();
        if (kind === "works") status(`Checking ${pos} of ${total}: ${esc(it.name)}${online ? " (references are looked up one by one)" : ""}…`,
                                     `Проверяю ${pos} из ${total}: ${esc(it.name)}${online ? " (источники ищутся по одному)" : ""}…`);
        else status(`Reading ${esc(it.name)}…`, `Читаю ${esc(it.name)}…`);
        try {
          const { bytes, as } = await readItem(it);
          if (kind === "works") {
            const m = await ask({ type: "analyse", key: it.id, name: it.name, bytes, as, online }, [bytes]);
            it.work = Object.assign(m.work, { key: it.id, from_pdf: it.pdf });
            delete state.open[it.id];
          } else {
            await ask({ type: "source", key: it.id, name: it.name, bytes, as }, [bytes]);
          }
          it.status = "done";
        } catch (e) {
          it.status = "failed"; it.error = e.message.split("\n").filter(Boolean).pop();
        }
        if (it.removed) worker.postMessage({ type: "forget", key: it.id });
        compareDue = true;
        state.checkedAt = new Date().toLocaleString(lang() === "ru" ? "ru-RU" : "en-GB");
        sync(); render(); renderFiles();
        continue;
      }
      if (!compareDue) break;
      compareDue = false;
      const done = (k) => items[k].filter((x) => x.status === "done").map((x) => x.id);
      const keys = done("works"), src = done("sources"), com = done("common");
      if (keys.length > 1 || (keys.length && src.length)) {
        status("Comparing the papers…", "Сравниваю работы…");
        try { const r = (await ask({ type: "compare", keys, sources: src, common: com })).matches; state.matches = r.pairs; state.shares = r.shares; state.files = r.files || []; state.questions = r.questions || {}; }
        catch (e) { state.matches = []; state.shares = {}; state.files = []; state.questions = {}; }
      } else { state.matches = []; state.shares = {}; state.files = []; state.questions = {}; }
      sync(); render();
    }
    pumping = false;
    $("t-status").classList.remove("busy");
    render();
    const n = state.results.length, f = state.failed.length;
    if (n || f) status(`Done: ${n} ${n === 1 ? "paper" : "papers"} checked${f ? `, ${f} not read` : ""}. Add more files at any time.`,
                       `Готово: ${plural(n, "проверена", "проверены", "проверено")} ${n} ${plural(n, "работа", "работы", "работ")}${f ? `, не прочитано: ${f}` : ""}. Файлы можно добавлять в любой момент.`);
    else status("");
  }

  // ------------------------------------------------------------------ open sources: started by the teacher, one work after another
  const pause = (ms) => new Promise((r) => setTimeout(r, ms));

  async function openFetch(url, run) {
    const oa = url.startsWith("https://api.openalex.org/");
    if (oa && run.oaOut) return { status: 429, text: "" };    // already refused for the day: no more knocking
    for (let k = 0; ; k++) {
      let status = 0, text = "", wait = [2000, 6000, 20000][k] || 45000;
      try {
        // Wikipedia allows 10 requests a minute to a page that hides where it comes from and 200 to one that names its site:
        // it is told the site address alone, never the page
        const r = await fetch(url, { credentials: "omit", referrerPolicy: oa ? "no-referrer" : "origin", signal: run.abort.signal });
        status = r.status;
        text = status === 200 ? await r.text() : "";
        const left = r.headers.get("X-RateLimit-Remaining-USD");
        if (oa && status === 429 && left !== null && +left < 0.001) return { status, text };   // the day's allowance is used up
        // Wikipedia allows a browser 200 requests a minute; a refusal lasts until the minute is over
        if (!oa && status === 429) wait = [10000, 25000, 45000][k] || 45000;
      } catch (e) { if (run.stop) return { status: 0, text: "" }; }
      if (status === 200 || (status >= 400 && status < 500 && status !== 429) || k === 3 || (oa && k === 2) || run.stop) return { status, text };
      for (let t = 0; t < wait && !run.stop; t += 500) await pause(500);
    }
  }

  async function searchOpen() {
    if (pumping || !state.results.length) return;
    pumping = true;
    const run = state.openRun = { stop: false, abort: new AbortController(), done: 0, total: 0, asked: 0 };
    const done = (k) => items[k].filter((x) => x.status === "done").map((x) => x.id);
    const keys = done("works"), common = done("common"), todo = keys.filter((k) => !state.open[k] || state.open[k].again);
    run.total = todo.length;
    $("t-status").classList.add("busy");
    render();
    let failed = "";
    for (const key of todo) {
      const it = items.works.find((x) => x.id === key);
      if (!it) continue;
      run.done++; run.asked = 0;
      try {
        let m = await ask({ type: "open", key, keys, common, apiKey: state.openKey });
        while (m.ask && !run.stop) {
          run.asked++;
          openProgress(it.name);
          const a = await openFetch(m.ask, run);
          if (run.stop) break;
          m = await ask({ type: "answer", status: a.status, text: a.text });
          await pause(350);
        }
        if (run.stop) break;
        // a search the sources cut short can be run again later
        const r = m.result, cut = r.applies && (!r.wikipedia.checked || ["limit", "key", "network"].includes(r.how.stopped));
        if (r.applies && r.how.stopped === "limit") run.oaOut = true;
        state.open[key] = Object.assign(r, { again: cut });
        render();
      } catch (e) { failed = e.message.split("\n").filter(Boolean).pop(); break; }
    }
    state.openRun = null;
    pumping = false;
    $("t-status").classList.remove("busy");
    sync(); render();
    if (failed) status(`The search in open sources stopped: ${esc(failed)}`, `Поиск в открытых источниках прервался: ${esc(failed)}`, true);
    else if (run.stop) status("The search in open sources was stopped. The papers already searched keep their results.", "Поиск в открытых источниках остановлен. Результаты по уже проверенным работам сохранены.");
    else status("The search in open sources is finished.", "Поиск в открытых источниках закончен.");
    pump(true);
  }

  function openProgress(name) {
    const r = state.openRun;
    if (r) status(`Searching open sources, paper ${r.done} of ${r.total}: ${esc(name)}, request ${r.asked}…`, `Ищу в открытых источниках, работа ${r.done} из ${r.total}: ${esc(name)}, запрос ${r.asked}…`);
  }

  function openPanel() {
    const n = state.results.length, left = state.results.filter((w) => !state.open[w.key] || state.open[w.key].again).length, r = state.openRun;
    const btn = r ? `<button type="button" class="btn t-open-btn" id="t-open-stop">${L("Stop the search", "Остановить поиск")}</button>`
      : left ? `<button type="button" class="btn t-open-btn" id="t-open-go">${left < n ? L(`Search the remaining papers (${left})`, `Проверить оставшиеся работы (${left})`) : L("Search in open sources", "Искать в открытых источниках")}</button>`
        : `<p class="t-open-done">${L("All papers have been searched.", "Все работы проверены.")}</p>`;
    return `<section class="t-open"><h3>${L("Borrowing from open sources", "Заимствования из открытых источников")}</h3>`
      + `<p>${L("Looks for text copied word for word from Wikipedia and from scientific papers (OpenAlex, full texts in open access).", "Ищет текст, дословно взятый из Википедии и из научных статей (OpenAlex, полные тексты в открытом доступе).")}</p>`
      + `<p class="t-note">${L("This search sends short phrases of 8 words from the papers to Wikipedia (up to 240 from each) and OpenAlex (up to 80). Files are not sent, and phrases with a capital letter are skipped, so names stay with you. Without it nothing from the text leaves your browser.", "При этом поиске короткие фразы из работ, по 8 слов, уходят в Википедию (до 240 из каждой) и в OpenAlex (до 80). Файлы не отправляются, а фразы с заглавными буквами пропускаются, поэтому имена и фамилии остаются у вас. Пока вы не запустили поиск, из текста ничего не уходит.")}</p>`
      + btn
      + `<details class="t-more" id="t-open-more"><summary>${L("More than about ten papers a day", "Если работ больше десяти в день")}</summary>`
      + `<p class="t-note">${L(`OpenAlex gives every network address a small free allowance a day. With your own free key it is ten times larger: get one at <a href="https://openalex.org/settings/api" target="_blank" rel="noopener noreferrer">openalex.org</a> and paste it here. The key goes only to OpenAlex and is forgotten when you close the page.`, `OpenAlex даёт каждому сетевому адресу небольшой бесплатный лимит в день. Со своим бесплатным ключом он в десять раз больше: получите ключ на <a href="https://openalex.org/settings/api" target="_blank" rel="noopener noreferrer">openalex.org</a> и вставьте сюда. Ключ уходит только в OpenAlex и забывается, когда вы закрываете страницу.`)}</p>`
      + `<label class="t-key"><span>${L("OpenAlex key", "Ключ OpenAlex")}</span><input type="text" id="t-open-key" autocomplete="off" spellcheck="false" value="${esc(state.openKey)}"></label></details></section>`;
  }

  // null: nothing answered, so there is no figure (never a zero)
  const openShare = (r) => (r.share != null ? r.share : r.wikipedia.checked || r.wikipedia.articles.length ? r.wikipedia.share : null);

  function openCell(w) {
    const r = state.open[w.key];
    if (!r) return `<span class="t-zero">${L("not searched", "не искали")}</span>`;
    if (!r.applies) return `<span class="t-zero">—</span><span class="t-sub">${L("too short", "мало текста")}</span>`;
    if (openShare(r) == null) return `<span class="t-zero">${L("no answer", "нет ответа")}</span>`;
    const x = openShare(r), any = r.wikipedia.articles.length || r.papers.list.length;
    const part = r.again ? `<span class="t-sub">${L("in part", "частично")}</span>` : "";
    return (any ? `<a class="t-flag${x >= 0.1 ? "" : " soft"}" href="#t-${w.key}-open">${approx(x)}</a>` : `<a class="t-zero" href="#t-${w.key}-open">${approx(x)}</a>`) + part;
  }

  function openBlock(w) {
    const r = state.open[w.key];
    const head = `<h4 id="t-${w.key}-open">${L("Borrowing from open sources", "Заимствования из открытых источников")}</h4>`;
    if (!r) return head + `<p>${L("Not searched. The search is started by the button above the table.", "Не искали. Поиск запускается кнопкой над таблицей.")}</p>`;
    if (!r.applies) return head + `<p>${L("Not searched: too little running text (under 120 words).", "Не искали: слишком мало текста (меньше 120 слов).")}</p>`;
    const wk = r.wikipedia, pp = r.papers, how = r.how, p100 = (x) => Math.round(x * 100);
    const out = [];
    if (openShare(r) == null) out.push(`<p>${L("No figure: the sources did not answer. Run the search again later.", "Цифры нет: базы не ответили. Повторите поиск позже.")}</p>`);
    else out.push(`<p><strong>${L(`Found in open sources: ${approx(openShare(r))}`, `Найдено в открытых источниках: ${approx(openShare(r))}`)}</strong> `
      + (r.share == null ? L("of the text, counting Wikipedia only.", "текста, считая только Википедию.")
        : L(`of the text, probably between ${p100(r.range[0])} and ${p100(r.range[1])} %.`, `текста, вероятнее всего от ${p100(r.range[0])} до ${p100(r.range[1])} %.`))
      + ` ${L("Text in quotation marks and the reference list are not counted. A source cited in the text can still appear here, and so can definitions and the wording of laws and standards: see whether the passage is marked as a quotation.", "Текст в кавычках и список литературы не считаются. Сюда могут попасть и источник, на который студент сослался, и определения, и тексты законов и стандартов: посмотрите, оформлен ли фрагмент как цитата.")}</p>`);
    if (!wk.checked) out.push(`<p class="t-note">${L("Wikipedia did not answer every request, so something may be missing. Run the search again later.", "Википедия ответила не на все запросы, поэтому часть совпадений могла потеряться. Повторите поиск позже.")}</p>`);
    out.push(wk.articles.length
      ? `<p>${L(`Wikipedia: ${pct(wk.share)} of the text, compared word for word.`, `Википедия: ${pct(wk.share)} текста, сравнение дословное.`)}</p>`
        + wk.articles.map((a, k) => `<details class="t-pair" id="t-${w.key}-w${k}"><summary><span class="t-share">${pct(a.share)}</span> <strong>${esc(a.title)}</strong> <span class="t-where">${L(`${a.words} words`, `${a.words} ${plural(a.words, "слово", "слова", "слов")}`)}</span></summary>`
          + `<p class="t-where"><a href="${esc(a.url)}" target="_blank" rel="noopener noreferrer">${L("Open the article", "Открыть статью")}</a></p>`
          + a.passages.map((p) => `<div class="t-passage"><blockquote>${esc(p.mine)}</blockquote><p class="t-where">${L("In Wikipedia:", "В Википедии:")}</p><blockquote class="theirs">${esc(p.theirs)}</blockquote></div>`).join("") + `</details>`).join("")
      : `<p>${L("Wikipedia: nothing found.", "Википедия: ничего не найдено.")}</p>`);
    const asked = L(`${pp.checked} of ${pp.asked} phrases checked`, `проверено фраз: ${pp.checked} из ${pp.asked}`);
    if (!pp.asked) out.push("");
    else if (pp.list.length) out.push(`<p>${L("Scientific papers with phrases from this work", "Научные статьи с фразами из этой работы")} (${asked}${L(`, ${pp.found} found`, `, найдено: ${pp.found}`)}):</p>`
      + `<ul class="t-papers">${pp.list.map((a) => `<li><a href="${esc(a.url)}" target="_blank" rel="noopener noreferrer">${esc(a.title || a.url)}</a> <span class="t-where">${[a.source, a.year].filter(Boolean).map(esc).join(", ")}</span>${a.phrases.map((p) => `<blockquote>${esc(p)}</blockquote>`).join("")}</li>`).join("")}</ul>`
      + `<p class="t-note">${L("Titles often appear in English although the paper is in Russian. Open the paper and find the phrase in it. It may also be the student's own publication.", "Название часто показано по-английски, хотя сама статья на русском. Откройте статью и найдите в ней фразу. Это может быть и публикация самого студента.")}</p>`);
    else if (pp.suspect) out.push(`<p>${L(`Scientific papers: something matches, but the search stopped before it was clear which phrases (${asked}).`, `Научные статьи: совпадения есть, но поиск прервался раньше, чем стало ясно, какие именно (${asked}).`)}</p>`);
    else if (pp.checked) out.push(`<p>${L("Scientific papers: nothing found", "Научные статьи: ничего не найдено")} (${asked}).</p>`);
    else out.push(`<p>${L("Scientific papers: not searched.", "Научные статьи: не проверены.")}</p>`);
    if (how.stopped === "limit") out.push(`<p class="t-note">${L("OpenAlex refused further requests: the free daily allowance for your network is used up. Continue tomorrow or add your own free key above.", "OpenAlex перестал отвечать: бесплатный дневной лимит для вашей сети закончился. Продолжите завтра или добавьте свой бесплатный ключ выше.")}</p>`);
    if (how.stopped === "key") out.push(`<p class="t-note">${L("OpenAlex did not accept the key. Check it and run the search again.", "OpenAlex не принял ключ. Проверьте его и повторите поиск.")}</p>`);
    if (how.stopped === "network") out.push(`<p class="t-note">${L("OpenAlex did not answer. Run the search again later.", "OpenAlex не ответил. Повторите поиск позже.")}</p>`);
    if (r.samples.length) {
      const eng = (p) => `<a href="https://yandex.ru/search/?text=${encodeURIComponent(`"${p}"`)}" target="_blank" rel="noopener noreferrer">${L("Yandex", "Яндекс")}</a> · <a href="https://www.google.com/search?q=${encodeURIComponent(`"${p}"`)}" target="_blank" rel="noopener noreferrer">Google</a>`;
      out.push(`<details class="t-more" id="t-${w.key}-hand"><summary>${L("Look up phrases by hand in a search engine", "Проверить фразы вручную в поисковике")}</summary><p class="t-note">${L("Essay sites, CyberLeninka and other sites are not searched by this page. These phrases were not found in open sources; a click opens a search engine with the phrase in quotation marks.", "Сайты с рефератами, КиберЛенинку и другие сайты эта страница не проверяет. Этих фраз в открытых источниках не нашлось; по нажатию откроется поисковик с фразой в кавычках.")}</p><ul class="t-hand">${r.samples.map((p) => `<li><span>${esc(p)}</span> <span class="t-where">${eng(p)}</span></li>`).join("")}</ul></details>`);
    }
    out.push(`<p class="t-how">${L("How it is counted: one phrase of 8 words is taken from about every 40 words for Wikipedia and every 100 for scientific papers. Wikipedia articles that contain a phrase are fetched and compared with the work word for word; in nine test texts with a known share of copying the figure was off by 0.4 points on average. For scientific papers the figure is an estimate from about 20 phrases, so its range is wide. A paper that is in the OpenAlex full-text index is found almost always (2 of about 60 phrases missed), but about a third of the papers of one Russian journal were not in that index at all: text from them is not found. In two mixed test texts the true share was 27 and 28 %, shown 29 and 35 %, both inside the range. None of 110 phrases from newly written texts was found. Reworded text is not recognised. “Nothing found” does not mean the work is original.", "Как считается: для Википедии берётся одна фраза в 8 слов примерно из каждых 40 слов, для научных статей — из каждых 100. Статьи Википедии с такой фразой скачиваются и сравниваются с работой дословно; в девяти пробных текстах с известной долей списанного ошибка в среднем 0,4 пункта. По научным статьям цифра — оценка примерно по 20 фразам, поэтому интервал широкий. Статья, которая есть в полнотекстовом индексе OpenAlex, находится почти всегда (из примерно 60 фраз пропущены 2), но около трети статей одного российского журнала в этом индексе нет вовсе: текст из них не найдётся. В двух пробных текстах верная доля была 27 и 28 %, показано 29 и 35 %, оба раза внутри интервала. Из 110 фраз из только что написанных текстов не нашлась ни одна. Пересказ не распознаётся. «Ничего не найдено» не значит, что работа самостоятельная.")}</p>`);
    return head + out.join("");
  }

  // ------------------------------------------------------------------ results
  function matchesOf(name) {
    return state.matches.filter((m) => m.a === name || m.b === name).map((m) => m.a === name
      ? { other: m.b, isSource: m.b_is_source, share: m.share_a, shareOther: m.share_b, passages: m.passages.map((p) => ({ words: p.words, edited: p.edited, mine: p.a, theirs: p.b, mineAt: p.a_where, theirsAt: p.b_where })) }
      : { other: m.a, isSource: false, share: m.share_b, shareOther: m.share_a, passages: m.passages.map((p) => ({ words: p.words, edited: p.edited, mine: p.b, theirs: p.a, mineAt: p.b_where, theirsAt: p.a_where })) });
  }

  // a pair is worth a look when at least 1 % of a paper matches or one passage runs 25 words; below that it is the
  // stock phrases every paper shares ("The funders had no role in…"), shown folded
  const notable = (m) => m.share >= 0.01 || m.passages.some((p) => p.words >= 25);

  function refCounts(w) {
    const ev = w.reference_evidence;
    if (!ev) return null;
    return ev.summary.counts;
  }

  function groupTable() {
    const rows = state.results.map((w, i) => {
      const c = w.composition, rc = refCounts(w), ms = matchesOf(w.name).filter(notable);
      const top = ms.sort((a, b) => b.share - a.share)[0];
      const signs = w.ai_signs.length;
      const refs = `${c.references}<span class="t-sub">${L(`with DOI ${c.references_with_doi}`, `с DOI ${c.references_with_doi}`)}</span>`
        + (rc ? `<span class="t-sub">${L(`match ${rc.match}`, `совпали ${rc.match}`)}${rc.mismatch ? ` · <b>${L(`differ ${rc.mismatch}`, `расходятся ${rc.mismatch}`)}</b>` : ""}${rc.manual ? ` · ${L(`by hand ${rc.manual}`, `вручную ${rc.manual}`)}` : ""}</span>` : "");
      const use = w.ai_use.found ? L("Yes", "Есть") : `<span class="t-no">${L("No", "Нет")}</span>`;
      const sg = signs ? `<a class="t-flag" href="#t-${w.key}-signs">${signs}</a>` : `<span class="t-zero">0</span>`;
      const all = state.shares[w.name] || 0;
      const sim = top ? `<a class="t-flag${all >= 0.1 ? "" : " soft"}" href="#t-${w.key}-sim">${approx(all)}</a><span class="t-sub">${L("most with", "больше всего с")} ${esc(top.other)}</span>` : `<span class="t-zero">—</span>`;
      const st = w.ai_style || {};
      const sty = st.applies ? (st.share >= 0.15 ? `<a class="t-flag${st.share >= 0.5 ? "" : " soft"}" href="#t-${w.key}-est">${approx(st.share)}</a>` : `<span class="t-zero">${approx(st.share)}</span>`)
        : `<span class="t-zero">—</span><span class="t-sub">${st.reason === "language" ? L("Russian only", "только русский") : L("too short", "мало текста")}</span>`;
      return `<tr><td class="t-work"><a href="#t-${w.key}" title="${esc(w.title)}">${esc(calm(w.title))}</a><span class="t-sub t-file">${esc(w.name)}</span>${w.lookalike && w.lookalike.notable ? `<a class="t-sub t-look" href="#t-${w.key}-look">${L("swapped letters", "подменённые буквы")}</a>` : ""}${w.misspell && w.misspell.notable ? `<a class="t-sub t-look" href="#t-${w.key}-spell">${L("words spelled two ways", "одно слово по-разному")}</a>` : ""}${sameFile(w.name).length ? `<a class="t-sub t-look" href="#t-${w.key}-file">${L("one file with another work", "один файл с другой работой")}</a>` : ""}</td>`
        + `<td class="t-n" data-en="Words" data-ru="Слов"><div>${c.words.toLocaleString(lang() === "ru" ? "ru-RU" : "en-GB")}</div></td>`
        + `<td class="t-n" data-en="References" data-ru="Источники"><div>${refs}</div></td><td data-en="AI-use statement" data-ru="Заявление об ИИ"><div>${use}</div></td>`
        + `<td class="t-n" data-en="AI traces" data-ru="Следы ИИ"><div>${sg}</div></td><td class="t-n" data-en="AI-like style, estimate" data-ru="Похоже на ИИ, оценка"><div>${sty}</div></td><td class="t-n" data-en="Matches, estimate" data-ru="Совпадения, оценка"><div>${sim}</div></td><td class="t-n" data-en="Open sources, estimate" data-ru="Открытые источники, оценка"><div>${openCell(w)}</div></td></tr>`;
    }).join("");
    return `<div class="t-scroll"><table class="int t-group"><thead><tr><th>${L("Work", "Работа")}</th><th>${L("Words", "Слов")}</th>`
      + `<th>${L("References", "Источники")}</th><th>${L("AI-use statement", "Заявление об ИИ")}</th><th>${L("AI traces", "Следы ИИ")}</th>`
      + `<th>${L("AI-like style*", "Похоже на ИИ*")}</th><th>${L("Matches in the group*", "Совпадения в группе*")}</th><th>${L("Open sources*", "Открытые источники*")}</th></tr></thead><tbody>${rows}</tbody></table></div>`
      + `<p class="t-star">${L("* Estimates, they can be wrong. What each rests on is in the conclusion for the work below.", "* Оценки, могут ошибаться. На чём каждая основана — в заключении по работе ниже.")}</p>`;
  }

  function itemList(check, keep) {
    const items = (check.items || []).filter(keep);
    if (!items.length) return "";
    return `<ul class="t-items">${items.map((it) => `<li class="st-${esc(it.status)}"><span class="t-raw">${esc(it.label_ru && lang() === "ru" ? it.label_ru : it.label)}</span>`
      + (it.note || it.note_ru ? L(`<span class="t-note">${esc(it.note)}</span>`, `<span class="t-note">${esc(it.note_ru || it.note)}</span>`) : "") + `</li>`).join("")}</ul>`;
  }

  // signs of one kind together: the explanation once, then every quote with where it stands
  // letters swapped for look-alikes from another alphabet, invisible characters: shown only when there are enough
  // a title typed in capitals is shown in ordinary case (the full title stays in the tooltip)
  function calm(t) {
    const letters = (t || "").match(/\p{L}/gu) || [];
    const caps = letters.filter((c) => c !== c.toLowerCase()).length;
    if (letters.length < 12 || caps / letters.length < 0.7) return t;
    const low = t.toLowerCase();
    return low.charAt(0).toUpperCase() + low.slice(1);
  }

  function lookalike(w) {
    const k = w.lookalike;
    if (!k || !k.notable) return "";
    const ex = (a) => a.map((x) => `<code>${esc(x)}</code>`).join(", ");
    const parts = [];
    if (k.mixed_words >= 10) parts.push(`<p>${L(`${k.mixed_words} words contain Latin or Greek letters that look like Russian ones (shown in brackets): ${ex(k.mixed_examples)}.`, `В ${k.mixed_words} ${plural(k.mixed_words, "слове", "словах", "словах")} русские буквы заменены похожими латинскими или греческими (в скобках): ${ex(k.mixed_examples)}.`)}</p>`);
    if (k.invisible >= 10) parts.push(`<p>${L(`${k.invisible} invisible characters inside the text (marked ·): ${ex(k.invisible_examples)}.`, `${k.invisible} ${plural(k.invisible, "невидимый символ", "невидимых символа", "невидимых символов")} внутри текста (отмечены ·): ${ex(k.invisible_examples)}.`)}</p>`);
    return `<h4 id="t-${w.key}-look">${L("Swapped letters and hidden characters", "Подменённые буквы и скрытые символы")}</h4>${parts.join("")}`
      + `<p class="t-note">${L("A known way to get past plagiarism checkers: the text reads normally, but the checker no longer recognises the words. Matching passages and the estimate on this page read the text with the letters put back. A few such words can be keyboard-layout typos; whether it was done on purpose is for you to ask.", "Известный способ обойти проверку на заимствования: текст читается как обычно, но программа не узнаёт слова. Поиск совпадений и оценка на этой странице читают текст с восстановленными буквами. Единичные такие слова бывают опечатками раскладки; было ли это сделано намеренно — решать вам после разговора с автором.")}</p>`;
  }

  // where a quote stands: the chapter and the paragraph in it, or the paragraph of the whole work when no chapters were found
  // a chapter heading typed in capitals, in ordinary case: «ГЛАВА 1. ОБЗОР» -> «Глава 1. Обзор»
  function head(t) {
    const letters = t.replace(/[^A-Za-zА-Яа-яЁё]/g, "");
    if (letters.length < 4 || letters.replace(/[^A-ZА-ЯЁ]/g, "").length / letters.length < 0.7) return t;
    const low = t.toLowerCase().replace(/^(\s*(?:глава|chapter|раздел|часть)\s+[\divx]+\.?\s+)(.)/i, (m, a, b) => a + b.toUpperCase());
    return low.charAt(0).toUpperCase() + low.slice(1);
  }

  function at(x) {
    if (!x || x.paragraph == null) return "";
    return x.part ? L(`${esc(head(x.part))}, paragraph ${x.n}`, `${esc(head(x.part))}, абзац ${x.n}`) : L(`paragraph ${x.paragraph + 1}`, `абзац ${x.paragraph + 1}`);
  }

  // the same word spelled two ways: shown only when there are enough
  function misspell(w) {
    const k = w.misspell;
    if (!k || !k.notable) return "";
    const rows = k.pairs.map((q) => `<li><span class="t-where">${at(q)}</span> ` + (q.unclear
      ? `<code>${esc(q.written)}</code> ${L("and elsewhere", "и в другом месте")} <code>${esc(q.right)}</code> — ${L("equally often; which one is wrong is for you to see", "одинаково часто; какое из написаний неверное, видно при чтении")}`
      : `<code>${esc(q.written)}</code>${q.times > 1 ? ` × ${q.times}` : ""} — ${L("elsewhere, more often", "в другом месте и чаще")} <code>${esc(q.right)}</code>`) + `</li>`).join("");
    return `<h4 id="t-${w.key}-spell">${L("Words spelled two ways", "Одно слово написано по-разному")}</h4>`
      + `<p>${L(`${k.count} words are spelled in one place with a vowel swapped for one that sounds alike (о–а, е–и, е–я, и–я) or with a soft sign after ш, ж, ч, щ, and elsewhere in the work correctly:`, `${k.count} ${plural(k.count, "слово", "слова", "слов")} в одном месте написаны с заменой гласной на похожую по звучанию (о–а, е–и, е–я, и–я) или с мягким знаком после ш, ж, ч, щ, а в другом месте работы — правильно:`)}</p><ul class="t-spell">${rows}</ul>`
      + `<p class="t-note">${L("Slips put in on purpose to make a text look written by a person, or to break matching, look like this; so do the slips of people who spell badly. In 205 theses of 2016–2017 written by people, 77 had at least one such word (mostly terms: «хемилюминисценции»), and only one had six; the page shows the list from six. Misspelled words that occur only once are not found: the program has no dictionary and needs the right spelling in the same work. Such slips do not throw off the estimates above: the style estimate did not change with about one word in 40 misspelled, and copied passages were still found (95–99 %) with about one word in 7 misspelled. Whether it was done on purpose is for you to ask.", "Так выглядят опечатки, вставленные нарочно, чтобы текст казался написанным человеком или чтобы сбить поиск совпадений; так же выглядят ошибки тех, кто просто пишет неграмотно. В 205 дипломах 2016–2017 годов, написанных людьми, хотя бы одно такое слово нашлось в 77 (чаще всего термины: «хемилюминисценции»), шесть — только в одном; список показывается начиная с шести. Слова с ошибкой, которые больше нигде в работе не встречаются, не находятся: словаря у программы нет, правильное написание должно быть в той же работе. Оценки выше такие опечатки не сбивают: оценка по стилю не изменилась, когда ошибкой было испорчено примерно каждое сороковое слово, а скопированные фрагменты находились (95–99 %) и при ошибке примерно в каждом седьмом слове. Было ли это сделано намеренно — решать вам после разговора с автором.")}</p>`;
  }

  function signGroups(signs) {
    const kinds = [];
    for (const s of signs) if (!kinds.includes(s.kind)) kinds.push(s.kind);
    return kinds.map((k) => {
      const d = SIGN[k] || [k, k, "", ""], list = signs.filter((s) => s.kind === k);
      return `<li><p class="t-sign-h"><strong>${L(d[0], d[1])}</strong>${list.length > 1 ? ` <span class="t-where">× ${list.length}</span>` : ""}</p>`
        + `<p class="t-why">${L(d[2], d[3])}</p><ul class="t-quotes">${list.map(signBlock).join("")}</ul></li>`;
    }).join("");
  }

  function signBlock(s) {
    let extra = "";
    if (s.kind === "doi_other_work") {
      const f = (s.fields || []).map((k) => FIELD[k] || [k, k]);
      extra = `<p class="t-note">DOI <code>${esc(s.doi)}</code>. ${L(`Differs: ${f.map((x) => x[0]).join(", ")}.`, `Не совпадает: ${f.map((x) => x[1]).join(", ")}.`)}`
        + (s.registry_title ? ` ${L("In the registry:", "В реестре:")} «${esc(s.registry_title)}».` : "") + `</p>`;
    } else if (s.kind === "doi_not_registered") {
      extra = `<p class="t-note">DOI <code>${esc(s.doi)}</code></p>`;
    }
    const where = s.kind === "doi_not_registered" || s.kind === "doi_other_work" ? L(`reference ${s.n}`, `источник ${s.n}`) : at(s);
    const bot = s.bot ? ` · <strong>${L(`${esc(s.bot)} marker`, `метка ${esc(s.bot)}`)}</strong>` : "";
    return `<li><span class="t-where">${where}${bot}</span>${s.quote ? `<blockquote>${esc(s.quote)}</blockquote>` : `<p class="t-note">${L("The text that came with it has been given another style or deleted.", "Тексту, который с ним пришёл, задали другой стиль, или его удалили.")}</p>`}${extra}</li>`;
  }

  const sameFile = (name) => state.files.filter((f) => f.a === name || f.b === name)
    .map((f) => ({ other: f.a === name ? f.b : f.a, words: f.a === name ? f.a_words : f.b_words, sessions: f.sessions }));

  // what the Word file itself keeps about its making: facts, with the innocent reasons beside them
  function wordFile(w) {
    const f = w.word_file, twins = sameFile(w.name);
    if (!f) return "";
    const day = (d) => new Date(d + "T00:00:00").toLocaleDateString(lang() === "ru" ? "ru-RU" : "en-GB");
    const row = (en, ru, v) => (v == null || v === "" ? "" : `<tr><th scope="row">${L(en, ru)}</th><td>${v}</td></tr>`);
    const big = f.largest_session;
    const ses = big ? L(`${f.sessions}; the largest holds ${pct(big.share)} of the text (${big.words} words)`, `${f.sessions}; в самом большом — ${pct(big.share)} текста (${big.words} ${plural(big.words, "слово", "слова", "слов")})`)
      : L("not recorded in this file", "в этом файле не записаны");
    return `<h4 id="t-${w.key}-file">${L("How the file was made", "Как создавался файл")}</h4>`
      + (twins.length ? `<ul class="t-signs">${twins.map((t) => `<li><p class="t-sign-h"><strong>${L("Grew out of the same file as", "Вырос из одного файла с работой")} ${esc(t.other)}</strong></p><p class="t-why">${L(`${t.words} words of the running text were entered in the same editing sessions (${t.sessions}). Word numbers sessions at random, so the numbers coincide only when a file is copied. Check whether the group was given a form with text: add it under “Text given to the whole group”.`, `${t.words} ${plural(t.words, "слово", "слова", "слов")} основного текста введены в одних и тех же сеансах правки (${t.sessions}). Word нумерует сеансы случайно, поэтому номера совпадают, только если файл скопировали. Проверьте, не выдавали ли группе бланк с текстом: его можно добавить как общий текст.`)}</p></li>`).join("")}</ul>` : "")
      + `<table class="int t-parts t-made"><tbody>`
      + row("Editing sessions", "Сеансов правки", ses)
      + row("Open for editing", "Открыт для правки", f.minutes == null ? "" : f.minutes ? L(`${f.minutes} min`, `${f.minutes} мин`) : L("0 min: not counted or reset", "0 мин: не считалось или сброшено"))
      + row("Saved", "Сохранялся", f.savings ? L(`${f.savings} ${f.savings === 1 ? "time" : "times"}`, `${f.savings} ${plural(f.savings, "раз", "раза", "раз")}`) : "")
      + row("Created and last changed", "Создан и изменён", f.created && f.modified ? `${day(f.created)} — ${day(f.modified)}` : "")
      + row("Author in the file", "Автор в файле", esc(f.author))
      + row("Last saved by", "Последним сохранил", esc(f.last_saved_by))
      + row("Program", "Программа", esc(f.application))
      + row("Pasted from a web page", "Вставлено с веб-страницы", f.web_styles.length ? L(`${f.web_styles.reduce((a, s) => a + s.words, 0)} words. Gemini leaves this style, and so do some other sites.`, `${f.web_styles.reduce((a, s) => a + s.words, 0)} сл. Такой стиль оставляет Gemini, но и некоторые другие сайты.`) : "")
      + `</tbody></table>`
      + (f.fast ? `<p>${L(`${f.words} words in ${f.minutes} minutes is faster than anyone types: the text was pasted or brought from another file. Ask to see the drafts.`, `${f.words} ${plural(f.words, "слово", "слова", "слов")} за ${f.minutes} мин — быстрее, чем можно набрать: текст вставлен или перенесён из другого файла. Попросите показать черновики.`)}</p>` : "")
      + `<p class="t-note">${L("These are records of the file, not a sign of guilt. One large session is common when a student puts finished chapters together; minutes are lost when a file is saved anew or sent through a messenger. Google Docs and LibreOffice keep no sessions.", "Это записи самого файла, а не признак вины. Один большой сеанс бывает, когда студент собирает готовые главы в один файл; минуты теряются, если файл сохранить заново или переслать через мессенджер. Google Документы и LibreOffice сеансов не хранят.")}</p>`;
  }

  // questions for the talk, each tied to a place in the work; those that follow from the comparison come with it
  const questionsOf = (w) => state.questions[w.key] || w.questions || [];
  function questionBlock(w) {
    const qs = questionsOf(w);
    if (!qs.length) return "";
    const item = (q) => `<li><p class="t-q">${L(esc(q.en), esc(q.ru))}</p>`
      + (q.quote ? `<p class="t-where">${q.kind === "source" ? L(`source ${q.ref} in the list`, `источник ${q.ref} в списке`) : q.ref ? L(`reference ${q.ref}`, `источник ${q.ref}`) : q.kind === "letters" ? L("words with swapped letters", "слова с подменёнными буквами") : at(q)}</p><blockquote>${esc(q.quote)}</blockquote>` : "")
      + `<p class="t-q-why">${L("Why ask:", "Почему этот вопрос:")} ${L(esc(q.why_en), esc(q.why_ru))}</p></li>`;
    const group = (g, en, ru) => { const l = qs.filter((q) => q.group === g); return l.length ? `<li class="t-q-group"><p class="t-q-h">${L(en, ru)}</p><ol start="${qs.indexOf(l[0]) + 1}">${l.map(item).join("")}</ol></li>` : ""; };
    return `<h4 id="t-${w.key}-ask">${L("Questions for the student", "Вопросы студенту")}</h4>`
      + `<p class="t-note">${L("Chosen by fixed rules, without a language model: strike out the ones that miss and add your own. An honest author answers them easily; a wrong answer proves nothing by itself.", "Выбраны по правилам, без нейросети: лишние вычеркните, свои добавьте. Честному автору ответить нетрудно; неудачный ответ сам по себе ничего не доказывает.")}</p>`
      + `<ul class="t-qs">${group("content", "About the work", "По содержанию")}${group("finding", "About what the check found", "По находкам проверки")}</ul>`
      + `<p class="t-q-print"><button type="button" class="link-btn" data-ask="${w.key}">${L("Print the question sheet", "Распечатать лист с вопросами")}</button> <span class="t-where">${L("without the reasons, with room for answers", "без причин, с местом для ответов")}</span></p>`;
  }
  // the sheet alone: everything else on the page is hidden while it prints
  function printQuestions(key) {
    const card = $("t-" + key), root = document.documentElement;
    card.classList.add("t-asked"); root.classList.add("t-ask-print");
    window.addEventListener("afterprint", () => { card.classList.remove("t-asked"); root.classList.remove("t-ask-print"); }, { once: true });
    window.print();
  }

  // the style estimate chapter by chapter: where in the work the AI-like text is
  function byPart(st) {
    const b = st.by_part || [];
    if (b.length < 2) return "";
    return `<table class="int t-parts"><caption>${L("By chapter", "По главам")}</caption><thead><tr><th>${L("Chapter", "Глава")}</th><th>${L("Words", "Слов")}</th><th>${L("Reads like AI*", "Похоже на ИИ*")}</th></tr></thead><tbody>`
      + b.map((r) => `<tr><td>${esc(head(r.title))}</td><td class="t-n">${r.words.toLocaleString(lang() === "ru" ? "ru-RU" : "en-GB")}</td><td class="t-n">${r.share >= 0.15 ? `<strong>${approx(r.share)}</strong>` : approx(r.share)}</td></tr>`).join("")
      + `</tbody></table><p class="t-star">${L("* In a chapter of a few hundred words the figure is less reliable than for the whole work.", "* В главе из нескольких сотен слов цифра менее надёжна, чем по всей работе.")}</p>`;
  }

  // the two figures teachers ask for, each marked as an estimate with what it rests on
  function estimates(w) {
    const all = state.shares[w.name] || 0, others = state.results.length > 1 || state.sources.length;
    const sim = others
      ? `<p><strong>${L(`Matches: ${approx(all)}`, `Совпадения: ${approx(all)}`)}</strong> ${L("of the text is found in other works of the group or in the comparison texts (passages of eight or more words in a row, or of 15 or more with endings and some words changed; quotations, the title page and the reference list are not counted).", "текста найдено в других работах группы или в текстах для сравнения (фрагменты от восьми слов подряд или от 15 слов с изменёнными окончаниями и отдельными словами; цитаты, титульный лист и список источников не считаются).")}</p>`
      : `<p><strong>${L("Matches:", "Совпадения:")}</strong> ${L("nothing to compare with yet. Add the other works of the group or comparison texts.", "сравнивать пока не с чем. Добавьте другие работы группы или тексты для сравнения.")}</p>`;
    const st = w.ai_style || {};
    let sty;
    if (!st.applies) {
      sty = `<p><strong>${L("AI-like style:", "Похоже на ИИ по стилю:")}</strong> ${st.reason === "language" ? L("not estimated: the estimate works for Russian text only.", "не оценивается: оценка работает только для русского текста.") : L("not estimated: too little running text (under 120 words).", "не оценивается: слишком мало текста (меньше 120 слов).")}</p>`;
    } else {
      const lvl = st.share < 0.15
        ? L("Within the error: human texts get such figures too.", "В пределах ошибки: такие значения получают и тексты, написанные людьми.")
        : st.share < 0.5
          ? L("Part of the text reads like chatbot output. The pieces are below: read them yourself.", "Часть текста по стилю похожа на ответы чат-ботов. Фрагменты ниже — прочитайте их сами.")
          : L("Most of the text reads like chatbot output. That is not proof: talk to the student about how the work was done.", "Бóльшая часть текста по стилю похожа на ответы чат-ботов. Это не доказательство: поговорите со студентом о том, как шла работа.");
      const fl = st.flagged || [];
      sty = `<p><strong>${L(`AI-like style: ${approx(st.share)}`, `Похоже на ИИ по стилю: ${approx(st.share)}`)}</strong> ${L(`of the text (${st.flagged_words} of ${st.words} words)${st.share >= 0.15 ? `, probably between ${Math.round(st.range[0] * 100)} and ${Math.round(st.range[1] * 100)} %` : ""}.`, `текста (${st.flagged_words} из ${st.words} слов)${st.share >= 0.15 ? `, вероятнее всего от ${Math.round(st.range[0] * 100)} до ${Math.round(st.range[1] * 100)} %` : ""}.`)} ${lvl}</p>`
        + (fl.length ? `<details class="t-more" id="t-${w.key}-sty"><summary>${L(`Pieces that read like AI (${fl.length})`, `Фрагменты, похожие на текст ИИ (${fl.length})`)}</summary>${fl.map((f) => `${f.paragraph != null ? `<p class="t-where">${at(f)}</p>` : ""}<blockquote>${esc(f.text)}</blockquote>`).join("")}</details>` : "") + byPart(st);
    }
    const how = L("How the style estimate is made: a small model compares the style of the text, 150 words at a time, with texts by people (abstracts and introductions of Russian articles published before 2022 and theses of 2016–2021) and by AI (Claude, ChatGPT, YandexGPT Alice, GigaChat). The figure is the share of words in passages that read like AI. How accurate it is, on works the model had not seen. Real theses with AI sections put in, so that the true share is known: the figure was off by 4 points on average, and by no more than 10 in 92 of 100 works, in food science, biology and chemistry as in other fields (economics, law, teaching, engineering); in short works (1,200 words) by 5 points. Works written by people: in 271 theses of 2016–2021 it marked 0.8 % of the words, and no thesis reached 15 % (the highest was 11 %). Where it fails: AI text written to imitate one particular student was marked by 71 % (18 passages), and that of the strongest model by half (5 passages); if a person and an AI alternate sentence by sentence, the figure is too high; separate short passages by people are sometimes marked whole (15 of 500 pieces of article introductions). AI text rewritten by a person by hand, and new chatbots, were not tested. Do not decide on this figure alone.",
      "Как получена оценка по стилю: небольшая модель сравнивает стиль текста, по 150 слов за раз, с текстами людей (аннотации и введения русских статей, опубликованных до 2022 года, и дипломы 2016–2021 годов) и ИИ (Claude, ChatGPT, YandexGPT — Алиса, GigaChat). Цифра — доля слов во фрагментах, похожих на текст ИИ. Насколько она точна — на работах, которых модель не видела. Настоящие дипломы, куда вставлены куски ИИ, поэтому верная доля известна: цифра ошибалась в среднем на 4 пункта и не больше чем на 10 в 92 работах из 100 — и в пищевой науке, биологии и химии, и в других областях (экономика, право, педагогика, техника); в коротких работах (1200 слов) — на 5 пунктов. Работы людей: в 271 дипломе 2016–2021 годов она отметила 0,8 % слов, и ни один диплом не набрал 15 % (наибольшая доля — 11 %). Где она подводит: текст ИИ, написанный в подражание конкретному студенту, отмечался на 71 % (18 фрагментов), а у самой сильной модели — наполовину (5 фрагментов); если человек и ИИ чередуются через предложение, цифра завышена; отдельные короткие тексты людей иногда отмечаются целиком (15 из 500 фрагментов введений статей). Не проверялись текст ИИ, переписанный человеком вручную, и новые чат-боты. Не принимайте решение только по этой цифре.");
    return `<div class="t-est" id="t-${w.key}-est"><h4>${L("Estimates — they can be wrong", "Оценки — могут ошибаться")}</h4>${sty}${sim}<p class="t-how">${how}</p></div>`;
  }

  function workBlock(w, i) {
    const all = matchesOf(w.name).sort((a, b) => b.share - a.share);
    const c = w.composition, ms = all.filter(notable), minor = all.filter((m) => !notable(m));
    const yrs = c.years ? L(`years ${c.years.min}–${c.years.max}, median ${c.years.median}`, `годы ${c.years.min}–${c.years.max}, медиана ${c.years.median}`) : "";
    const has = (k, en, ru) => `<li class="${c.has[k] ? "yes" : "no"}">${c.has[k] ? "" : `<b>${L("missing:", "нет:")}</b> `}${L(en, ru)}</li>`;
    const refsNeed = itemList(w.references, (it) => it.status !== "pass");
    const citNeed = itemList(w.citations, (it) => it.status !== "pass");
    const numNeed = (w.numbers || []).map((n) => itemList(n, (it) => it.status === "fail" || it.status === "warn")).join("");
    const aiItem = w.ai_use.item;
    const aiText = aiItem ? L(esc(aiItem.note), esc(aiItem.note_ru || aiItem.note)) : "";
    const signs = w.ai_signs;
    return `<section class="t-work-card" id="t-${w.key}" tabindex="-1">
<h3>${esc(calm(w.title))}</h3><p class="t-file">${esc(w.name)}</p>
${questionsOf(w).length ? `<p class="t-jump"><a href="#t-${w.key}-ask">${L(`Questions for the student (${questionsOf(w).length})`, `Вопросы студенту (${questionsOf(w).length})`)}</a></p>` : ""}
${w.from_pdf ? `<p class="t-pdf">${L("Read from a PDF: tables, superscript citations and headings are recognised less reliably than in a Word file.", "Прочитано из PDF: таблицы, надстрочные ссылки и заголовки распознаются хуже, чем в файле Word.")}</p>` : ""}
${estimates(w)}
<div class="t-grid">
<div><h4>${L("Composition", "Состав")}</h4>
<p>${L(`${c.words} words in the text, ${c.tables} ${c.tables === 1 ? "table" : "tables"}, ${c.figures} ${c.figures === 1 ? "figure" : "figures"} by caption.`, `${c.words} ${plural(c.words, "слово", "слова", "слов")} в тексте, таблиц ${c.tables}, рисунков по подписям ${c.figures}.`)}</p>
<ul class="t-has">${has("introduction", "introduction", "введение")}${has("conclusion", "conclusion", "заключение или выводы")}${has("references", "reference list", "список источников")}</ul>
${c.headings.length ? `<details class="t-heads" id="t-${w.key}-heads"><summary>${L(`Headings found (${c.headings.length})`, `Найденные заголовки (${c.headings.length})`)}</summary><ol>${c.headings.map((h) => `<li>${esc(h)}</li>`).join("")}</ol></details>` : ""}
</div>
<div><h4>${L("References", "Источники")}</h4>
<p>${L(`${c.references} in the list, ${c.references_with_doi} with a DOI${yrs ? "; " : ""}`, `${c.references} в списке, с DOI ${c.references_with_doi}${yrs ? "; " : ""}`)}${yrs}.</p>
<p class="t-note">${L(esc(w.references.summary), esc(w.references.summary_ru || w.references.summary))}</p>
${refsNeed ? `<details class="t-more" id="t-${w.key}-refs"><summary>${L("References to look at", "Источники, на которые стоит посмотреть")}</summary>${refsNeed}</details>` : ""}
<p class="t-note">${L(esc(w.citations.summary), esc(w.citations.summary_ru || w.citations.summary))}</p>
${citNeed ? `<details class="t-more" id="t-${w.key}-cit"><summary>${L("Citations in the text", "Ссылки в тексте")}</summary>${citNeed}</details>` : ""}
</div>
</div>
<h4>${L("Statement on the use of AI", "Заявление об использовании ИИ")}</h4>
${w.ai_use.found ? `<p>${aiText}</p>` : `<p><span class="t-no">${L("Not found.", "Не найдено.")}</span> ${L("The work does not say whether AI tools were used. If your course requires it, ask for one.", "В работе не сказано, использовались ли инструменты ИИ. Если в вашем курсе это требуется, попросите добавить.")}</p>`}
<h4 id="t-${w.key}-signs">${L("Chatbot traces and doubtful references", "Следы чат-бота и сомнительные ссылки")}</h4>
${signs.length ? `<ul class="t-signs">${signGroups(signs)}</ul>` : `<p>${L("None found. That does not mean AI was not used: edited text leaves no traces.", "Не найдено. Это не значит, что ИИ не использовался: отредактированный текст следов не оставляет.")}</p>`}
${lookalike(w)}
${misspell(w)}
${wordFile(w)}
${numNeed ? `<h4>${L("Numbers", "Числа")}</h4>${numNeed}` : ""}
<h4 id="t-${w.key}-sim">${L("Matching passages", "Совпадающие фрагменты")}</h4>
${ms.length || minor.length ? ms.concat(minor).map((m, k) => (k === ms.length && minor.length ? `<p class="t-where">${L(`Stock phrases, under 1 % of the paper each (${minor.length}):`, `Устойчивые обороты, меньше 1 % работы в каждом случае (${minor.length}):`)}</p>` : "") + `<details class="t-pair${notable(m) ? "" : " minor"}" id="t-${w.key}-p${k}"><summary><span class="t-share">${pct(m.share)}</span> ${L("of this work matches", "этой работы совпадает с")} ${m.isSource ? L("comparison text", "текстом для сравнения") : ""} <strong>${esc(m.other)}</strong> <span class="t-where">${L(`${m.passages.length} ${m.passages.length === 1 ? "passage" : "passages"}`, `${m.passages.length} ${plural(m.passages.length, "фрагмент", "фрагмента", "фрагментов")}`)}</span></summary>`
      + m.passages.map((p) => `<div class="t-passage">${at(p.mineAt) ? `<p class="t-where">${at(p.mineAt)}</p>` : ""}<blockquote>${esc(p.mine)}</blockquote><p class="t-where">${L(`${p.words} words${p.edited ? ", edited: endings or words differ" : ""}; in ${esc(m.other)}${at(p.theirsAt) ? `, ${at(p.theirsAt)}` : ""}:`, `${p.words} ${plural(p.words, "слово", "слова", "слов")}${p.edited ? ", с правками: окончания или слова отличаются" : ""}; в ${esc(m.other)}${at(p.theirsAt) ? `, ${at(p.theirsAt)}` : ""}:`)}</p><blockquote class="theirs">${esc(p.theirs)}</blockquote></div>`).join("") + `</details>`).join("")
      : `<p>${state.results.length > 1 || state.sources.length ? L("No passage of eight or more words in a row, nor an edited one of 15 or more, matches another work or comparison text (quotations in quotation marks are not counted).", "Ни один фрагмент из восьми и более слов подряд или правленый фрагмент от 15 слов не совпадает с другими работами и текстами для сравнения (цитаты в кавычках не считаются).") : L("Add more works or comparison texts to look for matching passages.", "Чтобы искать совпадения, добавьте ещё работы или тексты для сравнения.")}</p>`}
${openBlock(w)}
<div class="t-ask">${questionBlock(w)}</div>
</section>`;
  }

  function render() {
    const out = $("t-out");
    const open = new Set([...out.querySelectorAll("details[open]")].map((d) => d.id));
    const fails = state.failed.length ? `<p class="t-failed">${L("Not read:", "Не прочитаны:")} ${state.failed.map((f) => `${esc(f.name)} (${esc(f.message.split("\n").filter(Boolean).pop())})`).join("; ")}</p>` : "";
    if (!state.results.length) { out.innerHTML = fails ? `<h2>${L("Conclusions", "Заключения")}</h2>${fails}` : ""; return; }
    out.innerHTML = `<div class="t-out-head"><h2>${L("Conclusions", "Заключения")}</h2>`
      + `<p class="t-stamp">${esc(state.checkedAt)} · <span id="t-version-out">${esc($("t-version").textContent)}</span></p>`
      + `<div class="t-actions"><button type="button" class="link-btn" id="t-print">${L("Print or save as PDF", "Распечатать или сохранить в PDF")}</button>`
      + `<button type="button" class="link-btn" id="t-csv">${L("Download the table for Excel (CSV)", "Скачать таблицу для Excel (CSV)")}</button>`
      + `<button type="button" class="link-btn" id="t-json">${L("Download the data (JSON)", "Скачать данные (JSON)")}</button></div></div>`
      + `<p class="t-reminder">${L("These are findings to discuss with the student, not a verdict. A trace shows where to look; only the student can explain how the text was written.", "Это находки для разговора со студентом, а не приговор. След показывает, куда посмотреть; как написан текст, может объяснить только студент.")}</p>`
      + fails + openPanel() + groupTable() + state.results.map(workBlock).join("");
    open.forEach((id) => { const d = id && document.getElementById(id); if (d) d.open = true; });
    $("t-print").addEventListener("click", () => window.print());
    out.querySelectorAll("[data-ask]").forEach((b) => b.addEventListener("click", () => printQuestions(b.dataset.ask)));
    $("t-json").addEventListener("click", download);
    $("t-csv").addEventListener("click", downloadCsv);
    const go = $("t-open-go"), stop = $("t-open-stop");
    if (go) { go.disabled = pumping; go.addEventListener("click", searchOpen); }
    if (stop) stop.addEventListener("click", () => { const r = state.openRun; if (r) { r.stop = true; r.abort.abort(); } });
    $("t-open-key").addEventListener("input", (e) => { state.openKey = e.target.value.trim(); });
  }

  // the group table as a file for a department record: one row per work, semicolons and a BOM so Excel opens it in Russian locales
  function csvRows() {
    const ru = lang() === "ru";
    const num = (x) => (x == null ? "" : ru ? String(x).replace(".", ",") : String(x));
    const share = (x) => (x == null ? "" : num(Math.round(x * 100)));
    const head = ru
      ? ["Файл", "Название", "Слов", "Источников", "С DOI", "DOI совпали", "DOI расходятся", "Проверить вручную", "Заявление об ИИ", "Следов чат-бота и сомнительных ссылок", "Подменённые буквы", "Одно слово написано по-разному", "Похоже на ИИ по стилю, % (оценка)", "Совпадения с другими работами, % (оценка)", "Больше всего совпадений с", "Найдено в открытых источниках, % (оценка)", "Поиск в открытых источниках", "Сеансов правки в файле", "Минут правки", "Один файл с", "Проверено", "Программа"]
      : ["File", "Title", "Words", "References", "With DOI", "DOI match", "DOI differ", "Check by hand", "AI-use statement", "Chatbot traces and doubtful references", "Swapped letters", "Words spelled two ways", "AI-like style, % (estimate)", "Matches with other works, % (estimate)", "Most matches with", "Found in open sources, % (estimate)", "Search in open sources", "Editing sessions in the file", "Minutes of editing", "One file with", "Checked", "Tool"];
    const openCsv = (w) => {
      const r = state.open[w.key];
      if (!r) return ["", ru ? "не запускался" : "not run"];
      if (!r.applies) return ["", ru ? "мало текста" : "too short"];
      return [share(openShare(r)), r.share == null ? (ru ? "только Википедия" : "Wikipedia only") : r.again ? (ru ? "частично" : "in part") : (ru ? "выполнен" : "done")];
    };
    const rows = state.results.map((w) => {
      const c = w.composition, rc = refCounts(w) || {}, st = w.ai_style || {};
      const top = matchesOf(w.name).filter(notable).sort((a, b) => b.share - a.share)[0];
      return [w.name, w.title, c.words, c.references, c.references_with_doi, rc.match ?? "", rc.mismatch ?? "", rc.manual ?? "",
        w.ai_use.found ? (ru ? "есть" : "yes") : (ru ? "нет" : "no"), w.ai_signs.length,
        w.lookalike && w.lookalike.notable ? (ru ? "да" : "yes") : (ru ? "нет" : "no"),
        w.misspell ? (w.misspell.notable ? w.misspell.count : (ru ? "нет" : "no")) : "",
        st.applies ? share(st.share) : (st.reason === "language" ? (ru ? "только для русского" : "Russian only") : (ru ? "мало текста" : "too short")),
        top ? share(state.shares[w.name] || 0) : "0", top ? top.other : "", ...openCsv(w), w.word_file && w.word_file.largest_session ? w.word_file.sessions : "", w.word_file ? w.word_file.minutes ?? "" : "", sameFile(w.name).map((t) => t.other).join(", "), state.checkedAt, $("t-version").textContent];
    });
    const cell = (v) => { const t = String(v ?? ""); return /[";\n\r]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t; };
    return [head, ...rows].map((r) => r.map(cell).join(";")).join("\r\n");
  }

  function downloadCsv() {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["\ufeff" + csvRows()], { type: "text/csv;charset=utf-8" }));
    a.download = "jvar-teachers-" + new Date().toISOString().slice(0, 10) + ".csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  function download() {
    const data = { tool: $("t-version").textContent, checked_at: new Date().toISOString(), works: state.results, matches: state.matches, match_shares: state.shares, same_file: state.files, questions: Object.fromEntries(state.results.map((w) => [w.name, questionsOf(w)])), open_sources: Object.fromEntries(state.results.filter((w) => state.open[w.key]).map((w) => [w.name, state.open[w.key]])), not_read: state.failed };
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 1)], { type: "application/json" }));
    a.download = "jvar-teachers-" + new Date().toISOString().slice(0, 10) + ".json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  // ------------------------------------------------------------------ wiring
  function init() {
    if (!$("t-works")) return;
    wireDrop($("t-drop"), $("t-works"), "works");
    wireDrop($("t-drop-src"), $("t-sources"), "sources");
    wireDrop($("t-drop-com"), $("t-common"), "common");
    document.addEventListener("click", (e) => {
      const b = e.target.closest("button[data-kind]");
      if (b) remove(b.dataset.kind, b.dataset.id);
    });
    // switching the registry lookup checks the papers again
    $("t-online").addEventListener("change", () => {
      items.works.forEach((it) => { if (it.status === "done" || it.status === "failed") it.status = "queued"; });
      renderFiles(); if (items.works.length) pump();
    });
    window.addEventListener("beforeprint", () => document.querySelectorAll("#t-out details").forEach((d) => { d.dataset.wasOpen = d.open ? "1" : ""; d.open = true; }));
    window.addEventListener("afterprint", () => document.querySelectorAll("#t-out details").forEach((d) => { d.open = d.dataset.wasOpen === "1"; }));
    // results contain both languages; numbers formatted for the language are redrawn when it changes
    new MutationObserver(() => { if (state.results.length) render(); renderFiles(); })
      .observe(document.documentElement, { attributes: true, attributeFilter: ["data-lang"] });
    renderFiles();
  }
  window.JVARTeach = { pdfText, unshift };   // for the browser test (tests/teach/)
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
