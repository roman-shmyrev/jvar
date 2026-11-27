// Language switch shared by every page. Both languages ship in the page; one is shown.
(function () {
  var root = document.documentElement;
  function pick() {
    try { var s = localStorage.getItem("jvar-lang"); if (s === "en" || s === "ru") return s; } catch (e) {}
    return (navigator.language || "en").toLowerCase().indexOf("ru") === 0 ? "ru" : "en";
  }
  function apply(l) {
    root.setAttribute("data-lang", l);
    root.setAttribute("lang", l);
    document.querySelectorAll(".lang button").forEach(function (b) {
      b.setAttribute("aria-pressed", String(b.dataset.lang === l));
    });
    var t = document.querySelector('meta[name="title-' + l + '"]');
    if (t) document.title = t.content;
    document.dispatchEvent(new CustomEvent("jvar:lang", { detail: l }));
  }
  apply(pick());
  document.addEventListener("click", function (e) {
    var b = e.target.closest(".lang button");
    if (!b) return;
    try { localStorage.setItem("jvar-lang", b.dataset.lang); } catch (err) {}
    apply(b.dataset.lang);
  });
  window.JVAR_LANG = function () { return root.getAttribute("data-lang") || "en"; };
})();
