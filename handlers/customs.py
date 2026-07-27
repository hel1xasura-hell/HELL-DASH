"""
handlers/customs.py
====================
Commands and callbacks for creating and browsing custom-match records
(room details, winner/runner-up/MVP, map, mode, kills).
"""

from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import ContextTypes

from config import settings
from services.custom_service import CustomServiceError, create_match, get_match, list_matches, top_mvps, \
    member_name_lookup
from utils.decorators import admin_only, rate_limit
from utils.formatter import format_custom_match
from utils.keyboards import back_button, customs_menu, pagination_row
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

logger = logging.getLogger(__name__)

# Wizard steps for creating a custom match. Members are referenced by UID
# (or "-" to skip) and resolved server-side in custom_service.
_CREATE_STEPS = [
    ("room_id", "Send the *Room ID*, or - to skip.", True),
    ("room_password", "Send the *Room Password*, or - to skip.", True),
    ("map", "Send the *Map* name, or - to skip.", True),
    ("mode", "Send the *Mode* (e.g. Squad, Solo, Clash Squad), or - to skip.", True),
    ("host", "Send the *host's UID*, or - to skip.", True),
    ("winner", "Send the *winner's UID*, or - to skip.", True),
    ("runner_up", "Send the *runner-up's UID*, or - to skip.", True),
    ("mvp", "Send the *MVP's UID*, or - to skip.", True),
    ("mvp_kills", "Send the *MVP's kill count* (number), or - to skip.", True),
    ("notes", "Send any *notes*, or - to skip.", True),
]


@admin_only
@rate_limit
async def custom_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/custom — starts the custom match creation wizard."""
    await _start_wizard(update, context)


async def customs_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Router for every `customs:*` callback_data value."""
    query = update.callback_query
    if query is None or query.data is None:
        return
    await query.answer()
    parts = query.data.split(":")
    action = parts[1] if len(parts) > 1 else ""

    if action == "create":
        await _start_wizard(update, context)

    elif action == "list":
        page = int(parts[2]) if len(parts) > 2 else 0
        await _render_list(update, context, page)

    elif action == "view":
        match_id = int(parts[2])
        try:
            match = get_match(match_id)
        except CustomServiceError as exc:
            await query.edit_message_text(f"⚠️ {exc}")
            return
        lookup = member_name_lookup(
            [match.get("host_id"), match.get("winner_id"), match.get("runner_up_id"), match.get("mvp_id")]
        )
        await query.edit_message_text(
            format_custom_match(match, lookup), reply_markup=customs_menu(), parse_mode="Markdown"
        )

    elif action == "top_mvp":
        rows = top_mvps()
        lines = ["⭐ *Top Custom MVPs*\n"]
        for i, r in enumerate(rows, start=1):
            lines.append(f"{i}. {r['ign']} — {r['mvp_count']} MVP awards")
        if len(lines) == 1:
            lines.append("_No data yet._")
        await query.edit_message_text("\n".join(lines), reply_markup=customs_menu(), parse_mode="Markdown")


async def handle_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Process pending customs_create wizard steps. Returns True if consumed."""
    pending = context.user_data.get("pending")
    if not pending or pending.get("type") != "customs_create":
        return False

    text = update.message.text.strip() if update.message and update.message.text else ""
    idx = pending["step_index"]
    field, _, optional = _CREATE_STEPS[idx]
    value = "" if (optional and text == "-") else text
    pending["data"][field] = value
    idx += 1

    if idx < len(_CREATE_STEPS):
        pending["step_index"] = idx
        next_field, next_prompt, _ = _CREATE_STEPS[idx]
        await update.message.reply_text(
            f"🎮 *New Custom Match* — step {idx + 1}/{len(_CREATE_STEPS)}\n\n{next_prompt}",
            parse_mode="Markdown",
        )
        return True

    context.user_data.pop("pending", None)
    try:
        match = create_match(pending["data"], update.effective_user.id)
    except CustomServiceError as exc:
        await update.message.reply_text(f"⚠️ Could not create match: {exc}")
        return True
    lookup = member_name_lookup(
        [match.get("host_id"), match.get("winner_id"), match.get("runner_up_id"), match.get("mvp_id")]
    )
    await update.message.reply_text(
        f"✅ Custom match recorded!\n\n{format_custom_match(match, lookup)}",
        reply_markup=customs_menu(),
        parse_mode="Markdown",
    )
    return True


async def _start_wizard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data["pending"] = {"type": "customs_create", "step_index": 0, "data": {}}
    field, prompt, _ = _CREATE_STEPS[0]
    text = f"🎮 *New Custom Match* — step 1/{len(_CREATE_STEPS)}\n\n{prompt}"
    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode="Markdown")
    else:
        await update.message.reply_text(text, parse_mode="Markdown")


async def _render_list(update: Update, context: ContextTypes.DEFAULT_TYPE, page: int) -> None:
    matches, has_next = list_matches(page, settings.PAGE_SIZE)
    if not matches:
        await update.callback_query.edit_message_text(
            "🎮 No custom matches recorded yet.", reply_markup=customs_menu()
        )
        return
    rows = [
        [InlineKeyboardButton(f"#{m['id']} — {m.get('map') or 'Match'} ({m['match_date']})",
                               callback_data=f"customs:view:{m['id']}")]
        for m in matches
    ]
    pag = pagination_row("customs:list", page, has_next)
    if pag:
        rows.append(pag)
    rows.append(back_button("menu:customs"))
    await update.callback_query.edit_message_text(
        "🎮 *Custom Match History*", reply_markup=InlineKeyboardMarkup(rows), parse_mode="Markdown"
    )
