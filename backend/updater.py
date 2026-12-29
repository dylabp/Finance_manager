"""Safe drop-in ZIP updater for LifeLedger.

Strictly protects the user's private data/ directory, SQLite databases, and logs,
and blocks path traversal or arbitrary file writes outside the project directory.
"""

from __future__ import annotations

import base64
import io
import os
import stat
import zipfile
from pathlib import Path
from typing import Any

from .db import PROJECT_ROOT, is_sample_data_permanently_removed

PROTECTED_PARTS = {"data", "__pycache__", ".git"}
PROTECTED_SUFFIXES = {".db", ".db-wal", ".db-shm", ".sqlite", ".sqlite3", ".log"}
EXEC_NAMES = {"run.sh", "install-app.sh", "install-shortcut.sh", "install-kde-widget.sh", "setup-garmin.sh", "app.py", "lifeledger.desktop", "package_clean.py", "Create Shortcut (Linux KDE Plasma).sh", "build_appimage.sh", "build_deb.sh", "build_arch_pkg.sh", "build_macos_dmg.sh"}


def apply_update_zip_bytes(zip_bytes: bytes) -> dict[str, Any]:
    if not zip_bytes or len(zip_bytes) < 22:
        raise ValueError("Empty or invalid ZIP file.")
    if len(zip_bytes) > 25 * 1024 * 1024:
        raise ValueError("ZIP file is too large (max 25 MB).")

    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if not infos:
            raise ValueError("ZIP archive contains no files.")

        # Detect optional single top-level wrapper folder (e.g. "pulse-finance/")
        first_parts = {Path(i.filename.replace("\\", "/")).parts[0] for i in infos if Path(i.filename.replace("\\", "/")).parts}
        strip_prefix = None
        if len(first_parts) == 1:
            only = next(iter(first_parts))
            if all(len(Path(i.filename.replace("\\", "/")).parts) >= 2 for i in infos):
                strip_prefix = only

        staged: list[tuple[Path, str, bytes]] = []
        skipped_protected: list[str] = []
        rel_names: set[str] = set()
        MAX_ZIP_MEMBERS = 2500
        MAX_FILE_BYTES = 25 * 1024 * 1024
        MAX_TOTAL_BYTES = 150 * 1024 * 1024
        if len(infos) > MAX_ZIP_MEMBERS:
            raise ValueError(f"ZIP archive contains too many entries ({len(infos)} > {MAX_ZIP_MEMBERS}).")
        extracted_bytes = 0
        root_resolved = PROJECT_ROOT.resolve()

        for info in infos:
            mode_attr = (info.external_attr >> 16) & 0o170000
            if mode_attr == 0o120000:
                continue
            raw_name = info.filename.replace("\\", "/")
            p = Path(raw_name)
            if p.is_absolute() or ".." in p.parts:
                raise ValueError(f"Unsafe path in ZIP archive: {raw_name}")
            parts = p.parts[1:] if (strip_prefix and p.parts and p.parts[0] == strip_prefix) else p.parts
            if not parts:
                continue

            # Hard-protect user data, databases, logs, and permanently removed sample_data/
            skip_sample = parts[0] == "sample_data" and is_sample_data_permanently_removed()
            if skip_sample or any(part in PROTECTED_PARTS for part in parts) or p.suffix.lower() in PROTECTED_SUFFIXES:
                skipped_protected.append("/".join(parts))
                continue

            rel_str = "/".join(parts)
            target = (PROJECT_ROOT / rel_str).resolve()
            if not target.is_relative_to(root_resolved):
                raise ValueError(f"Refusing to write outside app directory: {rel_str}")
            cur_chk = root_resolved
            for part in parts[:-1]:
                cur_chk = cur_chk / part
                if cur_chk.is_symlink():
                    raise ValueError(f"Refusing to write through symlink directory: {rel_str}")
            if int(info.file_size or 0) > MAX_FILE_BYTES or extracted_bytes + int(info.file_size or 0) > MAX_TOTAL_BYTES:
                raise ValueError("ZIP package exceeds uncompressed safety limit.")
            data = zf.read(info)
            extracted_bytes += len(data)
            if len(data) > MAX_FILE_BYTES or extracted_bytes > MAX_TOTAL_BYTES:
                raise ValueError("ZIP package exceeded uncompressed safety limit.")
            staged.append((target, rel_str, data))
            rel_names.add(rel_str)

        # Sanity check: make sure this is actually a valid update archive!
        if "app.py" not in rel_names or not any(r.startswith("backend/") for r in rel_names) or not any(r.startswith("static/") for r in rel_names):
            raise ValueError("This ZIP does not look like a LifeLedger update (missing app.py, backend/, or static/).")

        updated_files: list[str] = []
        for target, rel_str, data in staged:
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp_target = target.with_suffix(target.suffix + ".tmp_update")
            tmp_target.write_bytes(data)
            if target.name in EXEC_NAMES:
                try:
                    os.chmod(tmp_target, tmp_target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
                except Exception:
                    pass
            os.replace(tmp_target, target)
            updated_files.append(rel_str)

    return {
        "ok": True,
        "updated_count": len(updated_files),
        "updated_files": sorted(updated_files),
        "skipped_protected": skipped_protected,
    }


def apply_update_zip_base64(b64_content: str) -> dict[str, Any]:
    s = (b64_content or "").strip()
    if "," in s and s.startswith("data:"):
        s = s.split(",", 1)[1]
    try:
        raw = base64.b64decode(s)
    except Exception as exc:
        raise ValueError(f"Could not decode ZIP upload: {exc}")
    return apply_update_zip_bytes(raw)
