"""
handlers/glory.py
==================
Commands and callbacks for awarding glory points, viewing history, and
leaderboards.
"""

from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import ContextTypes

from config import settings
from db.queries import get_member_by_uid
from services.glory_service import GloryServiceError, award_glory, glory_history, leaderboard
from services.member_service import list_members_page
from utils.decorators import admin_only, rate_limit
from utils.formatter import format_glory_log, format_leaderboard
from utils.keyboards import glory_menu, member_actions, member_picker_keyboard

logger = logging.getLogger(__name__)

_PERIOD_LABELS = {"total": "🏆 Lifetime Glory", "weekly": "📅 Weekly Glory", "monthly": "🗓️ Monthly Glory"}
_PERIOD_FIELDS = {"total": "total_glory", "weekly": "weekly_glory", "monthly": "monthly_glory"}


@admin_only
@rate_limit
async def addglory_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/addglory <uid> <amount> [reason...] — quick one-line glory award."""
    if len(context.args) < 2:
        await update.message.reply_text("Usage: /addglory <uid> <amount> [reason]")
        return
    uid, raw_amount, *reason_parts = context.args
    member = get_member_by_uid(uid)
    if not member:
        await update.message.reply_text("No member found with that UID.")
        return
    reason = " ".join(reason_parts) if reason_parts else None
    try:
        award_glory(member["id"], raw_amount, reason, update.effective_user.id)
    except GloryServiceError as exc:
        await update.message.reply_text(f"⚠️ {exc}")
        return
    await update.message.reply_text(f"🏆 Glory updated for {member['ign']}.")


@rate_limit
async def glory_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/glory [uid] — show leaderboard, or one member's glory history if a UID is given."""
    if context.args:
        member = get_member_by_uid(context.args[0])
        if not member:
            await update.message.reply_text("No member found with that UID.")
            return
        logs = glory_history(member["id"])
        body = "\n".join(format_glory_log(log) for log in logs) or "_No glory history yet._"
        await update.message.reply_text(f"🏆 *{member['ign']}'s Glory History*\n\n{body}", parse_mode="Markdown")
        return

    top = leaderboard("total")
    await update.message.reply_text(format_leaderboard(top, "total_glory"), parse_mode="Markdown")


async def glory_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Router for every `glory:*` callback_data value."""
    query = update.callback_query
    if query is None or query.data is None:
        return
    await query.answer()
    parts = query.data.split(":")
    action = parts[1] if len(parts) > 1 else ""

    if action == "pick_member_add":
        await _render_member_picker(update, context, page=0)

    elif action == "page":
        page = int(parts[2]) if len(parts) > 2 else 0
        await _render_member_picker(update, context, page=page)

    elif action == "add":
        member_id = int(parts[2])
        context.user_data["pending"] = {"type": "glory_amount", "member_id": member_id}
        await query.edit_message_text(
            "Send the glory amount to award (e.g. `50` or `-20` to deduct):", parse_mode="Markdown"
        )

    elif action == "top":
        period = parts[2] if len(parts) > 2 else "total"
        top = leaderboard(period)
        await query.edit_message_text(
            format_leaderboard(top, _PERIOD_FIELDS.get(period, "total_glory")),
            reply_markup=glory_menu(),
            parse_mode="Markdown",
        )

    elif action == "history":
        member_id = int(parts[2])
        logs = glory_history(member_id)
        body = "\n".join(format_glory_log(log) for log in logs) or "_No glory history yet._"
        await query.edit_message_text(
            f"🏆 *Glory History*\n\n{body}", reply_markup=member_actions(member_id), parse_mode="Markdown"
        )


async def handle_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Process pending glory_* text steps. Returns True if consumed."""
    pending = context.user_data.get("pending")
    if not pending or not str(pending.get("type", "")).startswith("glory_"):
        return False

    text = update.message.text.strip() if update.message and update.message.text else ""
    ptype = pending["type"]

    if ptype == "glory_amount":
        pending["type"] = "glory_reason"
        pending["amount"] = text
        await update.message.reply_text("Send a short reason for this award (or send - to skip):")
        return True

    if ptype == "glory_reason":
        member_id = pending["member_id"]
        amount = pending["amount"]
        reason = None if text == "-" else text
        context.user_data.pop("pending", None)
        try:
            award_glory(member_id, amount, reason, update.effective_user.id)
        except GloryServiceError as exc:
            await update.message.reply_text(f"⚠️ {exc}")
            return True
        await update.message.reply_text("🏆 Glory awarded!", reply_markup=member_actions(member_id))
        return True

    return False


async def _render_member_picker(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int) -> None:
    members, has_next = list_members_page(page, settings.PAGE_SIZE)
    if not members:
        await update.callback_query.edit_message_text("No members yet. Add one first.", reply_markup=glory_menu())
        return
    keyboard = member_picker_keyboard(members, "glory:add", page, has_next, back_target="menu:glory")
    await update.callback_query.edit_message_text(
        "🏆 Choose a member to award glory to:", reply_markup=keyboard
    )
