(() => {
  const modalEl = document.getElementById("crud-modal");
  const form = document.getElementById("crud-form");
  if (!modalEl || !form) return;
  const modal = new bootstrap.Modal(modalEl);
  const title = modalEl.querySelector(".modal-title");
  const base = form.dataset.endpoint;
  let editing = null;

  const toLocal = (iso) => {
    const d = new Date(iso);
    const p = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
  };

  const open = (data) => {
    form.reset();
    BS.clearErrors(form);
    editing = data ? data.id : null;
    title.textContent = `${data ? "Edit" : "New"} ${form.dataset.noun}`;
    [...form.elements].forEach((el) => {
      if (!el.name) return;
      if (el.type === "checkbox") {
        el.checked = data ? data[el.name] === "1" : el.defaultChecked;
      } else if (data && data[el.name] !== undefined) {
        el.value = el.type === "datetime-local" && data[el.name] ? toLocal(data[el.name]) : data[el.name];
      } else if (!data && el.type === "datetime-local") {
        el.value = toLocal(new Date(Date.now() + Number(el.dataset.days || 0) * 86400000).toISOString());
      }
    });
    modal.show();
  };

  document.querySelectorAll("[data-crud-new]").forEach((b) => b.addEventListener("click", () => open(null)));
  document.querySelectorAll("[data-crud-edit]").forEach((b) => b.addEventListener("click", () => open({ ...b.dataset })));

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    BS.clearErrors(form);
    const payload = {};
    for (const el of form.elements) {
      if (!el.name) continue;
      if (el.type === "checkbox") payload[el.name] = el.checked;
      else if (el.type === "datetime-local") {
        const d = new Date(el.value);
        if (Number.isNaN(d.getTime())) { BS.formAlert(form, "Choose valid dates."); return; }
        payload[el.name] = d.toISOString();
      } else payload[el.name] = el.value;
    }
    BS.busy(form, true);
    const res = await BS.api(editing ? `${base}${editing}/` : base, {
      method: editing ? "PATCH" : "POST", data: payload,
    });
    BS.busy(form, false);
    if (res.ok) {
      modal.hide();
      BS.toast("Saved.", "success");
      setTimeout(() => location.reload(), 600);
    } else BS.showErrors(form, res.data && res.data.error);
  });
})();