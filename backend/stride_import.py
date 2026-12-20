"""Offline Stride Mileage Tracker & Spark/Gig Earnings CSV importer for LifeLedger (BETA).

Supports:
- Stride Mileage Tracker CSV exports (Date, Start Time, End Time, Purpose, Miles, Deduction, Notes, ...)
- Stride Income / Expenses CSV exports
- Generic / custom Walmart Spark or gig-app earnings CSV exports (week/date, base pay, tips, incentives, miles, hours, trips, gas)

Zero external dependencies (Python stdlib only).
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import re
import sqlite3
from collections import defaultdict
from typing import Any


def _clean_num(val: Any) -> float:
    if val is None:
        return 0.0
    s = str(val).strip()
    if not s:
        return 0.0
    s = re.sub(r"[$,\s]", "", s)
    s = s.replace("mi", "").replace("hrs", "").replace("hr", "")
    # Handle (12.34) negative accounting syntax
    if s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    try:
        return float(s)
    except ValueError:
        return 0.0


def _parse_date(raw: Any) -> dt.date | None:
    s = str(raw or "").strip()
    if not s:
        return None
    # Strip trailing time portion if present
    s_date = re.split(r"[T\s]+", s)[0].strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%m-%d-%Y", "%Y/%m/%d", "%d/%m/%Y", "%b %d, %Y", "%B %d, %Y"):
        try:
            return dt.datetime.strptime(s_date, fmt).date()
        except ValueError:
            continue
    return None


def _week_bounds(d: dt.date) -> tuple[str, str]:
    ws = d - dt.timedelta(days=d.weekday())  # Monday
    we = ws + dt.timedelta(days=6)  # Sunday
    return ws.isoformat(), we.isoformat()


def _detect_header_row(rows: list[list[str]]) -> int:
    keywords = {
        "date", "day", "week", "miles", "mileage", "distance", "purpose",
        "deduction", "amount", "income", "earnings", "base", "tips", "tip",
        "incentive", "hours", "trips", "gas", "expense", "category", "drive",
    }
    best_idx = 0
    best_score = -1
    for i, r in enumerate(rows[:20]):
        joined = [re.sub(r"[^a-z0-9]+", " ", str(c).strip().lower()).strip() for c in r if str(c).strip()]
        if len(joined) < 2:
            continue
        score = 0
        for c in joined:
            if any(k in c for k in keywords):
                score += 2
            if c in ("date", "miles", "mileage", "distance", "tips", "base pay", "deduction", "purpose"):
                score += 3
        if score > best_score:
            best_score = score
            best_idx = i
    return best_idx


def _find_col(headers: list[str], candidates: list[str], exclude: set[int] | None = None) -> int:
    exc = exclude or set()
    low = [re.sub(r"[^a-z0-9]+", " ", h.strip().lower()).strip() for h in headers]
    for cand in candidates:
        for i, h in enumerate(low):
            if i not in exc and h == cand:
                return i
    for cand in candidates:
        for i, h in enumerate(low):
            if i not in exc and cand in h:
                return i
    return -1


def parse_stride_or_spark_csv(raw_text: str, filter_purpose: str = "all") -> dict[str, Any]:
    """Parse a Stride Mileage / Income / Expenses CSV or Spark/Gig Earnings CSV into weekly buckets."""
    cleaned = (raw_text or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    if not cleaned.strip():
        raise ValueError("CSV content is empty.")

    reader = csv.reader(io.StringIO(cleaned))
    all_rows = [r for r in reader if any(str(c).strip() for c in r)]
    if len(all_rows) < 2:
        raise ValueError("CSV needs a header row and at least one data row.")

    hdr_idx = _detect_header_row(all_rows)
    headers = [str(c).strip() for c in all_rows[hdr_idx]]
    low = [re.sub(r"[^a-z0-9]+", " ", h.lower()).strip() for h in headers]

    has_any = lambda *words: any(any(w in h for w in words) for h in low)

    # Detect format fingerprint
    fmt = "Generic Gig / Spark CSV"
    if has_any("miles", "mileage", "distance") and (has_any("deduction", "purpose", "start location", "end location", "start time") or not has_any("base", "tips", "gross")):
        fmt = "Stride Mileage Tracker CSV"
    elif has_any("base pay", "tips", "incentive", "spark", "gross"):
        fmt = "Spark / Gig Earnings CSV"
    elif has_any("category", "amount") and has_any("expense", "income", "type", "deduction"):
        fmt = "Stride Income / Expenses CSV"

    date_i = _find_col(headers, ["date", "drive date", "trip date", "week start", "week", "day"])
    miles_i = _find_col(headers, ["miles", "mileage", "distance", "total miles", "mi"], {date_i})
    purpose_i = _find_col(headers, ["purpose", "category", "type", "tag", "work", "label"], {date_i, miles_i})
    base_i = _find_col(headers, ["base pay", "base", "earnings", "gross pay", "gross", "pay", "income", "amount"], {date_i, miles_i, purpose_i})
    tips_i = _find_col(headers, ["tips", "tip", "gratuity"], {date_i, miles_i, purpose_i})
    inc_i = _find_col(headers, ["incentives", "incentive", "bonus", "promo"], {date_i, miles_i, purpose_i})
    hrs_i = _find_col(headers, ["hours worked", "hours", "duration", "hrs"], {date_i, miles_i, purpose_i})
    trips_i = _find_col(headers, ["trips", "trips count", "deliveries", "orders", "stops"], {date_i, miles_i, purpose_i})
    gas_i = _find_col(headers, ["gas expense", "gas", "fuel"], {date_i, miles_i, purpose_i})
    other_exp_i = _find_col(headers, ["other expenses", "expense", "expenses", "cost"], {date_i, miles_i, purpose_i, gas_i})
    notes_i = _find_col(headers, ["notes", "note", "description", "memo"], {date_i, miles_i, purpose_i})

    # If Stride Mileage CSV, don't accidentally treat "deduction" column as base pay
    if fmt == "Stride Mileage Tracker CSV":
        base_i = -1
        tips_i = -1
        inc_i = -1

    if date_i < 0:
        raise ValueError("Could not detect a Date column in this CSV.")
    if miles_i < 0 and base_i < 0 and tips_i < 0 and other_exp_i < 0:
        raise ValueError("Could not detect Miles, Earnings, Tips, or Expense columns.")

    purpose_filter = (filter_purpose or "all").strip().lower()
    raw_count = 0
    skipped_count = 0
    purposes_seen: set[str] = set()
    weeks: dict[str, dict[str, Any]] = {}

    for r in all_rows[hdr_idx + 1:]:
        if date_i >= len(r):
            continue
        d = _parse_date(r[date_i])
        if d is None:
            skipped_count += 1
            continue

        purpose = str(r[purpose_i]).strip() if 0 <= purpose_i < len(r) else ""
        if purpose:
            purposes_seen.add(purpose)
        if purpose_filter == "business" and purpose and any(x in purpose.lower() for x in ("personal", "commute")):
            skipped_count += 1
            continue
        if purpose_filter != "all" and purpose_filter != "business" and purpose_filter not in purpose.lower():
            skipped_count += 1
            continue

        miles = max(0.0, _clean_num(r[miles_i])) if 0 <= miles_i < len(r) else 0.0
        base = max(0.0, _clean_num(r[base_i])) if 0 <= base_i < len(r) else 0.0
        tips = max(0.0, _clean_num(r[tips_i])) if 0 <= tips_i < len(r) else 0.0
        inc = max(0.0, _clean_num(r[inc_i])) if 0 <= inc_i < len(r) else 0.0
        hrs = max(0.0, _clean_num(r[hrs_i])) if 0 <= hrs_i < len(r) else 0.0
        trips_val = int(round(max(0.0, _clean_num(r[trips_i])))) if 0 <= trips_i < len(r) else (1 if fmt == "Stride Mileage Tracker CSV" and miles > 0 else 0)
        gas = max(0.0, _clean_num(r[gas_i])) if 0 <= gas_i < len(r) else 0.0
        other_exp = max(0.0, _clean_num(r[other_exp_i])) if 0 <= other_exp_i < len(r) else 0.0
        note = str(r[notes_i]).strip() if 0 <= notes_i < len(r) else ""

        if miles == 0 and base == 0 and tips == 0 and inc == 0 and gas == 0 and other_exp == 0:
            skipped_count += 1
            continue

        ws, we = _week_bounds(d)
        if ws not in weeks:
            weeks[ws] = {
                "week_start": ws,
                "week_end": we,
                "row_count": 0,
                "mileage": 0.0,
                "base_pay": 0.0,
                "tips": 0.0,
                "incentives": 0.0,
                "hours_worked": 0.0,
                "trips_count": 0,
                "gas_expense": 0.0,
                "other_expenses": 0.0,
                "notes": [],
            }
        w = weeks[ws]
        w["row_count"] += 1
        w["mileage"] += miles
        w["base_pay"] += base
        w["tips"] += tips
        w["incentives"] += inc
        w["hours_worked"] += hrs
        w["trips_count"] += trips_val
        w["gas_expense"] += gas
        w["other_expenses"] += other_exp
        if note and note not in w["notes"] and len(w["notes"]) < 3:
            w["notes"].append(note)
        raw_count += 1

    weekly_list = []
    for ws in sorted(weeks.keys(), reverse=True):
        w = weeks[ws]
        weekly_list.append({
            "week_start": w["week_start"],
            "week_end": w["week_end"],
            "row_count": w["row_count"],
            "mileage": round(w["mileage"], 2),
            "base_pay": round(w["base_pay"], 2),
            "tips": round(w["tips"], 2),
            "incentives": round(w["incentives"], 2),
            "hours_worked": round(w["hours_worked"], 2),
            "trips_count": int(w["trips_count"]),
            "gas_expense": round(w["gas_expense"], 2),
            "other_expenses": round(w["other_expenses"], 2),
            "notes": "; ".join(w["notes"]),
        })

    return {
        "format": fmt,
        "header_row_index": hdr_idx,
        "headers": headers,
        "rows_parsed": raw_count,
        "rows_skipped": skipped_count,
        "purposes_seen": sorted(purposes_seen),
        "total_miles": round(sum(w["mileage"] for w in weekly_list), 2),
        "total_earnings": round(sum(w["base_pay"] + w["tips"] + w["incentives"] for w in weekly_list), 2),
        "weeks": weekly_list,
    }


def preview_stride_import(conn: sqlite3.Connection, raw_text: str, filter_purpose: str = "all") -> dict[str, Any]:
    parsed = parse_stride_or_spark_csv(raw_text, filter_purpose=filter_purpose)
    existing_rows = {
        r["week_start"]: dict(r)
        for r in conn.execute("SELECT id, week_start, mileage, base_pay, tips, incentives, trips_count FROM spark_entries").fetchall()
    }
    for w in parsed["weeks"]:
        ex = existing_rows.get(w["week_start"])
        w["exists"] = ex is not None
        w["existing_miles"] = round(float(ex["mileage"] or 0), 2) if ex else 0.0
        w["existing_id"] = int(ex["id"]) if ex else None
    parsed["existing_weeks_count"] = sum(1 for w in parsed["weeks"] if w["exists"])
    return parsed


def commit_stride_import(
    conn: sqlite3.Connection,
    weeks: list[dict[str, Any]],
    mode: str = "add",
    source_label: str = "Stride import",
) -> dict[str, Any]:
    """Commit parsed weekly buckets into spark_entries.
    mode:
      - 'add': add imported miles/pay onto existing week row (or create new)
      - 'replace_miles': replace mileage on existing week row (keep pay)
      - 'skip_existing': only insert weeks not already in spark_entries
    """
    m = (mode or "add").strip().lower()
    inserted = updated = skipped = 0
    total_miles = 0.0

    for w in weeks or []:
        ws = str(w.get("week_start") or "").strip()
        we = str(w.get("week_end") or "").strip()
        if not ws:
            continue
        if not we:
            d = _parse_date(ws)
            we = (d + dt.timedelta(days=6)).isoformat() if d else ws
        miles = max(0.0, float(w.get("mileage") or 0))
        base = max(0.0, float(w.get("base_pay") or 0))
        tips = max(0.0, float(w.get("tips") or 0))
        inc = max(0.0, float(w.get("incentives") or 0))
        hrs = max(0.0, float(w.get("hours_worked") or 0))
        trips = max(0, int(w.get("trips_count") or 0))
        gas = max(0.0, float(w.get("gas_expense") or 0))
        other_exp = max(0.0, float(w.get("other_expenses") or 0))
        note = str(w.get("notes") or "").strip()
        tag = f"[{source_label}]" + (f" {note}" if note else "")

        ex = conn.execute("SELECT * FROM spark_entries WHERE week_start = ? ORDER BY id ASC LIMIT 1", (ws,)).fetchone()
        if ex:
            if m == "skip_existing":
                skipped += 1
                continue
            prev_notes = str(ex["notes"] or "").strip()
            new_notes = f"{prev_notes} | {tag}".strip(" |") if tag not in prev_notes else prev_notes
            if m == "replace_miles":
                conn.execute(
                    """UPDATE spark_entries SET mileage=?, notes=? WHERE id=?""",
                    (round(miles, 2), new_notes[:400], ex["id"]),
                )
            else:
                conn.execute(
                    """UPDATE spark_entries
                       SET mileage = ROUND(mileage + ?, 2),
                           base_pay = ROUND(base_pay + ?, 2),
                           tips = ROUND(tips + ?, 2),
                           incentives = ROUND(incentives + ?, 2),
                           hours_worked = ROUND(hours_worked + ?, 2),
                           trips_count = trips_count + ?,
                           gas_expense = ROUND(gas_expense + ?, 2),
                           other_expenses = ROUND(other_expenses + ?, 2),
                           notes = ?
                       WHERE id = ?""",
                    (miles, base, tips, inc, hrs, trips, gas, other_exp, new_notes[:400], ex["id"]),
                )
            updated += 1
            total_miles += miles
        else:
            conn.execute(
                """INSERT INTO spark_entries (
                    week_start, week_end, base_pay, tips, incentives, mileage, hours_worked,
                    trips_count, gas_expense, other_expenses, notes, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                (ws, we, round(base, 2), round(tips, 2), round(inc, 2), round(miles, 2), round(hrs, 2), trips, round(gas, 2), round(other_exp, 2), tag[:400]),
            )
            inserted += 1
            total_miles += miles

    conn.commit()
    return {
        "ok": True,
        "inserted_weeks": inserted,
        "updated_weeks": updated,
        "skipped_weeks": skipped,
        "total_miles": round(total_miles, 2),
    }
