"""Long-Term Financial Plans backend CRUD & live data integration helpers.

Stores plans in `financial_plans` and line items/milestones in `financial_plan_items`.
Both tables are included in `BACKUP_TABLES` so Desktop <-> Mobile PWA E2EE Cloud Sync
automatically syncs every plan across devices with zero server changes.
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
from typing import Any

VALID_PLAN_TYPES = {
    "debt_payoff",
    "school_financing",
    "car_purchase",
    "savings",
    "home_purchase",
    "retirement",
    "custom",
}
VALID_ITEM_KINDS = {
    "milestone",
    "debt",
    "income",
    "expense",
    "funding",
    "tuition",
    "scholarship",
    "grant",
    "loan",
    "scenario",
}
DEBT_ACCOUNT_TYPES = {"credit_card", "auto_loan", "student_loan", "personal_loan", "mortgage", "pay_in_4", "loan", "debt", "medical_debt"}


def _clean_ids_json(raw: Any) -> str:
    if isinstance(raw, list):
        arr = [int(x) for x in raw if str(x).isdigit()]
    elif isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            arr = [int(x) for x in parsed if str(x).isdigit()] if isinstance(parsed, list) else []
        except Exception:
            arr = []
    else:
        arr = []
    return json.dumps(sorted(set(arr)))


def list_plans_bundle(conn: sqlite3.Connection) -> dict[str, Any]:
    plans = [
        dict(r)
        for r in conn.execute(
            """SELECT * FROM financial_plans
               ORDER BY CASE status WHEN 'active' THEN 0 WHEN 'draft' THEN 1 WHEN 'paused' THEN 2 ELSE 3 END,
                        id DESC"""
        ).fetchall()
    ]
    items_all = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM financial_plan_items ORDER BY sort_order ASC, id ASC"
        ).fetchall()
    ]
    by_plan: dict[int, list[dict[str, Any]]] = {}
    for it in items_all:
        by_plan.setdefault(int(it["plan_id"]), []).append(it)
    for p in plans:
        p["items"] = by_plan.get(int(p["id"]), [])

    accounts = [dict(r) for r in conn.execute("SELECT id, name, type, balance, apr, monthly_payment, credit_limit, is_active FROM accounts WHERE is_active = 1").fetchall()]
    goals = [dict(r) for r in conn.execute("SELECT id, name, target_amount, current_amount, target_date FROM goals").fetchall()]
    cut = (dt.date.today() - dt.timedelta(days=30)).isoformat()
    txns = [dict(r) for r in conn.execute("SELECT date, type, amount, is_transfer FROM transactions WHERE date >= ?", (cut,)).fetchall()]
    subs = [dict(r) for r in conn.execute("SELECT amount, frequency, charge_mode, split_count, status, tx_type FROM subscriptions WHERE status = 'active'").fetchall()]
    return {
        "plans": plans,
        "accounts": accounts,
        "goals": goals,
        "recent_transactions": txns,
        "active_subscriptions": subs,
    }


def upsert_plan(conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    name = str(payload.get("name") or "").strip()[:140]
    if not name:
        raise ValueError("Plan name is required.")
    ptype = str(payload.get("plan_type") or "savings").strip().lower()
    if ptype not in VALID_PLAN_TYPES:
        ptype = "custom"
    depth = "advanced" if str(payload.get("depth_mode") or "basic").strip().lower() == "advanced" else "basic"
    status = str(payload.get("status") or "active").strip().lower()
    if status not in ("active", "draft", "paused", "completed"):
        status = "active"
    strategy = "snowball" if str(payload.get("payoff_strategy") or "avalanche").strip().lower() == "snowball" else "avalanche"
    start_date = str(payload.get("start_date") or dt.date.today().isoformat()).strip()[:10]
    target_date = str(payload.get("target_date") or "").strip()[:10]
    horizon = max(1, min(480, int(float(payload.get("horizon_months") or 36))))
    loan_term = max(12, min(480, int(float(payload.get("loan_term_months") or 60))))
    linked_ids = _clean_ids_json(payload.get("linked_account_ids"))
    linked_goal = int(payload["linked_goal_id"]) if str(payload.get("linked_goal_id") or "").isdigit() else None
    auto_sync = 0 if str(payload.get("auto_sync_balances", 1)).lower() in ("0", "false", "no") else 1
    color = str(payload.get("color_hex") or "#10b981").strip()[:16]
    icon = str(payload.get("icon") or "🗺️").strip()[:12]
    notes = str(payload.get("notes") or "").strip()[:4000]

    vals = (
        name,
        ptype,
        depth,
        status,
        horizon,
        start_date,
        target_date,
        max(0.0, float(payload.get("target_amount") or 0)),
        max(0.0, float(payload.get("starting_amount") or 0)),
        max(0.0, float(payload.get("monthly_contribution") or 0)),
        max(0.0, min(100.0, float(payload.get("apr_pct") or 0))),
        max(0.0, min(30.0, float(payload.get("inflation_pct") or 0))),
        max(0.0, min(40.0, float(payload.get("tax_fees_pct") or 0))),
        strategy,
        max(0.0, float(payload.get("down_payment") or 0)),
        max(0.0, float(payload.get("trade_in_value") or 0)),
        loan_term,
        linked_ids,
        linked_goal,
        auto_sync,
        notes,
        color,
        icon,
    )

    pid = payload.get("id")
    if pid and str(pid).isdigit():
        conn.execute(
            """UPDATE financial_plans SET
               name=?, plan_type=?, depth_mode=?, status=?, horizon_months=?, start_date=?, target_date=?,
               target_amount=?, starting_amount=?, monthly_contribution=?, apr_pct=?, inflation_pct=?,
               tax_fees_pct=?, payoff_strategy=?, down_payment=?, trade_in_value=?, loan_term_months=?,
               linked_account_ids=?, linked_goal_id=?, auto_sync_balances=?, notes=?, color_hex=?, icon=?,
               updated_at=datetime('now')
               WHERE id=?""",
            (*vals, int(pid)),
        )
        out_id = int(pid)
    else:
        cur = conn.execute(
            """INSERT INTO financial_plans (
               name, plan_type, depth_mode, status, horizon_months, start_date, target_date,
               target_amount, starting_amount, monthly_contribution, apr_pct, inflation_pct,
               tax_fees_pct, payoff_strategy, down_payment, trade_in_value, loan_term_months,
               linked_account_ids, linked_goal_id, auto_sync_balances, notes, color_hex, icon
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            vals,
        )
        out_id = int(cur.lastrowid)
    conn.commit()
    row = conn.execute("SELECT * FROM financial_plans WHERE id = ?", (out_id,)).fetchone()
    return dict(row) if row else {}


def delete_plan(conn: sqlite3.Connection, plan_id: int) -> bool:
    rc = conn.execute("DELETE FROM financial_plans WHERE id = ?", (int(plan_id),))
    conn.commit()
    return int(rc.rowcount or 0) > 0


def duplicate_plan(conn: sqlite3.Connection, plan_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM financial_plans WHERE id = ?", (int(plan_id),)).fetchone()
    if not row:
        raise ValueError("Plan not found.")
    data = dict(row)
    data.pop("id", None)
    data["name"] = f"{data['name']} (Copy)"[:140]
    new_plan = upsert_plan(conn, data)
    items = conn.execute("SELECT * FROM financial_plan_items WHERE plan_id = ? ORDER BY sort_order, id", (int(plan_id),)).fetchall()
    for it in items:
        d = dict(it)
        d.pop("id", None)
        d["plan_id"] = int(new_plan["id"])
        upsert_plan_item(conn, int(new_plan["id"]), d)
    return new_plan


def upsert_plan_item(conn: sqlite3.Connection, plan_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    title = str(payload.get("title") or "").strip()[:140]
    if not title:
        raise ValueError("Item title is required.")
    kind = str(payload.get("kind") or "milestone").strip().lower()
    if kind not in VALID_ITEM_KINDS:
        kind = "milestone"
    linked_acc = int(payload["linked_account_id"]) if str(payload.get("linked_account_id") or "").isdigit() else None
    done = 1 if payload.get("is_completed") else 0
    vals = (
        kind,
        title,
        float(payload.get("amount") or 0),
        float(payload.get("monthly_amount") or 0),
        max(0.0, min(100.0, float(payload.get("apr_pct") or 0))),
        str(payload.get("target_date") or "").strip()[:10],
        linked_acc,
        done,
        int(float(payload.get("sort_order") or 0)),
        str(payload.get("notes") or "").strip()[:1000],
    )
    iid = payload.get("id")
    if iid and str(iid).isdigit():
        conn.execute(
            """UPDATE financial_plan_items SET
               kind=?, title=?, amount=?, monthly_amount=?, apr_pct=?, target_date=?,
               linked_account_id=?, is_completed=?, sort_order=?, notes=?
               WHERE id=? AND plan_id=?""",
            (*vals, int(iid), int(plan_id)),
        )
        out_id = int(iid)
    else:
        cur = conn.execute(
            """INSERT INTO financial_plan_items (
               plan_id, kind, title, amount, monthly_amount, apr_pct, target_date,
               linked_account_id, is_completed, sort_order, notes
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (int(plan_id), *vals),
        )
        out_id = int(cur.lastrowid)
    conn.execute("UPDATE financial_plans SET updated_at = datetime('now') WHERE id = ?", (int(plan_id),))
    conn.commit()
    row = conn.execute("SELECT * FROM financial_plan_items WHERE id = ?", (out_id,)).fetchone()
    return dict(row) if row else {}


def delete_plan_item(conn: sqlite3.Connection, item_id: int) -> bool:
    rc = conn.execute("DELETE FROM financial_plan_items WHERE id = ?", (int(item_id),))
    conn.commit()
    return int(rc.rowcount or 0) > 0


def import_debts_from_accounts(conn: sqlite3.Connection, plan_id: int) -> int:
    """Pull active liability accounts into a plan as linked debt items (skips already-linked)."""
    existing = {
        int(r["linked_account_id"])
        for r in conn.execute(
            "SELECT linked_account_id FROM financial_plan_items WHERE plan_id = ? AND linked_account_id IS NOT NULL",
            (int(plan_id),),
        ).fetchall()
    }
    accs = conn.execute("SELECT * FROM accounts WHERE is_active = 1").fetchall()
    added = 0
    for a in accs:
        if str(a["type"] or "").lower() not in DEBT_ACCOUNT_TYPES:
            continue
        bal = abs(float(a["balance"] or 0))
        if bal <= 0 or int(a["id"]) in existing:
            continue
        upsert_plan_item(
            conn,
            plan_id,
            {
                "kind": "debt",
                "title": str(a["name"]),
                "amount": bal,
                "monthly_amount": float(a["monthly_payment"] or max(15.0, round(bal * 0.025, 2))),
                "apr_pct": float(a["apr"] or 0),
                "linked_account_id": int(a["id"]),
            },
        )
        added += 1
    return added


def import_school_totals(conn: sqlite3.Connection, plan_id: int) -> int:
    """Pull existing school_items (costs) and school_aid (scholarships/grants/loans) into plan items."""
    existing_titles = {
        str(r["title"]).lower()
        for r in conn.execute("SELECT title FROM financial_plan_items WHERE plan_id = ?", (int(plan_id),)).fetchall()
    }
    added = 0
    for it in conn.execute("SELECT * FROM school_items").fetchall():
        title = f"{it['description']}"[:140]
        if title.lower() in existing_titles:
            continue
        cat = str(it["category"] or "tuition").lower()
        kind = "tuition" if "tuition" in cat or "fee" in cat else "expense"
        upsert_plan_item(conn, plan_id, {"kind": kind, "title": title, "amount": abs(float(it["amount"] or 0))})
        existing_titles.add(title.lower())
        added += 1
    for aid in conn.execute("SELECT * FROM school_aid").fetchall():
        title = f"{aid['name']}"[:140]
        if title.lower() in existing_titles:
            continue
        at = str(aid["aid_type"] or "scholarship").lower()
        kind = "loan" if "loan" in at else ("grant" if "grant" in at else "scholarship")
        upsert_plan_item(
            conn,
            plan_id,
            {
                "kind": kind,
                "title": title,
                "amount": abs(float(aid["amount"] or 0)),
                "apr_pct": float(aid["interest_rate"] or 0),
                "linked_account_id": aid["linked_account_id"],
            },
        )
        existing_titles.add(title.lower())
        added += 1
    return added


def create_goal_from_plan(conn: sqlite3.Connection, plan_id: int) -> dict[str, Any]:
    p = conn.execute("SELECT * FROM financial_plans WHERE id = ?", (int(plan_id),)).fetchone()
    if not p:
        raise ValueError("Plan not found.")
    tgt = float(p["down_payment"] or 0) if str(p["plan_type"]) in ("car_purchase", "home_purchase") and float(p["down_payment"] or 0) > 0 else float(p["target_amount"] or 0)
    cur = conn.execute(
        """INSERT INTO goals (name, category, target_amount, current_amount, target_date, icon, color, notes)
           VALUES (?, 'financial_plan', ?, ?, ?, ?, ?, ?)""",
        (str(p["name"]), tgt, float(p["starting_amount"] or 0), str(p["target_date"] or "") or None, str(p["icon"] or "🗺️"), str(p["color_hex"] or "#10b981"), "Created from Long-Term Financial Plan"),
    )
    gid = int(cur.lastrowid)
    conn.execute("UPDATE financial_plans SET linked_goal_id = ? WHERE id = ?", (gid, int(plan_id)))
    conn.commit()
    row = conn.execute("SELECT * FROM goals WHERE id = ?", (gid,)).fetchone()
    return dict(row) if row else {}
