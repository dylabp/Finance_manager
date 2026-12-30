"""Lockdown Ledger — Encrypted at-rest container for LifeLedger personal data.

Zero external dependencies. The user's passphrase & AES-256-GCM key stay strictly in browser RAM.
This module ONLY handles reading/scrubbing the chosen table groups and persisting/loading
the opaque ciphertext file (data/lockdown_ledger.enc).
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

from .db import DATA_DIR, get_conn, get_settings, update_settings

LOCKDOWN_GROUPS: dict[str, dict[str, Any]] = {
    "finance": {
        "label": "Finance & Wealth",
        "desc": "Accounts, transactions, balances, snapshots, budgets, goals, credit scores & subscriptions",
        "tables": [
            "accounts", "transactions", "transaction_merge_log", "balance_snapshots", "budgets", "goals",
            "credit_scores", "subscriptions", "subscription_charges", "holdings",
            "holding_price_history", "ira_contributions", "four01k_contributions", "four01k_holdings", "import_logs",
        ],
    },
    "income": {
        "label": "Income, Jobs & Spark",
        "desc": "Jobs, W-2 paystubs, work shifts & Walmart Spark weekly logs",
        "tables": ["jobs", "paystubs", "work_shifts", "work_time_off", "spark_entries"],
    },
    "school": {
        "label": "School & Assignments",
        "desc": "Semesters, courses, itemized costs, scholarships/aid & assignments",
        "tables": ["school_semesters", "school_items", "school_aid", "school_courses", "school_grade_categories", "school_grades", "school_requirements", "school_req_courses", "school_study_sessions", "school_lab_logs", "assignments"],
    },
    "life": {
        "label": "Life, Vehicles & Notes",
        "desc": "Vehicles, maintenance, records, odometer, upkeep, appointments, notes & reminders",
        "tables": [
            "vehicles", "vehicle_odometer_logs", "vehicle_maintenance", "vehicle_records",
            "upkeep_items", "appointments", "note_folders", "notes", "reminder_lists", "reminders",
            "planner_blocks", "planner_daily", "email_accounts", "mail_cache", "routines", "routine_steps", "routine_logs",
            "shopping_lists", "shopping_items", "shopping_prices", "shopping_trips", "household_members", "joint_scopes",
        ],
    },
    "hobbies": {
        "label": "Hobbies & Health",
        "desc": "Disc golf bag/rounds/scores, personal bests, wellness logs/workouts & running log/shoes",
        "tables": [
            "disc_golf_discs", "disc_golf_courses", "disc_golf_rounds", "disc_golf_scores",
            "saved_people", "personal_best_overrides",
            "wellness_workouts", "wellness_daily", "running_shoes", "runs", "daily_checkins",
            "medications", "medication_plans", "medication_dose_changes", "medication_logs",
        ],
    },
    "calendar": {
        "label": "Synced External Calendars",
        "desc": "iCloud / Google / Outlook / Canvas .ics feeds and synced external events",
        "tables": ["calendar_feeds", "external_events"],
    },
}

DEFAULT_SCOPES = list(LOCKDOWN_GROUPS.keys())


def get_lockdown_file() -> Path:
    return DATA_DIR / "lockdown_ledger.enc"


def parse_scopes(raw: str | list[str] | None) -> list[str]:
    if raw is None:
        return list(DEFAULT_SCOPES)
    if isinstance(raw, list):
        items = [str(x).strip().lower() for x in raw]
    else:
        items = [x.strip().lower() for x in str(raw).split(",")]
    valid = [x for x in items if x in LOCKDOWN_GROUPS]
    # Preserve order & deduplicate
    seen: set[str] = set()
    out: list[str] = []
    for k in valid:
        if k not in seen:
            seen.add(k)
            out.append(k)
    return out


def tables_for_scopes(scopes: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for sc in scopes:
        grp = LOCKDOWN_GROUPS.get(sc)
        if not grp:
            continue
        for t in grp["tables"]:
            if t not in seen:
                seen.add(t)
                out.append(t)
    return out


def get_lockdown_status() -> dict[str, Any]:
    s = get_settings()
    lfile = get_lockdown_file()
    scopes = parse_scopes(s.get("lockdown_scopes") or ",".join(DEFAULT_SCOPES))
    is_active = (s.get("lockdown_active") == "true") and lfile.is_file()
    size_kb = round(lfile.stat().st_size / 1024.0, 1) if lfile.is_file() else 0.0
    locked_at = s.get("lockdown_locked_at") or ""
    secret_kind = s.get("lockdown_secret_kind") or "passphrase"
    key_source = s.get("lockdown_key_source") or "passphrase"
    return {
        "active": is_active,
        "has_container": lfile.is_file(),
        "container_size_kb": size_kb,
        "locked_at": locked_at,
        "secret_kind": secret_kind,
        "key_source": key_source,
        "scopes": scopes,
        "groups": {k: {"label": v["label"], "desc": v["desc"], "table_count": len(v["tables"])} for k, v in LOCKDOWN_GROUPS.items()},
        "vault_note": "Safe & Vault + Passwords are always encrypted independently with AES-256-GCM.",
    }


def export_scopes_plaintext(scopes: list[str]) -> dict[str, Any]:
    """Read rows for chosen scopes so the browser can encrypt them locally in RAM."""
    valid_scopes = parse_scopes(scopes)
    if not valid_scopes:
        raise ValueError("Select at least one data group to lock down.")
    tbls = tables_for_scopes(valid_scopes)
    payload: dict[str, list[dict[str, Any]]] = {}
    total_rows = 0
    with get_conn() as conn:
        for t in tbls:
            try:
                rows = [dict(r) for r in conn.execute(f"SELECT * FROM {t}").fetchall()]
                payload[t] = rows
                total_rows += len(rows)
            except Exception:
                payload[t] = []
    return {
        "version": 1,
        "scopes": valid_scopes,
        "exported_at": dt.datetime.now().isoformat(timespec="seconds"),
        "total_rows": total_rows,
        "tables": payload,
    }


def engage_lockdown(blob: dict[str, Any]) -> dict[str, Any]:
    """Persist verified encrypted blob to data/lockdown_ledger.enc, THEN scrub chosen tables."""
    for req in ("kdf_salt", "iv", "ciphertext", "scopes"):
        if not blob.get(req):
            raise ValueError(f"Missing encrypted field: {req}")
    if blob.get("kdf_iterations") is None:
        raise ValueError("Missing encrypted field: kdf_iterations")
    valid_scopes = parse_scopes(blob["scopes"])
    if not valid_scopes:
        raise ValueError("No valid lockdown scopes provided.")

    key_source = "account_dek" if blob.get("key_source") == "account_dek" else "passphrase"
    container = {
        "app": "LifeLedger",
        "type": "lockdown_ledger_v1",
        "key_source": key_source,
        "kdf_alg": "ACCOUNT-DEK-AES-GCM" if key_source == "account_dek" else "PBKDF2-SHA256",
        "kdf_iterations": int(blob["kdf_iterations"]),
        "kdf_salt": str(blob["kdf_salt"]),
        "iv": str(blob["iv"]),
        "ciphertext": str(blob["ciphertext"]),
        "secret_kind": "account_dek" if key_source == "account_dek" else ("pin" if blob.get("secret_kind") == "pin" else "passphrase"),
        "scopes": valid_scopes,
        "locked_at": dt.datetime.now().isoformat(timespec="seconds"),
    }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = DATA_DIR / "lockdown_ledger.enc.tmp"
    final_path = get_lockdown_file()
    raw = json.dumps(container).encode("utf-8")
    tmp_path.write_bytes(raw)
    tmp_path.replace(final_path)

    # Confirm ciphertext file is readable on disk BEFORE scrubbing SQLite
    verify = json.loads(final_path.read_text(encoding="utf-8"))
    if verify.get("ciphertext") != container["ciphertext"]:
        raise RuntimeError("Lockdown container verification failed; aborting scrub.")

    tbls = tables_for_scopes(valid_scopes)
    scrubbed_rows = 0
    with get_conn() as conn:
        conn.execute("PRAGMA foreign_keys = OFF")
        try:
            for t in reversed(tbls):
                try:
                    cur = conn.execute(f"DELETE FROM {t}")
                    scrubbed_rows += max(0, cur.rowcount or 0)
                except Exception:
                    pass
            conn.commit()
        finally:
            conn.execute("PRAGMA foreign_keys = ON")

    update_settings({
        "lockdown_active": "true",
        "lockdown_scopes": ",".join(valid_scopes),
        "lockdown_locked_at": container["locked_at"],
        "lockdown_secret_kind": container["secret_kind"],
        "lockdown_key_source": container["key_source"],
    })
    return {
        "ok": True,
        "scrubbed_rows": scrubbed_rows,
        "scopes": valid_scopes,
        "key_source": container["key_source"],
        "size_kb": round(len(raw) / 1024.0, 1),
        "locked_at": container["locked_at"],
    }


def read_lockdown_blob() -> dict[str, Any]:
    lfile = get_lockdown_file()
    if not lfile.is_file():
        raise FileNotFoundError("No encrypted lockdown container found.")
    return json.loads(lfile.read_text(encoding="utf-8"))


def unlock_lockdown(decrypted_payload: dict[str, Any], keep_enabled: bool = True) -> dict[str, Any]:
    """Restore decrypted table rows into SQLite and deactivate the lockdown gate."""
    if not isinstance(decrypted_payload, dict) or not isinstance(decrypted_payload.get("tables"), dict):
        raise ValueError("Invalid decrypted payload.")
    tables = decrypted_payload["tables"]
    restored = 0
    allowed_tables = set(tables_for_scopes(DEFAULT_SCOPES))

    with get_conn() as conn:
        conn.execute("PRAGMA foreign_keys = OFF")
        try:
            for tbl, rows in tables.items():
                if tbl not in allowed_tables or not isinstance(rows, list):
                    continue
                valid_cols = {r["name"] for r in conn.execute(f'PRAGMA table_info("{tbl}")').fetchall()}
                if not valid_cols:
                    continue
                conn.execute(f'DELETE FROM "{tbl}"')
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    cols = [c for c in row.keys() if c in valid_cols]
                    if not cols:
                        continue
                    ph = ", ".join(["?"] * len(cols))
                    col_sql = ", ".join(f'"{c}"' for c in cols)
                    conn.execute(f'INSERT OR REPLACE INTO "{tbl}" ({col_sql}) VALUES ({ph})', [row[c] for c in cols])
                    restored += 1
            conn.commit()
        finally:
            conn.execute("PRAGMA foreign_keys = ON")

    lfile = get_lockdown_file()
    if lfile.is_file():
        try:
            lfile.unlink()
        except OSError:
            pass

    update_settings({
        "lockdown_active": "false",
        "lockdown_locked_at": "",
    })
    return {"ok": True, "restored_rows": restored, "keep_enabled": keep_enabled}
