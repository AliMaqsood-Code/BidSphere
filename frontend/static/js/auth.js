(() => {
  const form = document.querySelector("[data-auth-form]");
  if (!form) return;
  const kind = form.dataset.authForm;

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    BS.clearErrors(form);
    const data = Object.fromEntries(new FormData(form));

    if (kind === "register") {
      if (data.password !== data.confirm) {
        BS.fieldError(form, "confirm", "The two passwords do not match.");
        return;
      }
      delete data.confirm;
    }

    BS.busy(form, true);
    const res = await BS.api(`/api/accounts/${kind}/`, { method: "POST", data });
    if (res.ok) {
      window.location.href = form.dataset.next || "/";
      return;
    }
    BS.busy(form, false);
    BS.showErrors(form, res.data && res.data.error, kind === "register" ? "password" : "");
  });
})();