"""
utils/decorators.py
====================
Decorators applied to Telegram handler functions:

- `admin_only`   — restricts a handler to registered admins/owners.
- `owner_only`   — restricts a handler to the bot owner(s) only.
- `rate_limit`   — simple in-memory sliding-window rate limiter per user.

These wrap both `CommandHandler` callbacks and `CallbackQueryHandler`
callbacks, since both receive `(update, context)`.
"""

from __future__ import annotations

import functools
import logging
import time
from collections import defaultdict, deque
from typing import Any, Awaitable, Callable, Deque, Dict

from telegram import Update
from telegram.ext import ContextTypes

from config import settings
from db.queries import is_admin, is_owner

logger = logging.getLogger(__name__)

HandlerFunc = Callable[[Update, ContextTypes.DEFAULT_TYPE], Awaitable[Any]]

# telegram_id -> deque of call timestamps, used by rate_limit.
_call_history: Dict[int, Deque[float]] = defaultdict(deque)


def _effective_user_id(update: Update) -> int | None:
    if update.effective_user:
        return update.effective_user.id
    return None


async def _reply(update: Update, text: str) -> None:
    """Send a short-lived error reply regardless of whether this is a message or callback."""
    if update.callback_query:
        await update.callback_query.answer(text, show_alert=True)
    elif update.message:
        await update.message.reply_text(text)


def admin_only(func: HandlerFunc) -> HandlerFunc:
    """Allow only registered admins (and owners, and .env bootstrap owners) to proceed."""

    @functools.wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE) -> Any:
        user_id = _effective_user_id(update)
        if user_id is None:
            return
        if user_id in settings.OWNER_IDS or is_admin(user_id):
            return await func(update, context)
        logger.warning("Unauthorized admin-only access attempt by %s", user_id)
        await _reply(update, "⛔ This command is restricted to guild admins.")
        return None

    return wrapper


def owner_only(func: HandlerFunc) -> HandlerFunc:
    """Allow only the bot owner (from OWNER_IDS or role='owner' in DB) to proceed."""

    @functools.wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE) -> Any:
        user_id = _effective_user_id(update)
        if user_id is None:
            return
        if user_id in settings.OWNER_IDS or is_owner(user_id):
            return await func(update, context)
        logger.warning("Unauthorized owner-only access attempt by %s", user_id)
        await _reply(update, "⛔ This command is restricted to the guild owner.")
        return None

    return wrapper


def rate_limit(func: HandlerFunc) -> HandlerFunc:
    """
    Simple sliding-window rate limiter: at most
    `settings.RATE_LIMIT_MAX_CALLS` invocations per user within
    `settings.RATE_LIMIT_WINDOW_SECONDS` seconds.
    """

    @functools.wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE) -> Any:
        user_id = _effective_user_id(update)
        if user_id is None:
            return await func(update, context)

        now = time.monotonic()
        history = _call_history[user_id]

        while history and now - history[0] > settings.RATE_LIMIT_WINDOW_SECONDS:
            history.popleft()

        if len(history) >= settings.RATE_LIMIT_MAX_CALLS:
            await _reply(update, "⏳ You're doing that too fast. Please slow down.")
            return None

        history.append(now)
        return await func(update, context)

    return wrapper
