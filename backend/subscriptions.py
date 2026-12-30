"""Subscriptions, auto-renewals, and recurring bills auto-pull engine."""

from __future__ import annotations

import calendar
import datetime as dt
import hashlib
import json
import re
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


def _add_months(d: dt.date, months: int, anchor_day: int | None = None) -> dt.date:
    total = (d.month - 1) + months
    yr = d.year + total // 12
    mo = total % 12 + 1
    target_day = int(anchor_day) if anchor_day and 1 <= int(anchor_day) <= 31 else d.day
    day = min(target_day, calendar.monthrange(yr, mo)[1])
    return dt.date(yr, mo, day)


def advance_due_date(
    d: dt.date,
    frequency: str,
    custom_days: int = 30,
    anchor_day: int | None = None,
) -> dt.date:
    f = (frequency or "monthly").lower()
    if f == "weekly":
        return d + dt.timedelta(days=7)
    if f == "biweekly":
        return d + dt.timedelta(days=14)
    if f == "monthly":
        return _add_months(d, 1, anchor_day)
    if f == "quarterly":
        return _add_months(d, 3, anchor_day)
    if f == "semiannual":
        return _add_months(d, 6, anchor_day)
    if f == "annual":
        return _add_months(d, 12, anchor_day)
    if f == "custom_days":
        return d + dt.timedelta(days=max(1, int(custom_days or 30)))
    return _add_months(d, 1, anchor_day)


def _bill_match_tokens(sub: dict[str, Any]) -> list[str]:
    """Return distinctive lowercase substrings for matching early bank payments to a bill/loan."""
    raws = [str(sub.get("vendor") or ""), str(sub.get("name") or "")]
    stop = {"bank", "loan", "auto", "payment", "pay", "bill", "monthly", "subscription", "insurance", "card", "credit", "service", "withdrawal", "ach", "online", "transfer", "the", "and", "for"}
    tokens: list[str] = []
    for raw in raws:
        clean = re.sub(r"[^a-z0-9\s]+", " ", raw.lower()).strip()
        clean = re.sub(r"\s+", " ", clean)
        if len(clean) >= 4 and clean not in tokens:
            tokens.append(clean)
        words = [w for w in clean.split() if len(w) >= 4 and w not in stop]
        if len(words) >= 2:
            phrase = " ".join(words[:2])
            if phrase not in tokens:
                tokens.append(phrase)
        for w in words:
            if len(w) >= 5 and w not in tokens:
                tokens.append(w)
    return tokens


def _early_window_days(frequency: str, custom_days: int = 30) -> int:
    f = (frequency or "monthly").lower()
    if f == "weekly":
        return 5
    if f == "biweekly":
        return 10
    if f == "monthly":
        return 25
    if f == "quarterly":
        return 35
    if f in ("semiannual", "annual"):
        return 45
    if f == "custom_days":
        return max(5, min(35, int(custom_days or 30) - 4))
    return 25


def _find_matching_early_payment(
    conn: sqlite3.Connection,
    sub: dict[str, Any],
    due_date: dt.date,
) -> dict[str, Any] | None:
    """Find an unlinked transaction in the current billing cycle that paid this bill early or on time."""
    sid = int(sub["id"])
    tokens = _bill_match_tokens(sub)
    if not tokens:
        return None
    freq = sub.get("frequency") or "monthly"
    win = _early_window_days(freq, int(sub.get("custom_days") or 30))
    win_start = (due_date - dt.timedelta(days=win)).isoformat()
    win_end = due_date.isoformat()
    try:  # user moved this bill's due date back once: older payments can't count for it
        _ov = load_due_overrides(conn).get(f"sub:{sid}")
        if _ov and _ov.get("date") == win_end and _ov.get("set_at") and _ov["set_at"] > win_start:
            win_start = _ov["set_at"]
    except Exception:
        pass
    exp_amt = _effective_charge_amount(sub, win_end)
    is_var = bool(sub.get("is_variable"))
    sub_acc_id = sub.get("account_id")
    extra_codes: list[str] = []
    acc_mask = ""
    if sub_acc_id:
        try:
            ar = conn.execute("SELECT name, institution, mask, COALESCE(payment_match_code, '') AS payment_match_code FROM accounts WHERE id = ?", (int(sub_acc_id),)).fetchone()
            if ar:
                for p in str(ar["payment_match_code"] or "").replace(";", ",").replace("|", ",").split(","):
                    cp = re.sub(r"\s+", " ", p.strip().lower())
                    if len(cp) >= 3 and cp not in extra_codes:
                        extra_codes.append(cp)
                acc_mask = str(ar["mask"] or "").strip().lower()
                for tk in _bill_match_tokens({"name": ar["name"] or "", "vendor": ar["institution"] or ""}):
                    if tk not in tokens:
                        tokens.append(tk)
        except Exception:
            pass

    used_tx_ids = {
        int(r[0])
        for r in conn.execute(
            "SELECT transaction_id FROM subscription_charges WHERE transaction_id IS NOT NULL"
        ).fetchall()
    }
    tx_rows = conn.execute(
        """SELECT id, date, amount, type, source, account_id, to_account_id, linked_transaction_id, merchant, description
           FROM transactions
           WHERE date >= ? AND date <= ?
             AND type IN ('expense', 'payment', 'withdrawal', 'transfer')
             AND COALESCE(source, '') != 'subscription'
           ORDER BY date DESC, id DESC""",
        (win_start, win_end),
    ).fetchall()
    tx_acc_map = {int(r["id"]): (int(r["account_id"]) if r["account_id"] is not None else -1) for r in tx_rows}

    best: dict[str, Any] | None = None
    best_score = 0
    for r in tx_rows:
        tid = int(r["id"])
        if tid in used_tx_ids:
            continue
        t_amt = abs(float(r["amount"] or 0.0))
        if t_amt <= 0:
            continue
        raw_hay = f"{r['merchant'] or ''} {r['description'] or ''}".lower()
        hay = re.sub(r"[^a-z0-9\s]+", " ", raw_hay)
        hay = re.sub(r"\s+", " ", hay)
        tok_hit = any(tok in hay for tok in tokens)
        code_hit = any(c in raw_hay for c in extra_codes)
        mask_hit = len(acc_mask) >= 4 and acc_mask in raw_hay
        same_acc = bool(sub_acc_id and r["account_id"] is not None and int(r["account_id"]) == int(sub_acc_id))
        dst_hit = bool(sub_acc_id and r["to_account_id"] is not None and int(r["to_account_id"]) == int(sub_acc_id))
        link_id = int(r["linked_transaction_id"]) if r["linked_transaction_id"] is not None else -1
        linked_hit = bool(sub_acc_id and link_id > 0 and tx_acc_map.get(link_id) == int(sub_acc_id))
        amt_tol = max(2.0, exp_amt * 0.12) if exp_amt > 0 else 0.05
        amt_close = exp_amt > 0 and abs(t_amt - exp_amt) <= amt_tol
        amt_exact = exp_amt > 0 and abs(t_amt - exp_amt) <= 0.05

        score = 0
        if dst_hit or linked_hit:
            score = 7
        elif code_hit:
            score = 6
        elif mask_hit and (is_var or amt_close or "loan" in raw_hay or "payment" in raw_hay):
            score = 5
        elif tok_hit and (is_var or amt_close):
            score = 3 + (1 if amt_exact else 0) + (1 if same_acc else 0)
        elif same_acc and amt_exact and exp_amt > 0:
            score = 2
        if score > best_score:
            best_score = score
            best = dict(r)
    return best


_RECON_SEEN: dict[str, tuple[str, float]] = {}
_RECON_MAX_AGE_S = 300.0


def _reconcile_signature(conn: sqlite3.Connection, today: dt.date) -> str:
    """Cheap fingerprint of everything reconcile_early_payments reads: changes when a transaction is added/removed
    or an active subscription's amount/dates change."""
    t = conn.execute("SELECT COUNT(*), COALESCE(MAX(id), 0) FROM transactions").fetchone()
    s = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(amount), 0), COALESCE(MIN(next_due_date), ''), COALESCE(MAX(next_due_date), ''), COALESCE(SUM(id), 0) "
        "FROM subscriptions WHERE status IN ('active', 'trial')"
    ).fetchone()
    return f"{today.isoformat()}|{tuple(t)}|{tuple(s)}"


def reconcile_early_payments_if_changed(conn: sqlite3.Connection, as_of_date: dt.date | None = None) -> dict[str, Any]:
    """Read-path friendly wrapper: My Day / Life Hub load often, and reconcile WRITES to the DB. Skip the work when nothing it
    reads has changed since the last run (new transactions or subscription edits invalidate immediately; max age 5 min)."""
    import time as _t
    today = as_of_date or dt.date.today()
    try:
        key = str(conn.execute("PRAGMA database_list").fetchone()[2])
        sig = _reconcile_signature(conn, today)
    except Exception:
        return reconcile_early_payments(conn, as_of_date=today)
    seen = _RECON_SEEN.get(key)
    now = _t.monotonic()
    if seen and seen[0] == sig and now - seen[1] < _RECON_MAX_AGE_S:
        return {"ok": True, "skipped": True, "matched_count": 0, "items": []}
    res = reconcile_early_payments(conn, as_of_date=today)
    try:
        _RECON_SEEN[key] = (_reconcile_signature(conn, today), now)  # post-write state, so our own changes don't re-trigger
    except Exception:
        pass
    return res


def reconcile_early_payments(
    conn: sqlite3.Connection,
    as_of_date: dt.date | None = None,
) -> dict[str, Any]:
    """Detect real bank/imported payments made BEFORE a bill's due date.
    Marks the cycle as paid early and advances next_due_date from the ANCHORED due date (never shifting due_day)."""
    today = as_of_date or dt.date.today()
    horizon = (today + dt.timedelta(days=30)).isoformat()
    rows = [
        dict(r)
        for r in conn.execute(
            """SELECT * FROM subscriptions
               WHERE status IN ('active', 'trial') AND next_due_date <= ?
               ORDER BY next_due_date ASC, id ASC""",
            (horizon,),
        ).fetchall()
    ]
    matched: list[dict[str, Any]] = []
    for sub in rows:
        sid = int(sub["id"])
        due = _parse_date(sub.get("next_due_date"))
        due_s = due.isoformat()
        # Skip if already reconciled for this exact anchored due date
        if str(sub.get("early_paid_for_due") or "")[:10] == due_s:
            continue
        tx = _find_matching_early_payment(conn, sub, due)
        if not tx:
            continue
        tx_date_s = str(tx["date"])[:10]
        tx_d = _parse_date(tx_date_s)
        days_early = (due - tx_d).days
        if days_early < 0:
            continue
        amt = round(abs(float(tx["amount"] or 0.0)), 2)
        src = "matched_early" if days_early > 0 else "matched"
        note = (
            f"Paid early ({days_early}d before due {due_s}) — due date kept anchored"
            if days_early > 0
            else f"Matched bank payment on due date ({due_s})"
        )
        exists = conn.execute(
            "SELECT id FROM subscription_charges WHERE subscription_id = ? AND charge_date = ?",
            (sid, tx_date_s),
        ).fetchone()
        if not exists:
            conn.execute(
                """INSERT INTO subscription_charges (
                    subscription_id, transaction_id, account_id, charge_date, amount, status, source, notes
                ) VALUES (?, ?, ?, ?, ?, 'posted', ?, ?)""",
                (sid, int(tx["id"]), tx.get("account_id"), tx_date_s, amt, src, note),
            )
        anchor_day = int(sub["due_day"]) if sub.get("due_day") else due.day
        next_due = advance_due_date(due, sub.get("frequency") or "monthly", int(sub.get("custom_days") or 30), anchor_day=anchor_day)
        new_status = "active" if sub["status"] == "trial" and (not sub.get("trial_end_date") or tx_date_s >= str(sub["trial_end_date"])[:10]) else sub["status"]
        conn.execute(
            """UPDATE subscriptions
               SET next_due_date = ?, due_day = COALESCE(due_day, ?),
                   last_charged_date = ?, early_paid_date = ?, early_paid_for_due = ?, status = ?
               WHERE id = ?""",
            (
                next_due.isoformat(),
                anchor_day if (sub.get("frequency") or "monthly").lower() in ("monthly", "quarterly", "semiannual", "annual") else None,
                tx_date_s,
                tx_date_s if days_early > 0 else sub.get("early_paid_date"),
                due_s if days_early > 0 else sub.get("early_paid_for_due"),
                new_status,
                sid,
            ),
        )
        matched.append({
            "subscription_id": sid,
            "name": sub["name"],
            "transaction_id": int(tx["id"]),
            "paid_date": tx_date_s,
            "covered_due_date": due_s,
            "next_due_date": next_due.isoformat(),
            "days_early": days_early,
            "paid_early": days_early > 0,
            "amount": amt,
        })
    rem_res = reconcile_payment_reminders(conn, as_of_date=today)
    if matched:
        conn.commit()
    return {
        "ok": True,
        "matched_count": len(matched),
        "items": matched,
        "reminders_cleared": int(rem_res.get("cleared_count") or 0),
    }


def reconcile_payment_reminders(
    conn: sqlite3.Connection,
    as_of_date: dt.date | None = None,
    force_account_id: int | None = None,
) -> dict[str, Any]:
    """Auto-clear (or advance monthly) open Reminders that match a paid credit card / loan / Pay-in-4 bill.
    `force_account_id`: the user said "this one is paid" (no transaction exists), so treat that single account as paid."""
    today = as_of_date or dt.date.today()
    pay_kw = ("pay", "payment", "due", "bill", "autopay", "auto-pay", "auto pay", "min ", "minimum", "statement")
    try:
        acc_cols = {r["name"] for r in conn.execute("PRAGMA table_info(accounts)").fetchall()}
        sel_pmc = "COALESCE(payment_match_code, '') AS payment_match_code" if "payment_match_code" in acc_cols else "'' AS payment_match_code"
        liab_accs = [
            dict(r)
            for r in conn.execute(
                f"""SELECT id, name, institution, type, balance, monthly_payment, due_day, next_due_date, mask, {sel_pmc}
                    FROM accounts
                    WHERE COALESCE(is_active, 1) = 1
                      AND type IN ('credit_card', 'car_loan', 'student_loan', 'loan', 'pay_in_4', 'mortgage')"""
            ).fetchall()
        ]
        open_rems = [
            dict(r)
            for r in conn.execute(
                "SELECT id, title, notes, due_date, repeat_rule FROM reminders WHERE COALESCE(is_completed, 0) = 0"
            ).fetchall()
        ]
    except Exception:
        return {"ok": True, "cleared_count": 0}
    if not liab_accs or not open_rems:
        return {"ok": True, "cleared_count": 0}

    cleared = 0
    for ad in liab_accs:
        if force_account_id is not None and int(ad["id"]) != int(force_account_id):
            continue
        # Determine relevant cycle due date (use next_due_date, due_day in current month, or today)
        due_d: dt.date | None = None
        if ad.get("next_due_date"):
            due_d = _parse_date(ad["next_due_date"])
        elif ad.get("due_day"):
            dd = max(1, min(31, int(ad["due_day"])))
            max_d = calendar.monthrange(today.year, today.month)[1]
            due_d = dt.date(today.year, today.month, min(dd, max_d))
        else:
            due_d = today
        forced = force_account_id is not None
        if forced:
            paid_tx = {"date": today.isoformat(), "amount": 0.0}
        else:
            paid_tx = find_account_payment_in_cycle(conn, ad, due_d, window_days=25)
        if not paid_tx:
            continue
        p_date = str(paid_tx.get("date") or today.isoformat())[:10]
        p_amt = round(abs(float(paid_tx.get("amount") or 0.0)), 2)
        acc_name_l = str(ad.get("name") or "").strip().lower()
        match_codes = [
            c.strip().lower()
            for c in str(ad.get("payment_match_code") or "").replace(";", ",").replace("|", ",").split(",")
            if len(c.strip()) >= 3
        ]
        mask_l = str(ad.get("mask") or "").strip().lower()
        if len(mask_l) >= 4:
            match_codes.append(mask_l)
        name_toks = _bill_match_tokens({"name": acc_name_l, "vendor": ad.get("institution") or ""})

        for rem in open_rems:
            rem_due = str(rem.get("due_date") or "")[:10]
            if rem_due and rem_due > (today + dt.timedelta(days=30)).isoformat():
                continue
            # Never clear a reminder already noted as cleared by this exact payment date/tx
            notes_cur = str(rem.get("notes") or "")
            if f"Auto-cleared: matched payment" in notes_cur and p_date in notes_cur:
                continue
            hay = f"{rem.get('title') or ''} {notes_cur}".lower()
            if not any(pk in hay for pk in pay_kw):
                continue
            matched_acc = (
                (len(acc_name_l) >= 4 and acc_name_l in hay)
                or any(mc in hay for mc in match_codes)
                or (len(name_toks) > 0 and any(nt in hay for nt in name_toks[:2]))
            )
            if not matched_acc:
                continue
            rr = str(rem.get("repeat_rule") or "").strip().lower()
            clear_note = (
                f"Auto-cleared: marked paid by you on {p_date} ({ad['name']})"
                if forced
                else f"Auto-cleared: matched payment ${p_amt:.2f} on {p_date} ({ad['name']})"
            )
            new_notes = f"{notes_cur}\n{clear_note}".strip() if notes_cur else clear_note
            if rr == "monthly" and rem_due:
                try:
                    rd_obj = _parse_date(rem_due)
                    nxt_rem = advance_due_date(rd_obj, "monthly", anchor_day=int(ad["due_day"]) if ad.get("due_day") else rd_obj.day).isoformat()
                    conn.execute(
                        "UPDATE reminders SET due_date = ?, notes = ?, updated_at = datetime('now') WHERE id = ?",
                        (nxt_rem, new_notes[:1000], int(rem["id"])),
                    )
                except Exception:
                    conn.execute(
                        "UPDATE reminders SET is_completed = 1, completed_at = datetime('now'), notes = ?, updated_at = datetime('now') WHERE id = ?",
                        (new_notes[:1000], int(rem["id"])),
                    )
            else:
                conn.execute(
                    "UPDATE reminders SET is_completed = 1, completed_at = datetime('now'), notes = ?, updated_at = datetime('now') WHERE id = ?",
                    (new_notes[:1000], int(rem["id"])),
                )
            cleared += 1
    if cleared:
        conn.commit()
    return {"ok": True, "cleared_count": cleared}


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
    # Always recognize real payments made early before auto-posting so we never double-charge or shift due_day
    early_res = reconcile_early_payments(conn, as_of_date=today)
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
            due = advance_due_date(
                due,
                sub.get("frequency") or "monthly",
                int(sub.get("custom_days") or 30),
                anchor_day=int(sub["due_day"]) if sub.get("due_day") else due.day,
            )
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
        "early_matched_count": int(early_res.get("matched_count") or 0),
        "early_items": early_res.get("items") or [],
        "total_amount": round(total_amt, 2),
        "items": charged_items,
    }


# ---- One-time due date overrides --------------------------------------------------------------------------
# Setting `due_date_overrides_json` = {"acc:<id>": {"date": "YYYY-MM-DD", "set_at": "YYYY-MM-DD"}, "sub:<id>": {...}}.
# The user says "this payment is due on <date>" once. While active, payments dated before `set_at` can't push it
# forward again (that is how a stale/mis-dated payment made the app skip a month). The first payment on or after
# `set_at` uses it up and the normal due-day logic takes over. Nothing is deleted; clearing it restores the old logic.

def load_due_overrides(conn: sqlite3.Connection) -> dict[str, dict[str, str]]:
    try:
        row = conn.execute("SELECT value FROM settings WHERE key = 'due_date_overrides_json'").fetchone()
        raw = json.loads(row["value"]) if row and row["value"] else {}
    except Exception:
        return {}
    out: dict[str, dict[str, str]] = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            if isinstance(v, dict) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v.get("date") or "")[:10]):
                out[str(k)] = {"date": str(v["date"])[:10], "set_at": str(v.get("set_at") or "")[:10]}
    return out


def set_due_override(conn: sqlite3.Connection, key: str, date_iso: str | None, today: dt.date | None = None) -> dict[str, dict[str, str]]:
    """Set (date_iso) or clear (None) one override and write the setting. Caller commits."""
    cur = load_due_overrides(conn)
    if date_iso:
        cur[key] = {"date": str(date_iso)[:10], "set_at": (today or dt.date.today()).isoformat()}
    else:
        cur.pop(key, None)
    # prune entries long past (a year) so the setting never grows
    cutoff = ((today or dt.date.today()) - dt.timedelta(days=370)).isoformat()
    cur = {k: v for k, v in cur.items() if v["date"] >= cutoff}
    conn.execute(
        "INSERT INTO settings (key, value) VALUES ('due_date_overrides_json', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (json.dumps(cur, separators=(",", ":")),),
    )
    return cur


def apply_due_override(conn: sqlite3.Connection, key: str, date_s: Any) -> dict[str, Any]:
    """API entry: set (valid ISO date) or clear ('' / None) an override. Re-saving the same date leaves it untouched
    (so a form that re-sends the chip's date doesn't restart the 'ignore older payments' clock). Caller commits."""
    ds = str(date_s or "").strip()[:10]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", ds):
        ds = ""
    else:
        try:
            dt.date.fromisoformat(ds)
        except ValueError:
            ds = ""
    cur = load_due_overrides(conn).get(key)
    if ds and cur and cur.get("date") == ds:
        return {"key": key, "date": ds, "changed": False}
    if not ds and not cur:
        return {"key": key, "date": "", "changed": False}
    set_due_override(conn, key, ds or None)
    return {"key": key, "date": ds, "changed": True}


def account_due_override(conn: sqlite3.Connection, account: dict[str, Any], overrides: dict[str, dict[str, str]] | None = None) -> dt.date | None:
    """The user's one-time next-payment date for a loan/card, or None when none is set or a payment since then used it up."""
    ov = (overrides if overrides is not None else load_due_overrides(conn)).get(f"acc:{int(account['id'])}")
    if not ov:
        return None
    d = dt.date.fromisoformat(ov["date"])
    set_at = ov.get("set_at") or ""
    if find_account_payment_in_cycle(conn, account, d, window_days=25, min_date=set_at or None):
        return None
    return d


def mark_account_paid(conn: sqlite3.Connection, account_id: int, today: dt.date | None = None) -> dict[str, Any]:
    """Bypass for a card / loan whose payment the app can't see (paid at another bank, autopay that never synced, ...).

    Says "this cycle is paid" WITHOUT recording a transaction, so no balance or cash-flow number moves: it sets the
    existing one-time next-due date (`due_date_overrides_json`, key `acc:<id>`) to the following month's due day and
    clears matching open Reminders. Undo = clear that date (the "x" next to "Next due ... (set by you)"). Caller commits.
    """
    today = today or dt.date.today()
    row = conn.execute("SELECT * FROM accounts WHERE id = ?", (int(account_id),)).fetchone()
    if not row:
        return {"ok": False, "error": "Account not found."}
    acc = dict(row)
    if str(acc.get("type") or "").lower() not in ("credit_card", "car_loan", "student_loan", "loan", "mortgage"):
        return {"ok": False, "error": "Only credit cards and loans with a due day can be marked paid."}
    due_day = int(acc["due_day"]) if acc.get("due_day") else 0
    cur = account_due_override(conn, acc)
    if cur is None:
        if not due_day:
            return {"ok": False, "error": "Set a Due Day on this account first, then mark it paid."}
        cur = _add_months(today.replace(day=1), 0, due_day)
    elif (cur - today).days > 20:
        # already moved forward (marked paid, or the user set a far date): don't skip another month on a double tap
        return {"ok": True, "changed": False, "next_due": cur.isoformat(), "reminders_cleared": 0}
    nxt = _add_months(cur, 1, due_day or cur.day)
    apply_due_override(conn, f"acc:{int(account_id)}", nxt.isoformat())
    rem = reconcile_payment_reminders(conn, as_of_date=today, force_account_id=int(account_id))
    return {"ok": True, "changed": True, "paid_for": cur.isoformat(), "next_due": nxt.isoformat(),
            "reminders_cleared": int(rem.get("cleared_count") or 0)}


def find_account_payment_in_cycle(
    conn: sqlite3.Connection,
    account: dict[str, Any],
    due_date: dt.date,
    window_days: int = 25,
    min_date: str | None = None,
) -> dict[str, Any] | None:
    """Detect whether a loan, credit card, or Pay-in-4 account already has a recorded payment in this billing cycle.
    `min_date` (ISO) ignores payments dated before it (used by one-time due date overrides)."""
    aid = int(account["id"])
    win_start = (due_date - dt.timedelta(days=max(7, int(window_days)))).isoformat()
    if min_date and min_date > win_start:
        win_start = min_date
    win_end = max(due_date, dt.date.today()).isoformat()
    exp_amt = abs(float(account.get("monthly_payment") or 0.0))
    tokens = _bill_match_tokens({
        "name": account.get("name") or "",
        "vendor": account.get("institution") or "",
    })
    match_codes = [
        c.strip().lower()
        for c in str(account.get("payment_match_code") or "").replace(";", ",").replace("|", ",").split(",")
        if len(c.strip()) >= 3
    ]
    acc_mask = str(account.get("mask") or "").strip().lower()
    acc_type = str(account.get("type") or "").lower()
    is_auto_loan = acc_type == "car_loan"

    rows = conn.execute(
        """SELECT id, date, amount, type, source, account_id, to_account_id, linked_transaction_id, is_transfer, merchant, description, category
           FROM transactions
           WHERE date >= ? AND date <= ?
             AND LOWER(type) IN ('payment', 'expense', 'withdrawal', 'transfer', 'refund', 'income', 'deposit')
           ORDER BY date DESC, id DESC""",
        (win_start, win_end),
    ).fetchall()
    tx_acc_map = {int(r["id"]): (int(r["account_id"]) if r["account_id"] is not None else -1) for r in rows}
    missing_links = list({
        int(r["linked_transaction_id"])
        for r in rows
        if r["linked_transaction_id"] is not None and int(r["linked_transaction_id"]) not in tx_acc_map
    })
    if missing_links:
        ph = ",".join("?" for _ in missing_links)
        for lr in conn.execute(f"SELECT id, account_id FROM transactions WHERE id IN ({ph})", tuple(missing_links)).fetchall():
            tx_acc_map[int(lr["id"])] = int(lr["account_id"]) if lr["account_id"] is not None else -1

    # A charge on this card matched with money landing elsewhere is a cash advance, not a payment toward the bill.
    adv_legs: set[int] = set()
    for r in rows:
        if str(r["category"] or "").strip().lower() == "cash advance":
            adv_legs.add(int(r["id"]))
        if (int(r["is_transfer"] or 0) == 1 and str(r["type"] or "").lower() == "expense" and r["account_id"] is not None
                and int(r["account_id"]) == aid and r["linked_transaction_id"] is not None):
            adv_legs.add(int(r["id"]))
            adv_legs.add(int(r["linked_transaction_id"]))

    best: dict[str, Any] | None = None
    best_score = 0
    for r in rows:
        if int(r["id"]) in adv_legs:
            continue
        t_amt = abs(float(r["amount"] or 0.0))
        if t_amt <= 0:
            continue
        src_id = int(r["account_id"]) if r["account_id"] is not None else -1
        dst_id = int(r["to_account_id"]) if r["to_account_id"] is not None else -1
        link_id = int(r["linked_transaction_id"]) if r["linked_transaction_id"] is not None else -1
        linked_to_aid = link_id > 0 and tx_acc_map.get(link_id) == aid
        # Never steal a payment explicitly assigned or linked to a DIFFERENT card/loan account
        if dst_id > 0 and dst_id != aid:
            continue
        if src_id != aid and not linked_to_aid and link_id > 0 and tx_acc_map.get(link_id, -1) > 0:
            continue
        typ = str(r["type"] or "").lower()
        is_xfer = int(r["is_transfer"] or 0) == 1
        # Skip plain income/deposit rows on non-liability accounts unless linked to `aid`
        if typ in ("income", "deposit") and src_id != aid and not linked_to_aid:
            continue
        raw_hay = f"{r['merchant'] or ''} {r['description'] or ''}".lower()
        hay = re.sub(r"[^a-z0-9\s]+", " ", raw_hay)
        hay = re.sub(r"\s+", " ", hay)
        cat_low = str(r["category"] or "").lower()
        amt_tol = max(2.0, exp_amt * 0.12) if exp_amt > 0 else 0.05
        amt_close = exp_amt > 0 and abs(t_amt - exp_amt) <= amt_tol
        amt_exact = exp_amt > 0 and abs(t_amt - exp_amt) <= 0.10
        tok_hit = any(tok in hay for tok in tokens)
        code_hit = any(re.sub(r"\s+", " ", mc.replace("-", " ").replace("_", " ")) in hay for mc in match_codes)
        mask_hit = len(acc_mask) >= 4 and acc_mask in raw_hay

        score = 0
        if dst_id == aid or linked_to_aid:
            score = 7
        elif code_hit:
            score = 6
        elif src_id == aid and (typ in ("payment", "refund") or is_xfer):
            score = 6
        elif mask_hit and (exp_amt <= 0 or amt_close or "loan" in raw_hay or "payment" in raw_hay or "card" in raw_hay):
            score = 5
        elif tok_hit and (exp_amt <= 0 or amt_close):
            score = 4 + (1 if amt_exact else 0)
        elif amt_exact and exp_amt > 0 and (
            typ == "payment"
            or "loan" in hay or "loan" in cat_low
            or (is_auto_loan and ("auto" in hay or "auto" in cat_low or "car" in hay or "fifth third" in hay or "capital one" in hay or "ally" in hay or "honda" in hay or "toyota" in hay or "santander" in hay))
        ):
            score = 3
        if score > best_score:
            best_score = score
            best = dict(r)
    if best:
        tx_d = _parse_date(str(best["date"])[:10])
        days_early = max(0, (due_date - tx_d).days)
        best["days_early"] = days_early
        best["paid_early"] = tx_d < due_date
        best["paid_source"] = str(best.get("source") or "manual")
    return best


def charge_subscription_now(
    conn: sqlite3.Connection,
    sub_id: int,
    custom_amount: float | None = None,
    charge_date: str | None = None,
    advance_due: bool = True,
    note: str = "",
    allow_duplicate: bool = False,
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM subscriptions WHERE id = ?", (sub_id,)).fetchone()
    if not row:
        raise ValueError("Subscription not found.")
    sub = dict(row)
    c_date = (charge_date or dt.date.today().isoformat())[:10]
    c_d = _parse_date(c_date)
    due = _parse_date(sub.get("next_due_date"))
    due_s = due.isoformat()
    anchor_day = int(sub["due_day"]) if sub.get("due_day") else due.day

    # Guard against duplicating a payment already recorded via Plaid/import/manual
    if not allow_duplicate:
        existing_tx = _find_matching_early_payment(conn, sub, due)
        if existing_tx:
            tx_date_s = str(existing_tx["date"])[:10]
            tx_d = _parse_date(tx_date_s)
            d_early = max(0, (due - tx_d).days)
            p_early = d_early > 0
            tx_amt = round(abs(float(existing_tx["amount"] or 0.0)), 2)
            tx_src = str(existing_tx.get("source") or "bank")
            link_note = f"Linked existing {tx_src} payment ({tx_date_s})" + (f" • Paid early ({d_early}d)" if p_early else "")
            if not conn.execute("SELECT id FROM subscription_charges WHERE subscription_id = ? AND charge_date = ?", (sub_id, tx_date_s)).fetchone():
                conn.execute(
                    """INSERT INTO subscription_charges (
                        subscription_id, transaction_id, account_id, charge_date, amount, status, source, notes
                    ) VALUES (?, ?, ?, ?, ?, 'posted', ?, ?)""",
                    (sub_id, int(existing_tx["id"]), existing_tx.get("account_id"), tx_date_s, tx_amt, "matched_early" if p_early else "matched", link_note),
                )
            next_due_s = due_s
            if advance_due:
                next_due = advance_due_date(due, sub.get("frequency") or "monthly", int(sub.get("custom_days") or 30), anchor_day=anchor_day)
                next_due_s = next_due.isoformat()
                conn.execute(
                    """UPDATE subscriptions
                       SET next_due_date = ?, due_day = COALESCE(due_day, ?), last_charged_date = ?,
                           early_paid_date = ?, early_paid_for_due = ?
                       WHERE id = ?""",
                    (
                        next_due_s,
                        anchor_day if (sub.get("frequency") or "monthly").lower() in ("monthly", "quarterly", "semiannual", "annual") else None,
                        tx_date_s,
                        tx_date_s if p_early else sub.get("early_paid_date"),
                        due_s if p_early else sub.get("early_paid_for_due"),
                        sub_id,
                    ),
                )
            conn.commit()
            return {
                "ok": True,
                "name": sub["name"],
                "already_existed_tx": True,
                "matched_source": tx_src,
                "transaction_id": int(existing_tx["id"]),
                "date": tx_date_s,
                "amount": tx_amt,
                "paid_early": p_early,
                "days_early": d_early,
                "kept_due_day": anchor_day,
                "next_due_date": next_due_s,
            }

    days_early = max(0, (due - c_d).days) if c_d < due else 0
    paid_early = days_early > 0
    amt = round(float(custom_amount), 2) if custom_amount is not None else _effective_charge_amount(sub, c_date)
    if amt < 0:
        raise ValueError("Charge amount cannot be negative.")
    eff_note = note.strip()
    if paid_early:
        early_tag = f"Paid early ({days_early}d before due {due_s}) — due date kept anchored"
        eff_note = f"{eff_note} • {early_tag}".strip(" •")
    res = _post_single_charge(conn, sub, c_date, amt, source=("manual_early" if paid_early else "manual"), note=eff_note)
    if res is None:
        raise ValueError(f"Already logged a charge for '{sub['name']}' on {c_date}.")

    next_due_s = due_s
    if advance_due:
        # Always advance from the ANCHORED scheduled due date, NEVER from an early payment date!
        next_due = advance_due_date(due, sub.get("frequency") or "monthly", int(sub.get("custom_days") or 30), anchor_day=anchor_day)
        next_due_s = next_due.isoformat()
        new_status = "active" if sub["status"] == "trial" and (not sub.get("trial_end_date") or c_date >= str(sub["trial_end_date"])[:10]) else sub["status"]
        conn.execute(
            """UPDATE subscriptions
               SET next_due_date = ?, due_day = COALESCE(due_day, ?), last_charged_date = ?,
                   early_paid_date = ?, early_paid_for_due = ?, status = ?
               WHERE id = ?""",
            (
                next_due_s,
                anchor_day if (sub.get("frequency") or "monthly").lower() in ("monthly", "quarterly", "semiannual", "annual") else None,
                c_date,
                c_date if paid_early else sub.get("early_paid_date"),
                due_s if paid_early else sub.get("early_paid_for_due"),
                new_status,
                sub_id,
            ),
        )
    else:
        conn.execute(
            """UPDATE subscriptions
               SET last_charged_date = ?, early_paid_date = ?, early_paid_for_due = ?
               WHERE id = ?""",
            (
                c_date,
                c_date if paid_early else sub.get("early_paid_date"),
                due_s if paid_early else sub.get("early_paid_for_due"),
                sub_id,
            ),
        )

    conn.commit()
    return {
        "ok": True,
        "name": sub["name"],
        "paid_early": paid_early,
        "days_early": days_early,
        "kept_due_day": anchor_day,
        "next_due_date": next_due_s,
        **res,
    }
