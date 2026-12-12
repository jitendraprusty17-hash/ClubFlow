import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "clubflow-local-dev-secret-change-in-production")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{BASE_DIR / 'instance' / 'clubflow.db'}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = str(BASE_DIR / "app" / "static" / "uploads")
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10 MB hard limit
    REMEMBER_COOKIE_DURATION = timedelta(days=30)
    REMEMBER_COOKIE_HTTPONLY = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    DEMO_LOGIN_ENABLED = os.environ.get("DEMO_LOGIN_ENABLED", "true").lower() in {"1", "true", "yes"}
    DEMO_PASSWORD_RESET_INLINE = os.environ.get("DEMO_PASSWORD_RESET_INLINE", "true").lower() in {"1", "true", "yes"}


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    DEMO_LOGIN_ENABLED = True
    DEMO_PASSWORD_RESET_INLINE = True
