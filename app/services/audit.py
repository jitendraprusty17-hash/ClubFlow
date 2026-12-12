"""Immutable audit trail logger."""

from app.extensions import db
from app.models import ActivityLog, BudgetRequest, User, utcnow


def log_activity(
    budget_request: BudgetRequest,
    actor: User,
    action: str,
    remarks: str = "",
) -> ActivityLog:
    entry = ActivityLog(
        request_id=budget_request.id,
        action_by=actor.id,
        role=actor.role,
        action=action,
        remarks=(remarks or "").strip(),
        timestamp=utcnow(),
    )
    db.session.add(entry)
    return entry
