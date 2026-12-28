import csv
import io
from datetime import timedelta

import models.reports as report_store
from services.errors import AppError
from services.timeutil import ist_now, parse_iso_date, parse_utc, range_bounds


def resolve_range(from_value, to_value):
    today = ist_now().date()
    if from_value or to_value:
        start = parse_iso_date(from_value)
        end = parse_iso_date(to_value)
        if not start or not end:
            raise AppError("Enter a valid date range")
    else:
        start = end = today
    if end < start:
        raise AppError("End date is before the start date")
    if (end - start).days > 366:
        raise AppError("Choose a range of one year or less")
    return start, end


def build_report(db, start, end):
    start_iso, end_iso = range_bounds(start, end)
    summary = report_store.sales_summary(db, start_iso, end_iso)
    items = report_store.item_sales(db, start_iso, end_iso)
    return {
        "from": start.isoformat(),
        "to": end.isoformat(),
        "total_sales_paise": summary["total_paise"],
        "cash_paise": summary["cash_paise"],
        "upi_paise": summary["upi_paise"],
        "paid_count": summary["paid_count"],
        "cancelled_count": summary["cancelled_count"],
        "discount_paise": summary["discount_paise"],
        "tax_paise": summary["tax_paise"],
        "items": items,
        "top_items": items[:5],
        "days": report_store.daily_totals(db, start, end),
    }


def dashboard(db):
    today = ist_now().date()
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)
    chart_start = today - timedelta(days=6)
    today_report = build_report(db, today, today)
    week = report_store.sales_summary(db, *range_bounds(week_start, today))
    month = report_store.sales_summary(db, *range_bounds(month_start, today))
    pending = report_store.pending_payments(db)
    return {
        "today_sales_paise": today_report["total_sales_paise"],
        "today_bills": today_report["paid_count"],
        "cash_paise": today_report["cash_paise"],
        "upi_paise": today_report["upi_paise"],
        "pending_paise": pending["pending_paise"],
        "pending_count": pending["pending_count"],
        "top_items": today_report["top_items"],
        "recent": report_store.recent_bills(db),
        "daily": report_store.daily_totals(db, chart_start, today),
        "week_sales_paise": week["total_paise"],
        "month_sales_paise": month["total_paise"],
    }


def _rupees(paise):
    return f"{paise / 100:.2f}"


def _ist_parts(iso_value):
    local = parse_utc(iso_value).astimezone(ist_now().tzinfo)
    return local.strftime("%d-%m-%Y"), local.strftime("%H:%M")


def bills_csv(db, start, end):
    start_iso, end_iso = range_bounds(start, end)
    rows = report_store.paid_bills_for_export(db, start_iso, end_iso)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "Bill Number",
            "Date (IST)",
            "Time (IST)",
            "Customer",
            "Subtotal (INR)",
            "Discount (INR)",
            "GST (INR)",
            "Grand Total (INR)",
            "Payment Method",
            "Payment Status",
        ]
    )
    for row in rows:
        day, clock = _ist_parts(row["paid_at"])
        writer.writerow(
            [
                row["bill_number"],
                day,
                clock,
                row["customer_name"] or "",
                _rupees(row["subtotal_paise"]),
                _rupees(row["discount_paise"]),
                _rupees(row["gst_paise"]),
                _rupees(row["total_paise"]),
                row["method"].upper(),
                row["payment_status"],
            ]
        )
    return buffer.getvalue()


def items_csv(db, start, end):
    start_iso, end_iso = range_bounds(start, end)
    rows = report_store.item_sales(db, start_iso, end_iso)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Item", "Quantity", "Amount (INR)"])
    for row in rows:
        writer.writerow([row["item_name"], row["quantity"], _rupees(row["total_paise"])])
    return buffer.getvalue()
