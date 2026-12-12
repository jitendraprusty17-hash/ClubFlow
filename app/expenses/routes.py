import os
from pathlib import Path

from flask import (
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import current_user, login_required

from app.expenses import expenses_bp
from app.extensions import db
from app.models import BudgetRequest, Expense, utcnow
from app.services.audit import log_activity
from app.services.permissions import (
    can_revise_expense,
    can_verify_expense,
    can_view_expense,
    can_view_request,
    get_visible_expenses,
)
from app.services.receipts import (
    find_duplicate_receipt,
    parse_iso_date,
    save_receipt_to_disk,
    validate_receipt_file,
    validate_receipt_metadata,
)


@expenses_bp.route("/")
@login_required
def list_expenses():
    status_filter = (request.args.get("status") or "").strip()
    expenses_list = get_visible_expenses(current_user)
    if status_filter:
        expenses_list = [e for e in expenses_list if e.verification_status == status_filter]
    return render_template(
        "expenses/list.html",
        expenses=expenses_list,
        status_filter=status_filter,
        can_verify_map={e.id: can_verify_expense(current_user, e) for e in expenses_list},
        can_revise_map={e.id: can_revise_expense(current_user, e) for e in expenses_list},
    )


@expenses_bp.route("/request/<int:request_id>/create", methods=["POST"])
@login_required
def create_expense(request_id: int):
    budget_req = db.session.get(BudgetRequest, request_id)
    if budget_req is None:
        abort(404)
    if (
        current_user.role != "Coordinator"
        or budget_req.created_by != current_user.id
        or not can_view_request(current_user, budget_req)
    ):
        abort(403)
    if budget_req.status != "Approved":
        flash("Expenses can only be recorded against an approved budget request.", "warning")
        return redirect(url_for("budgets.detail", request_id=budget_req.id))

    expense_name = (request.form.get("expense_name") or "").strip()
    category = (request.form.get("category") or "").strip()
    description = (request.form.get("description") or "").strip()
    vendor_name = (request.form.get("vendor_name") or "").strip()
    receipt_number = (request.form.get("receipt_number") or "").strip()
    expense_date = parse_iso_date(request.form.get("expense_date") or "")

    if not expense_name:
        flash("Expense name is required.", "warning")
        return redirect(url_for("budgets.detail", request_id=budget_req.id))
    if not category:
        flash("Expense category is required.", "warning")
        return redirect(url_for("budgets.detail", request_id=budget_req.id))

    amount, receipt_amount, meta_err = validate_receipt_metadata(
        receipt_number,
        vendor_name,
        request.form.get("receipt_amount") or "",
        request.form.get("amount") or "",
        expense_date,
    )
    if meta_err:
        flash(meta_err, "warning")
        return redirect(url_for("budgets.detail", request_id=budget_req.id))

    if amount > budget_req.remaining_budget + 0.01:
        flash(
            f"Expense (₹{amount:,.2f}) exceeds the remaining approved budget (₹{budget_req.remaining_budget:,.2f}).",
            "warning",
        )
        return redirect(url_for("budgets.detail", request_id=budget_req.id))

    file_info, file_err = validate_receipt_file(request.files.get("receipt_file"))
    if file_err:
        flash(file_err, "warning")
        return redirect(url_for("budgets.detail", request_id=budget_req.id))

    duplicate = find_duplicate_receipt(
        file_info["fingerprint"],
        receipt_number,
        vendor_name,
        receipt_amount,
        expense_date,
    )
    if duplicate is not None:
        flash(
            "Duplicate receipt blocked. This file fingerprint, receipt number, vendor, amount, or date already exists.",
            "error",
        )
        return redirect(url_for("budgets.detail", request_id=budget_req.id))

    stored_name = save_receipt_to_disk(
        current_app.config["UPLOAD_FOLDER"],
        file_info["extension"],
        file_info["contents"],
    )

    expense = Expense(
        request_id=budget_req.id,
        created_by=current_user.id,
        expense_name=expense_name,
        category=category,
        amount=round(amount, 2),
        expense_date=expense_date,
        description=description,
        vendor_name=vendor_name,
        receipt_number=receipt_number,
        receipt_file_name=file_info["original_name"],
        receipt_stored_name=stored_name,
        receipt_content_type=file_info["content_type"],
        receipt_fingerprint=file_info["fingerprint"],
        verification_status="Pending Verification",
        verification_remarks="",
        created_at=utcnow(),
    )
    db.session.add(expense)
    budget_req.updated_at = utcnow()
    log_activity(
        budget_req,
        current_user,
        "Expense Recorded",
        f"{expense_name} (₹{amount:,.2f}) · Receipt {receipt_number} uploaded for verification.",
    )
    db.session.commit()
    flash("Expense and receipt uploaded. Status set to Pending Verification.", "success")
    return redirect(url_for("budgets.detail", request_id=budget_req.id))


@expenses_bp.route("/<int:expense_id>/verify", methods=["POST"])
@login_required
def verify_expense(expense_id: int):
    expense = db.session.get(Expense, expense_id)
    if expense is None:
        abort(404)
    if not can_verify_expense(current_user, expense):
        abort(403)

    remarks = (request.form.get("remarks") or "").strip()
    now = utcnow()
    expense.verification_status = "Verified"
    expense.verification_remarks = remarks
    expense.verified_by = current_user.id
    expense.verified_at = now
    log_activity(
        expense.budget_request,
        current_user,
        "Receipt Verified",
        remarks or f"Receipt {expense.receipt_number} verified by Sub-Coordinator.",
    )
    db.session.commit()
    flash("Receipt verified and logged in the audit trail.", "success")
    next_page = request.form.get("next") or "expenses"
    if next_page == "detail":
        return redirect(url_for("budgets.detail", request_id=expense.request_id))
    return redirect(url_for("expenses.list_expenses"))


@expenses_bp.route("/<int:expense_id>/return", methods=["POST"])
@login_required
def return_expense(expense_id: int):
    expense = db.session.get(Expense, expense_id)
    if expense is None:
        abort(404)
    if not can_verify_expense(current_user, expense):
        abort(403)

    remarks = (request.form.get("remarks") or "").strip()
    if not remarks:
        flash("Please enter a mandatory reason before returning a receipt.", "warning")
        return redirect(url_for("expenses.list_expenses"))

    expense.verification_status = "Correction Required"
    expense.verification_remarks = remarks
    expense.verified_by = current_user.id
    expense.verified_at = utcnow()
    log_activity(
        expense.budget_request,
        current_user,
        "Receipt Returned for Correction",
        f"Receipt {expense.receipt_number}: {remarks}",
    )
    db.session.commit()
    flash("Receipt returned to Coordinator for correction.", "success")
    next_page = request.form.get("next") or "expenses"
    if next_page == "detail":
        return redirect(url_for("budgets.detail", request_id=expense.request_id))
    return redirect(url_for("expenses.list_expenses"))


@expenses_bp.route("/<int:expense_id>/resubmit", methods=["POST"])
@login_required
def resubmit_expense(expense_id: int):
    expense = db.session.get(Expense, expense_id)
    if expense is None:
        abort(404)
    if not can_revise_expense(current_user, expense):
        abort(403)

    budget_req = expense.budget_request
    expense_name = (request.form.get("expense_name") or "").strip()
    category = (request.form.get("category") or "").strip()
    description = (request.form.get("description") or "").strip()
    vendor_name = (request.form.get("vendor_name") or "").strip()
    receipt_number = (request.form.get("receipt_number") or "").strip()
    expense_date = parse_iso_date(request.form.get("expense_date") or "")

    if not expense_name or not category:
        flash("Expense name and category are required.", "warning")
        return redirect(url_for("expenses.list_expenses"))

    amount, receipt_amount, meta_err = validate_receipt_metadata(
        receipt_number,
        vendor_name,
        request.form.get("receipt_amount") or "",
        request.form.get("amount") or "",
        expense_date,
    )
    if meta_err:
        flash(meta_err, "warning")
        return redirect(url_for("expenses.list_expenses"))

    # Note: this expense is currently 'Correction Required', so it is excluded from spent_amount.
    if amount > budget_req.remaining_budget + 0.01:
        flash(
            f"Updated expense (₹{amount:,.2f}) exceeds remaining approved budget (₹{budget_req.remaining_budget:,.2f}).",
            "warning",
        )
        return redirect(url_for("expenses.list_expenses"))

    uploaded_file = request.files.get("receipt_file")
    new_file_info = None
    if uploaded_file and uploaded_file.filename:
        new_file_info, file_err = validate_receipt_file(uploaded_file)
        if file_err:
            flash(file_err, "warning")
            return redirect(url_for("expenses.list_expenses"))

    fingerprint = new_file_info["fingerprint"] if new_file_info else expense.receipt_fingerprint
    duplicate = find_duplicate_receipt(
        fingerprint,
        receipt_number,
        vendor_name,
        receipt_amount,
        expense_date,
        exclude_expense_id=expense.id,
    )
    if duplicate is not None:
        flash("Duplicate receipt blocked. That receipt already exists on another expense.", "error")
        return redirect(url_for("expenses.list_expenses"))

    if new_file_info:
        stored_name = save_receipt_to_disk(
            current_app.config["UPLOAD_FOLDER"],
            new_file_info["extension"],
            new_file_info["contents"],
        )
        expense.receipt_file_name = new_file_info["original_name"]
        expense.receipt_stored_name = stored_name
        expense.receipt_content_type = new_file_info["content_type"]
        expense.receipt_fingerprint = new_file_info["fingerprint"]

    expense.expense_name = expense_name
    expense.category = category
    expense.amount = round(amount, 2)
    expense.expense_date = expense_date
    expense.description = description
    expense.vendor_name = vendor_name
    expense.receipt_number = receipt_number
    expense.verification_status = "Pending Verification"
    expense.verification_remarks = ""
    expense.verified_by = None
    expense.verified_at = None
    budget_req.updated_at = utcnow()

    log_activity(
        budget_req,
        current_user,
        "Expense Corrected & Resubmitted",
        f"{expense_name} (₹{amount:,.2f}) · Receipt {receipt_number} resubmitted for verification.",
    )
    db.session.commit()
    flash("Expense corrected and resubmitted for Sub-Coordinator verification.", "success")
    next_page = request.form.get("next") or "expenses"
    if next_page == "detail":
        return redirect(url_for("budgets.detail", request_id=expense.request_id))
    return redirect(url_for("expenses.list_expenses"))


@expenses_bp.route("/<int:expense_id>/receipt")
@login_required
def download_receipt(expense_id: int):
    expense = db.session.get(Expense, expense_id)
    if expense is None:
        abort(404)
    if not can_view_expense(current_user, expense):
        abort(403)

    upload_dir = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    file_path = (upload_dir / expense.receipt_stored_name).resolve()
    if not str(file_path).startswith(str(upload_dir)) or not os.path.isfile(file_path):
        abort(404)

    return send_from_directory(
        directory=str(upload_dir),
        path=expense.receipt_stored_name,
        mimetype=expense.receipt_content_type,
        as_attachment=False,
        download_name=expense.receipt_file_name,
    )
