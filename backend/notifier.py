"""Cross-platform Desktop Notification Engine for LifeLedger (BETA).

Zero external dependencies:
- Linux (KDE Plasma / CachyOS / GNOME): uses notify-send (fallback: kdialog --passivepopup)
- Windows 10/11: uses built-in PowerShell WinRT Toast notification
- macOS: uses osascript display notification
Deduplicates alerts per day so users are never spammed.
"""

from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
import sys
from typing import Any

from .db import PROJECT_ROOT, get_conn, get_settings, update_settings

APP_NAME = "LifeLedger"
_RECENT_LOG: list[dict[str, str]] = []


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
                res = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True, timeout=10)
                delivered = res.returncode == 0
                if not delivered:
                    err_msg = (res.stderr or res.stdout or "").strip()[:160]
        elif sys.platform == "darwin" and shutil.which("osascript"):
            t_esc = t.replace('"', '\\"')
            b_esc = b.replace('"', '\\"')
            res = subprocess.run(["osascript", "-e", f'display notification "{b_esc}" with title "{t_esc}"'], capture_output=True, text=True, timeout=5)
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


def check_and_send_notifications(force: bool = False) -> dict[str, Any]:
    """Scan due items across LifeLedger and push deduplicated desktop notifications."""
    from .analytics import _spark_odo_reminder, compute_daily_checkin, compute_my_day

    s = get_settings()
    if not force and s.get("notif_enabled", "true") != "true":
        return {"ok": True, "sent": 0, "reason": "disabled"}

    now = dt.datetime.now()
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
    sent_today: set[str] = set(sent_map.get(today_s) or [])

    queued: list[tuple[str, str, str, str]] = []  # (key, title, body, urgency)
    with get_conn() as conn:
        md = compute_my_day(conn, today_s)
        if s.get("notif_bills", "true") == "true":
            for b in md.get("bills_due") or []:
                k = f"bill-{b.get('kind')}-{b.get('id')}"
                queued.append((k, "Bill Due — LifeLedger", f"{b.get('title')} (${float(b.get('amount') or 0):,.2f})", "normal"))

        if s.get("notif_assignments", "true") == "true":
            for a in md.get("assignments_due") or []:
                k = f"assign-{a.get('id')}"
                queued.append((k, "Assignment Due — LifeLedger", f"{a.get('title')} ({a.get('course_label') or 'School'})", "normal"))

        if s.get("notif_vehicles", "true") == "true":
            for v in md.get("vehicle_alerts") or []:
                k = f"veh-{v.get('id')}"
                label = v.get("name") or v.get("title") or "Maintenance"
                queued.append((k, "Vehicle Maintenance Overdue", f"{v.get('vehicle_name')}: {label}", "normal"))

        if s.get("notif_reminders", "true") == "true":
            for r in conn.execute("SELECT id, title, due_time FROM reminders WHERE is_completed=0 AND due_date <= ? AND due_date != '' LIMIT 10", (today_s,)).fetchall():
                k = f"rem-{r['id']}"
                sub = f"Due {r['due_time']}" if r["due_time"] else "Due today / overdue"
                queued.append((k, r["title"], f"LifeLedger Reminder • {sub}", "normal"))

        if s.get("notif_spark_odo", "true") == "true":
            sr = _spark_odo_reminder(s, now.date())
            if sr["is_active_window"] and not sr["is_done"] and sr["days_until"] <= 3:
                queued.append((f"spark-odo-{sr['year']}", "Spark Dec 31 Odometer Photo", "Snap your odometer photo for IRS mileage tax proof!", "critical" if sr["days_until"] == 0 else "normal"))

        if s.get("notif_checkin", "true") == "true":
            ci_time = s.get("checkin_reminder_time", "20:00")
            try:
                ch, cm = [int(x) for x in ci_time.split(":")[:2]]
                if (now.hour * 60 + now.minute) >= (ch * 60 + cm) or force:
                    ci = compute_daily_checkin(conn, today_s)
                    if ci.get("needs_attention"):
                        queued.append(("daily-checkin", "Daily Check-In — LifeLedger", "Take 60 seconds to wrap up today's check-in!", "normal"))
            except Exception:
                pass

    sent_count = 0
    for key, title, body, urg in queued:
        if not force and key in sent_today:
            continue
        res = send_desktop_notification(title, body, urgency=urg)
        if res["ok"] or force:
            sent_today.add(key)
            sent_count += 1
        if sent_count >= 5 and not force:
            break  # Cap burst per cycle

    # Keep only today's sent keys so settings stay tiny
    update_settings({"notif_sent_keys": json.dumps({today_s: sorted(sent_today)})})
    return {"ok": True, "sent": sent_count, "queued_total": len(queued), "capabilities": get_notification_capabilities()}
