"""Shopping List backend helpers for LifeLedger (v3.0.0).

Supports multiple store lists, smart quick-add parsing ('2 gal Milk'),
aisle auto-detection, analytics summaries, and integrations with
Finance Transactions, Reminders, and Notes. Zero external dependencies.
"""

from __future__ import annotations

import datetime as dt
import re
import sqlite3
from typing import Any

AISLES = [
    "Produce",
    "Dairy & Eggs",
    "Meat & Deli",
    "Bakery",
    "Pantry",
    "Frozen",
    "Drinks",
    "Snacks",
    "Household",
    "Personal Care",
    "Pet Supplies",
    "Electronics / Hardware",
    "Other",
]

_UNITS = {
    "lb", "lbs", "oz", "g", "kg", "gal", "qt", "pt", "l", "ml",
    "pk", "pack", "packs", "bag", "bags", "box", "boxes", "can", "cans",
    "btl", "bottle", "bottles", "jar", "jars", "ct", "count", "doz", "dozen",
    "roll", "rolls", "bundle", "bunches", "x",
}

_AISLE_RULES = [
    ("Produce", ("apple", "banana", "orange", "berry", "berries", "grape", "lemon", "lime", "avocado", "lettuce", "spinach", "kale", "tomato", "onion", "garlic", "potato", "carrot", "broccoli", "pepper", "cucumber", "celery", "mushroom", "cilantro", "herb", "salad", "fruit", "veggie", "squash", "corn")),
    ("Dairy & Eggs", ("milk", "egg", "butter", "cheese", "yogurt", "cream", "sour cream", "cottage", "half and half", "margarine", "oat milk", "almond milk")),
    ("Meat & Deli", ("chicken", "beef", "steak", "pork", "bacon", "sausage", "turkey", "ham", "salmon", "tuna", "shrimp", "fish", "ground", "roast", "deli")),
    ("Bakery", ("bread", "bagel", "bun", "roll", "tortilla", "muffin", "croissant", "pita", "donut", "cake", "pie")),
    ("Frozen", ("frozen", "ice cream", "pizza", "fries", "waffle", "popsicle", "nugget", "tater")),
    ("Drinks", ("water", "soda", "coffee", "tea", "juice", "gatorade", "energy", "sparkling", "celsius", "cola", "sprite", "beer", "wine")),
    ("Snacks", ("chip", "cracker", "cookie", "pretzel", "popcorn", "nut", "almond", "peanut", "granola", "bar", "candy", "chocolate", "jerky", "salsa")),
    ("Household", ("paper towel", "toilet paper", "tissue", "soap", "detergent", "bleach", "sponge", "trash bag", "foil", "wrap", "ziploc", "dish", "cleaner", "battery", "batteries", "bulb", "filter", "wipes")),
    ("Personal Care", ("shampoo", "conditioner", "body wash", "toothpaste", "toothbrush", "floss", "deodorant", "lotion", "razor", "medicine", "vitamin", "ibuprofen", "tylenol", "band-aid", "sunscreen")),
    ("Pet Supplies", ("dog food", "cat food", "litter", "treat", "pet")),
    ("Electronics / Hardware", ("cable", "charger", "usb", "hdmi", "screw", "nail", "tape", "glue", "paint", "ink", "toner", "oil", "wiper", "coolant")),
    ("Pantry", ("rice", "pasta", "noodle", "sauce", "soup", "broth", "bean", "cereal", "oat", "flour", "sugar", "salt", "spice", "oil", "vinegar", "peanut butter", "jelly", "honey", "ketchup", "mustard", "mayo", "ramen", "mac", "tuna can", "syrup")),
]


def guess_aisle(name: str) -> str:
    low = (name or "").strip().lower()
    for aisle, kws in _AISLE_RULES:
        if any(k in low for k in kws):
            return aisle
    return "Other"


def parse_quick_item(raw: str) -> dict[str, Any]:
    """Parse natural quick entry like '2 gal Milk', '3x Apples', or 'Eggs (12 ct)'."""
    s = (raw or "").strip()
    qty = 1.0
    unit = ""
    name = s

    m = re.match(r"^(\d+(?:\.\d+)?)\s*x?\s+([a-zA-Z]+)\s+(.+)$", s)
    if m and m.group(2).lower() in _UNITS:
        qty = float(m.group(1))
        unit = m.group(2).lower()
        name = m.group(3).strip()
    else:
        m2 = re.match(r"^(\d+(?:\.\d+)?)\s*x?\s+(.+)$", s)
        if m2:
            qty = float(m2.group(1))
            name = m2.group(2).strip()

    if not name:
        name = s
    return {
        "name": name[:140],
        "quantity": round(qty, 2) if qty > 0 else 1.0,
        "unit": unit[:24],
        "aisle": guess_aisle(name),
    }


def ensure_default_list(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT id FROM shopping_lists ORDER BY sort_order ASC, id ASC LIMIT 1").fetchone()
    if row:
        return int(row["id"])
    cur = conn.execute(
        "INSERT INTO shopping_lists (name, icon, store, color_hex, sort_order) VALUES ('Groceries', '🛒', 'Walmart', '#00c805', 0)"
    )
    conn.commit()
    return int(cur.lastrowid)


def get_shopping_overview(conn: sqlite3.Connection, list_id: int | None = None) -> dict[str, Any]:
    lists = [dict(r) for r in conn.execute("SELECT * FROM shopping_lists ORDER BY is_active DESC, sort_order ASC, id ASC").fetchall()]
    all_items = [dict(r) for r in conn.execute("SELECT * FROM shopping_items ORDER BY is_checked ASC, aisle ASC, priority='high' DESC, sort_order ASC, id DESC").fetchall()]

    items_by_list: dict[int, list[dict[str, Any]]] = {}
    for it in all_items:
        items_by_list.setdefault(int(it["list_id"]), []).append(it)

    for lst in lists:
        its = items_by_list.get(int(lst["id"]), [])
        open_its = [x for x in its if not x.get("is_checked")]
        chk_its = [x for x in its if x.get("is_checked")]
        lst["open_count"] = len(open_its)
        lst["checked_count"] = len(chk_its)
        lst["total_count"] = len(its)
        lst["est_open_total"] = round(sum(float(x.get("est_price") or 0) * max(1.0, float(x.get("quantity") or 1)) for x in open_its), 2)
        lst["est_checked_total"] = round(sum(float(x.get("est_price") or 0) * max(1.0, float(x.get("quantity") or 1)) for x in chk_its), 2)
        lst["est_total"] = round(lst["est_open_total"] + lst["est_checked_total"], 2)

    active_items = items_by_list.get(int(list_id), []) if list_id else all_items

    by_aisle: dict[str, dict[str, Any]] = {}
    by_store: dict[str, dict[str, Any]] = {}
    for it in active_items:
        a = it.get("aisle") or "Other"
        st = (it.get("store") or "").strip() or "Unassigned"
        val = float(it.get("est_price") or 0) * max(1.0, float(it.get("quantity") or 1))
        ba = by_aisle.setdefault(a, {"aisle": a, "open": 0, "checked": 0, "est_total": 0.0})
        bs = by_store.setdefault(st, {"store": st, "open": 0, "checked": 0, "est_total": 0.0})
        if it.get("is_checked"):
            ba["checked"] += 1
            bs["checked"] += 1
        else:
            ba["open"] += 1
            bs["open"] += 1
        ba["est_total"] = round(ba["est_total"] + val, 2)
        bs["est_total"] = round(bs["est_total"] + val, 2)

    open_all = [x for x in all_items if not x.get("is_checked")]
    chk_all = [x for x in all_items if x.get("is_checked")]
    accounts = [dict(r) for r in conn.execute("SELECT id, name, type, balance FROM accounts ORDER BY name ASC").fetchall()]

    return {
        "aisles": AISLES,
        "lists": lists,
        "items": active_items,
        "accounts": accounts,
        "summary": {
            "total_lists": len(lists),
            "open_count": len(open_all),
            "checked_count": len(chk_all),
            "total_count": len(all_items),
            "completion_pct": round((len(chk_all) / len(all_items)) * 100) if all_items else 0,
            "est_open_total": round(sum(float(x.get("est_price") or 0) * max(1.0, float(x.get("quantity") or 1)) for x in open_all), 2),
            "est_checked_total": round(sum(float(x.get("est_price") or 0) * max(1.0, float(x.get("quantity") or 1)) for x in chk_all), 2),
            "by_aisle": sorted(by_aisle.values(), key=lambda x: (-x["open"], -x["est_total"], x["aisle"])),
            "by_store": sorted(by_store.values(), key=lambda x: (-x["est_total"], -x["open"], x["store"])),
        },
        "today": dt.date.today().isoformat(),
    }


def get_shopping_summary_widget(conn: sqlite3.Connection) -> dict[str, Any]:
    rows = conn.execute("SELECT is_checked, est_price, quantity FROM shopping_items").fetchall()
    open_cnt = sum(1 for r in rows if not r["is_checked"])
    chk_cnt = sum(1 for r in rows if r["is_checked"])
    est_open = round(sum(float(r["est_price"] or 0) * max(1.0, float(r["quantity"] or 1)) for r in rows if not r["is_checked"]), 2)
    return {"open_count": open_cnt, "checked_count": chk_cnt, "est_open_total": est_open}
