"""
handlers/settings.py
=====================
Owner/admin-configurable guild settings: name, ID, timezone, language,
bot prefix. Stored as key/value rows in the `settings` table.
"""

from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import ContextTypes

from db import queries
from utils.decorators import admin_only, rate_limit
from utils.keyboards import settings_menu
from utils.validation import sanitize_text

logger = logging.getLogger(__name__)

_KEY_LABELS = {
    "guild_name": "Guild Name",
    "guild_id": "Guild ID",
    "timezone": "Timezone",
    "language": "Language",
    "bot_prefix": "Bot Prefix",
}


@admin_only
@rate_limit
async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/settings — shows the settings menu, or /settings <key> <value> to set directly."""
    if len(context.args) >= 2:
        key, value = context.args[0].lower(), " ".join(context.args[1:])
        if key not in _KEY_LABELS:
            await update.message.reply_text(f"Unknown setting key. Valid keys: {', '.join(_KEY_LABELS)}")
            return
        queries.set_setting(key, sanitize_text(value, 200), update.effective_user.id)
        await update.message.reply_text(f"✅ {_KEY_LABELS[key]} updated.")
        return

    await update.message.reply_text("⚙️ *Guild Settings*", reply_markup=settings_menu(), parse_mode="Markdown")


async def settings_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Router for every `settings:*` callback_data value."""
    query = update.callback_query
    if query is None or query.data is None:
        return
    await query.answer()
    parts = query.data.split(":")
    action = parts[1] if len(parts) > 1 else ""

    if action == "edit":
        key = parts[2]
        context.user_data["pending"] = {"type": "settings_edit", "key": key}
        await query.edit_message_text(f"Send the new value for *{_KEY_LABELS.get(key, key)}*:", parse_mode="Markdown")

    elif action == "view":
        rows = queries.all_settings()
        if not rows:
            text = "⚙️ *Guild Settings*\n\n_No settings configured yet._"
        else:
            lines = ["⚙️ *Guild Settings*", ""]
            for r in rows:
                label = _KEY_LABELS.get(r["key"], r["key"])
                lines.append(f"{label}: {r['value']}")
            text = "\n".join(lines)
        await query.edit_message_text(text, reply_markup=settings_menu(), parse_mode="Markdown")


async def handle_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Process a pending settings_edit text step. Returns True if consumed."""
    pending = context.user_data.get("pending")
    if not pending or pending.get("type") != "settings_edit":
        return False

    key = pending["key"]
    value = sanitize_text(update.message.text or "", 200)
    context.user_data.pop("pending", None)
    queries.set_setting(key, value, update.effective_user.id)
    await update.message.reply_text(
        f"✅ {_KEY_LABELS.get(key, key)} updated to: {value}", reply_markup=settings_menu()
    )
    return True
