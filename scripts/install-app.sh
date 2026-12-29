#!/usr/bin/env bash
set -euo pipefail

# LifeLedger Desktop — One-Click Auto-Installer & Repair Tool (Linux / macOS)
# Usage:
#   scripts/install-app.sh                  Install/check prerequisites (prompts for repair)
#   scripts/install-app.sh --repair         Force-repair code from GitHub (keeps data/ safe!)
#   scripts/install-app.sh --repair Beta    Repair from a specific branch (main | Beta | ALPHA)
# (Backup tool: Settings -> System -> Desktop setup does the same thing inside the app.)

# Works from scripts/ (normal) or when the file was downloaded into the app root.
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
if [ ! -f "$APP_DIR/app.py" ] && [ -f "$APP_DIR/../app.py" ]; then APP_DIR="$(cd "$APP_DIR/.." && pwd)"; fi
cd "$APP_DIR"

REPAIR_MODE=0
BRANCH="main"
for arg in "$@"; do
  case "$arg" in
    --repair|-r|repair) REPAIR_MODE=1 ;;
    main|Beta|ALPHA|beta|alpha)
      case "$arg" in
        beta) BRANCH="Beta" ;;
        alpha) BRANCH="ALPHA" ;;
        *) BRANCH="$arg" ;;
      esac
      ;;
    --help|-h)
      echo "Usage: scripts/install-app.sh [--repair] [main|Beta|ALPHA]"
      exit 0
      ;;
  esac
done

echo "=================================================="
echo "  LifeLedger Desktop Installer & Repair Tool"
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

run_repair() {
  local br="${1:-main}"
  echo ""
  echo "--------------------------------------------------"
  echo "  Repairing LifeLedger code from GitHub ($br)"
  echo "  Your personal data/ folder will NOT be touched!"
  echo "--------------------------------------------------"

  # 1. Safety backup of local SQLite DB before changing any code
  if [ -f "$APP_DIR/data/pulse_finance.db" ]; then
    mkdir -p "$APP_DIR/data/backups"
    local ts
    ts="$(date +%Y%m%d-%H%M%S)"
    cp -f "$APP_DIR/data/pulse_finance.db" "$APP_DIR/data/backups/pre-repair-${ts}.db"
    echo "✓ Saved DB backup: data/backups/pre-repair-${ts}.db"
  fi

  # 2. Clear stale Python bytecode caches
  find "$APP_DIR" -path "$APP_DIR/data" -prune -o -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
  find "$APP_DIR" -path "$APP_DIR/data" -prune -o -type f -name "*.pyc" -delete 2>/dev/null || true
  echo "✓ Cleared stale __pycache__ files."

  # 3. Prefer Git when available inside a git repo; otherwise download clean GitHub ZIP
  if [ -d "$APP_DIR/.git" ] && command -v git >/dev/null 2>&1; then
    echo "-> Updating via Git (origin/$br)..."
    git -c safe.directory='*' fetch origin "$br"
    git -c safe.directory='*' checkout -f -B "$br" "origin/$br"
    git -c safe.directory='*' reset --hard "origin/$br"
    echo "✓ Code synced to latest origin/$br ($(git -c safe.directory='*' rev-parse --short HEAD))."
  else
    echo "-> No .git repo found; downloading clean ZIP from GitHub ($br)..."
    python3 - "$APP_DIR" "$br" <<'PYEOF'
import io, shutil, sys, urllib.request, zipfile
from pathlib import Path

app_dir = Path(sys.argv[1]).resolve()
branch = sys.argv[2]
url = f"https://codeload.github.com/dylabp/Finance_Manager/zip/refs/heads/{branch}"
req = urllib.request.Request(url, headers={"User-Agent": "LifeLedger-Repair/6.19"})
with urllib.request.urlopen(req, timeout=60) as resp:
    raw = resp.read()

zf = zipfile.ZipFile(io.BytesIO(raw))
names = [n for n in zf.namelist() if not n.endswith("/")]
top_prefix = ""
if names and "/" in names[0]:
    cand = names[0].split("/", 1)[0] + "/"
    if all(n.startswith(cand) for n in names):
        top_prefix = cand

count = 0
for info in zf.infolist():
    if info.is_dir():
        continue
    rel = info.filename[len(top_prefix):] if top_prefix and info.filename.startswith(top_prefix) else info.filename
    rel_path = Path(rel)
    if not rel or rel_path.is_absolute() or ".." in rel_path.parts:
        continue
    # NEVER overwrite personal data/ or .env
    if rel_path.parts[0] in ("data", ".git", "__pycache__") or rel_path.name == ".env":
        continue
    dest = (app_dir / rel_path).resolve()
    if not str(dest).startswith(str(app_dir) + "/") or dest == app_dir:
        continue
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zf.open(info) as src, open(dest, "wb") as out:
        shutil.copyfileobj(src, out)
    # Restore executable bit on scripts
    mode = (info.external_attr >> 16) & 0o777
    if mode & 0o111:
        dest.chmod(mode)
    count += 1

print(f"✓ Restored {count} code files from GitHub ({branch}). data/ untouched.")
PYEOF
  fi

  # 4. Smoke-test backend import so we know the app can launch
  echo "-> Verifying LifeLedger startup import..."
  if python3 -c "import backend.server; print('✓ Startup check PASSED! LifeLedger is ready to launch.')"; then
    echo "✓ Repair complete! Launch with: ./run.sh"
  else
    echo "ERROR: Startup check still reported an error above." >&2
    exit 1
  fi
}

# Interactive prompt only if user didn't pass --repair and stdin is a terminal
if [ "$REPAIR_MODE" -eq 0 ] && [ -t 0 ]; then
  echo ""
  # Quick silent health check so we proactively offer repair if broken
  if ! python3 -c "import backend.server" >/dev/null 2>&1; then
    echo "⚠ Detected a startup error in this LifeLedger copy!"
    read -r -p "Run automatic Repair from GitHub ($BRANCH) now? Your data/ stays safe. [Y/n]: " ans
    case "${ans:-Y}" in
      [Yy]*) REPAIR_MODE=1 ;;
    esac
  else
    read -r -p "LifeLedger looks healthy. Repair / force-update code from GitHub ($BRANCH) anyway? [y/N]: " ans
    case "${ans:-N}" in
      [Yy]*) REPAIR_MODE=1 ;;
    esac
  fi
fi

if [ "$REPAIR_MODE" -eq 1 ]; then
  run_repair "$BRANCH"
else
  echo ""
  echo "Setup complete! Launch LifeLedger with: ./run.sh"
  echo "(If LifeLedger ever fails to launch, run: scripts/install-app.sh --repair)"
fi
