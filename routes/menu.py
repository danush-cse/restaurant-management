from flask import Blueprint, jsonify, request

from database import get_db
from routes.helpers import form_or_json, login_required, owner_required
from services import menu_service

bp = Blueprint("menu", __name__)


@bp.get("/api/categories")
@login_required
def categories():
    return jsonify({"categories": menu_service.list_categories(get_db())})


@bp.post("/api/categories")
@owner_required
def create_category():
    data = form_or_json()
    category = menu_service.create_category(get_db(), data.get("name"))
    return jsonify({"category": category}), 201


@bp.delete("/api/categories/<int:category_id>")
@owner_required
def remove_category(category_id):
    menu_service.delete_category(get_db(), category_id)
    return jsonify({"ok": True})


@bp.get("/api/menu-items")
@login_required
def items():
    available_only = request.args.get("available") == "1"
    return jsonify({"items": menu_service.list_menu(get_db(), available_only)})


@bp.post("/api/menu-items")
@owner_required
def create_item():
    item = menu_service.create_item(get_db(), form_or_json(), request.files.get("image"))
    return jsonify({"item": item}), 201


@bp.put("/api/menu-items/<int:item_id>")
@owner_required
def update_item(item_id):
    item = menu_service.update_item(get_db(), item_id, form_or_json(), request.files.get("image"))
    return jsonify({"item": item})


@bp.delete("/api/menu-items/<int:item_id>")
@owner_required
def remove_item(item_id):
    menu_service.delete_item(get_db(), item_id)
    return jsonify({"ok": True})
