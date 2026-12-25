#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WIDGET_DIR="$SCRIPT_DIR/kde-plasma-widget"
WIDGET_ID="com.lifeledger.widget"
XDG_DATA="${XDG_DATA_HOME:-$HOME/.local/share}"

if [[ "${1:-}" == "--uninstall" || "${1:-}" == "-u" ]]; then
  echo "Removing LifeLedger KDE Plasma widget..."
  if command -v kpackagetool6 >/dev/null 2>&1; then
    kpackagetool6 -t Plasma/Applet --remove "$WIDGET_ID" || true
  fi
  rm -rf "$XDG_DATA/plasma/plasmoids/$WIDGET_ID"
  echo "Removed."
  exit 0
fi

if ! command -v kpackagetool6 >/dev/null 2>&1; then
  echo "Error: kpackagetool6 not found. This widget requires KDE Plasma 6." >&2
  exit 1
fi

if [[ ! -d "$WIDGET_DIR" ]]; then
  echo "Error: Widget folder not found at $WIDGET_DIR" >&2
  exit 1
fi

# Install hicolor app icons so panel icon resolves on Breeze, Catppuccin, Papirus, etc.
if [[ -f "$SCRIPT_DIR/electron/icon.svg" ]]; then
  mkdir -p "$XDG_DATA/icons/hicolor/scalable/apps"
  cp -f "$SCRIPT_DIR/electron/icon.svg" "$XDG_DATA/icons/hicolor/scalable/apps/lifeledger.svg"
fi
if [[ -f "$SCRIPT_DIR/electron/icon.png" ]]; then
  mkdir -p "$XDG_DATA/icons/hicolor/256x256/apps"
  cp -f "$SCRIPT_DIR/electron/icon.png" "$XDG_DATA/icons/hicolor/256x256/apps/lifeledger.png"
fi

if [[ -d "$XDG_DATA/plasma/plasmoids/$WIDGET_ID" ]]; then
  echo "Upgrading LifeLedger KDE Plasma 6 widget..."
  kpackagetool6 -t Plasma/Applet --upgrade "$WIDGET_DIR" || {
    kpackagetool6 -t Plasma/Applet --remove "$WIDGET_ID" || true
    kpackagetool6 -t Plasma/Applet --install "$WIDGET_DIR"
  }
else
  echo "Installing LifeLedger KDE Plasma 6 widget..."
  kpackagetool6 -t Plasma/Applet --install "$WIDGET_DIR"
fi

echo ""
echo "Done! To add the widget:"
echo "  Right-click your desktop or panel -> Add Widgets -> search 'LifeLedger'"
echo "Tip: Enable 'Background Only' or 'Full App Window' autostart in LifeLedger Settings -> Notifications."
