"""Automatic safe repairs: small problems fix themselves, with no button.

Only fixes that remove nothing real and keep every record are allowed here. Merging accounts, round repair,
gig de-duplication and similar tools that change what you can see stay manual in Settings > Repair.

Steps (all idempotent):
  1. relink lost bank links, fold same-account twin rows from different connections, fill missing last-four digits
     (``plaid_sync.heal_plaid_links``);
  2. clear a connection error that only means "this bank has no transactions" (``plaid_repair._reset_consent_errors``);
  3. drop leftover investment rows whose account was deleted when an identical row is already on a live account, and
     re-home the rest by the one account that holds the security (``plaid_repair._rehome_orphans``, no backup files).

When something would change, a safety backup is written first (at most once a day), then the run is applied and
logged in ``auto_repair_log`` (last 20 runs). Switch: ``feature_auto_repair_enabled`` (default on).
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
from typing import Any

LOG_KEY = "auto_repair_log"
ENABLED_KEY = "feature_auto_repair_enabled"
BACKUP_DAY_KEY = "auto_repair_backup_day"
MAX_LOG = 20


def _get(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return str(row[0]) if row and row[0] is not None else default


def _put(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))


def is_enabled(conn: sqlite3.Connection) -> bool:
    return _get(conn, ENABLED_KEY, "true").strip().lower() != "false"


def read_log(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    try:
        data = json.loads(_get(conn, LOG_KEY, "[]") or "[]")
        return [d for d in data if isinstance(d, dict)] if isinstance(data, list) else []
    except (ValueError, TypeError):
        return []


def _plaid_tables_present(conn: sqlite3.Connection) -> bool:
    have = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()}
    return {"plaid_enrollments", "plaid_accounts", "transactions"} <= have


def _apply_steps(conn: sqlite3.Connection) -> dict[str, Any]:
    """Run every safe step inside the open transaction and describe what changed. Does not commit."""
    from .plaid_repair import _reset_consent_errors, _rehome_orphans
    from .plaid_sync import heal_plaid_links

    healed = heal_plaid_links(conn)
    statuses = _reset_consent_errors(conn)
    orphans = _rehome_orphans(conn, [])
    changes = {
        "dangling_cleared": int(healed.get("dangling_cleared") or 0),
        "masks_filled": int(healed.get("masks_filled") or 0),
        "twins_folded": int(healed.get("twins_collapsed") or 0),
        "relinked": int(healed.get("relinked") or 0),
        "connections_reset": len(statuses),
        "orphans_dropped": int(orphans.get("duplicates_removed") or 0) + int(orphans.get("content_duplicates_removed") or 0)
        + int(orphans.get("ira_duplicates_removed") or 0),
        "orphans_rehomed": int(orphans.get("rehomed") or 0) + int(orphans.get("rehomed_by_holding") or 0) + int(orphans.get("ira_rehomed") or 0),
    }
    return changes


def run_safe_repairs(conn: sqlite3.Connection, *, source: str = "sync", take_backup: bool = True) -> dict[str, Any]:
    """Apply the safe fixes. Never raises: a problem here must not break a sync or startup."""
    try:
        if not is_enabled(conn):
            return {"ok": True, "ran": False, "reason": "disabled", "changed": False}
        if not _plaid_tables_present(conn):
            return {"ok": True, "ran": False, "reason": "no_tables", "changed": False}
        conn.rollback()
        probe = _apply_steps(conn)
        changed = any(v for v in probe.values())
        conn.rollback()  # the probe changes nothing
        if not changed:
            return {"ok": True, "ran": True, "changed": False, "changes": probe}

        backup_file = ""
        today = dt.date.today().isoformat()
        if take_backup and _get(conn, BACKUP_DAY_KEY) != today:
            try:
                from .auto_backup import run_auto_backup
                backup_file = (run_auto_backup(reason="pre-auto-repair", force=True) or {}).get("filename") or ""
            except Exception:
                backup_file = ""
            if not backup_file:
                return {"ok": True, "ran": True, "changed": False, "skipped": "backup_failed", "changes": probe}
            _put(conn, BACKUP_DAY_KEY, today)
            conn.commit()

        changes = _apply_steps(conn)
        log = read_log(conn)
        log.insert(0, {"at": dt.datetime.now().isoformat(timespec="seconds"), "source": source, "changes": {k: v for k, v in changes.items() if v}, "backup": backup_file})
        _put(conn, LOG_KEY, json.dumps(log[:MAX_LOG]))
        conn.commit()
        return {"ok": True, "ran": True, "changed": True, "changes": changes, "backup_file": backup_file}
    except Exception as exc:  # pragma: no cover - defensive
        try:
            conn.rollback()
        except Exception:
            pass
        return {"ok": False, "ran": False, "changed": False, "error": str(exc)[:300]}
