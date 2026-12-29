"""Shared presets & scheduling helpers for multi-platform gig work (Spark as a preset)."""

from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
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


_PLATFORM_DEPOSIT_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("uber_eats", ("uber eats", "ubereats")),
    ("doordash", ("doordash", "door dash", "dasher")),
    ("instacart", ("instacart", "maplebear")),
    ("amazon_flex", ("amazon flex", "amzn flex")),
    ("grubhub", ("grubhub", "grub hub")),
    ("shipt", ("shipt",)),
    ("lyft", ("lyft",)),
    ("uber", ("uber technologies", "uber bv", "uber trip", "uber")),
    ("spark", ("walmart spark", "delivery drivers inc", "delivery drivers", "ddi ", "onepay", "one pay", "one finance", "branch app", "branch messenger", "spark driver", "spark payout", "spark")),
]

_GENERIC_DEPOSIT_WORDS = ("direct deposit", "ach deposit", "ach credit", "instant pay", "deposit", "payroll", "payout", "walmart", "ddi", "branch", "onepay", "one pay")


def _parse_disabled_sections(settings: dict[str, str]) -> set[str]:
    raw = str(settings.get("disabled_sections") or "")
    return {x.strip().lower() for x in raw.split(",") if x.strip()}


def _is_onepay_account(acc: dict[str, Any] | None) -> bool:
    if not acc:
        return False
    hay = f"{acc.get('name') or ''} {acc.get('institution') or ''}".lower()
    return any(k in hay for k in ("onepay", "one pay", "one finance", "spark", "branch"))


def _match_deposit_platform(
    tx: dict[str, Any],
    acc: dict[str, Any] | None,
    enabled_ids: set[str],
    dedicated_acc_id: int | None,
    extra_keywords: list[str],
) -> tuple[str | None, bool]:
    """Return (platform_id, is_onepay_or_instant) for a qualifying incoming deposit."""
    hay = re.sub(r"\s+", " ", f"{tx.get('merchant') or ''} {tx.get('description') or ''} {tx.get('notes') or ''}".lower()).strip()
    is_dedicated = bool(dedicated_acc_id and tx.get("account_id") is not None and int(tx["account_id"]) == int(dedicated_acc_id))
    is_onepay_acc = _is_onepay_account(acc) or is_dedicated
    is_instant_kw = any(k in hay for k in ("onepay", "one pay", "one finance", "branch", "instant"))

    # Ignore clear non-gig deposits (e.g. interest, tax refund, cashback rewards, peer transfers)
    if any(skip in hay for skip in ("interest paid", "interest earned", "dividend", "tax refund", "irs treas", "cash back", "cashback", "reward")):
        return (None, False)

    # 1. Explicit platform keyword match (only for enabled platforms, falling back to 'spark' if spark enabled)
    for pid, kws in _PLATFORM_DEPOSIT_KEYWORDS:
        if pid not in enabled_ids:
            continue
        if any(kw in hay for kw in kws):
            return (pid, bool(is_onepay_acc or is_instant_kw or pid == "spark"))

    # 2. Dedicated Spark/OnePay account with a direct deposit / ACH credit / generic deposit
    if "spark" in enabled_ids and is_onepay_acc:
        if any(gw in hay for gw in _GENERIC_DEPOSIT_WORDS) or is_dedicated:
            return ("spark", True)

    # 3. User-configured extra keywords
    if "spark" in enabled_ids and extra_keywords:
        if any(kw in hay for kw in extra_keywords if len(kw) >= 3):
            return ("spark", bool(is_onepay_acc or is_instant_kw))

    return (None, False)


def reconcile_gig_deposits(
    conn: sqlite3.Connection,
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Auto-recognize Spark / OnePay / gig direct deposits and log them into spark_entries without duplicates."""
    from .db import get_settings

    settings = get_settings(conn)
    disabled = _parse_disabled_sections(settings)
    if "spark" in disabled:
        return {"ok": True, "skipped": True, "reason": "Spark / Gig module is disabled", "logged_count": 0, "total_amount": 0.0, "items": []}
    enabled_raw = str(settings.get("spark_auto_recognize_deposits", "true")).strip().lower()
    if enabled_raw in ("false", "0", "off", "no"):
        return {"ok": True, "skipped": True, "reason": "Spark deposit auto-recognition is turned off", "logged_count": 0, "total_amount": 0.0, "items": []}

    mode = str(settings.get("spark_deposit_mode") or "auto").strip().lower()
    if mode not in ("auto", "daily", "weekly"):
        mode = "auto"
    raw_acc = str(settings.get("spark_deposit_account_id") or "").strip()
    dedicated_acc_id = int(raw_acc) if raw_acc.isdigit() else None
    raw_kws = str(settings.get("spark_deposit_keywords") or "")
    extra_kws = [k.strip().lower() for k in raw_kws.split(",") if k.strip() and len(k.strip()) >= 3]

    platforms = load_gig_platforms(settings)
    enabled_platforms = {p["id"]: p for p in platforms if p.get("enabled")}
    if not enabled_platforms:
        return {"ok": True, "skipped": True, "reason": "No gig platforms enabled", "logged_count": 0, "total_amount": 0.0, "items": []}
    enabled_ids = set(enabled_platforms.keys())

    acc_map = {
        int(r["id"]): dict(r)
        for r in conn.execute("SELECT id, name, institution, type FROM accounts").fetchall()
    }

    existing_rows = conn.execute("SELECT id, platform, week_start, week_end, base_pay, synced_transaction_id, notes FROM spark_entries").fetchall()
    seen_tx_ids: set[int] = set()
    weekly_map: dict[tuple[str, str, str], dict[str, Any]] = {}
    # Weeks the user logged by hand (not created from a bank deposit). A deposit landing inside one of these is the
    # same money, so it must not be counted again.
    manual_ranges: list[tuple[str, str, str]] = []
    for er in existing_rows:
        if "auto-recognized" not in str(er["notes"] or "").lower():
            manual_ranges.append((str(er["platform"] or "spark"), str(er["week_start"] or "")[:10], str(er["week_end"] or "")[:10]))
    skipped_manual = 0
    for er in existing_rows:
        if er["synced_transaction_id"] is not None:
            try:
                seen_tx_ids.add(int(er["synced_transaction_id"]))
            except Exception:
                pass
        for m in re.findall(r"tx#(\d+)", str(er["notes"] or "")):
            seen_tx_ids.add(int(m))
        weekly_map[(str(er["platform"] or "spark"), str(er["week_start"] or "")[:10], str(er["week_end"] or "")[:10])] = dict(er)

    tx_rows = conn.execute(
        """SELECT id, date, amount, type, category, account_id, to_account_id, merchant, description, notes, source, COALESCE(manual_override, 0) AS manual_override
           FROM transactions
           WHERE type IN ('income', 'deposit')
             AND amount > 0
             AND to_account_id IS NULL
             AND COALESCE(is_transfer, 0) = 0
             AND COALESCE(source, '') NOT IN ('spark', 'paystub')
           ORDER BY date ASC, id ASC"""
    ).fetchall()

    logged: list[dict[str, Any]] = []
    total_amt = 0.0
    for r in tx_rows:
        tx = dict(r)
        tid = int(tx["id"])
        if tid in seen_tx_ids:
            continue
        acc = acc_map.get(int(tx["account_id"])) if tx.get("account_id") is not None else None
        # Skip non-cash/liability accounts
        if acc and str(acc.get("type") or "").lower() in ("credit_card", "car_loan", "student_loan", "loan", "pay_in_4", "mortgage"):
            continue
        pid, is_onepay = _match_deposit_platform(tx, acc, enabled_ids, dedicated_acc_id, extra_kws)
        if not pid:
            continue
        p_info = enabled_platforms.get(pid) or {"name": "Walmart Spark", "schedule": "weekly"}
        tx_date_s = str(tx["date"] or "")[:10]
        try:
            tx_d = dt.date.fromisoformat(tx_date_s)
        except Exception:
            continue
        amt = round(abs(float(tx["amount"] or 0.0)), 2)
        if amt <= 0:
            continue
        if any(mp == pid and ms <= tx_date_s <= me for mp, ms, me in manual_ranges):
            skipped_manual += 1
            seen_tx_ids.add(tid)
            continue
        if mode == "daily":
            use_daily = True
        elif mode == "weekly":
            use_daily = False
        else:
            use_daily = bool(is_onepay or str(p_info.get("schedule") or "").lower() == "daily")

        desc_lbl = str(tx.get("merchant") or tx.get("description") or "Deposit").strip()[:80]
        tag = f"tx#{tid}"
        note_line = f"Auto-recognized {p_info.get('name') or pid} deposit ({tag}): {desc_lbl}"
        if use_daily:
            w_start = tx_date_s
            w_end = tx_date_s
        else:
            mon = tx_d - dt.timedelta(days=tx_d.weekday())
            sun = mon + dt.timedelta(days=6)
            w_start = mon.isoformat()
            w_end = sun.isoformat()

        if not dry_run:
            if not use_daily and (pid, w_start, w_end) in weekly_map:
                ex = weekly_map[(pid, w_start, w_end)]
                new_base = round(float(ex["base_pay"] or 0.0) + amt, 2)
                new_notes = f"{(ex.get('notes') or '').strip()}\n{note_line}".strip()
                conn.execute(
                    "UPDATE spark_entries SET base_pay = ?, notes = ?, deposit_account_id = COALESCE(deposit_account_id, ?) WHERE id = ?",
                    (new_base, new_notes, tx.get("account_id"), int(ex["id"])),
                )
                ex["base_pay"] = new_base
                ex["notes"] = new_notes
            else:
                cur = conn.execute(
                    """INSERT INTO spark_entries (
                        platform, week_start, week_end, base_pay, tips, incentives,
                        mileage, hours_worked, trips_count, gas_expense, other_expenses,
                        deposit_account_id, synced_transaction_id, notes, is_demo
                    ) VALUES (?, ?, ?, ?, 0, 0, 0, 0, 0, 0, 0, ?, ?, ?, 0)""",
                    (pid, w_start, w_end, amt, tx.get("account_id"), tid, note_line),
                )
                if not use_daily:
                    weekly_map[(pid, w_start, w_end)] = {"id": cur.lastrowid, "base_pay": amt, "notes": note_line}
            # Cleanly categorize uncategorized deposit if not manually overridden
            if int(tx.get("manual_override") or 0) == 0 and str(tx.get("category") or "").strip().lower() in ("", "other", "uncategorized", "income", "deposit"):
                cat_lbl = "Walmart Spark" if pid == "spark" else str(p_info.get("name") or "Gig Income")
                conn.execute("UPDATE transactions SET category = ? WHERE id = ?", (cat_lbl, tid))

        seen_tx_ids.add(tid)
        total_amt += amt
        logged.append({
            "transaction_id": tid,
            "platform": pid,
            "platform_name": p_info.get("name") or pid,
            "date": tx_date_s,
            "week_start": w_start,
            "week_end": w_end,
            "mode": "daily" if use_daily else "weekly",
            "amount": amt,
            "merchant": desc_lbl,
        })

    if logged and not dry_run:
        conn.commit()
    return {
        "ok": True,
        "skipped": False,
        "mode": mode,
        "logged_count": len(logged),
        "total_amount": round(total_amt, 2),
        "skipped_already_logged": skipped_manual,
        "items": logged,
    }


def _is_auto_entry(row: dict[str, Any]) -> bool:
    return "auto-recognized" in str(row.get("notes") or "").lower()


def find_duplicate_gig_entries(conn: sqlite3.Connection, *, remove: bool = False) -> dict[str, Any]:
    """Auto-recognized Spark/gig rows that are counted as pay but are not (or are counted twice).

    Two reasons, each reported per item (`reason`):
      * ``transfer``: the bank transaction behind the row is a transfer leg (e.g. money you withdrew from OnePay into your
        bank), or is no longer an income deposit. That is your own money moving, not pay.
      * ``overlaps_hand_logged_week``: the row sits inside a week you also entered by hand (same money twice).
    Only rows created by deposit recognition are ever changed (a merged weekly row only loses the bad deposits' share).
    Hand-logged entries and the bank transactions themselves are never touched.
    """
    rows = [dict(r) for r in conn.execute(
        "SELECT id, platform, week_start, week_end, base_pay, tips, incentives, synced_transaction_id, notes FROM spark_entries WHERE COALESCE(is_demo, 0) = 0"
    ).fetchall()]
    manual = [r for r in rows if not _is_auto_entry(r)]
    tx_info: dict[int, dict[str, Any]] = {}
    for tr in conn.execute("SELECT id, type, amount, is_transfer, merchant, description FROM transactions").fetchall():
        tx_info[int(tr["id"])] = dict(tr)

    def _not_pay(tid: int) -> bool:
        t = tx_info.get(tid)
        if not t:
            return False
        return bool(int(t.get("is_transfer") or 0)) or str(t.get("type") or "").lower() not in ("income", "deposit")

    def _amt(r: dict[str, Any]) -> float:
        return round(float(r["base_pay"] or 0) + float(r["tips"] or 0) + float(r["incentives"] or 0), 2)

    items: list[dict[str, Any]] = []
    plans: list[tuple[str, dict[str, Any], float, list[int]]] = []  # (action, row, new_base, bad_tx_ids)
    for r in rows:
        if not _is_auto_entry(r):
            continue
        ws, we = str(r["week_start"])[:10], str(r["week_end"])[:10]
        tags = [int(m) for m in re.findall(r"tx#(\d+)", str(r["notes"] or ""))]
        if not tags and r.get("synced_transaction_id") is not None:
            try:
                tags = [int(r["synced_transaction_id"])]
            except Exception:
                tags = []
        bad = [t for t in dict.fromkeys(tags) if _not_pay(t)]
        base = {"id": r["id"], "platform": r["platform"], "week_start": ws, "week_end": we}
        if bad:
            bad_amt = round(sum(float(tx_info[t]["amount"] or 0) for t in bad), 2)
            desc = str(tx_info[bad[0]].get("merchant") or tx_info[bad[0]].get("description") or "")[:80]
            if len(bad) >= len(set(tags)) or bad_amt >= float(r["base_pay"] or 0) - 0.005:
                items.append({**base, "reason": "transfer", "amount": _amt(r), "description": desc})
                plans.append(("delete", r, 0.0, bad))
            else:
                items.append({**base, "reason": "transfer", "amount": bad_amt, "description": desc})
                plans.append(("reduce", r, round(float(r["base_pay"] or 0) - bad_amt, 2), bad))
            continue
        if any(m["platform"] == r["platform"] and str(m["week_start"])[:10] <= ws and we <= str(m["week_end"])[:10] for m in manual):
            items.append({**base, "reason": "overlaps_hand_logged_week", "amount": _amt(r), "description": ""})
            plans.append(("delete", r, 0.0, []))

    if remove and plans:
        for action, r, new_base, bad in plans:
            if action == "delete":
                conn.execute("DELETE FROM spark_entries WHERE id = ?", (int(r["id"]),))
            else:
                kept = [ln for ln in str(r["notes"] or "").split("\n") if not any(f"tx#{t}" in ln for t in bad)]
                conn.execute("UPDATE spark_entries SET base_pay = ?, notes = ? WHERE id = ?", (new_base, "\n".join(kept), int(r["id"])))
        conn.commit()
    transfer_items = [i for i in items if i["reason"] == "transfer"]
    return {
        "ok": True,
        "removed": bool(remove and plans),
        "count": len(items),
        "total_amount": round(sum(i["amount"] for i in items), 2),
        "transfer_count": len(transfer_items),
        "transfer_amount": round(sum(i["amount"] for i in transfer_items), 2),
        "overlap_count": len(items) - len(transfer_items),
        "items": items,
    }
