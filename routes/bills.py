from flask import Blueprint, Response, jsonify

from database import get_db
from routes.helpers import json_body, login_required
from services import billing
from services.errors import AppError
from services.qr import qr_png

bp = Blueprint("bills", __name__)


@bp.get("/api/bills")
@login_required
def bills():
    from flask import request

    rows = billing.list_bills(
        get_db(),
        request.args.get("q", ""),
        request.args.get("date", ""),
        request.args.get("method", ""),
        request.args.get("status", ""),
    )
    return jsonify({"bills": rows})


@bp.post("/api/bills")
@login_required
def create_bill():
    bill, created = billing.create_bill(get_db(), g_user_id(), json_body())
    return jsonify({"bill": bill, "created": created}), 201 if created else 200


@bp.get("/api/bills/<int:bill_id>")
@login_required
def bill_detail(bill_id):
    bill = billing.get_bill(get_db(), bill_id)
    if not bill:
        raise AppError("Bill not found", 404)
    return jsonify({"bill": bill})


@bp.post("/api/bills/<int:bill_id>/payments/confirm")
@login_required
def confirm(bill_id):
    bill, already = billing.confirm_payment(get_db(), g_user_id(), bill_id, json_body())
    return jsonify({"bill": bill, "already_confirmed": already})


@bp.post("/api/bills/<int:bill_id>/cancel")
@login_required
def cancel(bill_id):
    from flask import g

    bill = billing.cancel_bill(get_db(), g.user["id"], bill_id, g.user["role"])
    return jsonify({"bill": bill})


@bp.get("/api/bills/<int:bill_id>/qr")
@login_required
def qr(bill_id):
    png = qr_png(get_db(), bill_id)
    return Response(png, mimetype="image/png", headers={"Cache-Control": "no-store"})


def g_user_id():
    from flask import g

    return g.user["id"]
