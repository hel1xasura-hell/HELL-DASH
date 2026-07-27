"""
utils/keyboards.py
===================
All InlineKeyboardMarkup builders live here so handlers never construct
raw keyboards inline. Callback data follows a consistent
`namespace:action:arg1:arg2` convention so handlers/*.py can route on
the namespace prefix.
"""

from __future__ import annotations

from typing import Iterable, Optional

from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def main_menu(is_admin_user: bool) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("👥 Members", callback_data="menu:members"),
         InlineKeyboardButton("🏆 Glory", callback_data="menu:glory")],
        [InlineKeyboardButton("📋 Attendance", callback_data="menu:attendance"),
         InlineKeyboardButton("🎮 Customs", callback_data="menu:customs")],
        [InlineKeyboardButton("📊 Leaderboard", callback_data="menu:leaderboard"),
         InlineKeyboardButton("📈 Reports", callback_data="menu:reports")],
    ]
    if is_admin_user:
        rows.append([InlineKeyboardButton("⚙️ Settings", callback_data="menu:settings"),
                     InlineKeyboardButton("🛠️ Admin", callback_data="menu:admin")])
    rows.append([InlineKeyboardButton("❓ Help", callback_data="menu:help")])
    return InlineKeyboardMarkup(rows)


def back_button(target: str = "menu:main") -> list[InlineKeyboardButton]:
    return [InlineKeyboardButton("⬅️ Back", callback_data=target)]


def cancel_button(target: str = "menu:main") -> list[InlineKeyboardButton]:
    return [InlineKeyboardButton("✖️ Cancel", callback_data=f"cancel:{target}")]


def confirm_cancel_row(confirm_data: str, cancel_data: str = "menu:main") -> list[InlineKeyboardButton]:
    return [
        InlineKeyboardButton("✅ Confirm", callback_data=confirm_data),
        InlineKeyboardButton("✖️ Cancel", callback_data=f"cancel:{cancel_data}"),
    ]


def members_menu() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("➕ Add Member", callback_data="members:add"),
         InlineKeyboardButton("📃 List Members", callback_data="members:list:0")],
        [InlineKeyboardButton("🔍 Search", callback_data="members:search"),
         InlineKeyboardButton("🚫 Inactive", callback_data="members:inactive:0")],
        [InlineKeyboardButton("📤 Export", callback_data="members:export")],
        back_button(),
    ]
    return InlineKeyboardMarkup(rows)


def member_actions(member_id: int) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("✏️ Edit", callback_data=f"members:edit:{member_id}"),
         InlineKeyboardButton("🏆 Add Glory", callback_data=f"glory:add:{member_id}")],
        [InlineKeyboardButton("📋 Attendance", callback_data=f"attendance:history:{member_id}"),
         InlineKeyboardButton("📜 Glory History", callback_data=f"glory:history:{member_id}")],
        [InlineKeyboardButton("🗑️ Remove", callback_data=f"members:remove_confirm:{member_id}")],
        back_button("members:list:0"),
    ]
    return InlineKeyboardMarkup(rows)


def edit_member_fields(member_id: int) -> InlineKeyboardMarkup:
    fields = [
        ("IGN", "ign"), ("Real Name", "real_name"), ("Phone", "phone_number"),
        ("Instagram", "instagram"), ("Discord", "discord"), ("Country", "country"),
        ("Rank", "rank"), ("Role", "role"), ("Notes", "notes"), ("Status", "status"),
    ]
    rows = []
    row: list[InlineKeyboardButton] = []
    for label, field in fields:
        row.append(InlineKeyboardButton(label, callback_data=f"members:setfield:{member_id}:{field}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append(back_button(f"members:view:{member_id}"))
    return InlineKeyboardMarkup(rows)


def status_options(member_id: int) -> InlineKeyboardMarkup:
    statuses = ["active", "inactive", "kicked", "left"]
    rows = [[InlineKeyboardButton(s.capitalize(), callback_data=f"members:applyfield:{member_id}:status:{s}")]
            for s in statuses]
    rows.append(back_button(f"members:edit:{member_id}"))
    return InlineKeyboardMarkup(rows)


def glory_menu() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("➕ Add Glory", callback_data="glory:pick_member_add")],
        [InlineKeyboardButton("📆 Daily Top", callback_data="glory:top:total"),
         InlineKeyboardButton("📅 Weekly Top", callback_data="glory:top:weekly")],
        [InlineKeyboardButton("🗓️ Monthly Top", callback_data="glory:top:monthly")],
        back_button(),
    ]
    return InlineKeyboardMarkup(rows)


def attendance_menu() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("✅ Mark Attendance", callback_data="attendance:pick_member")],
        [InlineKeyboardButton("📊 Leaderboard", callback_data="attendance:leaderboard")],
        back_button(),
    ]
    return InlineKeyboardMarkup(rows)


def attendance_status_options(member_id: int) -> InlineKeyboardMarkup:
    statuses = [("✅ Present", "present"), ("❌ Absent", "absent"),
                ("🕒 Late", "late"), ("🟡 Excused", "excused")]
    rows = [[InlineKeyboardButton(label, callback_data=f"attendance:mark:{member_id}:{code}")]
            for label, code in statuses]
    rows.append(back_button("menu:attendance"))
    return InlineKeyboardMarkup(rows)


def customs_menu() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("➕ Create Custom", callback_data="customs:create")],
        [InlineKeyboardButton("📜 History", callback_data="customs:list:0")],
        [InlineKeyboardButton("⭐ Top MVPs", callback_data="customs:top_mvp")],
        back_button(),
    ]
    return InlineKeyboardMarkup(rows)


def leaderboard_menu() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("🏆 Top Glory", callback_data="glory:top:total")],
        [InlineKeyboardButton("📋 Top Attendance", callback_data="attendance:leaderboard")],
        [InlineKeyboardButton("🎮 Top Customs (MVP)", callback_data="customs:top_mvp")],
        back_button(),
    ]
    return InlineKeyboardMarkup(rows)


def reports_menu() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("📅 Daily", callback_data="reports:daily"),
         InlineKeyboardButton("🗓️ Weekly", callback_data="reports:weekly")],
        [InlineKeyboardButton("📆 Monthly", callback_data="reports:monthly"),
         InlineKeyboardButton("🏰 Guild", callback_data="reports:guild")],
        [InlineKeyboardButton("📋 Attendance", callback_data="reports:attendance"),
         InlineKeyboardButton("🏆 Glory", callback_data="reports:glory")],
        back_button(),
    ]
    return InlineKeyboardMarkup(rows)


def settings_menu() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("🏰 Guild Name", callback_data="settings:edit:guild_name")],
        [InlineKeyboardButton("🌐 Timezone", callback_data="settings:edit:timezone")],
        [InlineKeyboardButton("🗣️ Language", callback_data="settings:edit:language")],
        [InlineKeyboardButton("👀 View All", callback_data="settings:view")],
        back_button(),
    ]
    return InlineKeyboardMarkup(rows)


def admin_menu() -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton("➕ Add Admin", callback_data="admin:add"),
         InlineKeyboardButton("➖ Remove Admin", callback_data="admin:remove")],
        [InlineKeyboardButton("📃 List Admins", callback_data="admin:list")],
        back_button(),
    ]
    return InlineKeyboardMarkup(rows)


def pagination_row(namespace: str, page: int, has_next: bool, extra: str = "") -> list[InlineKeyboardButton]:
    """Build a Prev/Next row for any paginated listing callback."""
    buttons = []
    suffix = f":{extra}" if extra else ""
    if page > 0:
        buttons.append(InlineKeyboardButton("◀️ Prev", callback_data=f"{namespace}:{page - 1}{suffix}"))
    if has_next:
        buttons.append(InlineKeyboardButton("Next ▶️", callback_data=f"{namespace}:{page + 1}{suffix}"))
    return buttons


def member_list_keyboard(
    members: Iterable[dict], namespace: str, page: int, has_next: bool
) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(f"{m['ign']} ({m['uid']})", callback_data=f"members:view:{m['id']}")]
            for m in members]
    pag = pagination_row(namespace, page, has_next)
    if pag:
        rows.append(pag)
    rows.append(back_button("menu:members"))
    return InlineKeyboardMarkup(rows)


def member_picker_keyboard(
    members: Iterable[dict], action_namespace: str, page: int, has_next: bool, back_target: str = "menu:main"
) -> InlineKeyboardMarkup:
    """
    Generic 'pick a member to do X' keyboard, used by glory/attendance flows.

    `action_namespace` (e.g. "glory:add", "attendance:mark_pick") is used for
    the per-member buttons. Pagination uses just the top-level prefix (e.g.
    "glory", "attendance") so it lands on that module's dedicated
    `action == "page"` branch instead of colliding with the per-member route.
    """
    top_prefix = action_namespace.split(":")[0]
    rows = [
        [InlineKeyboardButton(f"{m['ign']} ({m['uid']})", callback_data=f"{action_namespace}:{m['id']}")]
        for m in members
    ]
    pag = pagination_row(f"{top_prefix}:page", page, has_next)
    if pag:
        rows.append(pag)
    rows.append(back_button(back_target))
    return InlineKeyboardMarkup(rows)


def yes_no(confirm_data: str, cancel_data: str = "menu:main") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([confirm_cancel_row(confirm_data, cancel_data)])
