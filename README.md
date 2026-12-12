# ClubFlow — Local Flask Application

A modular, locally runnable Flask migration of the Anvil **ClubFlow / ClubLedger** (`Minimal Theme 8.yaml`) college club finance management application.

> **Important Note on Data Migration:** The Anvil YAML export provides the application code, UI forms, styling assets, and database schema only—it does not contain live database rows. No historical Anvil records have been migrated. Local demo accounts are seeded automatically for testing.

## Features

- **Direct-to-Login Entry Flow:** Opens directly to the ClubFlow login screen (the Ravia marketing landing page is excluded).
- **Authentication:**
  - Login with email or username and password (hashed with Werkzeug PBKDF2/scrypt).
  - Show/hide password toggle, Remember Me (30-day HTTP-only cookie), Logout confirmation modal, and Forgot/Reset password flow (inline local-dev reset link when no SMTP server is configured).
  - One-click Demo Login buttons for all 3 roles across 2 isolated clubs (**Tech Innovators Club** and **Cultural Arts Club**).
- **Three Operational Roles (Strict Club Isolation):**
  - **Coordinator:** Creates itemized budget requests (with optional vendor quotations), edits/resubmits returned or revised requests, records expenses against approved budgets, uploads receipts, and edits/resubmits returned receipts.
  - **Sub-Coordinator:** Reviews requests for their assigned club, verifies and forwards to Faculty, returns requests for correction with mandatory reasons, audits uploaded receipts, verifies receipts, or returns incorrect receipts with remarks.
  - **Faculty:** Reviews verified requests for their assigned club, selects a vendor quotation when present, proposes item-level changes with mandatory remarks, approves budgets, and views club expenses and receipts.
  - Self-approval and self-verification are always blocked. No Treasurer role is included.
- **Budget Approval Workflow:**
  - Statuses: `Pending Sub-Coordinator`, `Pending Faculty`, `Changes Proposed`, `Correction Required`, `Approved`.
  - Resubmitted requests always pass through Sub-Coordinator verification again before Faculty approval.
- **Expense & Receipt Validation:**
  - Allowed formats: `PDF`, `JPG`, `JPEG`, `PNG`, `WEBP` (max **10 MB**).
  - Validates **magic-byte file signatures**, not only extensions.
  - Enforces receipt amount == expense amount, no future dates, and remaining approved budget limit.
  - Blocks duplicate receipts using **SHA-256 file fingerprint** and `(receipt_number, vendor_name, amount, expense_date)` metadata.
  - Receipts are stored safely on disk in `app/static/uploads/` with UUID filenames and served only via the authenticated, permission-checked route `/expenses/<id>/receipt`.
- **Immutable Audit Trail:** Every creation, return, verification, forward, vendor selection, proposed change, revision, resubmission, approval, expense upload, and receipt verification/return/resubmission is recorded with actor, role, remarks, and UTC timestamp.

## Project Structure

```
ClubFlow/
├── app/
│   ├── __init__.py          # App factory, blueprints, Jinja filters, error handlers
│   ├── extensions.py        # SQLAlchemy & Flask-Login setup
│   ├── models.py            # users, budget_requests, budget_items, vendor_quotations, expenses, activity_logs
│   ├── auth/                # Login, demo login, logout, forgot/reset password, profile
│   ├── dashboard/           # Role-specific overview dashboard
│   ├── budgets/             # Budget requests CRUD & approval workflow routes
│   ├── expenses/            # Expense recording, receipt upload & verification routes
│   ├── services/            # permissions, audit, receipts, seed
│   ├── templates/           # Jinja2 templates
│   └── static/
│       ├── css/clubflow.css # Light navy-and-blue responsive stylesheet
│       ├── js/clubflow.js   # Vanilla JS (modals, totals, toggles, toasts)
│       └── uploads/         # Local receipt storage (gitignored)
├── instance/                # SQLite database (clubflow.db, gitignored)
├── tests/                   # Automated pytest suite
├── config.py
├── run.py
├── seed_demo.py
├── requirements.txt
├── .env.example
└── README.md
```

## Quick Start

1. Open a terminal inside the `ClubFlow` directory:
   ```powershell
   cd D:\CLUB_LEGION\ClubFlow
   ```
2. *(Optional)* Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   ```
3. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
4. *(Optional)* Copy `.env.example` to `.env` and set a strong `SECRET_KEY`.
5. Run the application:
   ```powershell
   python run.py
   ```
6. Open your browser at:
   ```
   http://127.0.0.1:5000
   ```

The SQLite database (`instance/clubflow.db`) and demo accounts are created automatically on first launch. You can also run `python seed_demo.py` manually at any time.

## Demo Accounts (Local Testing Only)

| Club | Role | Email | Username | Password |
|---|---|---|---|---|
| Tech Innovators Club | Coordinator | `tech.coordinator@clubflow.demo` | `tech_coordinator` | `TechCoord@123` |
| Tech Innovators Club | Sub-Coordinator | `tech.subcoordinator@clubflow.demo` | `tech_subcoordinator` | `TechSub@123` |
| Tech Innovators Club | Faculty | `tech.faculty@clubflow.demo` | `tech_faculty` | `TechFaculty@123` |
| Cultural Arts Club | Coordinator | `arts.coordinator@clubflow.demo` | `arts_coordinator` | `ArtsCoord@123` |
| Cultural Arts Club | Sub-Coordinator | `arts.subcoordinator@clubflow.demo` | `arts_subcoordinator` | `ArtsSub@123` |
| Cultural Arts Club | Faculty | `arts.faculty@clubflow.demo` | `arts_faculty` | `ArtsFaculty@123` |

*Never use demo credentials in production.*

## Running Tests

```powershell
pytest -v
```
