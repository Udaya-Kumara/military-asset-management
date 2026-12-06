import os

from flask import Flask, g, jsonify, redirect, request, send_from_directory
from flask_jwt_extended import JWTManager
from werkzeug.exceptions import HTTPException

from config import Config
from extensions import db, migrate
from utils.helpers import ApiError

HERE = os.path.dirname(os.path.abspath(__file__))


def upgrade_schema():
    """Add columns introduced after a database was first created (no data loss)."""
    from sqlalchemy import inspect, text as sql_text
    inspector = inspect(db.engine)
    for table in ("purchases", "transfers", "assignments", "expenditures"):
        have = {c["name"] for c in inspector.get_columns(table)}
        if "voided" not in have:
            db.session.execute(sql_text("ALTER TABLE %s ADD COLUMN voided BOOLEAN NOT NULL DEFAULT 0" % table))
        if "void_reason" not in have:
            db.session.execute(sql_text("ALTER TABLE %s ADD COLUMN void_reason VARCHAR(255)" % table))
    if "email" not in {c["name"] for c in inspector.get_columns("users")}:
        db.session.execute(sql_text("ALTER TABLE users ADD COLUMN email VARCHAR(150)"))
    db.session.commit()


def create_app(overrides=None):
    app = Flask(__name__, static_folder=None)
    if os.environ.get("BEHIND_PROXY") == "1":  # trust X-Forwarded-* from nginx
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.config.from_object(Config)
    if overrides:
        app.config.update(overrides)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt = JWTManager(app)

    # Import models so db.create_all() sees every table.
    from models import api_log, asset, assignment, base, expenditure, purchase, transfer, user  # noqa: F401
    from routes.admin import admin_bp
    from routes.assignment import assignment_bp
    from routes.asset import asset_bp
    from routes.auth import auth_bp
    from routes.base import base_bp
    from routes.dashboard import dashboard_bp
    from routes.expenditure import expenditure_bp
    from routes.purchase import purchase_bp
    from routes.transfer import transfer_bp
    from routes.void import void_bp
    from routes.reset import reset_bp

    for bp in (auth_bp, admin_bp, base_bp, asset_bp, purchase_bp, transfer_bp,
               assignment_bp, expenditure_bp, dashboard_bp, void_bp, reset_bp):
        app.register_blueprint(bp, url_prefix="/api")

    @app.errorhandler(ApiError)
    def api_error(err):
        db.session.rollback()
        return jsonify({"message": err.message}), err.status

    @app.errorhandler(HTTPException)
    def http_error(err):
        return jsonify({"message": err.description}), err.code

    @app.errorhandler(Exception)
    def unexpected(err):
        db.session.rollback()
        app.logger.exception(err)
        return jsonify({"message": "Something went wrong on the server."}), 500

    # Flask-JWT-Extended error callbacks -> consistent JSON.
    for hook in ("unauthorized_loader", "invalid_token_loader"):
        getattr(jwt, hook)(lambda reason: (jsonify({"message": "Sign in to continue."}), 401))
    jwt.expired_token_loader(lambda h, p: (jsonify({"message": "Your session expired. Sign in again."}), 401))

    if os.environ.get("FORCE_HTTPS") == "1":
        @app.before_request
        def https_only():
            if not request.is_secure:
                return redirect(request.url.replace("http://", "https://", 1), 301)

    @app.after_request
    def add_headers(resp):
        info = getattr(g, "page_info", None)
        if info:
            resp.headers["X-Total-Count"], resp.headers["X-Page"], resp.headers["X-Per-Page"] = map(str, info)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        resp.headers["Content-Security-Policy"] = ("default-src 'self'; style-src 'self' 'unsafe-inline'; "
                                                   "script-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        if request.is_secure:
            resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return resp

    @app.route("/")
    def index():
        return send_from_directory(os.path.join(HERE, "static"), "index.html")

    with app.app_context():
        # With USE_MIGRATIONS=1 the schema is managed by `flask db upgrade` instead.
        if os.environ.get("USE_MIGRATIONS") != "1":
            db.create_all()
            upgrade_schema()
    return app


if __name__ == "__main__":
    create_app().run(debug=os.environ.get("FLASK_DEBUG") == "1")
