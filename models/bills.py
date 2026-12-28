from models.util import many, one


def find_by_client_request(db, client_request_id):
    return one(db, "SELECT id FROM bills WHERE client_request_id = ?", (client_request_id,))


def next_bill_number(db, date_key):
    row = one(db, "SELECT last_number FROM bill_sequences WHERE date_key = ?", (date_key,))
    if row is None:
        db.execute(
            "INSERT INTO bill_sequences (date_key, last_number) VALUES (?, 1)",
            (date_key,),
        )
        number = 1
    else:
        number = row["last_number"] + 1
        db.execute(
            "UPDATE bill_sequences SET last_number = ? WHERE date_key = ?",
            (number, date_key),
        )
    return f"B{date_key}-{number:04d}"


def insert_bill(db, values):
    cur = db.execute(
        """
        INSERT INTO bills (
            bill_number, client_request_id, customer_name, status,
            subtotal_paise, discount_type, discount_value, discount_paise,
            gst_rate, gst_paise, total_paise, created_at, paid_at, cancelled_at
        ) VALUES (?, ?, ?, 'pending', ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL)
        """,
        (
            values["bill_number"],
            values["client_request_id"],
            values["customer_name"],
            values["subtotal_paise"],
            values["discount_type"],
            values["discount_value"],
            values["discount_paise"],
            values["gst_rate"],
            values["gst_paise"],
            values["total_paise"],
            values["created_at"],
        ),
    )
    return cur.lastrowid


def insert_item(db, bill_id, item):
    db.execute(
        """
        INSERT INTO bill_items
            (bill_id, menu_item_id, item_name, unit_price_paise, quantity, line_total_paise)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            bill_id,
            item["menu_item_id"],
            item["item_name"],
            item["unit_price_paise"],
            item["quantity"],
            item["line_total_paise"],
        ),
    )


def insert_payment(db, bill_id, method, amount_paise, created_at):
    db.execute(
        """
        INSERT INTO payments
            (bill_id, method, status, amount_paise, amount_received_paise, change_paise, confirmed_at, created_at)
        VALUES (?, ?, 'pending', ?, NULL, NULL, NULL, ?)
        """,
        (bill_id, method, amount_paise, created_at),
    )


def insert_audit(db, bill_id, action, actor_user_id, details, created_at):
    db.execute(
        """
        INSERT INTO transaction_audit (bill_id, action, actor_user_id, details, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (bill_id, action, actor_user_id, details, created_at),
    )


def get_bill(db, bill_id):
    return one(db, "SELECT * FROM bills WHERE id = ?", (bill_id,))


def get_items(db, bill_id):
    return many(db, "SELECT * FROM bill_items WHERE bill_id = ? ORDER BY id", (bill_id,))


def get_payment(db, bill_id):
    return one(db, "SELECT * FROM payments WHERE bill_id = ?", (bill_id,))


def mark_paid(db, bill_id, paid_at, received, change):
    db.execute(
        "UPDATE bills SET status = 'paid', paid_at = ? WHERE id = ?",
        (paid_at, bill_id),
    )
    db.execute(
        """
        UPDATE payments
        SET status = 'confirmed', amount_received_paise = ?, change_paise = ?, confirmed_at = ?
        WHERE bill_id = ?
        """,
        (received, change, paid_at, bill_id),
    )


def mark_cancelled(db, bill_id, cancelled_at):
    db.execute(
        "UPDATE bills SET status = 'cancelled', cancelled_at = ? WHERE id = ?",
        (cancelled_at, bill_id),
    )


def list_bills(db, where_sql, args):
    sql = f"""
        SELECT b.id, b.bill_number, b.customer_name, b.status, b.total_paise,
               b.subtotal_paise, b.discount_paise, b.gst_paise, b.created_at, b.paid_at,
               b.cancelled_at, p.method, p.status AS payment_status
        FROM bills b
        JOIN payments p ON p.bill_id = b.id
        {where_sql}
        ORDER BY b.created_at DESC, b.id DESC
        LIMIT 500
    """
    return many(db, sql, args)
