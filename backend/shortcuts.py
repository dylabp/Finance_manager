"""Cross-platform Desktop & App Menu shortcut creator for LifeLedger.

Zero external dependencies — works on Linux (KDE Plasma / GNOME / CachyOS), Windows, and macOS.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

APP_NAME = "LifeLedger"
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _linux_desktop_dir() -> Path:
    if shutil.which("xdg-user-dir"):
        try:
            res = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=3)
            out = (res.stdout or "").strip()
            if res.returncode == 0 and out and Path(out).is_absolute():
                return Path(out)
        except Exception:
            pass
    return Path.home() / "Desktop"


def _create_linux_shortcuts(also_menu: bool = True) -> list[str]:
    app_dir = PROJECT_ROOT.resolve()
    run_sh = app_dir / "run.sh"
    app_py = app_dir / "app.py"
    xdg_data = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))

    # Install icons into XDG hicolor theme so KDE Plasma / Catppuccin / all icon themes resolve them cleanly
    icon_val = "utilities-system-monitor"
    icon_png = app_dir / "electron" / "icon.png"
    icon_svg = app_dir / "electron" / "icon.svg"
    hicolor = xdg_data / "icons" / "hicolor"
    try:
        if icon_png.is_file():
            dst = hicolor / "256x256" / "apps" / "lifeledger.png"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(icon_png, dst)
            icon_val = "lifeledger"
        if icon_svg.is_file():
            dst = hicolor / "scalable" / "apps" / "lifeledger.svg"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(icon_svg, dst)
            icon_val = "lifeledger"
    except OSError:
        if icon_png.is_file():
            icon_val = str(icon_png)

    # Ensure scripts are executable
    for f in (run_sh, app_py):
        if f.is_file():
            try:
                f.chmod(f.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            except OSError:
                pass

    entry = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_NAME}\n"
        "Comment=Personal Life Hub — Finance, Work, School, Health & Hobbies\n"
        f"Path={app_dir}\n"
        f"Exec=\"{run_sh}\"\n"
        f"TryExec={run_sh}\n"
        f"Icon={icon_val}\n"
        "StartupWMClass=lifeledger\n"
        "StartupNotify=true\n"
        "X-KDE-StartupNotify=true\n"
        "Terminal=false\n"
        "Categories=Office;Finance;\n"
    )

    created: list[str] = []
    targets: list[Path] = [_linux_desktop_dir() / "lifeledger.desktop"]
    if also_menu:
        targets.append(xdg_data / "applications" / "lifeledger.desktop")

    for target in targets:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(entry, encoding="utf-8")
        try:
            target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        except OSError:
            pass
        if shutil.which("gio"):
            try:
                subprocess.run(["gio", "set", str(target), "metadata::trusted", "true"], capture_output=True, timeout=3)
            except Exception:
                pass
        created.append(str(target))

    if also_menu and shutil.which("update-desktop-database"):
        try:
            subprocess.run(["update-desktop-database", str(xdg_data / "applications")], capture_output=True, timeout=5)
        except Exception:
            pass
    if shutil.which("gtk-update-icon-cache"):
        try:
            subprocess.run(["gtk-update-icon-cache", "-f", "-t", str(hicolor)], capture_output=True, timeout=5)
        except Exception:
            pass
    for syscoca in ("kbuildsycoca6", "kbuildsycoca5"):
        if shutil.which(syscoca):
            try:
                subprocess.run([syscoca, "--noincremental"], capture_output=True, timeout=8)
                break
            except Exception:
                pass

    return created


def _create_windows_shortcut() -> list[str]:
    app_dir = PROJECT_ROOT.resolve()
    run_bat = app_dir / "run.bat"
    if not run_bat.is_file():
        raise FileNotFoundError(f"Could not find {run_bat}")

    # Escape single quotes for PowerShell single-quoted literals
    def _ps(s: str) -> str:
        return s.replace("'", "''")

    icon_ico = app_dir / "electron" / "icon.ico"
    icon_line = f"$Shortcut.IconLocation = '{_ps(str(icon_ico))},0'; " if icon_ico.is_file() else ""

    ps_script = (
        "$WshShell = New-Object -ComObject WScript.Shell; "
        "$Desktop = [Environment]::GetFolderPath('Desktop'); "
        "$Programs = [Environment]::GetFolderPath('Programs'); "
        "$Targets = @((Join-Path $Desktop '" + _ps(APP_NAME) + ".lnk'), (Join-Path $Programs '" + _ps(APP_NAME) + ".lnk')); "
        "foreach ($LnkPath in $Targets) { "
        "$Shortcut = $WshShell.CreateShortcut($LnkPath); "
        f"$Shortcut.TargetPath = '{_ps(str(run_bat))}'; "
        f"$Shortcut.WorkingDirectory = '{_ps(str(app_dir))}'; "
        "$Shortcut.WindowStyle = 7; "
        f"{icon_line}"
        f"$Shortcut.Description = '{_ps(APP_NAME)}'; "
        "$Shortcut.Save(); "
        "Write-Output $LnkPath }"
    )
    shell = shutil.which("powershell") or shutil.which("pwsh") or "powershell"
    res = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command", ps_script], capture_output=True, text=True, timeout=15)
    if res.returncode != 0:
        raise RuntimeError((res.stderr or res.stdout or "PowerShell shortcut creation failed.").strip())
    out = [ln.strip() for ln in (res.stdout or "").splitlines() if ln.strip()]
    return out or [str(Path.home() / "Desktop" / f"{APP_NAME}.lnk")]


def _create_macos_shortcut() -> list[str]:
    app_dir = PROJECT_ROOT.resolve()
    target = Path.home() / "Desktop" / "LifeLedger.command"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"#!/usr/bin/env bash\ncd \"{app_dir}\"\n./run.sh\n", encoding="utf-8")
    try:
        target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass
    return [str(target)]


def create_desktop_shortcut(also_menu: bool = True) -> dict[str, Any]:
    """Create a Desktop shortcut (and Linux app-menu shortcut) pointing to this folder."""
    if sys.platform.startswith("linux"):
        created = _create_linux_shortcuts(also_menu=also_menu)
        msg = "Created Desktop & application menu shortcuts!" if also_menu else "Created Desktop shortcut!"
    elif sys.platform == "win32":
        created = _create_windows_shortcut()
        msg = "Created Windows Desktop shortcut (minimized console)!"
    elif sys.platform == "darwin":
        created = _create_macos_shortcut()
        msg = "Created macOS Desktop launcher!"
    else:
        raise RuntimeError(f"Unsupported platform: {sys.platform}")

    return {"ok": True, "platform": sys.platform, "created": created, "message": msg}
