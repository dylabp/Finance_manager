#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
XDG_DATA="${XDG_DATA_HOME:-$HOME/.local/share}"

WIDGETS=(
  "com.lifeledger.widget:kde-plasma-widget"
  "com.lifeledger.strip:kde-plasma-widget-strip"
  "com.lifeledger.bills:kde-plasma-widget-bills"
  "com.lifeledger.tasks:kde-plasma-widget-tasks"
)

if [[ "${1:-}" == "--uninstall" || "${1:-}" == "-u" ]]; then
  echo "Removing LifeLedger KDE Plasma 6 widgets..."
  for entry in "${WIDGETS[@]}"; do
    wid="${entry%%:*}"
    if command -v kpackagetool6 >/dev/null 2>&1; then
      kpackagetool6 -t Plasma/Applet --remove "$wid" >/dev/null 2>&1 || true
    fi
    rm -rf "$XDG_DATA/plasma/plasmoids/$wid"
    echo "  Removed $wid"
  done
  exit 0
fi

if ! command -v kpackagetool6 >/dev/null 2>&1; then
  echo "Error: kpackagetool6 not found. This widget suite requires KDE Plasma 6." >&2
  exit 1
fi

# Install hicolor app icons so panel icons resolve on Breeze, Catppuccin, Papirus, etc.
if [[ -f "$SCRIPT_DIR/electron/icon.svg" ]]; then
  mkdir -p "$XDG_DATA/icons/hicolor/scalable/apps"
  cp -f "$SCRIPT_DIR/electron/icon.svg" "$XDG_DATA/icons/hicolor/scalable/apps/lifeledger.svg"
fi
if [[ -f "$SCRIPT_DIR/electron/icon.png" ]]; then
  mkdir -p "$XDG_DATA/icons/hicolor/256x256/apps"
  cp -f "$SCRIPT_DIR/electron/icon.png" "$XDG_DATA/icons/hicolor/256x256/apps/lifeledger.png"
fi

for entry in "${WIDGETS[@]}"; do
  wid="${entry%%:*}"
  wdir="$SCRIPT_DIR/widgets/${entry#*:}"
  if [[ ! -d "$wdir" ]]; then
    echo "Skipping missing $wdir"
    continue
  fi
  if [[ -d "$XDG_DATA/plasma/plasmoids/$wid" ]]; then
    echo "Upgrading $wid..."
    kpackagetool6 -t Plasma/Applet --upgrade "$wdir" || {
      kpackagetool6 -t Plasma/Applet --remove "$wid" >/dev/null 2>&1 || true
      kpackagetool6 -t Plasma/Applet --install "$wdir"
    }
  else
    echo "Installing $wid..."
    kpackagetool6 -t Plasma/Applet --install "$wdir"
  fi
done

echo ""
echo "Done! Installed all 4 LifeLedger KDE Plasma 6 widgets:"
echo "  - LifeLedger Dashboard       (panel icon + full popup)"
echo "  - LifeLedger Bottom Bar Strip (thin full-width strip for secondary monitor)"
echo "  - LifeLedger Bills & Meds    (upcoming 7-day bills + meds due)"
echo "  - LifeLedger Reminders & Shifts (interactive checklist + today's shift)"
echo ""
echo "Right-click your desktop or panel -> Add Widgets -> search 'LifeLedger'"
