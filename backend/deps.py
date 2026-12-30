"""Runtime dependency inspection & post-install setup for LifeLedger Desktop.

Checks Python 3, pip, Git CLI, optional requirements.txt packages, and native
Electron runtime. Allows installing missing items right from Settings even after
initial install.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REQUIREMENTS_FILE = PROJECT_ROOT / "requirements.txt"


def _detect_pkg_manager() -> str:
    if os.name == "nt":
        return "winget" if shutil.which("winget") else ""
    for pm in ("apt-get", "pacman", "dnf", "yum", "zypper", "apk", "brew"):
        if shutil.which(pm):
            return pm
    return ""


def _run(cmd: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    kw: dict[str, Any] = {"capture_output": True, "text": True, "timeout": timeout}
    if os.name == "nt":
        kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return subprocess.run(cmd, **kw)


def _find_git_bin() -> str | None:
    found = shutil.which("git")
    if found:
        return found
    if os.name == "nt":
        for p in (
            r"C:\Program Files\Git\cmd\git.exe",
            r"C:\Program Files\Git\bin\git.exe",
            r"C:\Program Files (x86)\Git\cmd\git.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Git\cmd\git.exe"),
        ):
            if p and os.path.isfile(p):
                return p
    return None


def _find_electron() -> str | None:
    env_p = os.environ.get("PULSE_ELECTRON")
    if env_p and os.path.isfile(env_p):
        return env_p
    for exe_name in (("LifeLedger.exe", "electron.exe") if os.name == "nt" else ()):
        local_win = PROJECT_ROOT / "electron-runtime" / exe_name
        if local_win.is_file():
            return str(local_win)
    found = shutil.which("electron")
    if found:
        return found
    for cand in sorted(Path("/usr/lib").glob("electron*/electron")):
        if cand.is_file():
            return str(cand)
    return None


def _short_err(res: subprocess.CompletedProcess[str], fallback: str) -> str:
    raw = (res.stderr or res.stdout or fallback).strip()
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    return " | ".join(lines[:3])[:280] if lines else fallback


def _git_install_hint(pm: str) -> str:
    if os.name == "nt":
        return "winget install -e --id Git.Git"
    return {
        "apt-get": "sudo apt-get update && sudo apt-get install -y git",
        "pacman": "sudo pacman -S --noconfirm git",
        "dnf": "sudo dnf install -y git",
        "yum": "sudo yum install -y git",
        "zypper": "sudo zypper install -y git",
        "apk": "sudo apk add git",
        "brew": "brew install git",
    }.get(pm, "Install git via your OS package manager or https://git-scm.com")


def _active_requirements() -> list[str]:
    if not REQUIREMENTS_FILE.is_file():
        return []
    out: list[str] = []
    for ln in REQUIREMENTS_FILE.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = ln.strip()
        if s and not s.startswith("#") and re.match(r"^[A-Za-z0-9]", s):
            out.append(s)
    return out


def _check_pip() -> tuple[bool, str]:
    try:
        res = _run([sys.executable, "-m", "pip", "--version"], timeout=10)
        if res.returncode == 0:
            first = (res.stdout or "").strip().splitlines()[0] if (res.stdout or "").strip() else "pip ok"
            parts = first.split()
            ver = parts[1] if len(parts) > 1 else first
            return True, ver
    except Exception:
        pass
    return False, ""


def get_dependency_status() -> dict[str, Any]:
    pm = _detect_pkg_manager()
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    py_ok = sys.version_info >= (3, 10)
    pip_ok, pip_ver = _check_pip()
    git_bin = _find_git_bin()
    git_ver = ""
    if git_bin:
        try:
            gres = _run([git_bin, "--version"], timeout=8)
            if gres.returncode == 0:
                git_ver = (gres.stdout or "").strip().replace("git version ", "")
        except Exception:
            git_ver = "installed"
    el_bin = _find_electron()
    req_lines = _active_requirements()

    items = [
        {
            "id": "python",
            "label": "Python 3 Runtime",
            "required": True,
            "installed": py_ok,
            "version": py_ver,
            "detail": sys.executable,
            "can_install": False,
            "install_cmd": "winget install -e --id Python.Python.3.12" if os.name == "nt" else "Install Python 3.10+ via OS package manager",
        },
        {
            "id": "pip",
            "label": "pip (Python Package Installer)",
            "required": False,
            "installed": pip_ok,
            "version": pip_ver,
            "detail": "Ready for optional Python libraries" if pip_ok else "Optional (core app runs on pure stdlib)",
            "can_install": not pip_ok,
            "install_cmd": f"{sys.executable} -m ensurepip --upgrade",
        },
        {
            "id": "git",
            "label": "Git CLI (Branch Switch & Rollback)",
            "required": False,
            "installed": bool(git_bin),
            "version": git_ver,
            "detail": git_bin or "Not found in PATH (Direct Cloud update still works)",
            "can_install": not bool(git_bin),
            "install_cmd": _git_install_hint(pm),
        },
        {
            "id": "electron",
            "label": "Electron Desktop Shell (Optional)",
            "required": False,
            "installed": bool(el_bin),
            "version": "detected" if el_bin else "",
            "detail": el_bin or "Using browser standalone app mode (works great!)",
            "can_install": False,
            "install_cmd": "Install electron or use Portable release with electron-runtime/",
        },
    ]

    if req_lines:
        items.append({
            "id": "requirements",
            "label": "Optional Desktop Packages (requirements.txt)",
            "required": False,
            "installed": False,
            "version": f"{len(req_lines)} pkg(s)",
            "detail": ", ".join(req_lines[:4]),
            "can_install": True,
            "install_cmd": f"{sys.executable} -m pip install --user -r requirements.txt",
        })

    missing = [it["id"] for it in items if not it["installed"] and it["can_install"]]
    return {
        "ok": True,
        "platform": sys.platform,
        "is_windows": os.name == "nt",
        "pkg_manager": pm,
        "requirements_active": bool(req_lines),
        "items": items,
        "missing": missing,
        "all_ready": len(missing) == 0,
    }


def _install_pip() -> dict[str, Any]:
    ok, ver = _check_pip()
    if ok:
        return {"ok": True, "target": "pip", "message": f"pip {ver} is already installed."}
    try:
        res = _run([sys.executable, "-m", "ensurepip", "--upgrade"], timeout=90)
        if res.returncode == 0:
            ok2, ver2 = _check_pip()
            if ok2:
                return {"ok": True, "target": "pip", "message": f"pip {ver2} installed!"}
        return {"ok": False, "target": "pip", "message": _short_err(res, "Could not install pip automatically. Run 'scripts/install-app.sh' or install python3-pip.")}
    except Exception as exc:
        return {"ok": False, "target": "pip", "message": f"pip install failed: {exc}"}


def _install_git() -> dict[str, Any]:
    existing = _find_git_bin()
    if existing:
        return {"ok": True, "target": "git", "message": f"Git CLI is already installed ({existing})."}
    pm = _detect_pkg_manager()
    if os.name == "nt":
        if pm != "winget":
            return {"ok": False, "target": "git", "message": "winget not found. Download Git from https://git-scm.com/download/win or run scripts\\install-app.bat."}
        try:
            res = _run([pm, "install", "--id", "Git.Git", "-e", "--source", "winget", "--accept-package-agreements", "--accept-source-agreements", "--silent"], timeout=240)
            found = _find_git_bin()
            if found:
                return {"ok": True, "target": "git", "message": f"Git CLI installed at {found}!"}
            return {"ok": False, "target": "git", "message": _short_err(res, "winget finished but git.exe wasn't detected yet. Restart LifeLedger.")}
        except Exception as exc:
            return {"ok": False, "target": "git", "message": f"Could not run winget: {exc}"}

    is_root = hasattr(os, "geteuid") and os.geteuid() == 0
    prefix: list[str] = []
    if not is_root:
        if pm == "brew":
            prefix = []
        elif shutil.which("sudo"):
            try:
                ck = _run(["sudo", "-n", "true"], timeout=5)
                if ck.returncode == 0:
                    prefix = ["sudo", "-n"]
                else:
                    return {"ok": False, "target": "git", "manual_cmd": _git_install_hint(pm), "message": f"Needs admin password. Run in terminal: {_git_install_hint(pm)}"}
            except Exception:
                return {"ok": False, "target": "git", "manual_cmd": _git_install_hint(pm), "message": f"Run in terminal: {_git_install_hint(pm)}"}
        else:
            return {"ok": False, "target": "git", "manual_cmd": _git_install_hint(pm), "message": f"Run in terminal: {_git_install_hint(pm)}"}

    cmds = {
        "apt-get": [prefix + ["apt-get", "update", "-y"], prefix + ["apt-get", "install", "-y", "git"]],
        "pacman": [prefix + ["pacman", "-Sy", "--noconfirm", "git"]],
        "dnf": [prefix + ["dnf", "install", "-y", "git"]],
        "yum": [prefix + ["yum", "install", "-y", "git"]],
        "zypper": [prefix + ["zypper", "--non-interactive", "install", "git"]],
        "apk": [prefix + ["apk", "add", "--no-cache", "git"]],
        "brew": [["brew", "install", "git"]],
    }.get(pm)
    if not cmds:
        return {"ok": False, "target": "git", "manual_cmd": _git_install_hint(pm), "message": "No supported package manager detected. Install Git manually."}
    try:
        for cmd in cmds:
            res = _run(cmd, timeout=180)
            if res.returncode != 0:
                return {"ok": False, "target": "git", "manual_cmd": _git_install_hint(pm), "message": _short_err(res, "Package install failed.")}
    except Exception as exc:
        return {"ok": False, "target": "git", "manual_cmd": _git_install_hint(pm), "message": str(exc)}
    found = _find_git_bin()
    return {"ok": bool(found), "target": "git", "message": f"Git CLI installed at {found}!" if found else "Git install ran; click Recheck or restart."}


def _install_requirements() -> dict[str, Any]:
    reqs = _active_requirements()
    if not reqs:
        return {"ok": True, "target": "requirements", "message": "No external packages required — LifeLedger Desktop runs on pure Python stdlib!"}
    pip_ok, _ = _check_pip()
    if not pip_ok:
        pr = _install_pip()
        if not pr.get("ok"):
            return {"ok": False, "target": "requirements", "message": "pip is required first. " + pr.get("message", "")}
    in_venv = getattr(sys, "base_prefix", sys.prefix) != sys.prefix
    args = [sys.executable, "-m", "pip", "install"]
    if not in_venv:
        args.append("--user")
    args.extend(["-r", str(REQUIREMENTS_FILE)])
    try:
        res = _run(args, timeout=240)
        if res.returncode != 0:
            return {"ok": False, "target": "requirements", "message": _short_err(res, "pip install failed.")}
        return {"ok": True, "target": "requirements", "message": "Installed requirements.txt packages!"}
    except Exception as exc:
        return {"ok": False, "target": "requirements", "message": str(exc)}


def install_dependency(target: str = "all") -> dict[str, Any]:
    t = str(target or "all").strip().lower()
    if t == "pip":
        return {**_install_pip(), "status": get_dependency_status()}
    if t == "git":
        return {**_install_git(), "status": get_dependency_status()}
    if t == "requirements":
        return {**_install_requirements(), "status": get_dependency_status()}
    if t == "all":
        st = get_dependency_status()
        results = []
        for mid in st["missing"]:
            if mid == "pip":
                results.append(_install_pip())
            elif mid == "git":
                results.append(_install_git())
            elif mid == "requirements":
                results.append(_install_requirements())
        if not results:
            return {"ok": True, "target": "all", "message": "All dependencies are already installed!", "results": [], "status": st}
        summary = " • ".join(str(r.get("message") or "") for r in results if r.get("message"))
        return {"ok": all(r.get("ok") for r in results), "target": "all", "message": summary[:420], "results": results, "status": get_dependency_status()}
    return {"ok": False, "target": t, "message": f"Unknown dependency target: {t}", "status": get_dependency_status()}
