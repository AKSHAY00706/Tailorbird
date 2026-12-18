(function () {
  var root = document.documentElement;
  var saved = location.pathname.indexOf("/studio") === 0 ? "brass" : "light";
  try { saved = localStorage.getItem("theme") || saved; } catch (e) {}
  function apply(name) {
    root.dataset.theme = name;
    document.querySelectorAll("[data-set]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.set === name)); });
  }
  apply(saved);
  document.addEventListener("DOMContentLoaded", function () {
    apply(saved);
    document.querySelectorAll("[data-set]").forEach(function (b) {
      b.addEventListener("click", function () {
        saved = b.dataset.set; apply(saved);
        try { localStorage.setItem("theme", saved); } catch (e) {}
      });
    });
  });
})();