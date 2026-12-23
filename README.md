# LifeLedger

> **Disclaimer:** This is a personal project made for fun and personal use for myself and friends. Artificial intelligence was used during the development process.

**Current Version:** `v3.20.0` (Database Schema `v25`, `69` SQLite tables — paired with `Life_Ledger_Server v1.7.4`)

A modern, local-first **Personal Life Hub** uniting personal finance, **Shopping List**, **Routines**, **Mail Client**, work schedules & PTO, taxes, school, vehicles, reminders, notes, encrypted **Safe & Vault + Password Manager**, disc golf, wellness, offline Strava-style running log, interactive calendar, and an optional zero-knowledge **iPhone / Mobile PWA** (`/m/`) — completely customizable with **Themes**, **Layouts**, **4 Depth Modes**, and a **Custom Icon Library**.

Built for **Linux** and **Windows** with **zero external dependencies** (Python stdlib + SQLite + vanilla HTML/CSS/Canvas + zero-npm system Electron wrapper). By default, personal data stays on the computer running the app inside `data/pulse_finance.db`; optional self-hosting lets your devices use that same database remotely.

---

## Download & Step-by-Step Installation

> **Where to download:** Grab the latest installer or portable bundle from **[Releases](https://github.com/dylabp/Finance_Manager/releases)** on GitHub:
> - **Linux (CachyOS / Arch):** `LifeLedger-CachyOS-Arch-x86_64.pkg.tar.zst` (`sudo pacman -U ...`) or `LifeLedger-CachyOS-Arch-x86_64.AppImage`
> - **Linux (Ubuntu / Debian):** `LifeLedger-Ubuntu-amd64.deb` (`sudo apt install ./...`) or `LifeLedger-Ubuntu-x86_64.AppImage` *(universal Ubuntu 22.04+ glibc AppImage)*
> - **Windows 10 / 11 (easiest):** `LifeLedger-Setup.exe` *(per-user installer with bundled Electron runtime, real `.ico` taskbar icon & proper pinning — keeps `data/` safe!)*
> - **Portable / Any OS:** `lifeledger-portable.zip` *(extract & run, works anywhere with Python 3)*

### Option 1: Linux (CachyOS / Arch / Ubuntu / Fedora / any distro)

- **AppImage (easiest):** Download **`LifeLedger-x86_64.AppImage`**, mark it executable (`chmod +x LifeLedger-x86_64.AppImage` or right-click → Properties → *Is Executable*), and double-click it. Data stays safe outside the AppImage in `~/.local/share/lifeledger/data`. *(Make sure `python3` is installed.)*
- **Portable ZIP:** Follow the steps below:

1. **Make sure Python 3 is installed** (most Linux distros already have it):
   ```bash
   python3 --version
   ```
   If not installed:
   - **CachyOS / Arch:** `sudo pacman -S python`
   - **Ubuntu / Debian:** `sudo apt install python3`
   - **Fedora:** `sudo dnf install python3`
2. **Download `lifeledger-portable.zip`** from the GitHub **Releases** section and extract it somewhere permanent (e.g. `~/Apps/pulse-finance` or `~/Finances/pulse-finance`).
3. **Open a terminal inside the extracted folder** and mark the launchers executable (only needed once):
   ```bash
   chmod +x run.sh install-shortcut.sh lifeledger.desktop
   ```
4. **Launch the app:**
   ```bash
   ./run.sh
   ```
   - With system Electron installed (e.g. `/usr/lib/electron44/electron` on CachyOS), it opens as a standalone desktop window with no browser tabs or URL bar and exits cleanly when you close it.
   - Without Electron, it opens in a tabless **Chrome / Chromium / Brave / Edge** app window (or your default browser).
5. **Create a Desktop & App Menu Shortcut (pick either):**
   - **Before first launch:** Run **`Create Shortcut (Linux KDE Plasma).sh`** (or `./install-shortcut.sh`).
   - **From inside the app:** Open **Settings → System → Advanced & Server** and click **`📌 Create Desktop Shortcut`**.
   - On **KDE Plasma**, choose **Trust and Launch** the first time you double-click the desktop icon.

### Option 2: Windows 10 / 11

- **Setup Installer (easiest):** Download and run **`LifeLedger-Setup.exe`** from GitHub Releases — installs per-user (no admin needed), creates Desktop & Start Menu shortcuts, adds a proper uninstaller, and preserves your `data/` folder on upgrades/uninstalls. *(Still install Python 3.12+ with "Add python.exe to PATH" checked.)*
- **Portable ZIP:** Follow the steps below:

1. **Install Python 3** (free, ~1 minute):
   - Download **Python 3.12+** from [python.org/downloads](https://www.python.org/downloads/).
   - **Important:** Check **"Add python.exe to PATH"** on the first installer screen, then click **Install Now**.
   - *(Or run `winget install Python.Python.3.12` in PowerShell.)*
2. **Download `lifeledger-portable.zip`** from the GitHub **Releases** section, right-click → **Extract All…**, and place the extracted `pulse-finance` folder somewhere permanent (e.g. `C:\Users\YourName\Apps\pulse-finance`).
3. **Launch the app:**
   - Double-click **`run.bat`** — it launches inside a standalone **Edge / Chrome / Brave** window with no tabs or address bar.
   - *(Keep the small console window minimized; closing it stops the local server.)*
4. **Create a Desktop Shortcut (pick either):**
   - **Before first launch:** Double-click **`Create Shortcut (Windows).bat`**.
   - **From inside the app:** Open **Settings → System → Advanced & Server** and click **`📌 Create Desktop Shortcut`**.

### Optional Launch Flags & Background Mode
- `python3 app.py --port 9000` — run on a custom port (default: `8742`)
- `python3 app.py --browser` — open in a normal browser tab instead of standalone window
- `python3 app.py --no-browser` — run silently in the background (for desktop notifications & auto-backups)
- `PULSE_ELECTRON=/path/to/electron ./run.sh` — point to a specific Electron binary

You can also toggle silent **Background Autostart on Login** for **Linux KDE Plasma / CachyOS** (`~/.config/autostart/lifeledger-background.desktop`) and **Windows** (`Startup/LifeLedger Background.vbs` via `pythonw`) inside **Settings → Finance & Tools → Notifications**.

---

## iPhone & Private Remote Access

LifeLedger's responsive web interface can be added to an iPhone home screen from Safari. For access on multiple devices, run one LifeLedger server and make that server's URL available over HTTPS: every device then uses the same SQLite database, so there is no separate device-to-device sync or merge process. The home server must be powered on and connected for remote use. The app shell can be cached, but personal data and API responses are never cached for offline use.

For a home-server setup, the recommended approach is a **Cloudflare Tunnel with Cloudflare Access**:

1. Keep LifeLedger listening on `127.0.0.1:8742` (the default), configure the Tunnel origin as `http://127.0.0.1:8742`, and set `LIFELEDGER_DATA_DIR` to a persistent data directory outside the app install/update directory. Do not port-forward the app or expose its port directly on your router.
2. Create a Cloudflare Access self-hosted application for the hostname and require your identity (for example, your email). Test that a private/incognito browser is denied before signing in. **A Tunnel hides your origin IP, but does not itself require a user to sign in; Access is the login gate.**
3. Open the protected HTTPS URL in iPhone Safari, use **Share → Add to Home Screen**, and sign in through Access. HTTPS is required for the browser cryptography used by Safe & Vault and Passwords.
4. Keep automated and off-device backups enabled. Cloudflare Access protects entry to the app, but it does not encrypt the SQLite database on the server. Safe & Vault and Password Manager entries are client-side encrypted; other database data is not end-to-end encrypted by default. Protect the server and backup destination accordingly.

This is a single-user/shared-database setup, not multi-user access control. Do not expose the app publicly until the Access policy is verified. For a managed host instead, choose one that provides persistent disk storage; ephemeral container filesystems can lose the SQLite database on redeploy.

### Optional Self-Hosted E2EE Sync Server (`Life_Ledger_Server`)

Want multi-user, zero-knowledge end-to-end encrypted sync on your own home server (no shared password, admin-approved accounts, opaque `AES-256-GCM` ciphertext only)?

- **Standalone Server Repo (`v1.0`):** **[https://github.com/dylabp/Life_Ledger_Server](https://github.com/dylabp/Life_Ledger_Server)**
- Anyone can self-host their own private instance (pure Python stdlib + SQLite, Docker, `systemd`, built-in Web Console, bundled mobile PWA at `/m/`, metadata-only **Database** inspector tab, up to **100 GB** per-user quotas, hardened Git + Cloud ZIP updater, and step-by-step **Cloudflare Tunnel** guide).
- Sync is **100% optional** — LifeLedger stays fully local-first with no account or server required unless you opt in.
- Included in **`v3.0.0`** on **`main`**! The mobile PWA source (`mobile/`) is bundled cleanly into `Life_Ledger_Server/pwa/` with `package_pwa.py` (all 6 phases complete: All Data Hub + 60 synced categories, Shopping List, Themes/Colors/Radius/Density/UI toggles, Developer Mode, Face ID / Touch ID lock, Safe & Vault / Passwords lookup, CSV/GPX/TCX/JSON imports, offline cache, pending sync queue, and smart *No Internet vs. Server Down* heartbeat).

## Updating, Backups & Sharing

### Built-In GitHub Updater (`Settings → System → Updates`)
- Check for updates, switch between stable **`main`** and unstable **`Beta`**, or backtrack to any commit with automatic pre-update safety backups.
- **Installed from a ZIP archive?** Click **1-Click Connect to GitHub** (auto-protects `data/` and unlocks full branch switching + commit rollback) or use **Direct Cloud Update** (works even without Git installed).
- **Rollback caution:** Rolling back to any **pre-1.23 commit on `main` (or `Beta`)** may leave the built-in updater unstable and require downloading **`lifeledger-portable.zip`** from GitHub Releases or performing a clean reinstall to recover. Your **`data/`** folder and backups always stay safe.

### Drop-In ZIP & Manual Updates
1. Download the newest `lifeledger-portable.zip` from GitHub **Releases**.
2. Drop it into **Legacy Drop-In ZIP Updater** inside **Settings → System → Updates** *(automatically skips `data/`, `*.db`, and `*.log`)* — **or** stop the app and copy everything except `data/` over your folder.

### Backups & Cloud Sync (`Settings → Security & Data → Backups`)
- Export a single portable **`.json`** backup (including encrypted Safe & Vault / Password Manager ciphertext) to Google Drive, Dropbox, OneDrive, or another computer.
- Configure **automatic scheduled backups** (every 6h–weekly, keep last N snapshots, custom folder).

### Sample Data & Blank Database Auto-Rebuild
- Optional demo data (~13 months of realistic history) lives in `sample_data/seed.py`.
- Permanently remove it anytime in **Settings → System → Advanced & Server → Permanently Delete Sample Data**.
- Even if `data/` is completely deleted, LifeLedger automatically rebuilds `data/pulse_finance.db` as a clean **blank template** (49 tables, default settings, categories & rules) on next launch.

---

## What's New in LifeLedger v2.0

- **9 Themes + Custom Hex Theme Builder (`Settings → Appearance → Themes`):**
  - **Robinhood** (OLED black + electric green), **Apple Frosted Light & Dark** (translucent blurred glass over pastel/aurora mesh), **Windows Vista Aero** (classic 2007 Frutiger Aero glass, glossy blue orb buttons & Segoe UI), **Obsidian Dark**, **Clean Light**, **Midnight Slate**, **Nord Calm**, and **Custom Palette**.
  - Advanced Theme Builder with live **hex color wheels** (`Background`, `Surface`, `Text`, `Accent`, `Danger`, `Border`), **Button Shape** (`Pill`, `Squircle`, `Rounded`, `Soft`, `Sharp`), **Card Corner Radius**, **Glass Blur**, **Font Family**, **Border Style**, and **Spacing Density**.
- **6 Complete Layouts (`Settings → Appearance → Layouts`):**
  - **Classic Sidebar**, **Simplified / Kid Mode** (giant iPhone-style app icon grid with 1-tap `← Home Apps`), **Top Navigation Bar**, **Floating Bottom Dock**, **Compact Icon Rail**, and **Zen Focus Mode**.
- **4 Global Depth Modes + Clutter Control (`Settings → Appearance → Customize UI`):**
  - **`Simple`** (ultra-calm, large text, `48px+` buttons, plain-English hints, optional hidden charts), **`Basic`**, **`Advanced`**, and **`Analyst`** (deep telemetry across every module).
  - Individually disable depth modes, show/hide every topbar button & sidebar label, adjust **Font Scale (`90%–130%`)**, **High-Contrast Focus**, **Reduce Motion**, or apply 1-click presets (`Accessible / Simple`, `Ultra Clean`, `Balanced`, `Power User`).
- **Grouped Settings Menu with Search:** Clean macOS/VS Code-style sidebar organized into **Appearance**, **Workspace**, **Finance & Tools**, **Security & Data**, and **System**.
- **Custom Icon Library & Picker (`Settings → Appearance → Icons`):** 112 built-in icons across 7 categories plus custom uploads (`PNG`/`SVG`/`WebP`/`JPG`, ideal `128×128` to `256×256` transparent, max `512 KB`) assignable to Accounts, Transactions, Classes, Assignments, Goals, Subscriptions, Vehicles, and Reminders.
- **Work Time Off Overrides:** Request `PTO`, `Vacation`, `Sick`, `Personal`, `Unpaid`, or `Holiday` time off with `Approved` / `Pending` / `Declined` / `Cancelled` statuses — approved time off automatically overrides repeating shifts and syncs to Calendar.
- **Expanded Developer Mode (`Settings → System → Developer Mode`):** Entry warning popup before opening, **Live 49-table SQLite DB Inspector**, **Read-Only SQL Query Runner** (presets + timings), **Important Files & Sizes Inspector**, Live Self-Check (`11/11`), Settings JSON viewer, notification tester, autostart toggle, and server log viewer.

---

## Core Hub Modules

- **Hub:** Life Hub Overview, **My Day at a Glance**, **Daily Check-In** (actual shift time + orange blinking reminder), **Planner** (Day Timeline, 7-Day Weekly Board, 14-Day Agenda, Top 3 Priorities & Inbox), **Calendar** (Month / Week / Hourly Day / 30-Day / iCloud & Google `.ics` sync + read-only Cash Flow overlay), and **Reminders** (smart/custom lists, section headers, subtasks, recurrence & 10 toggleable hub feeds).
- **Finance & Wealth:** Accounts & Debts (with **Pay** and dedicated **⇄ Internal Transfer** buttons), Transactions (smart BHFCU/credit-union CSV importer & merchant cleaner), Subscriptions & Bills, Credit Monitoring, IRAs & Stocks (daily prices), Goals, and Metrics & Trends.
- **Income & Taxes:** Walmart Spark (IRS mileage deduction, Dec 31 odometer photo reminder & Stride CSV importer), Jobs & Paystubs, Work Schedule & **Time Off Overrides**, collapsible **Taxes** dropdown with **Tax Center** & **Tax Estimator**.
- **School & Life:** School & Semesters (linked to student loans), Assignments, Vehicles (multi-car garage & AutoZone-style logs), Schedule & Upkeep, and Notes.
- **Zero-Knowledge Security:** Client-side `AES-256-GCM` + `PBKDF2-SHA256` (210k iterations) **Safe & Vault**, **Password Manager** (importer + missing-field audit), and **Lockdown Ledger** (full-app or selective SQLite encryption & scrub).
- **Hobbies & Health:** Disc Golf (hole-by-hole custom par, UDisc import, bag + stability override, PBs), **Medications** (Apple Health-style daily/weekly/PRN/one-time doses, supply refills & adherence analytics), Wellness, and Running Log (offline Strava-style GPX/TCX/Garmin sync, full-width zoomable maps, PBs & shoe wear).

---

## Simplified Changelog

Open the **Changelog** tab in the app to filter between **All**, **Releases**, and **Betas**.

- **v3.20.0 (Release — `main`)** — **Custom Check-In Schedules** (`Morning` / `Midday` / `Evening` / `Split` / `Custom`, customizable fields), **Smart Sleep Labels** (`Sleep — last night`), and **Mobile / iOS Notifications** (in-app/SW alerts + 1-tap **iPhone Alarms `.ics`** export for Lock Screen & Apple Watch).
- **v3.19.0 (Release — `main`)** — **Mobile Navigation Rescue** (sticky top-left `‹ Back` on every off-bar view, sticky `×` close button + `Escape` on every sheet, safe Transaction Edit/Delete sheet), **`getPref` crash fix** in Dev Mode, **complete Focus Presets** (`Everyday (No Workouts)`, `Essentials (No Vault Lock)`, `Running & Disc Golf`, plus all classics/hybrids), cleaner `Import Spark` Today card, and clean theme switching (clears stale custom color overrides).
- **v3.18.0 (Release — `main`)** — **Master Feature Switches** (revamped `Settings → General & Hub` — hide optional features completely while keeping data safe), **Household Owner Assignment** (including `Jobs`, customizable modules, live owner dropdowns in Job/Account/Transaction modals), **Linked Accounts** moved into `Household & Joint`, and **non-blocking version/schema mismatch warnings**.
- **v3.17.0 (Release — `main`)** — **Prominent Mobile Daily Check-In** on `Today`, configurable **Spark Reminder** in `My Day`/`Today` (auto-hidden when Spark is disabled), optional **Local Email Storage Cache** (Schema `v25` `mail_cache`, OFF by default), and full route/settings/table overlap audit.
- **v3.16.0 (Release — `main`)** — **Universal Household & Joint Accounts** (Schema `v24`, `backend/joint.py`: add members & tag items across 23 modules with automatic split calculations), **Experimental Linked Accounts** (`Life_Ledger_Server v1.7.0+`), and clean collapsible **Advanced** drawer at the bottom of Mobile `More`.
- **v3.15.0 (Release — `main`)** — **Remember Sign-In & Non-Extractable Key Handles + Lockdown Ledger Integration**: Added `static/device_key_store.js` storing opaque `extractable: false` CryptoKeys for Desktop E2EE Sync & **Lockdown Ledger** (auto-unlocks on restart when opted in; Forget Saved Key buttons in Settings); added `saved_people` & `disc_golf_courses` to Lockdown's `hobbies` scope; added **Keep me signed in (90 days)** right on the Mobile Sign-In screen and Lockdown Ledger status card inside `More → Settings → Account & Security`. Paired with `Life_Ledger_Server v1.6.6`.
- **v3.14.0 (Release — `main`)** — **Calm Daily-Focus Mobile App & Settings Strictly Inside Settings**: Removed all inline `Basic/Adv` toggles, `⚙` buttons, header mode pill, layout-switch prompts, and `"Layout updated"` toast spam outside Settings; refocused default mobile bottom bar on **Today, Shop, Tasks, Meds, More**; added **Financial Glimpse** (balances + bills due) & **Medications Today** to `Today`; and reorganized `More` to list everything else with **Settings** pinned cleanly at the bottom (all layouts & customization inside). Paired with `Life_Ledger_Server v1.6.5`.
- **v3.13.0 (Release — `main`)** — **Mobile Navigation Polish, Renamed Home Grid & True Tab Resets**: Renamed `Divisions` → `Home` (zero `desktop` copy on mobile); fixed tapping `Home` / `More` / any bottom tab to reset nested sub-views & scroll to top; added dynamic sub-page header titles and a `‹ Back` button on off-bar views (`Data`, `Analytics`, `Everything`); hid the floating `+` button on `More` / `Data` / `Analytics` / `Everything`; and tightened narrow-phone header & card wrapping. Paired with `Life_Ledger_Server v1.6.4`.
- **v3.12.0 (Release — `main`)** — **Clear Version Badges & Smarter Mobile Default Bottom Bars**: Made version clearly visible on Mobile (header subtitle, Sign-In/Unlock footers, More) and Desktop (brand badge, sidebar footer, Settings); removed raw `Data` from every default Mobile bottom bar (now **Home, Today, Shop, More**); replaced `Everything`/`Browse All Data` links on main screens with focused daily quick actions (`Check-In`, `+ Round`, `+ Run`, `Shop`). Paired with `Life_Ledger_Server v1.6.3`.
- **v3.11.0 (Release — `main`)** — **Hide/Disable Entire Tabs, 6 New Global Themes, Airy Layouts & Mobile Breathing Room**: Added **Show / Hide Entire Tabs** on Mobile (works in any mode; hides from bottom bar, Divisions & menus) plus `everything` in Desktop section toggles; added **6 new global themes** (`Everforest`, `Rosé Pine`, `Ayu Mirage`, `Ocean Breeze`, `Espresso`, `Cyberpunk Mint`) and **new layouts** (`Airy Spacious`, `Pill Nav`, `Editorial Feed` on Mobile; `Airy Spacious`, `Wide Editorial` on Desktop); and opened up default mobile spacing (`18px` card padding, `16px` card gaps, un-squished single-column preset cards on phones). Paired with `Life_Ledger_Server v1.6.2`.
- **v3.10.0 (Release — `main`)** — **Divisions Home as Main Starting Layout + Hybrid & Classic Branches**: Made **Divisions Home** the default starting layout on Mobile, added **Hybrid Mix** layouts (`Divisions + Hub Mix` & `Divisions + Sports Mix`), kept all **Classic / No-Divisions** layouts as alternatives, added a one-tap header `⊞ Divisions` button (hideable) plus `Switch to Dedicated Layout →` inside divisions, and grouped Desktop Simplified Home into matching Division sections. Paired with `Life_Ledger_Server v1.6.1`.
- **v3.9.0 (Release — `main`)** — **Clean Sub-Menu Mobile Settings, Customizable Bottom Bar & Server Admin Keep Signed In**: Rebuilt Mobile `More / Settings` into calm iOS-style sub-menus with a Basic/Advanced Settings Detail toggle; removed `Everything` from default bottom nav bars (now inside `More → Data, Reports & Everything`) and added a full **Customize Bottom Bar** editor; decluttered Mobile `Today` and tucked Desktop advanced settings tabs behind `Show Advanced Settings →` in Simple/Basic mode. Paired with `Life_Ledger_Server v1.6` (opt-in 90-day **Keep me signed in locally** on Admin Web Console).
- **v3.8.0 (Release — `main`)** — **Mobile Overhaul, Divisions Mode, Per-Preset Basic/Advanced, People & Course Presets & Everything Tab**: Independent Basic/Advanced settings & feature toggles per mobile preset; new **Divisions Home** launcher preset; **Schema v23** adding `saved_people` & `disc_golf_courses` presets plus `runs.teammates_json` across Desktop & Mobile; fully playable mobile Disc Golf (course presets, teammate chips, hole-by-hole `−/+` steppers, Bag editor, leaderboard, course breakdown), Running (buddy tags, Basic/Advanced form, Shoes editor, 8w bar chart, Riegel PRs), and Finance (debt ratio, top categories, search/filters, quick goal top-ups); and the new **Everything** full-data scrollable tab at the bottom of Desktop & Mobile nav.
- **v3.7.0 (Release — `main`)** — **Dev-Gated Anger Management & Hunter Tracker (Joke)**: Added fully fledged Anger Management & Cooldown Center (always disabled unless enabled in Developer Mode, linked into Wellness, Check-In, Notes & Reminders) and the pure-joke Hunter Tracker (strictly Dev Mode only) on both Desktop and Mobile PWA.
- **v3.6.0 (Release — `ALPHA`)** — **Storage & Sync Data Manager, Offline Desktop Mail Export & Fresh-Install Reset**: New `Settings → Storage & Sync Data` tab with full local disk/SQLite (`dbstat` + `VACUUM`)/browser/Sync Cloud management; read-only offline mail export (`.mbox` for Thunderbird/Apple Mail & `.zip` of `.eml` + `manifest.json`, single folder, selected messages, or full account); Developer Mode `Reset to Fresh Install` button that pulls `sample_data/seed.py` from the GitHub repo (with git/local fallback) and reloads sample data.
- **v3.5.0 (Release — `main`)** — **16+ Built-In Themes, 7 Mobile App Layouts & Full Custom Theme/Layout Editors** on both Desktop & Mobile: Catppuccin Mocha, Tokyo Night, Dracula, Gruvbox Warm, Solarized Dark, Forest Sage, Synthwave Sunset, Paper Sepia + save/load/delete unlimited named **Custom Themes** & **Custom Layouts** (grid columns, card gap/padding, nav shell, 10-color mobile editor). Paired with `Life_Ledger_Server v1.4`.
- **v3.4.1 (Patch — `main`)** — Expanded **Personal Hub & Maps Viewer** to support multiple quick links (pre-seeded with `hub.pizzahouse.games` & `map.pizzahouse.games` for Minecraft world maps, plus add/remove any custom URL) and opens all `*.pizzahouse.games` subdomains inside a sandboxed LifeLedger window.
- **v3.4.0 (Release — `main`)** — **Limitless Customization & Complete 4-Mode Coverage** across both Desktop & Mobile: page max width, sidebar width, card opacity/translucency, shadow styles, custom background gradient/image URL, live custom CSS overrides, 1-click Theme JSON Export/Import, Simple+/Minimal/Default/Max Data mobile presets, and full `Simple / Basic / Advanced / Analyst` views across every module. Paired with `Life_Ledger_Server v1.3.1` terminal mobile kill switch.
- **v3.3.0 (Release — `main`)** — **Protected Data ("Prevent Overwrites")** (Schema `v22`: lock individual records, dates like verified work shifts, or entire data types against edits/deletes/imports; auto-protects actual shift hours entered in Daily Check-In) and **Granular Mobile Biometric Lock** (protect the entire app OR only Safe & Vault, Money/Bills, Analytics, Exports, or Security actions with configurable timeout).
- **v3.2.0 (Release — `main`)** — Mobile **Analytics & Storage Dashboard** (`mobile/analytics.js`), live phone & server quota usage, phone-only **Safe & Vault** setup, and `+ Account` / `+ Goal` / `+ Sub` sheets.
- **v3.1.0 (Release — `main`)** — Standalone **phone-first setup** (`mobile/starter.js`), **Simple Checklist-Only Shopping List** (no prices), and custom **Personal Hub** viewer.
- **v3.0.0 (Release — `main`)** — Merged `ALPHA` → `main`! Complete **Mobile PWA** (Phases 1–6 bundled in `Life_Ledger_Server v1.0` at `/m/`), cross-platform **Shopping List** (Schema `v21`, 61 tables, smart parser, aisle grouping, Checkout → Expense, Send to Reminder/Notes), **Personal Hub Viewer** (`hub.pizzahouse.games` in Developer Mode), genuine Windows `electron/icon.ico` + bundled Electron runtime in `LifeLedger-Setup.exe` (fixes taskbar icon & Chrome pinning!), native **Ubuntu `.deb` + AppImage** and **CachyOS/Arch `.pkg.tar.zst` + AppImage** release packages, and fixed GitHub Actions release publishing.
- **v3.0.1-alpha (Alpha — `ALPHA` branch)** — Added **iPhone Mobile PWA Phase 1** (`mobile/` + `package_pwa.py`, bundled into `Life_Ledger_Server` `v0.4` at `/m/`): zero-knowledge `AES-256-GCM` offline IndexedDB cache, opt-in **Stay Signed In** via non-extractable `CryptoKey`, admin-approval gate, conflict resolution sheet, auto-sync on focus/reconnect, and live **Today / Money / Tasks / More** mobile tabs (with quick Reminder & Routine check-offs).
- **v2.6.5 (Release)** — Added Zero-Storage Live IMAP/SMTP **Mail Client** (5 layouts, 11 sorting options, `Settings → Mail`, inline `cid:` images & `<style>` HTML fidelity, auto-load remote images toggle, Hub tie-ins) and full optional **Routines** module (chores, workouts w/ sets×reps, starter templates, stopwatch timer, 30-day heatmap & Analyst bottlenecks).
- **v2.1.2 (Release)** — Added real **Linux AppImage (`LifeLedger-x86_64.AppImage`)** and **Windows NSIS Installer (`LifeLedger-Setup.exe`)** build scripts + automated **GitHub Actions release workflow** (`.github/workflows/build-release.yml`), `LIFELEDGER_DATA_DIR` persistent storage for AppImage, AppImage notice in `Settings → Updates`, and updated `Help & Guide` + `README.md`.
- **v2.1.1 (Release)** — Added a built-in **Help & Guide** page right below Settings with searchable, beginner-friendly setup instructions (Garmin, all importers, Linux/Windows install, taskbar pinning, backups, updates, security & shortcuts) and 1-click jump buttons.
- **v2.1.0 (Release)** — Added **Planner** module (Day Timeline, 7-Day Board, 14-Day Agenda linked to Calendar & Reminders), Apple Health-style **Medications** system (daily/PRN/one-time, refills & adherence analytics), **Sidebar Colors & Custom Labels** + collapsible headers + `Ctrl+B` slide-out toggle, dedicated **Internal Account Transfers** (`POST /api/transfers`), **5 Start-Fresh Presets**, **GitHub Sync Updater for ZIP installs** (1-click Connect + Direct Cloud Update), and **KDE Plasma / Windows taskbar pinning & icon fixes**.
- **v2.0.0 (Release)** — Full UI overhaul promoted to `main`: **9 Themes** (Robinhood, Apple Frosted Light/Dark, Windows Vista Aero, Midnight, Nord, Dark/Light & Custom Hex Builder), **6 Layouts** (incl. Simplified / Kid Mode), **Simple Mode & Customize UI**, grouped **Settings** with search, overhauled **Categories & Auto-Rules** cards, **Work Time Off**, **Custom Icon Picker & Library**, expanded **Developer Mode** (DB Inspector & read-only SQL runner), and Settings input/checkbox click fix (`#content button[data-btn-shape]`).
- **v2.0.A – v2.0.0.3 (Beta / Pre-Release)** — Theme Engine, Layout Engine, Simple Mode, Clutter Customizer, Time Off overrides, Custom Icons, Dev Mode Inspector, Categories card overhaul, and `data-btn-shape` focus fix.
- **v1.23.0 (Release)** — Merged Reminders Hub, Tax Center, Lockdown Ledger, Desktop Notifications & Autostart, GitHub Updater & Auto-Backups, Daily Check-In shift time & blink override, Stride CSV Importer, Changelog filter, and Developer Mode.
- **v1.22.x** — Zero-knowledge **Safe & Vault**, **Passwords** + importer, standalone `sample_data/`, blank DB auto-rebuild, one-click desktop shortcut helpers, and **LifeLedger** rebrand.
- **v1.18.0 – v1.21.0** — Calendar Week/Day + Cash Flow overlay, smart BHFCU CSV cleaner, unified `Settings → Imports`, `.ics` sync, UDisc CSV, Personal Bests, and shoe wear bars.
- **v1.10.0 – v1.17.1** — Offline Running Log + Garmin sync, Electron wrapper, Subscriptions & Bills, Analyst mode, Credit Monitoring, My Day, Daily Check-In, custom Categories, and zoomable charts.
- **v1.0.0 – v1.9.1** — Initial Pulse Finance launch through School, Notes, Vehicles, Upkeep, Assignments, Work Schedule, Calendar, Disc Golf, and Wellness.
