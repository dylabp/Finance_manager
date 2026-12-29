# LifeLedger — Architecture & Developer Handover Guide

> Local-first personal finance & life hub (Desktop + Mobile PWA).
> Companion sync server: **[Life_Ledger_Server](https://github.com/dylabp/Life_Ledger_Server)** (`v6.0.x`, pairs with app `8.2.x`; bundles `mobile/` into `pwa/`).

---

## 1. Repository Layout

| Path | Responsibility |
| --- | --- |
| `app.py` | Entry point. Starts the local HTTP server (`127.0.0.1:8742`) and opens Electron or standalone browser window. |
| `backend/` | Pure Python 3 stdlib + SQLite API server and domain engines (zero required external deps). |
| `backend/db.py` | `APP_VERSION`, SQLite schema (`93` core tables + `5` lazy AI tables, WAL mode, Schema `v31`), `DEFAULT_SETTINGS`, `BACKUP_TABLES`, safe additive migrations. |
| `backend/server.py` | Threaded HTTP server & all REST endpoints (`/api/*`). |
| `backend/analytics.py` | Dashboard KPIs, goals (negative-balance safe), tax/W-2/Spark calculators, **Medication Plans** (`_compute_med_plan_state`), calendar & check-in aggregation. |
| `backend/plaid_sync.py` | Plaid Free-Tier automatic bank sync (`/transactions/sync` + live `/accounts/balance/get` with `/accounts/get` fallback). Respects `balance_locked` (preserves manual balance on old/modified tx; applies deltas on brand-new tx) and `record_locks`. Also exports/imports E2EE `plaid_e2ee_bundle`. |
| `backend/teller_sync.py` | **Deprecated** legacy Teller.io mTLS client kept for backward compatibility. |
| `backend/transfer_matcher.py` | Cross-account transfer & credit-card payment matcher (`±4 days`, opposite sign). |
| `backend/email_client.py` | Live IMAP/SMTP client with optional SQLite cache (`mail_local_store`, OFF by default). |
| `backend/lockdown.py` | Encrypted at-rest Lockdown Ledger container (AES-256-GCM). |
| `backend/locks.py` | Record-level password locks / overwrite protection (`record_locks`). |
| `backend/deps.py` | Runtime dependency checker & post-install helper (Python 3, pip, Git CLI, optional `requirements.txt`, Electron). |
| `backend/git_updater.py` / `backend/updater.py` | 3-branch Git updater (`main` / `Beta` / `ALPHA`), commit rollback, Direct Cloud ZIP & drop-in ZIP updaters. |
| `backend/sync_local.py` | Blind ciphertext relay (`/api/sync/relay`) & local sync config store. |
| `static/` | Desktop vanilla JS/CSS SPA (`index.html`, `styles.css`, `views.js`, `app.js`, `charts.js`, `feature_wizards.js`, `about_catalog.js`, crypto modules). |
| `mobile/` | Installable Mobile PWA (`app.js`, `sw.js`, `pwa_store.js`, `styles.css`, `importers.js`, `analytics.js`, `starter.js`). Uses IndexedDB (`lifeledger_mobile_v1`) for encrypted snapshots, non-extractable `CryptoKey` handles, and optional mail cache. |
| `electron/` | Zero-dependency Electron desktop shell (auto-starts `app.py`, taskbar icon, single-instance lock). |
| `scripts/install-app.sh` / `.bat` | Auto-installs Python 3 & Git CLI if missing (`apt`/`pacman`/`dnf`/`brew` or `winget`). |
| `package_pwa.py` | Copies `mobile/` + shared `static/` assets (`18` files) into `../life_ledger_server/pwa/` (auto-detected) and mirrors `about_catalog.js` into `web/`. |
| `package_clean.py` | Builds `lifeledger-portable.zip` excluding `data/`, `.git/`, `.github/`, caches, and `.db` files. |

---

## 2. Core Invariants & Rules

1. **Zero required external deps:** Core Desktop runs strictly on Python 3.10+ stdlib + SQLite and vanilla JS/CSS.
2. **Never commit or package `data/`:** User databases (`data/pulse_finance.db`), logs, and backups stay strictly local.
3. **E2EE / Zero-Knowledge:** Encryption keys, plaintext passwords (Mode A), and vault data never leave the client unencrypted. `mobile/pwa_store.js` stores **only non-extractable `CryptoKey` handles** when remembering keys locally.
4. **Theme Attributes:** Desktop uses `data-polarity="light|dark"` (`data-mode` is depth); Mobile uses `data-mode="light|dark"`.
5. **Bundle Order:** Whenever `mobile/` or shared `static/` files (`feature_wizards.js`, `about_catalog.js`, crypto modules) change, **always** run:
   ```bash
   python3 package_pwa.py && python3 package_clean.py
   ```
   **before** running `package_clean.py` inside `Life_Ledger_Server`.
6. **`__pycache__`:** gitignored and untracked; delete `backend/__pycache__` after `py_compile`/tests to keep the tree tidy.
7. **Sidebar Customizer:** `settings.sidebar_layout_json` drives dynamic headers, unbound top items (`__none__`), and allowlisted custom URL/file shortcuts (`POST /api/custom-nav/open` verifies exact saved entries only).

---

## 3. Intentional Legacy Names (Kept for Compatibility)

Do **not** blindly rename these — doing so breaks existing user databases, scripts, cached PWAs, or updaters:
- `data/pulse_finance.db` & `data/pulse-finance.log` — existing user database/log filenames.
- `PULSE_*` environment variables (`PULSE_HOST`, `PULSE_PORT`, `PULSE_APP_URL`, `PULSE_ELECTRON`, `PULSE_NO_BROWSER`).
- `window.PulseSyncCrypto`, `window.PulseVaultCrypto`, `window.PulseMailCrypto` JS globals.
- `ALPHA-CROSSPLAT` branch alias inside `backend/git_updater.py` and historical entries in `backend/changelog.py`.
- `package_clean.py` ZIP root folder `"pulse-finance"` (preserves updater extraction behavior).
- Repository URL `https://github.com/dylabp/Finance_manager`.
