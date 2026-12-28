(() => {
  const root = document.getElementById("bid-page");
  const form = document.getElementById("bid-form");
  if (!root || !form) return;
  const id = root.dataset.id;
  const title = root.dataset.title;
  const input = document.getElementById("amount");
  const result = document.getElementById("bid-result");
  const quick = document.getElementById("quick-bids");
  let min = Number(root.dataset.min);
  const step = Number(root.dataset.step);
  const live = (name) => root.querySelectorAll(`[data-live="${name}"]`);

  const chips = () => {
    quick.replaceChildren();
    [0, 1, 2, 5].forEach((n) => {
      const value = min + step * n;
      const button = document.createElement("button");
      button.type = "button";
      button.className = "btn btn-outline-secondary btn-sm";
      button.textContent = BS.formatPKR(value);
      button.addEventListener("click", () => { input.value = value; input.focus(); });
      quick.append(button);
    });
  };
  chips();

  const showResult = (kind, message) => {
    result.className = `bid-result is-${kind}`;
    result.textContent = "";
    const icon = document.createElement("i");
    icon.className = `bi bi-${kind === "ok" ? "check-circle-fill" : "info-circle-fill"}`;
    const text = document.createElement("span");
    text.textContent = message;
    const link = document.createElement("a");
    link.href = `/auctions/${id}/`;
    link.textContent = "Back to the auction";
    result.append(icon, text, link);
  };

  const closeForms = () => {
    root.querySelectorAll("form button, form input").forEach((el) => (el.disabled = true));
    showResult("info", "Bidding has closed for this auction.");
  };

  const refresh = async () => {
    const res = await BS.api(`/api/auctions/${id}/live/`);
    if (!res.ok) return;
    const d = res.data;
    if (d.status !== "active") { closeForms(); return; }
    min = Number(d.minimum_bid);
    live("price").forEach((el) => (el.textContent = BS.formatPKR(d.current_price)));
    live("min").forEach((el) => (el.textContent = BS.formatPKR(min)));
    live("min-text").forEach((el) => (el.textContent = BS.formatPKR(min)));
    live("count").forEach((el) => (el.textContent = d.bid_count));
    chips();
    const box = document.getElementById("standing");
    if (box && d.has_bid) {
      box.hidden = false;
      box.className = `standing is-${d.is_leading ? "leading" : "outbid"}`;
      box.querySelector("span").textContent = d.is_leading ? "You are the highest bidder." : "You have been outbid.";
    }
  };
  BS.poll(refresh, 5000);
  document.addEventListener("countdown:end", refresh);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    BS.clearErrors(form);
    const amount = Number(input.value);
    if (!Number.isFinite(amount) || amount < min) {
      BS.fieldError(form, "amount", `Your bid must be at least ${BS.formatPKR(min)}.`);
      return;
    }
    const ok = await BS.confirm({
      title: "Confirm your bid",
      body: `You are bidding ${BS.formatPKR(amount)} on "${title}". Bids cannot be withdrawn.`,
      confirmText: "Place bid",
    });
    if (!ok) return;

    BS.busy(form, true);
    const res = await BS.api(`/api/auctions/${id}/bids/`, { method: "POST", data: { amount: input.value } });
    BS.busy(form, false);
    if (res.ok) {
      BS.toast("Your bid was placed.", "success");
      showResult("ok", res.data.is_leading
        ? `You are the highest bidder at ${BS.formatPKR(res.data.current_price)}.`
        : `Your bid was placed, but an automatic bid is ahead at ${BS.formatPKR(res.data.current_price)}.`);
      await refresh();
    } else {
      BS.formAlert(form, BS.errorText(res));
      await refresh();
    }
  });

  const auto = document.getElementById("auto-form");
  if (auto) auto.addEventListener("submit", async (event) => {
    event.preventDefault();
    BS.clearErrors(auto);
    const value = auto.maximum.value;
    BS.busy(auto, true);
    const res = await BS.api(`/api/auctions/${id}/auto-bid/`, { method: "POST", data: { maximum: value } });
    BS.busy(auto, false);
    if (res.ok) {
      BS.toast(`Automatic bidding is on up to ${BS.formatPKR(Number(value))}.`, "success");
      showResult("ok", res.data.is_leading
        ? `You are the highest bidder at ${BS.formatPKR(res.data.current_price)}.`
        : `Your maximum is saved. The current price is ${BS.formatPKR(res.data.current_price)}.`);
      await refresh();
    } else BS.showErrors(auto, res.data && res.data.error, "maximum");
  });
})();