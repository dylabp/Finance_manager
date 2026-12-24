#!/usr/bin/env bash
set -euo pipefail

# LifeLedger Desktop — One-Click Auto-Installer (Linux / macOS)
# Auto-installs Python 3, pip/venv, and Git CLI if missing (plus requirements.txt if any packages are added).

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$APP_DIR"

echo "=================================================="
echo "  LifeLedger Desktop Installer"
echo "=================================================="

SUDO=""
if [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1; then
  SUDO="sudo"
fi

install_pkgs() {
  if command -v apt-get >/dev/null 2>&1; then
    $SUDO apt-get update -y && $SUDO apt-get install -y "$@"
  elif command -v pacman >/dev/null 2>&1; then
    $SUDO pacman -Sy --noconfirm "$@"
  elif command -v dnf >/dev/null 2>&1; then
    $SUDO dnf install -y "$@"
  elif command -v yum >/dev/null 2>&1; then
    $SUDO yum install -y "$@"
  elif command -v zypper >/dev/null 2>&1; then
    $SUDO zypper --non-interactive install "$@"
  elif command -v apk >/dev/null 2>&1; then
    $SUDO apk add --no-cache "$@"
  elif command -v brew >/dev/null 2>&1; then
    brew install "$@"
  else
    echo "WARNING: No supported package manager found. Please install manually: $*" >&2
    return 1
  fi
}

NEED_PY=0
NEED_GIT=0
if ! command -v python3 >/dev/null 2>&1; then NEED_PY=1; fi
if ! command -v git >/dev/null 2>&1; then NEED_GIT=1; fi

if [ "$NEED_PY" -eq 1 ] || [ "$NEED_GIT" -eq 1 ]; then
  PKGS=()
  if command -v apt-get >/dev/null 2>&1; then
    [ "$NEED_PY" -eq 1 ] && PKGS+=(python3 python3-pip python3-venv)
    [ "$NEED_GIT" -eq 1 ] && PKGS+=(git)
  elif command -v pacman >/dev/null 2>&1; then
    [ "$NEED_PY" -eq 1 ] && PKGS+=(python python-pip)
    [ "$NEED_GIT" -eq 1 ] && PKGS+=(git)
  elif command -v brew >/dev/null 2>&1; then
    [ "$NEED_PY" -eq 1 ] && PKGS+=(python)
    [ "$NEED_GIT" -eq 1 ] && PKGS+=(git)
  else
    [ "$NEED_PY" -eq 1 ] && PKGS+=(python3 python3-pip)
    [ "$NEED_GIT" -eq 1 ] && PKGS+=(git)
  fi
  echo "-> Installing missing prerequisites: ${PKGS[*]}"
  install_pkgs "${PKGS[@]}" || true
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: Python 3 is still not installed. Please install Python 3.10+ and retry." >&2
  exit 1
fi

echo "✓ Python: $(python3 --version)"
if command -v git >/dev/null 2>&1; then
  echo "✓ Git:    $(git --version)"
else
  echo "! Git CLI not found (optional — needed only for Git-based Auto Updater)."
fi

# Install any active Python deps if requirements.txt has non-comment lines
if [ -f "$APP_DIR/requirements.txt" ] && grep -Eq '^[[:space:]]*[A-Za-z0-9]' "$APP_DIR/requirements.txt"; then
  echo "-> Installing Python packages from requirements.txt..."
  python3 -m pip install --user -r "$APP_DIR/requirements.txt" || true
fi

echo ""
echo "Setup complete! Launch LifeLedger with: ./run.sh"
