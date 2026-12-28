(() => {
  const results = document.getElementById("results");
  const buttons = document.querySelectorAll("[data-view-toggle]");
  if (!results || !buttons.length) return;
  const key = "bs-view";

  const setView = (view) => {
    results.classList.toggle("auction-list", view === "list");
    results.classList.toggle("auction-grid", view !== "list");
    buttons.forEach((button) => {
      const on = button.dataset.viewToggle === view;
      button.classList.toggle("active", on);
      button.setAttribute("aria-pressed", String(on));
    });
    try { sessionStorage.setItem(key, view); } catch (_) {}
  };

  let saved = "grid";
  try { saved = sessionStorage.getItem(key) === "list" ? "list" : "grid"; } catch (_) {}
  setView(saved);
  buttons.forEach((button) => button.addEventListener("click", () => setView(button.dataset.viewToggle)));

  document.querySelectorAll("[data-autosubmit]").forEach((el) =>
    el.addEventListener("change", () => el.form.submit()));
})();