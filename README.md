# LifeLedger (`v5.4.0`)

> **Disclaimer:** This is a personal project built for fun and everyday use for myself and friends. Artificial intelligence was used during development. It is completely free, local-first, and zero-dependency — your data stays on your own computer unless you opt in to self-hosted encrypted sync.

**Current Version:** `v5.4.0` (Database Schema `v26`, `69+` SQLite tables)  
**Optional Sync Server & iPhone App:** **[LifeLedger Sync Server (`github.com/dylabp/Life_Ledger_Server`)](https://github.com/dylabp/Life_Ledger_Server)** (`v3.3.0`, bundles Mobile PWA `v5.4.0`)

---

## What Is LifeLedger?

LifeLedger is an **all-in-one, local-first personal finance & life hub** that runs completely on your PC or Linux computer with **no subscriptions, no cloud tracking, and no accounts required**.

- **Start easy, grow when ready:** Opens in **Basic** mode (clean and approachable). Switch anytime to **Simple** (big kid-friendly tiles), **Advanced** (full fields & controls), or **Analyst** (every chart, ratio & projection).
- **Turn off anything you don't use:** Open **Settings → General & Hub** (**Master Control Center**) to pick a preset (**Everything On**, **Finance Only**, **Everyday Life**, **Student + Finance**, **Private Local Only**) or toggle any of the **36 modules & platform features** ON/OFF instantly — **zero data is ever deleted**.
- **Make it look like yours:** 20+ built-in themes (**Clean Dark**, **Clean Light**, **Robinhood OLED**, **Apple Frosted**, **Vista Aero**, **Catppuccin**, **Nord**, **Tokyo Night**, and more) plus layout presets and a custom theme editor.

---

## Quick Start — Portable ZIP *(Recommended)*

The **Portable ZIP** (`lifeledger-portable.zip`) is the easiest, cleanest, and most reliable way to run LifeLedger — no fragile installer needed, and your personal `data/` folder stays safely inside the app folder so backing up or moving computers is just copying one folder.

### Requirements
- **Python 3.10+** (standard library only — **zero `pip install` needed!**)
  - Windows: install from [python.org](https://www.python.org/downloads/) (check **"Add Python to PATH"**).
  - Linux (CachyOS / Arch / Ubuntu / Fedora): Python 3 is almost always pre-installed.

### 3-Step Install
1. **Download** `lifeledger-portable.zip` from the [GitHub Releases page](https://github.com/dylabp/Finance_manager/releases) *(or directly from the repo root)*.
2. **Unzip** it anywhere permanent (e.g., `C:\LifeLedger` on Windows or `~/LifeLedger` on Linux).
3. **Launch it:**
   - **Windows:** Double-click `run-windows.bat` *(or run `python app.py` in the folder)*.
   - **Linux (Ubuntu / Debian / CachyOS / Arch):** Run `./run-linux.sh` *(or `python3 app.py`)*.
   - Your browser opens automatically at `http://127.0.0.1:8742`!

> **Optional Desktop Window / Installers:** Native Linux (`.AppImage` / `.deb` / `.pkg.tar.zst`) and Windows (`.exe`) builds are still generated as **optional** release artifacts when GitHub Actions runners succeed, and `electron/` lets developers launch a native window. The **Portable ZIP** above is always the primary, guaranteed-working method.

### First Launch & Starting Fresh
- Sample data lets you explore safely first. Click **Start fresh** at the bottom-left anytime to permanently remove sample data, pick starter categories (**Clean Slate**, **Basic**, **Advanced**, **Max Power**), and import existing CSV/JSON backups.
- To back up your entire life database, click **Export Backup (.json)** in the sidebar (or configure **Settings → Backups** for automatic local backups).

---

## What's Included

| Area | Highlights |
|---|---|
| **Daily Hub** | Life Hub Overview, My Day, Daily Check-In (Morning / Midday / Evening / Split schedules + smart *Sleep — last night* label), Planner, Master Calendar, Reminders, Routines, Shopping List, Notes |
| **Finance & Wealth** | Accounts & Debts (checking, savings, credit cards, Pay-in-4, loans), Transactions + Transfers, Subscriptions & Bills, Savings Goals, Credit Monitoring, IRAs & Stocks, **401(k) & Retirement** |
| **Work & Taxes** | Multiple Jobs & Paystubs, Work Schedule + PTO/Time Off, **Walmart Spark / Gig Tracker**, **Tax Center & Estimator** (with Tax Season indicator) |
| **School & Life** | School Semesters, Assignments, Vehicles & Odometer/Maintenance, Home Upkeep & Appointments |
| **Health & Hobbies** | Medications (Apple Health-style daily/PRN/one-time + refills), Wellness & Workouts, **Running Log** (offline GPX/TCX/Garmin, splits, PBs, shoes), **Disc Golf** (courses, bag, UDisc import, scorecards) |
| **Household & Joint** | Multiple local household members with customizable per-module owner/split assignment (**Jobs**, **Accounts**, **Transactions**, **Subscriptions**, etc.) + optional E2EE Linked Accounts |
| **Security & Sync** | **Safe & Vault**, **Passwords**, **Lockdown Ledger**, **Protected Data**, **Two-Mode E2EE Cloud Sync** (Single-Password or Two-Password mode, 32-char Recovery Key, TOTP/Email OTP 2FA, 8 backup codes, Email Reset & Wipe/Reset Vault) + **iPhone PWA** (with dedicated Mobile Display Layout setting) |
| **Imports & Integrations** | **Automatic Bank Sync (Teller.io — Basic & Advanced)**, Bank CSV/OFX/QFX/JSON, **Stride Mileage / Spark CSV**, **401(k) CSV/JSON**, **UDisc CSV**, **GPX / TCX**, **iCal `.ics` feeds**, optional **Garmin**, optional **Desktop & Mobile Mail (IMAP/SMTP read & send; stateless TLS-only relay for Mobile)** |

---

## Automatic Bank Sync (Teller.io) — Easy 3-Step Setup

Open **Settings → Bank Sync (Teller.io)** (starts in **Basic** mode for zero-experience setup; flip **Advanced Setup** for full controls):

1. **Choose how to connect (one-time):**
   - **Mode B — Easy Setup / Stateless Proxy (easiest for friends):** Pick your home/friend's **[LifeLedger Sync Server](https://github.com/dylabp/Life_Ledger_Server)** that has Teller configured. Zero developer files needed on your computer.
   - **Mode A — Strict E2EE / Direct (default, most private):** Create a free account at `teller.io`, add an application, copy your **Application ID** (`app_...`), and download `certificate.pem` + `private_key.pem`. Paste those file paths under **Advanced Setup → Mode A** and click **Save**.
2. **Click `＋ Add a Bank`:** Sign in directly inside Teller's secure window (LifeLedger **never** sees or stores your bank password).
3. **Click `+ Add Missing` (or `Edit`):** Automatically creates checking/savings/credit-card accounts in LifeLedger and maps them cleanly. Click **Edit** on any bank later to rename it, toggle accounts, refresh live balances, reconnect after 2FA, or disconnect.

- **Deduplication & Pending:** Overlapping pulls never duplicate rows (`(account_id, external_id)`), and `pending` charges update to `posted` in place.
- **Automatic Transfer & CC Payment Matching:** Checking outflows and credit-card payments (±4 days, opposite sign) automatically link as **`⇄ Transfer`** and are excluded from spending/income/budget totals while staying visible in your ledger and account balances.
- **Privacy:** Teller `access_token` values and cert paths stay strictly local (`data/teller_local.json` with `0600` + local-only SQLite tables) and are **never** included in cloud sync or JSON backups.

---

## Updating Safely

1. Open **Settings → Updates** inside LifeLedger.
2. You can update directly from GitHub (`main` stable or beta branches), switch versions, or drop a new `lifeledger-portable.zip` into the Legacy Drop-In Updater.
3. **Your `data/` folder, SQLite database, and backups are never overwritten.**

---

## Frequently Asked Questions

- **Does my data leave my computer?** No. Everything lives in local SQLite (`data/pulse_finance.db`). Cloud Sync, Mail, Stock Prices, Garmin, and Calendar Feeds are all 100% opt-in.
- **What if I forget my Sync or Vault passphrase?** LifeLedger uses zero-knowledge encryption — there is no backdoor or reset. Save your **32-character Recovery Key** (legacy 24-word phrases still work) offline when setting up E2EE Sync. Email password resets restore server login only and cannot decrypt your vault without your Recovery Key (or you can choose **Wipe & Reset Vault** to archive old data and start fresh).
- **Can I use it just on my iPhone?** Yes! Deploy **[LifeLedger Sync Server v3.2.0](https://github.com/dylabp/Life_Ledger_Server)** and open `/m/` in Safari → **Share → Add to Home Screen**. Export **iPhone Alarms (`.ics`)** in **More → Settings → Check-In & Notifications** for reliable Lock Screen & Apple Watch reminders.

---

## Security & Privacy Risks *(Please Read)*
- **Local-Only Desktop Mode:** Lowest risk — zero external server connections. Keep regular backups of your `data/` folder.
- **Cloud E2EE Sync / Mobile PWA:** Your data is **ALWAYS encrypted on-device (AES-256-GCM)** before upload, whether you know the server admin or not. However, the server can still see **metadata** (username, IP address, timestamps, device names, blob size), and whoever controls the server serves the Mobile web app files.
- **Bank Sync Mode B (Stateless Proxy):** Easier setup using the host's Teller certificate; no bank passwords or access tokens are stored or logged on the server, though transaction JSON passes through server RAM during sync. Use **Mode A (Direct mTLS)** if you want strictly zero-knowledge bank sync.
- **Keep Me Signed In (90 days):** Convenient, but anyone holding your unlocked phone or computer stays signed in until you sign out or revoke the session.
- **Lost Passphrase + Recovery Key:** Zero-knowledge encryption means nobody (including the server admin) can recover your data without one of them.
- **Developer Mode / Custom CSS / Muted Updates:** Experimental tools can corrupt data, custom CSS can hide buttons, and muting update pop-ups can delay security fixes.
- **Biometric Lock Off:** Without Face ID / Touch ID enabled on Mobile, anyone using your unlocked phone can view your data.

---

## Release History (Recent)

Open the **Changelog** tab inside the app for the complete history (filterable by **All / Releases / Betas**).

- **`v4.9.0` (Current)** — **On-demand GitHub Sample Data Packs** (6 niches in Dev Mode — never auto-downloaded) & **Complete Mobile Parity** (**7-Day Planner, Work & Spark, School, Vehicles, Investments/401k/Credit**) (`Life_Ledger_Server v2.9.0`).
- **`v4.8.0`** — **Mobile Calendar tab**, permanent **delegated touch-safe Settings clicks** (zero dead taps during background re-renders), paired with `Life_Ledger_Server v2.8.0` (Public Sign-Up toggle + Max Users cap).
- **`v4.7.1`** — Red Active Risks summary card & inline risk warnings.
- **`v4.6.0`** — **Slate Indigo & Warm Sand themes**, Coffee & Pets starter categories/rules, **password-verified Recovery Key rotation**, **password-gated Sync Conflict diff**, and **Mobile Settings/Notifications touch fix** (`Life_Ledger_Server v2.6.0`).
- **`v4.5.0`** — Unified Daily Check-In w/ auto med-time alerts, Mobile launch update pop-up & Settings de-duplication.
- **`v4.4.0`** — **Mobile Help & Import Guides**, expanded **Advanced Preferences** (default tab, currency, compact numbers, privacy mask, sync toggles), honest **External Server & E2EE Privacy Notices** across Mobile & Desktop, and `sw.js` Web Push handler + closed-app push guide (`Life_Ledger_Server v2.4.0`).
- **`v4.3.0`** — **Ultra-Customizable Mobile Notifications** (Delivery Style, Quiet Hours w/ security bypass, priority filter, 8 category toggles, haptic toggle, Server Alert polling & Reset Defaults), paired with `Life_Ledger_Server v2.3.0`.
- **`v4.2.0`** — **Apple Health–Style Wellness Summary** (Sleep, Hydration, Steps, Body, Mood & **only Medications Due Today**), Mobile med-log sync fix, and full **6-group sidebar reorganization** across Desktop & Mobile.
- **`v4.1.0`** — **First-Class Workouts & Running Hub**: unburied **Workouts** from Wellness and added `fitness_nav_mode` (**Combined** default, **Separate**, **Workouts Only**, **Running Only**) on both Desktop & Mobile.
- **`v4.0.0`** — **Final Milestone Release**: Expanded **Master Control Center** (all 36 features + 5 one-click presets), hardened CSV/OFX/401(k)/GPX/TCX importers, neutral **Clean Dark** default (with **Robinhood OLED** right alongside), guaranteed Portable ZIP release workflow, complete User + Developer README, paired with `Life_Ledger_Server v2.0.0`.
- **`v3.20.0`** — Custom Check-In schedules (Morning/Midday/Evening/Split), smart *Sleep — last night* label, and Mobile/iOS notifications + `.ics` alarm export.
- **`v3.19.0`** — Mobile navigation rescue (sticky `‹ Back` on every off-bar page, sticky `× Close` on every sheet), safe Transaction Edit/Delete sheet, `getPref` fix, 12 clean focus presets, clean theme switching.
- **`v3.18.0`** — Master feature switches, Jobs/Accounts/Transactions household owner dropdowns, Linked Accounts moved out of Developer Mode, non-blocking version/schema mismatch warnings.
- **`v3.17.0`** — Prominent Mobile Daily Check-In hero card, configurable Spark reminder, opt-in local email cache (`mail_cache`, Schema `v25`).
- **`v3.16.0`** — Universal Household & Joint Accounts (23 modules + split math) & Linked Sync Accounts.

---
---

# Deep Developer Guide

> Everything below is for developers, self-hosters, and contributors inspecting or extending LifeLedger.

## Architecture Overview

```text
+-------------------------------------------------------------------+
|  Browser UI (Zero-framework ES6 + CSS Vars)                       |
|  - Desktop: static/index.html, views.js, app.js, charts.js        |
|  - Mobile PWA source: mobile/ (bundled to Sync Server pwa/)       |
|  - Client Crypto: Web Crypto API (AES-256-GCM, PBKDF2-SHA256)     |
+------------------------------+------------------------------------+
                               | HTTP JSON (127.0.0.1:8742)
                               v
+-------------------------------------------------------------------+
|  Python Backend (Stdlib ThreadingHTTPServer)                      |
|  - backend/server.py  (84 GET / 133 POST / 5 PUT routes)          |
|  - backend/db.py      (SQLite WAL, Schema v25, 69 tables)         |
|  - Modular services:  analytics, importer, stride_import,         |
|    k401_import, udisc, gps, ical, garmin, prices, email_client,   |
|    joint, locks, lockdown, sync_local, shopping, subscriptions,   |
|    auto_backup, autostart, notifier, storage, git_updater         |
+------------------------------+------------------------------------+
                               | Optional HTTPS Relay (ciphertext only)
                               v
+-------------------------------------------------------------------+
|  Companion Repo: Life_Ledger_Server (v2.0.0)                      |
|  - Opaque AES-256-GCM blobs, wrapped DEKs, metadata-only Admin    |
|  - Hosts bundled Mobile PWA (/m/)                                 |
+-------------------------------------------------------------------+
```

## Directory Layout

- `app.py` — Entry point (`--no-browser`, port binding, graceful startup/shutdown, auto-backup & notification threads).
- `backend/` — Pure Python stdlib modules (zero third-party pip packages):
  - `db.py` — Schema `v25` (`69` SQLite tables), `DEFAULT_SETTINGS` (`176` keys), `BACKUP_TABLES` (1:1 match with all `69` tables), export/restore.
  - `server.py` — HTTP routing, JSON API, static serving, strict input parsing.
  - `analytics.py` — Overview, My Day, Daily Check-In, Taxes, 401(k), Credit, Running, Disc Golf, Analyst telemetry.
  - `importer.py` — Smart CSV/TSV/OFX/QFX/JSON importer (header auto-detection, bank preamble skipping, `strict_parse_date` invalid footer skipping, merchant cleanup, rule engine, SHA-256 dedupe hashes).
  - `stride_import.py` — Stride Mileage Tracker & Spark earnings CSV aggregator (Mon–Sun buckets).
  - `k401_import.py` — Fidelity/Vanguard/Schwab/Empower/generic CSV & JSON parser.
  - `udisc.py`, `gps.py`, `ical.py`, `garmin.py`, `prices.py` — Hobby & external integrations (with clean `ValueError` guards for corrupt XML/JSON).
  - `joint.py` — `household_members` & `joint_scopes` across `24` modules (including `jobs`).
  - `locks.py` — `record_locks` overwrite protection (record, date, and table locks).
  - `lockdown.py` — Selective at-rest encryption for chosen scopes.
  - `sync_local.py` — Local sync config (`token` never returned to browser), `/api/sync/relay`, non-blocking `schema_version` mismatch warnings in `apply_remote_snapshot()`.
  - `email_client.py` — Live IMAP/SMTP client with optional `mail_cache` (strictly OFF by default, excluded from cloud sync snapshots).
  - `auto_backup.py`, `autostart.py`, `notifier.py`, `git_updater.py`, `updater.py`, `shortcuts.py`, `storage.py`, `category_packs.py`, `changelog.py`.
- `static/` — Desktop web shell (`index.html`, `styles.css`, `views.js`, `app.js`, `charts.js`, `sync_crypto.js`, `vault_crypto.js`, `mail_crypto.js`, `device_key_store.js`, `service-worker.js`).
- `mobile/` — Source of truth for the zero-knowledge Mobile PWA (`app.js`, `styles.css`, `index.html`, `starter.js`, `importers.js`, `analytics.js`, `pwa_store.js`, `sw.js`).
- `electron/` — Optional desktop wrapper with taskbar icon/WM_CLASS support.
- `installers/` — Optional AppImage, `.deb`, Arch `.pkg.tar.zst`, and NSIS scripts.
- `package_pwa.py` — Bundles `mobile/` → `../lifeledger-sync-server/pwa/` and generates `pwa_version.json`.
- `package_clean.py` — Builds `lifeledger-portable.zip` strictly excluding `data/`, `*.db`, `.env`, `dist/`, and `__pycache__`.

## Security & Privacy Design

- **Zero-Knowledge Sync (`sync_crypto.js`):** Passphrase never leaves client. `PBKDF2-SHA256` wraps a random 256-bit DEK; snapshots encrypt client-side via `AES-256-GCM` with authenticated AAD (`user_id`, `blob_type`, `key_epoch`, `rev`). Recovery uses a 24-word key wrapping the same DEK.
- **Remember Key Handles (`device_key_store.js`):** Stores non-extractable (`extractable: false`) Web Crypto `CryptoKey` handles in IndexedDB when opted in.
- **Safe Vault & Passwords (`vault_crypto.js`):** Uses a separate Vault passphrase independent of Sync.
- **Local-Only Tokens:** `sync_local.py` stores the sync bearer token strictly on disk in `data/` and proxies authenticated requests via `POST /api/sync/relay` so JS never reads raw bearer tokens.
- **Graceful Version/Schema Skew:** `restore_full_backup()` intersects incoming columns with `PRAGMA table_info(tbl)` and silently skips unknown future tables. `apply_remote_snapshot()` emits non-blocking `warnings` whenever `schema_version != 25`.

## Key API Conventions

- Base URL: `http://127.0.0.1:8742`
- `/api/meta` — Bootstrap payload (`app_version`, `schema_version`, `settings`, `categories`, `joint_members`, `joint_scopes_map`, check-in/tax/lockdown/mail telemetry).
- `/api/settings` (`GET`, `PUT`) — Key-value settings (`DEFAULT_SETTINGS`).
- `/api/accounts`, `/api/transactions`, `/api/transfers`, `/api/jobs`, `/api/subscriptions`, `/api/goals`, `/api/reminders`, `/api/routines`, `/api/shopping/*`, `/api/medications/*`, `/api/joint/*`, `/api/locks/*`.
- `/api/import/preview` & `/api/import/commit` (bank/CSV/OFX/JSON), `/api/spark/stride/*`, `/api/401k/import/*`, `/api/disc-golf/import-udisc`, `/api/running/import-gps`, `/api/calendar/feeds/*`.
- `/api/sync/config`, `/api/sync/relay`, `/api/sync/export-snapshot`, `/api/sync/apply-snapshot`.
- `/api/export/backup.json`, `/api/export/transactions.csv`, `/api/export/401k.csv`.
- `/api/email/cache` & `POST /api/email/local-cache/clear` (SQLite cache) vs `POST /api/email/cache/clear` (RAM cache).

## Local Development, Testing & Packaging

**Never test against your real `data/` directory!** Always point `LIFELEDGER_DATA_DIR` to a temp folder:

```bash
# Run isolated dev server
LIFELEDGER_DATA_DIR=/tmp/ll_dev python3 app.py --no-browser

# Syntax check backend + frontend
python3 -m py_compile backend/*.py app.py
node --check static/app.js && node --check static/views.js && node --check mobile/app.js && node --check mobile/starter.js && node --check mobile/importers.js

# Re-bundle Mobile PWA into companion server repo
python3 package_pwa.py

# Build clean shareable ZIP (excludes data/, *.db, .env)
python3 package_clean.py
```

## CI / Release Workflow

`.github/workflows/build-release.yml` runs on any `v*` tag push or manual dispatch:
1. **`build-portable-zip`** *(required)* — runs `python3 package_clean.py` and uploads `lifeledger-portable.zip`.
2. **`build-linux-installers` & `build-windows-installer`** *(optional, `continue-on-error: true`)* — builds AppImage, `.deb`, Arch `.pkg.tar.zst`, and NSIS `.exe` when runners succeed without ever blocking release publishing.
3. **`publish-release`** — runs whenever `build-portable-zip` succeeds and attaches all available assets to the GitHub Release.
