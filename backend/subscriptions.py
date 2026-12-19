"""Subscriptions, auto-renewals, and recurring bills auto-pull engine."""

from __future__ import annotations

import calendar
import datetime as dt
import hashlib
import sqlite3
from typing import Any

from .db import get_settings, is_liability_type, snapshot_account_balance


def _parse_date(s: str | None) -> dt.date:
    if not s:
        return dt.date.today()
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except Exception:
        return dt.date.today()


def _add_months(d: dt.date, months: int) -> dt.date:
    total = (d.month - 1) + months
    yr = d.year + total // 12
    mo = total % 12 + 1
    day = min(d.day, calendar.monthrange(yr, mo)[1])
    return dt.date(yr, mo, day)


def advance_due_date(d: dt.date, frequency: str, custom_days: int = 30) -> dt.date:
    f = (frequency or "monthly").lower()
    if f == "weekly":
        return d + dt.timedelta(days=7)
    if f == "biweekly":
        return d + dt.timedelta(days=14)
    if f == "monthly":
        return _add_months(d, 1)
    if f == "quarterly":
        return _add_months(d, 3)
    if f == "semiannual":
        return _add_months(d, 6)
    if f == "annual":
        return _add_months(d, 12)
    if f == "custom_days":
        return d + dt.timedelta(days=max(1, int(custom_days or 30)))
    return _add_months(d, 1)


def monthly_equivalent(amount: float, frequency: str, custom_days: int = 30) -> float:
    amt = float(amount or 0.0)
    f = (frequency or "monthly").lower()
    if f == "weekly":
        return amt * (52.0 / 12.0)
    if f == "biweekly":
        return amt * (26.0 / 12.0)
    if f == "monthly":
        return amt
    if f == "quarterly":
        return amt / 3.0
    if f == "semiannual":
        return amt / 6.0
    if f == "annual":
        return amt / 12.0
    if f == "custom_days":
        return amt * (30.4375 / max(1, int(custom_days or 30)))
    return amt


def frequency_label(frequency: str, custom_days: int = 30) -> str:
    f = (frequency or "monthly").lower()
    labels = {
        "weekly": "Weekly",
        "biweekly": "Biweekly",
        "monthly": "Monthly",
        "quarterly": "Quarterly",
        "semiannual": "Every 6 mo",
        "annual": "Yearly",
        "custom_days": f"Every {max(1, int(custom_days or 30))}d",
    }
    return labels.get(f, "Monthly")


def _apply_account_delta(conn: sqlite3.Connection, account_id: int | None, tx_type: str, amount: float, date_str: str) -> None:
    if not account_id or amount == 0:
        return
    row = conn.execute("SELECT type, balance FROM accounts WHERE id = ?", (account_id,)).fetchone()
    if not row:
        return
    acc_type = row["type"]
    bal = float(row["balance"] or 0.0)
    is_liab = is_liability_type(acc_type)
    if is_liab:
        # Charging a subscription on a credit card/loan increases balance owed
        delta = amount if tx_type == "expense" else -amount
        new_bal = round(max(0.0, bal + delta), 2)
    else:
        # Pulling from checking/savings/cash decreases balance
        delta = -amount if tx_type in ("expense", "payment") else amount
        new_bal = round(bal + delta, 2)
    conn.execute("UPDATE accounts SET balance = ? WHERE id = ?", (new_bal, account_id))
    snapshot_account_balance(conn, account_id, new_bal, date_str)


def _effective_charge_amount(sub: dict[str, Any], charge_date: str) -> float:
    if sub.get("status") == "trial":
        te = sub.get("trial_end_date")
        if te and charge_date <= str(te)[:10]:
            return round(float(sub.get("intro_amount") or 0.0), 2)
    base = float(sub.get("amount") or 0.0)
    if sub.get("charge_mode") == "share":
        split_n = max(1, int(sub.get("split_count") or 1))
        return round(base / split_n, 2)
    return round(base, 2)


def _post_single_charge(
    conn: sqlite3.Connection,
    sub: dict[str, Any],
    charge_date: str,
    amount: float,
    source: str = "auto",
    note: str = "",
) -> dict[str, Any] | None:
    sid = int(sub["id"])
    # Idempotency: never double-charge same subscription on same date
    exists = conn.execute(
        "SELECT id FROM subscription_charges WHERE subscription_id = ? AND charge_date = ?",
        (sid, charge_date),
    ).fetchone()
    if exists:
        return None

    tx_id = None
    acc_id = sub.get("account_id")
    tx_type = sub.get("tx_type") or "expense"
    merchant = (sub.get("vendor") or sub["name"]).strip()
    tag = "Auto-Pay" if source == "auto" else "Manual Pay"
    desc = f"{sub['name']} ({tag})"
    ihash = hashlib.sha256(f"sub|{sid}|{charge_date}|{amount:.2f}".encode("utf-8")).hexdigest()[:24]

    if amount > 0:
        # Ensure we don't collide with transactions.import_hash
        tx_exists = conn.execute("SELECT id FROM transactions WHERE import_hash = ?", (ihash,)).fetchone()
        if tx_exists:
            tx_id = tx_exists["id"]
        else:
            cur = conn.execute(
                """INSERT INTO transactions (
                    date, amount, type, category, account_id, merchant, description,
                    status, tags, is_tax_deductible, source, import_hash, notes, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'cleared', ?, 0, 'subscription', ?, ?, 0)""",
                (
                    charge_date,
                    round(amount, 2),
                    tx_type,
                    sub.get("category") or "Phone & Subscriptions",
                    acc_id,
                    merchant,
                    desc,
                    f"subscription,{'auto-pay' if source == 'auto' else 'manual-pay'}",
                    ihash,
                    note or (sub.get("notes") or ""),
                ),
            )
            tx_id = cur.lastrowid
            _apply_account_delta(conn, acc_id, tx_type, round(amount, 2), charge_date)

    ch_cur = conn.execute(
        """INSERT INTO subscription_charges (
            subscription_id, transaction_id, account_id, charge_date, amount, status, source, notes
        ) VALUES (?, ?, ?, ?, ?, 'posted', ?, ?)""",
        (sid, tx_id, acc_id, charge_date, round(amount, 2), source, note or f"{tag} charge"),
    )
    return {"charge_id": ch_cur.lastrowid, "transaction_id": tx_id, "amount": round(amount, 2), "date": charge_date}


def process_due_subscriptions(
    conn: sqlite3.Connection,
    as_of_date: dt.date | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Automatically pull all due auto-pay subscriptions/bills from their linked accounts."""
    settings = get_settings(conn)
    if not force and settings.get("auto_process_subscriptions", "true") != "true":
        return {"ok": True, "skipped": True, "reason": "Auto-pay processing is paused in Settings", "charged_count": 0, "total_amount": 0.0, "items": []}

    today = as_of_date or dt.date.today()
    today_s = today.isoformat()
    rows = [
        dict(r)
        for r in conn.execute(
            """SELECT * FROM subscriptions
            WHERE status IN ('active', 'trial') AND auto_deduct = 1 AND next_due_date <= ?
            ORDER BY next_due_date ASC, id ASC""",
            (today_s,),
        ).fetchall()
    ]

    charged_items: list[dict[str, Any]] = []
    total_amt = 0.0

    for sub in rows:
        due = _parse_date(sub["next_due_date"])
        # Cap catch-up at 12 occurrences per run to guard against typos like year 2020
        loops = 0
        last_posted = sub.get("last_charged_date")
        new_status = sub["status"]
        while due <= today and loops < 12:
            due_s = due.isoformat()
            if new_status == "trial" and sub.get("trial_end_date") and due_s > str(sub["trial_end_date"])[:10]:
                new_status = "active"
                sub["status"] = "active"
            amt = _effective_charge_amount(sub, due_s)
            res = _post_single_charge(conn, sub, due_s, amt, source="auto")
            if res:
                charged_items.append({"subscription_id": sub["id"], "name": sub["name"], **res})
                total_amt += res["amount"]
                last_posted = due_s
            due = advance_due_date(due, sub.get("frequency") or "monthly", int(sub.get("custom_days") or 30))
            loops += 1

        conn.execute(
            "UPDATE subscriptions SET next_due_date = ?, last_charged_date = ?, status = ? WHERE id = ?",
            (due.isoformat(), last_posted, new_status, sub["id"]),
        )

    conn.commit()
    return {
        "ok": True,
        "skipped": False,
        "charged_count": len(charged_items),
        "total_amount": round(total_amt, 2),
        "items": charged_items,
    }


def charge_subscription_now(
    conn: sqlite3.Connection,
    sub_id: int,
    custom_amount: float | None = None,
    charge_date: str | None = None,
    advance_due: bool = True,
    note: str = "",
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM subscriptions WHERE id = ?", (sub_id,)).fetchone()
    if not row:
        raise ValueError("Subscription not found.")
    sub = dict(row)
    c_date = (charge_date or dt.date.today().isoformat())[:10]
    amt = round(float(custom_amount), 2) if custom_amount is not None else _effective_charge_amount(sub, c_date)
    if amt < 0:
        raise ValueError("Charge amount cannot be negative.")
    res = _post_single_charge(conn, sub, c_date, amt, source="manual", note=note)
    if res is None:
        raise ValueError(f"Already logged a charge for '{sub['name']}' on {c_date}.")

    if advance_due:
        next_due = advance_due_date(_parse_date(sub["next_due_date"]), sub.get("frequency") or "monthly", int(sub.get("custom_days") or 30))
        new_status = "active" if sub["status"] == "trial" and (not sub.get("trial_end_date") or c_date >= str(sub["trial_end_date"])[:10]) else sub["status"]
        conn.execute(
            "UPDATE subscriptions SET next_due_date = ?, last_charged_date = ?, status = ? WHERE id = ?",
            (next_due.isoformat(), c_date, new_status, sub_id),
        )
    else:
        conn.execute("UPDATE subscriptions SET last_charged_date = ? WHERE id = ?", (c_date, sub_id))

    conn.commit()
    return {"ok": True, "name": sub["name"], **res}
