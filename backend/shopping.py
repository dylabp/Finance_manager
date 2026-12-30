"""Shopping List backend helpers for LifeLedger.

Supports multiple store lists, smart quick-add parsing ('2 gal Milk'),
aisle auto-detection, analytics summaries, and hand-offs to Reminders and
Notes. The list is deliberately NOT linked to accounts, balances or
transactions. Zero external dependencies.
"""

from __future__ import annotations

import datetime as dt
import math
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


# ---------------------------------------------------------------------------------------------------------------------
# Trip-estimate + price-history rules.
# KEEP IN STEP with static/shopping_price_rules.js (window.LL_SHOPPRICE, used by the mobile PWA):
# tests/test_shopping_prices.py runs the same fixtures through both. Nothing here touches accounts or transactions.
# Sums use plain loops (not sum()) and round2 uses floor(x*100+0.5+1e-9) so Python and JS agree to the cent.
# ---------------------------------------------------------------------------------------------------------------------

def round2(x: Any) -> float:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return 0.0
    if v != v or v in (float("inf"), float("-inf")):
        return 0.0
    return math.floor(v * 100 + 0.5 + 1e-9) / 100


def _num(x: Any, default: float = 0.0) -> float:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return default
    return default if (v != v or v in (float("inf"), float("-inf"))) else v


def item_key(name: Any) -> str:
    """Normalised item identity for price history ('Organic Apples!' and 'organic apple' match)."""
    raw = str(name if name is not None else "")
    s = re.sub(r"[^a-z0-9]+", " ", raw.lower()).strip()
    if not s:
        return raw.strip().lower()
    words = s.split(" ")
    w = words[-1]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        words[-1] = w[:-1]
    return " ".join(words)


def item_qty(it: dict[str, Any]) -> float:
    q = _num(it.get("quantity"), 0.0)
    return q if q > 0 else 1.0


def item_price(it: dict[str, Any]) -> float:
    p = _num(it.get("est_price"), 0.0)
    return p if p > 0 else 0.0


def item_line(it: dict[str, Any]) -> float:
    """Estimated cost of one list row: unit price x real quantity (0.5 lb really is half the price)."""
    return item_price(it) * item_qty(it)


def sum_lines(items: list[dict[str, Any]]) -> float:
    total = 0.0
    for it in items:
        total += item_line(it)
    return total


def item_taxable(it: dict[str, Any]) -> bool:
    v = it.get("taxable")
    if v is None:
        return True
    return str(v).strip().lower() not in ("0", "false", "")


def estimate_trip(items: list[dict[str, Any]], tax_rate: Any = 0, buffer_pct: Any = 0) -> dict[str, Any]:
    """Estimated trip total: subtotal + tax on taxable lines (+ optional safety buffer). Unpriced items are counted, not guessed."""
    rate = min(100.0, max(0.0, _num(tax_rate)))
    buf = min(100.0, max(0.0, _num(buffer_pct)))
    subtotal = 0.0
    taxable_sub = 0.0
    priced = 0
    for it in items:
        line = item_line(it)
        if line > 0:
            priced += 1
            subtotal += line
            if item_taxable(it):
                taxable_sub += line
    tax = taxable_sub * rate / 100.0
    buffer = (subtotal + tax) * buf / 100.0
    return {
        "subtotal": round2(subtotal),
        "taxable_subtotal": round2(taxable_sub),
        "tax": round2(tax),
        "buffer": round2(buffer),
        "total": round2(subtotal + tax + buffer),
        "tax_rate": rate,
        "buffer_pct": buf,
        "priced": priced,
        "unpriced": len(items) - priced,
        "count": len(items),
    }


def _hist_sorted(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    good = [r for r in rows if _num(r.get("unit_price")) > 0]
    return sorted(good, key=lambda r: (str(r.get("observed_date") or ""), int(_num(r.get("id")))))


def suggest_price(history: list[dict[str, Any]], name: Any, store: Any = "") -> dict[str, Any] | None:
    """Price to pre-fill: latest price at this store, else the median of the 5 latest anywhere, else None."""
    key = item_key(name)
    if not key:
        return None
    rows = _hist_sorted([r for r in history if str(r.get("item_key") or "") == key])
    if not rows:
        return None
    st = str(store or "").strip().lower()
    if st:
        at = [r for r in rows if str(r.get("store") or "").strip().lower() == st]
        if at:
            r = at[-1]
            return {"price": round2(r["unit_price"]), "store": r.get("store") or "", "date": r.get("observed_date") or "", "basis": "store"}
    last = rows[-5:]
    vals = sorted(_num(r["unit_price"]) for r in last)
    n = len(vals)
    med = vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2.0
    return {"price": round2(med), "store": "", "date": last[-1].get("observed_date") or "", "basis": "median"}


def compare_stores(items: list[dict[str, Any]], history: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """What this list would cost at each store, using only prices actually seen there (before tax).
    Most complete first, then cheapest; items a store has no price for stay unpriced, never guessed."""
    keys = [item_key(it.get("name")) for it in items]
    keyset = set(keys)
    rows = _hist_sorted([r for r in history if str(r.get("item_key") or "") in keyset and str(r.get("store") or "").strip()])
    latest: dict[tuple[str, str], dict[str, Any]] = {}
    names: dict[str, str] = {}
    for r in rows:  # ascending, so later rows overwrite earlier ones
        sk = str(r.get("store")).strip().lower()
        latest[(sk, str(r.get("item_key")))] = r
        names[sk] = str(r.get("store")).strip()
    out = []
    for sk, label in names.items():
        total = 0.0
        priced = 0
        for it, k in zip(items, keys):
            r = latest.get((sk, k))
            if r is not None:
                total += _num(r["unit_price"]) * item_qty(it)
                priced += 1
        if priced:
            n = len(items)
            out.append({"store": label, "total": round2(total), "priced": priced, "count": n,
                        "coverage_pct": int(math.floor(priced * 100 / n + 0.5))})
    out.sort(key=lambda x: (-x["priced"], x["total"], x["store"].lower()))
    return out


def _setting(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return str(row["value"]) if row and row["value"] is not None else default


def history_enabled(conn: sqlite3.Connection) -> bool:
    """Smart pricing is opt-in: off = the plain shopping list (no auto-fill, no remembered prices, no store comparison)."""
    return _setting(conn, "feature_shopping_price_history_enabled", "false").strip().lower() in ("true", "1", "yes", "on")


def load_price_history(conn: sqlite3.Connection, keys: list[str] | None = None, limit: int = 4000) -> list[dict[str, Any]]:
    if keys is not None and not keys:
        return []
    sql = "SELECT * FROM shopping_prices"
    args: list[Any] = []
    if keys is not None:
        sql += " WHERE item_key IN (%s)" % ",".join("?" * len(keys))
        args = list(keys)
    sql += " ORDER BY observed_date DESC, id DESC LIMIT %d" % int(limit)
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


def finish_trip(conn: sqlite3.Connection, list_id: int, body: dict[str, Any]) -> dict[str, Any]:
    """Close out a shopping trip: log the estimate (and optional receipt total), remember the prices actually paid, and
    optionally clear the checked items. Shopping tables only: this never touches accounts or transactions."""
    lst = conn.execute("SELECT * FROM shopping_lists WHERE id = ?", (list_id,)).fetchone()
    if not lst:
        raise ValueError("List not found.")
    checked = [dict(r) for r in conn.execute("SELECT * FROM shopping_items WHERE list_id = ? AND is_checked = 1", (list_id,)).fetchall()]
    if not checked:
        raise ValueError("Check off at least one item before finishing the trip.")
    paid = body.get("prices") if isinstance(body.get("prices"), dict) else {}
    paid_ids = {str(k) for k, v in paid.items() if v not in (None, "") and _num(v) > 0}
    for it in checked:
        v = paid.get(str(it["id"]), paid.get(it["id"]))
        if v not in (None, ""):
            p = round2(_num(v))
            if p > 0:
                it["est_price"] = p
    est = estimate_trip(checked, _setting(conn, "shopping_tax_rate", "0"), _setting(conn, "shopping_tax_buffer_pct", "0"))
    raw_total = body.get("actual_total")
    actual = round2(_num(raw_total)) if raw_total not in (None, "") and _num(raw_total) > 0 else None
    store = str(body.get("store") or lst["store"] or "").strip()[:80]
    date = str(body.get("date") or dt.date.today().isoformat())[:10]
    cur = conn.execute(
        """INSERT INTO shopping_trips (list_id, list_name, store, date, est_subtotal, est_tax, est_total, actual_total, item_count, notes, is_demo)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
        (list_id, str(lst["name"] or "")[:80], store, date, est["subtotal"], est["tax"], est["total"], actual, len(checked),
         str(body.get("notes") or "").strip()[:300]),
    )
    trip_id = int(cur.lastrowid)
    saved = 0
    remember = history_enabled(conn)
    for it in checked:
        price = item_price(it)
        # Remember what was paid; the row's own store wins, else the trip's store.
        conn.execute(
            "UPDATE shopping_items SET est_price = ?, price_source = CASE WHEN ? THEN 'trip' ELSE price_source END, updated_at = datetime('now') WHERE id = ?",
            (price, 1 if str(it["id"]) in paid_ids else 0, it["id"]),
        )
        if remember and price > 0:
            conn.execute(
                """INSERT INTO shopping_prices (item_key, name, store, unit_price, unit, upc, observed_date, source, trip_id, is_demo)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'trip', ?, 0)""",
                (item_key(it["name"]), str(it["name"])[:140], (str(it.get("store") or "").strip() or store)[:80], price,
                 str(it.get("unit") or "")[:24], str(it.get("upc") or "")[:32], date, trip_id),
            )
            saved += 1
    cleared = 0
    if body.get("clear_checked", True) not in (False, 0, "0", "false"):
        cleared = int(conn.execute("DELETE FROM shopping_items WHERE list_id = ? AND is_checked = 1", (list_id,)).rowcount or 0)
    conn.commit()
    return {"ok": True, "trip_id": trip_id, "est_total": est["total"], "actual_total": actual, "prices_saved": saved, "cleared": cleared}


LOOKUP_SOURCES = ("kroger", "openprices")


def record_price(conn: sqlite3.Connection, name: str, store: str, unit_price: float, unit: str = "", upc: str = "",
                 source: str = "manual", date: str | None = None) -> bool:
    """Remember one observed price (e.g. a store price the user picked from a live lookup). Only when Smart pricing is on."""
    price = round2(unit_price)
    if price <= 0 or not history_enabled(conn) or not item_key(name):
        return False
    conn.execute(
        """INSERT INTO shopping_prices (item_key, name, store, unit_price, unit, upc, observed_date, source, trip_id, is_demo)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, 0)""",
        (item_key(name), str(name)[:140], str(store or "").strip()[:80], price, str(unit or "")[:24], str(upc or "")[:32],
         str(date or dt.date.today().isoformat())[:10], source if source in ("manual", "trip", *LOOKUP_SOURCES) else "manual"),
    )
    return True


def trip_stats(trips: list[dict[str, Any]]) -> dict[str, Any]:
    """How good the estimates were: average absolute error (%) over trips that have a receipt total."""
    errs = []
    for t in trips:
        a, e = t.get("actual_total"), _num(t.get("est_total"))
        if a is not None and _num(a) > 0 and e > 0:
            errs.append(abs(_num(a) - e) / _num(a) * 100.0)
    avg = None
    if errs:
        tot = 0.0
        for x in errs:
            tot += x
        avg = math.floor(tot / len(errs) * 10 + 0.5) / 10
    return {"trips": len(trips), "with_receipt": len(errs), "avg_error_pct": avg}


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
    tax_rate = _setting(conn, "shopping_tax_rate", "0")
    buf_pct = _setting(conn, "shopping_tax_buffer_pct", "0")
    hist_on = history_enabled(conn)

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
        lst["est_open_total"] = round2(sum_lines(open_its))
        lst["est_checked_total"] = round2(sum_lines(chk_its))
        lst["est_total"] = round2(lst["est_open_total"] + lst["est_checked_total"])
        lst["trip"] = estimate_trip(its, tax_rate, buf_pct)

    active_id = int(list_id) if list_id else (int(lists[0]["id"]) if lists else 0)
    active_items = items_by_list.get(active_id, []) if list_id else all_items
    trip_items = items_by_list.get(active_id, [])

    by_aisle: dict[str, dict[str, Any]] = {}
    by_store: dict[str, dict[str, Any]] = {}
    for it in active_items:
        a = it.get("aisle") or "Other"
        st = (it.get("store") or "").strip() or "Unassigned"
        val = item_line(it)
        ba = by_aisle.setdefault(a, {"aisle": a, "open": 0, "checked": 0, "est_total": 0.0})
        bs = by_store.setdefault(st, {"store": st, "open": 0, "checked": 0, "est_total": 0.0})
        if it.get("is_checked"):
            ba["checked"] += 1
            bs["checked"] += 1
        else:
            ba["open"] += 1
            bs["open"] += 1
        ba["est_total"] = round2(ba["est_total"] + val)
        bs["est_total"] = round2(bs["est_total"] + val)

    open_all = [x for x in all_items if not x.get("is_checked")]
    chk_all = [x for x in all_items if x.get("is_checked")]

    # Price history: suggestions for items that have no price yet, and a what-would-this-cost-at-each-store comparison.
    suggestions: dict[str, Any] = {}
    store_compare: list[dict[str, Any]] = []
    recent_trips: list[dict[str, Any]] = []
    if hist_on:
        keys = sorted({item_key(it["name"]) for it in trip_items if item_key(it["name"])})
        hist = load_price_history(conn, keys)
        list_store = next((str(l.get("store") or "") for l in lists if int(l["id"]) == active_id), "")
        for it in trip_items:
            if item_price(it) <= 0 and not it.get("is_checked"):
                sg = suggest_price(hist, it["name"], it.get("store") or list_store)
                if sg:
                    suggestions[str(it["id"])] = sg
        store_compare = compare_stores([x for x in trip_items], hist)
        recent_trips = [dict(r) for r in conn.execute("SELECT * FROM shopping_trips ORDER BY date DESC, id DESC LIMIT 12").fetchall()]

    return {
        "aisles": AISLES,
        "lists": lists,
        "items": active_items,
        "active_list_id": active_id,
        "trip": estimate_trip(trip_items, tax_rate, buf_pct),
        "suggestions": suggestions,
        "store_compare": store_compare,
        "trips": recent_trips,
        "trip_stats": trip_stats(recent_trips),
        "config": {
            "tax_rate": _num(tax_rate),
            "buffer_pct": _num(buf_pct),
            "history_enabled": hist_on,
            "live_prices_enabled": _setting(conn, "feature_shopping_live_prices_enabled", "false").strip().lower() == "true",
            "openprices_enabled": _setting(conn, "shopping_openprices_enabled", "false").strip().lower() == "true",
            "kroger_location_id": _setting(conn, "shopping_kroger_location_id", ""),
            "kroger_location_name": _setting(conn, "shopping_kroger_location_name", ""),
        },
        "summary": {
            "total_lists": len(lists),
            "open_count": len(open_all),
            "checked_count": len(chk_all),
            "total_count": len(all_items),
            "completion_pct": round((len(chk_all) / len(all_items)) * 100) if all_items else 0,
            "est_open_total": round2(sum_lines(open_all)),
            "est_checked_total": round2(sum_lines(chk_all)),
            "by_aisle": sorted(by_aisle.values(), key=lambda x: (-x["open"], -x["est_total"], x["aisle"])),
            "by_store": sorted(by_store.values(), key=lambda x: (-x["est_total"], -x["open"], x["store"])),
        },
        "today": dt.date.today().isoformat(),
    }


def get_shopping_summary_widget(conn: sqlite3.Connection) -> dict[str, Any]:
    rows = [dict(r) for r in conn.execute("SELECT is_checked, est_price, quantity FROM shopping_items").fetchall()]
    open_cnt = sum(1 for r in rows if not r["is_checked"])
    chk_cnt = sum(1 for r in rows if r["is_checked"])
    est_open = round2(sum_lines([r for r in rows if not r["is_checked"]]))
    return {"open_count": open_cnt, "checked_count": chk_cnt, "est_open_total": est_open}
