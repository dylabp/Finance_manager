#!/usr/bin/env bash
set -euo pipefail

# Builds a self-contained Linux AppImage: dist/LifeLedger-x86_64.AppImage
# Requires: appimagetool (and python3 on the target system, which every desktop distro includes).
# Usage: ./installers/build_appimage.sh

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
DIST_DIR="$ROOT_DIR/dist"
APPDIR="$DIST_DIR/LifeLedger.AppDir"
OUT_APPIMAGE="${OUT_APPIMAGE:-$DIST_DIR/LifeLedger-x86_64.AppImage}"

rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib/lifeledger" "$APPDIR/usr/share/icons/hicolor/256x256/apps" "$APPDIR/usr/share/icons/hicolor/scalable/apps"

# Copy LifeLedger app code (strictly excluding data/, .git/, caches, zips, dist/)
python3 - "$ROOT_DIR" "$APPDIR/usr/lib/lifeledger" <<'PY'
import shutil, sys
from pathlib import Path

src = Path(sys.argv[1])
dst = Path(sys.argv[2])
skip_top = {"data", ".git", ".github", "dist", "build", "__pycache__", "lifeledger-portable.zip"}

for p in src.rglob("*"):
    rel = p.relative_to(src)
    if not rel.parts:
        continue
    if rel.parts[0] in skip_top or "__pycache__" in rel.parts:
        continue
    if p.suffix in (".pyc", ".db", ".db-wal", ".db-shm", ".log", ".AppImage"):
        continue
    out = dst / rel
    if p.is_dir():
        out.mkdir(parents=True, exist_ok=True)
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, out)
PY

# Bundle Electron runtime if provided via ELECTRON_DIST_DIR (used by GitHub Actions) or system /usr/lib/electron*
ELECTRON_SRC="${ELECTRON_DIST_DIR:-}"
if [ -z "$ELECTRON_SRC" ]; then
  for cand in /usr/lib/electron*; do
    if [ -x "$cand/electron" ]; then
      ELECTRON_SRC="$cand"
    fi
  done
fi
if [ -n "$ELECTRON_SRC" ] && [ -d "$ELECTRON_SRC" ]; then
  echo "Bundling Electron runtime from: $ELECTRON_SRC"
  mkdir -p "$APPDIR/usr/lib/electron"
  cp -a "$ELECTRON_SRC/." "$APPDIR/usr/lib/electron/"
  chmod +x "$APPDIR/usr/lib/electron/electron"
else
  echo "Note: No Electron runtime directory found; AppRun will use system electron or Chrome/Brave app mode."
fi

# AppRun launcher — stores user data persistently outside the read-only AppImage!
cat >"$APPDIR/AppRun" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
HERE="$(dirname "$(readlink -f "$0")")"
APP_ROOT="$HERE/usr/lib/lifeledger"
export LIFELEDGER_DATA_DIR="${LIFELEDGER_DATA_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/lifeledger/data}"
export LIFELEDGER_APPIMAGE="1"
mkdir -p "$LIFELEDGER_DATA_DIR"

if [ -x "$HERE/usr/lib/electron/electron" ]; then
  exec "$HERE/usr/lib/electron/electron" --no-sandbox --class=lifeledger --name=lifeledger "$APP_ROOT/electron" "$@"
fi
if command -v electron >/dev/null 2>&1; then
  exec electron --class=lifeledger --name=lifeledger "$APP_ROOT/electron" "$@"
fi
exec python3 "$APP_ROOT/app.py" "$@"
EOF
chmod +x "$APPDIR/AppRun"

# Desktop entry & icons inside AppDir
cat >"$APPDIR/lifeledger.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=LifeLedger
Comment=Personal Life Hub — Finance, Work, School, Health & Hobbies
Exec=AppRun
Icon=lifeledger
StartupWMClass=lifeledger
StartupNotify=true
X-KDE-StartupNotify=true
Terminal=false
Categories=Office;Finance;
EOF

if [ -f "$ROOT_DIR/electron/icon.png" ]; then
  cp "$ROOT_DIR/electron/icon.png" "$APPDIR/lifeledger.png"
  cp "$ROOT_DIR/electron/icon.png" "$APPDIR/usr/share/icons/hicolor/256x256/apps/lifeledger.png"
  ln -sf lifeledger.png "$APPDIR/.DirIcon"
fi
if [ -f "$ROOT_DIR/electron/icon.svg" ]; then
  cp "$ROOT_DIR/electron/icon.svg" "$APPDIR/usr/share/icons/hicolor/scalable/apps/lifeledger.svg"
fi

# Locate appimagetool
APPIMAGETOOL="${APPIMAGETOOL:-$(command -v appimagetool || true)}"
if [ -z "$APPIMAGETOOL" ]; then
  echo ""
  echo "AppDir staged successfully at: $APPDIR"
  echo "To pack it into an .AppImage, install appimagetool (or let GitHub Actions build it automatically on release tags):"
  echo "  curl -L -o /tmp/appimagetool https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"
  echo "  chmod +x /tmp/appimagetool"
  echo "  APPIMAGETOOL=/tmp/appimagetool ./installers/build_appimage.sh"
  exit 1
fi

mkdir -p "$DIST_DIR"
ARCH=x86_64 "$APPIMAGETOOL" --no-appstream "$APPDIR" "$OUT_APPIMAGE"
chmod +x "$OUT_APPIMAGE"
echo "Built AppImage: $OUT_APPIMAGE"
