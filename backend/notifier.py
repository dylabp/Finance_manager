"""Cross-platform Desktop Notification Engine for LifeLedger.

Zero external dependencies:
- Linux (KDE Plasma / CachyOS / GNOME): uses notify-send (fallback: kdialog --passivepopup)
- Windows 10/11: uses built-in PowerShell WinRT Toast notification
- macOS: uses osascript display notification
Deduplicates alerts per day so users are never spammed.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from .db import DATA_DIR, PROJECT_ROOT, get_conn, get_settings, update_settings

APP_NAME = "LifeLedger"
_RECENT_LOG: list[dict[str, str]] = []
# One check at a time: the background loop and "Check now" both read-modify-write the sent-state below.
_CHECK_LOCK = threading.Lock()

# 5-Level Focus / Interactivity configuration (shared semantics with Mobile PWA)
FOCUS_LEVEL_CFG: dict[str, dict[str, Any]] = {
    "1": {"label": "Silent", "cooldown_mins": 0, "essentials_only": True, "max_per_cycle": 0},
    "2": {"label": "Calm", "cooldown_mins": 240, "essentials_only": True, "max_per_cycle": 2},
    "3": {"label": "Balanced", "cooldown_mins": 90, "essentials_only": False, "max_per_cycle": 5},
    "4": {"label": "Active", "cooldown_mins": 30, "essentials_only": False, "max_per_cycle": 6},
    "5": {"label": "High Focus", "cooldown_mins": 15, "essentials_only": False, "max_per_cycle": 8},
}


# Reminder kinds the phone also covers (its own reminders and the server's locked-screen pings). When the person chooses
# "remind me on my phone", the computer stays quiet for these. Vehicle and odometer nudges are computer-only and never skipped.
PHONE_COVERED_KEY_PREFIXES = ("bill-", "assign-", "rem-", "gig-", "routines-", "daily-checkin")


def reminder_alert_at(due_date: str, due_time: str, offset: str) -> dt.datetime | None:
    """When a reminder with a per-reminder alert should fire (local, naive), or None for 'normal behaviour' / 'no alert'.
    Mirrors LL_QUICKADD.alertAt in static/quick_add.js (a parity test runs both). No due time = 09:00 ('1d' = 09:00 the day before)."""
    off = str(offset or "")
    if not due_date or not off or off == "none":
        return None
    t = str(due_time or "").strip()
    hm = t[:5].rjust(5, "0") if len(t) >= 4 and t[:5].replace(":", "").isdigit() and ":" in t[:5] else "09:00"
    try:
        base = dt.datetime.fromisoformat(f"{str(due_date)[:10]}T{hm}:00")
    except ValueError:
        return None
    deltas = {"at": dt.timedelta(0), "15m": dt.timedelta(minutes=15), "1h": dt.timedelta(hours=1), "1d": dt.timedelta(days=1)}
    if off not in deltas:
        return None
    return base - deltas[off]


def reminder_devices(settings: dict[str, str] | None = None) -> str:
    """'all' (default) | 'phone' | 'desktop': which device should remind. Unknown values mean 'all'."""
    s = settings if settings is not None else get_settings()
    v = str(s.get("notif_reminder_devices") or "all").strip().lower()
    return v if v in ("all", "phone", "desktop") else "all"


def get_focus_level_cfg(settings: dict[str, str] | None = None) -> tuple[str, dict[str, Any]]:
    s = settings if settings is not None else get_settings()
    lvl = str(s.get("focus_level", "3")).strip()
    if lvl not in FOCUS_LEVEL_CFG:
        lvl = "3"
    return lvl, FOCUS_LEVEL_CFG[lvl]


def _record_log(title: str, body: str, delivered: bool, method: str) -> None:
    _RECENT_LOG.insert(0, {
        "ts": dt.datetime.now().isoformat(timespec="seconds"),
        "title": title,
        "body": body,
        "delivered": "yes" if delivered else "no",
        "method": method,
    })
    del _RECENT_LOG[25:]


# ---------------------------------------------------------------------------------------------------------------
# "Already notified today" state is DEVICE-LOCAL: it lives in data/notif_state.json, not in the settings table.
# The settings table is exported in every sync snapshot and replaced wholesale on pull, so keeping the map there
# let another device's older copy roll it back and re-fire every reminder for the day.
# ---------------------------------------------------------------------------------------------------------------
def _state_path() -> Path:
    return Path(DATA_DIR) / "notif_state.json"


def _normalize_day_map(raw: Any, day: str) -> dict[str, str]:
    """Accept the legacy list[str] form and the dict[key, iso] form; return {key: last_iso} for ``day``."""
    out: dict[str, str] = {}
    if isinstance(raw, list):
        for k in raw:
            out[str(k)] = f"{day}T00:00:00"
    elif isinstance(raw, dict):
        out = {str(k): str(v) for k, v in raw.items()}
    return out


def _load_sent_times(today_s: str, settings: dict[str, str]) -> dict[str, str]:
    """Today's {key: last_sent_iso}. First run migrates the old synced ``notif_sent_keys`` setting once."""
    path = _state_path()
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return _normalize_day_map(data.get(today_s), today_s)
        except Exception:
            return {}
        return {}
    try:
        legacy = json.loads(settings.get("notif_sent_keys") or "{}")
        if isinstance(legacy, dict):
            return _normalize_day_map(legacy.get(today_s), today_s)
    except Exception:
        pass
    return {}


def _save_sent_times(today_s: str, sent_times: dict[str, str]) -> None:
    path = _state_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({today_s: sent_times}), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        tmp.replace(path)
    except OSError:
        pass  # a read-only data dir must never stop the app; worst case a reminder repeats after a restart


def clear_sent_keys() -> None:
    """Forget today's de-dup state (the 'clear dedup' button). Also empties the legacy synced setting."""
    with _CHECK_LOCK:
        try:
            _state_path().write_text("{}", encoding="utf-8")
        except OSError:
            pass
    update_settings({"notif_sent_keys": "{}"})


def get_notification_capabilities() -> dict[str, Any]:
    if sys.platform.startswith("linux"):
        if shutil.which("notify-send"):
            return {"supported": True, "backend": "notify-send", "platform": "linux"}
        if shutil.which("kdialog"):
            return {"supported": True, "backend": "kdialog", "platform": "linux"}
        return {"supported": False, "backend": "none (install libnotify / kdialog)", "platform": "linux"}
    if sys.platform == "win32":
        shell = shutil.which("powershell") or shutil.which("pwsh")
        return {"supported": bool(shell), "backend": "powershell-toast" if shell else "none", "platform": "win32"}
    if sys.platform == "darwin":
        return {"supported": bool(shutil.which("osascript")), "backend": "osascript", "platform": "darwin"}
    return {"supported": False, "backend": "unsupported", "platform": sys.platform}


def send_desktop_notification(title: str, body: str, urgency: str = "normal") -> dict[str, Any]:
    """Push a native OS desktop notification safely (never raises on headless servers)."""
    t = str(title or APP_NAME).strip()[:120]
    b = str(body or "").strip()[:280]
    caps = get_notification_capabilities()
    method = caps["backend"]
    delivered = False
    err_msg = ""

    try:
        if sys.platform.startswith("linux"):
            icon_path = PROJECT_ROOT / "electron" / "icon.png"
            if shutil.which("notify-send"):
                cmd = ["notify-send", f"--app-name={APP_NAME}", "-u", urgency if urgency in ("low", "normal", "critical") else "normal"]
                if icon_path.is_file():
                    cmd.extend(["-i", str(icon_path)])
                cmd.extend([t, b])
                res = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
                delivered = res.returncode == 0
                if not delivered:
                    err_msg = (res.stderr or res.stdout or "").strip()[:160]
            elif shutil.which("kdialog"):
                res = subprocess.run(["kdialog", "--title", t, "--passivepopup", b, "8"], capture_output=True, text=True, timeout=5)
                delivered = res.returncode == 0
        elif sys.platform == "win32":
            shell = shutil.which("powershell") or shutil.which("pwsh")
            if shell:
                def _xml(s: str) -> str:
                    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "''")
                ps = (
                    "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null; "
                    "$xml = New-Object Windows.Data.Xml.Dom.XmlDocument; "
                    f"$xml.LoadXml('<toast><visual><binding template=\"ToastGeneric\"><text>{_xml(t)}</text><text>{_xml(b)}</text></binding></visual></toast>'); "
                    "$toast = [Windows.UI.Notifications.ToastNotification]::new($xml); "
                    f"[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{APP_NAME}').Show($toast)"
                )
                run_kw: dict[str, Any] = {"capture_output": True, "text": True, "timeout": 10}
                if os.name == "nt":
                    run_kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                    si = subprocess.STARTUPINFO()
                    si.dwFlags |= getattr(subprocess, "STARTF_USESHOWWINDOW", 1)
                    si.wShowWindow = 0
                    run_kw["startupinfo"] = si
                res = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", ps], **run_kw)
                delivered = res.returncode == 0
                if not delivered:
                    err_msg = (res.stderr or res.stdout or "").strip()[:160]
        elif sys.platform == "darwin" and shutil.which("osascript"):
            def _as_esc(s: str) -> str:
                return s.replace("\\", "\\\\").replace('"', '\\"').replace("\r", " ").replace("\n", " ")
            res = subprocess.run(["osascript", "-e", f'display notification "{_as_esc(b)}" with title "{_as_esc(t)}"'], capture_output=True, text=True, timeout=5)
            delivered = res.returncode == 0
    except Exception as exc:
        err_msg = str(exc)[:160]

    _record_log(t, b, delivered, method)
    return {"ok": delivered, "method": method, "title": t, "body": b, "error": err_msg}


def _in_quiet_hours(now: dt.datetime, start_s: str, end_s: str) -> bool:
    try:
        sh, sm = [int(x) for x in start_s.split(":")[:2]]
        eh, em = [int(x) for x in end_s.split(":")[:2]]
        cur_m = now.hour * 60 + now.minute
        st_m = sh * 60 + sm
        en_m = eh * 60 + em
        if st_m == en_m:
            return False
        if st_m < en_m:
            return st_m <= cur_m < en_m
        return cur_m >= st_m or cur_m < en_m
    except Exception:
        return False


def get_recent_notifications() -> list[dict[str, str]]:
    return list(_RECENT_LOG)


def check_and_send_notifications(force: bool = False, now: dt.datetime | None = None) -> dict[str, Any]:
    """Scan due items across LifeLedger and push deduplicated desktop notifications."""
    with _CHECK_LOCK:
        return _check_and_send_locked(force, now)


def _check_and_send_locked(force: bool, now: dt.datetime | None) -> dict[str, Any]:
    from .analytics import _contact_lens_alerts, _spark_odo_reminder, compute_daily_checkin, compute_my_day

    s = get_settings()
    if not force and s.get("notif_enabled", "true") != "true":
        return {"ok": True, "sent": 0, "reason": "disabled"}

    focus_lvl, focus_cfg = get_focus_level_cfg(s)
    if not force and focus_lvl == "1":
        return {"ok": True, "sent": 0, "reason": "focus_silent", "focus_level": focus_lvl}

    now = now or dt.datetime.now()
    if not force and _in_quiet_hours(now, s.get("notif_quiet_start", "22:00"), s.get("notif_quiet_end", "07:30")):
        return {"ok": True, "sent": 0, "reason": "quiet_hours"}

    today_s = now.date().isoformat()
    sent_times = _load_sent_times(today_s, s)

    cooldown_mins = int(focus_cfg.get("cooldown_mins") or 90)
    essentials_only = bool(focus_cfg.get("essentials_only"))
    max_per_cycle = int(focus_cfg.get("max_per_cycle") or 5)

    def _on_cooldown(key: str) -> bool:
        prev = sent_times.get(key)
        if not prev:
            return False
        if focus_lvl in ("2", "3") or key.startswith("spark-odo-"):
            return True  # Once per day in Calm/Balanced; the yearly odometer nudge never repeats within a day
        try:
            prev_dt = dt.datetime.fromisoformat(prev)
            return (now - prev_dt).total_seconds() < (cooldown_mins * 60)
        except Exception:
            return True

    queued: list[tuple[str, str, str, str]] = []  # (key, title, body, urgency)
    with get_conn() as conn:
        md = compute_my_day(conn, today_s)
        if not essentials_only and s.get("notif_bills", "true") == "true":
            for b in md.get("bills_due") or []:
                k = f"bill-{b.get('kind')}-{b.get('id')}"
                queued.append((k, "Bill Due — LifeLedger", f"{b.get('title')} (${float(b.get('amount') or 0):,.2f})", "normal"))

        if not essentials_only and s.get("notif_assignments", "true") == "true":
            for a in md.get("assignments_due") or []:
                k = f"assign-{a.get('id')}"
                queued.append((k, "Assignment Due — LifeLedger", f"{a.get('title')} ({a.get('course_label') or 'School'})", "normal"))

        if not essentials_only and s.get("notif_vehicles", "true") == "true":
            for v in md.get("vehicle_alerts") or []:
                k = f"veh-{v.get('id')}"
                label = v.get("name") or v.get("title") or "Maintenance"
                queued.append((k, "Vehicle Maintenance Overdue", f"{v.get('vehicle_name')}: {label}", "normal"))

        if s.get("notif_reminders", "true") == "true":
            rem_limit = 3 if essentials_only else 10
            rem_queued = 0
            for r in conn.execute(
                """SELECT id, title, due_date, due_time, COALESCE(alert_offset, '') AS alert_offset FROM reminders
                   WHERE is_completed=0 AND due_date != '' AND COALESCE(is_demo, 0) = 0 AND COALESCE(alert_offset, '') != 'none'
                     AND (due_date <= ? OR COALESCE(alert_offset, '') != '') LIMIT ?""",
                (today_s, rem_limit * 3),
            ).fetchall():
                if r["alert_offset"]:
                    # A per-reminder alert fires from its own moment (e.g. 15 min before), not from the due date.
                    at = reminder_alert_at(r["due_date"], r["due_time"], r["alert_offset"])
                    if at is None or at > now:
                        continue
                elif r["due_date"] > today_s:
                    continue
                if rem_queued >= rem_limit:
                    break
                rem_queued += 1
                k = f"rem-{r['id']}"
                sub = f"Due {r['due_time']}" if r["due_time"] else "Due today / overdue"
                queued.append((k, r["title"], f"LifeLedger Reminder • {sub}", "normal"))

        if s.get("notif_spark_odo", "true") == "true":
            sr = _spark_odo_reminder(s, now.date(), conn)
            if sr["should_notify"]:
                queued.append((f"spark-odo-{sr['year']}", "Spark Dec 31 Odometer Photo", "Snap your odometer photo for IRS mileage tax proof!", "critical" if sr["days_until"] == 0 else "normal"))

        if s.get("notif_contact_lenses", "true") == "true":
            cl = _contact_lens_alerts(s, now.date())
            for al in cl.get("alerts") or []:
                if al["level"] in ("out", "low", "overdue", "due"):
                    urg = "critical" if al["level"] in ("out", "overdue") else "normal"
                    queued.append((f"lens-{al['id']}-{now.date().isoformat()}", al["title"], al["detail"], urg))

        if not essentials_only and s.get("notif_gig", "true") == "true":
            now_mins = now.hour * 60 + now.minute
            for gr in md.get("gig_reminders") or []:
                if not gr.get("due_today"):
                    continue
                rt = str(gr.get("reminder_time") or "19:00")
                try:
                    rh, rm = [int(x) for x in rt.split(":")[:2]]
                    if now_mins >= (rh * 60 + rm) or focus_lvl == "5" or force:
                        queued.append((f"gig-{gr['id']}", f"{gr.get('emoji') or '🚗'} {gr.get('name')} Log Due", gr.get("message") or "Log your miles & pay.", "normal"))
                except Exception:
                    pass

        if not essentials_only and s.get("notif_routines", "true") == "true":
            rt_due = int(conn.execute("SELECT COUNT(*) FROM routines WHERE is_active=1").fetchone()[0])
            if rt_due > 0 and now.hour >= 18:
                queued.append(("routines-daily", "Routines Check-In — LifeLedger", f"You have {rt_due} active routine(s) to check off today.", "normal"))

        if not essentials_only and s.get("notif_checkin", "true") == "true":
            ci_time = s.get("checkin_reminder_time", "20:00")
            try:
                ch, cm = [int(x) for x in ci_time.split(":")[:2]]
                if (now.hour * 60 + now.minute) >= (ch * 60 + cm) or focus_lvl == "5" or force:
                    ci = compute_daily_checkin(conn, today_s, my_day=md)
                    if ci.get("needs_attention"):
                        msg = "High Focus check-in: wrap up your unfinished items for today!" if focus_lvl == "5" else "Take 60 seconds to wrap up today's check-in!"
                        queued.append(("daily-checkin", "Daily Check-In — LifeLedger", msg, "normal"))
            except Exception:
                pass

    devices = reminder_devices(s)
    sent_count = 0
    skipped_cooldown = 0
    skipped_device = 0
    failed = 0
    for key, title, body, urg in queued:
        if devices == "phone" and key.startswith(PHONE_COVERED_KEY_PREFIXES):
            skipped_device += 1  # the phone reminds for this one
            continue
        # "Check now" skips the quiet-hours / focus gates above (the person asked), but it must still honour the
        # cooldown: pressing it twice never repeats an alert that was just shown.
        if _on_cooldown(key):
            skipped_cooldown += 1
            continue
        res = send_desktop_notification(title, body, urgency=urg)
        if res["ok"]:
            sent_times[key] = now.isoformat(timespec="seconds")
            sent_count += 1
        else:
            failed += 1  # not delivered: do not mark it as sent, the next check retries it
        if sent_count >= max_per_cycle and not force:
            break  # Cap burst per cycle

    # Keep only today's sent keys (device-local file; never the synced settings table)
    _save_sent_times(today_s, sent_times)
    out: dict[str, Any] = {
        "ok": True, "sent": sent_count, "queued_total": len(queued), "focus_level": focus_lvl,
        "skipped_cooldown": skipped_cooldown, "skipped_device": skipped_device, "failed": failed,
        "capabilities": get_notification_capabilities(),
    }
    if force and sent_count == 0:
        if failed:
            out["message"] = f"Could not show {failed} alert(s): check that desktop notifications are allowed on this computer."
        elif skipped_cooldown:
            out["message"] = f"Nothing new: {skipped_cooldown} alert(s) were already shown recently."
        elif skipped_device:
            out["message"] = "Nothing shown: reminders are set to your phone."
        else:
            out["message"] = "Nothing to remind you about right now."
    return out
