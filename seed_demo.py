"""Standalone script to initialize the SQLite database and seed demo accounts."""

from app import create_app
from app.extensions import db
from app.services.seed import DEMO_ACCOUNTS, seed_demo_accounts

app = create_app()

with app.app_context():
    db.create_all()
    seed_demo_accounts()
    print("Database initialized and demo accounts verified:")
    for acc in DEMO_ACCOUNTS:
        print(f"  - {acc['role']:16s} | {acc['club']:22s} | {acc['email']} (user: {acc['username']})")
