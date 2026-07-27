"""
utils/validation.py
====================
Pure input-validation helpers shared across services and handlers.
Every function returns (is_valid, error_message_or_None) so callers can
show a specific, friendly error to the user instead of a stack trace.
"""

from __future__ import annotations

import re
from typing import Optional

_UID_RE = re.compile(r"^\d{6,15}$")
_PHONE_RE = re.compile(r"^\+?[0-9\-\s]{6,20}$")
_INSTAGRAM_RE = re.compile(r"^@?[A-Za-z0-9._]{1,30}$")

ValidationResult = tuple[bool, Optional[str]]


def validate_uid(uid: str) -> ValidationResult:
    """Free Fire UIDs are purely numeric, typically 8-12 digits."""
    if not uid or not _UID_RE.match(uid.strip()):
        return False, "UID must be numeric (6-15 digits), e.g. 123456789."
    return True, None


def validate_ign(ign: str) -> ValidationResult:
    ign = ign.strip()
    if not (1 <= len(ign) <= 100):
        return False, "IGN must be between 1 and 100 characters."
    return True, None


def validate_phone(phone: str) -> ValidationResult:
    if not phone:
        return True, None  # optional field
    if not _PHONE_RE.match(phone.strip()):
        return False, "Phone number format looks invalid."
    return True, None


def validate_instagram(handle: str) -> ValidationResult:
    if not handle:
        return True, None  # optional field
    if not _INSTAGRAM_RE.match(handle.strip()):
        return False, "Instagram handle looks invalid."
    return True, None


def validate_glory_amount(raw: str) -> tuple[bool, Optional[str], Optional[int]]:
    """Glory amounts must be non-zero integers between -100000 and 100000."""
    try:
        amount = int(raw.strip())
    except (ValueError, AttributeError):
        return False, "Glory amount must be a whole number, e.g. 50 or -20.", None
    if amount == 0:
        return False, "Glory amount cannot be zero.", None
    if abs(amount) > 100_000:
        return False, "Glory amount is unreasonably large.", None
    return True, None, amount


def validate_status(status: str) -> ValidationResult:
    if status not in ("active", "inactive", "kicked", "left"):
        return False, "Status must be one of: active, inactive, kicked, left."
    return True, None


def validate_attendance_status(status: str) -> ValidationResult:
    if status not in ("present", "absent", "late", "excused"):
        return False, "Attendance status must be one of: present, absent, late, excused."
    return True, None


def sanitize_text(text: str, max_length: int = 500) -> str:
    """Strip whitespace and hard-cap length to keep DB fields sane."""
    return text.strip()[:max_length]
