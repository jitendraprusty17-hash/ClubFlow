from app.extensions import db
from app.models import BudgetRequest
from tests.conftest import login_as, logout


def test_full_budget_approval_workflow_with_correction_and_vendor(client, app):
    # 1. Coordinator creates request with 2 items and 2 vendor quotes
    login_as(client, "tech.coordinator@clubflow.demo", "TechCoord@123")
    resp = client.post(
        "/budgets/create",
        data={
            "event_name": "Robotics Expo",
            "description": "Annual robotics showcase",
            "item_name[]": ["Stage", "Kits"],
            "item_amount[]": ["4000", "6000"],
            "vendor_name[]": ["Alpha Audio", "Beta Events"],
            "vendor_amount[]": ["4500", "3800"],
            "vendor_record[]": ["Good", "Best value"],
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Pending Sub-Coordinator" in resp.data
    assert b"10,000.00" in resp.data
    logout(client)

    # 2. Sub-Coordinator attempts return without remarks -> blocked
    login_as(client, "tech.subcoordinator@clubflow.demo", "TechSub@123")
    resp = client.post("/budgets/1/return", data={"remarks": "   "}, follow_redirects=True)
    assert b"provide a reason" in resp.data

    # Sub-Coordinator returns with mandatory remarks
    resp = client.post("/budgets/1/return", data={"remarks": "Clarify kit quantity"}, follow_redirects=True)
    assert b"Correction Required" in resp.data
    logout(client)

    # 3. Coordinator revises & resubmits -> goes back to Pending Sub-Coordinator
    login_as(client, "tech.coordinator@clubflow.demo", "TechCoord@123")
    resp = client.post(
        "/budgets/1/resubmit",
        data={
            "item_id[]": ["1", "2"],
            "item_name[]": ["Stage", "Kits (20 units)"],
            "item_amount[]": ["4000", "5500"],
            "revision_note": "Clarified kit count",
        },
        follow_redirects=True,
    )
    assert b"Pending Sub-Coordinator" in resp.data
    assert b"9,500.00" in resp.data
    logout(client)

    # 4. Sub-Coordinator verifies & forwards to Faculty
    login_as(client, "tech.subcoordinator@clubflow.demo", "TechSub@123")
    resp = client.post("/budgets/1/verify", data={"remarks": "Verified"}, follow_redirects=True)
    assert b"Pending Faculty" in resp.data
    logout(client)

    # 5. Faculty proposes changes without remarks -> blocked; with remarks -> Changes Proposed
    login_as(client, "tech.faculty@clubflow.demo", "TechFaculty@123")
    resp = client.post("/budgets/1/propose-changes", data={"remarks": ""}, follow_redirects=True)
    assert b"Mandatory remarks" in resp.data

    resp = client.post(
        "/budgets/1/propose-changes",
        data={"proposed_2": "5000", "remarks": "Reduce kit spend by 500"},
        follow_redirects=True,
    )
    assert b"Changes Proposed" in resp.data
    logout(client)

    # 6. Coordinator accepts change & resubmits -> MUST go back to Sub-Coordinator first
    login_as(client, "tech.coordinator@clubflow.demo", "TechCoord@123")
    resp = client.post(
        "/budgets/1/resubmit",
        data={
            "item_id[]": ["1", "2"],
            "item_name[]": ["Stage", "Kits (20 units)"],
            "item_amount[]": ["4000", "5000"],
        },
        follow_redirects=True,
    )
    assert b"Pending Sub-Coordinator" in resp.data
    logout(client)

    # 7. Sub-Coordinator re-verifies & forwards
    login_as(client, "tech.subcoordinator@clubflow.demo", "TechSub@123")
    client.post("/budgets/1/verify", data={"remarks": "Re-verified"}, follow_redirects=True)
    logout(client)

    # 8. Faculty cannot approve before selecting a vendor quotation
    login_as(client, "tech.faculty@clubflow.demo", "TechFaculty@123")
    resp = client.post("/budgets/1/approve", data={"remarks": "Attempt early"}, follow_redirects=True)
    assert b"Select a vendor quotation" in resp.data

    # Select lowest vendor quote & approve
    resp = client.post("/budgets/1/select-vendor/2", follow_redirects=True)
    assert b"Beta Events" in resp.data

    resp = client.post("/budgets/1/approve", data={"remarks": "Approved!"}, follow_redirects=True)
    assert b"Approved" in resp.data

    with app.app_context():
        req = db.session.get(BudgetRequest, 1)
        assert req.status == "Approved"
        assert req.total_amount == 9000.0
        assert req.selected_vendor_name == "Beta Events"
        actions = [log.action for log in req.activity_logs]
        assert "Request Created" in actions
        assert "Request Returned for Correction" in actions
        assert "Request Verified" in actions
        assert "Request Forwarded to Faculty" in actions
        assert "Changes Proposed" in actions
        assert "Request Revised" in actions
        assert "Request Resubmitted" in actions
        assert "Vendor Selected" in actions
        assert "Budget Approved" in actions
