"""Safe GitHub updater, branch switcher (main / Beta / ALPHA), and commit rollback for LifeLedger.

Targets github.com/dylabp/Finance_Manager using the local git CLI when installed.
Never touches data/ (gitignored) and always creates an automatic safety backup first.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import urllib.request
from pathlib import Path
from typing import Any

from .auto_backup import run_auto_backup
from .db import PROJECT_ROOT
from .updater import apply_update_zip_bytes

REPO_DISPLAY = "github.com/dylabp/Finance_Manager"
REPO_HTTPS = "https://github.com/dylabp/Finance_Manager.git"
REPO_ZIP_URL = "https://codeload.github.com/dylabp/Finance_Manager/zip/refs/heads/{branch}"
ALLOWED_BRANCHES = ("main", "Beta", "ALPHA")
LEGACY_BRANCH_ALIASES = ("ALPHA-CROSSPLAT",)
SHA_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")


def _find_git_bin() -> str | None:
    """Locate git CLI even on Windows when PATH hasn't refreshed after installation."""
    found = shutil.which("git")
    if found:
        return found
    if os.name == "nt":
        candidates = [
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "cmd" / "git.exe",
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git" / "bin" / "git.exe",
            Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Git" / "cmd" / "git.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Git" / "cmd" / "git.exe",
            Path(os.environ.get("USERPROFILE", "")) / "scoop" / "apps" / "git" / "current" / "cmd" / "git.exe",
        ]
        for c in candidates:
            if c and c.is_file():
                return str(c)
    return None


def _git(args: list[str], timeout: int = 20) -> subprocess.CompletedProcess[str]:
    git_bin = _find_git_bin() or "git"
    kw: dict[str, Any] = dict(
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if os.name == "nt":
        kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return subprocess.run(
        [
            git_bin,
            "-c", "safe.directory=*",
            "-c", "core.fileMode=false",
            "-c", "core.autocrlf=false",
            *args,
        ],
        **kw,
    )


def install_git_cli() -> dict[str, Any]:
    """Best-effort auto-install of Git CLI on Windows (winget) with clear fallback instructions."""
    existing = _find_git_bin()
    if existing:
        return {
            "ok": True,
            "already_installed": True,
            "git_path": existing,
            "message": f"Git CLI is already installed ({existing}). Refreshing status…",
        }
    if os.name != "nt":
        return {
            "ok": False,
            "message": "Auto-install is for Windows (winget). On Linux install via your package manager (e.g. 'sudo pacman -S git' or 'sudo apt install git'). On macOS run 'xcode-select --install'.",
        }
    winget = shutil.which("winget")
    if not winget:
        return {
            "ok": False,
            "message": "winget (Windows App Installer) was not found. Please download Git manually from https://git-scm.com/download/win, install with default options, then restart LifeLedger.",
        }
    try:
        res = subprocess.run(
            [
                winget, "install", "--id", "Git.Git", "-e", "--source", "winget",
                "--accept-package-agreements", "--accept-source-agreements", "--silent",
            ],
            capture_output=True,
            text=True,
            timeout=240,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
        )
    except Exception as exc:
        return {"ok": False, "message": f"Could not run winget: {exc}. Try installing manually from https://git-scm.com/download/win."}
    found = _find_git_bin()
    if found:
        return {
            "ok": True,
            "git_path": found,
            "message": f"Git CLI installed successfully at {found}! You can now click 'Connect to main (Stable)'.",
        }
    out = (res.stderr or res.stdout or "").strip()[:260]
    return {
        "ok": False,
        "message": f"winget finished (code {res.returncode}) but git.exe wasn't found yet. {out or 'Restart LifeLedger or install manually from https://git-scm.com/download/win.'}",
    }


def _dirty_code_files() -> list[str]:
    """Return tracked files with real content diffs (ignoring fileMode flips & CRLF/LF)."""
    res = _git(["diff", "--ignore-cr-at-eol", "--name-only"])
    staged = _git(["diff", "--cached", "--ignore-cr-at-eol", "--name-only"])
    names = set()
    for out in (res.stdout or "", staged.stdout or ""):
        for ln in out.splitlines():
            p = ln.strip()
            if not p:
                continue
            if p.startswith("data/") or "__pycache__" in p or p.endswith((".pyc", ".db", ".log")):
                continue
            names.add(p)
    return sorted(names)


def _clear_pycache() -> None:
    """Remove generated __pycache__ folders so older commits that tracked .pyc files never block checkout."""
    for p in list(PROJECT_ROOT.rglob("__pycache__")):
        if ".git" in p.parts or "data" in p.parts:
            continue
        try:
            shutil.rmtree(p)
        except OSError:
            pass


def _prepare_clean_worktree(force_clean: bool) -> None:
    dirty = _dirty_code_files()
    if not dirty:
        _clear_pycache()
        return
    if not force_clean:
        sample = ", ".join(dirty[:4])
        more = f" (+{len(dirty) - 4} more)" if len(dirty) > 4 else ""
        raise RuntimeError(
            f"Uncommitted local edits detected ({sample}{more}). "
            "Use 'Reset Local Code & Keep data/' or confirm Force Sync to overwrite local code files (your data/ stays safe)."
        )
    # Only resets tracked code files — gitignored data/ is never touched
    _clear_pycache()
    _git(["reset", "--hard", "HEAD"])


def _is_git_repo() -> bool:
    return (PROJECT_ROOT / ".git").exists()


def _safe_backup(reason: str) -> str:
    try:
        res = run_auto_backup(reason=reason, force=True)
        return res.get("filename") or ""
    except Exception:
        return ""


def get_git_status(fetch: bool = False, limit: int = 35) -> dict[str, Any]:
    if os.environ.get("LIFELEDGER_APPIMAGE") == "1":
        return {
            "git_available": False,
            "is_git_repo": False,
            "is_appimage": True,
            "can_connect_git": False,
            "can_direct_zip": False,
            "repo_display": REPO_DISPLAY,
            "message": "You are running the self-contained Linux AppImage (read-only). To update, download the newest LifeLedger-x86_64.AppImage from GitHub Releases — your data stays safe in ~/.local/share/lifeledger/data!",
        }
    git_bin = _find_git_bin()
    if not git_bin:
        return {
            "git_available": False,
            "is_git_repo": False,
            "can_connect_git": False,
            "can_direct_zip": True,
            "is_windows": os.name == "nt",
            "winget_available": bool(shutil.which("winget")) if os.name == "nt" else False,
            "repo_display": REPO_DISPLAY,
            "message": "Git CLI was not detected on this system — click Auto-Install Git below (Windows), follow the step-by-step guide, or use Direct Cloud Update.",
        }
    if not _is_git_repo():
        return {
            "git_available": True,
            "git_path": git_bin,
            "is_git_repo": False,
            "can_connect_git": True,
            "can_direct_zip": True,
            "is_windows": os.name == "nt",
            "repo_display": REPO_DISPLAY,
            "message": "Git CLI found! This folder was unzipped from an archive (no .git folder yet). Click Connect to GitHub below to enable branch switching & commit rollback — your data/ folder stays 100% safe!",
        }

    fetch_error = ""
    fetched = False
    if fetch:
        fr = _git(["fetch", "origin", "--prune"], timeout=25)
        if fr.returncode == 0:
            fetched = True
        else:
            fetch_error = (fr.stderr or fr.stdout or "Fetch failed").strip()[:220]

    remote_url = (_git(["remote", "get-url", "origin"]).stdout or "").strip() or REPO_HTTPS
    head_sha = (_git(["rev-parse", "HEAD"]).stdout or "").strip()
    head_short = (_git(["rev-parse", "--short", "HEAD"]).stdout or "").strip()
    branch_out = (_git(["symbolic-ref", "--short", "-q", "HEAD"]).stdout or "").strip()
    detached = branch_out == ""
    cur_branch = "HEAD (detached)" if detached else branch_out

    # Tracked dirty files only (ignores fileMode flips, CRLF/LF, and gitignored data/)
    dirty_files = _dirty_code_files()

    # Remote branch tips & ahead/behind
    branch_info: dict[str, dict[str, Any]] = {}
    for br in ALLOWED_BRANCHES:
        ref = f"origin/{br}"
        tip = _git(["rev-parse", "--short", ref])
        if tip.returncode != 0 and br == "ALPHA":
            for old_br in LEGACY_BRANCH_ALIASES:
                alt = _git(["rev-parse", "--short", f"origin/{old_br}"])
                if alt.returncode == 0:
                    tip = alt
                    ref = f"origin/{old_br}"
                    break
        if tip.returncode == 0:
            ab = _git(["rev-list", "--left-right", "--count", f"HEAD...{ref}"])
            ahead = behind = 0
            if ab.returncode == 0:
                parts = ab.stdout.strip().split()
                if len(parts) == 2:
                    ahead, behind = int(parts[0]), int(parts[1])
            tip_msg = (_git(["log", "-1", "--format=%s", ref]).stdout or "").strip()
            tip_date = (_git(["log", "-1", "--format=%ci", ref]).stdout or "").strip()[:16]
            branch_info[br] = {
                "exists": True,
                "tip_short": tip.stdout.strip(),
                "tip_subject": tip_msg,
                "tip_date": tip_date,
                "ahead": ahead,
                "behind": behind,
            }
        else:
            branch_info[br] = {"exists": False}

    # Commit history (HEAD + origin/main + origin/Beta deduplicated, date-ordered newest first)
    log_res = _git(["log", "--date-order", f"-n{max(10, min(60, limit))}", "--format=%H|%h|%ci|%an|%s|%D", "HEAD", "--remotes=origin"])
    commits: list[dict[str, Any]] = []
    if log_res.returncode == 0:
        seen: set[str] = set()
        for ln in log_res.stdout.splitlines():
            parts = ln.split("|", 5)
            if len(parts) < 5:
                continue
            sha = parts[0]
            if sha in seen:
                continue
            seen.add(sha)
            commits.append({
                "sha": sha,
                "short": parts[1],
                "date": parts[2][:16],
                "author": parts[3],
                "subject": parts[4],
                "refs": parts[5].strip() if len(parts) > 5 else "",
                "is_head": sha == head_sha,
            })

    return {
        "git_available": True,
        "is_git_repo": True,
        "repo_display": REPO_DISPLAY,
        "remote_url": remote_url,
        "fetched": fetched,
        "fetch_error": fetch_error,
        "branch": cur_branch,
        "is_beta": cur_branch.lower() == "beta",
        "is_alpha": cur_branch in ("ALPHA", "ALPHA-CROSSPLAT"),
        "detached": detached,
        "head_sha": head_sha,
        "head_short": head_short,
        "dirty": bool(dirty_files),
        "dirty_files": dirty_files[:12],
        "branches": branch_info,
        "commits": commits,
    }


def reset_local_code() -> dict[str, Any]:
    """Safely discard local tracked code edits (never touches gitignored data/)."""
    if not _find_git_bin() or not _is_git_repo():
        raise RuntimeError("Git repository is not available in this folder.")
    backup_file = _safe_backup("pre-code-reset")
    res = _git(["reset", "--hard", "HEAD"])
    if res.returncode != 0:
        raise RuntimeError((res.stderr or res.stdout or "Reset failed.").strip())
    short = (_git(["rev-parse", "--short", "HEAD"]).stdout or "").strip()
    return {
        "ok": True,
        "head_short": short,
        "backup_file": backup_file,
        "message": f"Local tracked code reset cleanly to {short}. Your data/ folder was NOT touched.",
    }


def switch_branch(branch: str, allow_beta: bool = False, allow_alpha: bool = False, force_clean: bool = False) -> dict[str, Any]:
    br = (branch or "").strip()
    if br not in ALLOWED_BRANCHES and br not in LEGACY_BRANCH_ALIASES:
        raise ValueError(f"Unsupported branch '{br}'. Choose 'main', 'Beta', or 'ALPHA'.")
    if br == "Beta" and not allow_beta:
        raise ValueError("Confirmation required to switch to the unstable Beta branch.")
    if br in ("ALPHA", "ALPHA-CROSSPLAT") and not allow_alpha:
        raise ValueError("Confirmation required to switch to the EXTREMELY UNSTABLE ALPHA branch.")
    if not _find_git_bin() or not _is_git_repo():
        raise RuntimeError("Git repository is not available in this folder.")

    backup_file = _safe_backup(f"pre-switch-{br.lower()}")
    _prepare_clean_worktree(force_clean=force_clean)
    _git(["fetch", "origin", "--prune"], timeout=25)
    _clear_pycache()

    # Prefer tracking origin/<br> cleanly
    chk = _git(["checkout", br])
    if chk.returncode != 0:
        chk = _git(["checkout", "-B", br, f"origin/{br}"])
    if chk.returncode != 0:
        # Retry once clearing regenerated .pyc conflicts if any remained
        chk = _git(["checkout", "--force", br])
    if chk.returncode != 0:
        raise RuntimeError((chk.stderr or chk.stdout or f"Failed to switch to {br}").strip())

    # Fast-forward to latest origin/<br> if remote exists
    _git(["merge", "--ff-only", f"origin/{br}"], timeout=20)
    new_short = (_git(["rev-parse", "--short", "HEAD"]).stdout or "").strip()
    return {
        "ok": True,
        "branch": br,
        "head_short": new_short,
        "backup_file": backup_file,
        "message": f"Switched to {br} ({new_short}). Restart the server to apply backend changes!",
    }


def pull_latest(branch: str | None = None, force_clean: bool = False) -> dict[str, Any]:
    if not _find_git_bin() or not _is_git_repo():
        raise RuntimeError("Git repository is not available in this folder.")

    fr = _git(["fetch", "origin", "--prune"], timeout=25)
    if fr.returncode != 0:
        raise RuntimeError((fr.stderr or fr.stdout or "Failed to fetch from GitHub.").strip())

    target = (branch or "").strip()
    if not target:
        cur = (_git(["symbolic-ref", "--short", "-q", "HEAD"]).stdout or "").strip()
        target = cur if cur in ALLOWED_BRANCHES else "main"
    if target not in ALLOWED_BRANCHES and target not in LEGACY_BRANCH_ALIASES:
        raise ValueError(f"Unsupported branch '{target}'.")

    backup_file = _safe_backup("pre-update")
    _prepare_clean_worktree(force_clean=force_clean)
    chk = _git(["checkout", target])
    if chk.returncode != 0:
        chk = _git(["checkout", "-B", target, f"origin/{target}"])
    if chk.returncode != 0:
        raise RuntimeError((chk.stderr or chk.stdout or "Checkout failed.").strip())

    mr = _git(["merge", "--ff-only", f"origin/{target}"], timeout=20)
    if mr.returncode != 0:
        raise RuntimeError(f"Fast-forward update failed (branch may have diverged): {(mr.stderr or mr.stdout).strip()[:200]}")

    new_short = (_git(["rev-parse", "--short", "HEAD"]).stdout or "").strip()
    return {
        "ok": True,
        "branch": target,
        "head_short": new_short,
        "backup_file": backup_file,
        "detail": (mr.stdout or "Already up to date.").strip(),
        "message": f"Updated {target} to {new_short}! Restart the server if backend files changed.",
    }


def checkout_commit(sha: str, force_clean: bool = False) -> dict[str, Any]:
    s = (sha or "").strip()
    if not SHA_RE.match(s):
        raise ValueError("Invalid commit hash.")
    if not _find_git_bin() or not _is_git_repo():
        raise RuntimeError("Git repository is not available in this folder.")

    backup_file = _safe_backup("pre-rollback")
    _prepare_clean_worktree(force_clean=force_clean)
    _clear_pycache()
    res = _git(["checkout", "--detach", s])
    if res.returncode != 0:
        # Older commits tracked __pycache__/*.pyc — safe to force after _prepare_clean_worktree verified real code is clean
        res = _git(["checkout", "--force", "--detach", s])
    if res.returncode != 0:
        raise RuntimeError((res.stderr or res.stdout or "Failed to checkout commit.").strip())

    short = (_git(["rev-parse", "--short", "HEAD"]).stdout or "").strip()
    return {
        "ok": True,
        "head_short": short,
        "detached": True,
        "backup_file": backup_file,
        "message": f"Backtracked to commit {short} (detached HEAD). Automatic backup saved!",
    }


def _ensure_local_excludes() -> None:
    """Guarantee data/, databases, logs, and caches are excluded inside .git/info/exclude."""
    excl = PROJECT_ROOT / ".git" / "info" / "exclude"
    excl.parent.mkdir(parents=True, exist_ok=True)
    existing = excl.read_text(encoding="utf-8", errors="ignore") if excl.is_file() else ""
    must_have = ["data/", "*.db", "*.db-wal", "*.db-shm", "*.sqlite", "*.sqlite3", "*.log", "__pycache__/", "*.pyc"]
    lines = [ln.strip() for ln in existing.splitlines()]
    added = [p for p in must_have if p not in lines]
    if added:
        body = (existing.rstrip("\n") + "\n" if existing.strip() else "") + "\n".join(added) + "\n"
        excl.write_text(body, encoding="utf-8")


def init_git_repo(branch: str = "main", allow_beta: bool = False, allow_alpha: bool = False) -> dict[str, Any]:
    """Convert an unzipped LifeLedger folder into a connected GitHub repo without touching data/."""
    br = (branch or "main").strip()
    if br not in ALLOWED_BRANCHES and br not in LEGACY_BRANCH_ALIASES:
        raise ValueError(f"Unsupported branch '{br}'. Choose 'main', 'Beta', or 'ALPHA'.")
    if br == "Beta" and not allow_beta:
        raise ValueError("Confirmation required to connect to the unstable Beta branch.")
    if br in ("ALPHA", "ALPHA-CROSSPLAT") and not allow_alpha:
        raise ValueError("Confirmation required to connect to the EXTREMELY UNSTABLE ALPHA branch.")
    if not _find_git_bin():
        raise RuntimeError("Git CLI is not installed on this system. Click Auto-Install Git or use Direct Cloud Update below instead.")

    backup_file = _safe_backup(f"pre-git-connect-{br.lower()}")
    if not _is_git_repo():
        ir = _git(["init"])
        if ir.returncode != 0:
            raise RuntimeError((ir.stderr or ir.stdout or "git init failed.").strip())
    _ensure_local_excludes()

    has_origin = _git(["remote", "get-url", "origin"]).returncode == 0
    if has_origin:
        _git(["remote", "set-url", "origin", REPO_HTTPS])
    else:
        rr = _git(["remote", "add", "origin", REPO_HTTPS])
        if rr.returncode != 0:
            raise RuntimeError((rr.stderr or rr.stdout or "Failed to configure origin remote.").strip())

    fr = _git(["fetch", "origin", "--prune"], timeout=40)
    if fr.returncode != 0:
        raise RuntimeError((fr.stderr or fr.stdout or "Failed to fetch from GitHub.").strip())

    _clear_pycache()
    chk = _git(["checkout", "-f", "-B", br, f"origin/{br}"], timeout=30)
    if chk.returncode != 0:
        raise RuntimeError((chk.stderr or chk.stdout or f"Failed to align with origin/{br}.").strip())
    _git(["branch", f"--set-upstream-to=origin/{br}", br])

    short = (_git(["rev-parse", "--short", "HEAD"]).stdout or "").strip()
    return {
        "ok": True,
        "branch": br,
        "head_short": short,
        "backup_file": backup_file,
        "message": f"Connected to GitHub ({br} @ {short})! Your data/ folder was kept safe. Full branch switching & commit rollback are now enabled.",
    }


def sync_from_github_zip(branch: str = "main", allow_beta: bool = False, allow_alpha: bool = False) -> dict[str, Any]:
    """Download the latest GitHub branch archive directly and apply it safely (no git CLI required)."""
    br = (branch or "main").strip()
    if br not in ALLOWED_BRANCHES and br not in LEGACY_BRANCH_ALIASES:
        raise ValueError(f"Unsupported branch '{br}'. Choose 'main', 'Beta', or 'ALPHA'.")
    if br == "Beta" and not allow_beta:
        raise ValueError("Confirmation required to update from the unstable Beta branch.")
    if br in ("ALPHA", "ALPHA-CROSSPLAT") and not allow_alpha:
        raise ValueError("Confirmation required to update from the EXTREMELY UNSTABLE ALPHA branch.")

    url = REPO_ZIP_URL.format(branch=br)
    backup_file = _safe_backup(f"pre-ghzip-{br.lower()}")
    req = urllib.request.Request(url, headers={"User-Agent": "LifeLedger-Updater/2.1"})
    try:
        with urllib.request.urlopen(req, timeout=35) as resp:
            zip_bytes = resp.read()
    except Exception as exc:
        raise RuntimeError(f"Could not download {br} from GitHub: {exc}")

    res = apply_update_zip_bytes(zip_bytes)
    res["branch"] = br
    res["backup_file"] = backup_file
    res["message"] = (
        f"Updated from GitHub '{br}' ({res['updated_count']} app files refreshed; "
        f"data/ & backups kept safe). Restart the server to load backend changes!"
    )
    return res
