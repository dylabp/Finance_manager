# Dylan's super awesome amazing tracker

A modern, local-first **Personal Life Hub** (finance, work, school, vehicles, upkeep, notes, disc golf, wellness, and offline Strava-style running log) built for **CachyOS Linux** & **Windows** with **zero external dependencies** (pure Python stdlib + SQLite + HTML/CSS/Canvas + zero-npm system Electron wrapper).

## Quick Start

**Linux (CachyOS / any distro):**
```bash
cd /home/dylanp/.gemini/antigravity/scratch/pulse-finance
./run.sh
```

**Windows (portable — zero pip installs!):**
1. Install Python 3 (from python.org or `winget install Python.Python.3.12`)
2. Unzip `pulse-finance` anywhere
3. Double-click **`run.bat`** (or run `python app.py`)

This launches **Dylan's super awesome amazing tracker** as its own **standalone desktop app window** (no browser tabs or URL bar!):
- On **CachyOS Linux** (where system Electron is installed, e.g. `/usr/lib/electron44/electron`), `run.sh` automatically launches the zero-npm **Electron** desktop shell (`electron/main.js`) with single-instance focus, custom icon, and automatic Python backend start/stop when you close the window.
- On systems without Electron (e.g., Windows out of the box), `app.py` automatically falls back to a tabless **Chrome / Edge / Brave `--app=` standalone window**.
- All data stays private on your machine in `data/pulse_finance.db` at **http://127.0.0.1:8742**.

### Optional Flags

- `python3 app.py --port 9000` — use a different port
- `python3 app.py --browser` — open in a normal browser tab instead of standalone app mode
- `python3 app.py --no-browser` — start server without opening any window
- `PULSE_ELECTRON=/path/to/electron ./run.sh` — use a specific Electron binary

### Optional: Direct Garmin Connect Sync (Windows / Linux)
To pull runs (with full GPS routes, HR, cadence & splits) and daily steps/sleep straight from Garmin Connect automatically once per day or on demand:
- **Windows:** Double-click **`setup-garmin.bat`** (runs `py -3 -m pip install --upgrade garminconnect`)
- **Linux/macOS:** Run **`./setup-garmin.sh`** (or `python3 -m pip install --upgrade garminconnect`)
- Restart the app and open **Running Log → Import GPS → Garmin Connect Direct Sync** to sign in once (supports MFA). Only an OAuth session token is saved locally in `data/garmin_tokens/` — your password is never stored in SQLite, backups, or shared ZIPs.

### Sharing With a Friend (Without Your Data)
```bash
python3 package_clean.py
```
Creates `pulse-finance-portable.zip` containing the full Linux + Windows app with **none** of your personal `data/` database.

### Cloud Backup & Restore (`.json`)
Click **Export Backup (.json)** in the sidebar (or in **Settings & Rules → Rules & Backups**) to download your entire database — settings, accounts, jobs, paystubs, Spark entries, goals, school, notes, vehicles, upkeep, appointments, holdings, price history, transactions, budgets, and rules — as one portable `.json` file you can store in Google Drive, Dropbox, OneDrive, or move between Linux and Windows. Use **Restore Backup (.json)** to load it back anytime.

### Updating Dylan's super awesome amazing tracker (Without Losing Your Data)

**Option A — In-App Drop-In ZIP Update (easiest):**
1. Save a quick backup (**Export Full Backup `.json`**) just in case.
2. Go to **Settings & Rules → Advanced & Server**.
3. Drop the new `pulse-finance-portable.zip` into the **Safe Drop-In ZIP Updater** box.
   - Automatically skips `data/`, `*.db`, and `*.log` (your personal data is never overwritten).
4. Click **Yes** when asked to restart the server — your browser auto-reloads on the new version!

**Option B — Manual Update (Linux or Windows):**
1. Stop the running server (`Ctrl+C` in terminal, or click **Restart Server** after copying).
2. Unzip the new `pulse-finance-portable.zip` into a temporary folder.
3. Copy all files **except** the `data/` folder over your existing `pulse-finance/` folder (leave your existing `data/pulse_finance.db` untouched!).
4. Relaunch `./run.sh` (Linux) or `run.bat` (Windows) and press `Ctrl+Shift+R` in your browser.
   - Existing databases automatically migrate new tables & columns safely on startup.

### Optional Application Menu Shortcut (CachyOS / KDE / GNOME)

Run this **after** moving the entire `pulse-finance` folder wherever you want it to live:

```bash
./install-shortcut.sh
```

This creates a menu shortcut in `~/.local/share/applications/pulse-finance.desktop` pointing to the folder's current location. (Double-clicking `pulse-finance.desktop` inside the folder also works portably, and startup errors are logged to `data/pulse-finance.log`.)

## Features Included

- **Basic Mode (Weekly View):** Weekly pay, spending, safe-to-spend target, category budget progress bars, upcoming Pay-in-4 / bills, and quick-add buttons.
- **Advanced Mode (Individual Ledger + File Importer):** Full searchable/filterable transaction table plus drag-and-drop **CSV, TSV, OFX, QFX, and JSON** import with auto column mapping, duplicate detection, and customizable auto-categorization rules.
- **Metrics & Trends:** Robinhood-style interactive scrubbable hero charts (`1W`, `1M`, `3M`, `6M`, `YTD`, `1Y`, `ALL`), Income vs. Spending bars, Cumulative Cash Flow, Spending/Income donuts, Top Merchants, Savings Rate, Burn Rate, and Cash Runway.
- **Accounts & Debts:** Checking, Savings, Pending Deposits, Credit Cards (with utilization % & **Pay** button), Pay in 4s (installment tracking & **Pay** button), Student Loans, Car Loans, and Personal Loans (all with **Pay** buttons that deduct from checking/savings & log transactions).
- **Custom Goals:** Save for fun items, upgrades, trips, emergency funds, or debt payoff with emojis, accent colors, weekly/monthly savings pace calculator, and quick **+ Add Funds / −** buttons.
- **School & Semesters:** Plan past, current, and future semesters with itemized costs (tuition, fees, books, housing, parking, supplies), paid/unpaid toggles, scholarships/grants, courses & GPA tracking, cost-vs-aid-vs-loans bar chart, cost breakdown donut, projected graduation debt + estimated 10-year monthly payment, and **one-click Sync to Loan** linking semester disbursements directly into your Student / Private Loan accounts.
- **Assignments:** Track homework, exams, labs, quizzes, papers & projects linked to your classes with priority, due dates/times, grade weights, estimated minutes, **6 sort modes**, **Group by Class** toggle, per-class completion progress bars, and one-click checkboxes.
- **Work Schedule:** Assign single shifts or **repeating weekly schedules** (pick weekdays + number of weeks) linked to any job, with live hours & gross/net pay previews, weekly/14-day/monthly earnings totals, completion toggles, and single or whole-series deletion.
- **Calendar Summary:** Dedicated button at the bottom of the sidebar above backup — combines **shifts, paydays, bills/Pay-in-4s, assignments, appointments, upkeep, school dates, vehicle deadlines, and goals** in one interactive monthly calendar with category filters and a day-detail panel.
- **Walmart Spark:** Weekly base pay, tips, incentives, mileage, hours, trips, gas & other expenses — calculates `$/hr`, net `$/hr`, `$/mile`, tip %, IRS 2026 split standard mileage deduction (72.5¢/mi Jan–Jun, 76.0¢/mi Jul–Dec), and suggested tax set-aside.
- **Multi-Job & Paystubs:** Add, edit, or delete multiple W-2 jobs with hourly/salary pay rates, overtime multipliers, pay frequencies, and deposit accounts. Selecting a job auto-fills paystub entry with live gross/net preview, filters paystubs per job, and combines all W-2 jobs on the Taxes page.
- **In-Depth Taxes (2026):** Combines W-2 income + Spark Schedule C + Traditional IRA deductions, compares standard mileage vs. actual expenses, computes Self-Employment tax (15.3% × 92.35%), QBI deduction estimate, 2026 federal tax brackets, configurable state tax rate, W-2 withholding reconciliation (refund vs. owed), and Q1–Q4 estimated payment schedule.
- **IRAs & Stock Accounts:** Roth IRA, Traditional IRA, Taxable Brokerage, 401(k), Crypto — auto-fetches daily prices by ticker (via Yahoo Finance, zero API key; toggleable in Settings) and saves daily snapshots for a scrubbable Robinhood-style gain/loss curve & `1D` change column. Also includes a **+ Log Prices / Shares** modal for quick weekly/manual check-ins offline, plus asset allocation donut and annual IRA contribution limit progress (`$7,500` default for 2026).
- **Notes:** Simple notes with folders, pinned notes, keyword tags, search, and account tagging.
- **Vehicles (Misc):** Multi-vehicle garage with specs (year/make/model/trim/VIN/plate/oil/tire size/registration/linked car loan), quick odometer updates with history, repeating maintenance schedules (by miles, months, or both) with Overdue/Due Soon/OK status & one-click **✓ Check Off**, and an AutoZone-style service & parts record log (part numbers, warranties, shops, DIY notes, optional expense logging).
- **Schedule & Upkeep (Misc):** Combines **Recurring Upkeep** (deep cleaning, license renewals, health swaps, tech backups — repeating by days/weeks/months/years with Overdue/Due Soon badges & one-click **✓ Done**) and **Appointments** (upcoming/past events with Today/Tomorrow/countdown badges, location, and contact info).
- **Sample Data Toggle:** Launches with realistic sample data so every graph and tax calculation is immediately populated — click **Start fresh** in the sidebar (or in Settings) to clear everything and track your real numbers.
