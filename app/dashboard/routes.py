from flask import render_template
from flask_login import current_user, login_required

from app.dashboard import dashboard_bp
from app.services.permissions import get_visible_expenses, get_visible_requests


@dashboard_bp.route("/overview")
@login_required
def overview():
    requests_list = get_visible_requests(current_user)
    expenses_list = get_visible_expenses(current_user)

    stats = {
        "total_requests": len(requests_list),
        "pending_sub": sum(r.status == "Pending Sub-Coordinator" for r in requests_list),
        "pending_faculty": sum(r.status == "Pending Faculty" for r in requests_list),
        "changes_proposed": sum(
            r.status in {"Changes Proposed", "Correction Required"} for r in requests_list
        ),
        "approved": sum(r.status == "Approved" for r in requests_list),
        "total_requested": sum(float(r.total_amount or 0) for r in requests_list),
        "pending_expenses": sum(e.verification_status == "Pending Verification" for e in expenses_list),
        "verified_expenses": sum(e.verification_status == "Verified" for e in expenses_list),
        "returned_expenses": sum(e.verification_status == "Correction Required" for e in expenses_list),
        "expense_count": len(expenses_list),
    }

    role = current_user.role
    if role == "Faculty":
        heading = "Faculty Approval Center"
        summary = "Review verified club budget requests, compare vendor quotations, propose item-level changes, and approve final allocations."
    elif role == "Sub-Coordinator":
        heading = "Verification Queue"
        summary = "Review itemized requests, forward verified submissions to Faculty, return incomplete requests, and audit uploaded receipts."
    else:
        heading = "Budget Requests, Clearly Managed"
        summary = "Create itemized budget requests, revise returned submissions, record expenses with receipts, and track every approval step."

    recent_requests = requests_list[:5]
    return render_template(
        "dashboard/overview.html",
        heading=heading,
        summary=summary,
        stats=stats,
        recent_requests=recent_requests,
        pending_expenses=expenses_list[:4],
    )
