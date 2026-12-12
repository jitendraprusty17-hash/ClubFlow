from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.budgets import budgets_bp
from app.extensions import db
from app.models import BudgetItem, BudgetRequest, VendorQuotation, utcnow
from app.services.audit import log_activity
from app.services.permissions import (
    can_approve_or_propose,
    can_revise_request,
    can_verify_request,
    can_view_request,
    get_visible_requests,
)
from app.services.receipts import normalize_text


def _parse_budget_items_from_form(form) -> tuple[list[dict] | None, str | None]:
    names = form.getlist("item_name[]")
    amounts = form.getlist("item_amount[]")
    ids = form.getlist("item_id[]")

    cleaned = []
    for idx in range(max(len(names), len(amounts))):
        name = (names[idx] if idx < len(names) else "").strip()
        raw_amount = (amounts[idx] if idx < len(amounts) else "").strip()
        item_id = (ids[idx] if idx < len(ids) else "").strip()
        if not name and not raw_amount:
            continue
        if not name:
            return None, "Every budget item needs a category or item name."
        try:
            amount = float(raw_amount)
        except (TypeError, ValueError):
            return None, "Every budget item amount must be a valid number."
        if amount <= 0:
            return None, "Every budget item amount must be greater than zero."
        cleaned.append({"id": item_id, "item_name": name, "requested_amount": round(amount, 2)})

    if not cleaned:
        return None, "Add at least one budget item before submitting."
    return cleaned, None


def _parse_vendor_quotations_from_form(form) -> tuple[list[dict] | None, str | None]:
    names = form.getlist("vendor_name[]")
    amounts = form.getlist("vendor_amount[]")
    records = form.getlist("vendor_record[]")

    cleaned = []
    seen = set()
    for idx in range(max(len(names), len(amounts), len(records))):
        v_name = (names[idx] if idx < len(names) else "").strip()
        raw_amount = (amounts[idx] if idx < len(amounts) else "").strip()
        v_record = (records[idx] if idx < len(records) else "").strip()
        if not v_name and not raw_amount and not v_record:
            continue
        if len(v_name) < 2:
            return None, "Every vendor quotation requires a vendor name."
        try:
            q_amount = float(raw_amount)
        except (TypeError, ValueError):
            return None, "Every vendor quotation amount must be a valid number."
        if q_amount <= 0:
            return None, "Every vendor quotation amount must be greater than zero."
        norm = normalize_text(v_name)
        if norm in seen:
            return None, "Add each vendor quotation only once."
        seen.add(norm)
        cleaned.append(
            {"vendor_name": v_name, "quoted_amount": round(q_amount, 2), "vendor_record": v_record}
        )
    return cleaned, None


@budgets_bp.route("/")
@login_required
def list_requests():
    status_filter = (request.args.get("status") or "").strip()
    requests_list = get_visible_requests(current_user)
    if status_filter:
        requests_list = [r for r in requests_list if r.status == status_filter]
    return render_template(
        "budgets/list.html",
        requests=requests_list,
        status_filter=status_filter,
        open_create_modal=request.args.get("new") == "1",
    )


@budgets_bp.route("/create", methods=["POST"])
@login_required
def create_request():
    if current_user.role != "Coordinator":
        flash("Only a Coordinator can create a budget request.", "warning")
        return redirect(url_for("budgets.list_requests"))

    event_name = (request.form.get("event_name") or "").strip()
    description = (request.form.get("description") or "").strip()
    if not event_name:
        flash("Event name is required.", "warning")
        return redirect(url_for("budgets.list_requests", new="1"))

    items, err = _parse_budget_items_from_form(request.form)
    if err:
        flash(err, "warning")
        return redirect(url_for("budgets.list_requests", new="1"))

    quotations, q_err = _parse_vendor_quotations_from_form(request.form)
    if q_err:
        flash(q_err, "warning")
        return redirect(url_for("budgets.list_requests", new="1"))

    now = utcnow()
    budget_req = BudgetRequest(
        event_name=event_name,
        description=description,
        created_by=current_user.id,
        total_amount=round(sum(i["requested_amount"] for i in items), 2),
        status="Pending Sub-Coordinator",
        faculty_remarks="",
        created_at=now,
        updated_at=now,
    )
    db.session.add(budget_req)
    db.session.flush()

    for item in items:
        db.session.add(
            BudgetItem(
                request_id=budget_req.id,
                item_name=item["item_name"],
                requested_amount=item["requested_amount"],
                proposed_amount=None,
            )
        )

    for q in quotations:
        db.session.add(
            VendorQuotation(
                request_id=budget_req.id,
                vendor_name=q["vendor_name"],
                quoted_amount=q["quoted_amount"],
                vendor_record=q["vendor_record"],
                created_at=now,
            )
        )

    log_activity(
        budget_req,
        current_user,
        "Request Created",
        f"Budget request submitted for Sub-Coordinator verification (Total: ₹{budget_req.total_amount:,.2f}).",
    )
    db.session.commit()
    flash("Budget request submitted and sent to Sub-Coordinator for verification.", "success")
    return redirect(url_for("budgets.detail", request_id=budget_req.id))


@budgets_bp.route("/<int:request_id>")
@login_required
def detail(request_id: int):
    budget_req = db.session.get(BudgetRequest, request_id)
    if budget_req is None:
        abort(404)
    if not can_view_request(current_user, budget_req):
        abort(403)

    lowest_quote = (
        min(q.quoted_amount for q in budget_req.vendor_quotations)
        if budget_req.vendor_quotations
        else None
    )
    requires_vendor = bool(budget_req.vendor_quotations) and not budget_req.selected_vendor_quotation_id

    return render_template(
        "budgets/detail.html",
        req=budget_req,
        lowest_quote=lowest_quote,
        requires_vendor=requires_vendor,
        can_verify=can_verify_request(current_user, budget_req),
        can_faculty_act=can_approve_or_propose(current_user, budget_req),
        can_revise=can_revise_request(current_user, budget_req),
        can_add_expense=(
            current_user.role == "Coordinator"
            and budget_req.created_by == current_user.id
            and budget_req.status == "Approved"
        ),
    )


@budgets_bp.route("/<int:request_id>/verify", methods=["POST"])
@login_required
def verify_request(request_id: int):
    budget_req = db.session.get(BudgetRequest, request_id)
    if budget_req is None:
        abort(404)
    if not can_verify_request(current_user, budget_req):
        abort(403)

    remarks = (request.form.get("remarks") or "").strip()
    budget_req.status = "Pending Faculty"
    budget_req.updated_at = utcnow()
    log_activity(
        budget_req,
        current_user,
        "Request Verified",
        remarks or "Itemized request verified by Sub-Coordinator.",
    )
    log_activity(
        budget_req,
        current_user,
        "Request Forwarded to Faculty",
        "Forwarded to assigned club Faculty for final review and approval.",
    )
    db.session.commit()
    flash("Request verified and forwarded to Faculty.", "success")
    return redirect(url_for("budgets.detail", request_id=budget_req.id))


@budgets_bp.route("/<int:request_id>/return", methods=["POST"])
@login_required
def return_request(request_id: int):
    budget_req = db.session.get(BudgetRequest, request_id)
    if budget_req is None:
        abort(404)
    if not can_verify_request(current_user, budget_req):
        abort(403)

    remarks = (request.form.get("remarks") or "").strip()
    if not remarks:
        flash("Please provide a reason before returning the request for correction.", "warning")
        return redirect(url_for("budgets.detail", request_id=budget_req.id))

    budget_req.status = "Correction Required"
    budget_req.faculty_remarks = remarks
    budget_req.updated_at = utcnow()
    log_activity(budget_req, current_user, "Request Returned for Correction", remarks)
    db.session.commit()
    flash("Request returned to Coordinator for correction.", "success")
    return redirect(url_for("budgets.detail", request_id=budget_req.id))


@budgets_bp.route("/<int:request_id>/select-vendor/<int:quotation_id>", methods=["POST"])
@login_required
def select_vendor(request_id: int, quotation_id: int):
    budget_req = db.session.get(BudgetRequest, request_id)
    if budget_req is None:
        abort(404)
    if not can_approve_or_propose(current_user, budget_req):
        abort(403)

    quotation = db.session.get(VendorQuotation, quotation_id)
    if quotation is None or quotation.request_id != budget_req.id:
        flash("That vendor quotation does not belong to this request.", "warning")
        return redirect(url_for("budgets.detail", request_id=budget_req.id))

    budget_req.selected_vendor_quotation_id = quotation.id
    budget_req.selected_vendor_name = quotation.vendor_name
    budget_req.selected_vendor_amount = quotation.quoted_amount
    budget_req.selected_vendor_record = quotation.vendor_record
    budget_req.updated_at = utcnow()
    log_activity(
        budget_req,
        current_user,
        "Vendor Selected",
        f"{quotation.vendor_name} selected at ₹{quotation.quoted_amount:,.2f}.",
    )
    db.session.commit()
    flash(f"Vendor '{quotation.vendor_name}' selected. You can now approve the budget.", "success")
    return redirect(url_for("budgets.detail", request_id=budget_req.id))


@budgets_bp.route("/<int:request_id>/approve", methods=["POST"])
@login_required
def approve_request(request_id: int):
    budget_req = db.session.get(BudgetRequest, request_id)
    if budget_req is None:
        abort(404)
    if not can_approve_or_propose(current_user, budget_req):
        abort(403)

    if budget_req.vendor_quotations and not budget_req.selected_vendor_quotation_id:
        flash("Select a vendor quotation before approving this budget request.", "warning")
        return redirect(url_for("budgets.detail", request_id=budget_req.id))

    remarks = (request.form.get("remarks") or "").strip()
    budget_req.status = "Approved"
    budget_req.faculty_remarks = remarks
    budget_req.updated_at = utcnow()
    log_activity(
        budget_req,
        current_user,
        "Budget Approved",
        remarks or "Budget request approved by Faculty.",
    )
    db.session.commit()
    flash("Budget request approved and unlocked for expense recording.", "success")
    return redirect(url_for("budgets.detail", request_id=budget_req.id))


@budgets_bp.route("/<int:request_id>/propose-changes", methods=["POST"])
@login_required
def propose_changes(request_id: int):
    budget_req = db.session.get(BudgetRequest, request_id)
    if budget_req is None:
        abort(404)
    if not can_approve_or_propose(current_user, budget_req):
        abort(403)

    remarks = (request.form.get("remarks") or "").strip()
    if not remarks:
        flash("Mandatory remarks are required when proposing budget changes.", "warning")
        return redirect(url_for("budgets.detail", request_id=budget_req.id))

    for item in budget_req.items:
        raw_val = (request.form.get(f"proposed_{item.id}") or "").strip()
        if not raw_val:
            item.proposed_amount = None
            continue
        try:
            proposed = float(raw_val)
        except (TypeError, ValueError):
            flash("Every proposed amount must be a valid number.", "warning")
            return redirect(url_for("budgets.detail", request_id=budget_req.id))
        if proposed <= 0:
            flash("Proposed amounts must be greater than zero.", "warning")
            return redirect(url_for("budgets.detail", request_id=budget_req.id))
        item.proposed_amount = round(proposed, 2)

    budget_req.status = "Changes Proposed"
    budget_req.faculty_remarks = remarks
    budget_req.updated_at = utcnow()
    log_activity(budget_req, current_user, "Changes Proposed", remarks)
    db.session.commit()
    flash("Proposed changes sent back to Coordinator for revision.", "success")
    return redirect(url_for("budgets.detail", request_id=budget_req.id))


@budgets_bp.route("/<int:request_id>/resubmit", methods=["POST"])
@login_required
def resubmit_request(request_id: int):
    budget_req = db.session.get(BudgetRequest, request_id)
    if budget_req is None:
        abort(404)
    if not can_revise_request(current_user, budget_req):
        abort(403)

    items, err = _parse_budget_items_from_form(request.form)
    if err:
        flash(err, "warning")
        return redirect(url_for("budgets.detail", request_id=budget_req.id))

    revision_note = (request.form.get("revision_note") or "").strip()
    existing_by_id = {str(i.id): i for i in budget_req.items}
    kept_ids = set()

    for item in items:
        item_id = item["id"]
        if item_id and item_id in existing_by_id:
            row = existing_by_id[item_id]
            row.item_name = item["item_name"]
            row.requested_amount = item["requested_amount"]
            row.proposed_amount = None
            kept_ids.add(item_id)
        else:
            db.session.add(
                BudgetItem(
                    request_id=budget_req.id,
                    item_name=item["item_name"],
                    requested_amount=item["requested_amount"],
                    proposed_amount=None,
                )
            )

    for item_id, row in existing_by_id.items():
        if item_id not in kept_ids:
            db.session.delete(row)

    budget_req.total_amount = round(sum(i["requested_amount"] for i in items), 2)
    budget_req.status = "Pending Sub-Coordinator"
    budget_req.faculty_remarks = ""
    budget_req.selected_vendor_quotation_id = None
    budget_req.selected_vendor_name = ""
    budget_req.selected_vendor_amount = None
    budget_req.selected_vendor_record = ""
    budget_req.updated_at = utcnow()

    log_activity(
        budget_req,
        current_user,
        "Request Revised",
        revision_note or f"Items updated (New total: ₹{budget_req.total_amount:,.2f}).",
    )
    log_activity(
        budget_req,
        current_user,
        "Request Resubmitted",
        "Resubmitted to Sub-Coordinator for re-verification.",
    )
    db.session.commit()
    flash("Revised request resubmitted for Sub-Coordinator verification.", "success")
    return redirect(url_for("budgets.detail", request_id=budget_req.id))
