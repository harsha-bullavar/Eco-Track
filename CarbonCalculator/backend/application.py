import os

import click
from flask import Flask, jsonify, request
from flask_wtf.csrf import CSRFError
from werkzeug.exceptions import HTTPException

from config import BaseConfig, CONFIGURATIONS
from extensions import csrf, db, limiter, migrate
from routes.auth import auth_bp
from routes.activities import activities_bp
from routes.calculator import calculator_bp
from routes.chatbot import chatbot_bp
from routes.dashboard import dashboard_bp
from routes.pages import pages_bp
from routes.profile import profile_bp


def create_app(config_object=None):
    frontend_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "frontend")
    )
    app = Flask(
        __name__,
        static_folder=frontend_path,
        template_folder=frontend_path,
    )
    app.config.from_object(BaseConfig)
    use_environment_config = config_object is None
    if use_environment_config:
        config_name = os.environ.get("FLASK_CONFIG")
        if not config_name:
            raise RuntimeError(
                "Set FLASK_CONFIG explicitly to development, testing, or production."
            )
        config_name = config_name.lower()
        config_object = CONFIGURATIONS.get(config_name)
        if config_object is None:
            raise RuntimeError("FLASK_CONFIG must be development, testing, or production.")

    if isinstance(config_object, dict):
        app.config.from_mapping(config_object)
    else:
        app.config.from_object(config_object)

    if use_environment_config:
        app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY")
        database_uri = os.environ.get("DATABASE_URL")
        if database_uri:
            app.config["SQLALCHEMY_DATABASE_URI"] = database_uri
        rate_limit_storage = os.environ.get("RATELIMIT_STORAGE_URI")
        if rate_limit_storage:
            app.config["RATELIMIT_STORAGE_URI"] = rate_limit_storage

    secret_key = app.config.get("SECRET_KEY")
    if not isinstance(secret_key, str) or not secret_key or secret_key.startswith("replace_"):
        raise RuntimeError(
            "Set FLASK_SECRET_KEY to a unique secret before starting the application."
        )
    if (
        app.config["ENVIRONMENT"] != "testing"
        and len(secret_key) < 32
    ):
        raise RuntimeError("FLASK_SECRET_KEY must be at least 32 characters.")
    if app.config["ENVIRONMENT"] == "production":
        storage_uri = app.config.get("RATELIMIT_STORAGE_URI")
        if not storage_uri or storage_uri.startswith("memory://"):
            raise RuntimeError(
                "Production requires shared RATELIMIT_STORAGE_URI storage, such as Redis."
            )

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    limiter.init_app(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(calculator_bp)
    app.register_blueprint(activities_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(chatbot_bp)
    app.register_blueprint(pages_bp)

    @app.after_request
    def set_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy",
            "strict-origin-when-cross-origin",
        )
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )
        if request.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; base-uri 'self'; object-src 'none'; "
            "frame-ancestors 'none'; form-action 'self'; "
            "script-src 'self' 'unsafe-inline' https://maps.googleapis.com "
            "https://maps.gstatic.com https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com "
            "https://fonts.googleapis.com; "
            "font-src 'self' data: https://cdnjs.cloudflare.com "
            "https://fonts.gstatic.com; "
            "img-src 'self' data: blob: https:; "
            "connect-src 'self' https://*.googleapis.com https://*.gstatic.com; "
            "frame-src 'self' https://www.google.com https://maps.google.com",
        )
        if app.config["ENVIRONMENT"] == "production":
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        return response

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        return jsonify({
            "success": False,
            "message": "CSRF token missing or invalid.",
        }), 400

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        if request.path.startswith("/api/"):
            message = (
                "Too many requests. Please try again later."
                if error.code == 429
                else "Invalid request."
            )
            return jsonify({"success": False, "message": message}), error.code
        return error

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        app.logger.exception("Unhandled application error")
        if request.path.startswith("/api/"):
            return jsonify({
                "success": False,
                "message": "An internal error occurred.",
            }), 500
        return "An internal error occurred.", 500

    @app.cli.command("init-db")
    def init_db_command():
        """Create any missing database tables without dropping existing data."""
        with app.app_context():
            db.create_all()
        click.echo("Database tables are initialized.")

    return app
