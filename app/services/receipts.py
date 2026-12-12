"""Receipt validation, magic-byte signature verification, fingerprinting, and safe storage."""

import hashlib
import os
import uuid
from datetime import date, datetime
from pathlib import Path

from werkzeug.utils import secure_filename

from app.models import Expense

ALLOWED_RECEIPT_TYPES = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

EXTENSION_TO_TYPE = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

MAX_RECEIPT_BYTES = 10 * 1024 * 1024  # 10 MB


def normalize_text(value: str) -> str:
    return " ".join(str(value or "").strip().lower().split())


def parse_iso_date(value: str) -> date | None:
    try:
        return datetime.strptime(str(value or "").strip(), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _matches_signature(expected_type: str, contents: bytes) -> bool:
    if expected_type == "application/pdf":
        return contents.startswith(b"%PDF")
    if expected_type == "image/jpeg":
        return contents.startswith(b"\xff\xd8\xff")
    if expected_type == "image/png":
        return contents.startswith(b"\x89PNG\r\n\x1a\n")
    if expected_type == "image/webp":
        return len(contents) >= 12 and contents[:4] == b"RIFF" and contents[8:12] == b"WEBP"
    return False


def validate_receipt_metadata(
    receipt_number: str,
    vendor_name: str,
    receipt_amount: float | str,
    expense_amount: float | str,
    expense_date: date | None,
) -> tuple[float | None, float | None, str | None]:
    receipt_number = (receipt_number or "").strip()
    vendor_name = (vendor_name or "").strip()
    if len(receipt_number) < 3:
        return None, None, "Receipt number must contain at least 3 characters."
    if len(vendor_name) < 2:
        return None, None, "Enter the vendor name as shown on the receipt."
    if expense_date is None:
        return None, None, "Choose a valid expense date."
    if expense_date > date.today():
        return None, None, "Expense date cannot be in the future."
    try:
        r_amt = float(receipt_amount)
        e_amt = float(expense_amount)
    except (TypeError, ValueError):
        return None, None, "Receipt amount and expense amount must be valid numbers."
    if e_amt <= 0 or r_amt <= 0:
        return None, None, "Amounts must be greater than zero."
    if abs(r_amt - e_amt) > 0.01:
        return None, None, "Receipt amount must match the expense amount."
    return e_amt, r_amt, None


def validate_receipt_file(file_storage) -> tuple[dict | None, str | None]:
    if file_storage is None or not getattr(file_storage, "filename", ""):
        return None, "Upload the original receipt as a PDF, JPG, JPEG, PNG, or WEBP file."

    original_name = secure_filename(file_storage.filename) or "receipt"
    lower_name = original_name.lower()
    content_type = (getattr(file_storage, "mimetype", "") or "").lower()

    extension = next((ext for ext in EXTENSION_TO_TYPE if lower_name.endswith(ext)), "")
    if content_type not in ALLOWED_RECEIPT_TYPES and extension not in EXTENSION_TO_TYPE:
        return None, "Only PDF, JPG, JPEG, PNG, or WEBP receipt files are accepted."

    expected_type = EXTENSION_TO_TYPE.get(extension) or content_type
    contents = file_storage.read()
    file_storage.stream.seek(0)

    if not contents:
        return None, "The uploaded receipt file is empty."
    if len(contents) > MAX_RECEIPT_BYTES:
        return None, "Receipt file must be smaller than 10 MB."
    if not _matches_signature(expected_type, contents):
        return None, "File content does not match a valid PDF, JPG, PNG, or WEBP signature."

    fingerprint = hashlib.sha256(contents).hexdigest()
    safe_ext = extension or ALLOWED_RECEIPT_TYPES.get(expected_type, ".bin")
    return {
        "original_name": original_name,
        "extension": safe_ext,
        "content_type": expected_type,
        "fingerprint": fingerprint,
        "contents": contents,
    }, None


def find_duplicate_receipt(
    fingerprint: str,
    receipt_number: str,
    vendor_name: str,
    receipt_amount: float,
    expense_date: date,
    exclude_expense_id: int | None = None,
) -> Expense | None:
    norm_number = normalize_text(receipt_number)
    norm_vendor = normalize_text(vendor_name)
    query = Expense.query
    if exclude_expense_id is not None:
        query = query.filter(Expense.id != exclude_expense_id)

    for row in query.all():
        if row.receipt_fingerprint == fingerprint:
            return row
        if (
            normalize_text(row.receipt_number) == norm_number
            and normalize_text(row.vendor_name) == norm_vendor
            and abs(float(row.amount or 0) - float(receipt_amount)) <= 0.01
            and row.expense_date == expense_date
        ):
            return row
    return None


def save_receipt_to_disk(upload_folder: str, extension: str, contents: bytes) -> str:
    os.makedirs(upload_folder, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{extension}"
    target_path = Path(upload_folder) / stored_name
    target_path.write_bytes(contents)
    return stored_name
