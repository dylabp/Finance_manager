"""SQLite database layer, schema, defaults, and demo dataset for LifeLedger."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import os
import importlib.util
import shutil
import sqlite3
from pathlib import Path
from typing import Any

APP_VERSION = "13.10.4"
SCHEMA_VERSION = 38
PROJECT_ROOT = Path(__file__).resolve().parent.parent
_env_data_dir = os.environ.get("LIFELEDGER_DATA_DIR", "").strip()
DATA_DIR = Path(_env_data_dir).expanduser().resolve() if _env_data_dir else (PROJECT_ROOT / "data")
REAL_DB_PATH = DATA_DIR / "pulse_finance.db"
SIM_DB_PATH = DATA_DIR / "sim_fresh.db"
SIM_MARKER_PATH = DATA_DIR / ".sim_state.json"
DB_PATH = REAL_DB_PATH
SAMPLE_DATA_DIR = PROJECT_ROOT / "sample_data"
SAMPLE_DATA_REMOVED_MARKER = DATA_DIR / ".sample_data_removed"


def _sim_read_marker() -> dict[str, Any] | None:
    try:
        if not SIM_MARKER_PATH.exists():
            return None
        raw = json.loads(SIM_MARKER_PATH.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) and raw.get("active") else None
    except Exception:
        return None


def is_sim_mode() -> bool:
    return bool(_sim_read_marker()) or (DB_PATH == SIM_DB_PATH)


def get_sim_status() -> dict[str, Any]:
    mk = _sim_read_marker()
    if mk:
        return {
            "active": True,
            "mode": str(mk.get("mode") or "blank"),
            "started_at": str(mk.get("started_at") or ""),
            "db_name": SIM_DB_PATH.name,
        }
    return {"active": False, "mode": "", "started_at": "", "db_name": REAL_DB_PATH.name}


def enter_sim_mode(mode: str = "blank") -> dict[str, Any]:
    """Switch active SQLite DB to an isolated throwaway sandbox DB.

    The real database (`pulse_finance.db`), real `sync_local.json`, mail cache,
    vault files, and Plaid/Teller credentials remain 100% untouched.
    """
    global DB_PATH
    sim_mode = "demo" if str(mode or "").strip().lower() == "demo" else "blank"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for suf in ("", "-wal", "-shm"):
        p = Path(str(SIM_DB_PATH) + suf)
        if p.exists():
            try:
                p.unlink()
            except OSError:
                pass
    DB_PATH = SIM_DB_PATH
    marker = {
        "active": True,
        "mode": sim_mode,
        "started_at": dt.datetime.now().isoformat(timespec="seconds"),
    }
    SIM_MARKER_PATH.write_text(json.dumps(marker, indent=2), encoding="utf-8")
    init_db(seed_demo_if_new=(sim_mode == "demo"))
    return get_sim_status()


def exit_sim_mode() -> dict[str, Any]:
    """Restore real SQLite database and delete the throwaway simulation DB."""
    global DB_PATH
    DB_PATH = REAL_DB_PATH
    try:
        if SIM_MARKER_PATH.exists():
            SIM_MARKER_PATH.unlink()
    except OSError:
        pass
    for suf in ("", "-wal", "-shm"):
        p = Path(str(SIM_DB_PATH) + suf)
        if p.exists():
            try:
                p.unlink()
            except OSError:
                pass
    return get_sim_status()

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
    "theme_mode": "dark",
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
    "spark_auto_recognize_deposits": "true",
    "spark_deposit_mode": "auto",
    "spark_deposit_account_id": "",
    "spark_deposit_keywords": "spark,onepay,one pay,walmart spark,branch,ddi,doordash,instacart,uber,lyft,grubhub,amazon flex,shipt",
    "auto_log_paystub_tx": "true",
    "auto_fetch_stock_prices": "true",
    "auto_process_subscriptions": "true",
    "default_start_view": "my_day",
    "credit_target_score": "750",
    "credit_util_target_pct": "10",
    "credit_checkin_days": "30",
    "checkin_schedule": "evening",
    "checkin_morning_time": "08:30",
    "checkin_midday_time": "12:30",
    "checkin_reminder_time": "20:00",
    "checkin_fields": "sleep,water,steps,weight,mood,energy,shift,reflection",
    "fitness_nav_mode": "combined",
    "dg_gps_enabled": "true",
    "dg_opt_shot_tracking": "false",
    "dg_live_essentials": "true",   # phone live round: Essentials view (score, distance to basket, shot tracker); the rest is behind "More"
    "dg_flight_helper_enabled": "false",
    "dg_throw_style": "rhbh",
    "social_auto_approve_matches": "true",
    "social_auto_send_rounds": "true",
    "social_hidden_json": "{}",
    "social_accept_round_removals": "true",
    "share_course_pins": "true",
    "dg_round_pins_to_course": "ask",   # ask | always | never: what happens to pins/tees marked during a live round when it finishes
    "dg_basket_pin_check": "true",
    "due_date_overrides_json": "{}",
    "social_auto_v6": "false",
    "dg_opt_water_hazard": "false",
    "dg_opt_add_stroke": "false",
    "dg_opt_stuck_in_tree": "false",
    "dg_opt_mulligan": "false",
    "dg_opt_provisional": "false",
    "dg_opt_practice_multi": "false",
    "checkin_water_goal_oz": "80",
    "hydration_unit": "oz",
    "hydration_presets_json": '[{"id":"glass","name":"Glass","icon":"🥛","amount":8,"unit":"oz"},{"id":"can","name":"Can","icon":"🥤","amount":12,"unit":"oz"},{"id":"bottle_sm","name":"Water Bottle","icon":"🧴","amount":16.9,"unit":"oz"},{"id":"bottle_lg","name":"Big Bottle","icon":"💧","amount":32,"unit":"oz"}]',
    "wellness_hydration_enabled": "true",
    "wellness_sleep_enabled": "true",
    "wellness_steps_enabled": "true",
    "wellness_weight_enabled": "true",
    "wellness_mood_enabled": "true",
    "wellness_supplements_enabled": "false",
    "feature_contact_lens_enabled": "false",
    "contact_lens_json": "{}",
    "cal_show_contact_lenses": "true",
    "rem_show_contact_lenses": "true",
    "myday_show_contact_lenses": "true",
    "notif_contact_lenses": "true",
    "checkin_steps_goal": "8000",
    "checkin_sleep_goal_hrs": "7.5",
    "checkin_auto_meds": "true",
    "checkin_show_tx_adder": "false",
    "smart_saved_suggestions_enabled": "true",
    "school_sem_notify_enabled": "true",
    "school_sem_notify_days_before": "14",
    "school_sem_notify_time": "09:00",
    "school_grade_scale": "",  # JSON [[min_pct,"A"],...]; blank = standard US scale
    "school_layout": "auto",  # auto | single | apps (auto = one School app in basic/simple, separate School apps in advanced/analyst)
    "school_sem_notify_dates_json": "",
    "school_sem_notify_dismissed": "",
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
    "spark_odo_reminder_done_year": "",
    "spark_odo_reminder_dismissed_year": "",
    "rem_show_assignments": "true",
    "rem_show_bills": "true",
    "rem_show_subscriptions": "true",
    "rem_show_upkeep": "true",
    "rem_show_appointments": "true",
    "rem_show_vehicles": "true",
    "rem_show_shifts": "false",
    "rem_show_goals": "false",
    "rem_show_calendar": "true",
    "cal_show_reminders": "true",
    "rem_show_spark_odo": "true",
    "auto_backup_enabled": "true",
    "auto_backup_interval_hours": "24",
    "auto_backup_keep_count": "10",
    "auto_backup_dir": "",
    "auto_backup_last_at": "",
    "auto_backup_last_status": "",
    "auto_offline_backup_v1_migrated": "false",
    "auto_offline_backup_notice_pending": "false",
    "lockdown_active": "false",
    "lockdown_scopes": "finance,income,school,life,hobbies,calendar",
    "lockdown_locked_at": "",
    "lockdown_secret_kind": "passphrase",
    "tax_season_flash_enabled": "true",
    "tax_season_force_show": "false",
    "notif_enabled": "true",
    "focus_level": "3",
    "notif_quiet_start": "22:00",
    "notif_quiet_end": "07:30",
    "notif_check_interval_mins": "30",
    "notif_bills": "true",
    "notif_bills_lead_days": "1",
    "notif_assignments": "true",
    "notif_reminders": "true",
    "notif_checkin": "true",
    "notif_gig": "true",
    "notif_workouts": "false",
    "notif_routines": "true",
    "notif_shopping": "false",
    "notif_spark_odo": "true",
    "notif_vehicles": "true",
    "notif_sent_keys": "{}",
    "gig_active_preset": "spark_only",
    "gig_platforms_json": "",
    "theme_custom_bg": "#0b0f14",
    "theme_custom_surface": "#141a22",
    "theme_custom_text": "#f3f6fa",
    "theme_custom_accent": "#00c805",
    "theme_custom_danger": "#ff5000",
    "theme_custom_border": "#25303d",
    "theme_btn_shape": "pill",
    "theme_card_radius": "14",
    "theme_font_family": "system",
    "theme_blur_strength": "16",
    "theme_border_style": "subtle",
    "theme_density": "normal",
    "layout_mode": "simple",
    "simple_hidden_apps": "",
    "mode_show_simple": "true",
    "mode_show_basic": "true",
    "mode_show_advanced": "true",
    "mode_show_analyst": "true",
    "ui_show_mode_toggle": "true",
    "ui_show_global_search": "true",
    "global_search_json": "{}",  # which categories global search covers + tab options; see static/search_catalog.json
    "ui_show_category_bar": "true",
    "bug_reporter_enabled": "false",
    "bug_reporter_fab_enabled": "false",
    "bug_reporter_fab_pos": "bottom-left",
    "bug_reporter_telemetry": "minimal",
    "bug_reporter_default_mode": "basic",
    "bug_reporter_auto_sync": "true",
    "app_icon_mode": "theme",
    "app_icon_preset": "default",
    "theme_sync_enabled": "true",
    "dg_auto_import_courses": "true",
    "ui_show_themes_btn": "true",
    "ui_show_theme_cycle_btn": "true",
    "ui_show_import_btn": "true",
    "ui_show_add_btn": "true",
    "ui_show_subtitle": "true",
    "ui_show_nav_sections": "true",
    "ui_show_nav_zones": "true",
    "ui_show_footer_backup": "true",
    "ui_show_footer_privacy": "true",
    "ui_show_simple_greeting": "true",
    "ui_font_scale": "100",
    "ui_high_contrast_focus": "false",
    "ui_reduce_motion": "false",
    "ui_simple_hints": "true",
    "ui_simple_hide_charts": "false",
    "sidebar_custom_json": "{}",
    "sidebar_subtabs_json": "{}",
    "sidebar_hidden_json": "[]",
    "module_visibility_json": "{}",
    "sidebar_order_json": "{}",
    "settings_group_order_json": "[]",
    "k401_annual_salary": "55000",
    "k401_employee_pct": "6",
    "k401_match_pct": "100",
    "k401_match_cap_pct": "4",
    "k401_irs_limit": "23500",
    "k401_age": "24",
    "k401_target_age": "65",
    "k401_vesting_pct": "100",
    "k401_expected_return": "7.0",
    "k401_tax_bracket": "22",
    "k401_paychecks_per_year": "26",
    "date_format": "YYYY-MM-DD",
    "email_poll_mins": "0",
    "email_notif_enabled": "false",
    "email_default_block_images": "true",
    "email_layout": "3-pane",
    "email_sort": "date_desc",
    "email_group_by": "none",
    "email_per_page": "40",
    "email_reader_theme": "light",
    "email_reader_zoom": "100",
    "email_show_avatars": "true",
    "email_show_size": "true",
    "email_thread_grouping": "false",
    "email_mark_read_open": "true",
    "email_allow_links": "true",
    "email_warn_no_subject": "true",
    "email_always_bcc": "",
    "email_shortcuts_enabled": "true",
    "personal_hub_url": "",
    "personal_hub_links_json": "[]",
    "personal_hub_sidebar": "false",
    "my_day_remind_spark": "true",
    "my_day_spark_schedule": "sunday",
    "mail_local_store": "false",
    "plaid_sync_keys_e2ee": "false",
    "plaid_clean_descriptions": "true",
    "bank_desc_cleaner_v1_migrated": "false",
    "feature_sync_enabled": "true",
    # Shopping List trip estimates (never linked to accounts or transactions)
    "shopping_tax_rate": "0",
    "shopping_tax_buffer_pct": "0",
    "feature_shopping_price_history_enabled": "false",  # opt-in "Smart pricing": remember prices, auto-fill, trip estimate
    "feature_shopping_live_prices_enabled": "false",
    "shopping_kroger_location_id": "",
    "shopping_kroger_location_name": "",
    "shopping_openprices_enabled": "false",
    "feature_vault_enabled": "false",
    "dev_legacy_vault_enabled": "false",
    "dev_auto_restart_after_update": "false",
    "dev_mute_sync_offline_warning": "false",
    "dev_classic_settings_layout": "false",
    "classic_settings_off_v1_migrated": "false",
    "sync_simplify_1pw_dismissed": "false",
    "push_locked_broadcast_enabled": "true",
    "notif_reminder_devices": "all",  # all | phone | desktop: which device should remind (security/admin alerts always come through)
    "feature_server_alerts_enabled": "false",  # opt-in: show Sync Server alerts (announcements, kudos, admin notices) in a top-bar bell
    "push_locked_broadcast_titles": "false",
    "phone_pings_default_on_v1_migrated": "false",
    "sync_offline_snooze_until": "0",
    "update_restart_prompt_dismissed": "false",
    "dev_ai_integration_enabled": "false",
    "dev_ai_allow_sensitive_access": "false",
    "feature_ai_assistant_enabled": "false",
    "ai_sensitive_consent_json": "[]",
    "ai_cloud_consent_json": "[]",
    "ai_cloud_sensitive_domains_json": "[]",
    "dev_ai_auto_commit_mode": "review_all",
    "ai_disclaimer_accepted": "false",
    "ai_sensitive_disclaimer_accepted": "false",
    "ai_context_domains_json": "",
    "ai_context_budget_chars": "14000",
    "ai_active_provider": "ollama",
    "ai_ollama_url": "http://127.0.0.1:11434",
    "ai_ollama_model": "",
    "ai_openai_base_url": "https://api.openai.com/v1",
    "ai_openai_model": "gpt-4o-mini",
    "ai_anthropic_model": "claude-sonnet-5-5",
    "ai_gemini_model": "gemini-2.0-flash",
    "ai_context_depth": "balanced",
    "ai_num_ctx": "auto",
    "ai_max_tokens": "4096",
    "ai_tools_enabled": "true",
    "ai_tool_rounds": "6",
    "ai_capability_tier": "auto",
    "ai_autonomy_level": "smart",
    "ai_autonomy_overrides_json": "{}",
    "ai_autonomy_migrated": "false",
    "ai_first_token_sec": "",
    "ai_idle_sec": "",
    "ai_total_sec": "",
    "cabinet_sync_enabled": "false",
    "cabinet_blob_sync_enabled": "false",
    "cabinet_theme": "classic_steel",
    "cabinet_layout": "drawers",
    "cabinet_depth": "basic",
    "cabinet_wizard_done": "false",
    "setup_banner_enabled": "true",     # Setup Hub: small "Finish setup" reminder on Home until the recommended items are done
    "setup_banner_dismissed": "false",
    "cabinet_double_enc_enabled": "false",
    "feature_joint_enabled": "false",
    "household_mode": "local",
    "feature_mail_enabled": "false",
    "feature_social_enabled": "true",
    "feature_hub_viewer_enabled": "false",
    "feature_lockdown_enabled": "false",
    "feature_notifications_enabled": "true",
    "feature_auto_repair_enabled": "true",   # small, safe problems fix themselves (backup first, logged in Settings > Repair)
    "auto_repair_log": "[]",
    "feature_dev_mode_enabled": "false",
    "dev_show_all_form_fields": "false",
    "dev_sync_allow_overwrite_manual": "false",
    "dev_mobile_mail_enabled": "false",
    "dev_credit_sync_helper_enabled": "false",
    "dev_everything_tab_enabled": "false",
    "dev_wrapped_force_enabled": "false",
    "wrapped_dismissed_year": "",
    "dev_dg_gps_enabled": "false",
    "exp_auto_loan_payment_enabled": "false",
    "exp_quick_links_enabled": "false",
    "exp_smart_detectors_enabled": "false",
    "feature_trends_enabled": "false",
    "feature_plugins_enabled": "false",
    "plugins_enabled_json": "[]",
    "trends_auto_checked": "false",
    "shortcuts_icloud_links_json": "{}",
    "import_reconcile_shortcuts": "true",
    "shortcut_inbox_auto_pull": "false",
    "trends_config": "",
    "exp_auto_categorize_on_sync": "false",
    "exp_dup_auto_mode": "off",
    "exp_auto_track_bills": "false",
    "exp_auto_alert_reminders": "false",
    "exp_cash_advance_mode": "review",
    "cash_advance_keywords": "",
    "budget_shift_late_income": "false",
    "budget_shift_late_income_day": "21",
    "budget_savings_rate_mode": "allocated",
    "budget_starting_year": "2026",
    "dev_plans_tab_enabled": "false",
    "dev_github_token": "",
    "auto_update_main_enabled": "false",
    "dev_auto_update_beta_enabled": "false",
    "dev_auto_update_alpha_enabled": "false",
    "auto_update_check_10m": "true",
    "joint_enabled_modules": "jobs,accounts,transactions,subscriptions,goals,shopping_lists,reminders,routines,vehicles,notes",
    "anger_mgmt_enabled": "false",
    "feature_cycle_tracker_enabled": "false",
    "feature_diet_tracker_enabled": "false",
    "diet_wizard_done": "false",
    "cycle_avg_length": "28",
    "cycle_avg_period_days": "5",
    "cycle_luteal_days": "14",
    "cycle_remind_period_days_before": "2",
    "cycle_remind_ovulation": "false",
    "cycle_privacy_discreet": "true",
    "hunter_tracker_enabled": "false",
    "hunter_current_status": "Definitely \"5 minutes away\"",
    "hunter_custom_note": "Last seen heading toward Taco Bell (allegedly)",
    "gulp_easter_egg_enabled": "false",
    "dih_sucked_count": "0",
    "disabled_sections": "daily_checkin,planner,routines,shopping,metrics,subscriptions,credit,investments,k401,goals,spark,paystubs,work_schedule,taxes,school,assignments,vehicles,schedule,passwords,medications,wellness,running,disc_golf,everything",
    "interacted_modules": "",
    "minimal_defaults_v1_done": "false",
    "is_demo_active": "false",
    "has_started_fresh": "false",
    "currency": "USD",
}

# Integration toggles (what shows on Calendar / Reminders / My Day / Notifications) come from
# static/integrations_catalog.json. Keys already listed above keep their explicit default.
from .integrations import default_settings as _integration_defaults  # noqa: E402

for _k, _v in _integration_defaults().items():
    DEFAULT_SETTINGS.setdefault(_k, _v)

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
    "Cash Advance",
    "Cash Advance Fees & Interest",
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


DISC_CATEGORY_LABELS = {
    "ultra_distance_driver": "Ultra-Distance Driver",
    "distance_driver": "Distance Driver",
    "control_driver": "Control / Hybrid Driver",
    "fairway_driver": "Fairway Driver",
    "utility_driver": "Utility Driver",
    "midrange": "Midrange",
    "approach": "Approach",
    "utility_approach": "Utility / OS Approach",
    "putt_approach": "Putt & Approach",
    "throwing_putter": "Throwing Putter",
    "putting_putter": "Putting Putter",
    "putter": "Putter",
    "roller": "Roller",
    "mini_marker": "Mini Marker (Spot)",
    "towel": "Towel",
    "retriever": "Disc Retriever",
    "grip_bag": "Grip / Chalk Bag",
    "rangefinder": "Rangefinder",
    "umbrella": "Umbrella",
    "stool": "Stool / Seat",
    "accessory": "Other Accessory",
}

DISC_GEAR_CATEGORIES = {
    "mini_marker", "towel", "retriever", "grip_bag",
    "rangefinder", "umbrella", "stool", "accessory",
}


def normalize_disc_category(raw: str | None) -> str:
    val = str(raw or "").strip().lower().replace("&", "and").replace(" ", "_").replace("-", "_")
    while "__" in val:
        val = val.replace("__", "_")
    if val in DISC_CATEGORY_LABELS:
        return val
    if val in ("ultra_distance", "max_distance", "max_distance_driver"):
        return "ultra_distance_driver"
    if val in ("distance", "driver"):
        return "distance_driver"
    if val in ("control", "hybrid_driver"):
        return "control_driver"
    if val in ("fairway",):
        return "fairway_driver"
    if val in ("utility",):
        return "utility_driver"
    if val in ("mid", "mid_range"):
        return "midrange"
    if val in ("putt_and_approach", "p_and_a", "pa"):
        return "putt_approach"
    if val in ("putt",):
        return "putter"
    if val in ("mini", "marker", "mini_disc", "spot_marker", "mini_marker_disc"):
        return "mini_marker"
    if val in ("chalk", "whale_sac", "birdie_bag", "chalk_bag", "grip"):
        return "grip_bag"
    if val in ("disc_retriever",):
        return "retriever"
    if val in ("gear", "other_accessory", "bag_accessory"):
        return "accessory"
    return ""


def auto_disc_category(speed: Any, glide: Any = None, turn: Any = None, fade: Any = None) -> str:
    """Derive standard disc golf type from flight numbers (Speed, Glide, Turn, Fade).
    Returns 'disc' when speed is not listed.
    """
    if speed in (None, ""):
        return "disc"
    try:
        sp = float(speed)
    except (TypeError, ValueError):
        return "disc"
    try:
        gl = float(glide if glide not in (None, "") else 4)
    except (TypeError, ValueError):
        gl = 4.0
    try:
        fd = float(fade if fade not in (None, "") else 1)
    except (TypeError, ValueError):
        fd = 1.0
    if sp >= 9.0:
        return "distance_driver"
    if sp >= 6.0:
        return "fairway_driver"
    if sp >= 4.0:
        return "approach" if (sp < 4.5 and gl <= 3.0) else "midrange"
    if sp >= 3.0:
        return "putt_approach" if (fd >= 2.0 or gl <= 2.0) else "putter"
    return "putter"


def account_group(acc_type: str) -> str:
    return ACCOUNT_TYPES.get(acc_type, {}).get("group", "cash")


def get_conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def ensure_disc_golf_courses_schema(conn: sqlite3.Connection) -> None:
    """Create or migrate disc_golf_courses so legacy/partial DBs never fail with missing columns."""
    conn.execute(
        """CREATE TABLE IF NOT EXISTS disc_golf_courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            layout TEXT DEFAULT 'Main 18',
            pin_config TEXT DEFAULT '',
            holes_count INTEGER NOT NULL DEFAULT 18,
            course_par INTEGER NOT NULL DEFAULT 54,
            hole_pars TEXT DEFAULT '',
            hole_distances TEXT DEFAULT '',
            hole_labels TEXT DEFAULT '',
            hole_notes_json TEXT DEFAULT '{}',
            hole_pins_json TEXT DEFAULT '{}',
            distance_unit TEXT DEFAULT 'ft',
            location TEXT DEFAULT '',
            notes TEXT DEFAULT '',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL DEFAULT ''
        )"""
    )
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(disc_golf_courses)").fetchall()}
    for col_name, col_def in (
        ("layout", "TEXT DEFAULT 'Main 18'"),
        ("pin_config", "TEXT DEFAULT ''"),
        ("holes_count", "INTEGER NOT NULL DEFAULT 18"),
        ("course_par", "INTEGER NOT NULL DEFAULT 54"),
        ("hole_pars", "TEXT DEFAULT ''"),
        ("hole_distances", "TEXT DEFAULT ''"),
        ("hole_labels", "TEXT DEFAULT ''"),
        ("hole_notes_json", "TEXT DEFAULT '{}'"),
        ("hole_pins_json", "TEXT DEFAULT '{}'"),
        ("distance_unit", "TEXT DEFAULT 'ft'"),
        ("location", "TEXT DEFAULT ''"),
        ("notes", "TEXT DEFAULT ''"),
        ("is_active", "INTEGER NOT NULL DEFAULT 1"),
        ("created_at", "TEXT NOT NULL DEFAULT ''"),
    ):
        if col_name not in cols:
            conn.execute(f"ALTER TABLE disc_golf_courses ADD COLUMN {col_name} {col_def}")


# Default reminder lists use fixed ids so a re-seed on one device can never double up
# against the same lists synced from another (sync merges rows by id).
DEFAULT_REMINDER_LISTS = (
    (1, "Personal", "👤", "#3b82f6", 1),
    (2, "Errands", "🛒", "#10b981", 2),
    (3, "Work", "💼", "#f59e0b", 3),
    (4, "School", "🎓", "#a78bfa", 4),
    (5, "Home", "🏠", "#14b8a6", 5),
)


def ensure_default_reminder_lists(conn: sqlite3.Connection) -> None:
    """Seed the default reminder lists (fixed ids 1-5) only when no lists exist at all."""
    if conn.execute("SELECT COUNT(*) FROM reminder_lists").fetchone()[0] == 0:
        conn.executemany(
            "INSERT OR IGNORE INTO reminder_lists (id, name, icon, color_hex, sort_order) VALUES (?, ?, ?, ?, ?)",
            DEFAULT_REMINDER_LISTS,
        )


def dedupe_reminder_lists(conn: sqlite3.Connection) -> int:
    """Merge reminder lists that share a name (case/space-insensitive).

    Keeps the lowest id, repoints reminders to it, deletes the extras. Idempotent, and a
    safety backup is written first whenever there is something to merge. Returns the number
    of duplicate lists removed."""
    rows = conn.execute("SELECT id, name FROM reminder_lists ORDER BY id ASC").fetchall()
    keep: dict[str, int] = {}
    dupes: list[tuple[int, int]] = []
    for r in rows:
        key = " ".join(str(r["name"] or "").lower().split())
        if key in keep:
            dupes.append((int(r["id"]), keep[key]))
        else:
            keep[key] = int(r["id"])
    if not dupes:
        return 0
    try:
        conn.commit()
        from .auto_backup import run_auto_backup
        run_auto_backup(reason="pre-dedupe-reminder-lists", force=True)
    except Exception:
        pass  # merging only repoints reminders and drops same-name list rows; never blocks startup
    for dup_id, keep_id in dupes:
        conn.execute("UPDATE reminders SET list_id = ? WHERE list_id = ?", (keep_id, dup_id))
        conn.execute("DELETE FROM reminder_lists WHERE id = ?", (dup_id,))
    conn.commit()
    return len(dupes)


def init_db(seed_demo_if_new: bool = True) -> None:
    global DB_PATH
    if _sim_read_marker():
        DB_PATH = SIM_DB_PATH
    is_new = (not DB_PATH.exists()) or (DB_PATH.stat().st_size == 0)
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
                loan_subsidy_type TEXT DEFAULT '',
                payment_start_date TEXT,
                is_deferred INTEGER NOT NULL DEFAULT 0,
                installments_total INTEGER,
                installments_paid INTEGER,
                next_due_date TEXT,
                target_amount REAL,
                mask TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                balance_locked INTEGER NOT NULL DEFAULT 0,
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
                import_log_id INTEGER,
                manual_override INTEGER NOT NULL DEFAULT 0,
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
                platform TEXT NOT NULL DEFAULT 'spark',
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

            CREATE TABLE IF NOT EXISTS school_grade_categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                weight_pct REAL NOT NULL DEFAULT 0,
                drop_lowest INTEGER NOT NULL DEFAULT 0,
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (course_id) REFERENCES school_courses(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS school_grades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER NOT NULL,
                category_id INTEGER,
                assignment_id INTEGER,
                title TEXT NOT NULL,
                score REAL,
                out_of REAL NOT NULL DEFAULT 100,
                date TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (course_id) REFERENCES school_courses(id) ON DELETE CASCADE,
                FOREIGN KEY (category_id) REFERENCES school_grade_categories(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS school_requirements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                credits_needed REAL NOT NULL DEFAULT 0,
                sort_order INTEGER NOT NULL DEFAULT 0,
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS school_req_courses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                requirement_id INTEGER NOT NULL,
                code TEXT DEFAULT '',
                name TEXT NOT NULL,
                credits REAL NOT NULL DEFAULT 3,
                prereq_codes TEXT DEFAULT '',
                planned_term TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'planned',
                course_id INTEGER,
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (requirement_id) REFERENCES school_requirements(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS school_study_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER,
                date TEXT NOT NULL,
                minutes INTEGER NOT NULL DEFAULT 0,
                kind TEXT NOT NULL DEFAULT 'study',
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (course_id) REFERENCES school_courses(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS school_lab_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                course_id INTEGER,
                title TEXT NOT NULL,
                date TEXT DEFAULT '',
                partners TEXT DEFAULT '',
                results TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (course_id) REFERENCES school_courses(id) ON DELETE SET NULL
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
                baseline_date TEXT,
                baseline_miles INTEGER,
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
                maintenance_id INTEGER,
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
                speed REAL,
                glide REAL,
                turn REAL,
                fade REAL,
                stability_num REAL,
                color_hex TEXT DEFAULT '#3b82f6',
                color_name TEXT DEFAULT '',
                category_override TEXT DEFAULT '',
                stability_override TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'in_bag',
                aces INTEGER NOT NULL DEFAULT 0,
                price REAL,
                notes TEXT DEFAULT '',
                photo_data TEXT DEFAULT '',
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
                exclude_from_stats INTEGER NOT NULL DEFAULT 0,
                round_format TEXT DEFAULT 'singles',
                is_scramble INTEGER NOT NULL DEFAULT 0,
                team_stats_json TEXT DEFAULT '{}',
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
                team_members_json TEXT DEFAULT '[]',
                is_team INTEGER NOT NULL DEFAULT 0,
                is_cali INTEGER NOT NULL DEFAULT 0,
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

            CREATE TABLE IF NOT EXISTS reminder_lists (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                icon TEXT NOT NULL DEFAULT '📋',
                color_hex TEXT NOT NULL DEFAULT '#3b82f6',
                sort_order INTEGER NOT NULL DEFAULT 0,
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                list_id INTEGER,
                title TEXT NOT NULL,
                notes TEXT DEFAULT '',
                due_date TEXT DEFAULT '',
                due_time TEXT DEFAULT '',
                priority INTEGER NOT NULL DEFAULT 0,
                is_flagged INTEGER NOT NULL DEFAULT 0,
                is_completed INTEGER NOT NULL DEFAULT 0,
                completed_at TEXT DEFAULT '',
                repeat_rule TEXT DEFAULT '',
                tags TEXT DEFAULT '',
                subtasks_json TEXT DEFAULT '[]',
                url TEXT DEFAULT '',
                location TEXT DEFAULT '',
                est_minutes INTEGER,
                snoozed_until TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (list_id) REFERENCES reminder_lists(id) ON DELETE SET NULL
            );
            CREATE INDEX IF NOT EXISTS idx_reminders_due ON reminders(due_date);
            CREATE INDEX IF NOT EXISTS idx_reminders_done ON reminders(is_completed);

            CREATE TABLE IF NOT EXISTS wellness_workouts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                workout_type TEXT NOT NULL DEFAULT 'strength',
                title TEXT NOT NULL,
                duration_mins INTEGER NOT NULL DEFAULT 45,
                intensity TEXT NOT NULL DEFAULT 'moderate',
                effort INTEGER,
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
                photo_data TEXT DEFAULT '',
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
                due_day INTEGER,
                due_date_confirmed INTEGER NOT NULL DEFAULT 0,
                early_paid_date TEXT,
                early_paid_for_due TEXT,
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
                actual_shift_start TEXT DEFAULT '',
                actual_shift_end TEXT DEFAULT '',
                actual_shift_hours REAL,
                blink_overridden INTEGER NOT NULL DEFAULT 0,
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
        sp_cols = [r["name"] for r in conn.execute("PRAGMA table_info(spark_entries)").fetchall()]
        if "platform" not in sp_cols:
            conn.execute("ALTER TABLE spark_entries ADD COLUMN platform TEXT NOT NULL DEFAULT 'spark'")
        tx_cols = [r["name"] for r in conn.execute("PRAGMA table_info(transactions)").fetchall()]
        if "import_log_id" not in tx_cols:
            conn.execute("ALTER TABLE transactions ADD COLUMN import_log_id INTEGER")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tx_import_log ON transactions(import_log_id)")
        p_cols = [r["name"] for r in conn.execute("PRAGMA table_info(paystubs)").fetchall()]
        if "job_id" not in p_cols:
            conn.execute("ALTER TABLE paystubs ADD COLUMN job_id INTEGER REFERENCES jobs(id) ON DELETE SET NULL")
        dg_cols = [r["name"] for r in conn.execute("PRAGMA table_info(disc_golf_rounds)").fetchall()]
        if "hole_pars" not in dg_cols:
            conn.execute("ALTER TABLE disc_golf_rounds ADD COLUMN hole_pars TEXT DEFAULT ''")
        if "shot_log_json" not in dg_cols:
            conn.execute("ALTER TABLE disc_golf_rounds ADD COLUMN shot_log_json TEXT DEFAULT '[]'")
        if "active_pins_json" not in dg_cols:
            conn.execute("ALTER TABLE disc_golf_rounds ADD COLUMN active_pins_json TEXT DEFAULT '{}'")
        if "exclude_from_stats" not in dg_cols:
            conn.execute("ALTER TABLE disc_golf_rounds ADD COLUMN exclude_from_stats INTEGER NOT NULL DEFAULT 0")
        if "round_format" not in dg_cols:
            conn.execute("ALTER TABLE disc_golf_rounds ADD COLUMN round_format TEXT DEFAULT 'singles'")
        if "is_scramble" not in dg_cols:
            conn.execute("ALTER TABLE disc_golf_rounds ADD COLUMN is_scramble INTEGER NOT NULL DEFAULT 0")
        if "team_stats_json" not in dg_cols:
            conn.execute("ALTER TABLE disc_golf_rounds ADD COLUMN team_stats_json TEXT DEFAULT '{}'")
        dgs_cols = [r["name"] for r in conn.execute("PRAGMA table_info(disc_golf_scores)").fetchall()]
        if "team_members_json" not in dgs_cols:
            conn.execute("ALTER TABLE disc_golf_scores ADD COLUMN team_members_json TEXT DEFAULT '[]'")
        if "is_team" not in dgs_cols:
            conn.execute("ALTER TABLE disc_golf_scores ADD COLUMN is_team INTEGER NOT NULL DEFAULT 0")
        if "is_cali" not in dgs_cols:
            conn.execute("ALTER TABLE disc_golf_scores ADD COLUMN is_cali INTEGER NOT NULL DEFAULT 0")
        # Idempotent backfill for existing UDisc scramble imports ("Player A + Player B")
        try:
            from .udisc import backfill_scramble_rounds
            backfill_scramble_rounds(conn)
        except Exception:
            pass
        disc_cols = [r["name"] for r in conn.execute("PRAGMA table_info(disc_golf_discs)").fetchall()]
        if "category_override" not in disc_cols:
            conn.execute("ALTER TABLE disc_golf_discs ADD COLUMN category_override TEXT DEFAULT ''")
        if "stability_override" not in disc_cols:
            conn.execute("ALTER TABLE disc_golf_discs ADD COLUMN stability_override TEXT DEFAULT ''")
        if "stability_num" not in disc_cols:
            conn.execute("ALTER TABLE disc_golf_discs ADD COLUMN stability_num REAL")
        if "photo_data" not in disc_cols:
            conn.execute("ALTER TABLE disc_golf_discs ADD COLUMN photo_data TEXT DEFAULT ''")
        # Schema v31: make speed/glide/turn/fade nullable so discs without listed flight numbers can be saved cleanly
        _dinfo = conn.execute("PRAGMA table_info(disc_golf_discs)").fetchall()
        _needs_nullable_flight = any(
            str(r["name"]) in ("speed", "glide", "turn", "fade") and int(r["notnull"] or 0) == 1
            for r in _dinfo
        )
        if _needs_nullable_flight:
            _col_names = [str(r["name"]) for r in _dinfo]
            _cols_csv = ", ".join(f'"{c}"' for c in _col_names)
            conn.execute(
                """CREATE TABLE disc_golf_discs_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    brand TEXT DEFAULT '',
                    plastic TEXT DEFAULT '',
                    category TEXT NOT NULL DEFAULT 'disc',
                    weight_g INTEGER,
                    speed REAL,
                    glide REAL,
                    turn REAL,
                    fade REAL,
                    stability_num REAL,
                    color_hex TEXT DEFAULT '#3b82f6',
                    color_name TEXT DEFAULT '',
                    category_override TEXT DEFAULT '',
                    stability_override TEXT DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'in_bag',
                    aces INTEGER NOT NULL DEFAULT 0,
                    price REAL,
                    notes TEXT DEFAULT '',
                    photo_data TEXT DEFAULT '',
                    is_demo INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL DEFAULT (datetime('now'))
                )"""
            )
            _new_cols = {str(r["name"]) for r in conn.execute("PRAGMA table_info(disc_golf_discs_new)").fetchall()}
            _shared = ", ".join(f'"{c}"' for c in _col_names if c in _new_cols)
            conn.execute(f"INSERT INTO disc_golf_discs_new ({_shared}) SELECT {_shared} FROM disc_golf_discs")
            conn.execute("DROP TABLE disc_golf_discs")
            conn.execute("ALTER TABLE disc_golf_discs_new RENAME TO disc_golf_discs")
        # Backfill existing discs from flight numbers unless a manual category_override is set or speed is unlisted
        for _drow in conn.execute(
            "SELECT id, category, category_override, speed, glide, turn, fade FROM disc_golf_discs"
        ).fetchall():
            if not normalize_disc_category(_drow["category_override"]) and _drow["speed"] not in (None, ""):
                _auto_cat = auto_disc_category(_drow["speed"], _drow["glide"], _drow["turn"], _drow["fade"])
                if (_drow["category"] or "") != _auto_cat:
                    conn.execute("UPDATE disc_golf_discs SET category = ? WHERE id = ?", (_auto_cat, int(_drow["id"])))
        # Vehicle history fix: "tracking started" baseline (estimate only) + which maintenance item a record serviced
        _vm_cols = [r["name"] for r in conn.execute("PRAGMA table_info(vehicle_maintenance)").fetchall()]
        if _vm_cols and "baseline_date" not in _vm_cols:
            conn.execute("ALTER TABLE vehicle_maintenance ADD COLUMN baseline_date TEXT")
        if _vm_cols and "baseline_miles" not in _vm_cols:
            conn.execute("ALTER TABLE vehicle_maintenance ADD COLUMN baseline_miles INTEGER")
        _vr_cols = [r["name"] for r in conn.execute("PRAGMA table_info(vehicle_records)").fetchall()]
        if _vr_cols and "maintenance_id" not in _vr_cols:
            conn.execute("ALTER TABLE vehicle_records ADD COLUMN maintenance_id INTEGER")
        shoe_cols = [r["name"] for r in conn.execute("PRAGMA table_info(running_shoes)").fetchall()]
        if "photo_data" not in shoe_cols:
            conn.execute("ALTER TABLE running_shoes ADD COLUMN photo_data TEXT DEFAULT ''")
        try:
            wp_cols = [r["name"] for r in conn.execute("PRAGMA table_info(workout_plans)").fetchall()]
            if wp_cols and "source_pdf_base64" not in wp_cols:
                conn.execute("ALTER TABLE workout_plans ADD COLUMN source_pdf_base64 TEXT DEFAULT ''")
        except Exception:
            pass
        ci_cols = [r["name"] for r in conn.execute("PRAGMA table_info(daily_checkins)").fetchall()]
        if "actual_shift_start" not in ci_cols:
            conn.execute("ALTER TABLE daily_checkins ADD COLUMN actual_shift_start TEXT DEFAULT ''")
        if "actual_shift_end" not in ci_cols:
            conn.execute("ALTER TABLE daily_checkins ADD COLUMN actual_shift_end TEXT DEFAULT ''")
        if "actual_shift_hours" not in ci_cols:
            conn.execute("ALTER TABLE daily_checkins ADD COLUMN actual_shift_hours REAL")
        if "blink_overridden" not in ci_cols:
            conn.execute("ALTER TABLE daily_checkins ADD COLUMN blink_overridden INTEGER NOT NULL DEFAULT 0")

        # v2.0.C-beta: Work Time Off overrides (Schema v17)
        conn.execute(
            """CREATE TABLE IF NOT EXISTS work_time_off (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER,
                job_name TEXT DEFAULT '',
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                time_off_type TEXT NOT NULL DEFAULT 'PTO',
                status TEXT NOT NULL DEFAULT 'pending',
                paid_hours REAL NOT NULL DEFAULT 0,
                hourly_rate REAL NOT NULL DEFAULT 0,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE SET NULL
            )"""
        )

        # v2.0.C-beta: Optional custom icon column across core tables
        for _ic_tbl in (
            "accounts",
            "transactions",
            "reminders",
            "school_courses",
            "school_semesters",
            "assignments",
            "vehicles",
            "goals",
            "subscriptions",
        ):
            _ic_cols = [r["name"] for r in conn.execute(f"PRAGMA table_info({_ic_tbl})").fetchall()]
            if _ic_cols and "icon" not in _ic_cols:
                conn.execute(f"ALTER TABLE {_ic_tbl} ADD COLUMN icon TEXT DEFAULT ''")

        # Structured class schedule columns on school_courses for Calendar/Planner integration
        _sc_cols = [r["name"] for r in conn.execute("PRAGMA table_info(school_courses)").fetchall()]
        if _sc_cols:
            for _col_name, _col_def in (
                ("meeting_days", "TEXT DEFAULT ''"),
                ("start_time", "TEXT DEFAULT ''"),
                ("end_time", "TEXT DEFAULT ''"),
                ("room", "TEXT DEFAULT ''"),
                ("instructor", "TEXT DEFAULT ''"),
                ("is_online", "INTEGER NOT NULL DEFAULT 0"),
            ):
                if _col_name not in _sc_cols:
                    conn.execute(f"ALTER TABLE school_courses ADD COLUMN {_col_name} {_col_def}")

        # Workout effort rating (1-10) for the Apple-Fitness-style slider (additive)
        _wk_cols = [r["name"] for r in conn.execute("PRAGMA table_info(wellness_workouts)").fetchall()]
        if _wk_cols and "effort" not in _wk_cols:
            conn.execute("ALTER TABLE wellness_workouts ADD COLUMN effort INTEGER")

        # Resting heart rate + active calories per day (additive). The mobile PWA and the iPhone Shortcut already carry
        # these; without the columns desktop dropped them whenever a synced snapshot was applied.
        _wd_cols = [r["name"] for r in conn.execute("PRAGMA table_info(wellness_daily)").fetchall()]
        if _wd_cols:
            if "resting_hr" not in _wd_cols:
                conn.execute("ALTER TABLE wellness_daily ADD COLUMN resting_hr INTEGER")
            if "active_calories" not in _wd_cols:
                conn.execute("ALTER TABLE wellness_daily ADD COLUMN active_calories INTEGER")

        # v2.1.A-beta: Planner module tables (Schema v18)
        conn.execute(
            """CREATE TABLE IF NOT EXISTS planner_blocks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                block_date TEXT NOT NULL,
                title TEXT NOT NULL,
                block_type TEXT NOT NULL DEFAULT 'timeblock',
                start_time TEXT DEFAULT '',
                end_time TEXT DEFAULT '',
                duration_min INTEGER NOT NULL DEFAULT 60,
                category TEXT DEFAULT 'focus',
                color_hex TEXT DEFAULT '#00c805',
                priority TEXT NOT NULL DEFAULT 'normal',
                is_done INTEGER NOT NULL DEFAULT 0,
                linked_type TEXT DEFAULT '',
                linked_id INTEGER,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS planner_daily (
                note_date TEXT PRIMARY KEY,
                theme_word TEXT DEFAULT '',
                top1 TEXT DEFAULT '',
                top1_done INTEGER NOT NULL DEFAULT 0,
                top2 TEXT DEFAULT '',
                top2_done INTEGER NOT NULL DEFAULT 0,
                top3 TEXT DEFAULT '',
                top3_done INTEGER NOT NULL DEFAULT 0,
                brain_dump TEXT DEFAULT '',
                energy_level INTEGER,
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )

        # v2.1.B-beta: Apple Health-style Medications Tracker (Schema v19)
        conn.execute(
            """CREATE TABLE IF NOT EXISTS medications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                med_type TEXT NOT NULL DEFAULT 'prescription',
                form TEXT NOT NULL DEFAULT 'tablet',
                dosage_amount REAL,
                dosage_unit TEXT DEFAULT 'mg',
                schedule_type TEXT NOT NULL DEFAULT 'daily',
                times_json TEXT DEFAULT '["08:00"]',
                days_json TEXT DEFAULT '[0,1,2,3,4,5,6]',
                interval_hours INTEGER,
                start_date TEXT DEFAULT '',
                end_date TEXT DEFAULT '',
                color_hex TEXT DEFAULT '#0a84ff',
                icon TEXT DEFAULT '💊',
                prescriber TEXT DEFAULT '',
                pharmacy TEXT DEFAULT '',
                rx_number TEXT DEFAULT '',
                refill_qty REAL,
                pills_remaining REAL,
                refill_remind_at REAL DEFAULT 7,
                take_with_food INTEGER NOT NULL DEFAULT 0,
                purpose TEXT DEFAULT '',
                side_effects TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                is_active INTEGER NOT NULL DEFAULT 1,
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS medication_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                med_id INTEGER NOT NULL,
                log_date TEXT NOT NULL,
                log_time TEXT DEFAULT '',
                scheduled_slot TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'taken',
                dose_taken TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (med_id) REFERENCES medications(id) ON DELETE CASCADE
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS medication_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                med_id INTEGER,
                plan_type TEXT NOT NULL DEFAULT 'taper',
                start_date TEXT NOT NULL,
                steps_json TEXT NOT NULL DEFAULT '[]',
                repeat_loop INTEGER NOT NULL DEFAULT 0,
                hold_final_step INTEGER NOT NULL DEFAULT 0,
                override_med_dose INTEGER NOT NULL DEFAULT 1,
                notes TEXT DEFAULT '',
                color_hex TEXT DEFAULT '#30d158',
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS medication_dose_changes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                med_id INTEGER NOT NULL,
                change_date TEXT NOT NULL,
                old_dose TEXT DEFAULT '',
                new_dose TEXT NOT NULL,
                reason TEXT NOT NULL DEFAULT 'titration',
                prescriber TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'completed',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (med_id) REFERENCES medications(id) ON DELETE CASCADE
            )"""
        )
        # Safe additive Schema v29 migrations for advanced medication titration & dose tracking
        for _tbl, _col, _defn in (
            ("medications", "spacing_note", "TEXT DEFAULT ''"),
            ("medication_plans", "hold_final_step", "INTEGER NOT NULL DEFAULT 0"),
            ("medication_plans", "override_med_dose", "INTEGER NOT NULL DEFAULT 1"),
            ("medication_logs", "side_effect_note", "TEXT DEFAULT ''"),
            ("medication_logs", "rating", "INTEGER"),
        ):
            _ec = {r[1] for r in conn.execute(f"PRAGMA table_info({_tbl})").fetchall()}
            if _col not in _ec:
                conn.execute(f"ALTER TABLE {_tbl} ADD COLUMN {_col} {_defn}")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS cycle_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL UNIQUE,
                period_flow TEXT NOT NULL DEFAULT 'none',
                is_period_day INTEGER NOT NULL DEFAULT 0,
                symptoms_json TEXT NOT NULL DEFAULT '[]',
                mood TEXT DEFAULT '',
                energy_level INTEGER,
                pain_level INTEGER DEFAULT 0,
                sleep_hours REAL,
                bbt REAL,
                cervical_mucus TEXT DEFAULT 'none',
                lh_test TEXT DEFAULT 'none',
                pregnancy_test TEXT DEFAULT 'none',
                intimacy_logged INTEGER NOT NULL DEFAULT 0,
                intimacy_count INTEGER NOT NULL DEFAULT 0,
                intimacy_protection TEXT DEFAULT 'none',
                intimacy_notes TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS cycle_contraception (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                method TEXT NOT NULL DEFAULT 'iud_hormonal',
                brand TEXT DEFAULT '',
                start_date TEXT NOT NULL,
                expiration_date TEXT DEFAULT '',
                string_check_interval_days INTEGER NOT NULL DEFAULT 0,
                last_string_check_date TEXT DEFAULT '',
                linked_med_id INTEGER,
                reminder_days_before INTEGER NOT NULL DEFAULT 30,
                notes TEXT DEFAULT '',
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (linked_med_id) REFERENCES medications(id) ON DELETE SET NULL
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS anger_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                time TEXT DEFAULT '',
                intensity_before INTEGER NOT NULL DEFAULT 5,
                intensity_after INTEGER,
                duration_mins INTEGER DEFAULT 10,
                trigger_category TEXT DEFAULT 'other',
                situation TEXT DEFAULT '',
                physical_cues TEXT DEFAULT '',
                coping_strategy TEXT DEFAULT '',
                linked_context TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                is_demo INTEGER DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS supplements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                brand TEXT DEFAULT '',
                category TEXT DEFAULT 'Running & Endurance',
                form TEXT DEFAULT 'Capsule',
                dosage TEXT DEFAULT '',
                unit TEXT DEFAULT '',
                timing_slot TEXT DEFAULT 'morning',
                frequency TEXT DEFAULT 'daily',
                days_of_week TEXT DEFAULT '',
                purpose TEXT DEFAULT '',
                protocol_notes TEXT DEFAULT '',
                servings_remaining REAL,
                servings_total REAL,
                cost_per_container REAL,
                is_active INTEGER DEFAULT 1,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS supplement_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                supplement_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                time TEXT DEFAULT '',
                timing_slot TEXT DEFAULT '',
                dose_taken TEXT DEFAULT '',
                context TEXT DEFAULT '',
                side_effects TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS hunter_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                time TEXT DEFAULT '',
                activity TEXT NOT NULL,
                category TEXT DEFAULT 'late',
                location TEXT DEFAULT '',
                excuse TEXT DEFAULT '',
                promised_mins INTEGER DEFAULT 5,
                actual_delay_mins INTEGER DEFAULT 0,
                actually_showed INTEGER DEFAULT 0,
                lore_rating INTEGER DEFAULT 5,
                chaos_level INTEGER DEFAULT 5,
                is_anger INTEGER DEFAULT 0,
                anger_reason TEXT DEFAULT '',
                anger_intensity INTEGER DEFAULT 0,
                mood_rating INTEGER DEFAULT 5,
                energy_level INTEGER DEFAULT 5,
                trigger_source TEXT DEFAULT '',
                with_who TEXT DEFAULT '',
                resolved INTEGER DEFAULT 0,
                crashout_topic TEXT DEFAULT '',
                duration_mins INTEGER DEFAULT 0,
                quote_said TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        h_cols = {r["name"] for r in conn.execute("PRAGMA table_info(hunter_logs)").fetchall()}
        if "category" not in h_cols:
            conn.execute("ALTER TABLE hunter_logs ADD COLUMN category TEXT DEFAULT 'late'")
        if "chaos_level" not in h_cols:
            conn.execute("ALTER TABLE hunter_logs ADD COLUMN chaos_level INTEGER DEFAULT 5")
        for col_name, col_def in (
            ("is_anger", "INTEGER DEFAULT 0"),
            ("anger_reason", "TEXT DEFAULT ''"),
            ("anger_intensity", "INTEGER DEFAULT 0"),
            ("mood_rating", "INTEGER DEFAULT 5"),
            ("energy_level", "INTEGER DEFAULT 5"),
            ("trigger_source", "TEXT DEFAULT ''"),
            ("with_who", "TEXT DEFAULT ''"),
            ("resolved", "INTEGER DEFAULT 0"),
            ("crashout_topic", "TEXT DEFAULT ''"),
            ("duration_mins", "INTEGER DEFAULT 0"),
            ("quote_said", "TEXT DEFAULT ''"),
        ):
            if col_name not in h_cols:
                conn.execute(f"ALTER TABLE hunter_logs ADD COLUMN {col_name} {col_def}")

        conn.execute(
            """CREATE TABLE IF NOT EXISTS four01k_contributions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                account_id INTEGER,
                employee_pretax REAL DEFAULT 0,
                employee_roth REAL DEFAULT 0,
                employer_match REAL DEFAULT 0,
                employer_profit_share REAL DEFAULT 0,
                fees REAL DEFAULT 0,
                pay_period_salary REAL DEFAULT 0,
                notes TEXT DEFAULT '',
                is_demo INTEGER DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )

        conn.execute(
            """CREATE TABLE IF NOT EXISTS four01k_holdings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                name TEXT DEFAULT '',
                asset_class TEXT DEFAULT 'US Equity',
                shares REAL DEFAULT 0,
                price REAL DEFAULT 0,
                balance REAL DEFAULT 0,
                expense_ratio REAL DEFAULT 0.05,
                target_pct REAL DEFAULT 0,
                notes TEXT DEFAULT '',
                is_demo INTEGER DEFAULT 0,
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )

        conn.execute(
            """CREATE TABLE IF NOT EXISTS email_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                label TEXT NOT NULL,
                email_address TEXT NOT NULL,
                display_name TEXT DEFAULT '',
                provider TEXT NOT NULL DEFAULT 'gmail',
                imap_host TEXT NOT NULL,
                imap_port INTEGER NOT NULL DEFAULT 993,
                imap_tls TEXT NOT NULL DEFAULT 'ssl',
                smtp_host TEXT NOT NULL,
                smtp_port INTEGER NOT NULL DEFAULT 465,
                smtp_tls TEXT NOT NULL DEFAULT 'ssl',
                username TEXT NOT NULL,
                signature TEXT DEFAULT '',
                color_hex TEXT DEFAULT '#3b82f6',
                is_default INTEGER NOT NULL DEFAULT 0,
                is_enabled INTEGER NOT NULL DEFAULT 1,
                cred_enc_mode TEXT DEFAULT 'none',
                cred_salt TEXT DEFAULT '',
                cred_iters INTEGER DEFAULT 310000,
                cred_iv TEXT DEFAULT '',
                cred_ciphertext TEXT DEFAULT '',
                sort_order INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )

        # Routines (chores, workouts, morning/evening habits, study & custom routines)
        conn.execute(
            """CREATE TABLE IF NOT EXISTS routines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'daily',
                icon TEXT DEFAULT '🔁',
                color_hex TEXT DEFAULT '#10b981',
                description TEXT DEFAULT '',
                frequency TEXT NOT NULL DEFAULT 'daily',
                days_json TEXT DEFAULT '[0,1,2,3,4,5,6]',
                time_of_day TEXT DEFAULT 'anytime',
                scheduled_time TEXT DEFAULT '',
                target_minutes INTEGER DEFAULT 0,
                notify_enabled INTEGER DEFAULT 0,
                is_active INTEGER NOT NULL DEFAULT 1,
                sort_order INTEGER NOT NULL DEFAULT 0,
                notes TEXT DEFAULT '',
                is_demo INTEGER DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS routine_steps (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                routine_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                detail TEXT DEFAULT '',
                duration_mins INTEGER DEFAULT 0,
                sets_reps TEXT DEFAULT '',
                target_qty TEXT DEFAULT '',
                sort_order INTEGER NOT NULL DEFAULT 0,
                is_required INTEGER NOT NULL DEFAULT 1,
                FOREIGN KEY (routine_id) REFERENCES routines(id) ON DELETE CASCADE
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS routine_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                routine_id INTEGER NOT NULL,
                log_date TEXT NOT NULL,
                completed_steps_json TEXT DEFAULT '[]',
                total_steps INTEGER DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'in_progress',
                duration_mins INTEGER DEFAULT 0,
                effort_rating INTEGER DEFAULT 0,
                notes TEXT DEFAULT '',
                completed_at TEXT DEFAULT '',
                UNIQUE(routine_id, log_date),
                FOREIGN KEY (routine_id) REFERENCES routines(id) ON DELETE CASCADE
            )"""
        )

        # Shopping Lists (groceries, household, hardware, store runs — synced seamlessly to mobile PWA)
        conn.execute(
            """CREATE TABLE IF NOT EXISTS shopping_lists (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                icon TEXT DEFAULT '🛒',
                store TEXT DEFAULT '',
                color_hex TEXT DEFAULT '#00c805',
                budget_est REAL DEFAULT 0,
                notes TEXT DEFAULT '',
                is_active INTEGER NOT NULL DEFAULT 1,
                sort_order INTEGER NOT NULL DEFAULT 0,
                is_demo INTEGER DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS shopping_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                list_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                quantity REAL DEFAULT 1,
                unit TEXT DEFAULT '',
                aisle TEXT DEFAULT 'Other',
                store TEXT DEFAULT '',
                est_price REAL DEFAULT 0,
                priority TEXT DEFAULT 'normal',
                is_checked INTEGER NOT NULL DEFAULT 0,
                checked_at TEXT DEFAULT '',
                reminder_id INTEGER,
                notes TEXT DEFAULT '',
                sort_order INTEGER NOT NULL DEFAULT 0,
                is_demo INTEGER DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (list_id) REFERENCES shopping_lists(id) ON DELETE CASCADE
            )"""
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_shopping_items_list ON shopping_items(list_id)")
        # Schema 37: trip estimates + price history. Additive only; nothing here touches accounts or transactions.
        shop_cols = {r[1] for r in conn.execute("PRAGMA table_info(shopping_items)").fetchall()}
        for col, ddl in (
            ("taxable", "INTEGER DEFAULT 1"),
            ("upc", "TEXT DEFAULT ''"),
            ("product_url", "TEXT DEFAULT ''"),
            ("price_source", "TEXT DEFAULT ''"),
            ("price_updated_at", "TEXT DEFAULT ''"),
        ):
            if col not in shop_cols:
                conn.execute(f"ALTER TABLE shopping_items ADD COLUMN {col} {ddl}")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS shopping_prices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_key TEXT NOT NULL,
                name TEXT NOT NULL DEFAULT '',
                store TEXT NOT NULL DEFAULT '',
                unit_price REAL NOT NULL DEFAULT 0,
                unit TEXT DEFAULT '',
                upc TEXT DEFAULT '',
                observed_date TEXT NOT NULL DEFAULT (date('now')),
                source TEXT NOT NULL DEFAULT 'manual',
                trip_id INTEGER,
                is_demo INTEGER DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_shopping_prices_key ON shopping_prices(item_key, observed_date)")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS shopping_trips (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                list_id INTEGER,
                list_name TEXT DEFAULT '',
                store TEXT DEFAULT '',
                date TEXT NOT NULL DEFAULT (date('now')),
                est_subtotal REAL DEFAULT 0,
                est_tax REAL DEFAULT 0,
                est_total REAL DEFAULT 0,
                actual_total REAL,
                item_count INTEGER DEFAULT 0,
                notes TEXT DEFAULT '',
                is_demo INTEGER DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )

        # Protected / Locked Records (Schema v22 — prevents unintended edits, deletes & import overwrites)
        conn.execute(
            """CREATE TABLE IF NOT EXISTS record_locks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                table_name TEXT NOT NULL,
                record_id INTEGER,
                scope TEXT NOT NULL DEFAULT 'record',
                lock_date TEXT DEFAULT '',
                reason TEXT DEFAULT '',
                source TEXT DEFAULT 'manual',
                locked_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(table_name, record_id)
            )"""
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_record_locks_tbl_date ON record_locks(table_name, lock_date)")

        # Schema v23: Saved People (Teammates/Partners presets for Disc Golf & Running) + Disc Golf Course Presets
        conn.execute(
            """CREATE TABLE IF NOT EXISTS saved_people (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                nickname TEXT DEFAULT '',
                sports_json TEXT NOT NULL DEFAULT '["disc_golf","running"]',
                is_me INTEGER NOT NULL DEFAULT 0,
                color_hex TEXT DEFAULT '#3b82f6',
                default_notes TEXT DEFAULT '',
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        ensure_disc_golf_courses_schema(conn)
        run_cols = [r["name"] for r in conn.execute("PRAGMA table_info(runs)").fetchall()]
        if "teammates_json" not in run_cols:
            conn.execute("ALTER TABLE runs ADD COLUMN teammates_json TEXT DEFAULT '[]'")

        # Household / Joint Accounts & Shared Spaces (Schema v24)
        conn.execute(
            """CREATE TABLE IF NOT EXISTS household_members (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'Partner',
                emoji TEXT DEFAULT '👤',
                color TEXT DEFAULT '#3b82f6',
                default_split_pct REAL NOT NULL DEFAULT 50.0,
                is_primary INTEGER NOT NULL DEFAULT 0,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS joint_scopes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                table_name TEXT NOT NULL,
                record_id INTEGER NOT NULL,
                scope TEXT NOT NULL DEFAULT 'joint',
                member_id INTEGER,
                split_pct REAL NOT NULL DEFAULT 50.0,
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(table_name, record_id)
            )"""
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_joint_scopes_scope ON joint_scopes(scope, table_name)")

        # Optional Local Email Storage Cache (Schema v25 — STRICTLY OFF by default!)
        conn.execute(
            """CREATE TABLE IF NOT EXISTS mail_cache (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id INTEGER NOT NULL,
                folder TEXT NOT NULL DEFAULT 'INBOX',
                uid TEXT NOT NULL,
                message_id TEXT DEFAULT '',
                subject TEXT DEFAULT '',
                from_addr TEXT DEFAULT '',
                to_addr TEXT DEFAULT '',
                date_iso TEXT DEFAULT '',
                snippet TEXT DEFAULT '',
                body_text TEXT DEFAULT '',
                body_html TEXT DEFAULT '',
                is_seen INTEGER NOT NULL DEFAULT 0,
                is_flagged INTEGER NOT NULL DEFAULT 0,
                has_attachments INTEGER NOT NULL DEFAULT 0,
                cached_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(account_id, folder, uid)
            )"""
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_mail_cache_acc_folder ON mail_cache(account_id, folder, date_iso DESC)")
        # Performance indexes for high-volume join/lookup columns
        for _ix_sql in (
            "CREATE INDEX IF NOT EXISTS idx_balance_snaps_acc_date ON balance_snapshots(account_id, date)",
            "CREATE INDEX IF NOT EXISTS idx_holding_price_sym_date ON holding_price_history(symbol, date)",
            "CREATE INDEX IF NOT EXISTS idx_dg_scores_round ON disc_golf_scores(round_id)",
            "CREATE INDEX IF NOT EXISTS idx_sub_charges_sub_date ON subscription_charges(subscription_id, date)",
            "CREATE INDEX IF NOT EXISTS idx_med_logs_med_date ON medication_logs(med_id, date)",
            "CREATE INDEX IF NOT EXISTS idx_ai_messages_conv ON ai_messages(conversation_id)",
        ):
            try:
                conn.execute(_ix_sql)
            except Exception:
                pass

        # Local-only Teller.io bank sync tables (EXCLUDED from BACKUP_TABLES & E2EE sync!)
        conn.execute(
            """CREATE TABLE IF NOT EXISTS teller_enrollments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                institution_name TEXT NOT NULL DEFAULT 'Connected Bank',
                access_token TEXT NOT NULL,
                enrollment_id TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'active',
                last_error TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS teller_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                enrollment_id INTEGER NOT NULL,
                teller_account_id TEXT NOT NULL UNIQUE,
                local_account_id INTEGER,
                name TEXT NOT NULL,
                type TEXT DEFAULT '',
                subtype TEXT DEFAULT '',
                last_four TEXT DEFAULT '',
                sync_enabled INTEGER NOT NULL DEFAULT 1,
                last_synced_at TEXT DEFAULT '',
                FOREIGN KEY (enrollment_id) REFERENCES teller_enrollments(id) ON DELETE CASCADE,
                FOREIGN KEY (local_account_id) REFERENCES accounts(id) ON DELETE SET NULL
            )"""
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_teller_accounts_enr ON teller_accounts(enrollment_id)")
        # Plaid Free-Tier Bank Sync tables (replaces deprecated Teller.io; local-only, never synced)
        conn.execute(
            """CREATE TABLE IF NOT EXISTS plaid_enrollments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                institution_name TEXT NOT NULL DEFAULT 'Connected Bank',
                access_token TEXT NOT NULL,
                item_id TEXT DEFAULT '',
                sync_cursor TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'active',
                last_error TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS plaid_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                enrollment_id INTEGER NOT NULL,
                plaid_account_id TEXT NOT NULL UNIQUE,
                local_account_id INTEGER,
                name TEXT NOT NULL,
                type TEXT DEFAULT '',
                subtype TEXT DEFAULT '',
                last_four TEXT DEFAULT '',
                sync_enabled INTEGER NOT NULL DEFAULT 1,
                last_synced_at TEXT DEFAULT '',
                FOREIGN KEY (enrollment_id) REFERENCES plaid_enrollments(id) ON DELETE CASCADE,
                FOREIGN KEY (local_account_id) REFERENCES accounts(id) ON DELETE SET NULL
            )"""
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_plaid_accounts_enr ON plaid_accounts(enrollment_id)")
        pe_cols = {r["name"] for r in conn.execute("PRAGMA table_info(plaid_enrollments)").fetchall()}
        if "app_slot" not in pe_cols:
            conn.execute("ALTER TABLE plaid_enrollments ADD COLUMN app_slot TEXT NOT NULL DEFAULT 'primary'")
        # Item product knowledge (from /accounts/get `item`) so sync only calls endpoints the Item has consent for.
        for _col, _ddl in (
            ("institution_id", "TEXT DEFAULT ''"),
            ("products_json", "TEXT DEFAULT ''"),
            ("consented_products_json", "TEXT DEFAULT ''"),
            ("available_products_json", "TEXT DEFAULT ''"),
            ("tx_supported", "INTEGER"),  # NULL = unknown, 0 = Plaid said no transactions consent
            ("linked_at", "TEXT DEFAULT ''"),  # UTC YYYY-MM-DDTHH:MM:SSZ of the fresh Link; '' = unknown (orders re-links across devices)
        ):
            if _col not in pe_cols:
                conn.execute(f"ALTER TABLE plaid_enrollments ADD COLUMN {_col} {_ddl}")
        pa_cols = {r["name"] for r in conn.execute("PRAGMA table_info(plaid_accounts)").fetchall()}
        if "persistent_account_id" not in pa_cols:
            conn.execute("ALTER TABLE plaid_accounts ADD COLUMN persistent_account_id TEXT DEFAULT ''")

        # Idempotent Schema v26 additions on transactions (syncs cleanly via E2EE)
        tx_cols = {r["name"] for r in conn.execute("PRAGMA table_info(transactions)").fetchall()}
        if "external_id" not in tx_cols:
            conn.execute("ALTER TABLE transactions ADD COLUMN external_id TEXT")
        if "is_transfer" not in tx_cols:
            conn.execute("ALTER TABLE transactions ADD COLUMN is_transfer INTEGER NOT NULL DEFAULT 0")
        if "linked_transaction_id" not in tx_cols:
            conn.execute("ALTER TABLE transactions ADD COLUMN linked_transaction_id INTEGER")
        if "manual_override" not in tx_cols:
            conn.execute("ALTER TABLE transactions ADD COLUMN manual_override INTEGER NOT NULL DEFAULT 0")
        acc_cols = {r["name"] for r in conn.execute("PRAGMA table_info(accounts)").fetchall()}
        if "balance_locked" not in acc_cols:
            conn.execute("ALTER TABLE accounts ADD COLUMN balance_locked INTEGER NOT NULL DEFAULT 0")
        if "pay_url" not in acc_cols:
            conn.execute("ALTER TABLE accounts ADD COLUMN pay_url TEXT DEFAULT ''")
        if "pay_label" not in acc_cols:
            conn.execute("ALTER TABLE accounts ADD COLUMN pay_label TEXT DEFAULT ''")
        if "loan_subsidy_type" not in acc_cols:
            conn.execute("ALTER TABLE accounts ADD COLUMN loan_subsidy_type TEXT DEFAULT ''")
        if "payment_start_date" not in acc_cols:
            conn.execute("ALTER TABLE accounts ADD COLUMN payment_start_date TEXT")
        if "is_deferred" not in acc_cols:
            conn.execute("ALTER TABLE accounts ADD COLUMN is_deferred INTEGER NOT NULL DEFAULT 0")
        if "payment_match_code" not in acc_cols:
            conn.execute("ALTER TABLE accounts ADD COLUMN payment_match_code TEXT DEFAULT ''")
        sub_cols = {r["name"] for r in conn.execute("PRAGMA table_info(subscriptions)").fetchall()}
        if "pay_url" not in sub_cols:
            conn.execute("ALTER TABLE subscriptions ADD COLUMN pay_url TEXT DEFAULT ''")
        if "pay_label" not in sub_cols:
            conn.execute("ALTER TABLE subscriptions ADD COLUMN pay_label TEXT DEFAULT ''")
        if "due_day" not in sub_cols:
            conn.execute("ALTER TABLE subscriptions ADD COLUMN due_day INTEGER")
        if "due_date_confirmed" not in sub_cols:
            conn.execute("ALTER TABLE subscriptions ADD COLUMN due_date_confirmed INTEGER NOT NULL DEFAULT 0")
        if "early_paid_date" not in sub_cols:
            conn.execute("ALTER TABLE subscriptions ADD COLUMN early_paid_date TEXT")
        if "early_paid_for_due" not in sub_cols:
            conn.execute("ALTER TABLE subscriptions ADD COLUMN early_paid_for_due TEXT")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS dev_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                repo TEXT NOT NULL DEFAULT 'app',
                phase TEXT DEFAULT 'Phase 1',
                status TEXT NOT NULL DEFAULT 'planned',
                priority TEXT NOT NULL DEFAULT 'medium',
                description TEXT DEFAULT '',
                github_issue_num INTEGER,
                github_url TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS transaction_merge_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kept_id INTEGER NOT NULL,
                removed_id INTEGER NOT NULL,
                removed_json TEXT NOT NULL DEFAULT '{}',
                kept_before_json TEXT NOT NULL DEFAULT '{}',
                merged_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS detector_dismissals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL,
                fingerprint TEXT NOT NULL,
                note TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                UNIQUE(kind, fingerprint)
            )"""
        )
        # Reminders: optional per-reminder alert ('' = normal behaviour, none|at|15m|1h|1d). Additive; old rows keep ''.
        rem_cols = {r["name"] for r in conn.execute("PRAGMA table_info(reminders)").fetchall()}
        if "alert_offset" not in rem_cols:
            conn.execute("ALTER TABLE reminders ADD COLUMN alert_offset TEXT NOT NULL DEFAULT ''")
        # Smart Detector automations: audit trail for automatic merges (additive; old rows keep the defaults)
        mlog_cols = {r["name"] for r in conn.execute("PRAGMA table_info(transaction_merge_log)").fetchall()}
        if "auto" not in mlog_cols:
            conn.execute("ALTER TABLE transaction_merge_log ADD COLUMN auto INTEGER NOT NULL DEFAULT 0")
        if "run_id" not in mlog_cols:
            conn.execute("ALTER TABLE transaction_merge_log ADD COLUMN run_id TEXT NOT NULL DEFAULT ''")
        if "reason" not in mlog_cols:
            conn.execute("ALTER TABLE transaction_merge_log ADD COLUMN reason TEXT NOT NULL DEFAULT ''")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS detector_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL UNIQUE,
                kind TEXT NOT NULL DEFAULT 'duplicates',
                trigger TEXT NOT NULL DEFAULT '',
                summary_json TEXT NOT NULL DEFAULT '{}',
                started_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS financial_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                plan_type TEXT NOT NULL DEFAULT 'savings',
                depth_mode TEXT NOT NULL DEFAULT 'basic',
                status TEXT NOT NULL DEFAULT 'active',
                horizon_months INTEGER NOT NULL DEFAULT 36,
                start_date TEXT DEFAULT '',
                target_date TEXT DEFAULT '',
                target_amount REAL NOT NULL DEFAULT 0,
                starting_amount REAL NOT NULL DEFAULT 0,
                monthly_contribution REAL NOT NULL DEFAULT 0,
                apr_pct REAL NOT NULL DEFAULT 0,
                inflation_pct REAL NOT NULL DEFAULT 0,
                tax_fees_pct REAL NOT NULL DEFAULT 0,
                payoff_strategy TEXT NOT NULL DEFAULT 'avalanche',
                down_payment REAL NOT NULL DEFAULT 0,
                trade_in_value REAL NOT NULL DEFAULT 0,
                loan_term_months INTEGER NOT NULL DEFAULT 60,
                linked_account_ids TEXT NOT NULL DEFAULT '[]',
                linked_goal_id INTEGER,
                auto_sync_balances INTEGER NOT NULL DEFAULT 1,
                notes TEXT DEFAULT '',
                color_hex TEXT DEFAULT '#10b981',
                icon TEXT DEFAULT '🗺️',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS financial_plan_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plan_id INTEGER NOT NULL,
                kind TEXT NOT NULL DEFAULT 'milestone',
                title TEXT NOT NULL,
                amount REAL NOT NULL DEFAULT 0,
                monthly_amount REAL NOT NULL DEFAULT 0,
                apr_pct REAL NOT NULL DEFAULT 0,
                target_date TEXT DEFAULT '',
                linked_account_id INTEGER,
                is_completed INTEGER NOT NULL DEFAULT 0,
                sort_order INTEGER NOT NULL DEFAULT 0,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (plan_id) REFERENCES financial_plans(id) ON DELETE CASCADE
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS workout_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                goal TEXT DEFAULT '',
                difficulty TEXT DEFAULT 'beginner',
                days_per_week INTEGER NOT NULL DEFAULT 3,
                schedule_days TEXT DEFAULT '',
                workout_type TEXT NOT NULL DEFAULT 'strength',
                intensity_mode TEXT DEFAULT '',
                routine_id INTEGER,
                start_date TEXT DEFAULT '',
                source_kind TEXT DEFAULT 'manual',
                source_filename TEXT DEFAULT '',
                raw_import_text TEXT DEFAULT '',
                source_pdf_base64 TEXT DEFAULT '',
                is_active INTEGER NOT NULL DEFAULT 1,
                notes TEXT DEFAULT '',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS workout_plan_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plan_id INTEGER NOT NULL,
                day_label TEXT NOT NULL DEFAULT 'Day 1',
                day_of_week INTEGER NOT NULL DEFAULT -1,
                exercise TEXT NOT NULL,
                workout_type TEXT DEFAULT 'strength',
                sets INTEGER NOT NULL DEFAULT 0,
                reps TEXT DEFAULT '',
                rest_sec INTEGER NOT NULL DEFAULT 0,
                duration_mins REAL NOT NULL DEFAULT 0,
                target_weight TEXT DEFAULT '',
                intensity_scale TEXT DEFAULT '',
                sort_order INTEGER NOT NULL DEFAULT 0,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (plan_id) REFERENCES workout_plans(id) ON DELETE CASCADE
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS file_cabinet_drawers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                parent_id INTEGER,
                name TEXT NOT NULL,
                icon TEXT DEFAULT '📁',
                color_hex TEXT DEFAULT '#3b82f6',
                description TEXT DEFAULT '',
                is_locked_hint INTEGER NOT NULL DEFAULT 0,
                sort_order INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS file_cabinet_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                drawer_id INTEGER,
                title TEXT NOT NULL,
                doc_type TEXT NOT NULL DEFAULT 'scan',
                filename TEXT DEFAULT '',
                mime_type TEXT DEFAULT 'application/octet-stream',
                size_bytes INTEGER NOT NULL DEFAULT 0,
                is_double_encrypted INTEGER NOT NULL DEFAULT 0,
                enc_iv TEXT DEFAULT '',
                enc_salt TEXT DEFAULT '',
                enc_iters INTEGER NOT NULL DEFAULT 0,
                enc_alg TEXT DEFAULT '',
                doc_date TEXT DEFAULT '',
                expiry_date TEXT DEFAULT '',
                issuer TEXT DEFAULT '',
                reference_num TEXT DEFAULT '',
                warranty_months INTEGER,
                tax_year INTEGER,
                tags TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                is_starred INTEGER NOT NULL DEFAULT 0,
                has_blob INTEGER NOT NULL DEFAULT 0,
                blob_sha256 TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (drawer_id) REFERENCES file_cabinet_drawers(id) ON DELETE SET NULL
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS file_cabinet_blobs (
                item_id INTEGER PRIMARY KEY,
                data_base64 TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (item_id) REFERENCES file_cabinet_items(id) ON DELETE CASCADE
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS file_cabinet_security (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                double_enc_enabled INTEGER NOT NULL DEFAULT 0,
                pass_salt TEXT DEFAULT '',
                pass_iters INTEGER NOT NULL DEFAULT 310000,
                verify_iv TEXT DEFAULT '',
                verify_ct TEXT DEFAULT '',
                hint TEXT DEFAULT '',
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS diet_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                time TEXT DEFAULT '',
                meal_type TEXT NOT NULL DEFAULT 'breakfast',
                name TEXT NOT NULL,
                brand TEXT DEFAULT '',
                servings REAL NOT NULL DEFAULT 1,
                serving_unit TEXT DEFAULT 'serving',
                calories REAL NOT NULL DEFAULT 0,
                protein_g REAL NOT NULL DEFAULT 0,
                carbs_g REAL NOT NULL DEFAULT 0,
                fat_g REAL NOT NULL DEFAULT 0,
                fiber_g REAL NOT NULL DEFAULT 0,
                sugar_g REAL NOT NULL DEFAULT 0,
                sodium_mg REAL NOT NULL DEFAULT 0,
                water_oz REAL NOT NULL DEFAULT 0,
                mood_after TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                is_favorite INTEGER NOT NULL DEFAULT 0,
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS diet_foods (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                brand TEXT DEFAULT '',
                serving_size TEXT DEFAULT '1 serving',
                calories REAL NOT NULL DEFAULT 0,
                protein_g REAL NOT NULL DEFAULT 0,
                carbs_g REAL NOT NULL DEFAULT 0,
                fat_g REAL NOT NULL DEFAULT 0,
                fiber_g REAL NOT NULL DEFAULT 0,
                sugar_g REAL NOT NULL DEFAULT 0,
                sodium_mg REAL NOT NULL DEFAULT 0,
                category TEXT DEFAULT 'other',
                barcode TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                is_favorite INTEGER NOT NULL DEFAULT 0,
                use_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS diet_goals (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                daily_calories REAL NOT NULL DEFAULT 2000,
                protein_g REAL NOT NULL DEFAULT 150,
                carbs_g REAL NOT NULL DEFAULT 200,
                fat_g REAL NOT NULL DEFAULT 65,
                fiber_g REAL NOT NULL DEFAULT 30,
                sugar_limit_g REAL NOT NULL DEFAULT 50,
                sodium_limit_mg REAL NOT NULL DEFAULT 2300,
                water_goal_oz REAL NOT NULL DEFAULT 80,
                goal_mode TEXT NOT NULL DEFAULT 'maintain',
                diet_style TEXT NOT NULL DEFAULT 'balanced',
                fasting_enabled INTEGER NOT NULL DEFAULT 0,
                fasting_window_hrs REAL NOT NULL DEFAULT 16,
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS diet_fasts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                start_at TEXT NOT NULL,
                end_at TEXT DEFAULT '',
                target_hours REAL NOT NULL DEFAULT 16,
                fast_type TEXT DEFAULT '16:8',
                status TEXT NOT NULL DEFAULT 'active',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )"""
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_diet_entries_date ON diet_entries(date)")
        conn.execute(
            """CREATE UNIQUE INDEX IF NOT EXISTS idx_tx_acct_ext
               ON transactions(account_id, external_id)
               WHERE external_id IS NOT NULL AND external_id != ''"""
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tx_is_transfer ON transactions(is_transfer)")

        # Unified Budget & Goals: additive `budget_lines` table (keeps legacy `budgets` intact)
        conn.execute(
            """CREATE TABLE IF NOT EXISTS budget_lines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                section TEXT NOT NULL DEFAULT 'variable_expense',
                category TEXT NOT NULL DEFAULT '',
                monthly_target REAL NOT NULL DEFAULT 0,
                month_overrides_json TEXT NOT NULL DEFAULT '{}',
                linked_goal_id INTEGER,
                linked_account_id INTEGER,
                linked_subscription_id INTEGER,
                is_active INTEGER NOT NULL DEFAULT 1,
                sort_order INTEGER NOT NULL DEFAULT 50,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (linked_goal_id) REFERENCES goals(id) ON DELETE SET NULL,
                FOREIGN KEY (linked_account_id) REFERENCES accounts(id) ON DELETE SET NULL,
                FOREIGN KEY (linked_subscription_id) REFERENCES subscriptions(id) ON DELETE SET NULL
            )"""
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_budget_lines_sec ON budget_lines(section)")

        # Enhanced auto-categorization columns on `category_rules` (additive; old rows keep defaults)
        cr_cols = {r["name"] for r in conn.execute("PRAGMA table_info(category_rules)").fetchall()}
        for col_name, col_def in (
            ("match_type", "TEXT NOT NULL DEFAULT 'contains'"),
            ("account_id", "INTEGER"),
            ("min_amount", "REAL"),
            ("max_amount", "REAL"),
            ("budget_line_id", "INTEGER"),
            ("source", "TEXT NOT NULL DEFAULT 'manual'"),
            ("hit_count", "INTEGER NOT NULL DEFAULT 0"),
            ("last_hit_at", "TEXT DEFAULT ''"),
            ("enabled", "INTEGER NOT NULL DEFAULT 1"),
        ):
            if col_name not in cr_cols:
                conn.execute(f"ALTER TABLE category_rules ADD COLUMN {col_name} {col_def}")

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

        # Seed default rules & categories if empty (uses expanded 'advanced' pack)
        from .category_packs import apply_category_pack
        rule_count = conn.execute("SELECT COUNT(*) FROM category_rules").fetchone()[0]
        cat_count = conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
        if rule_count == 0 and cat_count == 0:
            apply_category_pack(conn, "advanced", replace=False)
        else:
            for cname in DEFAULT_CATEGORIES:
                conn.execute(
                    """INSERT OR IGNORE INTO categories (name, icon, color_hex, cat_group, is_fixed, is_system)
                    VALUES (?, '🏷', '#656f78', 'spending', 0, 1)""",
                    (cname,),
                )

        # Merge any duplicate reminder lists (same name) left by older seeding / sync merges,
        # then make sure the default lists exist (fixed ids so every device seeds identically).
        dedupe_reminder_lists(conn)
        ensure_default_reminder_lists(conn)

        conn.commit()

    enforce_sample_data_removed()
    if is_new and seed_demo_if_new and has_sample_data():
        with get_conn() as conn:
            sf_row = conn.execute("SELECT value FROM settings WHERE key='has_started_fresh'").fetchone()
            already_cleared = bool(sf_row and sf_row["value"] == "true")
        if not already_cleared:
            seed_demo_data()
    with get_conn() as conn:
        apply_minimal_defaults_migration(conn, is_new=is_new)
        apply_auto_offline_backup_migration(conn)
        apply_bank_desc_cleaner_migration(conn)
        apply_classic_settings_off_migration(conn)
        apply_phone_pings_default_on_migration(conn)
        from .vehicle_service import move_car_upkeep_to_vehicles
        move_car_upkeep_to_vehicles(conn)  # one-time: car-looking Home Upkeep items -> vehicle maintenance (backed up, restorable)
        from .vehicle_service import repair_seed_stamps
        repair_seed_stamps(conn)  # one-time: undo "done on the day the car was added" stamps (backed up, restorable)
    with get_conn() as conn:
        _dg_ai_row = conn.execute("SELECT value FROM settings WHERE key = 'dg_auto_import_courses'").fetchone()
        if _dg_ai_row is None or str(_dg_ai_row["value"]).strip().lower() not in ("0", "false", "no", "off"):
            from .starter_courses import seed_starter_disc_golf_courses
            seed_starter_disc_golf_courses(conn)


# Ultra-minimal core modules always ON by default for brand-new users.
# Everything else starts disabled until enabled via Setup Presets, Master Control Center, or existing data/interactions.
CORE_ESSENTIAL_SECTIONS = frozenset({"my_day", "calendar", "reminders", "notes"})
NON_ESSENTIAL_SECTION_TABLES: dict[str, tuple[str, ...]] = {
    "daily_checkin": ("daily_checkins",),
    "planner": ("planner_blocks", "planner_daily"),
    "routines": ("routines", "routine_logs"),
    "shopping": ("shopping_items", "shopping_prices", "shopping_trips"),
    "metrics": (),  # Analytics overlay; only auto-kept if explicitly interacted with
    "subscriptions": ("subscriptions", "subscription_charges"),
    "credit": ("credit_scores",),
    "investments": ("holdings", "ira_contributions"),
    "k401": ("four01k_contributions", "four01k_holdings"),
    "goals": ("goals", "budget_lines"),
    "spark": ("spark_entries",),
    "paystubs": ("paystubs", "jobs"),
    "work_schedule": ("work_shifts", "work_time_off"),
    "taxes": (),
    "school": ("school_semesters", "school_courses", "school_items", "school_aid", "school_grade_categories", "school_grades", "school_requirements", "school_req_courses", "school_study_sessions", "school_lab_logs"),
    "assignments": ("assignments",),
    "vehicles": ("vehicles", "vehicle_maintenance", "vehicle_odometer_logs", "vehicle_records"),
    "schedule": ("upkeep_items", "appointments"),
    "passwords": ("vault_items",),
    "medications": ("medications", "medication_logs", "supplements", "supplement_logs"),
    "wellness": ("wellness_daily", "wellness_workouts", "workout_plans"),
    "running": ("runs", "running_shoes"),
    "disc_golf": ("disc_golf_rounds", "disc_golf_discs"),  # Excludes auto-seeded disc_golf_courses
    "everything": (),
}
DEFAULT_NEW_USER_DISABLED_SECTIONS = tuple(NON_ESSENTIAL_SECTION_TABLES.keys())


def _table_has_real_rows(conn: sqlite3.Connection, table_name: str) -> bool:
    try:
        cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table_name})").fetchall()}
        if not cols:
            return False
        if "is_demo" in cols:
            cnt = conn.execute(f"SELECT COUNT(*) FROM {table_name} WHERE COALESCE(is_demo, 0) = 0").fetchone()[0]
        else:
            cnt = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
        return int(cnt or 0) > 0
    except Exception:
        return False


def apply_minimal_defaults_migration(conn: sqlite3.Connection, is_new: bool = False) -> dict[str, Any]:
    """One-time minimal-first defaults migration (never deletes any data).

    - Brand-new DBs start with only core essentials (Accounts, Transactions, Debts, My Day, Calendar, Reminders, Notes) enabled.
    - Existing DBs keep any module that already has real non-demo data OR recorded interaction; all unused non-essential
      modules are disabled (hidden) so the layout stays clean until turned back on in Master Control Center.
    """
    done_row = conn.execute("SELECT value FROM settings WHERE key = 'minimal_defaults_v1_done'").fetchone()
    if done_row and str(done_row["value"]).strip().lower() == "true":
        return {"applied": False, "reason": "already_done"}

    def _get_s(k: str, dflt: str = "") -> str:
        r = conn.execute("SELECT value FROM settings WHERE key = ?", (k,)).fetchone()
        return str(r["value"]) if r and r["value"] is not None else dflt

    def _set_s(k: str, v: str) -> None:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (k, v),
        )

    if is_new:
        _set_s("disabled_sections", ",".join(DEFAULT_NEW_USER_DISABLED_SECTIONS))
        for fk in ("feature_joint_enabled", "feature_mail_enabled", "feature_hub_viewer_enabled", "feature_lockdown_enabled", "feature_dev_mode_enabled"):
            _set_s(fk, "false")
        _set_s("minimal_defaults_v1_done", "true")
        conn.commit()
        return {"applied": True, "mode": "new", "disabled_count": len(DEFAULT_NEW_USER_DISABLED_SECTIONS)}

    cur_dis = {x.strip() for x in _get_s("disabled_sections", "").split(",") if x.strip()}
    interacted = {x.strip() for x in _get_s("interacted_modules", "").split(",") if x.strip()}
    newly_disabled: list[str] = []
    kept_active: list[str] = []

    for sec, tables in NON_ESSENTIAL_SECTION_TABLES.items():
        if sec in cur_dis:
            continue  # Honor already-disabled modules even if they have data
        has_data = any(_table_has_real_rows(conn, t) for t in tables)
        if has_data or sec in interacted:
            kept_active.append(sec)
        else:
            cur_dis.add(sec)
            newly_disabled.append(sec)

    _set_s("disabled_sections", ",".join(sorted(cur_dis)))

    # Optional platform features: disable if zero real usage (never delete data)
    if not _table_has_real_rows(conn, "household_members") and _get_s("household_mode", "local") in ("", "local", "off"):
        _set_s("feature_joint_enabled", "false")
    if not _table_has_real_rows(conn, "email_accounts"):
        _set_s("feature_mail_enabled", "false")
    if not _table_has_real_rows(conn, "vault_config"):
        _set_s("feature_lockdown_enabled", "false")
    if "hub_viewer" not in interacted:
        _set_s("feature_hub_viewer_enabled", "false")
    if "dev_mode" not in interacted:
        _set_s("feature_dev_mode_enabled", "false")

    _set_s("minimal_defaults_v1_done", "true")
    conn.commit()
    return {
        "applied": True,
        "mode": "existing",
        "newly_disabled": newly_disabled,
        "kept_active": kept_active,
    }


def apply_auto_offline_backup_migration(conn: sqlite3.Connection) -> dict[str, Any]:
    """One-time migration enabling automatic offline backups by default for EVERY account (fresh & existing).

    Sets ``auto_offline_backup_notice_pending = 'true'`` so the user sees a one-time popup notice
    on first launch after bumping to this update explaining that offline backups are on by default.
    """
    r = conn.execute("SELECT value FROM settings WHERE key = 'auto_offline_backup_v1_migrated'").fetchone()
    if r and str(r["value"]).strip().lower() == "true":
        return {"applied": False}
    for k, v in (
        ("auto_backup_enabled", "true"),
        ("auto_offline_backup_notice_pending", "true"),
        ("auto_offline_backup_v1_migrated", "true"),
    ):
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (k, v),
        )
    conn.commit()
    return {"applied": True, "auto_backup_enabled": True, "notice_pending": True}


def apply_bank_desc_cleaner_migration(conn: sqlite3.Connection) -> dict[str, Any]:
    """One-time migration enabling the bank/OFX/Plaid description parser ON by default for all accounts,
    then automatically cleaning noisy existing transactions & subscriptions while it remains enabled."""
    r = conn.execute("SELECT value FROM settings WHERE key = 'bank_desc_cleaner_v1_migrated'").fetchone()
    migrated = False
    if not r or str(r["value"]).strip().lower() != "true":
        for k, v in (("plaid_clean_descriptions", "true"), ("bank_desc_cleaner_v1_migrated", "true")):
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (k, v),
            )
        conn.commit()
        migrated = True
    cur_en = conn.execute("SELECT value FROM settings WHERE key = 'plaid_clean_descriptions'").fetchone()
    enabled = (cur_en is None) or str(cur_en["value"]).strip().lower() not in ("false", "0", "no", "off")
    if not enabled:
        return {"migrated": migrated, "cleaned": False}
    try:
        from .plaid_sync import clean_existing_plaid_transactions
        res = clean_existing_plaid_transactions(conn, dry_run=False)
        return {"migrated": migrated, "cleaned": True, "updated": res.get("updated", 0), "subscriptions_updated": res.get("subscriptions_updated", 0)}
    except Exception:
        return {"migrated": migrated, "cleaned": False}


def apply_classic_settings_off_migration(conn: sqlite3.Connection) -> dict[str, Any]:
    """One-time migration ensuring Classic Power-User Settings starts OFF for all existing accounts
    so the simplified Updates-style guided settings layout becomes the default.
    Turning Classic Power-User Settings back ON later is permanently respected."""
    r = conn.execute("SELECT value FROM settings WHERE key = 'classic_settings_off_v1_migrated'").fetchone()
    if r and str(r["value"]).strip().lower() == "true":
        return {"applied": False}
    for k, v in (
        ("dev_classic_settings_layout", "false"),
        ("classic_settings_off_v1_migrated", "true"),
    ):
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (k, v),
        )
    conn.commit()
    return {"applied": True, "dev_classic_settings_layout": False}


def apply_phone_pings_default_on_migration(conn: sqlite3.Connection) -> dict[str, Any]:
    """One-time migration enabling scheduled phone pings by default for new and existing accounts
    even if previously off (only fires when the sync server itself enables push scheduling).
    Turning it off manually afterward is permanently respected."""
    r = conn.execute("SELECT value FROM settings WHERE key = 'phone_pings_default_on_v1_migrated'").fetchone()
    if r and str(r["value"]).strip().lower() == "true":
        return {"applied": False}
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        ("push_locked_broadcast_enabled", "true"),
    )
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO NOTHING",
        ("push_locked_broadcast_titles", "false"),
    )
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        ("phone_pings_default_on_v1_migrated", "true"),
    )
    conn.commit()
    return {"applied": True, "push_locked_broadcast_enabled": True}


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
            "reminders",
            "reminder_lists",
            "credit_scores",
            "subscription_charges",
            "subscriptions",
            "runs",
            "running_shoes",
            "wellness_daily",
            "wellness_workouts",
            "disc_golf_scores",
            "disc_golf_rounds",
            "disc_golf_courses",
            "disc_golf_discs",
            "saved_people",
            "household_members",
            "joint_scopes",
            "personal_best_overrides",
            "external_events",
            "calendar_feeds",
            "work_shifts",
            "work_time_off",
            "planner_blocks",
            "planner_daily",
            "medication_plans",
    "medication_dose_changes",
            "medication_logs",
            "supplement_logs",
            "supplements",
            "anger_logs",
            "hunter_logs",
            "medications",
            "assignments",
            "appointments",
            "upkeep_items",
            "vehicle_records",
            "vehicle_maintenance",
            "vehicle_odometer_logs",
            "vehicles",
            "notes",
            "note_folders",
            "email_accounts",
            "mail_cache",
            "routine_logs",
            "routine_steps",
            "routines",
            "shopping_prices",
            "shopping_trips",
            "shopping_items",
            "shopping_lists",
            "record_locks",
            "school_courses",
            "school_aid",
            "school_items",
            "school_semesters",
            "transaction_merge_log",
            "detector_runs",
            "transactions",
            "spark_entries",
            "paystubs",
            "jobs",
            "goals",
            "budget_lines",
            "holding_price_history",
            "holdings",
            "ira_contributions",
            "four01k_contributions",
            "four01k_holdings",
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
            conn.execute(
                "INSERT INTO settings (key, value) VALUES ('has_started_fresh', 'true') "
                "ON CONFLICT(key) DO UPDATE SET value='true'"
            )
        ensure_default_reminder_lists(conn)  # fixed ids, so devices never end up with doubled lists
        conn.commit()


def _row_is_demo(row: Any) -> bool:
    if not isinstance(row, dict):
        return False
    try:
        return int(row.get("is_demo") or 0) == 1
    except (TypeError, ValueError):
        return False


def strip_sample_rows_from_tables(tables: dict[str, Any]) -> int:
    """Remove sample/demo rows from a snapshot ``tables`` dict in place; returns how many rows were dropped.

    Sample data is a local preview only, so it never travels through sync. Rows flagged ``is_demo`` go,
    plus the unflagged children the seed creates (subscription charges, demo price history) and the
    device-local ``is_demo_active`` flag.
    """
    if not isinstance(tables, dict):
        return 0
    removed = 0
    gone_sub_ids: set[Any] = set()
    for name, rows in list(tables.items()):
        if name == "settings" or not isinstance(rows, list):
            continue
        keep = [r for r in rows if not _row_is_demo(r)]
        if len(keep) != len(rows):
            if name == "subscriptions":
                gone_sub_ids = {r.get("id") for r in rows if _row_is_demo(r)}
            removed += len(rows) - len(keep)
            tables[name] = keep
    charges = tables.get("subscription_charges")
    if isinstance(charges, list) and gone_sub_ids:
        keep = [r for r in charges if not (isinstance(r, dict) and r.get("subscription_id") in gone_sub_ids)]
        removed += len(charges) - len(keep)
        tables["subscription_charges"] = keep
    hist = tables.get("holding_price_history")
    if isinstance(hist, list):
        keep = [r for r in hist if not (isinstance(r, dict) and str(r.get("source") or "") == "demo")]
        removed += len(hist) - len(keep)
        tables["holding_price_history"] = keep
    st = tables.get("settings")
    if isinstance(st, list):
        tables["settings"] = [r for r in st if not (isinstance(r, dict) and r.get("key") == "is_demo_active")]
    return removed


def has_sample_rows(conn: sqlite3.Connection | None = None) -> bool:
    """True when any table still holds an ``is_demo`` row (the sample data is loaded)."""
    def _check(c: sqlite3.Connection) -> bool:
        for t in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
            name = t["name"]
            cols = {r["name"] for r in c.execute(f'PRAGMA table_info("{name}")').fetchall()}
            if "is_demo" in cols and c.execute(f'SELECT 1 FROM "{name}" WHERE is_demo=1 LIMIT 1').fetchone():
                return True
        return False
    if conn is not None:
        return _check(conn)
    with get_conn() as c:
        return _check(c)


def remove_sample_rows(backup: bool = True) -> dict[str, Any]:
    """Delete only the sample/demo rows, keeping everything the user added themselves.

    Unlike ``clear_all_data`` this is non-destructive for real records. It also flips the
    sample-active flags so the Sample Data badge and banners go away.
    """
    backup_file = ""
    if backup:
        try:
            from .auto_backup import run_auto_backup
            backup_file = (run_auto_backup(reason="pre-sample-removal", force=True) or {}).get("filename") or ""
        except Exception:
            backup_file = ""
    removed: dict[str, int] = {}
    with get_conn() as conn:
        conn.execute("PRAGMA foreign_keys = OFF")
        try:
            demo_sub_ids: list[int] = []
            names = [t["name"] for t in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            if "subscriptions" in names:
                cols = {r["name"] for r in conn.execute("PRAGMA table_info(subscriptions)").fetchall()}
                if "is_demo" in cols:
                    demo_sub_ids = [r["id"] for r in conn.execute("SELECT id FROM subscriptions WHERE is_demo=1").fetchall()]
            for name in names:
                if name == "settings" or name.startswith("sqlite_"):
                    continue
                cols = {r["name"] for r in conn.execute(f'PRAGMA table_info("{name}")').fetchall()}
                if "is_demo" in cols:
                    cur = conn.execute(f'DELETE FROM "{name}" WHERE is_demo=1')
                    if cur.rowcount > 0:
                        removed[name] = cur.rowcount
            if demo_sub_ids and "subscription_charges" in names:
                q = ",".join("?" * len(demo_sub_ids))
                cur = conn.execute(f"DELETE FROM subscription_charges WHERE subscription_id IN ({q})", demo_sub_ids)
                if cur.rowcount > 0:
                    removed["subscription_charges"] = cur.rowcount
            if "holding_price_history" in names:
                cur = conn.execute("DELETE FROM holding_price_history WHERE source='demo'")
                if cur.rowcount > 0:
                    removed["holding_price_history"] = cur.rowcount
            for key, val in (("is_demo_active", "false"), ("has_started_fresh", "true")):
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (key, val),
                )
            ensure_default_reminder_lists(conn)
            conn.commit()
        finally:
            conn.execute("PRAGMA foreign_keys = ON")
    return {"ok": True, "removed": removed, "total_removed": sum(removed.values()), "backup_file": backup_file}


BACKUP_TABLES = [
    "settings",
    "accounts",
    "jobs",
    "goals",
    "school_semesters",
    "school_items",
    "school_aid",
    "school_courses",
    "school_grade_categories",
    "school_grades",
    "school_requirements",
    "school_req_courses",
    "school_study_sessions",
    "school_lab_logs",
    "note_folders",
    "notes",
    "email_accounts",
    "routines",
    "routine_steps",
    "routine_logs",
    "shopping_lists",
    "shopping_items",
    "shopping_prices",
    "shopping_trips",
    "record_locks",
    "vehicles",
    "vehicle_odometer_logs",
    "vehicle_maintenance",
    "vehicle_records",
    "upkeep_items",
    "appointments",
    "assignments",
    "work_shifts",
    "disc_golf_discs",
    "disc_golf_courses",
    "disc_golf_rounds",
    "disc_golf_scores",
    "saved_people",
            "household_members",
            "joint_scopes",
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
    "four01k_contributions",
    "four01k_holdings",
    "category_rules",
    "categories",
    "budgets",
    "budget_lines",
    "balance_snapshots",
    "import_logs",
    "vault_config",
    "vault_items",
    "vault_files",
    "reminder_lists",
    "reminders",
    "work_time_off",
    "planner_blocks",
    "planner_daily",
    "medications",
    "medication_plans",
    "medication_dose_changes",
    "medication_logs",
    "supplements",
    "supplement_logs",
    "cycle_logs",
    "cycle_contraception",
    "diet_entries",
    "diet_foods",
    "diet_goals",
    "diet_fasts",
    "dev_plans",
    "detector_dismissals",
    "detector_runs",
    "transaction_merge_log",
    "financial_plans",
    "financial_plan_items",
    "workout_plans",
    "workout_plan_items",
    "anger_logs",
    "hunter_logs",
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
        "schema_version": SCHEMA_VERSION,
        "python_version": sys.version.split()[0],
        "platform": sys.platform,
        "project_root": str(PROJECT_ROOT),
        "db_path": str(DB_PATH),
        "db_size_kb": round(db_size / 1024.0, 1),
        "host": host,
        "port": port,
        "table_counts": counts,
        "total_records": sum(counts.values()),
        "has_sample_data": has_sample_data(),
        "sample_data_path": str(SAMPLE_DATA_DIR),
        "sample_data_size_kb": _sample_data_size_kb(),
        "log_tail": log_tail,
    }


CABINET_META_TABLES = [
    "file_cabinet_drawers",
    "file_cabinet_items",
    "file_cabinet_security",
]
CABINET_BLOB_TABLES = ["file_cabinet_blobs"]


def export_full_backup(include_cabinet: bool = False, include_cabinet_blobs: bool = False) -> dict[str, Any]:
    """Export the entire LifeLedger database as a portable cloud-ready JSON dict.
    Virtual File Cabinet tables are strictly opt-in (sync disabled by default)."""
    with get_conn() as conn:
        tables: dict[str, list[dict[str, Any]]] = {}
        export_list = list(BACKUP_TABLES)
        if include_cabinet:
            export_list.extend(CABINET_META_TABLES)
            if include_cabinet_blobs:
                export_list.extend(CABINET_BLOB_TABLES)
        for tbl in export_list:
            exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (tbl,)).fetchone()
            if not exists:
                tables[tbl] = []
                continue
            rows = conn.execute(f'SELECT * FROM "{tbl}"').fetchall()
            tables[tbl] = [dict(r) for r in rows]
        return {
            "app": "LifeLedger",
            "schema_version": SCHEMA_VERSION,
            "exported_at": dt.datetime.now().isoformat(timespec="seconds"),
            "tables": tables,
        }


def _upgrade_legacy_mobile_shift(row: dict[str, Any]) -> dict[str, Any]:
    """Older mobile builds saved work shifts as {role, shift_date, hours, hourly_rate}.
    Map them onto the real work_shifts columns so one legacy row can't break a restore."""
    if row.get("date"):
        return row
    out = dict(row)
    out["date"] = str(row.get("shift_date") or "")[:10] or dt.date.today().isoformat()
    if not out.get("job_name") and row.get("role"):
        out["job_name"] = row.get("role")
    try:
        hrs = float(row.get("hours") or 0)
    except (TypeError, ValueError):
        hrs = 0.0
    if hrs > 0 and not out.get("hours_override"):
        out["hours_override"] = hrs
    out.setdefault("status", "completed")
    return out


def restore_full_backup(payload: dict[str, Any]) -> dict[str, Any]:
    """Restore a portable LifeLedger JSON backup, replacing current data cleanly.
    Any file_cabinet_* tables omitted from the payload are preserved untouched locally."""
    if not isinstance(payload, dict) or "tables" not in payload or not isinstance(payload["tables"], dict):
        raise ValueError("Invalid backup file (missing 'tables' object).")
    tables = payload["tables"]
    counts: dict[str, int] = {}
    skipped: dict[str, int] = {}

    restore_list = [t for t in BACKUP_TABLES if t in tables and isinstance(tables.get(t), list)]
    for opt_tbl in (*CABINET_META_TABLES, *CABINET_BLOB_TABLES):
        if opt_tbl in tables and isinstance(tables.get(opt_tbl), list):
            restore_list.append(opt_tbl)
    if not restore_list:
        raise ValueError("Backup contains no recognized data tables; refusing to overwrite existing data.")

    with get_conn() as conn:
        conn.execute("PRAGMA foreign_keys = OFF")
        try:
            for tbl in reversed(restore_list):
                conn.execute(f"DELETE FROM {tbl}")

            for tbl in restore_list:
                rows = tables.get(tbl, [])
                if not isinstance(rows, list):
                    continue
                valid_cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()}
                inserted = 0
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    if tbl == "work_shifts":
                        row = _upgrade_legacy_mobile_shift(row)
                    cols = [c for c in row.keys() if c in valid_cols]
                    if not cols:
                        continue
                    placeholders = ", ".join(["?"] * len(cols))
                    col_sql = ", ".join(cols)
                    vals = [row[c] for c in cols]
                    try:
                        conn.execute(f"INSERT OR REPLACE INTO {tbl} ({col_sql}) VALUES ({placeholders})", vals)
                        inserted += 1
                    except sqlite3.IntegrityError:
                        # One malformed row (e.g. a missing NOT NULL value) must not abort the whole restore.
                        skipped[tbl] = skipped.get(tbl, 0) + 1
                counts[tbl] = inserted

            # Ensure defaults still exist for any new setting keys
            for k, v in DEFAULT_SETTINGS.items():
                conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

            conn.commit()
        finally:
            conn.execute("PRAGMA foreign_keys = ON")

    return {"ok": True, "restored_counts": counts, "total_records": sum(counts.values()), "skipped": skipped}


def is_sample_data_permanently_removed() -> bool:
    """Return True if the user permanently deleted sample_data/ (persists inside data/ across updates)."""
    try:
        if SAMPLE_DATA_REMOVED_MARKER.exists():
            return True
    except OSError:
        pass
    try:
        if DB_PATH.exists():
            with get_conn() as conn:
                row = conn.execute("SELECT value FROM settings WHERE key='sample_data_permanently_removed'").fetchone()
                return bool(row and str(row["value"]).strip().lower() in ("true", "1", "yes"))
    except Exception:
        pass
    return False


def mark_sample_data_removed(removed: bool = True) -> None:
    """Persist or clear the user's permanent sample_data/ removal choice inside protected data/."""
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if removed:
            SAMPLE_DATA_REMOVED_MARKER.write_text("removed\n", encoding="utf-8")
        elif SAMPLE_DATA_REMOVED_MARKER.exists():
            SAMPLE_DATA_REMOVED_MARKER.unlink()
    except OSError:
        pass
    try:
        if DB_PATH.exists():
            with get_conn() as conn:
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES ('sample_data_permanently_removed', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    ("true" if removed else "false",),
                )
                conn.commit()
    except Exception:
        pass


def enforce_sample_data_removed() -> bool:
    """If user permanently deleted sample_data/, remove any copy restored by git/zip updates."""
    if not is_sample_data_permanently_removed():
        return False
    resolved_root = PROJECT_ROOT.resolve()
    resolved_target = SAMPLE_DATA_DIR.resolve()
    if resolved_target.parent != resolved_root or resolved_target.name != "sample_data":
        return False
    if not SAMPLE_DATA_DIR.exists():
        return False
    try:
        shutil.rmtree(SAMPLE_DATA_DIR)
        return True
    except OSError:
        return False


def has_sample_data() -> bool:
    """Return True if the optional sample_data/ folder is present and not permanently removed."""
    if is_sample_data_permanently_removed():
        return False
    return (SAMPLE_DATA_DIR / "seed.py").is_file()


def _sample_data_size_kb() -> float:
    if not SAMPLE_DATA_DIR.exists():
        return 0.0
    total = 0
    for p in SAMPLE_DATA_DIR.rglob("*"):
        if p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                pass
    return round(total / 1024.0, 1)


def delete_sample_data() -> dict[str, Any]:
    """Permanently delete the optional sample_data/ folder after user install."""
    resolved_root = PROJECT_ROOT.resolve()
    resolved_target = SAMPLE_DATA_DIR.resolve()
    if resolved_target.parent != resolved_root or resolved_target.name != "sample_data":
        raise ValueError("Refusing to delete unexpected path.")
    if not SAMPLE_DATA_DIR.exists():
        mark_sample_data_removed(True)
        return {"ok": True, "deleted": False, "message": "sample_data/ folder is already deleted (marked permanent so updates won't restore it)."}
    freed_kb = _sample_data_size_kb()
    shutil.rmtree(SAMPLE_DATA_DIR)
    mark_sample_data_removed(True)
    return {"ok": True, "deleted": True, "freed_kb": freed_kb, "message": f"Permanently deleted sample_data/ ({freed_kb} KB freed). Future updates will keep it removed."}


def seed_demo_data() -> None:
    """Load optional starter data from sample_data/seed.py if present.
    If sample_data/ has been permanently removed, raises FileNotFoundError cleanly."""
    seed_file = SAMPLE_DATA_DIR / "seed.py"
    if not seed_file.is_file():
        raise FileNotFoundError(
            "The optional sample_data/ folder has been permanently removed. "
            "Your app continues normally with your own data or a blank database template."
        )
    spec = importlib.util.spec_from_file_location("pulse_sample_seed", str(seed_file))
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load sample_data/seed.py.")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.seed_demo_data()
