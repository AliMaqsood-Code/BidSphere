(function () {
  var key = "bs-theme";
  function apply(mode) { document.documentElement.setAttribute("data-bs-theme", mode); }
  var saved = null;
  try { saved = localStorage.getItem(key); } catch (e) {}
  apply(saved === "dark" ? "dark" : "light");
  window.BSTheme = {
    get: function () { return document.documentElement.getAttribute("data-bs-theme"); },
    set: function (mode) {
      apply(mode);
      try { localStorage.setItem(key, mode); } catch (e) {}
      document.dispatchEvent(new CustomEvent("themechange", { detail: mode }));
    }
  };
})();

document.documentElement.classList.add("js");