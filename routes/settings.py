from flask import Blueprint, jsonify, request

from database import get_db
from routes.helpers import form_or_json, json_body, login_required, owner_required
from services.settings_service import change_password, get_public_settings, update_settings

bp = Blueprint("settings", __name__)


@bp.get("/api/settings")
@owner_required
def settings():
    return jsonify({"settings": get_public_settings(get_db())})


@bp.put("/api/settings")
@owner_required
def save_settings():
    saved = update_settings(
        get_db(),
        form_or_json(),
        request.files.get("logo"),
        request.files.get("qr"),
    )
    return jsonify({"settings": saved})


@bp.post("/api/settings/password")
@login_required
def password():
    from flask import g

    data = json_body()
    change_password(get_db(), g.user["id"], data.get("current_password"), data.get("new_password"))
    return jsonify({"ok": True})
