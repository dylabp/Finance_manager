"""Autonomy scale, risk tiers, and hard safety boundary for the AI assistant.

Safety guarantees enforced here at BOTH queue time and commit time, regardless
of autonomy level (even `full`):
- Never touch passwords, vault, file cabinet contents/security, API keys/tokens,
  lockdown or sync credentials, bank/email credentials, backup files, or DB
  reset/wipe actions.
- Never execute bulk deletes (more than 3 delete actions in one batch).
- Blocked attempts are recorded in `ai_action_log` with `status='blocked'`.
"""

from __future__ import annotations

import json
import re
import threading
from typing import Any

AUTONOMY_LEVELS: tuple[str, ...] = ("strict", "auto_read", "smart", "full")
RISK_TIERS: tuple[str, ...] = ("read", "low_write", "medium_write", "high_write")
WRITE_TIERS: tuple[str, ...] = ("low_write", "medium_write", "high_write")
MAX_DELETES_PER_BATCH = 3

AUTONOMY_META: dict[str, dict[str, str]] = {
    "strict": {
        "label": "Strict",
        "short": "Strict",
        "desc": "Asks before every data lookup and every change.",
    },
    "auto_read": {
        "label": "Auto-Read",
        "short": "Auto-Read",
        "desc": "Looks up your data automatically; asks before every change.",
    },
    "smart": {
        "label": "Smart Auto",
        "short": "Smart Auto",
        "desc": "Auto-applies safe low-risk adds (with backup & Undo); asks for edits, settings, money, meds, and deletes.",
    },
    "full": {
        "label": "Full Auto",
        "short": "Full Auto",
        "desc": "Auto-applies low and medium changes (with backup & Undo); still asks before money, meds, and deletes.",
    },
}

LEGACY_MODE_MAP: dict[str, str] = {
    "review_all": "auto_read",
    "auto_low_risk": "smart",
    "auto_all_non_sensitive": "full",
}

# Tables that AI writes/reads must NEVER touch at any autonomy level.
HARD_BLOCKED_TABLE_NAMES: frozenset[str] = frozenset({
    "passwords",
    "password_entries",
    "vault_items",
    "vault_files",
    "vault_config",
    "file_cabinet_blobs",
    "file_cabinet_security",
    "file_cabinet_files",
    "email_accounts",
    "plaid_enrollments",
    "plaid_accounts",
    "teller_enrollments",
    "teller_accounts",
    "record_locks",
    "sync_devices",
    "sync_tokens",
    "users",
    "sessions",
    "auth_tokens",
    "backups",
})

# Action names/substrings that must NEVER be executed by AI.
_BLOCKED_ACTION_RE = re.compile(
    r"(?:^|_)(?:wipe|reset_db|drop_table|restore_backup|delete_backup|prune_backup|"
    r"factory_reset|export_vault|unlock_vault|delete_all|bulk_delete|truncate|"
    r"vault|password|file_cabinet|cabinet_blob|lockdown_secret|sync_cred|api_key)(?:_|$)",
    re.IGNORECASE,
)

# Unambiguous secret setting substrings (matched anywhere in lowercase key).
_SECRET_KEY_SUBSTRINGS: tuple[str, ...] = (
    "token",
    "secret",
    "password",
    "passwd",
    "passphrase",
    "passcode",
    "apikey",
    "api_key",
    "private_key",
    "public_key",
    "github",
    "smtp",
    "imap",
    "vapid",
    "plaid",
    "teller",
    "lockdown",
    "verify_",
    "openai",
    "anthropic",
    "gemini",
    "ollama_api_key",
    "ai_local",
    "vault_",
    "cabinet_double_enc",
    "cabinet_security",
    "sync_server",
    "sync_token",
    "sync_url",
    "sync_cred",
    "sync_key",
    "sync_bearer",
    "sync_secret",
    "sync_device",
    "backup_dir",
)

# Ambiguous short tokens matched on underscore/word boundaries so e.g. "shopping_sort"
# is NOT falsely flagged as containing "pin".
_SECRET_KEY_BOUNDARY_RE = re.compile(
    r"(?:^|_)(?:pin|pins|key|keys|pass|auth|oauth|hash|hashes|salt|salts|cred|creds|jwt|session|csrf)(?:_|$)",
    re.IGNORECASE,
)


# Explicit non-secret exceptions where "pin"/"pins" means disc golf basket pins, not a passcode.
_NON_SECRET_KEY_EXCEPTIONS: frozenset[str] = frozenset({
    "dg_basket_pin_check",
    "dg_round_pins_to_course",
})


def is_secret_setting_key(key: str) -> bool:
    """True if a settings key looks like a credential, token, lock, vault, or sync secret."""
    k = str(key or "").strip().lower()
    if not k:
        return True
    if k in _NON_SECRET_KEY_EXCEPTIONS:
        return False
    if any(sub in k for sub in _SECRET_KEY_SUBSTRINGS):
        return True
    if _SECRET_KEY_BOUNDARY_RE.search(k):
        return True
    return False


def map_legacy_mode(old_mode: str | None) -> str:
    """Map legacy dev_ai_auto_commit_mode string to the new autonomy scale."""
    return LEGACY_MODE_MAP.get(str(old_mode or "").strip(), "auto_read")


def effective_autonomy_level(settings: dict[str, Any] | None) -> str:
    """Return the active autonomy level (default `smart` for everyone)."""
    s = settings or {}
    raw = str(s.get("ai_autonomy_level") or "").strip().lower()
    if raw in AUTONOMY_LEVELS:
        return raw
    old = str(s.get("dev_ai_auto_commit_mode") or "").strip()
    if old == "auto_all_non_sensitive":
        return "full"
    return "smart"


def parse_domain_overrides(settings: dict[str, Any] | None) -> dict[str, str]:
    """Parse `{domain_key: 'auto' | 'ask'}` overrides safely."""
    raw = (settings or {}).get("ai_autonomy_overrides_json")
    if isinstance(raw, dict):
        obj = raw
    else:
        try:
            obj = json.loads(str(raw or "{}"))
        except Exception:
            return {}
    if not isinstance(obj, dict):
        return {}
    out: dict[str, str] = {}
    for k, v in obj.items():
        dk = str(k or "").strip()
        dv = str(v or "").strip().lower()
        if dk and dv in ("auto", "ask"):
            out[dk] = dv
    return out


def is_delete_action(action_type: str, op: str = "") -> bool:
    return op == "delete" or str(action_type or "").strip().lower().startswith("delete_")


def check_hard_boundary(
    action_type: str,
    target_table: str = "",
    payload: dict[str, Any] | None = None,
    *,
    op: str = "",
) -> str | None:
    """Return a plain-English block reason if the action hits a hard limit, else None."""
    atype = str(action_type or "").strip().lower()
    tbl = str(target_table or "").strip().lower()
    data = payload if isinstance(payload, dict) else {}

    if _BLOCKED_ACTION_RE.search(atype):
        return f"Blocked by safety boundary: action '{action_type}' is never allowed."
    if tbl in HARD_BLOCKED_TABLE_NAMES or "backup" in tbl:
        return f"Blocked by safety boundary: table '{target_table}' is protected."

    if atype == "update_setting" or tbl == "settings":
        skey = str(data.get("key") or "").strip()
        if skey and is_secret_setting_key(skey):
            return f"Blocked by safety boundary: setting '{skey}' is protected."

    if atype == "update_settings":
        updates = data.get("updates")
        if isinstance(updates, dict):
            for skey in updates.keys():
                if is_secret_setting_key(str(skey)):
                    return f"Blocked by safety boundary: setting '{skey}' is protected."
        elif isinstance(updates, list):
            for ent in updates:
                if isinstance(ent, dict) and is_secret_setting_key(str(ent.get("key") or "")):
                    return f"Blocked by safety boundary: setting '{ent.get('key')}' is protected."

    # Never allow run_task to invoke reset/wipe/backup-deletion/vault operations.
    if atype == "run_task":
        task = str(data.get("task") or "").strip().lower()
        if any(bad in task for bad in ("reset", "wipe", "delete", "restore", "vault", "password", "lockdown", "credential", "token")):
            return f"Blocked by safety boundary: task '{task}' is never allowed."

    return None


def check_batch_delete_limit(actions: list[dict[str, Any]]) -> str | None:
    """Block batches containing more than MAX_DELETES_PER_BATCH delete actions."""
    n = 0
    for a in actions:
        atype = str(a.get("action_type") or "")
        op = str(a.get("op") or "")
        if is_delete_action(atype, op):
            n += 1
    if n > MAX_DELETES_PER_BATCH:
        return f"Blocked by safety boundary: {n} deletes in one batch exceeds the maximum of {MAX_DELETES_PER_BATCH}."
    return None


def decide(
    tier: str,
    settings: dict[str, Any] | None,
    *,
    domain: str = "",
    is_sensitive: bool = False,
    is_blocked: bool = False,
    disclaimer_accepted: bool = True,
) -> str:
    """Single autonomy decision function: returns 'run', 'ask', or 'block'."""
    if is_blocked:
        return "block"
    t = str(tier or "medium_write").strip().lower()
    if t not in RISK_TIERS:
        t = "medium_write"

    level = effective_autonomy_level(settings)
    overrides = parse_domain_overrides(settings)
    ov = overrides.get(str(domain or "").strip()) if domain else None

    if t == "read":
        return "ask" if level == "strict" else "run"

    # Writes never auto-run before the AI disclaimer is accepted or on sensitive domains.
    if not disclaimer_accepted or is_sensitive:
        return "ask"

    # High-write actions (money, meds, deletes) ALWAYS require user approval even under `full`.
    if t == "high_write":
        return "ask"

    if ov == "ask":
        return "ask"
    if ov == "auto" and t in ("low_write", "medium_write"):
        return "run"

    if level in ("strict", "auto_read"):
        return "ask"
    if level == "smart":
        return "run" if t == "low_write" else "ask"
    if level == "full":
        return "run"
    return "ask"


def log_blocked_action(
    conn: Any,
    action_type: str,
    target_table: str,
    summary: str,
    reason: str,
    *,
    pending_action_id: int | None = None,
    target_id: int | None = None,
    risk_level: str = "high",
    committed_by: str = "safety_boundary",
) -> int:
    """Record a hard-boundary block in ai_action_log."""
    cur = conn.execute(
        """INSERT INTO ai_action_log
           (pending_action_id, action_type, target_table, target_id,
            summary, risk_level, committed_by, backup_filename, before_json, after_json, status, error_msg)
           VALUES (?, ?, ?, ?, ?, ?, ?, '', '', '', 'blocked', ?)""",
        (
            pending_action_id,
            str(action_type or "")[:80],
            str(target_table or "")[:80],
            target_id,
            str(summary or action_type or "Blocked action")[:180],
            risk_level,
            committed_by,
            str(reason or "Blocked by safety boundary.")[:260],
        ),
    )
    return int(cur.lastrowid)


# ---------------------------------------------------------------------------
# Strict-mode read approval coordination (SSE -> POST /api/ai/tool_approval)
# ---------------------------------------------------------------------------

_APPROVAL_LOCK = threading.Lock()
_PENDING_APPROVALS: dict[str, tuple[threading.Event, dict[str, Any]]] = {}


def register_tool_approval(call_id: str) -> threading.Event:
    ev = threading.Event()
    with _APPROVAL_LOCK:
        _PENDING_APPROVALS[str(call_id)] = (ev, {"allow": False})
    return ev


def resolve_tool_approval(call_id: str, allow: bool) -> bool:
    with _APPROVAL_LOCK:
        entry = _PENDING_APPROVALS.get(str(call_id))
        if not entry:
            return False
        ev, box = entry
        box["allow"] = bool(allow)
        ev.set()
        return True


def wait_tool_approval(call_id: str, timeout: float = 120.0, cancel: Any = None) -> bool:
    with _APPROVAL_LOCK:
        entry = _PENDING_APPROVALS.get(str(call_id))
    if not entry:
        return False
    ev, box = entry
    remaining = max(0.0, float(timeout))
    try:
        while remaining > 0:
            if cancel is not None and getattr(cancel, "is_set", lambda: False)():
                return False
            step = min(0.25, remaining)
            if ev.wait(step):
                return bool(box.get("allow"))
            remaining -= step
        return False
    finally:
        with _APPROVAL_LOCK:
            _PENDING_APPROVALS.pop(str(call_id), None)
