import secrets
from functools import wraps

from flask import g, jsonify, redirect, request, session, url_for

from database import get_db
from models.users import get_by_id
from services.errors import AppError


def ensure_csrf():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)


def _load_user():
    user_id = session.get("user_id")
    user = get_by_id(get_db(), user_id) if user_id else None
    if not user:
        session.clear()
        return None
    g.user = user
    return user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not _load_user():
            if request.path.startswith("/api"):
                return jsonify({"error": "Please sign in"}), 401
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped


def owner_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = _load_user()
        if not user:
            if request.path.startswith("/api"):
                return jsonify({"error": "Please sign in"}), 401
            return redirect(url_for("auth.login"))
        if user["role"] != "owner":
            if request.path.startswith("/api"):
                return jsonify({"error": "Only the restaurant admin can do that"}), 403
            return redirect(url_for("pages.dashboard"))
        return view(*args, **kwargs)

    return wrapped


def json_body():
    data = request.get_json(silent=True)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise AppError("Invalid JSON body")
    return data


def form_or_json():
    if request.is_json:
        return json_body()
    return request.form
