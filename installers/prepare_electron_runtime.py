#!/usr/bin/env python3
"""Turn an extracted Electron win32 folder into LifeLedger.exe + loader (used by CI and the installer build).

    python installers/prepare_electron_runtime.py electron-runtime --version 12.21.12

Result: electron-runtime/LifeLedger.exe starts electron/main.js with no arguments, so the Windows taskbar
pins "LifeLedger" and reopens it correctly. See backend/desktop_shell.py for the why.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.desktop_shell import EXE_NAME, prepare_runtime  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runtime_dir", help="folder with the extracted electron-vX-win32-x64.zip")
    ap.add_argument("--version", default="0.0.0", help="app version written into the loader's package.json")
    args = ap.parse_args()
    exe = prepare_runtime(args.runtime_dir, version=args.version)
    print(f"Prepared {exe.name} in {exe.parent} (expected name: {EXE_NAME})")


if __name__ == "__main__":
    main()
