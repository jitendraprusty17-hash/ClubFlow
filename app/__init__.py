import os
from datetime import date, datetime, timezone

from flask import Flask, jsonify, redirect, render_template, request, url_for
from flask_login import current_user

from app.extensions import db, login_manager
from app.models import User
from app.services.seed import seed_demo_accounts
from config import Config


def _format_currency(value) -> str:
    try:
        return f"₹{float(value or 0):,.2f}"
    except (TypeError, ValueError):
        return "₹0.00"


def _format_datetime(value) -> str:
    if value is None:
        return "—"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%d %b %Y, %I:%M %p UTC")


def _format_date(value) -> str:
    if value is None:
        return "—"
    return value.strftime("%d %b %Y")


def _status_slug(value: str) -> str:
    return "status-" + str(value or "").strip().lower().replace(" ", "-")


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    if not app.config.get("TESTING"):
        os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id: str):
        try:
            user = db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None
        return user if user and user.enabled else None

    from app.auth import auth_bp
    from app.budgets import budgets_bp
    from app.dashboard import dashboard_bp
    from app.expenses import expenses_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(budgets_bp)
    app.register_blueprint(expenses_bp)

    app.jinja_env.filters["currency"] = _format_currency
    app.jinja_env.filters["fmt_dt"] = _format_datetime
    app.jinja_env.filters["fmt_date"] = _format_date
    app.jinja_env.filters["status_slug"] = _status_slug

    @app.context_processor
    def inject_globals():
        return {
            "today_iso": date.today().isoformat(),
            "current_year": date.today().year,
            "demo_login_enabled": app.config.get("DEMO_LOGIN_ENABLED", False),
        }

    @app.route("/")
    def root():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard.overview"))
        return render_template("landing.html")

    @app.errorhandler(413)
    def file_too_large(_err):
        if request.accept_mimetypes.best == "application/json" and not request.accept_mimetypes.accept_html:
            return jsonify({"ok": False, "message": "Receipt file must be smaller than 10 MB."}), 413
        return render_template(
            "errors/error.html",
            code=413,
            title="File too large",
            message="Uploaded receipt files must be 10 MB or smaller.",
        ), 413

    @app.errorhandler(403)
    def forbidden(_err):
        return render_template(
            "errors/error.html",
            code=403,
            title="Access denied",
            message="You do not have permission to view or modify this record.",
        ), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template(
            "errors/error.html",
            code=404,
            title="Page not found",
            message="The requested page or record could not be found.",
        ), 404

    with app.app_context():
        db.create_all()
        if not app.config.get("TESTING"):
            seed_demo_accounts()

    return app
