async function showQr(id) {
  const data = await api(`/api/bills/${id}`);
  openReceipt(data.bill);
}

async function confirmBill(id) {
  if (!window.confirm("Confirm this UPI payment only if the money has arrived?")) return;
  try {
    const data = await api(`/api/bills/${id}/payments/confirm`, { method: "POST", json: {} });
    toast(data.already_confirmed ? "Already confirmed" : "UPI payment saved", "success");
    await loadPayments();
  } catch (error) {
    toast(error.message, "error");
  }
}

async function loadPayments() {
  try {
    const [dash, pending] = await Promise.all([
      api("/api/dashboard"),
      api("/api/bills?status=pending&method=upi")
    ]);
    document.getElementById("pay-cash").textContent = formatINR(dash.cash_paise);
    document.getElementById("pay-upi").textContent = formatINR(dash.upi_paise);
    document.getElementById("pay-pending").textContent = formatINR(dash.pending_paise);
    const list = document.getElementById("pending-list");
    if (!pending.bills.length) {
      list.innerHTML = '<p class="muted">No UPI payments are waiting.</p>';
      return;
    }
    list.innerHTML = pending.bills.map((bill) => `
      <article class="list-card">
        <div class="row-between">
          <strong>${escapeHtml(bill.bill_number)}</strong>
          <span class="pill pending">Waiting</span>
        </div>
        <div class="muted">${escapeHtml(formatIST(bill.created_at))}${bill.customer_name ? " · " + escapeHtml(bill.customer_name) : ""}</div>
        <strong>${formatINR(bill.total_paise)}</strong>
        <div class="actions">
          <button type="button" class="btn quiet" data-qr="${bill.id}">Show QR</button>
          <button type="button" class="btn primary" data-confirm="${bill.id}">Confirm payment</button>
        </div>
      </article>
    `).join("");
    list.querySelectorAll("[data-qr]").forEach((button) => {
      button.addEventListener("click", async () => {
        try {
          const detail = await api(`/api/bills/${button.dataset.qr}`);
          openReceipt(detail.bill);
          const preview = document.getElementById("receipt-preview");
          if (window.RESTAURANT.upi_id) {
            const image = document.createElement("img");
            image.src = `/api/bills/${button.dataset.qr}/qr?t=${Date.now()}`;
            image.alt = "UPI QR code";
            image.style.width = "220px";
            image.style.display = "block";
            image.style.margin = "12px auto";
            preview.prepend(image);
          }
        } catch (error) {
          toast(error.message, "error");
        }
      });
    });
    list.querySelectorAll("[data-confirm]").forEach((button) => {
      button.addEventListener("click", () => confirmBill(Number(button.dataset.confirm)));
    });
  } catch (error) {
    toast(error.message, "error");
  }
}

loadPayments();
