"""
handlers/attendance.py
=======================
Commands and callbacks for marking attendance and viewing attendance
history / leaderboard.
"""

from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import ContextTypes

from config import settings
from db.queries import get_member_by_uid
from services.attendance_service import AttendanceServiceError, history, leaderboard, mark, percentage
from services.member_service import list_members_page
from utils.decorators import admin_only, rate_limit
from utils.formatter import format_attendance_history, format_attendance_leaderboard
from utils.keyboards import attendance_menu, attendance_status_options, member_actions, member_picker_keyboard

logger = logging.getLogger(__name__)


@admin_only
@rate_limit
async def attendance_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    /attendance [uid] [present|absent|late|excused] — quick one-line mark,
    or with no args, opens the interactive attendance menu.
    """
    if len(context.args) >= 2:
        uid, status = context.args[0], context.args[1].lower()
        member = get_member_by_uid(uid)
        if not member:
            await update.message.reply_text("No member found with that UID.")
            return
        try:
            mark(member["id"], status, update.effective_user.id)
        except AttendanceServiceError as exc:
            await update.message.reply_text(f"⚠️ {exc}")
            return
        pct = percentage(member["id"])
        await update.message.reply_text(f"✅ Marked {status} for {member['ign']} ({pct}% attendance).")
        return

    await update.message.reply_text("📋 *Attendance*", reply_markup=attendance_menu(), parse_mode="Markdown")


async def attendance_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Router for every `attendance:*` callback_data value."""
    query = update.callback_query
    if query is None or query.data is None:
        return
    await query.answer()
    parts = query.data.split(":")
    action = parts[1] if len(parts) > 1 else ""

    if action == "pick_member":
        await _render_member_picker(update, context, page=0)

    elif action == "page":
        page = int(parts[2]) if len(parts) > 2 else 0
        await _render_member_picker(update, context, page=page)

    elif action == "mark_pick":
        member_id = int(parts[2])
        await query.edit_message_text("Choose attendance status:", reply_markup=attendance_status_options(member_id))

    elif action == "mark":
        member_id, status = int(parts[2]), parts[3]
        try:
            mark(member_id, status, update.effective_user.id)
        except AttendanceServiceError as exc:
            await query.edit_message_text(f"⚠️ {exc}")
            return
        pct = percentage(member_id)
        await query.edit_message_text(
            f"✅ Attendance marked: *{status}* ({pct}% overall).",
            reply_markup=member_actions(member_id),
            parse_mode="Markdown",
        )

    elif action == "history":
        member_id = int(parts[2])
        rows = history(member_id)
        pct = percentage(member_id)
        body = format_attendance_history(rows)
        await query.edit_message_text(
            f"{body}\n\n📊 Overall: {pct}%", reply_markup=member_actions(member_id), parse_mode="Markdown"
        )

    elif action == "leaderboard":
        rows = leaderboard()
        await query.edit_message_text(
            format_attendance_leaderboard(rows), reply_markup=attendance_menu(), parse_mode="Markdown"
        )


async def _render_member_picker(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int) -> None:
    members, has_next = list_members_page(page, settings.PAGE_SIZE)
    if not members:
        await update.callback_query.edit_message_text(
            "No members yet. Add one first.", reply_markup=attendance_menu()
        )
        return
    keyboard = member_picker_keyboard(members, "attendance:mark_pick", page, has_next, back_target="menu:attendance")
    await update.callback_query.edit_message_text("📋 Choose a member to mark:", reply_markup=keyboard)
