"""
handlers/admin.py
==================
Owner-only administration of bot admins: add, remove, list, and view
permission tiers (owner / admin / moderator).
"""

from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import ContextTypes

from db import queries
from utils.decorators import owner_only, rate_limit
from utils.keyboards import admin_menu

logger = logging.getLogger(__name__)

_ROLE_DESCRIPTIONS = (
    "🔑 *Permission tiers*\n\n"
    "• *Owner* — full control, can add/remove admins.\n"
    "• *Admin* — can manage members, glory, attendance, and customs.\n"
    "• *Moderator* — can mark attendance and view reports, but cannot edit members or admins.\n"
)


@owner_only
@rate_limit
async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/admin — shows the admin panel (owner only)."""
    await update.message.reply_text("🛠️ *Admin Panel*", reply_markup=admin_menu(), parse_mode="Markdown")


@owner_only
@rate_limit
async def addadmin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/addadmin <telegram_id> [role] — role defaults to 'admin'."""
    if not context.args:
        await update.message.reply_text("Usage: /addadmin <telegram_id> [owner|admin|moderator]")
        return
    try:
        telegram_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("telegram_id must be numeric.")
        return
    role = context.args[1].lower() if len(context.args) > 1 else "admin"
    if role not in ("owner", "admin", "moderator"):
        await update.message.reply_text("Role must be one of: owner, admin, moderator.")
        return
    admin = queries.add_admin(telegram_id, None, role, update.effective_user.id)
    await update.message.reply_text(f"✅ Added admin {admin['telegram_id']} with role '{admin['role']}'.")


@owner_only
@rate_limit
async def removeadmin_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/removeadmin <telegram_id>"""
    if not context.args:
        await update.message.reply_text("Usage: /removeadmin <telegram_id>")
        return
    try:
        telegram_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("telegram_id must be numeric.")
        return
    removed = queries.remove_admin(telegram_id)
    if removed:
        await update.message.reply_text(f"🗑️ Removed admin {telegram_id}.")
    else:
        await update.message.reply_text("No admin found with that Telegram ID.")


@rate_limit
async def admins_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/admins — lists all registered admins (visible to everyone for transparency)."""
    admins = queries.list_admins()
    if not admins:
        await update.message.reply_text("No admins registered yet.")
        return
    lines = ["🛠️ *Guild Admins*\n"]
    for a in admins:
        name = f"@{a['username']}" if a.get("username") else str(a["telegram_id"])
        lines.append(f"• {name} — {a['role']}")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Router for every `admin:*` callback_data value."""
    query = update.callback_query
    if query is None or query.data is None:
        return
    await query.answer()
    parts = query.data.split(":")
    action = parts[1] if len(parts) > 1 else ""

    if action == "add":
        context.user_data["pending"] = {"type": "admin_add_id"}
        await query.edit_message_text("Send the Telegram user ID to add as admin:")

    elif action == "remove":
        context.user_data["pending"] = {"type": "admin_remove_id"}
        await query.edit_message_text("Send the Telegram user ID to remove:")

    elif action == "list":
        admins = queries.list_admins()
        lines = ["🛠️ *Guild Admins*\n"]
        for a in admins:
            name = f"@{a['username']}" if a.get("username") else str(a["telegram_id"])
            lines.append(f"• {name} — {a['role']}")
        if not admins:
            lines.append("_No admins registered yet._")
        await query.edit_message_text("\n".join(lines), reply_markup=admin_menu(), parse_mode="Markdown")


async def handle_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Process pending admin_add_id / admin_remove_id steps. Returns True if consumed."""
    pending = context.user_data.get("pending")
    if not pending or not str(pending.get("type", "")).startswith("admin_"):
        return False

    text = (update.message.text or "").strip()
    ptype = pending["type"]

    if ptype == "admin_add_id":
        context.user_data["pending"] = {"type": "admin_add_role", "telegram_id": text}
        await update.message.reply_text("Now send the role: owner, admin, or moderator.")
        return True

    if ptype == "admin_add_role":
        context.user_data.pop("pending", None)
        try:
            telegram_id = int(pending["telegram_id"])
        except ValueError:
            await update.message.reply_text("Invalid Telegram ID — cancelled.")
            return True
        role = text.lower()
        if role not in ("owner", "admin", "moderator"):
            await update.message.reply_text("Invalid role — cancelled.")
            return True
        admin = queries.add_admin(telegram_id, None, role, update.effective_user.id)
        await update.message.reply_text(
            f"✅ Added admin {admin['telegram_id']} with role '{admin['role']}'.",
            reply_markup=admin_menu(),
        )
        return True

    if ptype == "admin_remove_id":
        context.user_data.pop("pending", None)
        try:
            telegram_id = int(text)
        except ValueError:
            await update.message.reply_text("Invalid Telegram ID — cancelled.")
            return True
        removed = queries.remove_admin(telegram_id)
        msg = f"🗑️ Removed admin {telegram_id}." if removed else "No admin found with that ID."
        await update.message.reply_text(msg, reply_markup=admin_menu())
        return True

    return False
