"""Threaded local HTTP server & REST API for LifeLedger."""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import mimetypes
import re
import threading
import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from .analytics import (
    ROUTINE_STARTER_TEMPLATES,
    compute_401k,
    compute_analyst_report,
    compute_assignments,
    compute_calendar,
    compute_complete_overview,
    compute_credit,
    compute_daily_checkin,
    compute_dashboard,
    compute_disc_golf,
    compute_goals,
    compute_investments,
    compute_medications,
    compute_metrics,
    compute_my_day,
    compute_notes,
    compute_paystub_analytics,
    compute_planner,
    compute_reminders,
    compute_routines,
    compute_routines_summary,
    compute_running,
    compute_schedule,
    compute_school,
    compute_spark_analytics,
    compute_subscriptions,
    compute_tax_center,
    compute_tax_summary,
    compute_vehicles,
    compute_wellness,
    compute_work_schedule,
    fetch_accounts_summary,
)
from .category_packs import apply_category_pack, list_category_packs
from .syllabus_parser import compute_semester_notify_status, extract_syllabus_from_upload
from .locks import (
    PROTECTABLE_TABLES,
    RecordLockedError,
    assert_unlocked,
    get_lock_info,
    get_protection_settings,
    list_locks,
    lock_record,
    unlock_by_id,
    unlock_record,
    update_protection_settings,
)
from .joint import (
    add_member as joint_add_member,
    clear_scope as joint_clear_scope,
    compute_joint_summary,
    delete_member as joint_delete_member,
    list_records_for_table as joint_list_records,
    set_scope as joint_set_scope,
    update_member as joint_update_member,
)
def _backfill_rounds_tee_distances(conn, course_name: str, hole_pins_raw: str | dict) -> int:
    """Retroactively fill missing shot #1 distances when a course hole gains tee_lat/tee_lng."""
    import math
    cname = str(course_name or "").strip().lower()
    if not cname:
        return 0
    try:
        hpins = json.loads(hole_pins_raw or "{}") if isinstance(hole_pins_raw, str) else (hole_pins_raw or {})
    except Exception:
        return 0
    if not isinstance(hpins, dict) or not hpins:
        return 0

    def _hv_ft(lat1: float, lon1: float, lat2: float, lon2: float) -> int:
        r_m = 6371000.0
        p1, p2 = math.radians(lat1), math.radians(lat2)
        dp = math.radians(lat2 - lat1)
        dl = math.radians(lon2 - lon1)
        a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
        meters = r_m * 2 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
        return int(round(meters * 3.28084))

    rows = conn.execute(
        "SELECT id, shot_log_json FROM disc_golf_rounds WHERE lower(trim(course_name)) = ?",
        (cname,),
    ).fetchall()
    fixed = 0
    for r in rows:
        try:
            shots = json.loads(r["shot_log_json"] or "[]")
        except Exception:
            continue
        if not isinstance(shots, list) or not shots:
            continue
        changed = False
        seen_holes: set[int] = set()
        for s in shots:
            if not isinstance(s, dict) or s.get("is_mulligan") or s.get("ignore_missing"):
                continue
            h = int(s.get("hole") or 0)
            if not h or h in seen_holes:
                continue
            seen_holes.add(h)
            if s.get("lat") is None or s.get("lng") is None or float(s.get("dist_ft") or 0) > 0:
                continue
            hp = hpins.get(str(h))
            if isinstance(hp, dict) and hp.get("tee_lat") is not None and hp.get("tee_lng") is not None:
                try:
                    ft = _hv_ft(float(hp["tee_lat"]), float(hp["tee_lng"]), float(s["lat"]), float(s["lng"]))
                except (ValueError, TypeError):
                    continue
                if ft > 0:
                    s["dist_ft"] = ft
                    s["tee_lat"] = hp["tee_lat"]
                    s["tee_lng"] = hp["tee_lng"]
                    s["backfilled_from_tee"] = True
                    s.pop("missing_tee_gps", None)
                    changed = True
                    fixed += 1
        if changed:
            conn.execute("UPDATE disc_golf_rounds SET shot_log_json=? WHERE id=?", (json.dumps(shots), r["id"]))
    return fixed


from .k401_import import parse_401k_import
from .changelog import CHANGELOG
from .vehicle_service import (
    apply_service_to_item as _vs_apply,
    match_maint_item as _vs_match,
    resolve_service_when as _vs_when,
    restore_moved_upkeep as _vs_restore,
    restore_seed_stamps as _vs_restore_seed,
    recompute_item as _vs_recompute,
    items_stamped_by as _vs_stamped_by,
)
from .ical import fetch_ics_url, normalize_feed_url, parse_ics_events
from .udisc import parse_udisc_csv
from .db import (
    ACCOUNT_TYPES,
    APP_VERSION,
    SCHEMA_VERSION,
    DATA_DIR,
    DEFAULT_CATEGORIES,
    PROJECT_ROOT,
    clear_all_data,
    remove_sample_rows,
    delete_sample_data,
    export_full_backup,
    get_conn,
    get_diagnostics,
    get_settings,
    has_sample_data,
    is_liability_type,
    reset_default_settings,
    restore_full_backup,
    seed_demo_data,
    snapshot_account_balance,
    update_settings,
)
from .email_client import (
    PROVIDER_PRESETS as EMAIL_PROVIDER_PRESETS,
    clear_ram_cache as email_clear_ram_cache,
    clear_session_password as email_clear_session_password,
    create_folder as email_create_folder,
    empty_folder as email_empty_folder,
    export_messages_archive as email_export_messages_archive,
    fetch_attachment_bytes as email_fetch_attachment_bytes,
    fetch_message_detail as email_fetch_message_detail,
    fetch_messages as email_fetch_messages,
    fetch_raw_eml as email_fetch_raw_eml,
    get_ram_telemetry as email_get_ram_telemetry,
    get_session_password as email_get_session_password,
    get_unlocked_account_ids as email_get_unlocked_account_ids,
    list_folders as email_list_folders,
    mutate_messages as email_mutate_messages,
    save_draft as email_save_draft,
    send_email as email_send_email,
    set_session_password as email_set_session_password,
    test_connection as email_test_connection,
)
from .garmin import connect_garmin, disconnect_garmin, get_garmin_status, sync_garmin
from .gps import parse_gps_file
from .importer import (
    clean_existing_merchants,
    commit_import,
    delete_import_batch,
    preview_delete_import_batch,
    preview_import,
    tap_already_recorded,
)
from .statement_reconcile import tap_hash as _sr_tap_hash
from .auto_backup import delete_backup_file, list_backups, read_backup_payload, resolve_backup_file, run_auto_backup
from .autostart import get_autostart_status, set_autostart, set_autostart_mode
from .app_icons import apply_app_icon, get_active_icon_paths, get_icon_library
from .bug_reports import create_local_bug_report, delete_local_bug_report, list_local_bug_reports
from .search import search_everything
from .kde_widget import (
    WIDGET_FIELD_CATALOG,
    WIDGET_PRESETS,
    build_rainmeter_zip_bytes,
    compute_widget_summary,
    get_kde_widget_status,
    get_rainmeter_status,
    get_widget_config,
    install_kde_widget,
    save_widget_config,
    install_rainmeter_widget,
    uninstall_kde_widget,
    uninstall_rainmeter_widget,
)
from .deps import get_dependency_status, install_dependency
from .desktop_shell import get_status as get_desktop_shell_status, start_install as start_desktop_shell_install
from .git_updater import (
    checkout_commit,
    get_git_status,
    init_git_repo,
    install_git_cli,
    pull_latest,
    reset_local_code,
    switch_branch,
    sync_from_github_zip,
)
from .lockdown import engage_lockdown, export_scopes_plaintext, get_lockdown_status, read_lockdown_blob, unlock_lockdown
from .notifier import check_and_send_notifications, clear_sent_keys, get_notification_capabilities, get_recent_notifications, send_desktop_notification
from .prices import record_price_snapshot, refresh_daily_prices, sync_investment_account_balances
from .storage import (
    clear_garmin_tokens,
    clear_storage_table,
    delete_custom_icon,
    get_storage_overview,
    prune_local_backups,
    pull_sample_data_from_repo,
    reset_to_fresh_install,
    truncate_log_file,
    vacuum_database,
)
from .shortcuts import create_desktop_shortcut
from .plaid_sync import (
    PlaidError,
    create_link_token as plaid_create_link_token,
    create_missing_plaid_local_accounts as plaid_create_missing_locals,
    delete_plaid_enrollment as plaid_delete_enrollment,
    exchange_and_create_enrollment as plaid_exchange_enrollment,
    get_public_plaid_status,
    list_plaid_enrollments,
    refresh_plaid_enrollment as plaid_refresh_enrollment,
    export_plaid_bundle,
    import_plaid_bundle,
    sync_all_plaid,
    test_plaid_connection,
    update_plaid_account,
    update_plaid_config,
)
from .teller_sync import (
    TellerError,
    create_enrollment as teller_create_enrollment,
    create_missing_local_accounts as teller_create_missing_locals,
    delete_enrollment as teller_delete_enrollment,
    get_public_teller_status,
    list_enrollments as teller_list_enrollments,
    sync_all_enabled as teller_sync_all,
    test_connection as teller_test_connection,
    update_enrollment as teller_update_enrollment,
    update_teller_account,
    update_teller_config,
)
from .transfer_matcher import (
    find_link_candidates,
    link_transactions,
    match_loan_payments,
    match_transfers,
    unlink_transaction,
)
from .shopping import (
    AISLES as SHOPPING_AISLES,
    ensure_default_list,
    finish_trip as shopping_finish_trip,
    get_shopping_overview,
    get_shopping_summary_widget,
    guess_aisle,
    history_enabled as shopping_history_enabled,
    item_key as shopping_item_key,
    load_price_history as shopping_load_price_history,
    LOOKUP_SOURCES as SHOPPING_LOOKUP_SOURCES,
    parse_quick_item,
    record_price as shopping_record_price,
    suggest_price as shopping_suggest_price,
)


def _shop_clean_url(raw: Any) -> str:
    """Only plain http(s) product links are kept (never javascript:/data: URLs)."""
    u = str(raw or "").strip()[:300]
    return u if re.match(r"^https?://[^\s<>\"']+$", u, re.I) else ""


def _shop_clean_upc(raw: Any) -> str:
    return re.sub(r"[^0-9]", "", str(raw or ""))[:32]


def _shop_taxable(raw: Any, default: int = 1) -> int:
    if raw is None or raw == "":
        return default
    return 0 if str(raw).strip().lower() in ("0", "false", "no", "off") else 1
from .stride_import import commit_stride_import, preview_stride_import
from .budget_engine import (
    compute_budget_dashboard,
    delete_budget_line,
    set_month_override,
    sync_sources_into_budget,
    upsert_budget_line,
)
from .budget_xlsx import commit_xlsx_import, preview_xlsx_import
from .category_matcher import (
    apply_rules_safe,
    assign_transaction_and_learn,
    upsert_rule as upsert_category_rule,
)
from .subscriptions import charge_subscription_now, process_due_subscriptions
from .sync_local import (
    apply_remote_snapshot,
    clear_local_session,
    export_sync_snapshot,
    get_sync_base,
    get_sync_config,
    relay_request,
    set_sync_base,
    update_sync_config,
)
from .updater import apply_update_zip_base64

STATIC_DIR = PROJECT_ROOT / "static"


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None or v == "":
            return default
        return float(v)
    except Exception:
        return default


def _parse_grade_received(raw: Any) -> tuple[float, float] | None:
    """'88' -> (88, 100); '45/50' -> (45, 50); '92%' -> (92, 100); letters/blank -> None."""
    t = str(raw or "").strip().replace("%", "")
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)", t)
    if m and float(m.group(2)) > 0:
        return float(m.group(1)), float(m.group(2))
    m = re.fullmatch(r"\d+(?:\.\d+)?", t)
    return (float(t), 100.0) if m else None


def _sync_assignment_grade(conn: Any, aid: int) -> None:
    """Mirror a numeric grade_received on an assignment into school_grades (one row per assignment)."""
    a = conn.execute("SELECT id, course_id, title, assignment_type, due_date, grade_received FROM assignments WHERE id = ?", (aid,)).fetchone()
    if not a or not a["course_id"]:
        return
    parsed = _parse_grade_received(a["grade_received"])
    existing = conn.execute("SELECT id FROM school_grades WHERE assignment_id = ?", (aid,)).fetchone()
    if not parsed:
        return
    score, out_of = parsed
    typ = str(a["assignment_type"] or "").lower()
    cat_id = None
    if typ:
        for c in conn.execute("SELECT id, name FROM school_grade_categories WHERE course_id = ?", (a["course_id"],)).fetchall():
            if typ in str(c["name"]).lower() or str(c["name"]).lower().rstrip("s") in typ:
                cat_id = c["id"]
                break
    if existing:
        conn.execute("UPDATE school_grades SET score=?, out_of=?, title=? WHERE id=?", (score, out_of, a["title"], existing["id"]))
    else:
        conn.execute(
            "INSERT INTO school_grades (course_id, category_id, assignment_id, title, score, out_of, date, is_demo) VALUES (?, ?, ?, ?, ?, ?, ?, 0)",
            (a["course_id"], cat_id, aid, str(a["title"])[:100], score, out_of, str(a["due_date"] or "")[:10]),
        )
    conn.commit()


ALERT_OFFSETS = ("", "none", "at", "15m", "1h", "1d")


def _clean_alert_offset(v: Any) -> str:
    """Whitelist for reminders.alert_offset; anything unknown means the normal behaviour ('')."""
    x = str(v or "").strip().lower()
    return x if x in ALERT_OFFSETS else ""


def _to_int(v: Any, default: int | None = None) -> int | None:
    try:
        if v is None or v == "":
            return default
        return int(float(v))
    except Exception:
        return default


def _adjust_account_balance(conn, account_id: int | None, tx_type: str, amount: float, sign: int = 1) -> None:
    """Adjust account balance when a transaction is added (sign=+1) or deleted/reversed (sign=-1)."""
    if not account_id or amount == 0:
        return
    row = conn.execute("SELECT type, balance FROM accounts WHERE id = ?", (account_id,)).fetchone()
    if not row:
        return
    acc_type = row["type"]
    bal = _to_float(row["balance"])
    is_liab = is_liability_type(acc_type)
    delta = 0.0
    if is_liab:
        # On credit card / loan: expense increases balance owed; payment/refund decreases balance owed
        if tx_type == "expense":
            delta = amount
        elif tx_type in ("payment", "refund", "income", "deposit"):
            delta = -amount
    else:
        # On checking/savings/investment: income/deposit/refund increases; expense/payment/investment decreases cash
        if tx_type in ("income", "deposit", "refund"):
            delta = amount
        elif tx_type in ("expense", "payment"):
            delta = -amount
        elif tx_type == "investment":
            delta = amount if acc_type in ("roth_ira", "traditional_ira", "brokerage", "401k", "crypto") else -amount

    new_bal = round(max(0.0, bal + sign * delta) if is_liab else bal + sign * delta, 2)
    conn.execute("UPDATE accounts SET balance = ? WHERE id = ?", (new_bal, account_id))
    snapshot_account_balance(conn, account_id, new_bal)



def _trends_net_worth(conn):
    """Estimated net worth points [{date, value}] for the Trends page (reuses the dashboard series; empty on any error)."""
    try:
        from .analytics import build_net_worth_series
        return [{"date": str(p.get("date") or p.get("label") or "")[:10], "value": p.get("value")} for p in build_net_worth_series(conn, "ALL") if p.get("value") is not None]
    except Exception:
        return []

def _ai_enabled(settings: dict) -> bool:
    """AI is a regular feature now; the old Developer Mode key still counts (kept in `ai_integration.ai_enabled`)."""
    return settings.get("feature_ai_assistant_enabled") == "true" or settings.get("dev_ai_integration_enabled") == "true"


class PulseHandler(BaseHTTPRequestHandler):
    server_version = "PulseFinance/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        # Keep console output crisp and quiet
        return

    def _send_json(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def _stream_ai_chat(self, ai_mod: Any, conn: Any, body: dict[str, Any]) -> None:
        """Stream one AI chat turn as newline-delimited JSON events.

        Validation errors become a normal 400 JSON reply (nothing has been written yet).
        If the browser disconnects (Stop button), closing the generator stops the model
        and saves the partial reply."""
        gen = ai_mod.run_chat_stream(conn, body)
        try:
            first = next(gen)  # runs validation + saves the user message
        except StopIteration:
            self._send_error("The model returned no reply.", 500)
            return
        except (ValueError, RuntimeError) as exc:
            self._send_error(str(exc), 400)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

        def _emit(ev: dict[str, Any]) -> None:
            self.wfile.write(json.dumps(ev, separators=(",", ":")).encode("utf-8") + b"\n")
            self.wfile.flush()

        try:
            _emit(first)
            for ev in gen:
                _emit(ev)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass  # client went away: fall through to close() which saves the partial reply
        finally:
            gen.close()

    def _check_local_host_and_origin(self, require_same_origin: bool = False) -> bool:
        """Block DNS-rebinding attacks (foreign Host header) and cross-site CSRF (foreign Origin)."""
        host_hdr = (self.headers.get("Host") or "").strip().lower()
        if host_hdr:
            hostname = host_hdr.split("]", 1)[0].lstrip("[") if host_hdr.startswith("[") else host_hdr.rsplit(":", 1)[0]
            try:
                bound_host = str(self.server.server_address[0]).lower()
            except Exception:
                bound_host = "127.0.0.1"
            allowed_hosts = {"127.0.0.1", "localhost", "::1"}
            if bound_host not in ("0.0.0.0", "::", ""):
                allowed_hosts.add(bound_host)
            else:
                allowed_hosts = None  # Explicit --host 0.0.0.0 LAN mode
            if allowed_hosts is not None and hostname not in allowed_hosts:
                self._send_error("Forbidden: invalid Host header.", 403)
                return False
        if require_same_origin:
            origin = (self.headers.get("Origin") or "").strip().lower()
            if origin and origin != "null":
                try:
                    o_host = urlparse(origin).netloc.lower()
                except Exception:
                    o_host = ""
                if o_host != host_hdr:
                    self._send_error("Forbidden: cross-origin state change blocked.", 403)
                    return False
        return True

    def _handle_plugins(self, method: str, path: str, qs: dict, body: Any) -> None:
        """Private plugins (see backend/plugins.py): list, UI assets and per-plugin app_api routes."""
        from . import plugins as _pl
        host = _pl.get_host()
        with get_conn() as _pconn:
            enabled = _pl.enabled_ids(get_settings(_pconn))
            master = get_settings(_pconn).get("feature_plugins_enabled", "false") == "true"
        if path == "/api/plugins" and method == "GET":
            items = []
            for rec in host.scan():
                pub = host.public(rec)
                pub["enabled"] = rec["id"] in enabled
                items.append(pub)
            self._send_json({"ok": True, "master": master, "api": _pl.API_VERSION, "plugins": items})
            return
        m = re.fullmatch(r"/plugins/([a-z0-9_]+)/(.+)", path)
        if m and method == "GET":
            found = host.asset(m.group(1), m.group(2)) if m.group(1) in enabled else None
            if not found:
                self._send_error("Not found", 404)
                return
            fp, ctype = found
            data = fp.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", f"{ctype}; charset=utf-8" if ctype.startswith(("text/", "application/javascript", "application/json")) else ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store, max-age=0")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)
            return
        m = re.fullmatch(r"/api/plugins/([a-z0-9_]+)(/.*)?", path)
        if m and m.group(1) in enabled:
            status, out = host.call(m.group(1), "app", method, (m.group(2) or "/").lstrip("/"), qs, body)
            self._send_json(out, status)
            return
        self._send_error("Plugin not found or turned off.", 404)

    def _send_error(self, message: str, status: int = 400) -> None:
        self._send_json({"error": message}, status=status)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        if length > 40 * 1024 * 1024:
            raise ValueError("Payload too large (max 40 MB)")
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        return json.loads(raw) if raw.strip() else {}

    def _serve_static(self, req_path: str) -> None:
        rel = "index.html" if req_path in ("/", "") else req_path.lstrip("/")
        if ".." in rel or rel.startswith("/"):
            self._send_error("Forbidden", 403)
            return
        if rel == "ai_assistant.js":
            try:
                with get_conn() as _ai_conn:
                    _ai_on = _ai_enabled(get_settings(_ai_conn))
            except Exception:
                _ai_on = False
            if not _ai_on:
                self._send_error("The AI Assistant is turned off. Turn it on in Settings → App & System → AI Assistant.", 403)
                return
        file_path = (STATIC_DIR / rel).resolve()
        if not file_path.is_relative_to(STATIC_DIR.resolve()) or not file_path.is_file():
            # SPA fallback
            file_path = STATIC_DIR / "index.html"
        ctype, _ = mimetypes.guess_type(str(file_path))
        if not ctype:
            ctype = "application/octet-stream"
        data = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", f"{ctype}; charset=utf-8" if ctype.startswith(("text/", "application/javascript")) else ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if not self._check_local_host_and_origin(require_same_origin=False):
            return
        parsed = urlparse(self.path)
        path = parsed.path
        qs = {k: v[0] for k, v in parse_qs(parsed.query).items()}

        if path == "/api/plugins" or path.startswith(("/api/plugins/", "/plugins/")):
            self._handle_plugins("GET", path, qs, {})
            return

        if not path.startswith("/api/"):
            self._serve_static(path)
            return

        try:
            with get_conn() as conn:
                if path == "/api/meta":
                    cat_rows = [dict(r) for r in conn.execute("SELECT * FROM categories ORDER BY cat_group ASC, name ASC").fetchall()]
                    cat_names = [r["name"] for r in cat_rows] or list(DEFAULT_CATEGORIES)
                    today_s = dt.date.today().isoformat()
                    ci_row = conn.execute("SELECT completed_at, blink_overridden FROM daily_checkins WHERE date = ?", (today_s,)).fetchone()
                    ci_done = bool(ci_row and ci_row["completed_at"])
                    ci_muted = bool(ci_row and ci_row["blink_overridden"])
                    td_obj = dt.date.today()
                    s_cur = get_settings(conn)
                    in_tax_season = (td_obj.month in (1, 2, 3)) or (td_obj.month == 4 and td_obj.day <= 15)
                    tax_flash = (s_cur.get("tax_season_flash_enabled", "true") != "false") and (in_tax_season or s_cur.get("tax_season_force_show", "false") == "true")
                    ld_st = get_lockdown_status()
                    email_tel = email_get_ram_telemetry()
                    email_acc_cnt = conn.execute("SELECT COUNT(*) FROM email_accounts WHERE is_enabled = 1").fetchone()[0]
                    email_tel["account_count"] = int(email_acc_cnt)
                    joint_members_meta = [dict(r) for r in conn.execute("SELECT id, name, emoji, role, color, default_split_pct, is_primary FROM household_members WHERE is_active = 1 ORDER BY is_primary DESC, id ASC").fetchall()]
                    joint_scopes_meta = {}
                    for jr in conn.execute("SELECT table_name, record_id, scope, member_id, split_pct FROM joint_scopes WHERE table_name IN ('jobs','accounts','transactions','subscriptions','goals')").fetchall():
                        joint_scopes_meta[f"{jr['table_name']}:{jr['record_id']}"] = dict(jr)
                    home_tel = {}
                    try:
                        d7_s = (td_obj - dt.timedelta(days=6)).isoformat()
                        plus7_s = (td_obj + dt.timedelta(days=7)).isoformat()
                        mo_s = td_obj.replace(day=1).isoformat()
                        yr_s = td_obj.replace(month=1, day=1).isoformat()
                        rem_open = conn.execute("SELECT COUNT(*) FROM reminders WHERE COALESCE(is_completed,0)=0").fetchone()[0]
                        rem_overdue = conn.execute("SELECT COUNT(*) FROM reminders WHERE COALESCE(is_completed,0)=0 AND due_date IS NOT NULL AND due_date != '' AND due_date < ?", (today_s,)).fetchone()[0]
                        bills_row = conn.execute("SELECT COUNT(*), COALESCE(SUM(amount),0) FROM subscriptions WHERE COALESCE(status,'active')='active' AND next_due_date IS NOT NULL AND next_due_date >= ? AND next_due_date <= ?", (today_s, plus7_s)).fetchone()
                        goals_row = conn.execute("SELECT COUNT(*), COALESCE(SUM(current_amount),0), COALESCE(SUM(target_amount),0) FROM goals").fetchone()
                        cred_row = conn.execute("SELECT score, bureau, date FROM credit_scores ORDER BY date DESC, id DESC LIMIT 1").fetchone()
                        rt_tot = conn.execute("SELECT COUNT(*) FROM routines WHERE COALESCE(is_active,1)=1").fetchone()[0]
                        rt_done = conn.execute("SELECT COUNT(DISTINCT routine_id) FROM routine_logs WHERE log_date = ? AND status = 'completed'", (today_s,)).fetchone()[0]
                        shop_open = conn.execute("SELECT COUNT(*) FROM shopping_items WHERE COALESCE(is_checked,0)=0").fetchone()[0]
                        run_wk = conn.execute("SELECT COALESCE(SUM(distance_mi),0) FROM runs WHERE date >= ?", (d7_s,)).fetchone()[0]
                        run_mo = conn.execute("SELECT COALESCE(SUM(distance_mi),0) FROM runs WHERE date >= ?", (mo_s,)).fetchone()[0]
                        dg_tot = conn.execute("SELECT COUNT(*) FROM disc_golf_rounds").fetchone()[0]
                        med_tot = conn.execute("SELECT COUNT(*) FROM medications WHERE COALESCE(is_active,1)=1").fetchone()[0]
                        med_done = conn.execute("SELECT COUNT(DISTINCT med_id) FROM medication_logs WHERE log_date = ? AND status = 'taken'", (today_s,)).fetchone()[0]
                        well_row = conn.execute("SELECT date, steps, sleep_hours, water_oz, weight_lbs FROM wellness_daily ORDER BY date DESC, id DESC LIMIT 1").fetchone()
                        spk_ytd = conn.execute("SELECT COALESCE(SUM(COALESCE(base_pay,0)+COALESCE(tips,0)+COALESCE(incentives,0)),0) FROM spark_entries WHERE week_start >= ? OR week_end >= ?", (yr_s, yr_s)).fetchone()[0]
                        hw_open = conn.execute("SELECT COUNT(*) FROM assignments WHERE COALESCE(status,'todo') NOT IN ('done','completed','submitted','graded')").fetchone()[0]
                        home_tel = {
                            "reminders_open": int(rem_open or 0),
                            "reminders_overdue": int(rem_overdue or 0),
                            "bills_7d_count": int((bills_row[0] if bills_row else 0) or 0),
                            "bills_7d_total": round(float((bills_row[1] if bills_row else 0) or 0), 2),
                            "goals_count": int((goals_row[0] if goals_row else 0) or 0),
                            "goals_current": round(float((goals_row[1] if goals_row else 0) or 0), 2),
                            "goals_target": round(float((goals_row[2] if goals_row else 0) or 0), 2),
                            "credit_score": int(cred_row["score"]) if cred_row and cred_row["score"] is not None else None,
                            "credit_bureau": str(cred_row["bureau"] or "") if cred_row else "",
                            "routines_total": int(rt_tot or 0),
                            "routines_done": int(rt_done or 0),
                            "shopping_open": int(shop_open or 0),
                            "run_week_mi": round(float(run_wk or 0), 2),
                            "run_month_mi": round(float(run_mo or 0), 2),
                            "dg_rounds": int(dg_tot or 0),
                            "meds_total": int(med_tot or 0),
                            "meds_done": int(med_done or 0),
                            "wellness_steps": int(well_row["steps"]) if well_row and well_row["steps"] is not None else None,
                            "wellness_sleep": round(float(well_row["sleep_hours"]), 1) if well_row and well_row["sleep_hours"] is not None else None,
                            "wellness_date": str(well_row["date"] or "") if well_row else "",
                            "spark_ytd": round(float(spk_ytd or 0), 2),
                            "homework_open": int(hw_open or 0),
                        }
                    except Exception:
                        home_tel = {}
                    self._send_json(
                        {
                            "app_version": APP_VERSION,
                            "schema_version": SCHEMA_VERSION,
                            "account_types": ACCOUNT_TYPES,
                            "categories": cat_names,
                            "category_objects": cat_rows,
                            "settings": s_cur,
                            "has_sample_data": has_sample_data(),
                            "checkin_needs_attention": (not ci_done) and (not ci_muted),
                            "checkin_completed_today": ci_done,
                            "checkin_blink_overridden": ci_muted,
                            "tax_season_flash": tax_flash,
                            "lockdown_active": ld_st["active"],
                            "email_telemetry": email_tel,
                            "joint_members": joint_members_meta,
                            "joint_scopes_map": joint_scopes_meta,
                            "home_telemetry": home_tel,
                        }
                    )
                    return

                if path == "/api/categories/packs":
                    self._send_json({"packs": list_category_packs()})
                    return

                if path == "/api/401k":
                    self._send_json(compute_401k(conn))
                    return

                if path == "/api/export/401k.csv":
                    rows = conn.execute("SELECT date, employee_pretax, employee_roth, employer_match, employer_profit_share, fees, notes FROM four01k_contributions ORDER BY date DESC").fetchall()
                    buf = io.StringIO()
                    w = csv.writer(buf)
                    w.writerow(["Date", "Employee Pre-Tax", "Employee Roth", "Employer Match", "Employer Profit Share", "Fees", "Notes"])
                    for r in rows:
                        w.writerow([r["date"], r["employee_pretax"], r["employee_roth"], r["employer_match"], r["employer_profit_share"], r["fees"], r["notes"]])
                    data = buf.getvalue().encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/csv; charset=utf-8")
                    self.send_header("Content-Disposition", 'attachment; filename="lifeledger-401k-contributions.csv"')
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

                if path == "/api/categories":
                    d30 = (dt.date.today() - dt.timedelta(days=30)).isoformat()
                    cats = [dict(r) for r in conn.execute("SELECT * FROM categories ORDER BY cat_group ASC, name ASC").fetchall()]
                    tx_stats = {
                        r["category"]: {"count": r["cnt"], "spend_30d": round(float(r["s30"] or 0), 2)}
                        for r in conn.execute(
                            """SELECT category, COUNT(*) AS cnt,
                            SUM(CASE WHEN date >= ? THEN amount ELSE 0 END) AS s30
                            FROM transactions GROUP BY category""",
                            (d30,),
                        ).fetchall()
                    }
                    rule_counts = {
                        r["category"]: r["cnt"]
                        for r in conn.execute("SELECT category, COUNT(*) AS cnt FROM category_rules GROUP BY category").fetchall()
                    }
                    bud_map = {
                        r["category"]: float(r["weekly_limit"] or 0)
                        for r in conn.execute("SELECT category, weekly_limit FROM budgets").fetchall()
                    }
                    for c in cats:
                        ts = tx_stats.get(c["name"], {"count": 0, "spend_30d": 0.0})
                        c["tx_count"] = ts["count"]
                        c["spend_30d"] = ts["spend_30d"]
                        c["rule_count"] = rule_counts.get(c["name"], 0)
                        if c["name"] in bud_map:
                            c["weekly_budget"] = bud_map[c["name"]]
                    self._send_json({"categories": cats})
                    return

                if path == "/api/dashboard":
                    rng = qs.get("range", "3M")
                    self._send_json(compute_dashboard(conn, rng))
                    return

                if path == "/api/complete-overview":
                    rng = qs.get("range", "3M")
                    co = compute_complete_overview(conn, rng)
                    et = email_get_ram_telemetry()
                    et["account_count"] = int(conn.execute("SELECT COUNT(*) FROM email_accounts WHERE is_enabled = 1").fetchone()[0])
                    co["email_telemetry"] = et
                    co["routines_summary"] = compute_routines_summary(conn)
                    self._send_json(co)
                    return

                if path == "/api/metrics":
                    rng = qs.get("range", "3M")
                    self._send_json(compute_metrics(conn, rng))
                    return

                if path == "/api/accounts/history-all":
                    rows = conn.execute(
                        """SELECT a.id, a.name, a.type, a.balance, a.original_amount,
                                  a.loan_subsidy_type, a.payment_start_date, a.is_deferred,
                                  (SELECT COUNT(*) FROM balance_snapshots bs WHERE bs.account_id = a.id) AS snap_count,
                                  (SELECT MIN(bs.date) FROM balance_snapshots bs WHERE bs.account_id = a.id) AS first_date,
                                  (SELECT MAX(bs.date) FROM balance_snapshots bs WHERE bs.account_id = a.id) AS last_date
                           FROM accounts a
                           WHERE a.is_active = 1
                           ORDER BY CASE WHEN a.type IN ('student_loan','car_loan','loan') THEN 0 ELSE 1 END, a.name ASC"""
                    ).fetchall()
                    self._send_json({"accounts": [dict(r) for r in rows]})
                    return

                m_acc_hist = re.fullmatch(r"/api/accounts/(\d+)/history", path)
                if m_acc_hist:
                    aid = int(m_acc_hist.group(1))
                    from backend.analytics import build_account_history_series
                    res = build_account_history_series(conn, aid)
                    if not res.get("account"):
                        self._send_error("Account not found", 404)
                        return
                    self._send_json(res)
                    return

                if path == "/api/accounts":
                    res = fetch_accounts_summary(conn)
                    # Attach local-only Teller Bank Sync badge metadata (never synced/backed up)
                    try:
                        t_rows = conn.execute(
                            """SELECT ta.local_account_id, ta.sync_enabled, ta.last_synced_at, ta.last_four,
                                      te.institution_name, te.status
                               FROM teller_accounts ta
                               JOIN teller_enrollments te ON ta.enrollment_id = te.id
                               WHERE ta.local_account_id IS NOT NULL"""
                        ).fetchall()
                        t_map = {int(r["local_account_id"]): dict(r) for r in t_rows}
                        for a in res.get("accounts") or []:
                            tm = t_map.get(int(a["id"]))
                            if tm:
                                a["teller_synced"] = {
                                    "bank_name": tm["institution_name"],
                                    "sync_enabled": bool(tm["sync_enabled"]),
                                    "last_synced_at": tm["last_synced_at"] or "",
                                    "status": tm["status"] or "active",
                                    "last_four": tm["last_four"] or "",
                                }
                        res["teller_connected_count"] = int(conn.execute("SELECT COUNT(*) FROM teller_enrollments").fetchone()[0])
                    except Exception:
                        res["teller_connected_count"] = 0
                    self._send_json(res)
                    return

                if path == "/api/transactions":
                    where = []
                    params: list[Any] = []
                    if qs.get("search"):
                        q = f"%{qs['search'].strip()}%"
                        where.append("(t.description LIKE ? OR t.merchant LIKE ? OR t.category LIKE ? OR t.notes LIKE ?)")
                        params.extend([q, q, q, q])
                    if qs.get("account_id"):
                        where.append("t.account_id = ?")
                        params.append(int(qs["account_id"]))
                    if qs.get("category"):
                        where.append("t.category = ?")
                        params.append(qs["category"])
                    if qs.get("type"):
                        where.append("t.type = ?")
                        params.append(qs["type"])
                    if qs.get("source"):
                        where.append("t.source = ?")
                        params.append(qs["source"])
                    if qs.get("date_from"):
                        where.append("t.date >= ?")
                        params.append(qs["date_from"])
                    if qs.get("date_to"):
                        where.append("t.date <= ?")
                        params.append(qs["date_to"])
                    if qs.get("status"):
                        st_q = qs["status"].strip().lower()
                        if st_q == "transfers":
                            where.append("COALESCE(t.is_transfer, 0) = 1")
                        elif st_q == "non_transfers":
                            where.append("COALESCE(t.is_transfer, 0) = 0")
                        elif st_q in ("pending", "posted", "cleared"):
                            where.append("LOWER(COALESCE(t.status, 'cleared')) = ?")
                            params.append(st_q)
                    if qs.get("deductible") == "true":
                        where.append("t.is_tax_deductible = 1")

                    sql_where = f"WHERE {' AND '.join(where)}" if where else ""
                    limit = min(500, max(10, int(qs.get("limit", "200"))))
                    rows = [
                        dict(r)
                        for r in conn.execute(
                            f"""SELECT t.*, a.name AS account_name, a.type AS account_type,
                                       la.name AS linked_account_name, lt.date AS linked_date,
                                       lt.description AS linked_description
                            FROM transactions t
                            LEFT JOIN accounts a ON t.account_id = a.id
                            LEFT JOIN transactions lt ON t.linked_transaction_id = lt.id
                            LEFT JOIN accounts la ON lt.account_id = la.id
                            {sql_where}
                            ORDER BY t.date DESC, t.id DESC
                            LIMIT ?""",
                            (*params, limit),
                        ).fetchall()
                    ]
                    totals_row = conn.execute(
                        f"""SELECT
                            COUNT(*) AS cnt,
                            COALESCE(SUM(CASE WHEN COALESCE(t.is_transfer, 0) = 0 AND t.type IN ('income','deposit','refund') THEN t.amount ELSE 0 END), 0) AS inflow,
                            COALESCE(SUM(CASE WHEN COALESCE(t.is_transfer, 0) = 0 AND t.type IN ('expense','payment') THEN t.amount ELSE 0 END), 0) AS outflow,
                            COALESCE(SUM(CASE WHEN COALESCE(t.is_transfer, 0) = 1 THEN 1 ELSE 0 END), 0) AS transfer_cnt
                        FROM transactions t {sql_where}""",
                        tuple(params),
                    ).fetchone()
                    self._send_json(
                        {
                            "transactions": rows,
                            "count": totals_row["cnt"],
                            "inflow": round(_to_float(totals_row["inflow"]), 2),
                            "outflow": round(_to_float(totals_row["outflow"]), 2),
                            "net": round(_to_float(totals_row["inflow"]) - _to_float(totals_row["outflow"]), 2),
                            "transfer_count": int(totals_row["transfer_cnt"] or 0),
                        }
                    )
                    return

                if path == "/api/export/transactions.csv":
                    rows = conn.execute(
                        """SELECT t.date, a.name AS account, t.description, t.merchant, t.category,
                                  t.type, t.amount, t.status, t.source, t.is_tax_deductible, t.notes
                        FROM transactions t LEFT JOIN accounts a ON t.account_id = a.id
                        ORDER BY t.date DESC, t.id DESC"""
                    ).fetchall()
                    buf = io.StringIO()
                    w = csv.writer(buf)
                    w.writerow(["date", "account", "description", "merchant", "category", "type", "amount", "status", "source", "tax_deductible", "notes"])
                    for r in rows:
                        w.writerow(list(r))
                    data = buf.getvalue().encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/csv; charset=utf-8")
                    self.send_header("Content-Disposition", 'attachment; filename="lifeledger-transactions.csv"')
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

                if path == "/api/export/backup.json":
                    backup = export_full_backup()
                    data = json.dumps(backup, indent=2).encode("utf-8")
                    fname = f"lifeledger-backup-{dt.date.today().isoformat()}.json"
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(data)
                    return

                if path == "/api/spark":
                    yr = _to_int(qs.get("year"))
                    self._send_json(compute_spark_analytics(conn, yr))
                    return

                if path == "/api/gig/presets":
                    from .gig_platforms import GIG_PLATFORM_CATALOG, GIG_PRESET_PACKS, load_gig_platforms
                    st = get_settings()
                    self._send_json({
                        "catalog": GIG_PLATFORM_CATALOG,
                        "presets": GIG_PRESET_PACKS,
                        "active_preset": st.get("gig_active_preset") or "spark_only",
                        "platforms": load_gig_platforms(st),
                    })
                    return

                if path == "/api/jobs":
                    yr = _to_int(qs.get("year"))
                    data = compute_paystub_analytics(conn, yr)
                    self._send_json({"jobs": data["jobs"]})
                    return

                if path == "/api/paystubs":
                    yr = _to_int(qs.get("year"))
                    jid = _to_int(qs.get("job_id"))
                    self._send_json(compute_paystub_analytics(conn, yr, job_id=jid))
                    return

                if path == "/api/goals":
                    self._send_json(compute_goals(conn))
                    return

                if path == "/api/budget-plan":
                    yr_raw = qs.get("year")
                    mo_raw = qs.get("month")
                    yr = _to_int(yr_raw) if yr_raw and str(yr_raw).isdigit() else None
                    if mo_raw in (None, "", "year", "all", "total"):
                        mo = None
                    elif str(mo_raw).isdigit():
                        mo = max(1, min(12, int(mo_raw)))
                    else:
                        mo = dt.date.today().month
                    self._send_json(compute_budget_dashboard(conn, year=yr, month=mo))
                    return

                if path == "/api/trends/data":
                    # Slim, read-only slice of the tables the Trends page charts (no descriptions, notes or account details).
                    def _rows(sql):
                        try:
                            return [dict(r) for r in conn.execute(sql).fetchall()]
                        except Exception:
                            return []
                    self._send_json({
                        "transactions": _rows("SELECT date, amount, type, is_transfer FROM transactions"),
                        "wellness_daily": _rows("SELECT date, weight_lbs, sleep_hours, water_oz, steps, energy, mood FROM wellness_daily"),
                        "wellness_workouts": _rows("SELECT date, duration_mins, effort FROM wellness_workouts"),
                        "runs": _rows("SELECT date, distance_mi FROM runs"),
                        "school_study_sessions": _rows("SELECT date, minutes FROM school_study_sessions"),
                        "dg_rounds": _rows("SELECT r.date AS date, s.total_score - r.course_par AS vs_par FROM disc_golf_rounds r JOIN disc_golf_scores s ON s.round_id = r.id WHERE s.is_me = 1 AND r.exclude_from_stats = 0"),
                        "grades": _rows("SELECT date, score, out_of FROM school_grades WHERE score IS NOT NULL AND out_of > 0 AND date != ''"),
                        "net_worth": _trends_net_worth(conn),
                    })
                    return

                if path == "/api/school/study":
                    self._send_json({
                        "sessions": [dict(r) for r in conn.execute("SELECT * FROM school_study_sessions ORDER BY date DESC, id DESC LIMIT 2000").fetchall()],
                        "labs": [dict(r) for r in conn.execute("SELECT * FROM school_lab_logs ORDER BY date DESC, id DESC LIMIT 500").fetchall()],
                    })
                    return

                if path == "/api/school/degree":
                    self._send_json({
                        "requirements": [dict(r) for r in conn.execute("SELECT * FROM school_requirements ORDER BY sort_order, id").fetchall()],
                        "courses": [dict(r) for r in conn.execute("SELECT * FROM school_req_courses ORDER BY requirement_id, id").fetchall()],
                    })
                    return

                if path == "/api/school/grades":
                    self._send_json({
                        "categories": [dict(r) for r in conn.execute("SELECT * FROM school_grade_categories ORDER BY course_id, id").fetchall()],
                        "grades": [dict(r) for r in conn.execute("SELECT * FROM school_grades ORDER BY course_id, date, id").fetchall()],
                    })
                    return

                if path == "/api/school":
                    res = compute_school(conn)
                    res["semester_notify"] = compute_semester_notify_status(conn, get_settings(conn))
                    self._send_json(res)
                    return

                if path == "/api/school/semester-notify-status":
                    self._send_json(compute_semester_notify_status(conn, get_settings(conn)))
                    return

                if path == "/api/notes":
                    self._send_json(
                        compute_notes(
                            conn,
                            folder_id=qs.get("folder_id"),
                            account_id=qs.get("account_id"),
                            search=qs.get("search"),
                        )
                    )
                    return

                if path == "/api/vehicles":
                    self._send_json(compute_vehicles(conn))
                    return

                if path == "/api/schedule":
                    self._send_json(compute_schedule(conn))
                    return

                if path == "/api/assignments":
                    self._send_json(
                        compute_assignments(
                            conn,
                            sort_by=qs.get("sort", "due_date"),
                            status_filter=qs.get("status", "active"),
                            course_filter=qs.get("course", ""),
                            priority_filter=qs.get("priority", ""),
                            search=qs.get("search", ""),
                        )
                    )
                    return

                if path == "/api/shifts":
                    self._send_json(compute_work_schedule(conn, job_id=_to_int(qs.get("job_id"))))
                    return

                if path == "/api/time-off":
                    rows = [dict(r) for r in conn.execute("SELECT * FROM work_time_off ORDER BY start_date DESC, id DESC").fetchall()]
                    self._send_json({"time_off": rows})
                    return

                if path == "/api/icons":
                    ic_dir = DATA_DIR / "custom_icons"
                    icons = []
                    if ic_dir.is_dir():
                        for fp in sorted(ic_dir.iterdir()):
                            if fp.is_file() and fp.suffix.lower() in (".png", ".svg", ".webp", ".jpg", ".jpeg"):
                                icons.append({
                                    "filename": fp.name,
                                    "url": f"/api/icons/{fp.name}",
                                    "size_kb": round(fp.stat().st_size / 1024.0, 1),
                                    "ext": fp.suffix.lower().lstrip("."),
                                })
                    self._send_json({"icons": icons, "dir": str(ic_dir)})
                    return

                m_ic = re.fullmatch(r"/api/icons/([a-zA-Z0-9._-]+\.(?:png|svg|webp|jpg|jpeg))", path, re.IGNORECASE)
                if m_ic:
                    fp = (DATA_DIR / "custom_icons" / m_ic.group(1)).resolve()
                    ic_root = (DATA_DIR / "custom_icons").resolve()
                    if not fp.is_relative_to(ic_root) or not fp.is_file():
                        self._send_error("Icon not found", 404)
                        return
                    mime_map = {".png": "image/png", ".svg": "image/svg+xml", ".webp": "image/webp", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}
                    raw = fp.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", mime_map.get(fp.suffix.lower(), "application/octet-stream"))
                    self.send_header("X-Content-Type-Options", "nosniff")
                    if fp.suffix.lower() == ".svg":
                        self.send_header("Content-Security-Policy", "sandbox; default-src 'none'")
                    self.send_header("Content-Length", str(len(raw)))
                    self.send_header("Cache-Control", "public, max-age=3600")
                    self.end_headers()
                    self.wfile.write(raw)
                    return

                if path == "/api/calendar":
                    self._send_json(compute_calendar(conn, year=_to_int(qs.get("year")), month=_to_int(qs.get("month"))))
                    return

                if path == "/api/planner":
                    self._send_json(
                        compute_planner(
                            conn,
                            target_date_str=qs.get("date") or None,
                            view_mode=(qs.get("view") or "week").lower(),
                        )
                    )
                    return

                if path == "/api/medications":
                    self._send_json(compute_medications(conn, target_date_str=qs.get("date") or None))
                    return

                if path == "/api/dev/plans":
                    from .dev_plans import GITHUB_REPOS, QUICK_LINK_PRESETS, list_plans
                    self._send_json({"plans": list_plans(conn), "repos": GITHUB_REPOS, "presets": QUICK_LINK_PRESETS})
                    return

                if path == "/api/detectors/automations/preview":
                    kind = str(qs.get("kind") or "duplicates").lower()
                    if kind == "bills":
                        from .bill_alert_automation import preview_bills
                        self._send_json(preview_bills(conn))
                    elif kind == "alerts":
                        from .bill_alert_automation import preview_alerts
                        self._send_json(preview_alerts(conn))
                    else:
                        from .dup_automation import preview_duplicate_automation
                        self._send_json(preview_duplicate_automation(conn))
                    return

                if path == "/api/detectors/automations/runs":
                    from .dup_automation import list_runs
                    self._send_json({"runs": list_runs(conn)})
                    return

                if path == "/api/detectors/merges":
                    from .smart_detectors import list_merges
                    self._send_json({"merges": list_merges(conn)})
                    return

                if path == "/api/detectors":
                    from .smart_detectors import run_all_detectors
                    inc_dis = str(qs.get("include_dismissed") or "").lower() in ("1", "true", "yes")
                    self._send_json(run_all_detectors(conn, include_dismissed=inc_dis))
                    return

                if path == "/api/financial-plans":
                    from .financial_plans import list_plans_bundle
                    self._send_json(list_plans_bundle(conn))
                    return

                if path == "/api/workout-plans":
                    from .workout_plans import list_workout_plans
                    self._send_json(list_workout_plans(conn))
                    return

                if path == "/api/cabinet":
                    from .file_cabinet import get_cabinet_bundle
                    self._send_json(get_cabinet_bundle(conn))
                    return

                m_cab_blob = re.fullmatch(r"/api/cabinet/items/(\d+)/blob", path)
                if m_cab_blob:
                    from .file_cabinet import get_item_blob
                    try:
                        self._send_json(get_item_blob(conn, int(m_cab_blob.group(1))))
                    except ValueError as exc:
                        self._send_error(str(exc), 404)
                    return

                if path == "/api/dev/github-issues":
                    from .dev_plans import fetch_github_issues
                    st_m = get_settings(conn)
                    tok = str(st_m.get("dev_github_token") or "").strip()
                    rk = str(qs.get("repo") or "all").strip().lower()
                    st_f = str(qs.get("state") or "open").strip().lower()
                    self._send_json(fetch_github_issues(repo_key=rk, github_token=tok, state=st_f))
                    return

                if path == "/api/wrapped":
                    from .wrapped_engine import compute_year_wrapped
                    yr_raw = str(qs.get("year") or "").strip()
                    yr_val = int(yr_raw) if yr_raw.isdigit() else None
                    self._send_json(compute_year_wrapped(conn, year=yr_val))
                    return

                if path == "/api/cycle":
                    from .cycle_engine import compute_cycle_summary
                    self._send_json(compute_cycle_summary(conn))
                    return

                if path == "/api/diet":
                    from .diet_tracker import compute_diet_summary
                    self._send_json(compute_diet_summary(conn, target_date=qs.get("date") or None))
                    return

                m_mhist = re.fullmatch(r"/api/medications/(\d+)/history", path)
                if m_mhist:
                    mid = int(m_mhist.group(1))
                    mrow = conn.execute("SELECT * FROM medications WHERE id = ?", (mid,)).fetchone()
                    if not mrow:
                        self._send_error("Medication not found", 404)
                        return
                    changes = [dict(r) for r in conn.execute("SELECT * FROM medication_dose_changes WHERE med_id = ? ORDER BY change_date DESC, id DESC", (mid,)).fetchall()]
                    logs = [dict(r) for r in conn.execute("SELECT * FROM medication_logs WHERE med_id = ? ORDER BY log_date DESC, log_time DESC, id DESC LIMIT 120", (mid,)).fetchall()]
                    self._send_json({"ok": True, "medication": dict(mrow), "changes": changes, "logs": logs})
                    return

                if path == "/api/medication-plans":
                    data = compute_medications(conn, target_date_str=qs.get("date") or None)
                    self._send_json({"plans": data.get("plans", []), "today": data.get("today")})
                    return

                if path.startswith("/api/ai/"):
                    st_ai = get_settings(conn)
                    if not _ai_enabled(st_ai):
                        self._send_json(
                            {"ok": False, "disabled": True, "error": "The AI Assistant is turned off. Turn it on in Settings → App & System → AI Assistant."},
                            status=403,
                        )
                        return
                    from . import ai_integration as ai_mod
                    ai_mod.ensure_ai_tables(conn)
                    if path == "/api/ai/bootstrap":
                        self._send_json(ai_mod.get_bootstrap_bundle(conn))
                        return
                    if path == "/api/ai/hardware":
                        self._send_json({"ok": True, **ai_mod.detect_hardware()})
                        return
                    if path == "/api/ai/runtime-status":
                        self._send_json(ai_mod.get_runtime_status(st_ai))
                        return
                    if path == "/api/ai/detect":
                        self._send_json({"ok": True, "servers": ai_mod.detect_local_servers()})
                        return
                    if path == "/api/ai/models":
                        try:
                            self._send_json(ai_mod.list_provider_models(st_ai, str(qs.get("provider") or "").strip() or None))
                        except ValueError as exc:
                            self._send_error(str(exc), 400)
                        return
                    if path == "/api/ai/ollama/status":
                        u_ovr = str(qs.get("url") or st_ai.get("ai_ollama_url") or "http://127.0.0.1:11434").strip()
                        try:
                            self._send_json({"ok": True, **ai_mod.get_ollama_status(u_ovr)})
                        except ValueError as exc:
                            self._send_error(str(exc), 400)
                        return
                    if path == "/api/ai/conversations":
                        rows = [dict(r) for r in conn.execute("SELECT * FROM ai_conversations ORDER BY updated_at DESC, id DESC LIMIT 40").fetchall()]
                        self._send_json({"ok": True, "conversations": rows})
                        return
                    m_ai_conv = re.fullmatch(r"/api/ai/conversations/(\d+)", path)
                    if m_ai_conv:
                        cid = int(m_ai_conv.group(1))
                        c_row = conn.execute("SELECT * FROM ai_conversations WHERE id = ?", (cid,)).fetchone()
                        if not c_row:
                            self._send_error("Conversation not found.", 404)
                            return
                        msgs = []
                        for r in conn.execute("SELECT * FROM ai_messages WHERE conversation_id = ? ORDER BY id ASC", (cid,)).fetchall():
                            md = dict(r)
                            try:
                                md["context_manifest"] = json.loads(md.pop("context_manifest_json", "{}") or "{}")
                            except Exception:
                                md["context_manifest"] = {}
                            try:
                                md["telemetry"] = json.loads(md.pop("telemetry_json", "{}") or "{}")
                            except Exception:
                                md["telemetry"] = {}
                            try:
                                md["tool_trace"] = json.loads(md.pop("tool_trace_json", "[]") or "[]")
                            except Exception:
                                md["tool_trace"] = []
                            msgs.append(md)
                        acts = []
                        for r in conn.execute(
                            """SELECT a.*,
                                      (SELECT l.id FROM ai_action_log l WHERE l.pending_action_id = a.id ORDER BY l.id DESC LIMIT 1) AS log_id,
                                      (SELECT l.status FROM ai_action_log l WHERE l.pending_action_id = a.id ORDER BY l.id DESC LIMIT 1) AS log_status,
                                      (SELECT l.committed_by FROM ai_action_log l WHERE l.pending_action_id = a.id ORDER BY l.id DESC LIMIT 1) AS committed_by
                               FROM ai_pending_actions a WHERE a.conversation_id = ? ORDER BY a.id ASC""",
                            (cid,),
                        ).fetchall():
                            acts.append(dict(r))
                        self._send_json({"ok": True, "conversation": dict(c_row), "messages": msgs, "actions": acts})
                        return
                    if path == "/api/ai/automations":
                        rows = [dict(r) for r in conn.execute("SELECT * FROM ai_automations ORDER BY id DESC").fetchall()]
                        self._send_json({"ok": True, "automations": rows})
                        return
                    if path == "/api/ai/actions":
                        pend = [dict(r) for r in conn.execute("SELECT * FROM ai_pending_actions WHERE status = 'pending' ORDER BY id DESC LIMIT 100").fetchall()]
                        logs = [dict(r) for r in conn.execute("SELECT * FROM ai_action_log ORDER BY id DESC LIMIT 80").fetchall()]
                        self._send_json({"ok": True, "pending_actions": pend, "action_log": logs})
                        return
                    self._send_error("Unknown AI endpoint.", 404)
                    return

                if path == "/api/backups":
                    self._send_json(list_backups())
                    return

                m_bdl = re.fullmatch(r"/api/backups/download/([a-zA-Z0-9._-]+\.json)", path)
                if m_bdl:
                    try:
                        fpath = resolve_backup_file(m_bdl.group(1))
                        data = fpath.read_bytes()
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json; charset=utf-8")
                        self.send_header("Content-Disposition", f'attachment; filename="{fpath.name}"')
                        self.send_header("Content-Length", str(len(data)))
                        self.send_header("Cache-Control", "no-store")
                        self.end_headers()
                        self.wfile.write(data)
                    except Exception as exc:
                        self._send_error(str(exc), 404)
                    return

                if path == "/api/tax-center":
                    yr = _to_int(qs.get("year"))
                    self._send_json(compute_tax_center(conn, yr))
                    return

                if path == "/api/setup/status":
                    # Setup Hub: read-only, live status per setup item (see backend/setup_status.py)
                    from .setup_status import compute_setup_status
                    self._send_json(compute_setup_status(conn))
                    return

                if path == "/api/lockdown/status":
                    self._send_json(get_lockdown_status())
                    return

                if path == "/api/locks":
                    t_filter = (qs.get("table", [""])[0] or "").strip()
                    q_filter = (qs.get("q", [""])[0] or "").strip()
                    self._send_json({
                        "locks": list_locks(conn, table_name=t_filter, search=q_filter),
                        "settings": get_protection_settings(conn),
                        "tables": PROTECTABLE_TABLES,
                    })
                    return

                if path == "/api/joint":
                    self._send_json(compute_joint_summary(conn))
                    return

                if path == "/api/joint/records":
                    tname = (parse_qs(parsed.query).get("table") or [""])[0].strip()
                    try:
                        self._send_json({"table": tname, "records": joint_list_records(conn, tname)})
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/email/cache":
                    st_cfg = get_settings(conn)
                    enabled = str(st_cfg.get("mail_local_store") or "false").lower() == "true"
                    cnt_row = conn.execute("SELECT COUNT(*), COALESCE(SUM(length(COALESCE(body_text,'')) + length(COALESCE(body_html,'')) + length(COALESCE(subject,''))), 0) FROM mail_cache").fetchone()
                    self._send_json({
                        "enabled": enabled,
                        "message_count": int(cnt_row[0] or 0),
                        "approx_bytes": int(cnt_row[1] or 0),
                    })
                    return

                if path == "/api/email/cache/message":
                    acc_f = _to_int(qs.get("account_id", [""])[0])
                    fld_f = str(qs.get("folder", ["INBOX"])[0] or "INBOX")
                    uid_f = str(qs.get("uid", [""])[0] or "")
                    row = conn.execute(
                        "SELECT * FROM mail_cache WHERE account_id = ? AND folder = ? AND uid = ? LIMIT 1",
                        (acc_f, fld_f, uid_f),
                    ).fetchone()
                    if not row:
                        self._send_json({"found": False})
                        return
                    self._send_json({"found": True, "message": dict(row)})
                    return

                if path == "/api/email/cache/messages":
                    acc_f = _to_int(qs.get("account_id", [""])[0])
                    fld_f = (qs.get("folder", [""])[0] or "").strip()
                    q_f = (qs.get("q", [""])[0] or "").strip().lower()
                    sql = "SELECT id, account_id, folder, uid, message_id, subject, from_addr, to_addr, date_iso, snippet, is_seen, is_flagged, has_attachments, cached_at FROM mail_cache"
                    params: list[Any] = []
                    wh = []
                    if acc_f:
                        wh.append("account_id = ?")
                        params.append(acc_f)
                    if fld_f:
                        wh.append("folder = ?")
                        params.append(fld_f)
                    if q_f:
                        wh.append("(lower(subject) LIKE ? OR lower(from_addr) LIKE ? OR lower(snippet) LIKE ?)")
                        like = f"%{q_f}%"
                        params.extend([like, like, like])
                    if wh:
                        sql += " WHERE " + " AND ".join(wh)
                    sql += " ORDER BY date_iso DESC, id DESC LIMIT 150"
                    self._send_json({"messages": [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]})
                    return

                if path == "/api/locks/settings":
                    self._send_json({
                        "settings": get_protection_settings(conn),
                        "tables": PROTECTABLE_TABLES,
                    })
                    return

                if path == "/api/lockdown/export":
                    scopes_raw = qs.get("scopes") or ""
                    try:
                        self._send_json(export_scopes_plaintext(scopes_raw.split(",") if scopes_raw else []))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/lockdown/blob":
                    try:
                        self._send_json(read_lockdown_blob())
                    except Exception as exc:
                        self._send_error(str(exc), 404)
                    return

                if path == "/api/notifications/status":
                    self._send_json({
                        "capabilities": get_notification_capabilities(),
                        "autostart": get_autostart_status(),
                        "kde_widget": get_kde_widget_status(),
                        "rainmeter": get_rainmeter_status(),
                        "recent": get_recent_notifications(),
                    })
                    return

                if path == "/api/search":
                    q = str(qs.get("q") or "").strip()
                    try:
                        s_limit = int(qs.get("limit") or 50)
                        s_offset = int(qs.get("offset") or 0)
                    except (TypeError, ValueError):
                        s_limit, s_offset = 50, 0
                    self._send_json(search_everything(conn, q, settings=get_settings(conn), cat=str(qs.get("cat") or "").strip(), limit=s_limit, offset=s_offset))
                    return

                if path == "/api/app-icon/library":
                    self._send_json(get_icon_library(get_settings(conn)))
                    return

                if path in ("/api/app-icon/active.svg", "/api/app-icon/active.png"):
                    is_svg = path.endswith(".svg")
                    paths = get_active_icon_paths()
                    target = paths["svg"] if is_svg else paths["png"]
                    if not target.is_file():
                        target = PROJECT_ROOT / "electron" / ("icon.svg" if is_svg else "icon.png")
                    if not target.is_file():
                        self._send_error("Icon not found", 404)
                        return
                    data = target.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "image/svg+xml" if is_svg else "image/png")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    if is_svg:
                        self.send_header("Content-Security-Policy", "sandbox; default-src 'none'")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

                if path == "/api/bug-reports":
                    self._send_json({"reports": list_local_bug_reports(conn)})
                    return

                if path == "/api/widget/summary":
                    self._send_json(compute_widget_summary(conn))
                    return

                if path == "/api/system/widgets":
                    self._send_json({
                        "kde_widget": get_kde_widget_status(),
                        "rainmeter": get_rainmeter_status(),
                        "config": get_widget_config(conn),
                        "catalog": WIDGET_FIELD_CATALOG,
                        "presets": WIDGET_PRESETS,
                        "summary": compute_widget_summary(conn),
                    })
                    return

                if path == "/api/system/desktop-setup":
                    self._send_json({"shell": get_desktop_shell_status()})
                    return

                if path == "/api/system/kde-widget":
                    self._send_json(get_kde_widget_status())
                    return

                if path == "/api/system/rainmeter-widget":
                    self._send_json(get_rainmeter_status())
                    return

                if path == "/api/system/rainmeter-widget/download":
                    data = build_rainmeter_zip_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/zip")
                    self.send_header("Content-Disposition", 'attachment; filename="LifeLedger-Rainmeter-Skins.zip"')
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

                if path == "/api/updates/git-status":
                    do_fetch = (qs.get("fetch") or "").lower() in ("1", "true", "yes")
                    self._send_json(get_git_status(fetch=do_fetch))
                    return

                if path == "/api/system/dependencies":
                    self._send_json(get_dependency_status())
                    return

                m_dscr = re.fullmatch(r"/api/system/dependencies/script/(install-app\.sh|install-app\.bat|requirements\.txt)", path)
                if m_dscr:
                    fname = m_dscr.group(1)
                    root_dir = Path(__file__).resolve().parent.parent
                    fpath = (root_dir / fname) if fname == "requirements.txt" else (root_dir / "scripts" / fname)
                    if not fpath.is_file():
                        self._send_error("Installer script not found.", 404)
                        return
                    data = fpath.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(data)
                    return

                if path == "/api/calendar/feeds":
                    rows = [dict(r) for r in conn.execute("SELECT * FROM calendar_feeds ORDER BY name ASC").fetchall()]
                    self._send_json({"feeds": rows})
                    return

                if path == "/api/reminders":
                    self._send_json(compute_reminders(conn))
                    return

                if path == "/api/vault/status":
                    cfg = conn.execute("SELECT * FROM vault_config WHERE id=1").fetchone()
                    safe_cnt = int(conn.execute("SELECT COUNT(*) FROM vault_items WHERE vault_scope='safe'").fetchone()[0])
                    pw_cnt = int(conn.execute("SELECT COUNT(*) FROM vault_items WHERE vault_scope='password'").fetchone()[0])
                    f_row = conn.execute("SELECT COUNT(*), COALESCE(SUM(size_bytes), 0) FROM vault_files").fetchone()
                    self._send_json({
                        "initialized": cfg is not None,
                        "config": dict(cfg) if cfg else None,
                        "safe_count": safe_cnt,
                        "password_count": pw_cnt,
                        "file_count": int(f_row[0] or 0),
                        "total_file_bytes": int(f_row[1] or 0),
                    })
                    return

                if path == "/api/vault/items":
                    scope = (qs.get("scope") or "all").strip().lower()
                    sql = """
                        SELECT vi.id, vi.vault_scope, vi.item_kind, vi.iv, vi.ciphertext,
                               vi.has_file, vi.file_size_enc, vi.created_at, vi.updated_at,
                               (SELECT vf.id FROM vault_files vf WHERE vf.item_id = vi.id ORDER BY vf.id DESC LIMIT 1) AS file_id,
                               (SELECT vf.size_bytes FROM vault_files vf WHERE vf.item_id = vi.id ORDER BY vf.id DESC LIMIT 1) AS file_size_bytes
                        FROM vault_items vi
                    """
                    params: tuple[Any, ...] = ()
                    if scope in ("safe", "password"):
                        sql += " WHERE vi.vault_scope = ?"
                        params = (scope,)
                    sql += " ORDER BY vi.updated_at DESC, vi.id DESC"
                    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
                    self._send_json({"items": rows})
                    return

                m_vf = re.fullmatch(r"/api/vault/files/(\d+)", path)
                if m_vf:
                    fid = int(m_vf.group(1))
                    row = conn.execute("SELECT id, item_id, iv, data_ct, size_bytes, created_at FROM vault_files WHERE id=?", (fid,)).fetchone()
                    if not row:
                        self._send_error("Encrypted file not found", 404)
                        return
                    self._send_json(dict(row))
                    return

                if path == "/api/vault/export-encrypted":
                    cfg = conn.execute("SELECT * FROM vault_config WHERE id=1").fetchone()
                    items = [dict(r) for r in conn.execute("SELECT * FROM vault_items ORDER BY id ASC").fetchall()]
                    files = [dict(r) for r in conn.execute("SELECT * FROM vault_files ORDER BY id ASC").fetchall()]
                    bundle = {
                        "app": "LifeLedger",
                        "type": "encrypted_vault_backup",
                        "schema_version": SCHEMA_VERSION,
                        "exported_at": dt.datetime.now().isoformat(timespec="seconds"),
                        "vault_config": dict(cfg) if cfg else None,
                        "vault_items": items,
                        "vault_files": files,
                    }
                    data = json.dumps(bundle, indent=2).encode("utf-8")
                    fname = f"vault-encrypted-backup-{dt.date.today().isoformat()}.json"
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(data)
                    return

                if path == "/api/disc-golf":
                    self._send_json(compute_disc_golf(conn))
                    return

                if path == "/api/people":
                    import re as _re_ppl
                    sport_f = (qs.get("sport") or "").strip().lower()
                    rows = [dict(r) for r in conn.execute("SELECT * FROM saved_people WHERE is_active=1 ORDER BY is_me DESC, id ASC").fetchall()]
                    seen_p: dict[str, dict[str, Any]] = {}
                    out = []
                    for r in rows:
                        try:
                            sp = json.loads(r.get("sports_json") or '["disc_golf","running"]')
                        except Exception:
                            sp = ["disc_golf", "running"]
                        ck = " ".join(_re_ppl.sub(r"[^a-z0-9\s]+", " ", str(r.get("name") or "").lower()).split())
                        if not ck:
                            continue
                        if ck in seen_p:
                            keep = seen_p[ck]
                            keep["sports"] = list(dict.fromkeys([*(keep.get("sports") or []), *(sp or [])]))
                            if int(r.get("is_me") or 0) == 1:
                                keep["is_me"] = 1
                            if not (keep.get("nickname") or "").strip() and (r.get("nickname") or "").strip():
                                keep["nickname"] = r.get("nickname")
                            continue
                        r["sports"] = sp
                        seen_p[ck] = r
                    for r in seen_p.values():
                        if not sport_f or sport_f in (r.get("sports") or []):
                            out.append(r)
                    self._send_json({"people": out})
                    return

                if path == "/api/disc-golf/courses":
                    from .db import ensure_disc_golf_courses_schema as _ensure_dgc
                    from .starter_courses import dedupe_courses_list as _dedupe_dg_courses
                    _ensure_dgc(conn)
                    rows = [dict(r) for r in conn.execute("SELECT * FROM disc_golf_courses WHERE COALESCE(is_active, 1)=1 ORDER BY id ASC").fetchall()]
                    rows = sorted(_dedupe_dg_courses(rows), key=lambda x: str(x.get("name") or "").lower())
                    self._send_json({"courses": rows})
                    return

                if path == "/api/disc-golf/cleanup/scan":
                    rds = [dict(r) for r in conn.execute("SELECT id, date, course_name, layout, holes_count, course_par FROM disc_golf_rounds ORDER BY date DESC, id DESC").fetchall()]
                    scs_by_r: dict[int, list[dict[str, Any]]] = {}
                    for sr in conn.execute("SELECT id, round_id, player_name, total_score, is_me, is_team FROM disc_golf_scores").fetchall():
                        scs_by_r.setdefault(int(sr["round_id"]), []).append(dict(sr))
                    groups: dict[tuple[str, str, int, tuple[int, ...]], list[dict[str, Any]]] = {}
                    for r in rds:
                        rsc = sorted(int(s.get("total_score") or 0) for s in scs_by_r.get(int(r["id"]), []))
                        key = (str(r["date"] or "").strip(), str(r["course_name"] or "").strip().lower(), int(r["holes_count"] or 18), tuple(rsc))
                        r_out = {**r, "scores": scs_by_r.get(int(r["id"]), [])}
                        groups.setdefault(key, []).append(r_out)
                    dup_groups = [g for g in groups.values() if len(g) >= 2]
                    name_variants: dict[str, set[str]] = {}
                    for s_list in scs_by_r.values():
                        for s in s_list:
                            raw_n = str(s.get("player_name") or "")
                            if not raw_n.strip():
                                continue
                            norm_n = " ".join(raw_n.split()).lower()
                            name_variants.setdefault(norm_n, set()).add(raw_n)
                    case_dups = [{"canonical": k, "variants": sorted(v)} for k, v in name_variants.items() if len(v) >= 2]
                    self._send_json({"ok": True, "duplicate_round_groups": dup_groups, "case_variants": case_dups})
                    return

                if path == "/api/dev/sql/schema":
                    st_m = get_settings(conn)
                    if str(st_m.get("dev_everything_tab_enabled") or "false").lower() != "true":
                        self._send_error("Enable Everything / SQL Studio in Settings → Developer Mode first.", 403)
                        return
                    t_rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name ASC").fetchall()
                    schema_out = []
                    for tr in t_rows:
                        tn = str(tr[0])
                        tn_q = tn.replace('"', '""')
                        try:
                            cnt = int(conn.execute(f'SELECT COUNT(*) FROM "{tn_q}"').fetchone()[0])
                        except Exception:
                            cnt = 0
                        try:
                            cols = [
                                {"name": str(c[1]), "type": str(c[2] or ""), "pk": bool(c[5])}
                                for c in conn.execute(f'PRAGMA table_info("{tn_q}")').fetchall()
                            ]
                        except Exception:
                            cols = []
                        schema_out.append({"name": tn, "row_count": cnt, "columns": cols})
                    self._send_json({"tables": schema_out})
                    return

                if path == "/api/everything":
                    from .db import BACKUP_TABLES as _BT
                    settings_map = get_settings(conn)
                    anger_on = str(settings_map.get("anger_mgmt_enabled") or "false").lower() == "true"
                    hunter_on = str(settings_map.get("hunter_tracker_enabled") or "false").lower() == "true"
                    tables_out: dict[str, list[dict[str, Any]]] = {}
                    counts_out: dict[str, int] = {}
                    skip_tables = {"vault_items", "vault_files", "vault_config", "email_accounts", "mail_cache"}
                    if not anger_on:
                        skip_tables.add("anger_logs")
                    if not hunter_on:
                        skip_tables.add("hunter_logs")
                    for tbl_name in _BT:
                        if tbl_name in skip_tables:
                            try:
                                counts_out[tbl_name] = int(conn.execute(f"SELECT COUNT(*) FROM {tbl_name}").fetchone()[0])
                            except Exception:
                                counts_out[tbl_name] = 0
                            continue
                        try:
                            rlist = [dict(r) for r in conn.execute(f"SELECT * FROM {tbl_name}").fetchall()]
                            tables_out[tbl_name] = rlist
                            counts_out[tbl_name] = len(rlist)
                        except Exception:
                            tables_out[tbl_name] = []
                            counts_out[tbl_name] = 0
                    self._send_json({
                        "app_version": APP_VERSION,
                        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
                        "total_records": sum(counts_out.values()),
                        "counts": counts_out,
                        "tables": tables_out,
                        "anger_enabled": anger_on,
                        "hunter_enabled": hunter_on,
                        "vault_encrypted_count": counts_out.get("vault_items", 0) + counts_out.get("vault_files", 0),
                    })
                    return

                if path == "/api/wellness":
                    payload = compute_wellness(conn)
                    cur_s = get_settings(conn)
                    goal_oz = max(8, _to_int(cur_s.get("checkin_water_goal_oz"), 80) or 80)
                    raw_presets = cur_s.get("hydration_presets_json") or "[]"
                    try:
                        presets = json.loads(raw_presets)
                        if not isinstance(presets, list):
                            presets = []
                    except Exception:
                        presets = []
                    payload["hydration_goal_oz"] = goal_oz
                    payload["hydration_unit"] = cur_s.get("hydration_unit") or "oz"
                    payload["hydration_presets"] = presets
                    self._send_json(payload)
                    return

                if path == "/api/running":
                    raw_w = qs.get("weeks", "")
                    if not raw_w:
                        row = conn.execute("SELECT value FROM settings WHERE key='running_weekly_weeks'").fetchone()
                        raw_w = row["value"] if row else "12"
                    try:
                        wk = max(1, min(52, int(raw_w)))
                    except (TypeError, ValueError):
                        wk = 12
                    payload = compute_running(conn, weekly_weeks=wk)
                    payload["garmin"] = get_garmin_status(conn)
                    self._send_json(payload)
                    return

                if path == "/api/running/garmin/status":
                    self._send_json(get_garmin_status(conn))
                    return

                if path == "/api/subscriptions":
                    self._send_json(compute_subscriptions(conn))
                    return

                if path == "/api/credit":
                    self._send_json(compute_credit(conn))
                    return

                if path == "/api/my-day":
                    md = compute_my_day(conn, target_date=qs.get("date"))
                    et = email_get_ram_telemetry()
                    et["account_count"] = int(conn.execute("SELECT COUNT(*) FROM email_accounts WHERE is_enabled = 1").fetchone()[0])
                    md["email_telemetry"] = et
                    md["routines_summary"] = compute_routines_summary(conn, target_date=qs.get("date"))
                    self._send_json(md)
                    return

                if path == "/api/daily-checkin":
                    dci = compute_daily_checkin(conn, target_date=qs.get("date"))
                    dci["routines_summary"] = compute_routines_summary(conn, target_date=qs.get("date"))
                    dci["shopping_summary"] = get_shopping_summary_widget(conn)
                    self._send_json(dci)
                    return

                if path == "/api/routines":
                    self._send_json(compute_routines(conn, target_date=qs.get("date")))
                    return

                if path == "/api/shopping/prices":
                    nm = (qs.get("name") or "").strip()
                    rows = shopping_load_price_history(conn, [shopping_item_key(nm)], limit=60) if nm else []
                    self._send_json({"ok": True, "prices": rows, "history_enabled": shopping_history_enabled(conn)})
                    return

                if path == "/api/shopping":
                    lid = _to_int(qs.get("list_id"))
                    self._send_json(get_shopping_overview(conn, list_id=lid))
                    return

                if path == "/api/analyst":
                    self._send_json(compute_analyst_report(conn, range_key=qs.get("range", "3M")))
                    return

                if path == "/api/changelog":
                    self._send_json({"app_version": APP_VERSION, "entries": CHANGELOG})
                    return

                if path == "/api/taxes":
                    yr = _to_int(qs.get("year"))
                    self._send_json(compute_tax_summary(conn, yr))
                    return

                if path == "/api/investments":
                    yr = _to_int(qs.get("year"))
                    self._send_json(compute_investments(conn, yr))
                    return

                if path == "/api/settings":
                    self._send_json(get_settings(conn))
                    return

                if path == "/api/rules":
                    rows = [dict(r) for r in conn.execute("SELECT * FROM category_rules ORDER BY priority DESC, id ASC").fetchall()]
                    self._send_json({"rules": rows})
                    return

                if path == "/api/budgets":
                    rows = [dict(r) for r in conn.execute("SELECT * FROM budgets ORDER BY category ASC").fetchall()]
                    self._send_json({"budgets": rows})
                    return

                if path == "/api/import/logs":
                    rows = [
                        dict(r)
                        for r in conn.execute(
                            """SELECT l.*, a.name AS account_name FROM import_logs l
                            LEFT JOIN accounts a ON l.account_id = a.id
                            ORDER BY l.id DESC LIMIT 20"""
                        ).fetchall()
                    ]
                    self._send_json({"logs": rows})
                    return

                m_imp_prev = re.fullmatch(r"/api/import/logs/(\d+)/preview-delete", path)
                if m_imp_prev:
                    res = preview_delete_import_batch(conn, int(m_imp_prev.group(1)))
                    self._send_json(res, 200 if res.get("ok") else 404)
                    return

                if path == "/api/system/diagnostics":
                    host, port = self.server.server_address[:2]
                    self._send_json(get_diagnostics(str(host), int(port)))
                    return

                if path == "/api/storage/overview":
                    self._send_json(get_storage_overview())
                    return

                if path == "/api/anger":
                    rows = [dict(r) for r in conn.execute("SELECT * FROM anger_logs ORDER BY date DESC, time DESC, id DESC").fetchall()]
                    today_iso = dt.date.today().isoformat()
                    today_count = sum(1 for r in rows if (r.get("date") or "") == today_iso)
                    before_vals = [int(r["intensity_before"]) for r in rows if r.get("intensity_before") is not None]
                    paired = [(int(r["intensity_before"]), int(r["intensity_after"])) for r in rows if r.get("intensity_before") is not None and r.get("intensity_after") is not None]
                    avg_before = round(sum(before_vals) / len(before_vals), 1) if before_vals else 0.0
                    avg_after = round(sum(b for _, b in paired) / len(paired), 1) if paired else 0.0
                    avg_drop = round(sum(a - b for a, b in paired) / len(paired), 1) if paired else 0.0
                    high_dates = sorted([r["date"] for r in rows if int(r.get("intensity_before") or 0) >= 7 and r.get("date")], reverse=True)
                    days_since_high = None
                    if high_dates:
                        try:
                            days_since_high = max(0, (dt.date.today() - dt.date.fromisoformat(high_dates[0])).days)
                        except Exception:
                            days_since_high = None
                    trig_cnt: dict[str, int] = {}
                    for r in rows:
                        tk = str(r.get("trigger_category") or "other").strip().lower()
                        trig_cnt[tk] = trig_cnt.get(tk, 0) + 1
                    top_trigger = max(trig_cnt.items(), key=lambda kv: kv[1])[0] if trig_cnt else ""
                    cope_drops: dict[str, list[int]] = {}
                    for r in rows:
                        cs = str(r.get("coping_strategy") or "").strip()
                        if cs and r.get("intensity_before") is not None and r.get("intensity_after") is not None:
                            cope_drops.setdefault(cs, []).append(int(r["intensity_before"]) - int(r["intensity_after"]))
                    best_coping = ""
                    best_coping_drop = 0.0
                    if cope_drops:
                        best_k, best_vals = max(cope_drops.items(), key=lambda kv: sum(kv[1]) / len(kv[1]))
                        best_coping = best_k
                        best_coping_drop = round(sum(best_vals) / len(best_vals), 1)
                    # Weekly counts (last 8 weeks)
                    weekly: list[dict[str, Any]] = []
                    for wk in range(7, -1, -1):
                        end_d = dt.date.today() - dt.timedelta(days=wk * 7)
                        start_d = end_d - dt.timedelta(days=6)
                        cnt = sum(1 for r in rows if start_d.isoformat() <= (r.get("date") or "") <= end_d.isoformat())
                        weekly.append({"label": start_d.strftime("%m/%d"), "count": cnt})
                    # Linked wellness context (today)
                    well_row = conn.execute("SELECT * FROM wellness_daily WHERE date = ?", (today_iso,)).fetchone()
                    wellness_today = dict(well_row) if well_row else None
                    # Linked latest check-in
                    chk_row = conn.execute("SELECT date, mood_label, highlight FROM daily_checkins ORDER BY date DESC LIMIT 1").fetchone()
                    latest_checkin = dict(chk_row) if chk_row else None
                    self._send_json({
                        "logs": rows,
                        "summary": {
                            "total_incidents": len(rows),
                            "today_count": today_count,
                            "avg_before": avg_before,
                            "avg_after": avg_after,
                            "avg_drop": avg_drop,
                            "days_since_high": days_since_high,
                            "top_trigger": top_trigger,
                            "best_coping": best_coping,
                            "best_coping_drop": best_coping_drop,
                            "trigger_counts": trig_cnt,
                            "weekly_counts": weekly,
                        },
                        "linked": {
                            "wellness_today": wellness_today,
                            "latest_checkin": latest_checkin,
                        },
                    })
                    return

                if path == "/api/supplements":
                    today_s = (qs.get("date") or dt.date.today().isoformat())[:10]
                    supps = [dict(r) for r in conn.execute("SELECT * FROM supplements ORDER BY is_active DESC, category ASC, name ASC").fetchall()]
                    logs_all = [dict(r) for r in conn.execute(
                        """SELECT l.*, s.name AS supplement_name, s.category AS supplement_category, s.dosage AS default_dosage
                           FROM supplement_logs l
                           LEFT JOIN supplements s ON s.id = l.supplement_id
                           ORDER BY l.date DESC, l.time DESC, l.id DESC LIMIT 200"""
                    ).fetchall()]
                    today_logs = [l for l in logs_all if str(l.get("date") or "")[:10] == today_s]
                    taken_ids = {int(l["supplement_id"]) for l in today_logs if l.get("supplement_id") is not None}
                    active_supps = [s for s in supps if int(s.get("is_active") or 0) == 1]
                    daily_due = [s for s in active_supps if str(s.get("frequency") or "daily") in ("daily", "")]
                    daily_taken = sum(1 for s in daily_due if int(s["id"]) in taken_ids)
                    low_stock = [s for s in active_supps if s.get("servings_remaining") is not None and float(s["servings_remaining"]) <= 5]
                    cat_counts: dict[str, int] = {}
                    for s in active_supps:
                        ck = str(s.get("category") or "General")
                        cat_counts[ck] = cat_counts.get(ck, 0) + 1
                    for s in supps:
                        s["taken_today"] = int(s["id"]) in taken_ids
                        s["today_count"] = sum(1 for l in today_logs if int(l.get("supplement_id") or -1) == int(s["id"]))
                    log_dates = sorted({str(l.get("date") or "")[:10] for l in logs_all if l.get("date")}, reverse=True)
                    streak = 0
                    chk_d = dt.date.fromisoformat(today_s)
                    if log_dates and log_dates[0] == (chk_d - dt.timedelta(days=1)).isoformat():
                        chk_d = chk_d - dt.timedelta(days=1)
                    log_set = set(log_dates)
                    while chk_d.isoformat() in log_set:
                        streak += 1
                        chk_d -= dt.timedelta(days=1)
                    self._send_json({
                        "date": today_s,
                        "supplements": supps,
                        "logs": logs_all,
                        "today_logs": today_logs,
                        "summary": {
                            "active_count": len(active_supps),
                            "daily_due": len(daily_due),
                            "daily_taken": daily_taken,
                            "taken_today_total": len(today_logs),
                            "low_stock_count": len(low_stock),
                            "low_stock": [s["name"] for s in low_stock],
                            "streak_days": streak,
                            "category_counts": cat_counts,
                        },
                    })
                    return

                if path == "/api/hunter":
                    rows = [dict(r) for r in conn.execute("SELECT * FROM hunter_logs ORDER BY date DESC, time DESC, id DESC").fetchall()]
                    cur_s = get_settings(conn)
                    total = len(rows)
                    today_iso = dt.date.today().isoformat()
                    week_ago_iso = (dt.date.today() - dt.timedelta(days=7)).isoformat()
                    showed = sum(1 for r in rows if int(r.get("actually_showed") or 0) == 1)
                    delays = [int(r["actual_delay_mins"]) for r in rows if r.get("actual_delay_mins") is not None and int(r["actual_delay_mins"]) > 0]
                    excuses: dict[str, int] = {}
                    locs: dict[str, int] = {}
                    with_counts: dict[str, int] = {}
                    cat_counts: dict[str, int] = {}
                    reason_counts: dict[str, int] = {}
                    trig_counts: dict[str, int] = {}
                    chaos_vals: list[int] = []
                    mood_vals: list[int] = []
                    energy_vals: list[int] = []
                    anger_rows: list[dict[str, Any]] = []
                    crashout_rows: list[dict[str, Any]] = []
                    crashout_topic_counts: dict[str, int] = {}
                    crashout_durations: list[int] = []
                    crashout_intensities: list[int] = []
                    late_track_rows: list[dict[str, Any]] = []
                    late_overages: list[int] = []
                    promised_vals: list[int] = []
                    actual_vals: list[int] = []
                    on_time_count = 0
                    late_event_count = 0
                    no_show_count = 0
                    weekday_chaos: dict[str, list[int]] = {}
                    quotes_list: list[dict[str, Any]] = []
                    _DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

                    def _classify_crashout_topic(row: dict[str, Any]) -> str:
                        explicit = str(row.get("crashout_topic") or "").strip()
                        if explicit:
                            low_e = explicit.lower()
                            if "disc" in low_e or "golf" in low_e or "putt" in low_e or "tree" in low_e:
                                return "Disc Golf"
                            if "tarin" in low_e:
                                return "Tarin"
                            if "bed war" in low_e or "bedwar" in low_e:
                                return "Bed Wars"
                            if "spark" in low_e or "walmart" in low_e:
                                return "Spark"
                            if "elec" in low_e or "school" in low_e or "trade" in low_e:
                                return "Electrician School"
                            if "traffic" in low_e or "driv" in low_e or "car" in low_e:
                                return "Driving / Traffic"
                            return explicit
                        hay = " ".join([
                            str(row.get("trigger_source") or ""),
                            str(row.get("anger_reason") or ""),
                            str(row.get("activity") or ""),
                            str(row.get("notes") or ""),
                        ]).lower()
                        if "disc golf" in hay or "discgolf" in hay or "putt" in hay or "tree kick" in hay or "lost disc" in hay or "bogey" in hay:
                            return "Disc Golf"
                        if "tarin" in hay:
                            return "Tarin"
                        if "bed wars" in hay or "bedwars" in hay or "bed war" in hay:
                            return "Bed Wars"
                        if "spark" in hay or "walmart" in hay:
                            return "Spark"
                        if "electric" in hay or "trade school" in hay or "breaker" in hay or "codebook" in hay:
                            return "Electrician School"
                        if "traffic" in hay or "driving" in hay or "red light" in hay:
                            return "Driving / Traffic"
                        ts = str(row.get("trigger_source") or "").strip()
                        if ts:
                            return ts
                        return "Other"

                    for r in rows:
                        ex = str(r.get("excuse") or "").strip()
                        if ex:
                            excuses[ex] = excuses.get(ex, 0) + 1
                        lc = str(r.get("location") or "").strip()
                        if lc:
                            locs[lc] = locs.get(lc, 0) + 1
                        ww = str(r.get("with_who") or "").strip()
                        if ww:
                            with_counts[ww] = with_counts.get(ww, 0) + 1
                        ct = str(r.get("category") or "late").strip() or "late"
                        cat_counts[ct] = cat_counts.get(ct, 0) + 1
                        ch_v = int(r["chaos_level"] or 0) if r.get("chaos_level") is not None else 5
                        if r.get("chaos_level") is not None:
                            chaos_vals.append(ch_v)
                        if r.get("mood_rating") is not None:
                            mood_vals.append(int(r["mood_rating"] or 5))
                        if r.get("energy_level") is not None:
                            energy_vals.append(int(r["energy_level"] or 5))
                        ts = str(r.get("trigger_source") or "").strip()
                        if ts:
                            trig_counts[ts] = trig_counts.get(ts, 0) + 1
                        try:
                            wd = _DAY_NAMES[dt.date.fromisoformat(str(r.get("date") or today_iso)[:10]).weekday()]
                            weekday_chaos.setdefault(wd, []).append(ch_v)
                        except Exception:
                            pass
                        qtxt = str(r.get("quote_said") or "").strip()
                        if qtxt:
                            quotes_list.append({"date": str(r.get("date") or ""), "quote": qtxt, "category": ct, "topic": str(r.get("crashout_topic") or r.get("trigger_source") or "")})
                        elif ex and ex.lower() not in ("no excuse needed",):
                            quotes_list.append({"date": str(r.get("date") or ""), "quote": ex, "category": ct, "topic": "Excuse"})
                        is_ang = int(r.get("is_anger") or 0) == 1 or ct == "crashout"
                        if is_ang:
                            anger_rows.append(r)
                            rsn = str(r.get("anger_reason") or ex or r.get("activity") or "").strip()
                            if rsn:
                                reason_counts[rsn] = reason_counts.get(rsn, 0) + 1
                        if ct == "crashout" or bool(str(r.get("crashout_topic") or "").strip()):
                            crashout_rows.append(r)
                            tp = _classify_crashout_topic(r)
                            crashout_topic_counts[tp] = crashout_topic_counts.get(tp, 0) + 1
                            dur_m = int(r.get("duration_mins") or 0)
                            if dur_m > 0:
                                crashout_durations.append(dur_m)
                            inten = int(r.get("anger_intensity") or ch_v or 0)
                            if inten > 0:
                                crashout_intensities.append(inten)
                        prom = int(r.get("promised_mins") or 0)
                        act_m = int(r.get("actual_delay_mins") or 0)
                        if ct in ("late", "showed_up") or act_m > 0:
                            late_track_rows.append(r)
                            promised_vals.append(prom)
                            actual_vals.append(act_m)
                            if int(r.get("actually_showed") or 0) != 1 and ct == "late":
                                no_show_count += 1
                            if act_m > prom:
                                late_event_count += 1
                                late_overages.append(act_m - prom)
                            else:
                                on_time_count += 1
                    on_time_streak = 0
                    for r in rows:
                        if int(r.get("actually_showed") or 0) == 1 and int(r.get("actual_delay_mins") or 0) <= int(r.get("promised_mins") or 5):
                            on_time_streak += 1
                        else:
                            break
                    anger_today = sum(1 for r in anger_rows if str(r.get("date") or "") == today_iso)
                    anger_week = sum(1 for r in anger_rows if str(r.get("date") or "") >= week_ago_iso)
                    unresolved_anger = sum(1 for r in anger_rows if int(r.get("resolved") or 0) != 1)
                    days_since_anger = None
                    if anger_rows:
                        try:
                            last_ang_d = dt.date.fromisoformat(str(anger_rows[0].get("date") or today_iso)[:10])
                            days_since_anger = max(0, (dt.date.today() - last_ang_d).days)
                        except Exception:
                            days_since_anger = None
                    crashout_today = sum(1 for r in crashout_rows if str(r.get("date") or "") == today_iso)
                    crashout_week = sum(1 for r in crashout_rows if str(r.get("date") or "") >= week_ago_iso)
                    unresolved_crashouts = sum(1 for r in crashout_rows if int(r.get("resolved") or 0) != 1)
                    days_since_crashout = None
                    if crashout_rows:
                        try:
                            last_co_d = dt.date.fromisoformat(str(crashout_rows[0].get("date") or today_iso)[:10])
                            days_since_crashout = max(0, (dt.date.today() - last_co_d).days)
                        except Exception:
                            days_since_crashout = None
                    # Compute longest gap (days) between crashout dates
                    longest_calm_streak = days_since_crashout or 0
                    if len(crashout_rows) >= 2:
                        try:
                            co_dates = sorted({dt.date.fromisoformat(str(r.get("date") or "")[:10]) for r in crashout_rows if str(r.get("date") or "")[:10]})
                            for i in range(1, len(co_dates)):
                                gap = (co_dates[i] - co_dates[i - 1]).days
                                if gap > longest_calm_streak:
                                    longest_calm_streak = gap
                        except Exception:
                            pass
                    # Estimated current mood (1–10) from last 10 logs + anger/chaos penalties + calm recovery
                    if not rows:
                        est_mood = {"score": 5.5, "label": "😐 Unknown (No logs yet)", "badge": "badge-neutral", "confidence": "Low (0 logs)", "basis": "Log a few events or anger incidents to estimate mood."}
                    else:
                        recent = rows[:10]
                        w_sum = 0.0
                        w_tot = 0.0
                        for idx, rr in enumerate(recent):
                            w = max(0.35, 1.0 - idx * 0.08)
                            base_m = float(rr.get("mood_rating") if rr.get("mood_rating") is not None else 5)
                            ch_v = float(rr.get("chaos_level") if rr.get("chaos_level") is not None else 5)
                            cat_v = str(rr.get("category") or "late")
                            adj = (5.0 - ch_v) * 0.25
                            if int(rr.get("is_anger") or 0) == 1 or cat_v == "crashout":
                                adj -= 1.6 if int(rr.get("resolved") or 0) != 1 else 0.7
                            elif cat_v in ("smoke", "showed_up"):
                                adj += 0.8
                            elif cat_v == "party":
                                adj += 0.5
                            w_sum += max(1.0, min(10.0, base_m + adj)) * w
                            w_tot += w
                        raw_score = w_sum / max(w_tot, 1e-6)
                        if anger_today > 0:
                            raw_score -= min(1.8, anger_today * 0.7)
                        elif days_since_anger is not None and days_since_anger >= 3:
                            raw_score += min(1.0, (days_since_anger - 2) * 0.25)
                        score = round(max(1.0, min(10.0, raw_score)), 1)
                        if score >= 8.0:
                            mlbl, mbadge = "😎 Chilling / Great Mood", "badge-green"
                        elif score >= 6.2:
                            mlbl, mbadge = "🙂 Good Vibe", "badge-green"
                        elif score >= 4.5:
                            mlbl, mbadge = "😐 Neutral / Mid", "badge-blue"
                        elif score >= 2.8:
                            mlbl, mbadge = "😤 Tense / On Edge", "badge-amber"
                        else:
                            mlbl, mbadge = "🤬 Heated / Crashout Zone", "badge-red"
                        conf = "High" if len(recent) >= 7 else ("Medium" if len(recent) >= 3 else "Low")
                        basis = f"Based on last {len(recent)} log(s), {anger_week} anger event(s) in 7d"
                        if days_since_anger is not None:
                            basis += f", {days_since_anger}d since last anger"
                        est_mood = {"score": score, "label": mlbl, "badge": mbadge, "confidence": f"{conf} ({len(recent)} logs)", "basis": basis}
                    top_reasons = [{"reason": k, "count": v} for k, v in sorted(reason_counts.items(), key=lambda kv: -kv[1])[:8]]
                    top_triggers = [{"trigger": k, "count": v} for k, v in sorted(trig_counts.items(), key=lambda kv: -kv[1])[:6]]
                    crashout_topics = [
                        {"topic": k, "count": v, "pct": round((v / len(crashout_rows)) * 100, 1) if crashout_rows else 0.0}
                        for k, v in sorted(crashout_topic_counts.items(), key=lambda kv: -kv[1])
                    ]
                    excuses_breakdown = [
                        {"excuse": k, "count": v} for k, v in sorted(excuses.items(), key=lambda kv: -kv[1])[:8]
                    ]
                    top_locations = [
                        {"location": k, "count": v} for k, v in sorted(locs.items(), key=lambda kv: -kv[1])[:6]
                    ]
                    top_with_who = [
                        {"person": k, "count": v} for k, v in sorted(with_counts.items(), key=lambda kv: -kv[1])[:6]
                    ]
                    peak_chaos_day = "—"
                    if weekday_chaos:
                        best_d = max(weekday_chaos.items(), key=lambda kv: (sum(kv[1]) / len(kv[1]), len(kv[1])))
                        peak_chaos_day = f"{best_d[0]} (avg {round(sum(best_d[1]) / len(best_d[1]), 1)}/10)"
                    late_total = len(late_track_rows)
                    late_rate_pct = round((late_event_count / late_total) * 100, 1) if late_total else 0.0
                    reliability_score = round(max(0.0, 100.0 - late_rate_pct), 1) if late_total else 100.0
                    self._send_json({
                        "logs": rows,
                        "status": cur_s.get("hunter_current_status", 'Definitely "5 minutes away"'),
                        "custom_note": cur_s.get("hunter_custom_note", ""),
                        "summary": {
                            "sightings": total,
                            "showed_count": showed,
                            "show_up_rate": round((showed / total) * 100, 1) if total else 0.0,
                            "avg_delay_mins": round(sum(delays) / len(delays), 1) if delays else 0.0,
                            "avg_chaos": round(sum(chaos_vals) / len(chaos_vals), 1) if chaos_vals else 0.0,
                            "avg_mood": round(sum(mood_vals) / len(mood_vals), 1) if mood_vals else 0.0,
                            "avg_energy": round(sum(energy_vals) / len(energy_vals), 1) if energy_vals else 0.0,
                            "max_chaos": max(chaos_vals) if chaos_vals else 0,
                            "total_five_min_lies": sum(1 for r in rows if int(r.get("promised_mins") or 0) <= 10 and int(r.get("actual_delay_mins") or 0) > 15),
                            "crashouts": len(crashout_rows),
                            "crashout_count": len(crashout_rows),
                            "crashout_today": crashout_today,
                            "crashout_week": crashout_week,
                            "unresolved_crashouts": unresolved_crashouts,
                            "days_since_crashout": days_since_crashout,
                            "longest_calm_streak": longest_calm_streak,
                            "avg_crashout_intensity": round(sum(crashout_intensities) / len(crashout_intensities), 1) if crashout_intensities else 0.0,
                            "avg_crashout_duration": round(sum(crashout_durations) / len(crashout_durations), 1) if crashout_durations else 0.0,
                            "crashout_topics": crashout_topics,
                            "top_crashout_topic": crashout_topics[0]["topic"] if crashout_topics else "None yet",
                            "late_total": late_total,
                            "late_count": late_event_count,
                            "on_time_count": on_time_count,
                            "no_show_count": no_show_count,
                            "late_rate_pct": late_rate_pct,
                            "reliability_score": reliability_score,
                            "avg_mins_late": round(sum(late_overages) / len(late_overages), 1) if late_overages else 0.0,
                            "avg_promised_mins": round(sum(promised_vals) / len(promised_vals), 1) if promised_vals else 0.0,
                            "avg_actual_mins": round(sum(actual_vals) / len(actual_vals), 1) if actual_vals else 0.0,
                            "max_delay_mins": max(actual_vals) if actual_vals else 0,
                            "excuses_breakdown": excuses_breakdown,
                            "top_locations": top_locations,
                            "top_with_who": top_with_who,
                            "peak_chaos_day": peak_chaos_day,
                            "quotes": quotes_list[:10],
                            "anger_count": len(anger_rows),
                            "anger_today": anger_today,
                            "anger_week": anger_week,
                            "unresolved_anger": unresolved_anger,
                            "days_since_anger": days_since_anger,
                            "top_anger_reason": top_reasons[0]["reason"] if top_reasons else "None yet",
                            "anger_reasons": top_reasons,
                            "top_triggers": top_triggers,
                            "estimated_mood": est_mood,
                            "spark_count": cat_counts.get("spark", 0),
                            "electrician_count": cat_counts.get("electrician", 0),
                            "smoke_count": cat_counts.get("smoke", 0),
                            "party_count": cat_counts.get("party", 0),
                            "unhinged_count": cat_counts.get("unhinged", 0),
                            "category_counts": cat_counts,
                            "top_category": max(cat_counts.items(), key=lambda kv: kv[1])[0] if cat_counts else "late",
                            "on_time_streak": on_time_streak,
                            "top_excuse": max(excuses.items(), key=lambda kv: kv[1])[0] if excuses else "None yet (rare!)",
                            "top_location": max(locs.items(), key=lambda kv: kv[1])[0] if locs else "Unknown (probably Taco Bell)",
                        },
                    })
                    return

                if path == "/api/dev/db-tables":
                    tables = []
                    for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name ASC").fetchall():
                        tname = row["name"]
                        try:
                            rc = int(conn.execute(f'SELECT COUNT(*) FROM "{tname}"').fetchone()[0])
                            cc = len(conn.execute(f'PRAGMA table_info("{tname}")').fetchall())
                        except Exception:
                            rc, cc = 0, 0
                        tables.append({"name": tname, "rows": rc, "cols": cc})
                    self._send_json({"tables": tables, "total_tables": len(tables), "total_rows": sum(t["rows"] for t in tables)})
                    return

                m_dbt = re.fullmatch(r"/api/dev/db-table/([a-zA-Z0-9_]+)", path)
                if m_dbt:
                    tname = m_dbt.group(1)
                    exists = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (tname,)).fetchone()
                    if not exists:
                        self._send_error(f"Table '{tname}' not found.", 404)
                        return
                    limit = max(1, min(200, _to_int(qs.get("limit")) or 50))
                    offset = max(0, _to_int(qs.get("offset")) or 0)
                    cols = [dict(r) for r in conn.execute(f'PRAGMA table_info("{tname}")').fetchall()]
                    total = int(conn.execute(f'SELECT COUNT(*) FROM "{tname}"').fetchone()[0])
                    raw_rows = conn.execute(f'SELECT * FROM "{tname}" LIMIT ? OFFSET ?', (limit, offset)).fetchall()
                    rows = []
                    for r in raw_rows:
                        d = {}
                        for k in r.keys():
                            v = r[k]
                            if isinstance(v, (bytes, bytearray)):
                                d[k] = f"<BLOB {len(v)}B>"
                            elif isinstance(v, str) and len(v) > 220:
                                d[k] = v[:220] + "…"
                            else:
                                d[k] = v
                        rows.append(d)
                    self._send_json({"table": tname, "columns": cols, "total": total, "limit": limit, "offset": offset, "rows": rows})
                    return

                if path == "/api/dev/sample-packs":
                    import urllib.request as _ureq
                    manifest_url = "https://raw.githubusercontent.com/dylabp/Finance_manager/main/sample_packs/manifest.json"
                    data_m = None
                    src = "github"
                    try:
                        with _ureq.urlopen(manifest_url, timeout=8) as resp:
                            data_m = json.loads(resp.read().decode("utf-8"))
                    except Exception:
                        local_m = PROJECT_ROOT / "sample_packs" / "manifest.json"
                        if local_m.is_file():
                            data_m = json.loads(local_m.read_text(encoding="utf-8"))
                            src = "local"
                        else:
                            self._send_error("Could not load sample pack manifest from GitHub.", 502)
                            return
                    data_m["source"] = src
                    self._send_json(data_m)
                    return

                if path == "/api/dev/important-files":
                    from .db import DB_PATH, SAMPLE_DATA_DIR
                    def _info(label: str, p: Path, is_dir: bool = False):
                        if not p.exists():
                            return {"label": label, "path": str(p), "exists": False, "size_kb": 0, "items": 0, "modified": ""}
                        mtime = dt.datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
                        if is_dir and p.is_dir():
                            files = [f for f in p.rglob("*") if f.is_file()]
                            sz = sum(f.stat().st_size for f in files)
                            return {"label": label, "path": str(p), "exists": True, "size_kb": round(sz / 1024.0, 1), "items": len(files), "modified": mtime}
                        return {"label": label, "path": str(p), "exists": True, "size_kb": round(p.stat().st_size / 1024.0, 1), "items": 1, "modified": mtime}
                    files_out = [
                        _info("Primary SQLite DB", DB_PATH),
                        _info("SQLite WAL Journal", Path(str(DB_PATH) + "-wal")),
                        _info("Server Log File", DATA_DIR / "pulse-finance.log"),
                        _info("Lockdown Encrypted Blob", DATA_DIR / "lockdown_ledger.enc"),
                        _info("Auto-Backups Folder", DATA_DIR / "backups", True),
                        _info("Custom Icons Folder", DATA_DIR / "custom_icons", True),
                        _info("Garmin Session Tokens", DATA_DIR / "garmin_tokens", True),
                        _info("Sample Data Folder", SAMPLE_DATA_DIR, True),
                        _info("Electron Manifest", PROJECT_ROOT / "electron" / "package.json"),
                    ]
                    self._send_json({"files": files_out, "app_version": APP_VERSION, "data_dir": str(DATA_DIR)})
                    return

                if path == "/api/system/self-check":
                    import time as _time
                    checks = []
                    def _run_chk(name, fn):
                        t0 = _time.perf_counter()
                        try:
                            detail = fn()
                            ms = round((_time.perf_counter() - t0) * 1000, 1)
                            checks.append({"name": name, "ok": True, "detail": str(detail), "ms": ms})
                        except Exception as exc:
                            ms = round((_time.perf_counter() - t0) * 1000, 1)
                            checks.append({"name": name, "ok": False, "detail": str(exc)[:180], "ms": ms})
                    _run_chk("SQLite PRAGMA integrity_check", lambda: conn.execute("PRAGMA integrity_check").fetchone()[0])
                    from .db import BACKUP_TABLES as _BT
                    _run_chk("Schema Tables", lambda: f"{len(_BT)} backup tables configured")
                    _run_chk("Reminders Engine", lambda: f"{len(compute_reminders(conn).get('items') or [])} items computed")
                    _run_chk("Calendar Engine", lambda: f"{len(compute_calendar(conn).get('events') or [])} events this month")
                    _run_chk("Tax Center Engine", lambda: f"Year {compute_tax_center(conn).get('tax_year')} OK")
                    _run_chk("My Day Engine", lambda: f"{len(compute_my_day(conn).get('bills_due') or [])} bills due today")
                    _run_chk("Daily Check-In Engine", lambda: f"needs_attention={compute_daily_checkin(conn).get('needs_attention')}")
                    _run_chk("Notifications Backend", lambda: get_notification_capabilities().get("backend"))
                    _run_chk("Background Autostart", lambda: f"enabled={get_autostart_status().get('enabled')} ({get_autostart_status().get('platform')})")
                    _run_chk("Lockdown Status", lambda: f"active={get_lockdown_status().get('active')}")
                    _run_chk("Git Updater", lambda: f"branch={get_git_status(fetch=False).get('branch') or 'n/a'} dirty={get_git_status(fetch=False).get('dirty')}")
                    passed = sum(1 for c in checks if c["ok"])
                    self._send_json({"ok": passed == len(checks), "passed": passed, "total": len(checks), "app_version": APP_VERSION, "checks": checks})
                    return

                if path == "/api/updates/check-startup":
                    try:
                        s_cur = get_settings(conn)
                        if s_cur.get("update_popup_enabled", "true") == "false":
                            self._send_json({"has_update": False, "reason": "disabled"})
                            return
                        gs = get_git_status(fetch=True, limit=5)
                        if not gs.get("is_git_repo") or gs.get("is_appimage") or gs.get("detached"):
                            self._send_json({"has_update": False, "reason": "not_git_branch"})
                            return
                        br = gs.get("branch") or "main"
                        binfo = (gs.get("branches") or {}).get(br) or {}
                        behind = int(binfo.get("behind") or 0)
                        tip_sha = str(binfo.get("tip_short") or "")
                        dismissed = str(s_cur.get("dismissed_update_sha") or "")
                        has_upd = behind > 0 and bool(tip_sha) and tip_sha != dismissed
                        self._send_json({
                            "has_update": has_upd,
                            "branch": br,
                            "behind": behind,
                            "current_short": gs.get("head_short") or "",
                            "tip_short": tip_sha,
                            "tip_subject": binfo.get("tip_subject") or "",
                            "tip_date": binfo.get("tip_date") or "",
                            "is_beta": bool(gs.get("is_beta")),
                            "is_alpha": bool(gs.get("is_alpha")),
                        })
                    except Exception as exc:
                        self._send_json({"has_update": False, "error": str(exc)})
                    return

                if path == "/api/dev/sim/status":
                    from .db import get_sim_status
                    self._send_json(get_sim_status())
                    return

                if path == "/api/sync/config":
                    from .db import is_sim_mode
                    if is_sim_mode():
                        self._send_json({"connected": False, "server_url": "", "username": "", "simulated": True, "has_session": False})
                        return
                    self._send_json(get_sync_config())
                    return

                if path == "/api/sync/base":
                    self._send_json(get_sync_base())
                    return

                # ---------- Bank Sync (Teller.io) — Local-Only Config & Enrollments ----------
                if path == "/api/plaid/config":
                    self._send_json(get_public_plaid_status(conn))
                    return
                if path == "/api/plaid/enrollments":
                    self._send_json({"enrollments": list_plaid_enrollments(conn)})
                    return
                if path == "/api/plaid/export-bundle":
                    st_cfg = get_settings(conn)
                    if str(st_cfg.get("plaid_sync_keys_e2ee") or "false").lower() != "true":
                        self._send_json({"enabled": False, "bundle": None})
                        return
                    self._send_json({"enabled": True, "bundle": export_plaid_bundle(conn)})
                    return
                if path == "/api/teller/config":
                    self._send_json(get_public_teller_status(conn))
                    return

                if path == "/api/teller/enrollments":
                    self._send_json({"enrollments": teller_list_enrollments(conn)})
                    return

                m_tlc = re.fullmatch(r"/api/transactions/(\d+)/link-candidates", path)
                if m_tlc:
                    tid = int(m_tlc.group(1))
                    self._send_json({"candidates": find_link_candidates(conn, tid)})
                    return

                if path == "/api/sync/export-snapshot":
                    self._send_json(export_sync_snapshot())
                    return

                # ---------- Zero-Storage Live Mail (RAM-only messages, encrypted creds only) ----------
                if path == "/api/email/status":
                    unlocked_ids = set(email_get_unlocked_account_ids())
                    rows = [
                        dict(r)
                        for r in conn.execute(
                            """SELECT id, label, email_address, display_name, provider,
                                      imap_host, imap_port, imap_tls, smtp_host, smtp_port, smtp_tls,
                                      username, signature, color_hex, is_default, is_enabled,
                                      cred_enc_mode, sort_order,
                                      CASE WHEN cred_ciphertext IS NOT NULL AND cred_ciphertext != '' THEN 1 ELSE 0 END AS has_saved_creds
                               FROM email_accounts
                               ORDER BY is_default DESC, sort_order ASC, id ASC"""
                        ).fetchall()
                    ]
                    for r in rows:
                        if str(r.get("cred_salt") or "").startswith("account_dek:") and r.get("cred_enc_mode") != "account_dek":
                            r["cred_enc_mode"] = "account_dek"
                        r["unlocked"] = int(r["id"]) in unlocked_ids
                        r["has_saved_creds"] = bool(r["has_saved_creds"])
                    self._send_json({
                        "provider_presets": EMAIL_PROVIDER_PRESETS,
                        "accounts": rows,
                        "telemetry": email_get_ram_telemetry(),
                    })
                    return

                if path == "/api/email/accounts":
                    unlocked_ids = set(email_get_unlocked_account_ids())
                    rows = [
                        dict(r)
                        for r in conn.execute(
                            """SELECT * FROM email_accounts
                               ORDER BY is_default DESC, sort_order ASC, id ASC"""
                        ).fetchall()
                    ]
                    for r in rows:
                        if str(r.get("cred_salt") or "").startswith("account_dek:") and r.get("cred_enc_mode") != "account_dek":
                            r["cred_enc_mode"] = "account_dek"
                        r["unlocked"] = int(r["id"]) in unlocked_ids
                        r["has_saved_creds"] = bool(r.get("cred_ciphertext"))
                    self._send_json({"accounts": rows, "provider_presets": EMAIL_PROVIDER_PRESETS})
                    return

                if path == "/api/email/folders":
                    aid = _to_int(qs.get("account_id"))
                    if not aid:
                        self._send_error("account_id is required", 400)
                        return
                    row = conn.execute("SELECT * FROM email_accounts WHERE id = ?", (aid,)).fetchone()
                    if not row:
                        self._send_error("Email account not found", 404)
                        return
                    force = qs.get("force", "0") in ("1", "true", "yes")
                    try:
                        self._send_json(email_list_folders(dict(row), force=force))
                    except PermissionError as exc:
                        self._send_error(str(exc), 403)
                    return

                if path == "/api/email/messages":
                    raw_aid = (qs.get("account_id") or "all").strip()
                    folder = (qs.get("folder") or "INBOX").strip()
                    search = (qs.get("search") or "").strip()
                    fmode = (qs.get("filter") or "all").strip()
                    lim = max(1, min(100, _to_int(qs.get("limit"), 40) or 40))
                    off = max(0, _to_int(qs.get("offset"), 0) or 0)
                    force = qs.get("force", "0") in ("1", "true", "yes")
                    if raw_aid == "all":
                        unlocked_ids = set(email_get_unlocked_account_ids())
                        accs = [
                            dict(r)
                            for r in conn.execute(
                                "SELECT * FROM email_accounts WHERE is_enabled = 1 ORDER BY is_default DESC, sort_order ASC, id ASC"
                            ).fetchall()
                            if int(r["id"]) in unlocked_ids
                        ]
                        if not accs:
                            self._send_json({
                                "ok": True,
                                "account_id": "all",
                                "folder": folder,
                                "total": 0,
                                "offset": off,
                                "limit": lim,
                                "messages": [],
                                "errors": [],
                                "latency_ms": 0.0,
                                "telemetry": email_get_ram_telemetry(),
                            })
                            return
                        merged: list[dict[str, Any]] = []
                        errors: list[dict[str, Any]] = []
                        total_all = 0
                        max_ms = 0.0
                        for a in accs:
                            try:
                                r = email_fetch_messages(a, folder=folder, search=search, filter_mode=fmode, limit=min(50, lim + off), offset=0, force=force)
                                merged.extend(r.get("messages") or [])
                                total_all += int(r.get("total") or 0)
                                max_ms = max(max_ms, float(r.get("latency_ms") or 0.0))
                            except Exception as exc:
                                errors.append({"account_id": a["id"], "label": a.get("label") or a.get("email_address"), "error": str(exc)})
                        merged.sort(key=lambda m: float(m.get("date_ts") or 0.0), reverse=True)
                        page_slice = merged[off : off + lim]
                        self._send_json({
                            "ok": True,
                            "account_id": "all",
                            "folder": folder,
                            "total": total_all,
                            "offset": off,
                            "limit": lim,
                            "messages": page_slice,
                            "errors": errors,
                            "latency_ms": round(max_ms, 1),
                            "telemetry": email_get_ram_telemetry(),
                        })
                        return
                    aid = _to_int(raw_aid)
                    row = conn.execute("SELECT * FROM email_accounts WHERE id = ?", (aid,)).fetchone() if aid else None
                    if not row:
                        self._send_error("Email account not found", 404)
                        return
                    try:
                        res = email_fetch_messages(dict(row), folder=folder, search=search, filter_mode=fmode, limit=lim, offset=off, force=force)
                        res["telemetry"] = email_get_ram_telemetry()
                        self._send_json(res)
                    except PermissionError as exc:
                        self._send_error(str(exc), 403)
                    return

                if path == "/api/email/message":
                    aid = _to_int(qs.get("account_id"))
                    uid = (qs.get("uid") or "").strip()
                    folder = (qs.get("folder") or "INBOX").strip()
                    mark_read = qs.get("mark_read", "1") not in ("0", "false", "no")
                    row = conn.execute("SELECT * FROM email_accounts WHERE id = ?", (aid,)).fetchone() if aid else None
                    if not row:
                        self._send_error("Email account not found", 404)
                        return
                    try:
                        self._send_json(email_fetch_message_detail(dict(row), folder=folder, uid=uid, mark_read=mark_read))
                    except PermissionError as exc:
                        self._send_error(str(exc), 403)
                    except FileNotFoundError as exc:
                        self._send_error(str(exc), 404)
                    return

                if path == "/api/email/attachment":
                    aid = _to_int(qs.get("account_id"))
                    uid = (qs.get("uid") or "").strip()
                    folder = (qs.get("folder") or "INBOX").strip()
                    part_idx = _to_int(qs.get("part"), 0) or 0
                    row = conn.execute("SELECT * FROM email_accounts WHERE id = ?", (aid,)).fetchone() if aid else None
                    if not row:
                        self._send_error("Email account not found", 404)
                        return
                    try:
                        fname, ctype, payload = email_fetch_attachment_bytes(dict(row), folder=folder, uid=uid, part_index=part_idx)
                    except PermissionError as exc:
                        self._send_error(str(exc), 403)
                        return
                    except FileNotFoundError as exc:
                        self._send_error(str(exc), 404)
                        return
                    safe_name = re.sub(r'[^A-Za-z0-9._ -]+', '_', fname or "attachment").strip() or "attachment"
                    self.send_response(200)
                    self.send_header("Content-Type", ctype if "/" in (ctype or "") else "application/octet-stream")
                    self.send_header("Content-Disposition", f'attachment; filename="{safe_name}"')
                    self.send_header("Content-Length", str(len(payload)))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    self.wfile.write(payload)
                    return

                if path == "/api/email/raw":
                    aid = _to_int(qs.get("account_id"))
                    uid = (qs.get("uid") or "").strip()
                    folder = (qs.get("folder") or "INBOX").strip()
                    row = conn.execute("SELECT * FROM email_accounts WHERE id = ?", (aid,)).fetchone() if aid else None
                    if not row:
                        self._send_error("Email account not found", 404)
                        return
                    try:
                        fname, raw_bytes = email_fetch_raw_eml(dict(row), folder=folder, uid=uid)
                    except PermissionError as exc:
                        self._send_error(str(exc), 403)
                        return
                    except FileNotFoundError as exc:
                        self._send_error(str(exc), 404)
                        return
                    self.send_response(200)
                    self.send_header("Content-Type", "message/rfc822")
                    self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                    self.send_header("Content-Length", str(len(raw_bytes)))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    self.wfile.write(raw_bytes)
                    return

                if path == "/api/email/export":
                    aid = _to_int(qs.get("account_id"))
                    folder = (qs.get("folder") or "INBOX").strip()
                    fmt = (qs.get("format") or "mbox").strip().lower()
                    lim_raw = qs.get("limit")
                    lim = 200 if lim_raw in (None, "") else (_to_int(lim_raw, 200) or 0)
                    uids_raw = (qs.get("uids") or "").strip()
                    uids = [u.strip() for u in uids_raw.split(",") if u.strip()] if uids_raw else None
                    inc_ts = qs.get("include_trash_spam", "0") in ("1", "true", "yes")
                    row = conn.execute("SELECT * FROM email_accounts WHERE id = ?", (aid,)).fetchone() if aid else None
                    if not row:
                        self._send_error("Email account not found", 404)
                        return
                    try:
                        fname, ctype, data_bytes, cnt = email_export_messages_archive(
                            dict(row),
                            folder=folder,
                            fmt=fmt,
                            limit=lim,
                            uids=uids,
                            include_trash_spam=inc_ts,
                        )
                    except PermissionError as exc:
                        self._send_error(str(exc), 403)
                        return
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                        return
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                    self.send_header("Content-Length", str(len(data_bytes)))
                    self.send_header("X-LifeLedger-Exported-Count", str(cnt))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    self.wfile.write(data_bytes)
                    return

                if path == "/api/system/log":
                    log_path = DATA_DIR / "pulse-finance.log"
                    data = log_path.read_bytes() if log_path.exists() else b"No log entries yet.\n"
                    self.send_response(200)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Disposition", 'attachment; filename="pulse-finance.log"')
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

            self._send_error("Not found", 404)
        except Exception as exc:
            traceback.print_exc()
            self._send_error(str(exc), 500)

    def do_POST(self) -> None:
        if not self._check_local_host_and_origin(require_same_origin=True):
            return
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json()
            if path.startswith("/api/plugins/"):
                self._handle_plugins("POST", path, {}, body)
                return
            with get_conn() as conn:
                if path == "/api/locks/settings":
                    cfg = update_protection_settings(conn, body)
                    self._send_json({"ok": True, "settings": cfg})
                    return

                m_jmupd = re.fullmatch(r"/api/joint/members/(\d+)", path)
                if m_jmupd:
                    try:
                        mem = joint_update_member(conn, int(m_jmupd.group(1)), body)
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "member": mem, "summary": compute_joint_summary(conn)})
                    return

                if path == "/api/settings":
                    self._send_json(update_settings(body))
                    return

                if path == "/api/plaid/config":
                    update_plaid_config(body)
                    self._send_json(get_public_plaid_status(conn))
                    return
                m_pa = re.fullmatch(r"/api/plaid/accounts/(\d+)", path)
                if m_pa:
                    res = update_plaid_account(conn, int(m_pa.group(1)), body)
                    self._send_json(res, 200 if res.get("ok") else 404)
                    return
                if path == "/api/teller/config":
                    update_teller_config(body)
                    self._send_json(get_public_teller_status(conn))
                    return

                m_tenr_put = re.fullmatch(r"/api/teller/enrollments/(\d+)", path)
                if m_tenr_put:
                    try:
                        res = teller_update_enrollment(conn, int(m_tenr_put.group(1)), body)
                        self._send_json(res, 200 if res.get("ok") else 404)
                    except TellerError as te:
                        self._send_json({"ok": False, "error": str(te), "needs_relink": te.needs_relink}, te.status or 400)
                    return

                m_ta = re.fullmatch(r"/api/teller/accounts/(\d+)", path)
                if m_ta:
                    res = update_teller_account(conn, int(m_ta.group(1)), body)
                    self._send_json(res, 200 if res.get("ok") else 404)
                    return

                if path == "/api/system/reset-settings":
                    self._send_json(reset_default_settings())
                    return

                if path == "/api/system/update-from-zip":
                    res = apply_update_zip_base64(body.get("zip_base64") or "")
                    self._send_json(res, 200)
                    return

                if path == "/api/categories":
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Category name is required")
                        return
                    try:
                        cur = conn.execute(
                            """INSERT INTO categories (name, icon, color_hex, cat_group, is_fixed, weekly_budget, notes, is_system)
                            VALUES (?, ?, ?, ?, ?, ?, ?, 0)""",
                            (
                                name,
                                (body.get("icon") or "🏷").strip()[:8],
                                body.get("color_hex") or "#3b82f6",
                                (body.get("cat_group") or "spending").lower(),
                                1 if body.get("is_fixed") in (True, 1, "1", "true", "on") else 0,
                                _to_float(body.get("weekly_budget")) if body.get("weekly_budget") not in (None, "") else None,
                                (body.get("notes") or "").strip(),
                            ),
                        )
                        if body.get("weekly_budget") not in (None, "") and _to_float(body.get("weekly_budget")) > 0:
                            conn.execute(
                                "INSERT INTO budgets (category, weekly_limit) VALUES (?, ?) ON CONFLICT(category) DO UPDATE SET weekly_limit=excluded.weekly_limit",
                                (name, round(_to_float(body.get("weekly_budget")), 2)),
                            )
                        conn.commit()
                        self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    except Exception as exc:
                        self._send_error(f"Could not add category (name must be unique): {exc}", 400)
                    return

                if path == "/api/rules/apply-all":
                    res = apply_rules_safe(
                        conn,
                        only_uncategorized=bool(body.get("only_uncategorized", False)),
                        respect_manual=bool(body.get("respect_manual", True)),
                        include_learned=bool(body.get("include_learned", False)),
                        min_confidence=str(body.get("min_confidence") or "medium"),
                        dry_run=bool(body.get("dry_run", False)),
                    )
                    self._send_json(res)
                    return

                if path == "/api/budget-plan/lines":
                    try:
                        row = upsert_budget_line(conn, body)
                        self._send_json({"ok": True, "line": row, "id": row.get("id")}, 201)
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                    return

                m_bl_ov = re.fullmatch(r"/api/budget-plan/lines/(\d+)/override", path)
                if m_bl_ov:
                    try:
                        res = set_month_override(conn, int(m_bl_ov.group(1)), str(body.get("ym") or ""), body.get("amount"))
                        self._send_json(res)
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/budget-plan/sync-sources":
                    kind = str(body.get("kind") or "all").strip().lower()
                    self._send_json(sync_sources_into_budget(conn, kind))
                    return

                if path == "/api/budget-plan/import/preview":
                    import base64 as _b64
                    raw_b64 = str(body.get("data_base64") or "").strip()
                    fname = str(body.get("filename") or "budget.xlsx").strip()[:120]
                    if not raw_b64:
                        self._send_error("No Excel file data provided.", 400)
                        return
                    try:
                        if "," in raw_b64 and raw_b64.startswith("data:"):
                            raw_b64 = raw_b64.split(",", 1)[1]
                        xlsx_bytes = _b64.b64decode(raw_b64)
                        self._send_json(preview_xlsx_import(conn, xlsx_bytes, fname))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/budget-plan/import/commit":
                    try:
                        self._send_json(commit_xlsx_import(conn, body))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                m_tx_asg = re.fullmatch(r"/api/transactions/(\d+)/assign", path)
                if m_tx_asg:
                    try:
                        bl_raw = body.get("budget_line_id")
                        bl_id = int(bl_raw) if str(bl_raw or "").isdigit() else None
                        res = assign_transaction_and_learn(
                            conn,
                            int(m_tx_asg.group(1)),
                            category=str(body.get("category") or ""),
                            budget_line_id=bl_id,
                            remember_rule=bool(body.get("remember_rule", False)),
                            match_type=str(body.get("match_type") or "contains"),
                            pattern=str(body.get("pattern") or ""),
                            apply_similar=bool(body.get("apply_similar", False)),
                        )
                        self._send_json(res)
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/system/client-error":
                    msg = str(body.get("message") or "").strip()[:1000]
                    stack = str(body.get("stack") or "").strip()[:2000]
                    ctx = str(body.get("context") or "client").strip()[:80]
                    try:
                        DATA_DIR.mkdir(parents=True, exist_ok=True)
                        with (DATA_DIR / "pulse-finance.log").open("a", encoding="utf-8") as lf:
                            lf.write(f"[CLIENT {dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] ({ctx}) {msg}\n")
                            if stack:
                                lf.write(stack + "\n")
                    except Exception:
                        pass
                    self._send_json({"ok": True})
                    return

                if path == "/api/system/restart":
                    import os, subprocess, sys, threading
                    host, port = self.server.server_address[:2]
                    self._send_json({"ok": True, "restarting": True, "host": host, "port": port})

                    def _do_restart() -> None:
                        import time
                        time.sleep(0.45)
                        cmd = [sys.executable, str(PROJECT_ROOT / "app.py"), "--host", str(host), "--port", str(port), "--no-browser"]
                        if os.name == "posix":
                            try:
                                os.chdir(str(PROJECT_ROOT))
                                os.execv(sys.executable, cmd)
                            except Exception:
                                pass
                        try:
                            import subprocess
                            pkw: dict[str, Any] = {
                                "cwd": str(PROJECT_ROOT),
                                "stdout": subprocess.DEVNULL,
                                "stderr": subprocess.DEVNULL,
                                "start_new_session": True,
                            }
                            if os.name == "nt":
                                pkw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
                            subprocess.Popen(cmd, **pkw)
                        except Exception:
                            pass
                        os._exit(0)

                    threading.Thread(target=_do_restart, daemon=True).start()
                    return

                if path == "/api/system/shutdown":
                    import os, threading
                    self._send_json({"ok": True, "shutting_down": True, "message": "LifeLedger is shutting down completely."})

                    def _do_shutdown() -> None:
                        import time
                        time.sleep(0.35)
                        try:
                            self.server.shutdown()
                            self.server.server_close()
                        except Exception:
                            pass
                        os._exit(0)

                    threading.Thread(target=_do_shutdown, daemon=True).start()
                    return

                if path == "/api/system/apply-category-pack":
                    try:
                        pid = str(body.get("pack_id") or "advanced")
                        rep = bool(body.get("replace", False))
                        res = apply_category_pack(conn, pid, replace=rep)
                        conn.commit()
                        self._send_json(res)
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/401k/contributions":
                    cur = conn.execute(
                        """INSERT INTO four01k_contributions (
                            date, account_id, employee_pretax, employee_roth, employer_match,
                            employer_profit_share, fees, pay_period_salary, notes
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            (body.get("date") or dt.date.today().isoformat())[:10],
                            _to_int(body.get("account_id")),
                            round(_to_float(body.get("employee_pretax")), 2),
                            round(_to_float(body.get("employee_roth")), 2),
                            round(_to_float(body.get("employer_match")), 2),
                            round(_to_float(body.get("employer_profit_share")), 2),
                            round(_to_float(body.get("fees")), 2),
                            round(_to_float(body.get("pay_period_salary")), 2),
                            str(body.get("notes") or "")[:240],
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid}, 201)
                    return

                if path == "/api/401k/holdings":
                    tkr = str(body.get("ticker") or "").strip().upper()[:24]
                    if not tkr:
                        self._send_error("Ticker / Fund symbol is required")
                        return
                    sh = _to_float(body.get("shares"))
                    pr = _to_float(body.get("price"))
                    bal = _to_float(body.get("balance"))
                    if bal <= 0 and sh > 0 and pr > 0:
                        bal = sh * pr
                    cur = conn.execute(
                        """INSERT INTO four01k_holdings (
                            ticker, name, asset_class, shares, price, balance, expense_ratio, target_pct, notes
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            tkr,
                            str(body.get("name") or tkr).strip()[:96],
                            str(body.get("asset_class") or "US Equity")[:40],
                            round(sh, 4),
                            round(pr, 4),
                            round(bal, 2),
                            round(_to_float(body.get("expense_ratio"), 0.05), 4),
                            round(_to_float(body.get("target_pct")), 2),
                            str(body.get("notes") or "")[:240],
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid}, 201)
                    return

                if path == "/api/401k/import":
                    try:
                        raw = str(body.get("content") or "")
                        fkind = str(body.get("kind") or "auto")
                        mode = str(body.get("mode") or "preview")
                        parsed_imp = parse_401k_import(raw, force_kind=fkind)
                        if mode == "commit":
                            inserted = 0
                            if parsed_imp["kind"] == "holdings":
                                if bool(body.get("replace_existing", False)):
                                    conn.execute("DELETE FROM four01k_holdings")
                                for r in parsed_imp["rows"]:
                                    conn.execute(
                                        """INSERT INTO four01k_holdings (ticker, name, asset_class, shares, price, balance, expense_ratio, target_pct, notes)
                                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Imported')""",
                                        (r["ticker"], r["name"], r["asset_class"], r["shares"], r["price"], r["balance"], r["expense_ratio"], r["target_pct"]),
                                    )
                                    inserted += 1
                            else:
                                for r in parsed_imp["rows"]:
                                    conn.execute(
                                        """INSERT INTO four01k_contributions (date, employee_pretax, employee_roth, employer_match, employer_profit_share, fees, notes)
                                           VALUES (?, ?, ?, ?, ?, ?, ?)""",
                                        (r["date"], r["employee_pretax"], r["employee_roth"], r["employer_match"], r["employer_profit_share"], r["fees"], r["notes"]),
                                    )
                                    inserted += 1
                            conn.commit()
                            parsed_imp["inserted"] = inserted
                        self._send_json(parsed_imp)
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/data/clear":
                    clear_all_data(reset_demo_flag=True)
                    self._send_json({"ok": True})
                    return

                if path == "/api/data/remove-sample":
                    try:
                        self._send_json(remove_sample_rows(backup=bool(body.get("backup", True))))
                    except Exception as exc:
                        self._send_error(str(exc), 500)
                    return

                if path == "/api/data/seed-demo":
                    try:
                        seed_demo_data()
                        self._send_json({"ok": True})
                    except FileNotFoundError as exc:
                        self._send_error(str(exc), 404)
                    return

                if path == "/api/spark/import-stride-preview":
                    raw = body.get("content") or ""
                    filt = body.get("filter_purpose") or "all"
                    try:
                        self._send_json(preview_stride_import(conn, raw, filter_purpose=filt))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/spark/import-stride-commit":
                    try:
                        res = commit_stride_import(
                            conn,
                            body.get("weeks") or [],
                            mode=body.get("mode") or "add",
                            source_label=body.get("source_label") or "Stride import",
                        )
                        self._send_json(res)
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/reminder-lists":
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("List name is required")
                        return
                    dup = conn.execute(
                        "SELECT id FROM reminder_lists WHERE lower(trim(name)) = lower(trim(?))", (name[:60],)
                    ).fetchone()
                    if dup:
                        self._send_error(f"A list named '{name[:60]}' already exists.", 409)
                        return
                    next_sort = int(conn.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 FROM reminder_lists").fetchone()[0])
                    cur = conn.execute(
                        "INSERT INTO reminder_lists (name, icon, color_hex, sort_order) VALUES (?, ?, ?, ?)",
                        (name[:60], (body.get("icon") or "📋")[:16], (body.get("color_hex") or "#3b82f6")[:16], _to_int(body.get("sort_order"), next_sort) or next_sort),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/reminders":
                    title = (body.get("title") or "").strip()
                    if not title:
                        self._send_error("Reminder title is required")
                        return
                    subtasks = body.get("subtasks") if isinstance(body.get("subtasks"), list) else []
                    cur = conn.execute(
                        """INSERT INTO reminders (
                            list_id, title, notes, due_date, due_time, priority, is_flagged,
                            repeat_rule, tags, subtasks_json, url, location, est_minutes, snoozed_until, alert_offset, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            _to_int(body.get("list_id")),
                            title[:200],
                            (body.get("notes") or "").strip(),
                            (body.get("due_date") or "").strip(),
                            (body.get("due_time") or "").strip(),
                            max(0, min(4, _to_int(body.get("priority"), 0) or 0)),
                            1 if body.get("is_flagged") in (True, 1, "1", "true", "on") else 0,
                            (body.get("repeat_rule") or "").strip().lower(),
                            (body.get("tags") or "").strip(),
                            json.dumps(subtasks),
                            (body.get("url") or "").strip(),
                            (body.get("location") or "").strip(),
                            _to_int(body.get("est_minutes")),
                            (body.get("snoozed_until") or "").strip(),
                            _clean_alert_offset(body.get("alert_offset")),
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/reminders/clear-completed":
                    cur = conn.execute("DELETE FROM reminders WHERE is_completed = 1")
                    conn.commit()
                    self._send_json({"ok": True, "deleted": cur.rowcount})
                    return

                if path.startswith("/api/ai/"):
                    st_ai = get_settings(conn)
                    if not _ai_enabled(st_ai):
                        self._send_json(
                            {"ok": False, "disabled": True, "error": "The AI Assistant is turned off. Turn it on in Settings → App & System → AI Assistant."},
                            status=403,
                        )
                        return
                    from . import ai_integration as ai_mod
                    ai_mod.ensure_ai_tables(conn)
                    try:
                        if path == "/api/ai/config":
                            self._send_json(ai_mod.save_ai_config(body or {}))
                            return
                        if path == "/api/ai/hardware/calc":
                            b = body or {}
                            res_c = ai_mod.calculate_llm_fit(
                                ram_gb=float(b.get("ram_gb") or 16),
                                vram_gb=float(b.get("vram_gb") or 0),
                                cpu_cores=int(b.get("cpu_cores") or 8),
                                has_gpu=bool(b.get("has_gpu")),
                                is_apple_silicon=bool(b.get("is_apple_silicon")),
                                use_case=str(b.get("use_case") or "balanced"),
                            )
                            self._send_json({"ok": True, **res_c})
                            return
                        if path == "/api/ai/ollama/install":
                            self._send_json(ai_mod.start_ollama_install(confirmed=bool((body or {}).get("confirmed"))))
                            return
                        if path == "/api/ai/ollama/start":
                            self._send_json(ai_mod.start_ollama_server())
                            return
                        if path == "/api/ai/ollama/unload":
                            u_ovr = str(body.get("url") or st_ai.get("ai_ollama_url") or "http://127.0.0.1:11434").strip()
                            self._send_json(ai_mod.unload_ollama_model(str(body.get("model") or ""), u_ovr))
                            return
                        if path == "/api/ai/ollama/delete":
                            u_del = str(body.get("url") or st_ai.get("ai_ollama_url") or "http://127.0.0.1:11434").strip()
                            self._send_json(ai_mod.delete_ollama_model(str(body.get("model") or ""), u_del))
                            return
                        if path == "/api/ai/ollama/pull":
                            b = body or {}
                            url_p = str(b.get("url") or st_ai.get("ai_ollama_url") or "http://127.0.0.1:11434").strip()
                            self._send_json(ai_mod.start_model_pull(str(b.get("model") or ""), url_p))
                            return
                        if path == "/api/ai/test":
                            prov_o = str((body or {}).get("provider") or "").strip() or None
                            self._send_json(ai_mod.test_provider_connection(st_ai, provider_override=prov_o))
                            return
                        if path == "/api/ai/context-preview":
                            p_txt = str((body or {}).get("prompt") or "")
                            ctx_txt, manifest = ai_mod.build_context(conn, st_ai, user_prompt=p_txt)
                            self._send_json({"ok": True, "manifest": manifest, "preview": ctx_txt[:4500]})
                            return
                        if path == "/api/ai/conversations":
                            title = str((body or {}).get("title") or "New Chat").strip()[:80]
                            prov = st_ai.get("ai_active_provider") or "ollama"
                            mdl = st_ai.get(f"ai_{prov if prov != 'openai_compat' else 'openai'}_model") or ""
                            cur = conn.execute("INSERT INTO ai_conversations (title, provider, model) VALUES (?, ?, ?)", (title, prov, mdl))
                            conn.commit()
                            cid = int(cur.lastrowid)
                            self._send_json({"ok": True, "conversation": dict(conn.execute("SELECT * FROM ai_conversations WHERE id = ?", (cid,)).fetchone())}, 201)
                            return
                        m_ai_cdel = re.fullmatch(r"/api/ai/conversations/(\d+)/delete", path)
                        if m_ai_cdel:
                            conn.execute("DELETE FROM ai_conversations WHERE id = ?", (int(m_ai_cdel.group(1)),))
                            conn.commit()
                            self._send_json({"ok": True})
                            return
                        if path == "/api/ai/chat/stream":
                            self._stream_ai_chat(ai_mod, conn, body or {})
                            return
                        if path == "/api/ai/chat":
                            self._send_json(ai_mod.run_chat_turn(conn, body or {}))
                            return
                        if path == "/api/ai/tool_approval":
                            cid_tok = str((body or {}).get("call_id") or "").strip()
                            allow = bool((body or {}).get("allow"))
                            found = ai_mod.resolve_tool_approval(cid_tok, allow)
                            self._send_json({"ok": found, "call_id": cid_tok, "allow": allow}, 200 if found else 404)
                            return
                        m_ai_edit = re.fullmatch(r"/api/ai/actions/(\d+)/edit", path)
                        if m_ai_edit:
                            aid = int(m_ai_edit.group(1))
                            p_obj = (body or {}).get("payload")
                            if not isinstance(p_obj, dict):
                                self._send_error("payload must be a JSON object.", 400)
                                return
                            cur_row = conn.execute("SELECT action_type, target_table FROM ai_pending_actions WHERE id = ? AND status = 'pending'", (aid,)).fetchone()
                            if cur_row:
                                b_reason = ai_mod.check_hard_boundary(cur_row["action_type"], cur_row["target_table"], p_obj)
                                if b_reason:
                                    ai_mod.log_blocked_action(conn, cur_row["action_type"], cur_row["target_table"], f"Edited action #{aid}", b_reason, pending_action_id=aid)
                                    conn.commit()
                                    self._send_error(b_reason, 400)
                                    return
                            conn.execute(
                                "UPDATE ai_pending_actions SET payload_json = ? WHERE id = ? AND status = 'pending'",
                                (json.dumps(p_obj), aid),
                            )
                            conn.commit()
                            r_a = conn.execute("SELECT * FROM ai_pending_actions WHERE id = ?", (aid,)).fetchone()
                            self._send_json({"ok": bool(r_a), "action": dict(r_a) if r_a else None})
                            return
                        m_ai_app = re.fullmatch(r"/api/ai/actions/(\d+)/approve", path)
                        if m_ai_app:
                            res_b = ai_mod.commit_actions_batch(conn, [int(m_ai_app.group(1))], committed_by="user_approved")
                            self._send_json(res_b, 200 if res_b.get("ok") else 400)
                            return
                        m_ai_rej = re.fullmatch(r"/api/ai/actions/(\d+)/reject", path)
                        if m_ai_rej:
                            reason = str((body or {}).get("reason") or "").strip()[:240]
                            now_iso = dt.datetime.now().isoformat(timespec="seconds")
                            conn.execute(
                                "UPDATE ai_pending_actions SET status = 'rejected', reject_reason = ?, resolved_at = ? WHERE id = ? AND status = 'pending'",
                                (reason, now_iso, int(m_ai_rej.group(1))),
                            )
                            conn.commit()
                            self._send_json({"ok": True})
                            return
                        if path == "/api/ai/actions/approve-batch":
                            raw_ids = (body or {}).get("action_ids") or []
                            ids = [int(x) for x in raw_ids if str(x).isdigit()]
                            res_b = ai_mod.commit_actions_batch(conn, ids, committed_by="user_approved")
                            self._send_json(res_b, 200 if res_b.get("ok") else 400)
                            return
                        if path == "/api/ai/actions/reject-all":
                            now_iso = dt.datetime.now().isoformat(timespec="seconds")
                            conn.execute("UPDATE ai_pending_actions SET status = 'rejected', reject_reason = 'Bulk rejected', resolved_at = ? WHERE status = 'pending'", (now_iso,))
                            conn.commit()
                            self._send_json({"ok": True})
                            return
                        m_ai_undo = re.fullmatch(r"/api/ai/actions/(\d+)/undo", path)
                        if m_ai_undo:
                            self._send_json(ai_mod.undo_logged_action(conn, int(m_ai_undo.group(1))))
                            return
                        if path == "/api/ai/automations":
                            self._send_json(ai_mod.save_automation(conn, body or {}))
                            return
                        m_ai_auto_run = re.fullmatch(r"/api/ai/automations/(\d+)/run", path)
                        if m_ai_auto_run:
                            self._send_json(ai_mod.run_automation(conn, int(m_ai_auto_run.group(1))))
                            return
                        m_ai_auto_del = re.fullmatch(r"/api/ai/automations/(\d+)/delete", path)
                        if m_ai_auto_del:
                            conn.execute("DELETE FROM ai_automations WHERE id = ?", (int(m_ai_auto_del.group(1)),))
                            conn.commit()
                            self._send_json({"ok": True})
                            return
                        if path == "/api/ai/backup/now":
                            self._send_json(ai_mod.run_auto_backup(reason="pre-ai-manual", force=True))
                            return
                        if path == "/api/ai/backup/restore":
                            self._send_json(ai_mod.restore_ai_backup_file(str((body or {}).get("filename") or "")))
                            return
                        self._send_error("Unknown AI endpoint.", 404)
                        return
                    except (ValueError, RuntimeError, FileNotFoundError) as exc:
                        self._send_error(str(exc), 400)
                        return

                if path == "/api/backups/run":
                    try:
                        res = run_auto_backup(reason=body.get("reason") or "manual", force=True)
                        self._send_json(res)
                    except Exception as exc:
                        self._send_error(str(exc), 500)
                    return

                m_bres = re.fullmatch(r"/api/backups/restore/([a-zA-Z0-9._-]+\.json)", path)
                if m_bres:
                    try:
                        payload = read_backup_payload(m_bres.group(1))
                        self._send_json(restore_full_backup(payload))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/lockdown/engage":
                    try:
                        self._send_json(engage_lockdown(body))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/lockdown/unlock":
                    try:
                        self._send_json(unlock_lockdown(body.get("payload") or {}, keep_enabled=True))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/notifications/test":
                    res = send_desktop_notification("LifeLedger Test Notification", "Desktop push notifications are working!")
                    self._send_json(res)
                    return

                if path == "/api/notifications/check-now":
                    self._send_json(check_and_send_notifications(force=True))
                    return

                if path == "/api/easter-egg/gulp":
                    cur_settings = get_settings(conn)
                    if str(cur_settings.get("gulp_easter_egg_enabled") or "false").lower() != "true":
                        self._send_error("Easter egg module is disabled. Enable it in Developer Settings first.", 403)
                        return
                    try:
                        prev_count = int(cur_settings.get("dih_sucked_count") or 0)
                    except (TypeError, ValueError):
                        prev_count = 0
                    new_count = max(0, prev_count) + 1
                    update_settings({"dih_sucked_count": str(new_count)})
                    notif_res = send_desktop_notification("LifeLedger", "*gulp gulp gulp*")
                    self._send_json({
                        "ok": True,
                        "count": new_count,
                        "message": "*gulp gulp gulp*",
                        "notification": notif_res,
                    })
                    return

                if path == "/api/dev/sql":
                    if get_settings(conn).get("dev_everything_tab_enabled") != "true":
                        self._send_error("Developer SQL Runner is disabled. Enable 'Everything Tab & SQL' in Developer Mode.", 403)
                        return
                    import sqlite3 as _sq, time as _time
                    from .db import DB_PATH
                    sql = str(body.get("sql") or "").strip()
                    if not sql:
                        self._send_error("Enter a SQL query.", 400)
                        return
                    first_tok = sql.lstrip("(\n\t ").split()[0].upper() if sql.strip() else ""
                    if first_tok not in ("SELECT", "PRAGMA", "WITH", "EXPLAIN"):
                        self._send_error("Developer SQL Runner is strictly read-only (SELECT / PRAGMA / WITH / EXPLAIN only).", 400)
                        return
                    t0 = _time.perf_counter()
                    ro_uri = f"file:{DB_PATH.resolve()}?mode=ro"
                    ro_conn = _sq.connect(ro_uri, uri=True, timeout=5)
                    ro_conn.row_factory = _sq.Row
                    try:
                        cur = ro_conn.execute(sql)
                        cols = [d[0] for d in (cur.description or [])]
                        raw_rows = cur.fetchmany(200)
                        rows = []
                        for r in raw_rows:
                            vals = []
                            for v in r:
                                if isinstance(v, (bytes, bytearray)):
                                    vals.append(f"<BLOB {len(v)}B>")
                                elif isinstance(v, str) and len(v) > 220:
                                    vals.append(v[:220] + "…")
                                else:
                                    vals.append(v)
                            rows.append(vals)
                        ms = round((_time.perf_counter() - t0) * 1000, 2)
                        self._send_json({"ok": True, "columns": cols, "rows": rows, "row_count": len(rows), "capped": len(rows) == 200, "elapsed_ms": ms})
                    finally:
                        ro_conn.close()
                    return

                if path == "/api/notifications/clear-dedup":
                    clear_sent_keys()
                    self._send_json({"ok": True, "message": "Cleared today's notification dedup keys."})
                    return

                if path == "/api/icons/upload":
                    import base64
                    raw_name = str(body.get("filename") or "icon.png").strip()
                    safe_base = re.sub(r"[^a-zA-Z0-9._-]+", "_", Path(raw_name).name)
                    ext = Path(safe_base).suffix.lower()
                    if ext not in (".png", ".svg", ".webp", ".jpg", ".jpeg"):
                        self._send_error("Unsupported icon format. Use PNG, SVG, WebP, or JPG.", 400)
                        return
                    b64 = str(body.get("data_base64") or "").strip()
                    if "," in b64:
                        b64 = b64.split(",", 1)[1]
                    try:
                        img_bytes = base64.b64decode(b64)
                    except Exception:
                        self._send_error("Invalid image data.", 400)
                        return
                    if not img_bytes or len(img_bytes) > 512 * 1024:
                        self._send_error("Icon must be between 1 byte and 512 KB.", 400)
                        return
                    ic_dir = DATA_DIR / "custom_icons"
                    ic_dir.mkdir(parents=True, exist_ok=True)
                    out_name = safe_base
                    out_path = ic_dir / out_name
                    stem = Path(safe_base).stem
                    idx = 1
                    while out_path.exists():
                        out_name = f"{stem}_{idx}{ext}"
                        out_path = ic_dir / out_name
                        idx += 1
                    out_path.write_bytes(img_bytes)
                    self._send_json({
                        "ok": True,
                        "filename": out_name,
                        "url": f"/api/icons/{out_name}",
                        "size_kb": round(len(img_bytes) / 1024.0, 1),
                    }, 201)
                    return

                if path == "/api/time-off":
                    job_id = _to_int(body.get("job_id"))
                    jrow = conn.execute("SELECT name, hourly_rate FROM jobs WHERE id = ?", (job_id,)).fetchone() if job_id else None
                    job_name = (body.get("job_name") or (jrow["name"] if jrow else "All Jobs")).strip()
                    rate = _to_float(body.get("hourly_rate")) or (_to_float(jrow["hourly_rate"]) if jrow else 0.0)
                    sd = str(body.get("start_date") or dt.date.today().isoformat())[:10]
                    ed = str(body.get("end_date") or sd)[:10]
                    if ed < sd:
                        ed = sd
                    status = str(body.get("status") or "pending").lower()
                    if status not in ("pending", "approved", "declined", "cancelled"):
                        status = "pending"
                    cur = conn.execute(
                        """INSERT INTO work_time_off (
                            job_id, job_name, start_date, end_date, time_off_type,
                            status, paid_hours, hourly_rate, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            job_id,
                            job_name,
                            sd,
                            ed,
                            (body.get("time_off_type") or "PTO").strip(),
                            status,
                            _to_float(body.get("paid_hours")),
                            rate,
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/system/autostart":
                    try:
                        if "mode" in body:
                            self._send_json(set_autostart_mode(str(body.get("mode") or "off")))
                        else:
                            en = body.get("enabled") in (True, 1, "1", "true", "on")
                            self._send_json(set_autostart(en))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/system/widgets/config":
                    try:
                        saved = save_widget_config(conn, body if isinstance(body, dict) else {})
                        self._send_json({"ok": True, "config": saved, "summary": compute_widget_summary(conn)})
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/system/kde-widget":
                    try:
                        act = str(body.get("action") or "install").strip().lower()
                        wid = str(body.get("widget_id") or "all").strip()
                        if act == "uninstall" or act == "remove":
                            res = uninstall_kde_widget(wid)
                        else:
                            res = install_kde_widget(wid)
                        self._send_json(res, 200 if res.get("ok") else 400)
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/system/rainmeter-widget":
                    try:
                        act = str(body.get("action") or "install").strip().lower()
                        if act == "uninstall" or act == "remove":
                            res = uninstall_rainmeter_widget()
                        else:
                            res = install_rainmeter_widget()
                        self._send_json(res, 200 if res.get("ok") else 400)
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/widget/reminder-toggle":
                    try:
                        rid = _to_int(body.get("id"))
                        if not rid:
                            self._send_error("Missing reminder id", 400)
                            return
                        done = 1 if body.get("is_completed", True) not in (False, 0, "0", "false") else 0
                        comp_at = dt.datetime.now().isoformat(timespec="seconds") if done else None
                        conn.execute(
                            "UPDATE reminders SET is_completed = ?, completed_at = ?, updated_at = datetime('now') WHERE id = ?",
                            (done, comp_at, rid),
                        )
                        conn.commit()
                        self._send_json({"ok": True, "id": rid, "is_completed": bool(done)})
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/app-icon/apply":
                    try:
                        st_cfg = get_settings(conn)
                        mode = str(body.get("mode") or st_cfg.get("app_icon_mode") or "theme")
                        preset = str(body.get("preset_id") or st_cfg.get("app_icon_preset") or "default")
                        theme = str(body.get("theme") or st_cfg.get("theme") or "dark")
                        custom_url = str(body.get("custom_data_url") or "")
                        res = apply_app_icon(mode=mode, preset_id=preset, theme=theme, custom_data_url=custom_url)
                        conn.execute(
                            "INSERT INTO settings (key, value) VALUES ('app_icon_mode', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                            (res["mode"],),
                        )
                        conn.execute(
                            "INSERT INTO settings (key, value) VALUES ('app_icon_preset', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                            (res["preset_id"],),
                        )
                        conn.commit()
                        self._send_json(res)
                    except (ValueError, TypeError) as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/bug-reports":
                    try:
                        st_cfg = get_settings(conn)
                        if str(st_cfg.get("bug_reporter_enabled") or "false").lower() != "true":
                            self._send_error("Bug reporting is disabled. Enable it in Settings → Bug Reporter first.", 403)
                            return
                        do_fwd = body.get("forward") if "forward" in body else (str(st_cfg.get("bug_reporter_auto_sync") or "true").lower() == "true")
                        rep = create_local_bug_report(conn, body, forward=bool(do_fwd))
                        self._send_json({"ok": True, "report": rep, "synced": rep.get("synced")}, 201)
                    except (ValueError, TypeError) as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/updates/install-git":
                    try:
                        self._send_json(install_git_cli())
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/dev/sql/run":
                    import time as _t
                    st_m = get_settings(conn)
                    if str(st_m.get("dev_everything_tab_enabled") or "false").lower() != "true":
                        self._send_error("Enable Everything / SQL Studio in Settings → Developer Mode first.", 403)
                        return
                    sql_raw = str((body or {}).get("query") or "").strip()
                    allow_writes = bool((body or {}).get("allow_writes"))
                    if not sql_raw:
                        self._send_error("Enter a SQL query to run.", 400)
                        return
                    if len(sql_raw) > 50_000:
                        self._send_error("SQL query too long (max 50,000 chars).", 400)
                        return
                    # Strip leading comments / whitespace to inspect statement verb
                    cleaned_head = re.sub(r"(--[^\n]*(?:\n|$)|/\*[\s\S]*?\*/|\s)+", " ", sql_raw).strip()
                    verb = (cleaned_head.split(" ", 1)[0] if cleaned_head else "").upper()
                    if re.search(r"\b(ATTACH|DETACH|LOAD_EXTENSION)\b", sql_raw, re.IGNORECASE):
                        self._send_error("ATTACH, DETACH, and LOAD_EXTENSION are blocked for database safety.", 400)
                        return
                    read_verbs = {"SELECT", "WITH", "PRAGMA", "EXPLAIN", "VALUES"}
                    pragma_writes = bool(
                        verb == "PRAGMA"
                        and ("=" in sql_raw or re.search(r"\b(WAL_CHECKPOINT|OPTIMIZE|SHRINK_MEMORY|INCREMENTAL_VACUUM|VACUUM)\b", sql_raw, re.IGNORECASE))
                    )
                    is_read = verb in read_verbs and not pragma_writes
                    if not is_read and not allow_writes:
                        self._send_error(f"Write statement '{verb}' blocked in Read-Only mode. Turn on 'Allow Writes (Auto-Backup)' to execute.", 400)
                        return
                    backup_file = ""
                    if not is_read:
                        try:
                            b_res = run_auto_backup(reason="pre-sql-edit", force=True)
                            backup_file = str((b_res or {}).get("filename") or "")
                        except Exception:
                            backup_file = ""
                    t0 = _t.perf_counter()
                    try:
                        # Single-statement safe execution when read-only; executescript/execute when write allowed
                        if is_read:
                            cur = conn.execute(sql_raw)
                            cols = [d[0] for d in (cur.description or [])]
                            raw_rows = cur.fetchmany(501)
                            truncated = len(raw_rows) > 500
                            rows = [[(v.decode("utf-8", errors="replace") if isinstance(v, (bytes, bytearray)) else v) for v in r] for r in raw_rows[:500]]
                            elapsed_ms = round((_t.perf_counter() - t0) * 1000.0, 2)
                            self._send_json({
                                "ok": True, "mode": "read", "columns": cols, "rows": rows,
                                "row_count": len(rows), "truncated": truncated, "elapsed_ms": elapsed_ms,
                                "rows_affected": 0, "backup_file": "",
                            })
                        else:
                            cur = conn.execute(sql_raw)
                            cols = [d[0] for d in (cur.description or [])] if cur.description else []
                            rows = [[(v.decode("utf-8", errors="replace") if isinstance(v, (bytes, bytearray)) else v) for v in r] for r in cur.fetchmany(500)] if cols else []
                            conn.commit()
                            elapsed_ms = round((_t.perf_counter() - t0) * 1000.0, 2)
                            self._send_json({
                                "ok": True, "mode": "write", "columns": cols, "rows": rows,
                                "row_count": len(rows), "truncated": False, "elapsed_ms": elapsed_ms,
                                "rows_affected": max(0, int(cur.rowcount or 0)), "backup_file": backup_file,
                            })
                    except Exception as exc:
                        self._send_error(f"SQL Error: {exc}", 400)
                    return

                if path == "/api/custom-nav/open":
                    cid = str((body or {}).get("id") or "").strip()
                    if not cid:
                        self._send_error("Custom item id required.", 400)
                        return
                    row = conn.execute("SELECT value FROM settings WHERE key = 'sidebar_layout_json'").fetchone()
                    layout = {}
                    if row and row[0]:
                        try:
                            layout = json.loads(row[0]) or {}
                        except Exception:
                            layout = {}
                    c_items = layout.get("custom_items") if isinstance(layout.get("custom_items"), list) else []
                    hit = next((x for x in c_items if isinstance(x, dict) and str(x.get("id")) == cid), None)
                    if not hit:
                        self._send_error("Custom nav item not found.", 404)
                        return
                    kind = str(hit.get("kind") or "url").lower()
                    target = str(hit.get("target") or "").strip()
                    if kind == "file":
                        p = Path(target).expanduser()
                        if not p.exists():
                            self._send_error(f"File not found: {p}", 404)
                            return
                        try:
                            import subprocess as _sp
                            if sys.platform == "win32":
                                os.startfile(str(p))  # type: ignore[attr-defined]
                            elif sys.platform == "darwin":
                                _sp.Popen(["open", str(p)])
                            else:
                                _sp.Popen(["xdg-open", str(p)])
                        except Exception as exc:
                            self._send_error(f"Could not open file: {exc}", 500)
                            return
                        self._send_json({"ok": True, "opened": str(p)})
                        return
                    if not target.lower().startswith(("https://", "http://")):
                        self._send_error("Only http:// and https:// URLs are allowed.", 400)
                        return
                    self._send_json({"ok": True, "url": target})
                    return

                if path == "/api/system/dependencies/install":
                    try:
                        target = str((body or {}).get("target") or "all").strip().lower()
                        self._send_json(install_dependency(target))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/updates/git-init":
                    try:
                        br = (body.get("branch") or "main").strip()
                        allow_b = bool(body.get("allow_beta", False))
                        allow_a = bool(body.get("allow_alpha", False))
                        self._send_json(init_git_repo(branch=br, allow_beta=allow_b, allow_alpha=allow_a))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/updates/github-zip-sync":
                    try:
                        br = (body.get("branch") or "main").strip()
                        allow_b = bool(body.get("allow_beta", False))
                        allow_a = bool(body.get("allow_alpha", False))
                        sha = str(body.get("sha") or "").strip()
                        self._send_json(sync_from_github_zip(branch=br, allow_beta=allow_b, allow_alpha=allow_a, sha=sha))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/updates/git-clean":
                    try:
                        self._send_json(reset_local_code())
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/updates/git-pull":
                    try:
                        self._send_json(pull_latest(branch=body.get("branch"), force_clean=bool(body.get("force_clean"))))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/updates/git-switch":
                    try:
                        self._send_json(switch_branch(body.get("branch") or "", allow_beta=bool(body.get("allow_beta")), allow_alpha=bool(body.get("allow_alpha")), force_clean=bool(body.get("force_clean"))))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/dev/sim/enter":
                    from .db import enter_sim_mode
                    mode_v = str((body or {}).get("mode") or "blank").strip().lower()
                    self._send_json(enter_sim_mode(mode_v))
                    return

                if path == "/api/dev/sim/exit":
                    from .db import exit_sim_mode
                    self._send_json(exit_sim_mode())
                    return

                if path == "/api/sync/config":
                    from .db import is_sim_mode
                    if is_sim_mode():
                        self._send_json({"ok": True, "simulated": True, "connected": False, "message": "Fresh Simulation active — real sync config was NOT modified."})
                        return
                    try:
                        self._send_json(update_sync_config(body))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/sync/base":
                    from .db import is_sim_mode
                    if is_sim_mode():
                        self._send_json({"ok": True, "simulated": True})
                        return
                    try:
                        self._send_json(set_sync_base(body.get("base")))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/sync/logout-local":
                    from .db import is_sim_mode
                    if is_sim_mode():
                        self._send_json({"ok": True, "simulated": True})
                        return
                    try:
                        self._send_json(clear_local_session())
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/sync/relay":
                    from .db import is_sim_mode
                    if is_sim_mode():
                        self._send_error("Cloud sync relay is paused during Fresh Experience Simulation to protect your real account & vault.", 403)
                        return
                    try:
                        res = relay_request(
                            method=str(body.get("method") or "GET"),
                            sync_path=str(body.get("path") or ""),
                            body=body.get("body"),
                            server_url_override=body.get("server_url"),
                            extra_headers=body.get("headers") if isinstance(body.get("headers"), dict) else None,
                        )
                        self._send_json(res)
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/sync/apply-snapshot":
                    try:
                        payload = body.get("snapshot") if isinstance(body.get("snapshot"), dict) else body
                        self._send_json(apply_remote_snapshot(payload))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/updates/git-checkout":
                    try:
                        self._send_json(checkout_commit(body.get("sha") or "", force_clean=bool(body.get("force_clean"))))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/system/desktop-shell/install":
                    try:
                        self._send_json(start_desktop_shell_install())
                    except Exception as exc:
                        self._send_error(str(exc), 500)
                    return

                if path == "/api/system/create-shortcut":
                    try:
                        self._send_json(create_desktop_shortcut(also_menu=True))
                    except Exception as exc:
                        self._send_error(str(exc), 500)
                    return

                if path == "/api/system/delete-sample-data":
                    if (body.get("confirm") or "") != "DELETE_SAMPLE_DATA":
                        self._send_error("Confirmation string 'DELETE_SAMPLE_DATA' is required.", 400)
                        return
                    try:
                        self._send_json(delete_sample_data())
                    except Exception as exc:
                        self._send_error(str(exc), 500)
                    return

                if path == "/api/dev/sample-packs/apply":
                    import urllib.request as _ureq
                    pack_id = str(body.get("pack_id") or "").strip()
                    manifest_url = "https://raw.githubusercontent.com/dylabp/Finance_manager/main/sample_packs/manifest.json"
                    manifest = None
                    try:
                        with _ureq.urlopen(manifest_url, timeout=8) as resp:
                            manifest = json.loads(resp.read().decode("utf-8"))
                    except Exception:
                        local_m = PROJECT_ROOT / "sample_packs" / "manifest.json"
                        if local_m.is_file():
                            manifest = json.loads(local_m.read_text(encoding="utf-8"))
                    if not manifest:
                        self._send_error("Sample packs manifest unavailable.", 502)
                        return
                    entry = next((p for p in (manifest.get("packs") or []) if p.get("id") == pack_id), None)
                    if not entry:
                        self._send_error("Unknown sample pack ID.", 400)
                        return
                    fname = Path(str(entry.get("file") or "")).name
                    pack_data = None
                    try:
                        with _ureq.urlopen(f"https://raw.githubusercontent.com/dylabp/Finance_manager/main/sample_packs/{fname}", timeout=10) as resp:
                            pack_data = json.loads(resp.read().decode("utf-8"))
                    except Exception:
                        lp = PROJECT_ROOT / "sample_packs" / fname
                        if lp.is_file():
                            pack_data = json.loads(lp.read_text(encoding="utf-8"))
                    if not pack_data or not isinstance(pack_data.get("tables"), dict):
                        self._send_error("Could not fetch sample pack data.", 502)
                        return
                    # Take automatic pre-sample-pack backup before touching anything
                    try:
                        run_auto_backup(reason="pre-sample-pack", force=True)
                    except Exception:
                        pass
                    inserted = 0
                    protected_tbls = {"settings", "vault_config", "vault_items", "vault_files", "plaid_enrollments", "teller_enrollments", "file_cabinet_security", "file_cabinet_items", "file_cabinet_blobs", "email_accounts", "mail_cache"}
                    with get_conn() as _sp_conn:
                        valid_tables = {r[0] for r in _sp_conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()} - protected_tbls
                        for tname, rows in pack_data["tables"].items():
                            if tname not in valid_tables or not isinstance(rows, list):
                                continue
                            cols = {r[1] for r in _sp_conn.execute(f'PRAGMA table_info("{tname}")').fetchall()}
                            for row in rows:
                                if not isinstance(row, dict):
                                    continue
                                filtered = {k: v for k, v in row.items() if k in cols and k != "id"}
                                if not filtered:
                                    continue
                                keys = list(filtered.keys())
                                ph_q = ",".join("?" for _ in keys)
                                col_q = ",".join(f'"{k}"' for k in keys)
                                try:
                                    _sp_conn.execute(
                                        f'INSERT OR IGNORE INTO "{tname}" ({col_q}) VALUES ({ph_q})',
                                        [filtered[k] for k in keys],
                                    )
                                    inserted += 1
                                except Exception:
                                    pass
                        _sp_conn.commit()
                    self._send_json({"ok": True, "pack": entry, "inserted": inserted, "message": f"Loaded '{entry['name']}' ({inserted} rows added; safety backup created)."})
                    return

                if path == "/api/dev/pull-sample-data":
                    try:
                        self._send_json(pull_sample_data_from_repo(body.get("branch")))
                    except Exception as exc:
                        self._send_error(str(exc), 500)
                    return

                if path == "/api/dev/fresh-install":
                    if (body.get("confirm") or "") != "FRESH_INSTALL":
                        self._send_error("Confirmation string 'FRESH_INSTALL' is required.", 400)
                        return
                    try:
                        self._send_json(reset_to_fresh_install(
                            create_backup=bool(body.get("create_backup", True)),
                            pull_from_repo=bool(body.get("pull_from_repo", True)),
                            clear_sync=bool(body.get("clear_sync", False)),
                        ))
                    except Exception as exc:
                        self._send_error(str(exc), 500)
                    return

                if path == "/api/storage/vacuum":
                    try:
                        self._send_json(vacuum_database())
                    except Exception as exc:
                        self._send_error(str(exc), 500)
                    return

                if path == "/api/storage/truncate-log":
                    try:
                        self._send_json(truncate_log_file())
                    except Exception as exc:
                        self._send_error(str(exc), 500)
                    return

                if path == "/api/storage/clear-table":
                    tname = (body.get("table") or "").strip()
                    if (body.get("confirm") or "") != tname:
                        self._send_error(f"Confirmation must match table name '{tname}'.", 400)
                        return
                    try:
                        self._send_json(clear_storage_table(tname))
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                    except Exception as exc:
                        self._send_error(str(exc), 500)
                    return

                if path == "/api/storage/delete-backups":
                    if (body.get("confirm") or "") != "DELETE_BACKUPS":
                        self._send_error("Confirmation string 'DELETE_BACKUPS' is required.", 400)
                        return
                    try:
                        keep = _to_int(body.get("keep_latest"), 0) or 0
                        self._send_json(prune_local_backups(keep_latest=keep))
                    except Exception as exc:
                        self._send_error(str(exc), 500)
                    return

                if path == "/api/storage/delete-icon":
                    try:
                        self._send_json(delete_custom_icon(body.get("filename") or ""))
                    except (ValueError, FileNotFoundError) as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/storage/clear-garmin-tokens":
                    try:
                        self._send_json(clear_garmin_tokens())
                    except Exception as exc:
                        self._send_error(str(exc), 500)
                    return

                if path == "/api/anger":
                    d = (body.get("date") or dt.date.today().isoformat()).strip()
                    t = (body.get("time") or dt.datetime.now().strftime("%H:%M")).strip()
                    ib = max(1, min(10, _to_int(body.get("intensity_before"), 5) or 5))
                    ia_raw = body.get("intensity_after")
                    ia = max(1, min(10, _to_int(ia_raw, 0) or 0)) if ia_raw not in (None, "") else None
                    dur = max(0, _to_int(body.get("duration_mins"), 10) or 0)
                    cur = conn.execute(
                        """INSERT INTO anger_logs (
                            date, time, intensity_before, intensity_after, duration_mins,
                            trigger_category, situation, physical_cues, coping_strategy,
                            linked_context, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            d, t, ib, ia, dur,
                            (body.get("trigger_category") or "other").strip(),
                            (body.get("situation") or "").strip(),
                            (body.get("physical_cues") or "").strip(),
                            (body.get("coping_strategy") or "").strip(),
                            (body.get("linked_context") or "").strip(),
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid}, 201)
                    return

                if path == "/api/supplements":
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Supplement name is required.")
                        return
                    sr = body.get("servings_remaining")
                    st_tot = body.get("servings_total")
                    cpc = body.get("cost_per_container")
                    cur = conn.execute(
                        """INSERT INTO supplements (
                            name, brand, category, form, dosage, unit, timing_slot, frequency,
                            days_of_week, purpose, protocol_notes, servings_remaining, servings_total,
                            cost_per_container, is_active, notes
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            name,
                            (body.get("brand") or "").strip(),
                            (body.get("category") or "Running & Endurance").strip(),
                            (body.get("form") or "Capsule").strip(),
                            (body.get("dosage") or "").strip(),
                            (body.get("unit") or "").strip(),
                            (body.get("timing_slot") or "morning").strip(),
                            (body.get("frequency") or "daily").strip(),
                            (body.get("days_of_week") or "").strip(),
                            (body.get("purpose") or "").strip(),
                            (body.get("protocol_notes") or "").strip(),
                            _to_float(sr) if sr not in (None, "") else None,
                            _to_float(st_tot) if st_tot not in (None, "") else None,
                            _to_float(cpc) if cpc not in (None, "") else None,
                            0 if body.get("is_active") in (False, 0, "0", "false") else 1,
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid}, 201)
                    return

                if path == "/api/supplements/log":
                    sid = _to_int(body.get("supplement_id"))
                    if not sid:
                        self._send_error("supplement_id is required.")
                        return
                    srow = conn.execute("SELECT * FROM supplements WHERE id=?", (sid,)).fetchone()
                    if not srow:
                        self._send_error("Supplement not found.", 404)
                        return
                    d = (body.get("date") or dt.date.today().isoformat())[:10]
                    t = (body.get("time") or dt.datetime.now().strftime("%H:%M")).strip()
                    dose_t = (body.get("dose_taken") or srow["dosage"] or "").strip()
                    slot = (body.get("timing_slot") or srow["timing_slot"] or "").strip()
                    cur = conn.execute(
                        """INSERT INTO supplement_logs (
                            supplement_id, date, time, timing_slot, dose_taken, context, side_effects, notes
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            sid, d, t, slot, dose_t,
                            (body.get("context") or "").strip(),
                            (body.get("side_effects") or "").strip(),
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    if srow["servings_remaining"] is not None:
                        new_rem = max(0.0, float(srow["servings_remaining"]) - 1.0)
                        conn.execute("UPDATE supplements SET servings_remaining=? WHERE id=?", (new_rem, sid))
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid}, 201)
                    return

                if path == "/api/hunter":
                    d = (body.get("date") or dt.date.today().isoformat()).strip()
                    t = (body.get("time") or dt.datetime.now().strftime("%H:%M")).strip()
                    act = (body.get("activity") or "").strip()
                    cat_v = (body.get("category") or "late").strip().lower()
                    is_ang = 1 if (body.get("is_anger") in (True, 1, "1", "true", "on") or cat_v == "crashout") else 0
                    ang_rsn = (body.get("anger_reason") or "").strip()
                    if not act:
                        act = f"Anger incident: {ang_rsn}" if (is_ang and ang_rsn) else ""
                    if not act:
                        self._send_error("Activity / sighting description is required.")
                        return
                    cur = conn.execute(
                        """INSERT INTO hunter_logs (
                            date, time, activity, category, location, excuse, promised_mins,
                            actual_delay_mins, actually_showed, lore_rating, chaos_level,
                            is_anger, anger_reason, anger_intensity, mood_rating, energy_level,
                            trigger_source, with_who, resolved, crashout_topic, duration_mins,
                            quote_said, notes
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            d, t, act, cat_v,
                            (body.get("location") or "").strip(),
                            (body.get("excuse") or "").strip(),
                            max(0, _to_int(body.get("promised_mins"), 0 if cat_v == "crashout" else 5) or 0),
                            max(0, _to_int(body.get("actual_delay_mins"), 0) or 0),
                            1 if body.get("actually_showed") else 0,
                            max(1, min(10, _to_int(body.get("lore_rating"), 5) or 5)),
                            max(1, min(10, _to_int(body.get("chaos_level"), 5) or 5)),
                            is_ang,
                            ang_rsn,
                            max(0, min(10, _to_int(body.get("anger_intensity"), 7 if is_ang else 0) or 0)),
                            max(1, min(10, _to_int(body.get("mood_rating"), 3 if is_ang else 5) or 5)),
                            max(1, min(10, _to_int(body.get("energy_level"), 5) or 5)),
                            (body.get("trigger_source") or "").strip(),
                            (body.get("with_who") or "").strip(),
                            1 if body.get("resolved") in (True, 1, "1", "true", "on") else 0,
                            (body.get("crashout_topic") or "").strip(),
                            max(0, _to_int(body.get("duration_mins"), 0) or 0),
                            (body.get("quote_said") or "").strip(),
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid}, 201)
                    return

                if path == "/api/accounts":
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Account name is required")
                        return
                    acc_type = body.get("type") or "checking"
                    bal = round(_to_float(body.get("balance")), 2)
                    bal_locked = 1 if body.get("balance_locked") in (True, 1, "1", "true", "on") else 0
                    sub_ty = str(body.get("loan_subsidy_type") or "").strip().lower()
                    if sub_ty not in ("", "subsidized", "unsubsidized"):
                        sub_ty = ""
                    pmt_start = str(body.get("payment_start_date") or "").strip() or None
                    is_def = 1 if body.get("is_deferred") in (True, 1, "1", "true", "on") else (
                        1 if (pmt_start and pmt_start > dt.date.today().isoformat()) else 0
                    )
                    as_of = str(body.get("balance_as_of_date") or "").strip() or None
                    if as_of and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", as_of):
                        as_of = None
                    cur = conn.execute(
                        """INSERT INTO accounts (
                            name, institution, type, balance, credit_limit, apr, monthly_payment,
                            due_day, original_amount, loan_subsidy_type, payment_start_date, is_deferred,
                            installments_total, installments_paid,
                            next_due_date, target_amount, mask, payment_match_code, notes, balance_locked, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            name,
                            (body.get("institution") or "").strip(),
                            acc_type,
                            bal,
                            _to_float(body.get("credit_limit")) if body.get("credit_limit") not in (None, "") else None,
                            _to_float(body.get("apr")) if body.get("apr") not in (None, "") else None,
                            _to_float(body.get("monthly_payment")) if body.get("monthly_payment") not in (None, "") else None,
                            _to_int(body.get("due_day")),
                            _to_float(body.get("original_amount")) if body.get("original_amount") not in (None, "") else None,
                            sub_ty,
                            pmt_start,
                            is_def,
                            _to_int(body.get("installments_total")),
                            _to_int(body.get("installments_paid")),
                            body.get("next_due_date") or None,
                            _to_float(body.get("target_amount")) if body.get("target_amount") not in (None, "") else None,
                            (body.get("mask") or "").strip(),
                            (body.get("payment_match_code") or "").strip()[:160],
                            (body.get("notes") or "").strip(),
                            bal_locked,
                        ),
                    )
                    snapshot_account_balance(conn, cur.lastrowid, bal, as_of)
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                m_acc_hist_post = re.fullmatch(r"/api/accounts/(\d+)/history", path)
                if m_acc_hist_post:
                    aid = int(m_acc_hist_post.group(1))
                    acc_row = conn.execute("SELECT id, balance FROM accounts WHERE id = ?", (aid,)).fetchone()
                    if not acc_row:
                        self._send_error("Account not found", 404)
                        return
                    d_str = str(body.get("date") or "").strip()
                    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d_str):
                        self._send_error("Enter a valid date (YYYY-MM-DD).", 400)
                        return
                    bal_val = round(_to_float(body.get("balance")), 2)
                    snapshot_account_balance(conn, aid, bal_val, d_str)
                    if body.get("sync_account_balance") in (True, 1, "1", "true", "on"):
                        latest = conn.execute(
                            "SELECT balance FROM balance_snapshots WHERE account_id = ? ORDER BY date DESC, id DESC LIMIT 1",
                            (aid,),
                        ).fetchone()
                        if latest:
                            conn.execute("UPDATE accounts SET balance = ? WHERE id = ?", (round(float(latest["balance"]), 2), aid))
                    conn.commit()
                    row = conn.execute("SELECT id, date, account_id, balance FROM balance_snapshots WHERE account_id = ? AND date = ?", (aid, d_str)).fetchone()
                    self._send_json({"ok": True, "snapshot": dict(row) if row else None}, 201)
                    return

                if path == "/api/transfers":
                    from_id = _to_int(body.get("from_account_id"))
                    to_id = _to_int(body.get("to_account_id"))
                    amt = round(abs(_to_float(body.get("amount"))), 2)
                    if not from_id or not to_id:
                        self._send_error("Select both a source and destination account.")
                        return
                    if from_id == to_id:
                        self._send_error("Source and destination accounts must be different.")
                        return
                    if amt <= 0:
                        self._send_error("Transfer amount must be greater than $0.00.")
                        return
                    f_row = conn.execute("SELECT * FROM accounts WHERE id = ?", (from_id,)).fetchone()
                    t_row = conn.execute("SELECT * FROM accounts WHERE id = ?", (to_id,)).fetchone()
                    if not f_row or not t_row:
                        self._send_error("One of the selected accounts was not found.", 404)
                        return
                    tx_date = body.get("date") or dt.date.today().isoformat()
                    desc = (body.get("description") or f"Transfer: {f_row['name']} → {t_row['name']}").strip()
                    notes = (body.get("notes") or "").strip()
                    _adjust_account_balance(conn, from_id, "expense", amt, +1)
                    _adjust_account_balance(conn, to_id, "income", amt, +1)
                    new_from = float(conn.execute("SELECT balance FROM accounts WHERE id = ?", (from_id,)).fetchone()["balance"])
                    new_to = float(conn.execute("SELECT balance FROM accounts WHERE id = ?", (to_id,)).fetchone()["balance"])
                    snapshot_account_balance(conn, from_id, new_from, tx_date)
                    snapshot_account_balance(conn, to_id, new_to, tx_date)
                    cur = conn.execute(
                        """INSERT INTO transactions (
                            date, account_id, to_account_id, description, merchant, category,
                            type, amount, source, status, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, 'Transfer', 'transfer', ?, 'transfer', 'cleared', ?, 0)""",
                        (tx_date, from_id, to_id, desc, f"{f_row['name']} → {t_row['name']}", amt, notes),
                    )
                    conn.commit()
                    self._send_json(
                        {
                            "ok": True,
                            "id": cur.lastrowid,
                            "from_balance": round(new_from, 2),
                            "to_balance": round(new_to, 2),
                            "from_name": f_row["name"],
                            "to_name": t_row["name"],
                            "amount": amt,
                        },
                        201,
                    )
                    return

                if path == "/api/quick-link/set":
                    from .dev_plans import is_safe_quick_link
                    tbl_nm = str((body or {}).get("table") or "").strip().lower()
                    if tbl_nm not in ("accounts", "subscriptions"):
                        self._send_error("table must be 'accounts' or 'subscriptions'.", 400)
                        return
                    rid = int((body or {}).get("id") or 0)
                    raw_url = str((body or {}).get("pay_url") or "").strip()
                    ok_u, clean_or_err = is_safe_quick_link(raw_url)
                    if not ok_u:
                        self._send_error(clean_or_err, 400)
                        return
                    lbl = str((body or {}).get("pay_label") or "").strip()[:40]
                    conn.execute(f"UPDATE {tbl_nm} SET pay_url = ?, pay_label = ? WHERE id = ?", (clean_or_err, lbl, rid))
                    conn.commit()
                    self._send_json({"ok": True, "table": tbl_nm, "id": rid, "pay_url": clean_or_err, "pay_label": lbl})
                    return

                if path == "/api/dev/plans":
                    from .dev_plans import list_plans, upsert_plan
                    try:
                        saved = upsert_plan(conn, body or {})
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "plan": saved, "plans": list_plans(conn)})
                    return

                m_pdel = re.fullmatch(r"/api/dev/plans/(\d+)/delete", path)
                if m_pdel:
                    from .dev_plans import delete_plan, list_plans
                    delete_plan(conn, int(m_pdel.group(1)))
                    self._send_json({"ok": True, "plans": list_plans(conn)})
                    return

                if path == "/api/detectors/merge":
                    from .smart_detectors import merge_transactions
                    try:
                        for _tid in ((body or {}).get("kept_id"), (body or {}).get("removed_id")):
                            _row = conn.execute("SELECT date FROM transactions WHERE id = ?", (_to_int(_tid),)).fetchone()
                            if _row:
                                assert_unlocked(conn, "transactions", _to_int(_tid), lock_date=str(_row["date"] or ""), action="merge transaction")
                        self._send_json(merge_transactions(conn, _to_int((body or {}).get("kept_id")), _to_int((body or {}).get("removed_id"))))
                    except RecordLockedError as rle:
                        self._send_json({"error": str(rle), "locked": True, "lock": rle.lock_info}, 409)
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/detectors/merge/undo":
                    from .smart_detectors import undo_merge
                    try:
                        self._send_json(undo_merge(conn, _to_int((body or {}).get("log_id"))))
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/detectors/automations/run":
                    from .dup_automation import run_post_sync_automations
                    self._send_json(run_post_sync_automations(conn, "manual"))
                    return

                if path == "/api/detectors/automations/undo-run":
                    from .dup_automation import undo_run
                    try:
                        self._send_json(undo_run(conn, str((body or {}).get("run_id") or "")))
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/detectors/dismiss-cluster":
                    from .dup_automation import dismiss_cluster
                    raw_ids = (body or {}).get("ids")
                    try:
                        n = dismiss_cluster(conn, raw_ids if isinstance(raw_ids, list) else [], str((body or {}).get("note") or ""))
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "dismissed_pairs": n})
                    return

                if path == "/api/detectors/cash-advances/apply":
                    from .cash_advance import apply_findings, detect_for_conn
                    fps = (body or {}).get("fingerprints")
                    want = {str(x) for x in fps} if isinstance(fps, list) else set()
                    only_high = str((body or {}).get("min_confidence") or "").lower() == "high"
                    if not want and not only_high:
                        self._send_error("Pick at least one finding.", 400)
                        return
                    todo = [f for f in detect_for_conn(conn) if (f["fingerprint"] in want) or (only_high and not want and f["confidence"] == "high")]
                    self._send_json(apply_findings(conn, todo, trigger="manual"))
                    return

                if path == "/api/detectors/cash-advances/mark":
                    from .cash_advance import mark_transaction
                    try:
                        self._send_json(mark_transaction(conn, _to_int((body or {}).get("id")), (body or {}).get("on") not in (False, 0, "0", "false", "off")))
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/detectors/dismiss":
                    from .smart_detectors import dismiss_finding
                    try:
                        dismiss_finding(
                            conn,
                            str((body or {}).get("kind") or ""),
                            str((body or {}).get("fingerprint") or ""),
                            str((body or {}).get("note") or ""),
                        )
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True})
                    return

                if path == "/api/detectors/clear-dismissals":
                    from .smart_detectors import clear_dismissals
                    removed = clear_dismissals(conn, (body or {}).get("kind") or None)
                    self._send_json({"ok": True, "cleared": removed})
                    return

                if path == "/api/detectors/accept-subscription":
                    from .smart_detectors import accept_recurring_bill
                    try:
                        sub = accept_recurring_bill(conn, body or {})
                    except (ValueError, TypeError) as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "subscription": sub}, 201)
                    return

                if path == "/api/detectors/apply-categories":
                    from .smart_detectors import apply_category_suggestions
                    raw_ids = (body or {}).get("tx_ids")
                    tx_ids = [int(x) for x in raw_ids if str(x).isdigit()] if isinstance(raw_ids, list) else None
                    min_c = str((body or {}).get("min_confidence") or "medium").lower()
                    if min_c not in ("medium", "high"):
                        min_c = "medium"
                    self._send_json(apply_category_suggestions(conn, tx_ids, min_confidence=min_c))
                    return

                if path == "/api/detectors/create-reminder":
                    title = str((body or {}).get("title") or "").strip()[:160]
                    if not title:
                        self._send_error("title is required.", 400)
                        return
                    due = str((body or {}).get("due_date") or "").strip()[:10]
                    notes = str((body or {}).get("notes") or "").strip()[:500]
                    from .bill_alert_automation import create_alert_reminder
                    rem_id, existed = create_alert_reminder(conn, title, due, notes)
                    if existed:
                        self._send_json({"ok": True, "duplicate": True, "id": rem_id})
                        return
                    conn.commit()
                    self._send_json({"ok": True, "id": rem_id}, 201)
                    return

                if path == "/api/financial-plans":
                    from .financial_plans import list_plans_bundle, upsert_plan
                    try:
                        saved = upsert_plan(conn, body or {})
                    except (ValueError, TypeError) as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "plan": saved, **list_plans_bundle(conn)}, 201)
                    return

                m_fp_del = re.fullmatch(r"/api/financial-plans/(\d+)/delete", path)
                if m_fp_del:
                    from .financial_plans import delete_plan, list_plans_bundle
                    delete_plan(conn, int(m_fp_del.group(1)))
                    self._send_json({"ok": True, **list_plans_bundle(conn)})
                    return

                m_fp_dup = re.fullmatch(r"/api/financial-plans/(\d+)/duplicate", path)
                if m_fp_dup:
                    from .financial_plans import duplicate_plan, list_plans_bundle
                    try:
                        copied = duplicate_plan(conn, int(m_fp_dup.group(1)))
                    except ValueError as exc:
                        self._send_error(str(exc), 404)
                        return
                    self._send_json({"ok": True, "plan": copied, **list_plans_bundle(conn)}, 201)
                    return

                m_fp_item = re.fullmatch(r"/api/financial-plans/(\d+)/items", path)
                if m_fp_item:
                    from .financial_plans import list_plans_bundle, upsert_plan_item
                    try:
                        it = upsert_plan_item(conn, int(m_fp_item.group(1)), body or {})
                    except (ValueError, TypeError) as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "item": it, **list_plans_bundle(conn)}, 201)
                    return

                m_fpi_del = re.fullmatch(r"/api/financial-plans/items/(\d+)/delete", path)
                if m_fpi_del:
                    from .financial_plans import delete_plan_item, list_plans_bundle
                    delete_plan_item(conn, int(m_fpi_del.group(1)))
                    self._send_json({"ok": True, **list_plans_bundle(conn)})
                    return

                m_fp_impd = re.fullmatch(r"/api/financial-plans/(\d+)/import-debts", path)
                if m_fp_impd:
                    from .financial_plans import import_debts_from_accounts, list_plans_bundle
                    cnt = import_debts_from_accounts(conn, int(m_fp_impd.group(1)))
                    self._send_json({"ok": True, "added": cnt, **list_plans_bundle(conn)})
                    return

                m_fp_imps = re.fullmatch(r"/api/financial-plans/(\d+)/import-school", path)
                if m_fp_imps:
                    from .financial_plans import import_school_totals, list_plans_bundle
                    cnt = import_school_totals(conn, int(m_fp_imps.group(1)))
                    self._send_json({"ok": True, "added": cnt, **list_plans_bundle(conn)})
                    return

                m_fp_goal = re.fullmatch(r"/api/financial-plans/(\d+)/create-goal", path)
                if m_fp_goal:
                    from .financial_plans import create_goal_from_plan, list_plans_bundle
                    try:
                        g = create_goal_from_plan(conn, int(m_fp_goal.group(1)))
                    except ValueError as exc:
                        self._send_error(str(exc), 404)
                        return
                    self._send_json({"ok": True, "goal": g, **list_plans_bundle(conn)}, 201)
                    return

                if path == "/api/workout-plans/parse-import":
                    from .workout_plans import parse_import_payload
                    try:
                        self._send_json({"ok": True, **parse_import_payload(body or {})})
                    except (ValueError, TypeError) as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/workout-plans":
                    from .workout_plans import list_workout_plans, upsert_workout_plan
                    try:
                        saved = upsert_workout_plan(conn, body or {})
                    except (ValueError, TypeError) as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "plan": saved, **list_workout_plans(conn)}, 201)
                    return

                m_wp_del = re.fullmatch(r"/api/workout-plans/(\d+)/delete", path)
                if m_wp_del:
                    from .workout_plans import list_workout_plans
                    conn.execute("DELETE FROM workout_plans WHERE id = ?", (int(m_wp_del.group(1)),))
                    conn.commit()
                    self._send_json({"ok": True, **list_workout_plans(conn)})
                    return

                m_wp_item = re.fullmatch(r"/api/workout-plans/(\d+)/items", path)
                if m_wp_item:
                    from .workout_plans import list_workout_plans, upsert_plan_item
                    try:
                        it = upsert_plan_item(conn, int(m_wp_item.group(1)), body or {})
                    except (ValueError, TypeError) as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "item": it, **list_workout_plans(conn)}, 201)
                    return

                m_wpi_del = re.fullmatch(r"/api/workout-plans/items/(\d+)/delete", path)
                if m_wpi_del:
                    from .workout_plans import list_workout_plans
                    conn.execute("DELETE FROM workout_plan_items WHERE id = ?", (int(m_wpi_del.group(1)),))
                    conn.commit()
                    self._send_json({"ok": True, **list_workout_plans(conn)})
                    return

                m_wp_rt = re.fullmatch(r"/api/workout-plans/(\d+)/assign-routine", path)
                if m_wp_rt:
                    from .workout_plans import assign_plan_to_routine, list_workout_plans
                    try:
                        rt_res = assign_plan_to_routine(
                            conn,
                            int(m_wp_rt.group(1)),
                            scheduled_time=str((body or {}).get("scheduled_time") or "").strip()[:10],
                            time_of_day=str((body or {}).get("time_of_day") or "morning").strip()[:20],
                        )
                    except (ValueError, TypeError) as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, **rt_res, **list_workout_plans(conn)})
                    return

                m_wp_log = re.fullmatch(r"/api/workout-plans/(\d+)/log-day", path)
                if m_wp_log:
                    from .workout_plans import list_workout_plans, log_plan_day_to_workout
                    try:
                        lg = log_plan_day_to_workout(
                            conn,
                            int(m_wp_log.group(1)),
                            day_label=str((body or {}).get("day_label") or "").strip(),
                            date_str=str((body or {}).get("date") or "").strip(),
                            duration_mins=int((body or {}).get("duration_mins") or 45),
                            intensity=str((body or {}).get("intensity") or "moderate").strip(),
                        )
                    except (ValueError, TypeError) as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, **lg, **list_workout_plans(conn)}, 201)
                    return

                if path == "/api/cabinet/drawers/seed":
                    from .file_cabinet import get_cabinet_bundle, seed_starter_drawers
                    keys = (body or {}).get("keys") or []
                    added = seed_starter_drawers(conn, keys)
                    self._send_json({"ok": True, "added": added, **get_cabinet_bundle(conn)}, 201)
                    return

                if path == "/api/cabinet/drawers":
                    from .file_cabinet import get_cabinet_bundle, upsert_drawer
                    try:
                        d = upsert_drawer(conn, body or {})
                    except (ValueError, TypeError) as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "drawer": d, **get_cabinet_bundle(conn)}, 201)
                    return

                m_cab_ddel = re.fullmatch(r"/api/cabinet/drawers/(\d+)/delete", path)
                if m_cab_ddel:
                    from .file_cabinet import delete_drawer, get_cabinet_bundle
                    delete_drawer(conn, int(m_cab_ddel.group(1)))
                    self._send_json({"ok": True, **get_cabinet_bundle(conn)})
                    return

                if path == "/api/cabinet/items":
                    from .file_cabinet import get_cabinet_bundle, upsert_item
                    try:
                        it = upsert_item(conn, body or {})
                    except (ValueError, TypeError) as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "item": it, **get_cabinet_bundle(conn)}, 201)
                    return

                m_cab_idel = re.fullmatch(r"/api/cabinet/items/(\d+)/delete", path)
                if m_cab_idel:
                    from .file_cabinet import get_cabinet_bundle
                    conn.execute("DELETE FROM file_cabinet_items WHERE id = ?", (int(m_cab_idel.group(1)),))
                    conn.commit()
                    self._send_json({"ok": True, **get_cabinet_bundle(conn)})
                    return

                if path == "/api/cabinet/security":
                    from .file_cabinet import get_cabinet_bundle, save_security_config
                    try:
                        sec = save_security_config(conn, body or {})
                    except (ValueError, TypeError) as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "security": sec, **get_cabinet_bundle(conn)})
                    return

                if path == "/api/diet/entries":
                    from .diet_tracker import compute_diet_summary, upsert_diet_entry
                    try:
                        en = upsert_diet_entry(conn, body or {})
                    except (ValueError, TypeError) as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "entry": en, **compute_diet_summary(conn, target_date=en.get("date"))}, 201)
                    return

                m_diet_edel = re.fullmatch(r"/api/diet/entries/(\d+)/delete", path)
                if m_diet_edel:
                    from .diet_tracker import compute_diet_summary
                    eid = int(m_diet_edel.group(1))
                    row_d = conn.execute("SELECT date FROM diet_entries WHERE id = ?", (eid,)).fetchone()
                    dt_s = row_d["date"] if row_d else (body or {}).get("date")
                    conn.execute("DELETE FROM diet_entries WHERE id = ?", (eid,))
                    conn.commit()
                    self._send_json({"ok": True, **compute_diet_summary(conn, target_date=dt_s)})
                    return

                if path == "/api/diet/copy-yesterday":
                    from .diet_tracker import compute_diet_summary, copy_yesterday_meals
                    dt_s = str((body or {}).get("date") or dt.date.today().isoformat()).strip()[:10]
                    added = copy_yesterday_meals(conn, dt_s)
                    self._send_json({"ok": True, "added": added, **compute_diet_summary(conn, target_date=dt_s)})
                    return

                if path == "/api/diet/foods":
                    from .diet_tracker import compute_diet_summary, upsert_diet_food
                    try:
                        fd = upsert_diet_food(conn, body or {})
                    except (ValueError, TypeError) as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "food": fd, **compute_diet_summary(conn, target_date=(body or {}).get("date"))}, 201)
                    return

                m_diet_fdel = re.fullmatch(r"/api/diet/foods/(\d+)/delete", path)
                if m_diet_fdel:
                    from .diet_tracker import compute_diet_summary
                    conn.execute("DELETE FROM diet_foods WHERE id = ?", (int(m_diet_fdel.group(1)),))
                    conn.commit()
                    self._send_json({"ok": True, **compute_diet_summary(conn, target_date=(body or {}).get("date"))})
                    return

                if path == "/api/diet/goals":
                    from .diet_tracker import compute_diet_summary, save_diet_goals
                    g = save_diet_goals(conn, body or {})
                    self._send_json({"ok": True, "goals": g, **compute_diet_summary(conn, target_date=(body or {}).get("date"))})
                    return

                if path == "/api/diet/calculate":
                    from .diet_tracker import calculate_diet_targets
                    b = body or {}
                    calc = calculate_diet_targets(
                        weight_lbs=float(b.get("weight_lbs") or 170),
                        height_in=float(b.get("height_in") or 69),
                        age=int(b.get("age") or 26),
                        sex=str(b.get("sex") or "male"),
                        activity_level=str(b.get("activity_level") or "moderate"),
                        goal_mode=str(b.get("goal_mode") or "maintain"),
                        diet_style=str(b.get("diet_style") or "balanced"),
                    )
                    self._send_json({"ok": True, **calc})
                    return

                if path == "/api/diet/fast/start":
                    from .diet_tracker import compute_diet_summary, start_fast
                    f = start_fast(conn, body or {})
                    self._send_json({"ok": True, "fast": f, **compute_diet_summary(conn, target_date=(body or {}).get("date"))})
                    return

                m_diet_fstop = re.fullmatch(r"/api/diet/fast/(\d+)/stop", path)
                if m_diet_fstop:
                    from .diet_tracker import compute_diet_summary, stop_fast
                    try:
                        f = stop_fast(conn, int(m_diet_fstop.group(1)), status=str((body or {}).get("status") or "completed"))
                    except ValueError as exc:
                        self._send_error(str(exc), 404)
                        return
                    self._send_json({"ok": True, "fast": f, **compute_diet_summary(conn, target_date=(body or {}).get("date"))})
                    return

                m_diet_fhist_del = re.fullmatch(r"/api/diet/fast/(\d+)/delete", path)
                if m_diet_fhist_del:
                    from .diet_tracker import compute_diet_summary
                    conn.execute("DELETE FROM diet_fasts WHERE id = ?", (int(m_diet_fhist_del.group(1)),))
                    conn.commit()
                    self._send_json({"ok": True, **compute_diet_summary(conn, target_date=(body or {}).get("date"))})
                    return

                if path == "/api/diet/sync-water":
                    from .diet_tracker import sync_water_to_wellness
                    dt_s = str((body or {}).get("date") or dt.date.today().isoformat()).strip()[:10]
                    self._send_json(sync_water_to_wellness(conn, dt_s))
                    return

                if path == "/api/cycle/log":
                    from .cycle_engine import compute_cycle_summary
                    d_str = str((body or {}).get("date") or "").strip()[:10]
                    if not d_str:
                        self._send_error("date is required (YYYY-MM-DD).", 400)
                        return
                    flow = str((body or {}).get("period_flow") or "none").strip().lower()
                    is_p = 1 if (bool((body or {}).get("is_period_day")) or flow in ("light", "medium", "heavy")) else 0
                    syms = (body or {}).get("symptoms")
                    if not isinstance(syms, list):
                        syms = []
                    syms_json = json.dumps([str(s)[:40] for s in syms[:30]])
                    int_on = 1 if bool((body or {}).get("intimacy_logged")) else 0
                    int_cnt = max(0, int((body or {}).get("intimacy_count") or (1 if int_on else 0)))
                    if int_on and int_cnt == 0:
                        int_cnt = 1
                    conn.execute(
                        """INSERT INTO cycle_logs (
                               date, period_flow, is_period_day, symptoms_json, mood, energy_level, pain_level,
                               sleep_hours, bbt, cervical_mucus, lh_test, pregnancy_test,
                               intimacy_logged, intimacy_count, intimacy_protection, intimacy_notes, notes, updated_at
                           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                           ON CONFLICT(date) DO UPDATE SET
                               period_flow=excluded.period_flow, is_period_day=excluded.is_period_day,
                               symptoms_json=excluded.symptoms_json, mood=excluded.mood,
                               energy_level=excluded.energy_level, pain_level=excluded.pain_level,
                               sleep_hours=excluded.sleep_hours, bbt=excluded.bbt,
                               cervical_mucus=excluded.cervical_mucus, lh_test=excluded.lh_test,
                               pregnancy_test=excluded.pregnancy_test, intimacy_logged=excluded.intimacy_logged,
                               intimacy_count=excluded.intimacy_count, intimacy_protection=excluded.intimacy_protection,
                               intimacy_notes=excluded.intimacy_notes, notes=excluded.notes, updated_at=datetime('now')""",
                        (
                            d_str, flow, is_p, syms_json,
                            str((body or {}).get("mood") or "")[:30],
                            int((body or {}).get("energy_level")) if (body or {}).get("energy_level") not in (None, "") else None,
                            max(0, min(10, int((body or {}).get("pain_level") or 0))),
                            float((body or {}).get("sleep_hours")) if (body or {}).get("sleep_hours") not in (None, "") else None,
                            float((body or {}).get("bbt")) if (body or {}).get("bbt") not in (None, "") else None,
                            str((body or {}).get("cervical_mucus") or "none")[:24],
                            str((body or {}).get("lh_test") or "none")[:20],
                            str((body or {}).get("pregnancy_test") or "none")[:20],
                            int_on, int_cnt,
                            str((body or {}).get("intimacy_protection") or "none")[:24],
                            str((body or {}).get("intimacy_notes") or "")[:300],
                            str((body or {}).get("notes") or "")[:1000],
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "summary": compute_cycle_summary(conn)})
                    return

                if path == "/api/cycle/contraception":
                    from .cycle_engine import compute_cycle_summary, sync_cycle_reminders
                    cid = (body or {}).get("id")
                    method = str((body or {}).get("method") or "iud_hormonal").strip()[:32]
                    brand = str((body or {}).get("brand") or "").strip()[:60]
                    sd = str((body or {}).get("start_date") or "").strip()[:10]
                    if not sd:
                        self._send_error("start_date is required.", 400)
                        return
                    ed = str((body or {}).get("expiration_date") or "").strip()[:10]
                    sc_int = max(0, int((body or {}).get("string_check_interval_days") or 0))
                    l_chk = str((body or {}).get("last_string_check_date") or "").strip()[:10]
                    lm_raw = (body or {}).get("linked_med_id")
                    lm_id = int(lm_raw) if str(lm_raw or "").isdigit() else None
                    rb = max(0, int((body or {}).get("reminder_days_before") or 30))
                    is_act = 1 if (body or {}).get("is_active", True) else 0
                    notes = str((body or {}).get("notes") or "")[:400]
                    if cid:
                        conn.execute(
                            """UPDATE cycle_contraception
                               SET method=?, brand=?, start_date=?, expiration_date=?,
                                   string_check_interval_days=?, last_string_check_date=?,
                                   linked_med_id=?, reminder_days_before=?, notes=?, is_active=?
                               WHERE id=?""",
                            (method, brand, sd, ed, sc_int, l_chk, lm_id, rb, notes, is_act, int(cid)),
                        )
                    else:
                        conn.execute(
                            """INSERT INTO cycle_contraception
                               (method, brand, start_date, expiration_date, string_check_interval_days, last_string_check_date, linked_med_id, reminder_days_before, notes, is_active)
                               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                            (method, brand, sd, ed, sc_int, l_chk, lm_id, rb, notes, is_act),
                        )
                    conn.commit()
                    sync_cycle_reminders(conn)
                    self._send_json({"ok": True, "summary": compute_cycle_summary(conn)})
                    return

                m_cchk = re.fullmatch(r"/api/cycle/contraception/(\d+)/string-check", path)
                if m_cchk:
                    from .cycle_engine import compute_cycle_summary, sync_cycle_reminders
                    d_str = str((body or {}).get("date") or dt.date.today().isoformat())[:10]
                    conn.execute("UPDATE cycle_contraception SET last_string_check_date = ? WHERE id = ?", (d_str, int(m_cchk.group(1))))
                    conn.commit()
                    sync_cycle_reminders(conn)
                    self._send_json({"ok": True, "summary": compute_cycle_summary(conn)})
                    return

                m_cdel = re.fullmatch(r"/api/cycle/contraception/(\d+)/delete", path)
                if m_cdel:
                    from .cycle_engine import compute_cycle_summary
                    conn.execute("DELETE FROM cycle_contraception WHERE id = ?", (int(m_cdel.group(1)),))
                    conn.commit()
                    self._send_json({"ok": True, "summary": compute_cycle_summary(conn)})
                    return

                if path == "/api/cycle/sync-reminders":
                    from .cycle_engine import sync_cycle_reminders
                    self._send_json(sync_cycle_reminders(conn))
                    return

                if path == "/api/medication-plans":
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Plan name is required.")
                        return
                    start_date = (body.get("start_date") or dt.date.today().isoformat()).strip()[:10]
                    raw_steps = body.get("steps") if isinstance(body.get("steps"), list) else []
                    clean_steps = []
                    for i, st in enumerate(raw_steps):
                        if not isinstance(st, dict):
                            continue
                        dur = max(1, int(st.get("duration_days") or 1))
                        times_v = st.get("times")
                        if isinstance(times_v, str):
                            t_list = [x.strip() for x in times_v.split(",") if x.strip()]
                        elif isinstance(times_v, list):
                            t_list = [str(x).strip() for x in times_v if str(x).strip()]
                        else:
                            t_list = []
                        clean_steps.append({
                            "label": str(st.get("label") or f"Step {i + 1}").strip()[:80],
                            "duration_days": min(3650, dur),
                            "dosage": str(st.get("dosage") or "").strip()[:80],
                            "pills_per_dose": max(0.0, _to_float(st.get("pills_per_dose")) if st.get("pills_per_dose") not in (None, "") else 1.0),
                            "times": t_list,
                            "with_food": bool(st.get("with_food")),
                            "instructions": str(st.get("instructions") or "").strip()[:300],
                        })
                    if not clean_steps:
                        self._send_error("Add at least one step to the medication plan.")
                        return
                    med_id_v = _to_int(body.get("med_id")) if body.get("med_id") not in (None, "", 0, "0") else None
                    cur = conn.execute(
                        """INSERT INTO medication_plans (name, med_id, plan_type, start_date, steps_json, repeat_loop, hold_final_step, override_med_dose, notes, color_hex, is_active)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            name[:120],
                            med_id_v,
                            str(body.get("plan_type") or "taper").strip()[:24],
                            start_date,
                            json.dumps(clean_steps),
                            1 if body.get("repeat_loop") else 0,
                            1 if body.get("hold_final_step") else 0,
                            0 if body.get("override_med_dose") is False or str(body.get("override_med_dose")) == "0" else 1,
                            str(body.get("notes") or "").strip()[:500],
                            str(body.get("color_hex") or "#30d158").strip()[:16],
                            0 if body.get("is_active") is False or str(body.get("is_active")) == "0" else 1,
                        ),
                    )
                    self._send_json({"id": int(cur.lastrowid), "ok": True}, 201)
                    return

                if path == "/api/medications":
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Medication name is required.")
                        return
                    times_raw = body.get("times")
                    if isinstance(times_raw, str):
                        times_list = [t.strip() for t in times_raw.split(",") if t.strip()]
                    elif isinstance(times_raw, list):
                        times_list = [str(t).strip() for t in times_raw if str(t).strip()]
                    else:
                        times_list = ["08:00"]
                    days_raw = body.get("days")
                    if isinstance(days_raw, list):
                        days_list = [int(d) for d in days_raw if str(d).isdigit()]
                    else:
                        days_list = [0, 1, 2, 3, 4, 5, 6]
                    cur = conn.execute(
                        """INSERT INTO medications (
                            name, med_type, form, dosage_amount, dosage_unit, schedule_type,
                            times_json, days_json, interval_hours, start_date, end_date,
                            color_hex, icon, prescriber, pharmacy, rx_number,
                            refill_qty, pills_remaining, refill_remind_at, take_with_food,
                            purpose, side_effects, notes, spacing_note, is_active, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            name,
                            (body.get("med_type") or "prescription").strip(),
                            (body.get("form") or "tablet").strip(),
                            _to_float(body.get("dosage_amount")) if body.get("dosage_amount") not in (None, "") else None,
                            (body.get("dosage_unit") or "mg").strip(),
                            (body.get("schedule_type") or "daily").strip(),
                            json.dumps(times_list or ["08:00"]),
                            json.dumps(days_list or [0, 1, 2, 3, 4, 5, 6]),
                            _to_int(body.get("interval_hours")) if body.get("interval_hours") not in (None, "") else None,
                            (body.get("start_date") or dt.date.today().isoformat()).strip(),
                            (body.get("end_date") or "").strip(),
                            (body.get("color_hex") or "#0a84ff").strip(),
                            (body.get("icon") or "💊").strip(),
                            (body.get("prescriber") or "").strip(),
                            (body.get("pharmacy") or "").strip(),
                            (body.get("rx_number") or "").strip(),
                            _to_float(body.get("refill_qty")) if body.get("refill_qty") not in (None, "") else None,
                            _to_float(body.get("pills_remaining")) if body.get("pills_remaining") not in (None, "") else None,
                            _to_float(body.get("refill_remind_at"), 7.0) if body.get("refill_remind_at") not in (None, "") else 7.0,
                            1 if body.get("take_with_food") in (True, 1, "1", "true", "on") else 0,
                            (body.get("purpose") or "").strip(),
                            (body.get("side_effects") or "").strip(),
                            (body.get("notes") or "").strip(),
                            str(body.get("spacing_note") or "").strip()[:240],
                            0 if body.get("is_active") in (False, 0, "0", "false") else 1,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid}, 201)
                    return

                m_mchg = re.fullmatch(r"/api/medications/(\d+)/change-dose", path)
                if m_mchg:
                    mid = int(m_mchg.group(1))
                    mrow = conn.execute("SELECT * FROM medications WHERE id = ?", (mid,)).fetchone()
                    if not mrow:
                        self._send_error("Medication not found", 404)
                        return
                    m = dict(mrow)
                    old_amt = m.get("dosage_amount")
                    old_unit = str(m.get("dosage_unit") or "mg").strip()
                    old_dose = f"{old_amt:g} {old_unit}".strip() if old_amt not in (None, "") else old_unit
                    new_amt = _to_float(body.get("new_amount")) if body.get("new_amount") not in (None, "") else None
                    new_unit = str(body.get("new_unit") or old_unit).strip()[:24]
                    new_dose = str(body.get("new_dose") or (f"{new_amt:g} {new_unit}".strip() if new_amt is not None else "")).strip()[:80]
                    if not new_dose:
                        self._send_error("Enter a new dose amount.")
                        return
                    change_date = str(body.get("change_date") or dt.date.today().isoformat()).strip()[:10]
                    reason = str(body.get("reason") or "titration").strip()[:40]
                    prescriber = str(body.get("prescriber") or m.get("prescriber") or "").strip()[:120]
                    notes = str(body.get("notes") or "").strip()[:400]
                    today_iso = dt.date.today().isoformat()
                    mode_cd = str(body.get("mode") or ("future" if change_date > today_iso else "now")).strip().lower()
                    hold_ongoing = bool(body.get("hold_ongoing", True))
                    created_plan_id = None

                    if mode_cd == "future" and change_date > today_iso:
                        days_until = max(1, (dt.date.fromisoformat(change_date) - dt.date.today()).days)
                        try:
                            base_times = json.loads(m.get("times_json") or '["08:00"]')
                            if not isinstance(base_times, list) or not base_times:
                                base_times = ["08:00"]
                        except Exception:
                            base_times = ["08:00"]
                        is_up = (new_amt is not None and old_amt is not None and new_amt > float(old_amt))
                        p_type = "titration" if is_up else ("taper" if (new_amt is not None and old_amt is not None and new_amt < float(old_amt)) else "custom")
                        steps = [
                            {"label": f"Current ({old_dose})", "duration_days": days_until, "dosage": old_dose, "pills_per_dose": 1, "times": base_times, "with_food": bool(m.get("take_with_food")), "instructions": "Continue current dose until scheduled change date."},
                            {"label": f"New Dose ({new_dose})", "duration_days": max(1, int(body.get("new_duration_days") or 30)), "dosage": new_dose, "pills_per_dose": max(0.0, float(body.get("pills_per_dose") or 1)), "times": base_times, "with_food": bool(m.get("take_with_food")), "instructions": notes or f"Planned {reason} from {old_dose} → {new_dose}."},
                        ]
                        cur_p = conn.execute(
                            """INSERT INTO medication_plans (name, med_id, plan_type, start_date, steps_json, repeat_loop, hold_final_step, override_med_dose, notes, color_hex, is_active)
                               VALUES (?, ?, ?, ?, ?, 0, ?, 1, ?, ?, 1)""",
                            (
                                f"{m['name']}: {old_dose} → {new_dose}"[:120],
                                mid,
                                p_type,
                                today_iso,
                                json.dumps(steps),
                                1 if hold_ongoing else 0,
                                notes[:500],
                                m.get("color_hex") or "#3b82f6",
                            ),
                        )
                        created_plan_id = int(cur_p.lastrowid)
                        st_lbl = "scheduled"
                    else:
                        upd_pills = m.get("pills_remaining")
                        if body.get("pills_remaining") not in (None, ""):
                            upd_pills = max(0.0, float(body.get("pills_remaining")))
                        conn.execute(
                            "UPDATE medications SET dosage_amount = ?, dosage_unit = ?, pills_remaining = ?, prescriber = ? WHERE id = ?",
                            (new_amt if new_amt is not None else old_amt, new_unit, upd_pills, prescriber, mid),
                        )
                        st_lbl = "completed"

                    cur_c = conn.execute(
                        """INSERT INTO medication_dose_changes (med_id, change_date, old_dose, new_dose, reason, prescriber, notes, status)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (mid, change_date, old_dose, new_dose, reason, prescriber, notes, st_lbl),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "change_id": int(cur_c.lastrowid), "plan_id": created_plan_id, "status": st_lbl, "old_dose": old_dose, "new_dose": new_dose})
                    return

                m_mlog = re.fullmatch(r"/api/medications/(\d+)/log", path)
                if m_mlog:
                    mid = int(m_mlog.group(1))
                    mrow = conn.execute("SELECT * FROM medications WHERE id = ?", (mid,)).fetchone()
                    if not mrow:
                        self._send_error("Medication not found", 404)
                        return
                    status = (body.get("status") or "taken").strip().lower()
                    if status not in ("taken", "skipped", "snoozed"):
                        status = "taken"
                    ld = (body.get("log_date") or dt.date.today().isoformat()).strip()
                    lt = (body.get("log_time") or dt.datetime.now().strftime("%H:%M")).strip()
                    slot = (body.get("scheduled_slot") or "").strip()
                    dose_txt = (body.get("dose_taken") or "").strip()
                    notes = (body.get("notes") or "").strip()
                    side_effect_note = str(body.get("side_effect_note") or "").strip()[:300]
                    rating_raw = body.get("rating")
                    rating_val = max(1, min(5, _to_int(rating_raw, 0))) if rating_raw not in (None, "", 0, "0") else None
                    # If no explicit scheduled_slot was passed (e.g. Plan "Log Dose", card quick-take, or One-Time picker
                    # on a scheduled med), automatically mark off the closest remaining pending scheduled slot for this date!
                    if not slot and status == "taken":
                        try:
                            due_rows = (compute_medications(conn, target_date_str=ld) or {}).get("due_today") or []
                            pend_slots = [
                                str(it.get("scheduled_slot") or "").strip()
                                for it in due_rows
                                if int(it.get("med_id") or 0) == mid
                                and it.get("status") == "pending"
                                and str(it.get("scheduled_slot") or "").strip()
                            ]
                            if pend_slots:
                                def _slot_dist(s_hhmm: str) -> int:
                                    m1 = re.fullmatch(r"(\d{1,2}):(\d{2})", s_hhmm)
                                    m2 = re.fullmatch(r"(\d{1,2}):(\d{2})", lt)
                                    if not m1 or not m2:
                                        return 9999
                                    return abs((int(m1.group(1)) * 60 + int(m1.group(2))) - (int(m2.group(1)) * 60 + int(m2.group(2))))
                                slot = min(pend_slots, key=_slot_dist)
                        except Exception:
                            pass
                    # Replace existing log for same (med, date, slot) if slot specified
                    if slot:
                        existing = conn.execute(
                            "SELECT id, status FROM medication_logs WHERE med_id = ? AND log_date = ? AND scheduled_slot = ?",
                            (mid, ld, slot),
                        ).fetchone()
                        if existing:
                            prev_st = existing["status"]
                            conn.execute(
                                "UPDATE medication_logs SET status=?, log_time=?, dose_taken=?, notes=?, side_effect_note=?, rating=? WHERE id=?",
                                (status, lt, dose_txt, notes, side_effect_note, rating_val, existing["id"]),
                            )
                            if mrow["pills_remaining"] is not None:
                                rem = float(mrow["pills_remaining"])
                                if prev_st != "taken" and status == "taken":
                                    conn.execute("UPDATE medications SET pills_remaining = MAX(0, ?) WHERE id = ?", (round(rem - 1, 2), mid))
                                elif prev_st == "taken" and status != "taken":
                                    conn.execute("UPDATE medications SET pills_remaining = ? WHERE id = ?", (round(rem + 1, 2), mid))
                            conn.commit()
                            self._send_json({"ok": True, "id": existing["id"], "status": status, "scheduled_slot": slot})
                            return
                    cur = conn.execute(
                        """INSERT INTO medication_logs (med_id, log_date, log_time, scheduled_slot, status, dose_taken, notes, side_effect_note, rating)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (mid, ld, lt, slot, status, dose_txt, notes, side_effect_note, rating_val),
                    )
                    if status == "taken" and mrow["pills_remaining"] is not None:
                        rem = float(mrow["pills_remaining"])
                        conn.execute("UPDATE medications SET pills_remaining = MAX(0, ?) WHERE id = ?", (round(rem - 1, 2), mid))
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid, "status": status, "scheduled_slot": slot}, 201)
                    return

                if path == "/api/planner/blocks":
                    title = (body.get("title") or "").strip()
                    if not title:
                        self._send_error("Block title is required.")
                        return
                    bdate = (body.get("block_date") or dt.date.today().isoformat()).strip()
                    st = (body.get("start_time") or "").strip()
                    et = (body.get("end_time") or "").strip()
                    dur = max(5, _to_int(body.get("duration_min"), 60) or 60)
                    cur = conn.execute(
                        """INSERT INTO planner_blocks (
                            block_date, title, block_type, start_time, end_time, duration_min,
                            category, color_hex, priority, is_done, linked_type, linked_id, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            bdate,
                            title,
                            (body.get("block_type") or "timeblock").strip(),
                            st,
                            et,
                            dur,
                            (body.get("category") or "focus").strip(),
                            (body.get("color_hex") or "#00c805").strip(),
                            (body.get("priority") or "normal").strip(),
                            1 if body.get("is_done") else 0,
                            (body.get("linked_type") or "").strip(),
                            _to_int(body.get("linked_id")),
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid}, 201)
                    return

                m_ptog = re.fullmatch(r"/api/planner/blocks/(\d+)/toggle", path)
                if m_ptog:
                    bid = int(m_ptog.group(1))
                    row = conn.execute("SELECT is_done FROM planner_blocks WHERE id = ?", (bid,)).fetchone()
                    if not row:
                        self._send_error("Planner block not found", 404)
                        return
                    nxt = 0 if row["is_done"] else 1
                    conn.execute("UPDATE planner_blocks SET is_done = ? WHERE id = ?", (nxt, bid))
                    conn.commit()
                    self._send_json({"ok": True, "is_done": bool(nxt)})
                    return

                if path == "/api/planner/daily":
                    nd = (body.get("note_date") or dt.date.today().isoformat()).strip()
                    conn.execute(
                        """INSERT INTO planner_daily (
                            note_date, theme_word, top1, top1_done, top2, top2_done, top3, top3_done,
                            brain_dump, energy_level, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                        ON CONFLICT(note_date) DO UPDATE SET
                            theme_word=excluded.theme_word,
                            top1=excluded.top1, top1_done=excluded.top1_done,
                            top2=excluded.top2, top2_done=excluded.top2_done,
                            top3=excluded.top3, top3_done=excluded.top3_done,
                            brain_dump=excluded.brain_dump,
                            energy_level=excluded.energy_level,
                            updated_at=datetime('now')""",
                        (
                            nd,
                            (body.get("theme_word") or "").strip(),
                            (body.get("top1") or "").strip(),
                            1 if body.get("top1_done") else 0,
                            (body.get("top2") or "").strip(),
                            1 if body.get("top2_done") else 0,
                            (body.get("top3") or "").strip(),
                            1 if body.get("top3_done") else 0,
                            (body.get("brain_dump") or "").strip(),
                            _to_int(body.get("energy_level")),
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "note_date": nd})
                    return

                if path == "/api/transactions":
                    desc = (body.get("description") or "").strip()
                    if not desc:
                        self._send_error("Description is required")
                        return
                    tx_date = body.get("date") or dt.date.today().isoformat()
                    tx_type = body.get("type") or "expense"
                    amt = round(abs(_to_float(body.get("amount"))), 2)
                    acc_id = _to_int(body.get("account_id"))
                    to_acc_id = _to_int(body.get("to_account_id"))
                    tap_hash = ""
                    if body.get("source") == "ios_shortcut":
                        # iPhone Shortcut taps: skip one a statement/bank feed already lists, or the same tap logged twice.
                        probe = {"date": tx_date, "account_id": acc_id, "merchant": body.get("merchant") or desc,
                                 "description": desc, "amount": amt, "type": tx_type, "time": body.get("tap_time")}
                        why = tap_already_recorded(conn, probe)
                        if why:
                            self._send_json({"ok": True, "duplicate": True, "reason": why})
                            return
                        tap_hash = _sr_tap_hash(acc_id, body.get("tap_time"), amt, body.get("merchant") or desc)
                    cur = conn.execute(
                        """INSERT INTO transactions (
                            date, account_id, to_account_id, description, merchant, category,
                            type, amount, source, status, tags, notes, is_tax_deductible, tax_category, import_hash, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            tx_date,
                            acc_id,
                            to_acc_id,
                            desc,
                            (body.get("merchant") or desc).strip(),
                            body.get("category") or "Other",
                            tx_type,
                            amt,
                            body.get("source") or "manual",
                            body.get("status") or "cleared",
                            (body.get("tags") or "").strip(),
                            (body.get("notes") or "").strip(),
                            1 if body.get("is_tax_deductible") else 0,
                            (body.get("tax_category") or "").strip(),
                            tap_hash or None,
                        ),
                    )
                    if body.get("update_balance", True):
                        if tx_type == "transfer" and acc_id and to_acc_id:
                            _adjust_account_balance(conn, acc_id, "expense", amt, +1)
                            _adjust_account_balance(conn, to_acc_id, "income", amt, +1)
                        else:
                            _adjust_account_balance(conn, acc_id, tx_type, amt, +1)
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/import/preview":
                    content = body.get("content") or ""
                    filename = body.get("filename") or "upload.csv"
                    mapping = body.get("mapping")
                    invert = bool(body.get("invert_sign", False))
                    options = body.get("options") if isinstance(body.get("options"), dict) else {}
                    if body.get("account_id") not in (None, ""):
                        options["account_id"] = body.get("account_id")
                    result = preview_import(content, filename, conn, mapping, invert, options)
                    self._send_json(result)
                    return

                if path == "/api/email/local-cache/clear":
                    rc = conn.execute("DELETE FROM mail_cache")
                    conn.commit()
                    self._send_json({"ok": True, "deleted": int(rc.rowcount or 0)})
                    return

                if path == "/api/email/cache/store":
                    st_cfg = get_settings(conn)
                    if str(st_cfg.get("mail_local_store") or "false").lower() != "true":
                        self._send_error("Local email storage is disabled. Enable it in Settings → Mail first.", 403)
                        return
                    msgs = body.get("messages") or []
                    acc_id = _to_int(body.get("account_id")) or 0
                    folder = str(body.get("folder") or "INBOX")[:80]
                    saved = 0
                    for m in msgs[:200]:
                        uid = str(m.get("uid") or "").strip()[:80]
                        if not uid:
                            continue
                        conn.execute(
                            """INSERT INTO mail_cache (
                                account_id, folder, uid, message_id, subject, from_addr, to_addr,
                                date_iso, snippet, body_text, body_html, is_seen, is_flagged, has_attachments
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            ON CONFLICT(account_id, folder, uid) DO UPDATE SET
                                subject=excluded.subject, snippet=excluded.snippet,
                                body_text=COALESCE(NULLIF(excluded.body_text,''), mail_cache.body_text),
                                body_html=COALESCE(NULLIF(excluded.body_html,''), mail_cache.body_html),
                                is_seen=excluded.is_seen, is_flagged=excluded.is_flagged,
                                cached_at=datetime('now')""",
                            (
                                acc_id, folder, uid, str(m.get("message_id") or "")[:200],
                                str(m.get("subject") or "")[:300], str(m.get("from_addr") or m.get("from") or "")[:240],
                                str(m.get("to_addr") or m.get("to") or "")[:240], str(m.get("date_iso") or m.get("date") or "")[:64],
                                str(m.get("snippet") or "")[:400], str(m.get("body_text") or "")[:200000],
                                str(m.get("body_html") or "")[:400000],
                                1 if m.get("is_seen") else 0, 1 if m.get("is_flagged") else 0,
                                1 if m.get("has_attachments") else 0,
                            ),
                        )
                        saved += 1
                    conn.commit()
                    self._send_json({"ok": True, "saved": saved})
                    return

                if path == "/api/joint/members":
                    try:
                        mem = joint_add_member(conn, body)
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "member": mem, "summary": compute_joint_summary(conn)}, 201)
                    return

                if path == "/api/joint/scope":
                    try:
                        sc = joint_set_scope(
                            conn,
                            str(body.get("table_name") or ""),
                            int(body.get("record_id") or 0),
                            scope=str(body.get("scope") or "joint"),
                            member_id=_to_int(body.get("member_id")) if body.get("member_id") not in (None, "") else None,
                            split_pct=float(body.get("split_pct") if body.get("split_pct") not in (None, "") else 50.0),
                        )
                    except (ValueError, TypeError) as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "scope": sc, "summary": compute_joint_summary(conn)}, 201)
                    return

                if path == "/api/joint/scope/clear":
                    ok = joint_clear_scope(conn, str(body.get("table_name") or ""), int(body.get("record_id") or 0))
                    self._send_json({"ok": ok, "summary": compute_joint_summary(conn)})
                    return

                if path == "/api/locks":
                    tname = str(body.get("table_name") or "").strip()
                    sc = str(body.get("scope") or "record").strip()
                    rid = _to_int(body.get("record_id")) if body.get("record_id") not in (None, "") else None
                    ldate = str(body.get("lock_date") or "").strip()[:10]
                    reason = str(body.get("reason") or "").strip()
                    try:
                        rec = lock_record(conn, tname, rid, scope=sc, lock_date=ldate, reason=reason, source="manual")
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "lock": rec}, 201)
                    return

                if path == "/api/locks/unlock":
                    lid = _to_int(body.get("id"))
                    if lid:
                        ok = unlock_by_id(conn, lid)
                        self._send_json({"ok": ok})
                        return
                    cnt = unlock_record(
                        conn,
                        str(body.get("table_name") or "").strip(),
                        _to_int(body.get("record_id")) if body.get("record_id") not in (None, "") else None,
                        str(body.get("lock_date") or "").strip()[:10],
                    )
                    self._send_json({"ok": cnt > 0, "unlocked": cnt})
                    return

                if path == "/api/import/commit":
                    rows = body.get("rows") or []
                    acc_id = _to_int(body.get("account_id"))
                    filename = body.get("filename") or "upload.csv"
                    fmt = body.get("format") or "csv"
                    skip_dups = bool(body.get("skip_duplicates", True))
                    update_bal = bool(body.get("update_balance", False))
                    prot_imp = body.get("protect_imported") if "protect_imported" in body else None
                    res = commit_import(conn, rows, acc_id, filename, fmt, skip_dups, update_bal, protect_imported=prot_imp)
                    if res.get("error") and res.get("imported", 0) == 0:
                        self._send_json(res, 409)
                        return
                    self._send_json(res, 201)
                    return

                if path == "/api/transactions/clean-merchants":
                    clean_cats = body.get("clean_categories", True) not in (False, 0, "0", "false")
                    res = clean_existing_merchants(conn, clean_categories=clean_cats)
                    self._send_json(res)
                    return

                # ---------- Teller.io Bank Sync & Transfer Matching ----------
                if path == "/api/plaid/test-connection":
                    slot = str(body.get("slot") or "primary").strip().lower()
                    self._send_json(test_plaid_connection(slot=slot))
                    return
                if path == "/api/plaid/link-token":
                    try:
                        enr_id = _to_int(body.get("enrollment_id"))
                        acc_tok = ""
                        slot = str(body.get("slot") or "primary").strip().lower()
                        if enr_id:
                            erow = conn.execute("SELECT access_token, COALESCE(app_slot, 'primary') AS app_slot FROM plaid_enrollments WHERE id = ?", (enr_id,)).fetchone()
                            acc_tok = str(erow["access_token"] or "") if erow else ""
                            if erow:
                                slot = str(erow["app_slot"] or "primary")
                        prods = body.get("products") if isinstance(body.get("products"), list) else None
                        extra_prods = body.get("additional_consented_products") if isinstance(body.get("additional_consented_products"), list) else None
                        mode = str(body.get("mode") or "bank").strip().lower()
                        self._send_json(plaid_create_link_token(access_token=acc_tok, products=prods, mode=mode, slot=slot, additional_consented_products=extra_prods))
                    except PlaidError as pe:
                        self._send_json({"ok": False, "error": str(pe)}, pe.status or 400)
                    return
                if path == "/api/plaid/import-bundle":
                    st_cfg = get_settings(conn)
                    if str(st_cfg.get("plaid_sync_keys_e2ee") or "false").lower() != "true":
                        self._send_json({"ok": False, "skipped": True, "reason": "plaid_sync_keys_e2ee is disabled"})
                        return
                    res = import_plaid_bundle(conn, body.get("bundle") or body)
                    self._send_json(res)
                    return

                if path == "/api/plaid/enrollments":
                    try:
                        res = plaid_exchange_enrollment(
                            conn,
                            public_token=str(body.get("public_token") or ""),
                            access_token=str(body.get("access_token") or ""),
                            institution_name=str(body.get("institution_name") or ""),
                            slot=str(body.get("slot") or "primary"),
                            institution_id=str(body.get("institution_id") or ""),
                        )
                        self._send_json(res, 201)
                    except PlaidError as pe:
                        self._send_json({"ok": False, "error": str(pe)}, pe.status or 400)
                    return
                m_prf = re.fullmatch(r"/api/plaid/enrollments/(\d+)/refresh", path)
                if m_prf:
                    try:
                        self._send_json(plaid_refresh_enrollment(conn, int(m_prf.group(1))))
                    except PlaidError as pe:
                        self._send_json({"ok": False, "error": str(pe), "needs_relink": pe.needs_relink}, pe.status or 400)
                    return
                if path == "/api/plaid/repair":
                    from .plaid_repair import run_repair
                    self._send_json(run_repair(conn, dry_run=body.get("dry_run", True) is not False, extra_backup_dir=str(body.get("backup_dir") or "")[:500]))
                    return
                if path == "/api/plaid/sync":
                    res = sync_all_plaid(conn, enrollment_id=_to_int(body.get("enrollment_id")))
                    self._send_json(res)
                    return
                if path == "/api/plaid/sync-investments":
                    from .plaid_sync import sync_plaid_investments
                    res = sync_plaid_investments(
                        conn,
                        enrollment_id=_to_int(body.get("enrollment_id")),
                        days=_to_int(body.get("days")) or 90,
                    )
                    self._send_json(res)
                    return
                if path == "/api/plaid/clean-descriptions":
                    from .plaid_sync import clean_existing_plaid_transactions
                    res = clean_existing_plaid_transactions(conn, dry_run=bool(body.get("dry_run", False)))
                    self._send_json(res)
                    return
                m_pcm = re.fullmatch(r"/api/plaid/enrollments/(\d+)/create-missing-locals", path)
                if m_pcm:
                    self._send_json(plaid_create_missing_locals(conn, int(m_pcm.group(1))))
                    return
                if path == "/api/plaid/ack-push":
                    update_plaid_config({"pending_e2ee_push": False})
                    self._send_json({"ok": True})
                    return
                if path == "/api/teller/test-connection":
                    self._send_json(teller_test_connection())
                    return

                if path == "/api/teller/enrollments":
                    try:
                        res = teller_create_enrollment(
                            conn,
                            str(body.get("access_token") or ""),
                            str(body.get("institution_name") or ""),
                            str(body.get("enrollment_id") or ""),
                        )
                        self._send_json(res, 201)
                    except TellerError as te:
                        self._send_json({"ok": False, "error": str(te), "needs_relink": te.needs_relink}, te.status or 400)
                    return

                if path == "/api/teller/sync":
                    rb_raw = body.get("refresh_balances") if "refresh_balances" in body else None
                    res = teller_sync_all(
                        conn,
                        force=True,
                        enrollment_id=_to_int(body.get("enrollment_id")),
                        teller_account_row_id=_to_int(body.get("teller_account_id")),
                        refresh_balances=None if rb_raw is None else bool(rb_raw),
                    )
                    self._send_json(res)
                    return

                m_tcm = re.fullmatch(r"/api/teller/enrollments/(\d+)/create-missing-locals", path)
                if m_tcm:
                    res = teller_create_missing_locals(conn, int(m_tcm.group(1)))
                    self._send_json(res, 200 if res.get("ok") else 404)
                    return

                if path == "/api/teller/ack-push":
                    update_teller_config({"pending_e2ee_push": False})
                    self._send_json({"ok": True})
                    return

                if path == "/api/transactions/match-transfers":
                    self._send_json(match_transfers(conn))
                    return

                if path == "/api/transactions/auto-match-loan-payments":
                    force_run = bool((body or {}).get("force", True))
                    self._send_json(match_loan_payments(conn, require_enabled=not force_run))
                    return

                if path == "/api/transactions/link-transfer":
                    res = link_transactions(conn, _to_int(body.get("id_a"), 0) or 0, _to_int(body.get("id_b"), 0) or 0)
                    self._send_json(res, 200 if res.get("ok") else 400)
                    return

                m_unl = re.fullmatch(r"/api/transactions/(\d+)/unlink-transfer", path)
                if m_unl:
                    res = unlink_transaction(conn, int(m_unl.group(1)))
                    self._send_json(res, 200 if res.get("ok") else 404)
                    return

                if path == "/api/spark/dedupe":
                    from .gig_platforms import find_duplicate_gig_entries
                    self._send_json(find_duplicate_gig_entries(conn, remove=bool((body or {}).get("confirm"))))
                    return

                if path == "/api/spark/scan-deposits":
                    from .gig_platforms import reconcile_gig_deposits
                    dry = bool((body or {}).get("dry_run"))
                    self._send_json(reconcile_gig_deposits(conn, dry_run=dry))
                    return

                if path == "/api/spark":
                    ws = body.get("week_start") or dt.date.today().isoformat()
                    we = body.get("week_end") or ws
                    from .gig_platforms import platform_name_map
                    _pmap = platform_name_map(get_settings())
                    platform = str(body.get("platform") or "spark").strip().lower()[:40] or "spark"
                    platform_label = _pmap.get(platform) or str(body.get("platform_name") or ("Walmart Spark" if platform == "spark" else platform.replace("_", " ").title())).strip()
                    base = round(_to_float(body.get("base_pay")), 2)
                    tips = round(_to_float(body.get("tips")), 2)
                    inc = round(_to_float(body.get("incentives")), 2)
                    odo_s = _to_float(body.get("odometer_start")) if body.get("odometer_start") not in (None, "") else None
                    odo_e = _to_float(body.get("odometer_end")) if body.get("odometer_end") not in (None, "") else None
                    miles = _to_float(body.get("mileage"))
                    if miles <= 0 and odo_s is not None and odo_e is not None and odo_e > odo_s:
                        miles = round(odo_e - odo_s, 1)
                    hrs = round(_to_float(body.get("hours_worked")), 2)
                    trips = _to_int(body.get("trips_count"), 0) or 0
                    gas = round(_to_float(body.get("gas_expense")), 2)
                    other = round(_to_float(body.get("other_expenses")), 2)
                    dep_acc = _to_int(body.get("deposit_account_id"))

                    tx_id = None
                    if body.get("also_log_transaction", True) and (base + tips + inc) > 0:
                        gross = round(base + tips + inc, 2)
                        cur_tx = conn.execute(
                            """INSERT INTO transactions (
                                date, account_id, description, merchant, category, type, amount, source, notes, is_demo
                            ) VALUES (?, ?, ?, ?, ?, 'income', ?, ?, ?, 0)""",
                            (we, dep_acc, f"{platform_label} Payout ({ws} to {we})", platform_label, platform_label, gross, platform, f"{miles:.1f} mi • {hrs:.1f} hrs • Tips ${tips:.2f}"),
                        )
                        tx_id = cur_tx.lastrowid
                        _adjust_account_balance(conn, dep_acc, "income", gross, +1)

                    cur = conn.execute(
                        """INSERT INTO spark_entries (
                            platform, week_start, week_end, base_pay, tips, incentives, mileage, hours_worked,
                            trips_count, gas_expense, other_expenses, odometer_start, odometer_end,
                            deposit_account_id, synced_transaction_id, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (platform, ws, we, base, tips, inc, miles, hrs, trips, gas, other, odo_s, odo_e, dep_acc, tx_id, (body.get("notes") or "").strip()),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "platform": platform, "ok": True}, 201)
                    return

                if path == "/api/backup/restore":
                    res = restore_full_backup(body)
                    self._send_json(res, 200)
                    return

                if path == "/api/jobs":
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Job / employer name is required")
                        return
                    cur = conn.execute(
                        """INSERT INTO jobs (
                            name, role, pay_type, hourly_rate, salary_annual, overtime_multiplier,
                            pay_frequency, default_hours, deposit_account_id, color, is_active, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            name,
                            (body.get("role") or "").strip(),
                            body.get("pay_type") or "hourly",
                            _to_float(body.get("hourly_rate")),
                            _to_float(body.get("salary_annual")),
                            _to_float(body.get("overtime_multiplier"), 1.5),
                            body.get("pay_frequency") or "biweekly",
                            _to_float(body.get("default_hours"), 60.0),
                            _to_int(body.get("deposit_account_id")),
                            body.get("color") or "#3b82f6",
                            0 if body.get("is_active") is False else 1,
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/goals":
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Goal name is required")
                        return
                    target = round(max(0.0, _to_float(body.get("target_amount"))), 2)
                    current = round(max(0.0, _to_float(body.get("current_amount"))), 2)
                    cur = conn.execute(
                        """INSERT INTO goals (
                            name, category, target_amount, current_amount, target_date,
                            linked_account_id, icon, color, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            name,
                            body.get("category") or "item",
                            target,
                            current,
                            body.get("target_date") or None,
                            _to_int(body.get("linked_account_id")),
                            (body.get("icon") or "🎯").strip(),
                            body.get("color") or "#00c805",
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/people/merge":
                    import re as _re
                    from_name = (body.get("from_name") or "").strip()
                    into_name = (body.get("into_name") or "").strip()
                    if not from_name or not into_name:
                        self._send_error("Both from_name and into_name are required")
                        return
                    fl = from_name.lower()
                    il = into_name.lower()
                    _canon = lambda s: " ".join(_re.sub(r"[^a-z0-9\s]+", " ", str(s or "").lower()).split())
                    fc = _canon(from_name)
                    ic = _canon(into_name)
                    updated = 0
                    for sr in conn.execute("SELECT id, player_name, team_members_json FROM disc_golf_scores").fetchall():
                        pn = str(sr["player_name"] or "").strip()
                        changed = False
                        new_pn = pn
                        if pn.lower() == fl or (fc and _canon(pn) == fc):
                            if pn != into_name:
                                new_pn = into_name
                                changed = True
                        elif any(sep in pn for sep in ("+", "&", "/")):
                            parts = _re.split(r"\s*([+&/])\s*", pn)
                            new_parts = [into_name if (i % 2 == 0 and (p.strip().lower() == fl or (fc and _canon(p) == fc))) else p for i, p in enumerate(parts)]
                            cand = "".join(f" {p} " if i % 2 == 1 else p for i, p in enumerate(new_parts)).strip()
                            if cand != pn:
                                new_pn = cand
                                changed = True
                        tm_raw = sr["team_members_json"] or "[]"
                        new_tm_raw = tm_raw
                        try:
                            tm = json.loads(tm_raw)
                            if isinstance(tm, list) and any((str(x).strip().lower() == fl or (fc and _canon(x) == fc)) for x in tm):
                                tm2 = []
                                seen_tm: set[str] = set()
                                for x in tm:
                                    xn = into_name if (str(x).strip().lower() == fl or (fc and _canon(x) == fc)) else str(x).strip()
                                    xk = _canon(xn) or xn.lower()
                                    if xn and xk not in seen_tm:
                                        seen_tm.add(xk)
                                        tm2.append(xn)
                                new_tm_raw = json.dumps(tm2)
                                changed = True
                        except Exception:
                            pass
                        if changed:
                            conn.execute(
                                "UPDATE disc_golf_scores SET player_name=?, team_members_json=? WHERE id=?",
                                (new_pn, new_tm_raw, int(sr["id"])),
                            )
                            updated += 1
                    # Collapse duplicate saved_people rows matching from_name / into_name canonically
                    all_sp = conn.execute("SELECT id, name, nickname, sports_json, is_me, default_notes FROM saved_people WHERE is_active = 1 ORDER BY is_me DESC, id ASC").fetchall()
                    matched_sp = [r for r in all_sp if _canon(r["name"]) in (fc, ic)]
                    if matched_sp:
                        keep_row = matched_sp[0]
                        merged_me = 1 if any(int(r["is_me"] or 0) == 1 for r in matched_sp) else 0
                        merged_sports: list[str] = []
                        for r in matched_sp:
                            try:
                                for sp_item in json.loads(r["sports_json"] or '["disc_golf","running"]'):
                                    s_low = str(sp_item).strip().lower()
                                    if s_low and s_low not in merged_sports:
                                        merged_sports.append(s_low)
                            except Exception:
                                pass
                        conn.execute(
                            "UPDATE saved_people SET name = ?, is_me = ?, sports_json = ? WHERE id = ?",
                            (into_name, merged_me, json.dumps(merged_sports or ["disc_golf", "running"]), int(keep_row["id"])),
                        )
                        for extra_r in matched_sp[1:]:
                            conn.execute("UPDATE saved_people SET is_active = 0 WHERE id = ?", (int(extra_r["id"]),))
                    conn.commit()
                    self._send_json({"ok": True, "updated_scores": updated, "into_name": into_name})
                    return

                if path == "/api/people/set-me":
                    target_name = (body.get("name") or "").strip()
                    target_id = _to_int(body.get("id"))
                    mode = str(body.get("mode") or "add").strip().lower()
                    if target_id:
                        row = conn.execute("SELECT id, name FROM saved_people WHERE id = ?", (target_id,)).fetchone()
                        if row:
                            target_name = str(row["name"] or "").strip()
                    if not target_name:
                        self._send_error("Person name or id is required")
                        return
                    tl = target_name.lower()
                    if mode == "replace":
                        conn.execute("UPDATE saved_people SET is_me = 0")
                    next_val = 0 if mode == "remove" else 1
                    existing = conn.execute("SELECT id FROM saved_people WHERE LOWER(TRIM(name)) = ? AND is_active = 1", (tl,)).fetchone()
                    if existing:
                        conn.execute("UPDATE saved_people SET is_me = ? WHERE id = ?", (next_val, int(existing["id"])))
                    elif next_val == 1:
                        conn.execute(
                            "INSERT INTO saved_people (name, nickname, sports_json, is_me, color_hex, default_notes, is_active) VALUES (?, '', '[\"disc_golf\",\"running\"]', 1, '#00c805', '', 1)",
                            (target_name,),
                        )
                    # Keep solo disc_golf_scores.is_me aligned across ALL names currently marked is_me=1
                    me_set = {
                        str(r["name"] or "").strip().lower()
                        for r in conn.execute("SELECT name FROM saved_people WHERE is_active = 1 AND is_me = 1").fetchall()
                        if str(r["name"] or "").strip()
                    }
                    for sr in conn.execute("SELECT id, player_name, is_team, team_members_json FROM disc_golf_scores").fetchall():
                        pn_raw = str(sr["player_name"] or "").strip()
                        pn_low = pn_raw.lower()
                        replace_you = bool(body.get("replace_with_you"))
                        if int(sr["is_team"] or 0):
                            try:
                                tm = json.loads(sr["team_members_json"] or "[]")
                            except Exception:
                                tm = []
                            if isinstance(tm, list) and any(str(m).strip().lower() in me_set for m in tm):
                                if replace_you:
                                    new_tm = ["You" if str(m).strip().lower() in me_set else str(m).strip() for m in tm]
                                    parts = [p.strip() for p in re.split(r"\s*[+&/]\s*", pn_raw) if p.strip()]
                                    new_pn = " + ".join("You" if p.lower() in me_set else p for p in parts) if len(parts) >= 2 else pn_raw
                                    conn.execute("UPDATE disc_golf_scores SET is_me = 1, player_name = ?, team_members_json = ? WHERE id = ?", (new_pn, json.dumps(new_tm), int(sr["id"])))
                                else:
                                    conn.execute("UPDATE disc_golf_scores SET is_me = 1 WHERE id = ?", (int(sr["id"]),))
                            continue
                        is_match = 1 if pn_low in me_set or pn_low == "you" else 0
                        if is_match and replace_you and pn_raw != "You":
                            conn.execute("UPDATE disc_golf_scores SET is_me = 1, player_name = 'You' WHERE id = ?", (int(sr["id"]),))
                        else:
                            conn.execute("UPDATE disc_golf_scores SET is_me = ? WHERE id = ?", (is_match, int(sr["id"])))
                    conn.commit()
                    self._send_json({"ok": True, "me_name": target_name, "mode": mode, "me_names": sorted(me_set)})
                    return

                if path == "/api/disc-golf/normalize-me":
                    # Applies the client's plan (static/community.js planSelfCleanup) so the account owner is ONE player ("You").
                    # Only ids the client lists are touched; is_me is only ever SET here, never cleared.
                    ppl_ids = [int(x) for x in (body.get("people_ids") or []) if str(x).lstrip("-").isdigit()]
                    upd_in = body.get("scores") or []
                    if not isinstance(upd_in, list):
                        upd_in = []
                    people_marked = 0
                    scores_updated = 0
                    for pid in ppl_ids:
                        people_marked += conn.execute("UPDATE saved_people SET is_me = 1 WHERE id = ? AND is_active = 1 AND is_me = 0", (pid,)).rowcount
                    for u in upd_in:
                        if not isinstance(u, dict) or not str(u.get("id", "")).isdigit():
                            continue
                        new_name = " ".join(str(u.get("player_name") or "").split())
                        if not new_name:
                            continue
                        tm_raw = u.get("team_members_json")
                        if isinstance(tm_raw, list):
                            tm_raw = json.dumps([str(x).strip() for x in tm_raw if str(x).strip()])
                        if isinstance(tm_raw, str) and tm_raw.strip():
                            try:
                                if not isinstance(json.loads(tm_raw), list):
                                    tm_raw = None
                            except Exception:
                                tm_raw = None
                        else:
                            tm_raw = None
                        if tm_raw is not None:
                            rc = conn.execute("UPDATE disc_golf_scores SET player_name = ?, is_me = 1, team_members_json = ? WHERE id = ?", (new_name, tm_raw, int(u["id"]))).rowcount
                        else:
                            rc = conn.execute("UPDATE disc_golf_scores SET player_name = ?, is_me = 1 WHERE id = ?", (new_name, int(u["id"]))).rowcount
                        scores_updated += rc
                    conn.commit()
                    self._send_json({"ok": True, "people_marked": people_marked, "scores_updated": scores_updated})
                    return

                if path == "/api/disc-golf/cleanup/apply":
                    del_ids =[int(x) for x in (body.get("delete_round_ids") or []) if str(x).isdigit()]
                    deleted = 0
                    for rid in del_ids:
                        conn.execute("DELETE FROM disc_golf_scores WHERE round_id = ?", (rid,))
                        rc = conn.execute("DELETE FROM disc_golf_rounds WHERE id = ?", (rid,)).rowcount
                        if rc:
                            deleted += 1
                    normalized = 0
                    if body.get("normalize_names"):
                        for sr in conn.execute("SELECT id, player_name FROM disc_golf_scores").fetchall():
                            raw_n = str(sr["player_name"] or "")
                            clean_n = " ".join(raw_n.split())
                            if clean_n != raw_n:
                                conn.execute("UPDATE disc_golf_scores SET player_name = ? WHERE id = ?", (clean_n, int(sr["id"])))
                                normalized += 1
                    conn.commit()
                    self._send_json({"ok": True, "deleted_rounds": deleted, "normalized_names": normalized})
                    return

                if path == "/api/people":
                    import re as _re_ppl
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Person name is required")
                        return
                    sports = body.get("sports")
                    if not isinstance(sports, list):
                        sports_raw = body.get("sports_json") or '["disc_golf","running"]'
                        try:
                            sports = json.loads(sports_raw) if isinstance(sports_raw, str) else ["disc_golf", "running"]
                        except Exception:
                            sports = ["disc_golf", "running"]
                    sports = [str(s).strip().lower() for s in sports if str(s).strip()] or ["disc_golf", "running"]
                    is_me = 1 if body.get("is_me") in (True, 1, "1", "true", "on") else 0
                    ck_new = " ".join(_re_ppl.sub(r"[^a-z0-9\s]+", " ", name.lower()).split())
                    existing_sp = None
                    for er in conn.execute("SELECT * FROM saved_people WHERE is_active = 1 ORDER BY is_me DESC, id ASC").fetchall():
                        ck_er = " ".join(_re_ppl.sub(r"[^a-z0-9\s]+", " ", str(er["name"] or "").lower()).split())
                        if ck_new and ck_er == ck_new:
                            existing_sp = er
                            break
                    if existing_sp is not None:
                        try:
                            old_sp = json.loads(existing_sp["sports_json"] or '["disc_golf","running"]')
                        except Exception:
                            old_sp = []
                        merged_sp = list(dict.fromkeys([*(str(x).strip().lower() for x in old_sp if str(x).strip()), *sports])) or ["disc_golf", "running"]
                        new_nick = (body.get("nickname") or "").strip() or (existing_sp["nickname"] or "")
                        new_notes = (body.get("default_notes") or "").strip() or (existing_sp["default_notes"] or "")
                        new_me = 1 if (is_me or int(existing_sp["is_me"] or 0) == 1) else 0
                        conn.execute(
                            "UPDATE saved_people SET name=?, nickname=?, sports_json=?, is_me=?, color_hex=?, default_notes=? WHERE id=?",
                            (name, new_nick, json.dumps(merged_sp), new_me, (body.get("color_hex") or existing_sp["color_hex"] or "#3b82f6").strip(), new_notes, int(existing_sp["id"])),
                        )
                        conn.commit()
                        self._send_json({"id": int(existing_sp["id"]), "ok": True, "merged_existing": True}, 200)
                        return
                    cur = conn.execute(
                        """INSERT INTO saved_people (name, nickname, sports_json, is_me, color_hex, default_notes, is_active)
                        VALUES (?, ?, ?, ?, ?, ?, 1)""",
                        (
                            name,
                            (body.get("nickname") or "").strip(),
                            json.dumps(sports),
                            is_me,
                            (body.get("color_hex") or "#3b82f6").strip(),
                            (body.get("default_notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/disc-golf/courses":
                    from .db import ensure_disc_golf_courses_schema as _ensure_dgc
                    from .starter_courses import normalize_course_name as _norm_cn, _merge_hole_pins as _merge_hp
                    _ensure_dgc(conn)
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Course name is required")
                        return
                    hc = max(1, min(36, _to_int(body.get("holes_count"), 18) or 18))
                    hp_str = str(body.get("hole_pars") or "").strip()
                    hp_list = [max(1, min(10, _to_int(x, 3) or 3)) for x in hp_str.split(",") if x.strip()][:hc] if hp_str else []
                    cpar = sum(hp_list) if len(hp_list) == hc else (_to_int(body.get("course_par"), hc * 3) or hc * 3)
                    hn_raw = body.get("hole_notes_json")
                    hn_str = json.dumps(hn_raw) if isinstance(hn_raw, dict) else (str(hn_raw).strip() if hn_raw else "{}")
                    hpins_raw = body.get("hole_pins_json")
                    hpins_str = json.dumps(hpins_raw) if isinstance(hpins_raw, dict) else (str(hpins_raw).strip() if hpins_raw else "{}")
                    ck_new = _norm_cn(name)
                    existing_c = None
                    if ck_new:
                        for cr in conn.execute("SELECT * FROM disc_golf_courses WHERE COALESCE(is_active, 1)=1 ORDER BY id ASC").fetchall():
                            if _norm_cn(cr["name"] or "") == ck_new:
                                existing_c = dict(cr)
                                break
                    if existing_c is not None:
                        merged_pins = _merge_hp(hpins_str, existing_c.get("hole_pins_json"))
                        conn.execute(
                            """UPDATE disc_golf_courses SET name=?, layout=?, pin_config=?, holes_count=?, course_par=?,
                                   hole_pars=?, hole_distances=?, hole_labels=?, hole_notes_json=?, hole_pins_json=?,
                                   distance_unit=?, location=?, notes=? WHERE id=?""",
                            (
                                name,
                                (body.get("layout") or existing_c.get("layout") or "Main 18").strip(),
                                (body.get("pin_config") or existing_c.get("pin_config") or "").strip(),
                                hc, cpar,
                                hp_str or existing_c.get("hole_pars") or "",
                                str(body.get("hole_distances") or existing_c.get("hole_distances") or "").strip(),
                                str(body.get("hole_labels") or existing_c.get("hole_labels") or "").strip(),
                                hn_str if hn_str != "{}" else (existing_c.get("hole_notes_json") or "{}"),
                                merged_pins,
                                "m" if str(body.get("distance_unit") or existing_c.get("distance_unit") or "ft").lower() == "m" else "ft",
                                (body.get("location") or existing_c.get("location") or "").strip(),
                                (body.get("notes") or existing_c.get("notes") or "").strip(),
                                int(existing_c["id"]),
                            ),
                        )
                        conn.commit()
                        self._send_json({"id": int(existing_c["id"]), "ok": True, "merged_existing": True}, 200)
                        return
                    cur = conn.execute(
                        """INSERT INTO disc_golf_courses (
                            name, layout, pin_config, holes_count, course_par, hole_pars,
                            hole_distances, hole_labels, hole_notes_json, hole_pins_json, distance_unit,
                            location, notes, is_active
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                        (
                            name,
                            (body.get("layout") or "Main 18").strip(),
                            (body.get("pin_config") or "").strip(),
                            hc,
                            cpar,
                            hp_str,
                            str(body.get("hole_distances") or "").strip(),
                            str(body.get("hole_labels") or "").strip(),
                            hn_str,
                            hpins_str,
                            "m" if str(body.get("distance_unit") or "ft").lower() == "m" else "ft",
                            (body.get("location") or "").strip(),
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/disc-golf/discs":
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Disc name/mold is required")
                        return
                    from .db import auto_disc_category, normalize_disc_category
                    _opt_f = lambda k: _to_float(body.get(k)) if body.get(k) not in (None, "") else None
                    sp_v = _opt_f("speed")
                    gl_v = _opt_f("glide")
                    tn_v = _opt_f("turn")
                    fd_v = _opt_f("fade")
                    sn_v = _opt_f("stability_num")
                    cat_ov = normalize_disc_category(body.get("category_override"))
                    eff_cat = cat_ov or auto_disc_category(sp_v, gl_v, tn_v, fd_v)
                    stab_ov = (body.get("stability_override") or "").strip()
                    if stab_ov not in ("Overstable", "Stable / Neutral", "Understable"):
                        stab_ov = ""
                    raw_photo = str(body.get("photo_data") or "").strip()
                    if raw_photo and (not raw_photo.startswith("data:image/") or len(raw_photo) > 450_000):
                        self._send_error("Photo must be a compressed image under ~330 KB.", 400)
                        return
                    cur = conn.execute(
                        """INSERT INTO disc_golf_discs (
                            name, brand, plastic, category, category_override, weight_g, speed, glide, turn, fade, stability_num,
                            color_hex, color_name, stability_override, status, aces, price, notes, photo_data, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            name,
                            (body.get("brand") or "").strip(),
                            (body.get("plastic") or "").strip(),
                            eff_cat,
                            cat_ov,
                            _to_int(body.get("weight_g")),
                            sp_v,
                            gl_v,
                            tn_v,
                            fd_v,
                            sn_v,
                            body.get("color_hex") or "#3b82f6",
                            (body.get("color_name") or "").strip(),
                            stab_ov,
                            body.get("status") or "in_bag",
                            _to_int(body.get("aces"), 0) or 0,
                            _to_float(body.get("price")) if body.get("price") not in (None, "") else None,
                            (body.get("notes") or "").strip(),
                            raw_photo,
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/disc-golf/import-udisc-preview":
                    content = body.get("content") or ""
                    pref = (body.get("preferred_player") or "").strip()
                    if not pref:
                        row = conn.execute("SELECT value FROM settings WHERE key='user_name'").fetchone()
                        pref = row["value"] if row else ""
                    try:
                        parsed = parse_udisc_csv(content, preferred_player=pref)
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                        return
                    existing_keys = {
                        (r["date"], (r["course_name"] or "").strip().lower(), (r["layout"] or "").strip().lower())
                        for r in conn.execute("SELECT date, course_name, layout FROM disc_golf_rounds").fetchall()
                    }
                    from .starter_courses import match_course_name as _match_dg_course
                    saved_courses = [dict(r) for r in conn.execute("SELECT * FROM disc_golf_courses WHERE COALESCE(is_active, 1)=1").fetchall()]
                    dup_count = 0
                    matched_count = 0
                    for rd in parsed["rounds"]:
                        mc = _match_dg_course(rd["course_name"], saved_courses)
                        if mc:
                            rd["matched_course_name"] = mc["name"]
                            rd["matched_course_id"] = mc["id"]
                            matched_count += 1
                        k = (rd["date"], (mc["name"] if mc else rd["course_name"]).strip().lower(), rd["layout"].strip().lower())
                        rd["is_duplicate"] = k in existing_keys
                        if rd["is_duplicate"]:
                            dup_count += 1
                    parsed["duplicate_count"] = dup_count
                    parsed["matched_courses_count"] = matched_count
                    self._send_json(parsed)
                    return

                if path == "/api/disc-golf/import-udisc-commit":
                    rounds_in = body.get("rounds") or []
                    if not isinstance(rounds_in, list) or not rounds_in:
                        self._send_error("No rounds to import.")
                        return
                    allow_dup = bool(body.get("allow_duplicates"))
                    me_player = (body.get("me_player") or "").strip().lower()
                    def _canon_me(s: Any) -> str:
                        # Same normaliser as /api/people: case, spacing and punctuation never make "Sam" and "sam." two people.
                        return " ".join(re.sub(r"[^a-z0-9\s]+", " ", str(s or "").lower()).split())
                    me_aliases = {
                        _canon_me(r["name"])
                        for r in conn.execute("SELECT name FROM saved_people WHERE is_active = 1 AND is_me = 1").fetchall()
                        if _canon_me(r["name"])
                    }
                    if me_player:
                        me_aliases.add(_canon_me(me_player))
                    # The app also sends its strict self-name set (username, Social display name, a name my history flags as me).
                    for extra_me in (body.get("me_aliases") or []) if isinstance(body.get("me_aliases"), list) else []:
                        if _canon_me(extra_me):
                            me_aliases.add(_canon_me(extra_me))
                    me_aliases.update({"you", "me"})
                    def _is_me_tok(tok: str) -> bool:
                        return _canon_me(tok) in me_aliases
                    existing_keys = {
                        (r["date"], (r["course_name"] or "").strip().lower(), (r["layout"] or "").strip().lower())
                        for r in conn.execute("SELECT date, course_name, layout FROM disc_golf_rounds").fetchall()
                    }
                    from .starter_courses import match_course_name as _match_dg_course
                    from .db import ensure_disc_golf_courses_schema as _ensure_dgc_imp
                    _ensure_dgc_imp(conn)
                    saved_courses = [dict(r) for r in conn.execute("SELECT * FROM disc_golf_courses WHERE COALESCE(is_active, 1)=1").fetchall()]
                    st_imp = get_settings(conn)
                    auto_create_course = str(st_imp.get("dg_auto_import_courses", "true")).strip().lower() not in ("0", "false", "no", "off")
                    imported = skipped = auto_created_courses = 0
                    for rd in rounds_in:
                        raw_cname = (rd.get("course_name") or "").strip()
                        layout = (rd.get("layout") or "Main").strip()
                        rdate = (rd.get("date") or dt.date.today().isoformat()).strip()
                        if not raw_cname:
                            continue
                        mc = _match_dg_course(raw_cname, saved_courses)
                        cname = mc["name"] if mc else raw_cname
                        holes_cnt = max(1, _to_int(rd.get("holes_count"), mc["holes_count"] if mc else 18) or 18)
                        cpar = _to_int(rd.get("course_par"), mc["course_par"] if mc else (holes_cnt * 3)) or (holes_cnt * 3)
                        hpars = (rd.get("hole_pars") or "").strip() or (mc.get("hole_pars") if mc else "") or ""
                        if not mc and auto_create_course:
                            cur_c = conn.execute(
                                """INSERT INTO disc_golf_courses (
                                    name, layout, pin_config, holes_count, course_par, hole_pars,
                                    hole_distances, hole_labels, hole_notes_json, hole_pins_json,
                                    distance_unit, location, notes, is_active
                                ) VALUES (?, ?, 'A', ?, ?, ?, '', '', '{}', '{}', 'ft', '', 'Auto-created from UDisc CSV import', 1)""",
                                (cname, layout, holes_cnt, cpar, hpars),
                            )
                            new_c = {"id": cur_c.lastrowid, "name": cname, "layout": layout, "holes_count": holes_cnt, "course_par": cpar, "hole_pars": hpars}
                            saved_courses.append(new_c)
                            auto_created_courses += 1
                        k = (rdate, cname.lower(), layout.lower())
                        if k in existing_keys and not allow_dup:
                            skipped += 1
                            continue
                        rd_fmt = str(rd.get("round_format") or "singles").strip() or "singles"
                        is_scr = 1 if (rd.get("is_scramble") or rd_fmt != "singles") else 0
                        ts_raw = rd.get("team_stats_json")
                        ts_str = json.dumps(ts_raw) if isinstance(ts_raw, dict) else (str(ts_raw).strip() if ts_raw else "{}")
                        cur = conn.execute(
                            """INSERT INTO disc_golf_rounds (
                                date, course_name, layout, holes_count, course_par, hole_pars,
                                round_format, is_scramble, team_stats_json, weather, wind, notes, is_demo
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                            (rdate, cname, layout, holes_cnt, cpar, hpars, rd_fmt, is_scr, ts_str, (rd.get("weather") or "").strip(), (rd.get("wind") or "").strip(), (rd.get("notes") or "Imported from UDisc CSV").strip()),
                        )
                        rid = cur.lastrowid
                        for sc in (rd.get("scores") or []):
                            pname = (sc.get("player_name") or "").strip()
                            if not pname:
                                continue
                            tm_list = sc.get("team_members")
                            if isinstance(tm_list, list):
                                clean_tm = [str(x).strip() for x in tm_list if str(x).strip()]
                                replaced_tm = ["You" if _is_me_tok(m) else m for m in clean_tm]
                                tm_hit = any(_is_me_tok(m) for m in clean_tm)
                                tm_str = json.dumps(replaced_tm)
                            else:
                                tm_hit = False
                                tm_str = str(sc.get("team_members_json") or "[]").strip() or "[]"
                            is_team_sc = 1 if (sc.get("is_team") or (isinstance(tm_list, list) and len(tm_list) >= 2)) else 0
                            is_cali_sc = 1 if sc.get("is_cali") else 0
                            solo_hit = _is_me_tok(pname)
                            is_me = 1 if (solo_hit or tm_hit or (not me_player and sc.get("is_me"))) else 0
                            if is_team_sc and tm_hit:
                                parts = [p.strip() for p in re.split(r"\s*[+&/]\s*", pname) if p.strip()]
                                if len(parts) >= 2:
                                    pname = " + ".join("You" if _is_me_tok(p) else p for p in parts)
                            elif solo_hit:
                                pname = "You"
                            conn.execute(
                                """INSERT INTO disc_golf_scores (
                                    round_id, player_name, is_me, total_score, hole_scores, aces, birdies, pars, bogeys, ob_strokes,
                                    team_members_json, is_team, is_cali, notes, is_demo
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                                (
                                    rid, pname, is_me,
                                    _to_int(sc.get("total_score"), cpar) or cpar,
                                    (sc.get("hole_scores") or "").strip(),
                                    _to_int(sc.get("aces"), 0) or 0,
                                    _to_int(sc.get("birdies"), 0) or 0,
                                    _to_int(sc.get("pars"), 0) or 0,
                                    _to_int(sc.get("bogeys"), 0) or 0,
                                    _to_int(sc.get("ob_strokes"), 0) or 0,
                                    tm_str, is_team_sc, is_cali_sc,
                                    (sc.get("notes") or "").strip(),
                                ),
                            )
                        existing_keys.add(k)
                        imported += 1
                    try:
                        from .udisc import backfill_scramble_rounds
                        backfill_scramble_rounds(conn)
                    except Exception:
                        pass
                    conn.commit()
                    self._send_json({"ok": True, "imported_rounds": imported, "skipped_duplicates": skipped}, 201)
                    return

                if path == "/api/calendar/feeds":
                    name = (body.get("name") or "").strip()
                    provider = (body.get("provider") or "ical").strip().lower()
                    url = normalize_feed_url(body.get("feed_url") or "")
                    color = body.get("color_hex") or "#38bdf8"
                    if not name:
                        self._send_error("Calendar feed name is required")
                        return
                    if not url:
                        self._send_error("Feed URL (iCloud / Google / Outlook / .ics link) is required")
                        return
                    cur = conn.execute(
                        "INSERT INTO calendar_feeds (name, provider, feed_url, color_hex, is_enabled) VALUES (?, ?, ?, ?, 1)",
                        (name, provider, url, color),
                    )
                    fid = cur.lastrowid
                    conn.commit()
                    sync_msg = "Added feed"
                    ev_cnt = 0
                    if body.get("sync_now", True):
                        try:
                            ics_txt = fetch_ics_url(url)
                            parsed = parse_ics_events(ics_txt)
                            conn.execute("DELETE FROM external_events WHERE feed_id=?", (fid,))
                            for ev in parsed["events"]:
                                conn.execute(
                                    """INSERT OR IGNORE INTO external_events (
                                        feed_id, uid, title, start_date, end_date, start_time, end_time,
                                        is_all_day, location, description, color_hex, provider
                                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                                    (fid, ev["uid"], ev["title"], ev["start_date"], ev["end_date"], ev["start_time"], ev["end_time"], ev["is_all_day"], ev["location"], ev["description"], color, provider),
                                )
                            ev_cnt = len(parsed["events"])
                            sync_msg = f"Synced {ev_cnt} event(s)"
                            conn.execute(
                                "UPDATE calendar_feeds SET last_synced_at=datetime('now'), last_status=?, event_count=? WHERE id=?",
                                (sync_msg, ev_cnt, fid),
                            )
                            conn.commit()
                        except Exception as exc:
                            sync_msg = f"Saved, sync pending: {exc}"
                            conn.execute("UPDATE calendar_feeds SET last_status=? WHERE id=?", (sync_msg[:200], fid))
                            conn.commit()
                    self._send_json({"ok": True, "id": fid, "event_count": ev_cnt, "status": sync_msg}, 201)
                    return

                if path == "/api/calendar/feeds/import-ics":
                    content = body.get("content") or ""
                    if not content.strip():
                        self._send_error("ICS file content is empty")
                        return
                    try:
                        parsed = parse_ics_events(content)
                    except Exception as exc:
                        self._send_error(f"Could not parse .ics file: {exc}", 400)
                        return
                    name = (body.get("name") or parsed.get("calendar_name") or "Imported .ics Calendar").strip()
                    provider = (body.get("provider") or "ics_file").strip().lower()
                    color = body.get("color_hex") or "#38bdf8"
                    cur = conn.execute(
                        "INSERT INTO calendar_feeds (name, provider, feed_url, color_hex, is_enabled, last_synced_at, last_status, event_count) VALUES (?, ?, '', ?, 1, datetime('now'), ?, ?)",
                        (name, provider, color, f"Imported {len(parsed['events'])} event(s) from file", len(parsed["events"])),
                    )
                    fid = cur.lastrowid
                    for ev in parsed["events"]:
                        conn.execute(
                            """INSERT OR IGNORE INTO external_events (
                                feed_id, uid, title, start_date, end_date, start_time, end_time,
                                is_all_day, location, description, color_hex, provider
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                            (fid, ev["uid"], ev["title"], ev["start_date"], ev["end_date"], ev["start_time"], ev["end_time"], ev["is_all_day"], ev["location"], ev["description"], color, provider),
                        )
                    conn.commit()
                    self._send_json({"ok": True, "id": fid, "name": name, "event_count": len(parsed["events"])}, 201)
                    return

                m_sync = re.fullmatch(r"/api/calendar/feeds/(\d+)/sync", path)
                if m_sync:
                    fid = int(m_sync.group(1))
                    row = conn.execute("SELECT * FROM calendar_feeds WHERE id=?", (fid,)).fetchone()
                    if not row:
                        self._send_error("Feed not found", 404)
                        return
                    feed = dict(row)
                    if not feed.get("feed_url"):
                        self._send_error("File-imported calendars have no URL to re-sync; upload a newer .ics file instead.", 400)
                        return
                    try:
                        ics_txt = fetch_ics_url(feed["feed_url"])
                        parsed = parse_ics_events(ics_txt)
                        conn.execute("DELETE FROM external_events WHERE feed_id=?", (fid,))
                        for ev in parsed["events"]:
                            conn.execute(
                                """INSERT OR IGNORE INTO external_events (
                                    feed_id, uid, title, start_date, end_date, start_time, end_time,
                                    is_all_day, location, description, color_hex, provider
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                                (fid, ev["uid"], ev["title"], ev["start_date"], ev["end_date"], ev["start_time"], ev["end_time"], ev["is_all_day"], ev["location"], ev["description"], feed["color_hex"], feed["provider"]),
                            )
                        msg = f"Synced {len(parsed['events'])} event(s)"
                        conn.execute(
                            "UPDATE calendar_feeds SET last_synced_at=datetime('now'), last_status=?, event_count=? WHERE id=?",
                            (msg, len(parsed["events"]), fid),
                        )
                        conn.commit()
                        self._send_json({"ok": True, "event_count": len(parsed["events"]), "status": msg})
                    except Exception as exc:
                        err_msg = f"Sync error: {exc}"[:200]
                        conn.execute("UPDATE calendar_feeds SET last_status=? WHERE id=?", (err_msg, fid))
                        conn.commit()
                        self._send_error(err_msg, 502)
                    return

                if path == "/api/vault/setup":
                    if conn.execute("SELECT id FROM vault_config WHERE id=1").fetchone():
                        self._send_error("Vault is already initialized. Use Change Passphrase/PIN or Reset Vault.", 409)
                        return
                    salt = (body.get("kdf_salt") or "").strip()
                    v_iv = (body.get("verifier_iv") or "").strip()
                    v_ct = (body.get("verifier_ct") or "").strip()
                    iters = int(body.get("kdf_iterations") if body.get("kdf_iterations") is not None else 210000)
                    kind = (body.get("secret_kind") or "passphrase").strip().lower()
                    if kind not in ("pin", "passphrase", "account_dek"):
                        kind = "passphrase"
                    kdf_alg = "ACCOUNT-DEK-AES-GCM" if kind == "account_dek" else "PBKDF2-SHA256"
                    if kind == "account_dek":
                        iters = 0
                    lock_mins = max(0, min(240, _to_int(body.get("auto_lock_mins"), 15) or 0))
                    hint = (body.get("hint") or "").strip()[:160]
                    if not salt or not v_iv or not v_ct or (kind != "account_dek" and iters < 50000):
                        self._send_error("Invalid encryption parameters.", 400)
                        return
                    conn.execute(
                        """INSERT INTO vault_config (id, kdf_alg, kdf_iterations, kdf_salt, verifier_iv, verifier_ct, secret_kind, auto_lock_mins, hint)
                           VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (kdf_alg, iters, salt, v_iv, v_ct, kind, lock_mins, hint),
                    )
                    conn.commit()
                    cfg = dict(conn.execute("SELECT * FROM vault_config WHERE id=1").fetchone())
                    self._send_json({"ok": True, "config": cfg}, 201)
                    return

                if path == "/api/vault/items":
                    scope = (body.get("vault_scope") or "safe").strip().lower()
                    if scope not in ("safe", "password"):
                        self._send_error("Invalid vault scope", 400)
                        return
                    item_kind = (body.get("item_kind") or ("password" if scope == "password" else "warranty")).strip().lower()
                    iv = (body.get("iv") or "").strip()
                    ct = (body.get("ciphertext") or "").strip()
                    if not iv or not ct:
                        self._send_error("Encrypted payload (iv and ciphertext) is required.", 400)
                        return
                    f_obj = body.get("file") if isinstance(body.get("file"), dict) else None
                    has_file = 1 if (f_obj and f_obj.get("iv") and f_obj.get("data_ct")) else 0
                    f_size_enc = len(f_obj.get("data_ct") or "") if has_file else 0
                    if has_file and f_size_enc > 28 * 1024 * 1024:
                        self._send_error("Encrypted attachment exceeds 20 MB limit.", 413)
                        return
                    cur = conn.execute(
                        """INSERT INTO vault_items (vault_scope, item_kind, iv, ciphertext, has_file, file_size_enc)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (scope, item_kind, iv, ct, has_file, f_size_enc),
                    )
                    item_id = int(cur.lastrowid)
                    file_id = None
                    if has_file and f_obj:
                        f_cur = conn.execute(
                            "INSERT INTO vault_files (item_id, iv, data_ct, size_bytes) VALUES (?, ?, ?, ?)",
                            (item_id, str(f_obj["iv"]), str(f_obj["data_ct"]), max(0, _to_int(f_obj.get("size_bytes"), 0) or 0)),
                        )
                        file_id = int(f_cur.lastrowid)
                    conn.commit()
                    self._send_json({"ok": True, "id": item_id, "file_id": file_id}, 201)
                    return

                if path == "/api/vault/rekey":
                    cfg_in = body.get("config") or {}
                    salt = (cfg_in.get("kdf_salt") or "").strip()
                    v_iv = (cfg_in.get("verifier_iv") or "").strip()
                    v_ct = (cfg_in.get("verifier_ct") or "").strip()
                    iters = int(cfg_in.get("kdf_iterations") if cfg_in.get("kdf_iterations") is not None else 210000)
                    kind = (cfg_in.get("secret_kind") or "passphrase").strip().lower()
                    if kind not in ("pin", "passphrase", "account_dek"):
                        kind = "passphrase"
                    kdf_alg = "ACCOUNT-DEK-AES-GCM" if kind == "account_dek" else "PBKDF2-SHA256"
                    if kind == "account_dek":
                        iters = 0
                    hint = (cfg_in.get("hint") or "").strip()[:160]
                    if not salt or not v_iv or not v_ct or (kind != "account_dek" and iters < 50000):
                        self._send_error("Invalid new vault config.", 400)
                        return
                    items_in = body.get("items") or []
                    files_in = body.get("files") or []
                    conn.execute(
                        """UPDATE vault_config SET kdf_alg=?, kdf_iterations=?, kdf_salt=?, verifier_iv=?, verifier_ct=?,
                           secret_kind=?, hint=?, updated_at=datetime('now') WHERE id=1""",
                        (kdf_alg, iters, salt, v_iv, v_ct, kind, hint),
                    )
                    for it in items_in:
                        conn.execute(
                            "UPDATE vault_items SET iv=?, ciphertext=?, updated_at=datetime('now') WHERE id=?",
                            (str(it["iv"]), str(it["ciphertext"]), int(it["id"])),
                        )
                    for fl in files_in:
                        conn.execute(
                            "UPDATE vault_files SET iv=?, data_ct=? WHERE id=?",
                            (str(fl["iv"]), str(fl["data_ct"]), int(fl["id"])),
                        )
                    conn.commit()
                    cfg = dict(conn.execute("SELECT * FROM vault_config WHERE id=1").fetchone())
                    self._send_json({"ok": True, "config": cfg, "rekeyed_items": len(items_in), "rekeyed_files": len(files_in)})
                    return

                if path == "/api/vault/reset":
                    if (body.get("confirm") or "") != "DELETE_VAULT":
                        self._send_error("Confirmation string 'DELETE_VAULT' required.", 400)
                        return
                    conn.execute("DELETE FROM vault_files")
                    conn.execute("DELETE FROM vault_items")
                    conn.execute("DELETE FROM vault_config")
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                if path == "/api/calendar/feeds/sync-all":
                    rows = conn.execute("SELECT * FROM calendar_feeds WHERE is_enabled=1 AND feed_url != ''").fetchall()
                    synced = failed = total_ev = 0
                    errors = []
                    for r in rows:
                        feed = dict(r)
                        try:
                            ics_txt = fetch_ics_url(feed["feed_url"])
                            parsed = parse_ics_events(ics_txt)
                            conn.execute("DELETE FROM external_events WHERE feed_id=?", (feed["id"],))
                            for ev in parsed["events"]:
                                conn.execute(
                                    """INSERT OR IGNORE INTO external_events (
                                        feed_id, uid, title, start_date, end_date, start_time, end_time,
                                        is_all_day, location, description, color_hex, provider
                                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                                    (feed["id"], ev["uid"], ev["title"], ev["start_date"], ev["end_date"], ev["start_time"], ev["end_time"], ev["is_all_day"], ev["location"], ev["description"], feed["color_hex"], feed["provider"]),
                                )
                            cnt = len(parsed["events"])
                            conn.execute(
                                "UPDATE calendar_feeds SET last_synced_at=datetime('now'), last_status=?, event_count=? WHERE id=?",
                                (f"Synced {cnt} event(s)", cnt, feed["id"]),
                            )
                            synced += 1
                            total_ev += cnt
                        except Exception as exc:
                            failed += 1
                            em = f"{feed['name']}: {exc}"[:160]
                            errors.append(em)
                            conn.execute("UPDATE calendar_feeds SET last_status=? WHERE id=?", (f"Sync error: {exc}"[:200], feed["id"]))
                    conn.commit()
                    self._send_json({"ok": True, "synced_feeds": synced, "failed_feeds": failed, "total_events": total_ev, "errors": errors})
                    return

                if path == "/api/personal-bests":
                    domain = (body.get("domain") or "").strip().lower()
                    mkey = (body.get("metric_key") or "").strip()
                    dval = (body.get("display_value") or "").strip()
                    if domain not in ("running", "disc_golf") or not mkey or not dval:
                        self._send_error("domain ('running'|'disc_golf'), metric_key, and display_value are required")
                        return
                    vnum = _to_float(body.get("value_num")) if body.get("value_num") not in (None, "") else None
                    # Smart-parse time strings like "5:18", "19:42", "1:32:15" for running pace/time PBs
                    if vnum is None:
                        if ":" in dval:
                            parts = dval.replace("/mi", "").strip().split(":")
                            try:
                                nums = [float(p) for p in parts]
                                if len(nums) == 2:
                                    vnum = nums[0] * 60 + nums[1]
                                elif len(nums) == 3:
                                    vnum = nums[0] * 3600 + nums[1] * 60 + nums[2]
                            except ValueError:
                                vnum = None
                        else:
                            m_num = re.search(r"-?\d+(?:\.\d+)?", dval)
                            if m_num:
                                vnum = float(m_num.group(0))
                    conn.execute(
                        """INSERT INTO personal_best_overrides (domain, metric_key, value_num, display_value, date, title, notes, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
                        ON CONFLICT(domain, metric_key) DO UPDATE SET
                            value_num=excluded.value_num,
                            display_value=excluded.display_value,
                            date=excluded.date,
                            title=excluded.title,
                            notes=excluded.notes,
                            updated_at=datetime('now')""",
                        (
                            domain, mkey, vnum, dval,
                            (body.get("date") or "").strip(),
                            (body.get("title") or "").strip(),
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    row = conn.execute("SELECT id FROM personal_best_overrides WHERE domain=? AND metric_key=?", (domain, mkey)).fetchone()
                    conn.commit()
                    self._send_json({"ok": True, "id": row["id"] if row else None})
                    return

                if path == "/api/disc-golf/rounds/repair":
                    from .udisc import repair_disc_golf_rounds
                    res = repair_disc_golf_rounds(conn, dry_run=bool(body.get("dry_run", False)))
                    self._send_json(res)
                    return

                m_ex = re.fullmatch(r"/api/disc-golf/rounds/(\d+)/toggle-exclude", path)
                if m_ex:
                    rid = int(m_ex.group(1))
                    dg_c = [r["name"] for r in conn.execute("PRAGMA table_info(disc_golf_rounds)").fetchall()]
                    if "exclude_from_stats" not in dg_c:
                        conn.execute("ALTER TABLE disc_golf_rounds ADD COLUMN exclude_from_stats INTEGER NOT NULL DEFAULT 0")
                    row = conn.execute("SELECT exclude_from_stats FROM disc_golf_rounds WHERE id=?", (rid,)).fetchone()
                    if not row:
                        self._send_error("Round not found", 404)
                        return
                    cur_v = int(row["exclude_from_stats"] or 0)
                    new_v = int(body["exclude_from_stats"]) if isinstance(body, dict) and "exclude_from_stats" in body else (0 if cur_v else 1)
                    conn.execute("UPDATE disc_golf_rounds SET exclude_from_stats=? WHERE id=?", (1 if new_v else 0, rid))
                    conn.commit()
                    self._send_json({"ok": True, "exclude_from_stats": 1 if new_v else 0})
                    return

                m_ig = re.fullmatch(r"/api/disc-golf/rounds/(\d+)/shots/ignore-missing", path)
                if m_ig:
                    rid = int(m_ig.group(1))
                    row = conn.execute("SELECT shot_log_json FROM disc_golf_rounds WHERE id=?", (rid,)).fetchone()
                    if not row:
                        self._send_error("Round not found", 404)
                        return
                    try:
                        shots = json.loads(row["shot_log_json"] or "[]")
                    except Exception:
                        shots = []
                    if isinstance(shots, list):
                        for s in shots:
                            if isinstance(s, dict) and not s.get("is_mulligan"):
                                if s.get("lat") is not None and s.get("lng") is not None and not (float(s.get("dist_ft") or 0) > 0):
                                    s["ignore_missing"] = True
                        conn.execute("UPDATE disc_golf_rounds SET shot_log_json=? WHERE id=?", (json.dumps(shots), rid))
                        conn.commit()
                    self._send_json({"ok": True, "shot_log_json": json.dumps(shots)})
                    return

                m_mv = re.fullmatch(r"/api/disc-golf/rounds/(\d+)/shots/move", path)
                if m_mv:
                    # Nudge ONE throw to where it really was (issue #139: the map's tap-to-move). Re-measures that hole's distances
                    # the same way the live round does: from the previous positioned throw, else from the tee the client sends.
                    import math as _math_mv
                    rid = int(m_mv.group(1))
                    row = conn.execute("SELECT shot_log_json FROM disc_golf_rounds WHERE id=?", (rid,)).fetchone()
                    if not row:
                        self._send_error("Round not found", 404)
                        return
                    try:
                        shots = json.loads(row["shot_log_json"] or "[]")
                    except Exception:
                        shots = []
                    idx = _to_int(body.get("idx"), -1)
                    try:
                        new_lat, new_lng = float(body.get("lat")), float(body.get("lng"))
                    except (TypeError, ValueError):
                        self._send_error("lat and lng are required")
                        return
                    if not (-90 <= new_lat <= 90 and -180 <= new_lng <= 180):
                        self._send_error("lat/lng out of range")
                        return
                    if not isinstance(shots, list) or idx is None or idx < 0 or idx >= len(shots) or not isinstance(shots[idx], dict):
                        self._send_error("Shot not found", 404)
                        return
                    shot = shots[idx]
                    shot["lat"], shot["lng"] = round(new_lat, 6), round(new_lng, 6)
                    for k in ("gps_low", "gps_acc_ft", "far_from_hole", "missing_tee_gps"):
                        shot.pop(k, None)
                    shot["gps_adjusted"] = True

                    def _feet(a_lat: float, a_lng: float, b_lat: float, b_lng: float) -> int:
                        r_e = 6371000.0
                        p1, p2 = _math_mv.radians(a_lat), _math_mv.radians(b_lat)
                        dp, dl = _math_mv.radians(b_lat - a_lat), _math_mv.radians(b_lng - a_lng)
                        h = _math_mv.sin(dp / 2) ** 2 + _math_mv.cos(p1) * _math_mv.cos(p2) * _math_mv.sin(dl / 2) ** 2
                        return int(round(r_e * 2 * _math_mv.atan2(_math_mv.sqrt(h), _math_mv.sqrt(1 - h)) * 3.28084))

                    tee_in = body.get("tee") if isinstance(body.get("tee"), dict) else {}
                    try:
                        tee = (float(tee_in.get("lat")), float(tee_in.get("lng")))
                    except (TypeError, ValueError):
                        tee = None
                    hole_no = shot.get("hole")
                    prior: list[dict[str, Any]] = []
                    for s2 in shots:
                        if not isinstance(s2, dict) or s2.get("hole") != hole_no:
                            continue
                        if s2.get("lat") is not None and s2.get("lng") is not None and not s2.get("far_from_hole"):
                            from_tee = bool(s2.get("is_practice") and (s2.get("lie") == "Tee Shot" or not any(not x.get("is_mulligan") for x in prior)))
                            pg = next((x for x in reversed(prior) if not x.get("is_tree_reshoot") and not x.get("is_mulligan") and x.get("lat") is not None and x.get("lng") is not None), None)
                            ref = tee if (from_tee or pg is None) else (float(pg["lat"]), float(pg["lng"]))
                            if ref is not None:
                                s2["dist_ft"] = _feet(ref[0], ref[1], float(s2["lat"]), float(s2["lng"]))
                        prior.append(s2)
                    conn.execute("UPDATE disc_golf_rounds SET shot_log_json=? WHERE id=?", (json.dumps(shots), rid))
                    conn.commit()
                    self._send_json({"ok": True, "shot_log_json": json.dumps(shots)})
                    return

                if path == "/api/disc-golf/rounds":
                    course = (body.get("course_name") or "").strip()
                    if not course:
                        self._send_error("Course name is required")
                        return
                    players = body.get("scores") or []
                    if not players:
                        self._send_error("Add at least one player score")
                        return
                    holes_cnt = max(1, _to_int(body.get("holes_count"), 18) or 18)
                    raw_pars = body.get("hole_pars") or ""
                    if isinstance(raw_pars, list):
                        par_list = [max(1, _to_int(x, 3) or 3) for x in raw_pars[:holes_cnt]]
                        hole_pars_str = ",".join(str(x) for x in par_list)
                    else:
                        hole_pars_str = str(raw_pars).strip()
                        par_list = [max(1, _to_int(x, 3) or 3) for x in hole_pars_str.split(",") if x.strip()][:holes_cnt] if hole_pars_str else []
                    course_par = sum(par_list) if par_list else (_to_int(body.get("course_par"), holes_cnt * 3) or holes_cnt * 3)

                    sl_raw = body.get("shot_log_json")
                    sl_str = json.dumps(sl_raw) if isinstance(sl_raw, list) else (str(sl_raw).strip() if sl_raw else "[]")
                    ap_raw = body.get("active_pins_json")
                    ap_str = json.dumps(ap_raw) if isinstance(ap_raw, dict) else (str(ap_raw).strip() if ap_raw else "{}")
                    rd_fmt = str(body.get("round_format") or "singles").strip() or "singles"
                    is_scr = 1 if (body.get("is_scramble") or rd_fmt != "singles") else 0
                    ts_raw = body.get("team_stats_json")
                    ts_str = json.dumps(ts_raw) if isinstance(ts_raw, dict) else (str(ts_raw).strip() if ts_raw else "{}")
                    from .udisc import detect_team_members
                    cur = conn.execute(
                        """INSERT INTO disc_golf_rounds (
                            date, course_name, layout, holes_count, course_par, hole_pars,
                            shot_log_json, active_pins_json, round_format, is_scramble, team_stats_json,
                            weather, wind, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            body.get("date") or dt.date.today().isoformat(),
                            course,
                            (body.get("layout") or "Main 18").strip(),
                            holes_cnt,
                            course_par,
                            hole_pars_str,
                            sl_str,
                            ap_str,
                            rd_fmt,
                            is_scr,
                            ts_str,
                            (body.get("weather") or "").strip(),
                            (body.get("wind") or "").strip(),
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    rid = cur.lastrowid
                    for sc in players:
                        pname = (sc.get("player_name") or "").strip()
                        if not pname:
                            continue
                        raw_hs = sc.get("hole_scores") or ""
                        if isinstance(raw_hs, list):
                            hs_list = [_to_int(x) for x in raw_hs if _to_int(x) and _to_int(x) > 0]
                            hs_str = ",".join(str(x) for x in hs_list)
                        else:
                            hs_str = str(raw_hs).strip()
                            hs_list = [_to_int(x) for x in hs_str.split(",") if x.strip() and _to_int(x) and _to_int(x) > 0] if hs_str else []
                        if hs_list:
                            total_sc = sum(hs_list)
                            aces = sum(1 for x in hs_list if x == 1)
                            birdies = sum(1 for i, x in enumerate(hs_list) if x > 1 and x < (par_list[i] if i < len(par_list) else 3))
                            pars = sum(1 for i, x in enumerate(hs_list) if x == (par_list[i] if i < len(par_list) else 3))
                            bogeys = sum(1 for i, x in enumerate(hs_list) if x > (par_list[i] if i < len(par_list) else 3))
                        else:
                            total_sc = _to_int(sc.get("total_score"), course_par) or course_par
                            aces = _to_int(sc.get("aces"), 0) or 0
                            birdies = _to_int(sc.get("birdies"), 0) or 0
                            pars = _to_int(sc.get("pars"), 0) or 0
                            bogeys = _to_int(sc.get("bogeys"), 0) or 0
                        tm_in = sc.get("team_members")
                        if isinstance(tm_in, list) and tm_in:
                            members = [str(x).strip() for x in tm_in if str(x).strip()]
                            is_cali_sc = 1 if sc.get("is_cali") else 0
                        else:
                            members, det_cali = detect_team_members(pname)
                            is_cali_sc = 1 if (sc.get("is_cali") or det_cali) else 0
                        is_team_sc = 1 if (sc.get("is_team") or len(members) >= 2) else 0
                        conn.execute(
                            """INSERT INTO disc_golf_scores (
                                round_id, player_name, is_me, total_score, hole_scores, aces, birdies, pars, bogeys, ob_strokes,
                                team_members_json, is_team, is_cali, notes, is_demo
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                            (
                                rid,
                                pname,
                                1 if sc.get("is_me") else 0,
                                total_sc,
                                hs_str,
                                aces,
                                birdies,
                                pars,
                                bogeys,
                                _to_int(sc.get("ob_strokes"), 0) or 0,
                                json.dumps(members),
                                is_team_sc,
                                is_cali_sc,
                                (sc.get("notes") or "").strip(),
                            ),
                        )
                    conn.commit()
                    self._send_json({"id": rid, "ok": True}, 201)
                    return

                if path == "/api/running/garmin/connect":
                    try:
                        res = connect_garmin(
                            body.get("email") or "",
                            body.get("password") or "",
                            body.get("mfa_code") or "",
                        )
                        status_code = 200 if res.get("ok") or res.get("needs_mfa") else 400
                        res["garmin"] = get_garmin_status(conn)
                        self._send_json(res, status_code)
                    except (ValueError, RuntimeError) as ge:
                        self._send_error(str(ge), 400)
                    except Exception as ge:
                        self._send_error(f"Garmin sign-in failed: {ge}", 400)
                    return

                if path == "/api/running/garmin/disconnect":
                    res = disconnect_garmin()
                    res["garmin"] = get_garmin_status(conn)
                    self._send_json(res)
                    return

                if path == "/api/running/garmin/settings":
                    upd: dict[str, Any] = {}
                    if "auto_sync" in body:
                        upd["garmin_auto_sync"] = "true" if body.get("auto_sync") else "false"
                    if "sync_wellness" in body:
                        upd["garmin_sync_wellness"] = "true" if body.get("sync_wellness") else "false"
                    if "lookback_days" in body:
                        upd["garmin_lookback_days"] = str(max(1, min(365, _to_int(body.get("lookback_days"), 14) or 14)))
                    if "default_shoe_id" in body:
                        upd["garmin_default_shoe_id"] = str(body.get("default_shoe_id") or "")
                    update_settings(upd)
                    self._send_json({"ok": True, "garmin": get_garmin_status(conn)})
                    return

                if path == "/api/running/garmin/sync":
                    res = sync_garmin(conn, force=True, lookback_days=_to_int(body.get("lookback_days")))
                    res["garmin"] = get_garmin_status(conn)
                    self._send_json(res, 200 if res.get("ok") else 400)
                    return

                if path == "/api/credit":
                    score = _to_int(body.get("score"))
                    if score is None or not (300 <= score <= 850):
                        self._send_error("Credit score must be between 300 and 850")
                        return
                    cur = conn.execute(
                        """INSERT INTO credit_scores (
                            date, bureau, score, model, source, utilization_pct, total_balance, total_limit,
                            hard_inquiries, open_accounts, oldest_age_months, payment_history_pct,
                            derogatory_marks, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            (body.get("date") or dt.date.today().isoformat())[:10],
                            (body.get("bureau") or "experian").lower(),
                            score,
                            (body.get("model") or "FICO 8").strip(),
                            (body.get("source") or "").strip(),
                            _to_float(body.get("utilization_pct")) if body.get("utilization_pct") not in (None, "") else None,
                            _to_float(body.get("total_balance")) if body.get("total_balance") not in (None, "") else None,
                            _to_float(body.get("total_limit")) if body.get("total_limit") not in (None, "") else None,
                            _to_int(body.get("hard_inquiries")),
                            _to_int(body.get("open_accounts")),
                            _to_int(body.get("oldest_age_months")),
                            _to_float(body.get("payment_history_pct")) if body.get("payment_history_pct") not in (None, "") else None,
                            _to_int(body.get("derogatory_marks")),
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/daily-checkin":
                    d = (body.get("date") or dt.date.today().isoformat())[:10]
                    completed_at = dt.datetime.now().strftime("%Y-%m-%d %H:%M") if body.get("mark_complete") else None
                    act_start = str(body.get("actual_shift_start") or "").strip() if "actual_shift_start" in body else None
                    act_end = str(body.get("actual_shift_end") or "").strip() if "actual_shift_end" in body else None
                    act_hours = None
                    if "actual_shift_hours" in body:
                        act_hours = _to_float(body.get("actual_shift_hours")) if body.get("actual_shift_hours") not in (None, "") else None
                    override_in = None
                    if "blink_overridden" in body:
                        override_in = 1 if body.get("blink_overridden") in (True, 1, "1", "true", "on") else 0

                    cur_ci = conn.execute("SELECT * FROM daily_checkins WHERE date = ?", (d,)).fetchone()
                    cur_d = dict(cur_ci) if cur_ci else {}
                    entering_shift = (
                        (act_start not in (None, ""))
                        or (act_end not in (None, ""))
                        or (act_hours is not None)
                    )
                    if entering_shift and cur_d.get("actual_shift_hours") is not None:
                        ci_lock = get_lock_info(conn, "daily_checkins", lock_date=d)
                        if ci_lock and not body.get("allow_locked_override"):
                            # Preserve protected actual shift values unless explicitly unlocked
                            if act_start != cur_d.get("actual_shift_start", "") or act_end != cur_d.get("actual_shift_end", "") or act_hours != cur_d.get("actual_shift_hours"):
                                self._send_json({"error": f"Actual shift data for {d} is Protected (Locked). Unlock it in Settings → Protected Data to change it.", "locked": True, "lock": ci_lock}, 409)
                                return
                    final_start = cur_d.get("actual_shift_start", "") if act_start is None else act_start
                    final_end = cur_d.get("actual_shift_end", "") if act_end is None else act_end
                    final_hours = cur_d.get("actual_shift_hours") if "actual_shift_hours" not in body else act_hours
                    final_override = int(cur_d.get("blink_overridden") or 0) if override_in is None else override_in
                    final_refl = (body.get("reflection") if "reflection" in body else cur_d.get("reflection", "") or "").strip()
                    final_mood = (body.get("mood_label") if "mood_label" in body else cur_d.get("mood_label", "") or "").strip()
                    final_hl = (body.get("highlight") if "highlight" in body else cur_d.get("highlight", "") or "").strip()
                    final_tx_r = 1 if ("tx_reviewed" in body and body.get("tx_reviewed") in (True, 1, "1", "true", "on")) else int(cur_d.get("tx_reviewed") or 0)
                    final_bi_r = 1 if ("bills_reviewed" in body and body.get("bills_reviewed") in (True, 1, "1", "true", "on")) else int(cur_d.get("bills_reviewed") or 0)
                    final_as_r = 1 if ("assignments_reviewed" in body and body.get("assignments_reviewed") in (True, 1, "1", "true", "on")) else int(cur_d.get("assignments_reviewed") or 0)

                    conn.execute(
                        """INSERT INTO daily_checkins (
                            date, reflection, mood_label, highlight, tx_reviewed, bills_reviewed,
                            assignments_reviewed, completed_at, actual_shift_start, actual_shift_end,
                            actual_shift_hours, blink_overridden, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                        ON CONFLICT(date) DO UPDATE SET
                            reflection=excluded.reflection,
                            mood_label=excluded.mood_label,
                            highlight=excluded.highlight,
                            tx_reviewed=excluded.tx_reviewed,
                            bills_reviewed=excluded.bills_reviewed,
                            assignments_reviewed=excluded.assignments_reviewed,
                            completed_at=COALESCE(excluded.completed_at, daily_checkins.completed_at),
                            actual_shift_start=excluded.actual_shift_start,
                            actual_shift_end=excluded.actual_shift_end,
                            actual_shift_hours=excluded.actual_shift_hours,
                            blink_overridden=excluded.blink_overridden""",
                        (
                            d, final_refl, final_mood, final_hl, final_tx_r, final_bi_r,
                            final_as_r, completed_at, final_start, final_end, final_hours, final_override,
                        ),
                    )
                    if entering_shift and get_protection_settings(conn).get("auto_protect_actual_shifts"):
                        lock_record(conn, "work_shifts", scope="date", lock_date=d, reason="Actual shift time entered in Check-In", source="checkin")
                        lock_record(conn, "daily_checkins", scope="date", lock_date=d, reason="Actual shift time entered in Check-In", source="checkin")
                    # Optional inline wellness upsert
                    if any(body.get(k) not in (None, "") for k in ("weight_lbs", "sleep_hours", "water_oz", "steps", "energy", "mood", "soreness")):
                        conn.execute(
                            """INSERT INTO wellness_daily (
                                date, weight_lbs, sleep_hours, water_oz, steps, energy, mood, soreness, notes, is_demo
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                            ON CONFLICT(date) DO UPDATE SET
                                weight_lbs=COALESCE(excluded.weight_lbs, wellness_daily.weight_lbs),
                                sleep_hours=COALESCE(excluded.sleep_hours, wellness_daily.sleep_hours),
                                water_oz=COALESCE(excluded.water_oz, wellness_daily.water_oz),
                                steps=COALESCE(excluded.steps, wellness_daily.steps),
                                energy=COALESCE(excluded.energy, wellness_daily.energy),
                                mood=COALESCE(excluded.mood, wellness_daily.mood),
                                soreness=COALESCE(excluded.soreness, wellness_daily.soreness)""",
                            (
                                d,
                                _to_float(body.get("weight_lbs")) if body.get("weight_lbs") not in (None, "") else None,
                                _to_float(body.get("sleep_hours")) if body.get("sleep_hours") not in (None, "") else None,
                                _to_int(body.get("water_oz")),
                                _to_int(body.get("steps")),
                                _to_int(body.get("energy")),
                                _to_int(body.get("mood")),
                                _to_int(body.get("soreness")),
                                (body.get("wellness_notes") or "").strip(),
                            ),
                        )
                    conn.commit()
                    self._send_json({"ok": True, "date": d, "checkin": compute_daily_checkin(conn, d)}, 200)
                    return

                if path == "/api/subscriptions/process-due":
                    res = process_due_subscriptions(conn, force=True)
                    self._send_json(res)
                    return

                if path == "/api/subscriptions/reconcile-early":
                    from .subscriptions import reconcile_early_payments
                    self._send_json(reconcile_early_payments(conn))
                    return

                m_ch = re.fullmatch(r"/api/subscriptions/(\d+)/charge", path)
                if m_ch:
                    sid = int(m_ch.group(1))
                    cust_amt = _to_float(body.get("amount")) if body.get("amount") not in (None, "") else None
                    try:
                        res = charge_subscription_now(
                            conn,
                            sid,
                            custom_amount=cust_amt,
                            charge_date=body.get("charge_date") or None,
                            advance_due=bool(body.get("advance_due", True)),
                            note=(body.get("notes") or "").strip(),
                        )
                        self._send_json(res, 201)
                    except ValueError as ve:
                        self._send_error(str(ve), 400)
                    return

                if path == "/api/subscriptions":
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Subscription / bill name is required")
                        return
                    next_due_s = (body.get("next_due_date") or dt.date.today().isoformat())[:10]
                    raw_dd = body.get("due_day")
                    due_day_val = _to_int(raw_dd) if raw_dd not in (None, "") else None
                    if due_day_val is not None and not (1 <= due_day_val <= 31):
                        due_day_val = None
                    freq_val = body.get("frequency") or "monthly"
                    if due_day_val is None and freq_val in ("monthly", "quarterly", "semiannual", "annual") and body.get("due_date_confirmed") in (True, 1, "1", "true", "on"):
                        try:
                            due_day_val = dt.date.fromisoformat(next_due_s).day
                        except Exception:
                            pass
                    due_conf = 1 if (body.get("due_date_confirmed", True) in (True, 1, "1", "true", "on") or due_day_val is not None) else 0
                    cur = conn.execute(
                        """INSERT INTO subscriptions (
                            name, vendor, category, sub_type, amount, is_variable, split_count, charge_mode,
                            frequency, custom_days, next_due_date, due_day, due_date_confirmed, trial_end_date, intro_amount, reminder_days,
                            account_id, tx_type, auto_deduct, status, cancel_url, color_hex, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            name,
                            (body.get("vendor") or "").strip(),
                            (body.get("category") or "Phone & Subscriptions").strip(),
                            body.get("sub_type") or "subscription",
                            round(_to_float(body.get("amount"), 0.0), 2),
                            1 if body.get("is_variable") in (True, 1, "1", "true", "on") else 0,
                            max(1, _to_int(body.get("split_count"), 1) or 1),
                            body.get("charge_mode") or "full",
                            freq_val,
                            max(1, _to_int(body.get("custom_days"), 30) or 30),
                            next_due_s,
                            due_day_val,
                            due_conf,
                            (body.get("trial_end_date") or "").strip() or None,
                            _to_float(body.get("intro_amount")) if body.get("intro_amount") not in (None, "") else None,
                            max(0, _to_int(body.get("reminder_days"), 3) or 3),
                            _to_int(body.get("account_id")),
                            body.get("tx_type") or "expense",
                            1 if body.get("auto_deduct", True) in (True, 1, "1", "true", "on") else 0,
                            body.get("status") or "active",
                            (body.get("cancel_url") or "").strip(),
                            body.get("color_hex") or "#ec4899",
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/running/shoes":
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Shoe name is required")
                        return
                    raw_photo = str(body.get("photo_data") or "").strip()
                    if raw_photo and (not raw_photo.startswith("data:image/") or len(raw_photo) > 450_000):
                        self._send_error("Photo must be a compressed image under ~330 KB.", 400)
                        return
                    cur = conn.execute(
                        """INSERT INTO running_shoes (
                            name, brand, color_hex, initial_miles, max_miles, status, notes, photo_data, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            name,
                            (body.get("brand") or "").strip(),
                            body.get("color_hex") or "#ff5000",
                            _to_float(body.get("initial_miles"), 0.0),
                            max(1.0, _to_float(body.get("max_miles"), 400.0)),
                            body.get("status") or "active",
                            (body.get("notes") or "").strip(),
                            raw_photo,
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/running/import-preview":
                    filename = (body.get("filename") or "run.gpx").strip()
                    content = body.get("content") or ""
                    if not content:
                        self._send_error("Empty GPS file content")
                        return
                    try:
                        parsed = parse_gps_file(content, filename)
                    except ValueError as ve:
                        self._send_error(str(ve), 400)
                        return
                    except Exception as pe:
                        self._send_error(f"Could not parse GPS file: {pe}", 400)
                        return
                    dup = conn.execute(
                        "SELECT id, title, date FROM runs WHERE import_hash = ?",
                        (parsed["import_hash"],),
                    ).fetchone()
                    parsed["is_duplicate"] = bool(dup)
                    parsed["duplicate_info"] = dict(dup) if dup else None
                    self._send_json(parsed)
                    return

                if path == "/api/running/runs" or path == "/api/running/import-commit":
                    title = (body.get("title") or "").strip()
                    dist = _to_float(body.get("distance_mi"), 0.0)
                    dur = _to_int(body.get("duration_sec"), 0) or 0
                    if not title:
                        self._send_error("Run title is required")
                        return
                    if dist <= 0 or dur <= 0:
                        self._send_error("Distance and duration must both be greater than 0")
                        return
                    elap = _to_int(body.get("elapsed_sec"))
                    if elap is not None and elap < dur:
                        elap = dur
                    pace = round(dur / dist, 1)
                    cals = _to_int(body.get("calories"))
                    if cals is None and body.get("source") in ("manual_basic", "gpx_import", "tcx_import", None):
                        cals = int(round(dist * 105))
                    splits_json = json.dumps(body.get("splits")) if isinstance(body.get("splits"), list) else (body.get("splits_json") or "[]")
                    track_json = json.dumps(body.get("track")) if isinstance(body.get("track"), list) else (body.get("track_json") or "[]")
                    teammates_json = json.dumps(body.get("teammates")) if isinstance(body.get("teammates"), list) else (body.get("teammates_json") or "[]")
                    ihash = (body.get("import_hash") or "").strip() or None
                    if path == "/api/running/import-commit" and ihash:
                        dup = conn.execute("SELECT id, title FROM runs WHERE import_hash = ?", (ihash,)).fetchone()
                        if dup:
                            if body.get("allow_duplicate"):
                                ihash = None
                            else:
                                self._send_error(f"This GPS run already exists as '{dup['title']}'", 409)
                                return
                    cur = conn.execute(
                        """INSERT INTO runs (
                            date, start_time, title, run_type, distance_mi, duration_sec, elapsed_sec,
                            pace_sec_per_mi, elevation_gain_ft, avg_hr, max_hr, avg_cadence, calories,
                            shoe_id, effort_rpe, weather, surface, location, splits_json, track_json,
                            teammates_json, source, import_hash, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            (body.get("date") or dt.date.today().isoformat())[:10],
                            (body.get("start_time") or "").strip(),
                            title,
                            body.get("run_type") or "easy",
                            round(dist, 2),
                            dur,
                            elap,
                            pace,
                            round(_to_float(body.get("elevation_gain_ft"), 0.0), 0),
                            _to_int(body.get("avg_hr")),
                            _to_int(body.get("max_hr")),
                            _to_int(body.get("avg_cadence")),
                            cals,
                            _to_int(body.get("shoe_id")),
                            _to_int(body.get("effort_rpe")),
                            (body.get("weather") or "").strip(),
                            body.get("surface") or "road",
                            (body.get("location") or "").strip(),
                            splits_json,
                            track_json,
                            teammates_json,
                            body.get("source") or "manual_basic",
                            ihash,
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/wellness/workouts":
                    title = (body.get("title") or "").strip()
                    if not title:
                        self._send_error("Workout title is required")
                        return
                    cur = conn.execute(
                        """INSERT INTO wellness_workouts (
                            date, workout_type, title, duration_mins, intensity, calories,
                            distance_mi, exercises, mood_after, notes, effort, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            body.get("date") or dt.date.today().isoformat(),
                            body.get("workout_type") or "strength",
                            title,
                            _to_int(body.get("duration_mins"), 30) or 30,
                            body.get("intensity") or "moderate",
                            _to_int(body.get("calories")),
                            _to_float(body.get("distance_mi")) if body.get("distance_mi") not in (None, "") else None,
                            (body.get("exercises") or "").strip(),
                            _to_int(body.get("mood_after")),
                            (body.get("notes") or "").strip(),
                            (lambda e: e if e and 1 <= e <= 10 else None)(_to_int(body.get("effort"))),
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/wellness/water/add":
                    d = (body.get("date") or dt.date.today().isoformat())[:10]
                    unit = str(body.get("unit") or "oz").strip().lower()
                    raw_delta = body.get("delta_oz")
                    if raw_delta is None or raw_delta == "":
                        amt = _to_float(body.get("amount"), 0.0) or 0.0
                        delta_oz = amt * 0.033814 if unit == "ml" else amt
                    else:
                        delta_oz = _to_float(raw_delta, 0.0) or 0.0
                    delta_oz = max(-500.0, min(500.0, delta_oz))
                    cur_row = conn.execute("SELECT water_oz FROM wellness_daily WHERE date = ?", (d,)).fetchone()
                    cur_val = float(cur_row["water_oz"] or 0.0) if cur_row else 0.0
                    new_val = max(0, int(round(cur_val + delta_oz)))
                    conn.execute(
                        """INSERT INTO wellness_daily (date, water_oz, is_demo)
                        VALUES (?, ?, 0)
                        ON CONFLICT(date) DO UPDATE SET water_oz = ?""",
                        (d, new_val, new_val),
                    )
                    conn.commit()
                    cur_s = get_settings(conn)
                    goal_oz = max(8, _to_int(cur_s.get("checkin_water_goal_oz"), 80) or 80)
                    pct = round((new_val / goal_oz) * 100, 1) if goal_oz else 0.0
                    self._send_json({
                        "ok": True,
                        "date": d,
                        "water_oz": new_val,
                        "delta_oz": round(delta_oz, 2),
                        "goal_oz": goal_oz,
                        "pct": pct,
                    }, 200)
                    return

                if path == "/api/wellness/daily":
                    d = (body.get("date") or dt.date.today().isoformat())[:10]
                    conn.execute(
                        """INSERT INTO wellness_daily (
                            date, weight_lbs, sleep_hours, water_oz, steps, energy, mood, soreness, notes,
                            resting_hr, active_calories, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                        ON CONFLICT(date) DO UPDATE SET
                            weight_lbs=COALESCE(excluded.weight_lbs, wellness_daily.weight_lbs),
                            sleep_hours=COALESCE(excluded.sleep_hours, wellness_daily.sleep_hours),
                            water_oz=COALESCE(excluded.water_oz, wellness_daily.water_oz),
                            steps=COALESCE(excluded.steps, wellness_daily.steps),
                            energy=COALESCE(excluded.energy, wellness_daily.energy),
                            mood=COALESCE(excluded.mood, wellness_daily.mood),
                            soreness=COALESCE(excluded.soreness, wellness_daily.soreness),
                            resting_hr=COALESCE(excluded.resting_hr, wellness_daily.resting_hr),
                            active_calories=COALESCE(excluded.active_calories, wellness_daily.active_calories),
                            notes=CASE WHEN excluded.notes != '' THEN excluded.notes ELSE wellness_daily.notes END""",
                        (
                            d,
                            _to_float(body.get("weight_lbs")) if body.get("weight_lbs") not in (None, "") else None,
                            _to_float(body.get("sleep_hours")) if body.get("sleep_hours") not in (None, "") else None,
                            _to_int(body.get("water_oz")),
                            _to_int(body.get("steps")),
                            _to_int(body.get("energy")),
                            _to_int(body.get("mood")),
                            _to_int(body.get("soreness")),
                            (body.get("notes") or "").strip(),
                            _to_int(body.get("resting_hr")),
                            _to_int(body.get("active_calories")),
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "date": d}, 201)
                    return

                if path == "/api/assignments":
                    title = (body.get("title") or "").strip()
                    if not title:
                        self._send_error("Assignment title is required")
                        return
                    course_id = _to_int(body.get("course_id"))
                    sem_id = _to_int(body.get("semester_id"))
                    course_label = (body.get("course_label") or "").strip()
                    if course_id:
                        cr = conn.execute("SELECT semester_id, code, name FROM school_courses WHERE id = ?", (course_id,)).fetchone()
                        if cr:
                            sem_id = sem_id or cr["semester_id"]
                            course_label = course_label or cr["code"] or cr["name"]
                    cur = conn.execute(
                        """INSERT INTO assignments (
                            semester_id, course_id, course_label, title, assignment_type, priority,
                            due_date, due_time, est_minutes, weight_pct, grade_received, status, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            sem_id,
                            course_id,
                            course_label,
                            title,
                            body.get("assignment_type") or "homework",
                            body.get("priority") or "medium",
                            body.get("due_date") or None,
                            (body.get("due_time") or "").strip(),
                            _to_int(body.get("est_minutes")),
                            _to_float(body.get("weight_pct")) if body.get("weight_pct") not in (None, "") else None,
                            (body.get("grade_received") or "").strip(),
                            body.get("status") or "todo",
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    try:
                        _sync_assignment_grade(conn, int(cur.lastrowid))
                    except Exception:
                        pass
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/shifts":
                    import uuid
                    job_id = _to_int(body.get("job_id"))
                    jrow = conn.execute("SELECT name, hourly_rate FROM jobs WHERE id = ?", (job_id,)).fetchone() if job_id else None
                    job_name = (body.get("job_name") or (jrow["name"] if jrow else "Work Shift")).strip()
                    rate = _to_float(body.get("hourly_rate")) or (_to_float(jrow["hourly_rate"]) if jrow else 0.0)
                    start_t = body.get("start_time") or "09:00"
                    end_t = body.get("end_time") or "17:00"
                    brk = _to_int(body.get("unpaid_break_mins"), 0) or 0
                    hrs_ov = _to_float(body.get("hours_override")) if body.get("hours_override") not in (None, "") else None
                    notes = (body.get("notes") or "").strip()

                    repeat_weekly = bool(body.get("repeat_weekly"))
                    repeat_days = body.get("repeat_days") or []  # list of ints 0=Mon..6=Sun
                    repeat_weeks = max(1, min(26, _to_int(body.get("repeat_weeks"), 4) or 4))
                    base_date_s = body.get("date") or dt.date.today().isoformat()
                    base_date = dt.date.fromisoformat(base_date_s[:10])

                    created = 0
                    skipped_protected = 0
                    if repeat_weekly and repeat_days:
                        rgrp = uuid.uuid4().hex[:10]
                        day_ints = {int(d) for d in repeat_days}
                        # Align start week to Monday of base_date
                        wk0 = base_date - dt.timedelta(days=base_date.weekday())
                        for w in range(repeat_weeks):
                            for d_idx in sorted(day_ints):
                                sd = wk0 + dt.timedelta(days=7 * w + d_idx)
                                if sd < base_date:
                                    continue
                                if get_lock_info(conn, "work_shifts", lock_date=sd.isoformat()):
                                    skipped_protected += 1
                                    continue
                                conn.execute(
                                    """INSERT INTO work_shifts (
                                        job_id, job_name, date, start_time, end_time, unpaid_break_mins,
                                        hours_override, hourly_rate, status, repeat_group, notes, is_demo
                                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'scheduled', ?, ?, 0)""",
                                    (job_id, job_name, sd.isoformat(), start_t, end_t, brk, hrs_ov, rate, rgrp, notes),
                                )
                                created += 1
                    else:
                        try:
                            assert_unlocked(conn, "work_shifts", lock_date=base_date.isoformat(), action="add shift")
                        except RecordLockedError as rle:
                            self._send_json({"error": str(rle), "locked": True, "lock": rle.lock_info}, 409)
                            return
                        conn.execute(
                            """INSERT INTO work_shifts (
                                job_id, job_name, date, start_time, end_time, unpaid_break_mins,
                                hours_override, hourly_rate, status, repeat_group, notes, is_demo
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'scheduled', '', ?, 0)""",
                            (job_id, job_name, base_date.isoformat(), start_t, end_t, brk, hrs_ov, rate, notes),
                        )
                        created = 1
                    conn.commit()
                    self._send_json({"ok": True, "created": created, "skipped_protected": skipped_protected}, 201)
                    return

                if path == "/api/upkeep":
                    title = (body.get("title") or "").strip()
                    if not title:
                        self._send_error("Title is required")
                        return
                    ival = max(1, _to_int(body.get("interval_value"), 3) or 3)
                    iunit = (body.get("interval_unit") or "months").lower()
                    last_d_str = body.get("last_done_date") or dt.date.today().isoformat()
                    next_d_str = body.get("next_due_date")
                    if not next_d_str:
                        from .analytics import _advance_interval, _parse_date
                        next_d_str = _advance_interval(_parse_date(last_d_str), ival, iunit).isoformat()
                    cur = conn.execute(
                        """INSERT INTO upkeep_items (
                            title, category, interval_value, interval_unit, last_done_date, next_due_date, est_cost, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            title,
                            body.get("category") or "cleaning",
                            ival,
                            iunit,
                            last_d_str,
                            next_d_str,
                            round(max(0.0, _to_float(body.get("est_cost"))), 2),
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/appointments":
                    title = (body.get("title") or "").strip()
                    d = (body.get("date") or "").strip()
                    if not title or not d:
                        self._send_error("Title and date are required")
                        return
                    cur = conn.execute(
                        """INSERT INTO appointments (
                            title, category, date, time, location, contact_info, status, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            title,
                            body.get("category") or "personal",
                            d,
                            (body.get("time") or "").strip(),
                            (body.get("location") or "").strip(),
                            (body.get("contact_info") or "").strip(),
                            body.get("status") or "upcoming",
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/note-folders":
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Folder name is required")
                        return
                    cur = conn.execute(
                        "INSERT INTO note_folders (name, color, is_demo) VALUES (?, ?, 0)",
                        (name, body.get("color") or "#3b82f6"),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/notes":
                    title = (body.get("title") or "").strip() or "Untitled Note"
                    cur = conn.execute(
                        """INSERT INTO notes (
                            folder_id, linked_account_id, title, content, tags, is_pinned, is_demo, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, 0, datetime('now'))""",
                        (
                            _to_int(body.get("folder_id")),
                            _to_int(body.get("linked_account_id")),
                            title,
                            body.get("content") or "",
                            (body.get("tags") or "").strip(),
                            1 if body.get("is_pinned") else 0,
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/vehicles":
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Vehicle name is required")
                        return
                    odo = _to_int(body.get("odometer"), 0) or 0
                    cur = conn.execute(
                        """INSERT INTO vehicles (
                            name, year, make, model, trim, vin, license_plate, color, odometer,
                            fuel_type, oil_spec, tire_size, purchase_date, purchase_price, linked_loan_id,
                            insurance_info, registration_due, inspection_due, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            name,
                            _to_int(body.get("year")),
                            (body.get("make") or "").strip(),
                            (body.get("model") or "").strip(),
                            (body.get("trim") or "").strip(),
                            (body.get("vin") or "").strip().upper(),
                            (body.get("license_plate") or "").strip().upper(),
                            (body.get("color") or "").strip(),
                            odo,
                            (body.get("fuel_type") or "Gasoline").strip(),
                            (body.get("oil_spec") or "").strip(),
                            (body.get("tire_size") or "").strip(),
                            body.get("purchase_date") or None,
                            _to_float(body.get("purchase_price")) if body.get("purchase_price") not in (None, "") else None,
                            _to_int(body.get("linked_loan_id")),
                            (body.get("insurance_info") or "").strip(),
                            body.get("registration_due") or None,
                            body.get("inspection_due") or None,
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    vid = cur.lastrowid
                    if odo > 0:
                        conn.execute(
                            "INSERT INTO vehicle_odometer_logs (vehicle_id, date, odometer, notes, is_demo) VALUES (?, ?, ?, 'Initial reading', 0)",
                            (vid, dt.date.today().isoformat(), odo),
                        )
                    conn.commit()
                    self._send_json({"id": vid, "ok": True}, 201)
                    return

                m = re.fullmatch(r"/api/vehicles/(\d+)/seed-maintenance", path)
                if m:
                    vid = int(m.group(1))
                    vrow = conn.execute("SELECT id, odometer, fuel_type, oil_spec, tire_size FROM vehicles WHERE id = ?", (vid,)).fetchone()
                    if not vrow:
                        self._send_error("Vehicle not found", 404)
                        return
                    specs = body.get("specs") if isinstance(body.get("specs"), dict) else {}
                    if specs:
                        upd_fuel = (vrow["fuel_type"] or "").strip() or str(specs.get("fuel_type") or "").strip()
                        upd_oil = (vrow["oil_spec"] or "").strip() or str(specs.get("oil_spec") or "").strip()
                        upd_tire = (vrow["tire_size"] or "").strip() or str(specs.get("tire_size") or "").strip()
                        conn.execute(
                            "UPDATE vehicles SET fuel_type=?, oil_spec=?, tire_size=? WHERE id=?",
                            (upd_fuel or "Gasoline", upd_oil, upd_tire, vid),
                        )
                    items = body.get("items") if isinstance(body.get("items"), list) else []
                    exist_rows = conn.execute("SELECT name FROM vehicle_maintenance WHERE vehicle_id = ?", (vid,)).fetchall()
                    exist_norm = {re.sub(r"[^a-z0-9]+", " ", str(r["name"] or "").lower()).strip() for r in exist_rows}
                    added = 0
                    skipped = 0
                    odo = int(vrow["odometer"] or 0)
                    today_s = dt.date.today().isoformat()
                    for it in items:
                        if not isinstance(it, dict):
                            continue
                        nm = str(it.get("name") or "").strip()
                        nk = re.sub(r"[^a-z0-9]+", " ", nm.lower()).strip()
                        if not nm or not nk:
                            continue
                        dup = nk in exist_norm
                        if not dup:
                            for en in exist_norm:
                                if any(tok in nk and tok in en for tok in ("oil", "tire rotation", "cabin air", "engine air", "wiper", "brake fluid", "spark plug", "coolant", "registration")):
                                    dup = True
                                    break
                        if dup:
                            skipped += 1
                            continue
                        conn.execute(
                            """INSERT INTO vehicle_maintenance (
                                vehicle_id, name, category, interval_miles, interval_months,
                                last_done_date, last_done_miles, est_cost, notes, is_demo,
                                baseline_date, baseline_miles
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)""",
                            (
                                vid,
                                nm,
                                str(it.get("category") or "general").strip()[:40],
                                _to_int(it.get("interval_miles")),
                                _to_int(it.get("interval_months")),
                                # Never invent a "done today": unknown stays NULL; the baseline (tracking start) is only an estimate
                                it.get("last_done_date") or None,
                                _to_int(it.get("last_done_miles")),
                                round(max(0.0, _to_float(it.get("est_cost"))), 2),
                                str(it.get("notes") or "").strip(),
                                today_s,
                                odo,
                            ),
                        )
                        exist_norm.add(nk)
                        added += 1
                    conn.commit()
                    self._send_json({"ok": True, "added": added, "skipped": skipped})
                    return

                if path == "/api/vehicles/odometer":
                    vid = _to_int(body.get("vehicle_id"))
                    odo = _to_int(body.get("odometer"))
                    if not vid or odo is None or odo < 0:
                        self._send_error("Vehicle and valid odometer reading are required")
                        return
                    d = body.get("date") or dt.date.today().isoformat()
                    conn.execute(
                        "INSERT INTO vehicle_odometer_logs (vehicle_id, date, odometer, notes, is_demo) VALUES (?, ?, ?, ?, 0)",
                        (vid, d, odo, (body.get("notes") or "").strip()),
                    )
                    cur_v = conn.execute("SELECT odometer FROM vehicles WHERE id = ?", (vid,)).fetchone()
                    if cur_v and odo >= int(cur_v["odometer"] or 0):
                        conn.execute("UPDATE vehicles SET odometer=? WHERE id=?", (odo, vid))
                    conn.commit()
                    self._send_json({"ok": True, "odometer": odo}, 201)
                    return

                if path == "/api/vehicles/maintenance":
                    vid = _to_int(body.get("vehicle_id"))
                    name = (body.get("name") or "").strip()
                    if not vid or not name:
                        self._send_error("Vehicle and maintenance item name are required")
                        return
                    _vo = conn.execute("SELECT odometer FROM vehicles WHERE id = ?", (vid,)).fetchone()
                    # "Last done" can be given as a date/odometer, or "N months / N miles ago" (e.g. oil changed 3,000 miles ago)
                    _cur_odo = int(_vo["odometer"] or 0) if _vo else 0
                    _has_d = any(body.get(k) not in (None, "") for k in ("last_done_date", "months_ago", "days_ago"))
                    _has_o = any(body.get(k) not in (None, "") for k in ("last_done_miles", "miles_ago"))
                    _ld, _lm = (None, None)
                    if _has_d or _has_o:  # only what the user actually knows; blank stays "Not logged yet"
                        _ld, _lm = _vs_when({"date": body.get("last_done_date"), "odometer": body.get("last_done_miles"),
                                             "months_ago": body.get("months_ago"), "days_ago": body.get("days_ago"),
                                             "miles_ago": body.get("miles_ago")}, _cur_odo)
                        _ld = _ld if _has_d else None
                        _lm = _lm if _has_o else None
                    cur = conn.execute(
                        """INSERT INTO vehicle_maintenance (
                            vehicle_id, name, category, interval_miles, interval_months,
                            last_done_date, last_done_miles, est_cost, notes, is_demo, baseline_date, baseline_miles
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)""",
                        (
                            vid,
                            name,
                            body.get("category") or "oil",
                            _to_int(body.get("interval_miles")),
                            _to_int(body.get("interval_months")),
                            _ld,
                            _lm,
                            round(max(0.0, _to_float(body.get("est_cost"))), 2),
                            (body.get("notes") or "").strip(),
                            dt.date.today().isoformat(),
                            _cur_odo,
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/vehicles/records":
                    vid = _to_int(body.get("vehicle_id"))
                    title = (body.get("title") or "").strip()
                    if not vid or not title:
                        self._send_error("Vehicle and record title are required")
                        return
                    _vcur = conn.execute("SELECT odometer FROM vehicles WHERE id = ?", (vid,)).fetchone()
                    if not _vcur:
                        self._send_error("Vehicle not found", 404)
                        return
                    # Past service: "N months/days ago" and "N miles ago" are resolved here
                    d, odo = _vs_when(body, int(_vcur["odometer"] or 0))
                    cost = round(max(0.0, _to_float(body.get("cost"))), 2)
                    # Which repeating item this service counts for (explicit pick > same name > the only item of that category)
                    mid = None
                    if body.get("update_maintenance", True) or body.get("maintenance_id"):
                        mid = _vs_match(conn, vid, title, body.get("category") or "", _to_int(body.get("maintenance_id")))
                    cur = conn.execute(
                        """INSERT INTO vehicle_records (
                            vehicle_id, date, odometer, category, title, shop_or_store,
                            part_numbers, warranty_info, cost, notes, is_demo, maintenance_id
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)""",
                        (
                            vid,
                            d,
                            odo,
                            body.get("category") or "repair",
                            title,
                            (body.get("shop_or_store") or "").strip(),
                            (body.get("part_numbers") or "").strip(),
                            (body.get("warranty_info") or "").strip(),
                            cost,
                            (body.get("notes") or "").strip(),
                            mid,
                        ),
                    )
                    if odo is not None and odo > 0:
                        vrow = conn.execute("SELECT odometer FROM vehicles WHERE id = ?", (vid,)).fetchone()
                        if vrow and odo > int(vrow["odometer"] or 0):
                            conn.execute("UPDATE vehicles SET odometer=? WHERE id=?", (odo, vid))
                    # Update the matching repeating item (only if this service is newer than what it already has)
                    maint_result = {"updated_item": None, "skipped_older": False}
                    if body.get("update_maintenance", True):
                        if mid:
                            mname = conn.execute("SELECT name FROM vehicle_maintenance WHERE id = ?", (mid,)).fetchone()["name"]
                            if _vs_apply(conn, mid, d, odo):
                                maint_result["updated_item"] = mname
                            else:
                                maint_result["skipped_older"] = True
                                maint_result["kept_item"] = mname
                    if body.get("also_log_expense") and cost > 0:
                        acc_id = _to_int(body.get("expense_account_id"))
                        conn.execute(
                            """INSERT INTO transactions (
                                date, account_id, description, merchant, category, type, amount, source, is_tax_deductible, notes, is_demo
                            ) VALUES (?, ?, ?, ?, 'Auto & Maintenance', 'expense', ?, 'manual', ?, ?, 0)""",
                            (
                                d,
                                acc_id,
                                title,
                                (body.get("shop_or_store") or "Auto Service").strip(),
                                cost,
                                1 if body.get("is_tax_deductible") else 0,
                                f"Logged from Vehicles ({odo or '—'} mi)",
                            ),
                        )
                        _adjust_account_balance(conn, acc_id, "expense", cost, +1)
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True, **maint_result}, 201)
                    return

                if path == "/api/vehicles/restore-moved-upkeep":
                    res = _vs_restore(conn)
                    conn.commit()
                    self._send_json({"ok": True, **res})
                    return

                if path == "/api/vehicles/restore-seed-fix":
                    res = _vs_restore_seed(conn)
                    conn.commit()
                    self._send_json({"ok": True, **res})
                    return

                if path == "/api/school/semesters":
                    name = (body.get("name") or "").strip()
                    term = (body.get("term") or "Fall").strip()
                    yr = _to_int(body.get("year"), dt.date.today().year)
                    if not name:
                        name = f"{term} {yr}"
                    cur = conn.execute(
                        """INSERT INTO school_semesters (
                            name, term, year, school_name, credits, status, start_date, end_date,
                            payment_due_date, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            name,
                            term,
                            yr,
                            (body.get("school_name") or "").strip(),
                            _to_float(body.get("credits"), 12.0),
                            body.get("status") or "planned",
                            body.get("start_date") or None,
                            body.get("end_date") or None,
                            body.get("payment_due_date") or None,
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/school/items":
                    sid = _to_int(body.get("semester_id"))
                    desc = (body.get("description") or "").strip()
                    if not sid or not desc:
                        self._send_error("Semester and description are required")
                        return
                    is_paid = 1 if body.get("is_paid") else 0
                    cur = conn.execute(
                        """INSERT INTO school_items (
                            semester_id, category, description, amount, is_paid, paid_date, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            sid,
                            body.get("category") or "tuition",
                            desc,
                            round(max(0.0, _to_float(body.get("amount"))), 2),
                            is_paid,
                            body.get("paid_date") or (dt.date.today().isoformat() if is_paid else None),
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/school/aid":
                    sid = _to_int(body.get("semester_id"))
                    name = (body.get("name") or "").strip()
                    if not sid or not name:
                        self._send_error("Semester and aid/loan name are required")
                        return
                    aid_type = body.get("aid_type") or "scholarship"
                    amt = round(max(0.0, _to_float(body.get("amount"))), 2)
                    linked_acc = _to_int(body.get("linked_account_id"))
                    sync_now = bool(body.get("sync_to_loan")) and linked_acc and aid_type in ("federal_subsidized", "federal_unsubsidized", "private_loan", "parent_plus")
                    disb_date = body.get("disbursement_date") or None
                    apr = _to_float(body.get("interest_rate")) if body.get("interest_rate") not in (None, "") else None

                    if sync_now:
                        acc = conn.execute("SELECT balance, original_amount FROM accounts WHERE id = ?", (linked_acc,)).fetchone()
                        if acc:
                            new_bal = round(_to_float(acc["balance"]) + amt, 2)
                            orig = _to_float(acc["original_amount"])
                            new_orig = round(orig + amt, 2) if orig > 0 else new_bal
                            conn.execute("UPDATE accounts SET balance=?, original_amount=? WHERE id=?", (new_bal, new_orig, linked_acc))
                            snapshot_account_balance(conn, linked_acc, new_bal, disb_date or dt.date.today().isoformat())

                    cur = conn.execute(
                        """INSERT INTO school_aid (
                            semester_id, aid_type, name, amount, interest_rate, status,
                            disbursement_date, linked_account_id, synced_to_loan, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            sid,
                            aid_type,
                            name,
                            amt,
                            apr,
                            "disbursed" if sync_now else (body.get("status") or "accepted"),
                            disb_date,
                            linked_acc,
                            1 if sync_now else 0,
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "synced": bool(sync_now), "ok": True}, 201)
                    return

                if path == "/api/school/syllabus/parse":
                    try:
                        parsed = extract_syllabus_from_upload(
                            filename=str(body.get("filename") or ""),
                            data_b64=str(body.get("data_b64") or ""),
                            raw_text=str(body.get("text") or ""),
                            default_year=_to_int(body.get("default_year")) or None,
                            term=(body.get("term") or "").strip() or None,
                            start_date=(body.get("start_date") or "").strip() or None,
                        )
                    except Exception as exc:
                        self._send_error(f"Could not parse syllabus: {exc}", 400)
                        return
                    self._send_json(parsed)
                    return

                if path == "/api/school/syllabus/import":
                    sem_id = _to_int(body.get("semester_id"))
                    new_sem = body.get("new_semester") if isinstance(body.get("new_semester"), dict) else None
                    if not sem_id and new_sem:
                        s_name = (new_sem.get("name") or f"{new_sem.get('term', 'Fall')} {new_sem.get('year', dt.date.today().year)}").strip()
                        cur_s = conn.execute(
                            """INSERT INTO school_semesters (
                                name, term, year, school_name, credits, status,
                                start_date, end_date, payment_due_date, notes, is_demo
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                            (
                                s_name,
                                (new_sem.get("term") or "Fall").strip(),
                                _to_int(new_sem.get("year"), dt.date.today().year),
                                (new_sem.get("school_name") or "").strip(),
                                _to_float(new_sem.get("credits"), 12.0),
                                (new_sem.get("status") or "planned").strip(),
                                (new_sem.get("start_date") or "").strip() or None,
                                (new_sem.get("end_date") or "").strip() or None,
                                (new_sem.get("payment_due_date") or "").strip() or None,
                                (new_sem.get("notes") or "").strip(),
                            ),
                        )
                        sem_id = int(cur_s.lastrowid)
                    if not sem_id:
                        self._send_error("Select an existing semester or provide new_semester details.")
                        return

                    courses_in = body.get("courses") if isinstance(body.get("courses"), list) else []
                    # Backwards compat: single course + items payload
                    if not courses_in and (isinstance(body.get("course"), dict) or isinstance(body.get("items"), list)):
                        courses_in = [{
                            "course_id": body.get("course_id"),
                            "course": body.get("course") or {},
                            "items": body.get("items") or [],
                            "grade_weights": body.get("grade_weights") or [],
                        }]

                    courses_created = 0
                    courses_reused = 0
                    assignments_added = 0
                    assignments_skipped = 0
                    total_credits = 0.0
                    allow_dups = bool(body.get("allow_duplicates", False))

                    for entry in courses_in:
                        if not isinstance(entry, dict):
                            continue
                        cid = _to_int(entry.get("course_id"))
                        cmeta = entry.get("course") if isinstance(entry.get("course"), dict) else {}
                        c_code = str(cmeta.get("code") or "").strip().upper()
                        c_name = str(cmeta.get("name") or c_code or "Untitled Course").strip()
                        c_cr = _to_float(cmeta.get("credits"), 3.0)
                        c_book = round(max(0.0, _to_float(cmeta.get("book_cost"), 0.0)), 2)
                        total_credits += c_cr

                        note_parts = []
                        for lbl_k, fld_k in (
                            ("Instructor", "instructor"),
                            ("Email", "email"),
                            ("Room", "room"),
                            ("Schedule", "schedule"),
                            ("Office Hours", "office_hours"),
                        ):
                            val = str(cmeta.get(fld_k) or "").strip()
                            if val:
                                note_parts.append(f"{lbl_k}: {val}")
                        gws = entry.get("grade_weights") if isinstance(entry.get("grade_weights"), list) else []
                        if gws:
                            gw_txt = ", ".join(f"{str(g.get('label', '')).strip()} {g.get('weight_pct')}%" for g in gws if isinstance(g, dict) and g.get("label"))
                            if gw_txt:
                                note_parts.append(f"Grades: {gw_txt}")
                        extra_note = str(cmeta.get("notes") or "").strip()
                        if extra_note:
                            note_parts.append(extra_note)
                        c_notes = "\n".join(note_parts)

                        c_meeting_days = str(cmeta.get("meeting_days") or "").strip()
                        c_start_time = str(cmeta.get("start_time") or "").strip()
                        c_end_time = str(cmeta.get("end_time") or "").strip()
                        c_room = str(cmeta.get("room") or "").strip()
                        c_instructor = str(cmeta.get("instructor") or "").strip()
                        c_is_online = 1 if cmeta.get("is_online") in (True, 1, "1", "true") else 0
                        if c_meeting_days and not cmeta.get("schedule"):
                            c_sched_txt = f"{c_meeting_days.replace(',', '/')}{(' ' + c_start_time + ('–' + c_end_time if c_end_time else '')) if c_start_time else ''}"
                            cmeta["schedule"] = c_sched_txt
                        elif c_is_online and not cmeta.get("schedule"):
                            cmeta["schedule"] = "Online / Async"
                        if cid:
                            courses_reused += 1
                            prev_r = conn.execute("SELECT notes, meeting_days, start_time, end_time, room, instructor, is_online FROM school_courses WHERE id = ?", (cid,)).fetchone()
                            if prev_r:
                                upd_cols = {}
                                if c_notes and not str(prev_r["notes"] or "").strip():
                                    upd_cols["notes"] = c_notes
                                if c_meeting_days and not str(prev_r["meeting_days"] or "").strip():
                                    upd_cols["meeting_days"] = c_meeting_days
                                if c_start_time and not str(prev_r["start_time"] or "").strip():
                                    upd_cols["start_time"] = c_start_time
                                if c_end_time and not str(prev_r["end_time"] or "").strip():
                                    upd_cols["end_time"] = c_end_time
                                if c_room and not str(prev_r["room"] or "").strip():
                                    upd_cols["room"] = c_room
                                if c_instructor and not str(prev_r["instructor"] or "").strip():
                                    upd_cols["instructor"] = c_instructor
                                if c_is_online and not int(prev_r["is_online"] or 0):
                                    upd_cols["is_online"] = 1
                                if upd_cols:
                                    sets = ", ".join(f"{k} = ?" for k in upd_cols)
                                    conn.execute(f"UPDATE school_courses SET {sets} WHERE id = ?", (*upd_cols.values(), cid))
                        else:
                            # Reuse existing course with same code in same semester if present
                            ex = None
                            if c_code:
                                ex = conn.execute(
                                    "SELECT id FROM school_courses WHERE semester_id = ? AND UPPER(TRIM(code)) = ? LIMIT 1",
                                    (sem_id, c_code),
                                ).fetchone()
                            if ex:
                                cid = int(ex["id"])
                                courses_reused += 1
                            else:
                                cur_c = conn.execute(
                                    """INSERT INTO school_courses (
                                        semester_id, code, name, credits, grade, book_cost, notes,
                                        meeting_days, start_time, end_time, room, instructor, is_online, is_demo
                                    ) VALUES (?, ?, ?, ?, '', ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                                    (sem_id, c_code, c_name, c_cr, c_book, c_notes,
                                     c_meeting_days, c_start_time, c_end_time, c_room, c_instructor, c_is_online),
                                )
                                cid = int(cur_c.lastrowid)
                                courses_created += 1

                        c_label = c_code or c_name
                        if gws and not conn.execute("SELECT 1 FROM school_grade_categories WHERE course_id = ? LIMIT 1", (cid,)).fetchone():
                            for g in gws[:12]:
                                if isinstance(g, dict) and str(g.get("label") or "").strip() and _to_float(g.get("weight_pct")) > 0:
                                    conn.execute("INSERT INTO school_grade_categories (course_id, name, weight_pct, drop_lowest, is_demo) VALUES (?, ?, ?, 0, 0)",
                                                 (cid, str(g["label"]).strip()[:60], max(0.0, min(100.0, _to_float(g.get("weight_pct"))))))
                        items_in = entry.get("items") if isinstance(entry.get("items"), list) else []
                        for it in items_in:
                            if not isinstance(it, dict):
                                continue
                            if it.get("selected") is False:
                                continue
                            a_title = str(it.get("title") or "").strip()
                            if not a_title:
                                continue
                            a_due = str(it.get("due_date") or "").strip() or None
                            if not allow_dups:
                                dup = conn.execute(
                                    "SELECT id FROM assignments WHERE course_id = ? AND LOWER(TRIM(title)) = LOWER(?) AND COALESCE(due_date,'') = COALESCE(?, '') LIMIT 1",
                                    (cid, a_title, a_due or ""),
                                ).fetchone()
                                if dup:
                                    assignments_skipped += 1
                                    continue
                            conn.execute(
                                """INSERT INTO assignments (
                                    semester_id, course_id, course_label, title, assignment_type, priority,
                                    due_date, due_time, est_minutes, weight_pct, grade_received, status, notes, is_demo
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', 'todo', ?, 0)""",
                                (
                                    sem_id,
                                    cid,
                                    c_label,
                                    a_title[:160],
                                    str(it.get("assignment_type") or "homework").strip(),
                                    str(it.get("priority") or "medium").strip(),
                                    a_due,
                                    str(it.get("due_time") or "").strip(),
                                    _to_int(it.get("est_minutes"), 45) or 45,
                                    _to_float(it.get("weight_pct")) if it.get("weight_pct") not in (None, "") else None,
                                    str(it.get("notes") or "").strip(),
                                ),
                            )
                            assignments_added += 1

                    # Optional kickoff / tuition / weekly planning reminders
                    reminders_created = 0
                    rems = body.get("reminders") if isinstance(body.get("reminders"), list) else []
                    for rm in rems:
                        if not isinstance(rm, dict) or not str(rm.get("title") or "").strip():
                            continue
                        conn.execute(
                            """INSERT INTO reminders (title, notes, due_date, due_time, priority, repeat_rule, tags)
                               VALUES (?, ?, ?, ?, ?, ?, ?)""",
                            (
                                str(rm.get("title")).strip()[:160],
                                str(rm.get("notes") or "").strip()[:400],
                                str(rm.get("due_date") or "").strip(),
                                str(rm.get("due_time") or "09:00").strip(),
                                _to_int(rm.get("priority"), 1),
                                str(rm.get("repeat_rule") or "").strip(),
                                "school,semester",
                            ),
                        )
                        reminders_created += 1

                    if total_credits > 0 and new_sem:
                        conn.execute("UPDATE school_semesters SET credits = ? WHERE id = ?", (round(total_credits, 1), sem_id))

                    conn.commit()
                    self._send_json({
                        "ok": True,
                        "semester_id": sem_id,
                        "courses_created": courses_created,
                        "courses_reused": courses_reused,
                        "assignments_added": assignments_added,
                        "assignments_skipped": assignments_skipped,
                        "reminders_created": reminders_created,
                    }, 201)
                    return

                if path == "/api/school/study-sessions":
                    mins = max(1, min(1440, _to_int(body.get("minutes")) or 0))
                    kind = str(body.get("kind") or "study").lower()
                    cur = conn.execute("INSERT INTO school_study_sessions (course_id, date, minutes, kind, notes, is_demo) VALUES (?, ?, ?, ?, ?, 0)",
                                       (_to_int(body.get("course_id")) or None, str(body.get("date") or dt.date.today().isoformat())[:10], mins,
                                        kind if kind in ("study", "lab", "project", "class") else "study", (body.get("notes") or "").strip()[:500]))
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid})
                    return

                if path == "/api/school/lab-logs":
                    title = (body.get("title") or "").strip()
                    if not title:
                        self._send_error("Title is required")
                        return
                    cur = conn.execute("INSERT INTO school_lab_logs (course_id, title, date, partners, results, notes, is_demo) VALUES (?, ?, ?, ?, ?, ?, 0)",
                                       (_to_int(body.get("course_id")) or None, title[:100], str(body.get("date") or dt.date.today().isoformat())[:10],
                                        (body.get("partners") or "").strip()[:200], (body.get("results") or "").strip()[:2000], (body.get("notes") or "").strip()[:2000]))
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid})
                    return

                if path == "/api/school/requirements":
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Requirement name is required")
                        return
                    cur = conn.execute("INSERT INTO school_requirements (name, credits_needed, sort_order, is_demo) VALUES (?, ?, ?, 0)",
                                       (name[:80], max(0.0, _to_float(body.get("credits_needed"))), _to_int(body.get("sort_order")) or 0))
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid})
                    return

                if path == "/api/school/req-courses":
                    rid = _to_int(body.get("requirement_id"))
                    name = (body.get("name") or "").strip()
                    if not rid or not name:
                        self._send_error("Requirement and course name are required")
                        return
                    st = str(body.get("status") or "planned").lower()
                    cur = conn.execute(
                        "INSERT INTO school_req_courses (requirement_id, code, name, credits, prereq_codes, planned_term, status, course_id, is_demo) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)",
                        (rid, str(body.get("code") or "").strip().upper()[:20], name[:100], max(0.0, _to_float(body.get("credits"), 3.0)),
                         str(body.get("prereq_codes") or "").strip().upper()[:100], str(body.get("planned_term") or "").strip()[:20],
                         st if st in ("planned", "taking", "done") else "planned", _to_int(body.get("course_id")) or None),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid})
                    return

                if path == "/api/school/degree/import-csv":
                    # Columns: Requirement, Code, Name, Credits, Prereqs, Term, Status (header row optional; first row is skipped if it says Requirement)
                    import csv as _csv, io as _io
                    rows = list(_csv.reader(_io.StringIO(str(body.get("csv") or ""))))
                    if rows and rows[0] and rows[0][0].strip().lower().startswith("requirement"):
                        rows = rows[1:]
                    reqs = {r["name"].lower(): r["id"] for r in conn.execute("SELECT id, name FROM school_requirements").fetchall()}
                    added = 0
                    for r in rows[:500]:
                        r = [c.strip() for c in r] + [""] * 7
                        if not r[0] or not (r[1] or r[2]):
                            continue
                        rid = reqs.get(r[0].lower())
                        if not rid:
                            rid = conn.execute("INSERT INTO school_requirements (name, credits_needed, sort_order, is_demo) VALUES (?, 0, ?, 0)", (r[0][:80], len(reqs))).lastrowid
                            reqs[r[0].lower()] = rid
                        st = r[6].lower()
                        conn.execute(
                            "INSERT INTO school_req_courses (requirement_id, code, name, credits, prereq_codes, planned_term, status, is_demo) VALUES (?, ?, ?, ?, ?, ?, ?, 0)",
                            (rid, r[1].upper()[:20], (r[2] or r[1])[:100], max(0.0, _to_float(r[3], 3.0)), r[4].upper()[:100], r[5][:20], st if st in ("planned", "taking", "done") else "planned"),
                        )
                        added += 1
                    # A requirement with no explicit credit target defaults to the sum of its courses.
                    for q in conn.execute("SELECT id FROM school_requirements WHERE credits_needed = 0").fetchall():
                        tot = conn.execute("SELECT COALESCE(SUM(credits),0) AS t FROM school_req_courses WHERE requirement_id = ?", (q["id"],)).fetchone()["t"]
                        conn.execute("UPDATE school_requirements SET credits_needed = ? WHERE id = ?", (tot, q["id"]))
                    conn.commit()
                    self._send_json({"ok": True, "added": added})
                    return

                if path == "/api/school/grade-categories":
                    cid = _to_int(body.get("course_id"))
                    name = (body.get("name") or "").strip()
                    if not cid or not name:
                        self._send_error("Course and category name are required")
                        return
                    cur = conn.execute(
                        "INSERT INTO school_grade_categories (course_id, name, weight_pct, drop_lowest, is_demo) VALUES (?, ?, ?, ?, 0)",
                        (cid, name[:60], max(0.0, min(100.0, _to_float(body.get("weight_pct")))), max(0, min(10, _to_int(body.get("drop_lowest")) or 0))),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid})
                    return

                if path == "/api/school/grades":
                    cid = _to_int(body.get("course_id"))
                    title = (body.get("title") or "").strip()
                    if not cid or not title:
                        self._send_error("Course and title are required")
                        return
                    sc = body.get("score")
                    cur = conn.execute(
                        "INSERT INTO school_grades (course_id, category_id, assignment_id, title, score, out_of, date, notes, is_demo) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)",
                        (cid, _to_int(body.get("category_id")) or None, _to_int(body.get("assignment_id")) or None, title[:100],
                         None if sc in (None, "") else _to_float(sc), max(0.01, _to_float(body.get("out_of"), 100.0)),
                         str(body.get("date") or "")[:10], (body.get("notes") or "").strip()),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid})
                    return

                if path == "/api/school/courses":
                    sid = _to_int(body.get("semester_id"))
                    name = (body.get("name") or "").strip()
                    if not sid or not name:
                        self._send_error("Semester and course name are required")
                        return
                    is_online = 1 if body.get("is_online") in (True, 1, "1", "true", "on") else 0
                    cur = conn.execute(
                        """INSERT INTO school_courses (
                            semester_id, code, name, credits, grade, book_cost, notes,
                            meeting_days, start_time, end_time, room, instructor, is_online, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            sid,
                            (body.get("code") or "").strip().upper(),
                            name,
                            _to_float(body.get("credits"), 3.0),
                            (body.get("grade") or "").strip().upper(),
                            round(max(0.0, _to_float(body.get("book_cost"))), 2),
                            (body.get("notes") or "").strip(),
                            "" if is_online else str(body.get("meeting_days") or "").strip(),
                            "" if is_online else str(body.get("start_time") or "").strip(),
                            "" if is_online else str(body.get("end_time") or "").strip(),
                            str(body.get("room") or "").strip(),
                            str(body.get("instructor") or "").strip(),
                            is_online,
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/paystubs":
                    settings = get_settings(conn)
                    job_id = _to_int(body.get("job_id"))
                    job_row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone() if job_id else None
                    emp = (body.get("employer") or (job_row["name"] if job_row else None) or settings.get("employer_name") or "McDonald's").strip()
                    p_start = body.get("pay_period_start") or dt.date.today().isoformat()
                    p_end = body.get("pay_period_end") or p_start
                    p_date = body.get("pay_date") or p_end
                    reg_h = _to_float(body.get("regular_hours"))
                    reg_r = _to_float(body.get("regular_rate")) or (_to_float(job_row["hourly_rate"]) if job_row else 0.0)
                    ot_mult = _to_float(job_row["overtime_multiplier"], 1.5) if job_row else 1.5
                    ot_h = _to_float(body.get("overtime_hours"))
                    ot_r = _to_float(body.get("overtime_rate")) or round(reg_r * ot_mult, 2)
                    bonus = _to_float(body.get("bonus_pay"))
                    gross = _to_float(body.get("gross_pay"))
                    if gross <= 0:
                        gross = round(reg_h * reg_r + ot_h * ot_r + bonus, 2)
                    fed = round(_to_float(body.get("federal_tax")), 2)
                    st = round(_to_float(body.get("state_tax")), 2)
                    ss = round(_to_float(body.get("social_security")), 2)
                    med = round(_to_float(body.get("medicare")), 2)
                    oth = round(_to_float(body.get("other_deductions")), 2)
                    net = _to_float(body.get("net_pay"))
                    if net <= 0 and gross > 0:
                        net = round(gross - fed - st - ss - med - oth, 2)
                    dep_acc = _to_int(body.get("deposit_account_id")) or (_to_int(job_row["deposit_account_id"]) if job_row else None)

                    tx_id = None
                    if body.get("also_log_transaction", True) and net > 0:
                        cur_tx = conn.execute(
                            """INSERT INTO transactions (
                                date, account_id, description, merchant, category, type, amount, source, notes, is_demo
                            ) VALUES (?, ?, ?, ?, ?, 'income', ?, 'paystub', ?, 0)""",
                            (
                                p_date,
                                dep_acc,
                                f"{emp} Paycheck",
                                emp,
                                "McDonald's Paycheck" if "mcdonald" in emp.lower() else f"{emp} Paycheck",
                                net,
                                f"Gross ${gross:.2f} • {reg_h + ot_h:.1f} hrs",
                            ),
                        )
                        tx_id = cur_tx.lastrowid
                        _adjust_account_balance(conn, dep_acc, "income", net, +1)

                    cur = conn.execute(
                        """INSERT INTO paystubs (
                            job_id, employer, pay_period_start, pay_period_end, pay_date,
                            regular_hours, regular_rate, overtime_hours, overtime_rate, bonus_pay,
                            gross_pay, federal_tax, state_tax, social_security, medicare, other_deductions,
                            net_pay, deposit_account_id, synced_transaction_id, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (job_id, emp, p_start, p_end, p_date, reg_h, reg_r, ot_h, ot_r, bonus, gross, fed, st, ss, med, oth, net, dep_acc, tx_id, (body.get("notes") or "").strip()),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/holdings":
                    acc_id = _to_int(body.get("account_id"))
                    symbol = (body.get("symbol") or "").upper().strip()
                    if not acc_id or not symbol:
                        self._send_error("Account and ticker symbol are required")
                        return
                    cur = conn.execute(
                        """INSERT INTO holdings (
                            account_id, symbol, name, asset_type, shares, avg_cost, current_price, annual_dividend, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                        (
                            acc_id,
                            symbol,
                            (body.get("name") or symbol).strip(),
                            body.get("asset_type") or "stock",
                            _to_float(body.get("shares")),
                            _to_float(body.get("avg_cost")),
                            _to_float(body.get("current_price")),
                            _to_float(body.get("annual_dividend")),
                            (body.get("notes") or "").strip(),
                        ),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/investments/refresh-prices":
                    force = bool(body.get("force", True))
                    res = refresh_daily_prices(conn, force=force)
                    self._send_json(res, 200)
                    return

                if path == "/api/investments/log-snapshot":
                    snap_date = (body.get("date") or dt.date.today().isoformat())[:10]
                    items = body.get("items") or []
                    saved = 0
                    for it in items:
                        sym = (it.get("symbol") or "").upper().strip()
                        price = _to_float(it.get("price"))
                        shares = it.get("shares")
                        hid = _to_int(it.get("holding_id"))
                        if shares not in (None, "") and hid:
                            conn.execute("UPDATE holdings SET shares=? WHERE id=?", (_to_float(shares), hid))
                        if sym and price > 0:
                            record_price_snapshot(conn, sym, price, snap_date, source="manual")
                            saved += 1
                    if saved:
                        sync_investment_account_balances(conn)
                    conn.commit()
                    self._send_json({"ok": True, "saved": saved, "date": snap_date}, 201)
                    return

                if path == "/api/ira-contributions":
                    amt = round(_to_float(body.get("amount")), 2)
                    if amt <= 0:
                        self._send_error("Amount must be greater than 0")
                        return
                    d = body.get("date") or dt.date.today().isoformat()
                    yr = _to_int(body.get("tax_year")) or int(d[:4])
                    cur = conn.execute(
                        """INSERT INTO ira_contributions (
                            account_id, tax_year, date, amount, contribution_type, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, 0)""",
                        (_to_int(body.get("account_id")), yr, d, amt, body.get("contribution_type") or "roth", (body.get("notes") or "").strip()),
                    )
                    conn.commit()
                    self._send_json({"id": cur.lastrowid, "ok": True}, 201)
                    return

                if path == "/api/rules":
                    try:
                        row = upsert_category_rule(conn, body)
                        self._send_json({"id": row.get("id"), "rule": row, "ok": True}, 201)
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                    return

                if path == "/api/budgets":
                    cat = (body.get("category") or "").strip()
                    lim = round(max(0.0, _to_float(body.get("weekly_limit"))), 2)
                    if not cat:
                        self._send_error("Category is required")
                        return
                    conn.execute(
                        "INSERT INTO budgets (category, weekly_limit, updated_at) VALUES (?, ?, datetime('now')) "
                        "ON CONFLICT(category) DO UPDATE SET weekly_limit=excluded.weekly_limit, updated_at=datetime('now')",
                        (cat, lim),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                # ---------- Zero-Storage Live Mail POST routes ----------
                if path == "/api/email/accounts":
                    label = (body.get("label") or "").strip() or (body.get("email_address") or "").strip()
                    email_addr = (body.get("email_address") or "").strip()
                    imap_host = (body.get("imap_host") or "").strip()
                    smtp_host = (body.get("smtp_host") or "").strip()
                    if not email_addr or not imap_host or not smtp_host:
                        self._send_error("Email address, IMAP host, and SMTP host are required.")
                        return
                    is_def = 1 if body.get("is_default") in (True, 1, "1", "true", "on") else 0
                    if is_def:
                        conn.execute("UPDATE email_accounts SET is_default = 0")
                    enc_mode = str(body.get("cred_enc_mode") or "none").strip()
                    cur = conn.execute(
                        """INSERT INTO email_accounts (
                            label, email_address, display_name, provider,
                            imap_host, imap_port, imap_tls, smtp_host, smtp_port, smtp_tls,
                            username, signature, color_hex, is_default, is_enabled,
                            cred_enc_mode, cred_salt, cred_iters, cred_iv, cred_ciphertext, sort_order
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            label[:80],
                            email_addr[:160],
                            str(body.get("display_name") or "").strip()[:100],
                            str(body.get("provider") or "custom").strip()[:40],
                            imap_host[:160],
                            max(1, min(65535, _to_int(body.get("imap_port"), 993) or 993)),
                            str(body.get("imap_tls") or "ssl").lower()[:16],
                            smtp_host[:160],
                            max(1, min(65535, _to_int(body.get("smtp_port"), 465) or 465)),
                            str(body.get("smtp_tls") or "ssl").lower()[:16],
                            str(body.get("username") or email_addr).strip()[:160],
                            str(body.get("signature") or "")[:1000],
                            str(body.get("color_hex") or "#3b82f6")[:16],
                            is_def,
                            0 if body.get("is_enabled") in (False, 0, "0", "false") else 1,
                            enc_mode if enc_mode in ("account_dek", "passphrase", "none") else "none",
                            str(body.get("cred_salt") or ""),
                            _to_int(body.get("cred_iters"), 310000) or 310000,
                            str(body.get("cred_iv") or ""),
                            str(body.get("cred_ciphertext") or ""),
                            _to_int(body.get("sort_order"), 0) or 0,
                        ),
                    )
                    new_id = int(cur.lastrowid)
                    conn.commit()
                    sess_pw = body.get("session_password")
                    if sess_pw is not None and str(sess_pw) != "":
                        email_set_session_password(new_id, str(sess_pw))
                    self._send_json({"ok": True, "id": new_id, "unlocked": email_get_session_password(new_id) is not None}, 201)
                    return

                if path == "/api/email/session/unlock":
                    creds = body.get("credentials")
                    unlocked = []
                    if isinstance(creds, list):
                        for item in creds:
                            aid = _to_int(item.get("account_id"))
                            pw = str(item.get("password") or "")
                            if aid and pw:
                                email_set_session_password(aid, pw)
                                unlocked.append(aid)
                    else:
                        aid = _to_int(body.get("account_id"))
                        pw = str(body.get("password") or "")
                        if not aid or not pw:
                            self._send_error("account_id and password are required.")
                            return
                        email_set_session_password(aid, pw)
                        unlocked.append(aid)
                    self._send_json({"ok": True, "unlocked": unlocked, "telemetry": email_get_ram_telemetry()})
                    return

                if path == "/api/email/session/lock":
                    aid = _to_int(body.get("account_id"))
                    email_clear_session_password(aid)
                    self._send_json({"ok": True, "telemetry": email_get_ram_telemetry()})
                    return

                if path == "/api/email/cache/clear":
                    aid = _to_int(body.get("account_id"))
                    self._send_json(email_clear_ram_cache(aid))
                    return

                if path == "/api/email/test":
                    aid = _to_int(body.get("account_id"))
                    pw = str(body.get("password") or "")
                    if aid and not body.get("imap_host"):
                        row = conn.execute("SELECT * FROM email_accounts WHERE id = ?", (aid,)).fetchone()
                        if not row:
                            self._send_error("Email account not found", 404)
                            return
                        acc = dict(row)
                        if not pw:
                            pw = email_get_session_password(aid) or ""
                    else:
                        acc = dict(body)
                    if not pw:
                        self._send_error("Enter password (or unlock account first) to test connection.", 400)
                        return
                    self._send_json(email_test_connection(acc, pw))
                    return

                if path == "/api/email/folders":
                    aid = _to_int(body.get("account_id"))
                    name = (body.get("name") or "").strip()
                    row = conn.execute("SELECT * FROM email_accounts WHERE id = ?", (aid,)).fetchone() if aid else None
                    if not row:
                        self._send_error("Email account not found", 404)
                        return
                    try:
                        self._send_json(email_create_folder(dict(row), name))
                    except PermissionError as exc:
                        self._send_error(str(exc), 403)
                    return

                if path == "/api/email/folder/empty":
                    aid = _to_int(body.get("account_id"))
                    folder = (body.get("folder") or "").strip()
                    row = conn.execute("SELECT * FROM email_accounts WHERE id = ?", (aid,)).fetchone() if aid else None
                    if not row:
                        self._send_error("Email account not found", 404)
                        return
                    try:
                        self._send_json(email_empty_folder(dict(row), folder))
                    except PermissionError as exc:
                        self._send_error(str(exc), 403)
                    return

                if path == "/api/email/actions":
                    aid = _to_int(body.get("account_id"))
                    row = conn.execute("SELECT * FROM email_accounts WHERE id = ?", (aid,)).fetchone() if aid else None
                    if not row:
                        self._send_error("Email account not found", 404)
                        return
                    uids = body.get("uids") or []
                    if not isinstance(uids, list):
                        uids = [uids]
                    try:
                        self._send_json(email_mutate_messages(
                            dict(row),
                            str(body.get("folder") or "INBOX"),
                            uids,
                            str(body.get("action") or ""),
                            str(body.get("target_folder") or ""),
                        ))
                    except PermissionError as exc:
                        self._send_error(str(exc), 403)
                    return

                if path == "/api/email/send":
                    aid = _to_int(body.get("account_id"))
                    row = conn.execute("SELECT * FROM email_accounts WHERE id = ?", (aid,)).fetchone() if aid else None
                    if not row:
                        self._send_error("Email account not found", 404)
                        return
                    try:
                        self._send_json(email_send_email(dict(row), body))
                    except PermissionError as exc:
                        self._send_error(str(exc), 403)
                    return

                if path == "/api/email/drafts":
                    aid = _to_int(body.get("account_id"))
                    row = conn.execute("SELECT * FROM email_accounts WHERE id = ?", (aid,)).fetchone() if aid else None
                    if not row:
                        self._send_error("Email account not found", 404)
                        return
                    try:
                        self._send_json(email_save_draft(dict(row), body))
                    except PermissionError as exc:
                        self._send_error(str(exc), 403)
                    return

                # ---------- Routines POST routes (v2.6.5-alpha) ----------
                if path == "/api/routines":
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Routine name is required.")
                        return
                    days_raw = body.get("days")
                    if isinstance(days_raw, list):
                        days_json = json.dumps(sorted({int(x) for x in days_raw if str(x).isdigit() and 0 <= int(x) <= 6}))
                    else:
                        days_json = str(body.get("days_json") or "[0,1,2,3,4,5,6]")
                    cur = conn.execute(
                        """INSERT INTO routines (
                            name, category, icon, color_hex, description, frequency, days_json,
                            time_of_day, scheduled_time, target_minutes, notify_enabled, is_active, sort_order, notes
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            name[:100],
                            str(body.get("category") or "daily").strip().lower()[:32],
                            str(body.get("icon") or "🔁").strip()[:8],
                            str(body.get("color_hex") or "#10b981").strip()[:16],
                            str(body.get("description") or "").strip()[:300],
                            str(body.get("frequency") or "daily").strip().lower()[:24],
                            days_json,
                            str(body.get("time_of_day") or "anytime").strip().lower()[:24],
                            str(body.get("scheduled_time") or "").strip()[:10],
                            max(0, _to_int(body.get("target_minutes"), 0) or 0),
                            1 if body.get("notify_enabled") in (True, 1, "1", "true", "on") else 0,
                            0 if body.get("is_active") in (False, 0, "0", "false") else 1,
                            _to_int(body.get("sort_order"), 0) or 0,
                            str(body.get("notes") or "").strip()[:1000],
                        ),
                    )
                    rid = int(cur.lastrowid)
                    for idx, stp in enumerate(body.get("steps") or []):
                        if not isinstance(stp, dict):
                            continue
                        st_title = (stp.get("title") or "").strip()
                        if not st_title:
                            continue
                        conn.execute(
                            """INSERT INTO routine_steps (routine_id, title, detail, duration_mins, sets_reps, target_qty, sort_order, is_required)
                               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                            (
                                rid,
                                st_title[:140],
                                str(stp.get("detail") or "").strip()[:240],
                                max(0, _to_int(stp.get("duration_mins"), 0) or 0),
                                str(stp.get("sets_reps") or "").strip()[:60],
                                str(stp.get("target_qty") or "").strip()[:60],
                                _to_int(stp.get("sort_order"), idx) if stp.get("sort_order") is not None else idx,
                                0 if stp.get("is_required") in (False, 0, "0", "false") else 1,
                            ),
                        )
                    conn.commit()
                    self._send_json({"ok": True, "id": rid}, 201)
                    return

                if path == "/api/routines/templates":
                    tkey = str(body.get("template") or "").strip()
                    tpl = ROUTINE_STARTER_TEMPLATES.get(tkey)
                    if not tpl:
                        self._send_error("Unknown routine template.")
                        return
                    cur = conn.execute(
                        """INSERT INTO routines (
                            name, category, icon, color_hex, description, frequency, days_json,
                            time_of_day, scheduled_time, target_minutes, is_active
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                        (
                            tpl["name"], tpl["category"], tpl["icon"], tpl["color_hex"], tpl["description"],
                            tpl["frequency"], json.dumps(tpl["days"]), tpl["time_of_day"], tpl["scheduled_time"],
                            int(tpl["target_minutes"]),
                        ),
                    )
                    rid = int(cur.lastrowid)
                    for idx, stp in enumerate(tpl["steps"]):
                        conn.execute(
                            """INSERT INTO routine_steps (routine_id, title, detail, duration_mins, sets_reps, sort_order, is_required)
                               VALUES (?, ?, ?, ?, ?, ?, ?)""",
                            (rid, stp["title"], stp.get("detail", ""), int(stp.get("duration_mins", 0)), stp.get("sets_reps", ""), idx, int(stp.get("is_required", 1))),
                        )
                    conn.commit()
                    self._send_json({"ok": True, "id": rid, "name": tpl["name"]}, 201)
                    return

                m_rts = re.fullmatch(r"/api/routines/(\d+)/toggle-step", path)
                if m_rts:
                    rid = int(m_rts.group(1))
                    log_date = str(body.get("date") or dt.date.today().isoformat())[:10]
                    step_id = _to_int(body.get("step_id"))
                    checked = bool(body.get("checked"))
                    steps = conn.execute("SELECT id, is_required FROM routine_steps WHERE routine_id = ?", (rid,)).fetchall()
                    valid_ids = {int(s["id"]) for s in steps}
                    req_ids = {int(s["id"]) for s in steps if int(s["is_required"])}
                    row = conn.execute("SELECT * FROM routine_logs WHERE routine_id = ? AND log_date = ?", (rid, log_date)).fetchone()
                    comp: list[int] = []
                    if row:
                        try:
                            comp = [int(x) for x in json.loads(row["completed_steps_json"] or "[]") if int(x) in valid_ids]
                        except Exception:
                            comp = []
                    if step_id and step_id in valid_ids:
                        if checked and step_id not in comp:
                            comp.append(step_id)
                        elif not checked and step_id in comp:
                            comp.remove(step_id)
                    check_target = req_ids if req_ids else valid_ids
                    is_all_done = bool(check_target) and check_target.issubset(set(comp))
                    status = "completed" if is_all_done else ("in_progress" if comp else "pending")
                    comp_at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds") if is_all_done else ""
                    conn.execute(
                        """INSERT INTO routine_logs (routine_id, log_date, completed_steps_json, total_steps, status, completed_at)
                           VALUES (?, ?, ?, ?, ?, ?)
                           ON CONFLICT(routine_id, log_date) DO UPDATE SET
                             completed_steps_json=excluded.completed_steps_json,
                             total_steps=excluded.total_steps,
                             status=excluded.status,
                             completed_at=CASE WHEN excluded.status='completed' THEN excluded.completed_at ELSE '' END""",
                        (rid, log_date, json.dumps(comp), len(valid_ids), status, comp_at),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "completed_steps": comp, "status": status, "total_steps": len(valid_ids)})
                    return

                m_rcmp = re.fullmatch(r"/api/routines/(\d+)/complete", path)
                if m_rcmp:
                    rid = int(m_rcmp.group(1))
                    log_date = str(body.get("date") or dt.date.today().isoformat())[:10]
                    act_st = str(body.get("status") or "completed").lower()
                    if act_st == "reset":
                        conn.execute("DELETE FROM routine_logs WHERE routine_id = ? AND log_date = ?", (rid, log_date))
                        conn.commit()
                        self._send_json({"ok": True, "status": "pending"})
                        return
                    steps = conn.execute("SELECT id FROM routine_steps WHERE routine_id = ?", (rid,)).fetchall()
                    all_ids = [int(s["id"]) for s in steps]
                    prev = conn.execute("SELECT * FROM routine_logs WHERE routine_id = ? AND log_date = ?", (rid, log_date)).fetchone()
                    dur = _to_int(body.get("duration_mins"), int(prev["duration_mins"]) if prev else 0) or 0
                    eff = _to_int(body.get("effort_rating"), int(prev["effort_rating"]) if prev else 0) or 0
                    notes = str(body.get("notes") if "notes" in body else (prev["notes"] if prev else "")).strip()[:1000]
                    comp_json = json.dumps(all_ids if act_st == "completed" else ([] if act_st == "skipped" else (json.loads(prev["completed_steps_json"] or "[]") if prev else [])))
                    comp_at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds") if act_st == "completed" else ""
                    conn.execute(
                        """INSERT INTO routine_logs (routine_id, log_date, completed_steps_json, total_steps, status, duration_mins, effort_rating, notes, completed_at)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                           ON CONFLICT(routine_id, log_date) DO UPDATE SET
                             completed_steps_json=excluded.completed_steps_json,
                             total_steps=excluded.total_steps,
                             status=excluded.status,
                             duration_mins=excluded.duration_mins,
                             effort_rating=excluded.effort_rating,
                             notes=excluded.notes,
                             completed_at=excluded.completed_at""",
                        (rid, log_date, comp_json, len(all_ids), act_st, max(0, dur), max(0, min(5, eff)), notes, comp_at),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "status": act_st})
                    return

                m_rstep = re.fullmatch(r"/api/routines/(\d+)/steps", path)
                if m_rstep:
                    rid = int(m_rstep.group(1))
                    st_title = (body.get("title") or "").strip()
                    if not st_title:
                        self._send_error("Step title is required.")
                        return
                    cur = conn.execute(
                        """INSERT INTO routine_steps (routine_id, title, detail, duration_mins, sets_reps, target_qty, sort_order, is_required)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            rid, st_title[:140], str(body.get("detail") or "").strip()[:240],
                            max(0, _to_int(body.get("duration_mins"), 0) or 0),
                            str(body.get("sets_reps") or "").strip()[:60],
                            str(body.get("target_qty") or "").strip()[:60],
                            _to_int(body.get("sort_order"), 99) or 99,
                            0 if body.get("is_required") in (False, 0, "0", "false") else 1,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid}, 201)
                    return

                if path == "/api/open-personal-hub":
                    s = get_settings(conn)
                    raw_url = str(body.get("url") or s.get("personal_hub_url") or "").strip()
                    if not raw_url:
                        self._send_error("Set a Personal Hub URL first (Settings > Developer).")
                        return
                    if not (raw_url.startswith("https://") or raw_url.startswith("http://")):
                        self._send_error("Personal Hub URL must start with https:// or http://.")
                        return
                    try:
                        import webbrowser as _wb
                        _wb.open(raw_url)
                    except Exception:
                        pass
                    self._send_json({"ok": True, "url": raw_url})
                    return

                if path == "/api/shopping/lists":
                    nm = (body.get("name") or "").strip()
                    if not nm:
                        self._send_error("List name is required.")
                        return
                    cur = conn.execute(
                        """INSERT INTO shopping_lists (name, icon, store, color_hex, budget_est, notes, sort_order)
                           VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (
                            nm[:80],
                            str(body.get("icon") or "🛒").strip()[:8],
                            str(body.get("store") or "").strip()[:80],
                            str(body.get("color_hex") or "#00c805").strip()[:16],
                            max(0.0, _to_float(body.get("budget_est"), 0.0)),
                            str(body.get("notes") or "").strip()[:300],
                            _to_int(body.get("sort_order"), 10) or 10,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid}, 201)
                    return

                if path == "/api/shopping/items":
                    raw_name = (body.get("name") or "").strip()
                    if not raw_name:
                        self._send_error("Item name is required.")
                        return
                    parsed_item = parse_quick_item(raw_name) if body.get("smart_parse", True) else {"name": raw_name[:140], "quantity": 1.0, "unit": "", "aisle": guess_aisle(raw_name)}
                    lid = _to_int(body.get("list_id")) or ensure_default_list(conn)
                    qty = _to_float(body.get("quantity"), parsed_item["quantity"])
                    if qty <= 0:
                        qty = parsed_item["quantity"]
                    unit = str(body.get("unit") if body.get("unit") not in (None, "") else parsed_item["unit"]).strip()[:24]
                    aisle = str(body.get("aisle") or parsed_item["aisle"] or "Other").strip()[:40]
                    item_store = str(body.get("store") or "").strip()[:80]
                    price = max(0.0, _to_float(body.get("est_price"), 0.0))
                    price_source = ((str(body.get("price_source") or "") if str(body.get("price_source") or "") in SHOPPING_LOOKUP_SOURCES else "manual") if price > 0 else "")
                    price_when = dt.date.today().isoformat() if price > 0 else ""
                    if price <= 0 and shopping_history_enabled(conn):
                        # Pre-fill from what you paid before (latest at this store, else the recent median).
                        lrow = conn.execute("SELECT store FROM shopping_lists WHERE id = ?", (lid,)).fetchone()
                        sg = shopping_suggest_price(shopping_load_price_history(conn, [shopping_item_key(parsed_item["name"])]),
                                                    parsed_item["name"], item_store or (lrow["store"] if lrow else ""))
                        if sg:
                            price, price_source, price_when = sg["price"], "history", sg["date"]
                    cur = conn.execute(
                        """INSERT INTO shopping_items (list_id, name, quantity, unit, aisle, store, est_price, priority, notes,
                                                       taxable, upc, product_url, price_source, price_updated_at)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            lid,
                            parsed_item["name"],
                            round(qty, 2),
                            unit,
                            aisle,
                            item_store,
                            price,
                            str(body.get("priority") or "normal").strip().lower()[:16],
                            str(body.get("notes") or "").strip()[:300],
                            _shop_taxable(body.get("taxable")),
                            _shop_clean_upc(body.get("upc")),
                            _shop_clean_url(body.get("product_url")),
                            price_source,
                            price_when,
                        ),
                    )
                    if price_source in SHOPPING_LOOKUP_SOURCES:
                        shopping_record_price(conn, parsed_item["name"], item_store, price, unit, _shop_clean_upc(body.get("upc")), price_source)
                    conn.commit()
                    self._send_json({"ok": True, "id": cur.lastrowid, "parsed": parsed_item, "est_price": price, "price_source": price_source}, 201)
                    return

                m_stog = re.fullmatch(r"/api/shopping/items/(\d+)/toggle", path)
                if m_stog:
                    iid = int(m_stog.group(1))
                    row = conn.execute("SELECT is_checked FROM shopping_items WHERE id = ?", (iid,)).fetchone()
                    if not row:
                        self._send_error("Item not found.", 404)
                        return
                    new_v = 0 if row["is_checked"] else 1
                    conn.execute(
                        "UPDATE shopping_items SET is_checked=?, checked_at=?, updated_at=datetime('now') WHERE id=?",
                        (new_v, dt.datetime.now().isoformat(timespec="seconds") if new_v else "", iid),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": iid, "is_checked": new_v})
                    return

                m_srem = re.fullmatch(r"/api/shopping/items/(\d+)/to-reminder", path)
                if m_srem:
                    iid = int(m_srem.group(1))
                    row = conn.execute("SELECT * FROM shopping_items WHERE id = ?", (iid,)).fetchone()
                    if not row:
                        self._send_error("Item not found.", 404)
                        return
                    it = dict(row)
                    title = f"Buy {it['name']}" + (f" ({it['store']})" if it.get("store") else "")
                    cur = conn.execute(
                        "INSERT INTO reminders (title, due_date, priority, notes) VALUES (?, ?, ?, ?)",
                        (title[:140], (body.get("due_date") or dt.date.today().isoformat()), it.get("priority") or "medium", f"From Shopping List: qty {it.get('quantity', 1)} {it.get('unit') or ''}".strip()),
                    )
                    conn.execute("UPDATE shopping_items SET reminder_id=? WHERE id=?", (cur.lastrowid, iid))
                    conn.commit()
                    self._send_json({"ok": True, "reminder_id": cur.lastrowid})
                    return

                m_snote = re.fullmatch(r"/api/shopping/items/(\d+)/to-note", path)
                if m_snote:
                    iid = int(m_snote.group(1))
                    row = conn.execute("SELECT * FROM shopping_items WHERE id = ?", (iid,)).fetchone()
                    if not row:
                        self._send_error("Item not found.", 404)
                        return
                    it = dict(row)
                    cur = conn.execute(
                        "INSERT INTO notes (title, content, tags) VALUES (?, ?, ?)",
                        (f"Shopping: {it['name']}", f"Item: {it['name']}\nQty: {it.get('quantity', 1)} {it.get('unit') or ''}\nAisle: {it.get('aisle')}\nStore: {it.get('store') or '—'}\nEst. Price: ${float(it.get('est_price') or 0):.2f}\nNotes: {it.get('notes') or ''}", "shopping"),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "note_id": cur.lastrowid})
                    return

                m_sfin = re.fullmatch(r"/api/shopping/lists/(\d+)/finish-trip", path)
                if m_sfin:
                    try:
                        res = shopping_finish_trip(conn, int(m_sfin.group(1)), body)
                    except ValueError as ve:
                        self._send_error(str(ve))
                        return
                    self._send_json(res)
                    return

                m_sclr = re.fullmatch(r"/api/shopping/lists/(\d+)/clear-checked", path)
                if m_sclr:
                    lid = int(m_sclr.group(1))
                    rc = conn.execute("DELETE FROM shopping_items WHERE list_id=? AND is_checked=1", (lid,))
                    conn.commit()
                    self._send_json({"ok": True, "deleted": int(rc.rowcount or 0)})
                    return

            self._send_error("Not found", 404)
        except Exception as exc:
            traceback.print_exc()
            self._send_error(str(exc), 400)

    def do_PUT(self) -> None:
        if not self._check_local_host_and_origin(require_same_origin=True):
            return
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json()
            with get_conn() as conn:
                if path == "/api/locks/settings":
                    cfg = update_protection_settings(conn, body)
                    self._send_json({"ok": True, "settings": cfg})
                    return

                m_jmupd = re.fullmatch(r"/api/joint/members/(\d+)", path)
                if m_jmupd:
                    try:
                        mem = joint_update_member(conn, int(m_jmupd.group(1)), body)
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                        return
                    self._send_json({"ok": True, "member": mem, "summary": compute_joint_summary(conn)})
                    return

                if path == "/api/settings":
                    self._send_json(update_settings(body))
                    return

                if path == "/api/plaid/config":
                    update_plaid_config(body)
                    self._send_json(get_public_plaid_status(conn))
                    return
                m_pa = re.fullmatch(r"/api/plaid/accounts/(\d+)", path)
                if m_pa:
                    res = update_plaid_account(conn, int(m_pa.group(1)), body)
                    self._send_json(res, 200 if res.get("ok") else 404)
                    return
                if path == "/api/teller/config":
                    update_teller_config(body)
                    self._send_json(get_public_teller_status(conn))
                    return

                m_tenr_put = re.fullmatch(r"/api/teller/enrollments/(\d+)", path)
                if m_tenr_put:
                    try:
                        res = teller_update_enrollment(conn, int(m_tenr_put.group(1)), body)
                        self._send_json(res, 200 if res.get("ok") else 404)
                    except TellerError as te:
                        self._send_json({"ok": False, "error": str(te), "needs_relink": te.needs_relink}, te.status or 400)
                    return

                m_ta = re.fullmatch(r"/api/teller/accounts/(\d+)", path)
                if m_ta:
                    res = update_teller_account(conn, int(m_ta.group(1)), body)
                    self._send_json(res, 200 if res.get("ok") else 404)
                    return

                m_ang = re.fullmatch(r"/api/anger/(\d+)", path)
                if m_ang:
                    aid = int(m_ang.group(1))
                    ia_raw = body.get("intensity_after")
                    ia = max(1, min(10, _to_int(ia_raw, 0) or 0)) if ia_raw not in (None, "") else None
                    conn.execute(
                        """UPDATE anger_logs SET
                            date=?, time=?, intensity_before=?, intensity_after=?, duration_mins=?,
                            trigger_category=?, situation=?, physical_cues=?, coping_strategy=?,
                            linked_context=?, notes=?
                           WHERE id=?""",
                        (
                            (body.get("date") or dt.date.today().isoformat()).strip(),
                            (body.get("time") or "").strip(),
                            max(1, min(10, _to_int(body.get("intensity_before"), 5) or 5)),
                            ia,
                            max(0, _to_int(body.get("duration_mins"), 10) or 0),
                            (body.get("trigger_category") or "other").strip(),
                            (body.get("situation") or "").strip(),
                            (body.get("physical_cues") or "").strip(),
                            (body.get("coping_strategy") or "").strip(),
                            (body.get("linked_context") or "").strip(),
                            (body.get("notes") or "").strip(),
                            aid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m_sup = re.fullmatch(r"/api/supplements/(\d+)", path)
                if m_sup:
                    sid = int(m_sup.group(1))
                    ex_row = conn.execute("SELECT * FROM supplements WHERE id=?", (sid,)).fetchone()
                    if not ex_row:
                        self._send_error("Supplement not found.", 404)
                        return
                    ex_d = dict(ex_row)
                    g = lambda k, d="": body[k] if k in body else ex_d.get(k, d)
                    sr = g("servings_remaining", None)
                    st_tot = g("servings_total", None)
                    cpc = g("cost_per_container", None)
                    conn.execute(
                        """UPDATE supplements SET
                            name=?, brand=?, category=?, form=?, dosage=?, unit=?, timing_slot=?,
                            frequency=?, days_of_week=?, purpose=?, protocol_notes=?,
                            servings_remaining=?, servings_total=?, cost_per_container=?,
                            is_active=?, notes=?
                           WHERE id=?""",
                        (
                            str(g("name") or ex_d["name"]).strip(),
                            str(g("brand") or "").strip(),
                            str(g("category") or "Running & Endurance").strip(),
                            str(g("form") or "Capsule").strip(),
                            str(g("dosage") or "").strip(),
                            str(g("unit") or "").strip(),
                            str(g("timing_slot") or "morning").strip(),
                            str(g("frequency") or "daily").strip(),
                            str(g("days_of_week") or "").strip(),
                            str(g("purpose") or "").strip(),
                            str(g("protocol_notes") or "").strip(),
                            _to_float(sr) if sr not in (None, "") else None,
                            _to_float(st_tot) if st_tot not in (None, "") else None,
                            _to_float(cpc) if cpc not in (None, "") else None,
                            0 if g("is_active", 1) in (False, 0, "0", "false") else 1,
                            str(g("notes") or "").strip(),
                            sid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m_hun = re.fullmatch(r"/api/hunter/(\d+)", path)
                if m_hun:
                    hid = int(m_hun.group(1))
                    ex_row = conn.execute("SELECT * FROM hunter_logs WHERE id=?", (hid,)).fetchone()
                    if not ex_row:
                        self._send_error("Hunter log not found.", 404)
                        return
                    ex_d = dict(ex_row)
                    g = lambda k, d="": body[k] if k in body else ex_d.get(k, d)
                    cat_v = str(g("category", "late") or "late").strip().lower()
                    is_ang = 1 if (g("is_anger", 0) in (True, 1, "1", "true", "on") or cat_v == "crashout") else 0
                    conn.execute(
                        """UPDATE hunter_logs SET
                            date=?, time=?, activity=?, category=?, location=?, excuse=?, promised_mins=?,
                            actual_delay_mins=?, actually_showed=?, lore_rating=?, chaos_level=?,
                            is_anger=?, anger_reason=?, anger_intensity=?, mood_rating=?, energy_level=?,
                            trigger_source=?, with_who=?, resolved=?, crashout_topic=?, duration_mins=?,
                            quote_said=?, notes=?
                           WHERE id=?""",
                        (
                            str(g("date") or dt.date.today().isoformat()).strip(),
                            str(g("time") or "").strip(),
                            str(g("activity") or "").strip(),
                            cat_v,
                            str(g("location") or "").strip(),
                            str(g("excuse") or "").strip(),
                            max(0, _to_int(g("promised_mins"), 5) or 0),
                            max(0, _to_int(g("actual_delay_mins"), 0) or 0),
                            1 if g("actually_showed") in (True, 1, "1", "true", "on") else 0,
                            max(1, min(10, _to_int(g("lore_rating"), 5) or 5)),
                            max(1, min(10, _to_int(g("chaos_level"), 5) or 5)),
                            is_ang,
                            str(g("anger_reason") or "").strip(),
                            max(0, min(10, _to_int(g("anger_intensity"), 0) or 0)),
                            max(1, min(10, _to_int(g("mood_rating"), 5) or 5)),
                            max(1, min(10, _to_int(g("energy_level"), 5) or 5)),
                            str(g("trigger_source") or "").strip(),
                            str(g("with_who") or "").strip(),
                            1 if g("resolved") in (True, 1, "1", "true", "on") else 0,
                            str(g("crashout_topic") or "").strip(),
                            max(0, _to_int(g("duration_mins"), 0) or 0),
                            str(g("quote_said") or "").strip(),
                            str(g("notes") or "").strip(),
                            hid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m_kc = re.fullmatch(r"/api/401k/contributions/(\d+)", path)
                if m_kc:
                    cid = int(m_kc.group(1))
                    conn.execute(
                        """UPDATE four01k_contributions SET
                            date=?, employee_pretax=?, employee_roth=?, employer_match=?,
                            employer_profit_share=?, fees=?, pay_period_salary=?, notes=?
                           WHERE id=?""",
                        (
                            (body.get("date") or dt.date.today().isoformat())[:10],
                            round(_to_float(body.get("employee_pretax")), 2),
                            round(_to_float(body.get("employee_roth")), 2),
                            round(_to_float(body.get("employer_match")), 2),
                            round(_to_float(body.get("employer_profit_share")), 2),
                            round(_to_float(body.get("fees")), 2),
                            round(_to_float(body.get("pay_period_salary")), 2),
                            str(body.get("notes") or "")[:240],
                            cid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m_kh = re.fullmatch(r"/api/401k/holdings/(\d+)", path)
                if m_kh:
                    hid = int(m_kh.group(1))
                    sh = _to_float(body.get("shares"))
                    pr = _to_float(body.get("price"))
                    bal = _to_float(body.get("balance"))
                    if bal <= 0 and sh > 0 and pr > 0:
                        bal = sh * pr
                    conn.execute(
                        """UPDATE four01k_holdings SET
                            ticker=?, name=?, asset_class=?, shares=?, price=?, balance=?,
                            expense_ratio=?, target_pct=?, notes=?, updated_at=datetime('now')
                           WHERE id=?""",
                        (
                            str(body.get("ticker") or "").strip().upper()[:24],
                            str(body.get("name") or "").strip()[:96],
                            str(body.get("asset_class") or "US Equity")[:40],
                            round(sh, 4),
                            round(pr, 4),
                            round(bal, 2),
                            round(_to_float(body.get("expense_ratio"), 0.05), 4),
                            round(_to_float(body.get("target_pct")), 2),
                            str(body.get("notes") or "")[:240],
                            hid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                if path == "/api/icon":
                    allowed = {
                        "accounts", "transactions", "reminders", "reminder_lists",
                        "school_courses", "school_semesters", "assignments",
                        "vehicles", "goals", "subscriptions", "categories",
                    }
                    tbl = str(body.get("table") or "").strip()
                    rid = _to_int(body.get("id"))
                    ic = str(body.get("icon") or "").strip()[:240]
                    if tbl not in allowed or not rid:
                        self._send_error("Invalid icon target.", 400)
                        return
                    conn.execute(f"UPDATE {tbl} SET icon = ? WHERE id = ?", (ic, rid))
                    conn.commit()
                    self._send_json({"ok": True, "table": tbl, "id": rid, "icon": ic})
                    return

                m_to = re.fullmatch(r"/api/time-off/(\d+)", path)
                if m_to:
                    tid = int(m_to.group(1))
                    row = conn.execute("SELECT * FROM work_time_off WHERE id = ?", (tid,)).fetchone()
                    if not row:
                        self._send_error("Time off record not found", 404)
                        return
                    cur_d = dict(row)
                    job_id = _to_int(body["job_id"]) if "job_id" in body else cur_d.get("job_id")
                    jrow = conn.execute("SELECT name, hourly_rate FROM jobs WHERE id = ?", (job_id,)).fetchone() if job_id else None
                    sd = str(body.get("start_date", cur_d["start_date"]))[:10]
                    ed = str(body.get("end_date", cur_d["end_date"]))[:10]
                    if ed < sd:
                        ed = sd
                    status = str(body.get("status", cur_d["status"])).lower()
                    if status not in ("pending", "approved", "declined", "cancelled"):
                        status = cur_d["status"]
                    conn.execute(
                        """UPDATE work_time_off SET
                            job_id=?, job_name=?, start_date=?, end_date=?, time_off_type=?,
                            status=?, paid_hours=?, hourly_rate=?, notes=?
                        WHERE id=?""",
                        (
                            job_id,
                            (body.get("job_name") if "job_name" in body else (jrow["name"] if jrow else "All Jobs")).strip(),
                            sd,
                            ed,
                            str(body.get("time_off_type", cur_d["time_off_type"])).strip(),
                            status,
                            _to_float(body["paid_hours"]) if "paid_hours" in body else _to_float(cur_d["paid_hours"]),
                            _to_float(body["hourly_rate"]) if "hourly_rate" in body else (_to_float(jrow["hourly_rate"]) if jrow else _to_float(cur_d["hourly_rate"])),
                            str(body.get("notes", cur_d["notes"] or "")).strip(),
                            tid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": tid, "status": status})
                    return

                m_hist_put = re.fullmatch(r"/api/accounts/history/(\d+)", path)
                if m_hist_put:
                    sid = int(m_hist_put.group(1))
                    old_s = conn.execute("SELECT * FROM balance_snapshots WHERE id = ?", (sid,)).fetchone()
                    if not old_s:
                        self._send_error("History entry not found", 404)
                        return
                    d_str = str(body.get("date") if "date" in body else old_s["date"]).strip()
                    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d_str):
                        self._send_error("Enter a valid date (YYYY-MM-DD).", 400)
                        return
                    bal_val = round(_to_float(body.get("balance"), old_s["balance"]), 2)
                    aid_s = int(old_s["account_id"])
                    if d_str != old_s["date"]:
                        clash = conn.execute(
                            "SELECT id FROM balance_snapshots WHERE account_id = ? AND date = ? AND id != ?",
                            (aid_s, d_str, sid),
                        ).fetchone()
                        if clash:
                            conn.execute("DELETE FROM balance_snapshots WHERE id = ?", (int(clash["id"]),))
                    conn.execute("UPDATE balance_snapshots SET date = ?, balance = ? WHERE id = ?", (d_str, bal_val, sid))
                    if body.get("sync_account_balance") in (True, 1, "1", "true", "on"):
                        latest = conn.execute(
                            "SELECT balance FROM balance_snapshots WHERE account_id = ? ORDER BY date DESC, id DESC LIMIT 1",
                            (aid_s,),
                        ).fetchone()
                        if latest:
                            conn.execute("UPDATE accounts SET balance = ? WHERE id = ?", (round(float(latest["balance"]), 2), aid_s))
                    conn.commit()
                    self._send_json({"ok": True, "id": sid, "date": d_str, "balance": bal_val})
                    return

                m = re.fullmatch(r"/api/accounts/(\d+)", path)
                if m:
                    aid = int(m.group(1))
                    old = conn.execute("SELECT * FROM accounts WHERE id = ?", (aid,)).fetchone()
                    if not old:
                        self._send_error("Account not found", 404)
                        return
                    old_d = dict(old)
                    bal = round(_to_float(body.get("balance"), old_d.get("balance", 0)), 2)
                    is_sync_linked = False
                    try:
                        p_ln = conn.execute("SELECT 1 FROM plaid_accounts WHERE local_account_id = ? LIMIT 1", (aid,)).fetchone()
                        t_ln = conn.execute("SELECT 1 FROM teller_accounts WHERE local_account_id = ? LIMIT 1", (aid,)).fetchone()
                        is_sync_linked = bool(p_ln or t_ln)
                    except Exception:
                        is_sync_linked = False
                    bal_changed = abs(bal - float(old_d.get("balance") or 0.0)) >= 0.005
                    if "balance_locked" in body:
                        bal_locked = 1 if body.get("balance_locked") in (True, 1, "1", "true", "on") else 0
                    elif bal_changed and is_sync_linked:
                        bal_locked = 1
                    else:
                        bal_locked = int(old_d.get("balance_locked") or 0)

                    def _keep_flt(key: str):
                        if key not in body:
                            return old_d.get(key)
                        return _to_float(body.get(key)) if body.get(key) not in (None, "") else None

                    def _keep_int(key: str):
                        if key not in body:
                            return old_d.get(key)
                        return _to_int(body.get(key)) if body.get(key) not in (None, "") else None

                    def _keep_txt(key: str):
                        if key not in body:
                            return old_d.get(key)
                        return (body.get(key) or "").strip()

                    if "loan_subsidy_type" in body:
                        sub_ty = str(body.get("loan_subsidy_type") or "").strip().lower()
                        if sub_ty not in ("", "subsidized", "unsubsidized"):
                            sub_ty = ""
                    else:
                        sub_ty = str(old_d.get("loan_subsidy_type") or "").strip().lower()
                    pmt_start = (str(body.get("payment_start_date") or "").strip() or None) if "payment_start_date" in body else old_d.get("payment_start_date")
                    if "is_deferred" in body:
                        is_def = 1 if body.get("is_deferred") in (True, 1, "1", "true", "on") else 0
                    elif "payment_start_date" in body:
                        is_def = 1 if (pmt_start and pmt_start > dt.date.today().isoformat()) else 0
                    else:
                        is_def = int(old_d.get("is_deferred") or 0)
                    as_of = str(body.get("balance_as_of_date") or "").strip() or None
                    if as_of and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", as_of):
                        as_of = None

                    conn.execute(
                        """UPDATE accounts SET
                            name=?, institution=?, type=?, balance=?, credit_limit=?, apr=?,
                            monthly_payment=?, due_day=?, original_amount=?, loan_subsidy_type=?,
                            payment_start_date=?, is_deferred=?, installments_total=?,
                            installments_paid=?, next_due_date=?, target_amount=?, mask=?, payment_match_code=?, notes=?,
                            balance_locked=?
                        WHERE id=?""",
                        (
                            (body.get("name") if "name" in body else old_d.get("name") or "").strip(),
                            _keep_txt("institution"),
                            (body.get("type") if "type" in body else old_d.get("type")) or "checking",
                            bal,
                            _keep_flt("credit_limit"),
                            _keep_flt("apr"),
                            _keep_flt("monthly_payment"),
                            _keep_int("due_day"),
                            _keep_flt("original_amount"),
                            sub_ty,
                            pmt_start,
                            is_def,
                            _keep_int("installments_total"),
                            _keep_int("installments_paid"),
                            (body.get("next_due_date") or None) if "next_due_date" in body else old_d.get("next_due_date"),
                            _keep_flt("target_amount"),
                            _keep_txt("mask"),
                            _keep_txt("payment_match_code")[:160],
                            _keep_txt("notes"),
                            bal_locked,
                            aid,
                        ),
                    )
                    snapshot_account_balance(conn, aid, bal, as_of)
                    if "due_override" in body and str(old_d.get("type") or "").lower() != "pay_in_4":
                        from .subscriptions import apply_due_override
                        apply_due_override(conn, f"acc:{aid}", body.get("due_override"))
                    conn.commit()
                    auto_pmts = 0
                    auto_bills = 0
                    auto_rems = 0
                    try:
                        from .subscriptions import reconcile_early_payments
                        tr = match_transfers(conn)
                        lr = match_loan_payments(conn, require_enabled=True)
                        er = reconcile_early_payments(conn)
                        auto_pmts = int(tr.get("upgraded_payments") or 0) + int(lr.get("matched_payments") or 0)
                        auto_bills = int(er.get("matched_count") or 0)
                        auto_rems = int(er.get("reminders_cleared") or 0)
                    except Exception:
                        pass
                    self._send_json({
                        "ok": True,
                        "balance_locked": bool(bal_locked),
                        "auto_locked": bool(bal_changed and is_sync_linked and "balance_locked" not in body),
                        "auto_matched_payments": auto_pmts,
                        "auto_matched_bills": auto_bills,
                        "auto_cleared_reminders": auto_rems,
                    })
                    return

                m = re.fullmatch(r"/api/accounts/(\d+)/due-override", path)
                if m:
                    aid = int(m.group(1))
                    if not conn.execute("SELECT 1 FROM accounts WHERE id = ?", (aid,)).fetchone():
                        self._send_error("Account not found", 404)
                        return
                    from .subscriptions import apply_due_override
                    res = apply_due_override(conn, f"acc:{aid}", body.get("date"))
                    conn.commit()
                    self._send_json({"ok": True, **res})
                    return

                m = re.fullmatch(r"/api/accounts/(\d+)/mark-paid", path)
                if m:
                    # "This is already paid" bypass: records NO transaction and changes no balance (see subscriptions.mark_account_paid)
                    from .subscriptions import mark_account_paid
                    res = mark_account_paid(conn, int(m.group(1)))
                    if not res.get("ok"):
                        self._send_error(res.get("error") or "Could not mark this paid.", 400)
                        return
                    conn.commit()
                    self._send_json(res)
                    return

                m = re.fullmatch(r"/api/accounts/(\d+)/make-payment", path)
                if m:
                    aid = int(m.group(1))
                    row = conn.execute("SELECT * FROM accounts WHERE id = ?", (aid,)).fetchone()
                    if not row:
                        self._send_error("Account not found", 404)
                        return
                    amt = round(abs(_to_float(body.get("amount"))), 2)
                    if amt <= 0:
                        self._send_error("Payment amount must be greater than 0")
                        return
                    pay_date = body.get("date") or dt.date.today().isoformat()
                    from_acc = _to_int(body.get("from_account_id"))
                    old_bal = _to_float(row["balance"])
                    new_bal = round(max(0.0, old_bal - amt), 2)
                    acc_type = row["type"]

                    if acc_type == "pay_in_4" and body.get("mark_installment", True):
                        tot = int(row["installments_total"] or 4)
                        paid = min(tot, int(row["installments_paid"] or 0) + 1)
                        nxt = None
                        if new_bal > 0.01 and row["next_due_date"]:
                            try:
                                nxt = (dt.date.fromisoformat(row["next_due_date"]) + dt.timedelta(days=14)).isoformat()
                            except Exception:
                                nxt = None
                        conn.execute(
                            "UPDATE accounts SET balance=?, installments_paid=?, next_due_date=? WHERE id=?",
                            (new_bal, paid, nxt, aid),
                        )
                    else:
                        conn.execute("UPDATE accounts SET balance=? WHERE id=?", (new_bal, aid))

                    snapshot_account_balance(conn, aid, new_bal, pay_date)
                    if from_acc:
                        _adjust_account_balance(conn, from_acc, "payment", amt, +1)

                    cat_map = {
                        "credit_card": "Credit Card Payment",
                        "car_loan": "Car Payment",
                        "student_loan": "Student Loan",
                        "pay_in_4": "Pay in 4 Installment",
                        "loan": "Loan Payment",
                    }
                    tx_cat = cat_map.get(acc_type, "Loan Payment")
                    notes = (body.get("notes") or f"Payment to {row['name']}").strip()
                    conn.execute(
                        """INSERT INTO transactions (
                            date, account_id, to_account_id, description, merchant, category,
                            type, amount, source, notes, is_demo
                        ) VALUES (?, ?, ?, ?, ?, ?, 'payment', ?, 'manual', ?, 0)""",
                        (
                            pay_date,
                            from_acc or aid,
                            aid,
                            f"Payment — {row['name']}",
                            row["institution"] or row["name"],
                            tx_cat,
                            amt,
                            notes,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "new_balance": new_bal, "amount_paid": amt})
                    return

                m = re.fullmatch(r"/api/jobs/(\d+)", path)
                if m:
                    jid = int(m.group(1))
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Job name is required")
                        return
                    conn.execute(
                        """UPDATE jobs SET
                            name=?, role=?, pay_type=?, hourly_rate=?, salary_annual=?, overtime_multiplier=?,
                            pay_frequency=?, default_hours=?, deposit_account_id=?, color=?, is_active=?, notes=?
                        WHERE id=?""",
                        (
                            name,
                            (body.get("role") or "").strip(),
                            body.get("pay_type") or "hourly",
                            _to_float(body.get("hourly_rate")),
                            _to_float(body.get("salary_annual")),
                            _to_float(body.get("overtime_multiplier"), 1.5),
                            body.get("pay_frequency") or "biweekly",
                            _to_float(body.get("default_hours"), 60.0),
                            _to_int(body.get("deposit_account_id")),
                            body.get("color") or "#3b82f6",
                            0 if body.get("is_active") is False else 1,
                            (body.get("notes") or "").strip(),
                            jid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m_bl_put = re.fullmatch(r"/api/budget-plan/lines/(\d+)", path)
                if m_bl_put:
                    try:
                        row = upsert_budget_line(conn, body, line_id=int(m_bl_put.group(1)))
                        self._send_json({"ok": True, "line": row})
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                    return

                m_rule_put = re.fullmatch(r"/api/rules/(\d+)", path)
                if m_rule_put:
                    try:
                        row = upsert_category_rule(conn, body, rule_id=int(m_rule_put.group(1)))
                        self._send_json({"ok": True, "rule": row})
                    except ValueError as exc:
                        self._send_error(str(exc), 400)
                    return

                m = re.fullmatch(r"/api/goals/(\d+)", path)
                if m:
                    gid = int(m.group(1))
                    conn.execute(
                        """UPDATE goals SET
                            name=?, category=?, target_amount=?, current_amount=?, target_date=?,
                            linked_account_id=?, icon=?, color=?, notes=?
                        WHERE id=?""",
                        (
                            (body.get("name") or "").strip(),
                            body.get("category") or "item",
                            round(max(0.0, _to_float(body.get("target_amount"))), 2),
                            round(max(0.0, _to_float(body.get("current_amount"))), 2),
                            body.get("target_date") or None,
                            _to_int(body.get("linked_account_id")),
                            (body.get("icon") or "🎯").strip(),
                            body.get("color") or "#00c805",
                            (body.get("notes") or "").strip(),
                            gid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m = re.fullmatch(r"/api/credit/(\d+)", path)
                if m:
                    cid = int(m.group(1))
                    score = _to_int(body.get("score"))
                    if score is None or not (300 <= score <= 850):
                        self._send_error("Credit score must be between 300 and 850")
                        return
                    conn.execute(
                        """UPDATE credit_scores SET
                            date=?, bureau=?, score=?, model=?, source=?, utilization_pct=?,
                            total_balance=?, total_limit=?, hard_inquiries=?, open_accounts=?,
                            oldest_age_months=?, payment_history_pct=?, derogatory_marks=?, notes=?
                        WHERE id=?""",
                        (
                            (body.get("date") or dt.date.today().isoformat())[:10],
                            (body.get("bureau") or "experian").lower(),
                            score,
                            (body.get("model") or "FICO 8").strip(),
                            (body.get("source") or "").strip(),
                            _to_float(body.get("utilization_pct")) if body.get("utilization_pct") not in (None, "") else None,
                            _to_float(body.get("total_balance")) if body.get("total_balance") not in (None, "") else None,
                            _to_float(body.get("total_limit")) if body.get("total_limit") not in (None, "") else None,
                            _to_int(body.get("hard_inquiries")),
                            _to_int(body.get("open_accounts")),
                            _to_int(body.get("oldest_age_months")),
                            _to_float(body.get("payment_history_pct")) if body.get("payment_history_pct") not in (None, "") else None,
                            _to_int(body.get("derogatory_marks")),
                            (body.get("notes") or "").strip(),
                            cid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m = re.fullmatch(r"/api/subscriptions/(\d+)", path)
                if m:
                    sid = int(m.group(1))
                    old_sub = conn.execute("SELECT due_day, due_date_confirmed, next_due_date FROM subscriptions WHERE id = ?", (sid,)).fetchone()
                    next_due_s = (body.get("next_due_date") or (old_sub["next_due_date"] if old_sub else None) or dt.date.today().isoformat())[:10]
                    raw_dd = body.get("due_day") if "due_day" in body else (old_sub["due_day"] if old_sub else None)
                    due_day_val = _to_int(raw_dd) if raw_dd not in (None, "") else None
                    if due_day_val is not None and not (1 <= due_day_val <= 31):
                        due_day_val = None
                    freq_val = body.get("frequency") or "monthly"
                    if due_day_val is None and freq_val in ("monthly", "quarterly", "semiannual", "annual") and body.get("due_date_confirmed") in (True, 1, "1", "true", "on"):
                        try:
                            due_day_val = dt.date.fromisoformat(next_due_s).day
                        except Exception:
                            pass
                    due_conf = 1 if ("due_day" in body or "next_due_date" in body or body.get("due_date_confirmed") in (True, 1, "1", "true", "on") or due_day_val is not None) else (int(old_sub["due_date_confirmed"]) if old_sub else 0)
                    conn.execute(
                        """UPDATE subscriptions SET
                            name=?, vendor=?, category=?, sub_type=?, amount=?, is_variable=?, split_count=?,
                            charge_mode=?, frequency=?, custom_days=?, next_due_date=?, due_day=?, due_date_confirmed=?, trial_end_date=?,
                            intro_amount=?, reminder_days=?, account_id=?, tx_type=?, auto_deduct=?,
                            status=?, cancel_url=?, color_hex=?, notes=?
                        WHERE id=?""",
                        (
                            (body.get("name") or "").strip(),
                            (body.get("vendor") or "").strip(),
                            (body.get("category") or "Phone & Subscriptions").strip(),
                            body.get("sub_type") or "subscription",
                            round(_to_float(body.get("amount"), 0.0), 2),
                            1 if body.get("is_variable") in (True, 1, "1", "true", "on") else 0,
                            max(1, _to_int(body.get("split_count"), 1) or 1),
                            body.get("charge_mode") or "full",
                            freq_val,
                            max(1, _to_int(body.get("custom_days"), 30) or 30),
                            next_due_s,
                            due_day_val,
                            due_conf,
                            (body.get("trial_end_date") or "").strip() or None,
                            _to_float(body.get("intro_amount")) if body.get("intro_amount") not in (None, "") else None,
                            max(0, _to_int(body.get("reminder_days"), 3) or 3),
                            _to_int(body.get("account_id")),
                            body.get("tx_type") or "expense",
                            1 if body.get("auto_deduct", True) in (True, 1, "1", "true", "on") else 0,
                            body.get("status") or "active",
                            (body.get("cancel_url") or "").strip(),
                            body.get("color_hex") or "#ec4899",
                            (body.get("notes") or "").strip(),
                            sid,
                        ),
                    )
                    try:  # due date moved earlier by hand: the old matched payment must not re-skip this cycle
                        _old_nd = str(old_sub["next_due_date"] or "")[:10] if old_sub else ""
                        if _old_nd and next_due_s < _old_nd:
                            from .subscriptions import apply_due_override
                            apply_due_override(conn, f"sub:{sid}", next_due_s)
                            conn.execute(
                                "UPDATE subscriptions SET early_paid_for_due = NULL, early_paid_date = NULL WHERE id = ? AND COALESCE(early_paid_for_due, '') >= ?",
                                (sid, next_due_s),
                            )
                        elif _old_nd and next_due_s != _old_nd:
                            from .subscriptions import apply_due_override
                            apply_due_override(conn, f"sub:{sid}", None)
                    except Exception:
                        pass
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m = re.fullmatch(r"/api/running/shoes/(\d+)", path)
                if m:
                    sid = int(m.group(1))
                    if "photo_data" in body:
                        raw_photo = str(body.get("photo_data") or "").strip()
                        if raw_photo and (not raw_photo.startswith("data:image/") or len(raw_photo) > 450_000):
                            self._send_error("Photo must be a compressed image under ~330 KB.", 400)
                            return
                        conn.execute(
                            """UPDATE running_shoes SET
                                name=?, brand=?, color_hex=?, initial_miles=?, max_miles=?, status=?, notes=?, photo_data=?
                            WHERE id=?""",
                            (
                                (body.get("name") or "").strip(),
                                (body.get("brand") or "").strip(),
                                body.get("color_hex") or "#ff5000",
                                _to_float(body.get("initial_miles"), 0.0),
                                max(1.0, _to_float(body.get("max_miles"), 400.0)),
                                body.get("status") or "active",
                                (body.get("notes") or "").strip(),
                                raw_photo,
                                sid,
                            ),
                        )
                    else:
                        conn.execute(
                            """UPDATE running_shoes SET
                                name=?, brand=?, color_hex=?, initial_miles=?, max_miles=?, status=?, notes=?
                            WHERE id=?""",
                            (
                                (body.get("name") or "").strip(),
                                (body.get("brand") or "").strip(),
                                body.get("color_hex") or "#ff5000",
                                _to_float(body.get("initial_miles"), 0.0),
                                max(1.0, _to_float(body.get("max_miles"), 400.0)),
                                body.get("status") or "active",
                                (body.get("notes") or "").strip(),
                                sid,
                            ),
                        )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m = re.fullmatch(r"/api/running/runs/(\d+)", path)
                if m:
                    rid = int(m.group(1))
                    dist = _to_float(body.get("distance_mi"), 0.0)
                    dur = _to_int(body.get("duration_sec"), 0) or 0
                    if dist <= 0 or dur <= 0:
                        self._send_error("Distance and duration must both be greater than 0")
                        return
                    elap = _to_int(body.get("elapsed_sec"))
                    if elap is not None and elap < dur:
                        elap = dur
                    pace = round(dur / dist, 1)
                    teammates_json = json.dumps(body.get("teammates")) if isinstance(body.get("teammates"), list) else (body.get("teammates_json") or "[]")
                    conn.execute(
                        """UPDATE runs SET
                            date=?, start_time=?, title=?, run_type=?, distance_mi=?, duration_sec=?, elapsed_sec=?,
                            pace_sec_per_mi=?, elevation_gain_ft=?, avg_hr=?, max_hr=?, avg_cadence=?, calories=?,
                            shoe_id=?, effort_rpe=?, weather=?, surface=?, location=?, teammates_json=?, notes=?
                        WHERE id=?""",
                        (
                            (body.get("date") or dt.date.today().isoformat())[:10],
                            (body.get("start_time") or "").strip(),
                            (body.get("title") or "").strip(),
                            body.get("run_type") or "easy",
                            round(dist, 2),
                            dur,
                            elap,
                            pace,
                            round(_to_float(body.get("elevation_gain_ft"), 0.0), 0),
                            _to_int(body.get("avg_hr")),
                            _to_int(body.get("max_hr")),
                            _to_int(body.get("avg_cadence")),
                            _to_int(body.get("calories")),
                            _to_int(body.get("shoe_id")),
                            _to_int(body.get("effort_rpe")),
                            (body.get("weather") or "").strip(),
                            body.get("surface") or "road",
                            (body.get("location") or "").strip(),
                            teammates_json,
                            (body.get("notes") or "").strip(),
                            rid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m = re.fullmatch(r"/api/people/(\d+)", path)
                if m:
                    pid = int(m.group(1))
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Person name is required")
                        return
                    sports = body.get("sports")
                    if not isinstance(sports, list):
                        sports = ["disc_golf", "running"]
                    sports = [str(s).strip().lower() for s in sports if str(s).strip()] or ["disc_golf", "running"]
                    is_me = 1 if body.get("is_me") in (True, 1, "1", "true", "on") else 0
                    conn.execute(
                        """UPDATE saved_people SET name=?, nickname=?, sports_json=?, is_me=?, color_hex=?, default_notes=? WHERE id=?""",
                        (name, (body.get("nickname") or "").strip(), json.dumps(sports), is_me, (body.get("color_hex") or "#3b82f6").strip(), (body.get("default_notes") or "").strip(), pid),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m = re.fullmatch(r"/api/disc-golf/courses/(\d+)", path)
                if m:
                    from .db import ensure_disc_golf_courses_schema as _ensure_dgc
                    _ensure_dgc(conn)
                    cid = int(m.group(1))
                    name = (body.get("name") or "").strip()
                    if not name:
                        self._send_error("Course name is required")
                        return
                    hc = max(1, min(36, _to_int(body.get("holes_count"), 18) or 18))
                    hp_str = str(body.get("hole_pars") or "").strip()
                    hp_list = [max(1, min(10, _to_int(x, 3) or 3)) for x in hp_str.split(",") if x.strip()][:hc] if hp_str else []
                    cpar = sum(hp_list) if len(hp_list) == hc else (_to_int(body.get("course_par"), hc * 3) or hc * 3)
                    ex_r = conn.execute("SELECT * FROM disc_golf_courses WHERE id=?", (cid,)).fetchone()
                    ex_d = dict(ex_r) if ex_r else {}
                    hn_raw = body.get("hole_notes_json") if "hole_notes_json" in body else ex_d.get("hole_notes_json", "{}")
                    hn_str = json.dumps(hn_raw) if isinstance(hn_raw, dict) else (str(hn_raw).strip() if hn_raw else "{}")
                    hpins_raw = body.get("hole_pins_json") if "hole_pins_json" in body else ex_d.get("hole_pins_json", "{}")
                    hpins_str = json.dumps(hpins_raw) if isinstance(hpins_raw, dict) else (str(hpins_raw).strip() if hpins_raw else "{}")
                    conn.execute(
                        """UPDATE disc_golf_courses SET
                            name=?, layout=?, pin_config=?, holes_count=?, course_par=?, hole_pars=?,
                            hole_distances=?, hole_labels=?, hole_notes_json=?, hole_pins_json=?, distance_unit=?,
                            location=?, notes=?
                           WHERE id=?""",
                        (
                            name,
                            (body.get("layout") if "layout" in body else ex_d.get("layout") or "Main 18").strip(),
                            (body.get("pin_config") if "pin_config" in body else ex_d.get("pin_config") or "").strip(),
                            hc,
                            cpar,
                            hp_str if "hole_pars" in body else (ex_d.get("hole_pars") or ""),
                            str(body.get("hole_distances") if "hole_distances" in body else ex_d.get("hole_distances") or "").strip(),
                            str(body.get("hole_labels") if "hole_labels" in body else ex_d.get("hole_labels") or "").strip(),
                            hn_str,
                            hpins_str,
                            "m" if str(body.get("distance_unit") if "distance_unit" in body else ex_d.get("distance_unit") or "ft").lower() == "m" else "ft",
                            (body.get("location") if "location" in body else ex_d.get("location") or "").strip(),
                            (body.get("notes") if "notes" in body else ex_d.get("notes") or "").strip(),
                            cid,
                        ),
                    )
                    backfilled_shots = _backfill_rounds_tee_distances(conn, name, hpins_str)
                    conn.commit()
                    self._send_json({"ok": True, "backfilled_shots": backfilled_shots})
                    return

                m = re.fullmatch(r"/api/categories/(\d+)", path)
                if m:
                    cid = int(m.group(1))
                    old = conn.execute("SELECT name FROM categories WHERE id=?", (cid,)).fetchone()
                    new_name = (body.get("name") or "").strip()
                    if not old or not new_name:
                        self._send_error("Category not found or name empty", 400)
                        return
                    conn.execute(
                        """UPDATE categories SET name=?, icon=?, color_hex=?, cat_group=?, is_fixed=?, weekly_budget=?, notes=?
                        WHERE id=?""",
                        (
                            new_name,
                            (body.get("icon") or "🏷").strip()[:8],
                            body.get("color_hex") or "#3b82f6",
                            (body.get("cat_group") or "spending").lower(),
                            1 if body.get("is_fixed") in (True, 1, "1", "true", "on") else 0,
                            _to_float(body.get("weekly_budget")) if body.get("weekly_budget") not in (None, "") else None,
                            (body.get("notes") or "").strip(),
                            cid,
                        ),
                    )
                    if old["name"] != new_name:
                        conn.execute("UPDATE transactions SET category=? WHERE category=?", (new_name, old["name"]))
                        conn.execute("UPDATE category_rules SET category=? WHERE category=?", (new_name, old["name"]))
                        conn.execute("UPDATE subscriptions SET category=? WHERE category=?", (new_name, old["name"]))
                        conn.execute("UPDATE budgets SET category=? WHERE category=?", (new_name, old["name"]))
                        conn.execute("UPDATE budget_lines SET category=? WHERE category=?", (new_name, old["name"]))
                    if body.get("weekly_budget") not in (None, "") and _to_float(body.get("weekly_budget")) > 0:
                        conn.execute(
                            "INSERT INTO budgets (category, weekly_limit) VALUES (?, ?) ON CONFLICT(category) DO UPDATE SET weekly_limit=excluded.weekly_limit",
                            (new_name, round(_to_float(body.get("weekly_budget")), 2)),
                        )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m = re.fullmatch(r"/api/disc-golf/rounds/(\d+)", path)
                if m:
                    rid = int(m.group(1))
                    course = (body.get("course_name") or "").strip()
                    if not course:
                        self._send_error("Course name is required")
                        return
                    players = body.get("scores") or []
                    if not players:
                        self._send_error("Add at least one player score")
                        return
                    holes_cnt = max(1, _to_int(body.get("holes_count"), 18) or 18)
                    raw_pars = body.get("hole_pars") or ""
                    if isinstance(raw_pars, list):
                        par_list = [max(1, _to_int(x, 3) or 3) for x in raw_pars[:holes_cnt]]
                        hole_pars_str = ",".join(str(x) for x in par_list)
                    else:
                        hole_pars_str = str(raw_pars).strip()
                        par_list = [max(1, _to_int(x, 3) or 3) for x in hole_pars_str.split(",") if x.strip()][:holes_cnt] if hole_pars_str else []
                    course_par = sum(par_list) if par_list else (_to_int(body.get("course_par"), holes_cnt * 3) or holes_cnt * 3)
                    rd_fmt = str(body.get("round_format") or "singles").strip() or "singles"
                    is_scr = 1 if (body.get("is_scramble") or rd_fmt != "singles") else 0
                    ts_raw = body.get("team_stats_json")
                    ts_str = json.dumps(ts_raw) if isinstance(ts_raw, dict) else (str(ts_raw).strip() if ts_raw is not None else None)
                    from .udisc import detect_team_members
                    if ts_str is not None:
                        conn.execute(
                            """UPDATE disc_golf_rounds SET
                                date=?, course_name=?, layout=?, holes_count=?, course_par=?, hole_pars=?,
                                round_format=?, is_scramble=?, team_stats_json=?, weather=?, wind=?, notes=?
                            WHERE id=?""",
                            (
                                body.get("date") or dt.date.today().isoformat(),
                                course,
                                (body.get("layout") or "Main 18").strip(),
                                holes_cnt,
                                course_par,
                                hole_pars_str,
                                rd_fmt,
                                is_scr,
                                ts_str,
                                (body.get("weather") or "").strip(),
                                (body.get("wind") or "").strip(),
                                (body.get("notes") or "").strip(),
                                rid,
                            ),
                        )
                    else:
                        conn.execute(
                            """UPDATE disc_golf_rounds SET
                                date=?, course_name=?, layout=?, holes_count=?, course_par=?, hole_pars=?,
                                round_format=?, is_scramble=?, weather=?, wind=?, notes=?
                            WHERE id=?""",
                            (
                                body.get("date") or dt.date.today().isoformat(),
                                course,
                                (body.get("layout") or "Main 18").strip(),
                                holes_cnt,
                                course_par,
                                hole_pars_str,
                                rd_fmt,
                                is_scr,
                                (body.get("weather") or "").strip(),
                                (body.get("wind") or "").strip(),
                                (body.get("notes") or "").strip(),
                                rid,
                            ),
                        )
                    conn.execute("DELETE FROM disc_golf_scores WHERE round_id=?", (rid,))
                    for sc in players:
                        pname = (sc.get("player_name") or "").strip()
                        if not pname:
                            continue
                        raw_hs = sc.get("hole_scores") or ""
                        if isinstance(raw_hs, list):
                            hs_list = [_to_int(x) for x in raw_hs if _to_int(x) and _to_int(x) > 0]
                            hs_str = ",".join(str(x) for x in hs_list)
                        else:
                            hs_str = str(raw_hs).strip()
                            hs_list = [_to_int(x) for x in hs_str.split(",") if x.strip() and _to_int(x) and _to_int(x) > 0] if hs_str else []
                        if hs_list:
                            total_sc = sum(hs_list)
                            aces = sum(1 for x in hs_list if x == 1)
                            birdies = sum(1 for i, x in enumerate(hs_list) if x > 1 and x < (par_list[i] if i < len(par_list) else 3))
                            pars = sum(1 for i, x in enumerate(hs_list) if x == (par_list[i] if i < len(par_list) else 3))
                            bogeys = sum(1 for i, x in enumerate(hs_list) if x > (par_list[i] if i < len(par_list) else 3))
                        else:
                            total_sc = _to_int(sc.get("total_score"), course_par) or course_par
                            aces = _to_int(sc.get("aces"), 0) or 0
                            birdies = _to_int(sc.get("birdies"), 0) or 0
                            pars = _to_int(sc.get("pars"), 0) or 0
                            bogeys = _to_int(sc.get("bogeys"), 0) or 0
                        tm_in = sc.get("team_members")
                        if isinstance(tm_in, list) and tm_in:
                            members = [str(x).strip() for x in tm_in if str(x).strip()]
                            is_cali_sc = 1 if sc.get("is_cali") else 0
                        else:
                            members, det_cali = detect_team_members(pname)
                            is_cali_sc = 1 if (sc.get("is_cali") or det_cali) else 0
                        is_team_sc = 1 if (sc.get("is_team") or len(members) >= 2) else 0
                        conn.execute(
                            """INSERT INTO disc_golf_scores (
                                round_id, player_name, is_me, total_score, hole_scores, aces, birdies, pars, bogeys, ob_strokes,
                                team_members_json, is_team, is_cali, notes, is_demo
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                            (
                                rid,
                                pname,
                                1 if sc.get("is_me") else 0,
                                total_sc,
                                hs_str,
                                aces,
                                birdies,
                                pars,
                                bogeys,
                                _to_int(sc.get("ob_strokes"), 0) or 0,
                                json.dumps(members),
                                is_team_sc,
                                is_cali_sc,
                                (sc.get("notes") or "").strip(),
                            ),
                        )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                if path == "/api/vault/settings":
                    if not conn.execute("SELECT id FROM vault_config WHERE id=1").fetchone():
                        self._send_error("Vault is not initialized.", 404)
                        return
                    lock_mins = max(0, min(240, _to_int(body.get("auto_lock_mins"), 15) or 0))
                    hint = (body.get("hint") or "").strip()[:160]
                    conn.execute(
                        "UPDATE vault_config SET auto_lock_mins=?, hint=?, updated_at=datetime('now') WHERE id=1",
                        (lock_mins, hint),
                    )
                    conn.commit()
                    cfg = dict(conn.execute("SELECT * FROM vault_config WHERE id=1").fetchone())
                    self._send_json({"ok": True, "config": cfg})
                    return

                m_vi = re.fullmatch(r"/api/vault/items/(\d+)", path)
                if m_vi:
                    item_id = int(m_vi.group(1))
                    row = conn.execute("SELECT * FROM vault_items WHERE id=?", (item_id,)).fetchone()
                    if not row:
                        self._send_error("Vault item not found", 404)
                        return
                    iv = (body.get("iv") or "").strip()
                    ct = (body.get("ciphertext") or "").strip()
                    item_kind = (body.get("item_kind") or row["item_kind"]).strip().lower()
                    if not iv or not ct:
                        self._send_error("Encrypted payload required", 400)
                        return
                    has_file = int(row["has_file"])
                    f_size_enc = int(row["file_size_enc"])
                    if body.get("remove_file"):
                        conn.execute("DELETE FROM vault_files WHERE item_id=?", (item_id,))
                        has_file = 0
                        f_size_enc = 0
                    f_obj = body.get("file") if isinstance(body.get("file"), dict) else None
                    if f_obj and f_obj.get("iv") and f_obj.get("data_ct"):
                        f_size_enc = len(f_obj["data_ct"])
                        if f_size_enc > 28 * 1024 * 1024:
                            self._send_error("Encrypted attachment exceeds 20 MB limit.", 413)
                            return
                        conn.execute("DELETE FROM vault_files WHERE item_id=?", (item_id,))
                        conn.execute(
                            "INSERT INTO vault_files (item_id, iv, data_ct, size_bytes) VALUES (?, ?, ?, ?)",
                            (item_id, str(f_obj["iv"]), str(f_obj["data_ct"]), max(0, _to_int(f_obj.get("size_bytes"), 0) or 0)),
                        )
                        has_file = 1
                    conn.execute(
                        """UPDATE vault_items SET item_kind=?, iv=?, ciphertext=?, has_file=?, file_size_enc=?, updated_at=datetime('now')
                           WHERE id=?""",
                        (item_kind, iv, ct, has_file, f_size_enc, item_id),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m_rl = re.fullmatch(r"/api/reminder-lists/(\d+)", path)
                if m_rl:
                    lid = int(m_rl.group(1))
                    row = conn.execute("SELECT * FROM reminder_lists WHERE id=?", (lid,)).fetchone()
                    if not row:
                        self._send_error("List not found", 404)
                        return
                    conn.execute(
                        "UPDATE reminder_lists SET name=?, icon=?, color_hex=? WHERE id=?",
                        (
                            (body.get("name") or row["name"]).strip()[:60],
                            (body.get("icon") or row["icon"])[:16],
                            (body.get("color_hex") or row["color_hex"])[:16],
                            lid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m_rt = re.fullmatch(r"/api/reminders/(\d+)/toggle", path)
                if m_rt:
                    rid = int(m_rt.group(1))
                    row = conn.execute("SELECT * FROM reminders WHERE id=?", (rid,)).fetchone()
                    if not row:
                        self._send_error("Reminder not found", 404)
                        return
                    r = dict(row)
                    new_done = 0 if r["is_completed"] else 1
                    comp_at = dt.datetime.now().isoformat(timespec="seconds") if new_done else ""
                    conn.execute(
                        "UPDATE reminders SET is_completed=?, completed_at=?, updated_at=datetime('now') WHERE id=?",
                        (new_done, comp_at, rid),
                    )
                    spawned_id = None
                    if new_done and (r.get("repeat_rule") or "").strip():
                        from .analytics import _next_repeat_date
                        nxt_due = _next_repeat_date(r.get("due_date") or dt.date.today().isoformat(), r["repeat_rule"])
                        _guard = 0
                        while nxt_due and nxt_due < dt.date.today().isoformat() and _guard < 400:
                            nxt_due = _next_repeat_date(nxt_due, r["repeat_rule"])  # skip occurrences already in the past
                            _guard += 1
                        if nxt_due:
                            try:
                                subs = json.loads(r.get("subtasks_json") or "[]")
                                if isinstance(subs, list):
                                    subs = [{**s, "done": False} for s in subs if isinstance(s, dict)]
                            except Exception:
                                subs = []
                            cur = conn.execute(
                                """INSERT INTO reminders (
                                    list_id, title, notes, due_date, due_time, priority, is_flagged,
                                    repeat_rule, tags, subtasks_json, url, location, est_minutes, alert_offset, is_demo
                                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                                (
                                    r["list_id"], r["title"], r["notes"], nxt_due, r["due_time"],
                                    r["priority"], r["is_flagged"], r["repeat_rule"], r["tags"],
                                    json.dumps(subs), r["url"], r["location"], r["est_minutes"],
                                    r.get("alert_offset") or "",
                                ),
                            )
                            spawned_id = cur.lastrowid
                    conn.commit()
                    self._send_json({"ok": True, "is_completed": new_done, "spawned_id": spawned_id})
                    return

                m_rem = re.fullmatch(r"/api/reminders/(\d+)", path)
                if m_rem:
                    rid = int(m_rem.group(1))
                    row = conn.execute("SELECT * FROM reminders WHERE id=?", (rid,)).fetchone()
                    if not row:
                        self._send_error("Reminder not found", 404)
                        return
                    cur_r = dict(row)
                    subtasks_json = cur_r.get("subtasks_json") or "[]"
                    if "subtasks" in body and isinstance(body["subtasks"], list):
                        subtasks_json = json.dumps(body["subtasks"])
                    conn.execute(
                        """UPDATE reminders SET
                            list_id=?, title=?, notes=?, due_date=?, due_time=?, priority=?,
                            is_flagged=?, repeat_rule=?, tags=?, subtasks_json=?, url=?,
                            location=?, est_minutes=?, snoozed_until=?, alert_offset=?, updated_at=datetime('now')
                           WHERE id=?""",
                        (
                            _to_int(body["list_id"]) if "list_id" in body else cur_r["list_id"],
                            (body.get("title") if "title" in body else cur_r["title"]).strip()[:200],
                            (body.get("notes") if "notes" in body else cur_r["notes"]) or "",
                            (body.get("due_date") if "due_date" in body else cur_r["due_date"]) or "",
                            (body.get("due_time") if "due_time" in body else cur_r["due_time"]) or "",
                            max(0, min(4, _to_int(body["priority"], cur_r["priority"]) or 0)) if "priority" in body else cur_r["priority"],
                            (1 if body["is_flagged"] in (True, 1, "1", "true", "on") else 0) if "is_flagged" in body else cur_r["is_flagged"],
                            ((body.get("repeat_rule") if "repeat_rule" in body else cur_r["repeat_rule"]) or "").strip().lower(),
                            (body.get("tags") if "tags" in body else cur_r["tags"]) or "",
                            subtasks_json,
                            (body.get("url") if "url" in body else cur_r["url"]) or "",
                            (body.get("location") if "location" in body else cur_r["location"]) or "",
                            _to_int(body["est_minutes"]) if "est_minutes" in body else cur_r["est_minutes"],
                            (body.get("snoozed_until") if "snoozed_until" in body else cur_r["snoozed_until"]) or "",
                            _clean_alert_offset(body["alert_offset"]) if "alert_offset" in body else (cur_r.get("alert_offset") or ""),
                            rid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m_mplan = re.fullmatch(r"/api/medication-plans/(\d+)", path)
                if m_mplan:
                    pid = int(m_mplan.group(1))
                    row = conn.execute("SELECT * FROM medication_plans WHERE id = ?", (pid,)).fetchone()
                    if not row:
                        self._send_error("Medication plan not found", 404)
                        return
                    cp = dict(row)
                    if isinstance(body.get("steps"), list):
                        clean_steps = []
                        for i, st in enumerate(body["steps"]):
                            if not isinstance(st, dict):
                                continue
                            dur = max(1, int(st.get("duration_days") or 1))
                            times_v = st.get("times")
                            if isinstance(times_v, str):
                                t_list = [x.strip() for x in times_v.split(",") if x.strip()]
                            elif isinstance(times_v, list):
                                t_list = [str(x).strip() for x in times_v if str(x).strip()]
                            else:
                                t_list = []
                            clean_steps.append({
                                "label": str(st.get("label") or f"Step {i + 1}").strip()[:80],
                                "duration_days": min(3650, dur),
                                "dosage": str(st.get("dosage") or "").strip()[:80],
                                "pills_per_dose": max(0.0, _to_float(st.get("pills_per_dose")) if st.get("pills_per_dose") not in (None, "") else 1.0),
                                "times": t_list,
                                "with_food": bool(st.get("with_food")),
                                "instructions": str(st.get("instructions") or "").strip()[:300],
                            })
                        s_json = json.dumps(clean_steps)
                    else:
                        s_json = cp["steps_json"]
                    med_id_v = cp["med_id"]
                    if "med_id" in body:
                        med_id_v = _to_int(body.get("med_id")) if body.get("med_id") not in (None, "", 0, "0") else None
                    is_act = cp["is_active"]
                    if "is_active" in body:
                        is_act = 1 if body.get("is_active") in (True, 1, "1", "true", "on") else 0
                    rep = cp["repeat_loop"]
                    if "repeat_loop" in body:
                        rep = 1 if body.get("repeat_loop") in (True, 1, "1", "true", "on") else 0
                    hfs = int(cp.get("hold_final_step") or 0)
                    if "hold_final_step" in body:
                        hfs = 1 if body.get("hold_final_step") in (True, 1, "1", "true", "on") else 0
                    omd = int(cp.get("override_med_dose") if cp.get("override_med_dose") is not None else 1)
                    if "override_med_dose" in body:
                        omd = 1 if body.get("override_med_dose") in (True, 1, "1", "true", "on") else 0
                    conn.execute(
                        """UPDATE medication_plans SET
                            name=?, med_id=?, plan_type=?, start_date=?, steps_json=?, repeat_loop=?, hold_final_step=?, override_med_dose=?, notes=?, color_hex=?, is_active=?
                           WHERE id=?""",
                        (
                            str(body.get("name") or cp["name"]).strip()[:120],
                            med_id_v,
                            str(body.get("plan_type") or cp["plan_type"]).strip()[:24],
                            str(body.get("start_date") or cp["start_date"]).strip()[:10],
                            s_json,
                            rep,
                            hfs,
                            omd,
                            str(body["notes"] if "notes" in body else cp["notes"]).strip()[:500],
                            str(body.get("color_hex") or cp["color_hex"]).strip()[:16],
                            is_act,
                            pid,
                        ),
                    )
                    self._send_json({"ok": True, "id": pid})
                    return

                m_med = re.fullmatch(r"/api/medications/(\d+)", path)
                if m_med:
                    mid = int(m_med.group(1))
                    row = conn.execute("SELECT * FROM medications WHERE id = ?", (mid,)).fetchone()
                    if not row:
                        self._send_error("Medication not found", 404)
                        return
                    cm = dict(row)
                    times_raw = body.get("times")
                    if isinstance(times_raw, str):
                        t_json = json.dumps([t.strip() for t in times_raw.split(",") if t.strip()] or ["08:00"])
                    elif isinstance(times_raw, list):
                        t_json = json.dumps([str(t).strip() for t in times_raw if str(t).strip()] or ["08:00"])
                    else:
                        t_json = cm["times_json"]
                    days_raw = body.get("days")
                    if isinstance(days_raw, list):
                        d_json = json.dumps([int(d) for d in days_raw if str(d).isdigit()] or [0, 1, 2, 3, 4, 5, 6])
                    else:
                        d_json = cm["days_json"]
                    conn.execute(
                        """UPDATE medications SET
                            name=?, med_type=?, form=?, dosage_amount=?, dosage_unit=?, schedule_type=?,
                            times_json=?, days_json=?, interval_hours=?, start_date=?, end_date=?,
                            color_hex=?, icon=?, prescriber=?, pharmacy=?, rx_number=?,
                            refill_qty=?, pills_remaining=?, refill_remind_at=?, take_with_food=?,
                            purpose=?, side_effects=?, notes=?, spacing_note=?, is_active=?
                        WHERE id=?""",
                        (
                            (body.get("name") or cm["name"]).strip(),
                            (body.get("med_type") or cm["med_type"]).strip(),
                            (body.get("form") or cm["form"]).strip(),
                            _to_float(body.get("dosage_amount")) if ("dosage_amount" in body and body.get("dosage_amount") not in (None, "")) else (None if "dosage_amount" in body else cm["dosage_amount"]),
                            (body.get("dosage_unit") if "dosage_unit" in body else cm["dosage_unit"]) or "mg",
                            (body.get("schedule_type") or cm["schedule_type"]).strip(),
                            t_json,
                            d_json,
                            _to_int(body.get("interval_hours")) if ("interval_hours" in body and body.get("interval_hours") not in (None, "")) else (None if "interval_hours" in body else cm["interval_hours"]),
                            (body.get("start_date") if "start_date" in body else cm["start_date"]) or "",
                            (body.get("end_date") if "end_date" in body else cm["end_date"]) or "",
                            (body.get("color_hex") or cm["color_hex"]).strip(),
                            (body.get("icon") or cm["icon"]).strip(),
                            (body.get("prescriber") if "prescriber" in body else cm["prescriber"]) or "",
                            (body.get("pharmacy") if "pharmacy" in body else cm["pharmacy"]) or "",
                            (body.get("rx_number") if "rx_number" in body else cm["rx_number"]) or "",
                            _to_float(body.get("refill_qty")) if ("refill_qty" in body and body.get("refill_qty") not in (None, "")) else (None if "refill_qty" in body else cm["refill_qty"]),
                            _to_float(body.get("pills_remaining")) if ("pills_remaining" in body and body.get("pills_remaining") not in (None, "")) else (None if "pills_remaining" in body else cm["pills_remaining"]),
                            _to_float(body.get("refill_remind_at"), 7.0) if ("refill_remind_at" in body and body.get("refill_remind_at") not in (None, "")) else cm["refill_remind_at"],
                            1 if (body.get("take_with_food") if "take_with_food" in body else cm["take_with_food"]) in (True, 1, "1", "true", "on") else 0,
                            (body.get("purpose") if "purpose" in body else cm["purpose"]) or "",
                            (body.get("side_effects") if "side_effects" in body else cm["side_effects"]) or "",
                            (body.get("notes") if "notes" in body else cm["notes"]) or "",
                            str(body.get("spacing_note") if "spacing_note" in body else (cm.get("spacing_note") or "")).strip()[:240],
                            0 if (body.get("is_active") if "is_active" in body else cm["is_active"]) in (False, 0, "0", "false") else 1,
                            mid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m_pb = re.fullmatch(r"/api/planner/blocks/(\d+)", path)
                if m_pb:
                    bid = int(m_pb.group(1))
                    row = conn.execute("SELECT * FROM planner_blocks WHERE id = ?", (bid,)).fetchone()
                    if not row:
                        self._send_error("Planner block not found", 404)
                        return
                    cur_b = dict(row)
                    conn.execute(
                        """UPDATE planner_blocks SET
                            block_date=?, title=?, block_type=?, start_time=?, end_time=?,
                            duration_min=?, category=?, color_hex=?, priority=?, is_done=?, notes=?
                        WHERE id=?""",
                        (
                            (body.get("block_date") or cur_b["block_date"]).strip(),
                            (body.get("title") or cur_b["title"]).strip(),
                            (body.get("block_type") or cur_b["block_type"]).strip(),
                            (body.get("start_time") if "start_time" in body else cur_b["start_time"]) or "",
                            (body.get("end_time") if "end_time" in body else cur_b["end_time"]) or "",
                            max(5, _to_int(body.get("duration_min"), cur_b["duration_min"]) or 60),
                            (body.get("category") or cur_b["category"]).strip(),
                            (body.get("color_hex") or cur_b["color_hex"]).strip(),
                            (body.get("priority") or cur_b["priority"]).strip(),
                            1 if (body.get("is_done") if "is_done" in body else cur_b["is_done"]) in (True, 1, "1", "true", "on") else 0,
                            (body.get("notes") if "notes" in body else cur_b["notes"]) or "",
                            bid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                if path == "/api/planner/daily":
                    nd = (body.get("note_date") or dt.date.today().isoformat()).strip()
                    conn.execute(
                        """INSERT INTO planner_daily (
                            note_date, theme_word, top1, top1_done, top2, top2_done, top3, top3_done,
                            brain_dump, energy_level, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                        ON CONFLICT(note_date) DO UPDATE SET
                            theme_word=excluded.theme_word,
                            top1=excluded.top1, top1_done=excluded.top1_done,
                            top2=excluded.top2, top2_done=excluded.top2_done,
                            top3=excluded.top3, top3_done=excluded.top3_done,
                            brain_dump=excluded.brain_dump,
                            energy_level=excluded.energy_level,
                            updated_at=datetime('now')""",
                        (
                            nd,
                            (body.get("theme_word") or "").strip(),
                            (body.get("top1") or "").strip(),
                            1 if body.get("top1_done") else 0,
                            (body.get("top2") or "").strip(),
                            1 if body.get("top2_done") else 0,
                            (body.get("top3") or "").strip(),
                            1 if body.get("top3_done") else 0,
                            (body.get("brain_dump") or "").strip(),
                            _to_int(body.get("energy_level")),
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "note_date": nd})
                    return

                m = re.fullmatch(r"/api/calendar/feeds/(\d+)", path)
                if m:
                    fid = int(m.group(1))
                    row = conn.execute("SELECT * FROM calendar_feeds WHERE id=?", (fid,)).fetchone()
                    if not row:
                        self._send_error("Feed not found", 404)
                        return
                    cur_f = dict(row)
                    conn.execute(
                        "UPDATE calendar_feeds SET name=?, provider=?, feed_url=?, color_hex=?, is_enabled=? WHERE id=?",
                        (
                            (body.get("name") or cur_f["name"]).strip(),
                            (body.get("provider") or cur_f["provider"]).strip().lower(),
                            normalize_feed_url(body.get("feed_url") if "feed_url" in body else cur_f["feed_url"]),
                            body.get("color_hex") or cur_f["color_hex"],
                            1 if (body.get("is_enabled") if "is_enabled" in body else cur_f["is_enabled"]) in (True, 1, "1", "true", "on") else 0,
                            fid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m = re.fullmatch(r"/api/disc-golf/discs/(\d+)", path)
                if m:
                    did = int(m.group(1))
                    from .db import auto_disc_category, normalize_disc_category
                    _opt_f = lambda k: _to_float(body.get(k)) if body.get(k) not in (None, "") else None
                    sp_v = _opt_f("speed")
                    gl_v = _opt_f("glide")
                    tn_v = _opt_f("turn")
                    fd_v = _opt_f("fade")
                    sn_v = _opt_f("stability_num")
                    cat_ov = normalize_disc_category(body.get("category_override"))
                    eff_cat = cat_ov or auto_disc_category(sp_v, gl_v, tn_v, fd_v)
                    stab_ov = (body.get("stability_override") or "").strip()
                    if stab_ov not in ("Overstable", "Stable / Neutral", "Understable"):
                        stab_ov = ""
                    if "photo_data" in body:
                        raw_photo = str(body.get("photo_data") or "").strip()
                        if raw_photo and (not raw_photo.startswith("data:image/") or len(raw_photo) > 450_000):
                            self._send_error("Photo must be a compressed image under ~330 KB.", 400)
                            return
                        conn.execute(
                            """UPDATE disc_golf_discs SET
                                name=?, brand=?, plastic=?, category=?, category_override=?, weight_g=?, speed=?, glide=?, turn=?, fade=?, stability_num=?,
                                color_hex=?, color_name=?, stability_override=?, status=?, aces=?, price=?, notes=?, photo_data=?
                            WHERE id=?""",
                            (
                                (body.get("name") or "").strip(),
                                (body.get("brand") or "").strip(),
                                (body.get("plastic") or "").strip(),
                                eff_cat,
                                cat_ov,
                                _to_int(body.get("weight_g")),
                                sp_v,
                                gl_v,
                                tn_v,
                                fd_v,
                                sn_v,
                                body.get("color_hex") or "#3b82f6",
                                (body.get("color_name") or "").strip(),
                                stab_ov,
                                body.get("status") or "in_bag",
                                _to_int(body.get("aces"), 0) or 0,
                                _to_float(body.get("price")) if body.get("price") not in (None, "") else None,
                                (body.get("notes") or "").strip(),
                                raw_photo,
                                did,
                            ),
                        )
                    else:
                        conn.execute(
                            """UPDATE disc_golf_discs SET
                                name=?, brand=?, plastic=?, category=?, category_override=?, weight_g=?, speed=?, glide=?, turn=?, fade=?, stability_num=?,
                                color_hex=?, color_name=?, stability_override=?, status=?, aces=?, price=?, notes=?
                            WHERE id=?""",
                            (
                                (body.get("name") or "").strip(),
                                (body.get("brand") or "").strip(),
                                (body.get("plastic") or "").strip(),
                                eff_cat,
                                cat_ov,
                                _to_int(body.get("weight_g")),
                                sp_v,
                                gl_v,
                                tn_v,
                                fd_v,
                                sn_v,
                                body.get("color_hex") or "#3b82f6",
                                (body.get("color_name") or "").strip(),
                                stab_ov,
                                body.get("status") or "in_bag",
                                _to_int(body.get("aces"), 0) or 0,
                                _to_float(body.get("price")) if body.get("price") not in (None, "") else None,
                                (body.get("notes") or "").strip(),
                                did,
                            ),
                        )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m = re.fullmatch(r"/api/assignments/(\d+)", path)
                if m:
                    aid = int(m.group(1))
                    course_id = _to_int(body.get("course_id"))
                    sem_id = _to_int(body.get("semester_id"))
                    course_label = (body.get("course_label") or "").strip()
                    if course_id:
                        cr = conn.execute("SELECT semester_id, code, name FROM school_courses WHERE id = ?", (course_id,)).fetchone()
                        if cr:
                            sem_id = sem_id or cr["semester_id"]
                            course_label = course_label or cr["code"] or cr["name"]
                    conn.execute(
                        """UPDATE assignments SET
                            semester_id=?, course_id=?, course_label=?, title=?, assignment_type=?, priority=?,
                            due_date=?, due_time=?, est_minutes=?, weight_pct=?, grade_received=?, status=?, notes=?
                        WHERE id=?""",
                        (
                            sem_id,
                            course_id,
                            course_label,
                            (body.get("title") or "").strip(),
                            body.get("assignment_type") or "homework",
                            body.get("priority") or "medium",
                            body.get("due_date") or None,
                            (body.get("due_time") or "").strip(),
                            _to_int(body.get("est_minutes")),
                            _to_float(body.get("weight_pct")) if body.get("weight_pct") not in (None, "") else None,
                            (body.get("grade_received") or "").strip(),
                            body.get("status") or "todo",
                            (body.get("notes") or "").strip(),
                            aid,
                        ),
                    )
                    conn.commit()
                    try:
                        _sync_assignment_grade(conn, aid)
                    except Exception:
                        pass
                    self._send_json({"ok": True})
                    return

                m = re.fullmatch(r"/api/assignments/(\d+)/toggle", path)
                if m:
                    aid = int(m.group(1))
                    row = conn.execute("SELECT status FROM assignments WHERE id = ?", (aid,)).fetchone()
                    if not row:
                        self._send_error("Assignment not found", 404)
                        return
                    nxt = "todo" if row["status"] == "completed" else "completed"
                    conn.execute("UPDATE assignments SET status=? WHERE id=?", (nxt, aid))
                    conn.commit()
                    self._send_json({"ok": True, "status": nxt})
                    return

                m = re.fullmatch(r"/api/shifts/(\d+)/status", path)
                if m:
                    sid = int(m.group(1))
                    try:
                        assert_unlocked(conn, "work_shifts", sid, action="change shift status")
                    except RecordLockedError as rle:
                        self._send_json({"error": str(rle), "locked": True, "lock": rle.lock_info}, 409)
                        return
                    st = body.get("status") or "completed"
                    conn.execute("UPDATE work_shifts SET status=? WHERE id=?", (st, sid))
                    conn.commit()
                    self._send_json({"ok": True, "status": st})
                    return

                m = re.fullmatch(r"/api/upkeep/(\d+)/complete", path)
                if m:
                    uid = int(m.group(1))
                    row = conn.execute("SELECT * FROM upkeep_items WHERE id = ?", (uid,)).fetchone()
                    if not row:
                        self._send_error("Upkeep item not found", 404)
                        return
                    done_d_str = body.get("date") or dt.date.today().isoformat()
                    from .analytics import _advance_interval, _parse_date
                    next_d_str = _advance_interval(_parse_date(done_d_str), row["interval_value"], row["interval_unit"]).isoformat()
                    conn.execute(
                        "UPDATE upkeep_items SET last_done_date=?, next_due_date=? WHERE id=?",
                        (done_d_str, next_d_str, uid),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "last_done_date": done_d_str, "next_due_date": next_d_str})
                    return

                m = re.fullmatch(r"/api/appointments/(\d+)/status", path)
                if m:
                    aid = int(m.group(1))
                    st = body.get("status") or "completed"
                    conn.execute("UPDATE appointments SET status=? WHERE id=?", (st, aid))
                    conn.commit()
                    self._send_json({"ok": True, "status": st})
                    return

                m = re.fullmatch(r"/api/notes/(\d+)", path)
                if m:
                    nid = int(m.group(1))
                    conn.execute(
                        """UPDATE notes SET
                            folder_id=?, linked_account_id=?, title=?, content=?, tags=?, is_pinned=?, updated_at=datetime('now')
                        WHERE id=?""",
                        (
                            _to_int(body.get("folder_id")),
                            _to_int(body.get("linked_account_id")),
                            (body.get("title") or "").strip() or "Untitled Note",
                            body.get("content") or "",
                            (body.get("tags") or "").strip(),
                            1 if body.get("is_pinned") else 0,
                            nid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m = re.fullmatch(r"/api/vehicles/(\d+)", path)
                if m:
                    vid = int(m.group(1))
                    odo = _to_int(body.get("odometer"), 0) or 0
                    conn.execute(
                        """UPDATE vehicles SET
                            name=?, year=?, make=?, model=?, trim=?, vin=?, license_plate=?, color=?, odometer=?,
                            fuel_type=?, oil_spec=?, tire_size=?, purchase_date=?, purchase_price=?, linked_loan_id=?,
                            insurance_info=?, registration_due=?, inspection_due=?, notes=?
                        WHERE id=?""",
                        (
                            (body.get("name") or "").strip(),
                            _to_int(body.get("year")),
                            (body.get("make") or "").strip(),
                            (body.get("model") or "").strip(),
                            (body.get("trim") or "").strip(),
                            (body.get("vin") or "").strip().upper(),
                            (body.get("license_plate") or "").strip().upper(),
                            (body.get("color") or "").strip(),
                            odo,
                            (body.get("fuel_type") or "Gasoline").strip(),
                            (body.get("oil_spec") or "").strip(),
                            (body.get("tire_size") or "").strip(),
                            body.get("purchase_date") or None,
                            _to_float(body.get("purchase_price")) if body.get("purchase_price") not in (None, "") else None,
                            _to_int(body.get("linked_loan_id")),
                            (body.get("insurance_info") or "").strip(),
                            body.get("registration_due") or None,
                            body.get("inspection_due") or None,
                            (body.get("notes") or "").strip(),
                            vid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m = re.fullmatch(r"/api/vehicles/maintenance/(\d+)", path)
                if m:
                    mid = int(m.group(1))
                    if not conn.execute("SELECT 1 FROM vehicle_maintenance WHERE id = ?", (mid,)).fetchone():
                        self._send_error("Maintenance item not found", 404)
                        return
                    sets: list[str] = []
                    vals: list[Any] = []
                    if "name" in body:
                        nm = (body.get("name") or "").strip()
                        if not nm:
                            self._send_error("Maintenance item name is required")
                            return
                        sets.append("name = ?"); vals.append(nm)
                    if "category" in body:
                        sets.append("category = ?"); vals.append(str(body.get("category") or "other").strip()[:40])
                    for k in ("interval_miles", "interval_months"):
                        if k in body:
                            sets.append(f"{k} = ?"); vals.append(_to_int(body.get(k)))
                    if "est_cost" in body:
                        sets.append("est_cost = ?"); vals.append(round(max(0.0, _to_float(body.get("est_cost"))), 2))
                    if "notes" in body:
                        sets.append("notes = ?"); vals.append((body.get("notes") or "").strip())
                    # Explicit last-done override (edit or clear). Bypasses the newer-only rule on purpose.
                    if "last_done_date" in body:
                        sets.append("last_done_date = ?"); vals.append(str(body.get("last_done_date") or "").strip()[:10] or None)
                    if "last_done_miles" in body:
                        sets.append("last_done_miles = ?"); vals.append(_to_int(body.get("last_done_miles")))
                    if sets:
                        conn.execute(f"UPDATE vehicle_maintenance SET {', '.join(sets)} WHERE id = ?", (*vals, mid))
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m = re.fullmatch(r"/api/vehicles/records/(\d+)", path)
                if m:
                    rid = int(m.group(1))
                    old = conn.execute("SELECT * FROM vehicle_records WHERE id = ?", (rid,)).fetchone()
                    if not old:
                        self._send_error("Service record not found", 404)
                        return
                    title = (body.get("title") if "title" in body else old["title"]) or ""
                    if not str(title).strip():
                        self._send_error("Record title is required")
                        return
                    stamped_before = _vs_stamped_by(conn, old)
                    new_date = str(body.get("date") or old["date"] or "").strip()[:10] or old["date"]
                    new_odo = _to_int(body.get("odometer")) if "odometer" in body else old["odometer"]
                    new_mid = _to_int(body.get("maintenance_id")) if "maintenance_id" in body else old["maintenance_id"]  # 0 = explicitly history only
                    conn.execute(
                        """UPDATE vehicle_records SET date=?, odometer=?, category=?, title=?, shop_or_store=?,
                            part_numbers=?, warranty_info=?, cost=?, notes=?, maintenance_id=? WHERE id=?""",
                        (
                            new_date,
                            new_odo,
                            (body.get("category") if "category" in body else old["category"]) or "repair",
                            str(title).strip(),
                            (body.get("shop_or_store") if "shop_or_store" in body else old["shop_or_store"]) or "",
                            (body.get("part_numbers") if "part_numbers" in body else old["part_numbers"]) or "",
                            (body.get("warranty_info") if "warranty_info" in body else old["warranty_info"]) or "",
                            round(max(0.0, _to_float(body.get("cost"))), 2) if "cost" in body else old["cost"],
                            (body.get("notes") if "notes" in body else old["notes"]) or "",
                            new_mid,
                            rid,
                        ),
                    )
                    if new_odo and new_odo > 0:  # a higher reading raises the car's odometer; it is never lowered
                        vrow = conn.execute("SELECT odometer FROM vehicles WHERE id = ?", (old["vehicle_id"],)).fetchone()
                        if vrow and new_odo > int(vrow["odometer"] or 0):
                            conn.execute("UPDATE vehicles SET odometer=? WHERE id=?", (new_odo, old["vehicle_id"]))
                    # Items whose last-done came from this record are re-derived; manual overrides are left alone
                    for iid in stamped_before:
                        _vs_recompute(conn, iid)
                    if new_mid and new_date:
                        _vs_apply(conn, new_mid, new_date, new_odo)
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m = re.fullmatch(r"/api/vehicles/maintenance/(\d+)/complete", path)
                if m:
                    mid = int(m.group(1))
                    mrow = conn.execute("SELECT * FROM vehicle_maintenance WHERE id = ?", (mid,)).fetchone()
                    if not mrow:
                        self._send_error("Maintenance item not found", 404)
                        return
                    vrow = conn.execute("SELECT odometer FROM vehicles WHERE id = ?", (mrow["vehicle_id"],)).fetchone()
                    _cur_odo = int(vrow["odometer"] or 0) if vrow else 0
                    done_date, _dm = _vs_when(body, _cur_odo)
                    done_miles = _dm if _dm is not None else _cur_odo
                    cost = round(max(0.0, _to_float(body.get("cost"), mrow["est_cost"])), 2)
                    shop = (body.get("shop_or_store") or "").strip()
                    notes = (body.get("notes") or mrow["notes"] or "").strip()

                    updated_item = _vs_apply(conn, mid, done_date, done_miles)  # newer-only: back-dating never makes it look more overdue
                    if vrow and done_miles is not None and done_miles > int(vrow["odometer"] or 0):
                        conn.execute("UPDATE vehicles SET odometer=? WHERE id=?", (done_miles, mrow["vehicle_id"]))
                        conn.execute(
                            "INSERT INTO vehicle_odometer_logs (vehicle_id, date, odometer, notes, is_demo) VALUES (?, ?, ?, ?, 0)",
                            (mrow["vehicle_id"], done_date, done_miles, f"Service: {mrow['name']}"),
                        )
                    if body.get("save_record", True):
                        conn.execute(
                            """INSERT INTO vehicle_records (
                                vehicle_id, date, odometer, category, title, shop_or_store, cost, notes, is_demo, maintenance_id
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)""",
                            (mrow["vehicle_id"], done_date, done_miles, mrow["category"], mrow["name"], shop, cost, notes, mid),
                        )
                    if body.get("also_log_expense") and cost > 0:
                        acc_id = _to_int(body.get("expense_account_id"))
                        conn.execute(
                            """INSERT INTO transactions (
                                date, account_id, description, merchant, category, type, amount, source, is_tax_deductible, notes, is_demo
                            ) VALUES (?, ?, ?, ?, 'Auto & Maintenance', 'expense', ?, 'manual', ?, ?, 0)""",
                            (done_date, acc_id, mrow["name"], shop or "Auto Maintenance", cost, 1 if body.get("is_tax_deductible") else 0, f"Checked off at {done_miles} mi"),
                        )
                        _adjust_account_balance(conn, acc_id, "expense", cost, +1)
                    conn.commit()
                    _after = conn.execute("SELECT last_done_date, last_done_miles FROM vehicle_maintenance WHERE id = ?", (mid,)).fetchone()
                    self._send_json({"ok": True, "last_done_date": _after["last_done_date"], "last_done_miles": _after["last_done_miles"], "updated_item": updated_item, "skipped_older": not updated_item})
                    return

                m = re.fullmatch(r"/api/school/semesters/(\d+)", path)
                if m:
                    sid = int(m.group(1))
                    conn.execute(
                        """UPDATE school_semesters SET
                            name=?, term=?, year=?, school_name=?, credits=?, status=?,
                            start_date=?, end_date=?, payment_due_date=?, notes=?
                        WHERE id=?""",
                        (
                            (body.get("name") or "").strip(),
                            body.get("term") or "Fall",
                            _to_int(body.get("year"), dt.date.today().year),
                            (body.get("school_name") or "").strip(),
                            _to_float(body.get("credits"), 12.0),
                            body.get("status") or "planned",
                            body.get("start_date") or None,
                            body.get("end_date") or None,
                            body.get("payment_due_date") or None,
                            (body.get("notes") or "").strip(),
                            sid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m = re.fullmatch(r"/api/school/study-sessions/(\d+)", path)
                if m:
                    sid = int(m.group(1))
                    row = conn.execute("SELECT * FROM school_study_sessions WHERE id = ?", (sid,)).fetchone()
                    if not row:
                        self._send_error("Session not found", 404)
                        return
                    kind = str(body.get("kind", row["kind"]) or "study").lower()
                    conn.execute("UPDATE school_study_sessions SET course_id=?, date=?, minutes=?, kind=?, notes=? WHERE id=?",
                                 ((_to_int(body.get("course_id")) or None) if "course_id" in body else row["course_id"], str(body.get("date", row["date"]) or row["date"])[:10],
                                  max(1, min(1440, _to_int(body.get("minutes")) or row["minutes"])), kind if kind in ("study", "lab", "project", "class") else "study",
                                  (body.get("notes", row["notes"]) or "").strip()[:500], sid))
                    conn.commit()
                    self._send_json({"ok": True, "id": sid})
                    return

                m = re.fullmatch(r"/api/school/lab-logs/(\d+)", path)
                if m:
                    lid = int(m.group(1))
                    row = conn.execute("SELECT * FROM school_lab_logs WHERE id = ?", (lid,)).fetchone()
                    if not row:
                        self._send_error("Lab log not found", 404)
                        return
                    conn.execute("UPDATE school_lab_logs SET course_id=?, title=?, date=?, partners=?, results=?, notes=? WHERE id=?",
                                 ((_to_int(body.get("course_id")) or None) if "course_id" in body else row["course_id"], (body.get("title", row["title"]) or "").strip()[:100] or row["title"],
                                  str(body.get("date", row["date"]) or "")[:10], (body.get("partners", row["partners"]) or "").strip()[:200],
                                  (body.get("results", row["results"]) or "").strip()[:2000], (body.get("notes", row["notes"]) or "").strip()[:2000], lid))
                    conn.commit()
                    self._send_json({"ok": True, "id": lid})
                    return

                m = re.fullmatch(r"/api/school/requirements/(\d+)", path)
                if m:
                    rid = int(m.group(1))
                    row = conn.execute("SELECT * FROM school_requirements WHERE id = ?", (rid,)).fetchone()
                    if not row:
                        self._send_error("Requirement not found", 404)
                        return
                    conn.execute("UPDATE school_requirements SET name=?, credits_needed=? WHERE id=?",
                                 ((body.get("name", row["name"]) or "").strip()[:80] or row["name"], max(0.0, _to_float(body.get("credits_needed"), row["credits_needed"])), rid))
                    conn.commit()
                    self._send_json({"ok": True, "id": rid})
                    return

                m = re.fullmatch(r"/api/school/req-courses/(\d+)", path)
                if m:
                    rcid = int(m.group(1))
                    row = conn.execute("SELECT * FROM school_req_courses WHERE id = ?", (rcid,)).fetchone()
                    if not row:
                        self._send_error("Course not found", 404)
                        return
                    st = str(body.get("status", row["status"]) or "planned").lower()
                    conn.execute(
                        "UPDATE school_req_courses SET code=?, name=?, credits=?, prereq_codes=?, planned_term=?, status=? WHERE id=?",
                        (str(body.get("code", row["code"]) or "").strip().upper()[:20], (body.get("name", row["name"]) or "").strip()[:100] or row["name"],
                         max(0.0, _to_float(body.get("credits"), row["credits"])), str(body.get("prereq_codes", row["prereq_codes"]) or "").strip().upper()[:100],
                         str(body.get("planned_term", row["planned_term"]) or "").strip()[:20], st if st in ("planned", "taking", "done") else "planned", rcid),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": rcid})
                    return

                m = re.fullmatch(r"/api/school/grade-categories/(\d+)", path)
                if m:
                    gid = int(m.group(1))
                    row = conn.execute("SELECT * FROM school_grade_categories WHERE id = ?", (gid,)).fetchone()
                    if not row:
                        self._send_error("Category not found", 404)
                        return
                    conn.execute(
                        "UPDATE school_grade_categories SET name=?, weight_pct=?, drop_lowest=? WHERE id=?",
                        ((body.get("name", row["name"]) or "").strip()[:60] or row["name"],
                         max(0.0, min(100.0, _to_float(body.get("weight_pct"), row["weight_pct"]))),
                         max(0, min(10, (_to_int(body.get("drop_lowest")) or 0) if body.get("drop_lowest") is not None else row["drop_lowest"])), gid),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": gid})
                    return

                m = re.fullmatch(r"/api/school/grades/(\d+)", path)
                if m:
                    gid = int(m.group(1))
                    row = conn.execute("SELECT * FROM school_grades WHERE id = ?", (gid,)).fetchone()
                    if not row:
                        self._send_error("Grade not found", 404)
                        return
                    sc = body.get("score", row["score"])
                    conn.execute(
                        "UPDATE school_grades SET category_id=?, title=?, score=?, out_of=?, date=?, notes=? WHERE id=?",
                        (_to_int(body.get("category_id")) if "category_id" in body else row["category_id"],
                         (body.get("title", row["title"]) or "").strip()[:100] or row["title"],
                         None if sc in (None, "") else _to_float(sc),
                         max(0.01, _to_float(body.get("out_of"), row["out_of"])),
                         str(body.get("date", row["date"]) or "")[:10], (body.get("notes", row["notes"]) or "").strip(), gid),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": gid})
                    return

                m = re.fullmatch(r"/api/school/courses/(\d+)", path)
                if m:
                    cid = int(m.group(1))
                    row = conn.execute("SELECT * FROM school_courses WHERE id = ?", (cid,)).fetchone()
                    if not row:
                        self._send_error("Course not found", 404)
                        return
                    is_online = 1 if body.get("is_online", row["is_online"]) in (True, 1, "1", "true", "on") else 0
                    conn.execute(
                        """UPDATE school_courses SET
                            code=?, name=?, credits=?, grade=?, book_cost=?, notes=?,
                            meeting_days=?, start_time=?, end_time=?, room=?, instructor=?, is_online=?
                           WHERE id=?""",
                        (
                            (body.get("code", row["code"]) or "").strip().upper(),
                            (body.get("name", row["name"]) or "").strip() or row["name"],
                            _to_float(body.get("credits"), row["credits"]),
                            (body.get("grade", row["grade"]) or "").strip().upper(),
                            round(max(0.0, _to_float(body.get("book_cost"), row["book_cost"])), 2),
                            (body.get("notes", row["notes"]) or "").strip(),
                            "" if is_online else str(body.get("meeting_days", row["meeting_days"]) or "").strip(),
                            "" if is_online else str(body.get("start_time", row["start_time"]) or "").strip(),
                            "" if is_online else str(body.get("end_time", row["end_time"]) or "").strip(),
                            str(body.get("room", row["room"]) or "").strip(),
                            str(body.get("instructor", row["instructor"]) or "").strip(),
                            is_online,
                            cid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": cid})
                    return

                m = re.fullmatch(r"/api/school/items/(\d+)/toggle-paid", path)
                if m:
                    iid = int(m.group(1))
                    row = conn.execute("SELECT is_paid FROM school_items WHERE id = ?", (iid,)).fetchone()
                    if not row:
                        self._send_error("Item not found", 404)
                        return
                    nxt = 0 if row["is_paid"] else 1
                    conn.execute("UPDATE school_items SET is_paid=?, paid_date=? WHERE id=?", (nxt, dt.date.today().isoformat() if nxt else None, iid))
                    conn.commit()
                    self._send_json({"ok": True, "is_paid": nxt})
                    return

                m = re.fullmatch(r"/api/school/aid/(\d+)/sync-loan", path)
                if m:
                    aid_id = int(m.group(1))
                    row = conn.execute("SELECT * FROM school_aid WHERE id = ?", (aid_id,)).fetchone()
                    if not row:
                        self._send_error("Aid item not found", 404)
                        return
                    if row["synced_to_loan"]:
                        self._send_error("Already synced to loan account")
                        return
                    linked = _to_int(body.get("linked_account_id")) or _to_int(row["linked_account_id"])
                    if not linked:
                        self._send_error("Link a student/private loan account first")
                        return
                    acc = conn.execute("SELECT balance, original_amount, name FROM accounts WHERE id = ?", (linked,)).fetchone()
                    if not acc:
                        self._send_error("Linked loan account not found", 404)
                        return
                    amt = _to_float(row["amount"])
                    new_bal = round(_to_float(acc["balance"]) + amt, 2)
                    orig = _to_float(acc["original_amount"])
                    new_orig = round(orig + amt, 2) if orig > 0 else new_bal
                    conn.execute("UPDATE accounts SET balance=?, original_amount=? WHERE id=?", (new_bal, new_orig, linked))
                    snapshot_account_balance(conn, linked, new_bal, row["disbursement_date"] or dt.date.today().isoformat())
                    conn.execute(
                        "UPDATE school_aid SET linked_account_id=?, synced_to_loan=1, status='disbursed' WHERE id=?",
                        (linked, aid_id),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "loan_name": acc["name"], "new_balance": new_bal})
                    return

                m = re.fullmatch(r"/api/goals/(\d+)/contribute", path)
                if m:
                    gid = int(m.group(1))
                    row = conn.execute("SELECT current_amount, target_amount FROM goals WHERE id = ?", (gid,)).fetchone()
                    if not row:
                        self._send_error("Goal not found", 404)
                        return
                    delta = _to_float(body.get("amount"))
                    new_amt = round(max(0.0, _to_float(row["current_amount"]) + delta), 2)
                    conn.execute("UPDATE goals SET current_amount=? WHERE id=?", (new_amt, gid))
                    conn.commit()
                    self._send_json({"ok": True, "current_amount": new_amt})
                    return

                m = re.fullmatch(r"/api/accounts/(\d+)/pay-installment", path)
                if m:
                    aid = int(m.group(1))
                    row = conn.execute("SELECT * FROM accounts WHERE id = ?", (aid,)).fetchone()
                    if not row:
                        self._send_error("Account not found", 404)
                        return
                    paid = int(row["installments_paid"] or 0) + 1
                    tot = int(row["installments_total"] or 4)
                    pmt = _to_float(body.get("amount")) or _to_float(row["monthly_payment"]) or round(_to_float(row["balance"]) / max(1, tot - paid + 1), 2)
                    new_bal = round(max(0.0, _to_float(row["balance"]) - pmt), 2)
                    nxt = None
                    if new_bal > 0.01 and row["next_due_date"]:
                        try:
                            nxt = (dt.date.fromisoformat(row["next_due_date"]) + dt.timedelta(days=14)).isoformat()
                        except Exception:
                            nxt = None
                    conn.execute(
                        "UPDATE accounts SET balance=?, installments_paid=?, next_due_date=? WHERE id=?",
                        (new_bal, min(tot, paid), nxt, aid),
                    )
                    snapshot_account_balance(conn, aid, new_bal)
                    from_acc = _to_int(body.get("from_account_id"))
                    if from_acc:
                        _adjust_account_balance(conn, from_acc, "payment", pmt, +1)
                    conn.execute(
                        """INSERT INTO transactions (date, account_id, description, merchant, category, type, amount, source, notes, is_demo)
                        VALUES (?, ?, ?, ?, 'Pay in 4 Installment', 'payment', ?, 'manual', ?, 0)""",
                        (dt.date.today().isoformat(), from_acc or aid, f"{row['name']} ({min(tot, paid)}/{tot})", row["institution"] or "BNPL", pmt, "Installment payment"),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "new_balance": new_bal, "installments_paid": min(tot, paid)})
                    return

                m = re.fullmatch(r"/api/transactions/(\d+)", path)
                if m:
                    tid = int(m.group(1))
                    old = conn.execute("SELECT * FROM transactions WHERE id = ?", (tid,)).fetchone()
                    if not old:
                        self._send_error("Transaction not found", 404)
                        return
                    try:
                        assert_unlocked(conn, "transactions", tid, lock_date=str(old["date"] or ""), action="edit transaction")
                    except RecordLockedError as rle:
                        self._send_json({"error": str(rle), "locked": True, "lock": rle.lock_info}, 409)
                        return
                    old_d = dict(old)
                    is_synced_src = str(old_d.get("source") or "").lower() in ("plaid", "teller", "csv", "ofx", "qfx") or bool(old_d.get("external_id"))
                    if "manual_override" in body:
                        man_ov = 1 if body.get("manual_override") in (True, 1, "1", "true", "on") else 0
                    elif is_synced_src:
                        man_ov = 1
                    else:
                        man_ov = int(old_d.get("manual_override") or 0)
                    to_acc_val = _to_int(body.get("to_account_id")) if "to_account_id" in body else old_d.get("to_account_id")
                    conn.execute(
                        """UPDATE transactions SET
                            date=?, account_id=?, to_account_id=?, description=?, merchant=?, category=?,
                            type=?, amount=?, status=?, tags=?, notes=?, is_tax_deductible=?,
                            manual_override=?
                        WHERE id=?""",
                        (
                            body.get("date") or old_d["date"],
                            _to_int(body.get("account_id")) if "account_id" in body else old_d.get("account_id"),
                            to_acc_val,
                            (body.get("description") or old_d["description"]).strip(),
                            (body.get("merchant") or body.get("description") or old_d["merchant"]).strip(),
                            body.get("category") or old_d["category"],
                            body.get("type") or old_d["type"],
                            round(abs(_to_float(body.get("amount"), old_d["amount"])), 2),
                            body.get("status") or old_d["status"],
                            (body.get("tags") or "").strip() if "tags" in body else (old_d.get("tags") or ""),
                            (body.get("notes") or "").strip() if "notes" in body else (old_d.get("notes") or ""),
                            (1 if body.get("is_tax_deductible") else 0) if "is_tax_deductible" in body else int(old_d.get("is_tax_deductible") or 0),
                            man_ov,
                            tid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "manual_override": bool(man_ov)})
                    return

                m_ea = re.fullmatch(r"/api/email/accounts/(\d+)", path)
                if m_ea:
                    aid = int(m_ea.group(1))
                    cur_row = conn.execute("SELECT * FROM email_accounts WHERE id = ?", (aid,)).fetchone()
                    if not cur_row:
                        self._send_error("Email account not found", 404)
                        return
                    cur_d = dict(cur_row)
                    is_def = 1 if body.get("is_default") in (True, 1, "1", "true", "on") else 0
                    if is_def:
                        conn.execute("UPDATE email_accounts SET is_default = 0 WHERE id != ?", (aid,))
                    if body.get("update_creds") or body.get("cred_ciphertext"):
                        enc_mode = str(body.get("cred_enc_mode") or "passphrase").strip()
                        if enc_mode not in ("account_dek", "passphrase", "none"):
                            enc_mode = "passphrase"
                        salt = str(body.get("cred_salt") or "")
                        iters = _to_int(body.get("cred_iters"), 310000) or 310000
                        iv = str(body.get("cred_iv") or "")
                        ct = str(body.get("cred_ciphertext") or "")
                        if enc_mode == "none":
                            salt, iv, ct = "", "", ""
                    else:
                        enc_mode = cur_d.get("cred_enc_mode") or "none"
                        salt = cur_d.get("cred_salt") or ""
                        iters = cur_d.get("cred_iters") or 310000
                        iv = cur_d.get("cred_iv") or ""
                        ct = cur_d.get("cred_ciphertext") or ""
                    conn.execute(
                        """UPDATE email_accounts SET
                            label=?, email_address=?, display_name=?, provider=?,
                            imap_host=?, imap_port=?, imap_tls=?, smtp_host=?, smtp_port=?, smtp_tls=?,
                            username=?, signature=?, color_hex=?, is_default=?, is_enabled=?,
                            cred_enc_mode=?, cred_salt=?, cred_iters=?, cred_iv=?, cred_ciphertext=?,
                            sort_order=?, updated_at=datetime('now')
                           WHERE id=?""",
                        (
                            str(body.get("label") or cur_d["label"]).strip()[:80],
                            str(body.get("email_address") or cur_d["email_address"]).strip()[:160],
                            str(body.get("display_name") if "display_name" in body else cur_d.get("display_name") or "").strip()[:100],
                            str(body.get("provider") or cur_d.get("provider") or "custom").strip()[:40],
                            str(body.get("imap_host") or cur_d["imap_host"]).strip()[:160],
                            max(1, min(65535, _to_int(body.get("imap_port"), cur_d.get("imap_port") or 993) or 993)),
                            str(body.get("imap_tls") or cur_d.get("imap_tls") or "ssl").lower()[:16],
                            str(body.get("smtp_host") or cur_d["smtp_host"]).strip()[:160],
                            max(1, min(65535, _to_int(body.get("smtp_port"), cur_d.get("smtp_port") or 465) or 465)),
                            str(body.get("smtp_tls") or cur_d.get("smtp_tls") or "ssl").lower()[:16],
                            str(body.get("username") or cur_d.get("username") or cur_d["email_address"]).strip()[:160],
                            str(body.get("signature") if "signature" in body else cur_d.get("signature") or "")[:1000],
                            str(body.get("color_hex") or cur_d.get("color_hex") or "#3b82f6")[:16],
                            is_def,
                            0 if body.get("is_enabled") in (False, 0, "0", "false") else 1,
                            enc_mode,
                            salt,
                            iters,
                            iv,
                            ct,
                            _to_int(body.get("sort_order"), cur_d.get("sort_order") or 0) or 0,
                            aid,
                        ),
                    )
                    conn.commit()
                    sess_pw = body.get("session_password")
                    if sess_pw is not None and str(sess_pw) != "":
                        email_set_session_password(aid, str(sess_pw))
                    self._send_json({"ok": True, "id": aid})
                    return

                m_slput = re.fullmatch(r"/api/shopping/lists/(\d+)", path)
                if m_slput:
                    lid = int(m_slput.group(1))
                    row = conn.execute("SELECT * FROM shopping_lists WHERE id=?", (lid,)).fetchone()
                    if not row:
                        self._send_error("List not found", 404)
                        return
                    d = dict(row)
                    conn.execute(
                        """UPDATE shopping_lists SET name=?, icon=?, store=?, color_hex=?, budget_est=?, notes=?, is_active=?, updated_at=datetime('now') WHERE id=?""",
                        (
                            (body.get("name") or d["name"]).strip()[:80],
                            str(body.get("icon") if body.get("icon") is not None else d["icon"]).strip()[:8],
                            str(body.get("store") if body.get("store") is not None else d["store"]).strip()[:80],
                            str(body.get("color_hex") or d["color_hex"]).strip()[:16],
                            max(0.0, _to_float(body.get("budget_est"), d["budget_est"] or 0.0)),
                            str(body.get("notes") if body.get("notes") is not None else d["notes"]).strip()[:300],
                            1 if body.get("is_active", d["is_active"]) not in (False, 0, "0", "false") else 0,
                            lid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True, "id": lid})
                    return

                m_siput = re.fullmatch(r"/api/shopping/items/(\d+)", path)
                if m_siput:
                    iid = int(m_siput.group(1))
                    row = conn.execute("SELECT * FROM shopping_items WHERE id=?", (iid,)).fetchone()
                    if not row:
                        self._send_error("Item not found", 404)
                        return
                    d = dict(row)
                    chk = 1 if body.get("is_checked", d["is_checked"]) not in (False, 0, "0", "false") else 0
                    new_price = max(0.0, _to_float(body.get("est_price"), d["est_price"] or 0.0))
                    p_source = d.get("price_source") or ""
                    p_when = d.get("price_updated_at") or ""
                    if "est_price" in body and abs(new_price - float(d["est_price"] or 0.0)) > 1e-9:
                        p_source = str(body.get("price_source") or ("manual" if new_price > 0 else ""))[:16]
                        if p_source not in ("manual", "history", "trip", *SHOPPING_LOOKUP_SOURCES):
                            p_source = "manual" if new_price > 0 else ""
                        p_when = dt.date.today().isoformat() if new_price > 0 else ""
                    conn.execute(
                        """UPDATE shopping_items SET list_id=?, name=?, quantity=?, unit=?, aisle=?, store=?, est_price=?, priority=?, is_checked=?, notes=?,
                                  taxable=?, upc=?, product_url=?, price_source=?, price_updated_at=?, updated_at=datetime('now') WHERE id=?""",
                        (
                            _to_int(body.get("list_id")) or d["list_id"],
                            (body.get("name") or d["name"]).strip()[:140],
                            max(0.01, _to_float(body.get("quantity"), d["quantity"] or 1.0)),
                            str(body.get("unit") if body.get("unit") is not None else d["unit"]).strip()[:24],
                            str(body.get("aisle") or d["aisle"] or "Other").strip()[:40],
                            str(body.get("store") if body.get("store") is not None else d["store"]).strip()[:80],
                            new_price,
                            str(body.get("priority") or d["priority"] or "normal").strip().lower()[:16],
                            chk,
                            str(body.get("notes") if body.get("notes") is not None else d["notes"]).strip()[:300],
                            _shop_taxable(body.get("taxable"), 1 if d.get("taxable") is None else int(d["taxable"])),
                            _shop_clean_upc(body.get("upc")) if body.get("upc") is not None else (d.get("upc") or ""),
                            _shop_clean_url(body.get("product_url")) if body.get("product_url") is not None else (d.get("product_url") or ""),
                            p_source,
                            p_when,
                            iid,
                        ),
                    )
                    price_changed = abs(new_price - float(d["est_price"] or 0.0)) > 1e-9
                    if price_changed and new_price > 0 and p_source in SHOPPING_LOOKUP_SOURCES:
                        shopping_record_price(conn, (body.get("name") or d["name"]).strip(), str(body.get("store") if body.get("store") is not None else d["store"]),
                                              new_price, str(d.get("unit") or ""), _shop_clean_upc(body.get("upc")) if body.get("upc") is not None else (d.get("upc") or ""), p_source)
                    conn.commit()
                    self._send_json({"ok": True, "id": iid})
                    return

                m_rt = re.fullmatch(r"/api/routines/(\d+)", path)
                if m_rt:
                    rid = int(m_rt.group(1))
                    cur_r = conn.execute("SELECT * FROM routines WHERE id = ?", (rid,)).fetchone()
                    if not cur_r:
                        self._send_error("Routine not found", 404)
                        return
                    cur_d = dict(cur_r)
                    days_raw = body.get("days")
                    if isinstance(days_raw, list):
                        days_json = json.dumps(sorted({int(x) for x in days_raw if str(x).isdigit() and 0 <= int(x) <= 6}))
                    elif "days_json" in body:
                        days_json = str(body.get("days_json") or "[0,1,2,3,4,5,6]")
                    else:
                        days_json = cur_d.get("days_json") or "[0,1,2,3,4,5,6]"
                    conn.execute(
                        """UPDATE routines SET
                            name=?, category=?, icon=?, color_hex=?, description=?, frequency=?, days_json=?,
                            time_of_day=?, scheduled_time=?, target_minutes=?, notify_enabled=?, is_active=?,
                            sort_order=?, notes=?, updated_at=datetime('now')
                           WHERE id=?""",
                        (
                            str(body.get("name") or cur_d["name"]).strip()[:100],
                            str(body.get("category") or cur_d["category"]).strip().lower()[:32],
                            str(body.get("icon") or cur_d.get("icon") or "🔁").strip()[:8],
                            str(body.get("color_hex") or cur_d.get("color_hex") or "#10b981").strip()[:16],
                            str(body.get("description") if "description" in body else cur_d.get("description") or "").strip()[:300],
                            str(body.get("frequency") or cur_d["frequency"]).strip().lower()[:24],
                            days_json,
                            str(body.get("time_of_day") or cur_d.get("time_of_day") or "anytime").strip().lower()[:24],
                            str(body.get("scheduled_time") if "scheduled_time" in body else cur_d.get("scheduled_time") or "").strip()[:10],
                            max(0, _to_int(body.get("target_minutes"), cur_d.get("target_minutes") or 0) or 0),
                            (1 if body.get("notify_enabled") in (True, 1, "1", "true", "on") else 0) if "notify_enabled" in body else int(cur_d.get("notify_enabled") or 0),
                            (0 if body.get("is_active") in (False, 0, "0", "false") else 1) if "is_active" in body else int(cur_d.get("is_active") or 1),
                            _to_int(body.get("sort_order"), cur_d.get("sort_order") or 0) or 0,
                            str(body.get("notes") if "notes" in body else cur_d.get("notes") or "").strip()[:1000],
                            rid,
                        ),
                    )
                    if isinstance(body.get("steps"), list):
                        keep_ids: list[int] = []
                        for idx, stp in enumerate(body["steps"]):
                            if not isinstance(stp, dict):
                                continue
                            st_title = (stp.get("title") or "").strip()
                            if not st_title:
                                continue
                            sid = _to_int(stp.get("id"))
                            if sid:
                                conn.execute(
                                    """UPDATE routine_steps SET title=?, detail=?, duration_mins=?, sets_reps=?, target_qty=?, sort_order=?, is_required=?
                                       WHERE id=? AND routine_id=?""",
                                    (
                                        st_title[:140], str(stp.get("detail") or "").strip()[:240],
                                        max(0, _to_int(stp.get("duration_mins"), 0) or 0),
                                        str(stp.get("sets_reps") or "").strip()[:60],
                                        str(stp.get("target_qty") or "").strip()[:60],
                                        idx, 0 if stp.get("is_required") in (False, 0, "0", "false") else 1,
                                        sid, rid,
                                    ),
                                )
                                keep_ids.append(sid)
                            else:
                                c2 = conn.execute(
                                    """INSERT INTO routine_steps (routine_id, title, detail, duration_mins, sets_reps, target_qty, sort_order, is_required)
                                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                                    (
                                        rid, st_title[:140], str(stp.get("detail") or "").strip()[:240],
                                        max(0, _to_int(stp.get("duration_mins"), 0) or 0),
                                        str(stp.get("sets_reps") or "").strip()[:60],
                                        str(stp.get("target_qty") or "").strip()[:60],
                                        idx, 0 if stp.get("is_required") in (False, 0, "0", "false") else 1,
                                    ),
                                )
                                keep_ids.append(int(c2.lastrowid))
                        if keep_ids:
                            placeholders = ",".join("?" for _ in keep_ids)
                            conn.execute(f"DELETE FROM routine_steps WHERE routine_id = ? AND id NOT IN ({placeholders})", [rid, *keep_ids])
                        else:
                            conn.execute("DELETE FROM routine_steps WHERE routine_id = ?", (rid,))
                    conn.commit()
                    self._send_json({"ok": True, "id": rid})
                    return

                m = re.fullmatch(r"/api/holdings/(\d+)", path)
                if m:
                    hid = int(m.group(1))
                    conn.execute(
                        """UPDATE holdings SET
                            symbol=?, name=?, asset_type=?, shares=?, avg_cost=?, current_price=?,
                            annual_dividend=?, notes=?, updated_at=datetime('now')
                        WHERE id=?""",
                        (
                            (body.get("symbol") or "").upper().strip(),
                            (body.get("name") or "").strip(),
                            body.get("asset_type") or "stock",
                            _to_float(body.get("shares")),
                            _to_float(body.get("avg_cost")),
                            _to_float(body.get("current_price")),
                            _to_float(body.get("annual_dividend")),
                            (body.get("notes") or "").strip(),
                            hid,
                        ),
                    )
                    conn.commit()
                    self._send_json({"ok": True})
                    return

            self._send_error("Not found", 404)
        except Exception as exc:
            traceback.print_exc()
            self._send_error(str(exc), 400)

    def do_DELETE(self) -> None:
        if not self._check_local_host_and_origin(require_same_origin=True):
            return
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            with get_conn() as conn:
                m_penr = re.fullmatch(r"/api/plaid/enrollments/(\d+)", path)
                if m_penr:
                    res = plaid_delete_enrollment(conn, int(m_penr.group(1)))
                    self._send_json(res, 200 if res.get("ok") else 404)
                    return

                m_tenr = re.fullmatch(r"/api/teller/enrollments/(\d+)", path)
                if m_tenr:
                    res = teller_delete_enrollment(conn, int(m_tenr.group(1)))
                    self._send_json(res, 200 if res.get("ok") else 404)
                    return

                m_brdel = re.fullmatch(r"/api/bug-reports/(\d+)", path)
                if m_brdel:
                    ok = delete_local_bug_report(conn, int(m_brdel.group(1)))
                    self._send_json({"ok": ok}, 200 if ok else 404)
                    return

                m_imp_del = re.fullmatch(r"/api/import/logs/(\d+)", path)
                if m_imp_del:
                    qs = parse_qs(parsed.query)
                    rev_raw = (qs.get("revert_balance", ["1"])[0] or "1").lower()
                    revert_bal = rev_raw not in ("0", "false", "no")
                    res = delete_import_batch(conn, int(m_imp_del.group(1)), revert_balance=revert_bal)
                    self._send_json(res, 200 if res.get("ok") else 404)
                    return

                m = re.fullmatch(r"/api/shifts/series/([A-Za-z0-9_-]+)", path)
                if m:
                    grp = m.group(1)
                    cur = conn.execute("DELETE FROM work_shifts WHERE repeat_group = ?", (grp,))
                    conn.commit()
                    self._send_json({"ok": True, "deleted": cur.rowcount})
                    return

                patterns = [
                    (r"/api/accounts/history/(\d+)", "balance_snapshots"),
                    (r"/api/accounts/(\d+)", "accounts"),
                    (r"/api/anger/(\d+)", "anger_logs"),
                    (r"/api/hunter/(\d+)", "hunter_logs"),
                    (r"/api/401k/contributions/(\d+)", "four01k_contributions"),
                    (r"/api/401k/holdings/(\d+)", "four01k_holdings"),
                    (r"/api/transactions/(\d+)", "transactions"),
                    (r"/api/spark/(\d+)", "spark_entries"),
                    (r"/api/paystubs/(\d+)", "paystubs"),
                    (r"/api/jobs/(\d+)", "jobs"),
                    (r"/api/shifts/(\d+)", "work_shifts"),
                    (r"/api/goals/(\d+)", "goals"),
                    (r"/api/school/semesters/(\d+)", "school_semesters"),
                    (r"/api/school/items/(\d+)", "school_items"),
                    (r"/api/school/aid/(\d+)", "school_aid"),
                    (r"/api/school/courses/(\d+)", "school_courses"),
                    (r"/api/school/grade-categories/(\d+)", "school_grade_categories"),
                    (r"/api/school/grades/(\d+)", "school_grades"),
                    (r"/api/school/requirements/(\d+)", "school_requirements"),
                    (r"/api/school/study-sessions/(\d+)", "school_study_sessions"),
                    (r"/api/school/lab-logs/(\d+)", "school_lab_logs"),
                    (r"/api/school/req-courses/(\d+)", "school_req_courses"),
                    (r"/api/assignments/(\d+)", "assignments"),
                    (r"/api/note-folders/(\d+)", "note_folders"),
                    (r"/api/notes/(\d+)", "notes"),
                    (r"/api/vehicles/(\d+)", "vehicles"),
                    (r"/api/vehicles/maintenance/(\d+)", "vehicle_maintenance"),
                    (r"/api/vehicles/records/(\d+)", "vehicle_records"),
                    (r"/api/vehicles/odometer/(\d+)", "vehicle_odometer_logs"),
                    (r"/api/upkeep/(\d+)", "upkeep_items"),
                    (r"/api/appointments/(\d+)", "appointments"),
                    (r"/api/disc-golf/discs/(\d+)", "disc_golf_discs"),
                    (r"/api/disc-golf/courses/(\d+)", "disc_golf_courses"),
                    (r"/api/disc-golf/rounds/(\d+)", "disc_golf_rounds"),
                    (r"/api/people/(\d+)", "saved_people"),
                    (r"/api/personal-bests/(\d+)", "personal_best_overrides"),
                    (r"/api/calendar/feeds/(\d+)", "calendar_feeds"),
                    (r"/api/planner/blocks/(\d+)", "planner_blocks"),
                    (r"/api/medication-plans/(\d+)", "medication_plans"),
                    (r"/api/medications/(\d+)", "medications"),
                    (r"/api/vault/items/(\d+)", "vault_items"),
                    (r"/api/reminders/(\d+)", "reminders"),
                    (r"/api/reminder-lists/(\d+)", "reminder_lists"),
                    (r"/api/time-off/(\d+)", "work_time_off"),
                    (r"/api/wellness/workouts/(\d+)", "wellness_workouts"),
                    (r"/api/wellness/daily/(\d+)", "wellness_daily"),
                    (r"/api/running/runs/(\d+)", "runs"),
                    (r"/api/running/shoes/(\d+)", "running_shoes"),
                    (r"/api/subscriptions/(\d+)", "subscriptions"),
                    (r"/api/credit/(\d+)", "credit_scores"),
                    (r"/api/shopping/prices/(\d+)", "shopping_prices"),
                    (r"/api/shopping/trips/(\d+)", "shopping_trips"),
                    (r"/api/categories/(\d+)", "categories"),
                    (r"/api/holdings/(\d+)", "holdings"),
                    (r"/api/ira-contributions/(\d+)", "ira_contributions"),
                    (r"/api/rules/(\d+)", "category_rules"),
                    (r"/api/budgets/(\d+)", "budgets"),
                    (r"/api/budget-plan/lines/(\d+)", "budget_lines"),
                ]
                m_slog_d = re.fullmatch(r"/api/supplements/log/(\d+)", path)
                if m_slog_d:
                    lid = int(m_slog_d.group(1))
                    lr = conn.execute("SELECT supplement_id FROM supplement_logs WHERE id=?", (lid,)).fetchone()
                    if lr:
                        conn.execute("UPDATE supplements SET servings_remaining = servings_remaining + 1 WHERE id=? AND servings_remaining IS NOT NULL", (int(lr["supplement_id"]),))
                    conn.execute("DELETE FROM supplement_logs WHERE id=?", (lid,))
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m_vrdel = re.fullmatch(r"/api/vehicles/records/(\d+)", path)
                if m_vrdel:
                    rid = int(m_vrdel.group(1))
                    rec = conn.execute("SELECT * FROM vehicle_records WHERE id = ?", (rid,)).fetchone()
                    if rec:
                        stamped = _vs_stamped_by(conn, rec)  # items whose last-done came from this record
                        conn.execute("DELETE FROM vehicle_records WHERE id = ?", (rid,))
                        for iid in stamped:
                            _vs_recompute(conn, iid)
                        conn.commit()
                    self._send_json({"ok": True})
                    return

                m_sup_d = re.fullmatch(r"/api/supplements/(\d+)", path)
                if m_sup_d:
                    sid = int(m_sup_d.group(1))
                    conn.execute("DELETE FROM supplement_logs WHERE supplement_id=?", (sid,))
                    conn.execute("DELETE FROM supplements WHERE id=?", (sid,))
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m_sldel = re.fullmatch(r"/api/shopping/lists/(\d+)", path)
                if m_sldel:
                    lid = int(m_sldel.group(1))
                    conn.execute("DELETE FROM shopping_items WHERE list_id=?", (lid,))
                    conn.execute("DELETE FROM shopping_lists WHERE id=?", (lid,))
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m_sidel = re.fullmatch(r"/api/shopping/items/(\d+)", path)
                if m_sidel:
                    conn.execute("DELETE FROM shopping_items WHERE id=?", (int(m_sidel.group(1)),))
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m_rtdel = re.fullmatch(r"/api/routines/(\d+)", path)
                if m_rtdel:
                    rid = int(m_rtdel.group(1))
                    conn.execute("DELETE FROM routine_steps WHERE routine_id = ?", (rid,))
                    conn.execute("DELETE FROM routine_logs WHERE routine_id = ?", (rid,))
                    conn.execute("DELETE FROM routines WHERE id = ?", (rid,))
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m_rsdel = re.fullmatch(r"/api/routines/steps/(\d+)", path)
                if m_rsdel:
                    conn.execute("DELETE FROM routine_steps WHERE id = ?", (int(m_rsdel.group(1)),))
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m_eadel = re.fullmatch(r"/api/email/accounts/(\d+)", path)
                if m_eadel:
                    aid = int(m_eadel.group(1))
                    email_clear_session_password(aid)
                    conn.execute("DELETE FROM email_accounts WHERE id = ?", (aid,))
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                m_mlogdel = re.fullmatch(r"/api/medications/logs/(\d+)", path)
                if m_mlogdel:
                    lid = int(m_mlogdel.group(1))
                    lr = conn.execute("SELECT med_id, status FROM medication_logs WHERE id = ?", (lid,)).fetchone()
                    if lr:
                        if lr["status"] == "taken":
                            mr = conn.execute("SELECT pills_remaining FROM medications WHERE id = ?", (lr["med_id"],)).fetchone()
                            if mr and mr["pills_remaining"] is not None:
                                conn.execute("UPDATE medications SET pills_remaining = ? WHERE id = ?", (round(float(mr["pills_remaining"]) + 1, 2), lr["med_id"]))
                        conn.execute("DELETE FROM medication_logs WHERE id = ?", (lid,))
                        conn.commit()
                    self._send_json({"ok": True})
                    return

                m_icdel = re.fullmatch(r"/api/icons/([a-zA-Z0-9._-]+\.(?:png|svg|webp|jpg|jpeg))", path, re.IGNORECASE)
                if m_icdel:
                    fp = (DATA_DIR / "custom_icons" / m_icdel.group(1)).resolve()
                    ic_root = (DATA_DIR / "custom_icons").resolve()
                    if str(fp).startswith(str(ic_root)) and fp.is_file():
                        fp.unlink()
                    self._send_json({"ok": True})
                    return

                m_bdel = re.fullmatch(r"/api/backups/([a-zA-Z0-9._-]+\.json)", path)
                if m_bdel:
                    try:
                        self._send_json(delete_backup_file(m_bdel.group(1)))
                    except Exception as exc:
                        self._send_error(str(exc), 400)
                    return

                m_jmdel = re.fullmatch(r"/api/joint/members/(\d+)", path)
                if m_jmdel:
                    ok = joint_delete_member(conn, int(m_jmdel.group(1)))
                    self._send_json({"ok": ok, "summary": compute_joint_summary(conn)})
                    return

                m_lkdel = re.fullmatch(r"/api/locks/(\d+)", path)
                if m_lkdel:
                    ok = unlock_by_id(conn, int(m_lkdel.group(1)))
                    self._send_json({"ok": ok})
                    return

                for pat, table in patterns:
                    m = re.fullmatch(pat, path)
                    if m:
                        rid = int(m.group(1))
                        try:
                            assert_unlocked(conn, table, rid, action="delete")
                        except RecordLockedError as rle:
                            self._send_json({"error": str(rle), "locked": True, "lock": rle.lock_info}, 409)
                            return
                        if table in ("spark_entries", "paystubs"):
                            row = conn.execute(f"SELECT synced_transaction_id FROM {table} WHERE id = ?", (rid,)).fetchone()
                            if row and row["synced_transaction_id"]:
                                conn.execute("DELETE FROM transactions WHERE id = ?", (row["synced_transaction_id"],))
                        if table == "transactions":
                            trow = conn.execute("SELECT type, account_id, to_account_id, amount, linked_transaction_id FROM transactions WHERE id = ?", (rid,)).fetchone()
                            if trow and trow["linked_transaction_id"] is not None:
                                conn.execute("UPDATE transactions SET is_transfer = 0, linked_transaction_id = NULL WHERE id = ?", (int(trow["linked_transaction_id"]),))
                            if trow and trow["type"] == "transfer" and trow["account_id"] and trow["to_account_id"]:
                                _adjust_account_balance(conn, trow["account_id"], "expense", float(trow["amount"] or 0), -1)
                                _adjust_account_balance(conn, trow["to_account_id"], "income", float(trow["amount"] or 0), -1)
                        conn.execute(f"DELETE FROM {table} WHERE id = ?", (rid,))
                        conn.commit()
                        self._send_json({"ok": True})
                        return
            self._send_error("Not found", 404)
        except Exception as exc:
            traceback.print_exc()
            self._send_error(str(exc), 400)


def run_server(host: str = "127.0.0.1", port: int = 8742) -> ThreadingHTTPServer:
    # Quietly run due automatic offline backup shortly after boot so startup is instant
    def _boot_offline_backup() -> None:
        try:
            run_auto_backup(reason="startup", force=False)
        except Exception:
            pass
    t = threading.Timer(2.5, _boot_offline_backup)
    t.daemon = True
    t.start()
    server = ThreadingHTTPServer((host, port), PulseHandler)
    return server
