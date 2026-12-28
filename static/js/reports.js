let salesChart;
let payChart;

function istToday() {
  return new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
}

function shiftDays(iso, days) {
  const parts = iso.split("-").map(Number);
  const date = new Date(parts[0], parts[1] - 1, parts[2]);
  date.setDate(date.getDate() + days);
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

function weekStart(iso) {
  const parts = iso.split("-").map(Number);
  const date = new Date(parts[0], parts[1] - 1, parts[2]);
  const weekday = date.getDay();
  const diff = weekday === 0 ? 6 : weekday - 1;
  return shiftDays(iso, -diff);
}

function monthStart(iso) {
  return iso.slice(0, 8) + "01";
}

function setRange(kind) {
  const today = istToday();
  const from = document.getElementById("from-date");
  const to = document.getElementById("to-date");
  to.value = today;
  if (kind === "week") from.value = weekStart(today);
  else if (kind === "month") from.value = monthStart(today);
  else from.value = today;
  updateExportLinks();
}

function updateExportLinks() {
  const from = document.getElementById("from-date").value;
  const to = document.getElementById("to-date").value;
  document.getElementById("export-bills").href = `/api/reports/export.csv?from=${from}&to=${to}&kind=bills`;
  document.getElementById("export-items").href = `/api/reports/export.csv?from=${from}&to=${to}&kind=items`;
}

function stat(label, value) {
  return `<article class="stat"><p>${label}</p><strong>${value}</strong></article>`;
}

function renderReport(data) {
  document.getElementById("report-stats").innerHTML = [
    stat("Total sales", formatINR(data.total_sales_paise)),
    stat("Cash", formatINR(data.cash_paise)),
    stat("UPI", formatINR(data.upi_paise)),
    stat("Paid bills", String(data.paid_count)),
    stat("Cancelled", String(data.cancelled_count)),
    stat("Discounts", formatINR(data.discount_paise)),
    stat("GST collected", formatINR(data.tax_paise))
  ].join("");
  const body = document.getElementById("item-sales");
  const rows = data.items || [];
  body.innerHTML = rows.length ? rows.map((item) => `
    <tr>
      <td data-label="Item">${escapeHtml(item.item_name)}</td>
      <td data-label="Qty">${item.quantity}</td>
      <td data-label="Amount">${formatINR(item.total_paise)}</td>
    </tr>
  `).join("") : '<tr><td colspan="3">No paid items in this range.</td></tr>';
  drawCharts(data);
}

function drawCharts(data) {
  if (!window.Chart) return;
  if (salesChart) salesChart.destroy();
  if (payChart) payChart.destroy();
  salesChart = new Chart(document.getElementById("report-chart"), {
    type: "bar",
    data: {
      labels: data.days.map((day) => formatDayLabel(day.date)),
      datasets: [{
        label: "Sales",
        data: data.days.map((day) => day.total_paise / 100),
        backgroundColor: "#114b5f"
      }]
    },
    options: { plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true } } }
  });
  payChart = new Chart(document.getElementById("pay-chart"), {
    type: "doughnut",
    data: {
      labels: ["Cash", "UPI"],
      datasets: [{
        data: [data.cash_paise / 100, data.upi_paise / 100],
        backgroundColor: ["#114b5f", "#e07a3d"]
      }]
    }
  });
}

async function loadReport() {
  updateExportLinks();
  try {
    const from = document.getElementById("from-date").value;
    const to = document.getElementById("to-date").value;
    const data = await api(`/api/reports?from=${from}&to=${to}`);
    renderReport(data);
  } catch (error) {
    toast(error.message, "error");
  }
}

document.querySelectorAll("[data-range]").forEach((button) => {
  button.addEventListener("click", () => {
    setRange(button.dataset.range);
    loadReport();
  });
});
document.getElementById("load-report").addEventListener("click", loadReport);
document.getElementById("from-date").addEventListener("change", updateExportLinks);
document.getElementById("to-date").addEventListener("change", updateExportLinks);
setRange("today");
loadReport();
