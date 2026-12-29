#!/usr/bin/env bash
set -euo pipefail

# One-click Desktop + Application Menu shortcut creator for Linux (KDE Plasma / GNOME / CachyOS).
SCRIPT_PATH="$(readlink -f "$0" 2>/dev/null || realpath "$0" 2>/dev/null || echo "$0")"
APP_DIR="$(cd "$(dirname "$SCRIPT_PATH")/.." && pwd)"
cd "$APP_DIR"

python3 -c "from backend.shortcuts import create_desktop_shortcut; r = create_desktop_shortcut(True); print(r['message']); [print('  ->', p) for p in r['created']]"

echo ""
echo "Done! On KDE Plasma, right-click the new icon on your Desktop and choose 'Trust and Launch' if prompted the first time."
if [ -t 0 ]; then
  read -r -p "Press Enter to close..." _ || true
fi
