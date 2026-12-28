(() => {
  const authed = document.body.dataset.auth === "1";
  const LABELS = { scheduled: "Upcoming", active: "Live", ended: "Closed", sold: "Sold", unsold: "Unsold" };
  const ICONS = { scheduled: "calendar-event", active: "broadcast", ended: "lock", sold: "check-circle", unsold: "dash-circle" };
  const plural = (n) => `${n} bid${n === 1 ? "" : "s"}`;
  const thread = document.getElementById("thread");
  const orderMark = document.querySelector("[data-live-order]");
  let since = null;
  let stopped = false;

  const cardSelector = ".auction-card[data-id]:not([data-demo])";

  const updateCard = (card, d) => {
    const price = card.querySelector(".js-price");
    const text = BS.formatPKR(d.price);
    if (price && price.textContent !== text) {
      price.textContent = text;
      price.classList.remove("price-flash");
      void price.offsetWidth;
      price.classList.add("price-flash");
    }
    const label = card.querySelector(".js-label");
    if (label) label.textContent = d.bids ? "Current bid" : "Starting price";
    const bids = card.querySelector(".js-bids");
    if (bids) bids.textContent = plural(d.bids);

    const time = card.querySelector("time.countdown");
    if (card.dataset.status !== d.status) {
      card.dataset.status = d.status;
      const badge = card.querySelector(".status");
      if (badge && LABELS[d.status]) {
        const icon = document.createElement("i");
        icon.className = `bi bi-${ICONS[d.status]}`;
        badge.className = `status status--${d.status} status--overlay`;
        badge.replaceChildren(icon, document.createTextNode(LABELS[d.status]));
      }
      if (d.status !== "active" && time) time.dataset.end = new Date(Date.now() - 1000).toISOString();
    } else if (time && Date.parse(time.dataset.end) !== Date.parse(d.end_at)) {
      time.dataset.end = d.end_at;
    }
  };

  const setBadge = (link, count) => {
    if (!link) return;
    let badge = link.querySelector(".badge-count");
    if (!count) { if (badge) badge.remove(); return; }
    if (!badge) {
      badge = document.createElement("em");
      badge.className = "badge-count";
      link.append(badge);
    }
    badge.textContent = count;
  };

  const setBell = (count) => {
    const bell = document.querySelector('.header-actions a[href="/buyer/notifications/"]');
    if (!bell) return;
    let dot = bell.querySelector(".notif-dot");
    if (!count) { if (dot) dot.remove(); bell.setAttribute("aria-label", "Notifications"); return; }
    if (!dot) {
      dot = document.createElement("span");
      dot.className = "notif-dot";
      bell.append(dot);
    }
    dot.textContent = count;
    bell.setAttribute("aria-label", `Notifications, ${count} unread`);
  };

  const sideLink = (href) => document.querySelector(`.dash-nav a[href="${href}"]`);

  const appendMessages = (list) => {
    if (!thread || !list.length) return;
    const nearBottom = thread.scrollHeight - thread.scrollTop - thread.clientHeight < 80;
    const placeholder = thread.querySelector("p.muted");
    if (placeholder) placeholder.remove();
    list.forEach((m) => {
      const box = document.createElement("div");
      box.className = `bubble${m.mine ? " is-mine" : ""}`;
      const who = document.createElement("strong");
      who.textContent = m.who;
      const body = document.createElement("p");
      body.textContent = m.text;
      const when = document.createElement("span");
      when.className = "muted small";
      when.textContent = "just now";
      box.append(who, body, when);
      thread.append(box);
      thread.dataset.last = m.id;
    });
    if (nearBottom) thread.scrollTop = thread.scrollHeight;
  };

  const toastKind = (title) => {
    if (/outbid|reject|cancel|dispute/i.test(title)) return "danger";
    if (/won|approved|confirmed|received|completed/i.test(title)) return "success";
    return "info";
  };

  const tick = async () => {
    if (stopped) return;
    const ids = [...new Set([...document.querySelectorAll(cardSelector)].map((c) => c.dataset.id))].slice(0, 50);
    if (!authed && !ids.length) return;

    const params = new URLSearchParams();
    if (ids.length) params.set("auctions", ids.join(","));
    if (authed && since !== null) params.set("since", since);
    if (thread) { params.set("thread", thread.dataset.id); params.set("after", thread.dataset.last || 0); }
    if (orderMark) params.set("order", orderMark.dataset.liveOrder);

    const res = await BS.api(`/api/live/?${params}`);
    if (!res.ok || !res.data) return;
    const d = res.data;

    Object.entries(d.auctions || {}).forEach(([id, numbers]) =>
      document.querySelectorAll(`.auction-card[data-id="${id}"]:not([data-demo])`).forEach((card) => updateCard(card, numbers)));
    if (!authed) return;

    setBell(d.unread_notifications);
    setBadge(sideLink("/buyer/notifications/"), d.unread_notifications);
    setBadge(sideLink("/buyer/messages/"), d.unread_messages);
    if (d.staff) {
      setBadge(sideLink("/staff/auctions/"), d.staff.auctions);
      setBadge(sideLink("/staff/sellers/"), d.staff.sellers);
      setBadge(sideLink("/staff/reports/"), d.staff.reports);
      setBadge(sideLink("/staff/disputes/"), d.staff.disputes);
    }
    (d.new || []).forEach((n) => BS.toast(`${n.title}: ${n.message}`, toastKind(n.title)));
    since = d.latest_id;

    appendMessages(d.messages || []);

    if (d.order && orderMark && d.order.status !== orderMark.dataset.status) {
      stopped = true;
      BS.toast("This order was just updated. Refreshing…", "info");
      setTimeout(() => location.reload(), 1200);
    }
  };

  BS.poll(tick, 5000);
  tick();
})();