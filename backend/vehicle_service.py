"""Vehicle service history helpers.

* resolve_service_when: turn "N months/days ago" and "N miles ago" into a concrete date + odometer.
* apply_service_to_item: update a repeating maintenance item's last-done date/miles, but only when the
  service is NEWER than what is stored (so back-filling old work never makes an item look more overdue).
* match_maint_item: find the repeating item a logged service belongs to.
* Car upkeep migration: one-time move of car-looking Home Upkeep items into vehicle maintenance
  (originals kept as a JSON backup in settings, restorable).
Additive only; never touches the vehicle's current odometer downwards.
"""
from __future__ import annotations

import calendar
import datetime as dt
import json
import re
import sqlite3
from typing import Any

# Record categories (history) -> maintenance categories
_REC_TO_MAINT_CAT = {
    "oil_change": "oil", "tires": "tires", "brakes": "brakes", "battery": "battery", "fluids": "fluids",
    "filters": "filters", "inspection": "inspection", "registration": "registration",
}
MIGRATION_FLAG = "car_upkeep_moved_v1"
MIGRATION_BACKUP = "car_upkeep_moved_v1_backup"


def _int(v: Any) -> int | None:
    try:
        if v is None or str(v).strip() == "":
            return None
        return int(float(v))
    except (TypeError, ValueError):
        return None


def _norm(s: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()


def months_before(d: dt.date, months: int) -> dt.date:
    idx = d.year * 12 + (d.month - 1) - max(0, int(months))
    y, m = divmod(idx, 12)
    return dt.date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def resolve_service_when(body: dict[str, Any], current_odo: int, today: dt.date | None = None) -> tuple[str, int | None]:
    """Date + odometer of a (possibly past) service. Explicit values win over the "ago" helpers."""
    today = today or dt.date.today()
    date_s = str(body.get("date") or "").strip()[:10]
    if not date_s:
        m_ago, d_ago = _int(body.get("months_ago")), _int(body.get("days_ago"))
        if m_ago:
            date_s = months_before(today, m_ago).isoformat()
        elif d_ago:
            date_s = (today - dt.timedelta(days=max(0, d_ago))).isoformat()
        else:
            date_s = today.isoformat()
    odo = _int(body.get("odometer"))
    if odo is None:
        ago = _int(body.get("miles_ago"))
        if ago is not None and current_odo:
            odo = max(0, current_odo - max(0, ago))
    return date_s, odo


def is_newer_service(item: sqlite3.Row | dict[str, Any], date_s: str, miles: int | None) -> bool:
    last_d = str(item["last_done_date"] or "")[:10]
    last_m = _int(item["last_done_miles"])
    if not last_d:
        return True
    if date_s > last_d:
        return True
    if date_s < last_d:
        return False
    return miles is None or last_m is None or miles >= last_m


def apply_service_to_item(conn: sqlite3.Connection, item_id: int, date_s: str, miles: int | None) -> bool:
    """Set last_done_* only if this service is newer. Returns True when the item was updated."""
    row = conn.execute("SELECT last_done_date, last_done_miles FROM vehicle_maintenance WHERE id = ?", (item_id,)).fetchone()
    if not row or not is_newer_service(row, date_s, miles):
        return False
    conn.execute(
        "UPDATE vehicle_maintenance SET last_done_date = ?, last_done_miles = ? WHERE id = ?",
        (date_s, miles if miles is not None else row["last_done_miles"], item_id),
    )
    return True


def match_maint_item(conn: sqlite3.Connection, vehicle_id: int, title: str, rec_category: str,
                     explicit_id: int | None = None) -> int | None:
    """Explicit id (must belong to the vehicle) > same name > the single item of the same category."""
    rows = conn.execute("SELECT id, name, category FROM vehicle_maintenance WHERE vehicle_id = ?", (vehicle_id,)).fetchall()
    if explicit_id:
        return explicit_id if any(r["id"] == explicit_id for r in rows) else None
    t = _norm(title)
    if t:
        same = [r["id"] for r in rows if _norm(r["name"]) == t]
        if len(same) == 1:
            return same[0]
    cat = _REC_TO_MAINT_CAT.get(str(rec_category or "").lower())
    if cat:
        cands = [r["id"] for r in rows if str(r["category"] or "").lower() == cat]
        if len(cands) == 1:
            return cands[0]
    return None


# ───────────── One-time migration: car-looking Home Upkeep items -> vehicle maintenance ─────────────
_CAR_RE = re.compile(r"\b(car|vehicle|truck|suv|oil change|tires?|tyres?|brakes?|wipers?|car wash|detail(ing)?|alignment|smog|emissions?)\b", re.I)


def _upkeep_to_months(value: Any, unit: Any) -> int:
    v = max(1, _int(value) or 1)
    u = str(unit or "months").lower()
    if u.startswith("year"):
        return v * 12
    if u.startswith("month"):
        return v
    if u.startswith("week"):
        return max(1, -(-v * 7 // 30))
    if u.startswith("day"):
        return max(1, -(-v // 30))
    return v


def _maint_cat(title: str) -> str:
    t = title.lower()
    if "oil" in t:
        return "oil"
    if "tire" in t or "tyre" in t or "rotation" in t:
        return "tires"
    if "brake" in t:
        return "brakes"
    if "regist" in t:
        return "registration"
    if "inspect" in t or "smog" in t or "emission" in t:
        return "inspection"
    return "other"


def move_car_upkeep_to_vehicles(conn: sqlite3.Connection) -> dict[str, Any]:
    """Run once. Needs at least one vehicle. Items that can't be matched to a single vehicle stay put."""
    flag = conn.execute("SELECT value FROM settings WHERE key = ?", (MIGRATION_FLAG,)).fetchone()
    if flag and str(flag["value"]).strip().lower() == "true":
        return {"applied": False}
    vehicles = [dict(r) for r in conn.execute("SELECT id, name, year, make, model FROM vehicles ORDER BY id").fetchall()]
    if not vehicles:  # nothing to attach to yet; try again next start
        return {"applied": False, "reason": "no vehicles"}
    items = [dict(r) for r in conn.execute("SELECT * FROM upkeep_items ORDER BY id").fetchall()]
    moved: list[dict[str, Any]] = []
    left: list[str] = []
    for u in items:
        title = str(u.get("title") or "")
        is_car = str(u.get("category") or "").lower() == "car" or bool(_CAR_RE.search(title))
        if not is_car:
            continue
        target = None
        nt = _norm(title)
        named = [v for v in vehicles if any(tok and tok in nt for tok in (_norm(v["name"]), _norm(v["model"]), _norm(v["make"]))
                                           if len(tok) >= 3)]
        if len(named) == 1:
            target = named[0]
        elif len(vehicles) == 1:
            target = vehicles[0]
        if not target:
            left.append(title)
            continue
        dup = conn.execute("SELECT 1 FROM vehicle_maintenance WHERE vehicle_id = ? AND lower(name) = lower(?)",
                           (target["id"], title)).fetchone()
        if dup:
            left.append(title)
            continue
        conn.execute(
            """INSERT INTO vehicle_maintenance (vehicle_id, name, category, interval_miles, interval_months,
                last_done_date, last_done_miles, est_cost, notes, is_demo) VALUES (?, ?, ?, NULL, ?, ?, NULL, ?, ?, ?)""",
            (target["id"], title, _maint_cat(title), _upkeep_to_months(u.get("interval_value"), u.get("interval_unit")),
             u.get("last_done_date"), float(u.get("est_cost") or 0), u.get("notes") or "", int(u.get("is_demo") or 0)),
        )
        moved.append({"upkeep": u, "maint_name": title, "vehicle_id": target["id"]})
    if moved:
        conn.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                     (MIGRATION_BACKUP, json.dumps(moved)))
        conn.executemany("DELETE FROM upkeep_items WHERE id = ?", [(m["upkeep"]["id"],) for m in moved])
    conn.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                 (MIGRATION_FLAG, "true"))
    return {"applied": True, "moved": len(moved), "left": left}


def restore_moved_upkeep(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (MIGRATION_BACKUP,)).fetchone()
    if not row or not row["value"]:
        return {"restored": 0}
    try:
        moved = json.loads(row["value"])
    except ValueError:
        moved = []
    n = 0
    for m in moved:
        u = m.get("upkeep") or {}
        cols = [c for c in ("title", "category", "interval_value", "interval_unit", "last_done_date", "next_due_date",
                            "est_cost", "notes", "is_demo", "created_at") if c in u]
        if not u.get("title"):
            continue
        conn.execute(f"INSERT INTO upkeep_items ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})", [u[c] for c in cols])
        conn.execute("DELETE FROM vehicle_maintenance WHERE vehicle_id = ? AND lower(name) = lower(?) AND interval_miles IS NULL",
                     (m.get("vehicle_id"), m.get("maint_name")))
        n += 1
    conn.execute("DELETE FROM settings WHERE key = ?", (MIGRATION_BACKUP,))
    return {"restored": n}
