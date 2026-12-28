import re

from werkzeug.security import check_password_hash, generate_password_hash

import models.settings as settings_store
import models.users as users_store
from database import transaction
from services.errors import AppError
from services.money import parse_bool, parse_whole_number
from services.timeutil import utc_iso
from services.uploads import delete_image, save_image

PHONE_RE = re.compile(r"^[0-9+\- ]{0,20}$")
UPI_RE = re.compile(r"^[\w.\-]{2,}@[\w.\-]{2,}$")


def present_settings(row):
    return {
        "restaurant_name": row["restaurant_name"],
        "address": row["address"],
        "phone": row["phone"],
        "upi_id": row["upi_id"],
        "paper_size": row["paper_size"],
        "currency": row["currency"],
        "gst_enabled": bool(row["gst_enabled"]),
        "gst_percent": row["gst_percent"],
        "receipt_footer": row["receipt_footer"],
        "logo_url": f"/static/{row['logo_path']}" if row.get("logo_path") else "",
        "qr_url": f"/static/{row['qr_path']}" if row.get("qr_path") else "",
    }


def get_public_settings(db):
    return present_settings(settings_store.get_settings(db))


def _text(source, key, limit, label, required=False):
    value = source.get(key)
    if value is None:
        value = ""
    if not isinstance(value, str):
        value = str(value)
    value = value.strip()
    if required and not value:
        raise AppError(f"Enter the {label.lower()}")
    if len(value) > limit:
        raise AppError(f"{label} must be {limit} characters or less")
    return value


def update_settings(db, source, logo_file=None, qr_file=None):
    current = settings_store.get_settings(db)
    name = _text(source, "restaurant_name", 80, "Restaurant name", required=True)
    address = _text(source, "address", 300, "Address")
    phone = _text(source, "phone", 20, "Phone number")
    if not PHONE_RE.fullmatch(phone):
        raise AppError("Enter a valid phone number")
    upi_id = _text(source, "upi_id", 80, "UPI ID")
    if upi_id and not UPI_RE.fullmatch(upi_id):
        raise AppError("Enter a valid UPI ID, such as name@bank")
    paper = source.get("paper_size") or current["paper_size"]
    if paper not in ("58mm", "80mm", "a4"):
        raise AppError("Choose 58mm, 80mm, or A4 paper")
    currency = source.get("currency") or "INR"
    if currency != "INR":
        raise AppError("Only INR is supported")
    gst_enabled = parse_bool(source.get("gst_enabled", False), "GST setting")
    gst_percent = parse_whole_number(source.get("gst_percent", 0), "GST percent", 0, 100)
    footer = _text(source, "receipt_footer", 200, "Receipt message") or "Thank you! Visit again."

    logo_path = current["logo_path"]
    qr_path = current["qr_path"]
    replaced_logo = False
    replaced_qr = False
    if logo_file is not None and getattr(logo_file, "filename", ""):
        logo_path = save_image(logo_file, "branding")
        replaced_logo = True
    if qr_file is not None and getattr(qr_file, "filename", ""):
        qr_path = save_image(qr_file, "branding")
        replaced_qr = True

    fields = {
        "restaurant_name": name,
        "address": address,
        "phone": phone,
        "logo_path": logo_path,
        "upi_id": upi_id,
        "qr_path": qr_path,
        "paper_size": paper,
        "currency": currency,
        "gst_enabled": gst_enabled,
        "gst_percent": gst_percent,
        "receipt_footer": footer,
        "updated_at": utc_iso(),
    }
    with transaction(db):
        settings_store.update_settings(db, fields)
    if replaced_logo and current["logo_path"] and current["logo_path"] != logo_path:
        delete_image(current["logo_path"])
    if replaced_qr and current["qr_path"] and current["qr_path"] != qr_path:
        delete_image(current["qr_path"])
    return get_public_settings(db)


def change_password(db, user_id, current_password, new_password):
    user = users_store.get_by_id(db, user_id)
    if not user or not check_password_hash(user["password_hash"], current_password or ""):
        raise AppError("Current password is incorrect", 400)
    if not isinstance(new_password, str) or len(new_password) < 6 or len(new_password) > 80:
        raise AppError("New password must be 6 to 80 characters")
    if new_password == current_password:
        raise AppError("Choose a different password")
    with transaction(db):
        users_store.update_password(db, user_id, generate_password_hash(new_password))
