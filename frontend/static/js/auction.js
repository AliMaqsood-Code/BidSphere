(() => {
  const root = document.getElementById("auction");
  if (!root) return;
  const id = root.dataset.id;
  const state = {
    count: Number(root.dataset.count),
    end: Date.parse(root.dataset.end),
    status: root.dataset.status,
    leading: root.dataset.leading === "1",
    hasBid: root.dataset.hasBid === "1",
  };
  const live = (name) => root.querySelectorAll(`[data-live="${name}"]`);
  const setText = (name, text) => live(name).forEach((el) => (el.textContent = text));

  // ----- Gallery and lightbox -----
  const thumbs = [...root.querySelectorAll(".thumb")];
  const mainButton = document.getElementById("gallery-main");
  const mainImg = mainButton && mainButton.querySelector("img");
  let current = 0;
  const show = (index) => {
    if (!thumbs.length) return;
    current = (index + thumbs.length) % thumbs.length;
    const thumb = thumbs[current];
    mainImg.src = thumb.dataset.src;
    mainImg.alt = thumb.dataset.alt;
    thumbs.forEach((button, n) => button.classList.toggle("is-active", n === current));
  };
  thumbs.forEach((thumb, n) => thumb.addEventListener("click", () => show(n)));

  const box = document.getElementById("lightbox");
  if (box && mainImg) {
    const modal = new bootstrap.Modal(box);
    const big = box.querySelector("img");
    const sync = () => { big.src = mainImg.src; big.alt = mainImg.alt; };
    mainButton.addEventListener("click", () => { sync(); modal.show(); });
    box.querySelectorAll("[data-step]").forEach((button) =>
      button.addEventListener("click", () => { show(current + Number(button.dataset.step)); sync(); }));
    box.addEventListener("keydown", (event) => {
      if (event.key === "ArrowRight") { show(current + 1); sync(); }
      if (event.key === "ArrowLeft") { show(current - 1); sync(); }
    });
    if (thumbs.length < 2) box.querySelectorAll(".lightbox-nav").forEach((b) => (b.hidden = true));
  }

  // ----- Live updates -----
  const ago = (iso) => {
    const s = Math.max(0, Math.floor((Date.now() - Date.parse(iso)) / 1000));
    if (s < 60) return "just now";
    if (s < 3600) return `${Math.floor(s / 60)} min ago`;
    if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
    return `${Math.floor(s / 86400)} d ago`;
  };
  const row = (bid) => {
    const tr = document.createElement("tr");
    if (bid.mine) tr.className = "is-mine";
    const who = document.createElement("td");
    who.className = "bidder";
    who.textContent = bid.mine ? "You" : bid.bidder;
    const amount = document.createElement("td");
    amount.className = "price";
    amount.textContent = BS.formatPKR(bid.amount);
    if (bid.automatic) {
      const tag = document.createElement("span");
      tag.className = "chip ms-1";
      tag.textContent = "auto";
      amount.append(tag);
    }
    const when = document.createElement("td");
    when.textContent = ago(bid.created_at);
    tr.append(who, amount, when);
    return tr;
  };
  const loadBids = async () => {
    const res = await BS.api(`/api/auctions/${id}/bids/`);
    if (!res.ok) return;
    const list = res.data.results;
    const recent = document.getElementById("bids-recent");
    const more = document.getElementById("bids-more");
    recent.replaceChildren(...list.slice(0, 5).map(row));
    more.replaceChildren(...list.slice(5).map(row));
    document.getElementById("bids-toggle").classList.toggle("d-none", list.length <= 5);
  };

  const showStanding = (hasBid, leading) => {
    const box = document.getElementById("standing");
    if (!box) return;
    box.hidden = !hasBid;
    box.className = `standing is-${leading ? "leading" : "outbid"}`;
    box.querySelector("i").className = `bi bi-${leading ? "trophy-fill" : "exclamation-circle-fill"}`;
    box.querySelector("span").textContent = leading ? "You are the highest bidder." : "You have been outbid.";
  };

  const refresh = async () => {
    const res = await BS.api(`/api/auctions/${id}/live/`);
    if (!res.ok) { if (res.status === 404) location.reload(); return; }
    const d = res.data;
    if (d.status !== state.status) { setTimeout(() => location.reload(), 600); return; }
    if (state.status !== "active") return;

    setText("price", BS.formatPKR(d.current_price));
    setText("min", BS.formatPKR(d.minimum_bid));
    setText("count", d.bid_count);
    setText("count2", d.bid_count);
    setText("price-label", d.bid_count ? "Current bid" : "Starting price");

    const end = Date.parse(d.end_at);
    if (Math.abs(end - state.end) > 1500) {
      state.end = end;
      root.querySelectorAll("time.countdown").forEach((el) => (el.dataset.end = d.end_at));
      BS.toast("A late bid extended this auction.", "info");
    }
    if (d.bid_count !== state.count) {
      if (state.hasBid && state.leading && !d.is_leading) BS.toast("You have been outbid.", "danger");
      state.count = d.bid_count;
      loadBids();
    }
    state.leading = d.is_leading;
    state.hasBid = d.has_bid;
    showStanding(d.has_bid, d.is_leading);
  };
  if (state.status === "active" || state.status === "scheduled") BS.poll(refresh, 5000);
  document.addEventListener("countdown:end", refresh);

  // ----- Questions, answers and reports -----
  const send = async (form, url, data, okMessage) => {
    BS.clearErrors(form);
    BS.busy(form, true);
    const res = await BS.api(url, { method: "POST", data });
    BS.busy(form, false);
    if (res.ok) {
      BS.toast(okMessage, "success");
      return true;
    }
    BS.toast(BS.errorText(res), "danger");
    return false;
  };

  const ask = document.getElementById("ask-form");
  if (ask) ask.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (await send(ask, `/api/auctions/${id}/questions/`, { question: ask.question.value }, "Your question was sent.")) {
      ask.reset();
    }
  });

  document.querySelectorAll("[data-answer-form]").forEach((form) =>
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const done = await send(form, `/api/auctions/questions/${form.dataset.answerForm}/answer/`,
        { answer: form.answer.value }, "Your answer was posted.");
      if (done) setTimeout(() => location.reload(), 700);
    }));

  const report = document.getElementById("report-form");
  if (report) report.addEventListener("submit", async (event) => {
    event.preventDefault();
    BS.clearErrors(report);
    BS.busy(report, true);
    const res = await BS.api("/api/reports/auctions/", {
      method: "POST",
      data: { auction_id: id, reason: report.reason.value, details: report.details.value },
    });
    BS.busy(report, false);
    if (res.ok) {
      bootstrap.Modal.getInstance(document.getElementById("report-modal")).hide();
      report.reset();
      BS.toast("Thank you. A moderator will review this listing.", "success");
    } else BS.showErrors(report, res.data && res.data.error);
  });
})();