"""Protected / Locked Records ('Prevent Overwrites') for LifeLedger.

Lets users lock individual records, entire dates (e.g. verified work shifts on a
given day), or whole data types so imports, schedule rebuilds, edits, or deletes
never accidentally overwrite them until explicitly unlocked.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

PROTECTABLE_TABLES: list[dict[str, str]] = [
    {"table": "transactions", "label": "Transactions", "group": "Finance", "date_col": "date"},
    {"table": "accounts", "label": "Accounts & Balances", "group": "Finance", "date_col": ""},
    {"table": "subscriptions", "label": "Bills & Subscriptions", "group": "Finance", "date_col": ""},
    {"table": "goals", "label": "Savings Goals", "group": "Finance", "date_col": ""},
    {"table": "credit_scores", "label": "Credit Scores", "group": "Finance", "date_col": "date"},
    {"table": "work_shifts", "label": "Work Shifts", "group": "Work & Pay", "date_col": "date"},
    {"table": "daily_checkins", "label": "Daily Check-Ins & Actual Hours", "group": "Work & Pay", "date_col": "date"},
    {"table": "paystubs", "label": "Paystubs", "group": "Work & Pay", "date_col": "pay_date"},
    {"table": "spark_entries", "label": "Spark / Gig Entries", "group": "Work & Pay", "date_col": "week_start"},
    {"table": "runs", "label": "Runs", "group": "Fitness & Hobbies", "date_col": "date"},
    {"table": "disc_golf_rounds", "label": "Disc Golf Rounds", "group": "Fitness & Hobbies", "date_col": "date"},
    {"table": "wellness_daily", "label": "Wellness Daily Logs", "group": "Health", "date_col": "date"},
    {"table": "medications", "label": "Medications", "group": "Health", "date_col": ""},
    {"table": "assignments", "label": "School Assignments", "group": "School", "date_col": "due_date"},
    {"table": "notes", "label": "Notes", "group": "Life", "date_col": ""},
    {"table": "reminders", "label": "Reminders", "group": "Life", "date_col": "due_date"},
    {"table": "routines", "label": "Routines", "group": "Life", "date_col": ""},
    {"table": "shopping_items", "label": "Shopping Items", "group": "Life", "date_col": ""},
    {"table": "vehicles", "label": "Vehicles", "group": "Life", "date_col": ""},
]

TABLE_META = {t["table"]: t for t in PROTECTABLE_TABLES}

DEFAULT_PROTECTION_SETTINGS: dict[str, Any] = {
    "auto_protect_imported_tx": False,
    "auto_protect_imported_activity": False,
    "auto_protect_actual_shifts": True,
    "locked_tables": {},
}


class RecordLockedError(Exception):
    """Raised when an edit, delete, or overwrite hits a Protected (Locked) record."""

    def __init__(self, message: str, lock_info: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.lock_info = lock_info or {}


def table_label(table_name: str) -> str:
    meta = TABLE_META.get(table_name)
    return meta["label"] if meta else table_name.replace("_", " ").title()


def get_protection_settings(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute("SELECT value FROM settings WHERE key = 'protected_rules_json'").fetchone()
    data: dict[str, Any] = {}
    if row and row["value"]:
        try:
            parsed = json.loads(row["value"])
            if isinstance(parsed, dict):
                data = parsed
        except (ValueError, TypeError):
            data = {}
    lt_raw = data.get("locked_tables")
    locked_tables = {
        str(k): bool(v)
        for k, v in (lt_raw.items() if isinstance(lt_raw, dict) else [])
        if str(k) in TABLE_META and bool(v)
    }
    return {
        "auto_protect_imported_tx": bool(data.get("auto_protect_imported_tx", False)),
        "auto_protect_imported_activity": bool(data.get("auto_protect_imported_activity", False)),
        "auto_protect_actual_shifts": bool(data.get("auto_protect_actual_shifts", True)),
        "locked_tables": locked_tables,
    }


def update_protection_settings(conn: sqlite3.Connection, body: dict[str, Any]) -> dict[str, Any]:
    cur = get_protection_settings(conn)
    for key in ("auto_protect_imported_tx", "auto_protect_imported_activity", "auto_protect_actual_shifts"):
        if key in body:
            cur[key] = body[key] in (True, 1, "1", "true", "on")
    if "locked_tables" in body and isinstance(body["locked_tables"], dict):
        cur["locked_tables"] = {
            str(k): True
            for k, v in body["locked_tables"].items()
            if str(k) in TABLE_META and v in (True, 1, "1", "true", "on")
        }
    conn.execute(
        """INSERT INTO settings (key, value) VALUES ('protected_rules_json', ?)
           ON CONFLICT(key) DO UPDATE SET value = excluded.value""",
        (json.dumps(cur),),
    )
    conn.commit()
    return cur


def _lookup_row_date(conn: sqlite3.Connection, table_name: str, record_id: int | None) -> str:
    if record_id is None:
        return ""
    meta = TABLE_META.get(table_name)
    dcol = meta["date_col"] if meta else ""
    if not dcol:
        return ""
    try:
        row = conn.execute(f"SELECT {dcol} FROM {table_name} WHERE id = ?", (int(record_id),)).fetchone()
        return str(row[0] or "")[:10] if row and row[0] else ""
    except Exception:
        return ""


def get_lock_info(
    conn: sqlite3.Connection,
    table_name: str,
    record_id: int | None = None,
    lock_date: str | None = None,
) -> dict[str, Any] | None:
    """Return lock metadata if the record, date, or whole table is Protected."""
    t = str(table_name or "").strip()
    if not t:
        return None
    if record_id is not None:
        row = conn.execute(
            "SELECT * FROM record_locks WHERE table_name = ? AND record_id = ? AND scope = 'record' LIMIT 1",
            (t, int(record_id)),
        ).fetchone()
        if row:
            return dict(row)

    d = str(lock_date or "").strip()[:10]
    if not d and record_id is not None:
        d = _lookup_row_date(conn, t, record_id)
    if d:
        row = conn.execute(
            "SELECT * FROM record_locks WHERE table_name = ? AND lock_date = ? AND scope = 'date' LIMIT 1",
            (t, d),
        ).fetchone()
        if row:
            return dict(row)

    cfg = get_protection_settings(conn)
    if cfg["locked_tables"].get(t):
        return {
            "id": 0,
            "table_name": t,
            "record_id": None,
            "scope": "table",
            "lock_date": "",
            "reason": f"All {table_label(t)} are protected against changes",
            "source": "table_rule",
            "locked_at": "",
        }
    return None


def assert_unlocked(
    conn: sqlite3.Connection,
    table_name: str,
    record_id: int | None = None,
    lock_date: str | None = None,
    action: str = "change",
) -> None:
    info = get_lock_info(conn, table_name, record_id=record_id, lock_date=lock_date)
    if not info:
        return
    lbl = table_label(table_name)
    reason = str(info.get("reason") or "Protected record").strip()
    scope = info.get("scope")
    if scope == "date":
        msg = f"Cannot {action}: {lbl} on {info.get('lock_date')} is Protected (Locked) — {reason}. Unlock it in Settings → Protected Data first."
    elif scope == "table":
        msg = f"Cannot {action}: all {lbl} are Protected (Locked). Turn off table protection in Settings → Protected Data first."
    else:
        msg = f"Cannot {action}: this {lbl} item (#{info.get('record_id')}) is Protected (Locked) — {reason}. Unlock it first to edit or delete."
    raise RecordLockedError(msg, info)


def lock_record(
    conn: sqlite3.Connection,
    table_name: str,
    record_id: int | None = None,
    *,
    scope: str = "record",
    lock_date: str = "",
    reason: str = "",
    source: str = "manual",
) -> dict[str, Any]:
    t = str(table_name or "").strip()
    if t not in TABLE_META:
        raise ValueError(f"Unsupported data type: {t}")
    sc = scope if scope in ("record", "date") else "record"
    d = str(lock_date or "").strip()[:10]
    rid = int(record_id) if (sc == "record" and record_id not in (None, "")) else None
    if sc == "record" and rid is None:
        raise ValueError("record_id is required when locking a single item.")
    if sc == "date" and not d:
        raise ValueError("lock_date (YYYY-MM-DD) is required when locking a date.")
    clean_reason = str(reason or "").strip()[:160] or (
        f"Locked {table_label(t)} for {d}" if sc == "date" else f"Protected {table_label(t)} item"
    )
    if sc == "record":
        if not d:
            d = _lookup_row_date(conn, t, rid)
        conn.execute(
            """INSERT INTO record_locks (table_name, record_id, scope, lock_date, reason, source)
               VALUES (?, ?, 'record', ?, ?, ?)
               ON CONFLICT(table_name, record_id) DO UPDATE SET
                   lock_date = excluded.lock_date,
                   reason = excluded.reason,
                   source = excluded.source,
                   locked_at = datetime('now')""",
            (t, rid, d, clean_reason, source),
        )
        row = conn.execute(
            "SELECT * FROM record_locks WHERE table_name = ? AND record_id = ? AND scope = 'record'",
            (t, rid),
        ).fetchone()
    else:
        existing = conn.execute(
            "SELECT id FROM record_locks WHERE table_name = ? AND lock_date = ? AND scope = 'date'",
            (t, d),
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE record_locks SET reason = ?, source = ?, locked_at = datetime('now') WHERE id = ?",
                (clean_reason, source, int(existing["id"])),
            )
            row = conn.execute("SELECT * FROM record_locks WHERE id = ?", (int(existing["id"]),)).fetchone()
        else:
            cur = conn.execute(
                """INSERT INTO record_locks (table_name, record_id, scope, lock_date, reason, source)
                   VALUES (?, NULL, 'date', ?, ?, ?)""",
                (t, d, clean_reason, source),
            )
            row = conn.execute("SELECT * FROM record_locks WHERE id = ?", (int(cur.lastrowid),)).fetchone()
    conn.commit()
    return dict(row) if row else {}


def unlock_by_id(conn: sqlite3.Connection, lock_id: int) -> bool:
    rc = conn.execute("DELETE FROM record_locks WHERE id = ?", (int(lock_id),))
    conn.commit()
    return int(rc.rowcount or 0) > 0


def unlock_record(conn: sqlite3.Connection, table_name: str, record_id: int | None = None, lock_date: str = "") -> int:
    t = str(table_name or "").strip()
    if record_id not in (None, ""):
        rc = conn.execute("DELETE FROM record_locks WHERE table_name = ? AND record_id = ?", (t, int(record_id)))
    elif lock_date:
        rc = conn.execute("DELETE FROM record_locks WHERE table_name = ? AND lock_date = ? AND scope = 'date'", (t, str(lock_date)[:10]))
    else:
        return 0
    conn.commit()
    return int(rc.rowcount or 0)


def list_locks(conn: sqlite3.Connection, table_name: str = "", search: str = "") -> list[dict[str, Any]]:
    params: list[Any] = []
    where = []
    if table_name:
        where.append("table_name = ?")
        params.append(table_name)
    sql = "SELECT * FROM record_locks"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY locked_at DESC, id DESC LIMIT 300"
    rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
    q = (search or "").strip().lower()
    out: list[dict[str, Any]] = []
    for r in rows:
        r["label"] = table_label(r["table_name"])
        if q:
            hay = f"{r['label']} {r['table_name']} {r.get('reason','')} {r.get('lock_date','')} {r.get('record_id','')}".lower()
            if q not in hay:
                continue
        out.append(r)
    return out


def get_locked_ids_map(conn: sqlite3.Connection, table_name: str) -> dict[int, str]:
    rows = conn.execute(
        "SELECT record_id, reason FROM record_locks WHERE table_name = ? AND scope = 'record' AND record_id IS NOT NULL",
        (table_name,),
    ).fetchall()
    return {int(r["record_id"]): str(r["reason"] or "Protected") for r in rows}
