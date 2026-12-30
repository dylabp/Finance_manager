"""Desktop Widgets Manager for LifeLedger — KDE Plasma 6 Suite (Linux) & Rainmeter (Windows).

Widget sources live in ``widgets/`` (older copies may still sit in the app root).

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

# Universal customizable widget field catalog shared across Linux KDE Plasma 6,
# Windows Rainmeter, and iPhone/iPad Scriptable widgets.
WIDGET_FIELD_CATALOG: list[dict[str, Any]] = [
    # Finance
    {"key": "net_worth", "label": "Net Worth", "short": "NW", "group": "Finance", "sensitive": True},
    {"key": "liquid_cash", "label": "Liquid Cash", "short": "CASH", "group": "Finance", "sensitive": True},
    {"key": "total_debt", "label": "Total Debt", "short": "DEBT", "group": "Finance", "sensitive": True},
    {"key": "cashflow", "label": "Monthly Cashflow", "short": "MO", "group": "Finance", "sensitive": True},
    {"key": "bills_week", "label": "Bills (7d)", "short": "BILLS", "group": "Finance", "sensitive": True},
    {"key": "goals_progress", "label": "Goals Saved", "short": "GOALS", "group": "Finance", "sensitive": True},
    # Running & Fitness
    {"key": "run_week_mi", "label": "Running (7d)", "short": "RUN 7D", "group": "Running", "sensitive": False},
    {"key": "run_month_mi", "label": "Running (Month)", "short": "RUN MO", "group": "Running", "sensitive": False},
    {"key": "run_last", "label": "Last Run", "short": "LAST RUN", "group": "Running", "sensitive": False},
    {"key": "run_streak", "label": "Run Streak", "short": "STREAK", "group": "Running", "sensitive": False},
    {"key": "run_shoe_top", "label": "Top Shoe Miles", "short": "SHOE", "group": "Running", "sensitive": False},
    # Disc Golf
    {"key": "dg_rounds_month", "label": "DG Rounds (30d)", "short": "DG 30D", "group": "Disc Golf", "sensitive": False},
    {"key": "dg_last_round", "label": "Last DG Round", "short": "LAST DG", "group": "Disc Golf", "sensitive": False},
    {"key": "dg_best_round", "label": "Best DG Round", "short": "BEST DG", "group": "Disc Golf", "sensitive": False},
    {"key": "dg_bag_count", "label": "Discs in Bag", "short": "BAG", "group": "Disc Golf", "sensitive": False},
    # Wellness & Health
    {"key": "meds_due", "label": "Meds Due", "short": "MEDS", "group": "Wellness", "sensitive": False},
    {"key": "sleep_last", "label": "Sleep (Latest)", "short": "SLEEP", "group": "Wellness", "sensitive": False},
    {"key": "hydration_today", "label": "Water Today", "short": "WATER", "group": "Wellness", "sensitive": False},
    {"key": "steps_today", "label": "Steps Today", "short": "STEPS", "group": "Wellness", "sensitive": False},
    {"key": "mood_today", "label": "Mood Today", "short": "MOOD", "group": "Wellness", "sensitive": False},
    {"key": "checkin_status", "label": "Daily Check-In", "short": "CHECK-IN", "group": "Wellness", "sensitive": False},
    # Tasks, School & Work
    {"key": "tasks_due", "label": "Tasks Due", "short": "TASKS", "group": "Tasks & Work", "sensitive": False},
    {"key": "assignments_due", "label": "Homework (7d)", "short": "SCHOOL", "group": "Tasks & Work", "sensitive": False},
    {"key": "shift_today", "label": "Shift Today", "short": "SHIFT", "group": "Tasks & Work", "sensitive": False},
    {"key": "spark_week", "label": "Gig Pay (7d)", "short": "GIG 7D", "group": "Tasks & Work", "sensitive": True},
    {"key": "due_total", "label": "Total Due Today", "short": "DUE", "group": "Tasks & Work", "sensitive": False},
]

_FIELD_BY_KEY = {f["key"]: f for f in WIDGET_FIELD_CATALOG}

WIDGET_PRESETS: dict[str, dict[str, Any]] = {
    "all_around": {
        "name": "All-Around",
        "title": "LifeLedger",
        "slots": ["net_worth", "liquid_cash", "checkin_status", "bills_week", "meds_due", "tasks_due", "run_week_mi", "dg_last_round", "shift_today"],
    },
    "finances": {
        "name": "Finances",
        "title": "LifeLedger Money",
        "slots": ["net_worth", "liquid_cash", "total_debt", "cashflow", "bills_week", "goals_progress", "tasks_due", "shift_today", "checkin_status"],
    },
    "running": {
        "name": "Running & Fitness",
        "title": "LifeLedger Running",
        "slots": ["run_week_mi", "run_month_mi", "run_last", "run_streak", "run_shoe_top", "sleep_last", "hydration_today", "steps_today", "checkin_status"],
    },
    "disc_golf": {
        "name": "Disc Golf",
        "title": "LifeLedger Disc Golf",
        "slots": ["dg_rounds_month", "dg_last_round", "dg_best_round", "dg_bag_count", "run_week_mi", "hydration_today", "tasks_due", "shift_today", "checkin_status"],
    },
    "wellness": {
        "name": "Health & Wellness",
        "title": "LifeLedger Wellness",
        "slots": ["meds_due", "sleep_last", "hydration_today", "steps_today", "mood_today", "checkin_status", "run_week_mi", "tasks_due", "assignments_due"],
    },
    "student_work": {
        "name": "School & Work",
        "title": "LifeLedger Daily",
        "slots": ["assignments_due", "tasks_due", "shift_today", "checkin_status", "mood_today", "meds_due", "bills_week", "liquid_cash", "spark_week"],
    },
}

DEFAULT_WIDGET_SLOTS = list(WIDGET_PRESETS["all_around"]["slots"])


def get_widget_config(conn: sqlite3.Connection) -> dict[str, Any]:
    """Read saved customizable widget slot configuration from SQLite settings."""
    rows = conn.execute(
        "SELECT key, value FROM settings WHERE key LIKE 'widget_%'"
    ).fetchall()
    s = {str(r["key"]): str(r["value"]) for r in rows}
    preset = s.get("widget_preset", "all_around")
    if preset != "custom" and preset not in WIDGET_PRESETS:
        preset = "all_around"
    slots: list[str] = []
    for i in range(1, 10):
        raw = s.get(f"widget_slot_{i}", DEFAULT_WIDGET_SLOTS[i - 1])
        slots.append(raw if raw in _FIELD_BY_KEY else DEFAULT_WIDGET_SLOTS[i - 1])
    return {
        "preset": preset,
        "title": (s.get("widget_title") or "LifeLedger").strip() or "LifeLedger",
        "hide_balances": s.get("widget_hide_balances", "false") == "true",
        "slots": slots,
    }


def save_widget_config(conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    """Persist widget preset, title, privacy flag, and 9 customizable field slots."""
    preset = str(payload.get("preset") or "").strip()
    if preset in WIDGET_PRESETS and "slots" not in payload:
        slots = list(WIDGET_PRESETS[preset]["slots"])
        title = str(payload.get("title") or WIDGET_PRESETS[preset]["title"]).strip()[:48] or "LifeLedger"
    else:
        raw_slots = payload.get("slots") if isinstance(payload.get("slots"), list) else []
        slots = []
        for i in range(9):
            k = str(raw_slots[i]).strip() if i < len(raw_slots) else DEFAULT_WIDGET_SLOTS[i]
            slots.append(k if k in _FIELD_BY_KEY else DEFAULT_WIDGET_SLOTS[i])
        if preset not in WIDGET_PRESETS:
            preset = "custom"
        title = str(payload.get("title") or "LifeLedger").strip()[:48] or "LifeLedger"
    hide_bal = bool(payload.get("hide_balances"))
    pairs = [
        ("widget_preset", preset),
        ("widget_title", title),
        ("widget_hide_balances", "true" if hide_bal else "false"),
    ]
    for i, k in enumerate(slots, start=1):
        pairs.append((f"widget_slot_{i}", k))
    for k, v in pairs:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (k, v),
        )
    conn.commit()
    return get_widget_config(conn)

def _widget_dir(name: str) -> Path:
    """Widget source folder: widgets/<name>, falling back to the old root location."""
    root = PROJECT_ROOT.resolve()
    new = root / "widgets" / name
    old = root / name
    return old if (not new.is_dir() and old.is_dir()) else new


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
        src_dir = _widget_dir(spec["dir"])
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
        "install_script": str(PROJECT_ROOT.resolve() / "scripts" / "install-kde-widget.sh"),
        "api_url": "/api/widget/summary",
        "widgets": items,
    }


def _install_single_kde(kpkg: str, spec: dict[str, str]) -> dict[str, Any]:
    src_dir = _widget_dir(spec["dir"])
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
        return {"ok": False, "error": "kpackagetool6 was not found. Make sure KDE Plasma 6 is installed, or run scripts/install-kde-widget.sh."}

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
    return _widget_dir("rainmeter-widget")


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
        "install_script": str(PROJECT_ROOT.resolve() / "scripts" / "install-rainmeter-widget.bat"),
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
        bat = PROJECT_ROOT.resolve() / "scripts" / "install-rainmeter-widget.bat"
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

    from .analytics import NOT_INVESTMENT_FLOW_SQL  # same totals as the app: no transfers, no brokerage-internal activity
    month_row = conn.execute(
        """SELECT
             COALESCE(SUM(CASE WHEN type IN ('income', 'deposit', 'refund') THEN ABS(amount) ELSE 0 END), 0) AS inc,
             COALESCE(SUM(CASE WHEN type IN ('expense', 'payment') THEN ABS(amount) ELSE 0 END), 0) AS exp
           FROM transactions
           WHERE COALESCE(is_transfer, 0) = 0 AND """ + NOT_INVESTMENT_FLOW_SQL + """
             AND date >= ? AND date <= ?""",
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

    # ---- Optional domain stats (Running, Disc Golf, Wellness, Goals, Spark) ----
    week_ago_iso = (today - dt.timedelta(days=6)).isoformat()
    month_ago_iso = (today - dt.timedelta(days=29)).isoformat()

    run_week_mi = 0.0
    run_month_mi = 0.0
    run_last_str = "None"
    run_streak = 0
    run_shoe_str = "None"
    try:
        rw = conn.execute("SELECT COALESCE(SUM(distance_mi), 0) FROM runs WHERE date >= ? AND date <= ?", (week_ago_iso, today_iso)).fetchone()
        run_week_mi = round(float(rw[0] or 0), 2)
        rm_r = conn.execute("SELECT COALESCE(SUM(distance_mi), 0) FROM runs WHERE date >= ? AND date <= ?", (month_start_iso, today_iso)).fetchone()
        run_month_mi = round(float(rm_r[0] or 0), 2)
        lr = conn.execute("SELECT date, distance_mi, duration_sec, pace_sec_per_mi FROM runs ORDER BY date DESC, id DESC LIMIT 1").fetchone()
        if lr:
            dmi = float(lr["distance_mi"] or 0)
            psec = int(lr["pace_sec_per_mi"] or 0)
            pace_txt = f" @{psec // 60}:{psec % 60:02d}" if psec > 0 else ""
            run_last_str = f"{dmi:.1f} mi{pace_txt}"
        run_dates = {str(r[0]) for r in conn.execute("SELECT DISTINCT date FROM runs WHERE date >= ? ORDER BY date DESC", ((today - dt.timedelta(days=90)).isoformat(),)).fetchall()}
        cur_d = today if today_iso in run_dates else (today - dt.timedelta(days=1))
        while cur_d.isoformat() in run_dates:
            run_streak += 1
            cur_d -= dt.timedelta(days=1)
        sh = conn.execute(
            """SELECT s.name, COALESCE(s.initial_miles, 0) + COALESCE(SUM(r.distance_mi), 0) AS total_mi, COALESCE(s.max_miles, 400) AS max_mi
               FROM running_shoes s LEFT JOIN runs r ON r.shoe_id = s.id
               WHERE COALESCE(LOWER(s.status), 'active') != 'retired'
               GROUP BY s.id ORDER BY total_mi DESC LIMIT 1"""
        ).fetchone()
        if sh:
            run_shoe_str = f"{str(sh['name'] or 'Shoe')[:14]} {float(sh['total_mi'] or 0):.0f}mi"
    except Exception:
        pass

    dg_rounds_30 = 0
    dg_last_str = "None"
    dg_best_str = "None"
    dg_bag_cnt = 0
    try:
        dg_rounds_30 = int(conn.execute("SELECT COUNT(*) FROM disc_golf_rounds WHERE date >= ? AND COALESCE(exclude_from_stats, 0) = 0", (month_ago_iso,)).fetchone()[0] or 0)
        dg_bag_cnt = int(conn.execute("SELECT COUNT(*) FROM disc_golf_discs WHERE COALESCE(LOWER(status), 'in_bag') IN ('in_bag', 'bag', 'active')").fetchone()[0] or 0)
        dl = conn.execute(
            """SELECT r.course_name, r.course_par, s.total_score
               FROM disc_golf_rounds r
               JOIN disc_golf_scores s ON s.round_id = r.id AND COALESCE(s.is_me, 0) = 1
               WHERE COALESCE(r.exclude_from_stats, 0) = 0
               ORDER BY r.date DESC, r.id DESC LIMIT 1"""
        ).fetchone()
        if dl:
            diff = int(dl["total_score"] or 0) - int(dl["course_par"] or 54)
            diff_s = "E" if diff == 0 else (f"+{diff}" if diff > 0 else str(diff))
            dg_last_str = f"{diff_s} ({str(dl['course_name'] or '')[:10]})".strip()
        dbest = conn.execute(
            """SELECT MIN(s.total_score - r.course_par) AS best_diff
               FROM disc_golf_rounds r
               JOIN disc_golf_scores s ON s.round_id = r.id AND COALESCE(s.is_me, 0) = 1
               WHERE COALESCE(r.exclude_from_stats, 0) = 0 AND r.course_par > 0"""
        ).fetchone()
        if dbest and dbest["best_diff"] is not None:
            bd = int(dbest["best_diff"])
            dg_best_str = "E" if bd == 0 else (f"+{bd}" if bd > 0 else str(bd))
    except Exception:
        pass

    sleep_str = "—"
    water_str = "—"
    steps_str = "—"
    try:
        wd = conn.execute("SELECT sleep_hours, water_oz, steps FROM wellness_daily WHERE date = ? LIMIT 1", (today_iso,)).fetchone()
        if wd:
            if wd["sleep_hours"]:
                sleep_str = f"{float(wd['sleep_hours']):.1f}h"
            if wd["water_oz"]:
                water_str = f"{int(round(float(wd['water_oz'])))} oz"
            if wd["steps"]:
                steps_str = f"{int(wd['steps']):,}"
        if sleep_str == "—":
            wprev = conn.execute("SELECT sleep_hours FROM wellness_daily WHERE sleep_hours > 0 ORDER BY date DESC LIMIT 1").fetchone()
            if wprev and wprev["sleep_hours"]:
                sleep_str = f"{float(wprev['sleep_hours']):.1f}h"
    except Exception:
        pass

    goals_str = "None"
    try:
        gr = conn.execute("SELECT COALESCE(SUM(current_amount), 0) AS cur, COALESCE(SUM(target_amount), 0) AS tgt FROM goals").fetchone()
        if gr and float(gr["tgt"] or 0) > 0:
            pct = int(round((float(gr["cur"] or 0) / float(gr["tgt"])) * 100))
            goals_str = f"{pct}% ({_fmt_money(float(gr['cur'] or 0), True)})"
    except Exception:
        pass

    spark_week_str = "$0"
    try:
        sr = conn.execute(
            "SELECT COALESCE(SUM(COALESCE(base_pay, 0) + COALESCE(tips, 0) + COALESCE(incentives, 0)), 0) FROM spark_entries WHERE week_end >= ?",
            (week_ago_iso,),
        ).fetchone()
        spark_week_str = _fmt_money(float(sr[0] or 0), True)
    except Exception:
        pass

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
    mood_str = str((ci_row["mood_label"] if ci_row else "") or "—")

    wcfg = get_widget_config(conn)
    hide_bal = bool(wcfg["hide_balances"])
    mask = lambda txt: "••••" if hide_bal else txt

    field_values: dict[str, str] = {
        "net_worth": mask(_fmt_money(net_worth)),
        "liquid_cash": mask(_fmt_money(liquid_cash)),
        "total_debt": mask(_fmt_money(total_debt)),
        "cashflow": mask(f"+{_fmt_money(monthly_income, True)} / -{_fmt_money(monthly_expenses, True)}"),
        "bills_week": mask(bills_sum) if upcoming_bills else "None",
        "goals_progress": mask(goals_str) if goals_str != "None" else "None",
        "run_week_mi": f"{run_week_mi:.1f} mi",
        "run_month_mi": f"{run_month_mi:.1f} mi",
        "run_last": run_last_str,
        "run_streak": f"{run_streak}d",
        "run_shoe_top": run_shoe_str,
        "dg_rounds_month": f"{dg_rounds_30} rnd",
        "dg_last_round": dg_last_str,
        "dg_best_round": dg_best_str,
        "dg_bag_count": f"{dg_bag_cnt} discs",
        "meds_due": meds_sum,
        "sleep_last": sleep_str,
        "hydration_today": water_str,
        "steps_today": steps_str,
        "mood_today": mood_str,
        "checkin_status": checkin_sum,
        "tasks_due": tasks_sum,
        "assignments_due": f"{asgn_count} due" if asgn_count else "Clear",
        "shift_today": shift_sum,
        "spark_week": mask(spark_week_str),
        "due_total": f"{due_count} due" if due_count else "All clear",
    }

    fields_map: dict[str, dict[str, Any]] = {}
    for fdef in WIDGET_FIELD_CATALOG:
        k = fdef["key"]
        fields_map[k] = {
            "key": k,
            "label": fdef["label"],
            "short": fdef["short"],
            "group": fdef["group"],
            "sensitive": bool(fdef["sensitive"]),
            "value": field_values.get(k, "—"),
        }

    resolved_slots: list[dict[str, Any]] = []
    flat_slots: dict[str, str] = {}
    for idx, skey in enumerate(wcfg["slots"], start=1):
        fd = fields_map.get(skey) or fields_map["net_worth"]
        resolved_slots.append({
            "slot": idx,
            "key": fd["key"],
            "label": fd["label"],
            "short": fd["short"],
            "group": fd["group"],
            "sensitive": fd["sensitive"],
            "value": fd["value"],
        })
        flat_slots[f"slot{idx}_label"] = str(fd["short"])
        flat_slots[f"slot{idx}_value"] = str(fd["value"]).replace('"', "'")

    out: dict[str, Any] = {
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
        "widget_title": wcfg["title"].replace('"', "'"),
        "widget_preset": wcfg["preset"],
        "widget_hide_balances": hide_bal,
        **flat_slots,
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
        "slots": resolved_slots,
        "fields": fields_map,
    }
    return out
