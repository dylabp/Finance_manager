"""Cross-platform Background Autostart Manager for LifeLedger (KDE Plasma / Linux & Windows).

Starts `app.py --no-browser` silently on login so desktop notifications & auto-backups run
even when the main window is closed. Zero external dependencies.
"""

from __future__ import annotations

import os
import shutil
import stat
import sys
from pathlib import Path
from typing import Any

from .db import PROJECT_ROOT


def _autostart_target() -> Path:
    if sys.platform.startswith("linux"):
        cfg = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
        return cfg / "autostart" / "lifeledger-background.desktop"
    if sys.platform == "win32":
        appdata = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
        return appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "LifeLedger Background.vbs"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "LaunchAgents" / "com.lifeledger.background.plist"
    return Path.home() / ".lifeledger-autostart"


def get_autostart_status() -> dict[str, Any]:
    target = _autostart_target()
    return {
        "enabled": target.is_file(),
        "platform": sys.platform,
        "path": str(target),
        "supported": sys.platform.startswith("linux") or sys.platform in ("win32", "darwin"),
    }


def set_autostart(enabled: bool) -> dict[str, Any]:
    target = _autostart_target()
    if not enabled:
        if target.is_file():
            target.unlink()
        return {"ok": True, "enabled": False, "path": str(target), "message": "Background autostart disabled."}

    app_dir = PROJECT_ROOT.resolve()
    app_py = app_dir / "app.py"
    target.parent.mkdir(parents=True, exist_ok=True)

    if sys.platform.startswith("linux"):
        py_bin = shutil.which("python3") or sys.executable
        icon_path = app_dir / "electron" / "icon.png"
        icon_val = str(icon_path) if icon_path.is_file() else "utilities-system-monitor"
        content = (
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=LifeLedger Background Service\n"
            "Comment=Runs LifeLedger silently for desktop notifications & auto-backups\n"
            f"Path={app_dir}\n"
            f"Exec=\"{py_bin}\" \"{app_py}\" --no-browser\n"
            f"Icon={icon_val}\n"
            "Terminal=false\n"
            "X-KDE-autostart-after=panel\n"
            "X-GNOME-Autostart-enabled=true\n"
            "Categories=Office;Finance;\n"
        )
        target.write_text(content, encoding="utf-8")
        try:
            target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        except OSError:
            pass
    elif sys.platform == "win32":
        pyw = shutil.which("pythonw") or sys.executable
        vbs_cmd = f'"{pyw}" "{app_py}" --no-browser'.replace('"', '""')
        vbs = (
            'Set WshShell = CreateObject("WScript.Shell")\n'
            f'WshShell.CurrentDirectory = "{str(app_dir)}"\n'
            f'WshShell.Run "{vbs_cmd}", 0, False\n'
        )
        target.write_text(vbs, encoding="utf-8")
    elif sys.platform == "darwin":
        py_bin = shutil.which("python3") or sys.executable
        plist = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.lifeledger.background</string>
  <key>ProgramArguments</key><array>
    <string>{py_bin}</string><string>{app_py}</string><string>--no-browser</string>
  </array>
  <key>WorkingDirectory</key><string>{app_dir}</string>
  <key>RunAtLoad</key><true/>
</dict></plist>
"""
        target.write_text(plist, encoding="utf-8")
    else:
        raise RuntimeError(f"Unsupported platform: {sys.platform}")

    return {"ok": True, "enabled": True, "path": str(target), "message": f"Background autostart enabled! ({target})"}
