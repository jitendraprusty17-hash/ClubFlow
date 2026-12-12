"""Role-based and club-scoped authorization helpers."""

from app.models import BudgetRequest, Expense, User

SUB_COORDINATOR_VISIBLE_STATUSES = {
    "Pending Sub-Coordinator",
    "Pending Faculty",
    "Changes Proposed",
    "Correction Required",
    "Approved",
}

FACULTY_VISIBLE_STATUSES = {
    "Pending Faculty",
    "Changes Proposed",
    "Approved",
}


def can_view_request(user: User, budget_request: BudgetRequest) -> bool:
    if not user or not user.is_authenticated or not budget_request:
        return False
    role = user.role
    if role == "Coordinator":
        return budget_request.created_by == user.id
    if role == "Sub-Coordinator":
        return (
            budget_request.creator is not None
            and budget_request.creator.club == user.club
            and budget_request.status in SUB_COORDINATOR_VISIBLE_STATUSES
        )
    if role == "Faculty":
        return (
            budget_request.creator is not None
            and bool(user.club)
            and budget_request.creator.club == user.club
            and budget_request.status in FACULTY_VISIBLE_STATUSES
        )
    return False


def can_view_expense(user: User, expense: Expense) -> bool:
    if not user or not user.is_authenticated or not expense or not expense.budget_request:
        return False
    budget_request = expense.budget_request
    role = user.role
    if role == "Coordinator":
        return budget_request.created_by == user.id
    if role == "Sub-Coordinator":
        return (
            budget_request.creator is not None
            and budget_request.creator.club == user.club
        )
    if role == "Faculty":
        # Fixed from Anvil export: Faculty MUST only see expenses for their assigned club.
        return (
            budget_request.creator is not None
            and bool(user.club)
            and budget_request.creator.club == user.club
        )
    return False


def can_verify_request(user: User, budget_request: BudgetRequest) -> bool:
    return (
        user.role == "Sub-Coordinator"
        and budget_request.status == "Pending Sub-Coordinator"
        and budget_request.created_by != user.id
        and can_view_request(user, budget_request)
    )


def can_approve_or_propose(user: User, budget_request: BudgetRequest) -> bool:
    return (
        user.role == "Faculty"
        and budget_request.status == "Pending Faculty"
        and budget_request.created_by != user.id
        and can_view_request(user, budget_request)
    )


def can_revise_request(user: User, budget_request: BudgetRequest) -> bool:
    return (
        user.role == "Coordinator"
        and budget_request.created_by == user.id
        and budget_request.status in {"Changes Proposed", "Correction Required"}
    )


def can_verify_expense(user: User, expense: Expense) -> bool:
    return (
        user.role == "Sub-Coordinator"
        and expense.verification_status == "Pending Verification"
        and expense.created_by != user.id
        and can_view_expense(user, expense)
    )


def can_revise_expense(user: User, expense: Expense) -> bool:
    return (
        user.role == "Coordinator"
        and expense.created_by == user.id
        and expense.verification_status == "Correction Required"
        and expense.budget_request is not None
        and expense.budget_request.status == "Approved"
    )


def get_visible_requests(user: User) -> list[BudgetRequest]:
    all_requests = (
        BudgetRequest.query.order_by(BudgetRequest.updated_at.desc()).all()
    )
    return [req for req in all_requests if can_view_request(user, req)]


def get_visible_expenses(user: User) -> list[Expense]:
    all_expenses = Expense.query.order_by(Expense.created_at.desc()).all()
    return [exp for exp in all_expenses if can_view_expense(user, exp)]
