from urllib.parse import urlparse

from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.auth import auth_bp
from app.extensions import db
from app.models import User, utcnow
from app.services.seed import DEMO_ACCOUNTS


def _is_safe_next(target: str | None) -> bool:
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc and target.startswith("/")


def _reset_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="clubflow-password-reset")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.overview"))

    if request.method == "POST":
        identifier = (request.form.get("identifier") or "").strip().lower()
        password = request.form.get("password") or ""
        remember = request.form.get("remember_me") == "on"

        if not identifier or not password:
            flash("Enter your email or username and password.", "error")
            return render_template("auth/login.html", demo_accounts=DEMO_ACCOUNTS, identifier=identifier), 400

        user = User.query.filter(
            (User.email == identifier) | (User.username == identifier)
        ).first()

        if user is None or not user.enabled or not user.check_password(password):
            if user is not None:
                user.n_password_failures = (user.n_password_failures or 0) + 1
                db.session.commit()
            flash("Invalid credentials or inactive account.", "error")
            return render_template("auth/login.html", demo_accounts=DEMO_ACCOUNTS, identifier=identifier), 401

        user.n_password_failures = 0
        user.last_login = utcnow()
        db.session.commit()

        login_user(user, remember=remember)
        flash(f"Welcome back, {user.name}.", "success")

        next_url = request.args.get("next") or request.form.get("next")
        if _is_safe_next(next_url):
            return redirect(next_url)
        return redirect(url_for("dashboard.overview"))

    return render_template("auth/login.html", demo_accounts=DEMO_ACCOUNTS, identifier="")


@auth_bp.route("/demo-login", methods=["POST"])
def demo_login():
    if not current_app.config.get("DEMO_LOGIN_ENABLED", False):
        flash("Demo login is disabled in this environment.", "warning")
        return redirect(url_for("auth.login"))

    email = (request.form.get("email") or "").strip().lower()
    demo_entry = next((acc for acc in DEMO_ACCOUNTS if acc["email"] == email), None)
    if demo_entry is None:
        flash("Unknown demo account.", "error")
        return redirect(url_for("auth.login"))

    user = User.query.filter_by(email=demo_entry["email"], enabled=True).first()
    if user is None:
        flash("Demo account is not seeded yet. Run python seed_demo.py.", "warning")
        return redirect(url_for("auth.login"))

    user.last_login = utcnow()
    user.n_password_failures = 0
    db.session.commit()
    login_user(user, remember=False)
    flash(f"Signed in as {user.name} ({user.role} · {user.club}).", "success")
    return redirect(url_for("dashboard.overview"))


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been signed out of ClubFlow.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    reset_link = None
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        if not email:
            flash("Enter your registered email address.", "warning")
            return render_template("auth/forgot_password.html", reset_link=None), 400

        user = User.query.filter_by(email=email, enabled=True).first()
        if user is not None:
            token = _reset_serializer().dumps(user.email)
            if current_app.config.get("DEMO_PASSWORD_RESET_INLINE", False):
                reset_link = url_for("auth.reset_password", token=token, _external=False)
        # Keep response neutral when email does not exist, unless inline dev preview is enabled.
        flash("If that email is registered, password reset instructions have been prepared.", "success")

    return render_template("auth/forgot_password.html", reset_link=reset_link)


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token: str):
    try:
        email = _reset_serializer().loads(token, max_age=3600)
    except (BadSignature, SignatureExpired):
        flash("This password reset link is invalid or has expired.", "error")
        return redirect(url_for("auth.forgot_password"))

    user = User.query.filter_by(email=email, enabled=True).first()
    if user is None:
        flash("Account not found.", "error")
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""
        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "warning")
            return render_template("auth/reset_password.html", token=token, email=email), 400
        if password != confirm:
            flash("Passwords do not match.", "warning")
            return render_template("auth/reset_password.html", token=token, email=email), 400

        user.set_password(password)
        user.n_password_failures = 0
        db.session.commit()
        flash("Your password has been updated. Please sign in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", token=token, email=email)


@auth_bp.route("/profile")
@login_required
def profile():
    return render_template("profile/index.html", user=current_user)
