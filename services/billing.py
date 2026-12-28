import re

import models.bills as bill_store
import models.menu as menu_store
import models.settings as settings_store
from database import transaction
from services.errors import AppError
from services.money import parse_whole_number, rupees_to_paise
from services.timeutil import IST, parse_utc, utc_iso

REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,64}$")


def compute_totals(subtotal, discount_type, discount_raw, gst_enabled, gst_percent):
    if discount_type in (None, "", "none"):
        discount_type = "none"
        discount_paise = 0
        stored_value = 0
    elif discount_type == "percent":
        percent = parse_whole_number(discount_raw or 0, "Discount percent", 0, 100)
        discount_paise = (subtotal * percent + 50) // 100
        stored_value = percent
    elif discount_type == "flat":
        discount_paise = rupees_to_paise(discount_raw or 0, "Discount")
        if discount_paise > subtotal:
            raise AppError("Discount cannot exceed the subtotal")
        stored_value = discount_paise
    else:
        raise AppError("Invalid discount")

    taxable = subtotal - discount_paise
    rate = 0
    gst_paise = 0
    if gst_enabled:
        rate = parse_whole_number(gst_percent, "GST percent", 0, 100)
        gst_paise = (taxable * rate + 50) // 100
    total = taxable + gst_paise
    return {
        "discount_type": discount_type,
        "discount_value": stored_value,
        "discount_paise": discount_paise,
        "gst_rate": rate,
        "gst_paise": gst_paise,
        "total_paise": total,
        "subtotal_paise": subtotal,
    }


def _clean_customer(value):
    customer = (value or "").strip()
    if len(customer) > 80:
        raise AppError("Customer name must be 80 characters or less")
    return customer or None


def _resolve_lines(db, raw_items):
    if not isinstance(raw_items, list) or not raw_items:
        raise AppError("Add at least one item")
    if len(raw_items) > 100:
        raise AppError("A bill can have at most 100 lines")

    merged = {}
    for line in raw_items:
        if not isinstance(line, dict):
            raise AppError("Invalid item")
        item_id = parse_whole_number(line.get("menu_item_id"), "Item", 1, 10_000_000)
        qty = parse_whole_number(line.get("quantity"), "Quantity", 1, 999)
        merged[item_id] = merged.get(item_id, 0) + qty
        if merged[item_id] > 999:
            raise AppError("Quantity must be between 1 and 999")

    resolved = []
    subtotal = 0
    for item_id, qty in merged.items():
        menu_item = menu_store.get_item(db, item_id)
        if not menu_item or not menu_item["is_available"]:
            raise AppError("One of the items is unavailable")
        if menu_item["price_paise"] < 0:
            raise AppError("Invalid price")
        line_total = menu_item["price_paise"] * qty
        subtotal += line_total
        resolved.append(
            {
                "menu_item_id": menu_item["id"],
                "item_name": menu_item["name"],
                "unit_price_paise": menu_item["price_paise"],
                "quantity": qty,
                "line_total_paise": line_total,
            }
        )
    return resolved, subtotal


def serialize_bill(bill, items, payment):
    gst_paise = bill["gst_paise"]
    cgst = gst_paise // 2
    payload = {
        "id": bill["id"],
        "bill_number": bill["bill_number"],
        "customer_name": bill["customer_name"] or "",
        "status": bill["status"],
        "subtotal_paise": bill["subtotal_paise"],
        "discount_type": bill["discount_type"],
        "discount_value": bill["discount_value"],
        "discount_paise": bill["discount_paise"],
        "gst_rate": bill["gst_rate"],
        "gst_paise": gst_paise,
        "cgst_paise": cgst,
        "sgst_paise": gst_paise - cgst,
        "total_paise": bill["total_paise"],
        "created_at": bill["created_at"],
        "paid_at": bill["paid_at"],
        "cancelled_at": bill["cancelled_at"],
        "items": [
            {
                "item_name": item["item_name"],
                "unit_price_paise": item["unit_price_paise"],
                "quantity": item["quantity"],
                "line_total_paise": item["line_total_paise"],
                "menu_item_id": item["menu_item_id"],
            }
            for item in items
        ],
    }
    if payment:
        payload["payment"] = {
            "method": payment["method"],
            "status": payment["status"],
            "amount_paise": payment["amount_paise"],
            "amount_received_paise": payment["amount_received_paise"],
            "change_paise": payment["change_paise"],
            "confirmed_at": payment["confirmed_at"],
        }
    else:
        payload["payment"] = None
    return payload


def get_bill(db, bill_id):
    bill = bill_store.get_bill(db, bill_id)
    if not bill:
        return None
    return serialize_bill(bill, bill_store.get_items(db, bill_id), bill_store.get_payment(db, bill_id))


def create_bill(db, user_id, payload):
    if not isinstance(payload, dict):
        raise AppError("Invalid bill")
    client_request_id = str(payload.get("client_request_id") or "").strip()
    if not REQUEST_ID_RE.fullmatch(client_request_id):
        raise AppError("Invalid bill request")

    method = payload.get("payment_method")
    if method not in ("cash", "upi"):
        raise AppError("Choose cash or UPI")

    customer = _clean_customer(payload.get("customer_name"))
    lines, subtotal = _resolve_lines(db, payload.get("items"))
    settings = settings_store.get_settings(db)
    totals = compute_totals(
        subtotal,
        payload.get("discount_type") or "none",
        payload.get("discount_value") or 0,
        bool(settings["gst_enabled"]),
        settings["gst_percent"],
    )
    now = utc_iso()
    date_key = parse_utc(now).astimezone(IST).strftime("%Y%m%d")

    with transaction(db):
        existing = bill_store.find_by_client_request(db, client_request_id)
        if existing:
            bill_id = existing["id"]
            created = False
        else:
            bill_number = bill_store.next_bill_number(db, date_key)
            bill_id = bill_store.insert_bill(
                db,
                {
                    "bill_number": bill_number,
                    "client_request_id": client_request_id,
                    "customer_name": customer,
                    "created_at": now,
                    **totals,
                },
            )
            for line in lines:
                bill_store.insert_item(db, bill_id, line)
            bill_store.insert_payment(db, bill_id, method, totals["total_paise"], now)
            bill_store.insert_audit(
                db,
                bill_id,
                "bill_created",
                user_id,
                f"method={method};total_paise={totals['total_paise']}",
                now,
            )
            created = True

    bill = get_bill(db, bill_id)
    return bill, created


def confirm_payment(db, user_id, bill_id, payload):
    payload = payload or {}
    now = utc_iso()
    already = False
    with transaction(db):
        bill = bill_store.get_bill(db, bill_id)
        if not bill:
            raise AppError("Bill not found", 404)
        if bill["status"] == "cancelled":
            raise AppError("This bill is cancelled")
        payment = bill_store.get_payment(db, bill_id)
        if payment["status"] == "confirmed" and bill["status"] == "paid":
            already = True
        else:
            if payment["method"] == "cash":
                if "amount_received" not in payload:
                    raise AppError("Enter the amount received")
                received = rupees_to_paise(payload.get("amount_received"), "Amount received")
                if received < bill["total_paise"]:
                    raise AppError("Amount received is less than the bill total")
                change = received - bill["total_paise"]
            else:
                received = bill["total_paise"]
                change = 0
            bill_store.mark_paid(db, bill_id, now, received, change)
            bill_store.insert_audit(
                db,
                bill_id,
                "payment_confirmed",
                user_id,
                f"method={payment['method']};received_paise={received};change_paise={change}",
                now,
            )
    return get_bill(db, bill_id), already


def cancel_bill(db, user_id, bill_id, role="owner"):
    now = utc_iso()
    with transaction(db):
        bill = bill_store.get_bill(db, bill_id)
        if not bill:
            raise AppError("Bill not found", 404)
        if bill["status"] == "cancelled":
            raise AppError("This bill is already cancelled")
        if bill["status"] == "paid" and role != "owner":
            raise AppError("Only the restaurant admin can cancel a paid bill", 403)
        bill_store.mark_cancelled(db, bill_id, now)
        bill_store.insert_audit(
            db,
            bill_id,
            "bill_cancelled",
            user_id,
            f"previous_status={bill['status']}",
            now,
        )
    return get_bill(db, bill_id)


def list_bills(db, q, bill_date, method, status):
    clauses = ["WHERE 1 = 1"]
    args = []
    if q:
        escaped = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        like = f"%{escaped}%"
        clauses.append("AND (b.bill_number LIKE ? ESCAPE '\\' OR IFNULL(b.customer_name, '') LIKE ? ESCAPE '\\')")
        args.extend([like, like])
    if bill_date:
        from services.timeutil import parse_iso_date, range_bounds

        day = parse_iso_date(bill_date)
        if not day:
            raise AppError("Enter a valid date")
        start, end = range_bounds(day, day)
        clauses.append("AND b.created_at >= ? AND b.created_at < ?")
        args.extend([start, end])
    if method:
        if method not in ("cash", "upi"):
            raise AppError("Invalid payment method")
        clauses.append("AND p.method = ?")
        args.append(method)
    if status:
        if status not in ("pending", "paid", "cancelled"):
            raise AppError("Invalid status")
        clauses.append("AND b.status = ?")
        args.append(status)
    rows = bill_store.list_bills(db, " ".join(clauses), args)
    return [
        {
            "id": row["id"],
            "bill_number": row["bill_number"],
            "customer_name": row["customer_name"] or "",
            "status": row["status"],
            "total_paise": row["total_paise"],
            "created_at": row["created_at"],
            "paid_at": row["paid_at"],
            "method": row["method"],
            "payment_status": row["payment_status"],
        }
        for row in rows
    ]


def upi_link(db, bill_id):
    from urllib.parse import quote, urlencode

    bill = bill_store.get_bill(db, bill_id)
    if not bill:
        raise AppError("Bill not found", 404)
    if bill["status"] == "cancelled":
        raise AppError("This bill is cancelled")
    settings = settings_store.get_settings(db)
    upi_id = (settings["upi_id"] or "").strip()
    if not upi_id:
        raise AppError("Add a UPI ID in Settings before showing a QR code")
    amount = f"{bill['total_paise'] / 100:.2f}"
    query = urlencode(
        {
            "pa": upi_id,
            "pn": settings["restaurant_name"][:50],
            "am": amount,
            "cu": "INR",
            "tn": bill["bill_number"],
        },
        quote_via=quote,
    )
    return f"upi://pay?{query}", bill
