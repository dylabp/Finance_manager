"""Smart Detector automations for recurring bills and alerts (opt-in, previewable, undoable).

* `auto_track_bills`   (setting `exp_auto_track_bills`): high-confidence recurring charges you haven't tracked yet become
  Bills/Subscriptions. Undo deletes only the ones that are still untouched and have no payment history.
* `auto_alert_reminders` (setting `exp_auto_alert_reminders`): high-severity fee, cashflow and life alerts become Reminders.
  Undo removes the ones you haven't completed or renamed.

Every automatic action is recorded in `detector_runs` (kind `bills` / `alerts`) with the ids it created, so a whole run can
be undone from the Automations card. Nothing here ever edits or deletes data you created yourself.
"""

from __future__ import annotations

import datetime as dt
import json
import secrets
import sqlite3
from typing import Any

from .importer import is_generic_merchant
from .smart_detectors import (
    _detect_cashflow_alerts,
    _detect_fees_and_spikes,
    _detect_life_alerts,
    _detect_recurring,
    _load_dismissals,
    accept_recurring_bill,
)

AUTO_BILL_NOTE = "Added automatically by Smart Detector"
AUTO_MAX_BILLS = 10
AUTO_MAX_REMINDERS = 10
AUTO_BILL_MIN_AMOUNT = 1.0


def _flag(conn: sqlite3.Connection, key: str) -> bool:
    try:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    except sqlite3.Error:
        return False
    return bool(row) and str(row["value"] or "").strip().lower() == "true"


def _gate(conn: sqlite3.Connection, key: str) -> bool:
    return _flag(conn, "exp_smart_detectors_enabled") and _flag(conn, key)


def _run_id(prefix: str) -> str:
    return f"{prefix}_{dt.datetime.now().strftime('%Y%m%d%H%M%S')}_{secrets.token_hex(3)}"


def _record_run(conn: sqlite3.Connection, run_id: str, kind: str, trigger: str, summary: dict[str, Any]) -> None:
    conn.execute(
        "INSERT INTO detector_runs (run_id, kind, trigger, summary_json) VALUES (?, ?, ?, ?)",
        (run_id, kind, str(trigger)[:40], json.dumps(summary)),
    )


# --------------------------------------------------------------------------- bills

def _bill_candidates(conn: sqlite3.Connection, today: dt.date | None = None) -> list[dict[str, Any]]:
    today = today or dt.date.today()
    txns = [dict(r) for r in conn.execute("SELECT * FROM transactions ORDER BY date DESC, id DESC").fetchall()]
    subs = [dict(r) for r in conn.execute("SELECT * FROM subscriptions").fetchall()]
    findings, _ = _detect_recurring(txns, subs, _load_dismissals(conn), today=today, tx_type_target="expense", kind="recurring_bill")
    return [
        f for f in findings
        if f["confidence"] == "high" and int(f["occurrences"]) >= 3 and not f["is_variable"]
        and not is_generic_merchant(f["name"]) and float(f["amount"]) >= AUTO_BILL_MIN_AMOUNT
    ]


def preview_bills(conn: sqlite3.Connection) -> dict[str, Any]:
    cands = _bill_candidates(conn)
    return {"kind": "bills", "enabled": _gate(conn, "exp_auto_track_bills"), "would_track": cands[:AUTO_MAX_BILLS],
            "counts": {"would_track": min(len(cands), AUTO_MAX_BILLS), "over_cap": max(0, len(cands) - AUTO_MAX_BILLS)}}


def auto_track_bills(conn: sqlite3.Connection, trigger: str = "sync") -> dict[str, Any]:
    try:
        if not _gate(conn, "exp_auto_track_bills"):
            return {"ok": True, "skipped": True, "count": 0}
        cands = _bill_candidates(conn)
        if not cands:
            return {"ok": True, "count": 0}
        run_id = _run_id("br")
        items: list[dict[str, Any]] = []
        for f in cands[:AUTO_MAX_BILLS]:
            sub = accept_recurring_bill(conn, {**f, "due_date_confirmed": False})
            if not sub or not sub.get("id"):
                continue
            conn.execute("UPDATE subscriptions SET notes = ? WHERE id = ?", (AUTO_BILL_NOTE, int(sub["id"])))
            items.append({"sub_id": int(sub["id"]), "name": sub["name"], "amount": float(sub["amount"]),
                          "frequency": sub["frequency"], "fingerprint": f["fingerprint"]})
        if not items:
            return {"ok": True, "count": 0}
        summary = {"count": len(items), "created": len(items), "deferred": max(0, len(cands) - AUTO_MAX_BILLS), "items": items}
        _record_run(conn, run_id, "bills", trigger, summary)
        conn.commit()
        return {"ok": True, "run_id": run_id, **summary}
    except Exception as exc:  # an automation must never break a sync
        return {"ok": False, "error": str(exc)[:160], "count": 0}


def undo_bills_run(conn: sqlite3.Connection, run_id: str, summary: dict[str, Any]) -> dict[str, Any]:
    removed = kept = 0
    for it in summary.get("items") or []:
        sub = conn.execute("SELECT * FROM subscriptions WHERE id = ?", (int(it["sub_id"]),)).fetchone()
        if not sub:
            continue
        edited = (
            str(sub["notes"] or "") != AUTO_BILL_NOTE or str(sub["name"]) != str(it["name"])
            or abs(float(sub["amount"] or 0) - float(it["amount"])) > 0.001 or str(sub["frequency"]) != str(it["frequency"])
            or str(sub["status"] or "active") != "active"
        )
        charged = conn.execute("SELECT 1 FROM subscription_charges WHERE subscription_id = ? LIMIT 1", (int(sub["id"]),)).fetchone()
        if edited or charged:
            kept += 1
            continue
        conn.execute("DELETE FROM subscriptions WHERE id = ?", (int(sub["id"]),))
        removed += 1
        # Keep it out of both the suggestions and the automation until the user restores dismissed findings.
        conn.execute("UPDATE detector_dismissals SET note = ? WHERE kind = 'recurring_bill' AND fingerprint = ?", (f"undone:{run_id}", str(it.get("fingerprint") or "")))
    return {"restored": removed, "kept": kept}


# --------------------------------------------------------------------------- alerts -> reminders

def create_alert_reminder(conn: sqlite3.Connection, title: str, due_date: str = "", notes: str = "") -> tuple[int, bool]:
    """Create a reminder unless an open one with the same title and due date exists. Returns (id, already_existed)."""
    t = str(title or "").strip()[:160]
    due = str(due_date or "").strip()[:10]
    existing = conn.execute(
        "SELECT id FROM reminders WHERE title = ? AND COALESCE(due_date, '') = ? AND is_completed = 0", (t, due)
    ).fetchone()
    if existing:
        return int(existing["id"]), True
    cur = conn.execute(
        "INSERT INTO reminders (title, notes, due_date, priority) VALUES (?, ?, ?, 1)", (t, str(notes or "").strip()[:500], due)
    )
    return int(cur.lastrowid), False


def _alert_candidates(conn: sqlite3.Connection, today: dt.date | None = None) -> list[dict[str, Any]]:
    today = today or dt.date.today()
    dismissed = _load_dismissals(conn)
    txns = [dict(r) for r in conn.execute("SELECT * FROM transactions ORDER BY date DESC, id DESC").fetchall()]
    accounts = [dict(r) for r in conn.execute("SELECT * FROM accounts").fetchall()]
    subs = [dict(r) for r in conn.execute("SELECT * FROM subscriptions").fetchall()]
    alerts = _detect_fees_and_spikes(txns, dismissed, today) + _detect_cashflow_alerts(accounts, subs, dismissed, today) + _detect_life_alerts(conn, dismissed, today)
    return [a for a in alerts if a.get("severity") == "high" and ("auto_reminded", a["fingerprint"]) not in dismissed]


def _alert_reminder_fields(a: dict[str, Any], today: dt.date) -> tuple[str, str, str]:
    return str(a.get("title") or "Smart Detector alert"), str(a.get("due_date") or a.get("date") or today.isoformat())[:10], str(a.get("detail") or "")


def preview_alerts(conn: sqlite3.Connection) -> dict[str, Any]:
    today = dt.date.today()
    cands = _alert_candidates(conn, today)
    out = []
    for a in cands[:AUTO_MAX_REMINDERS]:
        title, due, notes = _alert_reminder_fields(a, today)
        out.append({"title": title, "due_date": due, "detail": notes, "kind": a.get("kind"), "fingerprint": a["fingerprint"]})
    return {"kind": "alerts", "enabled": _gate(conn, "exp_auto_alert_reminders"), "would_remind": out,
            "counts": {"would_remind": len(out), "over_cap": max(0, len(cands) - AUTO_MAX_REMINDERS)}}


def auto_alert_reminders(conn: sqlite3.Connection, trigger: str = "sync") -> dict[str, Any]:
    try:
        if not _gate(conn, "exp_auto_alert_reminders"):
            return {"ok": True, "skipped": True, "count": 0}
        today = dt.date.today()
        cands = _alert_candidates(conn, today)
        if not cands:
            return {"ok": True, "count": 0}
        run_id = _run_id("ar")
        items: list[dict[str, Any]] = []
        for a in cands[:AUTO_MAX_REMINDERS]:
            title, due, notes = _alert_reminder_fields(a, today)
            rid, existed = create_alert_reminder(conn, title, due, notes)
            # Remember it so a reminder you complete or delete is not created again next sync.
            conn.execute("INSERT OR IGNORE INTO detector_dismissals (kind, fingerprint, note) VALUES ('auto_reminded', ?, ?)", (a["fingerprint"][:64], f"run:{run_id}"))
            if not existed:
                items.append({"reminder_id": rid, "title": title[:160]})
        if not items:
            conn.commit()
            return {"ok": True, "count": 0}
        summary = {"count": len(items), "created": len(items), "deferred": max(0, len(cands) - AUTO_MAX_REMINDERS), "items": items}
        _record_run(conn, run_id, "alerts", trigger, summary)
        conn.commit()
        return {"ok": True, "run_id": run_id, **summary}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:160], "count": 0}


def undo_alerts_run(conn: sqlite3.Connection, summary: dict[str, Any]) -> dict[str, Any]:
    removed = kept = 0
    for it in summary.get("items") or []:
        row = conn.execute("SELECT * FROM reminders WHERE id = ?", (int(it["reminder_id"]),)).fetchone()
        if not row:
            continue
        if int(row["is_completed"] or 0) or str(row["title"]) != str(it["title"]):
            kept += 1
            continue
        conn.execute("DELETE FROM reminders WHERE id = ?", (int(row["id"]),))
        removed += 1
    return {"restored": removed, "kept": kept}
