#!/usr/bin/env python3
"""LifeLedger — Personal finance & life tracker for CachyOS Linux, Windows, and macOS.

Zero external dependencies (uses Python stdlib + SQLite).
Run: python3 app.py
"""

from __future__ import annotations

import argparse
import errno
import glob
import os
import shutil
import subprocess
import sys
import threading
import traceback
import urllib.request
import webbrowser
from pathlib import Path

from backend.db import DATA_DIR, DB_PATH, init_db
from backend.server import run_server

LOG_PATH = DATA_DIR / "pulse-finance.log"


def _log(msg: str) -> None:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(msg.rstrip() + "\n")
    except Exception:
        pass


def _find_electron() -> str | None:
    root = Path(__file__).resolve().parent
    env_bin = os.environ.get("PULSE_ELECTRON")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    # LifeLedger.exe = Electron with a built-in loader (Windows taskbar pins it as LifeLedger). electron.exe = older runtime.
    for rel in ("electron-runtime/LifeLedger.exe", "electron-runtime/electron.exe", "electron-runtime/electron"):
        bundled = root / rel
        if bundled.is_file():
            return str(bundled)
    on_path = shutil.which("electron")
    if on_path:
        return on_path
    if sys.platform.startswith("linux"):
        cands = sorted(glob.glob("/usr/lib/electron*/electron"), reverse=True)
        for c in cands:
            if os.access(c, os.X_OK):
                return c
    elif sys.platform == "win32":
        for env_key in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)"):
            base = os.environ.get(env_key)
            if base:
                for p in (Path(base) / "Programs" / "electron" / "electron.exe", Path(base) / "electron" / "electron.exe"):
                    if p.is_file():
                        return str(p)
    return None


def _find_app_mode_browser() -> list[str] | None:
    """Find Chromium-based browser supporting tabless standalone --app=URL window."""
    if sys.platform.startswith("linux"):
        for cmd in ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser", "brave", "brave-browser", "microsoft-edge-stable", "microsoft-edge"):
            found = shutil.which(cmd)
            if found:
                return [found]
    elif sys.platform == "win32":
        for exe in ("msedge.exe", "chrome.exe", "brave.exe"):
            found = shutil.which(exe)
            if found:
                return [found]
        for env_key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            base = os.environ.get(env_key)
            if not base:
                continue
            for rel in (
                r"Microsoft\Edge\Application\msedge.exe",
                r"Google\Chrome\Application\chrome.exe",
                r"BraveSoftware\Brave-Browser\Application\brave.exe",
            ):
                p = Path(base) / rel
                if p.is_file():
                    return [str(p)]
    elif sys.platform == "darwin":
        for app_path in (
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        ):
            if Path(app_path).is_file():
                return [app_path]
    return None


def _open_standalone(url: str, force_browser: bool = False) -> None:
    """Launch LifeLedger as a standalone window (Electron -> Chromium --app -> browser tab)."""
    root = Path(__file__).resolve().parent
    electron_dir = root / "electron"
    if not force_browser and (electron_dir / "main.js").is_file():
        electron_bin = _find_electron()
        if electron_bin:
            try:
                env = dict(os.environ)
                env["PULSE_APP_URL"] = url
                popen_kw: dict = dict(
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    env=env,
                    start_new_session=True,
                )
                if sys.platform == "win32":
                    popen_kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                cmd = [electron_bin] if Path(electron_bin).name.lower() == "lifeledger.exe" else [electron_bin, str(electron_dir)]
                subprocess.Popen(cmd, **popen_kw)
                return
            except Exception as exc:
                _log(f"Electron launch failed, falling back: {exc}")

    if not force_browser:
        browser_cmd = _find_app_mode_browser()
        if browser_cmd:
            try:
                extra = [f"--app={url}", "--window-size=1440,920", "--class=LifeLedger", "--no-first-run"]
                if sys.platform == "win32":
                    prof = DATA_DIR / "app_browser_profile"
                    prof.mkdir(parents=True, exist_ok=True)
                    extra.append(f"--user-data-dir={prof}")
                b_kw: dict = dict(
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                if sys.platform == "win32":
                    b_kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                subprocess.Popen(browser_cmd + extra, **b_kw)
                return
            except Exception as exc:
                _log(f"App-mode browser launch failed, falling back: {exc}")

    _open_browser(url)


def _open_browser(url: str) -> None:
    """Open URL reliably across Linux desktops (CachyOS/KDE/Wayland) and Windows."""
    try:
        if sys.platform.startswith("linux") and shutil.which("xdg-open"):
            subprocess.Popen(
                ["xdg-open", url],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return
    except Exception:
        pass
    try:
        webbrowser.open(url)
    except Exception as exc:
        _log(f"Browser open failed: {exc}")


def _is_pulse_running(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/api/meta", timeout=1.0) as resp:
            if resp.status == 200:
                body = resp.read().decode("utf-8", errors="ignore")
                return "account_types" in body
    except Exception:
        return False
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description="LifeLedger local web app")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8742, help="Port to listen on (default: 8742)")
    parser.add_argument("--no-browser", action="store_true", help="Do not automatically open the app window or browser")
    parser.add_argument("--browser", action="store_true", help="Open in a normal browser tab instead of standalone app mode")
    args = parser.parse_args()

    should_open = (not args.no_browser) and (not os.environ.get("PULSE_NO_BROWSER"))

    init_db(seed_demo_if_new=True)

    # Check if LifeLedger is already running on the target port
    primary_url = f"http://{args.host}:{args.port}"
    if _is_pulse_running(primary_url):
        msg = f"LifeLedger is already running at {primary_url}"
        print(msg)
        _log(msg)
        if should_open:
            _open_standalone(primary_url, force_browser=args.browser)
        return

    # Bind requested port, or fall back to the next free port if another app uses it
    server = None
    port = args.port
    for candidate in range(args.port, args.port + 15):
        try:
            server = run_server(args.host, candidate)
            port = candidate
            break
        except OSError as exc:
            if exc.errno in (errno.EADDRINUSE, 98, 10048):
                # If the background service is starting up concurrently at login, attach to it instead of drifting ports
                cand_url = f"http://{args.host}:{candidate}"
                import time as _t
                for _ in range(6):
                    if _is_pulse_running(cand_url):
                        msg = f"LifeLedger is already running at {cand_url}"
                        print(msg)
                        _log(msg)
                        if should_open:
                            _open_standalone(cand_url, force_browser=args.browser)
                        return
                    _t.sleep(0.25)
                continue
            raise
    if server is None:
        server = run_server(args.host, 0)
        port = server.server_address[1]

    url = f"http://{args.host}:{port}"
    print(f"LifeLedger running at {url}")
    print(f"Local SQLite database: {DB_PATH}")
    print("Press Ctrl+C to stop.")
    _log(f"Started LifeLedger at {url} (DB: {DB_PATH})")

    if should_open:
        threading.Timer(0.45, lambda: _open_standalone(url, force_browser=args.browser)).start()

    # Run a quiet once-per-day stock/crypto price refresh in the background (non-blocking)
    def _startup_auto_backup() -> None:
        try:
            from backend.auto_backup import run_auto_backup
            run_auto_backup(reason="auto", force=False)
        except Exception as exc:
            _log(f"Auto-backup skipped: {exc}")

    threading.Thread(target=_startup_auto_backup, daemon=True).start()

    def _startup_safe_repairs() -> None:
        try:
            from backend.auto_repair import run_safe_repairs
            from backend.db import get_conn
            with get_conn() as _c:
                run_safe_repairs(_c, source="startup")
        except Exception as exc:
            _log(f"Auto-repair skipped: {exc}")

    threading.Thread(target=_startup_safe_repairs, daemon=True).start()

    def _background_notifier_loop() -> None:
        import time
        from backend.db import get_settings
        from backend.notifier import check_and_send_notifications
        time.sleep(8)
        while True:
            try:
                check_and_send_notifications(force=False)
                mins = max(5, int(float(get_settings().get("notif_check_interval_mins") or 30)))
            except Exception as exc:
                _log(f"Notifier loop error: {exc}")
                mins = 30
            time.sleep(mins * 60)

    threading.Thread(target=_background_notifier_loop, daemon=True).start()
    def _bg_price_sync() -> None:
        try:
            from backend.db import get_conn
            from backend.prices import refresh_daily_prices
            with get_conn() as conn:
                res = refresh_daily_prices(conn, force=False)
                if res.get("updated_count"):
                    _log(f"Auto-updated {res['updated_count']} holding prices for {res['date']}")
        except Exception as exc:
            _log(f"Background price sync skipped: {exc}")

    threading.Thread(target=_bg_price_sync, daemon=True).start()

    # Quiet once-per-day Garmin Connect sync (runs only if toggled ON & connected)
    def _bg_garmin_sync() -> None:
        import time

        time.sleep(2.5)
        while True:
            try:
                from backend.db import get_conn
                from backend.garmin import sync_garmin

                with get_conn() as conn:
                    res = sync_garmin(conn, force=False)
                    if res.get("ok") and not res.get("skipped"):
                        _log(f"Garmin auto-sync: {res.get('status')}")
                    elif not res.get("ok") and not res.get("skipped"):
                        _log(f"Garmin auto-sync failed: {res.get('error')}")
            except Exception as exc:
                _log(f"Background Garmin sync skipped: {exc}")
            time.sleep(3600)  # re-check once per hour in case app stays open past midnight

    threading.Thread(target=_bg_garmin_sync, daemon=True).start()

    # Automatically pull due auto-pay subscriptions/bills on startup & once per hour
    def _bg_subscriptions_sync() -> None:
        import time

        time.sleep(1.0)
        while True:
            try:
                from backend.db import get_conn
                from backend.subscriptions import process_due_subscriptions

                with get_conn() as conn:
                    res = process_due_subscriptions(conn, force=False)
                    if res.get("charged_count"):
                        _log(f"Auto-paid {res['charged_count']} due subscription(s) totaling ${res['total_amount']:.2f}")
            except Exception as exc:
                _log(f"Background subscription auto-pay error: {exc}")
            time.sleep(3600)

    threading.Thread(target=_bg_subscriptions_sync, daemon=True).start()

    # Scheduled AI automations (daily/weekly/monthly). Does nothing unless the AI Assistant is on; the module is only
    # imported once it is, and a sleeping local model just means "try again at the next tick".
    def _bg_ai_automations() -> None:
        import time

        time.sleep(90.0)
        while True:
            try:
                from backend.db import get_conn, get_settings

                with get_conn() as conn:
                    st = get_settings(conn)
                    if st.get("feature_ai_assistant_enabled") == "true" or st.get("dev_ai_integration_enabled") == "true":
                        from backend import ai_integration

                        for r in ai_integration.run_due_automations(conn):
                            _log(f"AI automation {r['automation_id']}: " + ("done" if r.get("ok") else f"skipped ({r.get('error')})"))
            except Exception as exc:
                _log(f"Background AI automation error: {exc}")
            time.sleep(900)

    threading.Thread(target=_bg_ai_automations, daemon=True).start()

    # Teller.io automatic bank sync scheduler (dynamically rescheduled when refresh_hours changes)
    def _bg_teller_sync() -> None:
        from backend.db import get_conn
        from backend.teller_sync import get_reschedule_event, get_teller_config, sync_all_enabled

        ev = get_reschedule_event()
        first_run = True
        while True:
            try:
                cfg = get_teller_config()
                rh = int(cfg.get("refresh_hours", 6))
                if first_run:
                    first_run = False
                    ev.wait(timeout=4.0)
                    ev.clear()
                    cfg = get_teller_config()
                    rh = int(cfg.get("refresh_hours", 6))
                    if cfg.get("sync_on_launch", True):
                        with get_conn() as conn:
                            res = sync_all_enabled(conn, force=True)
                            if res.get("imported") or res.get("updated"):
                                _log(f"Teller launch sync: +{res['imported']} new, {res['updated']} updated, {res['matched_transfers']} transfer pair(s)")
                            elif res.get("errors"):
                                _log(f"Teller launch sync warning: {res['errors'][0].get('error')}")
                else:
                    if rh > 0:
                        with get_conn() as conn:
                            res = sync_all_enabled(conn, force=False)
                            if res.get("imported") or res.get("updated"):
                                _log(f"Teller auto-sync: +{res['imported']} new, {res['updated']} updated, {res['matched_transfers']} transfer pair(s)")
                            elif res.get("errors"):
                                _log(f"Teller auto-sync warning: {res['errors'][0].get('error')}")
                # Wait dynamically for refresh_hours (or forever when Manual Only = 0) until rescheduled
                timeout = (rh * 3600) if rh > 0 else None
                ev.wait(timeout=timeout)
                ev.clear()
            except Exception as exc:
                _log(f"Background Teller sync error: {exc}")
                ev.wait(timeout=300)
                ev.clear()

    threading.Thread(target=_bg_teller_sync, daemon=True).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down LifeLedger...")
    finally:
        server.server_close()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        tb = traceback.format_exc()
        _log(tb)
        print(tb, file=sys.stderr)
        sys.exit(1)
