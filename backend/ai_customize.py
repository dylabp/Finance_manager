"""Settings, appearance, module, and task registry for AI customization (R4).

Provides an explicit allowlist of non-secret settings checked against
`db.DEFAULT_SETTINGS`, theme preset IDs mirrored from `static/views.js`,
module/sub-tab keys mirrored from `static/module_catalog.js`, validation with
nearest-key suggestions, WCAG contrast checking, and the Full-Control `TASKS`
registry for existing non-destructive app operations.
"""

from __future__ import annotations

import difflib
import json
import re
from typing import Any

from . import ai_safety

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_TIME_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")

# Mirrored from static/views.js THEME_PRESETS (verified by test_ai_customize.py).
THEME_PRESET_IDS: tuple[str, ...] = (
    "dark", "robinhood", "apple_frosted", "midnight", "nord", "catppuccin",
    "tokyo_night", "dracula", "gruvbox", "solarized_dark", "forest_sage",
    "sunset_synth", "paper_sepia", "everforest", "rose_pine", "ayu_mirage",
    "ocean_breeze", "espresso", "cyber_mint", "win11", "win10", "win8",
    "win7", "vista", "winxp", "win98", "emerald_ledger", "tokyo_storm",
    "sunset_amber", "mono_pro", "custom",
)

LAYOUT_MODE_IDS: tuple[str, ...] = (
    "simple", "simple_sidebar", "sidebar", "topbar", "dock", "compact_rail", "focus", "dock_minimal", "dock_top",
)

SAFE_VIEW_IDS: tuple[str, ...] = (
    "my_day", "overview", "transactions", "subscriptions", "smart_detectors", "accounts", "credit",
    "daily_checkin", "calendar", "reminders", "planner", "routines", "shopping", "notes",
    "metrics", "trends", "investments", "k401", "goals", "tax_center", "taxes",
    "work", "spark", "paystubs", "work_schedule", "school", "assignments",
    "wellness", "medications", "diet_tracker", "running", "disc_golf", "vehicles",
    "social", "settings", "ai_assistant", "financial_plans",
)

# Mirrored from static/module_catalog.js APPS (verified via Node in test_ai_customize.py).
MODULE_CATALOG: dict[str, dict[str, Any]] = {
    "my_day": {"label": "My Day", "group": "core", "locked": False, "subs": ("today", "overview")},
    "overview": {"label": "Finance Dashboard", "group": "core", "locked": True, "subs": ("dashboard", "plans")},
    "transactions": {"label": "Transactions & Bills", "group": "core", "locked": True, "subs": ("ledger", "bills", "import", "detectors")},
    "accounts": {"label": "Accounts & Debts", "group": "core", "locked": True, "subs": ("accounts", "credit")},
    "daily_checkin": {"label": "Daily Check-In", "group": "daily", "locked": False, "subs": ()},
    "calendar": {"label": "Calendar", "group": "daily", "locked": False, "subs": ()},
    "tasks": {"label": "Tasks & Planner", "group": "daily", "locked": False, "subs": ("reminders", "planner", "routines", "upkeep")},
    "shopping": {"label": "Shopping List", "group": "daily", "locked": False, "subs": ()},
    "notes": {"label": "Notes", "group": "daily", "locked": False, "subs": ()},
    "email": {"label": "Mail", "group": "daily", "locked": False, "subs": ()},
    "metrics": {"label": "Metrics & Trends", "group": "money", "locked": False, "subs": ("trends", "money")},
    "investments": {"label": "Investments & Retirement", "group": "money", "locked": False, "subs": ("overview", "stocks", "k401")},
    "goals": {"label": "Budget & Goals", "group": "money", "locked": False, "subs": ()},
    "taxes": {"label": "Taxes", "group": "money", "locked": False, "subs": ("center", "estimator")},
    "work": {"label": "Work & Gigs", "group": "work", "locked": False, "subs": ("overview", "shifts", "gigs", "pay")},
    "school": {"label": "School & Homework", "group": "school", "locked": False, "subs": ("overview", "assignments", "schedule", "classes", "grades", "degree", "study", "costs")},
    "health": {"label": "Health & Wellness", "group": "health", "locked": False, "subs": ("overview", "sleep", "activity", "body", "hydration", "mood", "workouts", "supplements", "contacts", "meds", "cycle", "diet")},
    "running": {"label": "Running", "group": "health", "locked": False, "subs": ("metrics", "activities", "pbs", "shoes", "import")},
    "disc_golf": {"label": "Disc Golf", "group": "health", "locked": False, "subs": ("metrics", "rounds", "pbs", "bag", "courses", "people")},
    "vehicles": {"label": "Vehicles", "group": "vehicles", "locked": False, "subs": ("garage", "maintenance", "records")},
    "social": {"label": "Social", "group": "social", "locked": False, "subs": ("feed", "members", "compare", "boards", "friends", "privacy", "profile")},
    "passwords": {"label": "Passwords", "group": "tools", "locked": False, "subs": ()},
    "file_cabinet": {"label": "File Cabinet", "group": "tools", "locked": False, "subs": ()},
    "ai_assistant": {"label": "AI Assistant", "group": "tools", "locked": False, "subs": ()},
    "household": {"label": "Household & Shared", "group": "tools", "locked": False, "subs": ()},
    "plugins": {"label": "Plugins", "group": "tools", "locked": False, "subs": ()},
    "everything": {"label": "Everything Archive", "group": "tools", "locked": False, "subs": ()},
    "sync": {"label": "Cloud Sync (E2EE)", "group": "system", "locked": False, "subs": ()},
    "lockdown": {"label": "Lockdown Ledger", "group": "system", "locked": False, "subs": ()},
    "notifications": {"label": "Notifications & Autostart", "group": "system", "locked": False, "subs": ()},
    "hub_viewer": {"label": "Personal Hub Viewer", "group": "system", "locked": False, "subs": ()},
    "dev_mode": {"label": "Developer Mode", "group": "system", "locked": False, "subs": ()},
    "legacy_vault": {"label": "Legacy Safe & Vault", "group": "system", "locked": False, "subs": ()},
}

# Modules AI may never turn off or flip via set_modules (security/lockout boundary).
_PROTECTED_MODULES: frozenset[str] = frozenset({"passwords", "file_cabinet", "lockdown", "legacy_vault", "sync"})

GROUP_LABELS: dict[str, str] = {
    "theme": "Theme & Colors",
    "layout": "Layout & Navigation",
    "home": "Home & Start Page",
    "mode": "Mode & Regional",
    "notifications": "Notifications",
    "modules": "Per-Module Preferences",
}


def _spec(key: str, group: str, label: str, typ: str, **kw: Any) -> dict[str, Any]:
    return {"key": key, "group": group, "label": label, "type": typ, "risk": kw.pop("risk", "medium_write"), **kw}


_ENTRIES: list[dict[str, Any]] = [
    # Theme & colors
    _spec("theme", "theme", "Theme preset", "enum", allowed=THEME_PRESET_IDS),
    _spec("theme_mode", "theme", "Light or dark mode", "enum", allowed=("light", "dark", "system")),
    _spec("theme_font_family", "theme", "Font family", "enum", allowed=("system", "inter", "mono", "serif", "rounded", "segoe", "tahoma", "georgia")),
    _spec("theme_density", "theme", "Spacing density", "enum", allowed=("compact", "normal", "cozy", "comfortable", "spacious")),
    _spec("theme_btn_shape", "theme", "Button shape", "enum", allowed=("pill", "squircle", "rounded", "sharp", "square")),
    _spec("theme_border_style", "theme", "Border style", "enum", allowed=("subtle", "crisp", "bold", "none", "glow", "3d")),
    _spec("theme_card_radius", "theme", "Card corner radius (px)", "range", min=0, max=32),
    _spec("theme_blur_strength", "theme", "Glass blur strength (px)", "range", min=0, max=40),
    _spec("ui_font_scale", "theme", "Text size scale (%)", "range", min=80, max=140),
    _spec("theme_custom_bg", "theme", "Custom background color", "hex"),
    _spec("theme_custom_surface", "theme", "Custom card surface color", "hex"),
    _spec("theme_custom_text", "theme", "Custom text color", "hex"),
    _spec("theme_custom_accent", "theme", "Custom accent color", "hex"),
    _spec("theme_custom_danger", "theme", "Custom danger color", "hex"),
    _spec("theme_custom_border", "theme", "Custom border color", "hex"),
    _spec("theme_sync_enabled", "theme", "Sync theme across devices", "bool"),
    _spec("ui_high_contrast_focus", "theme", "High-contrast focus outlines", "bool"),
    _spec("ui_reduce_motion", "theme", "Reduce motion", "bool"),

    # Layout & navigation
    _spec("layout_mode", "layout", "Navigation layout", "enum", allowed=LAYOUT_MODE_IDS),
    _spec("default_start_view", "layout", "Start page", "enum", allowed=SAFE_VIEW_IDS),
    _spec("sidebar_order_json", "layout", "Sidebar item order", "json"),
    _spec("sidebar_subtabs_json", "layout", "Sidebar sub-tab settings", "json"),
    _spec("sidebar_hidden_json", "layout", "Hidden sidebar items", "json"),
    _spec("ui_show_category_bar", "layout", "Show top category bar", "bool"),
    _spec("ui_show_global_search", "layout", "Show global search", "bool"),
    _spec("ui_show_footer_privacy", "layout", "Show privacy footer badge", "bool"),
    _spec("ui_show_footer_backup", "layout", "Show backup footer badge", "bool"),
    _spec("ui_show_add_btn", "layout", "Show + Add Entry button", "bool"),
    _spec("ui_show_import_btn", "layout", "Show Import button", "bool"),
    _spec("ui_show_mode_toggle", "layout", "Show mode toggle in topbar", "bool"),
    _spec("ui_show_theme_cycle_btn", "layout", "Show light/dark button", "bool"),
    _spec("ui_show_themes_btn", "layout", "Show Themes shortcut button", "bool"),
    _spec("ui_show_subtitle", "layout", "Show page subtitle", "bool"),
    _spec("ui_show_nav_sections", "layout", "Show sidebar section headings", "bool"),
    _spec("ui_show_nav_zones", "layout", "Show sidebar zone dividers", "bool"),

    # Home screen
    _spec("ui_show_simple_greeting", "home", "Show greeting on Home", "bool"),
    _spec("ui_simple_hide_charts", "home", "Hide charts in Simple mode", "bool"),
    _spec("ui_simple_hints", "home", "Show beginner hints", "bool"),
    _spec("simple_hidden_apps", "home", "Hidden Home apps list", "str"),
    _spec("my_day_remind_spark", "home", "Remind about gig log on My Day", "bool"),
    _spec("my_day_spark_schedule", "home", "Gig reminder day", "enum", allowed=("daily", "monday", "friday", "saturday", "sunday", "off")),

    # Mode & regional
    _spec("mode", "mode", "Experience depth mode", "enum", allowed=("simple", "basic", "advanced", "analyst")),
    _spec("currency", "mode", "Currency code", "enum", allowed=("USD", "EUR", "GBP", "CAD", "AUD", "JPY", "CHF", "MXN")),
    _spec("date_format", "mode", "Date format", "enum", allowed=("YYYY-MM-DD", "MM/DD/YYYY", "DD/MM/YYYY")),

    # Notifications
    _spec("notif_enabled", "notifications", "Enable notifications", "bool"),
    _spec("notif_bills", "notifications", "Bill notifications", "bool"),
    _spec("notif_bills_lead_days", "notifications", "Bill reminder lead days", "range", min=0, max=30),
    _spec("notif_assignments", "notifications", "Assignment notifications", "bool"),
    _spec("notif_reminders", "notifications", "Reminder notifications", "bool"),
    _spec("notif_checkin", "notifications", "Check-in notifications", "bool"),
    _spec("notif_gig", "notifications", "Gig notifications", "bool"),
    _spec("notif_routines", "notifications", "Routine notifications", "bool"),
    _spec("notif_workouts", "notifications", "Workout notifications", "bool"),
    _spec("notif_shopping", "notifications", "Shopping notifications", "bool"),
    _spec("notif_vehicles", "notifications", "Vehicle notifications", "bool"),
    _spec("notif_contact_lenses", "notifications", "Contact lens notifications", "bool"),
    _spec("notif_spark_odo", "notifications", "Gig odometer notifications", "bool"),
    _spec("notif_quiet_start", "notifications", "Quiet hours start (HH:MM)", "str"),
    _spec("notif_quiet_end", "notifications", "Quiet hours end (HH:MM)", "str"),
    _spec("notif_check_interval_mins", "notifications", "Notification check interval (mins)", "range", min=5, max=240),

    # Per-module non-secret preferences
    _spec("checkin_schedule", "modules", "Check-in schedule", "enum", allowed=("morning", "midday", "evening", "both", "off")),
    _spec("checkin_reminder_time", "modules", "Check-in reminder time", "str"),
    _spec("checkin_morning_time", "modules", "Morning check-in time", "str"),
    _spec("checkin_midday_time", "modules", "Midday check-in time", "str"),
    _spec("checkin_sleep_goal_hrs", "modules", "Sleep goal (hours)", "float", min=1.0, max=16.0),
    _spec("checkin_steps_goal", "modules", "Daily steps goal", "range", min=500, max=50000),
    _spec("checkin_water_goal_oz", "modules", "Daily water goal (oz)", "range", min=8, max=300),
    _spec("checkin_auto_meds", "modules", "Auto-show meds in check-in", "bool"),
    _spec("checkin_show_tx_adder", "modules", "Show quick expense adder in check-in", "bool"),
    _spec("dg_auto_import_courses", "modules", "Disc golf auto-import courses", "bool"),
    _spec("dg_basket_pin_check", "modules", "Disc golf basket pin check", "bool"),
    _spec("dg_flight_helper_enabled", "modules", "Disc golf flight helper", "bool"),
    _spec("dg_gps_enabled", "modules", "Disc golf GPS tracking", "bool"),
    _spec("dg_live_essentials", "modules", "Disc golf essentials view", "bool"),
    _spec("dg_round_pins_to_course", "modules", "Disc golf save round pins to course", "enum", allowed=("ask", "always", "never")),
    _spec("dg_throw_style", "modules", "Disc golf default throw style", "enum", allowed=("rhbh", "rhfh", "lhbh", "lhfh")),
    _spec("wellness_hydration_enabled", "modules", "Track hydration", "bool"),
    _spec("wellness_mood_enabled", "modules", "Track mood & energy", "bool"),
    _spec("wellness_sleep_enabled", "modules", "Track sleep", "bool"),
    _spec("wellness_steps_enabled", "modules", "Track steps & activity", "bool"),
    _spec("wellness_supplements_enabled", "modules", "Track supplements", "bool"),
    _spec("wellness_weight_enabled", "modules", "Track body & weight", "bool"),
    _spec("school_layout", "modules", "School page layout", "enum", allowed=("auto", "compact", "expanded")),
    _spec("school_sem_notify_enabled", "modules", "Semester reminder notifications", "bool"),
    _spec("school_sem_notify_days_before", "modules", "Semester reminder lead days", "range", min=1, max=90),
    _spec("school_sem_notify_time", "modules", "Semester reminder time", "str"),
    _spec("chart_show_grid", "modules", "Show chart grid lines", "bool"),
    _spec("chart_show_points", "modules", "Show chart data points", "bool"),
    _spec("chart_smooth_lines", "modules", "Smooth chart lines", "bool"),
    _spec("chart_type_cashflow", "modules", "Cashflow chart type", "enum", allowed=("bar", "line", "area")),
    _spec("chart_type_credit", "modules", "Credit chart type", "enum", allowed=("bar", "line", "area")),
    _spec("chart_type_disc_golf", "modules", "Disc golf chart type", "enum", allowed=("bar", "line", "area")),
    _spec("chart_type_running_mileage", "modules", "Running mileage chart type", "enum", allowed=("bar", "line", "area")),
    _spec("chart_type_running_pace", "modules", "Running pace chart type", "enum", allowed=("bar", "line", "area")),
    _spec("chart_type_subs_forecast", "modules", "Bills forecast chart type", "enum", allowed=("bar", "line", "area")),
    _spec("chart_type_wellness_minutes", "modules", "Wellness minutes chart type", "enum", allowed=("bar", "line", "area")),
    _spec("rem_show_appointments", "modules", "Show appointments in Reminders", "bool"),
    _spec("rem_show_assignments", "modules", "Show assignments in Reminders", "bool"),
    _spec("rem_show_bills", "modules", "Show bills in Reminders", "bool"),
    _spec("rem_show_calendar", "modules", "Show calendar in Reminders", "bool"),
    _spec("rem_show_contact_lenses", "modules", "Show contact lenses in Reminders", "bool"),
    _spec("rem_show_goals", "modules", "Show goals in Reminders", "bool"),
    _spec("rem_show_shifts", "modules", "Show shifts in Reminders", "bool"),
    _spec("rem_show_spark_odo", "modules", "Show gig odometer in Reminders", "bool"),
    _spec("rem_show_subscriptions", "modules", "Show subscriptions in Reminders", "bool"),
    _spec("rem_show_upkeep", "modules", "Show upkeep in Reminders", "bool"),
    _spec("rem_show_vehicles", "modules", "Show vehicles in Reminders", "bool"),
    _spec("exp_smart_detectors_enabled", "modules", "Smart detectors", "bool"),
    _spec("exp_auto_loan_payment_enabled", "modules", "Auto loan payment recognition", "bool"),
    _spec("exp_quick_links_enabled", "modules", "Quick links feature", "bool"),
    _spec("exp_auto_alert_reminders", "modules", "Auto-create alert reminders", "bool"),
    _spec("exp_auto_categorize_on_sync", "modules", "Auto-categorize on bank sync", "bool"),
    _spec("exp_auto_track_bills", "modules", "Auto-track bills", "bool"),
    _spec("exp_dup_auto_mode", "modules", "Duplicate handling mode", "enum", allowed=("off", "review", "auto")),
    _spec("auto_update_check_10m", "modules", "Auto-check updates every 10 min", "bool"),
    _spec("auto_backup_enabled", "modules", "Automatic offline backups", "bool"),
    _spec("auto_backup_interval_hours", "modules", "Auto-backup interval (hours)", "range", min=1, max=168),
    _spec("auto_backup_keep_count", "modules", "Auto-backup keep count", "range", min=1, max=100),
]

SETTINGS_CATALOG: dict[str, dict[str, Any]] = {e["key"]: e for e in _ENTRIES}
SAFE_AI_MUTABLE_SETTINGS: frozenset[str] = frozenset(SETTINGS_CATALOG.keys())

# Full-Control non-destructive tasks backed by the app's existing functions / client hooks.
TASKS: dict[str, dict[str, Any]] = {
    "bank_sync": {"label": "Sync bank accounts (Plaid/Teller)", "tier": "medium_write", "client": False},
    "server_sync": {"label": "Sync with LifeLedger server", "tier": "medium_write", "client": True},
    "detector_scan": {"label": "Run duplicate & smart detector scan", "tier": "medium_write", "client": False},
    "refresh_prices": {"label": "Refresh investment prices", "tier": "low_write", "client": False},
    "run_backup": {"label": "Create a full backup now", "tier": "low_write", "client": False},
    "open_view": {"label": "Open a screen in LifeLedger", "tier": "low_write", "client": True},
}


def suggest_keys(unknown_key: str) -> list[str]:
    return difflib.get_close_matches(str(unknown_key or ""), sorted(SETTINGS_CATALOG.keys()), n=3, cutoff=0.45)


def validate_setting(key: str, value: Any) -> tuple[bool, str, str]:
    """Return (ok, normalized_str_value, error_message)."""
    k = str(key or "").strip()
    if ai_safety.is_secret_setting_key(k):
        return False, "", f"Setting '{k}' is protected by the safety boundary."
    spec = SETTINGS_CATALOG.get(k)
    if not spec:
        hints = suggest_keys(k)
        msg = f"Unknown or non-mutable setting '{k}'."
        if hints:
            msg += f" Did you mean: {', '.join(hints)}?"
        return False, "", msg

    typ = spec["type"]
    if typ == "bool":
        if isinstance(value, bool):
            return True, ("true" if value else "false"), ""
        sv = str(value).strip().lower()
        if sv in ("true", "1", "yes", "on"):
            return True, "true", ""
        if sv in ("false", "0", "no", "off"):
            return True, "false", ""
        return False, "", f"Setting '{k}' expects true/false."
    if typ == "enum":
        sv = str(value or "").strip()
        allowed = tuple(str(x) for x in spec.get("allowed") or ())
        if sv in allowed:
            return True, sv, ""
        # Case-insensitive fallback for enums like currency
        for a in allowed:
            if a.lower() == sv.lower():
                return True, a, ""
        return False, "", f"Invalid value '{sv}' for '{k}'. Allowed: {', '.join(allowed[:12])}"
    if typ in ("int", "range"):
        try:
            iv = int(float(value))
        except (TypeError, ValueError):
            return False, "", f"Setting '{k}' expects an integer."
        lo, hi = spec.get("min"), spec.get("max")
        if lo is not None and iv < int(lo):
            return False, "", f"Setting '{k}' must be >= {lo}."
        if hi is not None and iv > int(hi):
            return False, "", f"Setting '{k}' must be <= {hi}."
        return True, str(iv), ""
    if typ == "float":
        try:
            fv = float(value)
        except (TypeError, ValueError):
            return False, "", f"Setting '{k}' expects a number."
        lo, hi = spec.get("min"), spec.get("max")
        if lo is not None and fv < float(lo):
            return False, "", f"Setting '{k}' must be >= {lo}."
        if hi is not None and fv > float(hi):
            return False, "", f"Setting '{k}' must be <= {hi}."
        return True, str(round(fv, 2)), ""
    if typ == "hex":
        sv = str(value or "").strip().lower()
        if not _HEX_RE.match(sv):
            return False, "", f"Setting '{k}' expects a 6-digit hex color like #0b0f14."
        return True, sv, ""
    if typ == "json":
        if isinstance(value, (dict, list)):
            return True, json.dumps(value), ""
        sv = str(value or "").strip()
        try:
            parsed = json.loads(sv)
            if not isinstance(parsed, (dict, list)):
                raise ValueError("not obj/list")
            return True, json.dumps(parsed), ""
        except Exception:
            return False, "", f"Setting '{k}' expects valid JSON."
    # str
    sv = str(value if value is not None else "").strip()[:240]
    if k.endswith("_time") or k in ("notif_quiet_start", "notif_quiet_end"):
        if sv and not _TIME_RE.match(sv):
            return False, "", f"Setting '{k}' expects HH:MM (24-hour time)."
    return True, sv, ""


def _rel_luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    vals = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        vals.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def contrast_ratio(hex_a: str, hex_b: str) -> float:
    la, lb = _rel_luminance(hex_a), _rel_luminance(hex_b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


_COLOR_MAP = {
    "bg": "theme_custom_bg",
    "surface": "theme_custom_surface",
    "text": "theme_custom_text",
    "accent": "theme_custom_accent",
    "danger": "theme_custom_danger",
    "border": "theme_custom_border",
}


def validate_theme_payload(payload: dict[str, Any], current_settings: dict[str, str] | None = None) -> tuple[bool, dict[str, str], str]:
    """Validate set_theme({preset?, mode?, colors?}) -> (ok, flat_settings_updates, error)."""
    cur = current_settings or {}
    updates: dict[str, str] = {}
    preset = payload.get("preset")
    mode = payload.get("mode")
    colors = payload.get("colors")

    if preset is not None and str(preset).strip() != "":
        ok, norm, err = validate_setting("theme", preset)
        if not ok:
            return False, {}, err
        updates["theme"] = norm
    if mode is not None and str(mode).strip() != "":
        ok, norm, err = validate_setting("theme_mode", mode)
        if not ok:
            return False, {}, err
        updates["theme_mode"] = norm
    if isinstance(colors, dict) and colors:
        for ck, cv in colors.items():
            skey = _COLOR_MAP.get(str(ck).strip().lower(), str(ck).strip())
            if skey not in _COLOR_MAP.values():
                return False, {}, f"Unknown theme color '{ck}'. Allowed: {', '.join(_COLOR_MAP.keys())}"
            ok, norm, err = validate_setting(skey, cv)
            if not ok:
                return False, {}, err
            updates[skey] = norm
        updates.setdefault("theme", "custom")
        # Contrast check between text and bg/surface
        fg = updates.get("theme_custom_text") or cur.get("theme_custom_text") or "#f3f6fa"
        bg = updates.get("theme_custom_bg") or cur.get("theme_custom_bg") or "#0b0f14"
        surf = updates.get("theme_custom_surface") or cur.get("theme_custom_surface") or "#141a22"
        if _HEX_RE.match(fg) and _HEX_RE.match(bg) and contrast_ratio(fg, bg) < 3.0:
            return False, {}, f"Low contrast between text ({fg}) and background ({bg}): {contrast_ratio(fg, bg):.2f}:1 (min 3.0:1)."
        if _HEX_RE.match(fg) and _HEX_RE.match(surf) and contrast_ratio(fg, surf) < 3.0:
            return False, {}, f"Low contrast between text ({fg}) and surface ({surf}): {contrast_ratio(fg, surf):.2f}:1 (min 3.0:1)."

    if not updates:
        return False, {}, "Provide a theme `preset`, `mode`, or `colors` dict."
    return True, updates, ""


def _parse_module_ref(raw: Any) -> tuple[str, str]:
    s = str(raw or "").strip().lower()
    if "." in s:
        app, sub = s.split(".", 1)
        return app.strip(), sub.strip()
    return s, ""


def validate_modules_payload(payload: dict[str, Any]) -> tuple[bool, dict[str, list[str]], str]:
    """Validate set_modules({on:[], off:[]}) against MODULE_CATALOG (applied in browser)."""
    on_raw = payload.get("on") if isinstance(payload.get("on"), list) else []
    off_raw = payload.get("off") if isinstance(payload.get("off"), list) else []
    cleaned_on: list[str] = []
    cleaned_off: list[str] = []
    for target, raw_list in ((cleaned_on, on_raw), (cleaned_off, off_raw)):
        for item in raw_list:
            app, sub = _parse_module_ref(item)
            meta = MODULE_CATALOG.get(app)
            if not meta:
                hints = difflib.get_close_matches(app, sorted(MODULE_CATALOG.keys()), n=3, cutoff=0.45)
                hint_txt = f" Did you mean: {', '.join(hints)}?" if hints else ""
                return False, {}, f"Unknown module '{item}'.{hint_txt}"
            if app in _PROTECTED_MODULES:
                return False, {}, f"Module '{app}' is protected and cannot be toggled by AI."
            if not sub and target is cleaned_off and meta["locked"]:
                return False, {}, f"Module '{app}' is core and always stays on."
            if sub and sub not in meta["subs"]:
                return False, {}, f"Unknown sub-tab '{sub}' for module '{app}'. Valid: {', '.join(meta['subs']) or '(none)'}"
            ref = f"{app}.{sub}" if sub else app
            if ref not in target:
                target.append(ref)
    if not cleaned_on and not cleaned_off:
        return False, {}, "Provide module keys in `on` and/or `off`."
    return True, {"on": cleaned_on, "off": cleaned_off}, ""


def validate_task_payload(payload: dict[str, Any]) -> tuple[bool, dict[str, Any], str]:
    task = str(payload.get("task") or "").strip().lower()
    if task not in TASKS:
        return False, {}, f"Unknown task '{task}'. Allowed: {', '.join(sorted(TASKS.keys()))}"
    out: dict[str, Any] = {"task": task}
    if task == "open_view":
        view = str(payload.get("view") or "").strip().lower()
        if view not in SAFE_VIEW_IDS:
            hints = difflib.get_close_matches(view, list(SAFE_VIEW_IDS), n=3, cutoff=0.45)
            hint_txt = f" Did you mean: {', '.join(hints)}?" if hints else ""
            return False, {}, f"Unknown or unsupported view '{view}'.{hint_txt}"
        out["view"] = view
    return True, out, ""


def get_preferences(settings: dict[str, str], group: str = "") -> dict[str, Any]:
    """Return labeled current preference values (optionally filtered by group)."""
    g = str(group or "").strip().lower()
    groups: dict[str, dict[str, Any]] = {}
    for entry in _ENTRIES:
        if g and g not in ("all", "themes", "modules") and entry["group"] != g:
            continue
        if g == "themes" and entry["group"] != "theme":
            continue
        if g == "modules" and entry["group"] != "modules":
            continue
        grp = entry["group"]
        bucket = groups.setdefault(grp, {"label": GROUP_LABELS.get(grp, grp.title()), "settings": {}})
        item: dict[str, Any] = {
            "label": entry["label"],
            "value": settings.get(entry["key"], ""),
            "type": entry["type"],
        }
        if entry.get("allowed"):
            item["allowed"] = list(entry["allowed"])
        bucket["settings"][entry["key"]] = item

    out: dict[str, Any] = {"groups": groups}
    if not g or g in ("all", "themes", "theme"):
        out["theme_presets"] = list(THEME_PRESET_IDS)
    if not g or g in ("all", "modules", "layout"):
        dis = {x.strip() for x in str(settings.get("disabled_sections") or "").split(",") if x.strip()}
        out["modules"] = [
            {
                "key": k,
                "label": v["label"],
                "group": v["group"],
                "locked": v["locked"],
                "protected": k in _PROTECTED_MODULES,
                "subs": list(v["subs"]),
                "currently_disabled": k in dis,
            }
            for k, v in MODULE_CATALOG.items()
            if k not in _PROTECTED_MODULES
        ]
    out["tasks"] = {k: {"label": v["label"], "tier": v["tier"]} for k, v in TASKS.items()}
    return out


def execute_backend_task(conn: Any, task: str) -> dict[str, Any]:
    """Run an existing non-destructive backend task (no parallel implementations)."""
    if task == "run_backup":
        from .auto_backup import run_auto_backup
        return run_auto_backup(reason="ai-requested", force=True)
    if task == "detector_scan":
        from .dup_automation import run_post_sync_automations
        return run_post_sync_automations(conn, "manual")
    if task == "refresh_prices":
        from .investments import refresh_daily_prices
        return refresh_daily_prices(conn, force=True)
    if task == "bank_sync":
        out: dict[str, Any] = {"ok": True, "plaid": None, "teller": None}
        try:
            from .plaid_sync import get_plaid_config, sync_all_plaid
            if get_plaid_config().get("configured"):
                out["plaid"] = sync_all_plaid(conn)
        except Exception as exc:
            out["plaid"] = {"ok": False, "error": str(exc)[:180]}
        try:
            from .teller_sync import get_teller_config, sync_all_enabled
            if get_teller_config().get("configured"):
                out["teller"] = sync_all_enabled(conn, force=True)
        except Exception as exc:
            out["teller"] = {"ok": False, "error": str(exc)[:180]}
        return out
    raise ValueError(f"Task '{task}' is not a backend task.")
