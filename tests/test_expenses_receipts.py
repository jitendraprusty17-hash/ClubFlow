import io
from datetime import date, timedelta

from tests.conftest import login_as, logout

VALID_PDF = b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\n%%EOF"
VALID_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def _create_approved_request(client, amount="5000"):
    login_as(client, "tech.coordinator@clubflow.demo", "TechCoord@123")
    client.post(
        "/budgets/create",
        data={
            "event_name": "Workshop Event",
            "description": "Budget for expenses test",
            "item_name[]": ["Supplies"],
            "item_amount[]": [amount],
        },
        follow_redirects=True,
    )
    logout(client)

    login_as(client, "tech.subcoordinator@clubflow.demo", "TechSub@123")
    client.post("/budgets/1/verify", data={"remarks": "OK"}, follow_redirects=True)
    logout(client)

    login_as(client, "tech.faculty@clubflow.demo", "TechFaculty@123")
    client.post("/budgets/1/approve", data={"remarks": "Approved"}, follow_redirects=True)
    logout(client)


def test_expense_validations_and_duplicate_blocking(client):
    _create_approved_request(client, "5000")
    login_as(client, "tech.coordinator@clubflow.demo", "TechCoord@123")
    today = date.today().isoformat()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    # Fake PDF signature blocked
    resp = client.post(
        "/expenses/request/1/create",
        data={
            "expense_name": "Paper",
            "category": "Supplies",
            "amount": "1000",
            "expense_date": today,
            "vendor_name": "Campus Store",
            "receipt_number": "INV-001",
            "receipt_amount": "1000",
            "receipt_file": (io.BytesIO(b"not a real pdf"), "fake.pdf"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"signature" in resp.data

    # Mismatched amount blocked
    resp = client.post(
        "/expenses/request/1/create",
        data={
            "expense_name": "Paper",
            "category": "Supplies",
            "amount": "1000",
            "expense_date": today,
            "vendor_name": "Campus Store",
            "receipt_number": "INV-001",
            "receipt_amount": "900",
            "receipt_file": (io.BytesIO(VALID_PDF), "r1.pdf"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"must match" in resp.data

    # Future date blocked
    resp = client.post(
        "/expenses/request/1/create",
        data={
            "expense_name": "Paper",
            "category": "Supplies",
            "amount": "1000",
            "expense_date": tomorrow,
            "vendor_name": "Campus Store",
            "receipt_number": "INV-001",
            "receipt_amount": "1000",
            "receipt_file": (io.BytesIO(VALID_PDF), "r1.pdf"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"future" in resp.data

    # Exceeds remaining budget blocked
    resp = client.post(
        "/expenses/request/1/create",
        data={
            "expense_name": "Too Expensive",
            "category": "Supplies",
            "amount": "6000",
            "expense_date": today,
            "vendor_name": "Campus Store",
            "receipt_number": "INV-002",
            "receipt_amount": "6000",
            "receipt_file": (io.BytesIO(VALID_PDF), "r2.pdf"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"exceeds the remaining approved budget" in resp.data

    # Valid upload succeeds
    resp = client.post(
        "/expenses/request/1/create",
        data={
            "expense_name": "Notebooks",
            "category": "Supplies",
            "amount": "1200",
            "expense_date": today,
            "vendor_name": "Campus Store",
            "receipt_number": "INV-100",
            "receipt_amount": "1200",
            "receipt_file": (io.BytesIO(VALID_PDF), "receipt100.pdf"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"Pending Verification" in resp.data

    # Duplicate receipt file fingerprint blocked
    resp = client.post(
        "/expenses/request/1/create",
        data={
            "expense_name": "Duplicate Attempt",
            "category": "Supplies",
            "amount": "1200",
            "expense_date": today,
            "vendor_name": "Other Store",
            "receipt_number": "INV-999",
            "receipt_amount": "1200",
            "receipt_file": (io.BytesIO(VALID_PDF), "copy.pdf"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"Duplicate receipt blocked" in resp.data


def test_receipt_return_resubmit_verify_and_club_isolation(client):
    _create_approved_request(client, "5000")
    today = date.today().isoformat()

    login_as(client, "tech.coordinator@clubflow.demo", "TechCoord@123")
    client.post(
        "/expenses/request/1/create",
        data={
            "expense_name": "Banners",
            "category": "Printing",
            "amount": "1500",
            "expense_date": today,
            "vendor_name": "Print Hub",
            "receipt_number": "PR-2026-1",
            "receipt_amount": "1500",
            "receipt_file": (io.BytesIO(VALID_PNG), "banner.png"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    logout(client)

    # Arts Faculty MUST NOT be able to download Tech's receipt
    login_as(client, "arts.faculty@clubflow.demo", "ArtsFaculty@123")
    assert client.get("/expenses/1/receipt").status_code == 403
    logout(client)

    # Tech Sub-Coordinator returns receipt for correction
    login_as(client, "tech.subcoordinator@clubflow.demo", "TechSub@123")
    resp = client.post(
        "/expenses/1/return",
        data={"remarks": "Receipt scan is blurry", "next": "expenses"},
        follow_redirects=True,
    )
    assert b"Correction Required" in resp.data
    logout(client)

    # Tech Coordinator edits and resubmits with updated file
    login_as(client, "tech.coordinator@clubflow.demo", "TechCoord@123")
    resp = client.post(
        "/expenses/1/resubmit",
        data={
            "expense_name": "Banners (Updated)",
            "category": "Printing",
            "amount": "1400",
            "expense_date": today,
            "vendor_name": "Print Hub",
            "receipt_number": "PR-2026-1",
            "receipt_amount": "1400",
            "receipt_file": (io.BytesIO(VALID_PDF), "banner_clear.pdf"),
            "next": "expenses",
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"Pending Verification" in resp.data
    assert b"Banners (Updated)" in resp.data
    logout(client)

    # Tech Sub-Coordinator verifies receipt
    login_as(client, "tech.subcoordinator@clubflow.demo", "TechSub@123")
    resp = client.post(
        "/expenses/1/verify",
        data={"remarks": "Clear PDF verified", "next": "expenses"},
        follow_redirects=True,
    )
    assert b"Verified" in resp.data
    logout(client)

    # Tech Faculty can view the receipt
    login_as(client, "tech.faculty@clubflow.demo", "TechFaculty@123")
    assert client.get("/expenses/1/receipt").status_code == 200
