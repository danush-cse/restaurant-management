let salesChart;

function renderTop(items) {
  const holder = document.getElementById("top-items");
  if (!items.length) {
    holder.innerHTML = '<p class="muted">No paid items yet today.</p>';
    return;
  }
  holder.innerHTML = items.map((item) => `
    <div class="row-between">
      <span>${escapeHtml(item.item_name)}</span>
      <strong>${item.quantity} · ${formatINR(item.total_paise)}</strong>
    </div>
  `).join("");
}

function renderRecent(bills) {
  const holder = document.getElementById("recent-bills");
  if (!bills.length) {
    holder.innerHTML = '<p class="muted">No bills yet.</p>';
    return;
  }
  holder.innerHTML = bills.map((bill) => `
    <div class="row-between">
      <div>
        <strong>${escapeHtml(bill.bill_number)}</strong>
        <div class="muted">${escapeHtml(formatIST(bill.created_at))} · ${methodLabel(bill.method)}</div>
      </div>
      <div>
        ${statusPill(bill.status)}
        <strong>${formatINR(bill.total_paise)}</strong>
      </div>
    </div>
  `).join("");
}

function renderChart(days) {
  const canvas = document.getElementById("sales-chart");
  if (!window.Chart || !canvas) return;
  if (salesChart) salesChart.destroy();
  salesChart = new Chart(canvas, {
    type: "line",
    data: {
      labels: days.map((day) => formatDayLabel(day.date)),
      datasets: [{
        label: "Sales",
        data: days.map((day) => day.total_paise / 100),
        borderColor: "#114b5f",
        backgroundColor: "rgba(17, 75, 95, 0.15)",
        fill: true,
        tension: 0.25
      }]
    },
    options: {
      plugins: { legend: { display: false } },
      scales: { y: { beginAtZero: true } }
    }
  });
}

async function loadDashboard() {
  try {
    const data = await api("/api/dashboard");
    document.getElementById("today-sales").textContent = formatINR(data.today_sales_paise);
    document.getElementById("today-bills").textContent = String(data.today_bills);
    document.getElementById("cash-total").textContent = formatINR(data.cash_paise);
    document.getElementById("upi-total").textContent = formatINR(data.upi_paise);
    document.getElementById("pending-total").textContent = formatINR(data.pending_paise);
    document.getElementById("pending-count").textContent = data.pending_count ? `${data.pending_count} waiting` : "";
    document.getElementById("week-sales").textContent = formatINR(data.week_sales_paise);
    document.getElementById("month-sales").textContent = formatINR(data.month_sales_paise);
    renderTop(data.top_items || []);
    renderRecent(data.recent || []);
    renderChart(data.daily || []);
  } catch (error) {
    toast(error.message, "error");
  }
}

loadDashboard();
