/* Teachers' page (teachers.html): student works are checked in this browser by jvar-verify running in a worker
   (assets/teach-worker.js, Pyodide). Nothing is uploaded; only DOIs from the reference lists go to the registries.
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
  const state = { results: [], matches: [], shares: {}, failed: [], checkedAt: "", sources: items.sources };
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
  async function pdfText(file) {
    const pdfjs = await import(PDFJS + "pdf.min.mjs");
    pdfjs.GlobalWorkerOptions.workerSrc = PDFJS + "pdf.worker.min.mjs";
    const doc = await pdfjs.getDocument({ data: new Uint8Array(await file.arrayBuffer()) }).promise;
    const paras = [];
    let cur = "", prev = null, chars = 0;
    const end = () => { if (cur.trim()) paras.push(cur.trim()); cur = ""; };
    for (let n = 1; n <= doc.numPages; n++) {
      const tc = await (await doc.getPage(n)).getTextContent();
      // lines: items on one baseline
      const lines = [];
      for (const it of tc.items) {
        if (!("str" in it)) continue;
        const x = it.transform[4], y = it.transform[5], h = Math.abs(it.transform[3]) || it.height || 10;
        const last = lines[lines.length - 1];
        if (last && Math.abs(last.y - y) < h * 0.5) { last.text += (it.str && !/\s$/.test(last.text) && !/^\s/.test(it.str) && x > last.right + h * 0.15 ? " " : "") + it.str; last.right = x + it.width; }
        else if (it.str.trim()) lines.push({ text: it.str, x, y, h, right: x + it.width });
      }
      const body = lines.filter((l) => !/^\s*[-–—]?\s*\d{1,4}\s*[-–—]?\s*$/.test(l.text));   // page numbers
      if (!body.length) continue;
      const gaps = body.slice(1).map((l, i) => body[i].y - l.y).filter((g) => g > 0).sort((a, b) => a - b);
      const gap = gaps.length ? gaps[Math.floor(gaps.length / 2)] : 14;
      const left = Math.min(...body.map((l) => l.x)), right = Math.max(...body.map((l) => l.right));
      body.forEach((l, i) => {
        const t = l.text.replace(/\s+/g, " ").trim();
        chars += t.length;
        const prevOnPage = i > 0 ? body[i - 1] : null;
        let brk = false;
        if (prevOnPage) {
          const g = prevOnPage.y - l.y;
          const hs = Math.min(l.h, prevOnPage.h);
          brk = g > gap * 1.45 || g < 0                                 // a wider gap, or a jump up (next column)
            || Math.abs(l.h - prevOnPage.h) > hs * 0.12                    // another type size: a heading
            || prevOnPage.right < left + (right - left) * 0.6              // a short line: a heading or a paragraph's end
            || l.x > left + l.h * 0.8 && l.x - left < (right - left) * 0.3 // first-line indent
            || prevOnPage.right < left + (right - left) * 0.8 && /[.!?:»"”)]$/.test(prevOnPage.text.trim()); // a short last line
        } else if (prev) {
          brk = /[.!?:]$/.test(cur.trim()) || prev.short                 // across pages: after a full stop, a short line
            || Math.abs(l.h - prev.h) > Math.min(l.h, prev.h) * 0.12;      // or another type size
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
    worker = new Worker(new URL("teach-worker.js?v=0.6.52", SELF), { type: "module" });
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
  async function pump() {
    if (pumping) return;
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
        try { const r = (await ask({ type: "compare", keys, sources: src, common: com })).matches; state.matches = r.pairs; state.shares = r.shares; }
        catch (e) { state.matches = []; state.shares = {}; }
      } else { state.matches = []; state.shares = {}; }
      sync(); render();
    }
    pumping = false;
    $("t-status").classList.remove("busy");
    const n = state.results.length, f = state.failed.length;
    if (n || f) status(`Done: ${n} ${n === 1 ? "paper" : "papers"} checked${f ? `, ${f} not read` : ""}. Add more files at any time.`,
                       `Готово: ${plural(n, "проверена", "проверены", "проверено")} ${n} ${plural(n, "работа", "работы", "работ")}${f ? `, не прочитано: ${f}` : ""}. Файлы можно добавлять в любой момент.`);
    else status("");
  }

  // ------------------------------------------------------------------ results
  function matchesOf(name) {
    return state.matches.filter((m) => m.a === name || m.b === name).map((m) => m.a === name
      ? { other: m.b, isSource: m.b_is_source, share: m.share_a, shareOther: m.share_b, passages: m.passages.map((p) => ({ words: p.words, mine: p.a, theirs: p.b })) }
      : { other: m.a, isSource: false, share: m.share_b, shareOther: m.share_a, passages: m.passages.map((p) => ({ words: p.words, mine: p.b, theirs: p.a })) });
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
      return `<tr><td class="t-work"><a href="#t-${w.key}" title="${esc(w.title)}">${esc(calm(w.title))}</a><span class="t-sub t-file">${esc(w.name)}</span>${w.lookalike && w.lookalike.notable ? `<a class="t-sub t-look" href="#t-${w.key}-look">${L("swapped letters", "подменённые буквы")}</a>` : ""}</td>`
        + `<td class="t-n" data-en="Words" data-ru="Слов"><div>${c.words.toLocaleString(lang() === "ru" ? "ru-RU" : "en-GB")}</div></td>`
        + `<td class="t-n" data-en="References" data-ru="Источники"><div>${refs}</div></td><td data-en="AI-use statement" data-ru="Заявление об ИИ"><div>${use}</div></td>`
        + `<td class="t-n" data-en="AI traces" data-ru="Следы ИИ"><div>${sg}</div></td><td class="t-n" data-en="AI-like style, estimate" data-ru="Похоже на ИИ, оценка"><div>${sty}</div></td><td class="t-n" data-en="Matches, estimate" data-ru="Совпадения, оценка"><div>${sim}</div></td></tr>`;
    }).join("");
    return `<div class="t-scroll"><table class="int t-group"><thead><tr><th>${L("Work", "Работа")}</th><th>${L("Words", "Слов")}</th>`
      + `<th>${L("References", "Источники")}</th><th>${L("AI-use statement", "Заявление об ИИ")}</th><th>${L("AI traces", "Следы ИИ")}</th>`
      + `<th>${L("AI-like style*", "Похоже на ИИ*")}</th><th>${L("Matches*", "Совпадения*")}</th></tr></thead><tbody>${rows}</tbody></table></div>`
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
    const where = s.n ? L(`reference ${s.n}`, `источник ${s.n}`) : L(`paragraph ${s.paragraph + 1}`, `абзац ${s.paragraph + 1}`);
    const bot = s.bot ? ` · <strong>${L(`${esc(s.bot)} marker`, `метка ${esc(s.bot)}`)}</strong>` : "";
    return `<li><span class="t-where">${where}${bot}</span><blockquote>${esc(s.quote)}</blockquote>${extra}</li>`;
  }

  // the two figures teachers ask for, each marked as an estimate with what it rests on
  function estimates(w) {
    const all = state.shares[w.name] || 0, others = state.results.length > 1 || state.sources.length;
    const sim = others
      ? `<p><strong>${L(`Matches: ${approx(all)}`, `Совпадения: ${approx(all)}`)}</strong> ${L("of the text is found in other works of the group or in the comparison texts (passages of eight or more words; quotations, the title page and the reference list are not counted).", "текста найдено в других работах группы или в текстах для сравнения (фрагменты от восьми слов подряд; цитаты, титульный лист и список источников не считаются).")} ${L("The internet and plagiarism databases are not searched: only the files added here.", "Интернет и базы Антиплагиата не проверяются — только добавленные сюда файлы.")}</p>`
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
        + (fl.length ? `<details class="t-more" id="t-${w.key}-sty"><summary>${L(`Pieces that read like AI (${fl.length})`, `Фрагменты, похожие на текст ИИ (${fl.length})`)}</summary>${fl.map((f) => `<blockquote>${esc(f.text)}</blockquote>`).join("")}</details>` : "");
    }
    const how = L("How the style estimate is made: a small model compares the style of the text, 150 words at a time, with texts by people (abstracts of Russian articles published before 2022 and theses of 2016–2017) and by AI (Claude, ChatGPT, YandexGPT Alice, GigaChat). The figure is the share of words in passages that read like AI. How accurate it is, on works the model had not seen. Real theses with AI sections put in, so that the true share is known: in food science, biology and chemistry the figure was off by 3 points on average, and by no more than 10 in 95 of 100 works; in short works (1,200 words) by 5 points; in other fields (economics, law, teaching, engineering) by 7 points, and there it is usually too low. Works written by people: in 148 theses of 2016–2017 it marked 0.8 % of the words, and no thesis reached 15 % (the highest was 14 %). Where it fails: AI text written to imitate one particular student was marked only by half (12 passages); if a person and an AI alternate sentence by sentence, the figure is too high; separate short passages by people are sometimes marked whole (5 of 215 introductions of articles). AI text rewritten by a person by hand, and new chatbots, were not tested. Do not decide on this figure alone.",
      "Как получена оценка по стилю: небольшая модель сравнивает стиль текста, по 150 слов за раз, с текстами людей (аннотации русских статей, опубликованных до 2022 года, и дипломы 2016–2017 годов) и ИИ (Claude, ChatGPT, YandexGPT — Алиса, GigaChat). Цифра — доля слов во фрагментах, похожих на текст ИИ. Насколько она точна — на работах, которых модель не видела. Настоящие дипломы, куда вставлены куски ИИ, поэтому верная доля известна: в пищевой науке, биологии и химии цифра ошибалась в среднем на 3 пункта и не больше чем на 10 в 95 работах из 100; в коротких работах (1200 слов) — на 5 пунктов; в других областях (экономика, право, педагогика, техника) — на 7 пунктов, и там она обычно занижена. Работы людей: в 148 дипломах 2016–2017 годов она отметила 0,8 % слов, и ни один диплом не набрал 15 % (наибольшая доля — 14 %). Где она подводит: текст ИИ, написанный в подражание конкретному студенту, отмечался лишь наполовину (12 фрагментов); если человек и ИИ чередуются через предложение, цифра завышена; отдельные короткие тексты людей иногда отмечаются целиком (5 из 215 введений статей). Не проверялись текст ИИ, переписанный человеком вручную, и новые чат-боты. Не принимайте решение только по этой цифре.");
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
${numNeed ? `<h4>${L("Numbers", "Числа")}</h4>${numNeed}` : ""}
<h4 id="t-${w.key}-sim">${L("Matching passages", "Совпадающие фрагменты")}</h4>
${ms.length || minor.length ? ms.concat(minor).map((m, k) => (k === ms.length && minor.length ? `<p class="t-where">${L(`Stock phrases, under 1 % of the paper each (${minor.length}):`, `Устойчивые обороты, меньше 1 % работы в каждом случае (${minor.length}):`)}</p>` : "") + `<details class="t-pair${notable(m) ? "" : " minor"}" id="t-${w.key}-p${k}"><summary><span class="t-share">${pct(m.share)}</span> ${L("of this work matches", "этой работы совпадает с")} ${m.isSource ? L("comparison text", "текстом для сравнения") : ""} <strong>${esc(m.other)}</strong> <span class="t-where">${L(`${m.passages.length} ${m.passages.length === 1 ? "passage" : "passages"}`, `${m.passages.length} ${plural(m.passages.length, "фрагмент", "фрагмента", "фрагментов")}`)}</span></summary>`
      + m.passages.map((p) => `<div class="t-passage"><blockquote>${esc(p.mine)}</blockquote><p class="t-where">${L(`${p.words} words; in ${esc(m.other)}:`, `${p.words} ${plural(p.words, "слово", "слова", "слов")}; в ${esc(m.other)}:`)}</p><blockquote class="theirs">${esc(p.theirs)}</blockquote></div>`).join("") + `</details>`).join("")
      : `<p>${state.results.length > 1 || state.sources.length ? L("No passage of eight or more words in a row matches another work or comparison text (quotations in quotation marks are not counted).", "Ни один фрагмент из восьми и более слов подряд не совпадает с другими работами и текстами для сравнения (цитаты в кавычках не считаются).") : L("Add more works or comparison texts to look for matching passages.", "Чтобы искать совпадения, добавьте ещё работы или тексты для сравнения.")}</p>`}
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
      + fails + groupTable() + state.results.map(workBlock).join("");
    open.forEach((id) => { const d = id && document.getElementById(id); if (d) d.open = true; });
    $("t-print").addEventListener("click", () => window.print());
    $("t-json").addEventListener("click", download);
    $("t-csv").addEventListener("click", downloadCsv);
  }

  // the group table as a file for a department record: one row per work, semicolons and a BOM so Excel opens it in Russian locales
  function csvRows() {
    const ru = lang() === "ru";
    const num = (x) => (x == null ? "" : ru ? String(x).replace(".", ",") : String(x));
    const share = (x) => (x == null ? "" : num(Math.round(x * 100)));
    const head = ru
      ? ["Файл", "Название", "Слов", "Источников", "С DOI", "DOI совпали", "DOI расходятся", "Проверить вручную", "Заявление об ИИ", "Следов чат-бота и сомнительных ссылок", "Подменённые буквы", "Похоже на ИИ по стилю, % (оценка)", "Совпадения с другими работами, % (оценка)", "Больше всего совпадений с", "Проверено", "Программа"]
      : ["File", "Title", "Words", "References", "With DOI", "DOI match", "DOI differ", "Check by hand", "AI-use statement", "Chatbot traces and doubtful references", "Swapped letters", "AI-like style, % (estimate)", "Matches with other works, % (estimate)", "Most matches with", "Checked", "Tool"];
    const rows = state.results.map((w) => {
      const c = w.composition, rc = refCounts(w) || {}, st = w.ai_style || {};
      const top = matchesOf(w.name).filter(notable).sort((a, b) => b.share - a.share)[0];
      return [w.name, w.title, c.words, c.references, c.references_with_doi, rc.match ?? "", rc.mismatch ?? "", rc.manual ?? "",
        w.ai_use.found ? (ru ? "есть" : "yes") : (ru ? "нет" : "no"), w.ai_signs.length,
        w.lookalike && w.lookalike.notable ? (ru ? "да" : "yes") : (ru ? "нет" : "no"),
        st.applies ? share(st.share) : (st.reason === "language" ? (ru ? "только для русского" : "Russian only") : (ru ? "мало текста" : "too short")),
        top ? share(state.shares[w.name] || 0) : "0", top ? top.other : "", state.checkedAt, $("t-version").textContent];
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
    const data = { tool: $("t-version").textContent, checked_at: new Date().toISOString(), works: state.results, matches: state.matches, match_shares: state.shares, not_read: state.failed };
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
  window.JVARTeach = { pdfText };   // for the browser test (tests/teach/)
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
