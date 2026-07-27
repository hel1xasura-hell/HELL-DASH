"""
handlers/reports.py
====================
Generates and persists textual reports: daily, weekly, monthly, guild,
member, attendance, and glory reports. Reports are saved to the
`reports` table via database/queries.py so history is retained.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta

from telegram import Update
from telegram.ext import ContextTypes

from db import queries
from services.attendance_service import leaderboard as attendance_leaderboard
from services.custom_service import top_mvps
from services.glory_service import leaderboard as glory_leaderboard
from services.member_service import list_members_page
from utils.decorators import admin_only, rate_limit
from utils.keyboards import reports_menu

logger = logging.getLogger(__name__)


def _guild_report_text() -> str:
    total_active = queries.count_members(status="active")
    total_inactive = queries.count_members(status="inactive")
    total_all = queries.count_members()
    top_glory = glory_leaderboard("total", limit=3)
    top_attendance = attendance_leaderboard(limit=3)

    lines = [
        "🏰 *Guild Report*",
        f"Generated: {date.today().isoformat()}",
        "",
        f"👥 Total members: {total_all}",
        f"✅ Active: {total_active}   🚫 Inactive: {total_inactive}",
        "",
        "🏆 *Top 3 Glory*",
    ]
    for i, m in enumerate(top_glory, start=1):
        lines.append(f"{i}. {m['ign']} — {m['total_glory']} pts")
    lines.append("")
    lines.append("📋 *Top 3 Attendance*")
    for i, r in enumerate(top_attendance, start=1):
        lines.append(f"{i}. {r['ign']} — {r['percentage']}%")
    return "\n".join(lines)


def _period_report_text(period: str) -> str:
    field = {"daily": "total_glory", "weekly": "weekly_glory", "monthly": "monthly_glory"}[period]
    top = glory_leaderboard("total" if period == "daily" else period, limit=10)
    label = {"daily": "📅 Daily", "weekly": "🗓️ Weekly", "monthly": "📆 Monthly"}[period]
    lines = [f"{label} Glory Report", f"Generated: {date.today().isoformat()}", ""]
    for i, m in enumerate(top, start=1):
        lines.append(f"{i}. {m['ign']} — {m.get(field, 0)} pts")
    if len(lines) == 3:
        lines.append("_No data yet._")
    return "\n".join(lines)


def _attendance_report_text() -> str:
    rows = attendance_leaderboard(limit=15)
    lines = ["📋 *Attendance Report*", f"Generated: {date.today().isoformat()}", ""]
    for i, r in enumerate(rows, start=1):
        lines.append(f"{i}. {r['ign']} — {r['percentage']}% ({r['present_count']}/{r['total_count']})")
    if len(lines) == 3:
        lines.append("_No attendance data yet._")
    return "\n".join(lines)


def _glory_report_text() -> str:
    rows = glory_leaderboard("total", limit=15)
    lines = ["🏆 *Full Glory Report*", f"Generated: {date.today().isoformat()}", ""]
    for i, m in enumerate(rows, start=1):
        lines.append(f"{i}. {m['ign']} — Total: {m['total_glory']} | Weekly: {m['weekly_glory']} | Monthly: {m['monthly_glory']}")
    if len(lines) == 3:
        lines.append("_No glory data yet._")
    return "\n".join(lines)


def _member_report_text() -> str:
    members, _ = list_members_page(0, 1_000_000)
    active = sum(1 for m in members if m["status"] == "active")
    lines = [
        "👥 *Member Report*",
        f"Generated: {date.today().isoformat()}",
        "",
        f"Total: {len(members)}   Active: {active}   Inactive/other: {len(members) - active}",
    ]
    return "\n".join(lines)


_GENERATORS = {
    "daily": lambda: _period_report_text("daily"),
    "weekly": lambda: _period_report_text("weekly"),
    "monthly": lambda: _period_report_text("monthly"),
    "guild": _guild_report_text,
    "member": _member_report_text,
    "attendance": _attendance_report_text,
    "glory": _glory_report_text,
}


@admin_only
@rate_limit
async def report_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/report <type> — generates and saves a report. Type defaults to 'guild'."""
    report_type = context.args[0].lower() if context.args else "guild"
    if report_type not in _GENERATORS:
        await update.message.reply_text(
            "Usage: /report <daily|weekly|monthly|guild|member|attendance|glory>"
        )
        return
    await _generate_and_send(update, context, report_type)


async def reports_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Router for every `reports:*` callback_data value."""
    query = update.callback_query
    if query is None or query.data is None:
        return
    await query.answer()
    _, _, report_type = query.data.partition(":")
    if report_type not in _GENERATORS:
        return
    await _generate_and_send(update, context, report_type)


async def _generate_and_send(update: Update, context: ContextTypes.DEFAULT_TYPE, report_type: str) -> None:
    content = _GENERATORS[report_type]()
    user_id = update.effective_user.id if update.effective_user else 0

    period_start: date | None = None
    period_end: date | None = None
    today = date.today()
    if report_type == "weekly":
        period_start, period_end = today - timedelta(days=7), today
    elif report_type == "monthly":
        period_start, period_end = today - timedelta(days=30), today
    elif report_type == "daily":
        period_start, period_end = today, today

    queries.save_report(report_type, content, user_id, period_start, period_end)

    if update.callback_query:
        await update.callback_query.edit_message_text(content, reply_markup=reports_menu(), parse_mode="Markdown")
    else:
        await update.message.reply_text(content, reply_markup=reports_menu(), parse_mode="Markdown")
