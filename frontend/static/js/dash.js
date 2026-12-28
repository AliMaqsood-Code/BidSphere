(() => {
  // Any form with data-api posts JSON to that endpoint, then reloads or redirects.
  document.querySelectorAll("form[data-api]").forEach((form) =>
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (form.dataset.confirm) {
        const ok = await BS.confirm({
          title: form.dataset.confirm,
          confirmText: form.dataset.confirmButton || "Confirm",
        });
        if (!ok) return;
      }
      BS.clearErrors(form);
      const data = Object.fromEntries(new FormData(form));
      (form.dataset.bools || "").split(",").filter(Boolean).forEach((name) => {
        data[name] = form.elements[name].checked;
      });
      BS.busy(form, true);
      const res = await BS.api(form.dataset.api, { method: form.dataset.method || "POST", data });
      BS.busy(form, false);
      if (res.ok) {
        BS.toast(form.dataset.success || "Saved.", "success");
        if (form.dataset.redirect) {
          const id = (res.data && res.data.id) || "";
          setTimeout(() => (location.href = form.dataset.redirect.replace("{id}", id)), 500);
        } else setTimeout(() => location.reload(), 700);
      } else BS.showErrors(form, res.data && res.data.error);
    }));

  // Buttons that call an endpoint directly.
  document.querySelectorAll("button[data-click-api]").forEach((button) =>
    button.addEventListener("click", async () => {
      if (button.dataset.confirm) {
        const ok = await BS.confirm({
          title: button.dataset.confirm,
          confirmText: button.dataset.confirmButton || "Delete",
          danger: button.dataset.danger !== "0",
        });
        if (!ok) return;
      }
      const res = await BS.api(button.dataset.clickApi, {
        method: button.dataset.method || "POST",
        data: button.dataset.json ? JSON.parse(button.dataset.json) : null,
      });
      if (res.ok) location.reload(); else BS.toast(BS.errorText(res), "danger");
    }));

  // Watchlist: remove the card when its heart is switched off.
  const watchResults = document.getElementById("watch-results");
  if (watchResults) document.addEventListener("watch:change", (event) => {
    if (event.detail.active) return;
    const button = watchResults.querySelector(`[data-watch="${event.detail.id}"]`);
    if (button) button.closest(".auction-card").remove();
    if (!watchResults.querySelector(".auction-card")) {
      watchResults.replaceWith(document.getElementById("watch-empty").content.cloneNode(true));
    }
  });

  // Addresses
  const form = document.getElementById("address-form");
  if (!form) return;
  const modalElement = document.getElementById("address-modal");
  const modal = new bootstrap.Modal(modalElement);
  const heading = modalElement.querySelector(".modal-title");
  const base = "/api/accounts/addresses/";
  let editing = null;

  const open = (data) => {
    form.reset();
    BS.clearErrors(form);
    editing = data ? data.id : null;
    heading.textContent = data ? "Edit address" : "Add address";
    if (data) {
      [...form.elements].forEach((el) => {
        if (el.name && el.type !== "checkbox" && data[el.name] !== undefined) el.value = data[el.name];
      });
      form.is_default.checked = data.is_default === "1";
    }
    modal.show();
  };

  document.querySelector("[data-add-address]").addEventListener("click", () => open(null));
  document.querySelectorAll("[data-edit-address]").forEach((button) =>
    button.addEventListener("click", () => open({ ...button.dataset })));

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    BS.clearErrors(form);
    const data = Object.fromEntries(new FormData(form));
    data.is_default = form.is_default.checked;
    BS.busy(form, true);
    const res = await BS.api(editing ? `${base}${editing}/` : base, {
      method: editing ? "PATCH" : "POST", data,
    });
    BS.busy(form, false);
    if (res.ok) {
      BS.toast("Address saved.", "success");
      setTimeout(() => location.reload(), 600);
    } else BS.showErrors(form, res.data && res.data.error);
  });

  document.querySelectorAll("[data-default-address]").forEach((button) =>
    button.addEventListener("click", async () => {
      const res = await BS.api(`${base}${button.dataset.defaultAddress}/`, {
        method: "PATCH", data: { is_default: true },
      });
      if (res.ok) location.reload(); else BS.toast(BS.errorText(res), "danger");
    }));

  document.querySelectorAll("[data-delete-address]").forEach((button) =>
    button.addEventListener("click", async () => {
      const ok = await BS.confirm({
        title: "Delete this address?", body: "Orders that already use it keep their copy.",
        confirmText: "Delete", danger: true,
      });
      if (!ok) return;
      const res = await BS.api(`${base}${button.dataset.deleteAddress}/`, { method: "DELETE" });
      if (res.ok) location.reload(); else BS.toast(BS.errorText(res), "danger");
    }));
})();