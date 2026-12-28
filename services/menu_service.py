import sqlite3

import models.menu as menu_store
from database import transaction
from services.errors import AppError
from services.money import parse_bool, rupees_to_paise
from services.timeutil import utc_iso
from services.uploads import delete_image, save_image

NAME_LIMIT = 80


def serialize_item(row):
    return {
        "id": row["id"],
        "name": row["name"],
        "price_paise": row["price_paise"],
        "category_id": row["category_id"],
        "category_name": row["category_name"],
        "is_available": bool(row["is_available"]),
        "image_url": f"/static/{row['image_path']}" if row.get("image_path") else "",
    }


def serialize_category(row):
    return {"id": row["id"], "name": row["name"], "is_default": bool(row["is_default"])}


def list_menu(db, available_only=False):
    return [serialize_item(row) for row in menu_store.list_items(db, available_only)]


def list_categories(db):
    return [serialize_category(row) for row in menu_store.list_categories(db)]


def _clean_name(value, label):
    name = (value or "").strip()
    if not name:
        raise AppError(f"Enter a {label.lower()}")
    if len(name) > NAME_LIMIT:
        raise AppError(f"{label} must be {NAME_LIMIT} characters or less")
    return name


def create_category(db, name):
    clean = _clean_name(name, "Category name")
    if len(clean) > 40:
        raise AppError("Category name must be 40 characters or less")
    if menu_store.category_by_name(db, clean):
        raise AppError("That category already exists")
    try:
        with transaction(db):
            if menu_store.category_by_name(db, clean):
                raise AppError("That category already exists")
            category_id = menu_store.insert_category(db, clean, utc_iso())
    except sqlite3.IntegrityError:
        raise AppError("That category already exists")
    row = menu_store.get_category(db, category_id)
    return serialize_category(row)


def delete_category(db, category_id):
    category = menu_store.get_category(db, category_id)
    if not category:
        raise AppError("Category not found", 404)
    if menu_store.count_items_in_category(db, category_id):
        raise AppError("Move or delete the items in this category first")
    with transaction(db):
        menu_store.delete_category(db, category_id)


def _category_id(db, source):
    raw = source.get("category_id")
    if isinstance(raw, bool):
        raise AppError("Choose a category")
    try:
        category_id = int(raw)
    except (TypeError, ValueError):
        raise AppError("Choose a category")
    if category_id < 1 or not menu_store.get_category(db, category_id):
        raise AppError("Choose a category")
    return category_id


def _item_fields(db, source, current_image=None, upload=None):
    name = _clean_name(source.get("name"), "Item name")
    price_paise = rupees_to_paise(source.get("price"), "Price")
    category_id = _category_id(db, source)
    available = parse_bool(source.get("is_available", True), "availability")
    image_path = current_image
    replaced = False
    if upload is not None and upload.filename:
        image_path = save_image(upload, "menu")
        replaced = True
    return name, price_paise, category_id, available, image_path, replaced


def create_item(db, source, upload=None):
    name, price_paise, category_id, available, image_path, _replaced = _item_fields(db, source, None, upload)
    now = utc_iso()
    with transaction(db):
        item_id = menu_store.insert_item(db, category_id, name, price_paise, image_path, available, now)
    return serialize_item(menu_store.get_item(db, item_id))


def update_item(db, item_id, source, upload=None):
    current = menu_store.get_item(db, item_id)
    if not current:
        raise AppError("Item not found", 404)
    name, price_paise, category_id, available, image_path, replaced = _item_fields(
        db, source, current["image_path"], upload
    )
    with transaction(db):
        menu_store.update_item(db, item_id, category_id, name, price_paise, image_path, available, utc_iso())
    if replaced and current["image_path"] and current["image_path"] != image_path:
        delete_image(current["image_path"])
    return serialize_item(menu_store.get_item(db, item_id))


def delete_item(db, item_id):
    current = menu_store.get_item(db, item_id)
    if not current:
        raise AppError("Item not found", 404)
    with transaction(db):
        menu_store.delete_item(db, item_id)
    delete_image(current["image_path"])
