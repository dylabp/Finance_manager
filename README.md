# LifeLedger

> **Disclaimer:** This is a personal project made for fun and personal use for myself and friends. Artificial intelligence was used during the development process.

**Current Version:** `Beta 2.0.C` (`2.0.C-beta`, Database Schema `v17`, `Beta` branch)

A modern, local-first **Personal Life Hub** covering finance, work, taxes, school, vehicles, upkeep, notes, encrypted **Safe & Vault + Password Manager**, disc golf, wellness, offline Strava-style running log, and an interactive calendar — built for **Linux** and **Windows** with **zero external dependencies** (Python stdlib + SQLite + HTML/CSS/Canvas + zero-npm system Electron wrapper).

All of your personal data stays **100% private on your computer** inside `data/pulse_finance.db`.

---

## Step-by-Step Installation & Desktop Shortcut

### Option 1: Linux (CachyOS / Arch / Ubuntu / Fedora / any distro)

1. **Make sure Python 3 is installed** (most Linux distros already have it):
   ```bash
   python3 --version
   ```
   If not installed:
   - **CachyOS / Arch:** `sudo pacman -S python`
   - **Ubuntu / Debian:** `sudo apt install python3`
   - **Fedora:** `sudo dnf install python3`
2. **Put the `pulse-finance` folder where you want it to live** (for example `~/Apps/pulse-finance` or `~/Finances/pulse-finance`).
   - If you downloaded a `.zip`, right-click → **Extract Here**.
3. **Open a terminal inside that folder** and make sure the scripts are executable (only needed once):
   ```bash
   chmod +x run.sh install-shortcut.sh lifeledger.desktop
   ```
4. **Launch the app:**
   ```bash
   ./run.sh
   ```
   - On **CachyOS / Arch** with system Electron installed (e.g. `/usr/lib/electron44/electron`), it opens as a standalone desktop window with no browser tabs or URL bar and stops automatically when you close it.
   - Without Electron, it automatically opens in a tabless **Chrome / Chromium / Brave / Edge** app window (or your default browser).
5. **Add a Desktop & Application Menu Shortcut (Pick the Easiest Way):**
   - **One-click file (before first launch):** Run **`Create Shortcut (Linux KDE Plasma).sh`** (or `./install-shortcut.sh`).
   - **From inside the app:** Open **Settings & Rules → Advanced & Server** and click **`📌 Create Desktop Shortcut`**.
   - On **KDE Plasma**, if prompted the first time you double-click the desktop icon, choose **Trust and Launch**.
   - If anything fails to start, check `data/pulse-finance.log` for details.

### Option 2: Windows 10 / 11

1. **Install Python 3** (free, takes ~1 minute):
   - Go to [python.org/downloads](https://www.python.org/downloads/) and download **Python 3.12** (or newer).
   - **Important:** On the first installer screen, check the box at the bottom that says **"Add python.exe to PATH"**, then click **Install Now**.
   - *(Alternatively, open PowerShell/Terminal and run: `winget install Python.Python.3.12`)*
2. **Unzip the `pulse-finance` folder** somewhere permanent (for example `C:\Users\YourName\Apps\pulse-finance` or `Documents\pulse-finance`).
   - Right-click `lifeledger-portable.zip` → **Extract All…** → choose your folder.
3. **Launch the app:**
   - Open the extracted `pulse-finance` folder and double-click **`run.bat`**.
   - It automatically launches in a standalone **Edge / Chrome / Brave** window (no tabs or address bar!).
   - *(Keep the small terminal window minimized while using the app; closing it stops the local server.)*
4. **Add a Desktop Shortcut (Pick the Easiest Way):**
   - **One-click file (before first launch):** Double-click **`Create Shortcut (Windows).bat`** inside the `pulse-finance` folder — it automatically creates a Desktop shortcut with a minimized helper console.
   - **From inside the app:** Open **Settings & Rules → Advanced & Server** and click **`📌 Create Desktop Shortcut`**.
   - *(Manual fallback: right-click `run.bat` → Show more options → Send to → Desktop (create shortcut).)*

### Optional Launch Flags
- `python3 app.py --port 9000` — run on a custom port (default: `8742`)
- `python3 app.py --browser` — open in a normal browser tab instead of standalone window
- `python3 app.py --no-browser` — start the server without opening a window
- `PULSE_ELECTRON=/path/to/electron ./run.sh` — point to a specific Electron binary

---

## Sample Data & Blank Database Auto-Rebuild

- Optional demo data lives in its own **`sample_data/`** folder (`sample_data/seed.py`) with **~13 months** of realistic sample history so every chart works immediately on first launch.
- To permanently delete the sample data folder after install: go to **Settings → Advanced & Server → Permanently Delete Sample Data** (type `DELETE_SAMPLE_DATA`).
- **Even if you completely delete the `data/` folder** (or don't include it in Git), the app automatically rebuilds `data/pulse_finance.db` as a clean **blank template** with all 46 tables, default settings, categories, and auto-categorization rules on next launch.
- A root `.gitignore` already excludes `data/`, `*.db`, `*.log`, caches, and generated `.zip` bundles.

---

## Optional: Direct Garmin Connect Sync (Windows / Linux)

Pull runs (with GPS routes, HR, cadence & splits) plus daily steps/sleep straight from Garmin Connect once per day or on demand:
- **Windows:** Double-click **`setup-garmin.bat`**
- **Linux / macOS:** Run **`./setup-garmin.sh`** (or `python3 -m pip install --upgrade garminconnect`)
- Restart the app and open **Settings → Integrations** to sign in once (supports MFA). Only an OAuth session token is saved locally in `data/garmin_tokens/` — your password is never stored in SQLite, backups, or shared ZIPs.

---

## Backing Up, Updating & Sharing

### Cloud Backup & Restore (`.json`)
Click **Export Backup (.json)** in **Settings → Rules & Backups** to save your entire database (including encrypted Safe & Vault / Password Manager ciphertext) as a single portable `.json` file for Google Drive, Dropbox, OneDrive, or moving between Linux and Windows. Use **Restore Backup (.json)** anytime.

### Updating Without Losing Your Data
- **Option A — In-App Drop-In ZIP Updater (easiest):**
  1. Export a quick `.json` backup just in case.
  2. Go to **Settings & Rules → Advanced & Server**.
  3. Drop the new `lifeledger-portable.zip` into the **Safe Drop-In ZIP Updater** box (automatically skips `data/`, `*.db`, and `*.log`).
  4. Click **Yes** to restart the server.
- **Option B — Manual Update:**
  1. Stop the app.
  2. Unzip the new `lifeledger-portable.zip`.
  3. Copy everything **except** `data/` over your existing folder.
  4. Relaunch `./run.sh` or `run.bat` (existing databases migrate safely on startup).

### Sharing With a Friend (Without Your Data)
```bash
python3 package_clean.py
```
Creates `lifeledger-portable.zip` containing the full Linux + Windows app (and optional `sample_data/`) with **none** of your personal `data/` directory.

---

## Features Overview

- **Hub & Navigation:** **Complete Overview** master hub, **My Day at a Glance**, **Daily Check-In**, **Basic / Advanced / Data Analyst** modes across modules, and **Settings → Sections** to hide any module you don't use.
- **Calendar:** **Month Grid**, **Week** (7-day all-day + hourly grid), **Day** (hourly timeline), **Upcoming 30 Days**, and **Feeds & Sync** (iCloud / Google / Outlook / Canvas `.ics` feeds). Includes toggleable read-only **Cash Flow & Projected Balance** overlay, quick filter presets (`All`, `Money`, `Fitness & Hobbies`, `School & Life`), `Hide (0)` pill cleanup, and a **Monthly Rollup Strip**.
- **Finance & Wealth:** Accounts & Debts (checking, savings, credit cards, Pay in 4s, student/car/personal loans with **Pay** buttons), **Transactions** with smart CSV importer (auto-header detection for BHFCU/credit unions, merchant name cleaner, duplicate preview), **Subscriptions & Bills**, **Credit Monitoring**, **IRAs & Stocks** (daily price snapshots + manual log), **Goals**, and **Metrics & Trends**.
- **Income & Taxes:** **Walmart Spark** weekly log (IRS split mileage deduction), **Jobs & Paystubs** (multiple W-2 jobs), **Work Schedule** (repeating shifts + pay preview), and **2026 In-Depth Taxes** (W-2 + Schedule C + SE tax + QBI + brackets).
- **School:** **School & Semesters** (itemized costs, scholarships, GPA, sync to student loans) and **Assignments** (priority sorting, group by class, checkboxes).
- **Life & Assets:** **Vehicles** (multi-car garage, odometer, repeating maintenance, AutoZone-style records), **Schedule & Upkeep** (long-term chores/renewals + appointments), and **Notes** (folders, tags, linked accounts).
- **Safe & Vault + Passwords (Zero-Knowledge Encrypted):**
  - Client-side **Web Crypto API (`AES-256-GCM` + `PBKDF2-SHA256`, 210,000 iterations)** — passphrase/PIN never leaves RAM or gets saved to SQLite.
  - **Safe & Vault:** Warranties & receipts (expiry countdowns), encrypted PDF/image attachments (up to 15 MB, inline preview & download), IDs & policies, secure notes, recovery codes, and dedicated **Vault Settings**.
  - **Passwords:** Shared lock, **client-side import** (Bitwarden, 1Password, Apple/iCloud, Chrome/Edge/Brave, Firefox, LastPass, KeePassXC, Dashlane, Proton Pass, generic CSV), **missing-field flagging** (Name, Username/Email, Password, Website/App), weak/reused audit, 2FA badges, 30s clipboard auto-clear, and cryptographic password/passphrase generator.
  - Honest bottom security banners warn clearly if using a short numeric PIN or if Web Crypto is unavailable.
- **Hobbies & Health:** **Disc Golf** (hole-by-hole scoring, custom pars, UDisc CSV import, disc bag + stability override, personal bests), **Wellness** (workouts & daily logs), and **Running Log** (offline Strava-style GPX/TCX/Garmin import, stacked full-width GPS & elevation maps, adjustable weekly mileage range, personal bests + overrides, shoe wear bars).

---

## Simplified Changelog

For the complete release-by-release history, open the **Changelog** tab in the sidebar.

- **Beta 2.0.C** — Added **Work Time Off overrides** (`Pending`/`Approved`/`Declined`/`Cancelled`, overrides repeating shifts & adds PTO pay), **Custom Icon Picker & `Settings → Icons` uploader** (100+ built-in + custom `PNG`/`SVG`/`WebP`/`JPG` in `data/custom_icons/`), **Rollback Warning Popup** (only flags pre-2.0 & 2.0 `main`), fixed **Settings text box focus** on mouse release, made **`Simple` mode** dramatically calmer than `Basic`, and deepened **`Analyst` mode** telemetry across modules.
- **Beta 2.0.B** — Added 4th global depth mode (**Simple** — large readable text, 44px+ buttons, calm plain-English hints, optional hidden charts), plus **`Settings → Customize UI`** to individually disable depth modes (`Simple`/`Basic`/`Advanced`/`Analyst`), show/hide every topbar button & sidebar label, adjust Font Scale (`90%–130%`), High-Contrast Focus, Reduce Motion, and switch between 4 clutter presets (**Ultra Clean**, **Balanced**, **Power User**, **Accessible / Simple**).
- **Beta 2.0.A** — Started the 2.0 UI overhaul on `Beta`: added **`Settings → Themes`** (Obsidian Dark, Clean Light, **Robinhood**, **Apple Frosted Light & Dark**, **Windows Vista Aero**, Midnight Slate, Nord Calm + **Advanced Custom Theme Builder** with live hex color wheels, button shapes, radius, blur, fonts, border style & density) and **`Settings → Layouts`** (**Classic Sidebar**, **Simplified / Kid Mode** giant app icon grid, **Top Navigation Bar**, **Floating Bottom Dock**, **Compact Icon Rail**, and **Zen Focus Mode**).
- **v1.23.0 (Release)** — Merged all `1.23` beta features to stable **`main`**: **Reminders Hub** (with section headers & 10 hub feeds), **Tax Center** & Tax Season indicator, **Lockdown Ledger** (full-app AES-256-GCM encryption), **Desktop Notifications & Background Autostart** (KDE Plasma / Windows), **Dedicated Updates & Backups Tabs** (GitHub sync + Rollback Caution warnings), **Daily Check-In shift time & blink override**, **Stride/Spark CSV Importer**, upgraded **Start Fresh**, **Changelog Release/Beta filter**, and **Settings → Developer Mode** testing tab.
- **Beta 1.23.F** — Added **Desktop Push Notifications** (`Settings → Notifications` using native Linux/Windows/macOS tools with quiet hours, interval, per-category toggles & test/check buttons), **Background Mode & Autostart** (`--no-browser` + toggleable KDE Plasma / Windows login autostart), **Reminders section headers** (`Overdue`, `Today`, `Tomorrow`, `Next 7 Days`, `Later`, `No Due Date`), **Rollback Caution warnings** for pre-2.0 Beta / early 2.0 `main` commits, and fixed Reminders `title` + `__pycache__` rollback errors.
- **Beta 1.23.E** — Added **Lockdown Ledger** (`Settings → Lockdown Ledger` to AES-256-GCM encrypt & scrub ALL personal data or customized sections from SQLite while locked) and **Tax Center** (one-stop filing hub inside the new collapsible **Taxes** dropdown with flashing **` - Tax Season!`** indicator during Jan 1 – Apr 15, disableable in Settings).
- **Beta 1.23.D** — Added dedicated **`Settings → Updates`** tab (GitHub sync with `github.com/dylabp/Finance_Manager`, `main` / unstable `Beta` branch switching, commit rollback, plus the **Legacy Drop-In ZIP Updater**) and dedicated **`Settings → Backups`** tab (manual export/restore, configurable auto-backups, local backup manager & automatic pre-update safety backups).
- **Beta 1.23.C** — Added optional unintrusive **Actual Shift Time Worked** in **Daily Check-In** (falls back to scheduled shift data when blank), **orange blinking Daily Check-In sidebar button** until completed or overridden for the day, and added the personal-project / AI-assisted disclaimer at the top of `README.md`.
- **Beta 1.23.B** — Added **[BETA]** full-featured **Reminders** tab (Apple Reminders / Todoist-style with Basic/Advanced/Analyst modes, smart & custom lists, subtasks, recurring auto-spawn, quick-add parser, and 10 individual toggleable hub source feeds) and **[BETA]** **Stride Mileage Tracker / Spark CSV Importer** (auto-groups drives by Mon–Sun week with Add/Replace/Skip merge modes).
- **v1.23.A** — Added annual Dec 31 **Spark Odometer Photo** reminder (Spark page + Calendar + My Day), upgraded **Start Fresh** modal to ask to permanently delete `sample_data/` and prompt to import existing data, and ensured full server restarts never switch back to sample data.
- **v1.22.5** — Renamed the app everywhere to **LifeLedger** across UI, Electron wrapper, shortcuts, launchers, backups, and docs.
- **v1.22.4** — Added one-click **`📌 Create Desktop Shortcut`** button in `Settings → Advanced & Server`, plus standalone **`Create Shortcut (Linux KDE Plasma).sh`** and **`Create Shortcut (Windows).bat`** files for creating shortcuts before first launch.
- **v1.22.3** — Revamped `README.md` with beginner-friendly Linux & Windows step-by-step install + desktop shortcut guides, detailed feature overview, and simplified changelog.
- **v1.22.2** — Moved sample data into standalone `sample_data/` folder, expanded sample data to ~13 months of history, added **Permanently Delete Sample Data** in Advanced Settings, added `.gitignore`, and enabled clean blank DB rebuild when `data/` is deleted.
- **v1.22.1** — Added zero-knowledge **Password Manager Importer** (Bitwarden, 1Password, Apple, Chrome, Firefox, LastPass, KeePass, Dashlane, Proton Pass), missing-field flagging & filter pill, inline & Settings **Safe & Vault Settings**, and fixed `esc`/`prompt()` modal errors.
- **v1.22.0** — Added zero-knowledge encrypted **Safe & Vault** (warranties, PDFs/images, IDs, secure notes, recovery codes) and **Passwords** manager using Web Crypto (`AES-256-GCM` + `PBKDF2-SHA256`).
- **v1.21.0** — Upgraded **Calendar** with Week & Hourly Day views, read-only Cash Flow & Balance overlay, filter presets, `Hide (0)` cleanup, and Monthly Rollup Strip.
- **v1.20.0** — Upgraded finance CSV importer with auto-header detection (BHFCU), smart merchant name cleaner, duplicate preview, and Basic/Advanced tools.
- **v1.19.0** — Consolidated all importers into `Settings → Imports`, added iCloud/Google/Outlook/Canvas `.ics` calendar sync, and promoted Calendar to the Hub sidebar.
- **v1.18.0** — Added Disc Golf stability overrides, offline UDisc CSV importer, Running & Disc Golf Personal Bests pages with manual overrides, and shoe wear bars.
- **v1.17.0** — Added universal zoom/pan charts, stacked full-width GPS & Elevation maps, and Strava/Garmin-style Basic/Advanced activity detail modals.
- **v1.16.0** — Added unit-aware charts, `Bar | Line | Area` styles, custom Categories & Rules manager, hole-by-hole custom par Disc Golf scoring, and module Advanced/Analyst strips.
