"""
database/queries.py
====================
Raw SQL query functions. This module is the *only* place in the codebase
that contains SQL. Services call these functions; they never write SQL
themselves. Every function takes a psycopg connection (or opens one from
the pool if not provided) and returns plain dicts / lists of dicts thanks
to `dict_row` being the pool's row factory.

Keeping all SQL in one module makes the schema's usage auditable at a
glance and keeps the service layer purely about business logic.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from database import db_pool

# =======================================================================
# ADMINS
# =======================================================================

def add_admin(telegram_id: int, username: Optional[str], role: str, added_by: int) -> dict[str, Any]:
    sql = """
        INSERT INTO admins (telegram_id, username, role, added_by)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (telegram_id) DO UPDATE SET role = EXCLUDED.role, username = EXCLUDED.username
        RETURNING *
    """
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (telegram_id, username, role, added_by))
            return cur.fetchone()


def remove_admin(telegram_id: int) -> bool:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM admins WHERE telegram_id = %s", (telegram_id,))
            return cur.rowcount > 0


def get_admin(telegram_id: int) -> Optional[dict[str, Any]]:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM admins WHERE telegram_id = %s", (telegram_id,))
            return cur.fetchone()


def list_admins() -> list[dict[str, Any]]:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM admins ORDER BY created_at ASC")
            return cur.fetchall()


def is_admin(telegram_id: int) -> bool:
    return get_admin(telegram_id) is not None


def is_owner(telegram_id: int) -> bool:
    admin = get_admin(telegram_id)
    return admin is not None and admin["role"] == "owner"


# =======================================================================
# MEMBERS
# =======================================================================

def add_member(data: dict[str, Any], added_by: int) -> dict[str, Any]:
    sql = """
        INSERT INTO members (uid, ign, real_name, phone_number, instagram, discord,
                              country, rank, role, notes, added_by)
        VALUES (%(uid)s, %(ign)s, %(real_name)s, %(phone_number)s, %(instagram)s,
                %(discord)s, %(country)s, %(rank)s, %(role)s, %(notes)s, %(added_by)s)
        RETURNING *
    """
    params = {
        "uid": data.get("uid"),
        "ign": data.get("ign"),
        "real_name": data.get("real_name"),
        "phone_number": data.get("phone_number"),
        "instagram": data.get("instagram"),
        "discord": data.get("discord"),
        "country": data.get("country"),
        "rank": data.get("rank"),
        "role": data.get("role", "member"),
        "notes": data.get("notes"),
        "added_by": added_by,
    }
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()


def get_member_by_id(member_id: int) -> Optional[dict[str, Any]]:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM members WHERE id = %s", (member_id,))
            return cur.fetchone()


def get_member_by_uid(uid: str) -> Optional[dict[str, Any]]:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM members WHERE uid = %s", (uid,))
            return cur.fetchone()


def update_member_field(member_id: int, field: str, value: Any) -> Optional[dict[str, Any]]:
    """
    Update a single whitelisted column on a member row.
    `field` must already be validated against ALLOWED_MEMBER_FIELDS by the
    caller (see services/member_service.py) — this function trusts it.
    """
    sql = f"""
        UPDATE members
        SET {field} = %s, updated_at = NOW()
        WHERE id = %s
        RETURNING *
    """
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (value, member_id))
            return cur.fetchone()


def set_member_status(member_id: int, status: str) -> Optional[dict[str, Any]]:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE members SET status = %s, updated_at = NOW() WHERE id = %s RETURNING *",
                (status, member_id),
            )
            return cur.fetchone()


def delete_member(member_id: int) -> bool:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM members WHERE id = %s", (member_id,))
            return cur.rowcount > 0


def list_members(status: Optional[str] = None, limit: int = 8, offset: int = 0) -> list[dict[str, Any]]:
    if status:
        sql = """
            SELECT * FROM members WHERE status = %s
            ORDER BY ign ASC LIMIT %s OFFSET %s
        """
        params = (status, limit, offset)
    else:
        sql = "SELECT * FROM members ORDER BY ign ASC LIMIT %s OFFSET %s"
        params = (limit, offset)
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def count_members(status: Optional[str] = None) -> int:
    if status:
        sql = "SELECT COUNT(*) AS n FROM members WHERE status = %s"
        params: tuple[Any, ...] = (status,)
    else:
        sql = "SELECT COUNT(*) AS n FROM members"
        params = ()
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()["n"]


def search_members(term: str, limit: int = 8) -> list[dict[str, Any]]:
    sql = """
        SELECT * FROM members
        WHERE LOWER(ign) LIKE LOWER(%s)
           OR LOWER(uid) LIKE LOWER(%s)
           OR LOWER(COALESCE(real_name, '')) LIKE LOWER(%s)
        ORDER BY ign ASC
        LIMIT %s
    """
    pattern = f"%{term}%"
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (pattern, pattern, pattern, limit))
            return cur.fetchall()


# =======================================================================
# GLORY
# =======================================================================

def add_glory_log(member_id: int, amount: int, reason: Optional[str], awarded_by: int) -> dict[str, Any]:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO glory_logs (member_id, amount, reason, awarded_by)
                VALUES (%s, %s, %s, %s)
                RETURNING *
                """,
                (member_id, amount, reason, awarded_by),
            )
            log_row = cur.fetchone()
            cur.execute(
                """
                UPDATE members
                SET total_glory = total_glory + %s,
                    weekly_glory = weekly_glory + %s,
                    monthly_glory = monthly_glory + %s,
                    updated_at = NOW()
                WHERE id = %s
                """,
                (amount, amount, amount, member_id),
            )
            return log_row


def delete_glory_log(log_id: int) -> Optional[dict[str, Any]]:
    """Delete a glory log and reverse its effect on the member's totals."""
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM glory_logs WHERE id = %s", (log_id,))
            log_row = cur.fetchone()
            if not log_row:
                return None
            cur.execute("DELETE FROM glory_logs WHERE id = %s", (log_id,))
            cur.execute(
                """
                UPDATE members
                SET total_glory = total_glory - %s,
                    weekly_glory = weekly_glory - %s,
                    monthly_glory = monthly_glory - %s,
                    updated_at = NOW()
                WHERE id = %s
                """,
                (log_row["amount"], log_row["amount"], log_row["amount"], log_row["member_id"]),
            )
            return log_row


def get_glory_history(member_id: int, limit: int = 10) -> list[dict[str, Any]]:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM glory_logs
                WHERE member_id = %s
                ORDER BY created_at DESC
                LIMIT %s
                """,
                (member_id, limit),
            )
            return cur.fetchall()


def reset_weekly_glory() -> None:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE members SET weekly_glory = 0")


def reset_monthly_glory() -> None:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE members SET monthly_glory = 0")


def top_glory(period: str = "total", limit: int = 10) -> list[dict[str, Any]]:
    column = {"total": "total_glory", "weekly": "weekly_glory", "monthly": "monthly_glory"}.get(
        period, "total_glory"
    )
    sql = f"""
        SELECT * FROM members
        WHERE status = 'active'
        ORDER BY {column} DESC
        LIMIT %s
    """
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (limit,))
            return cur.fetchall()


# =======================================================================
# ATTENDANCE
# =======================================================================

def mark_attendance(
    member_id: int, status: str, marked_by: int, event_date: date, notes: Optional[str] = None
) -> dict[str, Any]:
    sql = """
        INSERT INTO attendance (member_id, status, event_date, marked_by, notes)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (member_id, event_date)
        DO UPDATE SET status = EXCLUDED.status, marked_by = EXCLUDED.marked_by,
                      notes = EXCLUDED.notes
        RETURNING *
    """
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (member_id, status, event_date, marked_by, notes))
            return cur.fetchone()


def get_attendance_history(member_id: int, limit: int = 30) -> list[dict[str, Any]]:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT * FROM attendance
                WHERE member_id = %s
                ORDER BY event_date DESC
                LIMIT %s
                """,
                (member_id, limit),
            )
            return cur.fetchall()


def attendance_percentage(member_id: int) -> float:
    sql = """
        SELECT
            COUNT(*) FILTER (WHERE status IN ('present', 'late')) AS present_count,
            COUNT(*) AS total_count
        FROM attendance
        WHERE member_id = %s
    """
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (member_id,))
            row = cur.fetchone()
            if not row or row["total_count"] == 0:
                return 0.0
            return round((row["present_count"] / row["total_count"]) * 100, 1)


def attendance_leaderboard(limit: int = 10) -> list[dict[str, Any]]:
    sql = """
        SELECT
            m.id, m.ign, m.uid,
            COUNT(a.*) FILTER (WHERE a.status IN ('present', 'late')) AS present_count,
            COUNT(a.*) AS total_count,
            ROUND(
                100.0 * COUNT(a.*) FILTER (WHERE a.status IN ('present', 'late'))
                / GREATEST(COUNT(a.*), 1), 1
            ) AS percentage
        FROM members m
        LEFT JOIN attendance a ON a.member_id = m.id
        WHERE m.status = 'active'
        GROUP BY m.id, m.ign, m.uid
        HAVING COUNT(a.*) > 0
        ORDER BY percentage DESC
        LIMIT %s
    """
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (limit,))
            return cur.fetchall()


# =======================================================================
# CUSTOM MATCHES
# =======================================================================

def create_custom_match(data: dict[str, Any], created_by: int) -> dict[str, Any]:
    sql = """
        INSERT INTO custom_matches
            (room_id, room_password, host_id, map, mode, winner_id, runner_up_id,
             mvp_id, mvp_kills, notes, created_by)
        VALUES
            (%(room_id)s, %(room_password)s, %(host_id)s, %(map)s, %(mode)s,
             %(winner_id)s, %(runner_up_id)s, %(mvp_id)s, %(mvp_kills)s, %(notes)s, %(created_by)s)
        RETURNING *
    """
    params = {
        "room_id": data.get("room_id"),
        "room_password": data.get("room_password"),
        "host_id": data.get("host_id"),
        "map": data.get("map"),
        "mode": data.get("mode"),
        "winner_id": data.get("winner_id"),
        "runner_up_id": data.get("runner_up_id"),
        "mvp_id": data.get("mvp_id"),
        "mvp_kills": data.get("mvp_kills"),
        "notes": data.get("notes"),
        "created_by": created_by,
    }
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()


def list_custom_matches(limit: int = 10, offset: int = 0) -> list[dict[str, Any]]:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM custom_matches ORDER BY match_date DESC, id DESC LIMIT %s OFFSET %s",
                (limit, offset),
            )
            return cur.fetchall()


def get_custom_match(match_id: int) -> Optional[dict[str, Any]]:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM custom_matches WHERE id = %s", (match_id,))
            return cur.fetchone()


def top_custom_mvps(limit: int = 10) -> list[dict[str, Any]]:
    sql = """
        SELECT m.id, m.ign, COUNT(*) AS mvp_count
        FROM custom_matches c
        JOIN members m ON m.id = c.mvp_id
        GROUP BY m.id, m.ign
        ORDER BY mvp_count DESC
        LIMIT %s
    """
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (limit,))
            return cur.fetchall()


# =======================================================================
# JOIN / LEAVE LOGS
# =======================================================================

def log_join(member_id: Optional[int], ign_snapshot: str, recorded_by: int) -> dict[str, Any]:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO join_leave_logs (member_id, ign_snapshot, action, recorded_by)
                VALUES (%s, %s, 'join', %s)
                RETURNING *
                """,
                (member_id, ign_snapshot, recorded_by),
            )
            return cur.fetchone()


def log_leave(member_id: Optional[int], ign_snapshot: str, reason: Optional[str], recorded_by: int) -> dict[str, Any]:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO join_leave_logs (member_id, ign_snapshot, action, reason, recorded_by)
                VALUES (%s, %s, 'leave', %s, %s)
                RETURNING *
                """,
                (member_id, ign_snapshot, reason, recorded_by),
            )
            return cur.fetchone()


def search_join_leave_logs(term: str, limit: int = 20) -> list[dict[str, Any]]:
    sql = """
        SELECT * FROM join_leave_logs
        WHERE LOWER(ign_snapshot) LIKE LOWER(%s)
        ORDER BY created_at DESC
        LIMIT %s
    """
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (f"%{term}%", limit))
            return cur.fetchall()


def list_join_leave_logs(limit: int = 20, offset: int = 0) -> list[dict[str, Any]]:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM join_leave_logs ORDER BY created_at DESC LIMIT %s OFFSET %s",
                (limit, offset),
            )
            return cur.fetchall()


# =======================================================================
# SETTINGS
# =======================================================================

def get_setting(key: str, default: Optional[str] = None) -> Optional[str]:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT value FROM settings WHERE key = %s", (key,))
            row = cur.fetchone()
            return row["value"] if row else default


def set_setting(key: str, value: str, updated_by: int) -> dict[str, Any]:
    sql = """
        INSERT INTO settings (key, value, updated_by, updated_at)
        VALUES (%s, %s, %s, NOW())
        ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value,
                                         updated_by = EXCLUDED.updated_by,
                                         updated_at = NOW()
        RETURNING *
    """
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (key, value, updated_by))
            return cur.fetchone()


def all_settings() -> list[dict[str, Any]]:
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM settings ORDER BY key ASC")
            return cur.fetchall()


# =======================================================================
# REPORTS
# =======================================================================

def save_report(report_type: str, content: str, generated_by: int,
                 period_start: Optional[date] = None, period_end: Optional[date] = None) -> dict[str, Any]:
    sql = """
        INSERT INTO reports (report_type, period_start, period_end, content, generated_by)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING *
    """
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (report_type, period_start, period_end, content, generated_by))
            return cur.fetchone()


def list_reports(report_type: Optional[str] = None, limit: int = 10) -> list[dict[str, Any]]:
    if report_type:
        sql = "SELECT * FROM reports WHERE report_type = %s ORDER BY created_at DESC LIMIT %s"
        params: tuple[Any, ...] = (report_type, limit)
    else:
        sql = "SELECT * FROM reports ORDER BY created_at DESC LIMIT %s"
        params = (limit,)
    with db_pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()
