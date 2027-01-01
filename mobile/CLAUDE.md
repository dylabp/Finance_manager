# CLAUDE.md — mobile/ (LifeLedger Mobile PWA source)

Scope: only the mobile PWA. Cross-repo rules (release flow, versions, ports, secrets, legacy names, public-repo rules) are in the workspace root `CLAUDE.md`; desktop + backend notes are in `../CLAUDE.md`. This file is a dev doc only: `package_pwa.py` skips `*.md`, so it is never served at `/m/`. Don't write exact version strings or personal data here (public repo).

## What this is
A standalone, installable PWA: vanilla ES6 JS + CSS, no framework, no build step, no runtime deps. It works fully from a phone with no desktop app (`starter.js` seeds sample data / "Start fresh"). It is **served by the sync server** at `/m/` and calls `/sync/v1/*` same-origin.

## How it relates to the other parts
- **Source of truth is here** (`finance_manager/mobile/`). The server repo's `pwa/` is generated output: never hand-edit it. After any change in `mobile/` or in a shared `static/` file, run `cd finance_manager && python3 package_pwa.py` (or just `release.py`, which does it) and commit the server's `pwa/`.
- **Shared with desktop:** `package_pwa.py` also copies a fixed list of `static/` files into the bundle (crypto, `sync_merge.js`, `community.js`, catalogs, `dup_rules.js`, `plan_roadmap.js`, …). Edit those in `static/`, never a copy. Add a new shared file by adding it to that list in `package_pwa.py`.
- **Not shared:** `mobile/app.js` and `static/app.js` re-implement the same features separately. Parity bugs are likely, so when you change behaviour on one side, change the other (workspace product rule 4). Where logic must match exactly (duplicate rules in `static/dup_rules.js` vs `classify_duplicate_clusters`), a unit test compares both.
- **Server is zero-knowledge:** data is encrypted on the phone (AES-256-GCM, keys from the Master Passkey) and synced as opaque blobs. Never log or send plaintext, passwords, DEKs or vault data. Plaid, mail and push go through the server's stateless relays.
- **Compatibility:** old phones talk to new servers and vice versa. Keep snapshot/sync changes additive.

## Data model
- The whole dataset is one decrypted snapshot in memory: `state.snapshot.tables[<name>]` = array of row objects. **Table and column names match the desktop SQLite schema** (`backend/db.py`), e.g. `holdings`, `ira_contributions`, `four01k_holdings`, `four01k_contributions`. A wrong table name silently returns `[]`, so check `db.py` before reading a new one.
- Read with `tbl(name)`. Write with `ensureTable(name)` (+ `nextId(arr)` for ids), then call `await commitLocalEdit("toast text")`: it marks dirty, queues a pending op, saves the encrypted local snapshot (`pwa_store.js`, IndexedDB) and re-renders. `syncNow()` pushes/pulls.
- Tables that count as user data for the "did a sync delete too much?" guard are listed in `_M_SYNC_USER_TABLES` (`app.js`). Keep it in step with desktop's `_SYNC_USER_DATA_TABLES` and use real table names.
- Schema is `LOCAL_SCHEMA_VERSION` (`app.js`); never hardcode the number elsewhere.

## Navigation and feature toggles
- Bottom/hub tabs come from `ALL_MOBILE_TABS`. `MOBILE_CORE_TABS` are always on; everything else starts disabled and is turned on by focus presets or Settings (`isTabDisabled`, `getDisabledTabs`). `MOBILE_TAB_DATA_TABLES` maps each tab to the tables it owns (used to auto-enable tabs that already have data). Disabling a tab hides it and **never deletes data**. `isTabDisabled` / `getDisabledTabs` are now derived from the shared catalog (`LL_MODULES`, `mvState()`), not stored: phone-only changes live in the `ll_m_module_overrides` pref (`mvSet`, `mvApply`), and More → Apps & Modules (`renderAppsModulesMobile`) is the only switch UI (the old "Show / Hide Tabs" sheet is gone). In-page chips use `mvSubOn(app, sub)` / `mvFirstOn(...)` so a hidden tab never leaves a blank page.
- `render()` dispatches on `state.tab` (e.g. `renderInvestTab()`); sub-views inside a tab use their own `state.*` field plus a `data-*` attribute handled in the single delegated click listener (`inRoot(...)`, search for `window.__llDelegated`).
- Data-depth modes (Simple / Basic / Advanced / Analyst) and focus presets gate how much each tab shows. Theme attr is `data-mode="light|dark"` (desktop uses `data-polarity`).
- Investments & Retirement is the `invest` tab: Overview · Stocks & IRAs · 401(k) segments, read-only (editing is on desktop).
- Money is the `money` tab with an Overview & Transactions · Bills & Subs · Plans · Credit segment control (`state.moneySeg`; Credit = `creditSegOn()` / `renderMoneyCreditSeg`, user-logged `credit_scores` + live card utilization, desktop mirror is the Credit tab of Accounts & Debts). The old `bills` tab key stays as an alias that opens Money on the Bills segment (saved nav bars, presets, quick add and search still use it), and its on/off toggle controls whether the segment shows.
- Health & Wellness is the `wellness` tab with Overview · Sleep · Activity · Body · Hydration · Mood chips (`state.wellSeg`, each follows its `wellness_*_enabled` toggle) plus shortcut chips to `workouts` and `meds`. Running is its own app (`run_*` tabs, hub group "Sports & Activities"); the legacy `fitness_nav_mode` value `combined` is read as `separate`.
- School is one app (`school` tab): Overview · Homework · Schedule · Classes · Grades · Degree · Study · Terms chips (`state.schoolSub`, remembered via `openSchoolSub()` / pref `school_sub`). Homework is a chip, not a tab: shortcuts use `data-m-school-sub="assignments"` or a `__school:assignments` Divisions link. Desktop mirrors this as the `tree:school` sidebar tree; the legacy `assignments` view is an alias for School > Homework.
- Vehicles is its own app (`vehicles` tab) with Garage · Maintenance · Records chips (`state.vehSeg`, `openVehSeg()` / pref `veh_seg`); More has separate School and Vehicles zones, and shortcuts use `data-m-veh-sub`. Desktop mirrors it as the `tree:vehicles` sidebar tree (`vehicleTab` = garage | maintenance | records).
- Home shortcuts: sub-features (Meds, Cycle, Diet, and any catalog sub like Sleep or DG Stats) are NOT Home tiles by default. `static/module_catalog.js` (`window.LL_MODULES`, shared with desktop) lists each app's subs with their mobile `{tab, attrs}`. The user pins them in pref `home_sub_shortcuts` (`getHomeShortcutIds`; picker `openHomeShortcutsSheet` from the Hub "＋ Shortcut" button or More → Home Shortcuts). The Hub (`getAllHubTileDefs`) hides the Meds / Cycle / Diet tiles unless pinned and adds a `kind:"sub"` tile (`data-m-tab` + the sub's `data-m-*-sub` attrs) for the rest; the Home Grid (`renderDivisionsTab`) shows a Shortcuts card. People who already placed Meds/Cycle/Diet on a customised Home keep them (carry-over inside `getHomeShortcutIds`). Shortcuts follow the sub's own tab toggle (`mobileShortcutAvailable`).
- Category header: `renderHeader` adds a swipeable `.m-cat-strip` (`renderCategoryStrip`, pref `m_cat_strip`, default on, toggled in the ⋯ options sheet). Tapping a category calls `openCategorySheet` = bottom-sheet tree of app -> tabs from `mobileCategoryModel()` (follows `isTabDisabled`, `availableWellSegs`, fitness mode). Sub-tab shortcuts use `data-m-school-sub`, `data-m-veh-sub`, `data-m-well-sub`, `data-m-money-sub`, `data-m-inv-sub` on a `data-m-tab` button. The header subtitle shows the category (username/version live in the ⋯ sheet), and the in-app subtab bar is sticky under the header via `--m-hdr-h`. Desktop mirror: the `.cat-bar` built from the sidebar DOM (`ui_show_category_bar`).

- **Home hub drag (`_hd*` in `app.js`):** one window-level gesture tracker, not per-tile handlers. Long press (420 ms, 10 px slop) turns on edit mode AND keeps the same finger dragging; in edit mode 120 ms hold or 6 px grabs a tile. `render()` is deferred while `window._mHubDragActive`. Chrome fires `pointercancel` when our own re-render swaps the pressed tile, so that cancel is ignored after a long press and the drag follows `touchmove` on the ORIGINAL element (plus a 10 s watchdog). Touch tests: CDP `Input.dispatchTouchEvent` (dismiss the first-run backup modal first; edit mode shifts tile positions, so compute the drop target after it is on).
- **Subtab bar:** every "switch view inside this app" row (Disc Golf, School, Vehicles, Health/Workouts/Meds, Running, Money, Invest, Work, Metrics, Reminders/Routines, Social, Setup Hub, Server Admin) is drawn by `LLMSubtabs.html(items, {label, sticky, inset})` from `subtabs.js`: an underlined strip with a bottom divider, bold + accent underline on the active tab, counts as badges, horizontal scroll with edge fades when 4+ tabs. Keep each tab's existing `data-*` attribute (handlers are bound to those, not to the markup). `.m-chip` / `.m-seg` are for filters, pickers and quick actions only; `tests/test_mobile_subtabs.py` fails if a nav attribute lands on a chip. Full-bleed width comes from `--m-px` / `--m-pt` set next to each `.m-main` padding rule: when you add a layout that changes page padding, set both.

## Files
| File | Role |
|---|---|
| `index.html` | shell + `<script>` tags (each with `?v=` version) |
| `app.js` | the app (~30k lines): state, render, tabs, sync, Plaid, settings. Use targeted grep, never read whole |
| `pwa_store.js` | IndexedDB: auth, optional non-extractable device key, encrypted snapshot |
| `starter.js` | first-run sample data, "Start fresh", default categories/rules |
| `importers.js` | client-side CSV/OFX/GPX/JSON imports (plaintext never leaves the phone) |
| `subtabs.js` | `window.LLMSubtabs`: the shared in-app subtab bar (markup + scroll fades) |
| `analytics.js` | SVG/CSS charts + storage telemetry |
| `sw.js` | service worker: caches `SHELL_ASSETS`, versioned by `PWA_VERSION` |
| `*_mobile.js`, `shortcuts_hub.js` | per-feature modules (plans, work, workouts, files, cycle, diet, server admin) |
| `styles.css`, `manifest.webmanifest` | styling (`.m-*` classes) and install manifest |

## Adding a file
1. Create it in `mobile/` (or `static/` if desktop shares it, then add it to the list in `package_pwa.py`).
2. Add a `<script src="/m/<file>?v=...">` in `index.html` and an entry in `SHELL_ASSETS` in `sw.js`, or it won't load offline.
3. `package_pwa.py` locks `PWA_VERSION` in `app.js`, `sw.js` and `index.html` to `APP_VERSION`; never hand-bump.

## Testing
- Syntax: `node --check mobile/app.js` (and `mobile/analytics.js`).
- Run against scratch data and spare ports only, never the real `data/` or live 8742/8750: start the server with `--data-dir <scratch> --port <spare>`, package into its `pwa/` (or a scratch copy), open `http://127.0.0.1:<port>/m/`, create a test account, then "Load sample data".
- Check the feature in light and dark themes and at a phone-width viewport. For any table you touch, confirm the sync round trip (edit on phone → `syncNow()` → visible on desktop).
