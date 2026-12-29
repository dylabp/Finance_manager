# CLAUDE.md — finance_manager (desktop app + Mobile PWA source)

App-specific guidance. Cross-repo rules (release flow, versions, ports, PWA pipeline, secrets, legacy names, public-repo rules) are in the workspace root `CLAUDE.md`; don't restate them here. Deeper docs: `ARCHITECTURE.md`, `README.md` (counts there are partly stale). Don't write exact `X.Y.Z` version strings in this file: `release.py` rewrites them repo-wide. Read `APP_VERSION` / `SCHEMA_VERSION` in `backend/db.py` instead.

## Stack
- Python 3.10+ stdlib `ThreadingHTTPServer` + SQLite (WAL). **No pip deps** (`requirements.txt` is comments only).
- Frontend: vanilla ES6 JS + CSS, no framework, no build step. Web Crypto E2EE (AES-256-GCM, PBKDF2, HKDF).
- Shells/installers: zero-dep Electron wrapper (`electron/`), builders in `installers/` (NSIS, AppImage, deb, Arch, dmg). KDE Plasma + Rainmeter widgets in `widgets/`.

## Layout
- `app.py` entry: serves on 8742 and starts the schedulers. `run.sh` / `run.bat` are the only root launchers.
- `backend/` domain modules. `server.py` (~10k lines) holds all `/api/*` (`do_GET/POST/PUT/DELETE`); `db.py` holds schema, `APP_VERSION`, `DEFAULT_SETTINGS`, migrations. Others: `analytics.py`, `plaid_sync.py`, `sync_local.py`, `email_client.py`, `lockdown.py`, `updater.py` / `git_updater.py`, `integrations.py`, `smart_detectors.py`, `gig_platforms.py`, `changelog.py`, `desktop_shell.py` (Electron runtime, `ELECTRON_VERSION`), and per-feature modules (`workout_plans`, `diet_tracker`, `vehicle_service`, `wrapped_engine`, …).
- `static/` desktop SPA: `app.js` (~31k lines), `views.js` (~19k), `charts.js`, crypto modules, per-feature `*.js` and catalogs.
- `mobile/` PWA source (details, data model and parity rules in `mobile/CLAUDE.md`): `app.js` (~30k lines), `analytics.js`, `sw.js`, `pwa_store.js`, `starter.js`, per-feature `*_mobile.js`. Bundled into the server by `package_pwa.py` (see root file).
- `scripts/` holds every helper `.sh/.bat/.vbs/.desktop` (install-app, shortcuts, widget installers, garmin); `sample_packs/` and `sample_data/` hold seed content; `tests/` holds unit tests.

## Mechanisms that serve the product goals (extend these, don't invent parallel ones)
- **Simple ↔ complex:** `mode` setting = `basic | simple | advanced | analyst` (`DEFAULT_SETTINGS`). Analyst = every chart/ratio/projection.
- **Everything toggleable:** `feature_*_enabled` settings plus `disabled_sections` (`CORE_ESSENTIAL_SECTIONS`, `NON_ESSENTIAL_SECTION_TABLES` in `backend/db.py`). Settings → General & Hub = Master Control Center with presets (Everything On, Finance Only, Everyday Life, Student + Finance, Private Local Only). Turning a module off hides it; **it never deletes data**.
- **Cross-module feeds (Calendar / Reminders / My Day / Notifications):** one catalog, `static/integrations_catalog.json` (source of truth; `backend/integrations.py` reads it, `package_pwa.py` generates `static/integrations_catalog.js` = `window.LL_INTEGRATIONS` for desktop + mobile). UI: Settings → Integrations (desktop) / More → Integrations (mobile). **To add a feed: add a source/slot to the catalog (keep the default = today's behaviour) and gate the consumer with `integration_on` / `kind_on` (Python) or `intOn` (mobile), never a one-off `*_show_*` key.** `release.py` validates the catalog.
- **Easy for new users:** brand-new users get only my_day/calendar/reminders/notes; sample data + "Start fresh"; "Redo Interface Setup" wizard; `sample_packs/`; one-click installers.
- **Data-full:** core SQLite tables plus lazy AI tables, My Data & Storage page, backups, imports (CSV/OFX/QFX/UDisc/GPX/iCal/Plaid).

## Conventions & invariants
- Migrations are additive only; keep `DEFAULT_SETTINGS` keys unique. Never hardcode the schema number: use `SCHEMA_VERSION` (Python) / `LL_SCHEMA_VERSION` (JS).
- Default reminder lists have fixed ids 1-5 (`DEFAULT_REMINDER_LISTS` in `backend/db.py`, mirrored in `mobile/starter.js`); never seed them with auto ids.
- Theme attrs: desktop `data-polarity="light|dark"` (`data-mode` = depth); mobile `data-mode="light|dark"`.
- Logic is duplicated between `static/app.js` and `mobile/app.js`, so desktop/mobile parity bugs are likely. Fix both (product rule 4) and repackage the PWA after any change under `mobile/` or shared `static/` files.
- Monolithic files (`app.js`, `views.js`, `server.py`): use targeted grep, never read whole.
- Social is opt-out and automatic: disc golf rounds auto-share to exact unique name matches (`LL_COMM.autoShareRound`, `social_auto_send_rounds`), incoming tags auto-add (`social_auto_approve_matches`); rounds only merge across accounts when played in the same Collab Room. All privacy settings must stay available.
- Mail drafts are encrypted locally (`ll_mail_draft_enc`); the compose form opts out of generic form drafts via `data-no-draft`.
- Where recent features live: Trends (`static/trends.js`, `feature_trends_enabled`, `trends_config`, `/api/trends/data`), Plans Roadmap (`static/plan_roadmap.js`), School Manager (`school_layout` = `auto|single|apps`; `school_*.js`), Smart Detectors (`backend/smart_detectors.py`, `static/detector_text.js`, merge/undo via `transaction_merge_log` + `/api/detectors/merge[/undo]`; opt-in automations in `backend/dup_automation.py` (duplicate clusters + auto-merge, `exp_dup_auto_mode` off|review|auto) and `backend/bill_alert_automation.py` (`exp_auto_track_bills`, `exp_auto_alert_reminders`), run history/undo in `detector_runs`, `/api/detectors/automations/*`; the mobile PWA runs the same duplicate rules from `static/dup_rules.js`, which must stay in step with `classify_duplicate_clusters` (a parity test runs both)), Calendar quick add (`static/quick_add.js`, `LL_QUICKADD`), Mail help (`static/mail_help.js`, `LL_MAILHELP`), Shortcuts wizard (`shortcuts_icloud_links_json`, `LL_SHORTCUTS.setUserLinks`; goals/steps/metric catalog in `static/shortcuts_guides.js`; the daily-health goal has a tick-box `pick` step driven by `HEALTH_METRICS`, and there is a `run` goal that lands in the Running app; both importers, desktop `pullShortcutInbox` and mobile `_applyItemToDb`, call the one normalizer `static/shortcut_ingest.js` = `LL_SCINGEST` for aliases, units, dates and de-dup, tested by `tests/test_shortcut_ingest.py`; an older sync server stores the unknown kind `run` as `generic` but keeps `payload.kind`, which the normalizer reads, so keep new Shortcut kinds additive that way), workout effort (`static/effort.js`), gig deposits (`backend/gig_platforms.py`), Work & Gigs hub (desktop view `work` = tabs Overview · Shifts · Gigs · Jobs & Pay · Time off, `state.workTab`, `V.renderWorkHub*`; the old `spark` / `paystubs` / `work_schedule` views redirect into it via `normalizeWorkView`, and each part keeps its own `disabled_sections` key; mobile equivalent is `mobile/work_mobile.js`). Finance Dashboard tabs (view `overview`, `state.dashTab`, `V.renderDashHubHeader`: Dashboard · Financial Plans; the old `financial_plans` view redirects there via `normalizeInvestView`, the `financial_plans` section key is its on/off switch; mobile = a Plans segment of the Money tab, `plansSegOn()`). Cash advances (`backend/cash_advance.py`, `exp_cash_advance_mode` off|review|auto inside Smart Detectors, `cash_advance_keywords`; categories `Cash Advance` + `Cash Advance Fees & Interest` are the marker, no schema change; a paired card-to-cash pair is `is_transfer` and excluded from totals, ATM/unpaired advances count as spending; the mobile PWA runs the same rules from `static/cash_advance_rules.js`, which must stay in step with `detect_cash_advances` (a parity test runs both); `repair_misclassified_advances` runs inside the transfer matcher, and `_upgrade_transfer_to_payment` / `_upgradeMobileTransferPair` must never turn a card charge's cash deposit into a card payment). Vehicle maintenance keeps an honest "last done" (`backend/vehicle_service.py`): an item never invents a done-today stamp; unknown = NULL `last_done_*` plus a `baseline_date/miles` (tracking start, shown as an estimate), records carry `maintenance_id` (0 = history only), editing/deleting a record re-derives only the items whose last-done came from it, and `repair_seed_stamps` is the one-time, backed-up, restorable fix for old add-day stamps; the mobile PWA runs the same rules from `static/vehicle_history_rules.js` (`window.LL_VEHRULES`), which must stay in step with `vehicle_service.py` (`tests/test_vehicle_history.py` runs both). Keep the sidebar lean: one entry with in-page tabs and no new trees. Sidebar trees (Taxes, Health, Disc Golf, School, Vehicles) are `.nav-tree-head` = a parent button (`.nav-tree-toggle[data-tree-key]`, carries `data-view` + default `data-subtab`, so clicking the name opens the app) plus a chevron (`.nav-tree-caret-btn[data-tree-toggle]`, only shows/hides the shortcuts); children set the app's `state.*Tab`. `updateChrome` runs the accordion: all trees start collapsed and entering an app opens only its own tree (`TREE_OF_VIEW`, `state._treeApp`), so never set `state.openTrees.X = true` elsewhere. The category-bar menu uses the same split (`.cat-app-head`).

## Commands
```bash
# Run — NEVER point at the real data/
LIFELEDGER_DATA_DIR=/tmp/ll_dev python3 app.py --no-browser   # http://127.0.0.1:8742 (use --port for a spare one)

# Syntax checks (what release.py runs); then delete __pycache__
python3 -m py_compile backend/*.py app.py package_pwa.py installers/*.py
node --check static/app.js && node --check static/views.js && node --check static/charts.js
node --check mobile/app.js && node --check mobile/analytics.js && node --check electron/main.js

# Tests (stdlib unittest, throwaway data dir)
python3 -m unittest discover -s tests -v

python3 package_clean.py   # clean shareable zip (excludes data/, *.db, .env)
```
Tests set `LIFELEDGER_DATA_DIR` to a temp dir *before* importing `backend.db`; keep that order in new tests. There is no linter.

## Testing gotchas
- The app deletes the repo's `sample_data/` on startup when the DB has the "sample data permanently removed" flag (copies of the user's real DB have it). Test with a fresh `LIFELEDGER_DATA_DIR`, or `git restore sample_data` afterwards.

## Known quirks
- Teller (`teller_sync.py`) is deprecated but shipped for old users; don't delete without a migration.
- Dev-only joke/Easter-egg module (README v8.2.28) has a crude name in the public README; consider renaming the wording before wider release.
- Only a few real TODOs exist in code; most "XXXX" hits are input placeholders.
