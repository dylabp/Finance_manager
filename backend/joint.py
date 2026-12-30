"""Household / Joint Accounts & Shared Spaces across ALL LifeLedger modules.

Zero breaking changes to existing tables: stores household members in
`household_members` and per-record ownership/split tags in `joint_scopes`.
Applies cleanly to finance, shopping, reminders, routines, health, vehicles,
notes, disc golf, running, work, and school.
"""

from __future__ import annotations

import sqlite3
from typing import Any

JOINT_TABLES: list[dict[str, str]] = [
    {"table": "accounts", "label": "Accounts & Balances", "group": "Finance"},
    {"table": "transactions", "label": "Transactions", "group": "Finance"},
    {"table": "subscriptions", "label": "Bills & Subscriptions", "group": "Finance"},
    {"table": "goals", "label": "Savings Goals", "group": "Finance"},
    {"table": "budgets", "label": "Budgets", "group": "Finance"},
    {"table": "holdings", "label": "Investments", "group": "Finance"},
    {"table": "credit_scores", "label": "Credit Scores", "group": "Finance"},
    {"table": "shopping_lists", "label": "Shopping Lists", "group": "Home & Daily"},
    {"table": "shopping_items", "label": "Shopping Items", "group": "Home & Daily"},
    {"table": "shopping_prices", "label": "Shopping Price History", "group": "Home & Daily"},
    {"table": "shopping_trips", "label": "Shopping Trips", "group": "Home & Daily"},
    {"table": "reminders", "label": "Reminders", "group": "Home & Daily"},
    {"table": "routines", "label": "Routines", "group": "Home & Daily"},
    {"table": "notes", "label": "Notes", "group": "Home & Daily"},
    {"table": "vehicles", "label": "Vehicles", "group": "Life"},
    {"table": "upkeep_items", "label": "Upkeep & Maintenance", "group": "Life"},
    {"table": "appointments", "label": "Appointments", "group": "Life"},
    {"table": "assignments", "label": "School Assignments", "group": "School"},
    {"table": "jobs", "label": "Jobs & Employers", "group": "Work & Pay"},
    {"table": "work_shifts", "label": "Work Shifts", "group": "Work & Pay"},
    {"table": "paystubs", "label": "Paystubs", "group": "Work & Pay"},
    {"table": "spark_entries", "label": "Spark / Gig Entries", "group": "Work & Pay"},
    {"table": "runs", "label": "Runs", "group": "Fitness & Hobbies"},
    {"table": "disc_golf_rounds", "label": "Disc Golf Rounds", "group": "Fitness & Hobbies"},
    {"table": "medications", "label": "Medications", "group": "Health"},
    {"table": "wellness_daily", "label": "Wellness Daily", "group": "Health"},
]

JOINT_TABLE_SET = {t["table"] for t in JOINT_TABLES}
LIABILITY_TYPES = {"credit_card", "pay_in_4", "student_loan", "car_loan", "loan", "auto_loan", "mortgage", "debt", "personal_loan"}


def list_members(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM household_members WHERE is_active = 1 ORDER BY is_primary DESC, id ASC"
    ).fetchall()
    return [dict(r) for r in rows]


def add_member(conn: sqlite3.Connection, body: dict[str, Any]) -> dict[str, Any]:
    name = str(body.get("name") or "").strip()[:60]
    if not name:
        raise ValueError("Member name is required.")
    role = str(body.get("role") or "Partner").strip()[:32]
    emoji = str(body.get("emoji") or "👤").strip()[:8]
    color = str(body.get("color") or "#3b82f6").strip()[:16]
    default_split = max(0.0, min(100.0, float(body.get("default_split_pct") if body.get("default_split_pct") not in (None, "") else 50.0)))
    is_primary = 1 if body.get("is_primary") in (True, 1, "1", "true") else 0
    existing_cnt = int(conn.execute("SELECT COUNT(*) FROM household_members WHERE is_active = 1").fetchone()[0])
    if existing_cnt == 0:
        is_primary = 1
    cur = conn.execute(
        """INSERT INTO household_members (name, role, emoji, color, default_split_pct, is_primary, is_active)
           VALUES (?, ?, ?, ?, ?, ?, 1)""",
        (name, role, emoji, color, default_split, is_primary),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM household_members WHERE id = ?", (int(cur.lastrowid),)).fetchone()
    return dict(row) if row else {}


def update_member(conn: sqlite3.Connection, member_id: int, body: dict[str, Any]) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM household_members WHERE id = ?", (int(member_id),)).fetchone()
    if not row:
        raise ValueError("Household member not found.")
    cur = dict(row)
    name = str(body.get("name") if "name" in body else cur["name"]).strip()[:60]
    if not name:
        raise ValueError("Member name is required.")
    role = str(body.get("role") if "role" in body else cur["role"]).strip()[:32] or "Partner"
    emoji = str(body.get("emoji") if "emoji" in body else cur["emoji"]).strip()[:8] or "👤"
    color = str(body.get("color") if "color" in body else cur["color"]).strip()[:16] or "#3b82f6"
    raw_sp = body.get("default_split_pct") if "default_split_pct" in body else cur["default_split_pct"]
    default_split = max(0.0, min(100.0, float(raw_sp if raw_sp not in (None, "") else 50.0)))
    is_primary = int(bool(body.get("is_primary"))) if "is_primary" in body else int(cur.get("is_primary") or 0)
    if is_primary:
        conn.execute("UPDATE household_members SET is_primary = 0 WHERE id != ?", (int(member_id),))
    conn.execute(
        """UPDATE household_members
           SET name = ?, role = ?, emoji = ?, color = ?, default_split_pct = ?, is_primary = ?
           WHERE id = ?""",
        (name, role, emoji, color, default_split, is_primary, int(member_id)),
    )
    conn.commit()
    out = conn.execute("SELECT * FROM household_members WHERE id = ?", (int(member_id),)).fetchone()
    return dict(out) if out else {}


def list_records_for_table(conn: sqlite3.Connection, table_name: str, limit: int = 200) -> list[dict[str, Any]]:
    t = str(table_name or "").strip()
    if t not in JOINT_TABLE_SET:
        raise ValueError(f"Unsupported table: {t}")
    cols = {r[1] for r in conn.execute(f'PRAGMA table_info("{t}")').fetchall()}
    if not cols:
        return []
    label_candidates = ["name", "title", "merchant", "description", "employer", "course_name", "course", "medication_name", "date", "notes"]
    sub_candidates = ["category", "type", "amount", "balance", "frequency", "role", "due_date", "date", "status"]
    label_col = next((c for c in label_candidates if c in cols), None)
    sub_col = next((c for c in sub_candidates if c in cols and c != label_col), None)
    sel = ["id"]
    if label_col:
        sel.append(label_col)
    if sub_col:
        sel.append(sub_col)
    rows = conn.execute(f'SELECT {", ".join(sel)} FROM "{t}" ORDER BY id DESC LIMIT ?', (max(1, min(300, int(limit))),)).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        lbl = str(r[label_col] or "").strip() if label_col else ""
        if not lbl:
            lbl = f"{t} #{r['id']}"
        sub = str(r[sub_col] or "").strip() if (sub_col and r[sub_col] is not None) else ""
        out.append({"id": int(r["id"]), "label": lbl[:72], "sub": sub[:40]})
    return out


def delete_member(conn: sqlite3.Connection, member_id: int) -> bool:
    conn.execute("DELETE FROM joint_scopes WHERE member_id = ?", (int(member_id),))
    rc = conn.execute("DELETE FROM household_members WHERE id = ?", (int(member_id),))
    conn.commit()
    return int(rc.rowcount or 0) > 0


def set_scope(
    conn: sqlite3.Connection,
    table_name: str,
    record_id: int,
    scope: str = "joint",
    member_id: int | None = None,
    split_pct: float = 50.0,
) -> dict[str, Any]:
    t = str(table_name or "").strip()
    if t not in JOINT_TABLE_SET:
        raise ValueError(f"Unsupported table for joint/shared tagging: {t}")
    sc = str(scope or "joint").strip().lower()
    if sc not in ("personal", "joint", "member"):
        raise ValueError("scope must be 'personal', 'joint', or 'member'.")
    rid = int(record_id)
    mid = int(member_id) if (sc == "member" and member_id not in (None, "")) else None
    sp = max(0.0, min(100.0, float(split_pct if split_pct not in (None, "") else 50.0)))
    conn.execute(
        """INSERT INTO joint_scopes (table_name, record_id, scope, member_id, split_pct, updated_at)
           VALUES (?, ?, ?, ?, ?, datetime('now'))
           ON CONFLICT(table_name, record_id) DO UPDATE SET
               scope = excluded.scope,
               member_id = excluded.member_id,
               split_pct = excluded.split_pct,
               updated_at = datetime('now')""",
        (t, rid, sc, mid, sp),
    )
    conn.commit()
    row = conn.execute(
        "SELECT * FROM joint_scopes WHERE table_name = ? AND record_id = ?",
        (t, rid),
    ).fetchone()
    return dict(row) if row else {}


def list_scopes(conn: sqlite3.Connection, table_name: str = "") -> list[dict[str, Any]]:
    if table_name:
        rows = conn.execute(
            "SELECT * FROM joint_scopes WHERE table_name = ? ORDER BY updated_at DESC, id DESC LIMIT 500",
            (table_name,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM joint_scopes ORDER BY updated_at DESC, id DESC LIMIT 500"
        ).fetchall()
    return [dict(r) for r in rows]


def clear_scope(conn: sqlite3.Connection, table_name: str, record_id: int) -> bool:
    rc = conn.execute(
        "DELETE FROM joint_scopes WHERE table_name = ? AND record_id = ?",
        (str(table_name or "").strip(), int(record_id)),
    )
    conn.commit()
    return int(rc.rowcount or 0) > 0


def compute_joint_summary(conn: sqlite3.Connection) -> dict[str, Any]:
    members = list_members(conn)
    scopes = list_scopes(conn)
    by_key = {(s["table_name"], int(s["record_id"])): s for s in scopes}

    # Resolve human-readable labels for tagged scopes so the UI never shows bare IDs
    label_cache: dict[tuple[str, int], str] = {}
    needed_tables = {str(s["table_name"]) for s in scopes if s.get("table_name") in JOINT_TABLE_SET}
    for tn in needed_tables:
        try:
            for rec in list_records_for_table(conn, tn, limit=300):
                label_cache[(tn, rec["id"])] = rec["label"]
        except Exception:
            pass
    enriched_scopes: list[dict[str, Any]] = []
    for s in scopes:
        d = dict(s)
        d["record_label"] = label_cache.get((str(s["table_name"]), int(s["record_id"])), f"Item #{s['record_id']}")
        enriched_scopes.append(d)

    # Joint accounts total
    joint_cash = 0.0
    joint_debt = 0.0
    joint_acc_count = 0
    for r in conn.execute("SELECT id, type, balance FROM accounts").fetchall():
        sc = by_key.get(("accounts", int(r["id"])))
        if not sc or sc["scope"] != "joint":
            continue
        joint_acc_count += 1
        bal = float(r["balance"] or 0)
        if str(r["type"] or "").lower() in LIABILITY_TYPES:
            joint_debt += abs(bal)
        else:
            joint_cash += bal

    # Joint monthly bills
    joint_bills_mo = 0.0
    joint_bills_count = 0
    for r in conn.execute("SELECT id, amount, frequency, status FROM subscriptions").fetchall():
        sc = by_key.get(("subscriptions", int(r["id"])))
        if not sc or sc["scope"] != "joint":
            continue
        if str(r["status"] or "active") != "active":
            continue
        joint_bills_count += 1
        amt = float(r["amount"] or 0)
        freq = str(r["frequency"] or "monthly").lower()
        if freq == "weekly":
            amt *= 4.33
        elif freq == "biweekly":
            amt *= 2.17
        elif freq in ("annual", "yearly"):
            amt /= 12.0
        elif freq == "quarterly":
            amt /= 3.0
        joint_bills_mo += amt

    # Joint 30d spending
    joint_spend_30d = 0.0
    for r in conn.execute(
        "SELECT id, amount, type FROM transactions WHERE date >= date('now', '-30 days')"
    ).fetchall():
        sc = by_key.get(("transactions", int(r["id"])))
        if not sc or sc["scope"] != "joint":
            continue
        if str(r["type"] or "").lower() in ("expense", "payment", "bill"):
            joint_spend_30d += abs(float(r["amount"] or 0))

    # Counts across other shared areas
    counts_by_table: dict[str, int] = {}
    member_counts: dict[str, int] = {}
    for s in scopes:
        if s["scope"] == "joint":
            counts_by_table[s["table_name"]] = counts_by_table.get(s["table_name"], 0) + 1
        elif s["scope"] == "member" and s.get("member_id") is not None:
            mk = str(s["member_id"])
            member_counts[mk] = member_counts.get(mk, 0) + 1

    split_ratio = 50.0
    if members:
        split_ratio = float(members[0].get("default_split_pct") or 50.0)

    return {
        "members": members,
        "member_count": len(members),
        "tables": JOINT_TABLES,
        "scopes": enriched_scopes,
        "joint_counts": counts_by_table,
        "member_counts": member_counts,
        "total_joint_items": sum(counts_by_table.values()),
        "finance": {
            "joint_cash": round(joint_cash, 2),
            "joint_debt": round(joint_debt, 2),
            "joint_net": round(joint_cash - joint_debt, 2),
            "joint_accounts": joint_acc_count,
            "joint_bills_monthly": round(joint_bills_mo, 2),
            "joint_bills_count": joint_bills_count,
            "joint_spend_30d": round(joint_spend_30d, 2),
            "primary_share_bills": round(joint_bills_mo * (split_ratio / 100.0), 2),
            "partner_share_bills": round(joint_bills_mo * ((100.0 - split_ratio) / 100.0), 2),
            "primary_share_spend_30d": round(joint_spend_30d * (split_ratio / 100.0), 2),
            "partner_share_spend_30d": round(joint_spend_30d * ((100.0 - split_ratio) / 100.0), 2),
        },
    }
