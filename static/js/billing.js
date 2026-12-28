const cart = new Map();
let items = [];
let categories = [];
let activeCategory = "all";
let payMethod = "cash";
let requestId = null;
let openBill = null;
let upiShown = false;
let busy = false;

function byId(id) {
  return items.find((item) => item.id === id);
}

function cartSubtotal() {
  let total = 0;
  cart.forEach((qty, id) => {
    const item = byId(id);
    if (item) total += item.price_paise * qty;
  });
  return total;
}

function percentOf(amount, percent) {
  return Math.floor((amount * Number(percent) + 50) / 100);
}

function rupeesToPaise(value) {
  const text = String(value ?? "").trim();
  if (!/^\d+(\.\d{1,2})?$/.test(text)) return null;
  const parts = text.split(".");
  const frac = (parts[1] || "").padEnd(2, "0").slice(0, 2);
  return Number(parts[0]) * 100 + Number(frac);
}

function estimate() {
  const subtotal = cartSubtotal();
  const type = document.getElementById("discount-type").value;
  const raw = document.getElementById("discount-value").value;
  let discount = 0;
  if (type === "percent") {
    if (!/^\d+$/.test(String(raw || "0")) || Number(raw) > 100) return null;
    discount = percentOf(subtotal, raw || 0);
  } else if (type === "flat") {
    const paise = rupeesToPaise(raw || "0");
    if (paise === null || paise > subtotal) return null;
    discount = paise;
  }
  const taxable = subtotal - discount;
  const rate = window.RESTAURANT && window.RESTAURANT.gst_enabled ? Number(window.RESTAURANT.gst_percent) : 0;
  const gst = percentOf(taxable, rate);
  return { subtotal, discount, gst, total: taxable + gst, rate };
}

function renderMenu() {
  const query = document.getElementById("item-search").value.trim().toLowerCase();
  const grid = document.getElementById("item-grid");
  const visible = items.filter((item) => {
    const categoryOk = activeCategory === "all" || item.category_id === activeCategory;
    return categoryOk && item.name.toLowerCase().includes(query);
  });
  if (!visible.length) {
    grid.innerHTML = '<p class="muted">No matching dishes.</p>';
    return;
  }
  grid.innerHTML = visible.map((item) => {
    const qty = cart.get(item.id) || 0;
    const thumb = item.image_url ? `<img src="${escapeHtml(item.image_url)}" alt="">` : "";
    return `
      <button type="button" class="item-card" data-add="${item.id}">
        ${thumb}
        <strong>${escapeHtml(item.name)}</strong>
        <em>${formatINR(item.price_paise)}</em>
        ${qty ? `<span class="badge">${qty} added</span>` : ""}
      </button>
    `;
  }).join("");
  grid.querySelectorAll("[data-add]").forEach((button) => {
    button.addEventListener("click", () => changeQty(Number(button.dataset.add), 1));
  });
}

function renderChips() {
  const holder = document.getElementById("category-chips");
  const chips = [{ id: "all", name: "All" }].concat(categories);
  holder.innerHTML = chips.map((category) => `
    <button type="button" class="chip ${category.id === activeCategory ? "active" : ""}" data-category="${category.id}">
      ${escapeHtml(category.name)}
    </button>
  `).join("");
  holder.querySelectorAll("[data-category]").forEach((button) => {
    button.addEventListener("click", () => {
      activeCategory = button.dataset.category === "all" ? "all" : Number(button.dataset.category);
      renderChips();
      renderMenu();
    });
  });
}

function renderCart() {
  const lines = document.getElementById("cart-lines");
  const empty = document.getElementById("cart-empty");
  const subtotal = cartSubtotal();
  const count = Array.from(cart.values()).reduce((sum, qty) => sum + qty, 0);
  document.getElementById("cart-subtotal").textContent = formatINR(subtotal);
  document.getElementById("bar-total").textContent = formatINR(subtotal);
  document.getElementById("bar-count").textContent = `${count} item${count === 1 ? "" : "s"}`;
  document.getElementById("open-pay").disabled = count === 0 || Boolean(openBill);
  empty.hidden = count !== 0;
  if (!count) {
    lines.innerHTML = "";
  } else {
    lines.innerHTML = Array.from(cart.entries()).map(([id, qty]) => {
      const item = byId(id);
      if (!item) return "";
      return `
        <div class="line">
          <div>
            <strong>${escapeHtml(item.name)}</strong>
            <div class="muted">${formatINR(item.price_paise * qty)}</div>
          </div>
          <div class="stepper">
            <button type="button" data-dec="${id}" aria-label="Decrease">−</button>
            <span>${qty}</span>
            <button type="button" data-inc="${id}" aria-label="Increase">+</button>
          </div>
        </div>
      `;
    }).join("");
    lines.querySelectorAll("[data-dec]").forEach((button) => {
      button.addEventListener("click", () => changeQty(Number(button.dataset.dec), -1));
    });
    lines.querySelectorAll("[data-inc]").forEach((button) => {
      button.addEventListener("click", () => changeQty(Number(button.dataset.inc), 1));
    });
  }
  renderPayTotals();
}

function changeQty(id, delta) {
  if (openBill) {
    toast("Finish or cancel the pending bill before changing items", "error");
    return;
  }
  const next = (cart.get(id) || 0) + delta;
  if (next <= 0) cart.delete(id);
  else cart.set(id, next);
  requestId = null;
  renderMenu();
  renderCart();
}

function renderPayTotals() {
  const box = document.getElementById("pay-totals");
  const quote = estimate();
  if (!quote) {
    box.innerHTML = '<p class="muted">Enter a valid discount.</p>';
    return;
  }
  const gst = quote.rate ? `<div><span>GST ${quote.rate}%</span><strong>${formatINR(quote.gst)}</strong></div>` : "";
  box.innerHTML = `
    <div><span>Subtotal</span><strong>${formatINR(quote.subtotal)}</strong></div>
    <div><span>Discount</span><strong>${formatINR(quote.discount)}</strong></div>
    ${gst}
    <div><span>Total</span><strong>${formatINR(quote.total)}</strong></div>
  `;
  updateChange(quote.total);
  document.getElementById("upi-amount").textContent = formatINR(quote.total);
}

function updateChange(total) {
  const line = document.getElementById("change-line");
  if (payMethod !== "cash") return;
  const received = rupeesToPaise(document.getElementById("amount-received").value);
  if (received === null) {
    line.textContent = "Enter the cash received.";
    return;
  }
  const diff = received - total;
  line.textContent = diff >= 0 ? `Change to return ${formatINR(diff)}` : `Short by ${formatINR(Math.abs(diff))}`;
}

function setMethod(method) {
  if (openBill) return;
  payMethod = method;
  document.querySelectorAll(".pay-choice").forEach((button) => {
    button.classList.toggle("active", button.dataset.method === method);
  });
  document.getElementById("cash-box").hidden = method !== "cash";
  document.getElementById("upi-box").hidden = method !== "upi";
  document.getElementById("confirm-pay").textContent = method === "cash" ? "Save and take cash" : "Show UPI QR";
  upiShown = false;
  renderPayTotals();
}

function payload() {
  return {
    client_request_id: requestId,
    customer_name: document.getElementById("customer-name").value,
    payment_method: payMethod,
    discount_type: document.getElementById("discount-type").value,
    discount_value: document.getElementById("discount-type").value === "none" ? 0 : document.getElementById("discount-value").value,
    items: Array.from(cart.entries()).map(([id, quantity]) => ({ menu_item_id: id, quantity }))
  };
}

async function ensureBill() {
  if (openBill) return openBill;
  if (!requestId) requestId = crypto.randomUUID();
  const data = await api("/api/bills", { method: "POST", json: payload() });
  openBill = data.bill;
  document.getElementById("cancel-pending").hidden = false;
  document.getElementById("open-pay").disabled = true;
  return openBill;
}

function resetSale() {
  cart.clear();
  openBill = null;
  requestId = null;
  upiShown = false;
  document.getElementById("customer-name").value = "";
  document.getElementById("discount-type").value = "none";
  document.getElementById("discount-value").value = "0";
  document.getElementById("discount-value").disabled = true;
  document.getElementById("amount-received").value = "";
  document.getElementById("upi-qr").hidden = true;
  document.getElementById("cancel-pending").hidden = true;
  document.getElementById("pay-sheet").hidden = true;
  document.getElementById("cart-panel").classList.remove("open");
  setMethod("cash");
  renderMenu();
  renderCart();
}

async function confirmPayment() {
  if (busy) return;
  const quote = estimate();
  if (!quote) {
    toast("Check the discount", "error");
    return;
  }
  if (!cart.size) {
    toast("Add an item first", "error");
    return;
  }
  if (payMethod === "upi" && !(window.RESTAURANT && (window.RESTAURANT.upi_id || window.RESTAURANT.qr_url))) {
    toast("Add a UPI ID in Settings first", "error");
    return;
  }
  busy = true;
  const button = document.getElementById("confirm-pay");
  button.disabled = true;
  try {
    const bill = await ensureBill();
    if (payMethod === "upi" && !upiShown) {
      const qr = document.getElementById("upi-qr");
      if (window.RESTAURANT.upi_id) {
        qr.src = `/api/bills/${bill.id}/qr?t=${Date.now()}`;
        qr.hidden = false;
        document.getElementById("upi-note").textContent = "Confirm only after the amount appears in your UPI app.";
      } else {
        qr.src = window.RESTAURANT.qr_url;
        qr.hidden = false;
        document.getElementById("upi-note").textContent = "This is the restaurant QR. Ask the customer to enter the amount, then confirm after you receive it.";
      }
      document.getElementById("upi-amount").textContent = formatINR(bill.total_paise);
      upiShown = true;
      button.textContent = "I have received the UPI payment";
      button.disabled = false;
      busy = false;
      return;
    }
    if (payMethod === "cash") {
      const received = rupeesToPaise(document.getElementById("amount-received").value);
      if (received === null) throw new Error("Enter the amount received");
      const saved = await api(`/api/bills/${bill.id}/payments/confirm`, {
        method: "POST",
        json: { amount_received: document.getElementById("amount-received").value }
      });
      openReceipt(saved.bill);
      toast(saved.already_confirmed ? "Payment was already saved" : "Cash payment saved", "success");
      resetSale();
      return;
    }
    const saved = await api(`/api/bills/${bill.id}/payments/confirm`, { method: "POST", json: {} });
    openReceipt(saved.bill);
    toast(saved.already_confirmed ? "Payment was already saved" : "UPI payment confirmed", "success");
    resetSale();
  } catch (error) {
    toast(error.message, "error");
    button.disabled = false;
  } finally {
    if (!upiShown) busy = false;
  }
}

async function loadMenu() {
  try {
    const [menuData, categoryData] = await Promise.all([
      api("/api/menu-items?available=1"),
      api("/api/categories")
    ]);
    items = menuData.items;
    categories = categoryData.categories;
    renderChips();
    renderMenu();
    renderCart();
  } catch (error) {
    toast(error.message, "error");
  }
}

document.getElementById("item-search").addEventListener("input", renderMenu);
document.getElementById("open-cart").addEventListener("click", () => {
  document.getElementById("cart-panel").classList.add("open");
});
document.getElementById("close-cart").addEventListener("click", () => {
  document.getElementById("cart-panel").classList.remove("open");
});
document.getElementById("open-pay").addEventListener("click", () => {
  document.getElementById("pay-sheet").hidden = false;
  renderPayTotals();
});
document.querySelectorAll("[data-close-pay]").forEach((node) => {
  node.addEventListener("click", () => {
    document.getElementById("pay-sheet").hidden = true;
  });
});
document.getElementById("discount-type").addEventListener("change", (event) => {
  const input = document.getElementById("discount-value");
  input.disabled = event.target.value === "none";
  if (event.target.value === "none") input.value = "0";
  renderPayTotals();
});
document.getElementById("discount-value").addEventListener("input", renderPayTotals);
document.getElementById("amount-received").addEventListener("input", () => {
  const quote = estimate();
  if (quote) updateChange(quote.total);
});
document.querySelectorAll(".pay-choice").forEach((button) => {
  button.addEventListener("click", () => setMethod(button.dataset.method));
});
document.getElementById("confirm-pay").addEventListener("click", confirmPayment);
document.getElementById("cancel-pending").addEventListener("click", async () => {
  if (!openBill) return;
  if (!window.confirm("Cancel this pending bill?")) return;
  try {
    await api(`/api/bills/${openBill.id}/cancel`, { method: "POST" });
    toast("Bill cancelled", "success");
    resetSale();
  } catch (error) {
    toast(error.message, "error");
  }
});

loadMenu();
