"""Local storage inspector, cleanup manager & fresh-install sample data reset for LifeLedger."""

from __future__ import annotations

import datetime as dt
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .auto_backup import get_backup_dir, run_auto_backup
from .db import (
    BACKUP_TABLES,
    DATA_DIR,
    DB_PATH,
    PROJECT_ROOT,
    SAMPLE_DATA_DIR,
    get_conn,
    has_sample_data,
    mark_sample_data_removed,
    reset_default_settings,
    seed_demo_data,
)
from .email_client import get_ram_telemetry as email_get_ram_telemetry
from .sync_local import clear_local_session

SAFE_FILE_RE = re.compile(r"^[a-zA-Z0-9._-]+$")
RAW_GITHUB_URL = "https://raw.githubusercontent.com/dylabp/Finance_Manager/{branch}/sample_data/{filename}"
DEFAULT_REPO_BRANCHES = ("ALPHA", "Beta", "main")


def _file_mtime_iso(p: Path) -> str:
    try:
        return dt.datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")
    except OSError:
        return ""


def _dir_files_info(d: Path) -> tuple[int, list[dict[str, Any]]]:
    if not d.exists() or not d.is_dir():
        return 0, []
    total = 0
    items: list[dict[str, Any]] = []
    for p in sorted(d.iterdir(), key=lambda x: x.stat().st_mtime if x.exists() else 0, reverse=True):
        if p.is_file():
            try:
                sz = int(p.stat().st_size)
            except OSError:
                continue
            total += sz
            reason = ""
            m = re.match(r"lifeledger-backup-([a-z0-9-]+)-\d{8}-\d{6}\.json$", p.name)
            if m:
                reason = m.group(1)
            items.append({
                "name": p.name,
                "size_bytes": sz,
                "size_kb": round(sz / 1024.0, 1),
                "modified": _file_mtime_iso(p),
                "reason": reason,
            })
        elif p.is_dir():
            sub_sz = 0
            sub_cnt = 0
            for sf in p.rglob("*"):
                if sf.is_file():
                    try:
                        sub_sz += int(sf.stat().st_size)
                        sub_cnt += 1
                    except OSError:
                        pass
            total += sub_sz
            items.append({
                "name": f"{p.name}/",
                "is_dir": True,
                "item_count": sub_cnt,
                "size_bytes": sub_sz,
                "size_kb": round(sub_sz / 1024.0, 1),
                "modified": _file_mtime_iso(p),
            })
    return total, items


def _folder_total_bytes(d: Path) -> tuple[int, int]:
    if not d.exists() or not d.is_dir():
        return 0, 0
    total = 0
    count = 0
    for p in d.rglob("*"):
        if p.is_file():
            try:
                total += int(p.stat().st_size)
                count += 1
            except OSError:
                pass
    return total, count


def get_storage_overview() -> dict[str, Any]:
    """Return full local disk, SQLite table, backup, icon, token, log & sample_data breakdown."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    bdir = get_backup_dir()
    log_path = DATA_DIR / "pulse-finance.log"
    wal_path = Path(str(DB_PATH) + "-wal")
    shm_path = Path(str(DB_PATH) + "-shm")
    lockdown_path = DATA_DIR / "lockdown_ledger.enc"
    sync_cfg_path = DATA_DIR / "sync_local.json"
    icons_dir = DATA_DIR / "custom_icons"
    garmin_dir = DATA_DIR / "garmin_tokens"

    db_bytes = int(DB_PATH.stat().st_size) if DB_PATH.is_file() else 0
    wal_bytes = int(wal_path.stat().st_size) if wal_path.is_file() else 0
    shm_bytes = int(shm_path.stat().st_size) if shm_path.is_file() else 0
    log_bytes = int(log_path.stat().st_size) if log_path.is_file() else 0
    lockdown_bytes = int(lockdown_path.stat().st_size) if lockdown_path.is_file() else 0
    sync_cfg_bytes = int(sync_cfg_path.stat().st_size) if sync_cfg_path.is_file() else 0

    backups_bytes, backup_files = _dir_files_info(bdir)
    icons_bytes, icon_files = _dir_files_info(icons_dir)
    garmin_bytes, garmin_files = _dir_files_info(garmin_dir)
    sample_bytes, sample_count = _folder_total_bytes(SAMPLE_DATA_DIR)

    # Scan DATA_DIR for any other top-level entries so nothing is hidden
    known_names = {
        DB_PATH.name,
        wal_path.name,
        shm_path.name,
        log_path.name,
        lockdown_path.name,
        sync_cfg_path.name,
        "backups",
        "custom_icons",
        "garmin_tokens",
    }
    other_entries: list[dict[str, Any]] = []
    other_bytes = 0
    if DATA_DIR.exists():
        for p in sorted(DATA_DIR.iterdir(), key=lambda x: x.name.lower()):
            if p.name in known_names:
                continue
            if p.is_file():
                sz = int(p.stat().st_size)
                other_bytes += sz
                other_entries.append({
                    "name": p.name,
                    "is_dir": False,
                    "size_bytes": sz,
                    "size_kb": round(sz / 1024.0, 1),
                    "modified": _file_mtime_iso(p),
                })
            elif p.is_dir():
                sz, cnt = _folder_total_bytes(p)
                other_bytes += sz
                other_entries.append({
                    "name": f"{p.name}/",
                    "is_dir": True,
                    "item_count": cnt,
                    "size_bytes": sz,
                    "size_kb": round(sz / 1024.0, 1),
                    "modified": _file_mtime_iso(p),
                })

    # SQLite page stats + exact per-table sizes via dbstat (with fallback)
    tables_info: list[dict[str, Any]] = []
    page_size = 4096
    page_count = 0
    freelist_count = 0
    reclaimable_bytes = 0
    dbstat_sizes: dict[str, int] = {}
    has_dbstat = False
    with get_conn() as conn:
        try:
            page_size = int(conn.execute("PRAGMA page_size").fetchone()[0] or 4096)
            page_count = int(conn.execute("PRAGMA page_count").fetchone()[0] or 0)
            freelist_count = int(conn.execute("PRAGMA freelist_count").fetchone()[0] or 0)
            reclaimable_bytes = page_size * freelist_count
        except Exception:
            pass
        try:
            for r in conn.execute("SELECT name, SUM(pgsize) AS bytes FROM dbstat GROUP BY name").fetchall():
                dbstat_sizes[str(r["name"])] = int(r["bytes"] or 0)
            has_dbstat = bool(dbstat_sizes)
        except Exception:
            has_dbstat = False

        all_table_rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name ASC"
        ).fetchall()
        backup_set = set(BACKUP_TABLES)
        # dbstat lists every index as its own b-tree, so credit each index to the table it belongs to.
        index_bytes_by_table: dict[str, int] = {}
        try:
            for ir in conn.execute("SELECT name, tbl_name FROM sqlite_master WHERE type='index'").fetchall():
                owner = str(ir["tbl_name"])
                index_bytes_by_table[owner] = index_bytes_by_table.get(owner, 0) + dbstat_sizes.get(str(ir["name"]), 0)
        except Exception:
            index_bytes_by_table = {}
        for tr in all_table_rows:
            tname = str(tr["name"])
            try:
                rc = int(conn.execute(f'SELECT COUNT(*) FROM "{tname}"').fetchone()[0])
            except Exception:
                rc = 0
            data_b = dbstat_sizes.get(tname, 0)
            idx_b = index_bytes_by_table.get(tname, 0)
            sz = data_b + idx_b  # table + its indexes
            tables_info.append({
                "name": tname,
                "rows": rc,
                "size_bytes": sz,
                "data_bytes": data_b,
                "index_bytes": idx_b,
                "size_kb": round(sz / 1024.0, 1),
                "clearable": tname in backup_set and tname != "settings",
                "in_backup": tname in backup_set,
            })

    tables_info.sort(key=lambda t: (t["size_bytes"], t["rows"]), reverse=True)
    total_rows = sum(t["rows"] for t in tables_info)
    # Share of ALL tables combined (never of the largest table, never of a filtered subset). Bytes when dbstat works,
    # otherwise rows; the two units are never mixed.
    share_basis = "bytes" if has_dbstat else "rows"
    tables_total_bytes = sum(t["size_bytes"] for t in tables_info)
    share_total = tables_total_bytes if has_dbstat else total_rows
    for t in tables_info:
        part = t["size_bytes"] if has_dbstat else t["rows"]
        t["share_pct"] = round(part * 100.0 / share_total, 2) if share_total > 0 else 0.0
    # Pages dbstat reports that belong to no listed table (sqlite_schema, sqlite_sequence, ...).
    schema_bytes = max(0, sum(dbstat_sizes.values()) - tables_total_bytes) if has_dbstat else 0

    # Check if backups dir lives outside DATA_DIR (custom backup folder)
    custom_backup_dir = False
    try:
        custom_backup_dir = bdir.resolve().parent != DATA_DIR.resolve() and bdir.resolve() != DATA_DIR.resolve()
    except OSError:
        custom_backup_dir = False

    data_dir_total = (
        db_bytes + wal_bytes + shm_bytes + log_bytes + lockdown_bytes + sync_cfg_bytes
        + (0 if custom_backup_dir else backups_bytes)
        + icons_bytes + garmin_bytes + other_bytes
    )

    categories = [
        {"key": "database", "label": "SQLite Database (+ WAL/SHM)", "bytes": db_bytes + wal_bytes + shm_bytes, "color": "#00c805"},
        {"key": "backups", "label": "Local Backups", "bytes": backups_bytes, "color": "#3b82f6"},
        {"key": "logs", "label": "Server Log File", "bytes": log_bytes, "color": "#f59e0b"},
        {"key": "icons", "label": "Custom Icons", "bytes": icons_bytes, "color": "#a78bfa"},
        {"key": "security", "label": "Lockdown, Sync Config & Tokens", "bytes": lockdown_bytes + sync_cfg_bytes + garmin_bytes, "color": "#ec4899"},
        {"key": "other", "label": "Other Data Files", "bytes": other_bytes, "color": "#64748b"},
        {"key": "sample_data", "label": "Sample Data Folder (repo)", "bytes": sample_bytes, "color": "#14b8a6"},
    ]

    return {
        "ok": True,
        "data_dir": str(DATA_DIR),
        "db_path": str(DB_PATH),
        "backup_dir": str(bdir),
        "custom_backup_dir": custom_backup_dir,
        "total_data_bytes": data_dir_total,
        "total_with_sample_bytes": data_dir_total + sample_bytes + (backups_bytes if custom_backup_dir else 0),
        "categories": categories,
        "sqlite": {
            "db_bytes": db_bytes,
            "wal_bytes": wal_bytes,
            "shm_bytes": shm_bytes,
            "page_size": page_size,
            "page_count": page_count,
            "freelist_count": freelist_count,
            "reclaimable_bytes": reclaimable_bytes,
            "has_dbstat": has_dbstat,
            "table_count": len(tables_info),
            "total_rows": total_rows,
            "tables_total_bytes": tables_total_bytes,
            "schema_bytes": schema_bytes,
            "share_basis": share_basis,
        },
        "files": {
            "log": {
                "path": str(log_path),
                "exists": log_path.is_file(),
                "size_bytes": log_bytes,
                "modified": _file_mtime_iso(log_path) if log_path.is_file() else "",
            },
            "lockdown": {
                "path": str(lockdown_path),
                "exists": lockdown_path.is_file(),
                "size_bytes": lockdown_bytes,
                "modified": _file_mtime_iso(lockdown_path) if lockdown_path.is_file() else "",
            },
            "sync_config": {
                "path": str(sync_cfg_path),
                "exists": sync_cfg_path.is_file(),
                "size_bytes": sync_cfg_bytes,
                "modified": _file_mtime_iso(sync_cfg_path) if sync_cfg_path.is_file() else "",
            },
            "backups": backup_files,
            "backups_bytes": backups_bytes,
            "custom_icons": icon_files,
            "custom_icons_bytes": icons_bytes,
            "garmin_tokens": garmin_files,
            "garmin_tokens_bytes": garmin_bytes,
            "other": other_entries,
            "other_bytes": other_bytes,
            "sample_data": {
                "path": str(SAMPLE_DATA_DIR),
                "exists": has_sample_data(),
                "size_bytes": sample_bytes,
                "file_count": sample_count,
            },
        },
        "tables": tables_info,
        "mail_ram": email_get_ram_telemetry(),
    }


def vacuum_database() -> dict[str, Any]:
    """Checkpoint WAL and run SQLite VACUUM to reclaim free pages."""
    wal_path = Path(str(DB_PATH) + "-wal")
    before_db = int(DB_PATH.stat().st_size) if DB_PATH.is_file() else 0
    before_wal = int(wal_path.stat().st_size) if wal_path.is_file() else 0
    with get_conn() as conn:
        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        except Exception:
            pass
        conn.execute("VACUUM")
    after_db = int(DB_PATH.stat().st_size) if DB_PATH.is_file() else 0
    after_wal = int(wal_path.stat().st_size) if wal_path.is_file() else 0
    reclaimed = max(0, (before_db + before_wal) - (after_db + after_wal))
    return {
        "ok": True,
        "before_bytes": before_db + before_wal,
        "after_bytes": after_db + after_wal,
        "reclaimed_bytes": reclaimed,
        "message": f"Database compacted! Reclaimed {round(reclaimed / 1024.0, 1)} KB.",
    }


def truncate_log_file() -> dict[str, Any]:
    log_path = DATA_DIR / "pulse-finance.log"
    if not log_path.is_file():
        return {"ok": True, "freed_bytes": 0, "message": "Log file is already empty."}
    freed = int(log_path.stat().st_size)
    log_path.write_text("", encoding="utf-8")
    return {"ok": True, "freed_bytes": freed, "message": f"Cleared server log ({round(freed / 1024.0, 1)} KB freed)."}


def clear_storage_table(table_name: str) -> dict[str, Any]:
    tname = str(table_name or "").strip()
    if tname not in BACKUP_TABLES:
        raise ValueError(f"Table '{tname}' is not allowed to be cleared.")
    if tname == "settings":
        raise ValueError("Cannot clear 'settings' directly. Use Reset Default Settings instead.")
    with get_conn() as conn:
        before = int(conn.execute(f'SELECT COUNT(*) FROM "{tname}"').fetchone()[0])
        conn.execute("PRAGMA foreign_keys = OFF")
        try:
            conn.execute(f'DELETE FROM "{tname}"')
            conn.commit()
        finally:
            conn.execute("PRAGMA foreign_keys = ON")
    return {"ok": True, "table": tname, "deleted_rows": before, "message": f"Cleared {before} row(s) from {tname}."}


def prune_local_backups(keep_latest: int = 0) -> dict[str, Any]:
    keep = max(0, int(keep_latest or 0))
    bdir = get_backup_dir()
    if not bdir.exists() or not bdir.is_dir():
        return {"ok": True, "deleted_count": 0, "freed_bytes": 0, "message": "No local backup files found."}
    files = sorted(
        [p for p in bdir.glob("lifeledger-backup-*.json") if p.is_file()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    to_delete = files[keep:]
    deleted = 0
    freed = 0
    for p in to_delete:
        try:
            sz = int(p.stat().st_size)
            p.unlink()
            deleted += 1
            freed += sz
        except OSError:
            pass
    return {
        "ok": True,
        "deleted_count": deleted,
        "freed_bytes": freed,
        "message": f"Deleted {deleted} backup(s) ({round(freed / 1024.0, 1)} KB freed).",
    }


def delete_custom_icon(filename: str) -> dict[str, Any]:
    name = str(filename or "").strip()
    if not SAFE_FILE_RE.match(name):
        raise ValueError("Invalid icon filename.")
    icons_dir = (DATA_DIR / "custom_icons").resolve()
    target = (icons_dir / name).resolve()
    if target.parent != icons_dir or not target.is_file():
        raise FileNotFoundError(f"Icon file not found: {name}")
    freed = int(target.stat().st_size)
    target.unlink()
    return {"ok": True, "deleted": name, "freed_bytes": freed, "message": f"Deleted custom icon '{name}'."}


def clear_garmin_tokens() -> dict[str, Any]:
    garmin_dir = (DATA_DIR / "garmin_tokens").resolve()
    if not garmin_dir.exists() or not garmin_dir.is_dir():
        return {"ok": True, "freed_bytes": 0, "message": "No cached Garmin tokens found."}
    freed, cnt = _folder_total_bytes(garmin_dir)
    shutil.rmtree(garmin_dir)
    return {"ok": True, "deleted_count": cnt, "freed_bytes": freed, "message": f"Cleared Garmin session tokens ({round(freed / 1024.0, 1)} KB freed)."}


def _detect_git_branch() -> str:
    try:
        kw: dict[str, Any] = {"cwd": str(PROJECT_ROOT), "capture_output": True, "text": True, "timeout": 5}
        if os.name == "nt":
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        res = subprocess.run(
            ["git", "-c", f"safe.directory={PROJECT_ROOT.resolve()}", "rev-parse", "--abbrev-ref", "HEAD"],
            **kw,
        )
        br = (res.stdout or "").strip()
        if res.returncode == 0 and br and br != "HEAD":
            return br
    except Exception:
        pass
    return ""


def _git_restore_sample_file(filename: str) -> bytes | None:
    try:
        kw: dict[str, Any] = {"cwd": str(PROJECT_ROOT), "capture_output": True, "timeout": 8}
        if os.name == "nt":
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        res = subprocess.run(
            ["git", "-c", f"safe.directory={PROJECT_ROOT.resolve()}", "show", f"HEAD:sample_data/{filename}"],
            **kw,
        )
        if res.returncode == 0 and res.stdout:
            return res.stdout
    except Exception:
        pass
    return None


def pull_sample_data_from_repo(branch_hint: str | None = None) -> dict[str, Any]:
    """Fetch fresh sample_data/seed.py (+ README.md) from GitHub repo (or local git HEAD fallback)."""
    resolved_root = PROJECT_ROOT.resolve()
    resolved_target = SAMPLE_DATA_DIR.resolve()
    if resolved_target.parent != resolved_root or resolved_target.name != "sample_data":
        raise ValueError("Refusing to write sample data outside project root.")

    branches: list[str] = []
    if branch_hint and branch_hint.strip():
        bh = branch_hint.strip()
        if bh not in DEFAULT_REPO_BRANCHES:
            raise ValueError(f"Refusing untrusted branch name '{bh}'. Allowed: {', '.join(DEFAULT_REPO_BRANCHES)}.")
        branches.append(bh)
    detected = _detect_git_branch()
    if detected and detected in DEFAULT_REPO_BRANCHES and detected not in branches:
        branches.append(detected)
    for b in DEFAULT_REPO_BRANCHES:
        if b not in branches:
            branches.append(b)

    seed_bytes: bytes | None = None
    readme_bytes: bytes | None = None
    source = ""
    errors: list[str] = []

    for br in branches:
        url = RAW_GITHUB_URL.format(branch=br, filename="seed.py")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "LifeLedger-FreshInstall/3.6.0"})
            with urllib.request.urlopen(req, timeout=12) as resp:
                if resp.status == 200:
                    data = resp.read(2 * 1024 * 1024)
                    if b"def seed_demo_data" in data:
                        seed_bytes = data
                        source = f"github:{br}"
                        # Best-effort README.md fetch too
                        try:
                            r_url = RAW_GITHUB_URL.format(branch=br, filename="README.md")
                            r_req = urllib.request.Request(r_url, headers={"User-Agent": "LifeLedger-FreshInstall/3.6.0"})
                            with urllib.request.urlopen(r_req, timeout=6) as r_resp:
                                if r_resp.status == 200:
                                    readme_bytes = r_resp.read(256 * 1024)
                        except Exception:
                            pass
                        break
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            errors.append(f"{br}: {exc}")

    if seed_bytes is None:
        local_git = _git_restore_sample_file("seed.py")
        if local_git and b"def seed_demo_data" in local_git:
            seed_bytes = local_git
            readme_bytes = _git_restore_sample_file("README.md")
            source = "git:HEAD"

    if seed_bytes is None:
        if has_sample_data():
            return {"ok": True, "source": "local_existing", "message": "Using existing local sample_data/seed.py (repo unreachable)."}
        raise RuntimeError(
            "Could not pull sample_data/seed.py from GitHub repo or local git history. "
            + (f"Details: {'; '.join(errors[:2])}" if errors else "Check your internet connection.")
        )

    SAMPLE_DATA_DIR.mkdir(parents=True, exist_ok=True)
    seed_path = SAMPLE_DATA_DIR / "seed.py"
    tmp_path = seed_path.with_suffix(".py.tmp")
    tmp_path.write_bytes(seed_bytes)
    tmp_path.replace(seed_path)
    if readme_bytes:
        (SAMPLE_DATA_DIR / "README.md").write_bytes(readme_bytes)
    mark_sample_data_removed(False)

    return {
        "ok": True,
        "source": source,
        "size_kb": round(len(seed_bytes) / 1024.0, 1),
        "message": f"Pulled fresh sample_data/seed.py from {source} ({round(len(seed_bytes) / 1024.0, 1)} KB).",
    }


def reset_to_fresh_install(
    create_backup: bool = True,
    pull_from_repo: bool = True,
    clear_sync: bool = False,
) -> dict[str, Any]:
    """Return the app to a fresh-install state loaded with repo sample data."""
    backup_file = ""
    if create_backup:
        b_res = run_auto_backup(reason="pre-fresh-install", force=True)
        backup_file = str(b_res.get("filename") or "")

    sample_source = "local_existing"
    if pull_from_repo or not has_sample_data():
        p_res = pull_sample_data_from_repo()
        sample_source = str(p_res.get("source") or "repo")

    reset_default_settings()
    seed_demo_data()

    sync_cleared = False
    if clear_sync:
        clear_local_session()
        sync_cleared = True

    return {
        "ok": True,
        "backup_file": backup_file,
        "sample_source": sample_source,
        "sync_cleared": sync_cleared,
        "message": f"Reset to fresh install complete! Sample data loaded from {sample_source}.",
    }
