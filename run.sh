#!/usr/bin/env bash
set -euo pipefail

# Resolve the real directory containing run.sh (works from anywhere and across symlinks)
SCRIPT_PATH="$(readlink -f "$0" 2>/dev/null || realpath "$0" 2>/dev/null || echo "$0")"
APP_DIR="$(cd "$(dirname "$SCRIPT_PATH")" && pwd)"

show_error() {
  local msg="$1"
  echo "Dylan's super awesome amazing tracker error: $msg" >&2
  if [ ! -t 1 ]; then
    if command -v kdialog >/dev/null 2>&1; then
      kdialog --title "Dylan's super awesome amazing tracker" --error "$msg" >/dev/null 2>&1 || true
    elif command -v zenity >/dev/null 2>&1; then
      zenity --error --title="Dylan's super awesome amazing tracker" --text="$msg" >/dev/null 2>&1 || true
    elif command -v notify-send >/dev/null 2>&1; then
      notify-send -u critical "Dylan's super awesome amazing tracker" "$msg" >/dev/null 2>&1 || true
    fi
  fi
}

if [ ! -f "$APP_DIR/app.py" ] || [ ! -d "$APP_DIR/backend" ]; then
  show_error "Could not find app.py and backend/ next to run.sh.

Make sure you move the ENTIRE pulse-finance folder together (not just run.sh or the .desktop file)."
  exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
  show_error "python3 was not found. Please install Python 3."
  exit 1
fi

cd "$APP_DIR"
mkdir -p "$APP_DIR/data"

# Check if user explicitly asked for browser/headless/port flags
USE_ELECTRON=1
for arg in "$@"; do
  case "$arg" in
    --browser|--no-browser|--port|--host|--port=*|--host=*|-h|--help)
      USE_ELECTRON=0
      ;;
  esac
done

find_electron() {
  if [ -n "${PULSE_ELECTRON:-}" ] && [ -x "$PULSE_ELECTRON" ]; then
    echo "$PULSE_ELECTRON"
    return 0
  fi
  if command -v electron >/dev/null 2>&1; then
    command -v electron
    return 0
  fi
  local best=""
  for cand in /usr/lib/electron*/electron; do
    if [ -x "$cand" ]; then
      best="$cand"
    fi
  done
  if [ -n "$best" ]; then
    echo "$best"
    return 0
  fi
  return 1
}

if [ "$USE_ELECTRON" -eq 1 ] && [ -f "$APP_DIR/electron/main.js" ]; then
  if ELECTRON_BIN="$(find_electron)"; then
    if [ -t 1 ]; then
      exec "$ELECTRON_BIN" "$APP_DIR/electron"
    else
      exec "$ELECTRON_BIN" "$APP_DIR/electron" >>"$APP_DIR/data/pulse-finance.log" 2>&1
    fi
  fi
fi

# Fallback: Python server + Chrome/Brave standalone --app window (or default browser)
if [ -t 1 ]; then
  exec python3 "$APP_DIR/app.py" "$@"
else
  exec python3 "$APP_DIR/app.py" "$@" >>"$APP_DIR/data/pulse-finance.log" 2>&1
fi
