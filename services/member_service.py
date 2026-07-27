"""
services/member_service.py
===========================
Business logic for member management. Handlers call into this service;
this service calls database/queries.py. Validation happens here so both
command-based and button-based flows share the exact same rules.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from db import queries
from utils.validation import (
    sanitize_text,
    validate_ign,
    validate_instagram,
    validate_phone,
    validate_status,
    validate_uid,
)

logger = logging.getLogger(__name__)

# Whitelist of member columns editable via the "edit member" flow. This
# whitelist is what makes the dynamic SQL in queries.update_member_field
# safe — the value is never taken from user input.
ALLOWED_MEMBER_FIELDS = {
    "ign", "real_name", "phone_number", "instagram", "discord",
    "country", "rank", "role", "notes", "status",
}


class MemberServiceError(Exception):
    """Raised when a member operation fails business-rule validation."""


def create_member(raw_data: dict[str, Any], added_by: int) -> dict[str, Any]:
    """Validate and persist a brand-new member."""
    uid = sanitize_text(raw_data.get("uid", ""), 50)
    ign = sanitize_text(raw_data.get("ign", ""), 100)

    ok, err = validate_uid(uid)
    if not ok:
        raise MemberServiceError(err)
    ok, err = validate_ign(ign)
    if not ok:
        raise MemberServiceError(err)

    if queries.get_member_by_uid(uid):
        raise MemberServiceError(f"A member with UID {uid} already exists.")

    phone = sanitize_text(raw_data.get("phone_number", "") or "", 30)
    ok, err = validate_phone(phone)
    if not ok:
        raise MemberServiceError(err)

    instagram = sanitize_text(raw_data.get("instagram", "") or "", 100)
    ok, err = validate_instagram(instagram)
    if not ok:
        raise MemberServiceError(err)

    payload = {
        "uid": uid,
        "ign": ign,
        "real_name": sanitize_text(raw_data.get("real_name", "") or "", 150) or None,
        "phone_number": phone or None,
        "instagram": instagram or None,
        "discord": sanitize_text(raw_data.get("discord", "") or "", 100) or None,
        "country": sanitize_text(raw_data.get("country", "") or "", 80) or None,
        "rank": sanitize_text(raw_data.get("rank", "") or "", 50) or None,
        "role": sanitize_text(raw_data.get("role", "member") or "member", 50),
        "notes": sanitize_text(raw_data.get("notes", "") or "", 500) or None,
    }
    member = queries.add_member(payload, added_by)
    queries.log_join(member["id"], member["ign"], added_by)
    logger.info("Member created: %s (uid=%s) by %s", member["ign"], member["uid"], added_by)
    return member


def get_member(member_id: int) -> dict[str, Any]:
    member = queries.get_member_by_id(member_id)
    if not member:
        raise MemberServiceError("Member not found.")
    return member


def edit_member_field(member_id: int, field: str, raw_value: str) -> dict[str, Any]:
    """Validate then persist a single-field edit."""
    if field not in ALLOWED_MEMBER_FIELDS:
        raise MemberServiceError(f"Field '{field}' is not editable.")

    value: Optional[str] = sanitize_text(raw_value, 500)

    if field == "ign":
        ok, err = validate_ign(value)
        if not ok:
            raise MemberServiceError(err)
    elif field == "phone_number":
        ok, err = validate_phone(value)
        if not ok:
            raise MemberServiceError(err)
    elif field == "instagram":
        ok, err = validate_instagram(value)
        if not ok:
            raise MemberServiceError(err)
    elif field == "status":
        ok, err = validate_status(value)
        if not ok:
            raise MemberServiceError(err)

    updated = queries.update_member_field(member_id, field, value or None)
    if not updated:
        raise MemberServiceError("Member not found.")
    logger.info("Member %s field '%s' updated", member_id, field)
    return updated


def remove_member(member_id: int, removed_by: int, reason: Optional[str] = None) -> None:
    member = get_member(member_id)
    queries.log_leave(member_id, member["ign"], reason, removed_by)
    deleted = queries.delete_member(member_id)
    if not deleted:
        raise MemberServiceError("Member not found or already removed.")
    logger.info("Member %s (%s) removed by %s", member["ign"], member_id, removed_by)


def list_members_page(page: int, page_size: int, status: Optional[str] = None) -> tuple[list[dict[str, Any]], bool]:
    """Return (members, has_next_page)."""
    offset = page * page_size
    members = queries.list_members(status=status, limit=page_size + 1, offset=offset)
    has_next = len(members) > page_size
    return members[:page_size], has_next


def search_members(term: str) -> list[dict[str, Any]]:
    term = sanitize_text(term, 100)
    if not term:
        raise MemberServiceError("Search term cannot be empty.")
    return queries.search_members(term)


def export_members_csv() -> str:
    """Build a CSV string of all members, suitable for sending as a document."""
    import csv
    import io

    members = queries.list_members(status=None, limit=100000, offset=0)
    buffer = io.StringIO()
    fieldnames = [
        "id", "uid", "ign", "real_name", "phone_number", "instagram", "discord",
        "country", "rank", "role", "join_date", "status", "total_glory",
        "weekly_glory", "monthly_glory",
    ]
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for m in members:
        writer.writerow(m)
    return buffer.getvalue()
