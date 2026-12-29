#!/usr/bin/env bash
set -euo pipefail

# Builds native CachyOS / Arch Linux package: dist/LifeLedger-CachyOS-Arch-x86_64.pkg.tar.zst
# Install with: sudo pacman -U dist/LifeLedger-CachyOS-Arch-x86_64.pkg.tar.zst
# Works anywhere with Python 3 + tar + zstd (no network/pacman mirrors needed).

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
VER="$(python3 -c "import re,pathlib; m=re.search(r'^APP_VERSION\s*=\s*\"([^\"]+)\"', pathlib.Path('$ROOT_DIR/backend/db.py').read_text(), re.M); print(m.group(1) if m else '12.20.10')")"
PKGVER="${VER//-/_}"
STAGE="$ROOT_DIR/dist/arch-stage"
OUT="$ROOT_DIR/dist/LifeLedger-CachyOS-Arch-x86_64.pkg.tar.zst"

rm -rf "$STAGE"
mkdir -p "$STAGE/opt/lifeledger" "$STAGE/usr/bin" "$STAGE/usr/share/applications" "$STAGE/usr/share/icons/hicolor/256x256/apps" "$STAGE/usr/share/icons/hicolor/scalable/apps"

python3 - "$ROOT_DIR" "$STAGE/opt/lifeledger" <<'PY'
import shutil, sys
from pathlib import Path
src, dst = Path(sys.argv[1]), Path(sys.argv[2])
skip_top = {"data", ".git", ".github", "dist", "build", "__pycache__", "lifeledger-portable.zip", "electron-runtime"}
for p in src.rglob("*"):
    rel = p.relative_to(src)
    if not rel.parts or rel.parts[0] in skip_top or "__pycache__" in rel.parts:
        continue
    if p.suffix in (".pyc", ".db", ".db-wal", ".db-shm", ".log", ".AppImage", ".deb", ".zst"):
        continue
    out = dst / rel
    if p.is_dir(): out.mkdir(parents=True, exist_ok=True)
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, out)
PY

cat >"$STAGE/usr/bin/lifeledger" <<'EOF'
#!/usr/bin/env bash
export LIFELEDGER_DATA_DIR="${LIFELEDGER_DATA_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/lifeledger/data}"
mkdir -p "$LIFELEDGER_DATA_DIR"
exec /opt/lifeledger/run.sh "$@"
EOF
chmod +x "$STAGE/usr/bin/lifeledger" "$STAGE/opt/lifeledger/run.sh" "$STAGE/opt/lifeledger/app.py"

cat >"$STAGE/usr/share/applications/lifeledger.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=LifeLedger
Comment=Personal Life Hub — Finance, Work, School, Health & Hobbies
Exec=/usr/bin/lifeledger
Icon=lifeledger
StartupWMClass=lifeledger
StartupNotify=true
X-KDE-StartupNotify=true
Terminal=false
Categories=Office;Finance;
EOF

cp "$ROOT_DIR/electron/icon.png" "$STAGE/usr/share/icons/hicolor/256x256/apps/lifeledger.png"
cp "$ROOT_DIR/electron/icon.svg" "$STAGE/usr/share/icons/hicolor/scalable/apps/lifeledger.svg"

SIZE="$(du -sb "$STAGE" | awk '{print $1}')"
BUILD_DATE="$(date +%s)"

cat >"$STAGE/.PKGINFO" <<EOF
pkgname = lifeledger
pkgbase = lifeledger
pkgver = ${PKGVER}-1
pkgdesc = LifeLedger Personal Life Hub (local-first, zero external dependencies)
url = https://github.com/dylabp/Finance_Manager
builddate = ${BUILD_DATE}
packager = LifeLedger <local@localhost>
size = ${SIZE}
arch = x86_64
license = MIT
depend = python
optdepend = electron: standalone native desktop window
EOF

mkdir -p "$ROOT_DIR/dist"
(cd "$STAGE" && tar --sort=name --owner=0 --group=0 -cf - .PKGINFO opt usr | zstd -q -f -o "$OUT")
rm -rf "$STAGE"
echo "Built Arch/CachyOS package: $OUT"
