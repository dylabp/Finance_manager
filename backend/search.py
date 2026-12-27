"""Fast, safe global full-app search across LifeLedger SQLite tables.

Searches record names, descriptions, categories, notes, tags, and dates across
every core module using parameterized LIKE queries. Intentionally excludes
passwords, vault secrets, API keys, crypto handles, and encrypted mail bodies.
"""

from __future__ import annotations

import sqlite3
from typing import Any


def _safe_query(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...]) -> list[sqlite3.Row]:
    try:
        return conn.execute(sql, params).fetchall()
    except sqlite3.OperationalError:
        return []


def _clip(text: Any, limit: int = 72) -> str:
    s = " ".join(str(text or "").split())
    if len(s) <= limit:
        return s
    return s[: limit - 1].rstrip() + "…"


def search_everything(conn: sqlite3.Connection, query: str, limit_per_group: int = 5, max_total: int = 45) -> dict[str, Any]:
    q = " ".join(str(query or "").split()).strip()
    if not q:
        return {"query": "", "total": 0, "results": []}

    pat = f"%{q}%"
    lim = max(1, min(10, int(limit_per_group)))
    results: list[dict[str, Any]] = []

    def add(group: str, icon: str, title: str, subtitle: str, view: str, *, subtab: str = "", badge: str = "", rec_id: Any = None) -> None:
        if len(results) >= max_total:
            return
        results.append({
            "group": group,
            "icon": icon,
            "title": _clip(title, 68),
            "subtitle": _clip(subtitle, 84),
            "view": view,
            "subtab": subtab,
            "badge": badge,
            "id": rec_id,
        })

    # 1. Accounts
    for r in _safe_query(
        conn,
        """SELECT id, name, institution, type, balance FROM accounts
           WHERE is_active = 1 AND (name LIKE ? OR institution LIKE ? OR type LIKE ? OR notes LIKE ?)
           ORDER BY name ASC LIMIT ?""",
        (pat, pat, pat, pat, lim),
    ):
        bal = float(r["balance"] or 0)
        add("Accounts", "▤", r["name"] or "Account", f"{r['institution'] or r['type']} • ${bal:,.2f}", "accounts", badge=str(r["type"] or "").replace("_", " "), rec_id=r["id"])

    # 2. Transactions
    for r in _safe_query(
        conn,
        """SELECT id, date, merchant, description, category, type, amount FROM transactions
           WHERE merchant LIKE ? OR description LIKE ? OR category LIKE ? OR tags LIKE ? OR notes LIKE ?
           ORDER BY date DESC, id DESC LIMIT ?""",
        (pat, pat, pat, pat, pat, lim),
    ):
        name = r["merchant"] or r["description"] or "Transaction"
        amt = float(r["amount"] or 0)
        add("Transactions", "⇄", name, f"{r['date']} • {r['category']} • ${amt:,.2f}", "transactions", badge=str(r["type"] or ""), rec_id=r["id"])

    # 3. Bills & Subscriptions
    for r in _safe_query(
        conn,
        """SELECT id, name, vendor, category, amount, next_due_date, status FROM subscriptions
           WHERE name LIKE ? OR vendor LIKE ? OR category LIKE ? OR notes LIKE ?
           ORDER BY status = 'active' DESC, next_due_date ASC LIMIT ?""",
        (pat, pat, pat, pat, lim),
    ):
        amt = float(r["amount"] or 0)
        add("Bills & Subs", "↻", r["name"] or "Bill", f"${amt:,.2f} • {r['category'] or 'Bill'}{(' • Due ' + str(r['next_due_date'])) if r['next_due_date'] else ''}", "subscriptions", badge=str(r["status"] or ""), rec_id=r["id"])

    # 4. Savings Goals
    for r in _safe_query(
        conn,
        """SELECT id, name, category, current_amount, target_amount FROM goals
           WHERE name LIKE ? OR category LIKE ? OR notes LIKE ?
           ORDER BY name ASC LIMIT ?""",
        (pat, pat, pat, lim),
    ):
        add("Goals", "◎", r["name"] or "Goal", f"${float(r['current_amount'] or 0):,.0f} / ${float(r['target_amount'] or 0):,.0f} • {r['category'] or 'Savings'}", "goals", rec_id=r["id"])

    # 5. Reminders & Tasks
    for r in _safe_query(
        conn,
        """SELECT id, title, due_date, priority, is_completed, notes FROM reminders
           WHERE title LIKE ? OR notes LIKE ? OR tags LIKE ? OR location LIKE ?
           ORDER BY is_completed ASC, due_date ASC, id DESC LIMIT ?""",
        (pat, pat, pat, pat, lim),
    ):
        sub = f"{'Done' if r['is_completed'] else ('Due ' + r['due_date'] if r['due_date'] else 'Open')} • {r['notes'] or r['priority'] or ''}".strip(" •")
        add("Reminders", "☑", r["title"] or "Reminder", sub, "reminders", badge="done" if r["is_completed"] else str(r["priority"] or ""), rec_id=r["id"])

    # 6. Notes
    for r in _safe_query(
        conn,
        """SELECT id, title, content, tags, updated_at FROM notes
           WHERE title LIKE ? OR content LIKE ? OR tags LIKE ?
           ORDER BY is_pinned DESC, updated_at DESC LIMIT ?""",
        (pat, pat, pat, lim),
    ):
        add("Notes", "✎", r["title"] or "Untitled Note", r["content"] or r["tags"] or "", "notes", rec_id=r["id"])

    # 7. Medications
    for r in _safe_query(
        conn,
        """SELECT id, name, dosage_amount, dosage_unit, purpose, pharmacy, is_active FROM medications
           WHERE name LIKE ? OR purpose LIKE ? OR prescriber LIKE ? OR pharmacy LIKE ? OR notes LIKE ?
           ORDER BY is_active DESC, name ASC LIMIT ?""",
        (pat, pat, pat, pat, pat, lim),
    ):
        dose = f"{r['dosage_amount'] or ''} {r['dosage_unit'] or ''}".strip()
        add("Medications", "💊", r["name"] or "Medication", f"{dose}{(' • ' + r['purpose']) if r['purpose'] else ''}".strip(" •"), "medications", rec_id=r["id"])

    # 8. Disc Golf Discs
    for r in _safe_query(
        conn,
        """SELECT id, name, brand, plastic, category, speed, glide, turn, fade FROM disc_golf_discs
           WHERE name LIKE ? OR brand LIKE ? OR plastic LIKE ? OR category LIKE ? OR notes LIKE ?
           ORDER BY name ASC LIMIT ?""",
        (pat, pat, pat, pat, pat, lim),
    ):
        has_fl = any(r[k] is not None for k in ("speed", "glide", "turn", "fade"))
        flight = "/".join("—" if r[k] is None else str(r[k]) for k in ("speed", "glide", "turn", "fade")) if has_fl else ""
        sub_txt = f"{r['brand'] or ''} {r['plastic'] or ''}".strip()
        if flight:
            sub_txt = f"{sub_txt} • {flight}".strip(" •")
        add("Disc Golf", "🥏", r["name"] or "Disc", sub_txt, "disc_golf", subtab="bag", badge=str(r["category"] or ""), rec_id=r["id"])

    # 9. Disc Golf Courses
    for r in _safe_query(
        conn,
        """SELECT id, name, layout, location, holes_count FROM disc_golf_courses
           WHERE name LIKE ? OR layout LIKE ? OR location LIKE ? OR notes LIKE ?
           ORDER BY name ASC LIMIT ?""",
        (pat, pat, pat, pat, lim),
    ):
        add("Disc Golf", "⛳", r["name"] or "Course", f"{r['layout'] or 'Main'} • {r['holes_count'] or 18} holes • {r['location'] or ''}".strip(" •"), "disc_golf", subtab="courses", rec_id=r["id"])

    # 10. Disc Golf Rounds
    for r in _safe_query(
        conn,
        """SELECT id, date, course_name, layout, notes FROM disc_golf_rounds
           WHERE course_name LIKE ? OR layout LIKE ? OR notes LIKE ?
           ORDER BY date DESC LIMIT ?""",
        (pat, pat, pat, lim),
    ):
        add("Disc Golf", "📊", r["course_name"] or "Round", f"{r['date']} • {r['layout'] or ''}{(' • ' + r['notes']) if r['notes'] else ''}".strip(" •"), "disc_golf", subtab="rounds", rec_id=r["id"])

    # 11. Running & Shoes
    for r in _safe_query(
        conn,
        """SELECT id, date, title, run_type, distance_mi, location FROM runs
           WHERE title LIKE ? OR run_type LIKE ? OR location LIKE ? OR notes LIKE ?
           ORDER BY date DESC LIMIT ?""",
        (pat, pat, pat, pat, lim),
    ):
        add("Running", "🏃", r["title"] or r["run_type"] or "Run", f"{r['date']} • {float(r['distance_mi'] or 0):.2f} mi • {r['location'] or ''}".strip(" •"), "running", rec_id=r["id"])

    for r in _safe_query(
        conn,
        """SELECT id, name, brand, status FROM running_shoes
           WHERE name LIKE ? OR brand LIKE ? OR notes LIKE ?
           ORDER BY name ASC LIMIT ?""",
        (pat, pat, pat, lim),
    ):
        add("Running", "👟", r["name"] or "Shoe", f"{r['brand'] or ''} • {r['status'] or 'active'}".strip(" •"), "running", subtab="shoes", rec_id=r["id"])

    # 12. School Courses & Assignments
    for r in _safe_query(
        conn,
        """SELECT id, code, name, credits, grade FROM school_courses
           WHERE code LIKE ? OR name LIKE ? OR notes LIKE ?
           ORDER BY name ASC LIMIT ?""",
        (pat, pat, pat, lim),
    ):
        add("School", "🎓", f"{r['code'] + ' — ' if r['code'] else ''}{r['name'] or 'Course'}", f"{r['credits'] or 0} credits{(' • Grade ' + r['grade']) if r['grade'] else ''}", "school", rec_id=r["id"])

    for r in _safe_query(
        conn,
        """SELECT id, title, course_label, due_date, status FROM assignments
           WHERE title LIKE ? OR course_label LIKE ? OR assignment_type LIKE ? OR notes LIKE ?
           ORDER BY due_date ASC, id DESC LIMIT ?""",
        (pat, pat, pat, pat, lim),
    ):
        add("School", "📝", r["title"] or "Assignment", f"{r['course_label'] or 'Class'} • Due {r['due_date'] or 'TBD'}", "assignments", badge=str(r["status"] or ""), rec_id=r["id"])

    # 13. Vehicles & Maintenance
    for r in _safe_query(
        conn,
        """SELECT id, name, year, make, model, license_plate, odometer FROM vehicles
           WHERE name LIKE ? OR make LIKE ? OR model LIKE ? OR license_plate LIKE ? OR notes LIKE ?
           ORDER BY name ASC LIMIT ?""",
        (pat, pat, pat, pat, pat, lim),
    ):
        add("Vehicles", "🚗", r["name"] or f"{r['year'] or ''} {r['make'] or ''} {r['model'] or ''}".strip(), f"{int(r['odometer'] or 0):,} mi{(' • ' + r['license_plate']) if r['license_plate'] else ''}", "vehicles", rec_id=r["id"])

    for r in _safe_query(
        conn,
        """SELECT id, name, category, last_done_date, notes FROM vehicle_maintenance
           WHERE name LIKE ? OR category LIKE ? OR notes LIKE ?
           ORDER BY id DESC LIMIT ?""",
        (pat, pat, pat, lim),
    ):
        add("Vehicles", "🔧", r["name"] or "Maintenance", f"{r['category'] or ''}{(' • Last ' + r['last_done_date']) if r['last_done_date'] else ''}".strip(" •"), "vehicles", rec_id=r["id"])

    # 14. Jobs & Shifts
    for r in _safe_query(
        conn,
        """SELECT id, name, role, pay_type, hourly_rate FROM jobs
           WHERE name LIKE ? OR role LIKE ? OR notes LIKE ?
           ORDER BY is_active DESC, name ASC LIMIT ?""",
        (pat, pat, pat, lim),
    ):
        add("Work", "💼", r["name"] or "Job", f"{r['role'] or r['pay_type'] or ''}", "paystubs", rec_id=r["id"])

    for r in _safe_query(
        conn,
        """SELECT id, job_name, date, start_time, end_time, notes FROM work_shifts
           WHERE job_name LIKE ? OR date LIKE ? OR notes LIKE ?
           ORDER BY date DESC LIMIT ?""",
        (pat, pat, pat, lim),
    ):
        add("Work", "⏰", f"{r['job_name'] or 'Shift'} ({r['date']})", f"{r['start_time'] or ''}–{r['end_time'] or ''} {r['notes'] or ''}".strip(), "work_schedule", rec_id=r["id"])

    # 15. Shopping
    for r in _safe_query(
        conn,
        """SELECT id, name, aisle, store, is_checked FROM shopping_items
           WHERE name LIKE ? OR aisle LIKE ? OR store LIKE ? OR notes LIKE ?
           ORDER BY is_checked ASC, id DESC LIMIT ?""",
        (pat, pat, pat, pat, lim),
    ):
        add("Shopping", "🛒", r["name"] or "Item", f"{r['store'] or ''}{(' • ' + r['aisle']) if r['aisle'] else ''}".strip(" •"), "shopping", badge="done" if r["is_checked"] else "", rec_id=r["id"])

    # 16. People & Appointments
    for r in _safe_query(
        conn,
        """SELECT id, name, nickname, default_notes FROM saved_people
           WHERE name LIKE ? OR nickname LIKE ? OR default_notes LIKE ?
           ORDER BY name ASC LIMIT ?""",
        (pat, pat, pat, lim),
    ):
        add("People", "👤", r["name"] or "Person", r["nickname"] or r["default_notes"] or "", "disc_golf", subtab="people", rec_id=r["id"])

    for r in _safe_query(
        conn,
        """SELECT id, title, category, date, time, location FROM appointments
           WHERE title LIKE ? OR category LIKE ? OR location LIKE ? OR notes LIKE ?
           ORDER BY date DESC LIMIT ?""",
        (pat, pat, pat, pat, lim),
    ):
        add("Calendar", "📅", r["title"] or "Appointment", f"{r['date'] or ''} {r['time'] or ''} • {r['location'] or r['category'] or ''}".strip(" •"), "calendar", subtab="appointments", rec_id=r["id"])

    for r in _safe_query(
        conn,
        """SELECT id, title, category, next_due_date, interval_value, interval_unit FROM upkeep_items
           WHERE title LIKE ? OR category LIKE ? OR notes LIKE ?
           ORDER BY next_due_date ASC LIMIT ?""",
        (pat, pat, pat, lim),
    ):
        add("Vehicles & Upkeep", "🔧", r["title"] or "Upkeep Item", f"{r['category'] or 'upkeep'} • Every {r['interval_value'] or 1} {r['interval_unit'] or 'months'}{(' • Due ' + str(r['next_due_date'])) if r['next_due_date'] else ''}", "vehicles", subtab="upkeep", rec_id=r["id"])

    # 17. File Cabinet metadata (never decrypts content)
    for r in _safe_query(
        conn,
        """SELECT id, title, doc_type, filename, issuer, tags FROM file_cabinet_items
           WHERE title LIKE ? OR filename LIKE ? OR doc_type LIKE ? OR issuer LIKE ? OR tags LIKE ? OR notes LIKE ?
           ORDER BY updated_at DESC LIMIT ?""",
        (pat, pat, pat, pat, pat, pat, lim),
    ):
        add("File Cabinet", "🗄", r["title"] or r["filename"] or "File", f"{r['doc_type'] or 'Document'}{(' • ' + r['issuer']) if r['issuer'] else ''}", "file_cabinet", rec_id=r["id"])

    return {"query": q, "total": len(results), "results": results}
