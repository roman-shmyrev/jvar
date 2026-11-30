// Shared by every page: language switch, mobile menu, anchor offset under the sticky header.
(function () {
  var root = document.documentElement;
  function pick() {
    try { var s = localStorage.getItem("jvar-lang"); if (s === "en" || s === "ru") return s; } catch (e) {}
    return (navigator.language || "en").toLowerCase().indexOf("ru") === 0 ? "ru" : "en";
  }
  var btn = document.querySelector(".menu-btn"), nav = document.getElementById("site-nav");
  function menuOpen() { return btn && btn.getAttribute("aria-expanded") === "true"; }
  function labels(l) {
    document.querySelectorAll("[data-aria-" + l + "]").forEach(function (e) {
      var open = e === btn && menuOpen();
      e.setAttribute("aria-label", e.getAttribute("data-aria-" + l + (open ? "-open" : "")) || e.getAttribute("data-aria-" + l));
    });
  }
  function apply(l) {
    root.setAttribute("data-lang", l);
    // a page written in one language (a guide) keeps that language for its text; only the interface switches
    root.setAttribute("lang", root.getAttribute("data-content-lang") || l);
    document.querySelectorAll(".lang button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.lang === l)); });
    var t = document.querySelector('meta[name="title-' + l + '"]');
    if (t) document.title = t.content;
    labels(l);
    document.dispatchEvent(new CustomEvent("jvar:lang", { detail: l }));
  }
  window.JVAR_LANG = function () { return root.getAttribute("data-lang") || "en"; };
  apply(pick());
  document.addEventListener("click", function (e) {
    var b = e.target.closest(".lang button");
    if (!b) return;
    try { localStorage.setItem("jvar-lang", b.dataset.lang); } catch (err) {}
    apply(b.dataset.lang);
  });

  // ---- mobile menu: explicit button, Esc closes, focus returns to the button
  function setMenu(open, focusBack) {
    if (!btn || !nav) return;
    btn.setAttribute("aria-expanded", String(open));
    nav.classList.toggle("open", open);
    labels(window.JVAR_LANG());
    if (open) { var first = nav.querySelector("a"); if (first) first.focus(); }
    else if (focusBack) btn.focus();
  }
  if (btn && nav) {
    btn.addEventListener("click", function () { setMenu(!menuOpen(), true); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && menuOpen()) { e.preventDefault(); setMenu(false, true); } });
    document.addEventListener("click", function (e) { if (menuOpen() && !nav.contains(e.target) && !btn.contains(e.target)) setMenu(false, false); });
    nav.addEventListener("focusout", function (e) {
      if (menuOpen() && e.relatedTarget && !nav.contains(e.relatedTarget) && e.relatedTarget !== btn && getComputedStyle(btn).display !== "none") setMenu(false, false);
    });
    var mq = window.matchMedia("(min-width: 961px)");
    (mq.addEventListener ? mq.addEventListener.bind(mq, "change") : mq.addListener.bind(mq))(function () { setMenu(false, false); });
  }

  // ---- anchors land below the sticky header
  var head = document.querySelector(".chart-head");
  function headH() { if (head) root.style.setProperty("--head-h", head.offsetHeight + "px"); }
  headH();
  window.addEventListener("resize", headH);
  document.addEventListener("jvar:lang", headH);
})();
