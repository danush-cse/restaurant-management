let menuItems = [];
let categories = [];
let editingId = null;
const isOwner = window.CURRENT_ROLE === "owner";

function fillCategories() {
  const filter = document.getElementById("menu-filter");
  const select = document.getElementById("item-category");
  filter.innerHTML = '<option value="">All categories</option>' + categories.map((category) =>
    `<option value="${category.id}">${escapeHtml(category.name)}</option>`
  ).join("");
  select.innerHTML = categories.map((category) =>
    `<option value="${category.id}">${escapeHtml(category.name)}</option>`
  ).join("");
  const chips = document.getElementById("category-list");
  chips.innerHTML = categories.map((category) => isOwner
    ? `<button type="button" class="chip" data-delete-category="${category.id}">${escapeHtml(category.name)} ×</button>`
    : `<span class="chip">${escapeHtml(category.name)}</span>`
  ).join("");
  chips.querySelectorAll("[data-delete-category]").forEach((button) => {
    button.addEventListener("click", async () => {
      const category = categories.find((row) => row.id === Number(button.dataset.deleteCategory));
      if (!window.confirm(`Delete the ${category.name} category?`)) return;
      try {
        await api(`/api/categories/${category.id}`, { method: "DELETE" });
        toast("Category deleted", "success");
        await loadMenu();
      } catch (error) {
        toast(error.message, "error");
      }
    });
  });
}

function renderMenu() {
  const query = document.getElementById("menu-search").value.trim().toLowerCase();
  const categoryId = document.getElementById("menu-filter").value;
  const visible = menuItems.filter((item) => {
    const matchesText = item.name.toLowerCase().includes(query);
    const matchesCategory = !categoryId || String(item.category_id) === categoryId;
    return matchesText && matchesCategory;
  });
  const list = document.getElementById("menu-list");
  if (!visible.length) {
    list.innerHTML = '<p class="muted">No items found.</p>';
    return;
  }
  list.innerHTML = visible.map((item) => `
    <article class="menu-card">
      <div class="row-between">
        <strong>${escapeHtml(item.name)}</strong>
        <span>${formatINR(item.price_paise)}</span>
      </div>
      <div class="muted">${escapeHtml(item.category_name)} · ${item.is_available ? "Available" : "Not available"}</div>
      ${item.image_url ? `<img src="${escapeHtml(item.image_url)}" alt="" class="preview">` : ""}
      ${isOwner ? `<div class="actions">
        <button type="button" class="btn quiet" data-edit="${item.id}">Edit</button>
        <button type="button" class="btn quiet" data-toggle="${item.id}">${item.is_available ? "Mark unavailable" : "Mark available"}</button>
        <button type="button" class="btn danger" data-delete="${item.id}">Delete</button>
      </div>` : ""}
    </article>
  `).join("");
  list.querySelectorAll("[data-edit]").forEach((button) => button.addEventListener("click", () => openForm(Number(button.dataset.edit))));
  list.querySelectorAll("[data-toggle]").forEach((button) => button.addEventListener("click", () => toggleItem(Number(button.dataset.toggle))));
  list.querySelectorAll("[data-delete]").forEach((button) => button.addEventListener("click", () => removeItem(Number(button.dataset.delete))));
}

function openForm(id) {
  editingId = id || null;
  const item = menuItems.find((row) => row.id === id);
  document.getElementById("item-form-title").textContent = item ? "Edit item" : "Add item";
  document.getElementById("item-name").value = item ? item.name : "";
  document.getElementById("item-price").value = item ? (item.price_paise / 100).toFixed(2) : "";
  document.getElementById("item-category").value = item ? String(item.category_id) : (categories[0] ? String(categories[0].id) : "");
  document.getElementById("item-available").checked = item ? item.is_available : true;
  document.getElementById("item-image").value = "";
  const preview = document.getElementById("item-preview");
  if (item && item.image_url) {
    preview.src = item.image_url;
    preview.hidden = false;
  } else {
    preview.hidden = true;
  }
  document.getElementById("item-modal").hidden = false;
}

async function saveItem(event) {
  event.preventDefault();
  const form = new FormData();
  form.set("name", document.getElementById("item-name").value);
  form.set("price", document.getElementById("item-price").value);
  form.set("category_id", document.getElementById("item-category").value);
  form.set("is_available", document.getElementById("item-available").checked ? "1" : "0");
  const file = document.getElementById("item-image").files[0];
  if (file) form.set("image", file);
  const button = event.target.querySelector("button[type=submit]");
  button.disabled = true;
  try {
    if (editingId) await api(`/api/menu-items/${editingId}`, { method: "PUT", body: form });
    else await api("/api/menu-items", { method: "POST", body: form });
    document.getElementById("item-modal").hidden = true;
    toast("Item saved", "success");
    await loadMenu();
  } catch (error) {
    toast(error.message, "error");
  } finally {
    button.disabled = false;
  }
}

async function toggleItem(id) {
  const item = menuItems.find((row) => row.id === id);
  try {
    await api(`/api/menu-items/${id}`, {
      method: "PUT",
      json: {
        name: item.name,
        price: (item.price_paise / 100).toFixed(2),
        category_id: item.category_id,
        is_available: !item.is_available
      }
    });
    await loadMenu();
  } catch (error) {
    toast(error.message, "error");
  }
}

async function removeItem(id) {
  const item = menuItems.find((row) => row.id === id);
  if (!window.confirm(`Delete ${item.name}? Old bills will keep this item.`)) return;
  try {
    await api(`/api/menu-items/${id}`, { method: "DELETE" });
    toast("Item deleted", "success");
    await loadMenu();
  } catch (error) {
    toast(error.message, "error");
  }
}

async function loadMenu() {
  const [menuData, categoryData] = await Promise.all([
    api("/api/menu-items"),
    api("/api/categories")
  ]);
  menuItems = menuData.items;
  categories = categoryData.categories;
  fillCategories();
  renderMenu();
}

document.getElementById("menu-search").addEventListener("input", renderMenu);
document.getElementById("menu-filter").addEventListener("change", renderMenu);
const addItemButton = document.getElementById("add-item");
if (addItemButton) addItemButton.addEventListener("click", () => openForm(null));
document.querySelectorAll("[data-close-item]").forEach((node) => {
  node.addEventListener("click", () => {
    document.getElementById("item-modal").hidden = true;
  });
});
const itemForm = document.getElementById("item-form");
if (itemForm) itemForm.addEventListener("submit", saveItem);
const categoryForm = document.getElementById("category-form");
if (categoryForm) categoryForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const name = document.getElementById("category-name").value;
  try {
    await api("/api/categories", { method: "POST", json: { name } });
    document.getElementById("category-name").value = "";
    toast("Category added", "success");
    await loadMenu();
  } catch (error) {
    toast(error.message, "error");
  }
});

loadMenu().catch((error) => toast(error.message, "error"));
