#!/usr/bin/env python3
"""Create a clean shareable zip of LifeLedger (excluding your private data/ folder)."""

from __future__ import annotations

import argparse
import os
import stat
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_ZIP = ROOT / "lifeledger-portable.zip"
SKIP_DIRS = {"data", "__pycache__", ".git", ".github", "dist", "build", "electron-runtime"}
EXEC_FILES = {"run.sh", "install-app.sh", "install-shortcut.sh", "install-kde-widget.sh", "setup-garmin.sh", "app.py", "lifeledger.desktop", "Create Shortcut (Linux KDE Plasma).sh", "build_appimage.sh", "build_deb.sh", "build_arch_pkg.sh", "build_macos_dmg.sh"}


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the clean portable zip (never includes data/).")
    ap.add_argument("--runtime", help="folder to add as electron-runtime/ (a prepared Windows runtime with LifeLedger.exe)")
    ap.add_argument("--out", help="output zip name (default lifeledger-portable.zip)")
    args = ap.parse_args()
    out_zip = (ROOT / args.out) if args.out else OUT_ZIP
    runtime = Path(args.runtime).resolve() if args.runtime else None
    count = 0
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        if runtime and runtime.is_dir():
            for p in sorted(runtime.rglob("*")):
                if p.is_dir():
                    continue
                arcname = str(Path("pulse-finance") / "electron-runtime" / p.relative_to(runtime))
                zi = zipfile.ZipInfo.from_file(p, arcname=arcname)
                zi.compress_type = zipfile.ZIP_DEFLATED
                zf.writestr(zi, p.read_bytes())
                count += 1
        for p in sorted(ROOT.rglob("*")):
            if p.is_dir() or p == out_zip or p.suffix == ".zip":
                continue
            rel = p.relative_to(ROOT)
            if any(part in SKIP_DIRS for part in rel.parts) or rel.parts[0] == "plugins":  # private plugins folder (top level only; docs/plugins/ examples ship)
                continue
            if p.suffix in (".pyc", ".db", ".db-wal", ".db-shm"):
                continue
            arcname = str(Path("pulse-finance") / rel)
            zi = zipfile.ZipInfo.from_file(p, arcname=arcname)
            zi.compress_type = zipfile.ZIP_DEFLATED
            # Ensure executable bit survives extraction on Linux
            mode = p.stat().st_mode
            if rel.name in EXEC_FILES:
                mode |= stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
            zi.external_attr = (mode & 0xFFFF) << 16
            zf.writestr(zi, p.read_bytes())
            count += 1
    print(f"Created clean shareable bundle: {out_zip} ({count} files)")
    print("Your personal data/ directory was NOT included.")


if __name__ == "__main__":
    main()
