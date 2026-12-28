import sqlite3
from datetime import datetime, timezone

from flask import current_app, g
from werkzeug.security import generate_password_hash

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'owner' CHECK (role IN ('owner', 'staff')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS menu_categories (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    is_default INTEGER NOT NULL DEFAULT 0 CHECK (is_default IN (0, 1)),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS menu_items (
    id INTEGER PRIMARY KEY,
    category_id INTEGER NOT NULL REFERENCES menu_categories(id) ON DELETE RESTRICT,
    name TEXT NOT NULL,
    price_paise INTEGER NOT NULL CHECK (price_paise >= 0),
    image_path TEXT,
    is_available INTEGER NOT NULL DEFAULT 1 CHECK (is_available IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bills (
    id INTEGER PRIMARY KEY,
    bill_number TEXT NOT NULL UNIQUE,
    client_request_id TEXT NOT NULL UNIQUE,
    customer_name TEXT,
    status TEXT NOT NULL CHECK (status IN ('pending', 'paid', 'cancelled')),
    subtotal_paise INTEGER NOT NULL CHECK (subtotal_paise >= 0),
    discount_type TEXT NOT NULL CHECK (discount_type IN ('none', 'percent', 'flat')),
    discount_value INTEGER NOT NULL DEFAULT 0,
    discount_paise INTEGER NOT NULL DEFAULT 0 CHECK (discount_paise >= 0),
    gst_rate INTEGER NOT NULL DEFAULT 0,
    gst_paise INTEGER NOT NULL DEFAULT 0 CHECK (gst_paise >= 0),
    total_paise INTEGER NOT NULL CHECK (total_paise >= 0),
    created_at TEXT NOT NULL,
    paid_at TEXT,
    cancelled_at TEXT,
    CHECK (discount_paise <= subtotal_paise),
    CHECK (total_paise = subtotal_paise - discount_paise + gst_paise)
);

CREATE TABLE IF NOT EXISTS bill_items (
    id INTEGER PRIMARY KEY,
    bill_id INTEGER NOT NULL REFERENCES bills(id) ON DELETE RESTRICT,
    menu_item_id INTEGER REFERENCES menu_items(id) ON DELETE SET NULL,
    item_name TEXT NOT NULL,
    unit_price_paise INTEGER NOT NULL CHECK (unit_price_paise >= 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    line_total_paise INTEGER NOT NULL CHECK (line_total_paise >= 0),
    CHECK (line_total_paise = unit_price_paise * quantity)
);

CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY,
    bill_id INTEGER NOT NULL UNIQUE REFERENCES bills(id) ON DELETE RESTRICT,
    method TEXT NOT NULL CHECK (method IN ('cash', 'upi')),
    status TEXT NOT NULL CHECK (status IN ('pending', 'confirmed')),
    amount_paise INTEGER NOT NULL CHECK (amount_paise >= 0),
    amount_received_paise INTEGER,
    change_paise INTEGER,
    confirmed_at TEXT,
    created_at TEXT NOT NULL,
    CHECK (
        (status = 'pending' AND amount_received_paise IS NULL AND change_paise IS NULL AND confirmed_at IS NULL)
        OR
        (status = 'confirmed' AND amount_received_paise IS NOT NULL AND change_paise IS NOT NULL AND confirmed_at IS NOT NULL)
    ),
    CHECK (amount_received_paise IS NULL OR amount_received_paise >= amount_paise),
    CHECK (change_paise IS NULL OR change_paise = amount_received_paise - amount_paise)
);

CREATE TABLE IF NOT EXISTS restaurant_settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    restaurant_name TEXT NOT NULL,
    address TEXT NOT NULL DEFAULT '',
    phone TEXT NOT NULL DEFAULT '',
    logo_path TEXT,
    upi_id TEXT NOT NULL DEFAULT '',
    qr_path TEXT,
    paper_size TEXT NOT NULL DEFAULT '80mm' CHECK (paper_size IN ('58mm', '80mm', 'a4')),
    currency TEXT NOT NULL DEFAULT 'INR',
    gst_enabled INTEGER NOT NULL DEFAULT 1 CHECK (gst_enabled IN (0, 1)),
    gst_percent INTEGER NOT NULL DEFAULT 5 CHECK (gst_percent >= 0 AND gst_percent <= 100),
    receipt_footer TEXT NOT NULL DEFAULT 'Thank you! Visit again.',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS transaction_audit (
    id INTEGER PRIMARY KEY,
    bill_id INTEGER NOT NULL REFERENCES bills(id) ON DELETE RESTRICT,
    action TEXT NOT NULL,
    actor_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    details TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bill_sequences (
    date_key TEXT PRIMARY KEY,
    last_number INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_bills_created ON bills(created_at);
CREATE INDEX IF NOT EXISTS idx_bills_paid ON bills(paid_at);
CREATE INDEX IF NOT EXISTS idx_bills_status ON bills(status);
CREATE INDEX IF NOT EXISTS idx_payments_status ON payments(status);
CREATE INDEX IF NOT EXISTS idx_bill_items_bill ON bill_items(bill_id);
CREATE INDEX IF NOT EXISTS idx_audit_bill ON transaction_audit(bill_id);
"""

SAMPLE_MENU = [
    ("Breakfast", [("Idli", 4000), ("Masala Dosa", 8000), ("Poha", 5000), ("Medu Vada", 4500)]),
    ("Lunch", [("Veg Thali", 15000), ("Chicken Biryani", 22000), ("Dal Fry", 12000), ("Jeera Rice", 9000)]),
    ("Dinner", [("Paneer Butter Masala", 24000), ("Butter Roti", 2500), ("Fish Curry", 26000)]),
    ("Snacks", [("Samosa", 2000), ("Pakora", 6000), ("Veg Puff", 3000)]),
    ("Beverages", [("Masala Chai", 2000), ("Filter Coffee", 2500), ("Sweet Lassi", 5000), ("Lime Soda", 4000)]),
    ("Others", [("Curd", 3000), ("Papad", 1500)]),
]


def utc_now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


class Transaction:
    def __init__(self, db):
        self.db = db

    def __enter__(self):
        self.db.execute("BEGIN IMMEDIATE")
        return self.db

    def __exit__(self, exc_type, exc, tb):
        if exc_type:
            try:
                self.db.execute("ROLLBACK")
            except sqlite3.Error:
                pass
        else:
            self.db.execute("COMMIT")
        return False


def transaction(db):
    return Transaction(db)


def get_db():
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE_PATH"])
        conn.row_factory = sqlite3.Row
        conn.isolation_level = None
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")
        conn.execute("PRAGMA journal_mode = WAL")
        g.db = conn
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(SCHEMA)
    _seed(db)


def _seed(db):
    """Insert the owner, settings, and sample dishes only on a brand-new database.

    Sample rows are menu items only. No sales, bills, or payments are created.
    """
    now = utc_now_iso()
    with transaction(db):
        has_user = db.execute("SELECT 1 FROM users LIMIT 1").fetchone()
        if not has_user:
            db.execute(
                "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, 'owner', ?)",
                ("owner", generate_password_hash("owner123"), now),
            )
        has_staff = db.execute("SELECT 1 FROM users WHERE username = ?", ("staff",)).fetchone()
        if not has_staff:
            db.execute(
                "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, 'staff', ?)",
                ("staff", generate_password_hash("staff123"), now),
            )
        has_menu = db.execute("SELECT 1 FROM menu_categories LIMIT 1").fetchone()
        if not has_menu:
            for name, items in SAMPLE_MENU:
                cur = db.execute(
                    "INSERT INTO menu_categories (name, is_default, created_at) VALUES (?, 1, ?)",
                    (name, now),
                )
                category_id = cur.lastrowid
                for item_name, price in items:
                    db.execute(
                        """
                        INSERT INTO menu_items
                            (category_id, name, price_paise, image_path, is_available, created_at, updated_at)
                        VALUES (?, ?, ?, NULL, 1, ?, ?)
                        """,
                        (category_id, item_name, price, now, now),
                    )
        has_settings = db.execute("SELECT 1 FROM restaurant_settings WHERE id = 1").fetchone()
        if not has_settings:
            db.execute(
                """
                INSERT INTO restaurant_settings (
                    id, restaurant_name, address, phone, logo_path, upi_id, qr_path,
                    paper_size, currency, gst_enabled, gst_percent, receipt_footer, updated_at
                ) VALUES (1, ?, ?, ?, NULL, ?, NULL, '80mm', 'INR', 1, 5, ?, ?)
                """,
                (
                    "My Restaurant",
                    "123 Market Road, Bengaluru, Karnataka",
                    "9876543210",
                    "restaurant@upi",
                    "Thank you! Visit again.",
                    now,
                ),
            )
