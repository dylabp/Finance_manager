# Changelog

A condensed history of LifeLedger (desktop app + Mobile PWA), grouped by milestone. Each entry is a summary, not every release. The complete per-release notes ship inside the app (**Changelog** tab) and live in `backend/changelog.py`.

Versions are paired with the [Sync Server](https://github.com/dylabp/Life_Ledger_Server): the app's `X.Y.Z` pairs with a server `X-2.Y.Z` of the same kind of bump. Format loosely follows [Keep a Changelog](https://keepachangelog.com).

## 13.8.x — Settings for every screen size (2026-12-30)

### Added
- Settings is now six sections on desktop and phone: Online & Social, Appearance, Layout & Navigation, Sync & Data, App & System, Apps & Features.
- New gathered pages: Top Bar & Menus, Text & Accessibility, Search, Detail Modes, Home Screen, AI Assistant, Plugins.
- A "Set up on your computer" list on phone Settings for pages that only exist on desktop.

### Changed
- Narrow desktop windows fold the page list behind one button and show dialogs as bottom sheets.
- Phone buttons, chips, header icons, sheets and inputs are at least 44px tall.
- The Personal Hub no longer ships with a preset website.

### Fixed
- Phone Global Search settings and Bug Reporter pages that failed to load.
- Forms and wide grids no longer run off the right edge of a small window.

## 13.7.0 — Private plugins

### Added
- Optional plugin loader, off by default. Private apps, views, settings panels and routes live in a folder outside the repos, so updates never touch them. Plugins use a small `ctx` API and run isolated, so a broken plugin can't break the app. See `docs/PLUGINS.md`.

## 13.6.x — AI Assistant revamp

### Added
- Local-first streaming chat with a Stop button and context meter. Auto-detects Ollama, LM Studio, llama.cpp and Jan, reads each model's real context window, and sizes the prompt to fit.
- Read-only lookup tools for exact spending and income maths, the app's own analytics, keyword search and record lookups.
- Per-area privacy switches (cycle, mail, file cabinet, vault index, anger log) and a one-time consent before any online provider receives data.
- Daily, weekly and monthly AI automations that run on their own and retry if the model is asleep.

### Changed
- The AI Assistant is now a regular feature (*Settings → Apps & Features*) instead of a Developer Mode option. Passwords and the vault stay blocked.
- Anything the AI wants to change still waits in the Review Queue.

### Fixed
- The AI briefing was missing gig, running and disc golf summaries.

## 13.5.x — Global Search overhaul

### Added
- Relevance-ranked results (title match, recency, open vs done) with category tabs and counts.
- Many more searchable things: workouts, food, bills, goals, meds, shopping, files, vehicles and service records, classes and work.
- Search on the phone with the same ranking and tabs, plus a settings page to choose what is searched.

### Changed
- Word order no longer matters.

## 13.4.0 — Reminders quick add

### Added
- Quick-add bar on desktop and phone: `Call dentist fri 3pm !high #health` fills in date, time and priority, with a preview and one-tap date chips.
- Per-reminder alerts, and School assignments shown inside Reminders.

### Changed
- The full form is grouped into Repeat & alert, Notes & subtasks, and opens already filled in from the quick-add line.

## 13.3.x — Bank connections, Apple Card and Repair

### Added
- **Settings › Repair**: every manual repair and cleanup tool in one place. Small safe problems (lost bank links, duplicate bank rows, missing last-four digits, old connection errors) now fix themselves after each sync and at startup.
- **Mark paid** for cards and loans when the app can't see the payment. It records nothing and changes no balances.
- Apple Card statement import (CSV/OFX) with correct signs.
- Bank connections are labelled *Working · keep*, *Needs reconnect* or *Extra · safe to disconnect*.

### Changed
- A statement line now **confirms** a purchase your iPhone Wallet automation already logged instead of adding a second copy. Deleting the import brings the tap back.
- Manually linking a checking transaction to a card payment counts as a real payment.

## 13.2.x — Setup Hub, Metrics & Trends

### Added
- **Setup Hub**: one place to set up and check every feature, on desktop (13.2.0) and phone (13.2.1), plus a "Finish setup" reminder.
- **Metrics & Trends**: Trends and Money tabs in one app, mirrored on the phone.

### Changed
- Social "View Profile" opens as a focused view.

### Fixed
- **Plaid:** re-linking a bank no longer duplicates accounts. Stale connections collapse, history is adopted from the old link, and investment-only banks sync cleanly. There is a one-click repair.
- Spending Breakdown no longer counts brokerage buys, sells and rebalances.
- Linux and macOS no longer check for the Windows-only desktop window.

## 13.1.x — Notifications and sync safety

### Added
- Notifications overhaul: one read state across devices, a desktop alert bell, device-aware pushes, and a choice of which device reminds you.

### Changed
- Notifications stop repeating and spamming, and pings are DST-safe.
- Navigation parity: one gate for every app list, matching names and framed tab bars on desktop and phone.

### Fixed
- **Sync:** unsynced phone edits are never replaced by a pull (13.1.3).

## 13.0.x — Shopping List and Routines

### Added
- Optional smart pricing, trip estimates, and Kroger / Open Prices lookups on the Shopping List.

### Changed
- Routines is now a tab of **Reminders & Tasks**.
- The Shopping List no longer touches your accounts.

### Fixed
- Dead empty-state buttons (File Cabinet wizard, Workout Plans), the daily year-end odometer nag, and trip-log rendering.

## 12.20–12.23 — One app per area

### Added
- **Shortcuts:** send sleep, weight and more from iPhone Shortcuts, plus runs (12.22).
- Cash-advance detection (12.21.10), and Smart Detector automations for duplicates, bills and alert reminders (12.21.0).
- Maintenance records overhaul for Vehicles (12.21.12).
- Automatic GitHub releases, a real Windows app, and tidy folders (12.20.0).

### Changed
- Apps consolidated so the sidebar stays lean: **Investments & Retirement** (12.21.1), **Transactions & Bills** (12.21.2), a roomier **Health & Wellness** with standalone **Running** (12.21.3), **School** (12.21.4), **Vehicles** (12.21.5), **Work & Gigs** (12.21.8), and **Financial Plans** inside the Finance Dashboard (12.21.9). Credit moved into Accounts & Debts (12.23.1).
- Sub-features live inside their app, with an arrow-only sidebar and opt-in shortcuts (12.23.0).

### Fixed
- Deletes now stick across devices, and deleting your only items syncs (12.19.6, 12.20.3).
- Spark earnings are no longer double-counted, and transfers and withdrawals no longer count as earnings (12.9.1, 12.20.9).
- Vehicle history and maintenance records (12.21.12).

## 12.0–12.19 — Social, Mail, Trends and duplicates

### Added
- **Social** is opt-out and automatic: disc golf rounds sync to friends, with a tab for every player, kudos and comments, a real phone tab, and rounds that open with full scorecard and GPS. Rounds only merge when played in the same Collab Room.
- Mail: a 3-step setup with auto-detected provider, a phone-friendly reader and composer, and private draft autosave.
- Trends page with comparisons, custom windows and reordering, and a Plans Roadmap with on-track status and milestones.
- Calendar quick add and "What shows here" switches, and a workout effort slider (1-10).
- Mobile Work & Gig with full desktop parity.

### Changed
- Duplicates: **Merge into one** with Undo, tighter matching, and a synced "not a duplicate" (12.0.0).
- Sample data stays local (12.15.0). Calendar and Mail were simplified for beginners.

## 8.6–11.x — School Manager, Overhaul and Check-In

### Added
- **School Manager** B1-B6: grades, GPA and what-do-I-need, exam countdown, degree planner, study timer and lab logs, and an Overview page.
- Step-by-step iPhone Shortcuts and widget setup, and Settings as its own app on mobile.
- Guided Check-In Wrap-up and a unified Today / My Day.
- Vehicles: log past service; Home Upkeep joined Routines.
- Release tooling: one-command releases and ALPHA to Beta to main promotion.

## 8.0–8.5 — Hardening and hubs

### Added
- Integrations hub: choose what shows on Calendar, Reminders, My Day and Notifications (8.5).
- Reminders revamp with Calendar integration (8.4).
- Advanced medication dose changes and titration (8.1), and disc golf scramble / doubles mode (8.2).

### Changed
- Full security hardening, data-safety audit and efficiency cleanup (8.0.0).
- Accurate schema version everywhere and precise chart axes (8.3).

## 1.x–7.x — Foundations (2026-12-18 to 2026-12-25)

### Added
- Local-first SQLite finance manager growing into a life hub: accounts, transactions, bills, goals, work and gig tracking, school, vehicles, health, running and disc golf.
- End-to-end-encrypted sync with a self-hosted server, and the Mobile PWA.
- Plaid Free Trial bank sync replacing the discontinued Teller.io API, with auto-locking of manually edited balances.
- The four-mode interface (Basic / Simple / Advanced / Analyst), 26+ themes, Privacy Center, Safe & Vault, Lockdown Ledger, 2FA, KDE Plasma and Rainmeter widgets, a global search bar and a personal bug reporter.
- Windows installer, AppImage, `.deb` and Arch packages.
