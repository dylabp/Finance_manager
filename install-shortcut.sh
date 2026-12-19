#!/usr/bin/env bash
set -euo pipefail

# Installs an application-menu shortcut pointing to THIS folder's current location.
SCRIPT_PATH="$(readlink -f "$0" 2>/dev/null || realpath "$0" 2>/dev/null || echo "$0")"
APP_DIR="$(cd "$(dirname "$SCRIPT_PATH")" && pwd)"
TARGET_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
OUT_FILE="$TARGET_DIR/pulse-finance.desktop"

mkdir -p "$TARGET_DIR"
chmod +x "$APP_DIR/run.sh" "$APP_DIR/app.py" "$APP_DIR/install-shortcut.sh"

ICON_PATH="$APP_DIR/electron/icon.png"
if [ ! -f "$ICON_PATH" ]; then
  ICON_PATH="utilities-system-monitor"
fi

cat >"$OUT_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=Dylan's super awesome amazing tracker
Comment=Personal Life Hub — Finance, Work, School, Health & Hobbies
Path=$APP_DIR
Exec=$APP_DIR/run.sh
Icon=$ICON_PATH
StartupWMClass=Dylan's super awesome amazing tracker
Terminal=false
Categories=Office;Finance;
EOF

chmod +x "$OUT_FILE"
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$TARGET_DIR" >/dev/null 2>&1 || true
fi

echo "Installed menu shortcut: $OUT_FILE"
echo "Pointing to: $APP_DIR"
echo "You can now launch \"Dylan's super awesome amazing tracker\" from your app launcher!"
