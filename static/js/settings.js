function fillSettings(settings) {
  document.getElementById("restaurant-name").value = settings.restaurant_name || "";
  document.getElementById("address").value = settings.address || "";
  document.getElementById("phone").value = settings.phone || "";
  document.getElementById("upi-id").value = settings.upi_id || "";
  document.getElementById("paper-size").value = settings.paper_size || "80mm";
  document.getElementById("currency").value = "INR";
  document.getElementById("gst-enabled").checked = Boolean(settings.gst_enabled);
  document.getElementById("gst-percent").value = settings.gst_percent ?? 0;
  document.getElementById("receipt-footer").value = settings.receipt_footer || "";
  const logo = document.getElementById("logo-preview");
  const qr = document.getElementById("qr-preview");
  if (settings.logo_url) {
    logo.src = settings.logo_url;
    logo.hidden = false;
  }
  if (settings.qr_url) {
    qr.src = settings.qr_url;
    qr.hidden = false;
  }
  window.RESTAURANT = settings;
}

async function loadSettings() {
  try {
    const data = await api("/api/settings");
    fillSettings(data.settings);
  } catch (error) {
    toast(error.message, "error");
  }
}

const settingsForm = document.getElementById("settings-form");
if (settingsForm) settingsForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = new FormData();
  form.set("restaurant_name", document.getElementById("restaurant-name").value);
  form.set("address", document.getElementById("address").value);
  form.set("phone", document.getElementById("phone").value);
  form.set("upi_id", document.getElementById("upi-id").value);
  form.set("paper_size", document.getElementById("paper-size").value);
  form.set("currency", "INR");
  form.set("gst_enabled", document.getElementById("gst-enabled").checked ? "1" : "0");
  form.set("gst_percent", document.getElementById("gst-percent").value);
  form.set("receipt_footer", document.getElementById("receipt-footer").value);
  const logo = document.getElementById("logo").files[0];
  const qr = document.getElementById("qr-file").files[0];
  if (logo) form.set("logo", logo);
  if (qr) form.set("qr", qr);
  const button = event.target.querySelector("button");
  button.disabled = true;
  try {
    const data = await api("/api/settings", { method: "PUT", body: form });
    fillSettings(data.settings);
    toast("Settings saved", "success");
    document.querySelector(".eyebrow").textContent = data.settings.restaurant_name;
    document.querySelector(".topbar h1") && (document.title = "Settings · " + data.settings.restaurant_name);
  } catch (error) {
    toast(error.message, "error");
  } finally {
    button.disabled = false;
  }
});

document.getElementById("password-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = event.target.querySelector("button");
  button.disabled = true;
  try {
    await api("/api/settings/password", {
      method: "POST",
      json: {
        current_password: document.getElementById("current-password").value,
        new_password: document.getElementById("new-password").value
      }
    });
    event.target.reset();
    toast("Password changed", "success");
  } catch (error) {
    toast(error.message, "error");
  } finally {
    button.disabled = false;
  }
});

if (settingsForm) loadSettings();
