from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


VALID_ROLES = ("Coordinator", "Sub-Coordinator", "Faculty")

REQUEST_STATUSES = (
    "Pending Sub-Coordinator",
    "Pending Faculty",
    "Changes Proposed",
    "Correction Required",
    "Approved",
)

EXPENSE_STATUSES = (
    "Pending Verification",
    "Verified",
    "Correction Required",
)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    username = db.Column(db.String(100), unique=True, nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(50), nullable=False, index=True)
    club = db.Column(db.String(150), nullable=False, index=True)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    signed_up = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    last_login = db.Column(db.DateTime(timezone=True), nullable=True)
    n_password_failures = db.Column(db.Integer, nullable=False, default=0)

    budget_requests = db.relationship(
        "BudgetRequest",
        back_populates="creator",
        foreign_keys="BudgetRequest.created_by",
    )
    expenses_created = db.relationship(
        "Expense",
        back_populates="creator",
        foreign_keys="Expense.created_by",
    )
    expenses_verified = db.relationship(
        "Expense",
        back_populates="verifier",
        foreign_keys="Expense.verified_by",
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def is_active(self) -> bool:
        return bool(self.enabled)

    @property
    def initials(self) -> str:
        parts = [p for p in (self.name or "").split() if p]
        if len(parts) >= 2:
            return (parts[0][0] + parts[-1][0]).upper()
        return (self.name or self.username or "CL")[:2].upper()


class BudgetRequest(db.Model):
    __tablename__ = "budget_requests"

    id = db.Column(db.Integer, primary_key=True)
    event_name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    total_amount = db.Column(db.Float, nullable=False, default=0.0)
    status = db.Column(db.String(64), nullable=False, default="Pending Sub-Coordinator", index=True)
    faculty_remarks = db.Column(db.Text, nullable=False, default="")
    selected_vendor_quotation_id = db.Column(db.Integer, nullable=True)
    selected_vendor_name = db.Column(db.String(200), nullable=False, default="")
    selected_vendor_amount = db.Column(db.Float, nullable=True)
    selected_vendor_record = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    creator = db.relationship("User", back_populates="budget_requests", foreign_keys=[created_by])
    items = db.relationship(
        "BudgetItem",
        back_populates="budget_request",
        cascade="all, delete-orphan",
        order_by="BudgetItem.id",
    )
    vendor_quotations = db.relationship(
        "VendorQuotation",
        back_populates="budget_request",
        cascade="all, delete-orphan",
        order_by="VendorQuotation.quoted_amount",
    )
    expenses = db.relationship(
        "Expense",
        back_populates="budget_request",
        cascade="all, delete-orphan",
        order_by="Expense.created_at.desc()",
    )
    activity_logs = db.relationship(
        "ActivityLog",
        back_populates="budget_request",
        cascade="all, delete-orphan",
        order_by="ActivityLog.timestamp.asc()",
    )

    @property
    def spent_amount(self) -> float:
        """Total of non-returned expenses recorded against this request."""
        return sum(
            float(e.amount or 0)
            for e in self.expenses
            if e.verification_status != "Correction Required"
        )

    @property
    def remaining_budget(self) -> float:
        return max(0.0, float(self.total_amount or 0) - self.spent_amount)

    @property
    def club(self) -> str:
        return self.creator.club if self.creator else ""


class BudgetItem(db.Model):
    __tablename__ = "budget_items"

    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.Integer, db.ForeignKey("budget_requests.id"), nullable=False, index=True)
    item_name = db.Column(db.String(200), nullable=False)
    requested_amount = db.Column(db.Float, nullable=False)
    proposed_amount = db.Column(db.Float, nullable=True)

    budget_request = db.relationship("BudgetRequest", back_populates="items")


class VendorQuotation(db.Model):
    __tablename__ = "vendor_quotations"

    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.Integer, db.ForeignKey("budget_requests.id"), nullable=False, index=True)
    vendor_name = db.Column(db.String(200), nullable=False)
    quoted_amount = db.Column(db.Float, nullable=False)
    vendor_record = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    budget_request = db.relationship("BudgetRequest", back_populates="vendor_quotations")


class Expense(db.Model):
    __tablename__ = "expenses"

    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.Integer, db.ForeignKey("budget_requests.id"), nullable=False, index=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    expense_name = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(100), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    expense_date = db.Column(db.Date, nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    vendor_name = db.Column(db.String(200), nullable=False)
    receipt_number = db.Column(db.String(100), nullable=False, index=True)
    receipt_file_name = db.Column(db.String(255), nullable=False)
    receipt_stored_name = db.Column(db.String(255), nullable=False)
    receipt_content_type = db.Column(db.String(100), nullable=False)
    receipt_fingerprint = db.Column(db.String(64), nullable=False, index=True)
    verification_status = db.Column(
        db.String(64),
        nullable=False,
        default="Pending Verification",
        index=True,
    )
    verification_remarks = db.Column(db.Text, nullable=False, default="")
    verified_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    verified_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    budget_request = db.relationship("BudgetRequest", back_populates="expenses")
    creator = db.relationship("User", back_populates="expenses_created", foreign_keys=[created_by])
    verifier = db.relationship("User", back_populates="expenses_verified", foreign_keys=[verified_by])


class ActivityLog(db.Model):
    __tablename__ = "activity_logs"

    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.Integer, db.ForeignKey("budget_requests.id"), nullable=False, index=True)
    action_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    role = db.Column(db.String(50), nullable=False)
    action = db.Column(db.String(120), nullable=False)
    remarks = db.Column(db.Text, nullable=False, default="")
    timestamp = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    budget_request = db.relationship("BudgetRequest", back_populates="activity_logs")
    actor = db.relationship("User", foreign_keys=[action_by])
