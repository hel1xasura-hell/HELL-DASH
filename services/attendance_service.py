"""
services/attendance_service.py
===============================
Business logic for marking and reporting on member attendance.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Any, Optional

from db import queries
from utils.validation import sanitize_text, validate_attendance_status

logger = logging.getLogger(__name__)


class AttendanceServiceError(Exception):
    """Raised when an attendance operation fails business-rule validation."""


def mark(
    member_id: int,
    status: str,
    marked_by: int,
    event_date: Optional[date] = None,
    notes: Optional[str] = None,
) -> dict[str, Any]:
    ok, err = validate_attendance_status(status)
    if not ok:
        raise AttendanceServiceError(err)

    member = queries.get_member_by_id(member_id)
    if not member:
        raise AttendanceServiceError("Member not found.")

    clean_notes = sanitize_text(notes, 300) if notes else None
    record = queries.mark_attendance(
        member_id, status, marked_by, event_date or date.today(), clean_notes
    )
    logger.info("Attendance '%s' marked for member %s by %s", status, member_id, marked_by)
    return record


def history(member_id: int, limit: int = 30) -> list[dict[str, Any]]:
    return queries.get_attendance_history(member_id, limit)


def percentage(member_id: int) -> float:
    return queries.attendance_percentage(member_id)


def leaderboard(limit: int = 10) -> list[dict[str, Any]]:
    return queries.attendance_leaderboard(limit)
