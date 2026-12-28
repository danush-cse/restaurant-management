def register_blueprints(app):
    from routes.auth import bp as auth_bp
    from routes.bills import bp as bills_bp
    from routes.menu import bp as menu_bp
    from routes.pages import bp as pages_bp
    from routes.reports import bp as reports_bp
    from routes.settings import bp as settings_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(pages_bp)
    app.register_blueprint(menu_bp)
    app.register_blueprint(bills_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(settings_bp)
