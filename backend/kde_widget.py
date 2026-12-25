"""Desktop Widgets Manager for LifeLedger — KDE Plasma 6 Suite (Linux) & Rainmeter (Windows).

Supports 4 KDE Plasma 6 widgets (Plasmoids) managed via ``kpackagetool6``:
- ``com.lifeledger.widget`` — Full Dashboard popup & compact panel widget
- ``com.lifeledger.strip``  — Low-height full-width Bottom Bar Strip (ideal for secondary monitor)
- ``com.lifeledger.bills``  — Focused Upcoming Bills & Medications widget
- ``com.lifeledger.tasks``  — Focused Reminders (interactive) & Shifts widget

And 2 Rainmeter skins for Windows (``rainmeter-widget/``):
- ``LifeLedger\\Dashboard\\LifeLedgerDashboard.ini``
- ``LifeLedger\\BottomBar\\LifeLedgerBottomBar.ini``
"""

from __future__ import annotations

import datetime as dt
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any

from .db import APP_VERSION, PROJECT_ROOT

WIDGET_ID = "com.lifeledger.widget"

KDE_WIDGETS: list[dict[str, str]] = [
    {
        "id": "com.lifeledger.widget",
        "dir": "kde-plasma-widget",
        "name": "LifeLedger Dashboard",
        "description": "Full popup & panel widget with net worth, liquid cash, debt, bills, meds, shifts, check-in & interactive reminders.",
        "best_for": "Panel icon or desktop card",
    },
    {
        "id": "com.lifeledger.strip",
        "dir": "kde-plasma-widget-strip",
        "name": "LifeLedger Bottom Bar Strip",
        "description": "Ultra-compact horizontal pill strip built to span a thin bottom taskbar/panel across a secondary monitor.",
        "best_for": "Bottom panel / 2nd monitor",
    },
    {
        "id": "com.lifeledger.bills",
        "dir": "kde-plasma-widget-bills",
        "name": "LifeLedger Bills & Meds",
        "description": "Focused tracker for 7-day upcoming bills, auto-pay/overdue highlights & medications due today.",
        "best_for": "Side panel or desktop",
    },
    {
        "id": "com.lifeledger.tasks",
        "dir": "kde-plasma-widget-tasks",
        "name": "LifeLedger Reminders & Shifts",
        "description": "Interactive reminders checklist (mark complete directly from panel), today's shifts & check-in badge.",
        "best_for": "Panel or desktop",
    },
]

RAINMETER_SKINS: list[dict[str, str]] = [
    {
        "id": "dashboard",
        "name": "LifeLedger Dashboard",
        "file": r"LifeLedger\Dashboard\LifeLedgerDashboard.ini",
        "description": "Compact dark-glass desktop card showing Net Worth, Liquid Cash, Debt, Check-In, Cashflow, Bills, Meds, Tasks & Shift.",
    },
    {
        "id": "bottom_bar",
        "name": "LifeLedger Bottom Bar Strip",
        "file": r"LifeLedger\BottomBar\LifeLedgerBottomBar.ini",
        "description": "Full-width, 36px-tall horizontal bottom strip ideal for a secondary monitor taskbar edge on Windows.",
    },
]


def _xdg_data_dir() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))


def _widget_install_dir(widget_id: str = WIDGET_ID) -> Path:
    return _xdg_data_dir() / "plasma" / "plasmoids" / widget_id


def _find_widget_spec(widget_id: str) -> dict[str, str] | None:
    for w in KDE_WIDGETS:
        if w["id"] == widget_id:
            return w
    return None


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
    xdg_data = _xdg_data_dir()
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
    plasma_ver = ""
    if pshell:
        try:
            out = subprocess.run([pshell, "--version"], capture_output=True, text=True, timeout=3)
            if out.returncode == 0:
                plasma_ver = (out.stdout or "").strip().splitlines()[0]
        except Exception:
            pass

    items: list[dict[str, Any]] = []
    any_installed = False
    any_update = False
    for spec in KDE_WIDGETS:
        src_dir = PROJECT_ROOT.resolve() / spec["dir"]
        inst_dir = _widget_install_dir(spec["id"])
        bundled_ver = _read_metadata_version(src_dir)
        installed_ver = _read_metadata_version(inst_dir)
        installed = inst_dir.is_dir() and (inst_dir / "metadata.json").is_file()
        upd = bool(installed and bundled_ver and installed_ver and installed_ver != bundled_ver)
        any_installed = any_installed or installed
        any_update = any_update or upd
        items.append({
            **spec,
            "supported": bool(is_linux and kpkg and src_dir.is_dir()),
            "installed": installed,
            "installed_version": installed_ver,
            "bundled_version": bundled_ver,
            "update_available": upd,
            "install_path": str(inst_dir),
            "source_path": str(src_dir),
        })

    primary = items[0]
    return {
        "supported": bool(is_linux and kpkg),
        "is_linux": is_linux,
        "has_kpackagetool6": bool(kpkg),
        "plasma_version": plasma_ver,
        "widget_id": WIDGET_ID,
        "installed": primary["installed"],
        "any_installed": any_installed,
        "all_installed": all(it["installed"] for it in items),
        "installed_version": primary["installed_version"],
        "bundled_version": primary["bundled_version"],
        "update_available": any_update,
        "install_path": primary["install_path"],
        "source_path": primary["source_path"],
        "install_script": str(PROJECT_ROOT.resolve() / "install-kde-widget.sh"),
        "api_url": "/api/widget/summary",
        "widgets": items,
    }


def _install_single_kde(kpkg: str, spec: dict[str, str]) -> dict[str, Any]:
    src_dir = PROJECT_ROOT.resolve() / spec["dir"]
    if not src_dir.is_dir():
        return {"id": spec["id"], "ok": False, "error": f"Missing folder: {src_dir}"}
    inst_dir = _widget_install_dir(spec["id"])
    already = inst_dir.is_dir() and (inst_dir / "metadata.json").is_file()
    flag = "--upgrade" if already else "--install"
    res = subprocess.run([kpkg, "-t", "Plasma/Applet", flag, str(src_dir)], capture_output=True, text=True, timeout=20)
    if res.returncode != 0 and flag == "--upgrade":
        subprocess.run([kpkg, "-t", "Plasma/Applet", "--remove", spec["id"]], capture_output=True, text=True, timeout=15)
        res = subprocess.run([kpkg, "-t", "Plasma/Applet", "--install", str(src_dir)], capture_output=True, text=True, timeout=20)
    if res.returncode != 0:
        return {"id": spec["id"], "ok": False, "error": (res.stderr or res.stdout or "kpackagetool6 failed").strip()}
    return {"id": spec["id"], "ok": True, "action": "upgraded" if already else "installed"}


def install_kde_widget(widget_id: str = "all") -> dict[str, Any]:
    st = get_kde_widget_status()
    if not st["is_linux"]:
        return {"ok": False, "error": "KDE Plasma widgets are supported on Linux desktops running KDE Plasma 6."}
    if not st["has_kpackagetool6"]:
        return {"ok": False, "error": "kpackagetool6 was not found. Make sure KDE Plasma 6 is installed, or run install-kde-widget.sh."}

    _install_hicolor_icons()
    kpkg = str(shutil.which("kpackagetool6"))
    if widget_id in ("", "all"):
        targets = KDE_WIDGETS
    else:
        spec = _find_widget_spec(widget_id)
        if not spec:
            return {"ok": False, "error": f"Unknown KDE widget id: {widget_id}"}
        targets = [spec]

    results = [_install_single_kde(kpkg, sp) for sp in targets]
    failed = [r for r in results if not r["ok"]]
    updated = get_kde_widget_status()
    updated["results"] = results
    if failed:
        updated["ok"] = False
        updated["error"] = "; ".join(f"{f['id']}: {f['error']}" for f in failed)
        return updated
    updated["ok"] = True
    updated["action"] = results[0]["action"] if len(results) == 1 else "installed_all"
    if len(results) == 1:
        updated["message"] = f"{targets[0]['name']} {results[0]['action']}! Right-click your desktop/panel → Add Widgets → search \"LifeLedger\"."
    else:
        updated["message"] = f"Installed/updated all {len(results)} LifeLedger KDE Plasma 6 widgets! Right-click panel/desktop → Add Widgets → search \"LifeLedger\"."
    return updated


def uninstall_kde_widget(widget_id: str = "all") -> dict[str, Any]:
    st = get_kde_widget_status()
    if not st["is_linux"]:
        return {"ok": False, "error": "KDE Plasma widgets are Linux-only."}
    kpkg = shutil.which("kpackagetool6")
    targets = KDE_WIDGETS if widget_id in ("", "all") else ([_find_widget_spec(widget_id)] if _find_widget_spec(widget_id) else [])
    for spec in targets:
        inst_dir = _widget_install_dir(spec["id"])
        if kpkg and inst_dir.is_dir():
            subprocess.run([kpkg, "-t", "Plasma/Applet", "--remove", spec["id"]], capture_output=True, text=True, timeout=15)
        if inst_dir.is_dir():
            shutil.rmtree(inst_dir, ignore_errors=True)
    updated = get_kde_widget_status()
    updated["ok"] = True
    updated["message"] = f"Removed {len(targets)} KDE Plasma widget(s)."
    return updated


# ---------- Rainmeter (Windows) ----------

def _rainmeter_src_dir() -> Path:
    return PROJECT_ROOT.resolve() / "rainmeter-widget"


def _rainmeter_install_dir() -> Path:
    home = Path.home()
    docs = home / "Documents"
    return docs / "Rainmeter" / "Skins" / "LifeLedger"


def get_rainmeter_status() -> dict[str, Any]:
    is_win = sys.platform == "win32"
    src_dir = _rainmeter_src_dir()
    inst_dir = _rainmeter_install_dir()
    installed = inst_dir.is_dir() and (inst_dir / "Dashboard" / "LifeLedgerDashboard.ini").is_file()
    return {
        "supported": bool(is_win and src_dir.is_dir()),
        "is_windows": is_win,
        "installed": installed,
        "source_path": str(src_dir),
        "install_path": str(inst_dir),
        "install_script": str(PROJECT_ROOT.resolve() / "install-rainmeter-widget.bat"),
        "download_url": "/api/system/rainmeter-widget/download",
        "skins": RAINMETER_SKINS,
    }


def install_rainmeter_widget() -> dict[str, Any]:
    st = get_rainmeter_status()
    if not st["is_windows"]:
        return {
            "ok": False,
            "error": "Direct Rainmeter install runs on Windows. Use Download Skins (.zip) to copy them to your Windows PC.",
        }
    src_dir = _rainmeter_src_dir()
    inst_dir = _rainmeter_install_dir()
    if not src_dir.is_dir():
        return {"ok": False, "error": f"Rainmeter bundle missing at {src_dir}"}
    inst_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src_dir, inst_dir, dirs_exist_ok=True)
    updated = get_rainmeter_status()
    updated["ok"] = True
    updated["message"] = (
        f"Installed LifeLedger Rainmeter skins to {inst_dir}! "
        "Open Rainmeter → Refresh all → load Dashboard or BottomBar."
    )
    return updated


def uninstall_rainmeter_widget() -> dict[str, Any]:
    st = get_rainmeter_status()
    inst_dir = _rainmeter_install_dir()
    if inst_dir.is_dir():
        shutil.rmtree(inst_dir, ignore_errors=True)
    updated = get_rainmeter_status()
    updated["ok"] = True
    updated["message"] = "Removed LifeLedger Rainmeter skins."
    return updated


def build_rainmeter_zip_bytes() -> bytes:
    src_dir = _rainmeter_src_dir()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(src_dir.rglob("*")):
            if p.is_file():
                arc = Path("LifeLedger") / p.relative_to(src_dir)
                zf.writestr(str(arc).replace("\\", "/"), p.read_bytes())
        bat = PROJECT_ROOT.resolve() / "install-rainmeter-widget.bat"
        if bat.is_file():
            zf.writestr("install-rainmeter-widget.bat", bat.read_bytes())
    return buf.getvalue()


# ---------- Shared Live Summary Endpoint ----------

def _fmt_money(v: float, compact: bool = False) -> str:
    sign = "-" if v < 0 else ""
    a = abs(float(v or 0))
    if compact and a >= 10000:
        return f"{sign}${a / 1000.0:.1f}k"
    if compact and a >= 1000:
        return f"{sign}${a:,.0f}"
    return f"{sign}${a:,.2f}"


def compute_widget_summary(conn: sqlite3.Connection) -> dict[str, Any]:
    """Return a compact, fast live JSON snapshot for KDE Plasma 6 & Rainmeter widgets."""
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

    ci_row = conn.execute(
        "SELECT completed_at, mood_label FROM daily_checkins WHERE date = ? LIMIT 1",
        (today_iso,),
    ).fetchone()
    checkin_done = bool(ci_row and ci_row["completed_at"])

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

    # Pre-formatted strings kept in stable order for Rainmeter WebParser skins
    updated_str = dt.datetime.now().strftime("%H:%M:%S")
    bills_sum = f"{len(upcoming_bills)} ({_fmt_money(bills_week_total, True)})" if upcoming_bills else "None"
    meds_sum = f"{len(meds_due)} due" if meds_due else "All taken"
    tasks_sum = f"{len(reminders_due)} due" if reminders_due else "Clear"
    shift_sum = (
        f"{todays_shifts[0]['job_name']} {todays_shifts[0]['start_time']}-{todays_shifts[0]['end_time']}"
        if todays_shifts
        else "None"
    )
    checkin_sum = "Done" if checkin_done else "Pending"

    return {
        "ok": True,
        "app": "LifeLedger",
        "version": APP_VERSION,
        "date": today_iso,
        "updated_at": updated_str,
        "net_worth_fmt": _fmt_money(net_worth),
        "liquid_cash_fmt": _fmt_money(liquid_cash),
        "total_debt_fmt": _fmt_money(total_debt),
        "cashflow_fmt": f"+{_fmt_money(monthly_income, True)} / -{_fmt_money(monthly_expenses, True)}",
        "bills_summary": bills_sum,
        "meds_summary": meds_sum,
        "tasks_summary": tasks_sum,
        "shift_summary": shift_sum,
        "checkin_summary": checkin_sum,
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
