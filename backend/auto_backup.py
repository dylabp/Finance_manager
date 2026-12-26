"""Configurable automatic backup & restore manager for LifeLedger (zero external deps)."""

from __future__ import annotations

import datetime as dt
import json
import os
import re
from pathlib import Path
from typing import Any

from .db import DATA_DIR, export_full_backup, get_settings, update_settings

SAFE_NAME_RE = re.compile(r"^[a-zA-Z0-9._-]+\.json$")


def get_backup_dir(settings: dict[str, str] | None = None) -> Path:
    s = settings if settings is not None else get_settings()
    custom = (s.get("auto_backup_dir") or "").strip()
    if custom:
        p = Path(custom).expanduser()
        return p
    return DATA_DIR / "backups"


def _prune_old_backups(bdir: Path, keep_count: int) -> int:
    if keep_count <= 0 or not bdir.exists():
        return 0
    files = sorted(
        [p for p in bdir.glob("lifeledger-backup-*.json") if p.is_file()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    removed = 0
    for p in files[keep_count:]:
        try:
            p.unlink()
            removed += 1
        except OSError:
            pass
    return removed


def list_backups() -> dict[str, Any]:
    s = get_settings()
    bdir = get_backup_dir(s)
    items: list[dict[str, Any]] = []
    if bdir.exists():
        for p in sorted(bdir.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
            if not p.is_file():
                continue
            st = p.stat()
            reason = "manual"
            m = re.match(r"lifeledger-backup-([a-z0-9-]+)-\d{8}-\d{6}\.json$", p.name)
            if m:
                reason = m.group(1)
            items.append({
                "filename": p.name,
                "reason": reason,
                "size_kb": round(st.st_size / 1024.0, 1),
                "created_at": dt.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
            })
    return {
        "backup_dir": str(bdir),
        "backups": items,
        "count": len(items),
        "auto_backup_enabled": s.get("auto_backup_enabled", "true") == "true",
        "auto_backup_interval_hours": int(float(s.get("auto_backup_interval_hours") or 24)),
        "auto_backup_keep_count": int(float(s.get("auto_backup_keep_count") or 10)),
        "auto_backup_last_at": s.get("auto_backup_last_at") or "",
        "auto_backup_last_status": s.get("auto_backup_last_status") or "",
    }


def run_auto_backup(reason: str = "auto", force: bool = False) -> dict[str, Any]:
    """Create a timestamped JSON backup if enabled & due (or forced)."""
    s = get_settings()
    enabled = s.get("auto_backup_enabled", "true") == "true"
    if not force and not enabled:
        return {"ok": True, "created": False, "reason": "disabled"}

    interval_hrs = max(1.0, float(s.get("auto_backup_interval_hours") or 24))
    keep_count = max(1, min(100, int(float(s.get("auto_backup_keep_count") or 10))))
    last_at = (s.get("auto_backup_last_at") or "").strip()

    if not force and last_at:
        try:
            prev = dt.datetime.fromisoformat(last_at)
            age_hrs = (dt.datetime.now() - prev).total_seconds() / 3600.0
            if age_hrs < interval_hrs:
                return {"ok": True, "created": False, "reason": "not_due", "age_hours": round(age_hrs, 1)}
        except ValueError:
            pass

    bdir = get_backup_dir(s)
    bdir.mkdir(parents=True, exist_ok=True)
    safe_reason = re.sub(r"[^a-z0-9-]+", "-", reason.lower()).strip("-") or "auto"
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    fname = f"lifeledger-backup-{safe_reason}-{stamp}.json"
    out_path = bdir / fname

    payload = export_full_backup()
    data = json.dumps(payload, indent=2).encode("utf-8")
    tmp_path = out_path.with_suffix(".tmp")
    tmp_path.write_bytes(data)
    if os.name == "posix":
        try:
            os.chmod(tmp_path, 0o600)
        except OSError:
            pass
    tmp_path.replace(out_path)

    pruned = _prune_old_backups(bdir, keep_count)
    now_iso = dt.datetime.now().isoformat(timespec="seconds")
    status = f"Saved {fname} ({round(len(data) / 1024.0, 1)} KB)" + (f", pruned {pruned}" if pruned else "")
    update_settings({"auto_backup_last_at": now_iso, "auto_backup_last_status": status})

    return {
        "ok": True,
        "created": True,
        "filename": fname,
        "path": str(out_path),
        "size_kb": round(len(data) / 1024.0, 1),
        "pruned": pruned,
        "status": status,
    }


def resolve_backup_file(filename: str) -> Path:
    name = (filename or "").strip()
    if not SAFE_NAME_RE.match(name):
        raise ValueError("Invalid backup filename.")
    bdir = get_backup_dir().resolve()
    target = (bdir / name).resolve()
    if target.parent != bdir or not target.is_file():
        raise FileNotFoundError(f"Backup file not found: {name}")
    return target


def read_backup_payload(filename: str) -> dict[str, Any]:
    path = resolve_backup_file(filename)
    return json.loads(path.read_text(encoding="utf-8"))


def delete_backup_file(filename: str) -> dict[str, Any]:
    path = resolve_backup_file(filename)
    path.unlink()
    return {"ok": True, "deleted": path.name}
