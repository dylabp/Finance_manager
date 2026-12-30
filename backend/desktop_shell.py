"""The real LifeLedger desktop window on Windows.

Why this exists: Windows pins whatever program owns the window. If LifeLedger runs inside a
generic ``electron.exe`` (or a Chrome/Edge ``--app`` window) the taskbar pin points at *that*
program, and after you close it, it reopens as plain Electron or a Chrome app instead of
LifeLedger. The fix is a program literally named ``LifeLedger.exe`` that needs no arguments
(it carries a tiny loader in ``resources/app`` that starts ``electron/main.js``), plus
shortcuts that carry the same AppUserModelID as the window.

This module is used by:
  * the release build (``installers/prepare_electron_runtime.py``), and
  * the app itself (Settings -> System -> Desktop setup) for zip / git installs that have no runtime.

Stdlib only. Imports from ``.db`` are lazy so the build script stays light.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

# One pinned Electron version. CI reads this line too (see .github/workflows/build-release.yml).
ELECTRON_VERSION = "44.13.3"
RUNTIME_DIRNAME = "electron-runtime"
EXE_NAME = "LifeLedger.exe"
LEGACY_EXE_NAME = "electron.exe"

_SHIM_INDEX_JS = r"""// LifeLedger loader. Starts ../../../electron/main.js (found by walking up), so code updates
// (git, zip, in-app updater) apply without rebuilding this runtime.
const path = require("path");
const fs = require("fs");
let dir = __dirname;
let target = null;
for (let i = 0; i < 6; i++) {
  const cand = path.join(dir, "electron", "main.js");
  if (fs.existsSync(cand)) { target = cand; break; }
  const up = path.dirname(dir);
  if (up === dir) break;
  dir = up;
}
if (target) {
  require(target);
} else {
  const { app, dialog } = require("electron");
  app.whenReady().then(() => {
    dialog.showErrorBox("%(product)s", "Could not find the %(product)s app files next to this program.\n\nRun the %(product)s installer again and choose Repair.");
    app.quit();
  });
}
"""


def prepare_runtime(
    runtime_dir: str | Path,
    *,
    exe_name: str = EXE_NAME,
    product: str = "LifeLedger",
    package_name: str = "lifeledger",
    version: str = "0.0.0",
    keep_original: bool = False,
) -> Path:
    """Turn an extracted Electron win32 folder into ``<exe_name>`` + loader. Returns the exe path.

    keep_original=True copies instead of renaming (used when the old electron.exe may be running).
    """
    rd = Path(runtime_dir)
    src = rd / LEGACY_EXE_NAME
    dst = rd / exe_name
    if not dst.is_file():
        if not src.is_file():
            raise FileNotFoundError(f"No {LEGACY_EXE_NAME} found in {rd}")
        if keep_original:
            shutil.copy2(src, dst)
        else:
            src.replace(dst)

    res = rd / "resources"
    res.mkdir(parents=True, exist_ok=True)
    default_app = res / "default_app.asar"
    if default_app.exists():
        try:
            default_app.unlink()
        except OSError:
            pass  # still fine: resources/app wins over default_app.asar

    app_dir = res / "app"
    app_dir.mkdir(parents=True, exist_ok=True)
    pkg = {"name": package_name, "productName": product, "version": version, "main": "index.js", "private": True}
    (app_dir / "package.json").write_text(json.dumps(pkg, indent=2) + "\n", encoding="utf-8")
    (app_dir / "index.js").write_text(_SHIM_INDEX_JS % {"product": product}, encoding="utf-8")
    return dst


# --------------------------------------------------------------------------- in-app installer

_JOB_LOCK = threading.Lock()
_JOB: dict[str, Any] = {"state": "idle", "message": "", "percent": 0, "started": 0.0}


def _root() -> Path:
    from .db import PROJECT_ROOT

    return PROJECT_ROOT.resolve()


def runtime_dir() -> Path:
    return _root() / RUNTIME_DIRNAME


def runtime_exe() -> Path | None:
    """The best bundled launcher on this machine: LifeLedger.exe, else a legacy electron.exe."""
    rd = runtime_dir()
    for name in (EXE_NAME, LEGACY_EXE_NAME):
        p = rd / name
        if p.is_file():
            return p
    return None


def get_status() -> dict[str, Any]:
    if sys.platform != "win32":
        # Windows-only feature: no filesystem lookups, nothing to poll.
        return {"platform": sys.platform, "supported": False, "installed": False, "legacy_runtime": False,
                "exe": "", "electron_version": ELECTRON_VERSION, "job": {}}
    exe = runtime_exe()
    with _JOB_LOCK:
        job = dict(_JOB)
    return {
        "platform": sys.platform,
        "supported": sys.platform == "win32",
        "installed": bool(exe and exe.name.lower() == EXE_NAME.lower()),
        "legacy_runtime": bool(exe and exe.name.lower() == LEGACY_EXE_NAME),
        "exe": str(exe) if exe else "",
        "electron_version": ELECTRON_VERSION,
        "job": job,
    }


def _set_job(state: str, message: str, percent: int | None = None) -> None:
    with _JOB_LOCK:
        _JOB["state"] = state
        _JOB["message"] = message
        if percent is not None:
            _JOB["percent"] = percent


def _http_get(url: str, timeout: int = 60) -> urllib.request.addinfourl:
    req = urllib.request.Request(url, headers={"User-Agent": "LifeLedger-DesktopSetup"})
    return urllib.request.urlopen(req, timeout=timeout)


def _expected_sha256(zip_name: str) -> str:
    url = f"https://github.com/electron/electron/releases/download/v{ELECTRON_VERSION}/SHASUMS256.txt"
    with _http_get(url, 30) as resp:
        text = resp.read().decode("utf-8", "replace")
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) == 2 and parts[1].lstrip("*") == zip_name:
            return parts[0].lower()
    raise RuntimeError("Could not find the download's checksum, so it was not installed.")


def _install_worker() -> None:
    try:
        from .db import APP_VERSION

        rd = runtime_dir()
        zip_name = f"electron-v{ELECTRON_VERSION}-win32-x64.zip"
        url = f"https://github.com/electron/electron/releases/download/v{ELECTRON_VERSION}/{zip_name}"

        # Old runtime (electron.exe) already there: just add the LifeLedger.exe loader next to it.
        if rd.is_dir() and (rd / LEGACY_EXE_NAME).is_file() and not (rd / EXE_NAME).is_file():
            _set_job("running", "Upgrading your existing window…", 50)
            prepare_runtime(rd, version=APP_VERSION, keep_original=True)
            _set_job("done", "LifeLedger.exe is ready.", 100)
            return

        _set_job("running", "Finding the official download…", 2)
        want = _expected_sha256(zip_name)

        tmp_root = Path(tempfile.mkdtemp(prefix="ll_shell_"))
        try:
            zpath = tmp_root / zip_name
            sha = hashlib.sha256()
            _set_job("running", "Downloading the desktop window (about 120 MB)…", 5)
            with _http_get(url, 60) as resp, zpath.open("wb") as out:
                total = int(resp.headers.get("Content-Length") or 0)
                got = 0
                while True:
                    chunk = resp.read(1024 * 256)
                    if not chunk:
                        break
                    out.write(chunk)
                    sha.update(chunk)
                    got += len(chunk)
                    if total:
                        _set_job("running", "Downloading the desktop window…", 5 + int(got * 80 / total))
            if sha.hexdigest().lower() != want:
                raise RuntimeError("The download did not match its checksum, so it was thrown away. Try again.")

            _set_job("running", "Unpacking…", 88)
            staged = tmp_root / "runtime"
            with zipfile.ZipFile(zpath) as zf:
                for info in zf.infolist():  # refuse path tricks
                    parts = Path(info.filename.replace("\\", "/")).parts
                    if ".." in parts or Path(info.filename).is_absolute():
                        raise RuntimeError("The download contained an unsafe path.")
                zf.extractall(staged)
            prepare_runtime(staged, version=APP_VERSION)

            _set_job("running", "Installing…", 95)
            if rd.exists():
                shutil.rmtree(rd, ignore_errors=True)
            shutil.move(str(staged), str(rd))
        finally:
            shutil.rmtree(tmp_root, ignore_errors=True)

        _set_job("done", "LifeLedger.exe is ready.", 100)
    except Exception as exc:  # noqa: BLE001 - show a plain message to the user
        _set_job("error", f"Could not install the desktop window: {exc}", 0)


def start_install() -> dict[str, Any]:
    if sys.platform != "win32":
        return {"ok": False, "message": "This is only needed on Windows."}
    with _JOB_LOCK:
        if _JOB["state"] == "running":
            return {"ok": True, "message": "Already installing…"}
        _JOB.update({"state": "running", "message": "Starting…", "percent": 0, "started": time.time()})
    threading.Thread(target=_install_worker, name="desktop-shell-install", daemon=True).start()
    return {"ok": True, "message": "Started."}
