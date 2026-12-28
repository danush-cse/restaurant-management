import os

from flask import Flask, g, jsonify, render_template, request, session

from config import get_config
from database import close_db, get_db, init_db
from routes import register_blueprints
from routes.helpers import ensure_csrf
from models.users import get_by_id
from services.errors import AppError
from services.settings_service import present_settings


def create_app():
    app = Flask(__name__)
    app.config.from_mapping(get_config())

    with app.app_context():
        init_db()
        close_db()

    app.teardown_appcontext(close_db)
    register_blueprints(app)

    @app.before_request
    def protect():
        if request.endpoint == "static":
            return None
        ensure_csrf()
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            token = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token")
            if not token or token != session.get("csrf_token"):
                return jsonify({"error": "Invalid CSRF token"}), 400
        return None

    @app.context_processor
    def inject_globals():
        restaurant = {}
        user = getattr(g, "user", None)
        try:
            db = get_db()
            row = db.execute("SELECT * FROM restaurant_settings WHERE id = 1").fetchone()
            if row:
                restaurant = present_settings(dict(row))
            if user is None and session.get("user_id"):
                user = get_by_id(db, session["user_id"])
        except Exception:
            restaurant = restaurant or {}
        return {
            "csrf_token": session.get("csrf_token", ""),
            "restaurant": restaurant,
            "current_user": user,
        }

    @app.errorhandler(AppError)
    def handle_app_error(err):
        return jsonify({"error": err.message}), err.status

    @app.errorhandler(413)
    def too_large(_err):
        return jsonify({"error": "Image must be smaller than 2 MB"}), 413

    @app.errorhandler(404)
    def not_found(_err):
        if request.path.startswith("/api"):
            return jsonify({"error": "Not found"}), 404
        return render_template("404.html", title="Not found", active=""), 404

    @app.errorhandler(500)
    def server_error(_err):
        return jsonify({"error": "Something went wrong"}), 500

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
