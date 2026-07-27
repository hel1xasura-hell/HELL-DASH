"""
handlers/leaderboard.py
========================
/leaderboard command — a text-only summary combining glory, attendance,
and custom-match MVP standings. Button-driven leaderboard views live in
glory.py, attendance.py, and customs.py (reachable from `menu:leaderboard`).
"""

from __future__ import annotations

import logging

from telegram import Update
from telegram.ext import ContextTypes

from services.attendance_service import leaderboard as attendance_leaderboard
from services.custom_service import top_mvps
from services.glory_service import leaderboard as glory_leaderboard
from utils.decorators import rate_limit
from utils.formatter import format_attendance_leaderboard, format_leaderboard
from utils.keyboards import leaderboard_menu

logger = logging.getLogger(__name__)


@rate_limit
async def leaderboard_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/leaderboard — shows top glory, top attendance, and top MVPs in one message."""
    glory_rows = glory_leaderboard("total", limit=5)
    attendance_rows = attendance_leaderboard(limit=5)
    mvp_rows = top_mvps(limit=5)

    sections = [format_leaderboard(glory_rows, "total_glory")]
    sections.append(format_attendance_leaderboard(attendance_rows))

    mvp_lines = ["🎮 *Top Custom MVPs*\n"]
    for i, r in enumerate(mvp_rows, start=1):
        mvp_lines.append(f"{i}. {r['ign']} — {r['mvp_count']} MVP awards")
    if len(mvp_lines) == 1:
        mvp_lines.append("_No data yet._")
    sections.append("\n".join(mvp_lines))

    await update.message.reply_text(
        "\n\n".join(sections), reply_markup=leaderboard_menu(), parse_mode="Markdown"
    )
