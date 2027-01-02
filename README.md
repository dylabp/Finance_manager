# LifeLedger (`v13.10.6`)

> **Disclaimer:** A personal project built for fun and everyday use by me and my friends. AI was used during development. It is free, local-first and open source (GPL-3.0). Your data stays on your own computer unless you choose self-hosted, end-to-end-encrypted sync.

**Current Version:** `v13.10.6` (SQLite schema `v37`)  
**Companion Sync Server & Mobile PWA:** [`Life_Ledger_Server`](https://github.com/dylabp/Life_Ledger_Server) (`v11.10.6`, bundles Mobile PWA `v13.10.6` at `/m/`)  
**Full history:** [CHANGELOG.md](CHANGELOG.md) (or the **Changelog** tab inside the app)

---

## What is LifeLedger?

An all-in-one, local-first life and money hub for Windows, Linux and macOS (from source), with an iPhone-friendly mobile app. No subscription, no account and no cloud required. Everything is optional, and anything you turn off stays in your database untouched.

**Built around one idea:** simple for a first-time user, deep for a power user.

- **Pick your depth.** Start in **Basic**, then move to **Simple**, **Advanced** or **Analyst** at any time. *Redo Interface Setup* never touches your data.
- **Turn off anything you don't use.** *Settings → Apps & Features → General & Switches* has presets (Everything On, Finance Only, Everyday Life, Student + Finance, Private Local Only) and a switch for every module. Turning a module off hides it and **never deletes data**.
- **Guided setup.** The **Setup Hub** shows the live status of each feature with a launcher for its wizard. Sample data lets you explore first, and *Start fresh* clears it.
- **26+ themes**, each in light and dark: Clean, Robinhood, Apple Frosted, Catppuccin, Nord, Tokyo Night, Dracula, Gruvbox, Solarized, Everforest, Rosé Pine and Windows 11 / 10 / 8 / 7 Aero / Vista / XP / 98 styles, plus custom colours and CSS.

## What it does today

| Area | Highlights |
|---|---|
| **Money** | **Finance Dashboard** with Financial Plans (roadmap, on-track status, next steps). **Accounts & Debts** (checking, savings, cards, Pay-in-4, loans) with Credit tracking. **Transactions & Bills** with automatic transfers, variable bills, subscriptions and savings goals. **Mark paid** for cards and loans. **Cash-advance** detection. **Metrics & Trends** (configurable changes over time, plus Money charts). **Tax Center**. |
| **Investments** | One **Investments & Retirement** app: IRAs, stocks, 401(k) and brokerage moves. Buys, sells and rebalances are not counted as spending. |
| **Bank sync & import** | Plaid Free Trial (your own keys, $0/mo), Apple Card statements (Wallet taps are confirmed, not duplicated), bank CSV/OFX/QFX/JSON, Stride, 401(k) and UDisc imports. **Smart Detectors** find duplicates, bills and alert reminders, with undo. **Settings → Repair** holds every cleanup tool, and small problems fix themselves. |
| **Health & Wellness** | Overview, Medications (daily / twice-daily / PRN / one-time, refills, dose changes), vitals, cycle, diet, supplements and hydration. Phone, Apple Health and Shortcuts feeds (sleep, weight and more). |
| **Running & Workouts** | Standalone **Running** app with offline GPX/TCX/Garmin, splits, personal bests and shoes. Workout plans with an effort slider. |
| **Disc Golf** | Courses (rotating pins, GPS tees and pins), bag, UDisc import, scorecards, scramble/doubles, analytics and shot maps. **Live Round** mode on the phone with a multi-player card. Social feed with kudos, comments and friends' rounds. |
| **School** | Semesters, courses, grades and GPA, "what do I need", degree planner, study timer, syllabus import, exam countdown and Homework (also shown in Reminders). |
| **Vehicles** | Its own app: odometer, service history and maintenance records, fixed-cost and reminder tracking. |
| **Work & Gigs** | One hub for Shifts, Gigs, Jobs & Pay and Time off. Gig presets (Spark, DoorDash, Instacart, Uber, Lyft, Grubhub, Amazon Flex, Shipt, Stride and custom), paystubs and deposit auto-logging. |
| **Daily life** | My Day and Daily Check-In, 7-day planner, Calendar, **Reminders & Tasks** (quick add: `Call dentist fri 3pm !high #health`, with Routines as a tab), Shopping List (optional smart pricing and trip estimates), Notes, Home Upkeep, Household members. |
| **Global Search** | `Ctrl+K` on desktop and a search tab on the phone. Ranked results with category tabs, a settings page to choose what is searched, and no passwords, vault, mail or AI data indexed. |
| **AI Assistant** *(off by default, desktop)* | Local-first (Ollama, LM Studio, llama.cpp, Jan) with optional online providers behind a one-time consent. Streaming chat, read-only lookup tools for exact numbers, and per-area privacy switches. Proposed changes wait in a **Review Queue**, and passwords and the vault are always blocked. |
| **Plugins** *(off by default)* | Private add-ons (apps, views, settings panels, routes) kept in a folder outside the repo so updates never touch them. See [docs/PLUGINS.md](docs/PLUGINS.md). |
| **Privacy & security** | Privacy Center, Safe & Password Vault, Lockdown Ledger, recovery key, TOTP/email 2FA and an optional metadata-only server audit log. |
| **Mail & Social** | Multi-account IMAP/SMTP mail with a local encrypted draft store and remote images off by default. Opt-in Social profiles and Compare. |
| **Desktop extras** | Autostart (off / background / full app), KDE Plasma and Rainmeter widgets, theme-synced icons, notification bell with per-device reminders, personal bug reporter (off by default). |
| **Mobile PWA** | Served by your sync server at `/m/`, installed via *Share → Add to Home Screen*. It has the same apps as the desktop, a customisable bottom bar, a notification inbox, `.ics` alarm export and **auto-sync**. It mirrors the Setup Hub and Settings. |

### Sync in one paragraph

Desktop and phone sync through your own [Sync Server](https://github.com/dylabp/Life_Ledger_Server). Data is encrypted on-device (AES-256-GCM) and the server only stores opaque blobs, wrapped keys and account metadata. Changes merge three-way per field, so a delete on one device and an edit on another don't clobber each other. Auto-sync pushes shortly after you edit and **unsynced edits are never overwritten by a pull**. Known limitation: rows are matched by `id`, so two devices that each create a row while offline can collide. A fix is planned.

---

## Quick start

Every push to `main` builds all of these and publishes them to **[Releases](https://github.com/dylabp/Finance_manager/releases)**.

| You use | Download | Notes |
|---|---|---|
| **Windows** (easiest) | `LifeLedger-Setup.exe` | Per-user install, no admin. Run it again to **repair** or uninstall. |
| **Windows** (no install) | `LifeLedger-Windows-portable.zip` | Unzip, double-click `run.bat`. |
| **Ubuntu / Debian** | `LifeLedger-Ubuntu-amd64.deb` or `LifeLedger-x86_64.AppImage` | AppImage: `chmod +x` and run. |
| **Arch / CachyOS / Manjaro** | `LifeLedger-x86_64.AppImage` or `LifeLedger-CachyOS-Arch-x86_64.pkg.tar.zst` | `sudo pacman -U` for the package. |
| **macOS** | *(no prebuilt app)* | Run from source with `./run.sh`. |
| **Any OS with Python 3.10+** | `lifeledger-portable.zip` | Unzip, then `run.sh` / `run.bat`. |

The desktop app uses only the Python standard library (**no `pip install`**). It opens in its own window, or at `http://127.0.0.1:8742`.

**Your data** lives in a `data/` folder inside the app folder (AppImage: `~/.local/share/lifeledger/data`). Back up or move computers by copying that one folder. Installing, repairing, updating or uninstalling never touches it.

**Icons and the Windows window:** *Settings → App & System → Updates → Desktop setup* adds desktop and menu icons and, on Windows, a real `LifeLedger.exe` that pins to the taskbar.

### Run from source

```bash
git clone https://github.com/dylabp/Finance_manager.git
cd Finance_manager
./run.sh            # Windows: run.bat
```

### Helper scripts (`scripts/`)

The app does all of this from Settings. The scripts are there if the app won't start.

| Script | Purpose |
|---|---|
| `install-app.sh` / `.bat` | Installs Python 3 and Git if missing. `--repair` restores the code from GitHub and keeps `data/`. |
| `Create Shortcut (…)` , `install-shortcut.sh` | Desktop and menu icons. |
| `install-kde-widget.sh`, `install-rainmeter-widget.bat` | Desktop widgets (sources in `widgets/`). |
| `setup-garmin.sh` / `.bat` | Optional Garmin Connect library. |

---

## Connecting a phone

1. Deploy the [Sync Server](https://github.com/dylabp/Life_Ledger_Server). Put it behind HTTPS, for example a Cloudflare Tunnel.
2. On desktop, open **Settings → Online & Social → Online Account** and sign in.
3. On your iPhone open `https://your-server/m/` in Safari and choose **Share → Add to Home Screen**.

## Automatic bank sync (Plaid Free Trial)

Plaid's Free Trial plan is $0/mo, needs no card and allows up to 10 live US/Canada Items per developer account, so each person brings their own keys.

1. Sign up at `dashboard.plaid.com/signup`, open `/trial-plan` to unlock real banks, then copy your `client_id` and **production** secret from *Developers → Keys*. Use the sandbox secret only for testing.
2. **Desktop Mode A (direct, most private)** keeps keys local. **Mode B / phone** relays statelessly through your sync server's RAM, with nothing stored or logged.
3. Click **＋ Add a Bank**. You sign in inside Plaid's own popup and LifeLedger never sees your bank password.

Each connection is labelled *Working · keep*, *Needs reconnect* or *Extra · safe to disconnect*, and re-linking a bank no longer creates duplicate accounts. Manual CSV / OFX / QFX import stays free for any number of banks. Legacy Teller.io is kept only for old certificates.

## Updating and recovery

- **Normal updates:** *Settings → App & System → Updates* (GitHub `main` / `Beta` / `ALPHA`, rollback to any commit, Direct Cloud Update with no Git, or a dropped-in `lifeledger-portable.zip`). `data/` is never overwritten, and pre-rollback backups are taken.
- **Won't launch?** Your database is safe. Pick one:
  1. **Repair script:** `scripts/install-app.sh --repair` (or `scripts\install-app.bat --repair`). Add a branch name to repair from `Beta`. It backs up `data/pulse_finance.db`, clears stale caches, restores the code and runs an import check.
  2. **Git:** `git fetch origin main && git reset --hard origin/main` (your gitignored `data/` is untouched).
  3. **Zip overlay:** copy `data/` somewhere safe, extract the latest `lifeledger-portable.zip` over the folder, and relaunch.

---

## FAQ

- **Does my data leave my computer?** No. Everything is in local SQLite (`data/pulse_finance.db`). Cloud sync, mail, Plaid, stock prices, Garmin, calendar feeds and AI providers are all opt-in.
- **Local household members vs linked online accounts?** *Local Members* are profiles inside your own account (offline). *Linked Online Accounts* connect two separate logins on the same server. Modes: Solo, Local, Online, Both.
- **Can I use only my iPhone?** Yes, via a sync server and `/m/`. Apple doesn't let PWAs act as an AutoFill password provider, and push when the app is closed needs the server's optional `pywebpush`. The `.ics` alarm export is a reliable fallback.
- **Vault PIN or passphrase?** Both work. A 4+ character PIN is allowed with a brute-force warning, or you can link the vault to your online-account key. Mode A (single password) auto-unlocks the vault on sign-in, and Mode B (two passwords) keeps a separate master passphrase.
- **Forgot my password?** Use your 32-character **Recovery Key**. An email reset restores server login only and can't decrypt your vault. With neither, use *Wipe & Reset Vault*.
- **Will an update delete my data?** No. Migrations are additive, and old apps and new servers (and the reverse) keep working.

## Security and privacy trade-offs

- **Local-only mode** has the lowest risk, with no external connections. Back up `data/`.
- **Encrypted sync:** data is encrypted on-device, but the server sees metadata (username, IP, timestamps, device names, blob sizes), and whoever runs it serves the `/m/` app code. Use a server you trust.
- **Bank Mode B and the mail relay** pass data through server RAM without storing or logging it. Use Mode A for zero server involvement.
- **Single-password mode:** a stolen login password also exposes the vault, so enable 2FA.
- **Short PINs** are far easier to brute-force if an encrypted blob leaks, so use a long passphrase for sensitive secrets.
- **Keep me signed in** lasts 90 days, so anyone with your unlocked device stays signed in until you sign out or revoke it.
- **Remote email images** are off by default, because turning them on lets senders see when you open a message.
- **Lost passphrase and Recovery Key** means nobody, including the server admin, can recover your data.

---

## Recent releases

Newest first. The full grouped history is in [CHANGELOG.md](CHANGELOG.md).

- **`v13.10.6` (Current)** — Added cross-module get_summary (also in Lite, still <=8 tools; email gated by sensitive_mail consent and omits body_text) and Python-computed suggest_automations (missing category_rules, untracked recurring charges, 90-day unused modules, overdue reminders). Added holding_price_history, supplements, supplement_logs, and medication_dose_changes to DATA_DOMAINS, plus add_category_rule and add_ai_automation (medium_write) action specs and updated the AI section of finance_manager/CLAUDE.md. (`Life_Ledger_Server v11.10.6`).
- **`v13.10.5`** — Added backend/ai_customize.py with an explicit allowlist of non-secret settings verified against DEFAULT_SETTINGS, theme preset IDs matched to views.js, module keys matched to module_catalog.js, WCAG contrast checks, nearest-key suggestions, and Full-Control run_task actions (bank_sync, server_sync, detector_scan, refresh_prices, run_backup, open_view). Added get_preferences tool (also in Lite), batch update_settings, set_theme, set_modules (applied in-browser via setModuleVisibility/LL_MODULES), vague-request planning prompt guidance, tier-scaled max_batch_actions (Lite 5, Standard 10, Max 20), and Approve All Safe batch button. Allowed disc golf basket-pin setting keys through the secret-key filter. (`Life_Ledger_Server v11.10.5`).
- **`v13.10.4`** — Added backend/ai_safety.py with hard safety boundaries enforced at both queue and commit time at every autonomy level (blocking passwords, vault, file cabinet, API keys/tokens, lockdown/sync credentials, backup/reset routes, and >3 deletes per batch, logging blocks to ai_action_log). Added risk tiers (low_write/medium_write/high_write) to all ACTION_SPECS entries, autonomy scale strict|auto_read|smart|full (default Smart Auto for everyone; legacy auto_all_non_sensitive maps to full) with per-domain overrides in Advanced/Analyst mode, strict-mode read approvals via POST /api/ai/tool_approval, 10-minute backup throttle for auto low_write inserts, log_id on commit_actions_batch, plain-English Review cards with Before->After diff tables and collapsed JSON, Done·Undo cards, and tighter chat layout for 1280x720. (`Life_Ledger_Server v11.10.4`).
- **`v13.10.3`** — Added automatic and overridable AI capability tiers (Lite, Standard, Max) in backend/ai_capability.py. Lite uses a compact prompt and <=8 tools including a grouped money router; Standard ranks and caps tools at 10; Max sends all tools with parallel lookup hints. Hidden valid tools still execute when domain-enabled, and the chat context meter now displays the active tier chip (with an override dropdown in Advanced/Analyst mode). Also fixed a hardcoded subscription ID in test_smart_detector_duplicates.py. (`Life_Ledger_Server v11.10.3`).
- **`v13.10.2`** — Removed standalone Extras (Wrapped & Forms) tab from Settings sidebar; kept general_modules and added extras aliases to General > Extras; Grouped General settings into Everyday Basics, Daily Check-In & Health Goals, and collapsible Goals/Thresholds/Advanced accordion with sticky Save bar; Added dynamic Settings search sub-tab auto-jump and accordion auto-expand; constrained Settings content width to 920px (full width on Developer/Storage); Mobile parity: extras/general_modules redirect to Features & Modules, search keywords updated, and 44px touch targets on Settings rows/back/search (`Life_Ledger_Server v11.10.2`).
- **`v13.10.1`** — Constrained desktop feed width with Strava/UDisc-style split round cards; Lazy Esri satellite preview on GPS cards with styled topographic fallback; omitted completely when no GPS data; Added score distribution bar, stat chips, compact par-annotated scorecard strip, share button, and sleek footer (`Life_Ledger_Server v11.10.1`).
- **`v13.10.0`** — Contact lenses: track remaining supply (simple pairs count or separate Left/Right eye counts) with quick -1/+1/+6/+12/+30 buttons, low-stock threshold, and estimated run-out date; Contact lenses: Daily (1d), Weekly (7d), 2 weeks (14d), Monthly (30d), Quarterly (90d), Yearly (365d) presets plus inline custom days input (no browser prompt); New pair subtracts 1 and Undo restores it; Contact lenses: replacement dates, run-out date, low-stock and out-of-contacts reorder alerts now appear automatically in Reminders, Calendar, My Day, and desktop Notifications (toggleable via Settings -> Integrations); Unified Budget & Goals (#136): merged budgeting into Goals with Plan & Inputs, Summary & Trends, Assign Transactions, zero-dep .xlsx import preview, redistributed inline Smart Detectors, and upgraded auto-categorization (schema v38) (`Life_Ledger_Server v11.10.0`).
- **`v13.9.7`** — Desktop: Edit Home now also edits the sidebar (drag to reorder or move under a header, x to hide, + to show); New per-item 'Show in sidebar' switches in Settings > Home Screen and Sidebar; hiding never turns the app off; Phone: Home icon drag rewritten (long press carries straight into the drag, survives background refreshes, lift feedback, thumb-size badges, edge auto-scroll); Layout settings reorganised: Home Screen, Sidebar and App Layout pages grouped; phone App Layout has Home Screen, Navigation (inline tab list) and Display cards (`Life_Ledger_Server v11.9.7`).
- **`v13.9.6`** — Tool calls written as text are read even after a short sentence or under a change name, with one silent retry if the JSON is broken; AI chat is a fixed-height workspace so the Review Queue and chat history no longer slide under the top bars; Delete a downloaded Ollama model from the AI Assistant (🗑 with a confirm) (`Life_Ledger_Server v11.9.6`).
- **`v13.9.5`** — Settings → Apps & Modules has a Start page picker (My Day stays the default); My Day can now be turned off; the logo and app launch open your start page; If you turn off your start page app it switches back to My Day, or the first app left; Phone opens to the same start page and has the same picker (`Life_Ledger_Server v11.9.5`).
- **`v13.9.4`** — Contact lenses is now its own Health tab, so it highlights correctly on desktop and phone; Bigger Day counter with status badge, progress bar and replace-after date; Schedule chips (Daily, 2 weeks, Monthly, Custom), past pairs list, instant saves that roll back on error; Fixed an unclosed element in the phone lens card (`Life_Ledger_Server v11.9.4`).
- **`v13.9.3`** — Your own name (e.g. from imports) now merges into the single You player; old rows are renamed to You once (#145); Throws and pins only save from a fresh, accurate GPS fix (15 m, waits up to 8 s then flags weak ones); map shows the real accuracy ring and lets you tap to move a throw or pin (#139) (`Life_Ledger_Server v11.9.3`).
- **`v13.9.2`** — Life Hub Overview is now the Overview tab of My Day, and My Day is the locked home page (#143); Planner joins Reminders and Routines as a tab of Tasks & Planner, one sidebar entry, phone too (#144); Old links, saved start pages and Planner Home tiles still work; Planner stays off by default (`Life_Ledger_Server v11.9.2`).
- **`v13.9.1`** — Bills, Pay in 4 and Life Hub leave a $0 amount blank instead of showing $0.00 (stored numbers unchanged); Settings: App & System now sits at the bottom of the section list on desktop and phone; New Contact lens day counter in Health: Day X of your replacement cycle, due and overdue warnings, one-tap New pair with Undo, editable start date; off by default (Settings, Apps & Modules, Health) (`Life_Ledger_Server v11.9.1`).
- **`v13.9.0`** — New Settings → Apps & Modules page on desktop and phone: a main switch per app and a switch per tab (Mood, Sleep, Compare, Courses…), with search and presets; Turning an app off never deletes data and your tab choices are kept for when it comes back; Settings and privacy tabs can never be switched off; Switches sync across devices, and a phone can override them for itself; Health & Wellness groups Sleep, Activity, Body, Hydration and Mood under one Daily tracking tab so the sidebar is shorter; Navigation, search and links skip hidden tabs and fall back to the first visible one; old scattered toggles removed (`Life_Ledger_Server v11.9.0`).
- **`v13.8.9`** — Made in Basket now finishes the hole and moves to the next one; a holed hole is locked (Undo basket reopens it); Live round Essentials view: distance to basket, score and shot tracker, everything else under More (toggle in Settings → Disc Golf); Stats and Analytics merged into one Stats tab; Disc Golf settings moved into Settings; Rounds screen: removed the import button and filters (Search stays); Typed player names never auto-link to Social accounts; pick the friend instead (`Life_Ledger_Server v11.8.9`).
- **`v13.8.8`** — Meds view is now one grid column that cannot grow wider than the screen (iPhone clipping of + buttons, Dose/Hist/Edit, Undo); Includes pending disc golf round app edits (`Life_Ledger_Server v11.8.8`).
- **`v13.8.7`** — Social feed and profile rounds are now rich cards: to-par badge, throws, round time, cardmates, a GPS course sketch and a shaped hole-by-hole strip (side by side on desktop, Scorecard | GPS Map switch on the phone); Open Round App: Scorecard with per-hole distances, GPS Map with hole pills, and Stats (scoring bar, fairway, C1/C2 putting, scramble, OB) with a player selector for cardmates; Maps inside posts no longer trap page scrolling (one finger scrolls, two fingers or Ctrl + wheel move the map); Profile Rounds can show Cards or the classic Table, remembered per device; Shared round detail now carries hole distances and round time (additive; older apps and servers just hide them) (`Life_Ledger_Server v11.8.7`).
- **`v13.8.6`** — Phone: Meds, Check-In and every card with button rows now wrap inside the card at 360-390px instead of running off the right edge; Phone: the floating + button no longer covers the bottom card's buttons; Phone: status pills in row titles (1/2, Due today) are no longer cut off (`Life_Ledger_Server v11.8.6`).
- **`v13.8.5`** — Fixed raw JSON tool calls showing in the AI chat with local models such as qwen2.5-coder: calls the model writes as plain text are now run and the answer comes back in plain English; New compare_spending tool and a period option on query_transactions: the app works out the dates and labels every change UP or DOWN, so small models stop mixing up months and directions; The context chip shows data areas and lookups instead of '0 domains' when the assistant uses tools; a full context window now shows a visible warning (`Life_Ledger_Server v11.8.5`).
- **`v13.8.4`** — Phone: in-app tabs are now an underlined bar pinned under the header instead of bubble chips (Disc Golf, School, Vehicles, Health, Running, Money, Investments, Work, Metrics, Reminders, Social, Setup Hub, Server Admin); Filters and quick actions keep the chip style, so navigation and page content look different (`Life_Ledger_Server v11.8.4`).
- **`v13.8.3`** — Pins and tees you mark during a live round stay in that round; at the finish you choose whether they go on the course (Ask / Always / Never setting), so another player's round on the same course never changes; Collab rooms: anyone can add a pin or tee, only the room leader moves them or picks which is in play; offline finishes are kept and sent when you reconnect; Course sync fixes: two pushes at once no longer lose a pin, admin-decided moves settle instead of re-sending, edits made during a sync are kept, no-op pushes no longer bump the version (`Life_Ledger_Server v11.8.3`).
- **`v13.8.2`** — Phone buttons, chips, header icons, sheets and inputs are at least 44px tall; the Personal Hub no longer ships with a preset website; the Settings audit script checks 44px phone targets (`Life_Ledger_Server v11.8.2`).
- **`v13.8.1`** — Settings works on narrow windows and phones: the page list folds behind one button, grids no longer overflow, dialogs fit as bottom sheets, and a new "Set up on your computer" list appears on the phone.
- **`v13.8.0`** — Settings reorganised into six sections (Online & Social, Appearance, Layout & Navigation, Sync & Data, App & System, Apps & Features) with new gathered pages.
- **`v13.7.0`** — Optional private plugin loader, off by default; plugins live outside the repos and run isolated.
- **`v13.6.x`** — AI Assistant: streaming chat, auto-detected local models, read-only data tools, per-area privacy switches and scheduled automations.
- **`v13.5.x`** — Global Search overhaul: ranked results and category tabs, now on the phone too.
- **`v13.4.0`** — Reminders quick add and per-reminder alerts, with School assignments inside Reminders.
- **`v13.3.x`** — Settings › Repair, clear Keep / Disconnect labels on bank connections, Mark paid for cards and loans, Apple Card statements without duplicates.

---
---

# Developer guide

## Architecture

```text
Browser UI (zero-framework ES6 + CSS variables)
  Desktop: static/   ·   Mobile PWA source: mobile/   ·   Web Crypto (AES-256-GCM, PBKDF2, HKDF)
        │  HTTP JSON  127.0.0.1:8742  (/api/*)
        ▼
Python backend (stdlib ThreadingHTTPServer, SQLite WAL, additive migrations)
  backend/server.py (routes) · backend/db.py (schema, settings, APP_VERSION) · feature modules
        │  optional: blind ciphertext relay (/api/sync/relay → /sync/v1/*)
        ▼
Life_Ledger_Server: opaque blobs, wrapped DEKs, account metadata, stateless Plaid / mail relays
```

## Layout

| Path | What |
|---|---|
| `app.py` | Entry point (`--host`, `--port`, `--no-browser`), schedulers, auto-backup |
| `backend/` | Stdlib-only Python: `db.py`, `server.py`, bank sync (`plaid_sync`, `plaid_rules`, `transfer_matcher`), `search*`, `ai_*`, `plugins.py`, `sync_local.py`, `git_updater.py` / `updater.py`, `changelog.py` and more |
| `static/` | Desktop web app (`index.html`, `app.js`, `views.js`, shared catalogs and rule files) |
| `mobile/` | **Source of truth for the Mobile PWA** |
| `electron/` | Standalone-window wrapper |
| `installers/`, `scripts/` | Release and installer tooling, helper scripts |
| `tests/` | Stdlib `unittest` suite |
| `docs/` | Plugin contract and examples |

Keep these in mind:

- **Never edit `../life_ledger_server/pwa/`** by hand. Edit `mobile/` or the shared `static/` file and run `python3 package_pwa.py`.
- **Legacy names stay** (`pulse_finance.db`, `PULSE_*` env vars, `window.Pulse*Crypto`) because renaming would break existing installs.
- **Python↔JS rule pairs** (search ranker, Plaid, statement reconcile, duplicates, cash advance, shopping, vehicle history, plugins) are duplicated on purpose and must be edited together.
- More detail: [ARCHITECTURE.md](ARCHITECTURE.md) and [CLAUDE.md](CLAUDE.md).

## Run, test, package

**Never point a dev run at your real `data/`.** Use a scratch directory and a spare port:

```bash
LIFELEDGER_DATA_DIR=/tmp/ll_dev python3 app.py --no-browser --port 8799

python3 -m unittest discover -s tests          # one file: python3 -m unittest tests.test_search

python3 -m py_compile backend/*.py app.py package_pwa.py installers/*.py
node --check static/app.js && node --check static/views.js && node --check mobile/app.js

python3 package_pwa.py      # rebundle the Mobile PWA into ../life_ledger_server/pwa
python3 package_clean.py    # build lifeledger-portable.zip (excludes data/, *.db, .env)
```

Delete the `__pycache__` folders after a `py_compile`.

## Releasing

Every change ships as a release. From `finance_manager/`:

```bash
python3 release.py patch "Title" -n "highlight" [-n "another"]   # add --dry-run to preview
```

It bumps both repos, adds changelog and README entries, rebundles the PWA, runs the syntax checks, then commits and pushes. Most releases are **patch** bumps. Minor or major bumps are for real milestones. For risky work use `--branch Beta` (or `ALPHA`), then `python3 release.py promote ALPHA Beta` and `promote Beta main`.

A push to `main` makes CI build and publish the GitHub Release once per version (installers, AppImage, `.deb`, Arch package, portable zips). `Beta` / `ALPHA` pushes only build downloadable workflow artifacts.

## Security design (short)

- **Zero-knowledge sync.** Passwords never leave the client. Mode B wraps a random 256-bit key with a master passphrase (PBKDF2-SHA256), and Mode A derives a separate `auth_hash` and RAM-only `vault_key` with HKDF. A 32-character Recovery Key wraps a second copy.
- **Vault and Lockdown Ledger** can use the account key or a passphrase. "Keep me signed in" stores only non-extractable `CryptoKey` handles.
- **Local-only secrets:** sync bearer tokens (`data/sync_local.json`, `0600`) and bank credentials never enter SQLite, backups or synced snapshots.
- **AI** never gets a database handle. It uses read-only tools gated by per-area consent, and writes go only through the Review Queue.
