#!/usr/bin/env python3
"""Bundle LifeLedger Mobile PWA from Finance_manager into Life_Ledger_Server/pwa/.

Single source of truth stays inside Finance_manager/mobile/ and static/sync_crypto.js.
Run this after updating Finance_manager/mobile/ before packaging or pushing Life_Ledger_Server.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MOBILE_DIR = ROOT / "mobile"
STATIC_DIR = ROOT / "static"
def _default_target() -> Path:
    for name in ("life_ledger_server", "Life_Ledger_Server", "lifeledger-sync-server"):
        cand = ROOT.parent / name
        if cand.is_dir():
            return cand / "pwa"
    return ROOT.parent / "life_ledger_server" / "pwa"


DEFAULT_TARGET = _default_target()


def read_app_version() -> str:
    txt = (ROOT / "backend" / "db.py").read_text(encoding="utf-8")
    m = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', txt, re.M)
    return m.group(1) if m else "3.0.1-alpha"


def bundle(target: Path) -> None:
    if not MOBILE_DIR.is_dir():
        raise SystemExit(f"Missing mobile/ directory at {MOBILE_DIR}")
    target.mkdir(parents=True, exist_ok=True)
    # Remove stale files inside target only
    for old in list(target.iterdir()):
        if old.is_file():
            old.unlink()
        elif old.is_dir():
            shutil.rmtree(old)

    copied = []
    for src in sorted(MOBILE_DIR.iterdir()):
        if src.is_file():
            shutil.copy2(src, target / src.name)
            copied.append(src.name)

    for shared in ("sync_crypto.js", "vault_crypto.js", "mail_crypto.js", "feature_wizards.js", "about_catalog.js", "med_catalog.js", "supplement_catalog.js", "vehicle_catalog.js", "saved_suggestions.js", "community.js", "syllabus_parser.js", "bug_reporter.js", "wrapped.js", "financial_plans_calc.js", "dg_flight_helper.js", "dg_map_picker.js", "dev_sims.js", "apple-touch-icon.png"):
        sp = STATIC_DIR / shared
        if not sp.is_file():
            raise SystemExit(f"Missing shared asset: {sp}")
        shutil.copy2(sp, target / shared)
        copied.append(shared)

    ver = read_app_version()
    # Keep PWA_VERSION inside bundled pwa/app.js, pwa/sw.js, and pwa/index.html locked to APP_VERSION
    for fname, pat, repl in (
        ("app.js", r'(const\s+PWA_VERSION\s*=\s*")[^"]+(")', rf'\g<1>{ver}\g<2>'),
        ("sw.js", r'(const\s+PWA_VERSION\s*=\s*")[^"]+(")', rf'\g<1>{ver}\g<2>'),
        ("index.html", r'(\?v=)[^"\s>]+', rf'\g<1>{ver}'),
    ):
        fp = target / fname
        if fp.is_file():
            orig = fp.read_text(encoding="utf-8")
            patched = re.sub(pat, repl, orig)
            if patched != orig:
                fp.write_text(patched, encoding="utf-8")
    meta = {
        "pwa_version": ver,
        "bundled_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "source_repo": "github.com/dylabp/Finance_manager",
        "files": sorted(copied),
    }
    (target / "pwa_version.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    # Also keep Server Admin Console's About Hub in sync from the single source of truth
    web_dir = target.parent / "web"
    if web_dir.is_dir():
        shutil.copy2(STATIC_DIR / "about_catalog.js", web_dir / "about_catalog.js")
    print(f"Bundled LifeLedger Mobile PWA v{ver} ({len(copied)} assets) -> {target}")


if __name__ == "__main__":
    out_dir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_TARGET
    bundle(out_dir)
