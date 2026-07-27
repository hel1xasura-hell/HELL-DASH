"""
handlers/start.py
==================
/start, /help, and the main-menu callback router. This module also owns
`main_menu_callback`, which routes top-level `menu:*` callback data to the
correct sub-menu (delegating rendering to the relevant handler module).
"""

from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import ContextTypes

from db.queries import is_admin
from utils.decorators import rate_limit
from utils.keyboards import (
    admin_menu,
    attendance_menu,
    customs_menu,
    glory_menu,
    leaderboard_menu,
    main_menu,
    members_menu,
    reports_menu,
    settings_menu,
)

logger = logging.getLogger(__name__)

class _RetargetedQuery:
    """
    Thin delegating wrapper around a real CallbackQuery that reports a
    different `.data` value. PTB's CallbackQuery is immutable, so this
    lets cancel_callback re-dispatch to another namespace's handler
    (which reads `query.data`) without mutating anything.
    """

    def __init__(self, original: object, data: str) -> None:
        self._original = original
        self.data = data

    def __getattr__(self, name: str):  # noqa: ANN001
        return getattr(self._original, name)


class _RetargetedUpdate:
    """Thin delegating wrapper around a real Update exposing a retargeted callback_query."""

    def __init__(self, original: object, query: _RetargetedQuery) -> None:
        self._original = original
        self.callback_query = query

    def __getattr__(self, name: str):  # noqa: ANN001
        return getattr(self._original, name)


def _wrap_update_with_query(update: Update, query: _RetargetedQuery) -> Update:
    return _RetargetedUpdate(update, query)  # type: ignore[return-value]


HELP_TEXT = (
    "🎮 *Guild Glory Bot — Help*\n\n"
    "Use the buttons below to navigate, or these commands directly:\n\n"
    "*Members*\n"
    "/addmember /removemember /editmember /member /members /search /export\n\n"
    "*Glory*\n"
    "/addglory /glory\n\n"
    "*Attendance*\n"
    "/attendance\n\n"
    "*Custom Matches*\n"
    "/custom\n\n"
    "*Reports & Leaderboards*\n"
    "/report /leaderboard\n\n"
    "*Admin*\n"
    "/admin /addadmin /removeadmin /admins /settings\n"
)


@rate_limit
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start — greets the user and shows the main menu."""
    user = update.effective_user
    if user is None or update.message is None:
        return
    admin_flag = is_admin(user.id)
    await update.message.reply_text(
        f"👋 Welcome, *{user.first_name}*!\n\n"
        "This is the *Guild Glory Bot* — manage members, track glory points, "
        "attendance, and custom matches, all from one place.\n\n"
        "Choose an option below to get started.",
        reply_markup=main_menu(admin_flag),
        parse_mode="Markdown",
    )


@rate_limit
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help — lists all available commands."""
    if update.message is None:
        return
    await update.message.reply_text(HELP_TEXT, parse_mode="Markdown")


async def main_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Route `menu:*` callback_data to the correct sub-menu view.
    Registered as a CallbackQueryHandler with pattern=r"^menu:".
    """
    query = update.callback_query
    if query is None or query.data is None:
        return
    await query.answer()

    _, _, section = query.data.partition(":")
    user_id = update.effective_user.id if update.effective_user else 0
    admin_flag = is_admin(user_id)
    await _render_menu_section(update, section, admin_flag)


async def _render_menu_section(update: Update, section: str, admin_flag: bool) -> None:
    """Shared rendering logic used by both main_menu_callback and cancel_callback."""
    query = update.callback_query
    if query is None:
        return

    if section == "main":
        await query.edit_message_text(
            "🏠 *Main Menu*", reply_markup=main_menu(admin_flag), parse_mode="Markdown"
        )
    elif section == "members":
        await query.edit_message_text("👥 *Members*", reply_markup=members_menu(), parse_mode="Markdown")
    elif section == "glory":
        await query.edit_message_text("🏆 *Guild Glory*", reply_markup=glory_menu(), parse_mode="Markdown")
    elif section == "attendance":
        await query.edit_message_text("📋 *Attendance*", reply_markup=attendance_menu(), parse_mode="Markdown")
    elif section == "customs":
        await query.edit_message_text("🎮 *Custom Matches*", reply_markup=customs_menu(), parse_mode="Markdown")
    elif section == "leaderboard":
        await query.edit_message_text("📊 *Leaderboards*", reply_markup=leaderboard_menu(), parse_mode="Markdown")
    elif section == "reports":
        await query.edit_message_text("📈 *Reports*", reply_markup=reports_menu(), parse_mode="Markdown")
    elif section == "settings":
        if not admin_flag:
            await query.answer("⛔ Admins only.", show_alert=True)
            return
        await query.edit_message_text("⚙️ *Settings*", reply_markup=settings_menu(), parse_mode="Markdown")
    elif section == "admin":
        if not admin_flag:
            await query.answer("⛔ Admins only.", show_alert=True)
            return
        await query.edit_message_text("🛠️ *Admin Panel*", reply_markup=admin_menu(), parse_mode="Markdown")
    elif section == "help":
        await query.edit_message_text(HELP_TEXT, parse_mode="Markdown")


async def cancel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handle `cancel:<target>` callback data — clears any pending text-input
    state and returns the user to `<target>` menu.
    Registered as a CallbackQueryHandler with pattern=r"^cancel:".
    """
    query = update.callback_query
    if query is None or query.data is None:
        return
    await query.answer("Cancelled.")
    context.user_data.pop("pending", None)  # type: ignore[union-attr]

    # callback_data looks like "cancel:menu:main" or "cancel:members:list:0".
    # Strip the "cancel:" prefix, then dispatch the remaining target to
    # whichever namespace owns it (imported lazily here to avoid a circular
    # import, since those modules never import start.py).
    _, _, target = query.data.partition(":")
    namespace, _, _ = target.partition(":")
    user_id = update.effective_user.id if update.effective_user else 0
    admin_flag = is_admin(user_id)

    fake_query = _RetargetedQuery(query, target)
    update = _wrap_update_with_query(update, fake_query)

    if namespace == "menu":
        _, _, section = target.partition(":")
        await _render_menu_section(update, section, admin_flag)
        return

    from handlers import attendance, customs, glory, members, reports
    from handlers import admin as admin_handlers
    from handlers import settings as settings_handlers

    dispatch = {
        "members": members.members_callback,
        "glory": glory.glory_callback,
        "attendance": attendance.attendance_callback,
        "customs": customs.customs_callback,
        "reports": reports.reports_callback,
        "settings": settings_handlers.settings_callback,
        "admin": admin_handlers.admin_callback,
    }
    handler = dispatch.get(namespace)
    if handler:
        await handler(update, context)
    else:
        await _render_menu_section(update, "main", admin_flag)
