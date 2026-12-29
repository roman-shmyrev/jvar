// JVAR reference checker: status model. Line-by-line port of verify/jvar_verify/refcheck.py;
// both are tested against the same control set (site/tests/). No DOM code here.
(function (root) {
  "use strict";
  var VERSION = "0.3.2", TOOL = "JVAR reference checker";
  var CHECKED = ["title", "firstAuthor", "year"];
  var NOT_CHECKED = ["coAuthors", "journal", "volume", "pages"];
  var TH = { title_match: 0.85, title_differ: 0.60, foreign_min: 3, timeout_s: 15 };
  var SOURCES = [
    { name: "Crossref REST API", url: "https://api.crossref.org/works/{doi}", when: "every DOI" },
    { name: "DOI registration agency lookup (doi.org)", url: "https://doi.org/doiRA/{doi}", when: "DOI not found in Crossref" },
    { name: "DataCite REST API", url: "https://api.datacite.org/dois/{doi}", when: "DOI registered with DataCite" },
    { name: "Agency metadata in CSL JSON (mEDRA, KISTI, EU Publications Office)", url: "https://data.medra.org/{doi}",
      when: "DOI registered with mEDRA, KISTI or the EU Publications Office" }
  ];
  // agencies that give their records in CSL JSON to anyone who asks (content negotiation), browsers included
  var CSL_RA = { mEDRA: "https://data.medra.org/", KISTI: "https://doi.or.kr/data/", OP: "https://ra.publications.europa.eu/data/" };
  var CSL_ACCEPT = "application/vnd.citationstyles.csl+json";

  // ---------- character classes (identical in Python) ----------
  var UP = "A-ZÀ-ÖØ-ÞĀ-ſƀ-ɏḀ-ỿА-ЯЁΑ-Ω", LO = "a-zß-öø-ÿĀ-ſƀ-ɏḀ-ỿа-яёα-ως", LET = UP + LO + "'’";
  var PART = "(?:(?:[Vv]an|[Vv]on|[Dd]er|[Dd]en|[Dd]ella|[Dd]el|[Dd]e|[Dd]i|[Dd]a|[Dd]u|[Dd]os|[Dd]as|[Dd]o|[Ll]e|[Ll]a|[Tt]er|[Tt]en|['’]t|al|el)\\s+)*";
  var SUR = "[" + UP + "][" + LET + "]+(?:-[" + LET + "]{2,}){0,3}";  // "Romero-del-Castillo"
  var INIT = "(?:(?:(?:[" + UP + "]\\.\\s?-?){1,4}|[" + UP + "](?:-?[" + UP + "]|-[a-z]|d(?:[aeo]s?(?=[" + UP + "]))?){0,4}(?:\\s+d[aeo]s?\\s+[" + UP + "])?|[" + UP + "](?:\\s[" + UP + "]){1,3})(?:,?\\s+(?:Jr|Sr|2nd|3rd|[4-9]th|III|II|IV)\\b\\.?)?)";
  // "LTGF", "EdS", "S-M", "G-JE", "H-y" (PubMed), "G L" (initials apart); a suffix after the initials: "Adcock EW 3rd", "Jacobs DR Jr"
  var INITD = "(?:[" + UP + "]\\.\\s?-?){1,4}";
  var END = "(?=\\s*(?:[,;.(&]|and\\s|и\\s|et\\s+al|$))";
  var RX_A = new RegExp("^\\s*(" + PART + ")(" + SUR + "),?\\s+(" + INIT + ")" + END);
  var RX_B = new RegExp("^\\s*(" + INITD + ")\\s*(" + PART + ")(" + SUR + ")" + END);
  var RX_D = new RegExp("^\\s*(" + PART + ")(" + SUR + ")\\s+(?:et\\s+al|и\\s+др)");
  var ORG = "(?:Organi[sz]ation|Institute|Association|Committee|Authority|Panel|Society|Council|Department|Agency|Foundation|University|Ministry|Commission|Office|Board|Cent(?:re|er)|Group|Consortium|Service|Bureau|Federation|Network|Union|Alimentarius)";
  var RX_A2 = new RegExp("^(?![^,.;]*\\b" + ORG + "\\b)\\s*(" + PART + ")(" + SUR + "(?:\\s+(?:[eyi]\\s+)?" + PART + SUR + "){1,2}),?\\s+(" + INIT + ")" + END);
  // one name only, before a co-author in Vancouver form ("Deepika, Dakal TC, Sharma NK"); the comma stays for the co-authors
  var RX_E = new RegExp("^\\s*()([" + UP + "][" + LO + "]{2,})(?=,\\s+" + PART + SUR + ",?\\s+" + INIT + END + ")");
  // the particle after the surname, before the initials ("Campos de ACLP" for "de Campos"): read as "de Campos"
  var RX_F = new RegExp("^\\s*(" + SUR + ")\\s+((?:de|da|do|dos|das|del|della|di|du|van|von)\\s+)(" + INIT + ")" + END);
  // an Arabic surname whose second part is printed in lower case ("Al haj OA", "El harfi S"); with a capital it is RX_A2
  var RX_G = new RegExp("^\\s*()((?:Al|El|al|el)\\s+[" + LO + "]{2,}(?:-[" + LET + "]{2,})?),?\\s+(" + INIT + ")" + END);
  // a Portuguese particle put after the initials, as PubMed prints it ("Silva CN da", "Souza VR de")
  var RX_H = new RegExp("^\\s*()(" + SUR + ")\\s+(" + INIT + ")\\s+(?:da|de|do|dos|das)" + END);
  var RX_C = new RegExp("^\\s*(" + PART + ")(" + SUR + "),\\s+([" + UP + "][" + LO + "]+)(?=\\s*(?:[,;.(&]|[" + UP + "]\\.|and\\s|$))");
  // the second part of a compound surname is not initials in capitals ("Mebane IL, Muldoon MF" is not "Mebane IL" + "M")
  var TAIL = "(?:\\s*(?:,\\s*(?:&|and)|,|;|&|and|и)\\s*(?:" + PART + SUR + "(?:\\s+(?:[eyi]\\s+)?" + PART + "(?![" + UP + "]+(?![" + LET + "]))" + SUR + "){0,2}" +
             "(?:\\s*\\([^)]*\\))?,?\\s+" + INIT + "(?![" + LET + "])(?:\\s+(?:da|de|do|dos|das)(?![" + LET + "]))?|" + INITD + "\\s*" + PART + SUR + "))*" +
             "(?:,?\\s*(?:et\\s+al|и\\s+др)\\.?)?" +
             "[\\s.,:]*(?:\\(\\s*(?:[0-9]{4}[a-z]?(?:,\\s*[A-Z][a-z]+\\.?(?:\\s+\\d{1,2})?)?|n\\.d\\.)\\s*\\)|[0-9]{4}[a-z]?)?[\\s.,:]*";
  var DOI_SRC = "10\\.[0-9]{4,9}(?:\\.[0-9]+)*\\/[^\\s\"]+";  // SICI DOIs contain < and >
  var URL_RX = /(?:https?:\/\/|www\.)\S+/gi;
  var NUM_RX = /^\s*(?:\[[0-9]{1,3}\]|[0-9]{1,3}[.)])(?:\s+|(?=\p{L}))/u;  // "10.Shui LM": glued to the author
  var HEADING_RX = /^\s*(references|bibliography|literature cited|список литературы|литература|список источников|библиография)\s*:?\s*$/i;

  var STOP = toSet("the and for with from into onto its their are was were has have had this that these those via using use used " +
    "based between during under over after before upon about than then also not but our your can may new among within without " +
    "per versus toward towards какой для при как что его это или под над без про она они оно был была были быть все всех также так");
  var META = toSet("vol volume issue pp pages page suppl supplement doi https http org www accessed retrieved available online press " +
    "journal edn eds editor editors russian english chinese german french spanish ред под изд вып стр том журнал art article " +
    "january february march april may june july august september october november december jan feb mar apr jun jul aug sep sept " +
    "oct nov dec номер выпуск");
  function toSet(s) { var o = Object.create(null); s.split(/\s+/).forEach(function (w) { if (w) o[w] = true; }); return o; }

  var FOLD_EXTRA = { "ł": "l", "Ł": "L", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D", "ı": "i", "æ": "ae", "Æ": "AE",
                     "œ": "oe", "Œ": "OE", "þ": "th", "Þ": "Th", "ß": "ss", "ẞ": "SS", "ʼ": "'" };
  // UTF-8 read as Latin-1 in a registry record ("MÃ©dicis" for "Médicis"); left as it is if it does not decode
  function unmojibake(s) {
    if (!/[ÃÂÅÄ][\u0080-¿]/.test(s)) return s;
    try { return decodeURIComponent(escape(s)); } catch (e) { return s; }
  }
  // Cyrillic and Latin letters that look the same; a word typed in one script with a few letters of the other
  // ("Abelbaeviсh" with a Cyrillic "с" in a registry record) is read in the script of most of its letters
  var HOMO_C = "авекмнорстухіјѕ", HOMO_L = "abekmhopctyxijs";
  function oneScript(w) {
    var lat = (w.match(/[a-z]/g) || []).length, cyr = (w.match(/[а-яёіјѕ]/g) || []).length;
    if (!(lat && cyr)) return w;
    var v = w.split("").map(function (c) {
      var i = lat >= cyr ? HOMO_C.indexOf(c) : HOMO_L.slice(0, 12).indexOf(c);
      return i < 0 ? c : (lat >= cyr ? HOMO_L : HOMO_C)[i];
    }).join("");
    return /[а-яёіјѕ]/.test(v) && /[a-z]/.test(v) ? w : v;
  }
  function fold(s) {
    s = unmojibake(String(s || "")).replace(/[łŁøØđĐıæÆœŒþÞßẞʼ]/g, function (c) { return FOLD_EXTRA[c]; }).normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase();
    s = s.replace(/[^\p{L}\p{N}]+/gu, " ").trim();
    return s ? s.split(" ").map(oneScript).join(" ") : s;
  }
  function significant(s) {
    var f = fold(s); if (!f) return [];
    return f.split(" ").filter(function (w) { return w.length >= 3 && !/^[0-9]+$/.test(w) && !STOP[w]; });
  }
  function cleanRegistry(s) {
    s = String(s || "").replace(/<[^>]+>/g, " ");
    s = s.replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'");
    // numeric references left in a deposited title ("&#x201C;Metabolic Reprogramming&#x201D;")
    s = s.replace(/&#(?:x([0-9a-fA-F]{1,6})|([0-9]{1,7}));/g, function (m0, h, d) {
      var c = h ? parseInt(h, 16) : parseInt(d, 10);
      return c <= 0x10FFFF ? String.fromCodePoint(c) : m0;
    });
    return s.split(/\s+/).filter(Boolean).join(" ");
  }
  // a section heading before the title ("Experimental immunology<br>The influence of ...") and an article-type label
  // ("REVIEW ARTICLE: The Immune System ...") are not part of the title; "RETRACTED ARTICLE:" stays, it matters to the reader
  var RX_TYPE_LABEL = /^(?:(?:REVIEW|ORIGINAL|RESEARCH|SHORT|BRIEF|RAPID|MINI|INVITED|FULL[- ]LENGTH)\s+)?(?:ARTICLE|PAPER|COMMUNICATION|REPORT|REVIEW)S?:\s+/;
  // the genre of a piece written before or after its title in the registry, in ordinary case ("Editorial: Immune Modulation
  // by Flavonoids", "Review Article: Sarcopenia: …", "Microwave-Assisted Extraction of Bioactive Compounds (Review)")
  var RX_GENRE = /^(?:Editorial|Commentary|Perspective|Opinion|Correspondence|Mini[- ]?[Rr]eview|Review(?: [Aa]rticle)?|Letter(?: to the [Ee]ditor)?)\s*:\s+|^Review(?:\.\s+|\s+(?=[A-Z]))|\s*\((?:Review|Mini[- ]?[Rr]eview|Editorial)\)\s*$/g;
  function registryTitle(s) {
    // markup escaped twice ("Experimental immunology&lt;br&gt;The influence of vitamin B&lt;sub&gt;12&lt;/sub&gt;")
    s = String(s || "").replace(/&lt;(\/?(?:br|sub|sup|i|b|em|strong|scp|span)\b[^&<>]*)&gt;/gi, "<$1>");
    var parts = s.split(/<br\s*\/?>/i);
    if (parts.length > 1 && significant(cleanRegistry(parts[parts.length - 1])).length >= 3) s = parts[parts.length - 1];
    s = cleanRegistry(s).replace(RX_TYPE_LABEL, "");
    var t = s.replace(RX_GENRE, "");
    return significant(t).length >= 2 ? t : s;
  }
  function crossrefUrl(doi) { return "https://api.crossref.org/works/" + encodeURIComponent(doi); }
  function raUrl(doi) { return "https://doi.org/doiRA/" + doi.split("/").map(encodeURIComponent).join("/"); }
  function cslUrl(ra, doi) { return CSL_RA[ra] + encodeURIComponent(doi); }
  function dataciteUrl(doi) { return "https://api.datacite.org/dois/" + encodeURIComponent(doi); }
  function doiLink(doi) { return "https://doi.org/" + doi.split("/").map(encodeURIComponent).join("/"); }

  // ---------- splitting ----------
  function splitRecords(text) {
    text = String(text || "").replace(/\r\n?/g, "\n").replace(/ /g, " ");
    var lines = text.split("\n");
    var nonEmpty = lines.filter(function (l) { return l.trim(); });
    var hasBlank = /\n[ \t]*\n/.test(text.trim());
    var numbered = nonEmpty.filter(function (l) { return NUM_RX.test(l); }).length;
    var blocks = [], joined = 0, mode;
    if (hasBlank) {
      mode = "blank"; var cur = [];
      lines.forEach(function (l) { if (l.trim()) cur.push(l); else if (cur.length) { blocks.push(cur); cur = []; } });
      if (cur.length) blocks.push(cur);
    } else if (numbered >= 2) {
      mode = "numbered";
      nonEmpty.forEach(function (l) { if (NUM_RX.test(l) || !blocks.length) blocks.push([l]); else { blocks[blocks.length - 1].push(l); joined++; } });
    } else {
      mode = "lines";
      nonEmpty.forEach(function (l) {
        var last = blocks[blocks.length - 1];
        if (last && continues(last[last.length - 1], l, new RegExp(DOI_SRC, "i").test(joinLines(last)))) { last.push(l); joined++; } else blocks.push([l]);
      });
    }
    var records = [], ignored = 0;
    blocks.forEach(function (b) {
      var raw = joinLines(b).replace(NUM_RX, "").trim();
      if (!raw || HEADING_RX.test(raw) || (!new RegExp(DOI_SRC, "i").test(raw) && fold(raw).length < 10)) { ignored++; return; }
      records.push({ n: records.length + 1, raw: raw });
    });
    return { mode: mode, records: records, joined: joined, ignored: ignored };
  }
  function continues(prev, line, blockHasDoi) {
    var s = line.trim();
    if (/^(?:https?:\/\/|doi\s*:?\s*10\.|10\.[0-9]{4})/i.test(s)) {
      // a link or DOI on its own line belongs to the previous reference only if that one has no DOI yet
      return !blockHasDoi || (urlTail(prev.replace(/\s+$/, "")) && !/^(?:https?:\/\/|doi|10\.)/i.test(s));
    }
    if (new RegExp("^[" + LO + "]").test(s) && !(RX_A.test(s) || RX_D.test(s) || RX_C.test(s))) return true;
    var p = prev.replace(/\s+$/, "");
    if (urlTail(p) && /^[a-z0-9][\w.\-\/()]*$/.test(s.split(" ")[0])) return true;
    return /[-,\/]$/.test(p);
  }
  function urlTail(s) {
    var parts = s.split(" "), last = parts[parts.length - 1];
    return (/(?:doi\.org\/|https?:\/\/)\S*$/i.test(last) || /10\.[0-9]{4,9}\/\S*$/.test(last)) && /[\/.\-]$/.test(last);
  }
  function joinLines(lines) {
    var out = "";
    lines.forEach(function (l) {
      var s = l.trim();
      if (!out) out = s;
      else if (urlTail(out) && /^[a-z0-9][\w.\-\/()]*$/.test(s ? s.split(" ")[0] : "")) out += s;
      else out += " " + s;
    });
    return out;
  }

  // ---------- DOI ----------
  function count(s, ch) { return s.split(ch).length - 1; }
  function cleanDoi(d) {
    if (/%[0-9a-f]{2}/i.test(d)) { try { d = decodeURIComponent(d); } catch (e) { /* keep */ } }
    while (d) {
      var last = d.slice(-1);
      if (".,;:'\"»”’".indexOf(last) >= 0) { d = d.slice(0, -1); continue; }
      if (last === ")" && count(d, "(") < count(d, ")")) { d = d.slice(0, -1); continue; }
      if (last === "]" && count(d, "[") < count(d, "]")) { d = d.slice(0, -1); continue; }
      if (last === ">" && count(d, "<") < count(d, ">")) { d = d.slice(0, -1); continue; }  // "<https://doi.org/10.1000/x>"
      break;
    }
    return d;
  }
  // Two DOIs written together without a space, as text copied from a PDF or a web page can have them
  // ("10.21769/BioProtoc.191310.21769/BioProtoc.4752"): the DOI's own prefix does not come again inside a DOI.
  function splitGlued(d) {
    var m = /^10\.[0-9]{4,9}\//.exec(d);
    if (!m) return [d];
    var i = d.indexOf(m[0], m[0].length);
    return i > m[0].length ? [d.slice(0, i)].concat(splitGlued(d.slice(i))) : [d];
  }
  // a space after the slash of a DOI, a line break in the PDF ("10.1001/ jamanetworkopen.2024.3604")
  var RX_DOI_BREAK = /(10\.[0-9]{4,9}\/)\s+(?=[A-Za-z0-9])/g;
  function findDoi(raw) {
    raw = raw.replace(/(10\.[0-9]{4,9})%2F/gi, "$1/");
    raw = raw.replace(RX_DOI_BREAK, "$1");
    var found = [], seen = {}, rx = new RegExp(DOI_SRC, "gi"), m;
    while ((m = rx.exec(raw))) {
      splitGlued(cleanDoi(m[0])).forEach(function (d) {
        if (/^10\.[0-9]{4,9}(?:\.[0-9]+)*\/\S+$/.test(d) && !seen[d.toLowerCase()]) { seen[d.toLowerCase()] = 1; found.push(d); }
      });
    }
    if (found.length) return { doi: found[0], doiKey: found[0].toLowerCase(), doiFormat: "ok", doiCount: found.length };
    if (/\bdoi\b|doi\.org|\b10\.[0-9]/i.test(raw)) return { doi: null, doiKey: null, doiFormat: "invalid", doiCount: 0 };
    return { doi: null, doiKey: null, doiFormat: "none", doiCount: 0 };
  }
  // a PubMed note about another record after the reference ("Erratum in: BMJ. 2024 Jun 28;385:q1450"): its year and
  // title are not the reference's
  var RX_PM_NOTE = /\s(?:Erratum|Comment|Retraction|Update|Expression of concern|Corrected and republished|Republished)\s(?:in|for|of|from):[\s\S]*$/;
  function stripIds(raw) {
    var s = raw.replace(RX_DOI_BREAK, "$1").replace(RX_PM_NOTE, "").replace(URL_RX, " ").replace(new RegExp(DOI_SRC, "gi"), " ").replace(/\b(?:doi|DOI)\s*:?/g, " ");
    return s.split(/\s+/).filter(Boolean).join(" ");
  }

  // ---------- parsing ----------
  function uniq(a) { var o = [], s = {}; a.forEach(function (x) { if (!s[x]) { s[x] = 1; o.push(x); } }); return o; }
  function parseYear(rest) {
    var cands = [], rx = /[0-9]+/g, m;
    while ((m = rx.exec(rest))) {
      var s = m[0]; if (s.length !== 4) continue;
      var v = +s; if (v < 1800 || v > 2099) continue;
      var prev = m.index > 0 ? rest.charAt(m.index - 1) : "";
      var nxt = rest.substr(m.index + 4, 2);
      if (prev && ":–-—/.".indexOf(prev) >= 0) continue;
      if (/^[–\-—][0-9]/.test(nxt)) continue;
      // a year in parentheses is the date only when the bracket closes a part ("(2015). Title", "Smith J (2015) Title"),
      // not inside a title ("Lipid Oxidation (2005), 2nd edn")
      var paren = prev === "(" && (m.index < 2 || /\s/.test(rest.charAt(m.index - 2))) &&
        /^[a-z]?(?:,\s*[A-Z][a-z]+\.?(?:\s+\d{1,2})?)?\)(?:[.:]|\s|$)/.test(rest.slice(m.index + 4));
      var after = /(^|[^\d])[.,]\s$/.test(rest.slice(0, m.index)) && /^[a-z]?(?:[.,;)]|$)/.test(nxt);
      var vol = /^[a-z]?\s*[,;]\s*(?!(?:19|20)\d\d\b)\d/.test(rest.slice(m.index + 4));
      // a page or issue number after its label ("Vol. 12. No. 7. P. 1985" in GOST) is not a year
      var page = /[.;]\s+(?:P|pp?|Pp|С|с|No|Art|№)\.?\s*$/.test(rest.slice(0, m.index));
      // a volume that looks like a year right after the year (ACS: "Methods Mol. Biol. 2019, 1965, 139-153")
      page = page || (/\b(?:1[89]|20)\d\d,\s$/.test(rest.slice(0, m.index)) && /^\s*(?:,\s*\d|\(\d)/.test(rest.slice(m.index + 4)));
      // a year inside a title in quotation marks ("“… in Southwest Ethiopia, 2022.” BMC Nutrition") belongs to the title
      var pre = rest.slice(0, m.index), post = rest.slice(m.index + 4);
      var quoted = [["“", "”"], ["«", "»"]].some(function (q) { return pre.lastIndexOf(q[0]) > pre.lastIndexOf(q[1]) && post.indexOf(q[1]) >= 0; }) ||
        (pre.split('"').length % 2 === 0 && post.indexOf('"') >= 0);
      // right after the author list ("Yimer, S., 2022. Title", Harvard as Elsevier prints it)
      var auth = /\b[A-Z]\.?,\s$/.test(pre);
      cands.push([s, paren, after || vol, vol, page || quoted, auth]);
    }
    if (cands.some(function (c) { return !c[4]; })) cands = cands.filter(function (c) { return !c[4]; });
    var vals = uniq(cands.map(function (c) { return c[0]; }));
    if (!vals.length) return { state: "missing", parsed: null, source: null, candidates: [] };
    if (vals.length === 1) return { state: "ok", parsed: vals[0], source: vals[0], candidates: vals };
    // the year before the volume ("BMC Nutr. 2022;8", "Foods 2020, 9, 1") wins over a year in the title
    // ("... School-Aged Children, 2019. BMC Nutr. 2022;8")
    var vy = uniq(cands.filter(function (c) { return c[3]; }).map(function (c) { return c[0]; }));
    if (vy.length === 1) return { state: "ok", parsed: vy[0], source: vy[0], candidates: vals };
    var par = uniq(cands.filter(function (c) { return c[1]; }).map(function (c) { return c[0]; }));
    if (par.length === 1) return { state: "ok", parsed: par[0], source: "(" + par[0] + ")", candidates: vals };
    var au = uniq(cands.filter(function (c) { return c[5]; }).map(function (c) { return c[0]; }));
    if (au.length === 1) return { state: "ok", parsed: au[0], source: au[0], candidates: vals };
    var aft = uniq(cands.filter(function (c) { return c[2]; }).map(function (c) { return c[0]; }));
    if (aft.length === 1) return { state: "ok", parsed: aft[0], source: aft[0], candidates: vals };
    return { state: "ambiguous", parsed: null, source: null, candidates: vals };
  }
  function parseAuthor(rest) {
    if (!significant(rest).length && !new RegExp("[" + UP + LO + "]{2,}").test(rest)) return { state: "missing", parsed: null, source: null, end: 0 };
    var pats = [[RX_A, 1, 2], [RX_A2, 1, 2], [RX_B, 2, 3], [RX_D, 1, 2], [RX_C, 1, 2], [RX_E, 1, 2], [RX_F, 2, 1], [RX_G, 1, 2], [RX_H, 1, 2]];
    for (var i = 0; i < pats.length; i++) {
      var m = pats[i][0].exec(rest);
      if (m && (new RegExp("[" + LO + "]").test(m[pats[i][2]]) || i === 0 && new RegExp("^[" + UP + "]{4,}$").test(m[2]) && /[AEIOUY]/.test(m[2]))) {
        return { state: "ok", parsed: (m[pats[i][1]] + m[pats[i][2]]).trim(), source: m[0].trim(), end: m[0].length };
      }
    }
    return { state: "unrecognized", parsed: null, source: null, end: 0 };
  }
  function titleSegment(rest, author) {
    var q = /[«“"]([^»”"]{10,})[»”"]/.exec(rest);
    if (q) return q[1].trim();
    if (author.state !== "ok") return null;
    var start = author.end;
    var t = new RegExp(TAIL, "y"); t.lastIndex = start;
    var tm = t.exec(rest); if (tm) start = t.lastIndex;
    var seg = rest.slice(start);
    var sl = seg.indexOf(" // "); if (sl >= 0) seg = seg.slice(0, sl);
    var m = new RegExp("[.?!](?=\\s+[" + UP + "0-9(]|\\s*$)").exec(seg);
    if (m) seg = "?!".indexOf(seg.charAt(m.index)) >= 0 ? seg.slice(0, m.index + 1) : seg.slice(0, m.index);
    seg = seg.replace(/^[ .,;:]+|[ .,;:]+$/g, "");
    return significant(seg).length >= 2 ? seg : null;
  }

  // ---------- registry ----------
  function nowIso() { return new Date().toISOString().replace(/\.\d{3}Z$/, "Z"); }
  function browserFetch(url) {
    var t0 = Date.now(), ctl = typeof AbortController !== "undefined" ? new AbortController() : null;
    var timer = ctl ? setTimeout(function () { ctl.abort(); }, TH.timeout_s * 1000) : null;
    var csl = Object.keys(CSL_RA).some(function (k) { return url.indexOf(CSL_RA[k]) === 0; });
    return fetch(url, { headers: { Accept: csl ? CSL_ACCEPT : "application/json" }, referrerPolicy: "no-referrer", credentials: "omit", signal: ctl ? ctl.signal : undefined })
      .then(function (r) {
        if (!r.ok) return { status: r.status, body: null, ms: Date.now() - t0 };
        return r.json().then(function (j) { return { status: r.status, body: j, ms: Date.now() - t0 }; },
                             function () { return { status: "network", body: null, ms: Date.now() - t0 }; });
      }, function (e) { return { status: e && e.name === "AbortError" ? "timeout" : "network", body: null, ms: Date.now() - t0 }; })
      .then(function (x) { if (timer) clearTimeout(timer); return x; });
  }
  function tech(service, q) {
    var st = q.status;
    if (st === "timeout") return { code: "tech_timeout", params: { service: service, sec: TH.timeout_s } };
    if (st === "network") return { code: "tech_network", params: { service: service } };
    if (st === 429) return { code: "tech_429", params: { service: service } };
    return { code: "tech_http", params: { service: service, code: st } };
  }
  // a tail copied with the DOI from a publisher's page or from PubMed: "/full", "/S1", "/figures/6", a PubMed number
  // glued to the end ("10.18637/jss.v050.i12" + "25317082"). Only tried when the DOI as written does not exist.
  var RX_DOI_PAGE_TAIL = /^(10\.[0-9]{4,9}\/.+?)(?:\/(?:full|abstract|pdf|epdf|meta|metrics|cover|html?|fulltext|s\d{1,2}|figures?\/\d+|tables?\/\d+)|[#?].*)$/i;
  // dashes a page has in place of the hyphens of a DOI ("10.1016/b978–0–12–815251–5.00002–5"), put there by typesetting
  var RX_DOI_DASH = /[\u2010-\u2015\u2212]/g;
  function trimmedDois(doi) {
    var m = RX_DOI_PAGE_TAIL.exec(doi);
    if (m) return [m[1]];
    // a PubMed number or the year of the reference glued to the end ("10.18637/jss.v050.i12" + "25317082",
    // "10.1016/j.foodchem.2019.125260" + "2019"); each is tried in turn. A five- or six-digit article number only after a
    // dot ("…2023.105959" + "40829224"): a DOI printed without its hyphens ("s41598018290322") is not cut
    var out = [];
    [/^(10\.[0-9]{4,9}\/.*(?:\D\d{2,4}|\.\d{5,6}))(\d{8})$/, /^(10\.[0-9]{4,9}\/.*\D\d{3,8})((?:19|20)\d{2})$/].forEach(function (rx) {
      var mm = rx.exec(doi);
      if (mm && out.indexOf(mm[1]) < 0) out.push(mm[1]);
    });
    return out;
  }
  // What a DOI that does not exist may have been before typesetting or copying; most likely first.
  function repairedDois(doi) {
    var d = doi.replace(RX_DOI_DASH, "-");
    return (d !== doi ? [d] : []).concat(trimmedDois(d));
  }
  function lookup(doi, fetchFn, now) {
    now = now || nowIso;
    var ev = { queries: [], outcome: null, source: null, ra: null, fetchedAt: null, recordUrl: null, crossref: null, detail: null, meta: null };
    function q(service, url) {
      return Promise.resolve(fetchFn(url)).then(function (r) {
        ev.queries.push({ service: service, url: url, status: r.status, ms: r.ms, at: now() });
        return r;
      });
    }
    return q("Crossref", crossrefUrl(doi)).then(function (cr) {
      if (cr.status === 200 && cr.body) {
        ev.outcome = "crossref"; ev.source = "Crossref"; ev.ra = "Crossref"; ev.fetchedAt = ev.queries[ev.queries.length - 1].at;
        ev.recordUrl = crossrefUrl(doi); ev.crossref = "found"; ev.meta = metaCrossref(cr.body.message || {});
        return ev;
      }
      if (cr.status !== 404) { ev.outcome = "technical"; ev.detail = tech("Crossref", cr); ev.crossref = "error"; return ev; }
      ev.crossref = "not_found";
      return q("doi.org", raUrl(doi)).then(function (ra) {
        if (ra.status !== 200 || !Array.isArray(ra.body) || !ra.body.length) { ev.outcome = "technical"; ev.detail = tech("doi.org", ra); return ev; }
        var info = ra.body[0], agency = info.RA, status = String(info.status || "").toLowerCase();
        if (!agency) {
          if (status.indexOf("does not exist") >= 0) {
            ev.outcome = "not_found";
            // the same DOI with hyphens for dashes or without a copied tail: a hint for the reader, never a positive result
            var cands = repairedDois(doi);
            var tryNext = function (i) {
              if (i >= cands.length) return ev;
              return q("Crossref", crossrefUrl(cands[i])).then(function (r) {
                if (r.status === 200 && r.body) { ev.trimmed = cands[i]; ev.recordUrl = crossrefUrl(cands[i]); ev.meta = metaCrossref(r.body.message || {}); return ev; }
                return tryNext(i + 1);
              });
            };
            return tryNext(0);
          }
          else if (status.indexOf("invalid") >= 0) ev.outcome = "invalid_ra";
          else { ev.outcome = "technical"; ev.detail = { code: "tech_http", params: { service: "doi.org", code: ra.status } }; }
          return ev;
        }
        ev.ra = agency;
        if (agency === "DataCite") {
          return q("DataCite", dataciteUrl(doi)).then(function (dc) {
            if (dc.status === 200 && dc.body) {
              ev.outcome = "datacite"; ev.source = "DataCite"; ev.fetchedAt = ev.queries[ev.queries.length - 1].at;
              ev.recordUrl = dataciteUrl(doi); ev.meta = metaDatacite(dc.body);
            } else if (dc.status === 404) ev.outcome = "ra_inconsistent";
            else { ev.outcome = "technical"; ev.detail = tech("DataCite", dc); }
            return ev;
          });
        }
        if (CSL_RA[agency]) {
          var cu = cslUrl(agency, doi);
          return q(agency, cu).then(function (r) {
            if (r.status === 200 && r.body && typeof r.body === "object" && !Array.isArray(r.body)) {
              ev.outcome = "csl"; ev.source = agency; ev.fetchedAt = ev.queries[ev.queries.length - 1].at;
              ev.recordUrl = cu; ev.meta = metaCsl(r.body);
            } else { ev.outcome = "technical"; ev.detail = tech(agency, r); }
            return ev;
          });
        }
        ev.outcome = agency === "Crossref" ? "ra_inconsistent" : "other_ra";
        return ev;
      });
    });
  }
  function yearsCr(m) {
    var ys = [];
    // the dates of the journal issue too: a digitised back issue keeps the year of print there
    var iss = m["journal-issue"] || {};
    [[m, "published-print"], [m, "published-online"], [m, "issued"], [m, "published"],
     [iss, "published-print"], [iss, "published-online"]].forEach(function (p) {
      var y = null; try { y = p[0][p[1]]["date-parts"][0][0]; } catch (e) { y = null; }
      if (typeof y === "number" && ys.indexOf(y) < 0) ys.push(y);
    });
    return ys;
  }
  function hasPrintCr(m) {
    var iss = m["journal-issue"] || {};
    return !!(m["published-print"] || iss["published-print"] || iss["published-online"]);
  }
  // notices the registry links to the work ("updated-by"), most serious first; corrections and errata are not listed
  var UPDATES = ["retraction", "partial_retraction", "withdrawal", "removal", "expression_of_concern"];
  function dateCr(d) {
    try { return d["date-parts"][0].map(function (x, i) { return i && x < 10 ? "0" + x : String(x); }).join("-"); } catch (e) { return ""; }
  }
  function updatesCr(m) {
    var ups = (m["updated-by"] || []).filter(function (u) { return UPDATES.indexOf(u.type) >= 0; })
      .map(function (u) { return { type: u.type, doi: u.DOI || "", date: dateCr(u.updated), source: u.source || "" }; });
    return ups.sort(function (a, b) { return UPDATES.indexOf(a.type) - UPDATES.indexOf(b.type); });
  }
  function yearOf(parts) {
    var y = parts && parts[0] ? parts[0][0] : null;
    return typeof y === "number" ? y : null;
  }
  function metaCrossref(m) {
    var authors = m.author || [];
    var first = null; for (var i = 0; i < authors.length; i++) if (authors[i].sequence === "first") { first = authors[i]; break; }
    if (!first && authors.length) first = authors[0];
    return {
      title: m.title && m.title.length ? registryTitle(m.title[0]) : "",
      subtitle: m.subtitle && m.subtitle.length ? cleanRegistry(m.subtitle[0]) : "",
      // the other titles of the record, usually the English translation of a title in another language
      altTitles: (m.title || []).slice(1).map(registryTitle).filter(Boolean),
      firstAuthor: first ? (first.family || first.name || null) : null,
      // full names of the authors marked first (a record may list two, or swap given and family names)
      firstNames: authors.filter(function (a) { return a === first || a.sequence === "first"; })
        .map(function (a) { return [a.given, a.family || a.name].filter(Boolean).join(" "); }),
      authors: authors.map(function (a) { return [a.given, a.family || a.name].filter(Boolean).join(" "); }),
      // family names of the first three authors in the order of the record
      families: authors.slice(0, 3).map(function (a) { return a.family || a.name || ""; }),
      // the registry lists a group first ("WRITING COMMITTEE MEMBERS*"): the first person after it
      firstPerson: first && !first.family ? ((authors.filter(function (a) { return a.family; })[0] || {}).family || null) : null,
      // the first author is an organisation (a name without a family name): "EFSA Scientific Committee"
      firstGroup: first && !first.family && first.name ? first.name : null,
      years: yearsCr(m), hasPrint: hasPrintCr(m),
      // the year the DOI was registered: an article put online ahead of its issue is often cited by that year
      created: yearOf((m.created || {})["date-parts"]),
      container: (m["container-title"] || []).concat(m["short-container-title"] || []).map(cleanRegistry),
      publisher: m.publisher || "", volume: m.volume || null, pages: m.page || null, type: m.type || null,
      updates: updatesCr(m),
      // this DOI is itself the notice about another work (some publishers file the notice under the work's own DOI)
      noticeFor: (m["update-to"] || []).filter(function (u) { return UPDATES.indexOf(u.type) >= 0 && String(u.DOI || "").toLowerCase() !== String(m.DOI || "").toLowerCase(); })
        .map(function (u) { return u.DOI || ""; })
    };
  }
  function metaCsl(m) {
    // a record in CSL JSON; an author may be one string ("literal"): a person ("Alberici Noemi") or an organisation
    var authors = (m.author || []).filter(function (a) { return a && typeof a === "object"; }), first = authors[0] || null;
    var fam = function (a) { return a.family || a.literal || a.name || ""; };
    var one = function (v) { return Array.isArray(v) ? (v[0] || "") : (v || ""); };
    var ys = [];
    ["issued", "published-print", "published-online"].forEach(function (k) {
      var y = yearOf((m[k] || {})["date-parts"]);
      if (y && ys.indexOf(y) < 0) ys.push(y);
    });
    return {
      title: one(m.title) ? registryTitle(one(m.title)) : "",
      subtitle: cleanRegistry(one(m.subtitle)),
      altTitles: [],
      firstAuthor: first ? (fam(first) || null) : null,
      firstNames: first ? [[first.given, fam(first)].filter(Boolean).join(" ")] : [],
      authors: authors.map(function (a) { return [a.given, fam(a)].filter(Boolean).join(" "); }),
      families: authors.slice(0, 3).map(fam),
      firstPerson: null,
      firstGroup: first && !first.family && first.literal ? first.literal : null,
      years: ys, hasPrint: null, created: null,
      container: one(m["container-title"]) ? [cleanRegistry(one(m["container-title"]))] : [],
      publisher: m.publisher || "", volume: m.volume || null, pages: m.page || null, type: m.type || null,
      updates: [], noticeFor: []
    };
  }
  function metaDatacite(body) {
    var a = (body.data || {}).attributes || {};
    var titles = a.titles || [], creators = a.creators || [], c0 = creators[0];
    var fam = c0 ? (c0.familyName || String(c0.name || "").split(",")[0] || null) : null;
    var pub = a.publisher; pub = pub && typeof pub === "object" ? pub.name : (pub || "");
    var y = parseInt(a.publicationYear, 10);
    return {
      title: titles.length ? registryTitle(titles[0].title) : "", subtitle: "",
      altTitles: titles.slice(1).filter(function (x) { return x.titleType === "TranslatedTitle" || x.titleType === "AlternativeTitle"; })
        .map(function (x) { return registryTitle(x.title); }).filter(Boolean),
      firstAuthor: fam, firstNames: c0 ? [c0.name || ""] : [], authors: creators.map(function (c) { return c.name || ""; }),
      families: creators.slice(0, 3).map(function (c) { return c.familyName || String(c.name || "").split(",")[0]; }),
      firstGroup: c0 && c0.nameType === "Organizational" ? (c0.name || null) : null,
      years: isNaN(y) ? [] : [y], container: a.container && a.container.title ? [a.container.title] : [],
      publisher: pub, volume: null, pages: null, type: (a.types || {}).resourceTypeGeneral || null
    };
  }

  // ---------- comparison ----------
  function explainedSet(meta) {
    var E = Object.create(null);
    fold([meta.title, meta.subtitle, (meta.authors || []).join(" "), (meta.container || []).join(" "), meta.publisher].join(" "))
      .split(" ").forEach(function (w) { if (w) E[w] = true; });
    Object.keys(META).forEach(function (w) { E[w] = true; });
    return E;
  }
  function explained(w, E) {
    if (E[w]) return true;
    for (var e in E) {
      if (w.length >= 3 && e.indexOf(w) === 0) return true;
      if (e.length >= 4 && w.indexOf(e) === 0) return true;
    }
    return false;
  }
  // letters of the other scripts a title or a name can come in: Greek, Hebrew, Arabic and Persian, Thai, Japanese, Chinese,
  // Korean
  var OTH = /[\u0370-\u03ff\u0590-\u06ff\u0750-\u077f\u0e00-\u0e7f\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\ufb50-\ufdff\ufe70-\ufeff]/;
  function script(words) {
    var c = 0, l = 0, o = 0;
    words.forEach(function (w) { if (/[а-яё]/.test(w)) c++; if (/[a-z]/.test(w)) l++; if (OTH.test(w)) o++; });
    if (o > Math.max(c, l)) return "oth";
    return c > l ? "cyr" : (l ? "lat" : "");
  }
  var RULE = { title: "rule_title", firstAuthor: "rule_author", year: "rule_year" };
  function F(field, status, source, parsed, registry, code, params, score) {
    return { field: field, status: status, source: source == null ? null : source, parsed: parsed == null ? null : parsed,
             registry: registry == null ? null : registry, explanation: { code: code || "", params: params || {} },
             rule: RULE[field] || null, score: score || null };
  }
  // "RETRACTED ARTICLE:" before the title of a retracted work: the registry notice already warns about it, and the label
  // is not part of the title the reference gives
  var RX_RETRACTED_LABEL = /^(?:RETRACTED|WITHDRAWN)(?:\s+ARTICLE)?\s*:\s*/i;
  // the number of a chapter in a book series before its title ("Chapter 1 Fish-Induced Keriorrhea")
  var RX_CHAPTER_LABEL = /^(?:Chapter|CHAPTER)\s+(?:\d{1,3}|[IVXLC]{1,6})\b\s*[.:\u2013\u2014-]?\s*/;
  // function words: a title in English has some; a title in Portuguese, Spanish, French, German, Italian, Turkish,
  // Indonesian or a Nordic language has its own and none of these (folded, so "üzerine" is "uzerine")
  var FW_EN = toSet("the of and in on for with to from by an at as is are its into under during between among");
  var FW_OTHER = toSet("de da do dos das em para por com ao aos del la el los las en con le les des du et pour sur dans und der die das von mit fur zur zum im ein eine di della delle dei il per nel nella y ve ile bir uzerine icin dan yang terhadap dengan pada untuk dari dalam och av og het een voor met");
  var RX_IN_LANGUAGE = new RegExp("[(\\[]\\s*in\\s+(?:Spanish|Portuguese|French|German|Italian|Russian|Ukrainian|Chinese|Japanese|Korean|" +
    "Turkish|Persian|Farsi|Arabic|Polish|Czech|Slovak|Hungarian|Romanian|Serbian|Croatian|Slovenian|" +
    "Bulgarian|Greek|Dutch|Swedish|Norwegian|Danish|Finnish|Indonesian|Malay|Thai|Vietnamese|Hebrew|" +
    "Lithuanian|Latvian|Estonian)\\b[^)\\]]*[)\\]]", "i");
  function translated(seg, rt) {
    // the reference gives the title in English, the registry only in the language of the paper
    var t = fold(seg).split(" ").filter(Boolean), r = fold(rt).split(" ").filter(Boolean);
    // the reference says so ("... (in Spanish)", "[in Portuguese]") and the registry title is not English
    if (RX_IN_LANGUAGE.test(seg || "") && r.length >= 3 && !r.some(function (w) { return FW_EN[w]; })) return true;
    var en = function (ws) { return ws.filter(function (w) { return FW_EN[w]; }).length; };
    var ot = function (ws) { return ws.filter(function (w) { return FW_OTHER[w]; }).length; };
    var tEn = {};
    t.forEach(function (w) { if (FW_EN[w]) tEn[w] = 1; });
    // one English function word is enough when two words share their first five letters with the registry's
    // ("absorptimetry" / "absorciometria", "clinical" / "clinicas"): the same title translated
    var stems = {}, cog = {};
    r.forEach(function (w) { if (w.length >= 6) stems[w.slice(0, 5)] = 1; });
    t.forEach(function (w) { if (w.length >= 6 && stems[w.slice(0, 5)]) cog[w.slice(0, 5)] = 1; });
    var nEn = Object.keys(tEn).length, nCog = Object.keys(cog).length;
    return r.length >= 3 && !en(r) && ot(r) > 0 && (nEn >= 2 || nEn === 1 && nCog >= 2) && !ot(t);
  }
  // forms of one word: British and American spelling ("standardised" / "standardized", "colour" / "color") and the plural
  var FORMS = [["isation", "ization"], ["ised", "ized"], ["ises", "izes"], ["ising", "izing"], ["ise", "ize"], ["our", "or"]];
  function wordForm(w) {
    for (var i = 0; i < FORMS.length; i++) {
      var a = FORMS[i][0];
      if (w.length >= a.length && w.slice(-a.length) === a) { w = w.slice(0, -a.length) + FORMS[i][1]; break; }
    }
    if (w.slice(-3) === "ies" && w.length > 4) return w.slice(0, -3) + "y";
    if (w.slice(-1) === "s" && w.slice(-2) !== "ss" && w.length > 3) return w.slice(0, -1);
    return w;
  }
  function near1(a, b) {
    // one letter added, dropped, changed, or two neighbours swapped ("Peformance", "reptlies"); long words only
    if (a === b) return true;
    if (Math.min(a.length, b.length) < 6 || Math.abs(a.length - b.length) > 1) return false;
    if (a.length === b.length) {
      var d = [];
      for (var i = 0; i < a.length; i++) if (a[i] !== b[i]) d.push(i);
      return d.length === 1 || (d.length === 2 && d[1] === d[0] + 1 && a[d[0]] === b[d[1]] && a[d[1]] === b[d[0]]);
    }
    if (a.length > b.length) { var t = a; a = b; b = t; }
    var j = 0;
    while (j < a.length && a[j] === b[j]) j++;
    return a.slice(j) === b.slice(j + 1);
  }
  function formsHits(rt, rest) {
    var words = significant(rt); if (!words.length) words = fold(rt).split(" ").filter(Boolean);
    var rs = significant(rest), have = toSet(rs.join(" ")), forms = toSet(rs.map(wordForm).join(" "));
    var hits = words.filter(function (w) {
      return have[w] || forms[wordForm(w)] || rs.some(function (x) { return near1(w, x) || near1(wordForm(w), wordForm(x)); });
    }).length;
    return [hits, words.length];
  }
  function compareTitle(rest, seg, meta) {
    var rt = meta.title || "";
    if (meta.updates && meta.updates.length && RX_RETRACTED_LABEL.test(rt)) {
      var res0 = compareTitle(rest, seg, Object.assign({}, meta, { title: rt.replace(RX_RETRACTED_LABEL, ""), updates: [] }));
      res0.registry = rt;
      return res0;
    }
    var res = compareTitleOne(rest, seg, meta);
    if (res.status === "match") return res;
    // the chapter number is part of the registry title and seldom of the reference; the registry title is still shown
    if (RX_CHAPTER_LABEL.test(rt) && !RX_CHAPTER_LABEL.test(rest)) {
      var rc = compareTitleOne(rest, seg, Object.assign({}, meta, { title: rt.replace(RX_CHAPTER_LABEL, "") }));
      if (rc.status === "match") { rc.registry = rt; return rc; }
    }
    // the reference gives another title of the record (the registry lists the original first, then the translation)
    var alts = meta.altTitles || [];
    for (var i = 0; i < alts.length; i++) {
      var r = compareTitleOne(rest, seg, Object.assign({}, meta, { title: alts[i] }));
      if (r.status === "match") { r.explanation = { code: "t_match_alt", params: { title: meta.title || "" } }; return r; }
    }
    // the same words in another form: the plural, British spelling, one letter mistyped in a long word
    if (res.explanation.code === "t_uncertain" || res.explanation.code === "t_differs") {
      var fh = formsHits(rt, rest);
      if (fh[1] && fh[0] / fh[1] >= TH.title_match)
        return F("title", "match", res.source, res.parsed, rt, "t_match_forms", { hits: fh[0], of: fh[1], pct: Math.round(fh[0] / fh[1] * 100) }, res.score);
    }
    // the title cited in English translation (often in brackets): no words to compare, which is not a difference
    if (res.status === "differs" && seg && translated(seg, rt))
      return F("title", "unrecognized", res.source, res.parsed, rt, "t_translated", {}, res.score);
    return res;
  }
  function compareTitleOne(rest, seg, meta) {
    var rt = meta.title || "";
    if (!rt) return F("title", "unavailable", seg, null, null, "t_unavailable");
    var words = significant(rt); if (!words.length) words = fold(rt).split(" ").filter(Boolean);
    var restSig = significant(rest), parsed = seg ? fold(seg) : null;
    if (!restSig.length) return F("title", "missing", seg, parsed, rt, "t_missing", { hits: 0, of: words.length });
    var rec = toSet(restSig.join(" "));
    var hits = words.filter(function (w) { return rec[w]; }).length, cov = hits / words.length;
    var main = rt.split(/\s*[:?!]\s+|\s+[–—-]\s+|\.\s+/)[0];
    var mw = significant(main), hm = mw.filter(function (w) { return rec[w]; }).length;
    var E = explainedSet(meta);
    var foreign = uniq(restSig.filter(function (w) { return !explained(w, E); }));
    var score = { hits: hits, of: words.length, coverage: Math.round(cov * 1000) / 1000, foreign: foreign };
    var pct = Math.round(cov * 100);
    if (cov >= TH.title_match) return F("title", "match", seg, parsed, rt, "t_match", { hits: hits, of: words.length, pct: pct }, score);
    // the same letters spaced differently: "Crosscultural" / "Cross-Cultural", "M editerranean" in a registry title
    if (words.length >= 3 && fold(rest).split(" ").join("").indexOf(fold(rt).split(" ").join("")) >= 0)
      return F("title", "match", seg, parsed, rt, "t_match_letters", {}, score);
    if (mw.length >= 3 && mw.length < words.length && hm / mw.length >= TH.title_match)
      return F("title", "match", seg, parsed, rt, "t_match_main", { hits: hm, of: mw.length }, score);
    if (cov < TH.title_differ) {
      if (foreign.length >= TH.foreign_min) {
        var sf = script(foreign), sr = script(words);
        if (sf && sr && sf !== sr) return F("title", "unrecognized", seg, parsed, rt, "t_script", {}, score);
        return F("title", "differs", seg, parsed, rt, "t_differs", { hits: hits, of: words.length, pct: pct, foreign: foreign.slice(0, 8).join(", ") }, score);
      }
      var wset = toSet(words.join(" "));
      var titleLike = seg ? significant(seg).filter(function (w) { return wset[w] || !explained(w, E); }) : [];
      if (titleLike.length >= 3) return F("title", "unrecognized", seg, parsed, rt, "t_uncertain", { hits: hits, of: words.length, pct: pct }, score);
      return F("title", "missing", seg, parsed, rt, "t_missing", { hits: hits, of: words.length }, score);
    }
    return F("title", "unrecognized", seg, parsed, rt, "t_uncertain", { hits: hits, of: words.length, pct: pct }, score);
  }
  var GROUP_STOP = toSet("the of on and for in to their a an de");
  // The organisation the registry lists first is named at the start of the reference, in any order of its words
  // ("EFSA PPR Panel (EFSA Panel on Plant Protection Products and their Residues)" for "EFSA Panel on Plant Protection
  // Products and their Residues (PPR)"). Every word of the name must be there; one word must open the reference.
  function groupAtStart(rest, group) {
    var words = fold(group).split(" ").filter(function (w) { return w && !GROUP_STOP[w]; });
    var head = fold(rest).split(" ").filter(Boolean);
    if (!words.length || !head.length) return false;
    if (words.length === 1) return words[0].length >= 3 && head[0] === words[0];
    var near = toSet(head.slice(0, 2 * words.length + 3).join(" "));
    if (words.every(function (w) { return near[w]; })) return true;
    // the abbreviation the registry adds in brackets ("EFSA Panel on Biological Hazards (BIOHAZ)") is often left out
    // of the reference; the name without it must still have three words
    var core = group.replace(/\s*\([^()]*\)\s*$/, "");
    words = fold(core).split(" ").filter(function (w) { return w && !GROUP_STOP[w]; });
    if (core !== group && words.length >= 3 && words.every(function (w) { return near[w]; })) return true;
    // or the reference names the panel by that abbreviation and one more word of the name, the rest written out in
    // another way ("EFSA (CONTAM)", "EFSA NDA Panel", "European Food Safety Authority Panel on … (ANS)"); the
    // abbreviation tells the panels of one body apart
    var m = /\(([A-Za-z][A-Za-z-]{2,11})\)\s*$/.exec(group);
    var acr = m ? fold(m[1]).replace(/ /g, "") : "";
    return acr.length >= 3 && !!near[acr] && words.some(function (w) { return near[w]; });
  }
  // the surnames of the authors after the first one, as far as they can be read (at most n)
  function nextAuthors(rest, author, n) {
    var out = [], pos = author.end || 0;
    while (author.state === "ok" && out.length < n) {
      var m = /^\s*(?:[,;&]\s*(?:(?:and|и|&)\s+)?|(?:and|и)\s+)/.exec(rest.slice(pos));
      if (!m) break;
      var nx = parseAuthor(rest.slice(pos + m[0].length));
      if (nx.state !== "ok") break;
      out.push(nx.parsed);
      pos += m[0].length + nx.end;
    }
    return out;
  }
  function compareAuthor(author, meta, rest) {
    var reg = meta.firstAuthor;
    if (!reg) return F("firstAuthor", "unavailable", author.source, author.parsed, null, "a_unavailable");
    // an organisation as the first author, named at the start of the reference
    if (meta.firstGroup && groupAtStart(rest || "", meta.firstGroup))
      return F("firstAuthor", "match", author.source, author.parsed, reg, "a_group", { group: meta.firstGroup });
    if (author.state === "missing") return F("firstAuthor", "missing", null, null, reg, "a_missing");
    if (author.state !== "ok") return F("firstAuthor", "unrecognized", null, null, reg, "a_unrecognized");
    var a = fold(author.parsed), b = fold(reg);
    if (a === b || b.split(" ").indexOf(a) >= 0 || a.split(" ").indexOf(b) >= 0 || a.replace(/ /g, "") === b.replace(/ /g, ""))
      return F("firstAuthor", "match", author.source, author.parsed, reg, "a_match");
    // compound surnames written in part ("de González" / "Nuñez De González")
    var la = a.split(" ").pop(), lb = b.split(" ").pop();
    if (la.length >= 3 && la === lb) return F("firstAuthor", "match", author.source, author.parsed, reg, "a_match");
    // the surname in the full name of an author marked first: given and family names swapped in the registry
    // ("Saad" / given "Saad", family "M.S."), or two authors marked first
    if ((meta.firstNames || []).some(function (n) { return (" " + fold(n) + " ").indexOf(" " + a + " ") >= 0; }))
      return F("firstAuthor", "match", author.source, author.parsed, reg, "a_match");
    // a letter of the surname moved into the given names of a registry record in capitals ("P. B" + "OUCHON" for Bouchon)
    if ((meta.firstNames || []).some(function (n) {
      var t = fold(n).split(" "), w = n.split(/\s+/).pop();
      return t.length >= 2 && t[t.length - 2].length === 1 && t[t.length - 2] + t[t.length - 1] === a && w === w.toUpperCase() && w !== w.toLowerCase() && t[t.length - 1].length >= 4;
    }))
      return F("firstAuthor", "match", author.source, author.parsed, reg, "a_match");
    // the registry lists a group first and the reference starts with the first person after it
    var fp = fold(meta.firstPerson);
    if (fp && (fp === a || fp.replace(/ /g, "") === a.replace(/ /g, "")))
      return F("firstAuthor", "match", author.source, author.parsed, reg, "a_after_group", { person: meta.firstPerson });
    // only initials where the registry should have the surname ("C", "S"): nothing to compare
    if (b.split(" ").every(function (t) { return t.length <= 1; }))
      return F("firstAuthor", "unavailable", author.source, author.parsed, reg, "a_initials");
    // letters the registry lost to a broken encoding ("\ufffdzelmas" for "Özelmas"): the rest agrees, compare by eye
    // (folded text has only letters, digits and spaces, so nothing to escape)
    // A "?" in place of the lost letter ("?lejkovec" for "\u0160lejkovec") counts the same
    var rq = reg.replace(/\?/g, "\ufffd");
    if (rq.indexOf("\ufffd") >= 0 && new RegExp("^(?:" + rq.split("\ufffd").map(fold).join("[^ ]?") + ")$", "u").test(a))
      return F("firstAuthor", "unrecognized", author.source, author.parsed, reg, "a_garbled");
    // ... or the first letter dropped where the reference has a letter outside ASCII ("LEJKOVEC" for "\u0160lejkovec")
    var src = String(author.parsed || "").split(/\s+/).filter(Boolean), al = a.split(" ").pop(), blw = b.split(" ").pop();
    if (b && src.length && src[src.length - 1].charCodeAt(0) > 127 && al.slice(1) === blw && blw.length >= 4)
      return F("firstAuthor", "unrecognized", author.source, author.parsed, reg, "a_garbled");
    // ... or Latin letters with Chinese signs among them, UTF-8 read in a Chinese code page ("R\u8e8eTLER" for "R\u00dcTTLER")
    if (/[\u3400-\u9fff]/.test(reg) && /[A-Za-z]/.test(reg))
      return F("firstAuthor", "unrecognized", author.source, author.parsed, reg, "a_garbled");
    // a surname cut short at ten signs in the registry ("Hajimahmoo" for "Hajimahmoodi", "M. El-Mess"): some publishers
    // deposit names cut to that length
    if (reg.trim().length === 10 && blw.length >= 4 && al.indexOf(blw) === 0 && al !== blw)
      return F("firstAuthor", "unrecognized", author.source, author.parsed, reg, "a_cut", { first: reg });
    // the last letter of the surname missing in the registry ("Noguch" for "Noguchi"): which one is right is for a person
    if (blw.length >= 5 && al.length === blw.length + 1 && al.indexOf(blw) === 0)
      return F("firstAuthor", "unrecognized", author.source, author.parsed, reg, "a_short", { first: reg });
    // ... or one or two letters more in the registry ("Amadoubr" for "Amadou", markup left in a deposited name)
    if (al.length >= 5 && blw.indexOf(al) === 0 && blw.length - al.length >= 1 && blw.length - al.length <= 2)
      return F("firstAuthor", "unrecognized", author.source, author.parsed, reg, "a_long", { first: reg });
    // the given name and the surname written as one word in the registry ("Shipradeep" for "Deep, S."): the registry
    // word ends with the cited surname and begins with the cited initial
    var ini = String(author.source || "").slice(String(author.parsed || "").length).match(new RegExp("[" + UP + "]", "g"));
    if (ini && al.length >= 4 && blw.length - al.length >= 3 && blw.slice(-al.length) === al && blw[0] === fold(ini[0]))
      return F("firstAuthor", "unrecognized", author.source, author.parsed, reg, "a_joined", { first: reg });
    // an address deposited as the first author ("Central Research Laboratory, ..., Chennai-600 078, India"): not a person
    // to compare with
    if ((reg.match(/,/g) || []).length >= 2 && /\b(?:University|Laboratory|Department|Faculty|College|Institute|Hospital|School)\b/.test(reg))
      return F("firstAuthor", "unrecognized", author.source, author.parsed, reg, "a_affiliation");
    var sa = script([a]), sb = script([b]);
    if (sa && sb && sa !== sb) return F("firstAuthor", "unrecognized", author.source, author.parsed, reg, "a_script");
    // the surname of the second or third author of the record: some records put the corresponding author or an
    // organisation first, and which order is right cannot be told from the registry
    var fams = (meta.families || []).slice(1, 3);
    for (var i = 0; i < fams.length; i++) {
      var fn = fold(fams[i]);
      if (fn && (fn === a || fn.replace(/ /g, "") === a.replace(/ /g, "")))
        return F("firstAuthor", "unrecognized", author.source, author.parsed, reg, "a_later", { position: i + 2, first: reg });
    }
    // further down the list (a record that lists the authors in reverse, after an organisation); kept only for the same
    // work, see analyse()
    var all = (meta.authors || []).slice(3);
    for (var k = 0; k < all.length; k++) {
      var fw = fold(all[k].indexOf(",") >= 0 ? all[k].split(",")[0] : all[k]).split(" ").pop();
      if (fw && fw.length >= 3 && fw === al)
        return F("firstAuthor", "unrecognized", author.source, author.parsed, reg, "a_later", { position: k + 4, first: reg });
    }
    // the other way round: the first author of the record is the second or third author of the reference (a record
    // that lost the first authors, "Pan A, Sun Q" with Sun alone in the registry)
    var bl = b.split(" ").pop(), na = nextAuthors(rest || "", author, 2);
    for (var j = 0; j < na.length; j++) {
      if (fold(na[j]).split(" ").pop() === bl && bl.length >= 2)
        return F("firstAuthor", "unrecognized", author.source, author.parsed, reg, "a_cited_later", { position: j + 2, first: reg });
    }
    return F("firstAuthor", "differs", author.source, author.parsed, reg, "a_differs");
  }
  function compareYear(year, meta) {
    var ys = meta.years || [], regs = ys.join(", ");
    if (!ys.length) return F("year", "unavailable", year.source, year.parsed, null, "y_unavailable");
    if (year.state === "missing") return F("year", "missing", null, null, regs, "y_missing");
    if (year.state === "ambiguous") return F("year", "unrecognized", null, null, regs, "y_ambiguous", { candidates: year.candidates.join(", ") });
    if (ys.indexOf(+year.parsed) >= 0) return F("year", "match", year.source, year.parsed, regs, "y_match", { years: regs });
    if (ys.some(function (y) { return Math.abs(+year.parsed - y) === 1; }))
      return F("year", "unrecognized", year.source, year.parsed, regs, "y_near", { years: regs });
    // only the date it was put online (often a back issue digitised years later), and the reference is older
    if (meta.hasPrint === false && +year.parsed < Math.min.apply(null, ys))
      return F("year", "unrecognized", year.source, year.parsed, regs, "y_online_only", { years: regs });
    // the year the DOI was registered, before the issue: the article was online ahead of print
    if (meta.created === +year.parsed && meta.created < Math.min.apply(null, ys))
      return F("year", "unrecognized", year.source, year.parsed, regs, "y_created", { years: regs, created: meta.created });
    // the record has only the date it went online and no volume: it was not updated when the article got its issue,
    // which is often a year or more later
    if (meta.hasPrint === false && !meta.volume && +year.parsed - Math.max.apply(null, ys) > 1 && +year.parsed - Math.max.apply(null, ys) <= 3)
      return F("year", "unrecognized", year.source, year.parsed, regs, "y_no_issue", { years: regs });
    return F("year", "differs", year.source, year.parsed, regs, "y_differs", { years: regs });
  }

  // ---------- record ----------
  function analyse(rec) {
    var d = findDoi(rec.raw); for (var k in d) rec[k] = d[k];
    var rest = stripIds(rec.raw).replace(/[\u2010-\u2012]/g, "-");  // typeset hyphens: "Crowe‐White" is one surname
    rec._rest = rest; rec._author = parseAuthor(rest); rec._year = parseYear(rest); rec._seg = titleSegment(rest, rec._author);
    if (rec.dupOf === undefined) rec.dupOf = null;
    return rec;
  }
  function compare(rec, ev) {
    if (ev) { var r = {}; for (var k in ev) if (k !== "meta") r[k] = ev[k]; rec.registry = r; } else rec.registry = null;
    var meta = ev ? ev.meta : null;
    rec.registryRecord = meta || null;
    if (meta) {
      rec.fields = { title: compareTitle(rec._rest, rec._seg, meta), firstAuthor: compareAuthor(rec._author, meta, rec._rest), year: compareYear(rec._year, meta) };
      // another author order is forgiven only for the same work: with another title the DOI may be a co-author's
      // other paper, and the surname stays a discrepancy
      var fa = rec.fields.firstAuthor;
      if ((fa.explanation.code === "a_cited_later" || fa.explanation.code === "a_later" && fa.explanation.params.position > 3)
          && rec.fields.title.status !== "match") {
        fa.status = "differs"; fa.explanation = { code: "a_differs", params: {} };
      }
    } else {
      var a = rec._author, y = rec._year;
      rec.fields = {
        title: F("title", "not_checked", rec._seg, null, null, "nometa"),
        firstAuthor: F("firstAuthor", "not_checked", a.source, a.parsed, null, "nometa"),
        year: F("year", "not_checked", y.source, y.parsed, null, "nometa")
      };
    }
    rec.notChecked = NOT_CHECKED.slice();
    classify(rec);
    return rec;
  }
  function M(code, tone, params) { return { code: code, params: params || {}, tone: tone || "" }; }
  function classify(rec) {
    var msgs = [], ev = rec.registry || {}, out = ev.outcome, st = {}, cat, head;
    CHECKED.forEach(function (k) { st[k] = rec.fields[k].status; });
    rec.partial = false;
    if (rec.doiFormat === "none") {
      cat = "manual"; head = M("no_doi");
      var s = rec.search;
      if (s) {
        var found = s.found;
        if (s.status !== 200) msgs.push(M("search_failed", "", { status: s.status }));
        else if (found.length === 1) {
          msgs.push(M("search_found", "warn", { doi: found[0] }));
          if (s.nearYear) msgs.push(M("search_year_near"));
          if (s.preprints && s.preprints.length) msgs.push(M("search_preprint", "", { dois: s.preprints.join(", ") }));
        }
        else if (found.length) msgs.push(M("search_many", "", { count: found.length, dois: found.join(", ") }));
        else msgs.push(M("search_none"));
      }
    }
    else if (rec.doiFormat === "invalid") { cat = "manual"; head = M("bad_format"); }
    else if (out === "technical") {
      cat = "incomplete"; head = M("technical");
      if (ev.crossref === "not_found") msgs.push(M("cr_not_found"));
      if (ev.detail) msgs.push({ code: ev.detail.code, params: ev.detail.params, tone: "" });
    } else if (out === "other_ra") { cat = "manual"; head = M("other_ra", "", { ra: ev.ra }); msgs.push(M("cr_not_found")); }
    else if (out === "not_found") {
      cat = "manual"; head = M("not_in_doi_system", "err"); msgs.push(M("cr_not_found"));
      if (ev.trimmed) {
        msgs.push(M(rec.doi.search(RX_DOI_DASH) >= 0 ? "doi_dashes" : "doi_trimmed", "warn", { doi: ev.trimmed }));
        var other = CHECKED.filter(function (k) { return st[k] !== "match"; });
        msgs.push(other.length ? M("doi_trimmed_differ", "", { fields: other }) : M("doi_trimmed_agree", "", { doi: ev.trimmed }));
      }
    }
    else if (out === "ra_inconsistent") { cat = "manual"; head = M("ra_inconsistent", "", { ra: ev.ra }); msgs.push(M("cr_not_found")); }
    else if (out === "invalid_ra") { cat = "manual"; head = M("bad_format"); msgs.push(M("cr_not_found")); }
    else {
      var src = ev.source;
      msgs.push(out === "csl" ? M("found_csl", "", { ra: src }) : M("found_" + String(src || "").toLowerCase()));
      var differ = CHECKED.filter(function (k) { return st[k] === "differs"; });
      var matched = CHECKED.filter(function (k) { return st[k] === "match"; });
      var unrec = CHECKED.filter(function (k) { return st[k] === "unrecognized"; });
      if (differ.length) { cat = "mismatch"; head = M("fields_differ", "err", { fields: differ }); }
      else if (unrec.length) {
        cat = "manual"; head = M("fields_uncertain", "", { fields: unrec });
        if (matched.length) msgs.push(M("match_some", "", { source: src, fields: matched }));
      } else if (!matched.length && CHECKED.every(function (k) { return st[k] === "missing" || st[k] === "unavailable"; })) {
        cat = "lookup"; head = M("metadata_only"); msgs.push(M("metadata_only_body"));
      } else if (!matched.length) { cat = "manual"; head = M("fields_unrecognized"); msgs.push(M("fields_unrecognized_body")); }
      else {
        cat = "match"; head = M("checked_fields_match");
        if (matched.length === 3) msgs.push(M("match_all", "", { source: src }));
        else { rec.partial = true; msgs.push(M("match_some", "", { source: src, fields: matched })); }
      }
      // a retracted or withdrawn work: the fields may agree, but the reference needs a human decision
      var meta = rec.registryRecord || {}, ups = meta.updates || [];
      if (ups.length) {
        var u = ups[0], note = M("upd_" + u.type, "warn", { ref: [u.doi ? "DOI " + u.doi : "", u.date].filter(Boolean).join(", ") });
        if (cat === "match" || cat === "lookup") { msgs.unshift(head); cat = "manual"; head = note; }
        else msgs.unshift(note);
        msgs.push(M("upd_src_" + (u.source === "retraction-watch" ? "retraction_watch" : "publisher")));
      }
      if (meta.noticeFor && meta.noticeFor.length) msgs.push(M("is_notice", "warn", { doi: meta.noticeFor[0] }));
      msgs.push(M("scope_note"));
    }
    if (rec.dupOf) msgs.push(M("dup", "warn", { n: rec.dupOf }));
    if ((rec.doiCount || 0) > 1) msgs.push(M("multi_doi", "", { count: rec.doiCount }));
    rec.category = cat; rec.headline = head; rec.messages = msgs;
  }
  function pub(rec) { var o = {}; for (var k in rec) if (k.charAt(0) !== "_") o[k] = rec[k]; return o; }
  function summarize(recs) {
    var counts = { match: 0, mismatch: 0, manual: 0, incomplete: 0, lookup: 0, pending: 0 }, keys = {};
    recs.forEach(function (r) { counts[r.category || "pending"]++; if (r.doiKey) keys[r.doiKey] = 1; });
    return { records: recs.length, counts: counts, uniqueDois: Object.keys(keys).length,
             duplicates: recs.filter(function (r) { return r.dupOf; }).length,
             retracted: recs.filter(function (r) { return r.registryRecord && (r.registryRecord.updates || []).length; }).length,
             partialMatches: recs.filter(function (r) { return r.category === "match" && r.partial; }).length };
  }
  // Marks duplicates; returns analysed records in input order (nothing is removed).
  function prepare(text) {
    var sp = splitRecords(text), recs = sp.records.map(analyse), first = {};
    recs.forEach(function (r) { if (r.doiKey) { if (first[r.doiKey]) r.dupOf = first[r.doiKey]; else first[r.doiKey] = r.n; } });
    return { split: sp, records: recs };
  }
  // Checks records one after another; onRecord(rec) after each. A failing record never stops the run.
  // the title of a notice about another work: a found record with it is not the work cited
  var RX_NOTICE_TITLE = /^\s*(?:correction|corrigendum|erratum|retraction(?:\s+note)?|retracted|expression\s+of\s+concern|reply\s+to|response\s+to|comment\s+on|peer\s+review)\b/i;
  function searchUrl(rec) {
    var q = rec._rest.replace(URL_RX, " ").split(/\s+/).filter(Boolean).join(" ").slice(0, 300);
    return "https://api.crossref.org/works?query.bibliographic=" + encodeURIComponent(q) + "&rows=3";
  }
  // A reference without a DOI, on request: Crossref's search by the text of the reference. A DOI is suggested only
  // when exactly one of the first three records has the title, first author and year of the reference. A hint for the
  // reader, never a positive result: the reference stays a manual check.
  function searchDoi(rec, fetchFn, now) {
    var url = searchUrl(rec);
    return Promise.resolve(fetchFn(url)).then(function (r) {
      var ev = { url: url, status: r.status, at: now(), found: [], preprints: [], nearYear: false };
      if (r.status !== 200 || !r.body || typeof r.body !== "object") return ev;
      var cands = [];
      (((r.body.message || {}).items) || []).slice(0, 3).forEach(function (h) {
        var meta = metaCrossref(h);
        // a notice about the work (correction, reply, peer review report) is not the work, unless the reference cites one
        if (h.type === "peer-review" || (RX_NOTICE_TITLE.test(meta.title) && !RX_NOTICE_TITLE.test(rec._seg))) return;
        var y = compareYear(rec._year, meta);
        // a year one off (online and print) is accepted when title and first author agree; the reader is told
        if (compareTitle(rec._rest, rec._seg, meta).status === "match" && covers(rec._seg, meta)
            && compareAuthor(rec._author, meta, rec._rest).status === "match"
            && (y.status === "match" || y.explanation.code === "y_near") && h.DOI)
          cands.push([h.DOI, h.type === "posted-content", y.status === "match"]);
      });
      // a year that agrees wins over a year one off; the published work wins over its preprint, which is named
      var exact = cands.filter(function (c) { return c[2]; });
      if (exact.length) cands = exact;
      var pub = cands.filter(function (c) { return !c[1]; });
      var main = pub.length ? pub : cands;
      ev.found = main.map(function (c) { return c[0]; });
      ev.preprints = pub.length ? cands.filter(function (c) { return c[1]; }).map(function (c) { return c[0]; }) : [];
      ev.nearYear = main.length > 0 && !exact.length;
      return ev;
    });
  }
  function covers(seg, meta) {
    // the other way round too: the title of the reference is in the record ("Medicated chewing gum: a review of formulation"
    // is in "Formulation development and evaluation of medicated chewing gum…", but not the reverse)
    var reg = toSet(significant((meta.title || "") + " " + (meta.subtitle || "")).join(" "));
    // the journal after the title ("…, Journal of Food Engineering") is not counted against it
    var journal = toSet(significant((meta.container || []).join(" ")).join(" "));
    var words = significant(seg).filter(function (w) { return reg[w] || !journal[w]; });
    return words.length > 0 && words.filter(function (w) { return reg[w]; }).length / words.length >= TH.title_match;
  }
  function searchable(rec) {
    // all three checked fields must be read, or no record can agree with the reference
    return rec.doiFormat === "none" && rec._author.state === "ok" && rec._year.state === "ok" && !!rec._seg;
  }
  function checkRecords(recs, opts) {
    opts = opts || {};
    var fetchFn = opts.fetch || browserFetch, now = opts.now || nowIso, cache = opts.cache || {}, i = 0;
    var cancelled = opts.isCancelled || function () { return false; };
    function next() {
      if (i >= recs.length || cancelled()) return Promise.resolve(recs);
      var r = recs[i++], p;
      if (r.doiFormat === "ok") {
        var k = r.doiKey;
        if (!cache[k]) cache[k] = lookup(r.doi, fetchFn, now).catch(function () {
          return { queries: [], outcome: "technical", detail: { code: "tech_network", params: { service: "Crossref" } } };
        });
        p = cache[k];
      } else if (opts.search && searchable(r)) {
        p = searchDoi(r, fetchFn, now).catch(function () {  // one bad record never stops the run
          return { url: searchUrl(r), status: 0, at: now(), found: [] };
        }).then(function (s) { r.search = s; return null; });
      } else p = Promise.resolve(null);
      return p.then(function (ev) {
        if (cancelled()) return recs;
        compare(r, ev);
        if (ev && ev.outcome === "technical") delete cache[r.doiKey]; // a later retry must ask again
        if (opts.onRecord) opts.onRecord(r);
        return opts.delay ? new Promise(function (res) { setTimeout(res, opts.delay); }).then(next) : next();
      });
    }
    return next();
  }
  function checkText(text, opts) {
    opts = opts || {};
    var now = opts.now || nowIso, started = now(), prep = prepare(text);
    return checkRecords(prep.records, opts).then(function (recs) { return buildRun(text, prep.split, recs, started, now()); });
  }
  function buildRun(text, sp, recs, started, finished) {
    return {
      tool: TOOL, version: VERSION, startedAt: started, finishedAt: finished,
      scope: { checkedFields: CHECKED.slice(), notChecked: NOT_CHECKED.slice(),
               thresholds: { titleMatch: TH.title_match, titleDiffer: TH.title_differ, foreignMin: TH.foreign_min } },
      sources: SOURCES,
      input: { text: text, split: { mode: sp.mode, joined: sp.joined, ignored: sp.ignored } },
      summary: summarize(recs),
      records: recs.map(pub)
    };
  }
  function renderMessage(m, lang, i18n) {
    var L = i18n[lang], tpl = L.msg[m.code] || m.code, p = m.params || {};
    for (var k in p) {
      var v = p[k];
      if (k === "fields" && Array.isArray(v)) v = v.map(function (f) { return L.fieldLower[f]; }).join(", ");
      tpl = tpl.split("{" + k + "}").join(String(v));
    }
    return tpl;
  }

  root.JVARCheck = {
    VERSION: VERSION, TOOL: TOOL, CHECKED: CHECKED, NOT_CHECKED: NOT_CHECKED, TH: TH, SOURCES: SOURCES,
    fold: fold, significant: significant, splitRecords: splitRecords, findDoi: findDoi, cleanDoi: cleanDoi,
    parseYear: parseYear, parseAuthor: parseAuthor, prepare: prepare, analyse: analyse, compare: compare,
    lookup: lookup, searchUrl: searchUrl, checkRecords: checkRecords, checkText: checkText, buildRun: buildRun, summarize: summarize,
    crossrefUrl: crossrefUrl, raUrl: raUrl, dataciteUrl: dataciteUrl, doiLink: doiLink, browserFetch: browserFetch,
    renderMessage: renderMessage, nowIso: nowIso
  };
})(typeof window !== "undefined" ? window : this);
