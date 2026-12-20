"""SQLite database layer, schema, defaults, and demo dataset for Dylan's super awesome amazing tracker."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import os
import sqlite3
from pathlib import Path
from typing import Any

APP_VERSION = "1.22.1"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "pulse_finance.db"

ACCOUNT_TYPES = {
    "checking": {"label": "Checking", "group": "cash", "is_liability": False},
    "savings": {"label": "Savings", "group": "cash", "is_liability": False},
    "deposit": {"label": "Deposit / Pending", "group": "cash", "is_liability": False},
    "cash": {"label": "Cash Wallet", "group": "cash", "is_liability": False},
    "roth_ira": {"label": "Roth IRA", "group": "investments", "is_liability": False},
    "traditional_ira": {"label": "Traditional IRA", "group": "investments", "is_liability": False},
    "brokerage": {"label": "Stock Brokerage", "group": "investments", "is_liability": False},
    "401k": {"label": "401(k)", "group": "investments", "is_liability": False},
    "crypto": {"label": "Crypto", "group": "investments", "is_liability": False},
    "credit_card": {"label": "Credit Card", "group": "debt", "is_liability": True},
    "pay_in_4": {"label": "Pay in 4 (BNPL)", "group": "debt", "is_liability": True},
    "student_loan": {"label": "Student Loan", "group": "debt", "is_liability": True},
    "car_loan": {"label": "Car Loan", "group": "debt", "is_liability": True},
    "loan": {"label": "Personal / Other Loan", "group": "debt", "is_liability": True},
}

DEFAULT_SETTINGS = {
    "mode": "basic",
    "theme": "dark",
    "user_name": "You",
    "employer_name": "McDonald's",
    "employer_pay_freq": "biweekly",
    "tax_year": "2026",
    "filing_status": "single",
    "age_50_plus": "false",
    "state_name": "General / Custom",
    "state_tax_rate": "4.5",
    "mileage_rate_mode": "irs_2026_split",  # 'irs_2026_split' or 'custom'
    "mileage_rate_custom": "0.76",
    "ira_annual_limit": "7500",
    "weekly_income_goal": "900",
    "weekly_spending_budget": "500",
    "emergency_fund_goal": "5000",
    "tax_savings_pct_spark": "22",
    "auto_log_spark_tx": "true",
    "auto_log_paystub_tx": "true",
    "auto_fetch_stock_prices": "true",
    "auto_process_subscriptions": "true",
    "default_start_view": "complete_overview",
    "credit_target_score": "750",
    "credit_util_target_pct": "10",
    "credit_checkin_days": "30",
    "checkin_reminder_time": "20:00",
    "checkin_water_goal_oz": "80",
    "checkin_steps_goal": "8000",
    "checkin_sleep_goal_hrs": "7.5",
    "analyst_density": "compact",
    "chart_type_running_mileage": "bar",
    "running_weekly_weeks": "12",
    "chart_type_running_pace": "line",
    "chart_type_wellness_minutes": "bar",
    "chart_type_subs_forecast": "bar",
    "chart_type_cashflow": "bar",
    "chart_type_disc_golf": "line",
    "chart_type_credit": "line",
    "chart_show_grid": "true",
    "chart_smooth_lines": "true",
    "chart_show_points": "false",
    "garmin_email": "",
    "garmin_auto_sync": "false",
    "garmin_sync_wellness": "true",
    "garmin_lookback_days": "14",
    "garmin_default_shoe_id": "",
    "garmin_last_sync_date": "",
    "garmin_last_sync_at": "",
    "garmin_last_status": "",
    "vehicle_due_soon_miles": "600",
    "upkeep_due_soon_days": "14",
    "vault_warn_days": "60",
    "vault_clip_clear_sec": "30",
    "date_format": "YYYY-MM-DD",
    "disabled_sections": "",
    "is_demo_active": "true",
    "currency": "USD",
}

DEFAULT_CATEGORIES = [
    "Groceries",
    "Dining & Fast Food",
    "Gas & Fuel",
    "Auto & Maintenance",
    "Rent & Housing",
    "Utilities & Internet",
    "Phone & Subscriptions",
    "Shopping & Retail",
    "Pay in 4 Installment",
    "Credit Card Payment",
    "Loan Payment",
    "Student Loan",
    "Car Payment",
    "Entertainment",
    "Health & Medical",
    "Education",
    "Spark Expense",
    "Taxes & Fees",
    "Transfer",
    "Savings",
    "Investment",
    "McDonald's Paycheck",
    "Walmart Spark",
    "Deposit",
    "Refund",
    "Other Income",
    "Other",
]

DEFAULT_RULES = [
    ("mcdonald", "McDonald's Paycheck", "income", 0, 100),
    ("spark", "Walmart Spark", "income", 0, 95),
    ("shell", "Gas & Fuel", "expense", 1, 90),
    ("chevron", "Gas & Fuel", "expense", 1, 90),
    ("exxon", "Gas & Fuel", "expense", 1, 90),
    ("maverik", "Gas & Fuel", "expense", 1, 90),
    ("costco gas", "Gas & Fuel", "expense", 1, 92),
    ("love's", "Gas & Fuel", "expense", 1, 90),
    ("circle k", "Gas & Fuel", "expense", 1, 88),
    ("klarna", "Pay in 4 Installment", "payment", 0, 95),
    ("afterpay", "Pay in 4 Installment", "payment", 0, 95),
    ("affirm", "Pay in 4 Installment", "payment", 0, 95),
    ("paypal pay in 4", "Pay in 4 Installment", "payment", 0, 95),
    ("zip ", "Pay in 4 Installment", "payment", 0, 90),
    ("walmart", "Groceries", "expense", 0, 80),
    ("kroger", "Groceries", "expense", 0, 85),
    ("aldi", "Groceries", "expense", 0, 85),
    ("trader joe", "Groceries", "expense", 0, 85),
    ("target", "Shopping & Retail", "expense", 0, 75),
    ("amazon", "Shopping & Retail", "expense", 0, 75),
    ("spotify", "Phone & Subscriptions", "expense", 0, 85),
    ("netflix", "Phone & Subscriptions", "expense", 0, 85),
    ("apple.com", "Phone & Subscriptions", "expense", 0, 80),
    ("t-mobile", "Phone & Subscriptions", "expense", 0, 85),
    ("verizon", "Phone & Subscriptions", "expense", 0, 85),
    ("mint mobile", "Phone & Subscriptions", "expense", 0, 85),
    ("autozone", "Auto & Maintenance", "expense", 1, 88),
    ("jiffy lube", "Auto & Maintenance", "expense", 1, 88),
    ("o'reilly", "Auto & Maintenance", "expense", 1, 88),
    ("robinhood", "Investment", "investment", 0, 85),
    ("fidelity", "Investment", "investment", 0, 85),
    ("vanguard", "Investment", "investment", 0, 85),
    ("schwab", "Investment", "investment", 0, 85),
    ("irs ", "Taxes & Fees", "expense", 0, 90),
]


def is_liability_type(acc_type: str) -> bool:
    return bool(ACCOUNT_TYPES.get(acc_type, {}).get("is_liability", False))


def account_group(acc_type: str) -> str:
    return ACCOUNT_TYPES.get(acc_type, {}).get("group", "cash")


def get_conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(seed_demo_if_new: bool = True) -> None:
    is_new = not DB_PATH.exists()
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                institution TEXT DEFAULT '',
                type TEXT NOT NULL,
                balance REAL NOT NULL DEFAULT 0,
                credit_limit REAL,
                apr REAL,
                monthly_payment REAL,
                due_day INTEGER,
                original_amount REAL,
                installments_total INTEGER,
                installments_paid INTEGER,
                next_due_date TEXT,
                target_amount REAL,
                mask TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                is_active INTEGER NOT NULL DEFAULT 1,
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                account_id INTEGER,
                to_account_id INTEGER,
                description TEXT NOT NULL,
                merchant TEXT DEFAULT '',
                category TEXT NOT NULL DEFAULT 'Other',
                type TEXT NOT NULL DEFAULT 'expense',
                amount REAL NOT NULL DEFAULT 0,
                source TEXT NOT NULL DEFAULT 'manual',
                status TEXT NOT NULL DEFAULT 'cleared',
                tags TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                is_tax_deductible INTEGER NOT NULL DEFAULT 0,
                tax_category TEXT DEFAULT '',
                import_hash TEXT UNIQUE,
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE SET NULL,
                FOREIGN KEY (to_account_id) REFERENCES accounts(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions(date);
            CREATE INDEX IF NOT EXISTS idx_tx_account ON transactions(account_id);
            CREATE INDEX IF NOT EXISTS idx_tx_type ON transactions(type);

            CREATE TABLE IF NOT EXISTS spark_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                week_start TEXT NOT NULL,
                week_end TEXT NOT NULL,
                base_pay REAL NOT NULL DEFAULT 0,
                tips REAL NOT NULL DEFAULT 0,
                incentives REAL NOT NULL DEFAULT 0,
                mileage REAL NOT NULL DEFAULT 0,
                hours_worked REAL NOT NULL DEFAULT 0,
                trips_count INTEGER NOT NULL DEFAULT 0,
                gas_expense REAL NOT NULL DEFAULT 0,
                other_expenses REAL NOT NULL DEFAULT 0,
                odometer_start REAL,
                odometer_end REAL,
                deposit_account_id INTEGER,
                synced_transaction_id INTEGER,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (deposit_account_id) REFERENCES accounts(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS paystubs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                employer TEXT NOT NULL,
                pay_period_start TEXT NOT NULL,
                pay_period_end TEXT NOT NULL,
                pay_date TEXT NOT NULL,
                regular_hours REAL NOT NULL DEFAULT 0,
                regular_rate REAL NOT NULL DEFAULT 0,
                overtime_hours REAL NOT NULL DEFAULT 0,
                overtime_rate REAL NOT NULL DEFAULT 0,
                bonus_pay REAL NOT NULL DEFAULT 0,
                gross_pay REAL NOT NULL DEFAULT 0,
                federal_tax REAL NOT NULL DEFAULT 0,
                state_tax REAL NOT NULL DEFAULT 0,
                social_security REAL NOT NULL DEFAULT 0,
                medicare REAL NOT NULL DEFAULT 0,
                other_deductions REAL NOT NULL DEFAULT 0,
                net_pay REAL NOT NULL DEFAULT 0,
                deposit_account_id INTEGER,
                synced_transaction_id INTEGER,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (deposit_account_id) REFERENCES accounts(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS holdings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id INTEGER NOT NULL,
                symbol TEXT NOT NULL,
                name TEXT DEFAULT '',
                asset_type TEXT NOT NULL DEFAULT 'stock',
                shares REAL NOT NULL DEFAULT 0,
                avg_cost REAL NOT NULL DEFAULT 0,
                current_price REAL NOT NULL DEFAULT 0,
                annual_dividend REAL NOT NULL DEFAULT 0,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS ira_contributions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id INTEGER,
                tax_year INTEGER NOT NULL,
                date TEXT NOT NULL,
                amount REAL NOT NULL,
                contribution_type TEXT NOT NULL DEFAULT 'roth',
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS category_rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pattern TEXT NOT NULL,
                category TEXT NOT NULL,
                tx_type TEXT DEFAULT '',
                is_tax_deductible INTEGER NOT NULL DEFAULT 0,
                priority INTEGER NOT NULL DEFAULT 10,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT UNIQUE NOT NULL,
                weekly_limit REAL NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS balance_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                account_id INTEGER NOT NULL,
                balance REAL NOT NULL,
                UNIQUE(date, account_id),
                FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                role TEXT DEFAULT '',
                pay_type TEXT NOT NULL DEFAULT 'hourly',
                hourly_rate REAL NOT NULL DEFAULT 0,
                salary_annual REAL NOT NULL DEFAULT 0,
                overtime_multiplier REAL NOT NULL DEFAULT 1.5,
                pay_frequency TEXT NOT NULL DEFAULT 'biweekly',
                default_hours REAL NOT NULL DEFAULT 60,
                deposit_account_id INTEGER,
                color TEXT NOT NULL DEFAULT '#3b82f6',
                is_active INTEGER NOT NULL DEFAULT 1,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (deposit_account_id) REFERENCES accounts(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS goals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'item',
                target_amount REAL NOT NULL DEFAULT 0,
                current_amount REAL NOT NULL DEFAULT 0,
                target_date TEXT,
                linked_account_id INTEGER,
                icon TEXT NOT NULL DEFAULT '🎯',
                color TEXT NOT NULL DEFAULT '#00c805',
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (linked_account_id) REFERENCES accounts(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS school_semesters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                term TEXT NOT NULL DEFAULT 'Fall',
                year INTEGER NOT NULL,
                school_name TEXT DEFAULT '',
                credits REAL NOT NULL DEFAULT 12,
                status TEXT NOT NULL DEFAULT 'planned',
                start_date TEXT,
                end_date TEXT,
                payment_due_date TEXT,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS school_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                semester_id INTEGER NOT NULL,
                category TEXT NOT NULL DEFAULT 'tuition',
                description TEXT NOT NULL,
                amount REAL NOT NULL DEFAULT 0,
                is_paid INTEGER NOT NULL DEFAULT 0,
                paid_date TEXT,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (semester_id) REFERENCES school_semesters(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS school_aid (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                semester_id INTEGER NOT NULL,
                aid_type TEXT NOT NULL DEFAULT 'scholarship',
                name TEXT NOT NULL,
                amount REAL NOT NULL DEFAULT 0,
                interest_rate REAL,
                status TEXT NOT NULL DEFAULT 'accepted',
                disbursement_date TEXT,
                linked_account_id INTEGER,
                synced_to_loan INTEGER NOT NULL DEFAULT 0,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (semester_id) REFERENCES school_semesters(id) ON DELETE CASCADE,
                FOREIGN KEY (linked_account_id) REFERENCES accounts(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS school_courses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                semester_id INTEGER NOT NULL,
                code TEXT DEFAULT '',
                name TEXT NOT NULL,
                credits REAL NOT NULL DEFAULT 3,
                grade TEXT DEFAULT '',
                book_cost REAL NOT NULL DEFAULT 0,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (semester_id) REFERENCES school_semesters(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS note_folders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                color TEXT NOT NULL DEFAULT '#3b82f6',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                folder_id INTEGER,
                linked_account_id INTEGER,
                title TEXT NOT NULL,
                content TEXT DEFAULT '',
                tags TEXT DEFAULT '',
                is_pinned INTEGER NOT NULL DEFAULT 0,
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (folder_id) REFERENCES note_folders(id) ON DELETE SET NULL,
                FOREIGN KEY (linked_account_id) REFERENCES accounts(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS vehicles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                year INTEGER,
                make TEXT DEFAULT '',
                model TEXT DEFAULT '',
                trim TEXT DEFAULT '',
                vin TEXT DEFAULT '',
                license_plate TEXT DEFAULT '',
                color TEXT DEFAULT '',
                odometer INTEGER NOT NULL DEFAULT 0,
                fuel_type TEXT DEFAULT 'Gasoline',
                oil_spec TEXT DEFAULT '',
                tire_size TEXT DEFAULT '',
                purchase_date TEXT,
                purchase_price REAL,
                linked_loan_id INTEGER,
                insurance_info TEXT DEFAULT '',
                registration_due TEXT,
                inspection_due TEXT,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (linked_loan_id) REFERENCES accounts(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS vehicle_odometer_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vehicle_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                odometer INTEGER NOT NULL,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS vehicle_maintenance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vehicle_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'oil',
                interval_miles INTEGER,
                interval_months INTEGER,
                last_done_date TEXT,
                last_done_miles INTEGER,
                est_cost REAL NOT NULL DEFAULT 0,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS vehicle_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vehicle_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                odometer INTEGER,
                category TEXT NOT NULL DEFAULT 'repair',
                title TEXT NOT NULL,
                shop_or_store TEXT DEFAULT '',
                part_numbers TEXT DEFAULT '',
                warranty_info TEXT DEFAULT '',
                cost REAL NOT NULL DEFAULT 0,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS holding_price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                date TEXT NOT NULL,
                price REAL NOT NULL,
                prev_close REAL,
                source TEXT NOT NULL DEFAULT 'manual',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(symbol, date)
            );

            CREATE TABLE IF NOT EXISTS upkeep_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'cleaning',
                interval_value INTEGER NOT NULL DEFAULT 3,
                interval_unit TEXT NOT NULL DEFAULT 'months',
                last_done_date TEXT,
                next_due_date TEXT,
                est_cost REAL NOT NULL DEFAULT 0,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS appointments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'personal',
                date TEXT NOT NULL,
                time TEXT DEFAULT '',
                location TEXT DEFAULT '',
                contact_info TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'upcoming',
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS assignments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                semester_id INTEGER,
                course_id INTEGER,
                course_label TEXT DEFAULT '',
                title TEXT NOT NULL,
                assignment_type TEXT NOT NULL DEFAULT 'homework',
                priority TEXT NOT NULL DEFAULT 'medium',
                due_date TEXT,
                due_time TEXT DEFAULT '',
                est_minutes INTEGER,
                weight_pct REAL,
                grade_received TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'todo',
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (semester_id) REFERENCES school_semesters(id) ON DELETE SET NULL,
                FOREIGN KEY (course_id) REFERENCES school_courses(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS work_shifts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER,
                job_name TEXT DEFAULT '',
                date TEXT NOT NULL,
                start_time TEXT NOT NULL DEFAULT '09:00',
                end_time TEXT NOT NULL DEFAULT '17:00',
                unpaid_break_mins INTEGER NOT NULL DEFAULT 30,
                hours_override REAL,
                hourly_rate REAL NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'scheduled',
                repeat_group TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_assign_due ON assignments(due_date);
            CREATE INDEX IF NOT EXISTS idx_shift_date ON work_shifts(date);

            CREATE TABLE IF NOT EXISTS disc_golf_discs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                brand TEXT DEFAULT '',
                plastic TEXT DEFAULT '',
                category TEXT NOT NULL DEFAULT 'midrange',
                weight_g INTEGER,
                speed REAL NOT NULL DEFAULT 5,
                glide REAL NOT NULL DEFAULT 5,
                turn REAL NOT NULL DEFAULT 0,
                fade REAL NOT NULL DEFAULT 1,
                color_hex TEXT DEFAULT '#3b82f6',
                color_name TEXT DEFAULT '',
                stability_override TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'in_bag',
                aces INTEGER NOT NULL DEFAULT 0,
                price REAL,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS disc_golf_rounds (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                course_name TEXT NOT NULL,
                layout TEXT DEFAULT 'Main 18',
                holes_count INTEGER NOT NULL DEFAULT 18,
                course_par INTEGER NOT NULL DEFAULT 54,
                hole_pars TEXT DEFAULT '',
                weather TEXT DEFAULT '',
                wind TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS disc_golf_scores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                round_id INTEGER NOT NULL,
                player_name TEXT NOT NULL,
                is_me INTEGER NOT NULL DEFAULT 0,
                total_score INTEGER NOT NULL DEFAULT 54,
                hole_scores TEXT DEFAULT '',
                aces INTEGER NOT NULL DEFAULT 0,
                birdies INTEGER NOT NULL DEFAULT 0,
                pars INTEGER NOT NULL DEFAULT 0,
                bogeys INTEGER NOT NULL DEFAULT 0,
                ob_strokes INTEGER NOT NULL DEFAULT 0,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (round_id) REFERENCES disc_golf_rounds(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS personal_best_overrides (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                domain TEXT NOT NULL,
                metric_key TEXT NOT NULL,
                value_num REAL,
                display_value TEXT NOT NULL,
                date TEXT DEFAULT '',
                title TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(domain, metric_key)
            );

            CREATE TABLE IF NOT EXISTS calendar_feeds (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                provider TEXT NOT NULL DEFAULT 'ical',
                feed_url TEXT DEFAULT '',
                color_hex TEXT DEFAULT '#38bdf8',
                is_enabled INTEGER NOT NULL DEFAULT 1,
                last_synced_at TEXT DEFAULT '',
                last_status TEXT DEFAULT '',
                event_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS external_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                feed_id INTEGER NOT NULL,
                uid TEXT NOT NULL,
                title TEXT NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                start_time TEXT DEFAULT '',
                end_time TEXT DEFAULT '',
                is_all_day INTEGER NOT NULL DEFAULT 0,
                location TEXT DEFAULT '',
                description TEXT DEFAULT '',
                color_hex TEXT DEFAULT '#38bdf8',
                provider TEXT DEFAULT 'ical',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(feed_id, uid, start_date),
                FOREIGN KEY (feed_id) REFERENCES calendar_feeds(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_ext_ev_date ON external_events(start_date);

            CREATE TABLE IF NOT EXISTS vault_config (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                kdf_alg TEXT NOT NULL DEFAULT 'PBKDF2-SHA256',
                kdf_iterations INTEGER NOT NULL DEFAULT 210000,
                kdf_salt TEXT NOT NULL,
                verifier_iv TEXT NOT NULL,
                verifier_ct TEXT NOT NULL,
                secret_kind TEXT NOT NULL DEFAULT 'passphrase',
                auto_lock_mins INTEGER NOT NULL DEFAULT 15,
                hint TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS vault_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vault_scope TEXT NOT NULL DEFAULT 'safe',
                item_kind TEXT NOT NULL DEFAULT 'warranty',
                iv TEXT NOT NULL,
                ciphertext TEXT NOT NULL,
                has_file INTEGER NOT NULL DEFAULT 0,
                file_size_enc INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_vault_items_scope ON vault_items(vault_scope);

            CREATE TABLE IF NOT EXISTS vault_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL,
                iv TEXT NOT NULL,
                data_ct TEXT NOT NULL,
                size_bytes INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (item_id) REFERENCES vault_items(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_vault_files_item ON vault_files(item_id);

            CREATE TABLE IF NOT EXISTS wellness_workouts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                workout_type TEXT NOT NULL DEFAULT 'strength',
                title TEXT NOT NULL,
                duration_mins INTEGER NOT NULL DEFAULT 45,
                intensity TEXT NOT NULL DEFAULT 'moderate',
                calories INTEGER,
                distance_mi REAL,
                exercises TEXT DEFAULT '',
                mood_after INTEGER,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS wellness_daily (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL UNIQUE,
                weight_lbs REAL,
                sleep_hours REAL,
                water_oz INTEGER,
                steps INTEGER,
                energy INTEGER,
                mood INTEGER,
                soreness INTEGER,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS running_shoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                brand TEXT DEFAULT '',
                color_hex TEXT DEFAULT '#ff5000',
                initial_miles REAL NOT NULL DEFAULT 0,
                max_miles REAL NOT NULL DEFAULT 400,
                status TEXT NOT NULL DEFAULT 'active',
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                start_time TEXT DEFAULT '',
                title TEXT NOT NULL,
                run_type TEXT NOT NULL DEFAULT 'easy',
                distance_mi REAL NOT NULL DEFAULT 0,
                duration_sec INTEGER NOT NULL DEFAULT 0,
                elapsed_sec INTEGER,
                pace_sec_per_mi REAL NOT NULL DEFAULT 0,
                elevation_gain_ft REAL NOT NULL DEFAULT 0,
                avg_hr INTEGER,
                max_hr INTEGER,
                avg_cadence INTEGER,
                calories INTEGER,
                shoe_id INTEGER,
                effort_rpe INTEGER,
                weather TEXT DEFAULT '',
                surface TEXT DEFAULT 'road',
                location TEXT DEFAULT '',
                splits_json TEXT DEFAULT '[]',
                track_json TEXT DEFAULT '[]',
                source TEXT NOT NULL DEFAULT 'manual_basic',
                import_hash TEXT UNIQUE,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (shoe_id) REFERENCES running_shoes(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_runs_date ON runs(date);

            CREATE TABLE IF NOT EXISTS subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                vendor TEXT DEFAULT '',
                category TEXT NOT NULL DEFAULT 'Phone & Subscriptions',
                sub_type TEXT NOT NULL DEFAULT 'subscription',
                amount REAL NOT NULL DEFAULT 0,
                is_variable INTEGER NOT NULL DEFAULT 0,
                split_count INTEGER NOT NULL DEFAULT 1,
                charge_mode TEXT NOT NULL DEFAULT 'full',
                frequency TEXT NOT NULL DEFAULT 'monthly',
                custom_days INTEGER NOT NULL DEFAULT 30,
                next_due_date TEXT NOT NULL,
                last_charged_date TEXT,
                trial_end_date TEXT,
                intro_amount REAL,
                reminder_days INTEGER NOT NULL DEFAULT 3,
                account_id INTEGER,
                tx_type TEXT NOT NULL DEFAULT 'expense',
                auto_deduct INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL DEFAULT 'active',
                cancel_url TEXT DEFAULT '',
                color_hex TEXT DEFAULT '#ec4899',
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS subscription_charges (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subscription_id INTEGER NOT NULL,
                transaction_id INTEGER,
                account_id INTEGER,
                charge_date TEXT NOT NULL,
                amount REAL NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'posted',
                source TEXT NOT NULL DEFAULT 'auto',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(subscription_id, charge_date),
                FOREIGN KEY (subscription_id) REFERENCES subscriptions(id) ON DELETE CASCADE,
                FOREIGN KEY (transaction_id) REFERENCES transactions(id) ON DELETE SET NULL,
                FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_sub_next_due ON subscriptions(next_due_date);

            CREATE TABLE IF NOT EXISTS credit_scores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                bureau TEXT NOT NULL DEFAULT 'experian',
                score INTEGER NOT NULL,
                model TEXT NOT NULL DEFAULT 'FICO 8',
                source TEXT DEFAULT '',
                utilization_pct REAL,
                total_balance REAL,
                total_limit REAL,
                hard_inquiries INTEGER,
                open_accounts INTEGER,
                oldest_age_months INTEGER,
                payment_history_pct REAL,
                derogatory_marks INTEGER,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_credit_date ON credit_scores(date);

            CREATE TABLE IF NOT EXISTS daily_checkins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL UNIQUE,
                reflection TEXT DEFAULT '',
                mood_label TEXT DEFAULT '',
                highlight TEXT DEFAULT '',
                tx_reviewed INTEGER NOT NULL DEFAULT 0,
                bills_reviewed INTEGER NOT NULL DEFAULT 0,
                assignments_reviewed INTEGER NOT NULL DEFAULT 0,
                completed_at TEXT,
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS import_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                format TEXT NOT NULL,
                imported_count INTEGER NOT NULL DEFAULT 0,
                skipped_duplicates INTEGER NOT NULL DEFAULT 0,
                account_id INTEGER,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                icon TEXT DEFAULT '🏷',
                color_hex TEXT DEFAULT '#3b82f6',
                cat_group TEXT NOT NULL DEFAULT 'spending',
                is_fixed INTEGER NOT NULL DEFAULT 0,
                weekly_budget REAL,
                notes TEXT DEFAULT '',
                is_system INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            """
        )

        # Safe migrations for existing databases
        p_cols = [r["name"] for r in conn.execute("PRAGMA table_info(paystubs)").fetchall()]
        if "job_id" not in p_cols:
            conn.execute("ALTER TABLE paystubs ADD COLUMN job_id INTEGER REFERENCES jobs(id) ON DELETE SET NULL")
        dg_cols = [r["name"] for r in conn.execute("PRAGMA table_info(disc_golf_rounds)").fetchall()]
        if "hole_pars" not in dg_cols:
            conn.execute("ALTER TABLE disc_golf_rounds ADD COLUMN hole_pars TEXT DEFAULT ''")
        disc_cols = [r["name"] for r in conn.execute("PRAGMA table_info(disc_golf_discs)").fetchall()]
        if "stability_override" not in disc_cols:
            conn.execute("ALTER TABLE disc_golf_discs ADD COLUMN stability_override TEXT DEFAULT ''")

        # Ensure default settings exist
        for k, v in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v)
            )

        # Migrate existing paystubs into jobs table if jobs is empty but paystubs exist
        job_count = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        if job_count == 0:
            emp_rows = conn.execute("SELECT DISTINCT employer, AVG(regular_rate) AS avg_rate FROM paystubs GROUP BY employer").fetchall()
            for r in emp_rows:
                emp_name = (r["employer"] or "McDonald's").strip()
                cur = conn.execute(
                    """INSERT INTO jobs (name, role, pay_type, hourly_rate, pay_frequency, default_hours, color)
                    VALUES (?, 'Crew Member', 'hourly', ?, 'biweekly', 60, '#3b82f6')""",
                    (emp_name, round(float(r["avg_rate"] or 16.5), 2)),
                )
                conn.execute("UPDATE paystubs SET job_id = ? WHERE employer = ? AND job_id IS NULL", (cur.lastrowid, emp_name))

        # Seed default rules if empty
        rule_count = conn.execute("SELECT COUNT(*) FROM category_rules").fetchone()[0]
        if rule_count == 0:
            conn.executemany(
                "INSERT INTO category_rules (pattern, category, tx_type, is_tax_deductible, priority) VALUES (?, ?, ?, ?, ?)",
                DEFAULT_RULES,
            )

        # Seed default Rocket-Money-style categories cleanly if empty / missing
        cat_meta = {
            "Groceries": ("🛒", "#00c805", "spending", 0),
            "Dining & Fast Food": ("🍔", "#ff5000", "spending", 0),
            "Gas & Fuel": ("⛽", "#f5b942", "spending", 0),
            "Auto & Maintenance": ("🚗", "#f59e0b", "bills", 1),
            "Rent & Housing": ("🏠", "#ef4444", "bills", 1),
            "Utilities & Internet": ("💡", "#14b8a6", "bills", 1),
            "Phone & Subscriptions": ("📱", "#ec4899", "bills", 1),
            "Shopping & Retail": ("🛍", "#a78bfa", "spending", 0),
            "Pay in 4 Installment": ("◔", "#f97316", "debt", 1),
            "Credit Card Payment": ("💳", "#3b82f6", "debt", 1),
            "Loan Payment": ("🏦", "#6366f1", "debt", 1),
            "Student Loan": ("🎓", "#60a5fa", "debt", 1),
            "Car Payment": ("🚙", "#eab308", "debt", 1),
            "Entertainment": ("🎬", "#c084fc", "spending", 0),
            "Health & Medical": ("♥", "#10b981", "bills", 1),
            "Education": ("📚", "#38bdf8", "bills", 1),
            "Spark Expense": ("⚡", "#f59e0b", "spending", 0),
            "Taxes & Fees": ("§", "#94a3b8", "bills", 1),
            "Transfer": ("⇄", "#64748b", "transfer", 0),
            "Savings": ("◎", "#22c55e", "savings", 0),
            "Investment": ("↗", "#00c805", "savings", 0),
            "McDonald's Paycheck": ("💵", "#00c805", "income", 0),
            "Walmart Spark": ("⚡", "#22c55e", "income", 0),
            "Deposit": ("↓", "#10b981", "income", 0),
            "Refund": ("↩", "#14b8a6", "income", 0),
            "Other Income": ("＋", "#84cc16", "income", 0),
            "Other": ("🏷", "#656f78", "other", 0),
        }
        for cname in DEFAULT_CATEGORIES:
            ico, col, grp, is_fix = cat_meta.get(cname, ("🏷", "#656f78", "spending", 0))
            conn.execute(
                """INSERT OR IGNORE INTO categories (name, icon, color_hex, cat_group, is_fixed, is_system)
                VALUES (?, ?, ?, ?, ?, 1)""",
                (cname, ico, col, grp, is_fix),
            )

        conn.commit()

    if is_new and seed_demo_if_new:
        seed_demo_data()


def get_settings(conn: sqlite3.Connection | None = None) -> dict[str, str]:
    close = False
    if conn is None:
        conn = get_conn()
        close = True
    try:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        result = dict(DEFAULT_SETTINGS)
        for r in rows:
            result[r["key"]] = r["value"]
        return result
    finally:
        if close:
            conn.close()


def update_settings(updates: dict[str, Any]) -> dict[str, str]:
    with get_conn() as conn:
        for k, v in updates.items():
            if k is None:
                continue
            val = "true" if v is True else ("false" if v is False else str(v))
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (str(k), val),
            )
        conn.commit()
        return get_settings(conn)


def compute_import_hash(date: str, amount: float, description: str, account_id: int | None) -> str:
    norm_desc = " ".join((description or "").lower().strip().split())
    payload = f"{date}|{amount:.2f}|{norm_desc}|{account_id or 0}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def snapshot_account_balance(conn: sqlite3.Connection, account_id: int, balance: float, date_str: str | None = None) -> None:
    d = date_str or dt.date.today().isoformat()
    conn.execute(
        "INSERT INTO balance_snapshots (date, account_id, balance) VALUES (?, ?, ?) "
        "ON CONFLICT(date, account_id) DO UPDATE SET balance=excluded.balance",
        (d, account_id, float(balance)),
    )


def clear_all_data(reset_demo_flag: bool = True) -> None:
    with get_conn() as conn:
        for tbl in (
            "daily_checkins",
            "credit_scores",
            "subscription_charges",
            "subscriptions",
            "runs",
            "running_shoes",
            "wellness_daily",
            "wellness_workouts",
            "disc_golf_scores",
            "disc_golf_rounds",
            "disc_golf_discs",
            "personal_best_overrides",
            "external_events",
            "calendar_feeds",
            "work_shifts",
            "assignments",
            "appointments",
            "upkeep_items",
            "vehicle_records",
            "vehicle_maintenance",
            "vehicle_odometer_logs",
            "vehicles",
            "notes",
            "note_folders",
            "school_courses",
            "school_aid",
            "school_items",
            "school_semesters",
            "transactions",
            "spark_entries",
            "paystubs",
            "jobs",
            "goals",
            "holding_price_history",
            "holdings",
            "ira_contributions",
            "balance_snapshots",
            "import_logs",
            "budgets",
            "accounts",
        ):
            conn.execute(f"DELETE FROM {tbl}")
        if reset_demo_flag:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES ('is_demo_active', 'false') "
                "ON CONFLICT(key) DO UPDATE SET value='false'"
            )
        conn.commit()


BACKUP_TABLES = [
    "settings",
    "accounts",
    "jobs",
    "goals",
    "school_semesters",
    "school_items",
    "school_aid",
    "school_courses",
    "note_folders",
    "notes",
    "vehicles",
    "vehicle_odometer_logs",
    "vehicle_maintenance",
    "vehicle_records",
    "upkeep_items",
    "appointments",
    "assignments",
    "work_shifts",
    "disc_golf_discs",
    "disc_golf_rounds",
    "disc_golf_scores",
    "personal_best_overrides",
    "calendar_feeds",
    "external_events",
    "wellness_workouts",
    "wellness_daily",
    "running_shoes",
    "runs",
    "subscriptions",
    "subscription_charges",
    "credit_scores",
    "daily_checkins",
    "transactions",
    "spark_entries",
    "paystubs",
    "holdings",
    "holding_price_history",
    "ira_contributions",
    "category_rules",
    "categories",
    "budgets",
    "balance_snapshots",
    "import_logs",
    "vault_config",
    "vault_items",
    "vault_files",
]


def reset_default_settings() -> dict[str, str]:
    """Reset preference keys to defaults while preserving is_demo_active and all user records."""
    with get_conn() as conn:
        demo_row = conn.execute("SELECT value FROM settings WHERE key='is_demo_active'").fetchone()
        keep_demo = demo_row["value"] if demo_row else "false"
        conn.execute("DELETE FROM settings")
        for k, v in DEFAULT_SETTINGS.items():
            val = keep_demo if k == "is_demo_active" else v
            conn.execute("INSERT INTO settings (key, value) VALUES (?, ?)", (k, val))
        conn.commit()
        return get_settings(conn)


def get_diagnostics(host: str = "127.0.0.1", port: int = 8742) -> dict[str, Any]:
    import sys

    counts: dict[str, int] = {}
    with get_conn() as conn:
        for tbl in BACKUP_TABLES:
            try:
                counts[tbl] = int(conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
            except Exception:
                counts[tbl] = 0

    db_size = DB_PATH.stat().st_size if DB_PATH.exists() else 0
    log_path = DATA_DIR / "pulse-finance.log"
    log_tail = ""
    if log_path.exists():
        try:
            lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
            log_tail = "\n".join(lines[-40:])
        except Exception:
            log_tail = "(Unable to read log file)"

    return {
        "app_version": APP_VERSION,
        "schema_version": 15,
        "python_version": sys.version.split()[0],
        "platform": sys.platform,
        "project_root": str(PROJECT_ROOT),
        "db_path": str(DB_PATH),
        "db_size_kb": round(db_size / 1024.0, 1),
        "host": host,
        "port": port,
        "table_counts": counts,
        "total_records": sum(counts.values()),
        "log_tail": log_tail,
    }


def export_full_backup() -> dict[str, Any]:
    """Export the entire Dylan's super awesome amazing tracker database as a portable cloud-ready JSON dict."""
    with get_conn() as conn:
        tables: dict[str, list[dict[str, Any]]] = {}
        for tbl in BACKUP_TABLES:
            rows = conn.execute(f"SELECT * FROM {tbl}").fetchall()
            tables[tbl] = [dict(r) for r in rows]
        return {
            "app": "Dylan's super awesome amazing tracker",
            "schema_version": 15,
            "exported_at": dt.datetime.now().isoformat(timespec="seconds"),
            "tables": tables,
        }


def restore_full_backup(payload: dict[str, Any]) -> dict[str, Any]:
    """Restore a portable Dylan's super awesome amazing tracker JSON backup, replacing current data cleanly."""
    if not isinstance(payload, dict) or "tables" not in payload or not isinstance(payload["tables"], dict):
        raise ValueError("Invalid backup file (missing 'tables' object).")
    tables = payload["tables"]
    counts: dict[str, int] = {}

    with get_conn() as conn:
        conn.execute("PRAGMA foreign_keys = OFF")
        try:
            for tbl in reversed(BACKUP_TABLES):
                conn.execute(f"DELETE FROM {tbl}")

            for tbl in BACKUP_TABLES:
                rows = tables.get(tbl, [])
                if not isinstance(rows, list):
                    continue
                valid_cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()}
                inserted = 0
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    cols = [c for c in row.keys() if c in valid_cols]
                    if not cols:
                        continue
                    placeholders = ", ".join(["?"] * len(cols))
                    col_sql = ", ".join(cols)
                    vals = [row[c] for c in cols]
                    conn.execute(f"INSERT OR REPLACE INTO {tbl} ({col_sql}) VALUES ({placeholders})", vals)
                    inserted += 1
                counts[tbl] = inserted

            # Ensure defaults still exist for any new setting keys
            for k, v in DEFAULT_SETTINGS.items():
                conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

            conn.commit()
        finally:
            conn.execute("PRAGMA foreign_keys = ON")

    return {"ok": True, "restored_counts": counts, "total_records": sum(counts.values())}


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

        conn.execute(
            "INSERT INTO settings (key, value) VALUES ('is_demo_active', 'true') "
            "ON CONFLICT(key) DO UPDATE SET value='true'"
        )
        conn.commit()
