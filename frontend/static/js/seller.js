(() => {
  const el = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  };
  const toLocalInput = (iso) => {
    const d = new Date(iso);
    const p = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
  };
  const toIso = (value) => {
    const d = new Date(value);
    return Number.isNaN(d.getTime()) ? "" : d.toISOString();
  };

  // ----- Charts -----
  const chartData = document.getElementById("chart-data");
  if (chartData && window.Chart) {
    const data = JSON.parse(chartData.textContent);
    let charts = [];
    const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    const draw = () => {
      charts.forEach((c) => c.destroy());
      Chart.defaults.color = css("--muted");
      Chart.defaults.borderColor = css("--line");
      Chart.defaults.font.family = css("--font-body");
      const palette = [css("--primary"), css("--success"), css("--warning"), css("--danger"), css("--muted"), css("--navy")];
      charts = [
        new Chart(document.getElementById("chart-bids"), {
          type: "bar",
          data: { labels: data.bids.labels, datasets: [{ label: "Bids", data: data.bids.values, backgroundColor: css("--primary"), borderRadius: 6 }] },
          options: { maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, ticks: { precision: 0 } } } },
        }),
        new Chart(document.getElementById("chart-status"), {
          type: "doughnut",
          data: { labels: data.status.labels, datasets: [{ data: data.status.values, backgroundColor: palette, borderColor: css("--card") }] },
          options: { maintainAspectRatio: false, plugins: { legend: { position: "bottom" } } },
        }),
      ];
    };
    draw();
    document.addEventListener("themechange", draw);
  }

  // ----- Product form -----
  const product = document.getElementById("product-form");
  if (product) {
    const map = JSON.parse(document.getElementById("attr-map").textContent);
    const existing = JSON.parse(document.getElementById("attr-values").textContent);
    const box = document.getElementById("attr-fields");
    const empty = document.getElementById("attr-empty");
    const id = product.dataset.id;

    const control = (attr) => {
      let input;
      if (attr.type === "boolean") {
        input = el("select", "form-select");
        [["", "Not specified"], ["yes", "Yes"], ["no", "No"]].forEach(([v, l]) => {
          const option = el("option", "", l);
          option.value = v;
          input.append(option);
        });
      } else {
        input = el("input", "form-control");
        input.type = attr.type === "number" ? "number" : attr.type === "date" ? "date" : "text";
        if (attr.type === "number") input.step = "any";
      }
      input.id = `attr-${attr.id}`;
      input.dataset.attr = attr.id;
      input.value = existing[attr.id] || "";
      return input;
    };
    const renderAttributes = () => {
      const attrs = map[product.category_id.value] || [];
      box.replaceChildren();
      attrs.forEach((attr) => {
        const col = el("div", "col-md-6");
        const label = el("label", "form-label", attr.name + (attr.required ? " *" : ""));
        label.htmlFor = `attr-${attr.id}`;
        col.append(label, control(attr));
        box.append(col);
      });
      empty.hidden = attrs.length > 0 || !product.category_id.value;
    };
    const syncType = () => {
      document.getElementById("condition-wrap").hidden = product.product_type.value === "digital";
    };
    product.category_id.addEventListener("change", renderAttributes);
    product.product_type.addEventListener("change", syncType);
    renderAttributes();
    syncType();

    product.addEventListener("submit", async (event) => {
      event.preventDefault();
      BS.clearErrors(product);
      const attributes = {};
      box.querySelectorAll("[data-attr]").forEach((input) => (attributes[input.dataset.attr] = input.value));
      const data = {
        name: product.name.value, description: product.description.value,
        product_type: product.product_type.value,
        condition: product.product_type.value === "digital" ? "" : product.condition.value,
        category_id: product.category_id.value, brand_id: product.brand_id.value, attributes,
      };
      BS.busy(product, true);
      const res = await BS.api(id ? `/api/catalog/products/${id}/` : "/api/catalog/products/", {
        method: id ? "PATCH" : "POST", data,
      });
      BS.busy(product, false);
      if (!res.ok) { BS.showErrors(product, res.data && res.data.error); return; }
      BS.toast("Product saved.", "success");
      if (id) setTimeout(() => location.reload(), 600);
      else setTimeout(() => (location.href = `/seller/products/${res.data.id}/edit/?new=1`), 500);
    });

    const photos = document.getElementById("photo-form");
    if (photos) photos.addEventListener("submit", async (event) => {
      event.preventDefault();
      const files = [...document.getElementById("photos-input").files];
      BS.busy(photos, true);
      let failed = 0;
      for (const file of files) {
        const body = new FormData();
        body.append("image", file);
        body.append("alt_text", product.name.value);
        const res = await BS.api(`/api/catalog/products/${id}/images/`, { method: "POST", body });
        if (!res.ok) { failed += 1; BS.toast(`${file.name}: ${BS.errorText(res)}`, "danger"); }
      }
      BS.busy(photos, false);
      if (failed < files.length) location.reload();
    });

    const asset = document.getElementById("asset-form");
    if (asset) asset.addEventListener("submit", async (event) => {
      event.preventDefault();
      BS.clearErrors(asset);
      BS.busy(asset, true);
      const res = await BS.api(`/api/catalog/products/${id}/assets/`, { method: "POST", body: new FormData(asset) });
      BS.busy(asset, false);
      if (res.ok) { BS.toast("File uploaded.", "success"); setTimeout(() => location.reload(), 600); }
      else BS.showErrors(asset, res.data && res.data.error);
    });
  }

  // ----- Auction form -----
  const auction = document.getElementById("auction-form");
  if (auction) {
    const id = auction.dataset.id;
    const select = auction.elements.product_id;
    const typeInput = document.getElementById("product-type");
    const ext = document.getElementById("extension_enabled");
    const extFields = document.getElementById("extension-fields");
    const feeWrap = document.getElementById("fee-wrap");
    const productType = () => (select ? select.selectedOptions[0]?.dataset.type : typeInput?.value) || "physical";

    const syncFee = () => {
      const digital = productType() === "digital";
      feeWrap.hidden = digital;
      if (digital) auction.delivery_fee.value = 0;
    };
    ["start_at", "end_at"].forEach((name) => {
      const input = auction.elements[name];
      if (input.dataset.iso) input.value = toLocalInput(input.dataset.iso);
    });
    if (!id) {
      const now = new Date();
      auction.start_at.value = toLocalInput(now.toISOString());
      auction.end_at.value = toLocalInput(new Date(now.getTime() + 3 * 86400000).toISOString());
      if (select && !auction.title.value) auction.title.value = select.selectedOptions[0]?.dataset.name || "";
      if (select) select.addEventListener("change", () => {
        auction.title.value = select.selectedOptions[0].dataset.name;
        syncFee();
      });
    }
    ext.addEventListener("change", () => (extFields.hidden = !ext.checked));
    syncFee();

    let mode = "draft";
    auction.querySelectorAll("button[data-mode]").forEach((button) =>
      button.addEventListener("click", () => (mode = button.dataset.mode)));

    auction.addEventListener("submit", async (event) => {
      event.preventDefault();
      BS.clearErrors(auction);
      const start = toIso(auction.start_at.value), end = toIso(auction.end_at.value);
      if (!start || !end) { BS.formAlert(auction, "Choose valid start and end times."); return; }
      const data = {
        title: auction.title.value, description: auction.description.value,
        starting_price: auction.starting_price.value, minimum_increment: auction.minimum_increment.value,
        reserve_price: auction.reserve_price.value, delivery_fee: auction.delivery_fee.value || 0,
        start_at: start, end_at: end, extension_enabled: ext.checked,
        extension_window_seconds: ext.checked ? Number(auction.extension_window_seconds.value) : 0,
        extension_seconds: ext.checked ? Number(auction.extension_seconds.value) : 0,
        max_extensions: ext.checked ? Number(auction.max_extensions.value) : 0,
      };
      if (!id) data.product_id = select.value;

      if (mode === "submit") {
        const summary = `${auction.title.value}: starts at Rs. ${Number(data.starting_price).toLocaleString("en-US")}, ends ${new Date(end).toLocaleString()}.`;
        const ok = await BS.confirm({
          title: "Submit for approval?",
          body: `${summary} You can't edit it after submitting.`,
          confirmText: "Submit",
        });
        if (!ok) return;
      }
      BS.busy(auction, true);
      const saved = await BS.api(id ? `/api/auctions/${id}/` : "/api/auctions/", {
        method: id ? "PATCH" : "POST", data,
      });
      if (!saved.ok) { BS.busy(auction, false); BS.showErrors(auction, saved.data && saved.data.error); return; }
      const auctionId = id || saved.data.id;
      if (mode === "submit") {
        const sent = await BS.api(`/api/auctions/${auctionId}/submit/`, { method: "POST" });
        if (!sent.ok) {
          BS.toast(`Saved as a draft, but it can't be submitted yet: ${BS.errorText(sent)}`, "danger");
          setTimeout(() => (location.href = `/seller/auctions/${auctionId}/edit/`), 1800);
          return;
        }
        BS.toast("Submitted for approval.", "success");
      } else BS.toast("Draft saved.", "success");
      setTimeout(() => (location.href = "/seller/auctions/"), 700);
    });
  }

  // ----- Verification upload -----
  const doc = document.getElementById("document-form");
  if (doc) doc.addEventListener("submit", async (event) => {
    event.preventDefault();
    BS.clearErrors(doc);
    BS.busy(doc, true);
    const res = await BS.api("/api/accounts/seller/documents/", { method: "POST", body: new FormData(doc) });
    BS.busy(doc, false);
    if (res.ok) { BS.toast("Document uploaded.", "success"); setTimeout(() => location.reload(), 600); }
    else BS.showErrors(doc, res.data && res.data.error);
  });

  // ----- Store logo -----
  const logo = document.getElementById("logo-form");
  if (logo) logo.addEventListener("submit", async (event) => {
    event.preventDefault();
    BS.clearErrors(logo);
    BS.busy(logo, true);
    const res = await BS.api("/api/accounts/seller/logo/", { method: "POST", body: new FormData(logo) });
    BS.busy(logo, false);
    if (res.ok) { BS.toast("Logo updated.", "success"); setTimeout(() => location.reload(), 600); }
    else BS.showErrors(logo, res.data && res.data.error);
  });
})();