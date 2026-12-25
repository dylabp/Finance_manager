"""Developer Mode Plans / Roadmap & GitHub Issues Sync + Quick-Link helpers.

Strictly local-first SQLite (`dev_plans`). GitHub Issues fetch uses the public
read-only REST API (no token needed for public repos); creating/closing issues
is optional when a GitHub Personal Access Token is supplied by the user.
"""

from __future__ import annotations

import json
import re
import sqlite3
import urllib.request
from typing import Any

GITHUB_REPOS: dict[str, str] = {
    "app": "dylabp/Finance_manager",
    "server": "dylabp/Life_Ledger_Server",
}

BLOCKED_SCHEMES = {"javascript", "data", "vbscript", "file", "blob", "about", "chrome", "edge"}
SAFE_SCHEME_RE = re.compile(r"^([a-z][a-z0-9+.-]{1,31}):(\/\/.*)", re.IGNORECASE)

# Popular bank / card / payment app deep-link & web presets
QUICK_LINK_PRESETS: dict[str, dict[str, str]] = {
    "Chase": {"url": "chase://", "web": "https://www.chase.com", "label": "Open Chase"},
    "Capital One": {"url": "capitalone://", "web": "https://www.capitalone.com", "label": "Open Capital One"},
    "Amex": {"url": "amex://", "web": "https://www.americanexpress.com", "label": "Open Amex"},
    "Discover": {"url": "discover://", "web": "https://www.discover.com", "label": "Open Discover"},
    "Bank of America": {"url": "bofa://", "web": "https://www.bankofamerica.com", "label": "Open BofA"},
    "Wells Fargo": {"url": "wellsfargo://", "web": "https://www.wellsfargo.com", "label": "Open Wells Fargo"},
    "Citi": {"url": "citi://", "web": "https://www.citi.com", "label": "Open Citi"},
    "Ally Bank": {"url": "https://www.ally.com", "web": "https://www.ally.com", "label": "Open Ally"},
    "SoFi": {"url": "sofi://", "web": "https://www.sofi.com", "label": "Open SoFi"},
    "US Bank": {"url": "usbank://", "web": "https://www.usbank.com", "label": "Open US Bank"},
    "PayPal": {"url": "paypal://", "web": "https://www.paypal.com", "label": "Pay w/ PayPal"},
    "Venmo": {"url": "venmo://", "web": "https://venmo.com", "label": "Pay w/ Venmo"},
    "Cash App": {"url": "cashapp://", "web": "https://cash.app", "label": "Pay w/ Cash App"},
    "Apple Card": {"url": "shoebox://", "web": "https://card.apple.com", "label": "Open Wallet / Card"},
}

STARTER_PLANS: list[dict[str, str]] = [
    {
        "title": "Quick-Pay & App Deep Links — Phase 1 (Foundation)",
        "repo": "both",
        "phase": "Phase 1 (Active)",
        "status": "done",
        "priority": "high",
        "description": "Experimental toggle + pay_url / pay_label fields on Accounts & Bills, safe URL/deep-link validator, preset chips, and '↗ Open / Pay' buttons on Desktop & Mobile.",
    },
    {
        "title": "Quick-Pay & App Deep Links — Phase 2 (Smart Auto-Match & Mobile/Desktop Pairs)",
        "repo": "both",
        "phase": "Phase 2",
        "status": "planned",
        "priority": "medium",
        "description": "Store separate mobile app deep link (e.g. chase://) and desktop web portal URL (https://chase.com) per account, auto-suggest presets from institution name, and add click-to-open directly on account cards.",
    },
    {
        "title": "Quick-Pay & App Deep Links — Phase 3 (Custom Action Menus)",
        "repo": "both",
        "phase": "Phase 3",
        "status": "future",
        "priority": "low",
        "description": "Allow multiple quick actions per bill/account (e.g. Pay, View Statement, Call Support, Support Chat) plus quick-launch shortcuts from Daily Check-In and Reminders.",
    },
    {
        "title": "iPhone Shortcuts & Apple Health — Phase 2 (Downloadable .shortcut Templates)",
        "repo": "app",
        "phase": "Phase 2",
        "status": "future",
        "priority": "medium",
        "description": "Expand Shortcuts Hub with one-tap template profiles, Heart Rate / Sleep Stage charts, and automatic daily pull on Mobile PWA launch.",
    },
    {
        "title": "Cycle Tracker — Calendar Overlay & Partner-Friendly Shared View",
        "repo": "both",
        "phase": "Backlog",
        "status": "future",
        "priority": "low",
        "description": "Optional predicted-period overlay inside the main Master Calendar and opt-in discreet partner summary sharing via Household E2EE link.",
    },
]


def is_safe_quick_link(url: str) -> tuple[bool, str]:
    s = str(url or "").strip()
    if not s:
        return True, ""
    if len(s) > 1000:
        return False, "Link is too long (max 1000 chars)."
    m = SAFE_SCHEME_RE.match(s)
    if not m:
        return False, "Link must start with https://, http://, or an app scheme like chase://."
    scheme = m.group(1).lower()
    if scheme in BLOCKED_SCHEMES:
        return False, f"Scheme '{scheme}:' is blocked for security."
    return True, s


def seed_default_plans_if_empty(conn: sqlite3.Connection) -> None:
    cnt = int(conn.execute("SELECT COUNT(*) FROM dev_plans").fetchone()[0])
    if cnt > 0:
        return
    for p in STARTER_PLANS:
        conn.execute(
            """INSERT INTO dev_plans (title, repo, phase, status, priority, description)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (p["title"], p["repo"], p["phase"], p["status"], p["priority"], p["description"]),
        )
    conn.commit()


def list_plans(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    seed_default_plans_if_empty(conn)
    rows = conn.execute(
        """SELECT * FROM dev_plans
           ORDER BY CASE status WHEN 'active' THEN 0 WHEN 'planned' THEN 1 WHEN 'future' THEN 2 ELSE 3 END,
                    CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
                    id DESC"""
    ).fetchall()
    return [dict(r) for r in rows]


def upsert_plan(conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    title = str(payload.get("title") or "").strip()[:160]
    if not title:
        raise ValueError("Plan title is required.")
    repo = str(payload.get("repo") or "app").strip().lower()
    if repo not in ("app", "server", "both"):
        repo = "app"
    status = str(payload.get("status") or "planned").strip().lower()
    if status not in ("active", "planned", "future", "done"):
        status = "planned"
    priority = str(payload.get("priority") or "medium").strip().lower()
    if priority not in ("high", "medium", "low"):
        priority = "medium"
    phase = str(payload.get("phase") or "Backlog").strip()[:40]
    desc = str(payload.get("description") or "").strip()[:4000]
    gh_num = payload.get("github_issue_num")
    gh_num_i = int(gh_num) if str(gh_num or "").isdigit() else None
    gh_url = str(payload.get("github_url") or "").strip()[:400]
    if gh_url and not gh_url.startswith(("https://", "http://")):
        gh_url = ""
    pid = payload.get("id")
    if pid:
        conn.execute(
            """UPDATE dev_plans
               SET title=?, repo=?, phase=?, status=?, priority=?, description=?,
                   github_issue_num=?, github_url=?, updated_at=datetime('now')
               WHERE id=?""",
            (title, repo, phase, status, priority, desc, gh_num_i, gh_url, int(pid)),
        )
        out_id = int(pid)
    else:
        cur = conn.execute(
            """INSERT INTO dev_plans (title, repo, phase, status, priority, description, github_issue_num, github_url)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (title, repo, phase, status, priority, desc, gh_num_i, gh_url),
        )
        out_id = int(cur.lastrowid)
    conn.commit()
    row = conn.execute("SELECT * FROM dev_plans WHERE id = ?", (out_id,)).fetchone()
    return dict(row) if row else {}


def delete_plan(conn: sqlite3.Connection, plan_id: int) -> bool:
    rc = conn.execute("DELETE FROM dev_plans WHERE id = ?", (int(plan_id),))
    conn.commit()
    return int(rc.rowcount or 0) > 0


def fetch_github_issues(repo_key: str = "all", github_token: str = "", state: str = "open") -> dict[str, Any]:
    targets = list(GITHUB_REPOS.items()) if repo_key == "all" else [(repo_key, GITHUB_REPOS[repo_key])] if repo_key in GITHUB_REPOS else []
    issues: list[dict[str, Any]] = []
    errors: list[str] = []
    st = state if state in ("open", "closed", "all") else "open"
    hdrs = {"User-Agent": "LifeLedger-Dev-Plans/6.25", "Accept": "application/vnd.github+json"}
    if github_token:
        hdrs["Authorization"] = f"Bearer {github_token.strip()}"
    for rk, full_repo in targets:
        url = f"https://api.github.com/repos/{full_repo}/issues?state={st}&per_page=30"
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=12) as resp:
                raw = json.loads(resp.read(2 * 1024 * 1024).decode("utf-8", errors="replace"))
            if isinstance(raw, list):
                for it in raw:
                    if not isinstance(it, dict) or "pull_request" in it:
                        continue
                    issues.append({
                        "repo": rk,
                        "full_repo": full_repo,
                        "number": int(it.get("number") or 0),
                        "title": str(it.get("title") or "")[:160],
                        "body": str(it.get("body") or "")[:600],
                        "state": str(it.get("state") or "open"),
                        "url": str(it.get("html_url") or ""),
                        "labels": [str(lb.get("name") or "") for lb in (it.get("labels") or []) if isinstance(lb, dict)][:5],
                        "updated_at": str(it.get("updated_at") or "")[:16].replace("T", " "),
                    })
        except Exception as exc:
            errors.append(f"{full_repo}: {str(exc)[:120]}")
    return {"ok": len(errors) < len(targets) or not targets, "issues": issues, "errors": errors}
