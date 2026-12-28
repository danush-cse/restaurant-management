from models.util import many, one
from services.timeutil import each_day, ist_date_of, range_bounds


def _paid_filter():
    return "b.status = 'paid' AND p.status = 'confirmed' AND b.paid_at >= ? AND b.paid_at < ?"


def sales_summary(db, start_iso, end_iso):
    row = one(
        db,
        f"""
        SELECT
            COALESCE(SUM(b.total_paise), 0) AS total_paise,
            COALESCE(SUM(CASE WHEN p.method = 'cash' THEN b.total_paise ELSE 0 END), 0) AS cash_paise,
            COALESCE(SUM(CASE WHEN p.method = 'upi' THEN b.total_paise ELSE 0 END), 0) AS upi_paise,
            COUNT(*) AS paid_count,
            COALESCE(SUM(b.discount_paise), 0) AS discount_paise,
            COALESCE(SUM(b.gst_paise), 0) AS tax_paise
        FROM bills b
        JOIN payments p ON p.bill_id = b.id
        WHERE {_paid_filter()}
        """,
        (start_iso, end_iso),
    )
    cancelled = one(
        db,
        """
        SELECT COUNT(*) AS cancelled_count
        FROM bills
        WHERE status = 'cancelled' AND cancelled_at >= ? AND cancelled_at < ?
        """,
        (start_iso, end_iso),
    )
    row["cancelled_count"] = cancelled["cancelled_count"]
    return row


def item_sales(db, start_iso, end_iso):
    return many(
        db,
        f"""
        SELECT bi.item_name, SUM(bi.quantity) AS quantity, SUM(bi.line_total_paise) AS total_paise
        FROM bill_items bi
        JOIN bills b ON b.id = bi.bill_id
        JOIN payments p ON p.bill_id = b.id
        WHERE {_paid_filter()}
        GROUP BY bi.item_name
        ORDER BY quantity DESC, bi.item_name COLLATE NOCASE
        """,
        (start_iso, end_iso),
    )


def pending_payments(db):
    return one(
        db,
        """
        SELECT COALESCE(SUM(p.amount_paise), 0) AS pending_paise, COUNT(*) AS pending_count
        FROM payments p
        JOIN bills b ON b.id = p.bill_id
        WHERE p.status = 'pending' AND b.status = 'pending'
        """,
    )


def recent_bills(db, limit=8):
    return many(
        db,
        """
        SELECT b.id, b.bill_number, b.customer_name, b.status, b.total_paise, b.created_at,
               p.method, p.status AS payment_status
        FROM bills b
        JOIN payments p ON p.bill_id = b.id
        ORDER BY b.created_at DESC, b.id DESC
        LIMIT ?
        """,
        (limit,),
    )


def daily_totals(db, start_day, end_day):
    start_iso, end_iso = range_bounds(start_day, end_day)
    rows = many(
        db,
        f"""
        SELECT b.paid_at, b.total_paise
        FROM bills b
        JOIN payments p ON p.bill_id = b.id
        WHERE {_paid_filter()}
        """,
        (start_iso, end_iso),
    )
    buckets = {day.isoformat(): 0 for day in each_day(start_day, end_day)}
    for row in rows:
        key = ist_date_of(row["paid_at"]).isoformat()
        if key in buckets:
            buckets[key] += row["total_paise"]
    return [{"date": day, "total_paise": total} for day, total in buckets.items()]


def paid_bills_for_export(db, start_iso, end_iso):
    return many(
        db,
        f"""
        SELECT b.bill_number, b.customer_name, b.subtotal_paise, b.discount_paise,
               b.gst_paise, b.total_paise, b.paid_at, p.method, p.status AS payment_status
        FROM bills b
        JOIN payments p ON p.bill_id = b.id
        WHERE {_paid_filter()}
        ORDER BY b.paid_at, b.id
        """,
        (start_iso, end_iso),
    )
