#!/usr/bin/env bash
set -euo pipefail

# Installs an application-menu shortcut pointing to THIS folder's current location.
SCRIPT_PATH="$(readlink -f "$0" 2>/dev/null || realpath "$0" 2>/dev/null || echo "$0")"
APP_DIR="$(cd "$(dirname "$SCRIPT_PATH")/.." && pwd)"
TARGET_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICON_ROOT="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor"
OUT_FILE="$TARGET_DIR/lifeledger.desktop"

mkdir -p "$TARGET_DIR" "$ICON_ROOT/256x256/apps" "$ICON_ROOT/scalable/apps"
chmod +x "$APP_DIR/run.sh" "$APP_DIR/app.py" "$APP_DIR/scripts/install-shortcut.sh"

# Install icons into XDG hicolor theme so KDE Plasma / Catppuccin / all icon themes resolve them cleanly
ICON_VAL="utilities-system-monitor"
if [ -f "$APP_DIR/electron/icon.png" ]; then
  cp -f "$APP_DIR/electron/icon.png" "$ICON_ROOT/256x256/apps/lifeledger.png"
  ICON_VAL="lifeledger"
fi
if [ -f "$APP_DIR/electron/icon.svg" ]; then
  cp -f "$APP_DIR/electron/icon.svg" "$ICON_ROOT/scalable/apps/lifeledger.svg"
  ICON_VAL="lifeledger"
fi

cat >"$OUT_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=LifeLedger
Comment=Personal Life Hub — Finance, Work, School, Health & Hobbies
Path=$APP_DIR
Exec="$APP_DIR/run.sh"
TryExec=$APP_DIR/run.sh
Icon=$ICON_VAL
StartupWMClass=lifeledger
StartupNotify=true
X-KDE-StartupNotify=true
Terminal=false
Categories=Office;Finance;
EOF

chmod +x "$OUT_FILE"
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$TARGET_DIR" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t "$ICON_ROOT" >/dev/null 2>&1 || true
fi
if command -v kbuildsycoca6 >/dev/null 2>&1; then
  kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
elif command -v kbuildsycoca5 >/dev/null 2>&1; then
  kbuildsycoca5 --noincremental >/dev/null 2>&1 || true
fi

echo "Installed menu shortcut: $OUT_FILE"
echo "Pointing to: $APP_DIR"
echo "Tip: Unpin any old blank icon, launch LifeLedger from the app menu, then re-pin it to your taskbar!"
