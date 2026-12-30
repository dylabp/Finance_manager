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
from typing import Any

from .db import PROJECT_ROOT, get_conn, get_settings, update_settings

APP_NAME = "LifeLedger"
_RECENT_LOG: list[dict[str, str]] = []

# 5-Level Focus / Interactivity configuration (shared semantics with Mobile PWA)
FOCUS_LEVEL_CFG: dict[str, dict[str, Any]] = {
    "1": {"label": "Silent", "cooldown_mins": 0, "essentials_only": True, "max_per_cycle": 0},
    "2": {"label": "Calm", "cooldown_mins": 240, "essentials_only": True, "max_per_cycle": 2},
    "3": {"label": "Balanced", "cooldown_mins": 90, "essentials_only": False, "max_per_cycle": 5},
    "4": {"label": "Active", "cooldown_mins": 30, "essentials_only": False, "max_per_cycle": 6},
    "5": {"label": "High Focus", "cooldown_mins": 15, "essentials_only": False, "max_per_cycle": 8},
}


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
    from .analytics import _spark_odo_reminder, compute_daily_checkin, compute_my_day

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
    sent_raw = s.get("notif_sent_keys") or "{}"
    try:
        sent_map = json.loads(sent_raw)
        if not isinstance(sent_map, dict):
            sent_map = {}
    except Exception:
        sent_map = {}
    today_raw = sent_map.get(today_s)
    # Support both legacy list[str] and new dict[key, last_iso] for focus-level cooldown repeats
    sent_times: dict[str, str] = {}
    if isinstance(today_raw, list):
        for k in today_raw:
            sent_times[str(k)] = f"{today_s}T00:00:00"
    elif isinstance(today_raw, dict):
        sent_times = {str(k): str(v) for k, v in today_raw.items()}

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
            for r in conn.execute("SELECT id, title, due_time FROM reminders WHERE is_completed=0 AND due_date <= ? AND due_date != '' AND COALESCE(is_demo, 0) = 0 LIMIT ?", (today_s, rem_limit)).fetchall():
                k = f"rem-{r['id']}"
                sub = f"Due {r['due_time']}" if r["due_time"] else "Due today / overdue"
                queued.append((k, r["title"], f"LifeLedger Reminder • {sub}", "normal"))

        if s.get("notif_spark_odo", "true") == "true":
            sr = _spark_odo_reminder(s, now.date(), conn)
            if sr["should_notify"]:
                queued.append((f"spark-odo-{sr['year']}", "Spark Dec 31 Odometer Photo", "Snap your odometer photo for IRS mileage tax proof!", "critical" if sr["days_until"] == 0 else "normal"))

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

    sent_count = 0
    for key, title, body, urg in queued:
        if not force and _on_cooldown(key):
            continue
        res = send_desktop_notification(title, body, urgency=urg)
        if res["ok"] or force:
            sent_times[key] = now.isoformat(timespec="seconds")
            sent_count += 1
        if sent_count >= max_per_cycle and not force:
            break  # Cap burst per cycle

    # Keep only today's sent keys so settings stay tiny
    update_settings({"notif_sent_keys": json.dumps({today_s: sent_times})})
    return {"ok": True, "sent": sent_count, "queued_total": len(queued), "focus_level": focus_lvl, "capabilities": get_notification_capabilities()}
