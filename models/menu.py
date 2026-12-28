from models.util import many, one


def list_categories(db):
    return many(db, "SELECT * FROM menu_categories ORDER BY name COLLATE NOCASE")


def get_category(db, category_id):
    return one(db, "SELECT * FROM menu_categories WHERE id = ?", (category_id,))


def category_by_name(db, name):
    return one(db, "SELECT * FROM menu_categories WHERE lower(name) = lower(?)", (name,))


def insert_category(db, name, created_at):
    cur = db.execute(
        "INSERT INTO menu_categories (name, is_default, created_at) VALUES (?, 0, ?)",
        (name, created_at),
    )
    return cur.lastrowid


def delete_category(db, category_id):
    db.execute("DELETE FROM menu_categories WHERE id = ?", (category_id,))


def count_items_in_category(db, category_id):
    row = one(db, "SELECT COUNT(*) AS count FROM menu_items WHERE category_id = ?", (category_id,))
    return row["count"]


def list_items(db, available_only=False):
    sql = """
        SELECT i.*, c.name AS category_name
        FROM menu_items i
        JOIN menu_categories c ON c.id = i.category_id
    """
    if available_only:
        sql += " WHERE i.is_available = 1"
    sql += " ORDER BY c.name COLLATE NOCASE, i.name COLLATE NOCASE"
    return many(db, sql)


def get_item(db, item_id):
    return one(
        db,
        """
        SELECT i.*, c.name AS category_name
        FROM menu_items i
        JOIN menu_categories c ON c.id = i.category_id
        WHERE i.id = ?
        """,
        (item_id,),
    )


def insert_item(db, category_id, name, price_paise, image_path, is_available, now):
    cur = db.execute(
        """
        INSERT INTO menu_items
            (category_id, name, price_paise, image_path, is_available, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (category_id, name, price_paise, image_path, 1 if is_available else 0, now, now),
    )
    return cur.lastrowid


def update_item(db, item_id, category_id, name, price_paise, image_path, is_available, now):
    db.execute(
        """
        UPDATE menu_items
        SET category_id = ?, name = ?, price_paise = ?, image_path = ?, is_available = ?, updated_at = ?
        WHERE id = ?
        """,
        (category_id, name, price_paise, image_path, 1 if is_available else 0, now, item_id),
    )


def delete_item(db, item_id):
    db.execute("DELETE FROM menu_items WHERE id = ?", (item_id,))
