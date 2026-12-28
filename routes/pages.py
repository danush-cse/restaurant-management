from flask import Blueprint, redirect, render_template, session, url_for

from routes.helpers import login_required, owner_required

bp = Blueprint("pages", __name__)


def _page(template, title, active):
    return render_template(template, title=title, active=active)


@bp.get("/")
def home():
    if session.get("user_id"):
        return redirect(url_for("pages.dashboard"))
    return redirect(url_for("auth.login"))


@bp.get("/dashboard")
@login_required
def dashboard():
    return _page("dashboard.html", "Dashboard", "dashboard")


@bp.get("/billing")
@login_required
def billing():
    return _page("billing.html", "New bill", "billing")


@bp.get("/menu")
@login_required
def menu():
    return _page("menu.html", "Menu", "menu")


@bp.get("/reports")
@owner_required
def reports():
    return _page("reports.html", "Reports", "reports")


@bp.get("/history")
@login_required
def history():
    return _page("history.html", "Bill history", "history")


@bp.get("/payments")
@login_required
def payments():
    return _page("payments.html", "Payments", "payments")


@bp.get("/settings")
@login_required
def settings():
    return _page("settings.html", "Settings", "settings")
