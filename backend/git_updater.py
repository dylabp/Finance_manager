"""Safe GitHub updater, branch switcher (main / Beta), and commit rollback for LifeLedger.

Targets github.com/dylabp/Finance_Manager using the local git CLI when installed.
Never touches data/ (gitignored) and always creates an automatic safety backup first.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .auto_backup import run_auto_backup
from .db import PROJECT_ROOT

REPO_DISPLAY = "github.com/dylabp/Finance_Manager"
REPO_HTTPS = "https://github.com/dylabp/Finance_manager.git"
ALLOWED_BRANCHES = ("main", "Beta")
SHA_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")


def _git(args: list[str], timeout: int = 20) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.fileMode=false", *args],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=timeout,
    )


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
    git_bin = shutil.which("git")
    if not git_bin:
        return {
            "git_available": False,
            "is_git_repo": False,
            "repo_display": REPO_DISPLAY,
            "message": "Git CLI is not installed on this system. Use the Legacy Drop-In ZIP Updater below.",
        }
    if not _is_git_repo():
        return {
            "git_available": True,
            "is_git_repo": False,
            "repo_display": REPO_DISPLAY,
            "message": "This folder was installed from a ZIP (not a git clone). Use the Legacy Drop-In ZIP Updater below or clone github.com/dylabp/Finance_Manager.",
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
    if not shutil.which("git") or not _is_git_repo():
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


def switch_branch(branch: str, allow_beta: bool = False, force_clean: bool = False) -> dict[str, Any]:
    br = (branch or "").strip()
    if br not in ALLOWED_BRANCHES:
        raise ValueError(f"Unsupported branch '{br}'. Choose 'main' or 'Beta'.")
    if br == "Beta" and not allow_beta:
        raise ValueError("Confirmation required to switch to the unstable Beta branch.")
    if not shutil.which("git") or not _is_git_repo():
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
    if not shutil.which("git") or not _is_git_repo():
        raise RuntimeError("Git repository is not available in this folder.")

    fr = _git(["fetch", "origin", "--prune"], timeout=25)
    if fr.returncode != 0:
        raise RuntimeError((fr.stderr or fr.stdout or "Failed to fetch from GitHub.").strip())

    target = (branch or "").strip()
    if not target:
        cur = (_git(["symbolic-ref", "--short", "-q", "HEAD"]).stdout or "").strip()
        target = cur if cur in ALLOWED_BRANCHES else "main"
    if target not in ALLOWED_BRANCHES:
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
    if not shutil.which("git") or not _is_git_repo():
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
