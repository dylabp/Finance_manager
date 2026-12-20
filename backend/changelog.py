"""Release changelog covering every Dylan's super awesome amazing tracker update."""

CHANGELOG = [
    {
        "version": "1.19.0",
        "date": "2026-12-19",
        "title": "Unified Settings → Imports Hub, Promoted Calendar & iCloud / Google / .ics Calendar Sync",
        "highlights": [
            "Moved all data import tools out of the main sidebar into a dedicated Settings → Imports tab covering Bank/Card Statements (CSV/OFX/JSON), Running GPS (.GPX/.TCX) & Garmin, Disc Golf UDisc CSV, and External Calendars (.ics / webcal://) plus Recent Statement Import Logs.",
            "Removed the 'Import' pill from Transactions and 'Import GPS' from the Running Log sidebar tree; added compact '⇪ Import' shortcut buttons right beside the Add buttons on Transactions, Running Log, Disc Golf, and Calendar that jump directly to their matching Settings → Imports section (and highlight it!).",
            "Promoted Calendar into the top Hub sidebar section (alongside My Day & Daily Check-In) and expanded it with Month Grid | Upcoming 30 Days Agenda | Feeds & Sync tabs.",
            "Added zero-dependency RFC 5545 iCalendar (.ics) parser & feed sync (backend/ical.py + calendar_feeds & external_events SQLite tables, schema v14, 43 tables): subscribe to iCloud, Google Calendar, Outlook, Canvas LMS, or any .ics / webcal:// URL, or drop in local .ics files.",
            "Synced external calendar events automatically appear in both the master Calendar and My Day at a Glance (with Hide/Show, per-feed Sync, and Sync All).",
        ],
    },
    {
        "version": "1.18.0",
        "date": "2026-12-19",
        "title": "UDisc CSV Importer, Disc Stability Override & Full Personal Bests Pages",
        "highlights": [
            "Added Stability Override selector on discs (Auto from Turn + Fade, Overstable, Stable / Neutral, or Understable) backed by disc_golf_discs.stability_override so beat-in or mis-rated discs categorize accurately in Bag Analytics.",
            "Added automatic offline UDisc CSV importer (backend/udisc.py + '⇪ Import UDisc CSV' button on Disc Golf): parses classic & modern UDisc exports, preserves exact Par rows and hole-by-hole scores, groups multi-player rounds, auto-selects 'Me', detects duplicates, and previews before importing.",
            "Added a dedicated Personal Bests page in Running Log covering 18 distances (400m, 800m, 1K, 1,500m, 1 Mile, 2K, 3K, 2 Mile, 5K, 4 Mile, 5 Mile, 10K, 15K, 10 Mile, Half Marathon, 20 Mile, Marathon, 50K) plus 6 volume/effort PBs (Longest Run, Longest Duration, Most Elevation, Best Avg Pace, Best Week, Best Month) with GPS sliding-window segment detection.",
            "Added Shoe Usage & Wear Bars right on the Running Personal Bests page showing miles used, % remaining, and wear status for every shoe in your rotation.",
            "Added a dedicated Personal Bests page in Disc Golf covering Best 18-Hole Score, Best vs. Par, Best 9-Hole Round, Best Front/Back 9, Most Birdies, Most Aces (Round & Career), Bogey-Free Streak, Best Par-or-Better %, Fewest OBs (18h), Biggest Win Margin, and Best Score by Course.",
            "Added manual Personal Best overrides (new SQLite table personal_best_overrides, schema v13, 41 tables) on every Running and Disc Golf PB card with smart time parsing (m:ss / h:mm:ss) and 1-click Revert to Auto.",
        ],
    },
    {
        "version": "1.17.1",
        "date": "2026-12-19",
        "title": "Adjustable Running Weekly Mileage Range (Up to 1 Year)",
        "highlights": [
            "Added 4W | 8W | 12W | 26W | 1Y range selector pills on the Running Log Weekly Mileage chart (clamped to 52 weeks / 1 year max on the backend).",
            "Your selected weekly mileage range persists across restarts via running_weekly_weeks in settings.",
            "Added hover tooltip on Weekly Mileage bars and decoupled the 4-week volume delta calculation from the selected chart window so Analyst metrics stay accurate even on 4W view.",
        ],
    },
    {
        "version": "1.17.0",
        "date": "2026-12-19",
        "title": "Universal Chart Pan & Zoom, Full-Width GPS Telemetry & Strava/Garmin Detail Views",
        "highlights": [
            "Added universal mouse-wheel zoom, click-drag pan, double-click reset, and + / − / ↺ toolbar controls to every interactive Line, Area, and Bar chart across the entire hub (Running, Wellness, Disc Golf, Finance, Metrics, Spark, Paystubs, School, Investments, Subscriptions & Credit).",
            "Stacked the offline GPS Route Map (340px / 320px tall) and Elevation Profile (220px tall) one under the other at 100% full width in both the Run Detail view and the GPS Import Preview.",
            "Upgraded the GPS Route Map with up to 14× zoom & pan, mile markers, Route / Pace / Elevation / HR color-coding pills, synchronized hover cursor dot, and zoom-range segment highlighting.",
            "Added Strava/Garmin-style Basic | Advanced detail views for individual runs (1040px wide modal): 12 pro metrics (Est. GAP, Best Split, Pace CV%, Cardiac Efficiency, Stride Length, Grade Range, Moving Eff., Negative Split, Elev Loss, Cal/mi), synchronized full-width Pace Stream (inverted faster=up + dashed avg line), Heart Rate Stream (Z1–Z5 color bands), Grade % uphill/downhill profile, HR Zone time distribution, and enhanced Per-Mile Splits analysis table.",
            "Added Basic | Advanced detail modals for individual Disc Golf rounds (multi-player zoomable cumulative +/- trajectory chart, scoring distribution bars, Front/Back 9, Bogey-Free streak, Bounce-Back %, Par 3 vs Par 4+ avg, Hardest/Best holes) and Wellness workouts (Cal/min burn rate, Cal/mi, avg pace, 30-day same-type comparison chart).",
        ],
    },
    {
        "version": "1.16.0",
        "date": "2026-12-19",
        "title": "Custom Categories, Graph Styles, Unit Fixes, Disc Golf Par Checkbox & Full Mode Coverage",
        "highlights": [
            "Fixed dollar signs ($) appearing on non-money charts: Wellness Active Minutes now shows 'min', Running mileage shows 'mi', Pace shows 'm:ss/mi', Disc Golf & Credit show plain scores, and Wellness metrics show exact units (lb, h, oz, steps).",
            "Upgraded static/charts.js so every chart supports Bar, Line, and Area styles plus configurable gridlines, smooth curves, and data points — configurable in Settings → Graphs & Display and via inline chart-type pills.",
            "Added Rocket-Money-style Settings → Categories tab backed by a new SQLite categories table (schema v12, 40 tables) with icons, colors, groups, Fixed vs. Discretionary flags, weekly budgets, live tx counts/30d totals, rule counts, and 1-click Apply All Rules retroactively.",
            "Clearly separated Finance & Wealth vs. School, Life & Hobbies in both the sidebar and Life Hub Overview while keeping everything in one unified hub.",
            "Disc Golf By-Hole scoring now defaults all holes to Par 3 with a 'Customize hole pars (Par 4/5/etc.)' checkbox to edit individual holes.",
            "Added rich Advanced & Data Analyst telemetry strips across Running Log (Riegel race predictions, ACWR 7d/28d, pace CV%, elev/mi, negative-split %, cardiac efficiency, surface averages), Wellness, Disc Golf, Subscriptions, Credit, Vehicles, School, Assignments, Spark, Paystubs, Taxes, Investments & Goals.",
        ],
    },
    {
        "version": "1.15.0",
        "date": "2026-12-19",
        "title": "Disc Golf Hole-by-Hole Scorecard & Round Editing",
        "highlights": [
            "Added a Quick Totals | By Hole toggle in the Log / Edit Disc Golf Round modal so you can score rounds either with the original totals method or hole-by-hole.",
            "Interactive hole-by-hole grid supports custom hole counts (9/12/18/27+), editable per-hole Par values, live UDisc-style color coding (Ace, Eagle, Birdie, Par, Bogey, Double+), and instant live totals/birdies/pars/bogeys/aces calculation.",
            "Saved hole-by-hole rounds display an expandable color-coded scorecard with Front 9 / Back 9 (Out/In) subtotals inside Rounds & Scores.",
            "Added Edit Round support (PUT /api/disc-golf/rounds/{id}) and safe hole_pars migration on disc_golf_rounds.",
        ],
    },
    {
        "version": "1.14.4",
        "date": "2026-12-19",
        "title": "Fix Click Interceptor Caused by html[data-mode]",
        "highlights": [
            "Fixed the root cause blocking clicks on Settings tabs, Disc Golf, Running Log, Vehicles, and all page buttons: v1.14.0 set data-mode on <html>, causing e.target.closest('[data-mode]') to match <html> and return early on every click.",
            "Scoped the mode toggle selector strictly to '.mode-btn[data-mode]'.",
        ],
    },
    {
        "version": "1.14.3",
        "date": "2026-12-19",
        "title": "Button & Settings Tab Click Reliability Fix + Client Error Logging",
        "highlights": [
            "Fixed Settings tabs overflow by wrapping .subtabs cleanly with explicit type=\"button\" and instant cached tab switching.",
            "Attached direct .onclick handlers to all page buttons & tabs inside the main content area (matching how the top-bar Import & Add Entry buttons work) with a shared dedup guard so clicks never get missed.",
            "Fixed openModal() Basic/Advanced heuristic so dynamic modal sections (like Disc Golf Players & Scores) are never hidden in Basic mode.",
            "Added visible client error toasts and POST /api/system/client-error logging to data/pulse-finance.log.",
            "Switched static assets to Cache-Control: no-store and bumped cache-busting query string to ?v=1.14.3.",
        ],
    },
    {
        "version": "1.14.0",
        "date": "2026-12-19",
        "title": "Data Analyst Mode, Credit Monitoring, My Day, Daily Check-In & Settings Revamp",
        "highlights": [
            "Added 3-way top-bar mode toggle: Basic | Advanced | Data Analyst — exposing mean/median/IQR/P75/P90/P95/StdDev, zero-spend %, cash runway, savings rate, income CV%, merchant HHI, statistical outliers, weekday spending bars, 6-month velocity, debt avalanche/snowball matrix, subscription drag %, and cross-hub correlations.",
            "Added Finance → Credit Monitoring for manual Equifax, Experian & TransUnion score tracking with multi-bureau trend chart, score bands/deltas/spread, target goal, factor snapshots, staleness reminders, and live credit card utilization paydown targets (30%/10%/1%).",
            "Added Hub → My Day at a Glance (everything due/overdue/scheduled today + tomorrow preview with inline Pay & checkbox actions).",
            "Added Hub → Daily Check-In (fast end-of-day page combining quick transactions, wellness/habits with goals, workout/run/Spark actions, due bills/assignments, reflection, streak counter & completion checklist).",
            "Revamped Settings & Rules into 7 focused tabs (General & Hub, Sections, Finance/Subs/Credit, Taxes & Work, Integrations, Rules & Backups, Advanced & Server), added default startup page & daily goals, and fixed stale preset/version strings.",
            "Fixed 5 stale dead write blocks accidentally left inside do_GET in backend/server.py (backup schema v11, 39 tables).",
        ],
    },
    {
        "version": "1.13.0",
        "date": "2026-12-19",
        "title": "Subscriptions & Auto-Bills, Life Hub Theme & Universal Basic/Advanced Modals",
        "highlights": [
            "Added Finance → Subscriptions & Bills (backend/subscriptions.py) supporting subscriptions, recurring bills, auto-renewals, memberships, free/intro trials, variable bills, split/share costs, custom frequencies, pause/resume, cancel URLs, and color tags.",
            "Auto-pay items automatically pull from their linked checking, savings, or credit card account on startup & hourly (creating real linked transactions, updating account balances & snapshots, and advancing next due dates with idempotent duplicate protection).",
            "Added 12-month projected cash outflow bar chart, category/type breakdowns, charge history log, Process Due Now button, and manual Pay / Charge Now modal for variable bills.",
            "Integrated Subscriptions & Bills into Life Hub Overview, Calendar Summary (pink dots), Backup Schema v10 (37 tables), and Sections toggle.",
            "Re-themed app as a Personal Life Hub (greeting banner, live module pills, quick-add actions, Hub topbar gradient, Life & Assets group).",
            "Added universal Basic | Advanced mode toggle bar inside every add/edit modal form (preserving typed values on switch, hiding optional extra fields in Basic mode).",
        ],
    },
    {
        "version": "1.12.0",
        "date": "2026-12-18",
        "title": "Direct Garmin Connect Sync (Windows/Linux, Auto-Daily + Manual)",
        "highlights": [
            "Added optional garminconnect integration (backend/garmin.py) keeping the core app 100% zero-dependency when not installed.",
            "Pulls recent runs directly from Garmin Connect (downloads full GPX for route maps, elevation profiles, HR, cadence & per-mile splits, with treadmill/indoor metadata fallback) and optionally syncs daily steps & sleep into Wellness.",
            "Supports togglable once-per-day automatic background sync (hourly check while open) plus one-click Sync Garmin Now button.",
            "Handles Garmin 2FA/MFA verification and stores only local OAuth session tokens in data/garmin_tokens/ (never saves passwords to SQLite or backups).",
            "Added setup-garmin.bat (Windows 1-click installer) and setup-garmin.sh (Linux/macOS helper).",
        ],
    },
    {
        "version": "1.11.0",
        "date": "2026-12-18",
        "title": "Standalone Desktop App (Electron + App-Mode Fallback)",
        "highlights": [
            "Added zero-npm Electron desktop wrapper (electron/main.js, package.json, icon.svg, icon.png) that uses your system Electron directly (e.g. /usr/lib/electron44/electron on CachyOS).",
            "Single-instance window lock, auto-start & clean shutdown of the local Python backend on close, dark splash background, external link handling, and Ctrl+R / F5 / F12 shortcuts.",
            "Updated run.sh and app.py with automatic fallback: Electron → tabless Chrome/Brave/Edge --app= window → default browser tab (use --browser for a normal tab).",
            "Updated Restart Server to replace the Python process in-place via os.execv on Linux/macOS so Electron stays linked to the backend PID.",
            "Updated install-shortcut.sh to attach the custom generated app icon.",
        ],
    },
    {
        "version": "1.10.0",
        "date": "2026-12-18",
        "title": "Offline Strava-Style Running Log + GPX/TCX Garmin Import",
        "highlights": [
            "Added Running Log tree under Hobbies & Health with Overview & Metrics, Activities, Import GPS (GPX/TCX), and My Shoes.",
            "Built zero-dependency GPX & Garmin TCX parser extracting Haversine distance, moving/elapsed time, auto-pause, elevation gain, HR, cadence, calories, per-mile splits, and downsampled route tracks (with duplicate detection).",
            "Added offline Strava-style Activity Detail modal with orange GPS route map canvas, elevation profile chart, and visual per-mile pace splits.",
            "Added Personal Records (1mi, 5K, 10K, Longest Run, Most Elev, Fastest Avg Pace), 12-week mileage bars, pace trend line, run type donut, weekly streak, and running shoe wear tracker.",
            "Added Basic + Advanced manual run logging modes (backup schema v9).",
        ],
    },
    {
        "version": "1.9.1",
        "date": "2026-12-18",
        "title": "Rebrand to Dylan's super awesome amazing tracker",
        "highlights": [
            "Renamed the app everywhere user-facing (title, sidebar, desktop shortcut, Windows/Linux launchers, changelog, backups, and docs) to Dylan's super awesome amazing tracker.",
            "Kept internal database/file names compatible so existing data and backups keep working seamlessly.",
        ],
    },
    {
        "version": "1.9.0",
        "date": "2026-12-18",
        "title": "Collapsible Tree Sidebar, Changelog, Disc Golf & Wellness",
        "highlights": [
            "Added collapsible downward tree sub-tabs in the sidebar for Disc Golf and Wellness (and System / Hobbies).",
            "Added Changelog tab under System documenting every single update from v1.0.0 to v1.9.0.",
            "Added in-depth Disc Golf section with Overview & Metrics (score-to-par trend, course breakdown, player leaderboard), multi-player Rounds & Scores, and My Bag (flight numbers, stability breakdown, speed bars, category donut).",
            "Added Wellness section with workout tracking, daily check-ins (weight, sleep, water, steps, energy, mood, soreness), streak counter, weekly active-minutes bars, and trend charts.",
            "Added disc_golf and wellness toggles to Sections / Modules, Complete Overview, and Calendar Summary (backup schema v8).",
        ],
    },
    {
        "version": "1.8.0",
        "date": "2026-12-18",
        "title": "Complete Overview Hub, Sidebar Revamp & Disable Sections",
        "highlights": [
            "Renamed Dashboard to Finance Dashboard and grouped all finance items at the top and School/Misc/System at the bottom.",
            "Added Complete Overview as the new home hub showing everything enabled across finance, work, school, and life.",
            "Added Settings → Sections / Modules menu with 1-click presets (Enable All, Finance Only, Finance + School) so friends can hide unused tabs with zero data loss or broken loans.",
        ],
    },
    {
        "version": "1.7.0",
        "date": "2026-12-18",
        "title": "Assignments, Work Schedule & Master Calendar Summary",
        "highlights": [
            "Added Assignments tracker linked to School classes with 6 sort modes, filters, Group by Class view, per-class progress bars, and one-click checkboxes.",
            "Added Work Schedule tab supporting single shifts, repeating weekly schedules (days × weeks), live hours/gross/net pay preview, and whole-series deletion.",
            "Added Calendar Summary button above Export Backup aggregating shifts, paydays, bills/Pay-in-4s, assignments, appointments, upkeep, school, vehicles, and goals.",
        ],
    },
    {
        "version": "1.6.5",
        "date": "2026-12-18",
        "title": "Smart Statement Import Account Auto-Matching",
        "highlights": [
            "Importer now auto-detects the target account using OFX/QFX <ACCTID> & <ORG> tags, filename last-4/institution clues, and Discover/Chase CSV fingerprints.",
            "Highlights matched accounts with an Auto-matched badge explaining why, or prompts you in amber if unsure.",
        ],
    },
    {
        "version": "1.6.0",
        "date": "2026-12-18",
        "title": "Full Tabbed Settings, One-Click Restart & Safe ZIP Updater",
        "highlights": [
            "Moved System → Settings & Rules to the bottom of the sidebar with 4 organized tabs (later 5 with Sections).",
            "Added Age 50+ IRA catch-up toggle, auto-log Spark/paystub toggles, vehicle/upkeep due-soon thresholds, and import logs table.",
            "Added Advanced & Server tab with diagnostics, table counts, log viewer, Reset Default Settings, one-click Restart Server, and Safe Drop-In ZIP Updater that protects data/, *.db, and *.log.",
        ],
    },
    {
        "version": "1.5.0",
        "date": "2026-12-18",
        "title": "Schedule & Upkeep (Long-Term Reminders + Appointments)",
        "highlights": [
            "Combined long-term recurring upkeep (deep cleaning, renewals, tech backups) and one-time appointments into one Misc → Schedule & Upkeep tab.",
            "Added Overdue / Due Soon / On Track badges, countdown pills, and one-click Done rollover (backup schema v6).",
        ],
    },
    {
        "version": "1.4.0",
        "date": "2026-12-18",
        "title": "Auto Daily Stock/Crypto Prices & Weekly Check-In",
        "highlights": [
            "Added free Yahoo Finance daily quote fetcher (stocks, ETFs & crypto) running once per day in the background plus manual Refresh Live Prices button.",
            "Added + Log Prices / Shares modal for fast offline/weekly check-ins, Robinhood-style Portfolio Value History chart, and 1D gain/loss column (backup schema v5).",
        ],
    },
    {
        "version": "1.3.0",
        "date": "2026-12-18",
        "title": "Notes Tab & Multi-Vehicle Garage (AutoZone-Style)",
        "highlights": [
            "Added Misc → Notes with folders, pinning, tags, search, and account linking.",
            "Added Misc → Vehicles supporting multiple cars, specs, linked car loans, odometer history, repeating maintenance schedules (miles/months/both) with Check Off, and AutoZone-style service & parts records (backup schema v4).",
        ],
    },
    {
        "version": "1.2.0",
        "date": "2026-12-18",
        "title": "School & Semesters Linked to Student/Private Loans",
        "highlights": [
            "Added School section for past, current, and future semesters with itemized costs, paid/unpaid toggles, scholarships/grants, courses & GPA tracking.",
            "Added one-click Sync to Loan rolling disbursements into linked loan accounts, projected graduation debt, and est. 10-year monthly payment (backup schema v3).",
        ],
    },
    {
        "version": "1.1.0",
        "date": "2026-12-18",
        "title": "Portable Launchers, Cloud JSON Backups, Multi-Job, Payments & Goals",
        "highlights": [
            "Added portable Full Backup Export/Restore (.json), Windows run.bat launcher, clean shareable zip packager, and portable %k .desktop + install-shortcut.sh.",
            "Upgraded Jobs & Paystubs to multi-job management with pay rates, OT multipliers, and live net pay preview.",
            "Added Pay buttons on all credit cards, Pay in 4s, car loans, and student loans.",
            "Added custom Goals tab with emoji icons, target dates, and weekly savings pace calculator.",
        ],
    },
    {
        "version": "1.0.0",
        "date": "2026-12-18",
        "title": "Initial Pulse Finance Launch",
        "highlights": [
            "Built zero-dependency Python stdlib + SQLite + Robinhood-inspired dark UI for CachyOS Linux.",
            "Included Basic (weekly) & Advanced (ledger + CSV/OFX/JSON import) modes, Metrics & Trends, Accounts & Debts, Walmart Spark 2026 split-mileage tracker, McDonald's biweekly paystubs, 2026 In-Depth Taxes, and IRAs & Stocks.",
        ],
    },
]
