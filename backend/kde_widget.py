"""KDE Plasma 6 Widget (Plasmoid) manager & lightweight summary provider for LifeLedger.

Handles installing/upgrading/uninstalling ``kde-plasma-widget/`` (``com.lifeledger.widget``)
via ``kpackagetool6``, installing the LifeLedger hicolor app icon so the panel icon renders
cleanly on every KDE theme (Breeze, Catppuccin, Papirus, etc.), and computing the fast JSON
payload consumed by ``GET /api/widget/summary``.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any

from .db import APP_VERSION, PROJECT_ROOT

WIDGET_ID = "com.lifeledger.widget"


def _widget_src_dir() -> Path:
    return PROJECT_ROOT.resolve() / "kde-plasma-widget"


def _widget_install_dir() -> Path:
    xdg_data = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
    return xdg_data / "plasma" / "plasmoids" / WIDGET_ID


def _read_metadata_version(folder: Path) -> str:
    meta = folder / "metadata.json"
    if not meta.is_file():
        return ""
    try:
        data = json.loads(meta.read_text(encoding="utf-8"))
        return str((data.get("KPlugin") or {}).get("Version") or "")
    except Exception:
        return ""


def _install_hicolor_icons() -> None:
    if not sys.platform.startswith("linux"):
        return
    xdg_data = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
    svg_src = PROJECT_ROOT / "electron" / "icon.svg"
    png_src = PROJECT_ROOT / "electron" / "icon.png"
    try:
        if svg_src.is_file():
            dst = xdg_data / "icons" / "hicolor" / "scalable" / "apps" / "lifeledger.svg"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(svg_src, dst)
        if png_src.is_file():
            dst_p = xdg_data / "icons" / "hicolor" / "256x256" / "apps" / "lifeledger.png"
            dst_p.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(png_src, dst_p)
    except OSError:
        pass


def get_kde_widget_status() -> dict[str, Any]:
    is_linux = sys.platform.startswith("linux")
    kpkg = shutil.which("kpackagetool6") if is_linux else None
    pshell = shutil.which("plasmashell") if is_linux else None
    src_dir = _widget_src_dir()
    inst_dir = _widget_install_dir()
    bundled_ver = _read_metadata_version(src_dir)
    installed_ver = _read_metadata_version(inst_dir)
    installed = inst_dir.is_dir() and (inst_dir / "metadata.json").is_file()
    plasma_ver = ""
    if pshell:
        try:
            out = subprocess.run([pshell, "--version"], capture_output=True, text=True, timeout=3)
            if out.returncode == 0:
                plasma_ver = (out.stdout or "").strip().splitlines()[0]
        except Exception:
            pass
    return {
        "supported": bool(is_linux and kpkg and src_dir.is_dir()),
        "is_linux": is_linux,
        "has_kpackagetool6": bool(kpkg),
        "plasma_version": plasma_ver,
        "widget_id": WIDGET_ID,
        "installed": installed,
        "installed_version": installed_ver,
        "bundled_version": bundled_ver,
        "update_available": bool(installed and bundled_ver and installed_ver and installed_ver != bundled_ver),
        "install_path": str(inst_dir),
        "source_path": str(src_dir),
        "install_script": str(PROJECT_ROOT.resolve() / "install-kde-widget.sh"),
        "api_url": "/api/widget/summary",
    }


def install_kde_widget() -> dict[str, Any]:
    st = get_kde_widget_status()
    if not st["is_linux"]:
        return {"ok": False, "error": "KDE Plasma widgets are supported on Linux desktops running KDE Plasma 6."}
    if not st["has_kpackagetool6"]:
        return {
            "ok": False,
            "error": "kpackagetool6 was not found. Make sure KDE Plasma 6 is installed, or run install-kde-widget.sh in a terminal.",
        }
    src_dir = _widget_src_dir()
    if not src_dir.is_dir():
        return {"ok": False, "error": f"Widget bundle missing at {src_dir}"}

    _install_hicolor_icons()
    kpkg = shutil.which("kpackagetool6")
    action_flag = "--upgrade" if st["installed"] else "--install"
    res = subprocess.run(
        [str(kpkg), "-t", "Plasma/Applet", action_flag, str(src_dir)],
        capture_output=True,
        text=True,
        timeout=20,
    )
    if res.returncode != 0:
        # Retry with remove + install if upgrade hits a stale package cache
        if action_flag == "--upgrade":
            subprocess.run([str(kpkg), "-t", "Plasma/Applet", "--remove", WIDGET_ID], capture_output=True, text=True, timeout=15)
            res = subprocess.run(
                [str(kpkg), "-t", "Plasma/Applet", "--install", str(src_dir)],
                capture_output=True,
                text=True,
                timeout=20,
            )
    if res.returncode != 0:
        err_txt = (res.stderr or res.stdout or "kpackagetool6 failed").strip()
        return {"ok": False, "error": err_txt}

    updated = get_kde_widget_status()
    updated["ok"] = True
    updated["action"] = "upgraded" if action_flag == "--upgrade" else "installed"
    updated["message"] = (
        f"KDE Plasma widget {'updated' if action_flag == '--upgrade' else 'installed'} (v{updated['installed_version'] or updated['bundled_version']})! "
        "Right-click your desktop or panel → Add Widgets → search \"LifeLedger\"."
    )
    return updated


def uninstall_kde_widget() -> dict[str, Any]:
    st = get_kde_widget_status()
    if not st["is_linux"]:
        return {"ok": False, "error": "KDE Plasma widgets are Linux-only."}
    kpkg = shutil.which("kpackagetool6")
    if kpkg and st["installed"]:
        subprocess.run(
            [str(kpkg), "-t", "Plasma/Applet", "--remove", WIDGET_ID],
            capture_output=True,
            text=True,
            timeout=15,
        )
    elif _widget_install_dir().is_dir():
        shutil.rmtree(_widget_install_dir(), ignore_errors=True)
    updated = get_kde_widget_status()
    updated["ok"] = True
    updated["message"] = "KDE Plasma widget removed."
    return updated


def compute_widget_summary(conn: sqlite3.Connection) -> dict[str, Any]:
    """Return a compact, fast live JSON snapshot for the KDE Plasma 6 widget."""
    from .analytics import compute_medications, fetch_accounts_summary

    today = dt.date.today()
    today_iso = today.isoformat()
    week_end_iso = (today + dt.timedelta(days=7)).isoformat()
    month_start_iso = today.replace(day=1).isoformat()

    acc_sum = fetch_accounts_summary(conn)
    accounts = acc_sum.get("accounts") or []
    totals = acc_sum.get("totals") or {}
    liquid_cash = round(
        float(totals.get("cash") or sum(float(a.get("balance") or 0) for a in accounts if a.get("type") in ("checking", "savings"))),
        2,
    )
    total_debt = round(float(totals.get("debt") or 0), 2)
    net_worth = round(float(totals.get("net_worth") or 0), 2)

    # Current month cashflow (excluding transfers)
    month_row = conn.execute(
        """SELECT
             COALESCE(SUM(CASE WHEN type IN ('income', 'deposit', 'refund') THEN ABS(amount) ELSE 0 END), 0) AS inc,
             COALESCE(SUM(CASE WHEN type IN ('expense', 'payment') THEN ABS(amount) ELSE 0 END), 0) AS exp
           FROM transactions
           WHERE date >= ? AND date <= ?""",
        (month_start_iso, today_iso),
    ).fetchone()
    monthly_income = round(float((month_row["inc"] if month_row else 0) or 0), 2)
    monthly_expenses = round(float((month_row["exp"] if month_row else 0) or 0), 2)

    # Daily check-in status
    ci_row = conn.execute(
        "SELECT completed_at, mood_label FROM daily_checkins WHERE date = ? LIMIT 1",
        (today_iso,),
    ).fetchone()
    checkin_done = bool(ci_row and ci_row["completed_at"])

    # Upcoming active bills & subscriptions (next 7 days, plus overdue up to 3 days)
    bill_cut_lo = (today - dt.timedelta(days=3)).isoformat()
    bill_rows = conn.execute(
        """SELECT id, name, amount, next_due_date, frequency, sub_type, auto_deduct
           FROM subscriptions
           WHERE status = 'active'
             AND next_due_date IS NOT NULL AND next_due_date != ''
             AND next_due_date >= ? AND next_due_date <= ?
           ORDER BY next_due_date ASC, name ASC
           LIMIT 8""",
        (bill_cut_lo, week_end_iso),
    ).fetchall()
    upcoming_bills = [
        {
            "id": int(r["id"]),
            "name": str(r["name"] or ""),
            "amount": round(float(r["amount"] or 0), 2),
            "due_date": str(r["next_due_date"] or ""),
            "overdue": str(r["next_due_date"] or "") < today_iso,
            "auto_deduct": bool(r["auto_deduct"]),
        }
        for r in bill_rows
    ]
    bills_week_total = round(sum(b["amount"] for b in upcoming_bills), 2)

    # Medications due today
    meds_due: list[dict[str, Any]] = []
    try:
        med_data = compute_medications(conn, target_date=today_iso)
        for d in (med_data.get("today_doses") or med_data.get("due_today") or []):
            status = str(d.get("status") or "").lower()
            if status in ("taken", "skipped"):
                continue
            meds_due.append({
                "id": d.get("medication_id") or d.get("id"),
                "name": str(d.get("name") or d.get("med_name") or ""),
                "dose": str(d.get("dose_label") or d.get("dosage") or ""),
                "time": str(d.get("scheduled_time") or d.get("time") or ""),
            })
    except Exception:
        meds_due = []

    # Reminders & tasks due today or overdue (incomplete)
    rem_rows = conn.execute(
        """SELECT id, title, due_date, due_time, priority, is_flagged
           FROM reminders
           WHERE is_completed = 0
             AND (due_date IS NULL OR due_date = '' OR due_date <= ?)
           ORDER BY
             CASE WHEN due_date IS NOT NULL AND due_date != '' AND due_date < ? THEN 0
                  WHEN due_date = ? THEN 1
                  ELSE 2 END,
             is_flagged DESC,
             CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
             due_date ASC, id DESC
           LIMIT 8""",
        (today_iso, today_iso, today_iso),
    ).fetchall()
    reminders_due = [
        {
            "id": int(r["id"]),
            "title": str(r["title"] or ""),
            "due_date": str(r["due_date"] or ""),
            "due_time": str(r["due_time"] or ""),
            "priority": str(r["priority"] or "medium"),
            "is_flagged": bool(r["is_flagged"]),
            "overdue": bool(r["due_date"] and str(r["due_date"]) < today_iso),
        }
        for r in rem_rows
    ]

    # Today's shifts
    shift_rows = conn.execute(
        """SELECT id, job_name, start_time, end_time, status
           FROM work_shifts
           WHERE date = ?
           ORDER BY start_time ASC
           LIMIT 4""",
        (today_iso,),
    ).fetchall()
    todays_shifts = [
        {
            "id": int(r["id"]),
            "job_name": str(r["job_name"] or "Shift"),
            "start_time": str(r["start_time"] or ""),
            "end_time": str(r["end_time"] or ""),
            "status": str(r["status"] or "scheduled"),
        }
        for r in shift_rows
    ]

    # Upcoming school assignments (next 7 days)
    asgn_count = 0
    try:
        arow = conn.execute(
            """SELECT COUNT(*) FROM assignments
               WHERE COALESCE(LOWER(status), '') NOT IN ('done', 'completed', 'submitted', 'graded')
                 AND due_date IS NOT NULL AND due_date != ''
                 AND due_date <= ?""",
            (week_end_iso,),
        ).fetchone()
        asgn_count = int(arow[0] or 0) if arow else 0
    except Exception:
        pass

    due_count = len(meds_due) + sum(1 for r in reminders_due if r["due_date"]) + len([b for b in upcoming_bills if b["due_date"] <= today_iso])

    return {
        "ok": True,
        "app": "LifeLedger",
        "version": APP_VERSION,
        "date": today_iso,
        "updated_at": dt.datetime.now().strftime("%H:%M:%S"),
        "net_worth": net_worth,
        "liquid_cash": liquid_cash,
        "total_debt": total_debt,
        "monthly_income": monthly_income,
        "monthly_expenses": monthly_expenses,
        "checkin_done": checkin_done,
        "mood_label": str((ci_row["mood_label"] if ci_row else "") or ""),
        "due_count": due_count,
        "bills_week_total": bills_week_total,
        "assignments_due_week": asgn_count,
        "upcoming_bills": upcoming_bills,
        "meds_due": meds_due[:6],
        "reminders_due": reminders_due,
        "todays_shifts": todays_shifts,
    }
