"""
services/custom_service.py
===========================
Business logic for recording and querying custom-match results
(room details, winner/runner-up/MVP, kills, map, mode).
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from db import queries
from utils.validation import sanitize_text

logger = logging.getLogger(__name__)


class CustomServiceError(Exception):
    """Raised when a custom-match operation fails business-rule validation."""


def _resolve_member_id(value: Optional[str]) -> Optional[int]:
    """Accept either a numeric member id or a UID string and resolve to member.id."""
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        member = queries.get_member_by_id(int(value))
        if member:
            return member["id"]
    member = queries.get_member_by_uid(value)
    return member["id"] if member else None


def create_match(raw_data: dict[str, Any], created_by: int) -> dict[str, Any]:
    mvp_kills_raw = raw_data.get("mvp_kills")
    mvp_kills: Optional[int] = None
    if mvp_kills_raw not in (None, ""):
        try:
            mvp_kills = int(mvp_kills_raw)
            if mvp_kills < 0:
                raise ValueError
        except ValueError:
            raise CustomServiceError("MVP kills must be a non-negative whole number.")

    payload = {
        "room_id": sanitize_text(raw_data.get("room_id", "") or "", 50) or None,
        "room_password": sanitize_text(raw_data.get("room_password", "") or "", 50) or None,
        "host_id": _resolve_member_id(raw_data.get("host")),
        "map": sanitize_text(raw_data.get("map", "") or "", 80) or None,
        "mode": sanitize_text(raw_data.get("mode", "") or "", 80) or None,
        "winner_id": _resolve_member_id(raw_data.get("winner")),
        "runner_up_id": _resolve_member_id(raw_data.get("runner_up")),
        "mvp_id": _resolve_member_id(raw_data.get("mvp")),
        "mvp_kills": mvp_kills,
        "notes": sanitize_text(raw_data.get("notes", "") or "", 500) or None,
    }
    match = queries.create_custom_match(payload, created_by)
    logger.info("Custom match #%s created by %s", match["id"], created_by)
    return match


def list_matches(page: int, page_size: int) -> tuple[list[dict[str, Any]], bool]:
    offset = page * page_size
    matches = queries.list_custom_matches(limit=page_size + 1, offset=offset)
    has_next = len(matches) > page_size
    return matches[:page_size], has_next


def get_match(match_id: int) -> dict[str, Any]:
    match = queries.get_custom_match(match_id)
    if not match:
        raise CustomServiceError("Custom match not found.")
    return match


def top_mvps(limit: int = 10) -> list[dict[str, Any]]:
    return queries.top_custom_mvps(limit)


def member_name_lookup(member_ids: list[Optional[int]]) -> dict[int, str]:
    """Batch-resolve member IGNs for rendering match cards without N+1 queries."""
    lookup: dict[int, str] = {}
    for mid in set(m for m in member_ids if m):
        member = queries.get_member_by_id(mid)
        if member:
            lookup[mid] = member["ign"]
    return lookup
