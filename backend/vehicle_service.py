"""Vehicle service history helpers.

* resolve_service_when: turn "N months/days ago" and "N miles ago" into a concrete date + odometer.
* apply_service_to_item: update a repeating maintenance item's last-done date/miles, but only when the
  service is NEWER than what is stored (so back-filling old work never makes an item look more overdue).
* match_maint_item: find the repeating item a logged service belongs to.
* effective_last / find_seed_stamps / latest_record_for / repair_seed_stamps: an item that was never really done
  keeps NULL last_done_* plus a "tracking started" baseline (estimate only); old "done on the day the car was added"
  stamps are repaired once (backed up, restorable). Mirrored in static/vehicle_history_rules.js (parity test).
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
FIX_FLAG = "vehicle_seed_stamp_fix_v1"
FIX_BACKUP = "vehicle_seed_stamp_fix_v1_backup"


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


# ───────────── Honest "last done": baseline vs. real service, and repair of fake add-day stamps ─────────────
def _d10(v: Any) -> str:
    return str(v or "").strip()[:10]


def record_matches_item(rec: dict[str, Any], item: dict[str, Any]) -> bool:
    """A record belongs to an item when linked by maintenance_id, or (when unlinked) it has the same normalised title."""
    if rec.get("maintenance_id") not in (None, ""):
        return _int(rec.get("maintenance_id")) == _int(item.get("id"))
    return bool(_norm(rec.get("title"))) and _norm(rec.get("title")) == _norm(item.get("name"))


def effective_last(item: dict[str, Any]) -> dict[str, Any]:
    """Real last service if there is one, else the tracking-start baseline (flagged estimated)."""
    d = _d10(item.get("last_done_date"))
    if d:
        return {"date": d, "miles": _int(item.get("last_done_miles")), "estimated": False}
    b = _d10(item.get("baseline_date"))
    if b:
        return {"date": b, "miles": _int(item.get("baseline_miles")), "estimated": True}
    return {"date": "", "miles": None, "estimated": False}


def latest_record_for(item: dict[str, Any], records: list[dict[str, Any]]) -> dict[str, Any] | None:
    best = None
    for r in records:
        if str(r.get("vehicle_id")) != str(item.get("vehicle_id")) or not _d10(r.get("date")) or not record_matches_item(r, item):
            continue
        if best is None or (_d10(r["date"]), _int(r.get("id")) or 0) > (_d10(best["date"]), _int(best.get("id")) or 0):
            best = r
    return best


def _day_gap(a: str, b: str) -> int | None:
    try:
        return abs((dt.date.fromisoformat(a) - dt.date.fromisoformat(b)).days)
    except ValueError:
        return None


def find_seed_stamps(items: list[dict[str, Any]], records: list[dict[str, Any]]) -> list[int]:
    """Ids of items whose last-done is a fake add-day stamp: no record backs it AND (another item on the same vehicle
    has the identical date+miles stamp, OR the stamp is the day the item itself was created)."""
    groups: dict[tuple[str, str, int], int] = {}
    for m in items:
        d, mi = _d10(m.get("last_done_date")), _int(m.get("last_done_miles"))
        if d and mi is not None:
            k = (str(m.get("vehicle_id")), d, mi)
            groups[k] = groups.get(k, 0) + 1
    out: list[int] = []
    for m in items:
        d, mi = _d10(m.get("last_done_date")), _int(m.get("last_done_miles"))
        if not d or mi is None:
            continue
        if any(str(r.get("vehicle_id")) == str(m.get("vehicle_id")) and _d10(r.get("date")) == d and record_matches_item(r, m) for r in records):
            continue  # a real service backs it
        created = _d10(m.get("created_at"))
        gap = _day_gap(d, created) if created else None
        if groups.get((str(m.get("vehicle_id")), d, mi), 0) >= 2 or (gap is not None and gap <= 1):
            out.append(int(m["id"]))
    return out


def recompute_item(conn: sqlite3.Connection, item_id: int) -> None:
    """Re-derive last_done_* from the newest remaining linked record (or clear it; the baseline stays)."""
    item = conn.execute("SELECT * FROM vehicle_maintenance WHERE id = ?", (item_id,)).fetchone()
    if not item:
        return
    recs = [dict(r) for r in conn.execute("SELECT * FROM vehicle_records WHERE vehicle_id = ?", (item["vehicle_id"],)).fetchall()]
    best = latest_record_for(dict(item), recs)
    conn.execute("UPDATE vehicle_maintenance SET last_done_date = ?, last_done_miles = ? WHERE id = ?",
                 (_d10(best["date"]) if best else None, _int(best.get("odometer")) if best else None, item_id))


def item_stamp_came_from(item: sqlite3.Row | dict[str, Any], rec: sqlite3.Row | dict[str, Any]) -> bool:
    """True when the item's last-done equals this record's date/odometer, so editing/deleting the record must recalc it."""
    if _d10(item["last_done_date"]) != _d10(rec["date"]):
        return False
    rm, im = _int(rec["odometer"]), _int(item["last_done_miles"])
    return rm is None or im == rm


def items_stamped_by(conn: sqlite3.Connection, rec: sqlite3.Row | dict[str, Any]) -> list[int]:
    """Ids of the vehicle's items whose current last-done came from this record (they need a recalc if it changes)."""
    out = []
    for m in conn.execute("SELECT * FROM vehicle_maintenance WHERE vehicle_id = ?", (rec["vehicle_id"],)).fetchall():
        if record_matches_item(dict(rec), dict(m)) and item_stamp_came_from(m, rec):
            out.append(int(m["id"]))
    return out


def repair_seed_stamps(conn: sqlite3.Connection) -> dict[str, Any]:
    """Run once (needs a vehicle). Fake add-day stamps move to the baseline; last_done comes from the newest real record
    or is cleared. Originals are backed up in settings; restore_seed_stamps() puts them back."""
    flag = conn.execute("SELECT value FROM settings WHERE key = ?", (FIX_FLAG,)).fetchone()
    if flag and str(flag["value"]).strip().lower() == "true":
        return {"applied": False}
    if not conn.execute("SELECT 1 FROM vehicles LIMIT 1").fetchone():
        return {"applied": False, "reason": "no vehicles"}
    # Link unlinked records to their item where unambiguous (additive; makes later edits/deletes exact)
    for r in conn.execute("SELECT id, vehicle_id, title, category FROM vehicle_records WHERE maintenance_id IS NULL").fetchall():
        mid = match_maint_item(conn, r["vehicle_id"], r["title"], r["category"])
        if mid:
            conn.execute("UPDATE vehicle_records SET maintenance_id = ? WHERE id = ?", (mid, r["id"]))
    items = [dict(r) for r in conn.execute("SELECT * FROM vehicle_maintenance").fetchall()]
    recs = [dict(r) for r in conn.execute("SELECT * FROM vehicle_records").fetchall()]
    by_id = {m["id"]: m for m in items}
    backup: list[dict[str, Any]] = []
    for iid in find_seed_stamps(items, recs):
        m = by_id[iid]
        best = latest_record_for(m, recs)
        backup.append({"id": iid, "last_done_date": m.get("last_done_date"), "last_done_miles": m.get("last_done_miles"),
                       "baseline_date": m.get("baseline_date"), "baseline_miles": m.get("baseline_miles")})
        conn.execute(
            "UPDATE vehicle_maintenance SET baseline_date = ?, baseline_miles = ?, last_done_date = ?, last_done_miles = ? WHERE id = ?",
            (m["last_done_date"], m["last_done_miles"], _d10(best["date"]) if best else None, _int(best.get("odometer")) if best else None, iid))
    if backup:
        conn.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                     (FIX_BACKUP, json.dumps(backup)))
    conn.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                 (FIX_FLAG, "true"))
    return {"applied": True, "fixed": len(backup)}


def restore_seed_stamps(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (FIX_BACKUP,)).fetchone()
    if not row or not row["value"]:
        return {"restored": 0}
    try:
        backup = json.loads(row["value"])
    except ValueError:
        backup = []
    n = 0
    for b in backup:
        cur = conn.execute(
            "UPDATE vehicle_maintenance SET last_done_date = ?, last_done_miles = ?, baseline_date = ?, baseline_miles = ? WHERE id = ?",
            (b.get("last_done_date"), b.get("last_done_miles"), b.get("baseline_date"), b.get("baseline_miles"), b.get("id")))
        n += cur.rowcount
    conn.execute("DELETE FROM settings WHERE key = ?", (FIX_BACKUP,))
    return {"restored": n}


def seed_fix_count(conn: sqlite3.Connection) -> int:
    try:
        r = conn.execute("SELECT value FROM settings WHERE key = ?", (FIX_BACKUP,)).fetchone()
        return len(json.loads(r["value"])) if r and r["value"] else 0
    except Exception:
        return 0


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
