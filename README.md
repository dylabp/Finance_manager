# LifeLedger (`v12.21.0`)

> **Disclaimer:** This is a personal project built for fun and everyday use for myself and friends. Artificial intelligence was used during development. It is completely free, local-first, and zero-dependency — your data stays on your own computer unless you opt in to self-hosted encrypted sync.

**Current Version:** `v12.21.0` (`93` core SQLite tables + `5` lazy opt-in AI tables, Schema `v31`)  
**Companion Sync Server & iPhone App:** **[LifeLedger Sync Server (`github.com/dylabp/Life_Ledger_Server`)](https://github.com/dylabp/Life_Ledger_Server)** (`v10.21.0`, bundles Mobile PWA `v8.2.130` at `/m/`)

---

## What Is LifeLedger?

LifeLedger is an **all-in-one, local-first personal finance & life hub** that runs completely on your Windows PC or Linux computer with **no subscriptions, no cloud tracking, and no accounts required**.

- **Start easy, grow when ready:** Opens in **Basic** mode. Switch anytime to **Simple** (big calm tiles), **Advanced** (full fields & extra controls), or **Analyst** (every chart, ratio & projection) — or click **🧭 Redo Interface Setup** anytime without losing any data.
- **Turn off anything you don't use:** Open **Settings → General & Hub** (**Master Control Center**) to pick a preset (**Everything On**, **Finance Only**, **Everyday Life**, **Student + Finance**, **Private Local Only**) or toggle any of the **36+ modules** ON/OFF instantly — **zero data is ever deleted**.
- **26+ Themes, Every Theme in Light & Dark:** Built-in palettes including **Clean**, **Robinhood**, **Apple Frosted**, **Catppuccin**, **Nord**, **Tokyo Night**, **Dracula**, **Gruvbox**, **Solarized**, **Everforest**, **Rosé Pine**, and **Windows 11 / 10 / 8 / 7 Aero / Vista Aero / XP Luna / 98 Classic** — each with its own **Light (`☀`) and Dark (`☾`)** mode (flip via the inline card/chip switch, clicking the active card again, or the topbar toggle), plus custom colors, custom CSS, and independent mobile layouts.
- **Built-in My Data & Storage page (for everyone, even non-admins):** Full breakdown of where your data lives (SQLite / `data/` / IndexedDB / Cache Storage / `localStorage` / Sync Server), backup counts & history, category bars, and table-by-table row & byte sizes.

---

## Quick Start

Every push to `main` builds all of these automatically and publishes them on **[Releases](https://github.com/dylabp/Finance_manager/releases)**. Pick the one that fits:

| You use | Download | Notes |
|---|---|---|
| **Windows** (easiest) | `LifeLedger-Setup.exe` | Installs for you only (no admin). Run it again any time to **Repair** or uninstall. Comes with its own `LifeLedger.exe`, so the taskbar pin always opens LifeLedger. |
| **Windows** (no install) | `LifeLedger-Windows-portable.zip` | Unzip anywhere, double-click `run.bat`. |
| **Ubuntu / Debian** | `LifeLedger-Ubuntu-amd64.deb` or `LifeLedger-x86_64.AppImage` | AppImage: `chmod +x` it and double-click. |
| **Arch / CachyOS / Manjaro** | `LifeLedger-x86_64.AppImage` or `LifeLedger-CachyOS-Arch-x86_64.pkg.tar.zst` | `sudo pacman -U` for the package. |
| **macOS** | `LifeLedger-macOS-arm64.dmg` / `-x64.dmg` | Unsigned: right-click, Open the first time. |
| **Anything with Python 3.10+** | `lifeledger-portable.zip` | Unzip, then `run.sh` / `run.bat`. |

Your personal `data/` folder lives inside the app folder (AppImage: `~/.local/share/lifeledger/data`), so backing up or moving computers is just copying one folder. Installing, repairing, updating or uninstalling never touches it.

### Portable ZIP
- **Python 3.10+** (Desktop runs on the standard library only, **zero `pip install` needed**).
1. **Unzip** it somewhere permanent (e.g., `C:\LifeLedger` on Windows or `~/LifeLedger` on Linux).
2. **Launch it:** double-click `run.bat` (Windows) or run `./run.sh` (Linux/macOS). It opens as a standalone window (or at `http://127.0.0.1:8742`).
3. **Add icons and the real Windows window, inside the app:** open **Settings → Updates → Desktop setup**. *Add / repair icons* puts LifeLedger on your Desktop and in your app menu or Start Menu. On Windows, *Install the LifeLedger window* downloads a small runtime so LifeLedger runs as its own `LifeLedger.exe`: pin it to the taskbar and it reopens as LifeLedger (without it, Windows pins the Chrome/Edge window instead).

### The `scripts/` folder (backups for everything above)
The app does all of this for you in **Settings**, but the same jobs are available as scripts if you prefer or the app will not start:

| Script | What it does |
|---|---|
| `scripts/install-app.bat` / `.sh` | Installs Python 3 and Git CLI if missing; `--repair` re-downloads the app code from GitHub (keeps `data/`). |
| `scripts/Create Shortcut (Windows).bat` / `Create Shortcut (Linux KDE Plasma).sh` | Desktop and app-menu icons (same as *Add / repair icons*). |
| `scripts/install-shortcut.sh`, `scripts/lifeledger.desktop` | Linux menu entry only. |
| `scripts/install-kde-widget.sh`, `scripts/install-rainmeter-widget.bat` | Desktop widgets (sources in `widgets/`). |
| `scripts/setup-garmin.bat` / `.sh` | Optional Garmin Connect library. |
| `scripts/LifeLedger.vbs` | Silent Windows launcher (no console window). |

The only launchers in the repo root are `run.sh`, `run.bat` and `app.py`.

> **Releases are automatic.** `.github/workflows/build-release.yml` builds and publishes everything on each push to `main` (once per version). Pushes to `Beta` / `ALPHA` build the same files as downloadable workflow artifacts without publishing, so changes can be tested first. Failed publish? Actions → *Build & Release* → *Run workflow* on `main` with *republish* ticked.

---

## What Is LifeLedger?

LifeLedger is an **all-in-one, local-first personal finance & life hub** that runs completely on your Windows PC or Linux computer with **no subscriptions, no cloud tracking, and no accounts required**.

- **Start easy, grow when ready:** Opens in **Basic** mode. Switch anytime to **Simple** (big calm tiles), **Advanced** (full fields & extra controls), or **Analyst** (every chart, ratio & projection) — or click **🧭 Redo Interface Setup** anytime without losing any data.
- **Turn off anything you don't use:** Open **Settings → General & Hub** (**Master Control Center**) to pick a preset (**Everything On**, **Finance Only**, **Everyday Life**, **Student + Finance**, **Private Local Only**) or toggle any of the **36+ modules** ON/OFF instantly — **zero data is ever deleted**.
- **26+ Themes, Every Theme in Light & Dark:** Built-in palettes including **Clean**, **Robinhood**, **Apple Frosted**, **Catppuccin**, **Nord**, **Tokyo Night**, **Dracula**, **Gruvbox**, **Solarized**, **Everforest**, **Rosé Pine**, and **Windows 11 / 10 / 8 / 7 Aero / Vista Aero / XP Luna / 98 Classic** — each with its own **Light (`☀`) and Dark (`☾`)** mode (flip via the inline card/chip switch, clicking the active card again, or the topbar toggle), plus custom colors, custom CSS, and independent mobile layouts.
- **Built-in My Data & Storage page (for everyone, even non-admins):** Full breakdown of where your data lives (SQLite / `data/` / IndexedDB / Cache Storage / `localStorage` / Sync Server), backup counts & history, category bars, and table-by-table row & byte sizes.

---

## Quick Start — Portable ZIP *(Recommended)*

The **Portable ZIP** (`lifeledger-portable.zip`) is the easiest and most reliable way to run LifeLedger. Your personal `data/` folder lives right inside the app folder, so backing up or moving computers is just copying one folder.

### Requirements & Auto-Installer
- **Python 3.10+** (Desktop runs on standard library only — **zero `pip install` needed!** Optional closed-app iPhone push uses `pywebpush` on the Sync Server.)
- **One-click dependency setup (auto-installs Python 3 & Git CLI if missing):**
  - **Windows:** Run `install-app.bat` *(uses `winget` automatically)*.
  - **Linux / macOS:** Run `chmod +x install-app.sh && ./install-app.sh` *(detects `apt`, `pacman`, `dnf`, `yum`, `zypper`, `apk`, or `brew`)*.

### 3-Step Install
1. **Download** `lifeledger-portable.zip` from **[Releases](https://github.com/dylabp/Finance_manager/releases)** *(or directly from the repo root)*.
2. **Unzip** it anywhere permanent (e.g., `C:\LifeLedger` on Windows or `~/LifeLedger` on Linux).
3. **Launch it:**
   - **Windows:** Double-click `run.bat` or `LifeLedger.vbs` *(runs silently via `pythonw` / `electron.exe` with zero background CMD terminal!)*. Run `Create Shortcut (Windows).bat` once for a pinned taskbar & Start Menu shortcut with the multi-resolution LifeLedger icon.
   - **Linux:** Run `./run.sh` *(or `python3 app.py`)*.
   - Opens automatically as a standalone window (or at `http://127.0.0.1:8742`).

> **Optional Desktop Window / Installers:** Native Linux (`.AppImage` / `.deb` / `.pkg.tar.zst`) and Windows (`.exe`) artifacts are built opportunistically in GitHub Actions, and `electron/` can launch a standalone window. The **Portable ZIP** is always the primary, guaranteed-working method.

### First Launch & Redoing Setup
- Sample data lets you explore safely first. Click **Start fresh** at the bottom-left anytime to remove sample data, pick starter categories (**Clean Slate**, **Basic**, **Advanced**, **Max Power**), and import existing CSV/JSON backups.
- Want to change layout, theme, data depth, or household setup later? Click **🧭 Redo Interface Setup** in **Settings → General & Hub**, **Settings → Themes & Layouts**, or **Mobile Settings** — **100% of your data stays untouched**.
- Back up everything via **Export Backup (.json)** in the sidebar, or turn on automatic local snapshots in **Settings → Backups**.

---

## What's Included

| Area | Highlights |
|---|---|
| **Daily Hub** | Life Hub Overview, My Day, Daily Check-In (Morning / Midday / Evening / Split schedules + auto med-time check-ins), 7-Day Planner, Master Calendar, Reminders, Routines, Shopping List (simple checklist or priced grocery mode), Notes |
| **Finance & Wealth** | Smart type-aware Accounts & Debts forms (checking, savings, credit cards, Pay-in-4, loans — shows only relevant fields), Transactions + automatic Transfers, Subscriptions & **Variable Bills** (auto-averaged from past bills + clear split-budget wording), Savings Goals, Credit Monitoring helper, IRAs & Stocks, **401(k) & Retirement** |
| **Work, Gig & Taxes** | Multiple Jobs & Paystubs, Work Schedule + PTO/Time Off, **Multi-Platform Gig Work Presets** (**Walmart Spark**, **DoorDash**, **Instacart**, **Uber Eats**, **Uber**, **Lyft**, **Grubhub**, **Amazon Flex**, **Shipt**, **Stride**, + custom platforms with Daily / Weekly / Custom Days schedules), **Tax Center & Estimator** |
| **School & Life** | School Semesters, Courses & Assignments, Vehicles (odometer & maintenance), Home Upkeep & Appointments |
| **Health & Hobbies** | Medications (Apple Health-style daily / twice-daily / PRN / one-time + refills), Wellness & Vitals, **Workouts & Running** (Combined / Separate / Workouts Only / Running Only, offline GPX/TCX/Garmin, splits, PBs, shoes), **Disc Golf** (courses, bag, UDisc import, scorecards, **Mobile Live Round Mode** w/ multi-player virtual scorecard + optional Dev GPS distance/pin mapper) |
| **Household & Shared** | Top-level **👥 Household** sidebar tab (auto-hidden when disabled) + Mobile hub with 4 modes: **Solo (Off)**, **Local Members** (add/edit/remove profiles, named item dropdowns across all modules, offline), **Online Linked** (separate logins on the same sync server), or **Both** |
| **My Data & Storage** | Dedicated page on **Desktop & Mobile for ALL users (including non-admins)**: exact storage locations (SQLite / `data/` / IndexedDB / Cache Storage / `localStorage` / Sync Server), backup counts & export history, category stacked bar, searchable per-table breakdown, safe draft/cache cleanup & DB compact |
| **Privacy & Security** | Dedicated **Privacy** section (**Privacy Center**) consolidating profile visibility, locked-screen push pings, remote email images, local mail cache, bug telemetry, AI sensitive-data guardrails & Audit Log status, **Safe & Vault** + **Passwords**, **Protected Data**, **Mode-Aware Lockdown Ledger**, **Two-Mode E2EE Sync**, 32-char Recovery Key, TOTP/Email OTP 2FA, and toggleable metadata-only **Server Audit Log (ON by default)** |
| **Desktop Extras** | **3-Mode Autostart** (`Off / Background / Full App`), **Widgets Tab** with **4 KDE Plasma 6 widgets** (incl. Bottom Bar Strip for second monitor) + **Windows Rainmeter skins**, toggleable **Global Search Bar / `Ctrl+K`**, **Dynamic Theme-Synced Icons** (12 presets + custom upload), **Opt-In Theme Sync**, **Personal Bug Reporter** (off by default), and Dev-only **Local AI Integration (Ollama/API)** |
| **Desktop & Mobile Mail** | Full main-feature multi-account IMAP/SMTP read & send, opt-in local mail cache (**OFF by default**, never synced to cloud), opt-in **Auto-load remote images** toggle + per-message Load Images button; Mobile Mail uses the server's stateless TLS-only relay |
| **Mobile PWA (`/m/`)** | Overhauled intuitive **Settings** with always-visible **⚙ Advanced & More Settings** hub, **🧭 Redo Interface Setup** wizard, **1–8 customizable bottom bar tabs**, Desktop-parity categorized **More** hub, **Notification Center Inbox** (focus levels, snooze, digest, haptics, `.ics` iPhone Alarms), **Universal Form Draft Auto-Save** (24h), **10-min auto-update checks**, and **Admin Server Updater** |
| **Imports & Integrations** | **Automatic Bank Sync (Plaid Free Trial — $0/mo)**, Bank CSV/OFX/QFX/JSON, **Stride / Gig CSV**, **401(k) CSV/JSON**, **UDisc CSV**, **GPX / TCX**, **iCal `.ics` feeds**, optional **Garmin**, Credit Alert text/CSV parser |

---

## Automatic Bank Sync (Plaid Free Tier — $0/mo)

Teller.io discontinued its developer API / public signups, so LifeLedger uses **Plaid's Free Trial Plan** (**$0/mo, no credit card, up to 10 live US/Canada banks per person — 6 friends = 60 free banks! — no mTLS cert files required**):

1. **Get your own free keys (starts in Sandbox):**
   - Sign up at `https://dashboard.plaid.com/signup` *(choosing Personal use drops you into **Sandbox** fake data first — that's normal)*.
   - While signed in, go directly to **`https://dashboard.plaid.com/trial-plan`** to unlock real banks *(usually approved automatically in under a minute for US/Canada)*.
   - Open **Developers → Keys** and copy your **`client_id`** and **`production`** **`secret`** *(NOT the `sandbox` secret! Warning: `/item/remove` does **not** reset the 10-Item Trial cap — keep Environment on `sandbox` if just testing).*
2. **Choose how to connect (server per-user relay is ON by default!):**
   - **Desktop Mode A — Direct (default, most private):** Paste your keys in **Settings → Bank Sync → Mode A** (strictly local, zero server involvement).
   - **Desktop Mode B / Mobile PWA (`/m/`) — Stateless Relay:** Paste your own keys in **Bank Sync** (relayed through server RAM only — never stored or logged, 0 host quota used). Optional: if the admin granted you **`Shared Plaid Key`** permission, Mode B can borrow the host's key instead.
3. **Click `＋ Add a Bank` → `+ Add Missing`:** Sign in inside Plaid's official OAuth popup (LifeLedger **never** sees or stores your bank password). Incremental `/transactions/sync` handles `pending` → `posted`, removed items, **auto-locking manually edited synced balances/transactions**, and automatic **⇄ Transfer / CC Payment** matching!

*(Legacy Teller.io remains tucked inside a collapsed **Legacy / Deprecated** section only for old pre-shutdown certificates. Manual CSV / OFX / QFX import always stays 100% free for unlimited banks!)*

---

## Updating Safely & Built-In Repair (If the App Won't Launch)

### Normal In-App Updates
- **Desktop App:** Open **Settings → Updates** to update from GitHub (`main` / `Beta` / `ALPHA`), roll back commits, run **Direct Cloud Update** (no Git needed), or drop in a new `lifeledger-portable.zip`. Your `data/` folder, SQLite DB, and backups are **never overwritten**.
  - **On Windows without Git:** LifeLedger detects standard Windows Git install locations automatically (even before `PATH` refreshes), provides a **1-click `⬇ Auto-Install Git (Windows)` button** (`winget`), and includes a step-by-step install & GitHub-linking guide right inside **Settings → Updates**.
- **Sync Server (Admins Only):** Update the companion server from the **Server Admin tab** inside **Desktop**, **Mobile PWA (`More → Server Admin`)**, or the **Server Admin Console (`/`)**.

### Won't Launch? Repair & Recovery (Keeps Your `data/` Safe!)
If a broken update ever prevents LifeLedger from opening (so you can't reach **Settings → Updates**), your local database (`data/pulse_finance.db`) is completely safe. Pick any option below:

1. **Option A — Built-In Installer Repair *(Recommended)***
   - **Linux / macOS:** Open a terminal in your LifeLedger folder and run:
     ```bash
     chmod +x scripts/install-app.sh && scripts/install-app.sh --repair
     ```
     *(Or pass a branch: `scripts/install-app.sh --repair Beta`)*
   - **Windows:** Open Command Prompt in your LifeLedger folder (or double-click `scripts\install-app.bat` — it auto-detects startup errors and asks to repair):
     ```bat
     scripts\install-app.bat --repair
     ```
   - **What Repair does:** Creates a timestamped backup of `data/pulse_finance.db` in `data/backups/`, clears stale `__pycache__` files, restores the latest code from GitHub (via Git if connected, or clean ZIP fallback — **never touches `data/` or `.env`**), and runs a startup import check before telling you it's ready.

2. **Option B — Manual 2-Line Git Fix *(If You Have a `.git` Folder)***
   ```bash
   cd ~/Finances/pulse-finance   # (or your LifeLedger folder)
   git fetch origin main && git reset --hard origin/main
   ```
   *(Your gitignored `data/` folder is untouched. Restart with `./run.sh` or `run.bat`.)*

3. **Option C — Fresh Portable ZIP Overlay *(No Git Required)***
   - Download the latest **`lifeledger-portable.zip`** from GitHub.
   - **Copy your existing `data/` folder somewhere safe first** (just in case).
   - Extract the new ZIP over your LifeLedger folder (or unzip to a new folder and copy your `data/` folder into it), then launch `./run.sh` or `run.bat`.

> **Tip:** To check why LifeLedger failed to launch, open `data/pulse-finance.log` (the last ~30 lines show the exact Python error). *Note: If you hit `NameError: name 'DATA_DIR' is not defined` in `backend/git_updater.py` on `v6.18.2`, updating to `v6.24.0+` using any option above fixes it immediately.*

---

## Frequently Asked Questions

- **Does my data leave my computer?** No. Everything lives in local SQLite (`data/pulse_finance.db`). Cloud Sync, Mail, Plaid, Stock Prices, Garmin, and Calendar Feeds are all 100% opt-in.
- **What is the difference between Local Household Members and Linked Online Accounts?** Open **👥 Household**: **Local Members** are profiles inside your single encrypted account (100% offline, assign owners/splits across modules). **Linked Online Accounts** connect two separate user logins on the same `Life_Ledger_Server`. You can pick **Solo (Off)**, **Local**, **Online**, or **Both**.
- **How do I redo the layout/theme setup without deleting data?** Click **🧭 Redo Interface Setup** in **Settings → General & Hub**, **Settings → Themes & Layouts**, or **Mobile Settings**. It only changes UI layout, depth, theme, and household mode.
- **Can I use a 4-digit PIN for my Safe & Password Vault?** Yes (`4+` chars) — or link the Vault directly to your **Online Account key** so it auto-unlocks when signed in. You will see a clear brute-force warning before accepting a short PIN.
- **Auto-unlock vs. separate master passphrase?** In **Mode A (Single-Password)**, signing in derives `auth_hash` + RAM-only `vault_key` client-side and auto-unlocks your E2EE vault and account-linked **Lockdown Ledger**. In **Mode B (Two-Password)**, you still unlock E2EE & Lockdown Ledger with your separate Master Passphrase (unless you opt in to saving a non-extractable device key handle).
- **What if I forget my password/passphrase?** Use your **32-character Recovery Key** (legacy 16–24 word phrases still work). Email password resets restore server login only and cannot decrypt your vault without your Recovery Key. If you lost both, choose **Wipe & Reset Vault** to archive old blobs and start fresh.
- **Can I use LifeLedger just on my iPhone?** Yes! Deploy **[LifeLedger Sync Server (latest)](https://github.com/dylabp/Life_Ledger_Server)** and open `/m/` in Safari → **Share → Add to Home Screen**. Export **iPhone Alarms (`.ics`)** for reliable Lock Screen & Apple Watch reminders. *(Note: Apple does not allow PWAs to register as native iOS AutoFill password providers — that requires a native Swift/Xcode app + paid Apple Developer account. Also, UDisc and the three credit bureaus do not offer free personal live APIs, so Disc Golf GPS uses offline on-device pin capture and Credit Monitoring uses an alert-text/CSV helper.)*

---

## Security & Privacy Risks *(Please Read)*

- **Local-Only Desktop Mode:** Lowest risk — zero external server connections. Back up your `data/` folder regularly.
- **Cloud E2EE Sync / Mobile PWA:** Data is **ALWAYS encrypted on-device (AES-256-GCM)** before upload. The server still sees **metadata** (username, IP, timestamps, device names, blob size), and whoever controls the server serves the `/m/` web app files.
- **Bank Sync Mode B / Mobile Mail Relay:** Zero tokens, passwords, or payloads are stored or logged on the server, though JSON / mail streams pass through server RAM during active requests. Use **Mode A (Direct)** for strictly zero-knowledge bank sync.
- **Mode A (Single-Password):** Convenient one-step login & auto-unlock for E2EE + Lockdown Ledger, **but** if your login password is compromised, your vault is too (**enable 2FA!**).
- **Short PINs (4–7 chars) & Account-Linked Vaults:** Convenient on a trusted device, **but** short PINs are dramatically easier to brute-force offline if an encrypted backup/blob leaks. Use a long passphrase or strong login password + 2FA for high-sensitivity secrets.
- **Keep Me Signed In (90 days):** Anyone holding your unlocked phone or PC stays signed in until you sign out or revoke the device.
- **Auto-Load Remote Email Images (OFF by default):** Enabling lets external senders log IP/open time via tracking pixels.
- **Lost Passphrase + Recovery Key:** Zero-knowledge encryption means nobody (including the server admin) can recover your data without one of them.

---

## Release History (Recent)

Open the **Changelog** tab inside the app for the complete history.

- **`v12.21.0` (Current)** — Duplicate transactions are now grouped and judged: charges your bank listed separately (like several Google One purchases in one day) are recognised as real repeat purchases instead of being flagged as duplicates; New Automations card in Smart Detectors: optional auto-merge of certain duplicates, auto-tracking of steady recurring bills, and reminders for serious alerts. Each is off by default, previews first, and every run can be undone; CSV/OFX import now keeps repeated identical lines from one file (five identical charges import as five); re-importing the same file still skips them (`Life_Ledger_Server v10.21.0`).
- **`v12.20.11`** — Pin moves no longer repeat: a live round only writes back the pins it changed, and the server keeps one alert per real move (moving it again updates it, moving it back closes it); Keep / Revert now stick: a phone that hasn't caught up can't re-send a move an admin already decided, and deciding clears the alert; Phone admin panel: new Social section with the Social switches and a Course changes list (Keep, Revert, Keep all); tapping a pin-moved alert opens it; Undo pin move: right after moving a marked pin in a live round, an Undo button puts it back (and clears the admin alert if it already synced); Live rounds now follow pins changed on the course (friend moves, admin reverts) for pins the round hasn't touched (`Life_Ledger_Server v10.20.11`).
- **`v12.20.10`** — Fixed Trends line charts breaking into disconnected pieces when some days or weeks had no data; Totals like spending, income and miles now count quiet days as zero instead of leaving a gap (`Life_Ledger_Server v10.20.10`).
- **`v12.20.9`** — Money you move out of OnePay (the matching deposit in your bank) is no longer logged as Spark pay: transfer legs are skipped on desktop and mobile; 'Fix double-counted deposits' now also finds earlier rows that were really transfers (not just repeats of hand-logged weeks) and explains each kind before removing anything; CSV import: when a file lists every amount as positive and has a Type/Direction column, withdrawals/debits are imported as expenses instead of income (signed files unchanged); Added unit tests for Spark deposit detection, transfer clean-up and unsigned CSV imports (`Life_Ledger_Server v10.20.9`).
- **`v12.20.8`** — My Data & Storage > SQLite Table Usage: Share is now each table's part of ALL tables combined, so the largest table no longer shows 100% and the shares add up to about 100%; A table's size now includes its indexes (they were counted separately before, so tables looked smaller than they are); hover the size to see the data / index split; Filtering the table list no longer changes any share, and rows and bytes are never mixed on one scale (`Life_Ledger_Server v10.20.8`).
- **`v12.20.7`** — Partial rounds (skipped / not-played holes) now appear on the Social feed, member round lists and round popups with a Partial badge, scored against the holes actually played; They still never count in your stats, records, averages, aces or any leaderboard; the server recomputes tagged-round totals from complete rounds only; New setting: Show partial rounds on the feed (on by default; Social > Privacy) - turning it off hides them from friends without deleting anything; Skip / not played: mobile live rounds get a per-hole Skip button, the mobile round editor and desktop scorecard explain it (desktop: leave blank or press S) (`Life_Ledger_Server v10.20.7`).
- **`v12.20.6`** — New Remove my copy button on a friend's round that you shared, so you can take yourself off it even after deleting your own copy; Sent list is now Rounds you shared, with a Take back button on desktop and mobile (it leaves their Social profile right away and their app on its next sync); Added server tests for round grouping and take-back (`Life_Ledger_Server v10.20.6`).
- **`v12.20.5`** — New Social friends group in Log Round (desktop and mobile) and Live Round setup (mobile): pick a friend with a LifeLedger account, and the round is sent to them automatically when you save or finish (not in collab rooms); Players you simply type in are local players and stay on your device; auto-send no longer guesses friends from typed names; New setting: Also guess friends from typed names (off by default) for anyone who wants the old matching back (`Life_Ledger_Server v10.20.5`).
- **`v12.20.4`** — Rounds from different accounts no longer merge in the Social feed unless both players were in the same Collab Room (people keeping their own scores on the same course and day stay separate); A solo round that lists friends by name still shows them from your own scorecard, as scorecard only; Rounds played in a Collab Room now publish their room code so room rounds still merge, each player keeping their own GPS shots (`Life_Ledger_Server v10.20.4`).
- **`v12.20.3`** — A delete is no longer mistaken for a wipe: records you deleted on purpose (judged against the sync base) now pass the blank/shrink safety guard on desktop and phone; New Force Push This Device (Settings → Sync) and Force Push This Phone (More): make the server match this device exactly; the replaced copy stays restorable under Revisions; Keep Mine in the sync conflict sheet now truly overrides, retrying once if another device pushed meanwhile; Clearer server message when a shrink is blocked, pointing to Force Push (`Life_Ledger_Server v10.20.3`).
- **`v12.20.2`** — The GitHub Release is published as soon as the Windows, Linux and zip builds pass; the macOS files are added to it afterwards, whenever those builds finish, so a slow macOS runner can no longer hold up a release. (`Life_Ledger_Server v10.20.2`).
- **`v12.20.1`** — macOS Apple-silicon builds now use the macos-15 runner (the old macos-14 label is not available, which is why those jobs were always cancelled).; The release job now collects every file, checks that all the Windows, Linux and zip files exist, and writes the release notes on every branch; only main publishes. (`Life_Ledger_Server v10.20.1`).
- **`v12.20.0`** — Cleaner folders: helper scripts, shortcut makers, widget installers and the systemd unit now live in scripts/ (and widgets/ for KDE and Rainmeter); only run.sh / run.bat (server: run-server.sh / run-server.bat) stay at the top. Everything the scripts do is also a button in the app, and the scripts remain as backups.; Automatic releases: every push to main builds and publishes the Windows Setup.exe, a Windows portable zip, the portable zip, an AppImage for Ubuntu and Arch/CachyOS, plus .deb, Arch package and macOS builds. Beta and ALPHA pushes build test files without publishing. The old tag-only workflow had silently stopped building.; Windows taskbar fix: LifeLedger now ships as its own LifeLedger.exe, with Desktop, Start Menu and taskbar shortcuts that always open LifeLedger instead of plain Electron or a Chrome app window. Old pinned shortcuts are repaired automatically.; Setup.exe is now also the repairer: run it again on a machine that already has LifeLedger to Repair or Uninstall (your data is never touched); silent repair with /S /REPAIR.; New Settings, Updates, Desktop setup card: add or repair Desktop and app-menu icons, and on Windows install the real LifeLedger window with one click (checksum-verified download), even for zip or git installs. (`Life_Ledger_Server v10.20.0`).
- **`v12.19.6`** — Fixed deleted items (a car, a round, anything) coming back after syncing another device: each device now remembers what it last agreed on with the server and treats a missing row as a delete. An edit on one device still beats a delete on another; Deleting a round you shared asks whether to delete it just for you or for everyone it was sent to; friends' copies that were auto-added are removed too (Disc Golf settings: Remove rounds friends delete for everyone); Phone no longer overwrites another device's push after a merge (`Life_Ledger_Server v10.19.6`).
- **`v12.19.5`** — New check on the round, run and workout forms: 'Hide this ... from Social'. It stays on your device only: it never shows in the feed or on your profile and is not sent to friends.; Hidden rounds show a 'Hidden from Social' tag. Unticking brings it back. Nothing is ever deleted.; Stored in the synced setting social_hidden_json, so desktop and phone agree. (`Life_Ledger_Server v10.19.5`).
- **`v12.19.4`** — Live round: tapping In Basket away from the marked pin now asks whether it is a different, new or moved pin (skips when GPS is poor, or you're not at the hole). Switch in Disc Golf settings, on by default; Loans and cards: new 'Next payment due (one time)' date on desktop and phone fixes a wrongly skipped month; once you pay it, your normal due day takes over again; Bills: moving a due date earlier now sticks (the old payment that skipped it no longer re-matches) (`Life_Ledger_Server v10.19.4`).
- **`v12.19.3`** — Live round no longer drops the course's saved tee and pin when a round starts, so the pin distance and shot #1 tee distance are right; The 'Shot #1 missing Tee GPS distance' warning only appears for the first shot, and clears (filling the distance) once the tee is marked; When your GPS is miles from the hole the live card says how far away you are instead of a fake distance, shots keep their score but save no distance, and Mark Tee/Pin asks before changing the course (`Life_Ledger_Server v10.19.3`).
- **`v12.19.2`** — Collab live round: the Card tab always shows every player's scores and the leaderboard, not just yours; Only the room owner can override hole pars in a collab round; the owner's changes reach everyone live, and the finished round uses them; Server: additive par_overrides_json on collab rooms; non-owner par changes are ignored (`Life_Ledger_Server v10.19.2`).
- **`v12.19.1`** — Pins and tees you map (or move) on any course sync to the server automatically; every member's copy stays current, including tee-only changes and brand-new courses; Server copy is the latest: moved pins/tees are applied, logged and shown in Admin Console > Social Admin > Course changes with Keep / Revert; New 'Share my course pins & tees with the group' switch (on by default; off pauses sharing, deletes nothing) and admin alert toggle (`Life_Ledger_Server v10.19.1`).
- **`v12.19.0`** — Every feed post (rounds, runs, workouts) now has a Kudos button and comments; kudos replace the old emoji row, and comments open in the post viewer on desktop and mobile; New lifetime kudos stat on My Profile, on each member profile and as a new Boards ranking; Privacy switches: let people give kudos, let people comment, and get notified; turning them off hides the buttons and your lifetime kudos from others and deletes nothing; Kudos notices are batched into one (for example Hunter and 2 others gave kudos to your round); comments notify the post owner; Server adds allow_kudos, allow_comments and notify_social profile columns (additive migration) and a kudos list endpoint (`Life_Ledger_Server v10.19.0`).
- **`v12.18.0`** — Mobile now has a Social tab (Feed, People, Boards, Friends, Privacy, Me) that holds everyone else's rounds, runs and workouts; Disc Golf, Running and Workouts stay personal; Member profiles on mobile switch between Disc Golf, Running and Workouts as read-only views with Compare; Disc Golf People shows only players from your rounds, one You, with an @badge and a Social profile button for linked friends; Workouts appear in the mobile feed and open in the viewer; old DG Social and Run Social shortcuts now open Social; New Social on/off switch on mobile (synced with desktop); turning it off hides Social and never deletes data (`Life_Ledger_Server v10.18.0`).
- **`v12.17.0`** — Disc Golf People tab is now only your own players: one You, @username badges and a Social profile button for linked friends; Disc Golf and Running no longer have a Social sub-tab; Social page opens on the Feed (rounds, runs and workouts) with People, Compare, Boards, Friends, Privacy and My Profile; A friend's profile switches between their Disc Golf, Running and Workouts, a read-only copy of those tabs with rounds, courses, bag, runs, shoes and a Compare tab with rounds you played together; Workouts now show in the Social feed and open in a viewer; New Social on/off switch in Settings (Master Control Center); off hides it and keeps all your data; Fix: Social auto-link stopped completely whenever a round had a guest player (undefined helper) (`Life_Ledger_Server v10.17.0`).
- **`v12.16.0`** — Rounds auto-share to friends even when you type hunter, Hunter M or a misspelling, as long as only one person fits; Guesses show an Undo toast before anything is sent; two close matches ask Who is this player; One You: every spelling of your own name folds into a single person; Friends' rounds saved to your Disc Golf name the sender and link them; Workouts profile data (recent sessions) is shared with the existing Workouts opt-in (`Life_Ledger_Server v10.16.0`).
- **`v12.15.0`** — Sample data is a local preview only and never syncs; Start fresh banner removes only sample records (`Life_Ledger_Server v10.15.0`).
- **`v12.14.1`** — Gig deposit scan now matches desktop: Auto/daily/weekly mode, pay account, skips weeks you logged by hand; New Auto-recognize deposits card on the phone, and it runs after a bank import or Plaid sync; Fix double-counted earnings button removes auto-logged rows that overlap your own entries (`Life_Ledger_Server v10.14.1`).
- **`v12.14.0`** — See every Spark/gig entry with desktop stats, mileage deduction, $/hr and charts; tap to edit or delete; Shifts, Jobs & Paystubs and Time Off on the phone, saved in the desktop format; Fix: shifts added on the phone could stop desktop sync; Tax Center gig pay showed $0; Transactions: Show more, search in every mode, month groups (`Life_Ledger_Server v10.14.0`).
- **`v12.13.0`** — Emails open full screen and fit the phone width, with Text size A-/A+ controls; Cleaner inbox: bigger rows, sender names, short dates, compact toolbar, account options tucked away; Compose is full screen and always shows Subject and Message (they were hidden in Basic mode) (`Life_Ledger_Server v10.13.0`).
- **`v12.12.0`** — Group rounds: when several people played the same round (group lobby, or each recorded their own copy, auto-linked or linked by hand), opening it in Social now shows a 📋 Notecard (standings, combined scorecard, score-to-par chart, who has GPS) plus one tab per player with their own stats, map and shot list.; Mixed data is fine: a player with full shot-by-shot GPS gets their own map, a player with only a scorecard gets a clear 'scorecard only' note, and a player without a LifeLedger account still appears from the card. Only people whose profile you can already see contribute data.; Links made later count: linking or unlinking a player now republishes your rounds so friends see the right people on each card.; Stale profiles are obvious: if a friend's profile only contains rounds you played together, the Rounds tab says they need to open LifeLedger once (v12.10 or newer) to publish their own games.; Mobile People tab: your live-round 'You' and your own name (for example 'Dylan') are one person instead of two, and the Extra / Guest Players list opens by default when it has people. (`Life_Ledger_Server v10.12.0`).
- **`v12.11.0`** — Fixed: Friends you tag on a round (like Tristan and Tarin) now open with the full scorecard, shot list and GPS map. Their own app never recorded those rounds, so there was nothing for it to upload. The server now shows the scorecard & GPS from the cardmate who recorded the same round, only when it provably is the same round (same date and course, plus matching hole scores or player name).; Clear Labelling: Rounds that borrow a cardmate's copy say whose copy it is, and the map shows that player's throws. Rounds still show the old 'hasn't uploaded' note only when nobody has a copy to share.; Respects Privacy: Detail is only borrowed from people whose profile you can already see, and never for a player who turned round detail off.; Fixed Profile Corruption Risk: A friend tagging you on a round could cut a large Social profile (over 64 KB) off mid-way and break it. Profiles are now size-trimmed safely, dropping the oldest round detail first, instead of being truncated. (`Life_Ledger_Server v10.11.0`).
- **`v12.10.0`** — Fixed: Friends' rounds now open with the full scorecard, shot list and GPS map (same detail as your own rounds). Round detail was being rejected by the sync server's 16 KB request cap on profile uploads, so friends saw 'hasn't published the scorecard & GPS map'. The profile upload now accepts up to 3 MB and keeps detail for all 50 recent rounds, dropping the oldest first only if a profile is truly huge.; On By Default For Everyone: Share round detail (and rounds + player names) is switched on for every existing account once by the server. You can still turn it off in Privacy afterwards and that choice sticks.; Open LifeLedger Once: Rounds are end-to-end encrypted, so each person's app uploads its own detail. It re-sends automatically the next time they open the updated app (desktop or mobile).; No More Silent Failures: A rejected Social upload is now logged, and shows an error toast when you tap sync, instead of failing quietly. The feed also carries the reason a round has no detail. (`Life_Ledger_Server v10.10.0`).
- **`v12.9.1`** — Bank/OnePay deposits that fall inside a week you already logged by hand are no longer added again; New 'Fix double-counted earnings' button on the Spark page previews and removes auto-logged duplicate rows (bank transactions and manual entries are never touched) (`Life_Ledger_Server v10.9.1`).
- **`v12.9.0`** — Saving a round (or ending a live round) sends it to the friends on it when their names match Social members; one toast lists anyone it couldn't match; Rounds friends tag you on are added to your Disc Golf automatically (duplicates skipped), with an 'Added from @friend' note; both are opt-out toggles in Disc Golf settings and Social privacy; Server: new auto_accept_round_tags privacy flag (on for everyone, opt out any time); round detail is kept for 20 rounds and viewers now see why a scorecard is missing (`Life_Ledger_Server v10.9.0`).
- **`v12.8.0`** — Settings → iPhone & Automations (and More → Shortcuts on mobile) has a Ready-made Shortcut links section. Build a Shortcut once, share it as an iCloud link, paste it here, and the guided setup shows a one-tap Get Shortcut button. Links are checked, saved with your settings so desktop and phone agree, and nothing is shipped in the app (`Life_Ledger_Server v10.8.0`).
- **`v12.7.0`** — Week view marks today, shows the rest of the week's events below the selected day and folds empty days into one line; Upcoming view always shows a Today card and notes how many quiet days are hidden (`Life_Ledger_Server v10.7.0`).
- **`v12.6.0`** — The Roadmap card now has a Done button on the next step and an Add a step link on every plan, so you can keep a plan moving without opening it (desktop and mobile); Workout lists show a small effort bar next to the effort number; mobile also shows your 7 and 30 day average effort (`Life_Ledger_Server v10.6.0`).
- **`v12.5.0`** — Advanced and Analyst modes can overlay the previous period as a dashed line on any line trend, and type any number of days as the window; Reorder trend cards with up and down arrows; first visit shows a 'Pick your trends' starter prompt; People using more than one module get the Trends page turned on once (it only adds a menu item; switch it off in Settings and it stays off); Mobile Trends can now chart estimated net worth from your saved balance snapshots (`Life_Ledger_Server v10.5.0`).
- **`v12.4.0`** — Mail drafts are now saved encrypted with your Mail passphrase (never as readable text, never on the server). Reopen Compose to Restore or Discard; sending clears it. Fixes a leak where the generic form-draft feature stored compose text unencrypted in the browser, and removes any old copies; Compose shows Sending / Sent / Couldn't send with the plain-language reason right in the window; Basic and Simple mode keep the inbox clean: Compose, Unlock and search, with Clear RAM, Settings and technical counters moved to Advanced. Mobile hides its cache options the same way and gives a clearer empty-inbox message (`Life_Ledger_Server v10.4.0`).
- **`v12.3.2`** — Clearing all data now also removes the 'recently merged' history (it keeps copies of merged transactions), and it is included in the finance lock group so locked records can't be merged around (`Life_Ledger_Server v10.3.2`).
- **`v12.3.1`** — Tapping a weekday (or a toggle) while adding classes in the setup wizard keeps your scroll position, on desktop and mobile (`Life_Ledger_Server v10.3.1`).
- **`v12.3.0`** — Trends can now chart disc golf score vs par, grade average and estimated net worth (each only appears when its module is on; turning a module off hides it and never deletes data); Plans Roadmap: when a plan is slightly or fully behind, it suggests roughly what monthly amount would reach the target date (simple math that ignores interest, so treat it as a guide); Workouts show your average effort for the last 7 and 30 days (`Life_Ledger_Server v10.3.0`).
- **`v12.2.0`** — Mail errors now explain themselves: a rejected login, an app-password requirement, a wrong server name, a timeout, a secure-connection mismatch, a full mailbox, a bad recipient or a locked account each get a plain title, what it means and what to do (with provider-specific app-password steps for Gmail, iCloud, Outlook and Yahoo). The raw technical text stays available under Technical detail; Used for Test Connection, loading mail and sending, on desktop and mobile; Compose hides Cc and Bcc behind a + Add Cc / Bcc link unless they are already filled in; An empty inbox now says what to do next instead of a bare 'no messages matched'. Passwords are still never stored in plain text and the relay is unchanged (`Life_Ledger_Server v10.2.0`).
- **`v12.1.0`** — Type a line like 'Dentist Tue 3pm' or 'Rent due 1/2' and press Add to create an appointment; understands today/tomorrow, weekday names, dates like 3/14 or Mar 14, 'in 2 weeks' and times like 3pm or 15:30. If it can't find a date it opens the full form with your text; A 'What shows here' panel (desktop) and sheet (mobile) puts the Integrations switches right in the calendar, so you can hide bills, school, workouts and more without leaving it. Hiding never deletes anything; A short color/icon legend explains what each kind of date is (`Life_Ledger_Server v10.1.0`).
- **`v12.0.0`** — Possible double charges can now be merged into one with a single tap: the first transaction is kept, any category or notes it was missing are filled in from the second, and the second is removed. Nothing merges on its own; Every merge is saved in a new log (schema 35, additive table) and shows under Recently merged with an Undo button that restores the removed transaction exactly, on desktop and mobile; Tighter matching: a charge that was pending and then posted is no longer flagged, and two rows from the same place only count as doubles on the same or next day; Mobile: 'They're different' answers are now saved in a synced setting so they survive a reinstall and carry across devices (`Life_Ledger_Server v10.0.0`).
- **`v11.9.0`** — Social sharing now starts ON for everyone, including existing accounts (one-time server migration): rounds, round detail, players, bag, courses, runs, PRs and wellness. Every privacy toggle is still there and anything you turn off stays off; Rounds on a player's profile can now be tapped to open the full round (scorecard, shots, map when they share detail), on desktop and mobile; Existing rounds are re-sent once with full detail so friends can open them; Mobile: 'Clean Up' for duplicate saved people now sticks; the extra rows are deactivated instead of being re-imported by sync on the next launch (`Life_Ledger_Server v9.9.0`).
- **`v11.8.0`** — Mobile calendar opens with a one-line explanation and plain names (Upcoming, Appointments, Bills & work); In Basic and Simple modes only the All filter shows, with a Fine-tune button that reveals the other groups; Advanced and Analyst keep every filter; No data or setting changes (`Life_Ledger_Server v9.8.0`).
- **`v11.7.0`** — Adding a mail account opens with a plain 3-step guide (type your email, paste an app password, test and add) on desktop and mobile; Typing your email address picks the right provider automatically (Gmail, iCloud, Outlook, Yahoo, Fastmail, Zoho, GMX) and fills in the server settings; Server host/port/TLS details are folded away for known providers and open automatically for Custom. Nothing about how passwords are stored or relayed changed (still encrypted, never stored in plain text) (`Life_Ledger_Server v9.7.0`).
- **`v11.6.0`** — Calendar tabs use plain names (Month, Week, Day, Upcoming list) and open with a short explanation of where calendar dates come from and where to change it (Settings, Integrations); In Basic and Simple modes the 17 type filter chips are folded away behind a Fine-tune button; the Money / Fitness / School & Life groups stay one tap away. Advanced and Analyst keep everything visible; No data or setting changes; mobile calendar is unchanged for now (`Life_Ledger_Server v9.6.0`).
- **`v11.5.0`** — Financial Plans now open with a Roadmap card: every plan shows On track, Slightly behind, Behind or Done against its target date, with a plain-language reason (for example projected finish month vs your target); Each plan shows its next step (the next unfinished milestone) and a Coming up list of dated milestones, with overdue ones flagged; works on desktop and mobile, tap a plan to open it; Plans with no target date prompt you to add one; plans that can't finish at the current monthly amount say so. No data or schema changes (`Life_Ledger_Server v9.5.0`).
- **`v11.4.0`** — New Trends page (desktop sidebar, mobile More menu), off by default; turn it on in Settings. Pick which trends to watch from spending, income, steps, sleep, weight, water, mood, energy, workout minutes and effort, running miles and study time; Each card shows the total or average for 7 days, 30 days, 90 days, 1 year or all time, a trending up/down/steady arrow, and the change versus the period before; choose line, bars or a plain number; Only modules you have turned on appear; turning one off hides its trends and never deletes data. Your choices are saved in one setting (trends_config), with a small starter set to begin; Adds a read-only /api/trends/data endpoint that returns only dates and numbers (no notes or descriptions) (`Life_Ledger_Server v9.4.0`).
- **`v11.3.0`** — Logging a workout now has an Effort slider from 1 to 10 with plain labels (easy, moderate, hard, all out) on desktop and mobile; The older low/moderate/high/max intensity is kept in step automatically, so existing lists and charts keep working; effort shows in workout lists; Adds an optional effort column to workouts (additive, backward compatible) (`Life_Ledger_Server v9.3.0`).
- **`v11.2.0`** — Every detector now has a plain-language name and a one-line 'what this looks for', on desktop and mobile (Repeating charges, Possible double charges, Fees & surprises, Sort my spending, Money in & cushion, Reminders from your data); A short intro explains that detectors only look and never change anything on their own; Double charges now show a verdict (probably the same purchase recorded twice, could be two real purchases, or a pending charge that settled) with a side-by-side First/Second table showing date, shop and where each came from; Buttons are clearer: 'Remove the second one' (saves a backup first) and 'They're different, keep both' (remembered) (`Life_Ledger_Server v9.2.0`).
- **`v11.1.0`** — The School Overview now opens with a quick row: current grade average, degree progress, study time this week and open assignments (desktop and mobile), each tappable through to its tab (`Life_Ledger_Server v9.1.0`).
- **`v11.0.0`** — New Study & Labs tab in School on desktop and mobile: a study timer (survives reloads) per class, last-7-days summary with a daily bar strip, and manual time logging; Lab and project logs with date, partners and results; Analyst mode adds study time vs. current grade per class; Schema 34 adds two tables (study sessions and lab logs); included in backups, sync and Lockdown, and a deleted class keeps its logs (`Life_Ledger_Server v9.0.0`).
- **`v10.0.0`** — New Degree tab in School on desktop and mobile: group your degree requirements (math, physics, electives...), add the courses in each, and see credits done, in progress and left; Prerequisite warnings when a class is planned before (or without) its prerequisite, plus a plan-by-term view; Paste-in CSV import and a one-tap sample engineering plan to try it; Schema 33 adds two tables (requirements and plan courses); included in backups, sync and Lockdown (`Life_Ledger_Server v8.0.0`).
- **`v9.1.0`** — Upcoming Exams & Quizzes card on the School Overview (desktop and mobile) with days remaining; A numeric grade on an assignment (like 88 or 45/50) now also lands in that class's Grades, matched to the right category; Importing a syllabus now creates the class's grade categories and weights automatically (`Life_Ledger_Server v7.1.0`).
- **`v9.0.0`** — New Grades tab in School on desktop and mobile: set what each kind of work is worth (homework, exams...), enter scores, and see your current weighted grade and letter per class; 'What do I need?' calculator: tells you the score needed on the next exam or final to finish with the grade you want; One-tap 'typical categories' starter, drop-lowest-scores option, and 'use this as my final grade' to feed GPA; Schema 32 adds two tables (grade categories and scores); they are included in backups, sync and Lockdown, and deleting a class removes its grades (`Life_Ledger_Server v7.0.0`).
- **`v8.15.0`** — New School layout setting: bundle School and Assignments into one app with a tab strip (default in Basic and Simple), or keep them as separate sidebar apps (default in Advanced and Analyst); switch any time with the link at the top of the School pages; Nothing is deleted when you switch layouts; it only changes how the same screens are arranged (`Life_Ledger_Server v6.13.0`).
- **`v8.14.1`** — release.py promote ALPHA Beta and promote Beta main fast-forward both repos, run the checks, then push (never force-pushes) (`Life_Ledger_Server v6.12.1`).
- **`v8.14.0`** — The iPhone Home Screen Widget sheet is now four numbered steps: install Scriptable, pick a look, copy the script, paste it and add the widget; Title, size and slot controls moved into a Customize section (open by default in Advanced and Analyst modes) (`Life_Ledger_Server v6.12.0`).
- **`v8.13.0`** — Tapping one of your own Disc Golf rounds on mobile now shows all round data, not just the scorecard: course info with weather, wind and format, players with aces, birdies, bogeys and OB, the full scorecard with Out/In and +/-, highlights, score breakdown, score-to-par line, GPS map with shots and pins, and shot analytics by disc; Your private round notes stay in the sheet (never shared); Edit and Delete are unchanged; every mode sees all the data; Rounds that only have a total score still open fine, and very old score-only rounds keep the previous simple view (`Life_Ledger_Server v6.11.0`).
- **`v8.12.0`** — New Settings tab 📱 iPhone & Automations on desktop with the same guided goals, one-step-at-a-time wizard, private link and automatic test as mobile; the Sync tab card now links to it; Guide and wizard content now lives in one shared file used by both desktop and the mobile app, so they can't drift apart; Desktop pull now files Health Shortcut data into Wellness (it used to become a note) and dates undated items by the local day they were sent; Wellness daily saves no longer blank the day's notes when a later update arrives without notes (`Life_Ledger_Server v6.10.0`).
- **`v8.11.0`** — Mobile Settings → iPhone Shortcuts & Apple Health is now a guided wizard: pick a goal (Health history, nightly steps, Apple Pay, meds with Siri, workouts, and more), then follow one short step at a time with a progress bar; One private link replaces the token header and the date step: create it with a tap, copy it once, paste it into the Shortcut's URL; the link can only add data, never read it; Built-in Test step watches for your Shortcut's data, confirms it ('We got it: 8,420 steps') and imports it automatically; a sample button checks the link without building a Shortcut; Shortcut data without a date is filed under the local day it was sent (mobile and desktop pull), not the day it was pulled or the UTC day; Status card at the top shows setup and waiting items; the old token list, classic guides and FAQ moved under a technical reference that opens by default in Advanced and Analyst modes; Optional ready-made iCloud Shortcut slots are in place and stay hidden until generic links are added (`Life_Ledger_Server v6.9.0`).
- **`v8.10.0`** — Mobile Home: the Settings tile now opens Settings directly instead of the whole More screen; Mobile More: Settings is its own app tile at the top; the old System & Settings group is gone and Help, Updates and Admin sit in a footer; More search also finds individual settings; Mobile Settings page: a Most used group first, then iPhone & Automations (Shortcuts, widget, bank sync) with plain-language descriptions; Advanced & Developer settings stay tucked away unless Advanced detail is on (still found by search) (`Life_Ledger_Server v6.8.0`).
- **`v8.9.0`** — Clicking a Disc Golf round in the Social feed (yours or a friend's, desktop and mobile) now shows the whole round: course info with layout, weather, wind and format, a per-player breakdown (score, +/-, aces, birdies, pars, bogeys, doubles, OB), the scorecard with Out/In and +/-, round highlights, a score breakdown, a score-to-par line, and shot analytics by disc; Your own rounds in the feed get an Open full round button (desktop) that opens the complete local round with notes and analytics; Sync server: shared round detail now also carries weather, wind, format and per-player OB (older clients and servers still work; private round notes are never shared) (`Life_Ledger_Server v6.7.0`).
- **`v8.8.0`** — Vehicles: new Log Past Service (desktop + mobile): record work from the past (e.g. CVT fluid 15,000 miles ago, oil 3 months ago) and the matching maintenance item resets its next-due from that point; only newer services update an item, so back-filling never makes it look more overdue, and your car's odometer is never lowered; Maintenance forms and Check Off accept 'N months/miles ago'; mobile Done now asks for date and mileage and shows service history; Vehicles is now car-only: the Upkeep & Home tab moved out; Home Upkeep lives in Routines as a Home upkeep tab (standalone page when Routines is off) on desktop and mobile, toggled by the Home Upkeep section; One-time migration moves car-looking upkeep items (car wash, tires, oil...) into vehicle maintenance with a backup and a Put them back button; items that can't be matched to one car stay put (`Life_Ledger_Server v6.6.0`).
- **`v8.7.0`** — Daily Check-In (Wrap-up): Basic/Simple get a guided step-by-step flow with autosave and a done screen; Advanced/Analyst get one page with collapsible sections that remember their state; Check-In sections (mood, energy, sleep, water, steps, weight, shift, reflection) can be switched on/off in Settings or Customize; desktop and mobile now share the same setting; hiding never deletes data; Check-In no longer repeats Plan content (bills, assignments); compact Quick log and a link to Plan instead; fixed doubled minus on transaction amounts; Mobile: guided Check-In stepper for Basic/Simple, new Energy field, sections sync with desktop (`Life_Ledger_Server v6.5.0`).
- **`v8.6.0`** — My Day is rebuilt as the Plan half of one Today experience: mode-aware (Basic = a single what-needs-me list, Simple = non-empty cards, Advanced/Analyst = KPIs, paid-early bills and tomorrow previews), empty sections collapse into one 'all clear' line, and a shared Plan | Wrap-up switch connects it with Daily Check-In; Native Reminders (due today/overdue, snoozed ones excluded) now appear in My Day on desktop and phone, controlled by the Integrations hub; gig earnings due also show on desktop; Speed: Life Hub no longer computes My Day twice and loads ~25% faster; My Day stops writing to the database on every page view (early-payment matching now re-runs only when transactions or subscriptions change); Life Hub's Today card now lists your top due items with a Start Wrap-up button; mobile Today tab uses the same reminder rules and shared styling (`Life_Ledger_Server v6.4.0`).
- **`v8.5.1`** — Desktop notes now save automatically ~1s after you stop typing, and are flushed before switching notes/views or closing the window; a status line shows 'Auto-saved ✓'; Mobile notes save as you type (a new note is created on the first keystroke), and closing the editor any way (Done, ✕, Esc, tapping outside) saves and syncs it; Untitled notes get a default title instead of blocking the save (`Life_Ledger_Server v6.3.1`).
- **`v8.5.0`** — New Settings → Integrations hub (desktop) and More → Integrations (mobile): toggle every cross-module feed per destination, with Show everything / Finance-focused / Minimal presets, plain-English descriptions, 'module off' hints and an Advanced/Analyst source × destination grid; Bank transactions can now appear on the desktop Calendar (on by default, matching mobile; hidden from the Planner) and every Calendar layer is now a real toggle that works on desktop and phone; Calendar setup wizard layers (bills, subscriptions, paydays, transactions, shifts, school, workouts) were dead switches; they now control the Calendar; My Day and Reminders feeds are driven by the same shared catalog; synced to the phone; defaults unchanged; no data is ever deleted when a feed is hidden; release.py now validates the integrations catalog before every release (`Life_Ledger_Server v6.3.0`).
- **`v8.4.0`** — Duplicate reminder lists fixed: same-name lists are merged automatically (with a safety backup first), default lists now use fixed ids so devices can never double them, and sync merges collapse duplicates on both desktop and mobile. Creating a list with an existing name is refused.; Reminders now appear on the Calendar (new Reminders filter chip; toggle cal_show_reminders, on by default).; Desktop Reminders: tidier rows with a ⋯ menu (snooze, change icon, delete with confirmation), edit and delete lists, data-mode aware detail (Basic, Simple, Advanced and Analyst), and a narrow-screen layout that shows your reminders before the sidebar.; Mobile Reminders: filter chips (All, Today, Upcoming, Flagged and per list), overdue highlighting, list labels, and List, Repeat and Flag fields in the editor.; Fixed repeating reminders on mobile never creating the next occurrence; completing an overdue repeating reminder now schedules the next future date on desktop and mobile.; Reminders no longer re-run the bank transfer and loan matchers on every page load (throttled to once per 2 minutes). (`Life_Ledger_Server v6.2.0`).
- **`v8.3.0`** — Schema: the app, diagnostics, vault backups and mobile exports now report the real schema version (v31) instead of a hardcoded v28, so sync no longer shows false 'older schema' warnings.; Charts: y-axis labels gain decimals on narrow ranges so ticks like 22.0k-22.4k no longer all read 22k.; Releases: new release.py bumps both repos, changelogs and READMEs, rebundles the PWA, runs checks and pushes. Versioning is now semver (patch = fixes, minor = features, major = schema/sync changes). (`Life_Ledger_Server v6.1.0`).
- **`v8.2.131`** — Maintenance release: `package_pwa.py` auto-detects the sync server folder, removed a duplicate `feature_lockdown_enabled` default (effective default unchanged), refreshed architecture docs, and rebundled the Mobile PWA (`Life_Ledger_Server v6.0.131`).
- **`v8.2.130`** — **Open friends' rounds & runs from the Social feed** (desktop + mobile): scorecard, shot list and a full-screen-capable **GPS map**; new opt-in **Share round detail** privacy toggle (off by default; run routes never shared); **Live Round GPS** now zooms closer to the tee/pin.
- **`v8.2.129`** — Mobile **Disc Golf** Courses/Bag/Stats/Settings cleanup with collapsible cards and a tappable **Par ✎** pill to fix par on any hole in a live round.
- **`v8.2.128`** — Mobile **Disc Golf** Rounds filter sheet + rebuilt compact **Live Round** (sticky header, hole bar, bottom Next/Finish bar, swipe between holes).
- **`v8.2.127`** — Desktop **Settings** overhaul: task-based sidebar, sub-tabs instead of hidden dropdowns, per-tab tips, Developer Mode **Classic Power-User layout** kept.
- **`v8.2.120–126`** — Mobile PWA overhaul (Home, More, Calendar, Check-In, Planner), desktop **Social** full page and **Disc Golf** view-first rounds, E2EE sync fixes.
- **`v8.2.36`** — Removed the Mobile `.slice(0, 30)` cap on **Disc Golf → Rounds** so every round is visible locally, added **`⚠ Partial`** & **`🚫 Excluded`** filter chips on Desktop & Mobile, and badged `Scramble`/`Partial` rounds honestly in Social Hub (`Life_Ledger_Server v6.0.38`).
- **`v8.2.35`** — Fixed wrong **Disc Golf** best/avg scores across **Social Hub Comparisons**, **Leaderboards**, **Courses**, and **People H2H** on Desktop & Mobile (removed `|| scList[0]` friend fallback, excluded scrambles/teams/partial rounds, and separated non-18H from 18H solo stats) (`Life_Ledger_Server v6.0.37`).
- **`v8.2.34`** — Fixed **Link & Send N Rounds** (excludes self, real error/duplicate counts, `👤 Mark Me → "You"`), auto-replaces your name with **`You`** on UDisc CSV imports (solo & scrambles), and added **automatic Social Hub syncing** (`share_auto_publish`, live counts & `Sync Social Profile Now`) (`Life_Ledger_Server v6.0.36`).
- **`v8.2.33`** — Fixed **Edit Home** UI freezes, stuck floating drag ghosts, premature pointer capture, leaked long-press timers, and drop save races on Desktop & Mobile (added global `blur`/`visibilitychange`/`scroll`/`Escape` cleanup) (`Life_Ledger_Server v6.0.35`).
- **`v8.2.32`** — Massive **Social Hub** expansion on Desktop & Mobile (**📰 Feed**, **🌐 Members** with shared **Bags**, **Rounds**, **Runs**, **Shoes & PRs**, **🏆 Leaderboards**, **👥 Friends & Follow Requests**, **Reactions & Comments**, and **16 granular server-enforced privacy controls** + 1-click **Make Everything Private**) (`Life_Ledger_Server v6.0.34`).
- **`v8.2.31`** — Renamed the **Backup** filter tab and disc status label in **Disc Golf → My Bag** to **Extras** on Desktop & Mobile (keeps underlying `status="backup"` unchanged for full compatibility) (`Life_Ledger_Server v6.0.33`).
- **`v8.2.30`** — Fixed Server Admin **Database & Backups** payload mapping on Desktop & Mobile (real WAL/SHM size, host disk free, table row counts, per-user storage, recent objects & error surfacing), added Mobile **🧾 Whitelists** & **Backup Schedule**, and added **Community Courses** / **Auto-import Starter Courses** toggles to both Overview forms (`Life_Ledger_Server v6.0.32`).
- **`v8.2.29`** — Added **Subsidized / Unsubsidized** loan types, future monthly payment start dates / deferment flags, payoff **Balance History Graphs** (`balance_snapshots` recorded on Desktop & Mobile edits with optional As-Of Date), and a no-SQL **Fix Loan & Balance History** editor in **Settings → Advanced & Server** (`Life_Ledger_Server v6.0.31`).
- **`v8.2.28`** — Added strictly opt-in (always OFF by default) **Suck Dick** Easter Egg module right beside **Hunter Tracker** in **Dev Settings** on Desktop & Mobile with a `dih_sucked_count` counter and button sending `"*gulp gulp gulp*"` to your own devices (`Life_Ledger_Server v6.0.30`).
- **`v8.2.27`** — **Edit Home** now lets you move apps between **Home Screen**, **More Apps**, and custom **Apple-style Folders/Groups** (`📁 + Group`, 2×2 mini-icon previews, drag-and-drop zones, and **Placement** dropdown in **Personalize**) on Desktop & Mobile (`Life_Ledger_Server v6.0.29`).
- **`v8.2.26`** — Added **Changelog** to Desktop Home icon screen & Global Search (`Ctrl+K`), fixed stale `v3.8.0` subtitle, and added defensive highlight rendering (`Life_Ledger_Server v6.0.28`).
- **`v8.2.25`** — Added **Force Restart Mobile Clients** button to Desktop **Server Admin → Updates** and Mobile **Server Admin** (Access & Relay Switches + Updates) (`Life_Ledger_Server v6.0.27`).
- **`v8.2.24`** — Fuzzy **auto-assign imported courses by name** on UDisc CSV import + auto-seeded **8 verified starter courses** (Rapid City SD, Sioux Falls/Brandon SD, Casper WY) with real Hole 1 / park GPS pins (ON by default, disablable in **Disc Golf → Settings**) (`Life_Ledger_Server v6.0.26`).
- **`v8.2.23`** — Added **`No weight listed`** checkmark directly below the Weight textbox in Disc Golf My Bag create/edit modals (Desktop & Mobile) (`Life_Ledger_Server v6.0.25`).
- **`v8.2.22`** — Mobile PWA listens for server-triggered **Force Restart Mobile Clients** (`pwa_force_reload_token`) to safely refresh cached app files & Service Worker with zero data loss (`Life_Ledger_Server v6.0.24`).
- **`v8.2.21`** — Fixed **Disc Golf → Courses** Best/Avg/sparkline (Desktop & Mobile) so it never falls back to another player's score (`scores[0]`), team/scramble scores, partial rounds, or 9-hole scores (`Life_Ledger_Server v6.0.23`).
- **`v8.2.20`** — Unified iPhone-style Home icon screen (mode switcher now applies only to data screens) + toggleable, configurable **Home Overview** strip at the top (**ON by default**, Desktop & Mobile) (`Life_Ledger_Server v6.0.22`).
- **`v8.2.19`** — Redesigned **Community Courses** (Desktop & Mobile) into a friendly social-media-style feed with contributor avatars, stat pills, plain-English updates, one clear action button, and tidy `More ▾` options (`Life_Ledger_Server v6.0.21`).
- **`v8.2.18`** — **Auto-sync** and **Theme, Mode & Layout sync** are now **ON by default** across Desktop & Mobile (with opt-out protection preserving local appearance when disabled) (`Life_Ledger_Server v6.0.20`).
- **`v8.2.17`** — Fixed random Windows terminal/PowerShell console pop-ups by adding `CREATE_NO_WINDOW`, `STARTUPINFO` `SW_HIDE`, and `-WindowStyle Hidden` to Windows toast notifications, background CLI/git helpers, Ollama launcher, and self-restart (`Life_Ledger_Server v6.0.19`).
- **`v8.2.16`** — Home Menu **Edit Mode** on Desktop & Mobile: click **`✎ Edit`** or long-press any icon to jiggle, drag-and-drop reorder, hide via top-right red **`×`** (with **`+ Hidden`** restore tray), and open **`🎨 Personalize`** to change names, emojis/custom images, and icon colors (`Life_Ledger_Server v6.0.18`).
- **`v8.2.15`** — Repo-style Shared Server Courses (**Merge Pins**, **Overwrite Local**, **Push Overwrite** with `replace_all: true`), scramble team credit (`A + B` counts for both players), multi-**Me** aliases (`+ Also Me` / `✓ You (Remove)` / `Only Me`), and **`🧹 Cleanup & Dupes`** modal for duplicate rounds & spacing variants (`Life_Ledger_Server v6.0.17`).
- **`v8.2.14`** — Native **macOS** support: `build_macos_dmg.sh` + GitHub Actions CI building Apple Silicon (`arm64`) & Intel (`x64`) `.dmg`/`.zip` apps, Homebrew `python3` detection, writable `Application Support` data dir, macOS Copy/Paste/Quit menu, and Dock `activate` reopen (`Life_Ledger_Server v6.0.16`).
- **`v8.2.13`** — Persistent **Sync pill** visible on **all** Desktop layouts, 1-click **People Merge** (`Tristan` ↔ `Tristan Swezey`), 1-click **Mark as Me** (`POST /api/people/set-me`), and safe `is_me` recipient matching on tag approval (`Life_Ledger_Server v6.0.15`).
- **`v8.2.12`** — Hotfix: hoisted `parTxt()` to module scope in `static/views.js` so Desktop Disc Golf in **Analyst** mode no longer throws `parTxt is not defined`.
- **`v8.2.11`** — Social **Approve All / Decline All** buttons for incoming matches across **Disc Golf** & **Running**, plus opt-in **Auto-Approve Incoming Matches** (`social_auto_approve_matches`, **OFF by default**) (`Life_Ledger_Server v6.0.13`).
- **`v8.2.10`** — Optional **Disc Golf Flight Path & Range Helper** (off by default): first & second flight direction (Turn → Fade), mini SVG flight arc, est. range, `RHBH / LHBH / RHFH / LHFH` mirroring, and `stability_override` support in My Bag & Mobile live-round disc pickers (`Life_Ledger_Server v6.0.12`).
- **`v8.2.9`** — Schema `v31`: allow blank/unlisted or partial flight numbers and weight in Disc Golf **My Bag** (nullable `speed/glide/turn/fade`, clean display, accurate stability/speed charts, no `None` in search) (`Life_Ledger_Server v6.0.11`).
- **`v8.2.8`** — Fixed negative number entry on iOS/Mobile (added `type="text"` + 1-tap `±` sign toggle on Disc Golf **My Bag** Turn/Fade/Stability, Account Current Balance, and Starting Checking; safe `parseSigned()` parsing) (`Life_Ledger_Server v6.0.10`).
- **`v8.2.7`** — Universal typo-tolerant in-page search bars across every Desktop & Mobile module (Disc Golf **My Bag**, **Rounds**, **Courses**, **People**, **PBs**, Running, Accounts, Bills, Goals, Medications, Investments, School, Work, Vehicles, Routines, Workouts, etc.) (`Life_Ledger_Server v6.0.9`).
- **`v8.2.6`** — Smarter typo-tolerant Desktop & Mobile search (instant discovery for `analyst` / `mode toggle` / `scramble` / `bulk link` / `titration` / `whitelists` / `scriptable`), exposed Mobile `Global Detail Depth (Mode)` directly in Module Presets, and removed the redundant **Open Simple Mode Home** button (`Life_Ledger_Server v6.0.8`).
- **`v8.2.5`** — Fixed Mobile PWA infinite update loop (`PWA_VERSION` locked to `APP_VERSION` via `package_pwa.py`, SW unregister + cache-bust reload, `static/index.html` aligned to `v8.2.5` / Schema `v30`, server `no-store` for `index.html`/`sw.js`/`pwa_version.json`) (`Life_Ledger_Server v6.0.7`).
- **`v8.2.4`** — Fixed Mobile Live Round Tee & Pin GPS saving (defined missing `markDirty()` helper, added `localStorage` tee fallback, hole-index capture, double-tap guard & coarse GPS retry) (`Life_Ledger_Server v6.0.6`).
- **`v8.2.3`** — Disc Golf polish: `0` / `0.0` formatted as **`E`** (Even) everywhere across Desktop, Mobile & Community; **18-hole** progression & averages cleanly separated from **9-hole / non-18** layouts (no more fake chart dips) with dedicated summary cards & length filters (`Life_Ledger_Server v6.0.5`).
- **`v8.2.2`** — Revamped Social UX (Desktop & Mobile PWA): cleanly separated **Members & Compare**, **My Privacy Settings** (own account only), **Link Imported Players**, and admin-only **Server Admin** button (`Life_Ledger_Server v6.0.4`).
- **`v8.2.1`** — Fuzzy bulk social account linking (`community.js`, Desktop & Mobile PWA): matches case, spaces, accents, typos & scramble pairs (`Dylan + Tristan`) across all imported & existing rounds, with 1-click **Link & Send** approval workflow (`Life_Ledger_Server v6.0.3`).
- **`v8.2.0`** — Disc Golf Scramble / Doubles mode & UDisc `Player + Player` auto-detection/backfill: formats (Scramble, Alt Shot, Worst Shot, Best Score), Team Builder, Cali rule, hole-by-hole Drive/Approach/Putt attribution, solo PB separation, partner synergy & usage % analytics on Desktop & Mobile PWA (Schema `v30`, `Life_Ledger_Server v6.0.2`).
- **`v8.1.0`** — Advanced medication dose changes & titration engine: `medication_dose_changes`, SVG dose curves, live step override, `∞ Ongoing` maintenance holds, 14-day upcoming changes banner, GLP-1/SSRI templates, plan-aware runout, spacing notes, side-effect ratings, full Mobile PWA parity (`93` core tables, Schema `v29`, `Life_Ledger_Server v6.0.1`).
- **`v8.0.0`** — Major security, data-safety & efficiency audit release: DNS-rebinding/CSRF protection, sandboxed email print & strict HTML sanitizer, token-exfil guards, safe partial backup restore, dead legacy `sync_server/` removed, `92` core + `5` AI tables, Schema `v28` (`Life_Ledger_Server v6.0.0`).
- **`v7.10.7`** — Dedicated **Privacy** section & consolidated **Privacy Center** across Desktop & Mobile (`Life_Ledger_Server v5.7.15`).
- **`v7.10.6`** — **Dynamic Theme-Synced App Icons**, 12-icon library, custom upload, Mobile PWA icons & opt-in **Theme Sync** (`Life_Ledger_Server v5.7.14`).
- **`v7.10.4`–`v7.10.5`** — Built-in **Personal Bug Reporter** (disabled by default; optional corner FAB, telemetry levels, Basic/Advanced, admin push alert) (`Life_Ledger_Server v5.7.12`–`v5.7.13`).
- **`v7.10.3`** — Fixed **Mobile & Closed-App Push Notifications** across all enabled categories + 5-point live diagnostics (`Life_Ledger_Server v5.7.11`).
- **`v7.10.2`** — Toggleable **Global Search Bar & `Ctrl+K` Palette** across 22 SQLite tables (`Life_Ledger_Server v5.7.10`).
- **`v7.10.0`–`v7.10.1`** — **3-Mode Autostart** (`Off / Background / Full App`), **Settings → Widgets** tab, **4 KDE Plasma 6 widgets** (incl. Bottom Bar Strip) & **Windows Rainmeter skins** (`Life_Ledger_Server v5.7.8`–`v5.7.9`).
- **`v7.9.4`–`v7.9.10`** — Opt-in **Server Members & Compare**, **Syllabus Importer & Semester Wizard**, Disc Golf & Running **Social tabs**, **Mobile Mail** promoted to main feature, **OFX/BHFCU parser overhaul** & import batch delete, Dev-only Hunter/Anger cleanup.
- **`v7.7.0`–`v7.9.0`** — Finance-grade **Analyst Mode** across all 20 tabs, **Diet Tracker**, **Daily Check-In meds fix**, and opt-in Desktop **AI Integration**.
- **`v6.10.0`** — Overhauled **Mobile Settings** with always-visible **⚙ Advanced & More Settings** hub & **🧭 Redo Interface Setup** wizard (`Life_Ledger_Server v4.10.0`).
- **`v6.9.1`** — Hotfix for Mobile PWA `applyTheme()` Temporal Dead Zone startup hang (`Life_Ledger_Server v4.9.1`).
- **`v6.9.0`** — Reworked **Household & Shared** hub (top-level sidebar tab, `Solo / Local / Online / Both`, member edit/delete, named item dropdowns), fixed broken Online Account → Household link, plain-English split-bill wording, and Desktop `data-polarity` CSS fix (`Life_Ledger_Server v4.9.0`).
- **`v6.8.0`** — **My Data & Storage** page for ALL users (Desktop + Mobile), Windows silent launcher (`LifeLedger.vbs` / `pythonw`), multi-size `icon.ico`, `AppUserModelID` taskbar pinning, and Windows Git auto-install (`winget`) + guide (`Life_Ledger_Server v4.8.0`).
- **`v6.7.0`** — Per-theme **Light (`☀`) & Dark (`☾`)** modes across every theme + **Windows 11, 10, 8, 7 Aero, Vista Aero, XP Luna & 98 Classic** themes (`Life_Ledger_Server v4.7.0`).
- **`v6.6.0`** — **Vault Online Account Key Linking** (`account_dek`) & **4+ char PINs** with fair brute-force warnings (`Life_Ledger_Server v4.6.0`).
- **`v6.5.0`** — Mobile **Disc Golf Live Round Mode** (multi-player scorecard, stats, resume banner) & optional Dev **GPS distance/pin mapper** (`Life_Ledger_Server v4.5.0`).
- **`v6.4.0`** — **Variable Bills auto-averaging**, Dev-gated `Everything` tab & toggleable **10-min auto-update check** (`Life_Ledger_Server v4.4.0`).
- **`v6.3.0`** — **Universal Form Draft Auto-Save** (24h) & **Credit Monitoring helper** (Dev Beta) (`Life_Ledger_Server v4.3.0`).
- **`v6.2.0`–`v6.2.1`** — Smart type-aware forms, **auto-locking manually edited synced accounts/transactions** (Schema `v27`), and Dev-gated Mobile Mail toggle (`Life_Ledger_Server v4.2.0`–`v4.2.1`).
- **`v6.1.0`–`v6.1.1`** — **Plaid Free Tier** per-user keys (`$0/mo`, 10 banks/person, `/trial-plan` guides) replacing deprecated Teller.io (`Life_Ledger_Server v4.1.0`–`v4.1.1`).

---
---

# Deep Developer Guide

> Technical reference for developers, self-hosters, and contributors.

## Architecture Overview

```text
+--------------------------------------------------------------------+
|  Browser UI (Zero-framework ES6 + CSS Vars)                        |
|  - Desktop: static/index.html, views.js, app.js, charts.js         |
|    (data-mode = depth, data-polarity = light|dark)                 |
|  - Mobile PWA source: mobile/ (bundled to Sync Server pwa/)        |
|    (data-mode = light|dark)                                        |
|  - Client Crypto: Web Crypto API (AES-256-GCM, PBKDF2, HKDF)       |
+-------------------------------+------------------------------------+
                                | HTTP JSON (127.0.0.1:8742)
                                v
+--------------------------------------------------------------------+
|  Python Backend (Stdlib ThreadingHTTPServer)                       |
|  - backend/server.py  (/api/* endpoints, zero pip deps)            |
|  - backend/db.py      (SQLite WAL, 93 core tables, Schema v31)     |
|  - Modular services:  analytics, gig_platforms, plaid_sync,        |
|    teller_sync (legacy), transfer_matcher, importer, stride_import,|
|    k401_import, udisc, gps, ical, garmin, prices, email_client,    |
|    joint, locks, lockdown, sync_local, shopping, subscriptions,    |
|    auto_backup, autostart, notifier, storage, git_updater, updater,|
|    search, bug_reports, app_icons, kde_widget, smart_detectors     |
+-------------------------------+------------------------------------+
                                | Optional HTTPS Relay (ciphertext only)
                                v
+--------------------------------------------------------------------+
|  Companion Repo: Life_Ledger_Server (v6.0.x, pairs 8.2.x)         |
|  - Opaque AES-256-GCM blobs, wrapped DEKs, metadata-only Admin     |
|  - Stateless optional Plaid (per-user/shared), Mail & legacy relays|
+--------------------------------------------------------------------+
```

## Directory Layout

- `app.py` — Entry point (`--no-browser`, port binding, Windows `CREATE_NO_WINDOW`, auto-backup, Plaid/legacy bank sync & notification schedulers).
- `run.bat`, `run.sh` (root) and `scripts/LifeLedger.vbs`, `scripts/Create Shortcut (Windows).bat`, `scripts/install-shortcut.sh` — Cross-platform silent launchers & taskbar shortcut creators (`System.AppUserModel.ID = "com.lifeledger.app"`).
- `backend/` — Pure Python stdlib modules (zero pip dependencies):
  - `db.py` — `APP_VERSION` (currently `"8.2.131"`), `93` core SQLite tables + `5` lazy opt-in AI tables (WAL mode, Schema `v31` with `disc_golf_rounds` scramble fields, `medication_plans`, `medication_dose_changes`, `accounts.balance_locked`, `transactions.manual_override`, `bug_reports`), `DEFAULT_SETTINGS` (`theme_mode`, `household_mode`, `bug_reporter_enabled="false"`, etc.), safe additive migrations.
  - `server.py` — HTTP routing, JSON API, static serving, strict input validation.
  - `joint.py` — Household members (`add_member`, `update_member`, `delete_member`), `list_records_for_table`, ownership/split scopes, and `compute_joint_summary` (with enriched `record_label`).
  - `git_updater.py` & `updater.py` — Smart Windows Git path discovery, `install_git_cli()` (`winget`), multi-branch switching/rollback, Direct Cloud ZIP & drop-in ZIP updates.
  - `plaid_sync.py`, `teller_sync.py` *(legacy)* & `transfer_matcher.py` — Plaid Free Tier per-user keys, cursor `/transactions/sync`, manual-override protection, and ±4d transfer/CC-payment matching.
  - `gig_platforms.py`, `analytics.py`, `subscriptions.py` (`is_variable` auto-averaging), `storage.py`, `locks.py`, `lockdown.py`, `sync_local.py`, `email_client.py`, `notifier.py`, `auto_backup.py`, `autostart.py`, `shortcuts.py`, `importer.py`, `stride_import.py`, `k401_import.py`, `udisc.py`, `gps.py`, `ical.py`, `garmin.py`, `prices.py`, `category_packs.py`, `changelog.py`.
- `static/` — Desktop web shell (`index.html`, `styles.css`, `views.js`, `app.js`, `charts.js`, `sync_crypto.js`, `vault_crypto.js`, `mail_crypto.js`, `device_key_store.js`, `service-worker.js`).
- `mobile/` — Source of truth for the Mobile PWA (`app.js`, `styles.css`, `index.html`, `starter.js`, `importers.js`, `analytics.js` incl. `renderDataStoragePage`, `pwa_store.js`, `sw.js`).
- `electron/` — Zero-dependency Electron wrapper (`main.js`, `package.json`, multi-resolution `icon.ico` with 7 entries `16..256`).
- `package_pwa.py` — Bundles `mobile/` + `static/*_crypto.js` → `../life_ledger_server/pwa/` (auto-detected) (`pwa_version.json`).
- `package_clean.py` — Builds `lifeledger-portable.zip` strictly excluding `data/`, `*.db`, `.env`, `dist/`, and stray caches.

## Security & Crypto Design

- **Zero-Knowledge Sync (`sync_crypto.js`):** Plaintext passwords never leave the client.
  - **Mode B (Two-Password):** Separate server password + local Master Passphrase (`PBKDF2-SHA256`, 310k iters) wrapping a random 256-bit DEK.
  - **Mode A (Single-Password):** Client derives `master_key` (`PBKDF2-SHA256`), then uses `HKDF-SHA256` domain separation to split `auth_hash` (sent to server and re-hashed at rest) from RAM-only `vault_key` (unwraps `encrypted_dek_by_passkey`).
  - **Recovery:** Client-generated 32-character Recovery Key (160-bit unambiguous alphabet; legacy 16–24 word phrases supported) wraps `encrypted_dek_by_recovery`.
- **Mode-Aware Vault & Lockdown Ledger (`lockdown.py` + `vault_crypto.js`):**
  - Supports `"secret_kind": "account_dek"` / `"key_source": "account_dek"` (encrypts directly with RAM-only Online Account DEK, `kdf_iterations: 0`) and `"passphrase"` (PBKDF2-SHA256 210k iters; `4+` char PINs permitted with explicit UI warning).
- **Non-Extractable Key Handles (`device_key_store.js`):** Opt-in *"Keep me signed in"* stores only `extractable: false` Web Crypto `CryptoKey` handles in IndexedDB.
- **Local-Only Secrets:** Sync bearer tokens (`data/sync_local.json`) and bank sync credentials (`0600`) never enter SQLite, cloud sync snapshots, or browser JS.

## Local Development, Testing & Packaging

**Never test against your real `data/` directory!** Always point `LIFELEDGER_DATA_DIR` to a temp folder:

```bash
# Run isolated dev server
LIFELEDGER_DATA_DIR=/tmp/ll_dev python3 app.py --no-browser

# Syntax check backend + frontend
python3 -m py_compile backend/*.py app.py
node --check static/app.js && node --check static/views.js && node --check mobile/app.js && node --check mobile/analytics.js && node --check electron/main.js

# Re-bundle Mobile PWA into companion server repo
python3 package_pwa.py

# Build clean shareable ZIP (excludes data/, *.db, .env)
python3 package_clean.py
```

## CI / Release Workflow

`.github/workflows/build-release.yml` runs on any `v*` tag push or manual dispatch:
1. **`build-portable-zip`** *(required)* — runs `python3 package_clean.py` and uploads `lifeledger-portable.zip`.
2. **`build-linux-installers` & `build-windows-installer`** *(optional, `continue-on-error: true`)* — builds AppImage, `.deb`, Arch `.pkg.tar.zst`, and NSIS `.exe` when runners succeed without blocking releases.
3. **`publish-release`** — publishes all available assets to the GitHub Release.
