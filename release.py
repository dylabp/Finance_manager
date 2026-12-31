#!/usr/bin/env python3
"""One-command release for LifeLedger (app + sync server).

Bumps versions in BOTH repos, adds changelog + README entries, rebundles the
Mobile PWA, runs syntax checks, then commits and pushes both repos.

Versioning policy (semver):
  patch  bug fixes, copy/doc tweaks, small features   12.19.6 -> 12.19.7  (roll to the next minor at about .20)
  minor  a substantial new feature set                 12.19.7 -> 12.20.0
  major  schema / sync-format / updater changes        12.20.0 -> 13.0.0
The server bumps with the same kind (10.x.y) since it bundles the PWA.
Pushing to main/master makes CI build and publish the GitHub Release automatically (see .github/workflows).

Usage:
  python3 release.py patch "Short title" -n "What changed" -n "Another change"
  python3 release.py minor "Title" -n "..." --branch Beta     # test channel first
  python3 release.py patch "Title" -n "..." --dry-run          # preview only
Flags: --branch (main|Beta|ALPHA; server uses master for main), --no-push, --dry-run.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent
SERVER = next((APP.parent / n for n in ("life_ledger_server", "Life_Ledger_Server", "lifeledger-sync-server") if (APP.parent / n).is_dir()), None)
SKIP_DIRS = {".git", "node_modules", "__pycache__", "pwa", "data", "dist"}
SKIP_FILES = {"changelog.py", "README.md", "CHANGELOG.md", "release.py"}  # release.py: its docstring examples must not be rewritten
TRAILER = "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"


def read_ver(path: Path, name: str) -> str:
    m = re.search(rf'^{name}\s*=\s*"([^"]+)"', path.read_text(encoding="utf-8"), re.M)
    if not m:
        raise SystemExit(f"{name} not found in {path}")
    return m.group(1)


def bump(ver: str, kind: str) -> str:
    a, b, c = (int(x) for x in ver.split("."))
    return {"patch": f"{a}.{b}.{c + 1}", "minor": f"{a}.{b + 1}.0", "major": f"{a + 1}.0.0"}[kind]


def vre(v: str) -> re.Pattern:
    return re.compile(r"(?<![\d.])" + re.escape(v) + r"(?!\d)(?!\.\d)")


def replace_in_repo(repo: Path, old: str, new: str, dry: bool) -> list[str]:
    pat, changed = vre(old), []
    for p in sorted(repo.rglob("*")):
        if not p.is_file() or p.name in SKIP_FILES or any(part in SKIP_DIRS for part in p.relative_to(repo).parts):
            continue
        try:
            txt = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        out = pat.sub(new, txt)
        if out != txt:
            changed.append(str(p.relative_to(repo)))
            if not dry:
                p.write_text(out, encoding="utf-8")
    return changed


def add_changelog(path: Path, list_name: str, ver: str, title: str, highlights: list[str], dry: bool) -> None:
    s = path.read_text(encoding="utf-8")
    head = f"{list_name} = [\n"
    if s.count(head) != 1:
        raise SystemExit(f"Cannot find '{head.strip()}' in {path}")
    hl = "".join(f"            {json.dumps(h, ensure_ascii=False)},\n" for h in highlights)
    entry = (
        "    {\n"
        f'        "version": "{ver}",\n'
        f'        "date": "{dt.date.today().isoformat()}",\n'
        '        "channel": "release",\n'
        f'        "title": {json.dumps(f"Release v{ver} — {title}", ensure_ascii=False)},\n'
        '        "highlights": [\n'
        f"{hl}"
        "        ],\n"
        "    },\n"
    )
    if not dry:
        path.write_text(s.replace(head, head + entry, 1), encoding="utf-8")


def update_readme(path: Path, pairs: list[tuple[str, str]], ver: str, summary: str, dry: bool) -> None:
    lines = path.read_text(encoding="utf-8").split("\n")
    for i in range(min(8, len(lines))):
        for old, new in pairs:
            lines[i] = vre(old).sub(new, lines[i])
    s = "\n".join(lines)
    for old, new in pairs:  # "(currently "X")" style mentions
        s = s.replace(f'(currently "{old}")', f'(currently "{new}")')
    old_ver = pairs[0][0]
    key = f"- **`v{old_ver}` (Current)**"
    if s.count(key) != 1:
        raise SystemExit(f"README current-release marker for v{old_ver} not found exactly once in {path}")
    s = s.replace(key, f"- **`v{ver}` (Current)** — {summary}\n- **`v{old_ver}`**")
    if not dry:
        path.write_text(s, encoding="utf-8")


def run(cmd: list[str], cwd: Path, check: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    if check and r.returncode != 0:
        raise SystemExit(f"FAILED {' '.join(cmd)} in {cwd}:\n{r.stdout}{r.stderr}")
    return r


_CATALOG_CHECK = r"""
import json, sys
sys.dont_write_bytecode = True
sys.path.insert(0, ".")
from backend import db
cat = json.load(open("static/integrations_catalog.json", encoding="utf-8"))
dests = {d["id"] for d in cat["destinations"]}
errs, keys, kinds = [], {}, {}
for src in cat["sources"]:
    for d in dests:
        sl = src.get(d)
        if not sl:
            continue
        k = sl["key"]
        if k in keys: errs.append(f"duplicate key {k} ({keys[k]} and {src['id']})")
        keys[k] = src["id"]
        want = "true" if sl.get("default", True) else "false"
        if db.DEFAULT_SETTINGS.get(k) != want: errs.append(f"{k}: catalog default {want} != DEFAULT_SETTINGS {db.DEFAULT_SETTINGS.get(k)}")
        for kd in sl.get("kinds") or []:
            if (d, kd) in kinds: errs.append(f"kind {kd} mapped twice in {d}")
            kinds[(d, kd)] = src["id"]
    unknown = set(src) - dests - {"id", "label", "icon", "module", "desc"}
    if unknown: errs.append(f"{src['id']}: unknown destination(s) {sorted(unknown)}")
body = json.dumps(cat, ensure_ascii=False, separators=(",", ":"))
if body not in open("static/integrations_catalog.js", encoding="utf-8").read(): errs.append("static/integrations_catalog.js is stale (run package_pwa.py)")
print("\n".join(errs)); sys.exit(1 if errs else 0)
"""


def check_integrations_catalog() -> None:
    r = subprocess.run([sys.executable, "-I", "-B", "-c", _CATALOG_CHECK], cwd=APP, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("Integrations catalog check failed:\n" + (r.stdout + r.stderr).strip())


def check_release_workflows() -> None:
    """The CI release workflows must exist and still publish only from the main branch (no YAML lib needed)."""
    for repo, main_branch in ((APP, "main"), (SERVER, "master")):
        wf = repo / ".github" / "workflows" / "build-release.yml"
        if not wf.is_file():
            raise SystemExit(f"{repo.name}: missing {wf.relative_to(repo)}")
        text = wf.read_text(encoding="utf-8")
        for needle in (f"branches: [{main_branch}, Beta, ALPHA]", "softprops/action-gh-release", "prepare_electron_runtime.py", "LifeLedger"):
            if needle not in text:
                raise SystemExit(f"{repo.name}: build-release.yml no longer contains {needle!r}; was it edited by mistake?")
        for helper in ("installers/prepare_electron_runtime.py", "installers/release_notes.py"):
            if not (repo / helper).is_file():
                raise SystemExit(f"{repo.name}: missing {helper} (the release workflow needs it)")


def checks() -> None:
    run([sys.executable, "-m", "py_compile", *map(str, (APP / "backend").glob("*.py")), str(APP / "app.py"), str(APP / "package_pwa.py"), *map(str, (APP / "installers").glob("*.py"))], APP)
    run([sys.executable, "-m", "py_compile", *map(str, (SERVER / "sync_server").glob("*.py")), *map(str, (SERVER / "installers").glob("*.py"))], SERVER)
    check_integrations_catalog()
    check_release_workflows()
    for f in ("static/app.js", "static/views.js", "static/charts.js", "static/integrations_catalog.js", "mobile/app.js", "mobile/analytics.js", "electron/main.js"):
        run(["node", "--check", f], APP)
    run(["node", "--check", "electron/main.js"], SERVER)
    for repo in (APP, SERVER):  # leave no cache clutter behind
        for d in repo.rglob("__pycache__"):
            for f in d.iterdir():
                f.unlink()
            d.rmdir()


def promote(src: str, dst: str, dry: bool) -> None:
    """Fast-forward dst to src in both repos (ALPHA->Beta or Beta->main), run checks, push. Never force-pushes."""
    if (src, dst) not in (("ALPHA", "Beta"), ("Beta", "main")):
        raise SystemExit("promote supports: ALPHA Beta | Beta main")
    if SERVER is None:
        raise SystemExit("Sync server repo folder not found next to this one.")
    plan = []
    for repo in (APP, SERVER):
        s_b = "master" if src == "main" else src
        d_b = "master" if (dst == "main" and repo is SERVER) else dst
        if repo is SERVER and src == "main":
            s_b = "master"
        if run(["git", "status", "--porcelain"], repo).stdout.strip():
            raise SystemExit(f"{repo.name} has uncommitted changes; commit or stash first.")
        orig = run(["git", "symbolic-ref", "--short", "-q", "HEAD"], repo, check=False).stdout.strip() or "ALPHA"
        run(["git", "fetch", "-q", "origin"], repo)
        ok = run(["git", "merge-base", "--is-ancestor", f"origin/{d_b}", f"origin/{s_b}"], repo, check=False).returncode == 0
        if not ok:
            raise SystemExit(f"{repo.name}: origin/{d_b} is not an ancestor of origin/{s_b}; cannot fast-forward. Merge by hand.")
        n = run(["git", "rev-list", "--count", f"origin/{d_b}..origin/{s_b}"], repo).stdout.strip()
        print(f"{repo.name}: {d_b} <- {s_b} ({n} commit(s))")
        plan.append((repo, s_b, d_b, orig))
    if dry:
        print("dry run complete — nothing changed.")
        return
    for repo, s_b, d_b, orig in plan:
        run(["git", "checkout", "-q", d_b], repo)
        run(["git", "merge", "--ff-only", "-q", f"origin/{s_b}"], repo)
    try:
        checks()
    except SystemExit:
        for repo, s_b, d_b, orig in plan:
            run(["git", "checkout", "-q", orig], repo, check=False)
        raise
    for repo, s_b, d_b, orig in plan:
        run(["git", "push", "-q", "origin", d_b], repo)
        run(["git", "checkout", "-q", orig], repo)
        print(f"{repo.name}: pushed {d_b}, back on {orig}")


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "promote":
        pa = argparse.ArgumentParser(prog="release.py promote")
        pa.add_argument("cmd")
        pa.add_argument("src", choices=("ALPHA", "Beta"))
        pa.add_argument("dst", choices=("Beta", "main"))
        pa.add_argument("--dry-run", action="store_true")
        pr = pa.parse_args()
        promote(pr.src, pr.dst, pr.dry_run)
        return
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=("patch", "minor", "major"))
    ap.add_argument("title")
    ap.add_argument("-n", "--note", action="append", default=[], help="changelog highlight (repeatable)")
    ap.add_argument("--branch", default="main", choices=("main", "Beta", "ALPHA"))
    ap.add_argument("--no-push", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if SERVER is None:
        raise SystemExit("Sync server repo folder not found next to this one.")
    if not a.note:
        raise SystemExit("Add at least one -n/--note highlight so the changelog is meaningful.")
    dry = a.dry_run

    old_app, old_srv = read_ver(APP / "backend" / "db.py", "APP_VERSION"), read_ver(SERVER / "sync_server" / "db.py", "SERVER_VERSION")
    new_app, new_srv = bump(old_app, a.kind), bump(old_srv, a.kind)
    srv_branch = "master" if a.branch == "main" else a.branch
    print(f"{'[DRY RUN] ' if dry else ''}{a.kind}: app {old_app} -> {new_app} | server {old_srv} -> {new_srv} | branch {a.branch}/{srv_branch}")

    for repo, name in ((APP, "app"), (SERVER, "server")):
        cur = run(["git", "symbolic-ref", "--short", "-q", "HEAD"], repo, check=False).stdout.strip()
        want = a.branch if repo is APP else srv_branch
        if cur != want:
            raise SystemExit(f"{name} repo is on '{cur or 'detached HEAD'}', expected '{want}'. Switch branches first.")

    summary = "; ".join(a.note)
    f1 = replace_in_repo(APP, old_app, new_app, dry) + replace_in_repo(APP, old_srv, new_srv, dry)
    f2 = replace_in_repo(SERVER, old_srv, new_srv, dry) + replace_in_repo(SERVER, old_app, new_app, dry)
    print(f"version strings: {len(f1)} app files, {len(f2)} server files")
    add_changelog(APP / "backend" / "changelog.py", "CHANGELOG", new_app, a.title, a.note, dry)
    add_changelog(SERVER / "sync_server" / "changelog.py", "SERVER_CHANGELOG", new_srv, f"{a.title} + Mobile PWA v{new_app}",
                  [f"Bundles Mobile PWA v{new_app}."] + a.note, dry)
    update_readme(APP / "README.md", [(old_app, new_app), (old_srv, new_srv)], new_app, f"{summary} (`Life_Ledger_Server v{new_srv}`).", dry)
    update_readme(SERVER / "README.md", [(old_srv, new_srv), (old_app, new_app)], new_srv, f"{summary} Bundles Mobile PWA `v{new_app}`.", dry)
    if dry:
        print("dry run complete — nothing written.")
        return

    run([sys.executable, "package_pwa.py", str(SERVER / "pwa")], APP)
    checks()
    msg = f"v{{v}}: {a.title}\n\n{TRAILER}"
    for repo, v, br in ((APP, new_app, a.branch), (SERVER, new_srv, srv_branch)):
        run(["git", "add", "-A"], repo)
        staged = run(["git", "diff", "--cached", "--name-only"], repo).stdout.splitlines()
        leaked = [f for f in staged if f.startswith("plugins/") or f.endswith("config.env")]
        if leaked:  # private plugins and their config must never reach the public repos
            run(["git", "reset", "-q"], repo)
            raise SystemExit(f"{repo.name}: refusing to commit private plugin files: {', '.join(leaked[:5])}")
        run(["git", "commit", "-q", "-m", msg.format(v=v)], repo)
        if not a.no_push:
            run(["git", "push", "-q", "origin", br], repo)
        print(f"{repo.name}: committed v{v}" + ("" if a.no_push else f" and pushed to {br}"))


if __name__ == "__main__":
    main()
