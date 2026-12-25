"""Local + Sync-Server-forwarded Personal Bug Reporter for LifeLedger Desktop.

Stores bug reports locally in SQLite so reporting works offline, and optionally
forwards them to the user's paired LifeLedger Sync Server (``POST /sync/v1/bug-reports``).
Strictly a personal issue log — never sends data to third-party services.
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
import urllib.error
import urllib.request
from typing import Any


def ensure_bug_reports_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS bug_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL DEFAULT 'desktop',
            title TEXT NOT NULL,
            severity TEXT NOT NULL DEFAULT 'normal',
            category TEXT NOT NULL DEFAULT 'general',
            steps TEXT NOT NULL DEFAULT '',
            expected TEXT NOT NULL DEFAULT '',
            actual TEXT NOT NULL DEFAULT '',
            telemetry_level TEXT NOT NULL DEFAULT 'minimal',
            telemetry_json TEXT NOT NULL DEFAULT '{}',
            status TEXT NOT NULL DEFAULT 'open',
            synced INTEGER NOT NULL DEFAULT 0,
            server_report_id INTEGER,
            sync_error TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        )"""
    )


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _serialize(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    d["synced"] = bool(d.get("synced"))
    try:
        d["telemetry"] = json.loads(d.pop("telemetry_json", "{}") or "{}")
    except Exception:
        d["telemetry"] = {}
    return d


def _forward_to_sync_server(conn: sqlite3.Connection, payload: dict[str, Any]) -> tuple[bool, int | None, str]:
    """Forward bug report to paired LifeLedger Sync Server if configured & signed in."""
    try:
        from .sync_local import get_sync_config
        cfg = get_sync_config(conn)
        server_url = str(cfg.get("server_url") or "").strip().rstrip("/")
        token = str(cfg.get("token") or "").strip()
        if not server_url or not token:
            return False, None, "Not signed in to a sync server (saved locally)."
        req = urllib.request.Request(
            f"{server_url}/sync/v1/bug-reports",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {token}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw) if raw else {}
            rid = (data.get("report") or {}).get("id")
            return True, int(rid) if rid is not None else None, ""
    except urllib.error.HTTPError as exc:
        return False, None, f"Server HTTP {exc.code}"
    except Exception as exc:
        return False, None, str(exc)[:140]


def list_local_bug_reports(conn: sqlite3.Connection, limit: int = 100) -> list[dict[str, Any]]:
    ensure_bug_reports_table(conn)
    rows = conn.execute(
        "SELECT * FROM bug_reports ORDER BY id DESC LIMIT ?",
        (max(1, min(250, int(limit))),),
    ).fetchall()
    return [_serialize(r) for r in rows]


def create_local_bug_report(conn: sqlite3.Connection, payload: dict[str, Any], forward: bool = True) -> dict[str, Any]:
    ensure_bug_reports_table(conn)
    title = str(payload.get("title") or "").strip()[:160]
    if not title:
        raise ValueError("Bug report title is required.")
    source = str(payload.get("source") or "desktop").strip().lower()
    if source not in ("desktop", "mobile", "server"):
        source = "desktop"
    severity = str(payload.get("severity") or "normal").strip().lower()
    if severity not in ("low", "normal", "high", "critical"):
        severity = "normal"
    category = str(payload.get("category") or "general").strip().lower()[:32]
    tel_lvl = str(payload.get("telemetry_level") or "minimal").strip().lower()
    if tel_lvl not in ("none", "minimal", "standard", "detailed"):
        tel_lvl = "minimal"
    tel_raw = payload.get("telemetry") if isinstance(payload.get("telemetry"), dict) else {}
    if tel_lvl == "none":
        tel_raw = {}
    steps = str(payload.get("steps") or "").strip()[:3000]
    expected = str(payload.get("expected") or "").strip()[:1500]
    actual = str(payload.get("actual") or "").strip()[:1500]
    ts = _now_iso()

    synced = 0
    srv_id = None
    sync_err = ""
    if forward:
        ok, srv_id, sync_err = _forward_to_sync_server(conn, {
            "source": source,
            "title": title,
            "severity": severity,
            "category": category,
            "steps": steps,
            "expected": expected,
            "actual": actual,
            "telemetry_level": tel_lvl,
            "telemetry": tel_raw,
        })
        synced = 1 if ok else 0

    cur = conn.execute(
        """INSERT INTO bug_reports (
            source, title, severity, category, steps, expected, actual,
            telemetry_level, telemetry_json, status, synced, server_report_id, sync_error, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?, ?, ?)""",
        (source, title, severity, category, steps, expected, actual, tel_lvl, json.dumps(tel_raw)[:16000], synced, srv_id, sync_err, ts),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM bug_reports WHERE id = ?", (int(cur.lastrowid),)).fetchone()
    return _serialize(row) if row else {}


def delete_local_bug_report(conn: sqlite3.Connection, report_id: int) -> bool:
    ensure_bug_reports_table(conn)
    row = conn.execute("SELECT id, server_report_id FROM bug_reports WHERE id = ?", (int(report_id),)).fetchone()
    if not row:
        return False
    srv_id = row["server_report_id"]
    if srv_id:
        try:
            from .sync_local import get_sync_config
            cfg = get_sync_config(conn)
            server_url = str(cfg.get("server_url") or "").strip().rstrip("/")
            token = str(cfg.get("token") or "").strip()
            if server_url and token:
                req = urllib.request.Request(
                    f"{server_url}/sync/v1/bug-reports/{int(srv_id)}",
                    headers={"Authorization": f"Bearer {token}"},
                    method="DELETE",
                )
                urllib.request.urlopen(req, timeout=5).read()
        except Exception:
            pass
    conn.execute("DELETE FROM bug_reports WHERE id = ?", (int(report_id),))
    conn.commit()
    return True
