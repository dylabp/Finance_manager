"""Shared presets & scheduling helpers for multi-platform gig work (Spark as a preset)."""

from __future__ import annotations

import datetime as dt
import json
from typing import Any

# Day indices follow JS/human convention: 0=Sun, 1=Mon, 2=Tue, 3=Wed, 4=Thu, 5=Fri, 6=Sat
DAY_NAMES = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
ICS_DAYS = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"]

GIG_PLATFORM_CATALOG: list[dict[str, Any]] = [
    {"id": "spark", "name": "Walmart Spark", "emoji": "⚡", "color": "#0071ce", "default_schedule": "weekly", "weekly_day": 0, "reminder_time": "19:00"},
    {"id": "doordash", "name": "DoorDash", "emoji": "🚗", "color": "#ff3008", "default_schedule": "weekly", "weekly_day": 0, "reminder_time": "20:00"},
    {"id": "instacart", "name": "Instacart", "emoji": "🛒", "color": "#43b02a", "default_schedule": "weekly", "weekly_day": 0, "reminder_time": "19:30"},
    {"id": "uber_eats", "name": "Uber Eats", "emoji": "🍔", "color": "#06c167", "default_schedule": "weekly", "weekly_day": 0, "reminder_time": "20:00"},
    {"id": "uber", "name": "Uber Rideshare", "emoji": "🚘", "color": "#374151", "default_schedule": "weekly", "weekly_day": 0, "reminder_time": "20:00"},
    {"id": "lyft", "name": "Lyft", "emoji": "💗", "color": "#ff00bf", "default_schedule": "weekly", "weekly_day": 0, "reminder_time": "20:00"},
    {"id": "grubhub", "name": "Grubhub", "emoji": "🥡", "color": "#f63440", "default_schedule": "weekly", "weekly_day": 0, "reminder_time": "20:00"},
    {"id": "amazon_flex", "name": "Amazon Flex", "emoji": "📦", "color": "#ff9900", "default_schedule": "weekly", "weekly_day": 0, "reminder_time": "19:00"},
    {"id": "shipt", "name": "Shipt", "emoji": "🛍", "color": "#00a86b", "default_schedule": "weekly", "weekly_day": 0, "reminder_time": "19:30"},
    {"id": "stride", "name": "Stride Mileage", "emoji": "🛣", "color": "#0ea5e9", "default_schedule": "weekly", "weekly_day": 0, "reminder_time": "19:00"},
]

GIG_PRESET_PACKS: dict[str, dict[str, Any]] = {
    "spark_only": {"label": "Walmart Spark Only (Default)", "platforms": ["spark"]},
    "food_delivery": {"label": "Food Delivery (DoorDash + Uber Eats + Grubhub)", "platforms": ["doordash", "uber_eats", "grubhub"]},
    "grocery_delivery": {"label": "Grocery (Spark + Instacart + Shipt)", "platforms": ["spark", "instacart", "shipt"]},
    "rideshare": {"label": "Rideshare (Uber + Lyft)", "platforms": ["uber", "lyft"]},
    "multi_app": {"label": "Full Multi-App (Spark + DoorDash + Instacart + Uber Eats + Stride)", "platforms": ["spark", "doordash", "instacart", "uber_eats", "stride"]},
    "none": {"label": "Off / None", "platforms": []},
}


def default_gig_platforms() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p in GIG_PLATFORM_CATALOG:
        out.append({
            "id": p["id"],
            "name": p["name"],
            "emoji": p["emoji"],
            "color": p["color"],
            "enabled": p["id"] == "spark",
            "schedule": p["default_schedule"],
            "weekly_day": int(p["weekly_day"]),  # 0 = Sunday
            "custom_days": [0, 5, 6],
            "reminder_time": p["reminder_time"],
            "track_miles": True,
            "track_pay": True,
            "track_tips": True,
            "track_hours": True,
            "track_trips": True,
            "is_custom": False,
        })
    return out


def load_gig_platforms(settings: dict[str, str]) -> list[dict[str, Any]]:
    raw = str(settings.get("gig_platforms_json") or "").strip()
    if not raw:
        platforms = default_gig_platforms()
        # Honor legacy my_day_spark_schedule / my_day_remind_spark settings smoothly
        legacy_on = str(settings.get("my_day_remind_spark", "true")).lower() not in ("false", "0", "off", "no")
        legacy_sched = str(settings.get("my_day_spark_schedule", "sunday")).lower()
        for p in platforms:
            if p["id"] == "spark":
                if not legacy_on or legacy_sched == "off":
                    p["schedule"] = "off"
                elif legacy_sched == "daily":
                    p["schedule"] = "daily"
                elif legacy_sched == "friday":
                    p["schedule"] = "custom_days"
                    p["custom_days"] = [5, 6, 0]
                else:
                    p["schedule"] = "weekly"
                    p["weekly_day"] = 0  # Sunday
        return platforms
    try:
        parsed = json.loads(raw)
        if not isinstance(parsed, list):
            return default_gig_platforms()
        cleaned: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in parsed:
            if not isinstance(item, dict) or not item.get("id"):
                continue
            pid = str(item["id"]).strip().lower()[:40]
            if not pid or pid in seen:
                continue
            seen.add(pid)
            sched = str(item.get("schedule") or "weekly").lower()
            if sched not in ("daily", "weekly", "custom_days", "off"):
                sched = "weekly"
            c_days = [int(d) for d in (item.get("custom_days") or []) if str(d).isdigit() and 0 <= int(d) <= 6]
            cleaned.append({
                "id": pid,
                "name": str(item.get("name") or pid.replace("_", " ").title()).strip()[:48],
                "emoji": str(item.get("emoji") or "🚗").strip()[:6],
                "color": str(item.get("color") or "#0ea5e9").strip()[:20],
                "enabled": bool(item.get("enabled")),
                "schedule": sched,
                "weekly_day": max(0, min(6, int(item.get("weekly_day", 0) or 0))),
                "custom_days": sorted(set(c_days)) or [0],
                "reminder_time": str(item.get("reminder_time") or "19:00")[:5],
                "track_miles": bool(item.get("track_miles", True)),
                "track_pay": bool(item.get("track_pay", True)),
                "track_tips": bool(item.get("track_tips", True)),
                "track_hours": bool(item.get("track_hours", True)),
                "track_trips": bool(item.get("track_trips", True)),
                "is_custom": bool(item.get("is_custom", False)),
            })
        return cleaned or default_gig_platforms()
    except Exception:
        return default_gig_platforms()


def platform_name_map(settings: dict[str, str]) -> dict[str, str]:
    return {p["id"]: p["name"] for p in load_gig_platforms(settings)}


def js_weekday(date_obj: dt.date) -> int:
    """Return 0=Sun..6=Sat matching JS Date.getDay()."""
    return (date_obj.weekday() + 1) % 7


def is_platform_due_on_date(platform: dict[str, Any], date_obj: dt.date) -> bool:
    if not platform.get("enabled"):
        return False
    sched = str(platform.get("schedule") or "off").lower()
    if sched == "off":
        return False
    if sched == "daily":
        return True
    wd = js_weekday(date_obj)
    if sched == "weekly":
        return wd == int(platform.get("weekly_day", 0) or 0)
    if sched == "custom_days":
        days = platform.get("custom_days") or []
        return wd in [int(d) for d in days]
    return False
