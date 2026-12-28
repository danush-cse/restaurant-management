async function loadHistory(event) {
  if (event) event.preventDefault();
  const params = new URLSearchParams();
  const query = document.getElementById("history-q").value.trim();
  const date = document.getElementById("history-date").value;
  const method = document.getElementById("history-method").value;
  if (query) params.set("q", query);
  if (date) params.set("date", date);
  if (method) params.set("method", method);
  try {
    const data = await api("/api/bills?" + params.toString());
    const list = document.getElementById("history-list");
    if (!data.bills.length) {
      list.innerHTML = '<p class="muted">No bills match this search.</p>';
      return;
    }
    list.innerHTML = data.bills.map((bill) => `
      <article class="list-card">
        <div class="row-between">
          <strong>${escapeHtml(bill.bill_number)}</strong>
          ${statusPill(bill.status)}
        </div>
        <div class="muted">${escapeHtml(formatIST(bill.created_at))}${bill.customer_name ? " · " + escapeHtml(bill.customer_name) : ""}</div>
        <div class="row-between">
          <span>${methodLabel(bill.method)}</span>
          <strong>${formatINR(bill.total_paise)}</strong>
        </div>
        <div class="actions">
          <button type="button" class="btn quiet" data-view="${bill.id}">View</button>
          <button type="button" class="btn quiet" data-print="${bill.id}">Reprint</button>
          ${window.CURRENT_ROLE === "owner" && bill.status !== "cancelled" ? `<button type="button" class="btn danger" data-cancel="${bill.id}">Cancel</button>` : ""}
        </div>
      </article>
    `).join("");
    list.querySelectorAll("[data-view], [data-print]").forEach((button) => {
      button.addEventListener("click", () => showBill(Number(button.dataset.view || button.dataset.print), Boolean(button.dataset.print)));
    });
    list.querySelectorAll("[data-cancel]").forEach((button) => {
      button.addEventListener("click", () => cancelBill(Number(button.dataset.cancel)));
    });
  } catch (error) {
    toast(error.message, "error");
  }
}

async function showBill(id, printAfter) {
  try {
    const data = await api(`/api/bills/${id}`);
    openReceipt(data.bill);
    if (printAfter) window.print();
  } catch (error) {
    toast(error.message, "error");
  }
}

async function cancelBill(id) {
  if (!window.confirm("Cancel this bill? It will stay in history and leave the sales totals.")) return;
  try {
    await api(`/api/bills/${id}/cancel`, { method: "POST" });
    toast("Bill cancelled", "success");
    await loadHistory();
  } catch (error) {
    toast(error.message, "error");
  }
}

document.getElementById("history-filters").addEventListener("submit", loadHistory);
loadHistory();
