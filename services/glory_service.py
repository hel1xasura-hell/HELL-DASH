"""
services/glory_service.py
==========================
Business logic for the Guild Glory point system: awarding, editing (via
delete + re-add), deleting, and computing leaderboards.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from db import queries
from utils.validation import sanitize_text, validate_glory_amount

logger = logging.getLogger(__name__)


class GloryServiceError(Exception):
    """Raised when a glory operation fails business-rule validation."""


def award_glory(member_id: int, raw_amount: str, reason: Optional[str], awarded_by: int) -> dict[str, Any]:
    ok, err, amount = validate_glory_amount(raw_amount)
    if not ok:
        raise GloryServiceError(err)

    member = queries.get_member_by_id(member_id)
    if not member:
        raise GloryServiceError("Member not found.")

    clean_reason = sanitize_text(reason, 300) if reason else None
    log = queries.add_glory_log(member_id, amount, clean_reason, awarded_by)  # type: ignore[arg-type]
    logger.info("Glory %s%d awarded to member %s by %s", "+" if amount > 0 else "", amount, member_id, awarded_by)
    return log


def delete_glory_entry(log_id: int) -> dict[str, Any]:
    log = queries.delete_glory_log(log_id)
    if not log:
        raise GloryServiceError("Glory log entry not found.")
    logger.info("Glory log %s deleted", log_id)
    return log


def glory_history(member_id: int, limit: int = 10) -> list[dict[str, Any]]:
    return queries.get_glory_history(member_id, limit)


def leaderboard(period: str = "total", limit: int = 10) -> list[dict[str, Any]]:
    if period not in ("total", "weekly", "monthly"):
        raise GloryServiceError("Period must be one of: total, weekly, monthly.")
    return queries.top_glory(period, limit)


def reset_weekly() -> None:
    queries.reset_weekly_glory()
    logger.info("Weekly glory counters reset")


def reset_monthly() -> None:
    queries.reset_monthly_glory()
    logger.info("Monthly glory counters reset")
