"""Optional sample/demo dataset for Dylan's super awesome amazing tracker.

You can permanently delete the entire sample_data/ folder from
Settings -> Advanced & Server -> Permanently Delete Sample Data (or manually).
Even if both data/ and sample_data/ are deleted, the app automatically rebuilds
a clean blank database template on next launch.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import random

from backend.db import clear_all_data, get_conn, snapshot_account_balance


def seed_demo_data() -> None:
    """Populate realistic starter data so all Robinhood-style graphs, Spark logs,
    biweekly McDonald's paystubs, taxes, Pay-in-4s, loans, and IRAs work on first launch.
    Users can clear it in one click from the banner or Settings."""
    clear_all_data(reset_demo_flag=False)
    today = dt.date.today()

    with get_conn() as conn:
        # Accounts across every requested category
        accounts_spec = [
            # name, inst, type, balance, limit, apr, monthly_pmt, due_day, orig, inst_tot, inst_paid, next_due, target, mask, notes
            ("Main Checking", "Local Credit Union", "checking", 2480.45, None, None, None, None, None, None, None, None, None, "4821", "Primary paycheck & bill account"),
            ("High-Yield Savings", "SoFi", "savings", 4620.00, None, 4.0, None, None, None, None, None, None, 8000.0, "9012", "Emergency fund + tax set-aside"),
            ("Pending Deposits", "Walmart Spark / ONE", "deposit", 286.40, None, None, None, None, None, None, None, None, None, "1140", "In-transit Spark payout & tips"),
            ("Cashback Credit Card", "Discover It", "credit_card", 642.80, 3500.0, 24.99, 120.0, 18, None, None, None, None, None, "3319", "Gas & everyday rewards card"),
            ("Laptop — Pay in 4", "Klarna", "pay_in_4", 187.50, None, 0.0, 125.0, None, 375.0, 4, 2, (today + dt.timedelta(days=5)).isoformat(), None, "", "0% APR biweekly installments"),
            ("Work Shoes — Pay in 4", "Afterpay", "pay_in_4", 32.00, None, 0.0, 32.0, None, 128.0, 4, 3, (today + dt.timedelta(days=9)).isoformat(), None, "", "Final payment coming up"),
            ("Federal Student Loan", "Nelnet", "student_loan", 11420.00, None, 4.99, 138.0, 22, 13500.0, None, None, None, None, "7720", "Subsidized undergraduate loan"),
            ("Auto Loan", "Capital One Auto", "car_loan", 8940.00, None, 6.45, 294.0, 12, 13200.0, None, None, None, None, "5501", "2020 Civic hatchback"),
            ("Roth IRA", "Fidelity", "roth_ira", 4185.60, None, None, None, None, None, None, None, None, 7500.0, "6104", "Long-term tax-free retirement"),
            ("Stock Brokerage", "Robinhood", "brokerage", 2890.25, None, None, None, None, None, None, None, None, None, "8842", "Individual taxable investments"),
        ]
        acc_ids: dict[str, int] = {}
        for row in accounts_spec:
            cur = conn.execute(
                """INSERT INTO accounts (
                    name, institution, type, balance, credit_limit, apr, monthly_payment,
                    due_day, original_amount, installments_total, installments_paid,
                    next_due_date, target_amount, mask, notes, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                row,
            )
            acc_ids[row[0]] = cur.lastrowid

        checking = acc_ids["Main Checking"]
        savings = acc_ids["High-Yield Savings"]
        card = acc_ids["Cashback Credit Card"]
        roth = acc_ids["Roth IRA"]
        brok = acc_ids["Stock Brokerage"]
        car = acc_ids["Auto Loan"]
        stu = acc_ids["Federal Student Loan"]

        # Weekly Budgets (for Basic mode)
        budgets = [
            ("Groceries", 105.0),
            ("Dining & Fast Food", 40.0),
            ("Gas & Fuel", 75.0),
            ("Shopping & Retail", 60.0),
            ("Entertainment", 35.0),
            ("Phone & Subscriptions", 25.0),
        ]
        conn.executemany(
            "INSERT INTO budgets (category, weekly_limit) VALUES (?, ?)", budgets
        )

        # Investment holdings
        holdings = [
            (roth, "VOO", "Vanguard S&P 500 ETF", "etf", 5.8, 492.40, 568.50, 41.20),
            (roth, "VXUS", "Vanguard Total Intl ETF", "etf", 14.0, 59.10, 63.45, 25.80),
            (brok, "SCHD", "Schwab US Dividend ETF", "etf", 22.0, 26.80, 29.15, 22.40),
            (brok, "MSFT", "Microsoft Corp.", "stock", 2.1, 418.00, 462.30, 6.97),
            (brok, "NVDA", "NVIDIA Corp.", "stock", 6.5, 118.50, 146.80, 0.26),
            (brok, "BTC", "Bitcoin", "crypto", 0.0032, 74200.00, 99500.00, 0.0),
        ]
        for h in holdings:
            conn.execute(
                """INSERT INTO holdings (
                    account_id, symbol, name, asset_type, shares, avg_cost, current_price, annual_dividend, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                h,
            )

        # Seed 30 days of realistic daily price snapshots for each holding
        for days_ago in range(29, -1, -1):
            d = (today - dt.timedelta(days=days_ago)).isoformat()
            prog = 1.0 - (days_ago / 29.0)
            for idx, h in enumerate(holdings):
                sym = h[1]
                cost = h[5]
                curr = h[6]
                start_p = cost + (curr - cost) * 0.65
                wave = (((days_ago * 13 + idx * 7) % 11) - 5) * 0.006
                price = curr if days_ago == 0 else round(max(0.01, (start_p + (curr - start_p) * prog) * (1.0 + wave)), 2)
                prev = round(max(0.01, price * (1.0 - 0.004 + (idx % 3 - 1) * 0.005)), 2)
                conn.execute(
                    "INSERT OR REPLACE INTO holding_price_history (symbol, date, price, prev_close, source) VALUES (?, ?, ?, ?, 'demo')",
                    (sym.upper(), d, price, prev),
                )

        # IRA contributions in current tax year
        tax_year = today.year
        ira_dates = [
            (dt.date(tax_year, 2, 14), 350.0, "Tax refund starter deposit"),
            (dt.date(tax_year, 4, 15), 250.0, "Monthly Roth contribution"),
            (dt.date(tax_year, 6, 15), 250.0, "Monthly Roth contribution"),
            (dt.date(tax_year, 8, 15), 300.0, "Spark bonus contribution"),
            (dt.date(tax_year, 10, 15), 250.0, "Monthly Roth contribution"),
            (dt.date(tax_year, 11, 28), 300.0, "Year-end catch-up"),
        ]
        for d, amt, note in ira_dates:
            if d <= today:
                conn.execute(
                    """INSERT INTO ira_contributions (account_id, tax_year, date, amount, contribution_type, notes, is_demo)
                    VALUES (?, ?, ?, ?, 'roth', ?, 1)""",
                    (roth, tax_year, d.isoformat(), amt, note),
                )

        # Generate 16 weeks of Walmart Spark entries
        # Align week_start to Monday
        this_monday = today - dt.timedelta(days=today.weekday())
        spark_base_data = [
            (182.40, 74.20, 20.0, 148.0, 11.5, 13, 24.50, 0.0),
            (214.00, 92.50, 0.0, 172.0, 13.0, 16, 29.80, 0.0),
            (196.80, 81.10, 35.0, 159.0, 12.2, 14, 27.20, 12.0),
            (248.30, 108.40, 15.0, 194.0, 15.0, 18, 33.60, 0.0),
            (205.50, 86.00, 0.0, 164.0, 12.8, 15, 28.40, 0.0),
            (168.90, 63.75, 0.0, 136.0, 10.2, 11, 23.10, 0.0),
            (272.10, 119.60, 40.0, 211.0, 16.5, 20, 36.20, 8.5),
            (226.40, 94.30, 10.0, 178.0, 13.8, 16, 30.50, 0.0),
            (238.75, 102.80, 25.0, 188.0, 14.4, 17, 31.90, 0.0),
            (259.60, 111.20, 0.0, 202.0, 15.6, 19, 34.40, 48.0),  # oil change
            (218.20, 91.45, 20.0, 169.0, 13.1, 15, 29.00, 0.0),
            (284.90, 124.50, 30.0, 224.0, 17.2, 21, 38.80, 0.0),
            (245.10, 106.70, 0.0, 191.0, 14.8, 18, 32.50, 0.0),
            (267.80, 118.90, 25.0, 208.0, 16.0, 19, 35.60, 0.0),
            (294.40, 134.20, 45.0, 231.0, 18.0, 22, 39.40, 0.0),
            (212.60, 88.80, 15.0, 163.0, 12.6, 15, 27.90, 0.0),
        ]
        for idx, (base, tips, inc, miles, hrs, trips, gas, other) in enumerate(spark_base_data):
            weeks_ago = len(spark_base_data) - 1 - idx
            ws = this_monday - dt.timedelta(days=7 * weeks_ago)
            we = ws + dt.timedelta(days=6)
            if we > today:
                we = today
            cur_tx = conn.execute(
                """INSERT INTO transactions (
                    date, account_id, description, merchant, category, type, amount, source, status, notes, is_demo
                ) VALUES (?, ?, ?, 'Walmart Spark', 'Walmart Spark', 'income', ?, 'spark', ?, ?, 1)""",
                (
                    we.isoformat(),
                    checking,
                    f"Walmart Spark Weekly Payout ({ws.strftime('%b %d')}–{we.strftime('%b %d')})",
                    round(base + tips + inc, 2),
                    "pending" if weeks_ago == 0 else "cleared",
                    f"{miles:.0f} mi • {hrs:.1f} hrs • {trips} trips",
                ),
            )
            conn.execute(
                """INSERT INTO spark_entries (
                    week_start, week_end, base_pay, tips, incentives, mileage, hours_worked,
                    trips_count, gas_expense, other_expenses, deposit_account_id, synced_transaction_id, notes, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                (
                    ws.isoformat(),
                    we.isoformat(),
                    base,
                    tips,
                    inc,
                    miles,
                    hrs,
                    trips,
                    gas,
                    other,
                    checking,
                    cur_tx.lastrowid,
                    "Busy weekend blocks" if idx % 3 == 0 else "",
                ),
            )
            # Corresponding gas expense
            conn.execute(
                """INSERT INTO transactions (
                    date, account_id, description, merchant, category, type, amount, source, is_tax_deductible, tax_category, is_demo
                ) VALUES (?, ?, 'Gas Station Fuel', 'Maverik', 'Gas & Fuel', 'expense', ?, 'demo', 1, 'Vehicle / Fuel', 1)""",
                ((ws + dt.timedelta(days=3)).isoformat(), card, gas),
            )
            if other > 0:
                conn.execute(
                    """INSERT INTO transactions (
                        date, account_id, description, merchant, category, type, amount, source, is_tax_deductible, tax_category, is_demo
                    ) VALUES (?, ?, 'Spark Vehicle Maintenance / Supplies', 'AutoZone', 'Auto & Maintenance', 'expense', ?, 'demo', 1, 'Maintenance', 1)""",
                    ((ws + dt.timedelta(days=2)).isoformat(), card, other),
                )

        # Seed default job (McDonald's) & link paystubs
        cur_job = conn.execute(
            """INSERT INTO jobs (
                name, role, pay_type, hourly_rate, overtime_multiplier, pay_frequency,
                default_hours, deposit_account_id, color, is_active, notes, is_demo
            ) VALUES (?, ?, 'hourly', ?, 1.5, 'biweekly', 62, ?, '#3b82f6', 1, 'Primary W-2 job', 1)""",
            ("McDonald's", "Crew Trainer", 16.50, checking),
        )
        mcd_job_id = cur_job.lastrowid

        # Generate 8 biweekly McDonald's paystubs (last ~16 weeks)
        pay_hours = [
            (58.5, 0.0, 0.0),
            (62.0, 2.0, 0.0),
            (60.0, 0.0, 0.0),
            (64.0, 3.5, 0.0),
            (56.0, 0.0, 0.0),
            (61.5, 1.5, 0.0),
            (66.0, 4.0, 50.0),
            (63.0, 2.5, 0.0),
        ]
        rate = 16.50
        ot_rate = round(rate * 1.5, 2)
        last_payday = today - dt.timedelta(days=(today.weekday() - 4) % 7 + 2)
        if last_payday > today:
            last_payday -= dt.timedelta(days=14)
        for i, (reg_h, ot_h, bonus) in enumerate(pay_hours):
            periods_ago = len(pay_hours) - 1 - i
            p_date = last_payday - dt.timedelta(days=14 * periods_ago)
            p_end = p_date - dt.timedelta(days=4)
            p_start = p_end - dt.timedelta(days=13)
            gross = round(reg_h * rate + ot_h * ot_rate + bonus, 2)
            fed = round(gross * 0.085, 2)
            state = round(gross * 0.042, 2)
            ss = round(gross * 0.062, 2)
            med = round(gross * 0.0145, 2)
            other_d = 12.50
            net = round(gross - fed - state - ss - med - other_d, 2)

            cur_tx = conn.execute(
                """INSERT INTO transactions (
                    date, account_id, description, merchant, category, type, amount, source, notes, is_demo
                ) VALUES (?, ?, ?, 'McDonald''s', 'McDonald''s Paycheck', 'income', ?, 'paystub', ?, 1)""",
                (
                    p_date.isoformat(),
                    checking,
                    f"McDonald's Biweekly Direct Deposit",
                    net,
                    f"Gross ${gross:.2f} • {reg_h + ot_h:.1f} hrs",
                ),
            )
            conn.execute(
                """INSERT INTO paystubs (
                    job_id, employer, pay_period_start, pay_period_end, pay_date,
                    regular_hours, regular_rate, overtime_hours, overtime_rate, bonus_pay,
                    gross_pay, federal_tax, state_tax, social_security, medicare, other_deductions,
                    net_pay, deposit_account_id, synced_transaction_id, notes, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                (
                    mcd_job_id,
                    "McDonald's",
                    p_start.isoformat(),
                    p_end.isoformat(),
                    p_date.isoformat(),
                    reg_h,
                    rate,
                    ot_h,
                    ot_rate,
                    bonus,
                    gross,
                    fed,
                    state,
                    ss,
                    med,
                    other_d,
                    net,
                    checking,
                    cur_tx.lastrowid,
                    "Biweekly W-2 paystub",
                ),
            )

        # Everyday recurring & variable transactions across last 16 weeks
        for w in range(16):
            ws = this_monday - dt.timedelta(days=7 * w)
            # Groceries
            g_date = min(today, ws + dt.timedelta(days=1))
            conn.execute(
                """INSERT INTO transactions (date, account_id, description, merchant, category, type, amount, source, is_demo)
                VALUES (?, ?, 'Weekly Groceries', 'Walmart', 'Groceries', 'expense', ?, 'demo', 1)""",
                (g_date.isoformat(), checking, round(78.0 + (w % 5) * 9.35, 2)),
            )
            # Dining
            if w % 2 == 0:
                d_date = min(today, ws + dt.timedelta(days=4))
                conn.execute(
                    """INSERT INTO transactions (date, account_id, description, merchant, category, type, amount, source, is_demo)
                    VALUES (?, ?, 'Coffee & Lunch', 'Chipotle', 'Dining & Fast Food', 'expense', ?, 'demo', 1)""",
                    (d_date.isoformat(), card, round(16.40 + (w % 4) * 5.20, 2)),
                )
            # Monthly bills (every 4th week)
            if w % 4 == 1:
                b_date = min(today, ws)
                conn.executemany(
                    """INSERT INTO transactions (date, account_id, description, merchant, category, type, amount, source, is_demo)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 'demo', 1)""",
                    [
                        (b_date.isoformat(), checking, "Rent Share", "Property Mgmt", "Rent & Housing", "expense", 675.00),
                        (b_date.isoformat(), checking, "Electric & Fiber Internet", "Utilities", "Utilities & Internet", "expense", 94.50),
                        (b_date.isoformat(), car, "Auto Loan Monthly Payment", "Capital One Auto", "Car Payment", "payment", 294.00),
                        (b_date.isoformat(), stu, "Student Loan Payment", "Nelnet", "Student Loan", "payment", 138.00),
                        (b_date.isoformat(), card, "Cell Phone Plan", "Mint Mobile", "Phone & Subscriptions", "expense", 30.00),
                        (b_date.isoformat(), card, "Music & Streaming", "Spotify", "Phone & Subscriptions", "expense", 11.99),
                        (b_date.isoformat(), savings, "Auto-Transfer to High-Yield Savings", "SoFi", "Savings", "transfer", 220.00),
                    ],
                )
            # Pay in 4 installments (biweekly)
            if w in (0, 2):
                p_date = min(today, ws + dt.timedelta(days=2))
                conn.execute(
                    """INSERT INTO transactions (date, account_id, description, merchant, category, type, amount, source, is_demo)
                    VALUES (?, ?, 'Klarna Laptop Installment', 'Klarna', 'Pay in 4 Installment', 'payment', 93.75, 'demo', 1)""",
                    (p_date.isoformat(), checking),
                )
            if w in (1, 3, 5):
                p_date = min(today, ws + dt.timedelta(days=3))
                conn.execute(
                    """INSERT INTO transactions (date, account_id, description, merchant, category, type, amount, source, is_demo)
                    VALUES (?, ?, 'Afterpay Work Shoes Installment', 'Afterpay', 'Pay in 4 Installment', 'payment', 32.00, 'demo', 1)""",
                    (p_date.isoformat(), checking),
                )
            # Shopping / entertainment variety
            if w % 3 == 0:
                s_date = min(today, ws + dt.timedelta(days=5))
                conn.execute(
                    """INSERT INTO transactions (date, account_id, description, merchant, category, type, amount, source, is_demo)
                    VALUES (?, ?, 'Household & Tech Accessories', 'Amazon', 'Shopping & Retail', 'expense', ?, 'demo', 1)""",
                    (s_date.isoformat(), card, round(34.99 + (w % 3) * 18.50, 2)),
                )
            if w in (1, 4, 7, 10):
                i_date = min(today, ws + dt.timedelta(days=2))
                conn.execute(
                    """INSERT INTO transactions (date, account_id, description, merchant, category, type, amount, source, is_demo)
                    VALUES (?, ?, 'Roth IRA Recurring Buy — VOO', 'Fidelity', 'Investment', 'investment', 250.00, 'demo', 1)""",
                    (i_date.isoformat(), roth),
                )

        # Build 180 days of smooth balance snapshots for Robinhood-style net worth curve
        for days_ago in range(180, -1, -3):
            d = today - dt.timedelta(days=days_ago)
            progress = 1.0 - (days_ago / 180.0)
            wave = ((days_ago * 17) % 13 - 6) * 24.0
            snapshot_map = {
                "Main Checking": max(400.0, 1520.0 + progress * 960.0 + wave * 1.4),
                "High-Yield Savings": max(800.0, 2600.0 + progress * 2020.0 + wave * 0.2),
                "Pending Deposits": 286.40 if days_ago < 6 else float(120 + (days_ago * 29) % 210),
                "Cashback Credit Card": max(150.0, 1080.0 - progress * 437.20 + wave * 0.7),
                "Laptop — Pay in 4": 0.0 if days_ago > 40 else (375.0 - max(0, (40 - days_ago) // 14) * 93.75),
                "Work Shoes — Pay in 4": 0.0 if days_ago > 52 else max(32.0, 128.0 - max(0, (52 - days_ago) // 14) * 32.0),
                "Federal Student Loan": 12050.0 - progress * 630.0,
                "Auto Loan": 10350.0 - progress * 1410.0,
                "Roth IRA": 2480.0 + progress * 1705.60 + wave * 1.1,
                "Stock Brokerage": 1950.0 + progress * 940.25 + wave * 1.6,
            }
            for acc_name, bal in snapshot_map.items():
                aid = acc_ids.get(acc_name)
                if aid:
                    snapshot_account_balance(conn, aid, round(bal, 2), d.isoformat())

        # Fun & custom savings goals
        demo_goals = [
            ("Emergency Fund", "emergency", 5000.0, 4620.0, (today + dt.timedelta(days=60)).isoformat(), savings, "🛡️", "#00c805", "3+ months essential expenses"),
            ("PC GPU Upgrade", "item", 650.0, 290.0, (today + dt.timedelta(days=90)).isoformat(), savings, "🎮", "#a78bfa", "Saving Spark tips for a new GPU"),
            ("Weekend Road Trip", "travel", 450.0, 180.0, (today + dt.timedelta(days=120)).isoformat(), savings, "🏔️", "#3b82f6", "Gas, camping & food"),
            ("Pay Off Credit Card", "debt_payoff", 642.80, 357.20, (today + dt.timedelta(days=45)).isoformat(), checking, "💳", "#ff5000", "Get card utilization to 0%"),
        ]
        for g in demo_goals:
            conn.execute(
                """INSERT INTO goals (
                    name, category, target_amount, current_amount, target_date, linked_account_id, icon, color, notes, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                g,
            )

        # School semesters, itemized costs, scholarships, loans & courses
        yr = today.year
        sem_fall = conn.execute(
            """INSERT INTO school_semesters (
                name, term, year, school_name, credits, status, start_date, end_date, payment_due_date, notes, is_demo
            ) VALUES (?, 'Fall', ?, 'State University', 15, 'in_progress', ?, ?, ?, 'Full-time fall term', 1)""",
            (f"Fall {yr}", yr, f"{yr}-08-24", f"{yr}-12-18", f"{yr}-09-10"),
        ).lastrowid
        sem_spring = conn.execute(
            """INSERT INTO school_semesters (
                name, term, year, school_name, credits, status, start_date, end_date, payment_due_date, notes, is_demo
            ) VALUES (?, 'Spring', ?, 'State University', 15, 'enrolled', ?, ?, ?, 'Registration confirmed', 1)""",
            (f"Spring {yr + 1}", yr + 1, f"{yr + 1}-01-12", f"{yr + 1}-05-08", f"{yr + 1}-01-24"),
        ).lastrowid
        sem_fall_next = conn.execute(
            """INSERT INTO school_semesters (
                name, term, year, school_name, credits, status, start_date, end_date, payment_due_date, notes, is_demo
            ) VALUES (?, 'Fall', ?, 'State University', 12, 'planned', ?, ?, ?, 'Projected future semester', 1)""",
            (f"Fall {yr + 1}", yr + 1, f"{yr + 1}-08-23", f"{yr + 1}-12-17", f"{yr + 1}-09-09"),
        ).lastrowid

        # Itemized costs
        demo_items = [
            (sem_fall, "tuition", "Undergraduate Tuition (15 cr)", 4650.0, 1, f"{yr}-09-08", ""),
            (sem_fall, "fees", "Student Activity & Tech Fees", 385.0, 1, f"{yr}-09-08", ""),
            (sem_fall, "books", "Textbooks & Access Codes", 290.0, 1, f"{yr}-08-28", "Rentals + 1 lab kit"),
            (sem_fall, "parking", "Campus Parking Pass", 160.0, 1, f"{yr}-08-20", ""),
            (sem_spring, "tuition", "Undergraduate Tuition (15 cr)", 4650.0, 0, None, ""),
            (sem_spring, "fees", "Student Activity & Tech Fees", 385.0, 0, None, ""),
            (sem_spring, "books", "Estimated Textbooks", 260.0, 0, None, "Budgeted"),
            (sem_spring, "parking", "Spring Parking Pass", 160.0, 0, None, ""),
            (sem_fall_next, "tuition", "Projected Tuition (12 cr)", 3920.0, 0, None, "Estimated"),
            (sem_fall_next, "fees", "Estimated Campus Fees", 360.0, 0, None, ""),
            (sem_fall_next, "books", "Estimated Books & Supplies", 240.0, 0, None, ""),
        ]
        for it in demo_items:
            conn.execute(
                """INSERT INTO school_items (semester_id, category, description, amount, is_paid, paid_date, notes, is_demo)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1)""",
                it,
            )

        # Scholarships, grants, cash & loans linked to Federal Student Loan account
        demo_aid = [
            (sem_fall, "grant", "Federal Pell Grant", 2200.0, None, "disbursed", f"{yr}-08-26", None, 0, "Need-based grant"),
            (sem_fall, "scholarship", "Merit Achievement Scholarship", 1000.0, None, "disbursed", f"{yr}-08-26", None, 0, "GPA >= 3.2"),
            (sem_fall, "federal_subsidized", "Direct Subsidized Loan", 1750.0, 4.99, "disbursed", f"{yr}-08-26", stu, 1, "Already in Nelnet loan balance"),
            (sem_fall, "cash_payment", "Out-of-Pocket Balance", 535.0, None, "disbursed", f"{yr}-09-08", checking, 0, "Paid from checking"),
            (sem_spring, "grant", "Federal Pell Grant", 2200.0, None, "accepted", f"{yr + 1}-01-14", None, 0, "Pending disbursement"),
            (sem_spring, "scholarship", "Merit Achievement Scholarship", 1000.0, None, "accepted", f"{yr + 1}-01-14", None, 0, ""),
            (sem_spring, "federal_subsidized", "Direct Subsidized Loan", 1750.0, 4.99, "pending", f"{yr + 1}-01-14", stu, 0, "Click Sync to Loan when disbursed"),
            (sem_fall_next, "grant", "Projected Pell Grant", 2200.0, None, "projected", None, None, 0, "Renew FAFSA"),
            (sem_fall_next, "federal_unsubsidized", "Projected Unsubsidized Loan", 1800.0, 6.53, "projected", None, stu, 0, "Estimated future borrowing"),
        ]
        for a in demo_aid:
            conn.execute(
                """INSERT INTO school_aid (
                    semester_id, aid_type, name, amount, interest_rate, status, disbursement_date,
                    linked_account_id, synced_to_loan, notes, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                a,
            )

        # Courses (for credits & GPA tracking)
        demo_courses = [
            (sem_fall, "CS 2420", "Data Structures & Algorithms", 4, "A", 85.0),
            (sem_fall, "MATH 1210", "Calculus I", 4, "B+", 110.0),
            (sem_fall, "ENGL 2010", "Intermediate Writing", 3, "A-", 45.0),
            (sem_fall, "HIST 1700", "American Civilization", 4, "A", 50.0),
            (sem_spring, "CS 2450", "Software Engineering", 4, "IP", 65.0),
            (sem_spring, "MATH 2210", "Linear Algebra", 3, "IP", 95.0),
            (sem_spring, "PHYS 2210", "Physics I", 4, "IP", 100.0),
            (sem_spring, "COMM 1020", "Public Speaking", 4, "IP", 0.0),
        ]
        for c in demo_courses:
            conn.execute(
                """INSERT INTO school_courses (semester_id, code, name, credits, grade, book_cost, is_demo)
                VALUES (?, ?, ?, ?, ?, ?, 1)""",
                c,
            )

        # Demo notes & folders
        f_fin = conn.execute("INSERT INTO note_folders (name, color, is_demo) VALUES ('Taxes & Spark', '#00c805', 1)").lastrowid
        f_sch = conn.execute("INSERT INTO note_folders (name, color, is_demo) VALUES ('School', '#a78bfa', 1)").lastrowid
        f_gen = conn.execute("INSERT INTO note_folders (name, color, is_demo) VALUES ('General', '#3b82f6', 1)").lastrowid

        demo_notes = [
            (f_fin, savings, "Spark Tax Set-Aside Checklist", "Move ~22% of net Spark profit into High-Yield Savings after each payout.\nKeep receipts for car washes, phone mount, and insulated bags.\nCompare standard mileage (72.5¢ / 76¢) vs actual gas at tax time.", "taxes,spark,checklist", 1),
            (f_sch, stu, "FAFSA & Spring Disbursement Notes", "Double-check renewal deadline for Pell Grant before Spring.\nRemember to hit 'Sync to Loan' in School once Direct Sub Loan hits Nelnet.", "school,fafsa,loans", 0),
            (f_gen, card, "Credit Card Auto-Pay Reminder", "Statement closes on the 18th — keep utilization under 10% for score boost.", "credit,bills", 0),
        ]
        for n in demo_notes:
            conn.execute(
                "INSERT INTO notes (folder_id, linked_account_id, title, content, tags, is_pinned, is_demo) VALUES (?, ?, ?, ?, ?, ?, 1)",
                n,
            )

        # Demo vehicle linked to Auto Loan
        veh_id = conn.execute(
            """INSERT INTO vehicles (
                name, year, make, model, trim, vin, license_plate, color, odometer,
                fuel_type, oil_spec, tire_size, purchase_date, purchase_price, linked_loan_id,
                insurance_info, registration_due, inspection_due, notes, is_demo
            ) VALUES (?, 2020, 'Honda', 'Civic Hatchback', 'Sport', 'SHHFK7H40LU000000', 'ABC-1234', 'Sonic Gray Pearl', 64280,
                '87 Octane Gas', '0W-20 Full Synthetic (3.7 qt)', '235/40R18', ?, 16500.0, ?,
                'Full coverage • Deductible $500', ?, ?, 'Primary commuter & Walmart Spark delivery car', 1)""",
            (
                "Daily Civic",
                (today - dt.timedelta(days=480)).isoformat(),
                car,
                (today + dt.timedelta(days=75)).isoformat(),
                (today + dt.timedelta(days=75)).isoformat(),
            ),
        ).lastrowid

        for days_ago, odo, note in [(150, 58900, "Summer check"), (90, 61200, "Oil change"), (30, 63150, "Spark mileage check"), (0, 64280, "Current odometer")]:
            conn.execute(
                "INSERT INTO vehicle_odometer_logs (vehicle_id, date, odometer, notes, is_demo) VALUES (?, ?, ?, ?, 1)",
                (veh_id, (today - dt.timedelta(days=days_ago)).isoformat(), odo, note),
            )

        demo_maint = [
            (veh_id, "Oil & Filter Change", "oil", 5000, 6, (today - dt.timedelta(days=90)).isoformat(), 59700, 55.0, "0W-20 Mobil 1 + Honda filter"),
            (veh_id, "Tire Rotation", "tires", 7500, 6, (today - dt.timedelta(days=120)).isoformat(), 58000, 25.0, "Check tread depth too"),
            (veh_id, "Engine Air Filter", "filters", 15000, 12, (today - dt.timedelta(days=200)).isoformat(), 55000, 22.0, "DIY at AutoZone"),
            (veh_id, "Cabin Air Filter", "filters", 15000, 12, (today - dt.timedelta(days=340)).isoformat(), 51000, 18.0, "Due soon by time!"),
            (veh_id, "Brake Fluid Flush", "fluids", 30000, 36, (today - dt.timedelta(days=400)).isoformat(), 48000, 110.0, "DOT 3 fluid"),
            (veh_id, "Battery Check / Replace", "battery", None, 42, (today - dt.timedelta(days=480)).isoformat(), 46000, 175.0, "Group 51R"),
        ]
        for m in demo_maint:
            conn.execute(
                """INSERT INTO vehicle_maintenance (
                    vehicle_id, name, category, interval_miles, interval_months, last_done_date, last_done_miles, est_cost, notes, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                m,
            )

        demo_records = [
            (veh_id, (today - dt.timedelta(days=90)).isoformat(), 59700, "oil_change", "Full Synthetic Oil & Filter Change", "DIY / AutoZone", "M1-110A / 0W-20 5qt", "", 42.80, "Torqued drain bolt to 29 ft-lbs"),
            (veh_id, (today - dt.timedelta(days=120)).isoformat(), 58000, "tires", "Tire Rotation & Pressure Check", "Discount Tire", "", "Free lifetime rotation", 0.0, "All set to 33 PSI"),
            (veh_id, (today - dt.timedelta(days=185)).isoformat(), 55800, "part_purchase", "Front Wiper Blades (Pair)", "AutoZone", "Duralast Flex 26\" / 18\"", "1-year replacement", 38.49, "Installed in parking lot"),
            (veh_id, (today - dt.timedelta(days=290)).isoformat(), 52400, "brakes", "Front Brake Pads & Rotors", "Local Shop", "Akebono ProACT", "24mo / 24k mi shop warranty", 385.00, "Smooth stopping"),
            (veh_id, (today - dt.timedelta(days=290)).isoformat(), 52400, "registration", "Annual Registration Renewal", "DMV", "", "", 148.00, "Renewed online"),
        ]
        for r in demo_records:
            conn.execute(
                """INSERT INTO vehicle_records (
                    vehicle_id, date, odometer, category, title, shop_or_store, part_numbers, warranty_info, cost, notes, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                r,
            )

        # Demo recurring upkeep (deep cleaning, renewals, health, home, tech)
        demo_upkeep = [
            ("Deep Clean Fridge & Pantry", "cleaning", 3, "months", (today - dt.timedelta(days=82)).isoformat(), (today + dt.timedelta(days=9)).isoformat(), 0.0, "Wipe shelves & toss expired food"),
            ("Wash Mattress Protector & Pillows", "cleaning", 2, "months", (today - dt.timedelta(days=45)).isoformat(), (today + dt.timedelta(days=15)).isoformat(), 0.0, "Hot wash cycle"),
            ("Driver's License Renewal", "renewal", 5, "years", (today - dt.timedelta(days=1460)).isoformat(), (today + dt.timedelta(days=365)).isoformat(), 38.0, "Check REAL ID docs beforehand"),
            ("Backup tracker to Cloud", "tech", 1, "months", (today - dt.timedelta(days=20)).isoformat(), (today + dt.timedelta(days=10)).isoformat(), 0.0, "Export JSON backup to Drive"),
            ("Replace Toothbrush Head", "health", 3, "months", (today - dt.timedelta(days=96)).isoformat(), (today - dt.timedelta(days=6)).isoformat(), 8.0, "Overdue quick swap"),
            ("Clean PC Dust Filters & Fans", "tech", 4, "months", (today - dt.timedelta(days=70)).isoformat(), (today + dt.timedelta(days=50)).isoformat(), 0.0, "Compressed air"),
        ]
        for u in demo_upkeep:
            conn.execute(
                """INSERT INTO upkeep_items (
                    title, category, interval_value, interval_unit, last_done_date, next_due_date, est_cost, notes, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                u,
            )

        # Demo appointments
        demo_appts = [
            ("Dentist Cleaning & Checkup", "dental", (today + dt.timedelta(days=4)).isoformat(), "10:30", "Downtown Dental Clinic", "555-0142", "upcoming", "Bring insurance card"),
            ("Academic Advisor Meeting", "school", (today + dt.timedelta(days=11)).isoformat(), "14:00", "Student Services Rm 214", "advisor@university.edu", "upcoming", "Confirm Spring schedule & Pell grant"),
            ("DMV Tag / Sticker Pickup", "dmv", (today + dt.timedelta(days=38)).isoformat(), "09:15", "County DMV Office", "", "upcoming", "Renew registration before expiration"),
            ("Annual Physical", "medical", (today - dt.timedelta(days=45)).isoformat(), "11:00", "Health Center", "", "completed", "All good — repeat next year"),
        ]
        for ap in demo_appts:
            conn.execute(
                """INSERT INTO appointments (
                    title, category, date, time, location, contact_info, status, notes, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                ap,
            )

        # Demo assignments linked to seeded courses
        course_rows = conn.execute("SELECT id, semester_id, code, name FROM school_courses").fetchall()
        c_by_code = {r["code"]: r for r in course_rows}
        demo_assigns = [
            ("CS 2420", "Binary Search Tree Lab", "lab", "high", (today + dt.timedelta(days=2)).isoformat(), "23:59", 150, 8.0, "todo", "Submit unit tests on Canvas"),
            ("MATH 1210", "Integration Review Set 7", "homework", "medium", (today + dt.timedelta(days=4)).isoformat(), "17:00", 90, 5.0, "in_progress", "Odd problems 1–29"),
            ("ENGL 2010", "Final Research Paper Draft", "paper", "high", (today + dt.timedelta(days=6)).isoformat(), "23:59", 240, 15.0, "todo", "Min 1,800 words, MLA"),
            ("CS 2420", "Midterm Exam Prep Sheet", "exam", "high", (today + dt.timedelta(days=10)).isoformat(), "09:30", 180, 20.0, "todo", "Covers heaps & graphs"),
            ("HIST 1700", "Chapter 11 Reading Quiz", "quiz", "low", (today - dt.timedelta(days=1)).isoformat(), "23:59", 30, 3.0, "todo", "Quick overdue quiz!"),
            ("MATH 1210", "Derivatives Practice Quiz", "quiz", "medium", (today - dt.timedelta(days=5)).isoformat(), "17:00", 45, 4.0, "completed", "Scored 94%"),
            ("ENGL 2010", "Annotated Bibliography", "homework", "medium", (today - dt.timedelta(days=12)).isoformat(), "23:59", 120, 10.0, "completed", "All 6 peer-reviewed sources"),
        ]
        for code, title, atype, prio, ddate, dtime, mins, wt, stat, note in demo_assigns:
            cr = c_by_code.get(code)
            conn.execute(
                """INSERT INTO assignments (
                    semester_id, course_id, course_label, title, assignment_type, priority,
                    due_date, due_time, est_minutes, weight_pct, status, notes, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                (cr["semester_id"] if cr else sem_fall, cr["id"] if cr else None, code, title, atype, prio, ddate, dtime, mins, wt, stat, note),
            )

        # Demo repeating work schedule (Mon/Wed/Fri/Sat shifts for next 4 weeks)
        shift_templates = [
            (0, "16:00", "21:30", 0),   # Mon
            (2, "16:00", "21:30", 0),   # Wed
            (4, "15:00", "22:30", 30),  # Fri
            (5, "09:00", "17:00", 30),  # Sat
        ]
        for wk in range(-1, 4):
            wk_mon = this_monday + dt.timedelta(days=7 * wk)
            for dow, st, en, brk in shift_templates:
                sd = wk_mon + dt.timedelta(days=dow)
                conn.execute(
                    """INSERT INTO work_shifts (
                        job_id, job_name, date, start_time, end_time, unpaid_break_mins,
                        hourly_rate, status, repeat_group, notes, is_demo
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'demo_sched', '', 1)""",
                    (mcd_job_id, "McDonald's", sd.isoformat(), st, en, brk, 16.50, "completed" if sd < today else "scheduled"),
                )

        # Demo Disc Golf bag (flight numbers Speed/Glide/Turn/Fade)
        demo_discs = [
            ("Destroyer", "Innova", "Star", "distance_driver", 173, 12, 5, -1, 3, "#3b82f6", "Blue", "in_bag", 0, 19.99, "Headwind bomber"),
            ("Wraith", "Innova", "Halo Star", "distance_driver", 171, 11, 5, -1, 3, "#a78bfa", "Purple", "in_bag", 0, 22.99, "Go-to driver"),
            ("TeeBird", "Innova", "Champion", "fairway_driver", 174, 7, 5, 0, 2, "#00c805", "Dayglow Green", "in_bag", 0, 17.99, "Straight fairway"),
            ("Leopard3", "Innova", "Star", "fairway_driver", 172, 7, 5, -2, 1, "#f5b942", "Yellow", "in_bag", 0, 18.99, "Turnover / hyzerflip"),
            ("Buzzz", "Discraft", "ESP", "midrange", 177, 5, 4, -1, 1, "#f472b6", "Pink", "in_bag", 1, 19.50, "Ace on hole 7!"),
            ("Roc3", "Innova", "Champion", "midrange", 180, 5, 4, 0, 3, "#ff5000", "Orange", "in_bag", 0, 17.99, "Reliable fade"),
            ("Zone", "Discraft", "Z FLX", "approach", 174, 4, 3, 0, 3, "#14b8a6", "Teal", "in_bag", 0, 19.99, "Forehand approach"),
            ("Berg", "Kastaplast", "K1 Soft", "approach", 172, 1, 1, 0, 2, "#e5e7eb", "White", "in_bag", 0, 20.99, "No glide brick"),
            ("Pixel", "Axiom", "Electron Firm", "putter", 173, 2, 4, 0, 0.5, "#60a5fa", "Light Blue", "in_bag", 0, 14.99, "Main putting putter"),
            ("Envy", "Axiom", "Neutron", "putter", 174, 3, 3, 0, 2, "#f59e0b", "Gold", "backup", 0, 18.99, "Backup throwing putter"),
        ]
        for d in demo_discs:
            conn.execute(
                """INSERT INTO disc_golf_discs (
                    name, brand, plastic, category, weight_g, speed, glide, turn, fade,
                    color_hex, color_name, status, aces, price, notes, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                d,
            )

        # Demo multi-player disc golf rounds
        demo_rounds = [
            (72, "Creekside Park", "Main 18", 18, 54, "Sunny 72°F", "Light", [("You", 1, 61, 3, 8, 5, 1), ("Alex", 0, 59, 4, 9, 4, 0), ("Sam", 0, 64, 2, 7, 7, 2)]),
            (54, "Mountain View DGC", "Shorts 18", 18, 54, "Cloudy 65°F", "Calm", [("You", 1, 58, 4, 9, 4, 1), ("Alex", 0, 57, 5, 8, 4, 0)]),
            (38, "Creekside Park", "Main 18", 18, 54, "Windy 58°F", "15 mph", [("You", 1, 60, 2, 10, 5, 1), ("Sam", 0, 62, 2, 8, 6, 2)]),
            (22, "Roots DGC", "Championship 18", 18, 57, "Clear 54°F", "Light", [("You", 1, 59, 4, 10, 3, 1), ("Alex", 0, 61, 3, 9, 5, 1)]),
            (10, "Creekside Park", "Main 18", 18, 54, "Sunny 50°F", "Calm", [("You", 1, 55, 5, 9, 4, 0), ("Alex", 0, 56, 4, 10, 4, 0), ("Jordan", 0, 63, 2, 8, 6, 2)]),
            (3, "Mountain View DGC", "Shorts 18", 18, 54, "Crisp 48°F", "Calm", [("You", 1, 53, 6, 9, 3, 0), ("Alex", 0, 55, 4, 10, 4, 0)]),
        ]
        for days_ago, course, layout, holes, par, weather, wind, scores in demo_rounds:
            rid = conn.execute(
                """INSERT INTO disc_golf_rounds (date, course_name, layout, holes_count, course_par, weather, wind, is_demo)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1)""",
                ((today - dt.timedelta(days=days_ago)).isoformat(), course, layout, holes, par, weather, wind),
            ).lastrowid
            for pname, is_me, tot, bird, pars, bog, ob in scores:
                conn.execute(
                    """INSERT INTO disc_golf_scores (round_id, player_name, is_me, total_score, birdies, pars, bogeys, ob_strokes, is_demo)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                    (rid, pname, is_me, tot, bird, pars, bog, ob),
                )

        # Demo Wellness workouts & 14-day daily logs
        demo_workouts = [
            (14, "strength", "Upper Body Push/Pull", 55, "high", 360, 0.0, "Bench 4×8, Rows 4×10, OHP 3×8", 5),
            (12, "run", "Easy 5K Jog", 31, "moderate", 340, 3.1, "Negative split last mile", 4),
            (10, "disc_golf", "Disc Golf Round (Hike)", 95, "moderate", 420, 2.8, "Mountain View 18 holes", 5),
            (8, "strength", "Lower Body & Core", 50, "high", 390, 0.0, "Squats 4×6, RDL 3×10, Planks", 4),
            (6, "walk", "Evening Recovery Walk", 38, "low", 180, 2.1, "Neighborhood loop", 4),
            (4, "hiit", "HIIT Conditioning", 28, "max", 320, 0.0, "Kettlebell swings, burpees, bike", 5),
            (3, "disc_golf", "Creekside Casual Round", 88, "moderate", 390, 2.6, "18 holes w/ friends", 5),
            (2, "strength", "Push Day + Shoulders", 52, "high", 350, 0.0, "Incline DB, dips, lateral raises", 5),
            (1, "stretch", "Mobility & Foam Rolling", 22, "low", 75, 0.0, "Hips, shoulders, hamstrings", 4),
            (0, "run", "Morning Tempo Run", 27, "high", 315, 3.0, "Felt fast & energized!", 5),
        ]
        for days_ago, wtype, title, dur, inten, cals, dist, ex, mood in demo_workouts:
            conn.execute(
                """INSERT INTO wellness_workouts (
                    date, workout_type, title, duration_mins, intensity, calories, distance_mi, exercises, mood_after, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                ((today - dt.timedelta(days=days_ago)).isoformat(), wtype, title, dur, inten, cals, dist, ex, mood),
            )

        for days_ago in range(13, -1, -1):
            d = (today - dt.timedelta(days=days_ago)).isoformat()
            wt = round(176.4 - (13 - days_ago) * 0.14 + ((days_ago * 7) % 5 - 2) * 0.18, 1)
            slp = round(6.6 + ((days_ago * 11) % 7) * 0.25, 1)
            wat = 68 + ((days_ago * 13) % 5) * 8
            stp = 6200 + ((days_ago * 19) % 6) * 1150
            eng = 3 + (days_ago % 3)
            md = 4 if days_ago % 4 != 0 else 5
            sore = 2 + (days_ago % 2)
            conn.execute(
                """INSERT OR REPLACE INTO wellness_daily (
                    date, weight_lbs, sleep_hours, water_oz, steps, energy, mood, soreness, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                (d, wt, slp, wat, stp, eng, md, sore),
            )

        # Demo Running Shoes & Strava-style runs (with GPS route loops & mile splits!)
        shoe_daily = conn.execute(
            """INSERT INTO running_shoes (name, brand, color_hex, initial_miles, max_miles, status, notes, is_demo)
            VALUES ('Clifton 9', 'Hoka', '#ff5000', 112.0, 400.0, 'active', 'Daily easy & long runs', 1)"""
        ).lastrowid
        shoe_speed = conn.execute(
            """INSERT INTO running_shoes (name, brand, color_hex, initial_miles, max_miles, status, notes, is_demo)
            VALUES ('Endorphin Speed 4', 'Saucony', '#00c805', 46.0, 300.0, 'active', 'Tempo, intervals & race days', 1)"""
        ).lastrowid

        def _fake_loop(base_lat: float, base_lon: float, dist_mi: float, elev_ft: float, hr_base: int, pace_sec: float):
            pts = []
            steps = 48
            radius = 0.0022 * max(1.0, dist_mi / 2.2)
            for i in range(steps + 1):
                t = (i / steps) * 2 * math.pi
                lat = base_lat + math.sin(t) * radius * (1.0 + 0.18 * math.cos(3 * t))
                lon = base_lon + math.cos(t) * radius * 1.35 * (1.0 + 0.12 * math.sin(2 * t))
                ele = 4320.0 + math.sin(t * 1.5) * (elev_ft * 0.45) + (i / steps) * elev_ft * 0.15
                d_mi = (i / steps) * dist_mi
                hr = hr_base + int(math.sin(t * 2) * 7 + (i / steps) * 8)
                p = round(pace_sec + math.cos(t * 3) * 18, 1)
                pts.append([round(lat, 6), round(lon, 6), round(ele, 1), round(d_mi, 3), hr, p])
            return pts

        demo_runs = [
            (38, "06:45", "Easy Neighborhood 5K", "easy", 3.12, 1685, 118, 148, 162, 168, 330, shoe_daily, 4, "Clear 54°F", "road", "Neighborhood Loop"),
            (34, "17:10", "Tempo 4 Miler", "tempo", 4.02, 1954, 152, 166, 179, 176, 435, shoe_speed, 7, "Breezy 58°F", "road", "River Parkway"),
            (29, "08:00", "Weekend Long Run", "long", 6.50, 3510, 315, 152, 168, 170, 695, shoe_daily, 6, "Sunny 52°F", "trail", "Canyon Trail"),
            (24, "16:40", "Track Repeats (6×400m)", "interval", 3.40, 1650, 42, 164, 184, 180, 368, shoe_speed, 8, "Crisp 49°F", "track", "Campus Track"),
            (19, "07:15", "Recovery Shakeout", "recovery", 2.50, 1445, 76, 138, 149, 164, 260, shoe_daily, 3, "Cloudy 46°F", "road", "Park Loop"),
            (14, "08:30", "Turkey Trot 10K Prep", "long", 6.24, 3045, 224, 161, 177, 174, 670, shoe_speed, 7, "Sunny 45°F", "road", "River Parkway"),
            (9, "17:05", "Evening Easy Miles", "easy", 4.10, 2180, 140, 147, 161, 169, 430, shoe_daily, 4, "Clear 44°F", "road", "Neighborhood Loop"),
            (4, "09:10", "Trail Hill Climbs", "trail", 5.20, 2912, 645, 159, 178, 165, 595, shoe_daily, 8, "Cold 41°F", "trail", "Foothills Trail"),
            (1, "07:00", "Fast Morning 5K PR!", "race", 3.11, 1438, 95, 174, 189, 182, 345, shoe_speed, 9, "Crisp 40°F", "road", "City Loop"),
        ]
        for idx, (days_ago, stime, title, rtype, dist, dur, elev, ahr, mhr, cad, cal, shid, rpe, wth, surf, loc) in enumerate(demo_runs):
            pace = round(dur / dist, 1)
            splits = []
            full_mi = int(dist)
            for mi in range(1, full_mi + 1):
                seg_pace = round(pace + ((mi * 11 + idx * 5) % 19 - 9) * 1.8, 1)
                splits.append({"mile": mi, "distance_mi": 1.0, "pace_sec": seg_pace, "elev_ft": round((elev / max(1, dist)) * (1 if mi % 2 else 0.4), 0), "avg_hr": ahr + mi * 2 - 4})
            rem = round(dist - full_mi, 2)
            if rem >= 0.08:
                splits.append({"mile": full_mi + 1, "distance_mi": rem, "pace_sec": round(pace - 8, 1), "elev_ft": 0, "avg_hr": ahr + 5})
            track = _fake_loop(40.7608 + idx * 0.002, -111.8910 - idx * 0.002, dist, elev, ahr - 5, pace)
            conn.execute(
                """INSERT INTO runs (
                    date, start_time, title, run_type, distance_mi, duration_sec, elapsed_sec,
                    pace_sec_per_mi, elevation_gain_ft, avg_hr, max_hr, avg_cadence, calories,
                    shoe_id, effort_rpe, weather, surface, location, splits_json, track_json, source, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'demo', 1)""",
                (
                    (today - dt.timedelta(days=days_ago)).isoformat(),
                    stime, title, rtype, dist, dur, dur + 45, pace, elev, ahr, mhr, cad, cal,
                    shid, rpe, wth, surf, loc, json.dumps(splits), json.dumps(track),
                ),
            )

        # Demo Subscriptions, Auto-Renewals & Recurring Bills
        chk_row = conn.execute("SELECT id FROM accounts WHERE type = 'checking' LIMIT 1").fetchone()
        cc_row = conn.execute("SELECT id FROM accounts WHERE type = 'credit_card' LIMIT 1").fetchone()
        chk_id = chk_row[0] if chk_row else None
        cc_id = cc_row[0] if cc_row else chk_id

        demo_subs = [
            ("Spotify Duo", "Spotify", "Phone & Subscriptions", "subscription", 16.99, 0, 2, "full", "monthly", 4, None, None, cc_id, 1, "active", "#00c805", "Split 50/50 with roommate"),
            ("Google One 2TB", "Google", "Phone & Subscriptions", "auto_renewal", 99.99, 0, 1, "full", "annual", 42, None, None, cc_id, 1, "active", "#3b82f6", "Cloud backup + Photos"),
            ("Apartment Rent", "Oakridge Apts", "Rent & Housing", "bill", 1050.00, 0, 1, "full", "monthly", 12, None, None, chk_id, 1, "active", "#ff5000", "Due on the 1st via ACH"),
            ("Fiber Internet", "Xfinity", "Utilities & Internet", "bill", 65.00, 0, 2, "share", "monthly", 6, None, None, chk_id, 1, "active", "#14b8a6", "1 Gbps plan — paying half"),
            ("Phone Plan", "Mint Mobile", "Phone & Subscriptions", "bill", 30.00, 0, 1, "full", "monthly", 9, None, None, cc_id, 1, "active", "#84cc16", "Unlimited talk/text/data"),
            ("Car Insurance", "Progressive", "Auto & Maintenance", "bill", 142.50, 0, 1, "full", "monthly", 19, None, None, chk_id, 1, "active", "#f5b942", "Full coverage policy"),
            ("Planet Fitness", "Planet Fitness", "Health & Medical", "membership", 15.00, 0, 1, "full", "monthly", 21, None, None, chk_id, 1, "active", "#a78bfa", "Classic membership"),
            ("Electric & Gas", "City Power", "Utilities & Internet", "bill", 88.00, 1, 1, "full", "monthly", 15, None, None, chk_id, 0, "active", "#f59e0b", "Variable bill — review & pay manually"),
            ("Adobe Creative Cloud", "Adobe", "Phone & Subscriptions", "subscription", 19.99, 0, 1, "full", "monthly", 10, (today + dt.timedelta(days=10)).isoformat(), 0.0, cc_id, 1, "trial", "#ec4899", "Student trial — cancel before renewal if unused"),
            ("Nintendo Switch Online", "Nintendo", "Entertainment", "auto_renewal", 19.99, 0, 1, "full", "annual", 112, None, None, cc_id, 1, "active", "#ef4444", "Annual auto-renewal"),
            ("Max Streaming", "Warner Bros", "Entertainment", "subscription", 16.99, 0, 1, "full", "monthly", 25, None, None, cc_id, 0, "paused", "#64748b", "Paused until next season drops"),
        ]
        for (name, vendor, cat, stype, amt, is_var, split_n, cmode, freq, ndays, tend, intro, acc_id, auto_d, status, col, notes) in demo_subs:
            ndate = (today + dt.timedelta(days=ndays)).isoformat()
            last_c = (today - dt.timedelta(days=max(1, 30 - ndays))).isoformat() if status == "active" and freq == "monthly" else None
            scur = conn.execute(
                """INSERT INTO subscriptions (
                    name, vendor, category, sub_type, amount, is_variable, split_count, charge_mode,
                    frequency, custom_days, next_due_date, last_charged_date, trial_end_date, intro_amount,
                    reminder_days, account_id, tx_type, auto_deduct, status, color_hex, notes, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 30, ?, ?, ?, ?, 3, ?, 'expense', ?, ?, ?, ?, 1)""",
                (name, vendor, cat, stype, amt, is_var, split_n, cmode, freq, ndate, last_c, tend, intro, acc_id, auto_d, status, col, notes),
            )
            sid = scur.lastrowid
            if last_c:
                posted_amt = round(amt / split_n, 2) if cmode == "share" else amt
                conn.execute(
                    """INSERT OR IGNORE INTO subscription_charges (
                        subscription_id, account_id, charge_date, amount, status, source, notes
                    ) VALUES (?, ?, ?, ?, 'posted', 'auto', 'Demo prior billing cycle')""",
                    (sid, acc_id, last_c, posted_amt),
                )

        # Demo Credit Score History (3 bureaus over last 6 months)
        demo_credit = [
            (155, "experian", 682, "FICO 8", "Experian Free", 28.0, 2, 5, 34, 100.0, 0),
            (155, "equifax", 674, "VantageScore 3.0", "Credit Karma", 28.0, 2, 5, 34, 100.0, 0),
            (155, "transunion", 679, "VantageScore 3.0", "Credit Karma", 28.0, 2, 5, 34, 100.0, 0),
            (120, "experian", 691, "FICO 8", "Experian Free", 23.5, 2, 5, 35, 100.0, 0),
            (120, "equifax", 686, "VantageScore 3.0", "Credit Karma", 23.5, 2, 5, 35, 100.0, 0),
            (120, "transunion", 689, "VantageScore 3.0", "Credit Karma", 23.5, 2, 5, 35, 100.0, 0),
            (85, "experian", 703, "FICO 8", "Experian Free", 18.2, 2, 5, 36, 100.0, 0),
            (85, "equifax", 697, "VantageScore 3.0", "Credit Karma", 18.2, 2, 5, 36, 100.0, 0),
            (85, "transunion", 700, "VantageScore 3.0", "Credit Karma", 18.2, 2, 5, 36, 100.0, 0),
            (45, "experian", 714, "FICO 8", "Experian Free", 14.1, 1, 5, 37, 100.0, 0),
            (45, "equifax", 709, "VantageScore 3.0", "Credit Karma", 14.1, 1, 5, 37, 100.0, 0),
            (45, "transunion", 711, "VantageScore 3.0", "Credit Karma", 14.1, 1, 5, 37, 100.0, 0),
            (12, "experian", 726, "FICO 8", "Experian Free", 11.4, 1, 5, 38, 100.0, 0),
            (12, "equifax", 718, "VantageScore 3.0", "Credit Karma", 11.4, 1, 5, 38, 100.0, 0),
            (12, "transunion", 722, "VantageScore 3.0", "Credit Karma", 11.4, 1, 5, 38, 100.0, 0),
        ]
        for (d_ago, bureau, score, model, src, util_p, inq, open_acc, age_mo, pay_h, derog) in demo_credit:
            conn.execute(
                """INSERT INTO credit_scores (
                    date, bureau, score, model, source, utilization_pct, hard_inquiries,
                    open_accounts, oldest_age_months, payment_history_pct, derogatory_marks, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                ((today - dt.timedelta(days=d_ago)).isoformat(), bureau, score, model, src, util_p, inq, open_acc, age_mo, pay_h, derog),
            )

        # Demo Daily Check-Ins (last 5 days streak)
        for d_ago, refl, hlight in [
            (4, "Solid shift and stayed under spending target.", "Finished lab early"),
            (3, "Got an easy 3-miler in after work.", "Hit water goal"),
            (2, "Good sleep, kept up with Spark orders.", "Zero impulse spends"),
            (1, "Ran a fast 5K PR this morning!", "New 5K PR"),
        ]:
            ds = (today - dt.timedelta(days=d_ago)).isoformat()
            conn.execute(
                """INSERT OR IGNORE INTO daily_checkins (
                    date, reflection, mood_label, highlight, tx_reviewed, bills_reviewed, assignments_reviewed,
                    completed_at, is_demo
                ) VALUES (?, ?, 'good', ?, 1, 1, 1, ?, 1)""",
                (ds, refl, hlight, f"{ds} 21:15"),
            )

        _expand_to_one_year(conn, today, acc_ids)

        conn.execute(
            "INSERT INTO settings (key, value) VALUES ('is_demo_active', 'true') "
            "ON CONFLICT(key) DO UPDATE SET value='true'"
        )
        conn.commit()


def _expand_to_one_year(conn, today: dt.date, acc_ids: dict[str, int]) -> None:
    """Backfill ~13 months (400 days) of realistic deterministic history so every 1Y/ALL
    chart, trend, and metric looks like a full year+ of real everyday usage."""
    rng = random.Random(20261219)
    checking = acc_ids["Main Checking"]
    savings = acc_ids["High-Yield Savings"]
    cc = acc_ids["Cashback Credit Card"]
    auto_loan = acc_ids["Auto Loan"]
    stu_loan = acc_ids["Federal Student Loan"]

    # 1. Backfill ~10.5 months of transactions (days 95..395 ago)
    tx_templates = [
        (checking, "WALMART SUPERCENTER", "Walmart", "Groceries", "expense", 68.0, 118.0, 0),
        (checking, "ALDI GROCERY", "Aldi", "Groceries", "expense", 42.0, 78.0, 0),
        (cc, "SHELL OIL GAS", "Shell", "Gas & Fuel", "expense", 29.0, 48.0, 1),
        (cc, "EXXONMOBIL FUEL", "Exxon", "Gas & Fuel", "expense", 31.0, 46.0, 1),
        (cc, "CHIPOTLE ONLINE", "Chipotle", "Dining & Fast Food", "expense", 11.5, 19.0, 0),
        (cc, "CULVERS DRIVE THRU", "Culver's", "Dining & Fast Food", "expense", 10.0, 17.5, 0),
        (cc, "AMAZON MARKETPLACE", "Amazon", "Shopping & Retail", "expense", 18.0, 74.0, 0),
        (cc, "SPOTIFY USA", "Spotify", "Phone & Subscriptions", "expense", 11.99, 11.99, 0),
    ]
    tx_rows = []
    for d_ago in range(395, 95, -1):
        d_str = (today - dt.timedelta(days=d_ago)).isoformat()
        # Weekly groceries / gas / dining cadence
        if d_ago % 7 == 1:
            t = rng.choice(tx_templates[:2])
            amt = round(rng.uniform(t[5], t[6]), 2)
            tx_rows.append((d_str, t[0], t[1], t[2], t[3], t[4], amt, "manual", t[7], "Spark Fuel" if t[7] else ""))
        if d_ago % 6 == 2:
            t = rng.choice(tx_templates[2:4])
            amt = round(rng.uniform(t[5], t[6]), 2)
            tx_rows.append((d_str, t[0], t[1], t[2], t[3], t[4], amt, "manual", t[7], "mileage" if t[7] else ""))
        if d_ago % 5 == 0:
            t = rng.choice(tx_templates[4:7])
            amt = round(rng.uniform(t[5], t[6]), 2)
            tx_rows.append((d_str, t[0], t[1], t[2], t[3], t[4], amt, "manual", 0, ""))
        # Monthly fixed bills & loan payments
        if d_ago % 30 == 1:
            tx_rows.append((d_str, checking, "CITY APARTMENTS RENT", "Rent", "Rent & Housing", "expense", 825.00, "manual", 0, ""))
            tx_rows.append((d_str, checking, "MIDWEST ELECTRIC & FIBER", "Utilities", "Utilities & Internet", "expense", round(rng.uniform(118.0, 162.0), 2), "manual", 0, ""))
            tx_rows.append((d_str, checking, "CAPITAL ONE AUTO PMT", "Capital One Auto", "Car Payment", "expense", 294.00, "manual", 0, ""))
            tx_rows.append((d_str, checking, "NELNET STUDENT LOAN", "Nelnet", "Student Loan", "expense", 138.00, "manual", 0, ""))
            tx_rows.append((d_str, checking, "DISCOVER CARD PAYMENT", "Discover", "Credit Card Payment", "transfer", round(rng.uniform(220.0, 380.0), 2), "manual", 0, ""))
            tx_rows.append((d_str, checking, "SPOTIFY USA", "Spotify", "Phone & Subscriptions", "expense", 11.99, "manual", 0, ""))
            tx_rows.append((d_str, savings, "HIGH-YIELD SAVINGS TRANSFER", "SoFi", "Savings", "transfer", 150.00, "manual", 0, ""))
        # Biweekly paycheck deposit
        if d_ago % 14 == 3:
            net = round(rng.uniform(790.0, 960.0), 2)
            tx_rows.append((d_str, checking, "MCDONALDS DIRECT DEPOSIT", "McDonald's", "McDonald's Paycheck", "income", net, "manual", 0, ""))
    conn.executemany(
        """INSERT INTO transactions (
            date, account_id, description, merchant, category, type, amount, source, is_tax_deductible, tax_category, is_demo
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
        tx_rows,
    )

    # 2. Extend Walmart Spark back to 54 weeks (weeks 16..53 ago)
    for w in range(16, 54):
        ws = today - dt.timedelta(days=today.weekday() + 7 * w)
        we = ws + dt.timedelta(days=6)
        base = round(rng.uniform(165.0, 265.0), 2)
        tips = round(rng.uniform(55.0, 118.0), 2)
        incent = round(rng.choice([0.0, 0.0, 15.0, 20.0, 35.0]), 2)
        miles = round(rng.uniform(130.0, 215.0), 1)
        hrs = round(rng.uniform(9.5, 16.5), 1)
        trips = rng.randint(11, 20)
        gas = round(miles * rng.uniform(0.14, 0.19), 2)
        conn.execute(
            """INSERT INTO spark_entries (
                week_start, week_end, base_pay, tips, incentives, mileage, hours_worked, trips_count, gas_expense, other_expenses, notes, is_demo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'Historical Spark week', 1)""",
            (ws.isoformat(), we.isoformat(), base, tips, incent, miles, hrs, trips, gas),
        )

    # 3. Extend W-2 McDonald's paystubs back ~13 months
    job_row = conn.execute("SELECT id, name FROM jobs ORDER BY id ASC LIMIT 1").fetchone()
    job_id = job_row["id"] if job_row else None
    emp_name = job_row["name"] if job_row else "McDonald's"
    oldest_ps = conn.execute("SELECT MIN(pay_date) FROM paystubs").fetchone()[0]
    if oldest_ps:
        base_d = dt.date.fromisoformat(oldest_ps)
        for p in range(1, 22):
            pd = base_d - dt.timedelta(days=14 * p)
            if (today - pd).days > 400:
                break
            ps_start = pd - dt.timedelta(days=14)
            ps_end = pd - dt.timedelta(days=1)
            reg_h = round(rng.uniform(52.0, 68.0), 1)
            ot_h = round(rng.choice([0.0, 0.0, 2.0, 4.5]), 1)
            rate = 16.0 if p > 10 else 16.5
            gross = round(reg_h * rate + ot_h * rate * 1.5, 2)
            fed = round(gross * 0.085, 2)
            state = round(gross * 0.0, 2)
            ss = round(gross * 0.062, 2)
            med = round(gross * 0.0145, 2)
            net = round(gross - fed - state - ss - med, 2)
            conn.execute(
                """INSERT INTO paystubs (
                    job_id, employer, pay_date, pay_period_start, pay_period_end, regular_hours, overtime_hours,
                    regular_rate, overtime_rate, gross_pay, federal_tax, state_tax, social_security,
                    medicare, other_deductions, net_pay, deposit_account_id, notes, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, 'Historical biweekly paystub', 1)""",
                (job_id, emp_name, pd.isoformat(), ps_start.isoformat(), ps_end.isoformat(), reg_h, ot_h, rate, round(rate * 1.5, 2), gross, fed, state, ss, med, net, checking),
            )

    # 4. Extend balance_snapshots back from 183 to 400 days ago (every 3 days)
    for days_ago in range(399, 182, -3):
        d = today - dt.timedelta(days=days_ago)
        prog = 1.0 - (days_ago / 400.0)
        wave = math.sin(days_ago / 14.0) * 140.0
        vals = {
            checking: 1180.0 + prog * 1250.0 + wave,
            savings: 1850.0 + prog * 2750.0,
            cc: 1120.0 - prog * 480.0 + abs(math.cos(days_ago / 10.0)) * 120.0,
            stu_loan: 12950.0 - prog * 1500.0,
            auto_loan: 11650.0 - prog * 2700.0,
        }
        for aid, bal in vals.items():
            snapshot_account_balance(conn, aid, round(max(0.0, bal), 2), d.isoformat())

    # 5. Extend holding_price_history back from 30 to 395 days ago
    holdings = conn.execute("SELECT id, symbol, avg_cost, current_price FROM holdings").fetchall()
    for h in holdings:
        hid = h["id"]
        sym = str(h["symbol"] or "").upper()
        if not sym:
            continue
        cur_p = float(h["current_price"] or h["avg_cost"] or 100.0)
        start_p = cur_p * rng.uniform(0.76, 0.90)
        prev_p = start_p
        for days_ago in range(395, 30, -2):
            d = (today - dt.timedelta(days=days_ago)).isoformat()
            prog = 1.0 - (days_ago / 395.0)
            noise = math.sin(days_ago / 11.0 + hid) * 0.025 + rng.uniform(-0.012, 0.012)
            p = round(max(1.0, (start_p + (cur_p - start_p) * prog) * (1.0 + noise)), 2)
            conn.execute(
                "INSERT OR IGNORE INTO holding_price_history (symbol, date, price, prev_close, source) VALUES (?, ?, ?, ?, 'demo')",
                (sym, d, p, round(prev_p, 2)),
            )
            prev_p = p

    # 6. Extend Wellness daily logs back 380 days & add ~75 historical workouts
    for days_ago in range(380, 13, -1):
        d = (today - dt.timedelta(days=days_ago)).isoformat()
        prog = 1.0 - (days_ago / 380.0)
        wt = round(184.5 - prog * 7.2 + math.sin(days_ago / 9.0) * 0.9 + rng.uniform(-0.4, 0.4), 1)
        slp = round(rng.uniform(6.2, 8.6), 1)
        water = rng.randint(56, 108)
        steps = rng.randint(5200, 13800)
        energy = rng.randint(5, 9)
        mood = rng.randint(6, 9)
        sore = rng.randint(1, 5)
        conn.execute(
            """INSERT OR IGNORE INTO wellness_daily (
                date, weight_lbs, sleep_hours, water_oz, steps, energy, mood, soreness, notes, is_demo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, '', 1)""",
            (d, wt, slp, water, steps, energy, mood, sore),
        )
    w_types = [("strength", "Push Day", 55), ("strength", "Pull Day", 50), ("strength", "Leg Day", 60), ("cardio", "Zone 2 Bike", 40), ("mobility", "Stretching & Core", 25)]
    for days_ago in range(380, 14, -5):
        wt_k, title, dur = rng.choice(w_types)
        d = (today - dt.timedelta(days=days_ago)).isoformat()
        conn.execute(
            """INSERT INTO wellness_workouts (
                date, workout_type, title, duration_mins, intensity, calories, mood_after, notes, is_demo
            ) VALUES (?, ?, ?, ?, 'moderate', ?, ?, 'Historical workout', 1)""",
            (d, wt_k, title, dur + rng.randint(-5, 10), dur * 7 + rng.randint(-20, 60), rng.randint(7, 10)),
        )

    # 7. Extend Running Log with ~65 runs across the past year
    shoe_row = conn.execute("SELECT id FROM running_shoes ORDER BY id ASC LIMIT 1").fetchone()
    shoe_id = shoe_row["id"] if shoe_row else None
    run_types = [("easy", "Easy Neighborhood Loop", 3.2, 5.0, 560), ("tempo", "Tempo Out & Back", 4.0, 6.2, 485), ("long", "Sunday Long Run", 6.5, 11.0, 550), ("intervals", "Track Repeats", 3.5, 5.0, 470)]
    for days_ago in range(375, 15, -6):
        rt, title, lo, hi, base_pace = rng.choice(run_types)
        dist = round(rng.uniform(lo, hi), 2)
        pace = base_pace + rng.uniform(-22, 22)
        dur = int(dist * pace)
        d = (today - dt.timedelta(days=days_ago)).isoformat()
        conn.execute(
            """INSERT INTO runs (
                date, start_time, title, run_type, distance_mi, duration_sec, elapsed_sec,
                pace_sec_per_mi, elevation_gain_ft, avg_hr, max_hr, avg_cadence, calories,
                shoe_id, effort_rpe, surface, source, notes, is_demo
            ) VALUES (?, '07:15', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'road', 'manual_basic', 'Historical run', 1)""",
            (d, title, rt, dist, dur, dur + rng.randint(10, 90), round(pace, 1), round(dist * rng.uniform(22, 55), 0), rng.randint(142, 168), rng.randint(172, 190), rng.randint(166, 178), int(dist * 108), shoe_id, rng.randint(5, 8)),
        )

    # 8. Extend Disc Golf with ~16 historical multi-player rounds across the year
    courses = [("Tuthill Park", 18, 54), ("Spencer Park", 18, 55), ("Sertoma Park", 18, 54), ("Tomar Park", 9, 27)]
    for days_ago in range(365, 25, -22):
        cname, holes, par = rng.choice(courses)
        d = (today - dt.timedelta(days=days_ago)).isoformat()
        cur = conn.execute(
            """INSERT INTO disc_golf_rounds (
                date, course_name, layout, holes_count, course_par, weather, wind, notes, is_demo
            ) VALUES (?, ?, 'Main', ?, ?, 'Partly Cloudy', 'Light', 'Historical round', 1)""",
            (d, cname, holes, par),
        )
        rid = cur.lastrowid
        my_score = par + rng.randint(-3, 5)
        fr_score = par + rng.randint(-1, 7)
        for pname, is_me, tot in [("Me", 1, my_score), ("Alex", 0, fr_score)]:
            birdies = rng.randint(1, 5)
            bogeys = max(0, tot - par + birdies)
            pars = max(0, holes - birdies - bogeys)
            conn.execute(
                """INSERT INTO disc_golf_scores (
                    round_id, player_name, is_me, total_score, aces, birdies, pars, bogeys, ob_strokes, is_demo
                ) VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?, 1)""",
                (rid, pname, is_me, tot, birdies, pars, bogeys, rng.randint(0, 2)),
            )

    # 9. Extend Credit Score History back months 7..13 ago
    for m_idx, d_ago in enumerate(range(390, 180, -30)):
        ds = (today - dt.timedelta(days=d_ago)).isoformat()
        base_s = 648 + m_idx * 5
        util_p = round(38.0 - m_idx * 1.4, 1)
        for bureau, off, model, src in [("experian", 0, "FICO 8", "Experian Free"), ("equifax", -7, "VantageScore 3.0", "Credit Karma"), ("transunion", -3, "VantageScore 3.0", "Credit Karma")]:
            conn.execute(
                """INSERT INTO credit_scores (
                    date, bureau, score, model, source, utilization_pct, hard_inquiries,
                    open_accounts, oldest_age_months, payment_history_pct, derogatory_marks, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, 2, 4, ?, 100.0, 0, 1)""",
                (ds, bureau, base_s + off, model, src, util_p, 26 + m_idx),
            )

    # 10. Backfill ~55 historical Daily Check-Ins across the past year
    refls = [
        "Stayed on budget and logged every expense.",
        "Good shift, saved extra from Spark tips.",
        "Solid workout and got to bed on time.",
        "Caught up on school assignments early.",
        "Low-spend day, cooked dinner at home.",
    ]
    for days_ago in range(365, 6, -6):
        ds = (today - dt.timedelta(days=days_ago)).isoformat()
        conn.execute(
            """INSERT OR IGNORE INTO daily_checkins (
                date, reflection, mood_label, highlight, tx_reviewed, bills_reviewed, assignments_reviewed, completed_at, is_demo
            ) VALUES (?, ?, 'good', 'Daily check-in complete', 1, 1, 1, ?, 1)""",
            (ds, rng.choice(refls), f"{ds} 21:00"),
        )
