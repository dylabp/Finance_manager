# LifeLedger (`v6.10.0`)

> **Disclaimer:** This is a personal project built for fun and everyday use for myself and friends. Artificial intelligence was used during development. It is completely free, local-first, and zero-dependency — your data stays on your own computer unless you opt in to self-hosted encrypted sync.

**Current Version:** `v6.10.0` (`73` SQLite tables, Schema `v27`)  
**Optional Sync Server & iPhone App:** **[LifeLedger Sync Server (`github.com/dylabp/Life_Ledger_Server`)](https://github.com/dylabp/Life_Ledger_Server)** (`v4.10.0`, bundles Mobile PWA `v6.10.0`)

---

## What Is LifeLedger?

LifeLedger is an **all-in-one, local-first personal finance & life hub** that runs completely on your PC or Linux computer with **no subscriptions, no cloud tracking, and no accounts required**.

- **Start easy, grow when ready:** Opens in **Basic** mode. Switch anytime to **Simple** (big tiles), **Advanced** (full fields & controls), or **Analyst** (every chart, ratio & projection).
- **Turn off anything you don't use:** Open **Settings → General & Hub** (**Master Control Center**) to pick a preset (**Everything On**, **Finance Only**, **Everyday Life**, **Student + Finance**, **Private Local Only**) or toggle any of the **36+ modules** ON/OFF instantly — **zero data is ever deleted**.
- **Make it yours:** 26+ built-in themes (**Clean**, **Robinhood**, **Apple Frosted**, **Catppuccin**, **Nord**, **Tokyo Night**, **Dracula**, **Gruvbox**, **Solarized**, and **Windows 11 / 10 / 8 / 7 / Vista / XP / 98**), each with **both Light & Dark modes** (flip any theme via its inline ☀/☾ switch, clicking the active card, or the topbar toggle), custom colors/CSS, layout presets, and an independent **Mobile Display Layout** setting on phones.

---

## Quick Start — Portable ZIP *(Recommended)*

The **Portable ZIP** (`lifeledger-portable.zip`) is the easiest and most reliable way to run LifeLedger. Your personal `data/` folder lives right inside the app folder, so backing up or moving computers is just copying one folder.

### Requirements
- **Python 3.10+** (standard library only — **zero `pip install` needed!**)
  - **Windows:** Install from [python.org](https://www.python.org/downloads/) (check **"Add Python to PATH"**).
  - **Linux (CachyOS / Arch / Ubuntu / Fedora):** Python 3 is almost always pre-installed.

### 3-Step Install
1. **Download** `lifeledger-portable.zip` from **[Releases](https://github.com/dylabp/Finance_manager/releases)** *(or directly from the repo root)*.
2. **Unzip** it anywhere permanent (e.g., `C:\LifeLedger` on Windows or `~/LifeLedger` on Linux).
3. **Launch it:**
   - **Windows:** Double-click `run.bat` *(or run `python app.py` in the folder)*.
   - **Linux:** Run `./run.sh` *(or `python3 app.py`)*.
   - Your browser opens automatically at `http://127.0.0.1:8742`!

> **Optional Desktop Window / Installers:** Native Linux (`.AppImage` / `.deb` / `.pkg.tar.zst`) and Windows (`.exe`) artifacts are built opportunistically in GitHub Actions, and `electron/` can launch a standalone window. The **Portable ZIP** is always the primary, guaranteed-working method.

### First Launch & Starting Fresh
- Sample data lets you explore safely first. Click **Start fresh** at the bottom-left anytime to remove sample data, pick starter categories (**Clean Slate**, **Basic**, **Advanced**, **Max Power**), and import existing CSV/JSON backups.
- Back up everything via **Export Backup (.json)** in the sidebar, or turn on automatic local snapshots in **Settings → Backups**.

---

## What's Included

| Area | Highlights |
|---|---|
| **Daily Hub** | Life Hub Overview, My Day, Daily Check-In (Morning / Midday / Evening / Split schedules + auto med-time check-ins), 7-Day Planner, Master Calendar, Reminders, Routines, Shopping List, Notes |
| **Finance & Wealth** | Accounts & Debts (checking, savings, credit cards, Pay-in-4, loans), Transactions + automatic Transfers, Subscriptions & Bills, Savings Goals, Credit Monitoring, IRAs & Stocks, **401(k) & Retirement** |
| **Work, Gig & Taxes** | Multiple Jobs & Paystubs, Work Schedule + PTO/Time Off, **Multi-Platform Gig Work Presets** (**Walmart Spark** default, **DoorDash**, **Instacart**, **Uber Eats**, **Uber**, **Lyft**, **Grubhub**, **Amazon Flex**, **Shipt**, **Stride**, + custom platforms with per-platform Daily / Weekly / Custom Days schedules), **Tax Center & Estimator** |
| **School & Life** | School Semesters, Courses & Assignments, Vehicles (odometer & maintenance), Home Upkeep & Appointments |
| **Health & Hobbies** | Medications (Apple Health-style daily/PRN/one-time + refills), Wellness & Vitals, **Workouts & Running** (Combined / Separate / Workouts Only / Running Only, offline GPX/TCX/Garmin, splits, PBs, shoes), **Disc Golf** (courses, bag, UDisc import, scorecards) |
| **Local Users & Household** | **Settings → Local Users & Household** — local profiles with per-module owner/split assignment (**Jobs**, **Accounts**, **Transactions**, **Subscriptions**, etc.) + optional E2EE Linked Accounts |
| **Online Account & Security** | Dedicated **Settings → Online Account** tab (separate from Local Users), **Safe & Vault**, **Passwords**, **Protected Data**, **Mode-Aware Lockdown Ledger** (auto-unlocks with Mode A Single-Password key, or requires separate Master Passphrase in Mode B), **Two-Mode E2EE Cloud Sync**, 32-char Recovery Key, TOTP/Email OTP 2FA, 8 backup codes, Email Reset & Wipe/Reset Vault |
| **Desktop & Mobile Mail** | Multi-account IMAP/SMTP read & send, opt-in local mail cache (**OFF by default**, never synced to cloud), opt-in **Auto-load remote images** toggle + per-message Load Images button; Mobile Mail uses the server's stateless TLS-only relay (toggleable live by server admin) with `mailto:` fallback |
| **Mobile PWA (`/m/`)** | **1–8 customizable bottom bar tabs** (size presets + scrollable/icon-only styles), Desktop-parity categorized **More** hub with search & List/Grid toggle, **Mobile Notification Center Inbox** (unread badge, snooze, digest mode, haptic patterns, gig/routine/workout/school/bill channels, `.ics` iPhone Alarms), **Admin Server Updater & Live Switches** for server admins |
| **Imports & Integrations** | **Automatic Bank Sync (Teller.io)**, Bank CSV/OFX/QFX/JSON, **Stride / Gig CSV**, **401(k) CSV/JSON**, **UDisc CSV**, **GPX / TCX**, **iCal `.ics` feeds**, optional **Garmin** |

---

## Automatic Bank Sync (Plaid Free Tier — $0/mo, Replaces Deprecated Teller.io)

Teller.io discontinued its developer API / public signups, so LifeLedger now uses **Plaid's Free Trial Plan** (**$0/mo, no credit card, up to 10 live US/Canada banks per person — 6 friends = 60 free banks! — no mTLS cert files required**):

1. **Get your own free keys (starts in Sandbox):**
   - Sign up at `https://dashboard.plaid.com/signup` *(choosing Personal use drops you into **Sandbox** fake data first — that's normal)*.
   - While signed in, go directly to **`https://dashboard.plaid.com/trial-plan`** to unlock real banks *(usually automated approval in under a minute for US/Canada)*.
   - Open **Developers → Keys** and copy your **`client_id`** and **`production`** **`secret`** *(NOT the `sandbox` secret! Warning: `/item/remove` does **not** reset the 10-Item Trial cap — keep Environment on `sandbox` if just testing).*
2. **Choose how to connect (server per-user relay is ON by default!):**
   - **Desktop Mode A — Direct (default, most private):** Paste your keys in **Settings → Bank Sync → Mode A** (strictly local, zero server involvement).
   - **Desktop Mode B / Mobile PWA (`/m/`) — Stateless Relay:** Paste your own keys in **Mobile Settings → Bank Sync** (relayed through server RAM only — never stored or logged, 0 host quota used). Optional: if the admin granted you **`Shared Plaid Key`** permission, Mode B can borrow the host's key instead.
3. **Click `＋ Add a Bank` → `+ Add Missing`:** Sign in inside Plaid's official OAuth popup (LifeLedger **never** sees or stores your bank password). Incremental `/transactions/sync` handles `pending` → `posted`, removed items, and automatic **⇄ Transfer / CC Payment** matching!

*(Legacy Teller.io remains tucked inside a collapsed **Legacy / Deprecated** section only for old pre-shutdown certificates. Manual CSV / OFX / QFX import always stays 100% free for unlimited banks!)*

---

## Updating Safely

- **Desktop App:** Open **Settings → Updates** to update from GitHub (`main` / `Beta` / `ALPHA`), roll back commits, or drop a new `lifeledger-portable.zip`. Your `data/` folder, SQLite DB, and backups are **never overwritten**.
- **Sync Server (Admins Only):** Update the companion server from the **Server Admin Console (`/`)**, **Desktop Settings → Sync & Cloud → Admin Panel**, or **Mobile PWA → Settings → Server Updates & Admin**.

---

## Frequently Asked Questions

- **Does my data leave my computer?** No. Everything lives in local SQLite (`data/pulse_finance.db`). Cloud Sync, Mail, Teller, Stock Prices, Garmin, and Calendar Feeds are all 100% opt-in.
- **Online Account vs. Local Users?** **Settings → Local Users & Household** manages people sharing your local ledger (owner/split tags). **Settings → Online Account** manages your self-hosted cloud login, Password Mode (Mode A vs. Mode B), 2FA, Recovery Key, and active devices.
- **Auto-unlock vs. separate master passphrase?** In **Mode A (Single-Password)**, signing in derives `auth_hash` + RAM-only `vault_key` client-side and auto-unlocks your E2EE vault **and** account-linked **Lockdown Ledger**. In **Mode B (Two-Password)**, signing in only authenticates with the server; you still unlock E2EE & Lockdown Ledger with your separate Master Passphrase (unless you opt in to saving a non-extractable device key handle).
- **What if I forget my password/passphrase?** Use your **32-character Recovery Key** (legacy 16–24 word phrases still work). Email password resets restore server login only and cannot decrypt your vault without your Recovery Key. If you lost both, choose **Wipe & Reset Vault** to archive old blobs and start fresh.
- **Can I use it just on my iPhone?** Yes! Deploy **[LifeLedger Sync Server v3.7.0](https://github.com/dylabp/Life_Ledger_Server)** and open `/m/` in Safari → **Share → Add to Home Screen**. Export **iPhone Alarms (`.ics`)** in **More → Settings → Check-In & Notifications** for reliable Lock Screen & Apple Watch reminders (including recurring alarms for each Gig Platform's exact schedule!).

---

## Security & Privacy Risks *(Please Read)*

- **Local-Only Desktop Mode:** Lowest risk — zero external server connections. Back up your `data/` folder regularly.
- **Cloud E2EE Sync / Mobile PWA:** Data is **ALWAYS encrypted on-device (AES-256-GCM)** before upload. The server still sees **metadata** (username, IP, timestamps, device names, blob size), and whoever controls the server serves the `/m/` web app files.
- **Bank Sync Mode B / Mobile Mail Relay:** Zero tokens, passwords, or payloads are stored or logged on the server, though JSON / mail streams pass through server RAM during active requests. Use **Mode A (Direct mTLS)** for strictly zero-knowledge bank sync.
- **Mode A (Single-Password):** Convenient one-step login & auto-unlock for E2EE + Lockdown Ledger, **but** if your login password is compromised, your vault is too (**enable 2FA!**).
- **Keep Me Signed In (90 days):** Anyone holding your unlocked phone or PC stays signed in until you sign out or revoke the device.
- **Auto-Load Remote Email Images (OFF by default):** Enabling lets external senders log IP/open time via tracking pixels.
- **Lost Passphrase + Recovery Key:** Zero-knowledge encryption means nobody (including the server admin) can recover your data without one of them.

---

## Release History (Recent)

Open the **Changelog** tab inside the app for the complete history.

- **`v5.8.0` (Current)** — **Multi-Platform Gig Work Presets** (**Walmart Spark** default preset + DoorDash, Instacart, Uber, Lyft, Grubhub, Amazon Flex, Shipt, Stride & custom platforms with Daily / Weekly / Custom Days schedules) & **Expanded Mobile Notifications** (Notification Center Inbox, unread badge, snooze, digest mode, haptic patterns, med quiet-hours bypass, bills lead notice, upgraded `.ics` alarm export) (`Life_Ledger_Server v3.7.0`).
- **`v5.7.0`** — Separate **Online Account** tab (distinct from **Local Users & Household**) & **Mode-Aware Lockdown Ledger** auto-unlock (`account_dek` in Mode A vs. separate passphrase in Mode B) (`Life_Ledger_Server v3.6.0`).
- **`v5.6.0`** — **Admin Server Updater & Live Switches** on both Mobile PWA and Desktop App (`Life_Ledger_Server v3.5.0`).
- **`v5.5.0`** — Opt-in **Mobile Local Mail Cache** (OFF by default, never synced) & **Auto-load remote images** toggle + per-message Load Images button (`Life_Ledger_Server v3.4.0`).
- **`v5.4.0`** — **1–8 Tab Mobile Bottom Bar** (presets + new nav layouts), Desktop-parity categorized **More** hub, and **Mobile Mail** read/compose/send (`Life_Ledger_Server v3.3.0`).
- **`v5.3.0`** — **Two-Mode E2EE Login** (Mode A Single-Password HKDF + Mode B Two-Password), **32-char Recovery Key**, **2FA** (TOTP + Email OTP + 8 backup codes), **Email Reset**, and independent **Mobile Display Layout** (`Life_Ledger_Server v3.2.0`).
- **`v5.0.0`** — Automatic **Bank Sync (Teller.io)** Modes A & B, deduplication, pending→posted, and automatic **Transfer / CC Payment matching** (`Life_Ledger_Server v3.0.0`).
- **`v4.9.0`** — On-demand GitHub Sample Data Packs & full Mobile parity (Planner, Work, School, Vehicles, Investments/401k/Credit).
- **`v4.0.0`** — Expanded Master Control Center (36+ features + 5 presets), hardened importers, Portable ZIP release workflow (`Life_Ledger_Server v2.0.0`).

---
---

# Deep Developer Guide

> Technical reference for developers, self-hosters, and contributors.

## Architecture Overview

```text
+--------------------------------------------------------------------+
|  Browser UI (Zero-framework ES6 + CSS Vars)                        |
|  - Desktop: static/index.html, views.js, app.js, charts.js         |
|  - Mobile PWA source: mobile/ (bundled to Sync Server pwa/)        |
|  - Client Crypto: Web Crypto API (AES-256-GCM, PBKDF2, HKDF)       |
+-------------------------------+------------------------------------+
                                | HTTP JSON (127.0.0.1:8742)
                                v
+--------------------------------------------------------------------+
|  Python Backend (Stdlib ThreadingHTTPServer)                       |
|  - backend/server.py  (237+ /api/* endpoints)                      |
|  - backend/db.py      (SQLite WAL, 71 tables, Schema v26)          |
|  - Modular services:  analytics, gig_platforms, teller_sync,       |
|    transfer_matcher, importer, stride_import, k401_import, udisc,  |
|    gps, ical, garmin, prices, email_client, joint, locks,          |
|    lockdown, sync_local, shopping, subscriptions, auto_backup,     |
|    autostart, notifier, storage, git_updater, updater              |
+-------------------------------+------------------------------------+
                                | Optional HTTPS Relay (ciphertext only)
                                v
+--------------------------------------------------------------------+
|  Companion Repo: Life_Ledger_Server (v4.10.0)                      |
|  - Opaque AES-256-GCM blobs, wrapped DEKs, metadata-only Admin     |
|  - Stateless optional Plaid (per-user/shared), Mail & legacy relays|
+--------------------------------------------------------------------+
```

## Directory Layout

- `app.py` — Entry point (`--no-browser`, port binding, graceful shutdown, auto-backup, Plaid/legacy bank sync & notification schedulers).
- `backend/` — Pure Python stdlib modules (zero pip dependencies):
  - `db.py` — `APP_VERSION = "6.10.0"`, `73` SQLite tables (WAL mode, Schema `v27` with `accounts.balance_locked` & `transactions.manual_override`), `DEFAULT_SETTINGS`, safe additive column migrations, `BACKUP_TABLES` export/restore.
  - `server.py` — HTTP routing, JSON API, static serving, strict input validation.
  - `gig_platforms.py` — Multi-platform gig presets (`spark`, `doordash`, `instacart`, `uber_eats`, `uber`, `lyft`, `grubhub`, `amazon_flex`, `shipt`, `stride`), preset packs, and `daily` / `weekly` / `custom_days` scheduling.
  - `plaid_sync.py`, `teller_sync.py` *(legacy)* & `transfer_matcher.py` — Plaid Free Tier per-user keys (10 free live banks/person via Mode A Direct or Mode B Stateless Relay with optional `Shared Plaid Key` permission), cursor-based `/transactions/sync`, and cross-account ±4d transfer/CC-payment matching.
  - `analytics.py` — Overview, My Day (`gig_reminders` + `spark_reminder`), Daily Check-In, Taxes, 401(k), Credit, Running, Disc Golf.
  - `importer.py`, `stride_import.py`, `k401_import.py`, `udisc.py`, `gps.py`, `ical.py`, `garmin.py`, `prices.py` — Importers & hobby integrations.
  - `joint.py`, `locks.py`, `lockdown.py` (`key_source: "account_dek" | "passphrase"`), `sync_local.py`, `email_client.py` (opt-in `mail_cache`, excluded from sync).
  - `auto_backup.py`, `autostart.py`, `notifier.py` (focus levels + multi-platform gig/routine alerts), `git_updater.py`, `updater.py`, `shortcuts.py`, `storage.py`, `category_packs.py`, `changelog.py`.
- `static/` — Desktop web shell (`index.html`, `styles.css`, `views.js`, `app.js`, `charts.js`, `sync_crypto.js`, `vault_crypto.js`, `mail_crypto.js`, `device_key_store.js`, `service-worker.js`).
- `mobile/` — Source of truth for the Mobile PWA (`app.js`, `styles.css`, `index.html`, `starter.js`, `importers.js`, `analytics.js`, `pwa_store.js`, `sw.js`).
- `electron/`, `installers/`, `sample_packs/` — Optional desktop wrapper, native installer scripts, and downloadable niche sample data packs.
- `package_pwa.py` — Bundles `mobile/` + `static/mail_crypto.js` + crypto assets → `../lifeledger-sync-server/pwa/` (`pwa_version.json`).
- `package_clean.py` — Builds `lifeledger-portable.zip` strictly excluding `data/`, `*.db`, `.env`, `dist/`, and stray caches.

## Security & Crypto Design

- **Zero-Knowledge Sync (`sync_crypto.js`):** Plaintext passwords never leave the client.
  - **Mode B (Two-Password):** Separate server password + local Master Passphrase (`PBKDF2-SHA256`, 310k iters) wrapping a random 256-bit DEK.
  - **Mode A (Single-Password):** Client derives `master_key` (`PBKDF2-SHA256`), then uses `HKDF-SHA256` domain separation to split `auth_hash` (sent to server and re-hashed at rest) from RAM-only `vault_key` (unwraps `encrypted_dek_by_passkey`).
  - **Recovery:** Client-generated 32-character Recovery Key (160-bit unambiguous alphabet; legacy 16–24 word phrases supported) wraps `encrypted_dek_by_recovery`.
- **Mode-Aware Lockdown Ledger (`lockdown.py` + `vault_crypto.js`):**
  - Supports `"key_source": "account_dek"` (encrypts directly with RAM-only Mode A DEK, `kdf_iterations: 0`, auto-unlocks after `tryRestoreDesktopSyncKey()` / sign-in / 2FA) and `"passphrase"` (PBKDF2-SHA256 210k iters for Mode B / local-only).
- **Non-Extractable Key Handles (`device_key_store.js`):** Opt-in *"Keep me signed in"* stores only `extractable: false` Web Crypto `CryptoKey` handles in IndexedDB.
- **Local-Only Secrets:** Sync bearer tokens (`data/sync_local.json`) and Teller tokens/cert paths (`data/teller_local.json`, `0600`) never enter SQLite, cloud sync snapshots, or browser JS.

## Local Development, Testing & Packaging

**Never test against your real `data/` directory!** Always point `LIFELEDGER_DATA_DIR` to a temp folder:

```bash
# Run isolated dev server
LIFELEDGER_DATA_DIR=/tmp/ll_dev python3 app.py --no-browser

# Syntax check backend + frontend
python3 -m py_compile backend/*.py app.py
node --check static/app.js && node --check static/views.js && node --check mobile/app.js && node --check static/vault_crypto.js && node --check static/sync_crypto.js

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
