"""Cross-platform Autostart Manager for LifeLedger (Linux / KDE Plasma, Windows & macOS).

Supports three explicit modes:
- ``off``: Disabled — removes any LifeLedger autostart entry.
- ``background``: Silent background service (``app.py --no-browser``) on login so desktop
  notifications, auto-backups, Garmin sync, subscription auto-pay, and bank sync run even
  when the main window is closed.
- ``app``: Full desktop app window launch (``app.py``) automatically on login.

Zero external dependencies.
"""

from __future__ import annotations

import os
import shutil
import stat
import sys
from pathlib import Path
from typing import Any

from .db import PROJECT_ROOT

VALID_MODES = ("off", "background", "app")


def _autostart_paths() -> dict[str, Path]:
    if sys.platform.startswith("linux"):
        cfg = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
        auto_dir = cfg / "autostart"
        return {
            "background": auto_dir / "lifeledger-background.desktop",
            "app": auto_dir / "lifeledger-app.desktop",
        }
    if sys.platform == "win32":
        appdata = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
        startup_dir = appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
        return {
            "background": startup_dir / "LifeLedger Background.vbs",
            "app": startup_dir / "LifeLedger App.vbs",
        }
    if sys.platform == "darwin":
        agents = Path.home() / "Library" / "LaunchAgents"
        return {
            "background": agents / "com.lifeledger.background.plist",
            "app": agents / "com.lifeledger.app.plist",
        }
    return {
        "background": Path.home() / ".lifeledger-autostart-background",
        "app": Path.home() / ".lifeledger-autostart-app",
    }


def _autostart_target(mode: str = "background") -> Path:
    paths = _autostart_paths()
    return paths["app"] if mode == "app" else paths["background"]


def _detect_mode() -> str:
    paths = _autostart_paths()
    if paths["app"].is_file():
        return "app"
    if paths["background"].is_file():
        return "background"
    return "off"


def get_autostart_status() -> dict[str, Any]:
    paths = _autostart_paths()
    mode = _detect_mode()
    active_path = paths[mode] if mode in paths else paths["background"]
    return {
        "enabled": mode != "off",
        "mode": mode,
        "background_enabled": paths["background"].is_file(),
        "platform": sys.platform,
        "path": str(active_path),
        "background_path": str(paths["background"]),
        "app_path": str(paths["app"]),
        "supported": sys.platform.startswith("linux") or sys.platform in ("win32", "darwin"),
    }


def set_autostart_mode(mode: str) -> dict[str, Any]:
    norm = str(mode or "off").strip().lower()
    if norm in ("false", "0", "none", "disabled"):
        norm = "off"
    elif norm in ("true", "1", "bg", "silent"):
        norm = "background"
    elif norm in ("window", "full", "desktop", "gui"):
        norm = "app"
    if norm not in VALID_MODES:
        raise ValueError(f"Invalid autostart mode '{mode}'. Use 'off', 'background', or 'app'.")

    paths = _autostart_paths()
    # Always remove both entries first so switching modes never leaves duplicate launchers
    for p in paths.values():
        if p.is_file():
            try:
                p.unlink()
            except OSError:
                pass

    if norm == "off":
        return {
            "ok": True,
            "enabled": False,
            "mode": "off",
            "path": str(paths["background"]),
            "background_path": str(paths["background"]),
            "app_path": str(paths["app"]),
            "message": "Autostart disabled.",
        }

    is_bg = norm == "background"
    app_dir = PROJECT_ROOT.resolve()
    app_py = app_dir / "app.py"

    def _write_entry(entry_mode: str) -> Path:
        entry_is_bg = entry_mode == "background"
        tgt = paths[entry_mode]
        tgt.parent.mkdir(parents=True, exist_ok=True)
        extra_args = " --no-browser" if entry_is_bg else ""
        if sys.platform.startswith("linux"):
            py_bin = shutil.which("python3") or sys.executable
            icon_path = app_dir / "electron" / "icon.png"
            icon_val = str(icon_path) if icon_path.is_file() else "lifeledger"
            entry_name = "LifeLedger Background Service" if entry_is_bg else "LifeLedger"
            entry_comment = (
                "Runs LifeLedger silently for widgets, desktop notifications, sync & auto-backups"
                if entry_is_bg
                else "Launches LifeLedger desktop app window automatically on login"
            )
            wm_line = "" if entry_is_bg else "StartupWMClass=lifeledger\n"
            content = (
                "[Desktop Entry]\n"
                "Type=Application\n"
                f"Name={entry_name}\n"
                f"Comment={entry_comment}\n"
                f"Path={app_dir}\n"
                f'Exec="{py_bin}" "{app_py}"{extra_args}\n'
                f"Icon={icon_val}\n"
                "Terminal=false\n"
                f"{wm_line}"
                "X-KDE-autostart-after=panel\n"
                "X-GNOME-Autostart-enabled=true\n"
                "Categories=Office;Finance;\n"
            )
            tgt.write_text(content, encoding="utf-8")
            try:
                tgt.chmod(tgt.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            except OSError:
                pass
        elif sys.platform == "win32":
            pyw = shutil.which("pythonw") or sys.executable
            vbs_cmd = f'"{pyw}" "{app_py}"{extra_args}'.replace('"', '""')
            vbs = (
                'Set WshShell = CreateObject("WScript.Shell")\n'
                f'WshShell.CurrentDirectory = "{str(app_dir)}"\n'
                f'WshShell.Run "{vbs_cmd}", 0, False\n'
            )
            tgt.write_text(vbs, encoding="utf-8")
        elif sys.platform == "darwin":
            py_bin = shutil.which("python3") or sys.executable
            label = "com.lifeledger.background" if entry_is_bg else "com.lifeledger.app"
            arg_xml = (
                f"    <string>{py_bin}</string><string>{app_py}</string><string>--no-browser</string>\n"
                if entry_is_bg
                else f"    <string>{py_bin}</string><string>{app_py}</string>\n"
            )
            plist = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>{label}</string>
  <key>ProgramArguments</key><array>
{arg_xml}  </array>
  <key>WorkingDirectory</key><string>{app_dir}</string>
  <key>RunAtLoad</key><true/>
</dict></plist>
"""
            tgt.write_text(plist, encoding="utf-8")
        else:
            raise RuntimeError(f"Unsupported platform: {sys.platform}")
        return tgt

    # Always write the background service so widgets, alerts & sync stay alive even if the window closes.
    bg_target = _write_entry("background")
    target = bg_target if is_bg else _write_entry("app")

    label_msg = (
        "Background-only autostart enabled (widgets, notifications & sync, zero window)."
        if is_bg
        else "Full app + background autostart enabled (widgets, notifications & sync stay active even if the window closes)."
    )
    return {
        "ok": True,
        "enabled": True,
        "mode": norm,
        "background_enabled": True,
        "path": str(target),
        "background_path": str(paths["background"]),
        "app_path": str(paths["app"]),
        "message": f"{label_msg} ({target})",
    }


def set_autostart(enabled: bool) -> dict[str, Any]:
    """Backward-compatible boolean toggle (maps True -> 'background', False -> 'off')."""
    return set_autostart_mode("background" if enabled else "off")
