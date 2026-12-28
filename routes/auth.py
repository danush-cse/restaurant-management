from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database import get_db
from models.users import get_by_username
from routes.helpers import ensure_csrf, json_body
from services.errors import AppError

bp = Blueprint("auth", __name__)


@bp.get("/login")
def login():
    if session.get("user_id"):
        return redirect(url_for("pages.dashboard"))
    ensure_csrf()
    return render_template("login.html", title="Sign in")


@bp.post("/login")
def login_post():
    ensure_csrf()
    data = json_body() if request.is_json else request.form
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    user = get_by_username(get_db(), username)
    if not user or not check_password_hash(user["password_hash"], password):
        raise AppError("Invalid username or password", 401)
    session.clear()
    session["user_id"] = user["id"]
    session.permanent = True
    ensure_csrf()
    return jsonify({"ok": True})


@bp.post("/logout")
def logout():
    session.clear()
    return jsonify({"ok": True})
