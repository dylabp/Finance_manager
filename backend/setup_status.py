"""Setup Hub: live "is this feature set up?" status for the desktop app.

Read-only. Every answer comes from real state (settings, table rows, the sync config,
Plaid / Garmin / backup / vault / lockdown helpers), never from a hardcoded flag, and
nothing here writes, enables or deletes anything.

The item ids match `static/setup_catalog.js` (`window.LL_SETUP`); `tests/test_setup_hub.py`
keeps the two in step. Items that need the sync server (2FA, iPhone Shortcut links,
server relays) are answered by the page itself through the existing blind relay and are
reported here as `pending`.

State values: ok | todo | attention | off | na | optional | pending
  ok         configured and healthy
  todo       not set up yet
  attention  set up but something needs a look (error, stale backup, items waiting)
  off        its module is turned off (never auto-enabled by the hub)
  na         not available on this computer
  optional   a tool with no set-up state (always available)
  pending    answered client-side
"""
from __future__ import annotations

import datetime as dt
import sqlite3
from typing import Any

from .db import NON_ESSENTIAL_SECTION_TABLES, get_settings


def _st(state: str, detail: str = "") -> dict[str, str]:
    return {"state": state, "detail": detail}


def _count(conn: sqlite3.Connection, table: str, where: str = "") -> int:
    """Row count, 0 when the table does not exist (older database)."""
    try:
        return int(conn.execute(f"SELECT COUNT(*) FROM {table}{' WHERE ' + where if where else ''}").fetchone()[0])
    except sqlite3.Error:
        return 0


def _is_true(settings: dict[str, str], key: str, default: str = "false") -> bool:
    return str(settings.get(key, default)).strip().lower() in ("true", "1", "yes", "on")


def _plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one}" if n == 1 else f"{n} {many or one + 's'}"


def _age_text(iso: str) -> tuple[str, float | None]:
    """('3 days ago', 3.2) from an ISO timestamp; ('', None) when unparsable."""
    try:
        when = dt.datetime.fromisoformat(str(iso).replace("Z", "")[:19])
    except ValueError:
        return "", None
    days = max(0.0, (dt.datetime.now() - when).total_seconds() / 86400.0)
    if days < 1:
        return "today", days
    if days < 2:
        return "yesterday", days
    return f"{int(days)} days ago", days


def compute_setup_status(conn: sqlite3.Connection) -> dict[str, Any]:
    s = get_settings(conn)
    disabled = {x.strip() for x in str(s.get("disabled_sections", "")).split(",") if x.strip()}
    items: dict[str, dict[str, str]] = {}

    def sec_off(*keys: str) -> bool:
        return all(k in disabled for k in keys)

    # ---- Core & Sync ----
    try:
        from .sync_local import get_sync_config
        cfg = get_sync_config()
    except Exception:  # never let one helper break the page
        cfg = {}
    if not _is_true(s, "feature_sync_enabled", "true"):
        items["account"] = _st("off", "Cloud sync is turned off in Turn Sections On/Off")
    elif cfg.get("has_token") and cfg.get("server_url"):
        last = str(cfg.get("last_sync_status") or "")
        if last.lower().startswith(("error", "fail")):
            items["account"] = _st("attention", f"Signed in as {cfg.get('username') or 'you'}, but the last sync failed")
        else:
            when, _ = _age_text(str(cfg.get("last_sync_at") or ""))
            items["account"] = _st("ok", f"Signed in as {cfg.get('username') or 'you'}" + (f" · last sync {when}" if when else ""))
    else:
        items["account"] = _st("todo", "Optional: the app works fully offline without it")

    for pid in ("twofa", "shortcuts", "server_admin"):
        items[pid] = _st("pending")

    try:
        from .auto_backup import list_backups
        bk = list_backups()
    except Exception:
        bk = {"count": 0, "backups": [], "auto_backup_enabled": False}
    newest = (bk.get("backups") or [{}])[0].get("created_at", "") if bk.get("backups") else ""
    when, days = _age_text(newest)
    interval_days = max(1.0, float(bk.get("auto_backup_interval_hours") or 24) / 24.0)
    if str(bk.get("auto_backup_last_status") or "").lower().startswith(("error", "fail")):
        items["backups"] = _st("attention", "The last automatic backup failed")
    elif not bk.get("count"):
        items["backups"] = _st("todo", "No backup yet" + ("" if bk.get("auto_backup_enabled") else " and automatic backups are off"))
    elif bk.get("auto_backup_enabled") and days is not None and days > max(7.0, interval_days * 3):
        items["backups"] = _st("attention", f"Newest backup is from {when}")
    else:
        items["backups"] = _st("ok", f"{_plural(int(bk['count']), 'backup')} · newest {when}" if when else _plural(int(bk["count"]), "backup"))

    if not _is_true(s, "feature_vault_enabled"):
        items["vault"] = _st("off", "Safe & Vault is turned off")
    else:
        try:
            has_cfg = conn.execute("SELECT 1 FROM vault_config WHERE id = 1").fetchone() is not None
        except sqlite3.Error:
            has_cfg = False
        items["vault"] = _st("ok", "Vault created") if has_cfg else _st("todo", "Create your passphrase to start")

    if not _is_true(s, "feature_lockdown_enabled"):
        items["lockdown"] = _st("off", "Lockdown Ledger is turned off")
    else:
        try:
            from .lockdown import get_lockdown_status
            ld = get_lockdown_status()
        except Exception:
            ld = {}
        if ld.get("has_container"):
            items["lockdown"] = _st("ok", "Locked" if ld.get("active") else "Ready · unlocked")
        else:
            items["lockdown"] = _st("todo", "No privacy envelope created yet")

    region = str(s.get("region_preset") or "").strip()
    items["region"] = _st("ok", f"Region: {region}") if region else _st("todo", "Pick your currency, date format and units")

    if not _is_true(s, "feature_notifications_enabled", "true"):
        items["notifications"] = _st("off", "Notifications are turned off")
    else:
        try:
            from .notifier import get_notification_capabilities
            caps = get_notification_capabilities()
        except Exception:
            caps = {"supported": False}
        if caps.get("supported"):
            items["notifications"] = _st("ok", f"Desktop alerts via {caps.get('backend')}")
        else:
            items["notifications"] = _st("attention", f"This computer cannot show alerts ({caps.get('backend')})")

    hh_mode = str(s.get("household_mode") or "local")
    members = _count(conn, "household_members", "is_active = 1")
    if not _is_true(s, "feature_joint_enabled"):
        items["household"] = _st("off", "Household sharing is turned off")
    elif members > 1 or hh_mode in ("online", "both"):
        items["household"] = _st("ok", f"{_plural(max(members, 1), 'member')} · mode {hh_mode}")
    else:
        items["household"] = _st("todo", "Just you so far")

    # ---- Money & Imports ----
    try:
        from .plaid_sync import get_public_plaid_status, list_plaid_enrollments
        pl = get_public_plaid_status(conn)
        enr = list_plaid_enrollments(conn)
    except Exception:
        pl, enr = {}, []
    bad = [e for e in enr if str(e.get("last_error") or "").strip() or str(e.get("status") or "").lower() in ("error", "login_required", "needs_reauth")]
    if bad:
        items["bank_sync"] = _st("attention", f"{bad[0].get('institution_name') or 'A bank'} needs to be reconnected")
    elif enr:
        items["bank_sync"] = _st("ok", f"{_plural(len(enr), 'bank')} linked · {_plural(int(pl.get('enabled_account_count') or 0), 'account')} syncing")
    elif pl.get("proxy_ready") or pl.get("direct_ready"):
        items["bank_sync"] = _st("todo", "Ready to connect your first bank")
    else:
        items["bank_sync"] = _st("todo", "Needs a free Plaid account or a server relay first")

    # AI Assistant (desktop only): off until switched on; "ok" once a model or key is picked and the disclaimer is accepted.
    if not (_is_true(s, "feature_ai_assistant_enabled") or _is_true(s, "dev_ai_integration_enabled")):
        items["ai_assistant"] = _st("off", "AI Assistant is turned off (Settings → App & System → AI Assistant)")
    else:
        prov = (s.get("ai_active_provider") or "ollama").strip().lower()
        model_key = {"ollama": "ai_ollama_model", "openai_compat": "ai_openai_model", "anthropic": "ai_anthropic_model", "gemini": "ai_gemini_model"}.get(prov, "ai_ollama_model")
        if not _is_true(s, "ai_disclaimer_accepted"):
            items["ai_assistant"] = _st("todo", "Open it and accept the short safety note")
        elif prov in ("ollama", "openai_compat") and not (s.get(model_key) or "").strip():
            items["ai_assistant"] = _st("todo", "Pick a model (the Setup tab can find your local one)")
        else:
            items["ai_assistant"] = _st("ok", f"Using {prov.replace('_', ' ')}")

    imp = _count(conn, "import_logs")
    items["imports"] = _st("ok", f"{_plural(imp, 'file')} imported so far") if imp else _st("todo", "No files imported yet")

    # Apple Card: no bank feed exists, so it is "set up" once Wallet taps or a statement file have landed in an Apple Card account.
    ap_ids = [int(r[0]) for r in conn.execute(
        "SELECT id FROM accounts WHERE COALESCE(is_active, 1) = 1 AND (LOWER(name) LIKE '%apple%' OR LOWER(COALESCE(institution, '')) LIKE '%apple%')"
    ).fetchall()] if _count(conn, "accounts") else []
    if not ap_ids:
        items["apple_card"] = _st("todo", "Add an account called Apple Card, then log taps or import a statement")
    else:
        marks = ",".join(str(i) for i in ap_ids)
        taps = _count(conn, "transactions", f"source = 'ios_shortcut' AND account_id IN ({marks})")
        stmts = _count(conn, "transactions", f"source IN ('csv_import','ofx_import','tsv_import','json_import','mobile_csv') AND account_id IN ({marks})")
        confirmed = _count(conn, "transaction_merge_log", "reason = 'statement_confirms_shortcut'")
        if taps or stmts:
            bits = [b for b in (_plural(taps, "Wallet tap") if taps else "", f"{_plural(stmts, 'statement line')} imported" if stmts else "", f"{confirmed} confirmed" if confirmed else "") if b]
            items["apple_card"] = _st("ok", " · ".join(bits))
        else:
            items["apple_card"] = _st("todo", "Account ready. Set up Wallet taps or import a statement")

    mail_n = _count(conn, "email_accounts", "is_enabled = 1")
    if not _is_true(s, "feature_mail_enabled"):
        items["mail"] = _st("off", "Mail is turned off")
    else:
        items["mail"] = _st("ok", _plural(mail_n, "mailbox", "mailboxes") + " connected") if mail_n else _st("todo", "Add a mailbox with an app password")

    spark_rows = _count(conn, "spark_entries")
    if sec_off("spark"):
        items["gig"] = _st("off", "Gig work is turned off")
    elif spark_rows or str(s.get("gig_platforms_json") or "").strip():
        items["gig"] = _st("ok", "Gig platforms configured")
    else:
        items["gig"] = _st("todo", "Pick your platforms (Spark, DoorDash, Instacart…)")

    items["detectors"] = _st("ok", "Watching for bills, duplicates and fees") if _is_true(s, "exp_smart_detectors_enabled") else _st("todo", "Optional automation, off by default")
    items["shopping_prices"] = (
        _st("off", "Shopping List is turned off") if sec_off("shopping")
        else _st("ok", "Smart pricing on") if _is_true(s, "feature_shopping_price_history_enabled")
        else _st("todo", "Optional: a plain checklist until you turn it on")
    )

    # ---- Health & Shortcuts ----
    if sec_off("running"):
        items["garmin"] = _st("off", "Running is turned off")
    else:
        try:
            from .garmin import get_garmin_status
            g = get_garmin_status(conn)
        except Exception:
            g = {}
        last = str(g.get("last_status") or "")
        if g.get("connected") and last.lower().startswith(("error", "fail")):
            items["garmin"] = _st("attention", last[:90])
        elif g.get("connected"):
            when, _ = _age_text(str(g.get("last_sync_at") or ""))
            items["garmin"] = _st("ok", f"Connected as {g.get('email') or 'Garmin'}" + (f" · synced {when}" if when else ""))
        elif g and not g.get("installed"):
            items["garmin"] = _st("todo", "Optional add-on not installed yet")
        else:
            items["garmin"] = _st("todo", "Not connected")

    runs, rounds = _count(conn, "runs"), _count(conn, "disc_golf_rounds")
    if sec_off("running", "disc_golf"):
        items["activity_imports"] = _st("off", "Running and Disc Golf are turned off")
    elif runs or rounds:
        items["activity_imports"] = _st("ok", f"{_plural(runs, 'run')} · {_plural(rounds, 'round')}")
    else:
        items["activity_imports"] = _st("todo", "Import a GPX/TCX, UDisc or Stride file")

    meds = _count(conn, "medications", "COALESCE(is_active,1) = 1")
    items["meds"] = (
        _st("off", "Medications is turned off") if sec_off("medications")
        else _st("ok", _plural(meds, "medication") + " tracked") if meds
        else _st("todo", "Add your first medication")
    )

    cyc, diet = _is_true(s, "feature_cycle_tracker_enabled"), _is_true(s, "feature_diet_tracker_enabled")
    items["trackers"] = _st("ok", " · ".join(n for n, on in (("Cycle tracker on", cyc), ("Diet tracker on", diet)) if on)) if (cyc or diet) else _st("todo", "Optional, both off by default")

    try:
        from .kde_widget import get_kde_widget_status
        kde = get_kde_widget_status()
    except Exception:
        kde = {}
    if kde.get("supported"):
        items["widgets"] = _st("ok", "KDE widget installed") if kde.get("installed") else _st("todo", "Optional desktop widgets available")
    else:
        items["widgets"] = _st("optional", "Widgets for this computer are in Settings → Widgets")

    # ---- Life & Modules ----
    default_off = set(NON_ESSENTIAL_SECTION_TABLES.keys())
    if disabled == default_off:
        items["modules"] = _st("todo", "Only the basics are on. Turn on what you use")
    else:
        on = len(default_off - disabled)
        items["modules"] = _st("ok", f"{on} of {len(default_off)} optional sections on")

    items["integrations"] = _st("optional", "Choose what shows on Calendar, Reminders and My Day")

    drawers = _count(conn, "file_cabinet_drawers")
    if _is_true(s, "cabinet_wizard_done"):
        items["file_cabinet"] = _st("ok", f"Set up · {_plural(drawers, 'drawer')}")
    else:
        items["file_cabinet"] = _st("todo", "Run the 4-step wizard to pick drawers and privacy")

    terms = _count(conn, "school_semesters")
    items["school"] = (
        _st("off", "School is turned off") if sec_off("school")
        else _st("ok", _plural(terms, "term") + " added") if terms
        else _st("todo", "Add a term and classes, or import a syllabus")
    )

    veh = _count(conn, "vehicles")
    items["vehicles"] = (
        _st("off", "Vehicles is turned off") if sec_off("vehicles")
        else _st("ok", _plural(veh, "vehicle") + " in the garage") if veh
        else _st("todo", "Add your first vehicle")
    )

    items["disc_golf"] = (
        _st("off", "Disc Golf is turned off") if sec_off("disc_golf")
        else _st("ok", _plural(rounds, "round") + " logged") if rounds
        else _st("todo", "Set your player defaults and bag")
    )
    wp = _count(conn, "workout_plans")
    items["workouts"] = (
        _st("off", "Workouts is turned off") if sec_off("wellness", "running")
        else _st("ok", _plural(wp, "plan") + " saved") if wp
        else _st("todo", "Pick strength, running or both")
    )
    items["social"] = _st("pending") if _is_true(s, "feature_sync_enabled", "true") else _st("off", "Cloud sync is turned off")

    return {"items": items, "generated_at": dt.datetime.now().isoformat(timespec="seconds")}

