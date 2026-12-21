(() => {
  // ----- Charts -----
  const raw = document.getElementById("chart-data");
  if (raw && window.Chart) {
    const data = JSON.parse(raw.textContent);
    let charts = [];
    const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    const draw = () => {
      charts.forEach((c) => c.destroy());
      Chart.defaults.color = css("--muted");
      Chart.defaults.borderColor = css("--line");
      Chart.defaults.font.family = css("--font-body");
      const palette = [css("--primary"), css("--success"), css("--warning"), css("--danger"), css("--muted"), css("--navy")];
      const bar = (id, set, color, horizontal) => new Chart(document.getElementById(id), {
        type: "bar",
        data: { labels: set.labels, datasets: [{ data: set.values, backgroundColor: color, borderRadius: 6 }] },
        options: { maintainAspectRatio: false, indexAxis: horizontal ? "y" : "x", plugins: { legend: { display: false } },
          scales: { [horizontal ? "x" : "y"]: { beginAtZero: true, ticks: { precision: 0 } } } },
      });
      charts = [
        bar("chart-created", data.created, css("--primary"), false),
        new Chart(document.getElementById("chart-status"), {
          type: "doughnut",
          data: { labels: data.status.labels, datasets: [{ data: data.status.values, backgroundColor: palette, borderColor: css("--card") }] },
          options: { maintainAspectRatio: false, plugins: { legend: { position: "bottom" } } },
        }),
        bar("chart-category", data.category, css("--success"), true),
      ];
    };
    draw();
    document.addEventListener("themechange", draw);
  }

  // ----- Reason dialog: reject, cancel, restrict -----
  const modalEl = document.getElementById("reason-modal");
  if (!modalEl) return;
  const modal = new bootstrap.Modal(modalEl);
  const form = document.getElementById("reason-form");
  const text = document.getElementById("reason-text");
  let current = null;

  document.querySelectorAll("[data-reason-url]").forEach((button) =>
    button.addEventListener("click", () => {
      current = { ...button.dataset };
      document.getElementById("reason-title").textContent = current.reasonTitle || "Reason";
      document.getElementById("reason-label").textContent = current.reasonLabel || "Reason";
      document.getElementById("reason-button").textContent = current.reasonButton || "Submit";
      text.value = "";
      BS.clearErrors(form);
      modal.show();
    }));
  modalEl.addEventListener("shown.bs.modal", () => text.focus());

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    BS.clearErrors(form);
    const field = current.reasonField || "reason";
    const value = text.value.trim();
    if (!value) { BS.formAlert(form, "Please write a reason."); return; }
    const data = { [field]: value };
    if (current.reasonExtra) Object.assign(data, JSON.parse(current.reasonExtra));
    BS.busy(form, true);
    const res = await BS.api(current.reasonUrl, { method: "POST", data });
    BS.busy(form, false);
    if (res.ok) {
      modal.hide();
      BS.toast("Done.", "success");
      setTimeout(() => location.reload(), 600);
    } else BS.showErrors(form, res.data && res.data.error);
  });
})();