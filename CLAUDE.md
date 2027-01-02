# CLAUDE.md — finance_manager (desktop app + Mobile PWA source)

App-specific guidance. Cross-repo rules (release flow, versions, ports, PWA pipeline, secrets, legacy names, public-repo rules) are in the workspace root `CLAUDE.md`; don't restate them here. Phone-only notes: `mobile/CLAUDE.md`. Deeper docs: `ARCHITECTURE.md`, `README.md` (counts there are partly stale), `docs/PLUGINS.md`. Don't write exact `X.Y.Z` version strings in this file: `release.py` rewrites them repo-wide. Read `APP_VERSION` / `SCHEMA_VERSION` in `backend/db.py` instead.

## Stack
- Python 3.10+ stdlib `ThreadingHTTPServer` + SQLite (WAL). **No pip deps** (`requirements.txt` is comments only).
- Frontend: vanilla ES6 JS + CSS, no framework, no build step. Web Crypto E2EE (AES-256-GCM, PBKDF2, HKDF).
- Shells/installers: zero-dep Electron wrapper (`electron/`), builders in `installers/` (NSIS, AppImage, deb, Arch, dmg). KDE Plasma + Rainmeter widgets in `widgets/`.

## Layout
- `app.py` entry: serves on 8742, starts the schedulers (AI automations tick every 15 min). `run.sh` / `run.bat` are the only root launchers.
- `backend/`: `server.py` (~11k lines) holds every `/api/*` route (`do_GET/POST/PUT/DELETE`); `db.py` holds schema, `APP_VERSION`, `SCHEMA_VERSION`, `DEFAULT_SETTINGS`, migrations. By area:
  - sync/bank: `sync_local.py`, `plaid_sync.py`, `plaid_rules.py`, `plaid_repair.py`, `plaid_clean.py`, `statement_reconcile.py`, `transfer_matcher.py`, `cash_advance.py`, `email_client.py`, `teller_sync.py` (deprecated)
  - detectors/automation: `smart_detectors.py`, `dup_automation.py`, `bill_alert_automation.py`, `notifier.py`, `auto_repair.py`, `auto_backup.py`
  - AI: `ai_integration.py`, `ai_providers.py`, `ai_tools.py`
  - search/setup: `search.py`, `search_rank.py`, `setup_status.py`, `integrations.py`, `plugins.py`
  - feature modules: `shopping.py`, `vehicle_service.py`, `gig_platforms.py`, `workout_plans.py`, `diet_tracker.py`, `cycle_engine.py`, `financial_plans.py`, `wrapped_engine.py`, …
  - platform: `updater.py` / `git_updater.py`, `desktop_shell.py` (Electron runtime, `ELECTRON_VERSION`), `lockdown.py`, `changelog.py`
- `static/` desktop SPA: `app.js` (~33k lines), `views.js` (~20k), `charts.js`, crypto + sync modules, per-feature `*.js`, and the shared catalogs (`module_catalog.js`, `setup_catalog.js`, `search_catalog.json`, `integrations_catalog.json`).
- `mobile/` PWA source (~33k-line `app.js`, `*_mobile.js` per feature); details in `mobile/CLAUDE.md`. Bundled into the server by `package_pwa.py`.
- `scripts/` holds every helper (`.sh/.bat/.vbs/.desktop`, `settings_mobile_audit.mjs`); `sample_packs/` + `sample_data/` seed content; `tests/` unit tests; `docs/plugins/` the example plugin.
- Monolithic files (`app.js`, `views.js`, `server.py`, `mobile/app.js`): targeted grep, never read whole.

## Product-goal mechanisms (extend these, don't invent parallel ones)
- **Simple ↔ complex:** `mode` = `basic | simple | advanced | analyst`.
- **Toggles:** one page, Settings → Apps & Features → **Apps & Modules** (`renderAppsModules` in `static/views.js`, `setModuleVisibility` in `static/app.js`; phone `renderAppsModulesMobile`), with a main switch per app and a switch per tab. Everything goes through `window.LL_MODULES` (`static/module_catalog.js`: `APPS`/`GROUPS`, `appOn`, `subOn`, `visibleSubs`, `resolveRoute`, `changesFor`/`applyChanges`, `groupedSubs`); never add a parallel toggle. Storage reuses the synced keys (`disabled_sections`, `feature_*_enabled`, `wellness_*_enabled`, `fitness_nav_mode`) plus `module_visibility_json` (`subs_off` for tabs with no key of their own, `saved` = parts restored when a multi-part app comes back on). The phone follows the shared settings and can override per phone (`ll_m_module_overrides`). Off hides, **never deletes data**; Settings and the privacy tabs are locked on. Health groups Sleep/Activity/Body/Hydration/Mood under one "Daily tracking" tab. Old `tab:sections` links resolve through `SETTINGS_TAB_ALIAS`.
- **Cross-module feeds (Calendar / Reminders / My Day / Notifications):** `static/integrations_catalog.json` is the source of truth (`package_pwa.py` generates the `.js` = `LL_INTEGRATIONS`). To add a feed: add a source/slot (default = today's behaviour) and gate the consumer with `integration_on` / `kind_on` (Python) or `intOn` (mobile), never a one-off `*_show_*` key. `release.py` validates the catalog.
- **New users:** only my_day/calendar/reminders/notes visible (My Day is the locked home page); sample data + "Start fresh"; "Redo Interface Setup"; **Setup Hub** (Settings → Setup Hub, tab id `region_setup`): live status for each feature + launchers for the existing wizards, never writes settings itself. A new item = `static/setup_catalog.js` + `backend/setup_status.py` + `MobileSetupHub.localStatus`; `tests/test_setup_hub.py` fails otherwise.
- **Settings** = six sections (Online & Social · Appearance · Layout & Navigation · Sync & Data · Apps & Features · App & System), same on desktop (`SETTINGS_GROUPS` in `renderSettings`, `static/views.js`) and phone (`renderMoreTab`). A new page = `SETTINGS_GROUPS` entry + `tab === "<id>"` branch + `SETTINGS_SEARCH_INDEX` entry + `SETTINGS_TAB_INTRO` line; `SETTINGS_TAB_ALIAS` keeps old ids working. `tests/test_settings_map.py` guards it. Phone taps are ≥44px (`scripts/settings_mobile_audit.mjs`).

## Navigation & app registry
- **`static/module_catalog.js` = `window.LL_MODULES`** (shared with phone) lists every multi-tab app and its subs (Health, School & Homework, Disc Golf, Vehicles, Taxes), each with desktop view/tab, mobile tab + `data-m-*-sub` attrs and a gate (`sec` / `on` / `opt` / `fit`). **A sub-feature lives inside its app; add it to the catalog, never hard-code a sidebar child.** `tests/test_module_catalog.py`, `tests/test_nav_gates.py`.
- **Keep the sidebar lean:** one entry per app, in-page tabs for the rest. The five trees' children are generated by `buildSidebarDrawers` from the catalog (never hand-written in `index.html`); drawers start closed and only the chevron (`data-tree-toggle`) opens one (`state.openTrees` is set nowhere else). `sidebar_subtabs_json` = `{preset, apps, pins}`; Home/sidebar shortcuts are opt-in pins (`home_launcher_custom_json.sub_shortcuts`, `sidebar_subtabs_json.pins`, picker `openSubShortcutsModal`; phone pref `home_sub_shortcuts`). A pin follows its sub's own gate.
- **Sidebar items:** `sidebar_hidden_json` (list of keys) hides an entry from the sidebar only (the app stays on; Apps & Modules owns that). It is its own setting so layout presets that rewrite `sidebar_layout_json` never wipe it. Desktop Home **Edit Home** also edits the sidebar (`syncSidebarEditMode`, `_bindSidebarEditOnce`: × / ＋ badges, HTML5 drag writes `order` + header), and Settings → Home Screen / Sidebar share `renderSidebarItemsCard`. The phone has no sidebar next to Home (the draggable hub exists only in the `home_hub` layout, which draws no bar), so its nav tabs are edited inline in More → App Layout (`custom_nav_map`).
- **Merged hubs** (old view keys redirect via `normalizeInvestView` / `normalizeWorkView`; each part keeps its own `disabled_sections` key as its on/off switch; the dead keys are in `_DEAD_HOME_KEYS`, `static/views.js`):

| App (view) | Tabs | Old views redirected | Phone |
|---|---|---|---|
| Work & Gigs (`work`) | Overview · Shifts · Gigs · Jobs & Pay · Time off | `spark`, `paystubs`, `work_schedule` | `mobile/work_mobile.js` |
| Metrics & Trends (`metrics`) | 📈 Trends · 💰 Money | `trends` | `analytics` tab, chips Trends · Charts & Storage |
| Finance Dashboard (`overview`) | Dashboard · Financial Plans | `financial_plans` | Plans segment of Money |
| Accounts & Debts (`accounts`) | Accounts · Credit | `credit` | Credit segment of Money |
| My Day (`my_day`, locked on, the home page) | ☀ Today · ✦ Overview (+ ✓ Wrap-up link while Daily Check-In is on) | `complete_overview` (the old Life Hub, read as My Day > Overview; a saved `default_start_view` of it still works) | `today` tab chips Today · Overview (`state.todaySeg`) |
| Tasks & Planner (catalog app `tasks`) | ☑ Reminders · 🗓 Planner · 🔁 Routines | sidebar `reminders` opens the first tab that is on | `renderTasksHubBar` |
| Health | Overview … Meds, Cycle, Diet | none (own views keep Health highlighted) | `wellness` tab chips |
| School & Homework | Overview … Homework | `assignments` | `school` tab chips |

  Hub details: Metrics shows while EITHER Trends or Money is on (one tab = no tab bar, `metricsAvail()`); My Day's tab lives in `state.myDayTab` (`ll_myday_tab`; `normalizeInvestView` maps `complete_overview` to it) and `getDisabledSections()` ignores `my_day`; Tasks & Planner has `treeKey: null`, one sidebar entry `data-section-keys="reminders,planner,routines"`, Planner stays off by default for new users, and Planner and Routines keep their own views, tables and API; Work/Metrics/Dashboard/Accounts state lives in `state.workTab/metricsTab/dashTab/acctTab`.
- Retired/folded apps to NOT resurrect or link to: standalone Spark, Paystubs, Work Schedule, Trends, Financial Plans, K401, Subscriptions, Smart Detectors Home tiles (all in `_DEAD_HOME_KEYS`); the old "split School and Homework" toggle; legacy `fitness_nav_mode = combined` (read as `separate`).

## Conventions & invariants
- Migrations are additive only; keep `DEFAULT_SETTINGS` keys unique. Never hardcode the schema number: `SCHEMA_VERSION` (Python) / `LL_SCHEMA_VERSION` (JS).
- Default reminder lists have fixed ids 1-5 (`DEFAULT_REMINDER_LISTS`, mirrored in `mobile/starter.js`); never seed with auto ids.
- Theme attrs: desktop `data-polarity="light|dark"` (`data-mode` = depth); mobile `data-mode="light|dark"`.
- Desktop and phone re-implement features separately, so parity bugs are likely: fix both and repackage the PWA.
- **Python↔JS parity pairs** (pure rules duplicated on purpose; edit both, a unit test runs both on the same cases): `search_rank.py`/`search_rank.js`, `plaid_rules.py`/`plaid_rules.js`, `statement_reconcile.py`/`statement_reconcile.js`, `classify_duplicate_clusters`/`dup_rules.js`, `detect_cash_advances`/`cash_advance_rules.js`, `shopping.py`/`shopping_price_rules.js`, `vehicle_service.py`/`vehicle_history_rules.js`, `backend/plugins.py`↔server `sync_server/plugins.py`.
- Social is opt-out; rounds merge across accounts only in the same Collab Room. Keep every privacy setting available. **Disc golf never auto-links names:** a typed name stays an offline player and is never matched to an account by spelling (`getLinkedMember` fuzzy only with `{fuzzy:true}`, `autoShareRound` sends only to friends picked via the Social friend picker). Don't reintroduce guessing, `dg_auto_link_social` or `social_auto_guess_names`.
- **Disc golf UI:** Stats tab = Personal Bests | Analytics switch (`dg_analytics` phone key is an alias; `dgStatsSeg`); DG settings live in Settings → Disc Golf (desktop `tab === "disc_golf"`, phone `moreSub = disc_golf`), not a DG tab. Phone live round: Made in Basket records the shot, advances the hole (last hole opens the round-complete sheet) and locks the hole; "holed" is derived from `shot_log` (lie `In Basket ✓`, see `_dgHoleHoled`), Undo basket reopens it. Essentials view (`dg_live_essentials`, default on): Play = distance + score + shot tracker, rest under More. Tests: `tests/test_dg_simplify.py`.
- **Disc golf pins & tees:** marks made during a live round stay in that round (`rd.hole_pins`, `rd.pins_seen`) until the finish prompt offers them to the course (`dg_round_pins_to_course` = ask|always|never); the round only FILLS gaps from the course (`LifeLedgerCommunity.roundPins`, `tests/test_course_sync_js.py`), and `active`/`active_tee` never change the course default. In a collab room anyone can ADD a pin/tee but only the room owner moves them or picks which is in play (server `_merge_room_pins`; payload flag `client_course_sync` stops the old room→course mirror). A finished-offline collab round is kept in `ll_m_dg_collab_finish_pending` and sent on reconnect. Don't call `_dgSavePinToPreset` mid-round.
- **Disc golf social posts** (`static/dg_round_app.js` = `LLRoundApp`, shared by desktop and phone, loaded after `community.js` and `dg_map_picker.js`): `cardHtml` is the feed/profile card (pure string with vector GPS sketch, no tile URLs in markup; `bindCards` lazily paints Esri World Imagery satellite tiles onto `.ll-rc-sat-canvas` via `IntersectionObserver` with a styled topographic fallback when offline/unavailable, and omits the map block entirely when there is no GPS data); `appHtml`/`mountApp` is the Scorecard / GPS Map / Stats app that `sharedItemDetailHtml`/`mountSharedItemDetail` hand off to (the classic popup stays as the fallback if the script is missing). Stats come only from the shared round detail and a stat with no data is hidden, never shown as 0%. A new shared field must be added to BOTH `_buildRoundDetail` (`community.js`) and the server's `_clean_round_detail` (`detail.dists` and `detail.info.duration_min` are the latest). Embedded maps use `mountShotMap({ gestures: "cooperative" })` so they never trap page scrolling. No on/off toggle by design; profile Rounds remembers Cards/Table (`ll_social_prof_rounds_view`, phone pref `social_prof_rounds_view`). Tests: `tests/test_round_app_js.py`.
- Mail drafts are encrypted locally (`ll_mail_draft_enc`); the compose form opts out of generic form drafts via `data-no-draft`.

## Sync engine (desktop ↔ server ↔ phone)
- Desktop relay: `backend/sync_local.py` (`POST /api/sync/relay`, blind ciphertext proxy; token in `data/sync_local.json`). The whole dataset is one decrypted snapshot (`tables[name]` = rows); phone and desktop share table/column names.
- Merge is three-way in `static/sync_merge.js` (shared by both sides): a per-device base of per-FIELD tokens (ids + hashes only, never row data); a row missing on one side that still matches the base was deleted there; an edit beats a delete; `settings` never deletes rows; `created_at`/`updated_at`/`is_demo`/`id` are ignored when comparing.
- Rules: **unsynced edits are never replaced by a pull** (`pullAction`); push/pull run behind one serial lock (nested calls use the `_…Impl` functions); bump the edit counter only through `noteLocalChange()` and **never write `state.dirty = true` directly** (`tests/test_sync_hotfix.py` counts them); auto-push is debounced from `markDirty` with backoff + fetch timeouts. "Dirty" is not a user-facing state: warn only for real problems (signed out, quota, vault clash, persistent error).
- The "did a sync delete too much?" guard uses `_SYNC_USER_DATA_TABLES` (desktop) / `_M_SYNC_USER_TABLES` (phone): keep them in step, real table names only.
- **Known open issue:** merge matches rows by `id` only, so two devices that each create a row while apart can collide and one row disappears. Planned (not built): shared `sync_engine.js`, tab coordination, server lease/`expected_hash`. Don't claim it is solved.
- Old/new apps and servers coexist: keep snapshot and API changes additive.

## Plaid, bank sync & Apple Card
- Linking: match through `plaid_rules` (`same_real_account`, `pick_keeper`, `may_take_over`, `find_adoptable`, `enrollment_healthy`), **never by `plaid_account_id` alone** (every re-link issues a new Item and new ids). Gate endpoints on the Item's products (an investments-only Item must not call `/transactions/sync`; `ADDITIONAL_CONSENT_REQUIRED` etc. = "product unavailable", not a broken connection).
- `collapse_twin_plaid_rows` runs inside `heal_plaid_links` on every sync and before every create path; Repair (Settings → Bank Sync) previews, then applies. `plaid_enrollments.linked_at` is `YYYY-MM-DDTHH:MM:SSZ` ('' = unknown, never steals). History adoption only on an Item's first sync. Never delete a mapping row unless `same_real_account` says it's a copy from another Item; never copy a mask several accounts share. Applying a snapshot does not null Plaid links (deleting a linked account does, FK SET NULL).
- **Cards/loans:** "Mark paid" is a bypass (no transaction, no balance change). Credit = real user-logged scores + live utilization only (no estimator, no auto-pull: no consumer API exists for individuals).
- **Apple Card / statements** (`statement_reconcile.py`): a statement import CONFIRMS Wallet taps logged by an `ios_shortcut` instead of duplicating them (exact = same account, direction, cents, shop within 3 days; likely = tip / $1 gas hold within 1 day, ticked in preview; one-to-one; merged via `merge_transactions` with `run_id = import:<log id>`, reason `statement_confirms_shortcut`, so deleting the import restores it). A tap pulled AFTER the statement is skipped only against complete sources. Apple Card CSVs are detected by headers, sign flipped. Settings `import_reconcile_shortcuts` (on), `shortcut_inbox_auto_pull` (off).
- **Cash advances** (`cash_advance.py`, `exp_cash_advance_mode` off|review|auto): categories are the marker (no schema change); card→cash pair is `is_transfer`; never let `_upgrade_transfer_to_payment` / `_upgradeMobileTransferPair` turn a card charge's cash deposit into a card payment.
- **Smart Detectors:** merge/undo through `transaction_merge_log` + `/api/detectors/merge[/undo]`; opt-in automations `exp_dup_auto_mode`, `exp_auto_track_bills`, `exp_auto_alert_reminders`; runs/undo in `detector_runs`.
- Shortcuts ingest: both importers call `static/shortcut_ingest.js` (`LL_SCINGEST`); new Shortcut kinds must stay additive (an old server stores unknown kinds as `generic` but keeps `payload.kind`).

## Global search
`static/search_catalog.json` is the source of truth (categories → sources: table, weighted fields, display, desktop `nav`, phone `m` block). `package_pwa.py` generates `search_catalog.js`. Backend `search.py` (`GET /api/search`), ranker `search_rank.py`↔`search_rank.js`, UI `static/global_search.js`, phone `mobile/search_mobile.js`, settings row `global_search_json`. To make something searchable: add a source; `tests/test_search.py` validates columns, sections, feature flags and phone tab keys. Never index passwords, vault, mail or AI tables. Gating follows `disabled_sections` / `feature_*` (desktop) and `isTabDisabled` (phone); test with `disabled_sections` cleared.

## AI Assistant (desktop only)
- Regular feature `feature_ai_assistant_enabled` (default off; old `dev_ai_integration_enabled` kept as an alias, written in step). Providers (`ai_providers.py`): ollama, openai_compat (LM Studio), anthropic, gemini; stream route `/api/ai/chat/stream`.
- The model never gets a DB handle: `ai_tools.py` read-only tools gated by enabled data domains (`DATA_DOMAINS`); the only write path is `propose_actions` → Review Queue (validated, backed up, user approves). Passwords/vault/keys are hard-blocked. Sensitive domains need per-domain consent (`ai_sensitive_consent_json`); cloud needs one-time `ai_cloud_consent_json` per provider and `ai_cloud_sensitive_domains_json`.
- Tool calls written as TEXT (qwen2.5-coder and other local models skip Ollama's `<tool_call>` tags, so `message.tool_calls` stays empty and the call arrives as bare JSON in `content`): `run_chat_stream` holds back a reply that starts with `{`, `[`, a fence or `<tool_call>`, then `ai_providers.parse_text_tool_calls` runs it like a native call (known tool names only; anything else is shown as the answer). Leaked-JSON assistant rows are dropped from history. Never show raw tool JSON in the bubble.
- Date and comparison maths belong to the tools, not the model: `query_transactions` takes `period` (`ai_tools.resolve_period`), `compare_spending` reads forward in time and words changes as UP/DOWN (small models flip "A minus B"). Tool mode has no per-domain briefing rows, so the manifest carries `tool_mode`/`reachable_domains`/`lookups` instead of `included_domains`.
- Sizing: `DEFAULT_CHARS_PER_TOKEN = 2.7` (calibrated per model); always send `num_ctx` to Ollama (it silently truncates the START of long prompts). Digest keys must match `DATA_DOMAINS`; `SEARCH_CAT_DOMAIN` maps search categories to AI domains.
- No phone AI (routing is parked).

## Private plugins
Loader for private add-ons kept OUTSIDE git (`LIFELEDGER_PLUGINS_DIR` / gitignored `/plugins/`): `backend/plugins.py` (twin of the server's), `static/plugins_host.js` = `LL_PLUGINS`, routes `/api/plugins[/<id>/*]` + `/plugins/<id>/<file>`, settings `feature_plugins_enabled` (default off) + `plugins_enabled_json`, view/tab key `plugin:<id>`. Plugins use only `ctx`. Never commit plugin files or `config.env` (`release.py` guards it). Contract `docs/PLUGINS.md`; tests `tests/test_plugins.py`.

## Commands
```bash
# Run: NEVER point at the real data/
LIFELEDGER_DATA_DIR=<scratch> python3 app.py --no-browser --port <spare>

# Syntax checks (what release.py runs); then delete __pycache__
python3 -m py_compile backend/*.py app.py package_pwa.py installers/*.py
node --check static/app.js && node --check static/views.js && node --check static/charts.js
node --check mobile/app.js && node --check mobile/analytics.js && node --check electron/main.js

# Tests (stdlib unittest; a throwaway data dir is set for you)
python3 -m unittest discover -s tests            # add -v; one file: python3 -m unittest tests.test_search

python3 package_pwa.py [outdir]   # rebundle PWA (default ../life_ledger_server/pwa); use an outdir for scratch tests
python3 package_clean.py          # clean shareable zip (excludes data/, *.db, .env)
python3 release.py {patch|minor|major} "Title" -n "..." [--branch Beta|ALPHA] [--dry-run] [--no-push]
python3 release.py promote ALPHA Beta | Beta main [--dry-run]
```

## Testing gotchas
- Tests set `LIFELEDGER_DATA_DIR` to a temp dir *before* importing `backend.db`; keep that order. **`unittest discover` shares ONE data dir across modules**, so a test that writes rows must snapshot/restore (or wipe on teardown): leftovers broke unrelated tests before (see `tests/test_ai_tools.py`). No fixtures with real names, account digits or ids.
- New parity/behaviour tests should fail on the previous commit (check with `git archive HEAD` into a scratch dir).
- Opening a copy of a real DB with the app code deletes the repo's `sample_data/` (the "sample data removed" flag); `git restore sample_data` before `release.py` (it runs `git add -A`).
- UI checks: headless `google-chrome-stable` driven over raw CDP from Node (no deps; mobile = 390x844), against scratch app + scratch sync server run from a COPY with the PWA packaged into it. Dismiss the first-run backup modal before screenshots. Server login is rate limited (15 per 5 min per IP): cache the token.
- Real Electron (Linux, Arch/CachyOS): `/usr/lib/electron44/electron --user-data-dir=<scratch> --ozone-platform=headless --no-sandbox electron/` with `PULSE_APP_URL` set. Desktop shell version is pinned by `ELECTRON_VERSION` in `backend/desktop_shell.py`.
- macOS: CI publishes no macOS app assets (immutable releases reject late uploads), so macOS users run from source with `run.sh`; `installers/build_macos_dmg.sh` is a manual build. `electron/main.js` has darwin-only window/dock handling: check it when touching the shell.

## Known quirks
- Teller (`teller_sync.py`) is deprecated but shipped for old users; don't delete without a migration.
- Dev-only joke/Easter-egg module (README v8.2.28) has a crude name in the public README; consider rewording before wider release.
