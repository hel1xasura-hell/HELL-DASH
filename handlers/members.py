"""
handlers/members.py
====================
All member-management commands and callbacks: add, edit, remove, view,
list, search, inactive listing, and CSV export.

Multi-step text collection (e.g. "add member") is implemented with a
lightweight wizard stored in `context.user_data["pending"]`. The generic
text dispatcher in bot.py calls `handle_text_input()` on every non-command
message; this module claims and processes only the steps whose
`pending["type"]` starts with "members_".
"""

from __future__ import annotations

import io
import logging

from telegram import InputFile, Update
from telegram.ext import ContextTypes

from config import settings
from services.member_service import (
    MemberServiceError,
    create_member,
    edit_member_field,
    get_member,
    list_members_page,
    remove_member,
    search_members,
    export_members_csv,
)
from utils.decorators import admin_only, rate_limit
from utils.formatter import format_member_card, format_member_row
from utils.keyboards import (
    edit_member_fields,
    member_actions,
    member_list_keyboard,
    members_menu,
    status_options,
    yes_no,
)

logger = logging.getLogger(__name__)

# Ordered wizard steps for the "add member" flow. Fields marked optional
# accept "-" as a skip token.
_ADD_WIZARD_STEPS = [
    ("uid", "Send the member's Free Fire *UID* (numbers only).", False),
    ("ign", "Send the member's *IGN* (in-game name).", False),
    ("real_name", "Send their *real name*, or send - to skip.", True),
    ("phone_number", "Send their *phone number*, or send - to skip.", True),
    ("instagram", "Send their *Instagram* handle, or send - to skip.", True),
    ("discord", "Send their *Discord* tag, or send - to skip.", True),
    ("country", "Send their *country*, or send - to skip.", True),
    ("rank", "Send their in-game *rank*, or send - to skip.", True),
    ("notes", "Send any *notes*, or send - to skip.", True),
]


# ---------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------

@admin_only
@rate_limit
async def addmember_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Start the interactive "add member" wizard."""
    await _start_add_wizard(update, context)


@admin_only
@rate_limit
async def removemember_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/removemember <uid> — start removal confirmation."""
    if not context.args:
        await update.message.reply_text("Usage: /removemember <uid>")
        return
    await _prompt_remove_by_uid(update, context.args[0])


@admin_only
@rate_limit
async def editmember_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/editmember <uid> — opens the field-edit menu for that member."""
    if not context.args:
        await update.message.reply_text("Usage: /editmember <uid>")
        return
    await _show_edit_menu_by_uid(update, context.args[0])


@rate_limit
async def member_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/member <uid> — shows a member's full profile card."""
    if not context.args:
        await update.message.reply_text("Usage: /member <uid>")
        return
    from db.queries import get_member_by_uid

    member = get_member_by_uid(context.args[0])
    if not member:
        await update.message.reply_text("No member found with that UID.")
        return
    await update.message.reply_text(
        format_member_card(member), reply_markup=member_actions(member["id"]), parse_mode="Markdown"
    )


@rate_limit
async def members_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/members — lists all members, page 0."""
    await _render_member_list(update, context, page=0, status=None)


@rate_limit
async def search_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/search <term> — searches by IGN, UID, or real name."""
    if not context.args:
        await update.message.reply_text("Usage: /search <term>")
        return
    term = " ".join(context.args)
    try:
        results = search_members(term)
    except MemberServiceError as exc:
        await update.message.reply_text(f"⚠️ {exc}")
        return
    if not results:
        await update.message.reply_text("No members matched your search.")
        return
    text = "\n".join(format_member_row(m, i) for i, m in enumerate(results, start=1))
    await update.message.reply_text(f"🔍 *Search results*\n\n{text}", parse_mode="Markdown")


@admin_only
@rate_limit
async def export_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/export — sends the full member roster as a CSV document."""
    await _do_export(update, context)


# ---------------------------------------------------------------------
# Callback query handlers (namespace: "members:")
# ---------------------------------------------------------------------

async def members_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Router for every `members:*` callback_data value."""
    query = update.callback_query
    if query is None or query.data is None:
        return
    await query.answer()
    parts = query.data.split(":")
    action = parts[1] if len(parts) > 1 else ""

    user_id = update.effective_user.id if update.effective_user else 0
    from db.queries import is_admin as _is_admin

    if action == "add":
        if not _is_admin(user_id) and user_id not in settings.OWNER_IDS:
            await query.answer("⛔ Admins only.", show_alert=True)
            return
        await _start_add_wizard(update, context)

    elif action == "list":
        page = int(parts[2]) if len(parts) > 2 else 0
        await _render_member_list(update, context, page=page, status=None)

    elif action == "inactive":
        page = int(parts[2]) if len(parts) > 2 else 0
        await _render_member_list(update, context, page=page, status="inactive")

    elif action == "search":
        context.user_data["pending"] = {"type": "members_search"}
        await query.edit_message_text("🔍 Send the search term (IGN, UID, or name).")

    elif action == "export":
        await _do_export(update, context)

    elif action == "view":
        member_id = int(parts[2])
        try:
            member = get_member(member_id)
        except MemberServiceError as exc:
            await query.edit_message_text(f"⚠️ {exc}")
            return
        await query.edit_message_text(
            format_member_card(member), reply_markup=member_actions(member_id), parse_mode="Markdown"
        )

    elif action == "edit":
        member_id = int(parts[2])
        await query.edit_message_text(
            "✏️ Choose a field to edit:", reply_markup=edit_member_fields(member_id)
        )

    elif action == "setfield":
        member_id, field = int(parts[2]), parts[3]
        if field == "status":
            await query.edit_message_text("Choose new status:", reply_markup=status_options(member_id))
            return
        context.user_data["pending"] = {
            "type": "members_setfield",
            "member_id": member_id,
            "field": field,
        }
        await query.edit_message_text(f"Send the new value for *{field}*:", parse_mode="Markdown")

    elif action == "applyfield":
        member_id, field, value = int(parts[2]), parts[3], parts[4]
        try:
            edit_member_field(member_id, field, value)
        except MemberServiceError as exc:
            await query.edit_message_text(f"⚠️ {exc}")
            return
        member = get_member(member_id)
        await query.edit_message_text(
            f"✅ Updated.\n\n{format_member_card(member)}",
            reply_markup=member_actions(member_id),
            parse_mode="Markdown",
        )

    elif action == "remove_confirm":
        member_id = int(parts[2])
        await query.edit_message_text(
            "⚠️ Are you sure you want to remove this member? This cannot be undone.",
            reply_markup=yes_no(f"members:remove:{member_id}", "members:list:0"),
        )

    elif action == "remove":
        member_id = int(parts[2])
        try:
            remove_member(member_id, update.effective_user.id)
        except MemberServiceError as exc:
            await query.edit_message_text(f"⚠️ {exc}")
            return
        await query.edit_message_text("🗑️ Member removed.", reply_markup=members_menu())


# ---------------------------------------------------------------------
# Text-input dispatcher entry point (called from bot.py)
# ---------------------------------------------------------------------

async def handle_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """
    Process one pending "members_*" text step, if any.
    Returns True if this module consumed the message.
    """
    pending = context.user_data.get("pending")
    if not pending or not str(pending.get("type", "")).startswith("members_"):
        return False

    text = update.message.text.strip() if update.message and update.message.text else ""
    ptype = pending["type"]

    if ptype == "members_add_step":
        await _advance_add_wizard(update, context, text)
        return True

    if ptype == "members_setfield":
        member_id, field = pending["member_id"], pending["field"]
        context.user_data.pop("pending", None)
        try:
            edit_member_field(member_id, field, text)
        except MemberServiceError as exc:
            await update.message.reply_text(f"⚠️ {exc}")
            return True
        member = get_member(member_id)
        await update.message.reply_text(
            f"✅ Updated.\n\n{format_member_card(member)}",
            reply_markup=member_actions(member_id),
            parse_mode="Markdown",
        )
        return True

    if ptype == "members_search":
        context.user_data.pop("pending", None)
        try:
            results = search_members(text)
        except MemberServiceError as exc:
            await update.message.reply_text(f"⚠️ {exc}")
            return True
        if not results:
            await update.message.reply_text("No members matched your search.")
            return True
        body = "\n".join(format_member_row(m, i) for i, m in enumerate(results, start=1))
        await update.message.reply_text(f"🔍 *Search results*\n\n{body}", parse_mode="Markdown")
        return True

    return False


# ---------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------

async def _start_add_wizard(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    context.user_data["pending"] = {"type": "members_add_step", "step_index": 0, "data": {}}
    field, prompt, _ = _ADD_WIZARD_STEPS[0]
    text = f"➕ *Add Member* — step 1/{len(_ADD_WIZARD_STEPS)}\n\n{prompt}"
    if update.callback_query:
        await update.callback_query.edit_message_text(text, parse_mode="Markdown")
    else:
        await update.message.reply_text(text, parse_mode="Markdown")


async def _advance_add_wizard(update: Update, context: ContextTypes.DEFAULT_TYPE, text: str) -> None:
    pending = context.user_data["pending"]
    idx = pending["step_index"]
    field, _, optional = _ADD_WIZARD_STEPS[idx]

    value = "" if (optional and text == "-") else text
    pending["data"][field] = value
    idx += 1

    if idx < len(_ADD_WIZARD_STEPS):
        pending["step_index"] = idx
        next_field, next_prompt, _ = _ADD_WIZARD_STEPS[idx]
        await update.message.reply_text(
            f"➕ *Add Member* — step {idx + 1}/{len(_ADD_WIZARD_STEPS)}\n\n{next_prompt}",
            parse_mode="Markdown",
        )
        return

    # Wizard complete — persist the member.
    context.user_data.pop("pending", None)
    try:
        member = create_member(pending["data"], update.effective_user.id)
    except MemberServiceError as exc:
        await update.message.reply_text(f"⚠️ Could not add member: {exc}")
        return
    await update.message.reply_text(
        f"✅ Member added!\n\n{format_member_card(member)}",
        reply_markup=member_actions(member["id"]),
        parse_mode="Markdown",
    )


async def _render_member_list(
    update: Update, context: ContextTypes.DEFAULT_TYPE, page: int, status: str | None
) -> None:
    members, has_next = list_members_page(page, settings.PAGE_SIZE, status=status)
    label = "🚫 Inactive Members" if status == "inactive" else "👥 All Members"
    namespace = "members:inactive" if status == "inactive" else "members:list"

    if not members:
        text = f"{label}\n\n_No members found._"
    else:
        text = label

    keyboard = member_list_keyboard(members, namespace, page, has_next)
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=keyboard, parse_mode="Markdown")
    else:
        await update.message.reply_text(text, reply_markup=keyboard, parse_mode="Markdown")


async def _prompt_remove_by_uid(update: Update, uid: str) -> None:
    from db.queries import get_member_by_uid

    member = get_member_by_uid(uid)
    if not member:
        await update.message.reply_text("No member found with that UID.")
        return
    await update.message.reply_text(
        f"⚠️ Remove *{member['ign']}* (UID {member['uid']})? This cannot be undone.",
        reply_markup=yes_no(f"members:remove:{member['id']}", "members:list:0"),
        parse_mode="Markdown",
    )


async def _show_edit_menu_by_uid(update: Update, uid: str) -> None:
    from db.queries import get_member_by_uid

    member = get_member_by_uid(uid)
    if not member:
        await update.message.reply_text("No member found with that UID.")
        return
    await update.message.reply_text(
        f"✏️ Editing *{member['ign']}* — choose a field:",
        reply_markup=edit_member_fields(member["id"]),
        parse_mode="Markdown",
    )


async def _do_export(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    csv_text = export_members_csv()
    buffer = io.BytesIO(csv_text.encode("utf-8"))
    buffer.name = "members_export.csv"
    target = update.effective_message
    await target.reply_document(document=InputFile(buffer, filename="members_export.csv"),
                                 caption="📤 Full member roster export.")
