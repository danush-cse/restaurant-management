function csrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.content : "";
}

async function api(url, options) {
  const opts = options || {};
  const headers = Object.assign({}, opts.headers || {});
  headers["X-CSRF-Token"] = csrfToken();
  if (opts.json !== undefined) {
    headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(opts.json);
  }
  let response;
  try {
    response = await fetch(url, {
      method: opts.method || "GET",
      headers: headers,
      body: opts.body,
      credentials: "same-origin"
    });
  } catch (error) {
    throw new Error("Could not reach the server");
  }
  const data = await response.json().catch(() => ({}));
  if (response.status === 401 && !window.location.pathname.startsWith("/login")) {
    window.location = "/login";
    throw new Error("Please sign in");
  }
  if (!response.ok) {
    throw new Error(data.error || "Something went wrong");
  }
  return data;
}

function formatINR(paise) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 2
  }).format((Number(paise) || 0) / 100);
}

function formatIST(iso) {
  if (!iso) return "";
  return new Date(iso).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true
  });
}

function formatDayLabel(isoDate) {
  const parts = isoDate.split("-").map(Number);
  return new Date(Date.UTC(parts[0], parts[1] - 1, parts[2])).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    timeZone: "UTC"
  });
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  }[char]));
}

function toast(message, kind) {
  const holder = document.getElementById("toasts");
  if (!holder) return;
  const node = document.createElement("div");
  node.className = "toast" + (kind ? " " + kind : "");
  node.textContent = message;
  holder.appendChild(node);
  setTimeout(() => node.remove(), 3200);
}

function statusPill(status) {
  const label = status === "paid" ? "Paid" : status === "pending" ? "Pending" : "Cancelled";
  return `<span class="pill ${escapeHtml(status)}">${label}</span>`;
}

function methodLabel(method) {
  return method === "upi" ? "UPI" : "Cash";
}

function receiptHtml(bill) {
  const restaurant = window.RESTAURANT || {};
  const items = (bill.items || []).map((item) => `
    <div class="receipt-item">
      <div>${escapeHtml(item.item_name)}</div>
      <div class="receipt-row">
        <span>${item.quantity} x ${formatINR(item.unit_price_paise)}</span>
        <span>${formatINR(item.line_total_paise)}</span>
      </div>
    </div>
  `).join("");
  let discount = "";
  if (bill.discount_paise) {
    const label = bill.discount_type === "percent" ? `Discount (${bill.discount_value}%)` : "Discount";
    discount = `<div class="receipt-row"><span>${label}</span><span>- ${formatINR(bill.discount_paise)}</span></div>`;
  }
  let tax = "";
  if (bill.gst_paise) {
    const half = (Number(bill.gst_rate) / 2).toString().replace(/\.0$/, "");
    tax = `
      <div class="receipt-row"><span>GST (${bill.gst_rate}%)</span><span>${formatINR(bill.gst_paise)}</span></div>
      <div class="receipt-row muted-line"><span>CGST (${half}%)</span><span>${formatINR(bill.cgst_paise)}</span></div>
      <div class="receipt-row muted-line"><span>SGST (${half}%)</span><span>${formatINR(bill.sgst_paise)}</span></div>
    `;
  }
  const payment = bill.payment || {};
  let cashLines = "";
  if (payment.method === "cash" && payment.amount_received_paise != null) {
    cashLines = `
      <div class="receipt-row"><span>Received</span><span>${formatINR(payment.amount_received_paise)}</span></div>
      <div class="receipt-row"><span>Change</span><span>${formatINR(payment.change_paise || 0)}</span></div>
    `;
  }
  const logo = restaurant.logo_url ? `<img class="receipt-logo" src="${escapeHtml(restaurant.logo_url)}" alt="">` : "";
  const customer = bill.customer_name ? `<p>Customer: ${escapeHtml(bill.customer_name)}</p>` : "";
  return `
    <article class="receipt">
      <header>
        ${logo}
        <h1>${escapeHtml(restaurant.restaurant_name || "Restaurant")}</h1>
        <p>${escapeHtml(restaurant.address || "")}</p>
        <p>${escapeHtml(restaurant.phone || "")}</p>
      </header>
      <div class="receipt-rule"></div>
      <p>Bill ${escapeHtml(bill.bill_number)}</p>
      <p>${escapeHtml(formatIST(bill.created_at))}</p>
      ${customer}
      <div class="receipt-rule"></div>
      ${items}
      <div class="receipt-rule"></div>
      <div class="receipt-row"><span>Subtotal</span><span>${formatINR(bill.subtotal_paise)}</span></div>
      ${discount}
      ${tax}
      <div class="receipt-row"><strong>Grand total</strong><strong>${formatINR(bill.total_paise)}</strong></div>
      ${cashLines}
      <div class="receipt-rule"></div>
      <div class="receipt-row"><span>${methodLabel(payment.method)}</span><span>${escapeHtml(bill.status)}</span></div>
      <p>${escapeHtml(restaurant.receipt_footer || "Thank you! Visit again.")}</p>
    </article>
  `;
}

function openReceipt(bill) {
  const html = receiptHtml(bill);
  const preview = document.getElementById("receipt-preview");
  const printArea = document.getElementById("print-area");
  const modal = document.getElementById("receipt-modal");
  if (!preview || !printArea || !modal) return;
  preview.innerHTML = html;
  const paper = (window.RESTAURANT && window.RESTAURANT.paper_size) || "80mm";
  printArea.className = "paper-" + paper;
  printArea.innerHTML = html;
  modal.hidden = false;
}

function closeReceipt() {
  const modal = document.getElementById("receipt-modal");
  if (modal) modal.hidden = true;
}

function refreshIcons() {
  if (window.lucide && lucide.createIcons && lucide.icons) {
    lucide.createIcons({ icons: lucide.icons });
  }
}

document.addEventListener("DOMContentLoaded", () => {
  refreshIcons();
  document.querySelectorAll(".js-logout").forEach((button) => {
    button.addEventListener("click", async () => {
      try {
        await api("/logout", { method: "POST" });
      } catch (error) {
        toast(error.message, "error");
      }
      window.location = "/login";
    });
  });
  const more = document.getElementById("more-btn");
  const sheet = document.getElementById("more-sheet");
  if (more && sheet) {
    more.addEventListener("click", () => {
      sheet.hidden = !sheet.hidden;
    });
    sheet.querySelectorAll("[data-close-sheet]").forEach((node) => {
      node.addEventListener("click", () => {
        sheet.hidden = true;
      });
    });
  }
  document.querySelectorAll("[data-close-receipt]").forEach((node) => {
    node.addEventListener("click", closeReceipt);
  });
  const printButton = document.getElementById("print-receipt");
  if (printButton) printButton.addEventListener("click", () => window.print());
});
