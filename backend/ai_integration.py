"""Desktop-Only AI Assistant for LifeLedger (zero external deps).

CRITICAL ISOLATION INVARIANT:
- This module is ONLY imported when the AI Assistant is switched on
  (`feature_ai_assistant_enabled`, or the older `dev_ai_integration_enabled` alias).
- Local API keys live strictly in DATA_DIR/ai_local.json (chmod 0600 on POSIX),
  NEVER in SQLite, backups, sync payloads, or AI prompt context.
- Sensitive user domains (Passwords, Legacy Vault, File Cabinet, Mail Cache,
  Cycle/Intimacy logs, Anger logs) are BLOCKED by default; each one opens only after its own
  consent (`ai_sensitive_consent_json`), and never for cloud unless also ticked
  (`ai_cloud_sensitive_domains_json`). Passwords can never be consented.
- Auth secrets, crypto keys, Plaid/Teller/Mail tokens, and AI API keys are
  ALWAYS hard-blocked even when the sensitive override is enabled.
- Every database mutation proposed by the AI enters `ai_pending_actions` for
  explicit user review (unless a Dev auto-commit exception override is active),
  and triggers a full pre-AI JSON backup before committing.
"""

from __future__ import annotations

import ctypes
import datetime as dt
import json
import os
import platform
import re
import shutil
import sqlite3
import stat
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .auto_backup import list_backups, read_backup_payload, run_auto_backup
from .db import (
    DATA_DIR,
    get_settings,
    is_liability_type,
    restore_full_backup,
    snapshot_account_balance,
    update_settings,
)
from .locks import RecordLockedError, assert_unlocked
from . import ai_customize
from . import ai_providers as _prv
from . import ai_safety
from .ai_providers import AIError
from .ai_safety import check_hard_boundary, log_blocked_action, resolve_tool_approval

# ---------------------------------------------------------------------------
# Constants & Local-Only Secret Store (DATA_DIR/ai_local.json, 0600)
# ---------------------------------------------------------------------------

_KEYS_LOCK = threading.Lock()
_JOB_LOCK = threading.Lock()
_OLLAMA_MODEL_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,95}$")
_ACTION_BLOCK_RE = re.compile(
    r"```(?:lifeledger_actions|ll_actions)\s*\n(.*?)```",
    re.DOTALL | re.IGNORECASE,
)

SUPPORTED_PROVIDERS = ("ollama", "openai_compat", "anthropic", "gemini")

AUTO_COMMIT_MODES = {
    "review_all": "Auto-Read (Ask Before Every Change)",
    "auto_low_risk": "Smart Auto (Safe Adds Auto-Apply)",
    "auto_all_non_sensitive": "Full Auto (Low & Medium Auto-Apply)",
}

_INSTALL_JOB: dict[str, Any] = {
    "running": False,
    "status": "idle",
    "command": "",
    "output": "",
    "error": "",
    "started_at": "",
    "finished_at": "",
}

_PULL_JOB: dict[str, Any] = {
    "running": False,
    "status": "idle",
    "model": "",
    "progress_pct": 0.0,
    "completed_bytes": 0,
    "total_bytes": 0,
    "message": "",
    "error": "",
    "started_at": "",
    "finished_at": "",
}

AI_CONFIG_SETTING_KEYS = (
    "feature_ai_assistant_enabled",
    "ai_sensitive_consent_json",
    "ai_cloud_consent_json",
    "ai_cloud_sensitive_domains_json",
    "ai_disclaimer_accepted",
    "ai_sensitive_disclaimer_accepted",
    "ai_context_domains_json",
    "ai_context_budget_chars",
    "ai_context_depth",
    "ai_active_provider",
    "ai_ollama_url",
    "ai_ollama_model",
    "ai_openai_base_url",
    "ai_openai_model",
    "ai_anthropic_model",
    "ai_gemini_model",
    "ai_show_thinking",
    "ai_show_telemetry",
    "ai_ui_mode",
    "ai_response_style",
    "ai_temperature",
    "ai_top_p",
    "ai_max_tokens",
    "ai_num_ctx",
    "ai_repeat_penalty",
    "ai_keep_alive",
    "ai_history_limit",
    "ai_timeout_sec",
    "ai_tools_enabled",
    "ai_tool_rounds",
    "ai_capability_tier",
    "ai_autonomy_level",
    "ai_autonomy_overrides_json",
    "ai_autonomy_migrated",
    "ai_first_token_sec",
    "ai_idle_sec",
    "ai_total_sec",
    "ai_custom_instructions",
    "ai_custom_presets_json",
    "dev_ai_allow_sensitive_access",
    "dev_ai_auto_commit_mode",
)

RESPONSE_STYLES: dict[str, tuple[str, str, str]] = {
    "balanced": ("Balanced", "Clear, practical, and well-structured.", "Answer clearly and practically using bullet points where helpful."),
    "concise": ("Short & Direct", "Quick answers with zero fluff.", "Be concise and direct. Lead with the answer in 2-4 tight bullet points."),
    "detailed": ("Detailed Analyst", "Thorough breakdowns, numbers & trade-offs.", "Give a thorough, analytical breakdown with concrete numbers, trends, and trade-offs."),
    "coach": ("Friendly Coach", "Encouraging guidance & tiny next steps.", "Act like a supportive personal coach: celebrate wins, stay non-judgmental, and offer 1-3 simple next steps."),
    "teacher": ("Explain Like I'm New", "Plain-English explanations with zero jargon.", "Explain everything in simple, friendly plain English with zero jargon or intimidating terms."),
    "checklist": ("Action Checklist", "Turns goals into step-by-step checklists.", "Respond primarily as a clear numbered action checklist with concrete dates, amounts, or settings."),
}

AI_PRESETS: list[dict[str, Any]] = [
    {
        "key": "spending_vs_last_month",
        "category": "Budgets & Money",
        "icon": "📊",
        "title": "Spending: this month vs last month",
        "description": "Looks up exact totals by category for both months and tells you what changed. Good as a monthly automation.",
        "prompt": "Look up my spending by category for this month so far and for last month (use query_transactions, group_by category). Compare them, name the 3 biggest changes in plain words, and say whether I am on pace. Do not propose changes unless I ask.",
        "suggested_style": "concise",
    },
    {
        "key": "due_this_week",
        "category": "Planning & Life",
        "icon": "⏰",
        "title": "What's due in the next 7 days",
        "description": "Bills, reminders, assignments and shifts coming up, in date order. Good as a daily or weekly automation.",
        "prompt": "Look up what is due or scheduled in the next 7 days: bills (get_bills), open reminders, school assignments and work shifts if I use them. Give one short list in date order with amounts, and flag anything overdue first.",
        "suggested_style": "checklist",
    },
    {
        "key": "money_checkup",
        "category": "Budgets & Money",
        "icon": "🩺",
        "title": "Money check-up",
        "description": "Net worth, cash on hand, upcoming bills and budget status in one short report.",
        "prompt": "Give me a short money check-up: my accounts and net worth (get_accounts), bills due in the next 14 days (get_bills), and budget status (get_budget_status). End with the single most useful thing I could do this week.",
        "suggested_style": "concise",
    },
    {
        "key": "budget_50_30_20",
        "category": "Budgets & Money",
        "icon": "💰",
        "title": "Form a Monthly Budget (50/30/20)",
        "description": "Looks at your accounts, income, and bills to draft category weekly budgets & goals.",
        "prompt": "Analyze my active accounts, recent transactions, and recurring bills. Form a realistic 50/30/20 monthly budget converted into weekly category limits, and propose `set_budget` actions for each main category plus 1–2 savings goals.",
        "suggested_style": "detailed",
    },
    {
        "key": "find_subs_savings",
        "category": "Budgets & Money",
        "icon": "✂️",
        "title": "Find Subscriptions & Quick Savings",
        "description": "Spots recurring charges, high spending categories, and realistic cuts.",
        "prompt": "Review my active subscriptions, bills, and recent spending. Highlight the top 5 easiest ways to save money this month with exact monthly dollar impact, and draft a note summarizing my savings checklist.",
        "suggested_style": "concise",
    },
    {
        "key": "debt_payoff_plan",
        "category": "Budgets & Money",
        "icon": "📉",
        "title": "Build a Debt Payoff Plan",
        "description": "Compares Avalanche vs. Snowball on your actual debts and drafts a Financial Plan.",
        "prompt": "Review my credit cards and loans (balances, APRs, minimum payments). Compare Debt Avalanche vs. Debt Snowball, recommend the best path, and propose an `add_financial_plan` action for my payoff roadmap.",
        "suggested_style": "detailed",
    },
    {
        "key": "emergency_fund_goals",
        "category": "Budgets & Money",
        "icon": "🎯",
        "title": "Set Up Savings Goals",
        "description": "Calculates starter + 3-month emergency fund targets and proposes goal cards.",
        "prompt": "Based on my monthly bills and spending, calculate a starter emergency fund and a 3-month emergency fund target. Propose `add_goal` actions with realistic monthly contribution targets.",
        "suggested_style": "coach",
    },
    {
        "key": "setup_reminders_checkin",
        "category": "App Setup & Settings",
        "icon": "🔔",
        "title": "Set Up Reminders & Check-In",
        "description": "Proposes safe Check-In timing & notification settings tailored to your schedule.",
        "prompt": "Look at my current work shifts, medications, school assignments, and bills. Recommend the best daily check-in schedule and notification toggles, and propose `update_setting` actions (safe keys only) so I can approve them in one click.",
        "suggested_style": "checklist",
    },
    {
        "key": "setup_layout_prefs",
        "category": "App Setup & Settings",
        "icon": "🎨",
        "title": "Tune My App Layout & Preferences",
        "description": "Recommends mode, layout, backup schedule & helpful smart features.",
        "prompt": "Review my safe app settings and modules I use most. Recommend a clean layout mode, UI depth, backup cadence, and whether Smart Detectors or Auto Loan Recognition should be turned on. Propose safe `update_setting` actions for anything worth improving.",
        "suggested_style": "teacher",
    },
    {
        "key": "audit_backup_safety",
        "category": "App Setup & Settings",
        "icon": "🛡️",
        "title": "Check Backup & Automation Safety",
        "description": "Audits auto-backup frequency/retention and proposes safer defaults.",
        "prompt": "Check my current `auto_backup_enabled`, `auto_backup_interval_hours`, and `auto_backup_keep_count` settings. Recommend safe backup settings and propose `update_setting` actions if any can be improved.",
        "suggested_style": "concise",
    },
    {
        "key": "plan_my_week",
        "category": "Planning & Life",
        "icon": "🗓️",
        "title": "Plan My Week",
        "description": "Builds a realistic week around shifts, bills, appointments & open tasks.",
        "prompt": "Look at my open reminders, assignments, upcoming bills, appointments, and shifts for the next 7 days. Draft a calm, realistic weekly plan and propose helpful `add_planner_block` or `add_reminder` actions.",
        "suggested_style": "checklist",
    },
    {
        "key": "school_prep",
        "category": "Planning & Life",
        "icon": "🎓",
        "title": "School & Assignment Triage",
        "description": "Orders upcoming assignments by deadline and schedules study blocks.",
        "prompt": "Prioritize all my open school assignments by due date and effort. Create a realistic study plan and propose `add_reminder` / `add_planner_block` actions for the most urgent items.",
        "suggested_style": "coach",
    },
    {
        "key": "daily_routine_builder",
        "category": "Planning & Life",
        "icon": "🔁",
        "title": "Build a Simple Daily Routine",
        "description": "Designs realistic morning & evening anchors matched to your meds & energy.",
        "prompt": "Based on my medications, check-in habits, and goals, design a lightweight morning and evening routine (under 15 minutes each) and save it as a note proposal (`add_note`).",
        "suggested_style": "coach",
    },
    {
        "key": "meal_calorie_plan",
        "category": "Health & Diet",
        "icon": "🥗",
        "title": "Draft Weekly Meal & Grocery List",
        "description": "Uses Diet Tracker goals to sketch simple meals + shopping list items.",
        "prompt": "Look at my diet goals and recent meals. Suggest a simple, affordable 5-day meal prep outline and propose `add_shopping_item` actions for the key ingredients.",
        "suggested_style": "checklist",
    },
    {
        "key": "workout_recovery_check",
        "category": "Health & Diet",
        "icon": "🏃",
        "title": "Workout & Recovery Check-In",
        "description": "Reviews recent runs/workouts and recommends balanced next sessions.",
        "prompt": "Review my recent workouts, running logs, and sleep/wellness entries. Summarize my consistency, flag signs of fatigue or gaps, and suggest 3 balanced sessions for this week.",
        "suggested_style": "coach",
    },
]

_RUNTIME_LOCK = threading.Lock()
_RUNTIME_STATE: dict[str, Any] = {
    "busy": False,
    "phase": "idle",
    "provider": "",
    "model": "",
    "started_at": 0.0,
    "last_error": "",
    "last_telemetry": None,
}
_TELEMETRY_LOG: list[dict[str, Any]] = []
_THINK_TAG_RE = re.compile(r"<(?:think|thought|reasoning)>([\s\S]*?)</(?:think|thought|reasoning)>", re.IGNORECASE)


def _set_runtime_phase(phase: str, *, busy: bool | None = None, provider: str = "", model: str = "", error: str = "") -> None:
    with _RUNTIME_LOCK:
        _RUNTIME_STATE["phase"] = phase
        if busy is not None:
            _RUNTIME_STATE["busy"] = busy
            if busy:
                _RUNTIME_STATE["started_at"] = time.monotonic()
            else:
                _RUNTIME_STATE["started_at"] = 0.0
        if provider:
            _RUNTIME_STATE["provider"] = provider
        if model:
            _RUNTIME_STATE["model"] = model
        _RUNTIME_STATE["last_error"] = error


def _record_telemetry(entry: dict[str, Any]) -> None:
    with _RUNTIME_LOCK:
        _RUNTIME_STATE["last_telemetry"] = entry
        _TELEMETRY_LOG.insert(0, entry)
        del _TELEMETRY_LOG[25:]


def _extract_thinking(raw_text: str, extra_thinking: str = "") -> tuple[str, str]:
    """Split explicit reasoning/thinking tags out of visible reply text."""
    parts: list[str] = []
    if extra_thinking and extra_thinking.strip():
        parts.append(extra_thinking.strip())

    def _grab(m: re.Match[str]) -> str:
        inner = (m.group(1) or "").strip()
        if inner:
            parts.append(inner)
        return ""

    cleaned = _THINK_TAG_RE.sub(_grab, str(raw_text or "")).strip()
    return cleaned, "\n\n".join(parts).strip()

# Settings keys that the AI itself is allowed to propose changing (backed by ai_customize.SETTINGS_CATALOG).
SAFE_AI_MUTABLE_SETTINGS = ai_customize.SAFE_AI_MUTABLE_SETTINGS

# Settings key substrings ALWAYS redacted from context sent to any LLM.
_SECRET_SETTING_SUBSTRINGS = (
    "key",
    "token",
    "secret",
    "pass",
    "pin",
    "auth",
    "github",
    "smtp",
    "imap",
    "vapid",
    "plaid",
    "teller",
    "lockdown",
    "hash",
    "salt",
    "verify_",
    "openai",
    "anthropic",
    "gemini",
)

# Data tables ALWAYS excluded even under sensitive dev override.
HARD_BLOCKED_TABLES = [
    "ai_local.json (AI API keys)",
    "sync_local.json (Sync Bearer token)",
    "plaid_enrollments / plaid_accounts (Bank access tokens)",
    "teller_enrollments / teller_accounts (Bank certs & tokens)",
    "email_accounts (IMAP/SMTP credentials)",
    "vault_config (Master vault salt/verifier)",
    "vault_files (Encrypted binary blobs)",
    "file_cabinet_blobs (Raw file contents)",
    "file_cabinet_security (Double-encryption salt/verifier)",
    "record_locks (Lock hashes/PINs)",
    "settings secrets (API keys, tokens, passwords)",
]


def _keys_path() -> Path:
    return DATA_DIR / "ai_local.json"


def _default_keys() -> dict[str, str]:
    return {
        "openai_api_key": "",
        "anthropic_api_key": "",
        "gemini_api_key": "",
        "ollama_api_key": "",
    }


def _read_raw_keys() -> dict[str, str]:
    p = _keys_path()
    out = _default_keys()
    if not p.is_file():
        return out
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for k in out:
                if isinstance(raw.get(k), str):
                    out[k] = raw[k].strip()
    except Exception:
        pass
    return out


def _write_raw_keys(data: dict[str, str]) -> None:
    p = _keys_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    try:
        os.chmod(tmp, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass
    tmp.replace(p)
    try:
        os.chmod(p, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def _mask_secret(val: str) -> str:
    s = (val or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "*" * len(s)
    return f"{s[:4]}…{s[-4:]}"


def get_ai_keys_masked() -> dict[str, Any]:
    with _KEYS_LOCK:
        raw = _read_raw_keys()
    return {
        k: {"configured": bool(v), "preview": _mask_secret(v)}
        for k, v in raw.items()
    }


def update_ai_keys(updates: dict[str, Any]) -> dict[str, Any]:
    with _KEYS_LOCK:
        cur = _read_raw_keys()
        for k in list(cur.keys()):
            if updates.get(f"clear_{k}"):
                cur[k] = ""
                continue
            if k in updates and updates[k] is not None:
                val = str(updates[k]).strip()
                # Ignore empty strings unless clear_* was set, and ignore masked echoes
                if val and "…" not in val:
                    cur[k] = val
        _write_raw_keys(cur)
    return get_ai_keys_masked()


def _get_raw_key(key_name: str) -> str:
    with _KEYS_LOCK:
        return _read_raw_keys().get(key_name, "")


# ---------------------------------------------------------------------------
# Lazy Local-Only SQLite Tables (created ONLY after user opts in)
# ---------------------------------------------------------------------------


def ensure_ai_tables(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS ai_conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL DEFAULT 'New Chat',
            provider TEXT NOT NULL DEFAULT 'ollama',
            model TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS ai_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            provider TEXT DEFAULT '',
            model TEXT DEFAULT '',
            context_manifest_json TEXT DEFAULT '{}',
            thinking_text TEXT DEFAULT '',
            telemetry_json TEXT DEFAULT '{}',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (conversation_id) REFERENCES ai_conversations(id) ON DELETE CASCADE
        )"""
    )
    # Safe additive columns for existing DBs created before v7.10.10
    existing_cols = {r[1] for r in conn.execute("PRAGMA table_info(ai_messages)").fetchall()}
    if "thinking_text" not in existing_cols:
        conn.execute("ALTER TABLE ai_messages ADD COLUMN thinking_text TEXT DEFAULT ''")
    if "telemetry_json" not in existing_cols:
        conn.execute("ALTER TABLE ai_messages ADD COLUMN telemetry_json TEXT DEFAULT '{}'")
    if "status" not in existing_cols:  # 'ok' | 'stopped' | 'error'
        conn.execute("ALTER TABLE ai_messages ADD COLUMN status TEXT DEFAULT 'ok'")
    if "tool_trace_json" not in existing_cols:
        conn.execute("ALTER TABLE ai_messages ADD COLUMN tool_trace_json TEXT DEFAULT '[]'")
    conn.execute(
        """CREATE TABLE IF NOT EXISTS ai_automations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            prompt TEXT NOT NULL,
            preset_key TEXT DEFAULT '',
            cadence TEXT NOT NULL DEFAULT 'manual',
            enabled INTEGER NOT NULL DEFAULT 1,
            auto_save_note INTEGER NOT NULL DEFAULT 0,
            last_run_at TEXT DEFAULT '',
            last_summary TEXT DEFAULT '',
            last_conversation_id INTEGER,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS ai_pending_actions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id INTEGER,
            message_id INTEGER,
            action_type TEXT NOT NULL,
            domain_key TEXT NOT NULL DEFAULT '',
            target_table TEXT NOT NULL DEFAULT '',
            target_id INTEGER,
            summary TEXT NOT NULL DEFAULT '',
            reason TEXT NOT NULL DEFAULT '',
            risk_level TEXT NOT NULL DEFAULT 'medium',
            is_sensitive INTEGER NOT NULL DEFAULT 0,
            payload_json TEXT NOT NULL DEFAULT '{}',
            before_json TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'pending',
            reject_reason TEXT DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            resolved_at TEXT DEFAULT '',
            FOREIGN KEY (conversation_id) REFERENCES ai_conversations(id) ON DELETE SET NULL
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS ai_action_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pending_action_id INTEGER,
            action_type TEXT NOT NULL,
            target_table TEXT NOT NULL DEFAULT '',
            target_id INTEGER,
            created_record_id INTEGER,
            summary TEXT NOT NULL DEFAULT '',
            risk_level TEXT NOT NULL DEFAULT 'medium',
            committed_by TEXT NOT NULL DEFAULT 'user_approved',
            backup_filename TEXT NOT NULL DEFAULT '',
            before_json TEXT NOT NULL DEFAULT '',
            after_json TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'committed',
            error_msg TEXT DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )"""
    )
    conn.commit()
    migrate_legacy_autonomy(conn)


def migrate_legacy_autonomy(conn: sqlite3.Connection) -> str:
    """One-time migration to the new autonomy scale.
    Default is `smart` for everyone; legacy `auto_all_non_sensitive` becomes `full`.
    The legacy `dev_ai_auto_commit_mode` key stays untouched and readable."""
    row_mig = conn.execute("SELECT value FROM settings WHERE key = 'ai_autonomy_migrated'").fetchone()
    if row_mig and str(row_mig["value"]) == "true":
        r = conn.execute("SELECT value FROM settings WHERE key = 'ai_autonomy_level'").fetchone()
        return str(r["value"]) if r and r["value"] in ai_safety.AUTONOMY_LEVELS else "smart"
    row_cur = conn.execute("SELECT value FROM settings WHERE key = 'ai_autonomy_level'").fetchone()
    cur_val = str(row_cur["value"] or "").strip().lower() if row_cur else ""
    if cur_val in ai_safety.AUTONOMY_LEVELS:
        new_level = cur_val
    else:
        row_old = conn.execute("SELECT value FROM settings WHERE key = 'dev_ai_auto_commit_mode'").fetchone()
        old_mode = str(row_old["value"] or "").strip() if row_old else ""
        new_level = "full" if old_mode == "auto_all_non_sensitive" else "smart"
    conn.execute(
        "INSERT INTO settings (key, value) VALUES ('ai_autonomy_level', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (new_level,),
    )
    conn.execute(
        "INSERT INTO settings (key, value) VALUES ('ai_autonomy_migrated', 'true') ON CONFLICT(key) DO UPDATE SET value='true'",
    )
    conn.commit()
    return new_level
# ---------------------------------------------------------------------------

LLM_CATALOG: list[dict[str, Any]] = [
    {
        "tag": "qwen2.5:1.5b",
        "name": "Qwen 2.5 1.5B",
        "params_b": 1.5,
        "download_gb": 1.0,
        "ram_req_gb": 3.0,
        "vram_req_gb": 2.0,
        "best_for": ["fast", "balanced"],
        "notes": "Ultra-lightweight; great for quick summaries on older laptops.",
    },
    {
        "tag": "llama3.2:1b",
        "name": "Llama 3.2 1B",
        "params_b": 1.0,
        "download_gb": 1.3,
        "ram_req_gb": 3.0,
        "vram_req_gb": 2.0,
        "best_for": ["fast"],
        "notes": "Very fast CPU fallback; weaker on complex multi-step actions.",
    },
    {
        "tag": "qwen2.5:3b",
        "name": "Qwen 2.5 3B",
        "params_b": 3.0,
        "download_gb": 1.9,
        "ram_req_gb": 5.0,
        "vram_req_gb": 3.5,
        "best_for": ["fast", "balanced", "actions"],
        "notes": "Best tiny model for structured JSON actions on 8 GB machines.",
    },
    {
        "tag": "llama3.2:3b",
        "name": "Llama 3.2 3B",
        "params_b": 3.0,
        "download_gb": 2.0,
        "ram_req_gb": 5.5,
        "vram_req_gb": 3.5,
        "best_for": ["fast", "balanced"],
        "notes": "Snappy general chat on modest RAM or entry-level GPUs.",
    },
    {
        "tag": "gemma3:4b",
        "name": "Gemma 3 4B",
        "params_b": 4.0,
        "download_gb": 3.3,
        "ram_req_gb": 7.0,
        "vram_req_gb": 5.0,
        "best_for": ["balanced"],
        "notes": "Strong everyday quality with compact footprint.",
    },
    {
        "tag": "qwen2.5:7b",
        "name": "Qwen 2.5 7B",
        "params_b": 7.0,
        "download_gb": 4.7,
        "ram_req_gb": 10.0,
        "vram_req_gb": 6.5,
        "best_for": ["balanced", "analysis", "actions"],
        "notes": "Top pick for LifeLedger analysis & reliable JSON action drafts.",
    },
    {
        "tag": "llama3.1:8b",
        "name": "Llama 3.1 8B",
        "params_b": 8.0,
        "download_gb": 4.9,
        "ram_req_gb": 10.5,
        "vram_req_gb": 7.0,
        "best_for": ["balanced", "analysis"],
        "notes": "Well-rounded assistant for 8 GB+ VRAM or 16 GB RAM PCs.",
    },
    {
        "tag": "mistral:7b",
        "name": "Mistral 7B",
        "params_b": 7.0,
        "download_gb": 4.1,
        "ram_req_gb": 9.5,
        "vram_req_gb": 6.0,
        "best_for": ["balanced", "fast"],
        "notes": "Classic fast 7B model with low download size.",
    },
    {
        "tag": "qwen2.5:14b",
        "name": "Qwen 2.5 14B",
        "params_b": 14.0,
        "download_gb": 9.0,
        "ram_req_gb": 18.0,
        "vram_req_gb": 11.5,
        "best_for": ["analysis", "actions"],
        "notes": "High accuracy financial/planning reasoning (12 GB+ VRAM or 24–32 GB RAM).",
    },
    {
        "tag": "deepseek-r1:14b",
        "name": "DeepSeek-R1 14B",
        "params_b": 14.0,
        "download_gb": 9.0,
        "ram_req_gb": 18.5,
        "vram_req_gb": 12.0,
        "best_for": ["analysis"],
        "notes": "Strong step-by-step reasoning; slower output due to thinking.",
    },
    {
        "tag": "gemma2:27b",
        "name": "Gemma 2 27B",
        "params_b": 27.0,
        "download_gb": 16.0,
        "ram_req_gb": 28.0,
        "vram_req_gb": 20.0,
        "best_for": ["analysis", "actions"],
        "notes": "Near-cloud local quality on 24 GB GPUs or 32–48 GB unified RAM.",
    },
    {
        "tag": "qwen2.5:32b",
        "name": "Qwen 2.5 32B",
        "params_b": 32.0,
        "download_gb": 19.8,
        "ram_req_gb": 34.0,
        "vram_req_gb": 23.0,
        "best_for": ["analysis", "actions"],
        "notes": "Powerhouse local model for 24 GB VRAM / 48–64 GB RAM rigs.",
    },
    {
        "tag": "llama3.3:70b",
        "name": "Llama 3.3 70B",
        "params_b": 70.0,
        "download_gb": 42.0,
        "ram_req_gb": 64.0,
        "vram_req_gb": 48.0,
        "best_for": ["analysis", "actions"],
        "notes": "Workstation-class local model (dual 24 GB GPUs or 96 GB+ unified).",
    },
]


def _run_quick(cmd: list[str], timeout: float = 3.0) -> str:
    try:
        kw: dict[str, Any] = {"capture_output": True, "text": True, "timeout": timeout, "check": False}
        if os.name == "nt":
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        res = subprocess.run(cmd, **kw)
        return (res.stdout or "").strip() if res.returncode == 0 else ""
    except Exception:
        return ""


def _detect_ram_gb() -> tuple[float | None, float | None]:
    sys_name = platform.system().lower()
    if sys_name == "linux":
        try:
            mem_total = None
            mem_avail = None
            for line in Path("/proc/meminfo").read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("MemTotal:"):
                    mem_total = int(line.split()[1]) / (1024 * 1024)
                elif line.startswith("MemAvailable:"):
                    mem_avail = int(line.split()[1]) / (1024 * 1024)
            return (
                round(mem_total, 1) if mem_total else None,
                round(mem_avail, 1) if mem_avail else None,
            )
        except Exception:
            return (None, None)
    if sys_name == "windows":
        try:
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat_mem = MEMORYSTATUSEX()
            stat_mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat_mem)):
                gb = 1024.0 ** 3
                return (round(stat_mem.ullTotalPhys / gb, 1), round(stat_mem.ullAvailPhys / gb, 1))
        except Exception:
            return (None, None)
    if sys_name == "darwin":
        out = _run_quick(["sysctl", "-n", "hw.memsize"])
        if out.isdigit():
            return (round(int(out) / (1024.0 ** 3), 1), None)
    return (None, None)


def _detect_cpu_name() -> str:
    sys_name = platform.system().lower()
    if sys_name == "linux":
        try:
            for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()[:80]
        except Exception:
            pass
    elif sys_name == "darwin":
        out = _run_quick(["sysctl", "-n", "machdep.cpu.brand_string"])
        if out:
            return out[:80]
    return (platform.processor() or platform.machine() or "Unknown CPU")[:80]


def _detect_gpus() -> tuple[list[dict[str, Any]], bool]:
    gpus: list[dict[str, Any]] = []
    sys_name = platform.system().lower()
    is_apple_silicon = sys_name == "darwin" and platform.machine().lower() in ("arm64", "aarch64")

    if shutil.which("nvidia-smi"):
        out = _run_quick(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            timeout=3.0,
        )
        for line in out.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 2:
                try:
                    vram_gb = round(float(parts[1]) / 1024.0, 1)
                except ValueError:
                    vram_gb = 0.0
                gpus.append({"name": parts[0][:80], "vram_gb": vram_gb, "vendor": "NVIDIA"})

    if not gpus and shutil.which("rocm-smi"):
        out = _run_quick(["rocm-smi", "--showmeminfo", "vram", "--json"], timeout=3.0)
        if out:
            try:
                parsed = json.loads(out)
                for k, v in parsed.items():
                    if isinstance(v, dict):
                        tot_b = v.get("VRAM Total Memory (B)")
                        vram_gb = round(float(tot_b) / (1024.0 ** 3), 1) if tot_b else 0.0
                        gpus.append({"name": f"AMD GPU ({k})", "vram_gb": vram_gb, "vendor": "AMD"})
            except Exception:
                pass

    if not gpus and sys_name == "linux" and shutil.which("lspci"):
        out = _run_quick(["lspci"], timeout=2.5)
        for line in out.splitlines():
            if "VGA compatible controller" in line or "3D controller" in line:
                desc = line.split(":", 2)[-1].strip()[:80]
                if desc:
                    gpus.append({"name": desc, "vram_gb": 0.0, "vendor": "Detected (VRAM unknown)"})
                    break

    return (gpus, is_apple_silicon)


def calculate_llm_fit(
    ram_gb: float = 16.0,
    vram_gb: float = 0.0,
    cpu_cores: int = 8,
    has_gpu: bool = False,
    is_apple_silicon: bool = False,
    use_case: str = "balanced",
) -> dict[str, Any]:
    ram = max(1.0, min(1024.0, float(ram_gb or 16.0)))
    vram = max(0.0, min(512.0, float(vram_gb or 0.0)))
    cores = max(1, min(256, int(cpu_cores or 4)))
    uc = str(use_case or "balanced").strip().lower()
    if uc not in ("fast", "balanced", "analysis", "actions"):
        uc = "balanced"

    os_reserve = 3.5 if platform.system().lower() == "windows" else 2.5
    usable_ram = max(1.0, ram - os_reserve)
    if is_apple_silicon:
        effective_gpu_mem = round(ram * 0.72, 1)
    else:
        effective_gpu_mem = vram if has_gpu else 0.0

    results: list[dict[str, Any]] = []
    top_pick = None
    for m in LLM_CATALOG:
        need_vram = float(m["vram_req_gb"])
        need_ram = float(m["ram_req_gb"])
        if effective_gpu_mem >= need_vram:
            fit = "fast_gpu"
            fit_label = "Runs on GPU (Fast)"
            est_speed = "35–80+ tok/s" if effective_gpu_mem >= need_vram * 1.25 else "20–45 tok/s"
            score = 100
        elif has_gpu and vram >= 4.0 and (vram + usable_ram * 0.65) >= need_ram:
            fit = "fits_hybrid"
            fit_label = "Hybrid GPU+CPU"
            est_speed = "8–20 tok/s"
            score = 78
        elif usable_ram >= need_ram:
            fit = "cpu_usable"
            fit_label = "CPU Only (Usable)"
            est_speed = "6–14 tok/s" if cores >= 8 else "3–8 tok/s"
            score = 62
        elif usable_ram >= need_ram * 0.80:
            fit = "tight"
            fit_label = "Tight Fit (Slow)"
            est_speed = "1–4 tok/s"
            score = 32
        else:
            fit = "too_large"
            fit_label = "Too Large"
            est_speed = "Will swap / OOM"
            score = 0

        if uc in m["best_for"] and score > 0:
            score += 12
        # Prefer largest comfortably fitting model for analysis/actions, nimble for fast
        if score >= 62:
            if uc == "fast":
                score += max(0, int(12 - m["params_b"]))
            else:
                score += min(25, int(m["params_b"] * 1.1))

        entry = {
            **m,
            "fit": fit,
            "fit_label": fit_label,
            "est_speed": est_speed,
            "score": score,
            "pull_command": f"ollama pull {m['tag']}",
        }
        results.append(entry)
        if score > 0 and (top_pick is None or entry["score"] > top_pick["score"]):
            top_pick = entry

    tier = "Cloud API Recommended"
    if effective_gpu_mem >= 22 or (is_apple_silicon and ram >= 48):
        tier = "Enthusiast Local (14B–32B)"
    elif effective_gpu_mem >= 10 or (is_apple_silicon and ram >= 24):
        tier = "Strong Local (7B–14B)"
    elif effective_gpu_mem >= 6 or ram >= 16:
        tier = "Balanced Local (3B–8B)"
    elif ram >= 8:
        tier = "Compact Local (1B–3B)"

    return {
        "inputs": {
            "ram_gb": ram,
            "vram_gb": vram,
            "cpu_cores": cores,
            "has_gpu": bool(has_gpu or is_apple_silicon),
            "is_apple_silicon": bool(is_apple_silicon),
            "use_case": uc,
        },
        "usable_ram_gb": round(usable_ram, 1),
        "effective_gpu_mem_gb": round(effective_gpu_mem, 1),
        "tier": tier,
        "recommended_model": top_pick["tag"] if top_pick else "",
        "recommended_reason": (
            f"{top_pick['name']} — {top_pick['fit_label']} ({top_pick['est_speed']})"
            if top_pick
            else "Consider a lightweight cloud API (Gemini Flash / GPT-4o-mini / Claude)."
        ),
        "models": results,
    }


def detect_hardware() -> dict[str, Any]:
    warnings: list[str] = []
    ram_total, ram_avail = _detect_ram_gb()
    if ram_total is None:
        warnings.append("Could not auto-detect total RAM; adjust the Hardware Calculator manually.")
    cpu_cores = int(os.cpu_count() or 4)
    cpu_name = _detect_cpu_name()
    gpus, is_apple_silicon = _detect_gpus()
    total_vram = max((float(g.get("vram_gb") or 0.0) for g in gpus), default=0.0)
    has_gpu = bool(is_apple_silicon or total_vram >= 2.0)

    disk_free_gb = None
    try:
        usage = shutil.disk_usage(str(DATA_DIR if DATA_DIR.exists() else Path.home()))
        disk_free_gb = round(usage.free / (1024.0 ** 3), 1)
    except Exception:
        pass

    calc = calculate_llm_fit(
        ram_gb=ram_total or 16.0,
        vram_gb=total_vram,
        cpu_cores=cpu_cores,
        has_gpu=has_gpu,
        is_apple_silicon=is_apple_silicon,
        use_case="balanced",
    )
    return {
        "detected_ok": ram_total is not None,
        "os": f"{platform.system()} {platform.release()}".strip(),
        "os_family": platform.system().lower(),
        "arch": platform.machine(),
        "python_version": platform.python_version(),
        "cpu_name": cpu_name,
        "cpu_cores": cpu_cores,
        "ram_total_gb": ram_total,
        "ram_avail_gb": ram_avail,
        "disk_free_gb": disk_free_gb,
        "gpus": gpus,
        "max_vram_gb": total_vram,
        "is_apple_silicon": is_apple_silicon,
        "warnings": warnings,
        "calculator": calc,
    }


# ---------------------------------------------------------------------------
# URL Validation & HTTP Helper
# ---------------------------------------------------------------------------


def _normalize_http_url(raw: str, default_url: str = "") -> str:
    val = (raw or default_url or "").strip().rstrip("/")
    if not val:
        return ""
    p = urlparse(val)
    if p.scheme not in ("http", "https") or not p.netloc:
        raise ValueError("URL must start with http:// or https:// and include a hostname.")
    if p.username or p.password:
        raise ValueError("Do not embed credentials directly in the URL.")
    return f"{p.scheme}://{p.netloc}{p.path}".rstrip("/")


def _is_local_url(url: str) -> bool:
    return _prv.is_local_url(url)


def _http_json(
    method: str,
    url: str,
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 45.0,
) -> tuple[int, Any]:
    hdrs = {"Accept": "application/json", "User-Agent": "LifeLedger-AI/1.0"}
    if headers:
        hdrs.update(headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json; charset=utf-8")
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(8 * 1024 * 1024)
            return int(resp.status), (json.loads(raw.decode("utf-8", errors="replace")) if raw else {})
    except urllib.error.HTTPError as exc:
        raw = exc.read(1024 * 1024)
        txt = raw.decode("utf-8", errors="replace")
        try:
            return int(exc.code), json.loads(txt)
        except Exception:
            return int(exc.code), {"error": txt[:400]}
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error contacting {urlparse(url).netloc}: {exc.reason}")


# ---------------------------------------------------------------------------
# Ollama Status, Install Helper, Start & Streaming Model Pull
# ---------------------------------------------------------------------------


def _install_plan() -> dict[str, Any]:
    sys_name = platform.system().lower()
    if sys_name == "windows":
        has_winget = bool(shutil.which("winget"))
        return {
            "os": "windows",
            "can_auto_install": has_winget,
            "method": "winget" if has_winget else "manual_download",
            "command": "winget install --id Ollama.Ollama -e --accept-source-agreements --accept-package-agreements"
            if has_winget
            else "Download & run https://ollama.com/download/OllamaSetup.exe",
            "download_url": "https://ollama.com/download/windows",
            "note": (
                "Uses Windows Package Manager (winget) to install the official Ollama desktop app."
                if has_winget
                else "winget was not found; download OllamaSetup.exe directly from ollama.com."
            ),
        }
    if sys_name == "darwin":
        has_brew = bool(shutil.which("brew"))
        return {
            "os": "macos",
            "can_auto_install": has_brew,
            "method": "homebrew" if has_brew else "manual_download",
            "command": "brew install ollama" if has_brew else "Download https://ollama.com/download/mac",
            "download_url": "https://ollama.com/download/mac",
            "note": (
                "Installs Ollama via Homebrew."
                if has_brew
                else "Homebrew not detected; download Ollama.dmg directly from ollama.com."
            ),
        }
    has_curl = bool(shutil.which("curl"))
    return {
        "os": "linux",
        "can_auto_install": has_curl,
        "method": "official_script" if has_curl else "manual_download",
        "command": "curl -fsSL https://ollama.com/install.sh | sh",
        "download_url": "https://ollama.com/download/linux",
        "note": (
            "Runs Ollama's official install script (https://ollama.com/install.sh). May prompt for sudo outside sandbox."
            if has_curl
            else "curl not found; install curl first or follow https://ollama.com/download/linux."
        ),
    }


def _fetch_ollama_running_models(ollama_url: str = "http://127.0.0.1:11434") -> list[dict[str, Any]]:
    """Query Ollama /api/ps to list models currently loaded in RAM/VRAM."""
    url = _normalize_http_url(ollama_url, "http://127.0.0.1:11434")
    hdrs = {}
    okey = _get_raw_key("ollama_api_key")
    if okey:
        hdrs["Authorization"] = f"Bearer {okey}"
    try:
        st, data = _http_json("GET", f"{url}/api/ps", headers=hdrs, timeout=2.0)
        if st != 200 or not isinstance(data, dict):
            return []
        out: list[dict[str, Any]] = []
        for m in data.get("models") or []:
            if not isinstance(m, dict):
                continue
            size_b = float(m.get("size") or 0)
            vram_b = float(m.get("size_vram") or 0)
            gpu_pct = round((vram_b / size_b) * 100.0, 1) if size_b > 0 else 0.0
            out.append({
                "name": str(m.get("name") or m.get("model") or ""),
                "size_gb": round(size_b / (1024.0 ** 3), 2) if size_b else 0.0,
                "vram_gb": round(vram_b / (1024.0 ** 3), 2) if vram_b else 0.0,
                "ram_gb": round(max(0.0, size_b - vram_b) / (1024.0 ** 3), 2) if size_b else 0.0,
                "gpu_pct": gpu_pct,
                "processor": "GPU" if gpu_pct >= 99 else ("CPU" if gpu_pct <= 0.1 else f"{gpu_pct:.0f}% GPU / {100 - gpu_pct:.0f}% CPU"),
                "expires_at": str(m.get("expires_at") or "")[:19],
                "context_length": int(m.get("context_length") or 0),
                "params": str((m.get("details") or {}).get("parameter_size") or ""),
                "quant": str((m.get("details") or {}).get("quantization_level") or ""),
            })
        return out
    except Exception:
        return []


def unload_ollama_model(model_name: str, ollama_url: str = "http://127.0.0.1:11434") -> dict[str, Any]:
    """Ask Ollama to unload a model from RAM/VRAM immediately (keep_alive=0)."""
    m = (model_name or "").strip()
    if not _OLLAMA_MODEL_RE.match(m):
        raise ValueError("Invalid Ollama model tag.")
    url = _normalize_http_url(ollama_url, "http://127.0.0.1:11434")
    hdrs = {}
    okey = _get_raw_key("ollama_api_key")
    if okey:
        hdrs["Authorization"] = f"Bearer {okey}"
    st, data = _http_json("POST", f"{url}/api/generate", {"model": m, "keep_alive": 0}, headers=hdrs, timeout=8.0)
    if st != 200:
        err = (data or {}).get("error") if isinstance(data, dict) else str(data)
        return {"ok": False, "error": f"HTTP {st}: {err}"}
    return {"ok": True, "model": m, "message": f"Unloaded {m} from memory."}


def delete_ollama_model(model_name: str, ollama_url: str = "http://127.0.0.1:11434") -> dict[str, Any]:
    """Remove a downloaded model from Ollama's disk store (frees the space; it can be pulled again later)."""
    m = (model_name or "").strip()
    if not _OLLAMA_MODEL_RE.match(m):
        raise ValueError("Invalid Ollama model tag.")
    url = _normalize_http_url(ollama_url, "http://127.0.0.1:11434")
    if not _is_local_url(url):
        return {"ok": False, "error": "Models can only be deleted from an Ollama server on this network."}
    hdrs = {}
    okey = _get_raw_key("ollama_api_key")
    if okey:
        hdrs["Authorization"] = f"Bearer {okey}"
    st, data = _http_json("DELETE", f"{url}/api/delete", {"model": m}, headers=hdrs, timeout=30.0)
    if st != 200:
        err = (data or {}).get("error") if isinstance(data, dict) else str(data)
        return {"ok": False, "error": f"HTTP {st}: {err}"}
    return {"ok": True, "model": m, "message": f"Deleted {m}. Pull it again any time to get it back."}


def get_runtime_status(settings: dict[str, str]) -> dict[str, Any]:
    """Return live AI thinking/phase status, currently loaded Ollama models, and recent telemetry."""
    with _RUNTIME_LOCK:
        rt = dict(_RUNTIME_STATE)
        elapsed_ms = int((time.monotonic() - rt["started_at"]) * 1000) if rt.get("busy") and rt.get("started_at") else 0
        recent = list(_TELEMETRY_LOG[:20])
    prov = (settings.get("ai_active_provider") or "ollama").strip().lower()
    loaded: list[dict[str, Any]] = []
    if prov == "ollama":
        loaded = _fetch_ollama_running_models(settings.get("ai_ollama_url") or "http://127.0.0.1:11434")
    return {
        "ok": True,
        "busy": bool(rt.get("busy")),
        "phase": str(rt.get("phase") or "idle"),
        "provider": str(rt.get("provider") or prov),
        "model": str(rt.get("model") or settings.get(f"ai_{prov if prov != 'openai_compat' else 'openai'}_model") or ""),
        "elapsed_ms": elapsed_ms,
        "last_error": str(rt.get("last_error") or ""),
        "last_telemetry": rt.get("last_telemetry"),
        "loaded_models": loaded,
        "recent_telemetry": recent,
    }


def get_ollama_status(ollama_url: str = "http://127.0.0.1:11434") -> dict[str, Any]:
    url = _normalize_http_url(ollama_url, "http://127.0.0.1:11434")
    cli_path = shutil.which("ollama") or ""
    cli_version = _run_quick([cli_path, "--version"], timeout=2.5) if cli_path else ""
    running = False
    models: list[dict[str, Any]] = []
    err = ""
    hdrs = {}
    okey = _get_raw_key("ollama_api_key")
    if okey:
        hdrs["Authorization"] = f"Bearer {okey}"
    try:
        st, data = _http_json("GET", f"{url}/api/tags", headers=hdrs, timeout=2.5)
        if st == 200 and isinstance(data, dict):
            running = True
            for m in data.get("models") or []:
                if not isinstance(m, dict):
                    continue
                size_b = float(m.get("size") or 0)
                models.append({
                    "name": str(m.get("name") or ""),
                    "size_gb": round(size_b / (1024.0 ** 3), 2) if size_b else 0.0,
                    "modified_at": str(m.get("modified_at") or "")[:19],
                    "family": str((m.get("details") or {}).get("family") or ""),
                    "params": str((m.get("details") or {}).get("parameter_size") or ""),
                })
        else:
            err = f"HTTP {st}: {(data or {}).get('error') or 'Unexpected response'}"
    except Exception as exc:
        err = str(exc)

    loaded_models = _fetch_ollama_running_models(url) if running else []
    with _JOB_LOCK:
        install_copy = dict(_INSTALL_JOB)
        pull_copy = dict(_PULL_JOB)

    return {
        "url": url,
        "is_local": _is_local_url(url),
        "cli_installed": bool(cli_path),
        "cli_path": cli_path,
        "cli_version": cli_version,
        "server_running": running,
        "models": models,
        "loaded_models": loaded_models,
        "error": "" if running else err,
        "install_plan": _install_plan(),
        "install_job": install_copy,
        "pull_job": pull_copy,
    }


def start_ollama_server() -> dict[str, Any]:
    cli_path = shutil.which("ollama")
    if not cli_path:
        return {"ok": False, "error": "Ollama CLI is not installed yet. Complete Step 2 first."}
    kwargs: dict[str, Any] = {
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "stdin": subprocess.DEVNULL,
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
        si = subprocess.STARTUPINFO()
        si.dwFlags |= getattr(subprocess, "STARTF_USESHOWWINDOW", 1)
        si.wShowWindow = 0
        kwargs["startupinfo"] = si
    else:
        kwargs["start_new_session"] = True
    try:
        subprocess.Popen([cli_path, "serve"], **kwargs)
        time.sleep(0.9)
        return {"ok": True, "message": "Started `ollama serve` in the background. Click Refresh Status in a moment."}
    except Exception as exc:
        return {"ok": False, "error": f"Could not start Ollama: {exc}"}


def start_ollama_install(confirmed: bool = False) -> dict[str, Any]:
    plan = _install_plan()
    if not confirmed:
        return {"ok": True, "needs_confirmation": True, "plan": plan}
    if not plan["can_auto_install"]:
        return {"ok": False, "error": plan["note"], "plan": plan}

    with _JOB_LOCK:
        if _INSTALL_JOB["running"]:
            return {"ok": False, "error": "An Ollama install is already running.", "install_job": dict(_INSTALL_JOB)}
        _INSTALL_JOB.update({
            "running": True,
            "status": "running",
            "command": plan["command"],
            "output": "Starting installation...\n",
            "error": "",
            "started_at": dt.datetime.now().isoformat(timespec="seconds"),
            "finished_at": "",
        })

    def _worker() -> None:
        try:
            if plan["method"] == "winget":
                cmd = [
                    "winget", "install", "--id", "Ollama.Ollama", "-e",
                    "--accept-source-agreements", "--accept-package-agreements",
                ]
            elif plan["method"] == "homebrew":
                cmd = ["brew", "install", "ollama"]
            else:
                cmd = ["sh", "-c", "curl -fsSL https://ollama.com/install.sh | sh"]
            run_kw: dict[str, Any] = {"capture_output": True, "text": True, "timeout": 600, "check": False}
            if os.name == "nt":
                run_kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            res = subprocess.run(cmd, **run_kw)
            out = ((res.stdout or "") + "\n" + (res.stderr or "")).strip()[-4000:]
            with _JOB_LOCK:
                _INSTALL_JOB["output"] = out or "(no output)"
                _INSTALL_JOB["running"] = False
                _INSTALL_JOB["finished_at"] = dt.datetime.now().isoformat(timespec="seconds")
                if res.returncode == 0:
                    _INSTALL_JOB["status"] = "completed"
                    _INSTALL_JOB["error"] = ""
                else:
                    _INSTALL_JOB["status"] = "failed"
                    _INSTALL_JOB["error"] = f"Exit code {res.returncode}. Run the command manually in a terminal if sudo/UAC is needed."
        except Exception as exc:
            with _JOB_LOCK:
                _INSTALL_JOB["running"] = False
                _INSTALL_JOB["status"] = "failed"
                _INSTALL_JOB["error"] = str(exc)[:300]
                _INSTALL_JOB["finished_at"] = dt.datetime.now().isoformat(timespec="seconds")

    threading.Thread(target=_worker, daemon=True).start()
    with _JOB_LOCK:
        return {"ok": True, "started": True, "install_job": dict(_INSTALL_JOB), "plan": plan}


def start_model_pull(model_name: str, ollama_url: str = "http://127.0.0.1:11434") -> dict[str, Any]:
    tag = (model_name or "").strip()
    if not _OLLAMA_MODEL_RE.match(tag):
        return {"ok": False, "error": "Invalid model name. Example: qwen2.5:7b or llama3.2:3b"}
    url = _normalize_http_url(ollama_url, "http://127.0.0.1:11434")
    with _JOB_LOCK:
        if _PULL_JOB["running"]:
            return {"ok": False, "error": f"Already pulling {_PULL_JOB['model']}. Wait for it to finish."}
        _PULL_JOB.update({
            "running": True,
            "status": "pulling",
            "model": tag,
            "progress_pct": 0.0,
            "completed_bytes": 0,
            "total_bytes": 0,
            "message": f"Requesting {tag} from Ollama...",
            "error": "",
            "started_at": dt.datetime.now().isoformat(timespec="seconds"),
            "finished_at": "",
        })

    def _worker() -> None:
        try:
            hdrs = {"Content-Type": "application/json", "Accept": "application/json"}
            okey = _get_raw_key("ollama_api_key")
            if okey:
                hdrs["Authorization"] = f"Bearer {okey}"
            body = json.dumps({"name": tag, "stream": True}).encode("utf-8")
            req = urllib.request.Request(f"{url}/api/pull", data=body, headers=hdrs, method="POST")
            with urllib.request.urlopen(req, timeout=1800) as resp:
                for raw_line in resp:
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except Exception:
                        continue
                    if chunk.get("error"):
                        raise RuntimeError(str(chunk["error"]))
                    tot = int(chunk.get("total") or 0)
                    done = int(chunk.get("completed") or 0)
                    pct = round((done / tot) * 100.0, 1) if tot > 0 else _PULL_JOB["progress_pct"]
                    with _JOB_LOCK:
                        _PULL_JOB["message"] = str(chunk.get("status") or "downloading...")[:140]
                        if tot > 0:
                            _PULL_JOB["total_bytes"] = tot
                            _PULL_JOB["completed_bytes"] = done
                            _PULL_JOB["progress_pct"] = pct
            with _JOB_LOCK:
                _PULL_JOB["running"] = False
                _PULL_JOB["status"] = "completed"
                _PULL_JOB["progress_pct"] = 100.0
                _PULL_JOB["message"] = f"Pulled {tag} successfully!"
                _PULL_JOB["finished_at"] = dt.datetime.now().isoformat(timespec="seconds")
        except Exception as exc:
            with _JOB_LOCK:
                _PULL_JOB["running"] = False
                _PULL_JOB["status"] = "failed"
                _PULL_JOB["error"] = str(exc)[:300]
                _PULL_JOB["message"] = "Pull failed — make sure Ollama is running."
                _PULL_JOB["finished_at"] = dt.datetime.now().isoformat(timespec="seconds")

    threading.Thread(target=_worker, daemon=True).start()
    with _JOB_LOCK:
        return {"ok": True, "started": True, "pull_job": dict(_PULL_JOB)}


# ---------------------------------------------------------------------------
# Multi-Provider LLM Client (Ollama, OpenAI-Compatible, Anthropic, Gemini)
# ---------------------------------------------------------------------------


_PROVIDER_MODEL_KEY = {
    "ollama": "ai_ollama_model",
    "openai_compat": "ai_openai_model",
    "anthropic": "ai_anthropic_model",
    "gemini": "ai_gemini_model",
}
_PROVIDER_LABEL = {"ollama": "Ollama", "anthropic": "Anthropic", "gemini": "Gemini"}


def _num(settings: dict[str, str], key: str, default: float, lo: float, hi: float, as_int: bool = False) -> Any:
    try:
        raw = settings.get(key)
        v = float(raw if raw not in (None, "") else default)
        v = max(lo, min(hi, v))
        return int(v) if as_int else v
    except (TypeError, ValueError):
        return int(default) if as_int else default


def resolve_cfg(settings: dict[str, str], provider_override: str | None = None, require_model: bool = True) -> dict[str, Any]:
    """Turn saved settings + the local key store into the plain dict the provider adapters use."""
    provider = (provider_override or settings.get("ai_active_provider") or "ollama").strip().lower()
    if provider not in SUPPORTED_PROVIDERS:
        raise ValueError(f"Unsupported AI provider: {provider}")
    model = (settings.get(_PROVIDER_MODEL_KEY[provider]) or "").strip()
    api_key = ""
    if provider == "ollama":
        base = _normalize_http_url(settings.get("ai_ollama_url") or "", "http://127.0.0.1:11434")
        api_key = _get_raw_key("ollama_api_key")
        if require_model and not model:
            raise ValueError("No model selected yet. Open AI Setup, pick a model (or pull one), then try again.")
    elif provider == "openai_compat":
        base = _normalize_http_url(settings.get("ai_openai_base_url") or "", "https://api.openai.com/v1")
        api_key = _get_raw_key("openai_api_key")
        model = model or ("gpt-4o-mini" if not _prv.is_local_url(base) else "")
        if require_model and not model:
            raise ValueError("No model selected yet. Pick one of the models your local server reports in AI Setup.")
        if require_model and not api_key and not _prv.is_local_url(base):
            raise ValueError("API key not configured for this provider (save it locally in AI Setup).")
    elif provider == "anthropic":
        base = _prv.ANTHROPIC_BASE
        api_key = _get_raw_key("anthropic_api_key")
        model = model or "claude-sonnet-5-5"
        if require_model and not api_key:
            raise ValueError("Anthropic API key not configured (save it locally in AI Setup).")
    else:
        base = _prv.GEMINI_BASE
        api_key = _get_raw_key("gemini_api_key")
        model = model or "gemini-2.0-flash"
        if require_model and not api_key:
            raise ValueError("Gemini API key not configured (save it locally in AI Setup).")

    local = provider == "ollama" and _prv.is_local_url(base) or (provider == "openai_compat" and _prv.is_local_url(base))
    if provider == "openai_compat":
        label = "Your local model server" if local else "The API"
        port = urlparse(base).port
        if local and port == 1234:
            label = "LM Studio"
        elif local and port == 8080:
            label = "llama.cpp"
        elif local and port == 1337:
            label = "Jan"
    else:
        label = _PROVIDER_LABEL[provider]
    keep_alive = str(settings.get("ai_keep_alive") or "5m").strip()[:16]
    if keep_alive not in ("0", "5m", "15m", "30m", "1h"):
        keep_alive = "5m"
    manual_ctx = 0
    raw_ctx = str(settings.get("ai_num_ctx") or "").strip().lower()
    if raw_ctx not in ("", "auto", "0"):
        manual_ctx = _num(settings, "ai_num_ctx", 8192, 1024, 262144, as_int=True)
    return {
        "provider": provider,
        "base": base,
        "model": model,
        "api_key": api_key,
        "label": label,
        "local": local,
        "temperature": _num(settings, "ai_temperature", 0.2, 0.0, 1.5),
        "top_p": _num(settings, "ai_top_p", 0.9, 0.1, 1.0),
        "max_tokens": _num(settings, "ai_max_tokens", 4096, 128, 32768, as_int=True),
        "repeat_penalty": _num(settings, "ai_repeat_penalty", 1.1, 0.9, 1.5),
        "keep_alive": keep_alive,
        "num_ctx_setting": manual_ctx,
        "num_ctx": manual_ctx or 8192,
        "first_token_sec": _num(settings, "ai_first_token_sec", 180 if local else 60, 10, 1800, as_int=True),
        "idle_sec": _num(settings, "ai_idle_sec", 60, 10, 600, as_int=True),
        "total_sec": _num(settings, "ai_total_sec", 600, 30, 3600, as_int=True),
    }


_WINDOW_CACHE: dict[tuple[str, str, str], tuple[float, int | None, str]] = {}
_OLLAMA_AUTO_CAP = 16384  # KV-cache memory grows with the window; keep "auto" laptop-friendly
_CLOUD_DEFAULT_WINDOW = 120000


def resolve_window_info(cfg: dict[str, Any]) -> tuple[int, str, str]:
    """(context window tokens, source, parameter_size string) cached per model."""
    key = (cfg["provider"], cfg["base"], cfg["model"])
    hit = _WINDOW_CACHE.get(key)
    if hit and time.monotonic() - hit[0] < 60:
        model_ctx = hit[1]
        param_size = hit[2] if len(hit) >= 3 else ""
    else:
        meta = _prv.model_meta(cfg) if hasattr(_prv, "model_meta") else {"context_length": _prv.model_context_len(cfg), "parameter_size": ""}
        model_ctx = meta.get("context_length")
        param_size = str(meta.get("parameter_size") or "")
        _WINDOW_CACHE[key] = (time.monotonic(), model_ctx, param_size)
    if cfg.get("num_ctx_setting"):
        return int(cfg["num_ctx_setting"]), "manual", param_size
    if cfg["provider"] == "ollama":
        # Ollama allocates whatever num_ctx we send, so cap it; never exceed what the model supports.
        return max(4096, min(model_ctx or 8192, _OLLAMA_AUTO_CAP)), ("model" if model_ctx else "default"), param_size
    if cfg["local"]:
        # LM Studio / llama.cpp: the loaded context length is what the server really uses.
        return max(2048, model_ctx or 4096), ("server" if model_ctx else "default"), param_size
    return min(model_ctx or _CLOUD_DEFAULT_WINDOW, 200000), ("model" if model_ctx else "default"), param_size


def resolve_window(cfg: dict[str, Any]) -> tuple[int, str]:
    """The context window (tokens) to plan for, and where that number came from."""
    win, src, _ = resolve_window_info(cfg)
    return win, src


def call_llm(
    settings: dict[str, str],
    messages: list[dict[str, str]],
    system_prompt: str,
    provider_override: str | None = None,
    timeout: float = 90.0,
    timeouts: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Non-streaming convenience wrapper (connection test, automations): collects one full reply."""
    cfg = resolve_cfg(settings, provider_override)
    if timeouts:
        cfg.update(timeouts)
    cfg["num_ctx"], _ = resolve_window(cfg)
    msgs: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}] + [
        {"role": m["role"], "content": m["content"]} for m in messages if m.get("role") in ("user", "assistant")
    ]
    t0 = time.monotonic()
    text_parts: list[str] = []
    think_parts: list[str] = []
    done: dict[str, Any] = {}
    for ev in _prv.stream_chat(cfg, msgs):
        if ev["type"] == "token":
            text_parts.append(ev["text"])
        elif ev["type"] == "thinking":
            think_parts.append(ev["text"])
        elif ev["type"] == "done":
            done = ev
    text = "".join(text_parts).strip()
    thinking = "".join(think_parts).strip()
    latency_ms = int((time.monotonic() - t0) * 1000)
    u = done.get("usage") or {}
    p_tok = int(u.get("prompt_tokens") or 0)
    c_tok = int(u.get("completion_tokens") or 0)
    telemetry = {
        "provider": cfg["provider"],
        "model": cfg["model"],
        "latency_ms": latency_ms,
        "ttft_ms": int(done.get("ttft_ms") or 0),
        "prompt_tokens": p_tok,
        "completion_tokens": c_tok,
        "total_tokens": p_tok + c_tok,
        "tokens_per_sec": float(u.get("tokens_per_sec") or 0.0),
        "load_duration_ms": float(u.get("load_duration_ms") or 0.0),
        "prompt_eval_duration_ms": float(u.get("prompt_eval_duration_ms") or 0.0),
        "eval_duration_ms": float(u.get("eval_duration_ms") or 0.0),
        "thinking_chars": len(thinking),
        "response_chars": len(text),
        "finish_reason": str(done.get("finish_reason") or ""),
        "context_window": cfg["num_ctx"],
    }
    return {"provider": cfg["provider"], "model": cfg["model"], "text": text, "thinking": thinking, "latency_ms": latency_ms, "telemetry": telemetry}


def test_provider_connection(settings: dict[str, str], provider_override: str | None = None) -> dict[str, Any]:
    try:
        res = call_llm(
            settings,
            messages=[{"role": "user", "content": "Reply with exactly: OK"}],
            system_prompt="You are a connectivity test. Reply briefly.",
            provider_override=provider_override,
            timeouts={"first_token_sec": 120, "total_sec": 150},
        )
        cfg = resolve_cfg(settings, provider_override)
        window, src = resolve_window(cfg)
        return {
            "ok": True,
            "provider": res["provider"],
            "model": res["model"],
            "latency_ms": res["latency_ms"],
            "reply": (res["text"] or ("(thinking only: " + res["thinking"][:60] + ")" if res["thinking"] else ""))[:160],
            "context_window": window,
            "context_window_source": src,
            "local": bool(cfg["local"]),
        }
    except (AIError, ValueError) as exc:
        return {"ok": False, "error": str(exc)[:320], "code": getattr(exc, "code", "error")}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:320]}


# ---------------------------------------------------------------------------
# All-Data Domain Registry & Context Builder (Strict Sensitive Isolation)
# ---------------------------------------------------------------------------

DATA_DOMAINS: list[dict[str, Any]] = [
    # Non-sensitive domains (ON by default once user opts in)
    {"key": "accounts", "label": "Accounts & Balances", "sensitive": False, "tables": ["accounts", "balance_snapshots"], "order": "id ASC"},
    {"key": "transactions", "label": "Transactions & Categories", "sensitive": False, "tables": ["transactions", "categories", "category_rules"], "order": "date DESC, id DESC"},
    {"key": "budgets_goals", "label": "Budgets & Goals", "sensitive": False, "tables": ["budgets", "goals"], "order": "id DESC"},
    {"key": "subscriptions", "label": "Subscriptions & Bills", "sensitive": False, "tables": ["subscriptions", "subscription_charges"], "order": "id DESC"},
    {"key": "financial_plans", "label": "Long-Term Financial Plans", "sensitive": False, "tables": ["financial_plans", "financial_plan_items"], "order": "id DESC"},
    {"key": "investments", "label": "IRAs, Stocks & 401(k)", "sensitive": False, "tables": ["holdings", "holding_price_history", "ira_contributions", "four01k_contributions", "four01k_holdings"], "order": "id DESC"},
    {"key": "credit", "label": "Credit Monitoring", "sensitive": False, "tables": ["credit_scores"], "order": "date DESC, id DESC"},
    {"key": "jobs_income", "label": "Jobs, Shifts, Paystubs & Gig", "sensitive": False, "tables": ["jobs", "work_shifts", "work_time_off", "paystubs", "spark_entries"], "order": "id DESC"},
    {"key": "school", "label": "School, Courses & Assignments", "sensitive": False, "tables": ["school_semesters", "school_courses", "school_items", "school_aid", "assignments"], "order": "id DESC"},
    {"key": "calendar_planner", "label": "Calendar, Planner & Upkeep", "sensitive": False, "tables": ["appointments", "external_events", "planner_blocks", "planner_daily", "upkeep_items"], "order": "id DESC"},
    {"key": "reminders_routines", "label": "Reminders, Routines & Shopping", "sensitive": False, "tables": ["reminder_lists", "reminders", "routines", "routine_steps", "routine_logs", "shopping_lists", "shopping_items", "shopping_prices", "shopping_trips"], "order": "id DESC"},
    {"key": "notes", "label": "Notes & Folders", "sensitive": False, "tables": ["note_folders", "notes"], "order": "updated_at DESC, id DESC"},
    {"key": "vehicles", "label": "Vehicles & Maintenance", "sensitive": False, "tables": ["vehicles", "vehicle_odometer_logs", "vehicle_maintenance", "vehicle_records"], "order": "id DESC"},
    {"key": "wellness", "label": "Workouts, Sleep, Check-Ins & Plans", "sensitive": False, "tables": ["wellness_workouts", "wellness_daily", "daily_checkins", "workout_plans", "workout_plan_items"], "order": "id DESC"},
    {"key": "medications", "label": "Medications, Supplements & Plans", "sensitive": False, "tables": ["medications", "medication_plans", "medication_logs", "medication_dose_changes", "supplements", "supplement_logs"], "order": "id DESC"},
    {"key": "diet", "label": "Diet, Macros, Water & Fasting", "sensitive": False, "tables": ["diet_entries", "diet_foods", "diet_goals", "diet_fasts"], "order": "id DESC"},
    {"key": "running_disc_golf", "label": "Running & Disc Golf", "sensitive": False, "tables": ["runs", "running_shoes", "disc_golf_discs", "disc_golf_courses", "disc_golf_rounds", "disc_golf_scores", "personal_best_overrides"], "order": "id DESC"},
    {"key": "household_misc", "label": "Household, People & Roadmap", "sensitive": False, "tables": ["saved_people", "household_members", "joint_scopes", "dev_plans", "detector_dismissals", "detector_runs", "hunter_logs"], "order": "id DESC"},
    {"key": "settings_safe", "label": "App Preferences (Non-Secret)", "sensitive": False, "tables": ["settings"], "order": "key ASC"},
    # Sensitive domains (STRICTLY BLOCKED unless dev override + disclaimer accepted)
    {"key": "sensitive_passwords", "label": "Password Manager (Encrypted Index Only)", "sensitive": True, "tables": ["vault_items"], "order": "id DESC"},
    {"key": "sensitive_legacy_vault", "label": "Legacy Vault (Encrypted Index Only)", "sensitive": True, "tables": ["vault_items", "vault_files"], "order": "id DESC"},
    {"key": "sensitive_file_cabinet", "label": "Virtual File Cabinet (Metadata Only)", "sensitive": True, "tables": ["file_cabinet_drawers", "file_cabinet_items"], "order": "id DESC"},
    {"key": "sensitive_mail", "label": "Mail Cache (Subjects/Snippets Only)", "sensitive": True, "tables": ["mail_cache"], "order": "id DESC"},
    {"key": "sensitive_cycle", "label": "Cycle / Period & Intimacy Logs", "sensitive": True, "tables": ["cycle_logs", "cycle_contraception"], "order": "id DESC"},
    {"key": "sensitive_anger", "label": "Private Anger / Emotional Logs", "sensitive": True, "tables": ["anger_logs"], "order": "id DESC"},
]

_DOMAIN_BY_KEY = {d["key"]: d for d in DATA_DOMAINS}
_DROP_COLS_GENERIC = {
    "photo_data", "data_base64", "track_json", "source_pdf_base64",
    "encrypted_payload", "ct", "ciphertext", "data_ct", "iv", "salt",
    "enc_iv", "enc_salt", "enc_iters", "enc_alg", "blob_sha256",
    "pass_salt", "verify_ct", "verify_iv", "blob", "password", "secret",
    "body_text", "body_html",
}


def ai_enabled(settings: dict[str, str]) -> bool:
    """The AI Assistant is a regular feature (`feature_ai_assistant_enabled`); the old Developer Mode
    switch (`dev_ai_integration_enabled`) still counts so nobody who opted in loses it."""
    return settings.get("feature_ai_assistant_enabled") == "true" or settings.get("dev_ai_integration_enabled") == "true"


# Never selectable, whatever the user ticks: passwords stay out of the AI for good.
_NEVER_CONSENT = {"sensitive_passwords"}


def _json_list(settings: dict[str, str], key: str) -> list[str]:
    try:
        v = json.loads(settings.get(key) or "[]")
    except ValueError:
        return []
    return [str(x) for x in v] if isinstance(v, list) else []


def _legacy_override(settings: dict[str, str]) -> bool:
    return settings.get("dev_ai_allow_sensitive_access") == "true" and settings.get("ai_sensitive_disclaimer_accepted") == "true"


def sensitive_allowed(settings: dict[str, str], key: str) -> bool:
    """A sensitive domain is readable only after its own one-time consent (or the old global override)."""
    if key in _NEVER_CONSENT:
        return False
    return key in _json_list(settings, "ai_sensitive_consent_json") or _legacy_override(settings)


def _sensitive_override_active(settings: dict[str, str]) -> bool:
    return bool(_json_list(settings, "ai_sensitive_consent_json")) or _legacy_override(settings)


def cloud_consented(settings: dict[str, str], provider: str) -> bool:
    return provider in _json_list(settings, "ai_cloud_consent_json")


def apply_cloud_filter(settings: dict[str, str]) -> dict[str, str]:
    """Copy of `settings` where sensitive domains the user did not also allow for cloud are removed."""
    allowed = set(_json_list(settings, "ai_cloud_sensitive_domains_json"))
    keep = [k for k in get_enabled_domains(settings) if not _DOMAIN_BY_KEY[k]["sensitive"] or k in allowed]
    out = dict(settings)
    out["ai_context_domains_json"] = json.dumps(sorted(keep))
    return out


def get_enabled_domains(settings: dict[str, str]) -> set[str]:
    raw = (settings.get("ai_context_domains_json") or "").strip()
    allow_sens = _sensitive_override_active(settings)
    if not raw:
        # Default: ALL non-sensitive domains ON, ZERO sensitive domains ON
        return {d["key"] for d in DATA_DOMAINS if not d["sensitive"]}
    try:
        parsed = json.loads(raw)
        if not isinstance(parsed, list):
            return {d["key"] for d in DATA_DOMAINS if not d["sensitive"]}
        chosen = set(str(x) for x in parsed if str(x) in _DOMAIN_BY_KEY)
        return {k for k in chosen if not _DOMAIN_BY_KEY[k]["sensitive"] or sensitive_allowed(settings, k)}
    except Exception:
        return {d["key"] for d in DATA_DOMAINS if not d["sensitive"]}


def list_domains_with_counts(conn: sqlite3.Connection, settings: dict[str, str]) -> list[dict[str, Any]]:
    enabled = get_enabled_domains(settings)
    allow_sens = _sensitive_override_active(settings)
    out: list[dict[str, Any]] = []
    for d in DATA_DOMAINS:
        total = 0
        for tbl in d["tables"]:
            try:
                if tbl == "vault_items":
                    scope_sql = "vault_scope = 'password'" if d["key"] == "sensitive_passwords" else "vault_scope = 'safe'"
                    total += int(conn.execute(f"SELECT COUNT(*) FROM vault_items WHERE {scope_sql}").fetchone()[0])
                else:
                    total += int(conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
            except Exception:
                pass
        out.append({
            "key": d["key"],
            "label": d["label"],
            "sensitive": d["sensitive"],
            "tables": d["tables"],
            "row_count": total,
            "enabled": d["key"] in enabled,
            "locked": bool(d["sensitive"] and not allow_sens),
        })
    return out


def _sanitize_row(tbl: str, row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in row.items():
        kl = k.lower()
        if kl in _DROP_COLS_GENERIC:
            continue
        if tbl == "vault_items" and kl in ("encrypted_json", "enc_data", "password_enc", "secret_enc", "payload", "body_enc"):
            continue
        if tbl == "file_cabinet_items" and kl in ("enc_meta", "blob_enc"):
            continue
        if tbl == "settings":
            key_str = str(row.get("key") or "").lower()
            if any(sub in key_str for sub in _SECRET_SETTING_SUBSTRINGS):
                return {}
        if isinstance(v, str) and len(v) > 220:
            v = v[:220] + "…"
        if v is None or v == "":
            continue
        out[k] = v
    return out


def _extract_keywords(prompt: str) -> list[str]:
    stop = {
        "the", "and", "for", "with", "that", "this", "what", "how", "can", "you",
        "my", "me", "are", "from", "all", "have", "has", "add", "new", "show",
        "list", "give", "about", "into", "your", "when", "where", "who", "why",
        "much", "many", "last", "next", "this", "week", "month", "year", "today",
    }
    words = [w.lower() for w in re.findall(r"[a-zA-Z0-9]{3,}", prompt or "")]
    seen = []
    for w in words:
        if w not in stop and w not in seen:
            seen.append(w)
    return seen[:8]


def _score_domain_relevance(domain: dict[str, Any], prompt_lower: str) -> int:
    hints = {
        "accounts": ("account", "balance", "bank", "cash", "checking", "saving", "card", "loan", "debt", "net worth"),
        "transactions": ("spend", "spent", "transaction", "expense", "income", "buy", "bought", "grocer", "gas", "cost", "pay"),
        "budgets_goals": ("budget", "goal", "save", "saving", "target"),
        "subscriptions": ("bill", "sub", "subscription", "netflix", "spotify", "rent", "utility", "due", "recurring"),
        "financial_plans": ("plan", "payoff", "avalanche", "snowball", "retire", "car", "debt"),
        "investments": ("stock", "ira", "roth", "401k", "invest", "portfolio", "ticker"),
        "credit": ("credit", "score", "fico", "utilization", "bureau"),
        "jobs_income": ("job", "work", "shift", "paystub", "paycheck", "spark", "tip", "mileage", "hour", "salary"),
        "school": ("school", "class", "course", "homework", "assignment", "exam", "semester", "gpa", "tuition"),
        "calendar_planner": ("calendar", "event", "appointment", "planner", "schedule", "upkeep", "today", "tomorrow", "week"),
        "reminders_routines": ("remind", "todo", "task", "routine", "habit", "shop", "grocery", "list", "buy"),
        "notes": ("note", "folder", "write", "wrote", "idea"),
        "vehicles": ("car", "vehicle", "truck", "oil", "tire", "odometer", "mile", "maintenance", "registration"),
        "wellness": ("workout", "gym", "sleep", "weight", "water", "step", "mood", "check-in", "checkin", "health"),
        "medications": ("med", "pill", "dose", "prescription", "supplement", "refill", "vitamin"),
        "diet": ("diet", "meal", "food", "calorie", "kcal", "protein", "carb", "fat", "macro", "fasting", "eat", "ate", "breakfast", "lunch", "dinner", "snack"),
        "running_disc_golf": ("run", "pace", "shoe", "disc", "golf", "hole", "par", "round", "garmin"),
        "household_misc": ("household", "roadmap", "people", "split", "joint"),
        "settings_safe": ("setting", "theme", "currency", "backup", "update"),
        "sensitive_passwords": ("password", "login", "credential"),
        "sensitive_legacy_vault": ("vault", "safe"),
        "sensitive_file_cabinet": ("cabinet", "file", "pdf", "scan", "receipt", "document"),
        "sensitive_mail": ("mail", "email", "inbox", "message"),
        "sensitive_cycle": ("period", "cycle", "ovulation", "symptom", "contraception", "iud"),
        "sensitive_anger": ("anger", "trigger", "frustrat", "mood"),
    }
    score = 1
    for kw in hints.get(domain["key"], ()):
        if kw in prompt_lower:
            score += 4
    return score


CONTEXT_DEPTH_PRESETS: dict[str, dict[str, Any]] = {
    "compact": {"label": "Compact", "chars": 12000, "desc": "Fast & light (~3K tok) for small 1B–3B local models."},
    "balanced": {"label": "Balanced", "chars": 32000, "desc": "Recommended (~8K tok): full analytics digest + recent records."},
    "deep": {"label": "Deep", "chars": 72000, "desc": "Detailed (~18K tok): wide history for 14B–32B or cloud models."},
    "full": {"label": "Full", "chars": 160000, "desc": "Maximum (~40K tok): broadest possible view across all enabled modules."},
}

_CRITICAL_FIN_FIELDS = {"monthly_payment", "original_amount", "apr", "credit_limit", "balance", "due_day", "amount", "next_due_date", "loan_subsidy_type", "is_deferred", "payment_start_date"}


def _build_data_glossary_and_digest(conn: sqlite3.Connection, enabled: set[str]) -> str:
    """Build a concise plain-English data dictionary plus pre-computed cross-module numbers."""
    today = dt.date.today()
    d30 = (today - dt.timedelta(days=30)).isoformat()
    d90 = (today - dt.timedelta(days=90)).isoformat()
    today_s = today.isoformat()
    yr = today.year
    yr_start = f"{yr}-01-01"
    out: list[str] = [
        "DATA GUIDE (what fields mean in LifeLedger):",
        "- accounts: checking/savings/investments = positive asset value; credit_card/car_loan/student_loan/loan/pay_in_4 = balance OWED. due_day is the anchored monthly due day (never shifts when paid early). is_deferred=1 means loan payments paused.",
        "- transactions: amount is always positive; type is income/deposit (money in), expense/payment/withdrawal/fee (money out), or transfer (between own accounts, NOT spending). source shows plaid/import/manual/subscription.",
        "- subscriptions: recurring bills/auto-pays; due_day is anchored; early_paid_date/early_paid_for_due indicate an early payment already covered that cycle.",
        "- spark_entries: Walmart Spark & gig payouts (base_pay, tips, incentives, mileage, hours_worked, trips_count). Daily rows have week_start == week_end.",
        "- disc_golf_rounds: 18-hole standard rounds vs 21H+/9H extra-hole/short layouts (kept separate in analytics).",
    ]
    digest: list[str] = ["\nLIVE ANALYTICS DIGEST (exact computed totals):"]

    if "accounts" in enabled:
        try:
            accs = [dict(r) for r in conn.execute(
                "SELECT id, name, institution, type, balance, monthly_payment, apr, credit_limit, due_day, original_amount, loan_subsidy_type, is_deferred FROM accounts WHERE is_active = 1 ORDER BY name ASC"
            ).fetchall()]
            assets = sum(float(a["balance"] or 0) for a in accs if not is_liability_type(a["type"]))
            debt = sum(float(a["balance"] or 0) for a in accs if is_liability_type(a["type"]))
            cc_bal = sum(float(a["balance"] or 0) for a in accs if a["type"] == "credit_card")
            cc_lim = sum(float(a["credit_limit"] or 0) for a in accs if a["type"] == "credit_card" and float(a["credit_limit"] or 0) > 0)
            util = round(cc_bal / cc_lim * 100, 1) if cc_lim > 0 else 0.0
            digest.append(f"- Net Worth: ${assets - debt:,.2f} (Assets=${assets:,.2f}, Debt=${debt:,.2f}, Credit Util={util}%)")
            for a in accs:
                liab = is_liability_type(a["type"])
                bits = [f"id={a['id']}", str(a["type"]), f"{'owed' if liab else 'bal'}=${float(a['balance'] or 0):,.2f}"]
                if a.get("monthly_payment"):
                    bits.append(f"pmt=${float(a['monthly_payment']):,.2f}/mo")
                if a.get("apr"):
                    bits.append(f"APR={float(a['apr']):.2f}%")
                if a.get("due_day"):
                    bits.append(f"due_day={a['due_day']}")
                if a.get("original_amount"):
                    bits.append(f"orig=${float(a['original_amount']):,.2f}")
                if a.get("loan_subsidy_type"):
                    bits.append(str(a["loan_subsidy_type"]))
                if a.get("is_deferred"):
                    bits.append("DEFERRED")
                digest.append(f"  • {a['name']}: " + ", ".join(bits))
        except Exception:
            pass

    if "transactions" in enabled:
        try:
            from .analytics import NOT_INVESTMENT_FLOW_SQL as _NIF  # brokerage-internal activity is not income/spending
            for lbl, start_d in (("Last 30d", d30), ("Last 90d", d90), (f"YTD {yr}", yr_start)):
                inc = float(conn.execute(
                    "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE date >= ? AND date <= ? AND type IN ('income','deposit','dividend','interest') AND to_account_id IS NULL AND " + _NIF + "",
                    (start_d, today_s),
                ).fetchone()[0] or 0)
                spd = float(conn.execute(
                    "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE date >= ? AND date <= ? AND type IN ('expense','payment','withdrawal','fee') AND to_account_id IS NULL AND " + _NIF + "",
                    (start_d, today_s),
                ).fetchone()[0] or 0)
                cnt = int(conn.execute("SELECT COUNT(*) FROM transactions WHERE date >= ? AND date <= ?", (start_d, today_s)).fetchone()[0] or 0)
                digest.append(f"- Cashflow ({lbl}, {cnt} tx): Income=${inc:,.2f} | Spending=${spd:,.2f} | Net=${inc - spd:,.2f}")
            top_cats = conn.execute(
                "SELECT category, COALESCE(SUM(amount), 0) AS s, COUNT(*) AS c FROM transactions WHERE date >= ? AND date <= ? AND type IN ('expense','payment','withdrawal','fee') AND to_account_id IS NULL AND " + _NIF + " GROUP BY category ORDER BY s DESC LIMIT 8",
                (d30, today_s),
            ).fetchall()
            if top_cats:
                digest.append("  • Top Spending Categories (Last 30d): " + " | ".join(f"{r['category']}: ${float(r['s']):,.2f} ({r['c']} tx)" for r in top_cats))
        except Exception:
            pass

    if "subscriptions" in enabled:
        try:
            subs = conn.execute(
                "SELECT id, name, amount, frequency, next_due_date, due_day, auto_deduct, early_paid_date, status FROM subscriptions WHERE status IN ('active','trial') ORDER BY next_due_date ASC LIMIT 20"
            ).fetchall()
            if subs:
                mo_tot = sum(float(r["amount"] or 0) for r in subs if (r["frequency"] or "monthly") == "monthly")
                digest.append(f"- Active Bills/Subs ({len(subs)} shown, monthly-cadence sum=${mo_tot:,.2f}):")
                for r in subs:
                    ep = f", PAID EARLY {r['early_paid_date']}" if r["early_paid_date"] else ""
                    digest.append(f"  • id={r['id']} {r['name']}: ${float(r['amount'] or 0):,.2f} ({r['frequency']}, next={r['next_due_date']}, due_day={r['due_day'] or '?'}, {'auto' if r['auto_deduct'] else 'manual'}{ep})")
        except Exception:
            pass

    if "jobs_income" in enabled:
        try:
            sp = conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(base_pay+tips+incentives),0), COALESCE(SUM(tips),0), COALESCE(SUM(mileage),0), COALESCE(SUM(hours_worked),0) FROM spark_entries WHERE week_start >= ?",
                (yr_start,),
            ).fetchone()
            if sp and int(sp[0] or 0) > 0:
                hrs = float(sp[4] or 0)
                mi = float(sp[3] or 0)
                gr = float(sp[1] or 0)
                digest.append(f"- Spark/Gig YTD ({yr}): {sp[0]} entries | Gross=${gr:,.2f} (Tips=${float(sp[2] or 0):,.2f}) | {mi:,.1f} mi | {hrs:,.1f}h" + (f" | ${gr/hrs:,.2f}/hr" if hrs > 0 else "") + (f" | ${gr/mi:,.2f}/mi" if mi > 0 else ""))
        except Exception:
            pass
        try:
            ps = conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(gross_pay),0), COALESCE(SUM(net_pay),0) FROM paystubs WHERE pay_date >= ?",
                (yr_start,),
            ).fetchone()
            if ps and int(ps[0] or 0) > 0:
                digest.append(f"- W-2 Paystubs YTD ({yr}): {ps[0]} stubs | Gross=${float(ps[1] or 0):,.2f} | Net=${float(ps[2] or 0):,.2f}")
        except Exception:
            pass

    if "running_disc_golf" in enabled:
        try:
            dgr = conn.execute("SELECT COUNT(*), COUNT(DISTINCT course_name) FROM disc_golf_rounds").fetchone()
            dgd = conn.execute("SELECT COUNT(*) FROM disc_golf_discs WHERE status = 'in_bag'").fetchone()
            if dgr and int(dgr[0] or 0) > 0:
                digest.append(f"- Disc Golf: {dgr[0]} rounds across {dgr[1]} courses | {dgd[0] if dgd else 0} discs in bag")
        except Exception:
            pass

    if "running_disc_golf" in enabled:
        try:
            rn = conn.execute("SELECT COUNT(*), COALESCE(SUM(distance_mi), 0) FROM runs").fetchone()
            if rn and int(rn[0] or 0) > 0:
                digest.append(f"- Running: {rn[0]} runs | {float(rn[1] or 0):,.1f} mi total")
        except Exception:
            pass

    if "budgets_goals" in enabled:
        try:
            brows = conn.execute("SELECT category, weekly_limit FROM budgets ORDER BY weekly_limit DESC LIMIT 12").fetchall()
            if brows:
                digest.append("- Budgets (weekly limits): " + " | ".join(f"{r['category']}: ${float(r['weekly_limit'] or 0):,.2f}/wk" for r in brows))
        except Exception:
            pass

    try:
        from . import ai_capability, ai_tools

        digest += ai_tools.headline_lines(conn, get_settings(conn), enabled)
    except Exception:
        pass
    return "\n".join(out + (digest if len(digest) > 1 else []))


def build_context(
    conn: sqlite3.Connection,
    settings: dict[str, str],
    user_prompt: str = "",
    budget_chars: int | None = None,
    digest_only: bool = False,
) -> tuple[str, dict[str, Any]]:
    """`budget_chars` is the room the model's context window leaves for data; it can only lower the budget."""
    depth_key = str(settings.get("ai_context_depth") or "balanced").strip().lower()
    raw_budget = settings.get("ai_context_budget_chars")
    # The depth preset wins; the typed budget only applies when depth is "custom".
    if depth_key == "custom" and raw_budget not in (None, ""):
        try:
            budget = max(4000, min(200000, int(float(raw_budget))))
        except (TypeError, ValueError):
            budget = int(CONTEXT_DEPTH_PRESETS["balanced"]["chars"])
    else:
        budget = int((CONTEXT_DEPTH_PRESETS.get(depth_key) or CONTEXT_DEPTH_PRESETS["balanced"])["chars"])
    if budget_chars is not None:
        budget = max(2500, min(budget, int(budget_chars)))
    enabled = get_enabled_domains(settings)
    allow_sens = _sensitive_override_active(settings)
    keywords = _extract_keywords(user_prompt)
    prompt_lower = (user_prompt or "").lower()

    lines: list[str] = [
        f"Current Date/Time: {dt.datetime.now().isoformat(timespec='minutes')}",
        f"App: LifeLedger Desktop (local SQLite, context_depth={depth_key}, budget={budget} chars, sensitive_override={'ON' if allow_sens else 'OFF'})",
        _build_data_glossary_and_digest(conn, enabled),
    ]
    used_chars = sum(len(x) + 1 for x in lines)

    # High-level cross-domain KPI summary when enabled
    summary_parts: list[str] = []
    if "accounts" in enabled:
        try:
            accs = conn.execute("SELECT name, type, balance, monthly_payment, apr, due_day FROM accounts WHERE is_active = 1").fetchall()
            cash = sum(float(r["balance"] or 0) for r in accs if not is_liability_type(r["type"]))
            debt = sum(float(r["balance"] or 0) for r in accs if is_liability_type(r["type"]))
            summary_parts.append(f"Accounts: {len(accs)} active | Cash/Assets=${cash:,.2f} | Debt=${debt:,.2f} | Net=${cash - debt:,.2f}")
        except Exception:
            pass
    if "subscriptions" in enabled:
        try:
            sc = conn.execute("SELECT COUNT(*), COALESCE(SUM(amount), 0) FROM subscriptions WHERE status = 'active'").fetchone()
            summary_parts.append(f"Active Subscriptions/Bills: {sc[0]} (sum=${float(sc[1] or 0):,.2f})")
        except Exception:
            pass
    if "reminders_routines" in enabled:
        try:
            rc = conn.execute("SELECT COUNT(*) FROM reminders WHERE is_completed = 0").fetchone()[0]
            summary_parts.append(f"Open Reminders: {rc}")
        except Exception:
            pass
    if "school" in enabled:
        try:
            ac = conn.execute("SELECT COUNT(*) FROM assignments WHERE status != 'completed'").fetchone()[0]
            summary_parts.append(f"Open Assignments: {ac}")
        except Exception:
            pass
    if summary_parts:
        hdr = "SNAPSHOT: " + " • ".join(summary_parts)
        lines.append(hdr)
        used_chars += len(hdr) + 1

    included_domains: list[dict[str, Any]] = []
    blocked_sensitive: list[str] = []

    ordered = sorted(
        DATA_DOMAINS,
        key=lambda d: (-_score_domain_relevance(d, prompt_lower), d["sensitive"], d["key"]),
    )
    # digest_only: the model has data tools, so send just the briefing and let it look the rest up.
    active_domains = [] if digest_only else [d for d in ordered if d["key"] in enabled]
    for d in DATA_DOMAINS:
        if d["sensitive"] and d["key"] not in enabled:
            blocked_sensitive.append(d["key"])

    if active_domains:
        # Allocate budget proportionally by relevance
        total_w = sum(_score_domain_relevance(d, prompt_lower) for d in active_domains) or 1
        remaining = max(0, budget - used_chars)
        for d in active_domains:
            if used_chars >= budget - 80:
                break
            rel = _score_domain_relevance(d, prompt_lower)
            dom_budget = max(450, min(int(remaining * (rel / total_w) * 1.45), budget - used_chars))
            dom_lines = [f"\n## [{d['key']}] {d['label']}{' (SENSITIVE)' if d['sensitive'] else ''}"]
            dom_chars = len(dom_lines[0]) + 1
            dom_rows = 0

            for tbl in d["tables"]:
                if dom_chars >= dom_budget - 60:
                    break
                try:
                    cols = [r["name"] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()]
                except Exception:
                    continue
                if not cols:
                    continue
                where_sql = ""
                params: list[Any] = []
                if tbl == "vault_items":
                    where_sql = "WHERE vault_scope = 'password'" if d["key"] == "sensitive_passwords" else "WHERE vault_scope = 'safe'"
                row_limit = 60 if (budget >= 60000 and rel >= 5) else (35 if budget >= 28000 else (25 if rel >= 5 else 12))
                if tbl in ("accounts", "goals", "subscriptions", "medications", "vehicles", "financial_plans", "jobs"):
                    row_limit = 60 if budget >= 60000 else 35
                order_expr = d["order"] if "id" in d["order"] and "id" in cols else ""
                if tbl == "transactions":
                    order_expr = "date DESC, id DESC"
                elif tbl == "settings":
                    order_expr = "key ASC"
                elif "id" in cols:
                    order_expr = "id DESC"
                order_sql = f"ORDER BY {order_expr}" if order_expr else ""

                # Keyword matches first if prompt has meaningful words
                rows_raw = []
                seen_ids = set()
                if keywords and tbl not in ("settings", "vault_items", "vault_files"):
                    text_cols = [c for c in cols if c not in _DROP_COLS_GENERIC][:6]
                    if text_cols:
                        likes = " OR ".join(f"CAST({c} AS TEXT) LIKE ?" for c in text_cols)
                        kw_where = f"({where_sql[6:]}) AND ({likes})" if where_sql else f"({likes})"
                        kw_params = [f"%{keywords[0]}%" for _ in text_cols]
                        try:
                            for r in conn.execute(f"SELECT * FROM {tbl} WHERE {kw_where} {order_sql} LIMIT 8", kw_params).fetchall():
                                rd = dict(r)
                                rid = rd.get("id")
                                if rid is not None:
                                    seen_ids.add(rid)
                                rows_raw.append(rd)
                        except Exception:
                            pass
                try:
                    for r in conn.execute(f"SELECT * FROM {tbl} {where_sql} {order_sql} LIMIT {row_limit}", params).fetchall():
                        rd = dict(r)
                        rid = rd.get("id")
                        if rid is not None and rid in seen_ids:
                            continue
                        rows_raw.append(rd)
                except Exception:
                    continue

                tbl_lines: list[str] = []
                for rd in rows_raw:
                    san = _sanitize_row(tbl, rd)
                    if not san:
                        continue
                    row_s = json.dumps(san, separators=(",", ":"), ensure_ascii=False)
                    if dom_chars + len(row_s) + 1 > dom_budget:
                        break
                    tbl_lines.append(row_s)
                    dom_chars += len(row_s) + 1
                    dom_rows += 1
                if tbl_lines:
                    hdr = f"Table {tbl} ({len(tbl_lines)} shown):"
                    dom_lines.append(hdr)
                    dom_lines.extend(tbl_lines)
                    dom_chars += len(hdr) + 1

            if dom_rows > 0:
                chunk = "\n".join(dom_lines)
                lines.append(chunk)
                used_chars += len(chunk) + 1
                included_domains.append({"key": d["key"], "label": d["label"], "rows": dom_rows, "sensitive": d["sensitive"]})

    text = "\n".join(lines)
    manifest = {
        "char_count": len(text),
        "budget_chars": budget,
        "est_tokens": max(1, len(text) // 4),
        "included_domains": included_domains,
        "blocked_sensitive_domains": blocked_sensitive,
        "hard_blocked_count": len(HARD_BLOCKED_TABLES),
        "sensitive_override_active": allow_sens,
        "keywords_matched": keywords,
    }
    return text, manifest


# ---------------------------------------------------------------------------
# Agent Action Specs, Parsing, Review Queue, Backup & Execution
# ---------------------------------------------------------------------------

ACTION_SPECS: dict[str, dict[str, Any]] = {
    "add_transaction": {"table": "transactions", "domain": "transactions", "risk": "high", "tier": "high_write", "op": "insert"},
    "update_transaction": {"table": "transactions", "domain": "transactions", "risk": "high", "tier": "high_write", "op": "update"},
    "delete_transaction": {"table": "transactions", "domain": "transactions", "risk": "high", "tier": "high_write", "op": "delete"},
    "add_account": {"table": "accounts", "domain": "accounts", "risk": "high", "tier": "high_write", "op": "insert"},
    "update_account": {"table": "accounts", "domain": "accounts", "risk": "high", "tier": "high_write", "op": "update"},
    "add_subscription": {"table": "subscriptions", "domain": "subscriptions", "risk": "high", "tier": "high_write", "op": "insert"},
    "update_subscription": {"table": "subscriptions", "domain": "subscriptions", "risk": "high", "tier": "high_write", "op": "update"},
    "delete_subscription": {"table": "subscriptions", "domain": "subscriptions", "risk": "high", "tier": "high_write", "op": "delete"},
    "add_goal": {"table": "goals", "domain": "budgets_goals", "risk": "medium", "tier": "medium_write", "op": "insert"},
    "update_goal": {"table": "goals", "domain": "budgets_goals", "risk": "medium", "tier": "medium_write", "op": "update"},
    "delete_goal": {"table": "goals", "domain": "budgets_goals", "risk": "high", "tier": "high_write", "op": "delete"},
    "add_note": {"table": "notes", "domain": "notes", "risk": "low", "tier": "low_write", "op": "insert"},
    "update_note": {"table": "notes", "domain": "notes", "risk": "medium", "tier": "medium_write", "op": "update"},
    "delete_note": {"table": "notes", "domain": "notes", "risk": "high", "tier": "high_write", "op": "delete"},
    "add_reminder": {"table": "reminders", "domain": "reminders_routines", "risk": "low", "tier": "low_write", "op": "insert"},
    "complete_reminder": {"table": "reminders", "domain": "reminders_routines", "risk": "low", "tier": "low_write", "op": "update"},
    "delete_reminder": {"table": "reminders", "domain": "reminders_routines", "risk": "high", "tier": "high_write", "op": "delete"},
    "add_shopping_item": {"table": "shopping_items", "domain": "reminders_routines", "risk": "low", "tier": "low_write", "op": "insert"},
    "update_shopping_item": {"table": "shopping_items", "domain": "reminders_routines", "risk": "medium", "tier": "medium_write", "op": "update"},
    "delete_shopping_item": {"table": "shopping_items", "domain": "reminders_routines", "risk": "high", "tier": "high_write", "op": "delete"},
    "add_assignment": {"table": "assignments", "domain": "school", "risk": "low", "tier": "low_write", "op": "insert"},
    "update_assignment": {"table": "assignments", "domain": "school", "risk": "medium", "tier": "medium_write", "op": "update"},
    "add_workout": {"table": "wellness_workouts", "domain": "wellness", "risk": "low", "tier": "low_write", "op": "insert"},
    "add_daily_wellness": {"table": "wellness_daily", "domain": "wellness", "risk": "low", "tier": "low_write", "op": "insert"},
    "add_medication": {"table": "medications", "domain": "medications", "risk": "high", "tier": "high_write", "op": "insert"},
    "update_medication": {"table": "medications", "domain": "medications", "risk": "high", "tier": "high_write", "op": "update"},
    "add_diet_entry": {"table": "diet_entries", "domain": "diet", "risk": "low", "tier": "low_write", "op": "insert"},
    "add_appointment": {"table": "appointments", "domain": "calendar_planner", "risk": "low", "tier": "low_write", "op": "insert"},
    "update_appointment": {"table": "appointments", "domain": "calendar_planner", "risk": "medium", "tier": "medium_write", "op": "update"},
    "add_planner_block": {"table": "planner_blocks", "domain": "calendar_planner", "risk": "low", "tier": "low_write", "op": "insert"},
    "update_planner_block": {"table": "planner_blocks", "domain": "calendar_planner", "risk": "medium", "tier": "medium_write", "op": "update"},
    "add_financial_plan": {"table": "financial_plans", "domain": "financial_plans", "risk": "medium", "tier": "medium_write", "op": "insert"},
    "update_financial_plan": {"table": "financial_plans", "domain": "financial_plans", "risk": "medium", "tier": "medium_write", "op": "update"},
    "add_vehicle": {"table": "vehicles", "domain": "vehicles", "risk": "medium", "tier": "medium_write", "op": "insert"},
    "update_vehicle": {"table": "vehicles", "domain": "vehicles", "risk": "medium", "tier": "medium_write", "op": "update"},
    "add_vehicle_maintenance": {"table": "vehicle_maintenance", "domain": "vehicles", "risk": "low", "tier": "low_write", "op": "insert"},
    "add_spark_entry": {"table": "spark_entries", "domain": "jobs_income", "risk": "medium", "tier": "medium_write", "op": "insert"},
    "update_spark_entry": {"table": "spark_entries", "domain": "jobs_income", "risk": "medium", "tier": "medium_write", "op": "update"},
    "add_running_entry": {"table": "runs", "domain": "running_disc_golf", "risk": "low", "tier": "low_write", "op": "insert"},
    "add_disc_golf_disc": {"table": "disc_golf_discs", "domain": "running_disc_golf", "risk": "low", "tier": "low_write", "op": "insert"},
    "update_disc_golf_disc": {"table": "disc_golf_discs", "domain": "running_disc_golf", "risk": "medium", "tier": "medium_write", "op": "update"},
    "update_disc_golf_course": {"table": "disc_golf_courses", "domain": "running_disc_golf", "risk": "medium", "tier": "medium_write", "op": "update"},
    "add_upkeep": {"table": "upkeep_items", "domain": "calendar_planner", "risk": "low", "tier": "low_write", "op": "insert"},
    "set_budget": {"table": "budgets", "domain": "budgets_goals", "risk": "medium", "tier": "medium_write", "op": "upsert"},
    "update_setting": {"table": "settings", "domain": "settings_safe", "risk": "medium", "tier": "medium_write", "op": "setting"},
    "update_settings": {"table": "settings", "domain": "settings_safe", "risk": "medium", "tier": "medium_write", "op": "settings_batch"},
    "set_theme": {"table": "settings", "domain": "settings_safe", "risk": "medium", "tier": "medium_write", "op": "theme"},
    "set_modules": {"table": "settings", "domain": "settings_safe", "risk": "medium", "tier": "medium_write", "op": "client_modules"},
    "run_task": {"table": "tasks", "domain": "settings_safe", "risk": "medium", "tier": "medium_write", "op": "task"},
    "add_category_rule": {"table": "category_rules", "domain": "transactions", "risk": "medium", "tier": "medium_write", "op": "insert"},
    "add_ai_automation": {"table": "ai_automations", "domain": "settings_safe", "risk": "medium", "tier": "medium_write", "op": "insert"},
}


def build_system_prompt(context_text: str, settings: dict[str, str] | None = None, tools: bool = False, profile: dict[str, Any] | None = None) -> str:
    s = settings or {}
    action_names = ", ".join(sorted(ACTION_SPECS.keys()))
    style_key = str(s.get("ai_response_style") or "balanced").strip().lower()
    style_info = RESPONSE_STYLES.get(style_key) or RESPONSE_STYLES["balanced"]
    custom_inst = str(s.get("ai_custom_instructions") or "").strip()[:1200]
    safe_keys = ", ".join(sorted(SAFE_AI_MUTABLE_SETTINGS))
    prof = profile or {}
    if tools and prof.get("prompt") == "compact":
        today = dt.date.today()
        return (
            f"You are LifeLedger AI. Today is {today.isoformat()}."
            + (f" Currency: {s.get('currency')}." if s.get("currency") else "") + "\n"
            "Call tools for exact numbers; never guess.\n"
            "- money(op='query'|'compare'|'accounts'|'bills'|'budget', period='this_month'|'last_month')\n"
            "- search(query) = find any item\n"
            "- get_module(name) = dashboard, goals, subscriptions, investments, credit, school, assignments, vehicles, wellness, running, disc_golf, diet, calendar, my_day, reminders\n"
            "- get_summary(modules[], period, depth?) = multi-module snapshot in one call\n"
            "- get_preferences(group?) = current theme, layout, home screen, notifications, modules & runnable tasks\n"
            "- propose_actions(actions) = propose changes (incl. update_settings, set_theme, set_modules, run_task). For vague requests like 'redo my home screen' or 'turn off school', call get_preferences first and propose ONE batched change set instead of asking many questions.\n"
            f"STYLE: {style_info[0]}. Be concise and exact.\n"
            + (f"NOTES: {custom_inst[:400]}\n" if custom_inst else "")
            + f"=== BRIEFING ===\n{context_text}\n=== END ==="
        )
    if tools:
        today = dt.date.today()
        parallel_line = "- When you need multiple independent lookups, call those tools in parallel in one turn.\n" if prof.get("parallel_hint") else ""
        return (
            f"You are LifeLedger AI, a personal life & finance assistant inside LifeLedger Desktop. Today is {today.strftime('%A')} {today.isoformat()}."
            + (f" Currency: {s.get('currency')}." if s.get("currency") else "") + "\n"
            "HOW TO ANSWER:\n"
            "- The BRIEFING below has headline numbers. For anything else (a date range, category, merchant, list, trend, record) CALL A TOOL. Never guess or estimate a number you can look up.\n"
            "- query_transactions = exact spending/income maths (pass `period` like this_month or last_month; never work out dates yourself). compare_spending = two periods side by side, with the biggest changes ranked. get_module = the app's own analytics (same numbers as its screens). search = find things by keyword. get_records = raw rows. describe_data = what exists.\n"
            + parallel_line
            + "- Say briefly what you looked at (e.g. \"from your transactions, Mar 1-31\"). If a tool errors or returns nothing, say so; if an area is switched off or blocked, say you can't see it.\n"
            "- Be specific: exact names, dollar amounts, dates, percentages. Answer as shortly as the question allows.\n"
            "- You are NOT a licensed financial advisor, tax professional, or doctor.\n"
            f"RESPONSE STYLE ({style_info[0]}): {style_info[2]}\n"
            + (f"USER CUSTOM INSTRUCTIONS: {custom_inst}\n" if custom_inst else "")
            + "CHANGING DATA: only through the propose_actions tool; depending on the user's autonomy setting, low-risk adds may apply immediately with backup and Undo while higher-risk changes wait for approval. "
            "Propose only what was asked, or safe additive items (notes, reminders, goals, budgets, shopping items, tasks) for planning requests. "
            "NEVER propose changing loan/bill payment amounts, balances, APRs, credit limits, due days, medication dosages, or deleting anything unless the user explicitly asked for that exact change. "
            "CUSTOMIZING & VAGUE REQUESTS: For requests like 'redo my home screen', 'recolor my home screen', 'turn off school', 'change my start page', 'sync my bank stuff', or 'add a gym reminder every weekday', call get_preferences first, then propose ONE batched change set (e.g. update_settings + set_theme + set_modules together) instead of asking lots of questions. Only ask if something truly cannot be guessed. Use run_task for bank_sync, server_sync, detector_scan, refresh_prices, run_backup, or open_view.\n"
            f"Allowed action_type values: {action_names}. "
            "Updates/deletes need `target_id` from a tool result. set_budget payload: {\"category\": \"Groceries\", \"weekly_limit\": 125}.\n\n"
            "=== BRIEFING ===\n"
            f"{context_text}\n"
            "=== END BRIEFING ==="
        )
    return (
        "You are LifeLedger AI, a sharp, specific personal life & finance assistant running inside LifeLedger Desktop.\n"
        "You answer accurately using the LIVE ANALYTICS DIGEST, DATA GUIDE, and LifeLedger records below. Never invent numbers, dates, or transactions.\n"
        "QUALITY RULES:\n"
        "- Be SPECIFIC and concrete — cite exact account names, dollar amounts, percentages, categories, dates, and trends from the context instead of vague generic tips.\n"
        "- When asked what data you can see, summarize the enabled domains, totals, and counts clearly using the DATA GUIDE and LIVE ANALYTICS DIGEST.\n"
        "- If a detail is missing or blocked as sensitive, state exactly what you can vs cannot see.\n"
        "- Remember: You are NOT a licensed financial advisor, tax professional, or doctor.\n"
        f"RESPONSE STYLE ({style_info[0]}): {style_info[2]}\n"
        + (f"USER CUSTOM INSTRUCTIONS: {custom_inst}\n" if custom_inst else "")
        + "\nPROPOSING CHANGES (AGENT REVIEW MODE) — STRICT SAFETY GUARDRAIL:\n"
        "You can create, update, complete, and remove records across LifeLedger by including a single fenced JSON block labeled `lifeledger_actions`. Every action goes to the user's Review Queue (with backup) before committing.\n"
        "CRITICAL: NEVER propose changing critical financial terms — such as an existing loan/car payment (`monthly_payment`), `balance`, `apr`, `original_amount`, `credit_limit`, `due_day`, `amount` on existing loans/bills, medication dosages, or DELETING records — UNLESS the user EXPLICITLY asked for that exact change in their message.\n"
        "For general advice or planning requests, only propose safe additive items (notes, reminders, goals, budgets, shopping items, tasks) or omit `lifeledger_actions` altogether.\n"
        f"Allowed action_type values: {action_names}\n"
        f"For `update_setting`, allowed safe keys are: {safe_keys}\n"
        "For `set_budget`, payload is `{\"category\": \"Groceries\", \"weekly_limit\": 125}`.\n"
        "Format:\n"
        "```lifeledger_actions\n"
        '[{"action_type":"add_reminder","summary":"Add reminder to pay electric bill","reason":"Requested by user","payload":{"title":"Pay electric bill","due_date":"2026-12-28","priority":2}}]\n'
        "```\n"
        "For updates/deletes include `\"target_id\": <integer id>` from the context.\n"
        "Do NOT include a `lifeledger_actions` block for read-only questions.\n\n"
        "=== LIFELEDGER DATA CONTEXT ===\n"
        f"{context_text}\n"
        "=== END CONTEXT ==="
    )


def _apply_tx_delta(conn: sqlite3.Connection, account_id: int | None, tx_type: str, amount: float, sign: int = 1) -> None:
    if not account_id or amount <= 0:
        return
    row = conn.execute("SELECT type, balance FROM accounts WHERE id = ?", (account_id,)).fetchone()
    if not row:
        return
    acc_type = str(row["type"] or "")
    bal = float(row["balance"] or 0.0)
    is_liab = is_liability_type(acc_type)
    delta = 0.0
    if is_liab:
        if tx_type == "expense":
            delta = amount
        elif tx_type in ("payment", "refund", "income", "deposit"):
            delta = -amount
    else:
        if tx_type in ("income", "deposit", "refund"):
            delta = amount
        elif tx_type in ("expense", "payment"):
            delta = -amount
        elif tx_type == "investment":
            delta = amount if acc_type in ("roth_ira", "traditional_ira", "brokerage", "401k", "crypto") else -amount
    new_bal = round(max(0.0, bal + sign * delta) if is_liab else bal + sign * delta, 2)
    conn.execute("UPDATE accounts SET balance = ? WHERE id = ?", (new_bal, account_id))
    snapshot_account_balance(conn, account_id, new_bal)


def _fetch_row_dict(conn: sqlite3.Connection, table: str, row_id: int | None) -> dict[str, Any] | None:
    if not row_id:
        return None
    try:
        r = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (int(row_id),)).fetchone()
        return dict(r) if r else None
    except Exception:
        return None


def parse_and_queue_actions(
    conn: sqlite3.Connection,
    settings: dict[str, str],
    ai_text: str,
    conversation_id: int | None,
    message_id: int | None,
    *,
    client_online: bool = True,
    max_batch: int = 20,
) -> list[dict[str, Any]]:
    matches = _ACTION_BLOCK_RE.findall(ai_text or "")
    if not matches:
        return []
    queued: list[dict[str, Any]] = []
    enabled_domains = get_enabled_domains(settings)
    raw_items: list[Any] = []
    for block in matches:
        try:
            parsed = json.loads(block.strip())
            if isinstance(parsed, dict):
                raw_items.append(parsed)
            elif isinstance(parsed, list):
                raw_items.extend(parsed)
        except Exception:
            continue

    autonomy_level = ai_safety.effective_autonomy_level(settings)
    disclaimer_ok = settings.get("ai_disclaimer_accepted") == "true"

    cap_n = max(1, min(20, int(max_batch or 20)))
    candidates = [x for x in raw_items[:cap_n] if isinstance(x, dict)]
    delete_batch_err = ai_safety.check_batch_delete_limit([
        {"action_type": str(x.get("action_type") or ""), "op": (ACTION_SPECS.get(str(x.get("action_type") or "").strip()) or {}).get("op", "")}
        for x in candidates
    ])
    blocked_any = False

    to_auto_commit: list[int] = []

    for item in candidates:
        atype = str(item.get("action_type") or "").strip()
        spec = ACTION_SPECS.get(atype)
        payload = item.get("payload") if isinstance(item.get("payload"), dict) else {}
        tbl_hint = str(spec["table"] if spec else item.get("target_table") or "").strip()
        op_hint = str(spec["op"] if spec else "").strip()
        summary_hint = str(item.get("summary") or f"{atype} on {tbl_hint or 'data'}").strip()[:180]

        block_reason = ai_safety.check_hard_boundary(atype, tbl_hint, payload, op=op_hint)
        if not block_reason and delete_batch_err and ai_safety.is_delete_action(atype, op_hint):
            block_reason = delete_batch_err
        if block_reason:
            ai_safety.log_blocked_action(conn, atype, tbl_hint, summary_hint, block_reason, committed_by="safety_boundary")
            blocked_any = True
            continue
        if not spec:
            continue
        if atype == "update_setting":
            skey = str(payload.get("key") or "").strip()
            ok_s, norm_s, err_s = ai_customize.validate_setting(skey, payload.get("value"))
            if not ok_s:
                ai_safety.log_blocked_action(conn, atype, "settings", summary_hint, err_s, committed_by="validation")
                blocked_any = True
                continue
            payload = {"key": skey, "value": norm_s}
        elif atype == "update_settings":
            upd = payload.get("updates") if isinstance(payload.get("updates"), dict) else {k: v for k, v in payload.items() if k != "updates"}
            cleaned_u: dict[str, str] = {}
            bad_err = ""
            for sk, sv in upd.items():
                ok_s, norm_s, err_s = ai_customize.validate_setting(sk, sv)
                if not ok_s:
                    bad_err = err_s
                    break
                cleaned_u[str(sk).strip()] = norm_s
            if bad_err or not cleaned_u:
                ai_safety.log_blocked_action(conn, atype, "settings", summary_hint, bad_err or "Empty updates.", committed_by="validation")
                blocked_any = True
                continue
            payload = {"updates": cleaned_u}
        elif atype == "set_theme":
            ok_t, upd_t, err_t = ai_customize.validate_theme_payload(payload, settings)
            if not ok_t:
                ai_safety.log_blocked_action(conn, atype, "settings", summary_hint, err_t, committed_by="validation")
                blocked_any = True
                continue
            payload = {k: v for k, v in payload.items() if k != "_validated"}
            payload["updates"] = upd_t
        elif atype == "set_modules":
            ok_m, cleaned_m, err_m = ai_customize.validate_modules_payload(payload)
            if not ok_m:
                ai_safety.log_blocked_action(conn, atype, "settings", summary_hint, err_m, committed_by="validation")
                blocked_any = True
                continue
            payload = cleaned_m
        elif atype == "run_task":
            ok_k, cleaned_k, err_k = ai_customize.validate_task_payload(payload)
            if not ok_k:
                ai_safety.log_blocked_action(conn, atype, "tasks", summary_hint, err_k, committed_by="validation")
                blocked_any = True
                continue
            payload = cleaned_k
        target_id = item.get("target_id")
        if target_id is not None:
            try:
                target_id = int(target_id)
            except (TypeError, ValueError):
                target_id = None
        if spec["op"] in ("update", "delete") and not target_id:
            continue

        before = _fetch_row_dict(conn, spec["table"], target_id) if target_id else None
        if atype == "set_budget":
            bcat = str(payload.get("category") or "").strip()
            brow = conn.execute("SELECT category, weekly_limit FROM budgets WHERE category = ?", (bcat,)).fetchone() if bcat else None
            before = dict(brow) if brow else None
        if atype == "update_setting":
            skey = str(payload.get("key") or "")
            before = {"key": skey, "value": settings.get(skey, "")}
        if atype in ("update_settings", "set_theme"):
            before = {k: settings.get(k, "") for k in (payload.get("updates") or {}).keys()}

        is_sens = 1 if spec["domain"] not in enabled_domains and spec["domain"].startswith("sensitive_") else 0
        summary = summary_hint
        reason = str(item.get("reason") or "").strip()[:300]
        risk = str(spec["risk"])
        tier = str(spec.get("tier") or "medium_write")
        if atype == "run_task":
            tmeta = ai_customize.TASKS.get(str(payload.get("task") or "")) or {}
            tier = str(tmeta.get("tier") or "medium_write")
            risk = "low" if tier == "low_write" else "medium"
        # Automatically escalate edits to critical financial terms (car/loan monthly payment, balance, APR, due_day) to high risk
        if spec["op"] == "update" and spec["table"] in ("accounts", "subscriptions") and any(k in payload for k in _CRITICAL_FIN_FIELDS):
            risk = "high"
            tier = "high_write"
        cur = conn.execute(
            """INSERT INTO ai_pending_actions
               (conversation_id, message_id, action_type, domain_key, target_table, target_id,
                summary, reason, risk_level, is_sensitive, payload_json, before_json, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')""",
            (
                conversation_id,
                message_id,
                atype,
                spec["domain"],
                spec["table"],
                target_id,
                summary,
                reason,
                risk,
                is_sens,
                json.dumps(payload),
                json.dumps(before or {}),
            ),
        )
        aid = int(cur.lastrowid)
        row_obj = dict(conn.execute("SELECT * FROM ai_pending_actions WHERE id = ?", (aid,)).fetchone())
        queued.append(row_obj)

        decision = ai_safety.decide(
            tier,
            settings,
            domain=spec["domain"],
            is_sensitive=bool(is_sens),
            is_blocked=False,
            disclaimer_accepted=disclaimer_ok,
        )
        is_client_only = spec["op"] == "client_modules" or (atype == "run_task" and bool((ai_customize.TASKS.get(str(payload.get("task") or "")) or {}).get("client")))
        if decision == "run" and (client_online or not is_client_only):
            to_auto_commit.append(aid)

    if queued or blocked_any:
        conn.commit()

    if to_auto_commit:
        commit_actions_batch(
            conn,
            to_auto_commit,
            committed_by=f"auto_{autonomy_level}",
            throttle_low_risk=True,
        )
        refreshed = []
        for q in queued:
            r = conn.execute(
                """SELECT a.*,
                          (SELECT l.id FROM ai_action_log l WHERE l.pending_action_id = a.id ORDER BY l.id DESC LIMIT 1) AS log_id,
                          (SELECT l.status FROM ai_action_log l WHERE l.pending_action_id = a.id ORDER BY l.id DESC LIMIT 1) AS log_status,
                          (SELECT l.committed_by FROM ai_action_log l WHERE l.pending_action_id = a.id ORDER BY l.id DESC LIMIT 1) AS committed_by
                   FROM ai_pending_actions a WHERE a.id = ?""",
                (q["id"],),
            ).fetchone()
            refreshed.append(dict(r) if r else q)
        return refreshed

    return queued


def _execute_single_action(conn: sqlite3.Connection, action: dict[str, Any]) -> tuple[int | None, dict[str, Any]]:
    atype = action["action_type"]
    spec = ACTION_SPECS.get(atype)
    if not spec:
        raise ValueError(f"Unsupported action_type: {atype}")
    tbl = spec["table"]
    payload = json.loads(action.get("payload_json") or "{}")
    if not isinstance(payload, dict):
        raise ValueError("Invalid action payload JSON.")
    target_id = action.get("target_id")

    if atype == "set_budget":
        cat = str(payload.get("category") or "").strip()[:80]
        if not cat:
            raise ValueError("Budget category is required.")
        try:
            wlim = max(0.0, float(payload.get("weekly_limit") or 0))
        except (TypeError, ValueError):
            raise ValueError("Invalid weekly_limit value.")
        conn.execute(
            "INSERT INTO budgets (category, weekly_limit, updated_at) VALUES (?, ?, datetime('now')) "
            "ON CONFLICT(category) DO UPDATE SET weekly_limit=excluded.weekly_limit, updated_at=datetime('now')",
            (cat, round(wlim, 2)),
        )
        row = conn.execute("SELECT * FROM budgets WHERE category = ?", (cat,)).fetchone()
        return (int(row["id"]) if row else None), (dict(row) if row else {"category": cat, "weekly_limit": round(wlim, 2)})

    if atype == "update_setting":
        skey = str(payload.get("key") or "").strip()
        ok_s, norm_s, err_s = ai_customize.validate_setting(skey, payload.get("value"))
        if not ok_s:
            raise ValueError(err_s)
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (skey, norm_s),
        )
        return None, {"key": skey, "value": norm_s, "client_effect": {"type": "reload_settings"}}

    if atype in ("update_settings", "set_theme"):
        upd = payload.get("updates") if isinstance(payload.get("updates"), dict) else {}
        if not upd and atype == "set_theme":
            ok_t, upd, err_t = ai_customize.validate_theme_payload(payload, get_settings(conn))
            if not ok_t:
                raise ValueError(err_t)
        applied_u: dict[str, str] = {}
        for sk, sv in upd.items():
            ok_s, norm_s, err_s = ai_customize.validate_setting(sk, sv)
            if not ok_s:
                raise ValueError(err_s)
            applied_u[sk] = norm_s
        if not applied_u:
            raise ValueError("No valid settings to update.")
        for sk, sv in applied_u.items():
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (sk, sv),
            )
        return None, {"updates": applied_u, "client_effect": {"type": "reload_settings"}}

    if atype == "set_modules":
        ok_m, cleaned_m, err_m = ai_customize.validate_modules_payload(payload)
        if not ok_m:
            raise ValueError(err_m)
        return None, {**cleaned_m, "client_effect": {"type": "set_modules", **cleaned_m}}

    if atype == "run_task":
        ok_k, cleaned_k, err_k = ai_customize.validate_task_payload(payload)
        if not ok_k:
            raise ValueError(err_k)
        task_name = cleaned_k["task"]
        if ai_customize.TASKS[task_name]["client"]:
            return None, {**cleaned_k, "client_effect": {"type": "run_task", **cleaned_k}}
        res_t = ai_customize.execute_backend_task(conn, task_name)
        return None, {"task": task_name, "result": res_t}

    if target_id and spec["op"] in ("update", "delete"):
        assert_unlocked(conn, tbl, int(target_id), "AI edit")

    if atype == "delete_transaction":
        old = _fetch_row_dict(conn, "transactions", int(target_id))
        if not old:
            raise ValueError(f"Transaction #{target_id} not found.")
        _apply_tx_delta(conn, old.get("account_id"), str(old.get("type") or ""), float(old.get("amount") or 0), sign=-1)
        conn.execute("DELETE FROM transactions WHERE id = ?", (int(target_id),))
        return None, {"deleted": True, "id": int(target_id)}

    if spec["op"] == "delete" and atype != "delete_transaction":
        old = _fetch_row_dict(conn, tbl, int(target_id))
        if not old:
            raise ValueError(f"Record #{target_id} not found in {tbl}.")
        conn.execute(f"DELETE FROM {tbl} WHERE id = ?", (int(target_id),))
        return None, {"deleted": True, "table": tbl, "id": int(target_id)}

    if atype == "complete_reminder":
        old = _fetch_row_dict(conn, "reminders", int(target_id))
        if not old:
            raise ValueError(f"Reminder #{target_id} not found.")
        now_iso = dt.datetime.now().isoformat(timespec="seconds")
        conn.execute("UPDATE reminders SET is_completed = 1, completed_at = ?, updated_at = datetime('now') WHERE id = ?", (now_iso, int(target_id)))
        return None, _fetch_row_dict(conn, "reminders", int(target_id)) or {}

    valid_cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()}
    blocked_write_cols = {"id", "created_at", "updated_at", "is_demo"}
    clean_vals = {
        k: v for k, v in payload.items()
        if k in valid_cols and k not in blocked_write_cols
    }

    if spec["op"] == "insert":
        # Sensible defaults for common tables so minimal AI payloads succeed cleanly
        today = dt.date.today().isoformat()
        if tbl == "transactions":
            clean_vals.setdefault("date", today)
            clean_vals.setdefault("description", str(action.get("summary") or "AI Transaction")[:120])
            clean_vals.setdefault("type", "expense")
            clean_vals.setdefault("amount", 0.0)
            clean_vals.setdefault("category", "Other")
            clean_vals.setdefault("source", "ai_assistant")
            clean_vals["amount"] = abs(float(clean_vals["amount"] or 0.0))
        elif tbl == "accounts":
            clean_vals.setdefault("name", "New Account")
            clean_vals.setdefault("type", "checking")
            clean_vals.setdefault("balance", 0.0)
        elif tbl == "subscriptions":
            clean_vals.setdefault("name", "New Bill")
            clean_vals.setdefault("amount", 0.0)
            clean_vals.setdefault("frequency", "monthly")
        elif tbl == "goals":
            clean_vals.setdefault("name", "New Goal")
            clean_vals.setdefault("target_amount", 1000.0)
        elif tbl == "notes":
            clean_vals.setdefault("title", "AI Note")
            clean_vals.setdefault("content", "")
        elif tbl == "reminders":
            clean_vals.setdefault("title", str(action.get("summary") or "Reminder"))
        elif tbl == "shopping_items":
            clean_vals.setdefault("name", str(action.get("summary") or "Item"))
        elif tbl == "assignments":
            clean_vals.setdefault("title", str(action.get("summary") or "Assignment"))
            clean_vals.setdefault("status", "todo")
        elif tbl == "wellness_workouts":
            clean_vals.setdefault("date", today)
            clean_vals.setdefault("title", str(action.get("summary") or "Workout"))
            clean_vals.setdefault("workout_type", "strength")
        elif tbl == "wellness_daily":
            clean_vals.setdefault("date", today)
        elif tbl == "medications":
            clean_vals.setdefault("name", "Medication")
        elif tbl == "diet_entries":
            clean_vals.setdefault("date", today)
            clean_vals.setdefault("name", str(action.get("summary") or "Meal"))
            clean_vals.setdefault("meal_type", "snack")
        elif tbl == "appointments":
            clean_vals.setdefault("title", str(action.get("summary") or "Appointment"))
            clean_vals.setdefault("date", today)
        elif tbl == "planner_blocks":
            clean_vals.setdefault("block_date", today)
            clean_vals.setdefault("title", str(action.get("summary") or "Block"))
        elif tbl == "financial_plans":
            clean_vals.setdefault("name", "Financial Plan")
            clean_vals.setdefault("plan_type", "savings")
        elif tbl == "category_rules":
            clean_vals.setdefault("pattern", "")
            clean_vals.setdefault("category", "Other")
            clean_vals.setdefault("tx_type", "expense")
            clean_vals.setdefault("match_type", "contains")
            clean_vals.setdefault("source", "ai_assistant")
            clean_vals.setdefault("enabled", 1)
            if not str(clean_vals["pattern"]).strip():
                raise ValueError("Category rule pattern is required.")
        elif tbl == "ai_automations":
            clean_vals.setdefault("name", str(action.get("summary") or "AI Automation")[:90])
            clean_vals.setdefault("prompt", "Summarize my week across active modules.")
            clean_vals.setdefault("cadence", "weekly")
            clean_vals.setdefault("enabled", 1)

        if not clean_vals:
            raise ValueError(f"No valid fields for insert into {tbl}.")
        cols_list = list(clean_vals.keys())
        ph = ", ".join(["?"] * len(cols_list))
        cur = conn.execute(
            f"INSERT INTO {tbl} ({', '.join(cols_list)}) VALUES ({ph})",
            [clean_vals[c] for c in cols_list],
        )
        new_id = int(cur.lastrowid)
        if tbl == "transactions":
            _apply_tx_delta(
                conn,
                clean_vals.get("account_id"),
                str(clean_vals.get("type") or "expense"),
                float(clean_vals.get("amount") or 0.0),
                sign=1,
            )
        return new_id, _fetch_row_dict(conn, tbl, new_id) or clean_vals

    # update
    old = _fetch_row_dict(conn, tbl, int(target_id))
    if not old:
        raise ValueError(f"Record #{target_id} not found in {tbl}.")
    if not clean_vals:
        raise ValueError(f"No valid fields to update in {tbl}.")
    if tbl == "transactions":
        _apply_tx_delta(conn, old.get("account_id"), str(old.get("type") or ""), float(old.get("amount") or 0.0), sign=-1)
    set_sql = ", ".join(f"{c} = ?" for c in clean_vals.keys())
    if "updated_at" in valid_cols:
        set_sql += ", updated_at = datetime('now')"
    conn.execute(f"UPDATE {tbl} SET {set_sql} WHERE id = ?", [*clean_vals.values(), int(target_id)])
    after = _fetch_row_dict(conn, tbl, int(target_id)) or {}
    if tbl == "transactions":
        _apply_tx_delta(conn, after.get("account_id"), str(after.get("type") or ""), float(after.get("amount") or 0.0), sign=1)
    return None, after


def _recent_pre_ai_backup(max_age_sec: int = 600) -> str:
    """Return filename of a pre-AI backup created within `max_age_sec`, else ''."""
    try:
        bkps = list_backups().get("backups") or []
    except Exception:
        return ""
    now = dt.datetime.now()
    for b in bkps:
        fname = str(b.get("filename") or "")
        if not fname.startswith("lifeledger-backup-pre-ai-"):
            continue
        if fname.startswith("lifeledger-backup-pre-ai-undo") or fname.startswith("lifeledger-backup-pre-ai-restore"):
            continue
        try:
            created = dt.datetime.fromisoformat(str(b.get("created_at") or ""))
            if (now - created).total_seconds() <= max_age_sec:
                return fname
        except ValueError:
            continue
    return ""


def commit_actions_batch(
    conn: sqlite3.Connection,
    action_ids: list[int],
    committed_by: str = "user_approved",
    *,
    throttle_low_risk: bool = False,
) -> dict[str, Any]:
    if not action_ids:
        return {"ok": True, "committed": [], "failed": [], "backup_filename": "", "backup_reused": False, "log_id": None}

    loaded: list[tuple[int, dict[str, Any] | None]] = []
    for aid in action_ids:
        row = conn.execute("SELECT * FROM ai_pending_actions WHERE id = ?", (int(aid),)).fetchone()
        loaded.append((int(aid), dict(row) if row else None))

    runnable: list[dict[str, Any]] = []
    committed: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    client_effects: list[dict[str, Any]] = []
    now_iso = dt.datetime.now().isoformat(timespec="seconds")

    # Commit-time hard safety re-check (including bulk-delete limit).
    pending_items = [act for _, act in loaded if act and act.get("status") == "pending"]
    batch_del_err = ai_safety.check_batch_delete_limit([
        {"action_type": str(a.get("action_type") or ""), "op": (ACTION_SPECS.get(str(a.get("action_type") or "")) or {}).get("op", "")}
        for a in pending_items
    ])
    for aid, act in loaded:
        if not act:
            failed.append({"id": aid, "error": "Pending action not found."})
            continue
        if act["status"] != "pending":
            failed.append({"id": aid, "error": f"Action already {act['status']}."})
            continue
        try:
            parsed_payload = json.loads(act.get("payload_json") or "{}")
            if not isinstance(parsed_payload, dict):
                parsed_payload = {}
        except Exception:
            parsed_payload = {}
        spec = ACTION_SPECS.get(act["action_type"])
        op_hint = str(spec["op"] if spec else "")
        reason = ai_safety.check_hard_boundary(act["action_type"], act.get("target_table") or "", parsed_payload, op=op_hint)
        if not reason and batch_del_err and ai_safety.is_delete_action(act["action_type"], op_hint):
            reason = batch_del_err
        if reason:
            conn.execute(
                "UPDATE ai_pending_actions SET status = 'blocked', reject_reason = ?, resolved_at = ? WHERE id = ?",
                (reason[:240], now_iso, aid),
            )
            ai_safety.log_blocked_action(
                conn,
                act["action_type"],
                act.get("target_table") or "",
                act.get("summary") or "",
                reason,
                pending_action_id=aid,
                target_id=act.get("target_id"),
                risk_level=str(act.get("risk_level") or "high"),
                committed_by=committed_by,
            )
            conn.commit()
            failed.append({"id": aid, "error": reason, "blocked": True})
            continue
        runnable.append(act)

    if not runnable:
        return {"ok": len(failed) == 0, "committed": [], "failed": failed, "backup_filename": "", "backup_reused": False, "log_id": None}

    # Throttle backups for auto-applied low_write inserts (reuse within 10 minutes);
    # medium/high writes and manual approvals always take a fresh backup.
    all_low_insert = throttle_low_risk and all(
        (ACTION_SPECS.get(a["action_type"]) or {}).get("tier") == "low_write"
        and (ACTION_SPECS.get(a["action_type"]) or {}).get("op") == "insert"
        and not a.get("is_sensitive")
        for a in runnable
    )
    reused = False
    bkp_name = _recent_pre_ai_backup(600) if all_low_insert else ""
    if bkp_name:
        reused = True
    else:
        bkp = run_auto_backup(reason="pre-ai", force=True)
        bkp_name = str(bkp.get("filename") or "")

    for act in runnable:
        aid = int(act["id"])
        try:
            created_id, after = _execute_single_action(conn, act)
            conn.execute(
                "UPDATE ai_pending_actions SET status = 'committed', resolved_at = ? WHERE id = ?",
                (now_iso, aid),
            )
            cur_log = conn.execute(
                """INSERT INTO ai_action_log
                   (pending_action_id, action_type, target_table, target_id, created_record_id,
                    summary, risk_level, committed_by, backup_filename, before_json, after_json, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'committed')""",
                (
                    aid,
                    act["action_type"],
                    act["target_table"],
                    act.get("target_id"),
                    created_id,
                    act["summary"],
                    act["risk_level"],
                    committed_by,
                    bkp_name,
                    act.get("before_json") or "",
                    json.dumps(after),
                ),
            )
            log_id = int(cur_log.lastrowid)
            conn.commit()
            if isinstance(after, dict) and isinstance(after.get("client_effect"), dict):
                client_effects.append(after["client_effect"])
            committed.append({
                "id": aid,
                "log_id": log_id,
                "action_type": act["action_type"],
                "created_record_id": created_id,
                "summary": act["summary"],
            })
        except (RecordLockedError, Exception) as exc:
            conn.rollback()
            err_msg = str(exc)[:260]
            conn.execute(
                """INSERT INTO ai_action_log
                   (pending_action_id, action_type, target_table, target_id,
                    summary, risk_level, committed_by, backup_filename, before_json, after_json, status, error_msg)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '', 'failed', ?)""",
                (
                    aid,
                    act["action_type"],
                    act["target_table"],
                    act.get("target_id"),
                    act["summary"],
                    act["risk_level"],
                    committed_by,
                    bkp_name,
                    act.get("before_json") or "",
                    err_msg,
                ),
            )
            conn.commit()
            failed.append({"id": aid, "error": err_msg})

    return {
        "ok": len(failed) == 0,
        "committed": committed,
        "failed": failed,
        "backup_filename": bkp_name,
        "backup_reused": reused,
        "log_id": committed[-1]["log_id"] if committed else None,
        "client_effects": client_effects,
    }


def undo_logged_action(conn: sqlite3.Connection, log_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM ai_action_log WHERE id = ?", (int(log_id),)).fetchone()
    if not row:
        raise ValueError("Action log entry not found.")
    log = dict(row)
    if log["status"] != "committed":
        raise ValueError(f"Cannot undo entry with status '{log['status']}'.")
    tbl = log["target_table"]
    atype = log["action_type"]
    spec = ACTION_SPECS.get(atype)
    if not spec:
        raise ValueError("Unknown action type.")

    run_auto_backup(reason="pre-ai-undo", force=True)

    before = json.loads(log.get("before_json") or "{}")
    if spec["op"] == "insert" and log.get("created_record_id"):
        rid = int(log["created_record_id"])
        if tbl == "transactions":
            cur_tx = _fetch_row_dict(conn, "transactions", rid)
            if cur_tx:
                _apply_tx_delta(conn, cur_tx.get("account_id"), str(cur_tx.get("type") or ""), float(cur_tx.get("amount") or 0.0), sign=-1)
        conn.execute(f"DELETE FROM {tbl} WHERE id = ?", (rid,))
    elif spec["op"] == "setting" and before.get("key"):
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (str(before["key"]), str(before.get("value") or "")),
        )
    elif spec["op"] in ("settings_batch", "theme") and isinstance(before, dict) and before:
        for sk, sv in before.items():
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (str(sk), str(sv if sv is not None else "")),
            )
    elif spec["op"] == "client_modules":
        after_m = json.loads(log.get("after_json") or "{}")
        rev_eff = {"type": "set_modules", "on": list(after_m.get("off") or []), "off": list(after_m.get("on") or [])}
        conn.execute("UPDATE ai_action_log SET status = 'reverted' WHERE id = ?", (int(log_id),))
        conn.commit()
        return {"ok": True, "reverted_log_id": int(log_id), "client_effects": [rev_eff]}
    elif spec["op"] in ("update", "delete") and isinstance(before, dict) and before.get("id"):
        valid_cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()}
        cols = [c for c in before.keys() if c in valid_cols]
        if tbl == "transactions" and spec["op"] == "update":
            cur_tx = _fetch_row_dict(conn, "transactions", int(before["id"]))
            if cur_tx:
                _apply_tx_delta(conn, cur_tx.get("account_id"), str(cur_tx.get("type") or ""), float(cur_tx.get("amount") or 0.0), sign=-1)
        ph = ", ".join(["?"] * len(cols))
        conn.execute(f"INSERT OR REPLACE INTO {tbl} ({', '.join(cols)}) VALUES ({ph})", [before[c] for c in cols])
        if tbl == "transactions":
            _apply_tx_delta(conn, before.get("account_id"), str(before.get("type") or ""), float(before.get("amount") or 0.0), sign=1)
    else:
        raise ValueError("This entry cannot be undone individually; use Restore Pre-AI Backup instead.")

    conn.execute("UPDATE ai_action_log SET status = 'reverted' WHERE id = ?", (int(log_id),))
    conn.commit()
    return {"ok": True, "reverted_log_id": int(log_id)}


def restore_ai_backup_file(filename: str) -> dict[str, Any]:
    name = (filename or "").strip()
    if not name.startswith("lifeledger-backup-pre-ai"):
        raise ValueError("Only pre-AI backup files can be restored from this panel (use Settings → Backups for others).")
    safety = run_auto_backup(reason="pre-ai-restore", force=True)
    payload = read_backup_payload(name)
    res = restore_full_backup(payload)
    return {"ok": True, "restored_from": name, "safety_backup": safety.get("filename"), **res}


# ---------------------------------------------------------------------------
# Bootstrap / Config / Chat Orchestration Helpers
# ---------------------------------------------------------------------------


def get_ai_settings_public(settings: dict[str, str]) -> dict[str, Any]:
    return {k: settings.get(k, "") for k in AI_CONFIG_SETTING_KEYS}


def save_ai_config(body: dict[str, Any]) -> dict[str, Any]:
    updates: dict[str, str] = {}
    for k in AI_CONFIG_SETTING_KEYS:
        if k not in body:
            continue
        v = body[k]
        if k in ("ai_sensitive_consent_json", "ai_cloud_sensitive_domains_json"):
            keys = [str(x) for x in (v if isinstance(v, list) else []) if str(x) in _DOMAIN_BY_KEY and _DOMAIN_BY_KEY[str(x)]["sensitive"] and str(x) not in _NEVER_CONSENT]
            updates[k] = json.dumps(sorted(set(keys)))
        elif k == "ai_cloud_consent_json":
            updates[k] = json.dumps(sorted({str(x) for x in (v if isinstance(v, list) else []) if str(x) in SUPPORTED_PROVIDERS}))
        elif k == "feature_ai_assistant_enabled":
            on = "true" if v in (True, 1, "1", "true", "on") else "false"
            updates[k] = on
            updates["dev_ai_integration_enabled"] = on  # keep the old alias in step so turning it off really turns it off
        elif k in ("ai_disclaimer_accepted", "ai_sensitive_disclaimer_accepted", "dev_ai_allow_sensitive_access", "ai_show_thinking", "ai_show_telemetry", "ai_tools_enabled"):
            updates[k] = "true" if v in (True, 1, "1", "true", "on") else "false"
        elif k == "dev_ai_auto_commit_mode":
            m = str(v or "review_all").strip()
            updates[k] = m if m in AUTO_COMMIT_MODES else "review_all"
            if "ai_autonomy_level" not in body:
                updates["ai_autonomy_level"] = ai_safety.map_legacy_mode(updates[k])
                updates["ai_autonomy_migrated"] = "true"
        elif k == "ai_autonomy_level":
            lv = str(v or "smart").strip().lower()
            updates[k] = lv if lv in ai_safety.AUTONOMY_LEVELS else "smart"
            updates["ai_autonomy_migrated"] = "true"
        elif k == "ai_autonomy_overrides_json":
            ov = ai_safety.parse_domain_overrides({"ai_autonomy_overrides_json": v})
            updates[k] = json.dumps(ov)
        elif k == "ai_active_provider":
            p = str(v or "ollama").strip().lower()
            updates[k] = p if p in SUPPORTED_PROVIDERS else "ollama"
        elif k == "ai_context_budget_chars":
            try:
                updates[k] = str(max(4000, min(200000, int(v))))
            except (TypeError, ValueError):
                pass
        elif k == "ai_context_depth":
            dk = str(v or "balanced").strip().lower()
            updates[k] = dk if dk in ("compact", "balanced", "deep", "full", "custom") else "balanced"
        elif k == "ai_ui_mode":
            updates[k] = "advanced" if str(v).strip().lower() == "advanced" else "basic"
        elif k == "ai_response_style":
            sk = str(v or "balanced").strip().lower()
            updates[k] = sk if sk in RESPONSE_STYLES else "balanced"
        elif k == "ai_temperature":
            try:
                updates[k] = str(round(max(0.0, min(1.5, float(v))), 2))
            except (TypeError, ValueError):
                pass
        elif k == "ai_top_p":
            try:
                updates[k] = str(round(max(0.1, min(1.0, float(v))), 2))
            except (TypeError, ValueError):
                pass
        elif k == "ai_max_tokens":
            try:
                updates[k] = str(max(128, min(32768, int(v))))
            except (TypeError, ValueError):
                pass
        elif k == "ai_num_ctx":
            if str(v or "").strip().lower() in ("", "auto", "0"):
                updates[k] = "auto"
            else:
                try:
                    updates[k] = str(max(1024, min(262144, int(float(v)))))
                except (TypeError, ValueError):
                    pass
        elif k == "ai_repeat_penalty":
            try:
                updates[k] = str(round(max(0.9, min(1.5, float(v))), 2))
            except (TypeError, ValueError):
                pass
        elif k == "ai_keep_alive":
            kv = str(v or "5m").strip()
            updates[k] = kv if kv in ("0", "5m", "15m", "30m", "1h") else "5m"
        elif k == "ai_history_limit":
            try:
                updates[k] = str(max(2, min(40, int(v))))
            except (TypeError, ValueError):
                pass
        elif k == "ai_timeout_sec":
            try:
                updates[k] = str(max(30, min(240, int(v))))
            except (TypeError, ValueError):
                pass
        elif k == "ai_tool_rounds":
            try:
                updates[k] = str(max(1, min(12, int(float(v)))))
            except (TypeError, ValueError):
                pass
        elif k == "ai_capability_tier":
            tv = str(v or "auto").strip().lower()
            updates[k] = tv if tv in ("auto", "lite", "standard", "max") else "auto"
        elif k in ("ai_first_token_sec", "ai_idle_sec", "ai_total_sec"):
            lo, hi = {"ai_first_token_sec": (10, 1800), "ai_idle_sec": (10, 600), "ai_total_sec": (30, 3600)}[k]
            if str(v or "").strip() == "":
                updates[k] = ""
            else:
                try:
                    updates[k] = str(max(lo, min(hi, int(float(v)))))
                except (TypeError, ValueError):
                    pass
        elif k == "ai_custom_instructions":
            updates[k] = str(v or "").strip()[:1200]
        elif k == "ai_custom_presets_json":
            if isinstance(v, list):
                cleaned_p = []
                for p in v[:30]:
                    if isinstance(p, dict) and str(p.get("title") or "").strip() and str(p.get("prompt") or "").strip():
                        cleaned_p.append({
                            "key": str(p.get("key") or f"custom_{len(cleaned_p) + 1}")[:40],
                            "category": str(p.get("category") or "My Custom Presets")[:40],
                            "icon": str(p.get("icon") or "⭐")[:6],
                            "title": str(p.get("title") or "").strip()[:70],
                            "description": str(p.get("description") or "").strip()[:140],
                            "prompt": str(p.get("prompt") or "").strip()[:1200],
                            "custom": True,
                        })
                updates[k] = json.dumps(cleaned_p)
            else:
                updates[k] = str(v or "[]")
        elif k in ("ai_ollama_url", "ai_openai_base_url"):
            sval = str(v or "").strip()
            if sval:
                updates[k] = _normalize_http_url(sval)
        elif k == "ai_context_domains_json":
            if isinstance(v, list):
                cleaned = [str(x) for x in v if str(x) in _DOMAIN_BY_KEY]
                updates[k] = json.dumps(cleaned)
            else:
                updates[k] = str(v or "")
        else:
            updates[k] = str(v or "").strip()[:160]

    # Disallow enabling sensitive access without accepting the sensitive disclaimer
    if updates.get("dev_ai_allow_sensitive_access") == "true":
        cur_s = get_settings()
        if updates.get("ai_sensitive_disclaimer_accepted", cur_s.get("ai_sensitive_disclaimer_accepted")) != "true":
            raise ValueError("You must accept the Sensitive Data Override disclaimer first.")

    if updates:
        update_settings(updates)
    if isinstance(body.get("keys"), dict):
        update_ai_keys(body["keys"])

    cur = get_settings()
    return {
        "ok": True,
        "settings": get_ai_settings_public(cur),
        "keys": get_ai_keys_masked(),
    }


def get_bootstrap_bundle(conn: sqlite3.Connection) -> dict[str, Any]:
    ensure_ai_tables(conn)
    settings = get_settings(conn)
    convs = [dict(r) for r in conn.execute("SELECT * FROM ai_conversations ORDER BY updated_at DESC, id DESC LIMIT 40").fetchall()]
    pending = [dict(r) for r in conn.execute("SELECT * FROM ai_pending_actions WHERE status = 'pending' ORDER BY id DESC LIMIT 100").fetchall()]
    logs = [dict(r) for r in conn.execute("SELECT * FROM ai_action_log ORDER BY id DESC LIMIT 80").fetchall()]
    all_bkps = list_backups().get("backups") or []
    ai_bkps = [b for b in all_bkps if str(b.get("filename") or "").startswith("lifeledger-backup-pre-ai")]
    try:
        custom_presets = json.loads(settings.get("ai_custom_presets_json") or "[]")
        if not isinstance(custom_presets, list):
            custom_presets = []
    except Exception:
        custom_presets = []
    automations = [dict(r) for r in conn.execute("SELECT * FROM ai_automations ORDER BY id DESC").fetchall()]
    return {
        "ok": True,
        "settings": get_ai_settings_public(settings),
        "keys": get_ai_keys_masked(),
        "domains": list_domains_with_counts(conn, settings),
        "hard_blocked": HARD_BLOCKED_TABLES,
        "auto_commit_modes": AUTO_COMMIT_MODES,
        "autonomy_levels": ai_safety.AUTONOMY_META,
        "autonomy_level": ai_safety.effective_autonomy_level(settings),
        "action_tiers": {k: v["tier"] for k, v in ACTION_SPECS.items()},
        "response_styles": {k: {"label": v[0], "desc": v[1]} for k, v in RESPONSE_STYLES.items()},
        "presets": AI_PRESETS + custom_presets,
        "custom_presets": custom_presets,
        "automations": automations,
        "safe_mutable_settings": sorted(SAFE_AI_MUTABLE_SETTINGS),
        "action_types": sorted(ACTION_SPECS.keys()),
        "local_presets": _prv.LOCAL_PRESETS,
        "cloud_presets": _prv.CLOUD_PRESETS,
        "conversations": convs,
        "pending_actions": pending,
        "action_log": logs,
        "ai_backups": ai_bkps[:25],
    }


def save_automation(conn: sqlite3.Connection, body: dict[str, Any]) -> dict[str, Any]:
    ensure_ai_tables(conn)
    name = str(body.get("name") or "").strip()[:90]
    prompt = str(body.get("prompt") or "").strip()[:1800]
    if not name or not prompt:
        raise ValueError("Automation name and prompt are required.")
    cadence = str(body.get("cadence") or "manual").strip().lower()
    if cadence not in ("manual", "daily", "weekly", "monthly"):
        cadence = "manual"
    preset_key = str(body.get("preset_key") or "").strip()[:50]
    enabled = 1 if body.get("enabled", True) in (True, 1, "1", "true", "on") else 0
    auto_note = 1 if body.get("auto_save_note", False) in (True, 1, "1", "true", "on") else 0
    aid = body.get("id")
    if aid:
        conn.execute(
            "UPDATE ai_automations SET name=?, prompt=?, preset_key=?, cadence=?, enabled=?, auto_save_note=? WHERE id=?",
            (name, prompt, preset_key, cadence, enabled, auto_note, int(aid)),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM ai_automations WHERE id = ?", (int(aid),)).fetchone()
    else:
        cur = conn.execute(
            "INSERT INTO ai_automations (name, prompt, preset_key, cadence, enabled, auto_save_note) VALUES (?, ?, ?, ?, ?, ?)",
            (name, prompt, preset_key, cadence, enabled, auto_note),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM ai_automations WHERE id = ?", (int(cur.lastrowid),)).fetchone()
    return {"ok": True, "automation": dict(row) if row else None}


_CADENCE_HOURS = {"daily": 20, "weekly": 6 * 24 + 12, "monthly": 27 * 24}
_LAST_ATTEMPT: dict[int, float] = {}  # automation id -> time.monotonic() of the last try, so a failing one is not retried every tick


def is_automation_due(row: Any, now: dt.datetime) -> bool:
    """True when an enabled automation with a schedule has not run for its cadence (never run = due once)."""
    hours = _CADENCE_HOURS.get(str(row["cadence"] or "manual"))
    if not hours or not int(row["enabled"] or 0):
        return False
    last = str(row["last_run_at"] or "").strip()
    if not last:
        return True
    try:
        return (now - dt.datetime.strptime(last[:19], "%Y-%m-%d %H:%M:%S")).total_seconds() >= hours * 3600
    except ValueError:
        return True


def run_due_automations(conn: sqlite3.Connection, now: dt.datetime | None = None, retry_after_sec: int = 3600) -> list[dict[str, Any]]:
    """Run the scheduled automations that are due. Quiet no-op when the AI is off or the model is unreachable
    (a sleeping local server is normal): nothing is marked as run, so the next tick tries again.
    Changes the AI proposes still only land in the Review Queue."""
    settings = get_settings(conn)
    if not ai_enabled(settings) or settings.get("ai_disclaimer_accepted") != "true":
        return []
    ensure_ai_tables(conn)
    now = now or dt.datetime.now()
    due = [r for r in conn.execute("SELECT * FROM ai_automations ORDER BY id").fetchall() if is_automation_due(r, now)]
    if not due:
        return []
    try:
        cfg = resolve_cfg(settings)
        if cfg["local"]:
            if not (_prv.list_models(cfg) or {}).get("ok"):
                return []  # the local server is asleep: normal, retry at the next tick
        elif not cloud_consented(settings, cfg["provider"]):
            return []
    except Exception:
        return []
    out: list[dict[str, Any]] = []
    for r in due:
        aid = int(r["id"])
        if time.monotonic() - _LAST_ATTEMPT.get(aid, -1e9) < retry_after_sec:
            continue
        _LAST_ATTEMPT[aid] = time.monotonic()
        try:
            res = run_automation(conn, aid)
            out.append({"automation_id": aid, "ok": True, "conversation_id": res.get("conversation_id")})
        except Exception as exc:  # one broken automation must not stop the others
            out.append({"automation_id": aid, "ok": False, "error": str(exc)[:200]})
    return out


def run_automation(conn: sqlite3.Connection, automation_id: int) -> dict[str, Any]:
    ensure_ai_tables(conn)
    row = conn.execute("SELECT * FROM ai_automations WHERE id = ?", (int(automation_id),)).fetchone()
    if not row:
        raise ValueError("Automation not found.")
    res = run_chat_turn(conn, {"prompt": row["prompt"], "conversation_id": None, "client_online": False})
    msg_txt = str((res.get("message") or {}).get("content") or "").strip()
    summary = (msg_txt[:220] + "…") if len(msg_txt) > 220 else msg_txt
    now_iso = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    note_id = None
    if int(row["auto_save_note"] or 0):
        try:
            cur_n = conn.execute(
                "INSERT INTO notes (title, content, tags) VALUES (?, ?, 'ai,automation')",
                (f"AI: {row['name']} ({now_iso[:10]})", msg_txt),
            )
            note_id = int(cur_n.lastrowid)
        except Exception:
            pass
    conn.execute(
        "UPDATE ai_automations SET last_run_at=?, last_summary=?, last_conversation_id=? WHERE id=?",
        (now_iso, summary, int(res.get("conversation_id") or 0), int(automation_id)),
    )
    conn.commit()
    return {**res, "automation_id": int(automation_id), "saved_note_id": note_id}


_CPT: dict[tuple[str, str], float] = {}


def _cpt(prov: str, model: str) -> float:
    """Characters per token for this model, learned from earlier replies (else a conservative default)."""
    return _CPT.get((prov, model), _prv.DEFAULT_CHARS_PER_TOKEN)


def _learn_cpt(prov: str, model: str, prompt_chars: int, prompt_tokens: int) -> None:
    if prompt_tokens < 200 or prompt_chars < 400:
        return
    obs = max(1.8, min(4.5, prompt_chars / prompt_tokens))
    old = _CPT.get((prov, model))
    _CPT[(prov, model)] = obs if old is None else round(0.5 * old + 0.5 * obs, 3)


def _fit_history(history: list[dict[str, str]], max_tokens: int, cpt: float = _prv.DEFAULT_CHARS_PER_TOKEN) -> list[dict[str, str]]:
    """Drop the oldest turns until the history fits; always keep the newest message."""
    kept = list(history)
    while len(kept) > 1 and sum(_prv.estimate_tokens(m["content"], cpt) + 4 for m in kept) > max_tokens:
        kept.pop(0)
    while kept and kept[0]["role"] != "user" and len(kept) > 1:
        kept.pop(0)  # a conversation must open with the user
    return kept


_NO_TOOLS: set[tuple[str, str, str]] = set()  # (provider, base, model) combos that rejected tools this session
_TOOL_BRIEFING_CHARS = 9000


def _msgs_tokens(msgs: list[dict[str, Any]], tools: list[dict[str, Any]] | None, cpt: float) -> int:
    n = 0
    for m in msgs:
        n += _prv.estimate_tokens(str(m.get("content") or ""), cpt) + 6
        for tc in m.get("tool_calls") or []:
            n += _prv.estimate_tokens(json.dumps(tc.get("arguments") or {}), cpt) + 12
    if tools:
        n += _prv.estimate_tokens(json.dumps(tools), cpt)
    return n


_MONEY_WORDS = re.compile(r"\b(spen[dt]|spending|cost|expens\w*|income|earn\w*|paid|pay|bought|buy|groceries|grocery|restaurant\w*|gas|bills?|budget)\b", re.I)


def _retrieval_preface(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], prompt: str, cap: int) -> str:
    """For models without tool support: run the obvious lookups up front and hand over the results."""
    from . import ai_capability, ai_tools

    parts: list[str] = []
    if "transactions" in enabled and _MONEY_WORDS.search(prompt):
        start = (dt.date.today() - dt.timedelta(days=90)).isoformat()
        r = ai_tools.run_tool(conn, settings, enabled, "query_transactions", {"start": start, "group_by": "category", "limit": 8}, cap)
        parts.append(f"[query_transactions since {start}, by category]\n{r['text']}")
    kws = _extract_keywords(prompt)[:3]
    if kws:
        r = ai_tools.run_tool(conn, settings, enabled, "search", {"query": " ".join(kws), "limit": 10}, cap)
        if r["ok"] and not r["text"].startswith("Nothing found"):
            parts.append(f"[search “{' '.join(kws)}”]\n{r['text']}")
    return "\n\n".join(parts)


def run_chat_stream(
    conn: sqlite3.Connection,
    body: dict[str, Any],
    cancel: Any = None,
) -> Any:
    """One chat turn as an event stream.

    Events: start, phase, context, notice, token, thinking, tool_call, tool_result, error, done.
    Validation problems raise ValueError before the first event. Provider problems are yielded as
    {"type": "error"} after the user's message is saved. Closing the generator (the client pressed
    Stop) saves whatever was written so far, marked 'stopped'.
    """
    from . import ai_capability, ai_tools

    ensure_ai_tables(conn)
    settings = get_settings(conn)
    if settings.get("ai_disclaimer_accepted") != "true":
        raise ValueError("Please read and accept the AI Disclaimer before sending a message.")
    prompt = str(body.get("prompt") or "").strip()
    if not prompt:
        raise ValueError("Prompt cannot be empty.")
    cfg = resolve_cfg(settings)  # ValueError (no model / no key) surfaces before anything is saved
    prov, mdl = cfg["provider"], cfg["model"]
    if not cfg["local"]:
        if not cloud_consented(settings, prov):
            raise ValueError("cloud_consent: This provider is online. Confirm once that your data may be sent to it (AI → Settings), then try again.")
        settings = apply_cloud_filter(settings)

    conv_id = body.get("conversation_id")
    if conv_id:
        row = conn.execute("SELECT id FROM ai_conversations WHERE id = ?", (int(conv_id),)).fetchone()
        conv_id = int(conv_id) if row else None
    if not conv_id:
        title = prompt[:56] + ("…" if len(prompt) > 56 else "")
        cur = conn.execute("INSERT INTO ai_conversations (title, provider, model) VALUES (?, ?, ?)", (title, prov, mdl))
        conv_id = int(cur.lastrowid)
    conn.execute("INSERT INTO ai_messages (conversation_id, role, content) VALUES (?, 'user', ?)", (conv_id, prompt))
    conn.commit()

    t_start = time.monotonic()
    yield {"type": "start", "conversation_id": conv_id, "provider": prov, "model": mdl, "local": cfg["local"]}

    text_parts: list[str] = []
    think_parts: list[str] = []
    tool_trace: list[dict[str, Any]] = []
    proposals: list[dict[str, Any]] = []
    manifest: dict[str, Any] = {}
    window = 0
    saved = False

    def _save(status: str) -> int:
        nonlocal saved
        saved = True
        text = "".join(text_parts).strip()
        thinking = "".join(think_parts).strip()
        if not text and status == "ok":
            text = "(The model produced no answer. If it spent its whole reply budget thinking, raise “Reply length” in AI settings.)"
        if not text and not thinking and not tool_trace:
            return 0
        tel = {"provider": prov, "model": mdl, "latency_ms": int((time.monotonic() - t_start) * 1000), "context_window": window}
        cur_m = conn.execute(
            """INSERT INTO ai_messages (conversation_id, role, content, provider, model, context_manifest_json, thinking_text, telemetry_json, status, tool_trace_json)
               VALUES (?, 'assistant', ?, ?, ?, ?, ?, ?, ?, ?)""",
            (conv_id, text or "(stopped before any text)", prov, mdl, json.dumps(manifest), thinking, json.dumps(tel), status, json.dumps(tool_trace)),
        )
        conn.execute("UPDATE ai_conversations SET provider = ?, model = ?, updated_at = datetime('now') WHERE id = ?", (prov, mdl, conv_id))
        conn.commit()
        return int(cur_m.lastrowid)

    inner = None
    done: dict[str, Any] = {}
    comp_total = 0
    prompt_tok_last = 0
    history: list[dict[str, str]] = []
    prompt_chars = 0
    try:
        _set_runtime_phase("building_context", busy=True, provider=prov, model=mdl)
        yield {"type": "phase", "phase": "building_context"}
        window, window_src, param_size = resolve_window_info(cfg)
        cfg["num_ctx"] = window
        tier_info = ai_capability.info_for(cfg, window, settings, param_size=param_size)
        tier, tier_src, tier_label, profile = tier_info["tier"], tier_info["source"], tier_info["label"], tier_info["profile"]
        enabled = get_enabled_domains(settings)
        key = (prov, cfg["base"], mdl)
        cpt = _cpt(prov, mdl)
        reserve = min(int(cfg["max_tokens"]), max(512, window // 2))
        try:
            hist_lim = max(2, min(40, int(settings.get("ai_history_limit") or 12)))
        except (TypeError, ValueError):
            hist_lim = 12
        hist_rows = conn.execute(
            "SELECT role, content FROM ai_messages WHERE conversation_id = ? AND role IN ('user','assistant') "
            "AND COALESCE(status, 'ok') != 'error' ORDER BY id DESC LIMIT ?",
            (conv_id, hist_lim),
        ).fetchall()
        # Older replies that are nothing but a leaked tool-call (saved before the loop could read them) would
        # teach the model to keep answering that way, so they are left out of what it sees.
        all_tool_names = set(ai_tools._TOOLS)
        raw_history = [{"role": r["role"], "content": r["content"]} for r in reversed(hist_rows)
                       if not (r["role"] == "assistant" and _prv.parse_text_tool_calls(r["content"], all_tool_names, ACTION_SPECS))]
        tools: list[dict[str, Any]] | None = None
        if str(settings.get("ai_tools_enabled") or "true").lower() != "false" and key not in _NO_TOOLS:
            tools = ai_tools.tool_specs(enabled, tier=tier, prompt=prompt, history=raw_history) or None

        def plan(use_tools: bool) -> tuple[str, dict[str, Any], list[dict[str, str]], int, int]:
            """(system prompt, manifest, history, history tokens, used tokens) sized to the window."""
            tool_tokens = _prv.estimate_tokens(json.dumps(tools), cpt) if (use_tools and tools) else 0
            base_tokens = _prv.estimate_tokens(build_system_prompt("", settings, use_tools, profile=profile), cpt) + 120 + tool_tokens
            avail = max(600, window - reserve - base_tokens)
            hist = _fit_history(raw_history, int(avail * 0.4), cpt)
            hist_tokens = sum(_prv.estimate_tokens(m["content"], cpt) + 4 for m in hist)
            ctx_chars = max(2000, int((avail - hist_tokens) * cpt))
            brief_cap = int(profile.get("briefing_chars") or _TOOL_BRIEFING_CHARS)
            if use_tools:
                ctx_text, man = build_context(conn, settings, user_prompt=prompt, budget_chars=min(ctx_chars, brief_cap), digest_only=True)
                ctx_chars = min(ctx_chars, brief_cap)
            else:
                ctx_text, man = build_context(conn, settings, user_prompt=prompt, budget_chars=ctx_chars)
            if len(ctx_text) > ctx_chars * 1.15:
                ctx_text = ctx_text[:ctx_chars] + "\n…(trimmed to fit this model's context window)"
            man.update({
                "context_window": window, "context_window_source": window_src, "reply_reserve_tokens": reserve,
                "history_tokens": hist_tokens, "est_tokens": _prv.estimate_tokens(ctx_text, cpt), "char_count": len(ctx_text),
                "tier": tier, "tier_source": tier_src, "tier_label": tier_label,
                "tools": [t["name"] for t in tools] if (use_tools and tools) else [],
                # In tool mode the briefing carries no per-domain rows (the model looks things up), so the
                # chat shows how many data areas it can reach and how many lookups it made instead of "0 domains".
                "tool_mode": bool(use_tools and tools),
                "reachable_domains": len([k for k in enabled if not k.startswith("sensitive_")]) if (use_tools and tools) else len(man.get("included_domains") or []),
            })
            sp = build_system_prompt(ctx_text, settings, use_tools, profile=profile)
            return sp, man, hist, hist_tokens, _prv.estimate_tokens(sp, cpt) + tool_tokens + hist_tokens

        sys_prompt, manifest, history, hist_tokens, used_tokens = plan(bool(tools))
        yield {"type": "context", "window": window, "window_source": window_src, "used_tokens": used_tokens, "reserve_tokens": reserve,
               "domains": len(manifest.get("included_domains") or []), "tools": len(tools or []),
               "tier": tier, "tier_source": tier_src, "tier_label": tier_label,
               "autonomy_level": ai_safety.effective_autonomy_level(settings)}
        msgs: list[dict[str, Any]] = [{"role": "system", "content": sys_prompt}] + history
        raw_rounds = str(settings.get("ai_tool_rounds") or "").strip()
        if raw_rounds in ("", "6"):
            max_rounds = int(profile.get("max_rounds") or 6)
        else:
            max_rounds = max(1, min(12, int(float(raw_rounds))))
        rounds = 0
        text_tool_calls = 0
        text_call_notice = False
        repairs = 0  # silent "your tool call was not valid JSON" retries (max 1 per reply)
        _set_runtime_phase("thinking", busy=True, provider=prov, model=mdl)
        yield {"type": "phase", "phase": "waiting_for_model"}

        while True:
            calls: list[dict[str, Any]] = []
            round_text: list[str] = []
            # A model may write its tool call as TEXT instead of using the tool channel. While a reply
            # starts like one ({, [, ```, <tool_call>) it is held back, then parsed when the round ends.
            probe = ""
            holding: bool | None = None
            held: list[str] = []
            # Any known tool is accepted even if hidden from this tier's schema list (run_tool still enforces domain gates).
            sent_tools = {t["name"] for t in tools} if tools else set()
            known_tools = set(all_tool_names) if tools else set()
            call_aliases = set(ACTION_SPECS) if "propose_actions" in sent_tools else set()
            call_names = known_tools | call_aliases
            need_repair = False

            def _emit(piece: str) -> Any:
                if not round_text and text_parts and not "".join(text_parts[-2:]).endswith("\n"):
                    text_parts.append("\n\n")
                    yield {"type": "token", "text": "\n\n"}
                if not round_text:
                    _set_runtime_phase("writing", busy=True, provider=prov, model=mdl)
                round_text.append(piece)
                text_parts.append(piece)
                yield {"type": "token", "text": piece}

            inner = _prv.stream_chat(cfg, msgs, tools, cancel)
            try:
                for ev in inner:
                    et = ev["type"]
                    if et == "token":
                        piece = ev["text"]
                        if holding is None:
                            probe += piece
                            state = _prv.tool_start_state(probe) if known_tools else "no"
                            if state == "maybe":
                                continue
                            holding = state == "yes"
                            piece, probe = probe, ""
                        if holding:
                            held.append(piece)
                        else:
                            yield from _emit(piece)
                    elif et == "thinking":
                        think_parts.append(ev["text"])
                        yield {"type": "thinking", "text": ev["text"]}
                    elif et == "tool_call":
                        calls.append(ev)
                    elif et == "done":
                        done = ev
            except AIError as exc:
                if exc.code == "no_tools" and tools and not text_parts and rounds == 0:
                    # This model can't call tools: fall back to a bigger briefing + lookups run up front.
                    _NO_TOOLS.add(key)
                    tools = None
                    sys_prompt, manifest, history, hist_tokens, used_tokens = plan(False)
                    pre = _retrieval_preface(conn, settings, enabled, prompt, 2500)
                    if pre:
                        sys_prompt += "\n\n=== LOOKUPS ALREADY DONE FOR THIS QUESTION ===\n" + pre
                    msgs = [{"role": "system", "content": sys_prompt}] + history
                    yield {"type": "notice", "message": "This model can't use tools, so I'm sending a larger data briefing with the obvious lookups already done."}
                    yield {"type": "context", "window": window, "window_source": window_src, "used_tokens": used_tokens, "reserve_tokens": reserve,
                           "domains": len(manifest.get("included_domains") or []), "tools": 0,
                           "tier": tier, "tier_source": tier_src, "tier_label": tier_label}
                    continue
                raise
            finally:
                if inner is not None:
                    inner.close()
            if holding is None and probe:
                yield from _emit(probe)  # the reply ended while we were still unsure: it is plain text
            elif held:
                joined = "".join(held)
                parsed = None if calls else _prv.parse_text_tool_calls(joined, known_tools, call_aliases)
                if parsed:
                    calls = parsed
                    text_tool_calls += len(parsed)
                    if not text_call_notice:
                        text_call_notice = True
                        yield {"type": "notice", "message": "This model writes tool calls as plain text; LifeLedger reads them for you."}
                elif not calls:
                    if tools and _prv.looks_like_tool_call(joined, call_names):
                        # A garbled call: never show it. One silent retry, then a plain sentence.
                        if repairs < 1:
                            need_repair = True
                        else:
                            yield from _emit("I couldn't work out that request just now. Please try asking again, maybe in different words.")
                    else:
                        yield from _emit(joined)  # it only looked like a call: show it as the answer
            elif tools and not calls and round_text and ("{" in "".join(round_text) or "<tool_call" in "".join(round_text).lower()):
                # A sentence first, then the call. It was already shown, so take it back out of the bubble.
                shown = "".join(round_text)
                parsed, lead = _prv.split_text_tool_calls(shown, known_tools, call_aliases)
                garbled = not parsed and repairs < 1 and _prv.looks_like_tool_call(shown, call_names)
                if parsed or garbled:
                    drop = len(shown)
                    del text_parts[len(text_parts) - len(round_text):]
                    round_text.clear()
                    if parsed:
                        calls = parsed
                        text_tool_calls += len(parsed)
                    else:
                        need_repair = True
                        lead = ""
                    if lead:
                        round_text.append(lead)
                        text_parts.append(lead)
                    yield {"type": "retract", "chars": drop, "text": lead}
            if need_repair:
                repairs += 1
                msgs.append({"role": "user", "content": "(System note: your last reply looked like a tool call but the JSON was not valid. Reply again with ONLY the corrected tool call, or answer in plain words.)"})
                yield {"type": "phase", "phase": "waiting_for_model"}
                continue
            u = done.get("usage") or {}
            comp_total += int(u.get("completion_tokens") or 0)
            prompt_tok_last = int(u.get("prompt_tokens") or prompt_tok_last)
            if not calls or not tools:
                break
            rounds += 1
            msgs.append({"role": "assistant", "content": "".join(round_text), "tool_calls": [
                {"id": c["id"], "name": c["name"], "arguments": c["arguments"]} for c in calls]})
            for c in calls:
                call_id = str(c.get("id") or f"call_{rounds}_{len(tool_trace)}")
                yield {"type": "tool_call", "id": call_id, "name": c["name"], "arguments": c["arguments"]}
                _set_runtime_phase("tool", busy=True, provider=prov, model=mdl)
                if c["name"] != "propose_actions" and ai_safety.decide("read", settings) == "ask":
                    ai_safety.register_tool_approval(call_id)
                    yield {"type": "tool_approval", "call_id": call_id, "name": c["name"], "arguments": c["arguments"], "summary": f"Allow lookup: {c['name']}"}
                    allowed = ai_safety.wait_tool_approval(call_id, timeout=120.0, cancel=cancel)
                    if not allowed:
                        res = {"ok": False, "text": "The user declined this data lookup.", "summary": "Declined by user"}
                        tool_trace.append({"name": c["name"], "arguments": c["arguments"], "summary": res["summary"], "ok": False})
                        yield {"type": "tool_result", "id": call_id, "name": c["name"], "summary": res["summary"], "ok": False}
                        msgs.append({"role": "tool", "tool_call_id": call_id, "name": c["name"], "content": res["text"]})
                        continue
                left = window - reserve - _msgs_tokens(msgs, tools, cpt)
                cap_chars = max(800, min(int(profile.get("result_cap") or ai_tools.RESULT_CAP), int(left * cpt * 0.45)))
                res = ai_tools.run_tool(conn, settings, enabled, c["name"], c["arguments"], cap_chars)
                proposals.extend(res.get("actions") or [])
                tool_trace.append({"name": c["name"], "arguments": c["arguments"], "summary": res["summary"], "ok": bool(res["ok"])})
                yield {"type": "tool_result", "id": call_id, "name": c["name"], "summary": res["summary"], "ok": bool(res["ok"])}
                msgs.append({"role": "tool", "tool_call_id": call_id, "name": c["name"], "content": res["text"]})
            room_left = window - reserve - _msgs_tokens(msgs, tools, cpt)
            if rounds >= max_rounds or room_left < 700:
                # Out of tool budget or window: make the model answer with what it has.
                tools = None
                msgs.append({"role": "user", "content": "(System note: no more lookups are available. Answer now with what you have found.)"})
            _set_runtime_phase("thinking", busy=True, provider=prov, model=mdl)
            yield {"type": "phase", "phase": "waiting_for_model"}
        prompt_chars = sum(len(str(m.get("content") or "")) for m in msgs if m["role"] in ("system", "user", "assistant"))
        manifest["lookups"] = len(tool_trace)
    except GeneratorExit:
        # The client pressed Stop / closed the tab: keep what was written.
        try:
            if not saved:
                _save("stopped")
        finally:
            _set_runtime_phase("idle", busy=False, provider=prov, model=mdl)
            if inner is not None:
                inner.close()
        raise
    except AIError as exc:
        if exc.code == "cancelled":
            _save("stopped")
            _set_runtime_phase("idle", busy=False, provider=prov, model=mdl)
            yield {"type": "error", "code": "cancelled", "message": "Stopped.", "conversation_id": conv_id}
            return
        if text_parts or think_parts or tool_trace:
            _save("error")
        _set_runtime_phase("error", busy=False, provider=prov, model=mdl, error=str(exc)[:240])
        yield {"type": "error", "code": exc.code, "message": str(exc), "conversation_id": conv_id}
        return
    except Exception as exc:
        _set_runtime_phase("error", busy=False, provider=prov, model=mdl, error=str(exc)[:240])
        yield {"type": "error", "code": "error", "message": f"Unexpected error: {str(exc)[:260]}", "conversation_id": conv_id}
        return
    finally:
        if inner is not None:
            inner.close()

    u = done.get("usage") or {}
    p_tok = prompt_tok_last
    c_tok = comp_total
    latency_ms = int((time.monotonic() - t_start) * 1000)
    telemetry = {
        "provider": prov,
        "model": mdl,
        "latency_ms": latency_ms,
        "ttft_ms": int(done.get("ttft_ms") or 0),
        "prompt_tokens": p_tok,
        "completion_tokens": c_tok,
        "total_tokens": p_tok + c_tok,
        "tokens_per_sec": float(u.get("tokens_per_sec") or 0.0),
        "load_duration_ms": float(u.get("load_duration_ms") or 0.0),
        "prompt_eval_duration_ms": float(u.get("prompt_eval_duration_ms") or 0.0),
        "eval_duration_ms": float(u.get("eval_duration_ms") or 0.0),
        "thinking_chars": len("".join(think_parts)),
        "response_chars": len("".join(text_parts)),
        "finish_reason": str(done.get("finish_reason") or ""),
        "context_window": window,
        "tier": manifest.get("tier") or "",
        "tier_source": manifest.get("tier_source") or "",
        "context_chars": int(manifest.get("char_count") or 0),
        "context_est_tokens": int(manifest.get("est_tokens") or 0),
        "context_domains": int(manifest.get("reachable_domains") or 0) if manifest.get("tool_mode") else len(manifest.get("included_domains") or []),
        "history_messages": len(history),
        "tool_calls": len(tool_trace),
        "text_tool_calls": text_tool_calls,
        "timestamp": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    _learn_cpt(prov, mdl, prompt_chars, p_tok)
    if p_tok and p_tok >= window - 8 and prov == "ollama":
        telemetry["warning"] = "The prompt filled the whole context window, so the model may have lost the start of it. Raise the window or lower the context depth."
    _record_telemetry(telemetry)

    text = "".join(text_parts).strip()
    thinking = "".join(think_parts).strip()
    _set_runtime_phase("queuing_actions", busy=True, provider=prov, model=mdl)
    msg_id = _save("ok")
    conn.execute("UPDATE ai_messages SET telemetry_json = ? WHERE id = ?", (json.dumps(telemetry), msg_id))
    conn.commit()
    queue_text = text + (("\n```lifeledger_actions\n" + json.dumps(proposals) + "\n```") if proposals else "")
    actions = parse_and_queue_actions(
        conn, settings, queue_text, conv_id, msg_id,
        client_online=bool(body.get("client_online", True)),
        max_batch=int(profile.get("max_batch_actions") or 20),
    )
    client_effects: list[dict[str, Any]] = []
    for a in actions:
        if a.get("status") == "committed" and a.get("log_id"):
            lr = conn.execute("SELECT after_json FROM ai_action_log WHERE id = ?", (int(a["log_id"]),)).fetchone()
            if lr:
                try:
                    aj = json.loads(lr["after_json"] or "{}")
                    if isinstance(aj.get("client_effect"), dict):
                        client_effects.append(aj["client_effect"])
                except Exception:
                    pass
    pending_count = int(conn.execute("SELECT COUNT(*) FROM ai_pending_actions WHERE status = 'pending'").fetchone()[0])
    _set_runtime_phase("idle", busy=False, provider=prov, model=mdl)
    yield {
        "type": "done",
        "ok": True,
        "conversation_id": conv_id,
        "message": {
            "id": msg_id,
            "role": "assistant",
            "content": text or "(The model produced no answer.)",
            "thinking_text": thinking,
            "telemetry": telemetry,
            "provider": prov,
            "model": mdl,
            "latency_ms": latency_ms,
            "context_manifest": manifest,
            "tool_trace": tool_trace,
        },
        "proposed_actions": actions,
        "client_effects": client_effects,
        "pending_count": pending_count,
    }


def run_chat_turn(conn: sqlite3.Connection, body: dict[str, Any]) -> dict[str, Any]:
    """Non-streaming wrapper (kept for older clients and automations): returns the final result."""
    final: dict[str, Any] | None = None
    for ev in run_chat_stream(conn, body):
        if ev["type"] == "error":
            raise RuntimeError(ev["message"])
        if ev["type"] == "done":
            final = ev
    if not final:
        raise RuntimeError("The model returned no reply.")
    return {k: v for k, v in final.items() if k != "type"}


def detect_local_servers() -> list[dict[str, Any]]:
    """Which local model servers are answering right now (Ollama, LM Studio, llama.cpp, Jan)."""
    return _prv.detect_local()


def list_provider_models(settings: dict[str, str], provider: str | None = None) -> dict[str, Any]:
    """Models the chosen provider offers (needs a saved API key for cloud providers)."""
    cfg = resolve_cfg(settings, provider, require_model=False)
    res = _prv.list_models(cfg)
    res["provider"] = cfg["provider"]
    res["local"] = cfg["local"]
    res["selected"] = cfg["model"]
    return res
