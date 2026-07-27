"""
utils/formatter.py
===================
Formats domain dicts (members, glory logs, matches, etc.) into readable
Telegram Markdown strings. Keeping this separate from services keeps
business logic free of presentation concerns.
"""

from __future__ import annotations

from typing import Any, Iterable


def _escape(text: Any) -> str:
    """Escape Telegram MarkdownV2 special characters in a value rendered as text."""
    if text is None:
        return "—"
    text = str(text)
    for ch in r"_*[]()~`>#+-=|{}.!":
        text = text.replace(ch, f"\\{ch}")
    return text


def format_member_card(member: dict[str, Any]) -> str:
    """Render a single member's full profile card."""
    lines = [
        f"👤 *{_escape(member.get('ign'))}*",
        f"UID: `{_escape(member.get('uid'))}`",
        f"Real name: {_escape(member.get('real_name'))}",
        f"Rank: {_escape(member.get('rank'))}   Role: {_escape(member.get('role'))}",
        f"Country: {_escape(member.get('country'))}",
        f"Phone: {_escape(member.get('phone_number'))}",
        f"Instagram: {_escape(member.get('instagram'))}",
        f"Discord: {_escape(member.get('discord'))}",
        f"Status: {_escape(member.get('status'))}",
        f"Joined: {_escape(member.get('join_date'))}",
        "",
        f"🏆 Total Glory: *{member.get('total_glory', 0)}*",
        f"📅 Weekly Glory: {member.get('weekly_glory', 0)}",
        f"🗓️ Monthly Glory: {member.get('monthly_glory', 0)}",
    ]
    if member.get("notes"):
        lines.append(f"\n📝 Notes: {_escape(member['notes'])}")
    return "\n".join(lines)


def format_member_row(member: dict[str, Any], index: int) -> str:
    """One-line summary used in list views."""
    return f"{index}. {member.get('ign')} (UID {member.get('uid')}) — {member.get('status')}"


def format_leaderboard(members: Iterable[dict[str, Any]], glory_field: str = "total_glory") -> str:
    lines = ["🏆 *Leaderboard*\n"]
    medals = ["🥇", "🥈", "🥉"]
    for idx, m in enumerate(members, start=1):
        medal = medals[idx - 1] if idx <= 3 else f"{idx}."
        lines.append(f"{medal} {_escape(m.get('ign'))} — {m.get(glory_field, 0)} pts")
    if len(lines) == 1:
        lines.append("_No data yet._")
    return "\n".join(lines)


def format_attendance_leaderboard(rows: Iterable[dict[str, Any]]) -> str:
    lines = ["📋 *Attendance Leaderboard*\n"]
    medals = ["🥇", "🥈", "🥉"]
    for idx, r in enumerate(rows, start=1):
        medal = medals[idx - 1] if idx <= 3 else f"{idx}."
        lines.append(
            f"{medal} {_escape(r.get('ign'))} — {r.get('percentage')}% "
            f"({r.get('present_count')}/{r.get('total_count')})"
        )
    if len(lines) == 1:
        lines.append("_No attendance data yet._")
    return "\n".join(lines)


def format_glory_log(log: dict[str, Any]) -> str:
    sign = "+" if log.get("amount", 0) >= 0 else ""
    reason = f" — {log.get('reason')}" if log.get("reason") else ""
    return f"{sign}{log.get('amount')} pts on {log.get('created_at')}{reason}"


def format_custom_match(match: dict[str, Any], member_lookup: dict[int, str]) -> str:
    def name(mid: int | None) -> str:
        return member_lookup.get(mid, "—") if mid else "—"

    lines = [
        f"🎮 *Custom Match #{match.get('id')}* — {_escape(match.get('match_date'))}",
        f"Map: {_escape(match.get('map'))}   Mode: {_escape(match.get('mode'))}",
        f"Room ID: `{_escape(match.get('room_id'))}`   Password: `{_escape(match.get('room_password'))}`",
        f"Host: {_escape(name(match.get('host_id')))}",
        f"🥇 Winner: {_escape(name(match.get('winner_id')))}",
        f"🥈 Runner-up: {_escape(name(match.get('runner_up_id')))}",
        f"⭐ MVP: {_escape(name(match.get('mvp_id')))} ({match.get('mvp_kills', 0)} kills)",
    ]
    if match.get("notes"):
        lines.append(f"📝 {_escape(match['notes'])}")
    return "\n".join(lines)


def format_attendance_history(rows: Iterable[dict[str, Any]]) -> str:
    icons = {"present": "✅", "absent": "❌", "late": "🕒", "excused": "🟡"}
    lines = ["📋 *Attendance History*\n"]
    for r in rows:
        icon = icons.get(r.get("status"), "❔")
        lines.append(f"{icon} {r.get('event_date')} — {r.get('status')}")
    if len(lines) == 1:
        lines.append("_No records yet._")
    return "\n".join(lines)


def paginate_footer(page: int, total_pages: int) -> str:
    return f"\nPage {page + 1} of {max(total_pages, 1)}"
