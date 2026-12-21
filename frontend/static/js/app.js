window.BS = window.BS || {};
(() => {
  const BS = window.BS;

  // ---------- API ----------
  BS.csrf = () => document.querySelector('meta[name="csrf-token"]')?.content || "";
  BS.api = async (url, { method = "GET", data = null, body = null } = {}) => {
    const headers = { "X-CSRFToken": BS.csrf() };
    let payload = body;
    if (data !== null) {
      headers["Content-Type"] = "application/json";
      payload = JSON.stringify(data);
    }
    try {
      const response = await fetch(url, { method, headers, body: payload, credentials: "same-origin" });
      let json = null;
      try { json = await response.json(); } catch (_) {}
      return { ok: response.ok, status: response.status, data: json };
    } catch (_) {
      return { ok: false, status: 0, data: { error: "Network problem. Check your connection and try again." } };
    }
  };
  BS.errorText = (res, fallback = "Something went wrong. Please try again.") => {
    const e = res.data && res.data.error;
    if (typeof e === "string") return e;
    if (Array.isArray(e)) return e.join(" ");
    return fallback;
  };

  BS.formatPKR = (value) => {
    const n = Number(value);
    if (!Number.isFinite(n)) return "";
    const whole = Number.isInteger(n);
    return "Rs. " + n.toLocaleString("en-US", {
      minimumFractionDigits: whole ? 0 : 2, maximumFractionDigits: 2,
    });
  };

  // ---------- Toasts and dialogs ----------
  BS.toast = (message, type = "success") => {
    const icons = { success: "check-circle-fill", danger: "exclamation-triangle-fill", info: "info-circle-fill" };
    const el = document.createElement("div");
    el.className = `toast toast-${type}`;
    el.setAttribute("role", type === "danger" ? "alert" : "status");
    el.innerHTML = `<div class="toast-body"><i class="bi bi-${icons[type] || icons.info}"></i>
      <span class="toast-text"></span>
      <button type="button" class="btn-close" data-bs-dismiss="toast" aria-label="Close"></button></div>`;
    el.querySelector(".toast-text").textContent = message;
    document.getElementById("toasts").append(el);
    el.addEventListener("hidden.bs.toast", () => el.remove());
    new bootstrap.Toast(el, { delay: type === "danger" ? 7000 : 4000 }).show();
  };

  BS.confirm = ({ title = "Are you sure?", body = "", confirmText = "Confirm", danger = false } = {}) =>
    new Promise((resolve) => {
      const el = document.createElement("div");
      el.className = "modal fade";
      el.tabIndex = -1;
      el.innerHTML = `<div class="modal-dialog modal-dialog-centered"><div class="modal-content">
        <div class="modal-header"><h2 class="modal-title h5"></h2>
          <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button></div>
        <div class="modal-body"></div>
        <div class="modal-footer"><button type="button" class="btn btn-outline-secondary" data-bs-dismiss="modal">Cancel</button>
          <button type="button" class="btn" data-ok></button></div></div></div>`;
      el.querySelector(".modal-title").textContent = title;
      el.querySelector(".modal-body").textContent = body;
      const ok = el.querySelector("[data-ok]");
      ok.textContent = confirmText;
      ok.classList.add(danger ? "btn-danger" : "btn-primary");
      document.body.append(el);
      const modal = new bootstrap.Modal(el);
      let result = false;
      ok.addEventListener("click", () => { result = true; modal.hide(); });
      el.addEventListener("hidden.bs.modal", () => { el.remove(); resolve(result); });
      modal.show();
    });

  // ---------- Form helpers ----------
  BS.clearErrors = (form) => {
    form.querySelectorAll(".is-invalid").forEach((e) => e.classList.remove("is-invalid"));
    form.querySelectorAll("[data-error-for]").forEach((e) => (e.textContent = ""));
    form.querySelector(".form-alert")?.classList.add("d-none");
  };
  BS.fieldError = (form, name, message) => {
    const input = form.elements[name];
    const slot = form.querySelector(`[data-error-for="${name}"]`);
    if (!input || !slot) return false;
    input.classList.add("is-invalid");
    slot.textContent = message;
    return true;
  };
  BS.formAlert = (form, message) => {
    const box = form.querySelector(".form-alert");
    if (!box) return BS.toast(message, "danger");
    box.textContent = message;
    box.classList.remove("d-none");
  };
  BS.showErrors = (form, error, listField = "") => {
    const general = [];
    if (typeof error === "string") general.push(error);
    else if (Array.isArray(error)) {
      const text = error.join(" ");
      if (!listField || !BS.fieldError(form, listField, text)) general.push(text);
    } else if (error && typeof error === "object") {
      Object.entries(error).forEach(([key, messages]) => {
        const text = [].concat(messages).join(" ");
        if (key === "__all__" || !BS.fieldError(form, key, text)) general.push(text);
      });
    } else general.push("Something went wrong. Please refresh the page and try again.");
    if (general.length) BS.formAlert(form, general.join(" "));
  };
  BS.busy = (form, on) => {
    const button = form.querySelector('button[type="submit"]');
    if (!button) return;
    button.disabled = on;
    button.querySelector(".spinner-border")?.classList.toggle("d-none", !on);
  };

  // ---------- Theme ----------
  const syncThemeButtons = () => {
    const dark = BSTheme.get() === "dark";
    document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
      button.querySelector(".theme-label").textContent = dark ? "Light mode" : "Dark mode";
      button.querySelector("i").className = dark ? "bi bi-sun" : "bi bi-moon-stars";
    });
  };
  syncThemeButtons();

  // ---------- Countdown (server clock is the reference) ----------
  const serverTime = Date.parse(document.querySelector('meta[name="server-time"]')?.content || "");
  const offset = Number.isFinite(serverTime) ? serverTime - Date.now() : 0;
  const pad = (n) => String(n).padStart(2, "0");
  const format = (ms) => {
    const s = Math.floor(ms / 1000);
    const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600);
    const m = Math.floor((s % 3600) / 60), sec = s % 60;
    if (d >= 1) return `${d}d ${h}h`;
    if (h >= 1) return `${h}h ${pad(m)}m`;
    return `${pad(m)}:${pad(sec)}`;
  };
  const tick = () => {
    document.querySelectorAll("time.countdown").forEach((el) => {
      const left = Date.parse(el.dataset.end) - (Date.now() + offset);
      if (!Number.isFinite(left)) return;
      if (left <= 0) {
        el.closest(".time-left").classList.add("is-closed");
        el.closest(".time-left").innerHTML = '<i class="bi bi-lock" aria-hidden="true"></i> Bidding closed';
        document.dispatchEvent(new CustomEvent("countdown:end", { detail: el }));
        return;
      }
      el.textContent = format(left);
      el.closest(".time-left").classList.toggle("is-urgent", left < 3600000);
    });
  };
  tick();
  setInterval(tick, 1000);

  // ---------- Delegated clicks ----------
  document.addEventListener("click", async (event) => {
    const theme = event.target.closest("[data-theme-toggle]");
    if (theme) {
      BSTheme.set(BSTheme.get() === "dark" ? "light" : "dark");
      syncThemeButtons();
      return;
    }

    if (event.target.closest('[data-action="logout"]')) {
      await BS.api("/api/accounts/logout/", { method: "POST" });
      window.location.href = "/";
      return;
    }

    const eye = event.target.closest("[data-toggle-password]");
    if (eye) {
      const input = document.getElementById(eye.dataset.togglePassword);
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      eye.setAttribute("aria-pressed", String(show));
      eye.setAttribute("aria-label", show ? "Hide password" : "Show password");
      eye.querySelector("i").className = show ? "bi bi-eye-slash" : "bi bi-eye";
      return;
    }

    const watch = event.target.closest("[data-watch]");
    if (watch) {
      event.preventDefault();
      const active = watch.classList.contains("is-active");
      const flip = () => {
        watch.classList.toggle("is-active", !active);
        watch.setAttribute("aria-pressed", String(!active));
      };
      if (watch.dataset.demo) { flip(); return; }
      if (document.body.dataset.auth !== "1") {
        window.location.href = "/login/?next=" + encodeURIComponent(location.pathname + location.search);
        return;
      }
      watch.disabled = true;
      const res = await BS.api(`/api/auctions/${watch.dataset.watch}/watch/`, { method: active ? "DELETE" : "POST" });
      watch.disabled = false;
      if (res.ok) {
        flip();
        document.dispatchEvent(new CustomEvent("watch:change", { detail: { id: watch.dataset.watch, active: !active } }));
        BS.toast(active ? "Removed from your watchlist." : "Added to your watchlist.", "success");
      } else BS.toast(BS.errorText(res, "Could not update your watchlist."), "danger");
    }
  });

  // ---------- Django messages become toasts ----------
  document.querySelectorAll("#django-messages span").forEach((item) => {
    const level = item.dataset.level;
    BS.toast(item.textContent, level === "error" ? "danger" : level === "success" ? "success" : "info");
  });

  // ---------- Fade-in on scroll ----------
  const observer = "IntersectionObserver" in window
    ? new IntersectionObserver((entries) => entries.forEach((entry) => {
        if (entry.isIntersecting) { entry.target.classList.add("in"); observer.unobserve(entry.target); }
      }), { threshold: 0.08 })
    : null;
  BS.reveal = (root = document) => {
    root.querySelectorAll(".auction-card, .reveal").forEach((el, i) => {
      if (el.dataset.revealed) return;
      el.dataset.revealed = "1";
      el.classList.add("reveal");
      el.style.transitionDelay = `${(i % 8) * 50}ms`;
      if (observer) observer.observe(el); else el.classList.add("in");
    });
  };
  BS.reveal();

  BS.poll = (fn, ms = 5000) => {
    let busy = false;
    const run = async () => {
      if (busy || document.hidden) return;
      busy = true;
      try { await fn(); } finally { busy = false; }
    };
    setInterval(run, ms);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) run(); });
  };
})();