"""
bot.py
======
Application entrypoint. Wires together configuration, database
bootstrapping, logging, and every command/callback handler, then runs
the bot with long polling.

Run locally with:
    python bot.py

On Railway, the Procfile invokes this same command.
"""

from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from config import settings
from database import db_pool
from utils.logger import setup_logging

from handlers import admin, attendance, customs, glory, leaderboard, members, reports, settings as settings_handlers, \
    start

logger = logging.getLogger(__name__)

# Modules whose `handle_text_input(update, context) -> bool` should be
# tried, in order, whenever a plain text message arrives. Each returns
# True once it has consumed the message (i.e. there was a matching
# `pending` step in context.user_data).
_TEXT_INPUT_MODULES = (members, glory, customs, admin, settings_handlers)


async def _dispatch_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Generic fallback for plain text messages. Checks `context.user_data
    ["pending"]` and routes to whichever handler module owns that pending
    step's namespace. If nothing is pending, does nothing (avoids noisy
    replies to casual chat).
    """
    if not context.user_data.get("pending"):
        return
    for module in _TEXT_INPUT_MODULES:
        consumed = await module.handle_text_input(update, context)
        if consumed:
            return


async def _on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Global error handler: log the exception and, if possible, notify the user."""
    logger.error("Unhandled exception while processing update: %s", context.error, exc_info=context.error)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "⚠️ Something went wrong processing that. The error has been logged."
            )
        except Exception:  # noqa: BLE001
            pass


def build_application() -> Application:
    """Construct and configure the python-telegram-bot Application."""
    application = Application.builder().token(settings.BOT_TOKEN).build()

    # --- Command handlers ---
    application.add_handler(CommandHandler("start", start.start_command))
    application.add_handler(CommandHandler("help", start.help_command))

    application.add_handler(CommandHandler("admin", admin.admin_command))
    application.add_handler(CommandHandler("addadmin", admin.addadmin_command))
    application.add_handler(CommandHandler("removeadmin", admin.removeadmin_command))
    application.add_handler(CommandHandler("admins", admin.admins_command))

    application.add_handler(CommandHandler("addmember", members.addmember_command))
    application.add_handler(CommandHandler("removemember", members.removemember_command))
    application.add_handler(CommandHandler("editmember", members.editmember_command))
    application.add_handler(CommandHandler("member", members.member_command))
    application.add_handler(CommandHandler("members", members.members_command))
    application.add_handler(CommandHandler("search", members.search_command))
    application.add_handler(CommandHandler("export", members.export_command))

    application.add_handler(CommandHandler("addglory", glory.addglory_command))
    application.add_handler(CommandHandler("glory", glory.glory_command))

    application.add_handler(CommandHandler("attendance", attendance.attendance_command))

    application.add_handler(CommandHandler("custom", customs.custom_command))

    application.add_handler(CommandHandler("leaderboard", leaderboard.leaderboard_command))

    application.add_handler(CommandHandler("report", reports.report_command))

    application.add_handler(CommandHandler("settings", settings_handlers.settings_command))

    # --- Callback query handlers (routed by namespace prefix) ---
    application.add_handler(CallbackQueryHandler(start.main_menu_callback, pattern=r"^menu:"))
    application.add_handler(CallbackQueryHandler(start.cancel_callback, pattern=r"^cancel:"))
    application.add_handler(CallbackQueryHandler(members.members_callback, pattern=r"^members:"))
    application.add_handler(CallbackQueryHandler(glory.glory_callback, pattern=r"^glory:"))
    application.add_handler(CallbackQueryHandler(attendance.attendance_callback, pattern=r"^attendance:"))
    application.add_handler(CallbackQueryHandler(customs.customs_callback, pattern=r"^customs:"))
    application.add_handler(CallbackQueryHandler(reports.reports_callback, pattern=r"^reports:"))
    application.add_handler(CallbackQueryHandler(settings_handlers.settings_callback, pattern=r"^settings:"))
    application.add_handler(CallbackQueryHandler(admin.admin_callback, pattern=r"^admin:"))

    # --- Generic text-input dispatcher (for multi-step wizards) ---
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, _dispatch_text_input))

    # --- Global error handler ---
    application.add_error_handler(_on_error)

    return application


def main() -> None:
    """Bootstrap logging + database schema, then run the bot until interrupted."""
    setup_logging()
    logger.info("Starting Guild Glory Bot (environment=%s)...", settings.ENVIRONMENT)

    db_pool.bootstrap_schema()
    if not db_pool.health_check():
        logger.critical("Database health check failed at startup. Exiting.")
        raise SystemExit(1)

    # Seed owners from OWNER_IDS as admins with role='owner' so /admin
    # commands work immediately on first deploy, without needing another
    # admin to bootstrap them via Telegram.
    from db.queries import add_admin

    for owner_id in settings.OWNER_IDS:
        add_admin(owner_id, None, "owner", owner_id)

    application = build_application()
    logger.info("Bot polling started.")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
