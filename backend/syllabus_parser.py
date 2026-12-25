"""Syllabus parser & semester-prep helpers for LifeLedger School & Assignments.

Supports:
  - PDF syllabi (reusing stdlib FlateDecode extractor from backend.workout_plans)
  - CSV schedules / Canvas-style exports
  - iCalendar (.ics) assignment feeds (Canvas, Blackboard, Brightspace/D2L, Moodle)
  - Plain text / Markdown / pasted syllabus text
"""

from __future__ import annotations

import base64
import csv
import datetime as dt
import io
import json
import re
from typing import Any

from backend.workout_plans import extract_pdf_text

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

DEFAULT_TERM_START_MMDD = {
    "Spring": "01-13",
    "Summer": "05-18",
    "Fall": "08-24",
    "Winter": "01-05",
}


def _clean_space(s: str) -> str:
    return re.sub(r"[ \t]+", " ", str(s or "")).strip()


def _classify_type(title: str) -> str:
    t = title.lower()
    if re.search(r"\b(final exam|final test|midterm|mid-term|exam|test)\b", t):
        return "exam"
    if re.search(r"\b(quiz|pop quiz|check-in quiz)\b", t):
        return "quiz"
    if re.search(r"\b(project|presentation|capstone|demo|poster)\b", t):
        return "project"
    if re.search(r"\b(paper|essay|report|thesis|draft|reflection)\b", t):
        return "paper"
    if re.search(r"\b(lab|laboratory|practicum|experiment)\b", t):
        return "lab"
    if re.search(r"\b(reading|chapter|ch\.|textbook)\b", t):
        return "reading"
    if re.search(r"\b(discussion|forum|post|response|peer review)\b", t):
        return "discussion"
    return "homework"


def _classify_priority(atype: str, weight_pct: float | None, title: str) -> str:
    t = title.lower()
    if atype == "exam" or "final" in t or "midterm" in t or (weight_pct is not None and weight_pct >= 15):
        return "high"
    if atype in ("project", "paper") or (weight_pct is not None and weight_pct >= 8):
        return "high"
    if atype in ("reading", "discussion") or (weight_pct is not None and weight_pct < 3):
        return "low"
    return "medium"


def _extract_time(text: str) -> str:
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)\b", text, re.I)
    if m:
        hh = int(m.group(1))
        mm = int(m.group(2) or 0)
        ap = m.group(3).lower().replace(".", "")
        if ap == "pm" and hh < 12:
            hh += 12
        elif ap == "am" and hh == 12:
            hh = 0
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            return f"{hh:02d}:{mm:02d}"
    m2 = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", text)
    if m2:
        return f"{int(m2.group(1)):02d}:{int(m2.group(2)):02d}"
    return ""


def _extract_weight(text: str) -> float | None:
    m = re.search(r"(?:worth\s+|weight[:\s]+)?(\d{1,3}(?:\.\d+)?)\s*%", text, re.I)
    if m:
        v = float(m.group(1))
        if 0 < v <= 100:
            return round(v, 2)
    return None


def _parse_date(line: str, default_year: int, term: str | None = None, start_date: str | None = None) -> tuple[str | None, str]:
    """Extract first recognizable date from a line; returns (YYYY-MM-DD or None, matched_text)."""
    # ISO YYYY-MM-DD
    m = re.search(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", line)
    if m:
        try:
            d = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            return d.isoformat(), m.group(0)
        except ValueError:
            pass

    # M/D/YYYY or M/D
    m = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", line)
    if m:
        mo, dy = int(m.group(1)), int(m.group(2))
        yr_raw = m.group(3)
        if yr_raw:
            yr = int(yr_raw)
            if yr < 100:
                yr += 2000
        else:
            yr = default_year
            if term and term.lower() == "fall" and mo <= 2:
                yr += 1
        try:
            d = dt.date(yr, mo, dy)
            return d.isoformat(), m.group(0)
        except ValueError:
            pass

    # Month Name D[, YYYY]
    mo_pat = r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(20\d{2}))?\b"
    m = re.search(mo_pat, line, re.I)
    if m:
        mo = MONTH_MAP.get(m.group(1).lower().rstrip("."), 0)
        dy = int(m.group(2))
        yr = int(m.group(3)) if m.group(3) else default_year
        if not m.group(3) and term and term.lower() == "fall" and mo <= 2:
            yr += 1
        if mo:
            try:
                d = dt.date(yr, mo, dy)
                return d.isoformat(), m.group(0)
            except ValueError:
                pass

    # Week N (if semester start_date known)
    if start_date:
        mw = re.search(r"\bweek\s+(\d{1,2})\b", line, re.I)
        if mw:
            wn = int(mw.group(1))
            if 1 <= wn <= 24:
                try:
                    sd = dt.date.fromisoformat(start_date[:10])
                    # Default due Friday of that week
                    offset = (wn - 1) * 7 + min(4, max(0, 4 - sd.weekday()))
                    return (sd + dt.timedelta(days=offset)).isoformat(), mw.group(0)
                except ValueError:
                    pass

    return None, ""


def _parse_csv_syllabus(text: str, default_year: int, term: str | None, start_date: str | None) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    try:
        reader = csv.DictReader(io.StringIO(text.strip()))
        if not reader.fieldnames:
            return []
        fmap = {f.strip().lower(): f for f in reader.fieldnames if f}
        title_k = next((fmap[k] for k in ("title", "assignment", "name", "item", "task", "event") if k in fmap), None)
        if not title_k:
            return []
        date_k = next((fmap[k] for k in ("due date", "due_date", "date", "due", "deadline") if k in fmap), None)
        time_k = next((fmap[k] for k in ("due time", "due_time", "time") if k in fmap), None)
        type_k = next((fmap[k] for k in ("type", "category", "assignment_type") if k in fmap), None)
        wt_k = next((fmap[k] for k in ("weight", "weight_pct", "percent", "points", "%") if k in fmap), None)
        notes_k = next((fmap[k] for k in ("notes", "description", "details") if k in fmap), None)
        for row in reader:
            title = _clean_space(row.get(title_k) or "")
            if not title:
                continue
            due_iso = None
            if date_k and row.get(date_k):
                due_iso, _ = _parse_date(str(row[date_k]), default_year, term, start_date)
            due_t = _extract_time(str(row.get(time_k) or "")) if time_k else ""
            raw_type = _clean_space(row.get(type_k) or "").lower() if type_k else ""
            atype = raw_type if raw_type in ("homework", "exam", "quiz", "project", "paper", "lab", "reading", "discussion") else _classify_type(title)
            wt = None
            if wt_k and row.get(wt_k):
                mw = re.search(r"(\d{1,3}(?:\.\d+)?)", str(row[wt_k]))
                if mw:
                    v = float(mw.group(1))
                    if 0 < v <= 100:
                        wt = round(v, 2)
            prio = _classify_priority(atype, wt, title)
            items.append({
                "title": title[:160],
                "assignment_type": atype,
                "priority": prio,
                "due_date": due_iso,
                "due_time": due_t,
                "weight_pct": wt,
                "est_minutes": 90 if atype == "exam" else 60 if atype in ("project", "paper", "lab") else 45,
                "notes": _clean_space(row.get(notes_k) or "")[:300] if notes_k else "",
            })
    except Exception:
        return []
    return items


def _parse_ics_syllabus(text: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Parse iCalendar (.ics) assignment feeds exported from Canvas/Blackboard/D2L/Moodle."""
    # Unfold folded lines
    unfolded = re.sub(r"\r?\n[ \t]", "", text)
    course_name = ""
    mc = re.search(r"^X-WR-CALNAME:(.+)$", unfolded, re.M)
    if mc:
        course_name = _clean_space(mc.group(1))
    items: list[dict[str, Any]] = []
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", unfolded, re.S):
        ms = re.search(r"^SUMMARY(?:;[^:]*)?:(.+)$", block, re.M)
        if not ms:
            continue
        title = _clean_space(ms.group(1).replace("\\,", ",").replace("\\;", ";"))
        if not title:
            continue
        due_iso = None
        due_t = ""
        md = re.search(r"^DTSTART(?:;[^:]*)?:(\d{8})(?:T(\d{2})(\d{2}))?", block, re.M)
        if md:
            ds = md.group(1)
            due_iso = f"{ds[0:4]}-{ds[4:6]}-{ds[6:8]}"
            if md.group(2) and md.group(3):
                due_t = f"{md.group(2)}:{md.group(3)}"
        mdesc = re.search(r"^DESCRIPTION(?:;[^:]*)?:(.+)$", block, re.M)
        notes = _clean_space(mdesc.group(1).replace("\\n", " ").replace("\\,", ","))[:260] if mdesc else ""
        atype = _classify_type(title)
        items.append({
            "title": title[:160],
            "assignment_type": atype,
            "priority": _classify_priority(atype, None, title),
            "due_date": due_iso,
            "due_time": due_t,
            "weight_pct": None,
            "est_minutes": 90 if atype == "exam" else 60 if atype in ("project", "paper", "lab") else 45,
            "notes": notes,
        })
    return {"name": course_name}, items


def parse_syllabus_text(
    raw_text: str,
    default_year: int | None = None,
    term: str | None = None,
    start_date: str | None = None,
) -> dict[str, Any]:
    """Extract course metadata, grade breakdown weights, and assignments from syllabus text."""
    text = str(raw_text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    now = dt.date.today()
    yr = int(default_year) if default_year else now.year
    warnings: list[str] = []

    term_guess = term or ""
    year_guess = yr
    mt = re.search(r"\b(Spring|Summer|Fall|Winter)\s+(20\d{2})\b", text, re.I)
    if mt:
        term_guess = term_guess or mt.group(1).capitalize()
        year_guess = int(mt.group(2))
        if not default_year:
            yr = year_guess

    # Course header detection (code + name)
    code = ""
    cname = ""
    m_code = re.search(r"\b([A-Z]{2,5})[- ]?(\d{3,4}[A-Z]?)\b", text[:1200])
    if m_code:
        code = f"{m_code.group(1)} {m_code.group(2)}"
    lines = [_clean_space(ln) for ln in text.split("\n") if _clean_space(ln)]
    for ln in lines[:12]:
        if re.search(r"(syllabus|course\s+outline|university|college|department)", ln, re.I) and len(ln) < 80:
            if not cname and code and code.replace(" ", "") in ln.replace(" ", "").upper():
                cleaned = re.sub(r"\s*[-–:|]*\s*syllabus.*$", "", ln, flags=re.I).strip()
                cleaned = re.sub(re.escape(code), "", cleaned, flags=re.I).strip(" -–:|")
                if len(cleaned) >= 3:
                    cname = cleaned[:80]
            continue
        if code and not cname and code.split()[0] in ln.upper():
            cleaned = re.sub(r"\b" + re.escape(code.split()[0]) + r"[- ]?" + re.escape(code.split()[1]) + r"\b", "", ln, flags=re.I).strip(" -–:|")
            cleaned = re.sub(r"\s*[-–:|]*\s*syllabus.*$", "", cleaned, flags=re.I).strip()
            if 3 <= len(cleaned) <= 90:
                cname = cleaned
                break
    if not cname and lines:
        first_clean = re.sub(r"\s*[-–:|]*\s*syllabus.*$", "", lines[0], flags=re.I).strip()
        if 3 <= len(first_clean) <= 90:
            cname = first_clean

    # Credits
    credits = 3.0
    m_cr = re.search(r"\b(\d(?:\.\d)?)\s*(?:credit\s*hours?|credits?|cr\.?)\b", text[:2500], re.I)
    if m_cr:
        cv = float(m_cr.group(1))
        if 0.5 <= cv <= 12:
            credits = cv

    # Instructor / Email / Office Hours / Room / Schedule
    def _field(pat: str) -> str:
        mf = re.search(pat, text[:3500], re.I | re.M)
        return _clean_space(mf.group(1))[:100] if mf else ""

    instructor = _field(r"(?:instructor|professor|faculty|taught by)\s*[:\-]\s*([^\n]+)")
    email = _field(r"(?:email|e-mail)\s*[:\-]\s*([a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})")
    office_hours = _field(r"office\s*hours?\s*[:\-]\s*([^\n]+)")
    room = _field(r"(?:room|location|classroom|building)\s*[:\-]\s*([^\n]+)")
    schedule = _field(r"(?:class\s*times?|meeting\s*times?|schedule|meets)\s*[:\-]\s*([^\n]+)")
    m_book = re.search(r"(?:textbook|book)[^\n]{0,60}\$(\d{1,4}(?:\.\d{2})?)", text, re.I)
    book_cost = round(float(m_book.group(1)), 2) if m_book else 0.0

    # Grade breakdown weights (e.g. "Homework: 25%", "Midterm Exam 20%", etc.)
    grade_weights: list[dict[str, Any]] = []
    seen_gw: set[str] = set()
    gw_re = re.compile(r"^([A-Za-z][A-Za-z0-9 &/\-]{2,36}?)\s*(?::|-|–|\.{2,}|\s)\s*(\d{1,3}(?:\.\d+)?)\s*%")
    in_grading = False
    for ln in lines:
        if re.search(r"\b(grading|grade breakdown|evaluation|assessment|course weights)\b", ln, re.I) and len(ln) < 60:
            in_grading = True
            continue
        if in_grading and re.search(r"\b(schedule|calendar|policies|late work|attendance|integrity|disability)\b", ln, re.I) and len(ln) < 60:
            in_grading = False
            continue
        mg = gw_re.match(ln)
        if mg and (in_grading or re.search(r"\b(homework|exam|quiz|midterm|final|project|paper|lab|participation|attendance|discussion|reading|essay|assignment)\b", mg.group(1), re.I)):
            lbl = _clean_space(mg.group(1))
            wt = round(float(mg.group(2)), 2)
            if 0 < wt <= 100 and lbl.lower() not in seen_gw:
                seen_gw.add(lbl.lower())
                grade_weights.append({"label": lbl, "weight_pct": wt})

    # Assignment / Schedule extraction
    items: list[dict[str, Any]] = []
    seen_items: set[tuple[str, str]] = set()
    assign_kw = re.compile(
        r"\b(hw|homework|assignment|quiz|exam|midterm|mid-term|final|project|paper|essay|lab|report|draft|presentation|discussion|reading|ch\.?\s*\d+|problem\s*set|pset|milestone|due|deliverable|exam\s*\d+)\b",
        re.I,
    )
    skip_line = re.compile(r"^(office hours|instructor|professor|email|phone|room|building|prerequisites|copyright|page \d+|table of contents)", re.I)
    for ln in lines:
        if skip_line.match(ln) or len(ln) < 5 or len(ln) > 220:
            continue
        due_iso, matched_dt = _parse_date(ln, yr, term_guess or None, start_date)
        has_kw = bool(assign_kw.search(ln))
        if not has_kw:
            continue
        if not due_iso and not re.search(r"\b(midterm|final exam|final project|term paper|essay\s*\d+|lab\s*\d+|hw\s*\d+|homework\s*\d+|quiz\s*\d+|assignment\s*\d+)\b", ln, re.I):
            continue
        # Clean title by stripping matched date prefix/suffix, bullet markers, and trailing weights
        title = ln
        if matched_dt:
            title = title.replace(matched_dt, " ")
        title = re.sub(r"^[\s•\-*·▪►]+", "", title)
        title = re.sub(r"^\s*(?:week\s*\d+|wk\.?\s*\d+|mon|tue|wed|thu|fri|sat|sun|monday|tuesday|wednesday|thursday|friday|saturday|sunday)[:\-–,\s]+", "", title, flags=re.I)
        title = re.sub(r"\b(?:due(?:\s+on|\s+by)?|submit\s+by)\s*[:\-]?\s*$", "", title, flags=re.I)
        title = re.sub(r"^\s*[:\-–|/,\.]+\s*|\s*[:\-–|/,\.]+\s*$", "", title)
        title = _clean_space(title)[:150]
        if len(title) < 3:
            continue
        key = (title.lower(), due_iso or "")
        if key in seen_items:
            continue
        seen_items.add(key)
        due_t = _extract_time(ln)
        wt = _extract_weight(ln)
        atype = _classify_type(title)
        prio = _classify_priority(atype, wt, title)
        items.append({
            "title": title,
            "assignment_type": atype,
            "priority": prio,
            "due_date": due_iso,
            "due_time": due_t,
            "weight_pct": wt,
            "est_minutes": 90 if atype == "exam" else 60 if atype in ("project", "paper", "lab") else 45,
            "notes": "",
        })

    if not items:
        warnings.append("No dated assignments were auto-detected. You can add rows manually below or try pasting just the Course Schedule section.")

    return {
        "course": {
            "code": code,
            "name": cname,
            "credits": credits,
            "instructor": instructor,
            "email": email,
            "office_hours": office_hours,
            "room": room,
            "schedule": schedule,
            "book_cost": book_cost,
        },
        "term_guess": term_guess or _guess_upcoming_term(now)[0],
        "year_guess": year_guess,
        "grade_weights": grade_weights[:12],
        "items": items[:120],
        "warnings": warnings,
        "raw_text_preview": text[:1500],
    }


def extract_syllabus_from_upload(
    filename: str = "",
    data_b64: str = "",
    raw_text: str = "",
    default_year: int | None = None,
    term: str | None = None,
    start_date: str | None = None,
) -> dict[str, Any]:
    """Unified entry point for PDF, CSV, ICS, TXT, MD, or pasted text syllabi."""
    ext = (filename or "").rsplit(".", 1)[-1].lower() if "." in (filename or "") else ""
    text = str(raw_text or "")
    warnings: list[str] = []

    if data_b64:
        b64_clean = data_b64.split(",", 1)[1] if "," in data_b64 else data_b64
        raw_bytes = base64.b64decode(b64_clean)
        if ext == "pdf" or raw_bytes.startswith(b"%PDF"):
            extracted, warn = extract_pdf_text(raw_bytes)
            text = (extracted + "\n" + text).strip()
            if warn:
                warnings.append(warn)
        else:
            decoded = raw_bytes.decode("utf-8", errors="replace")
            text = (decoded + "\n" + text).strip()

    now = dt.date.today()
    yr = int(default_year) if default_year else now.year

    if ext == "ics" or "BEGIN:VCALENDAR" in text[:400]:
        meta, items = _parse_ics_syllabus(text)
        return {
            "course": {"code": "", "name": meta.get("name", ""), "credits": 3.0, "instructor": "", "email": "", "office_hours": "", "room": "", "schedule": "", "book_cost": 0.0},
            "term_guess": term or _guess_upcoming_term(now)[0],
            "year_guess": yr,
            "grade_weights": [],
            "items": items[:150],
            "warnings": warnings if items else warnings + ["No VEVENT assignments found in this .ics file."],
            "raw_text_preview": text[:1000],
        }

    if ext == "csv" or ("," in text[:200] and re.search(r"title|assignment", text.split("\n", 1)[0], re.I)):
        csv_items = _parse_csv_syllabus(text, yr, term, start_date)
        if csv_items:
            return {
                "course": {"code": "", "name": "", "credits": 3.0, "instructor": "", "email": "", "office_hours": "", "room": "", "schedule": "", "book_cost": 0.0},
                "term_guess": term or _guess_upcoming_term(now)[0],
                "year_guess": yr,
                "grade_weights": [],
                "items": csv_items[:150],
                "warnings": warnings,
                "raw_text_preview": text[:1000],
            }

    res = parse_syllabus_text(text, default_year=yr, term=term, start_date=start_date)
    res["warnings"] = warnings + res.get("warnings", [])
    return res


def _guess_upcoming_term(today: dt.date) -> tuple[str, int, str]:
    m = today.month
    y = today.year
    if m <= 2:
        return "Spring", y, f"{y}-01-13"
    if m <= 5:
        return "Summer", y, f"{y}-05-18"
    if m <= 9:
        return "Fall", y, f"{y}-08-24"
    return "Spring", y + 1, f"{y + 1}-01-13"


def compute_semester_notify_status(conn: Any, settings: dict[str, Any]) -> dict[str, Any]:
    """Check if a start-of-semester prep notification should show right now."""
    enabled = str(settings.get("school_sem_notify_enabled", "true")).lower() != "false"
    try:
        days_before = max(1, min(90, int(settings.get("school_sem_notify_days_before", "14"))))
    except (TypeError, ValueError):
        days_before = 14
    notify_time = str(settings.get("school_sem_notify_time", "09:00") or "09:00")
    dismissed = str(settings.get("school_sem_notify_dismissed", "") or "").strip()

    custom_dates: dict[str, str] = {}
    raw_cd = str(settings.get("school_sem_notify_dates_json", "") or "").strip()
    if raw_cd:
        try:
            parsed = json.loads(raw_cd)
            if isinstance(parsed, dict):
                custom_dates = {str(k): str(v) for k, v in parsed.items()}
        except Exception:
            pass

    merged_dates = {**DEFAULT_TERM_START_MMDD, **custom_dates}
    today = dt.date.today()

    candidates: list[dict[str, Any]] = []
    # 1. Any planned/active semester in DB starting within window (or started within last 7 days with 0 courses)
    rows = conn.execute(
        """SELECT s.id, s.name, s.term, s.year, s.start_date, s.status,
                  (SELECT COUNT(*) FROM school_courses c WHERE c.semester_id = s.id) AS course_cnt
           FROM school_semesters s
           WHERE s.start_date IS NOT NULL AND s.start_date != ''
           ORDER BY s.start_date ASC"""
    ).fetchall()
    for r in rows:
        try:
            sd = dt.date.fromisoformat(str(r["start_date"])[:10])
        except ValueError:
            continue
        diff = (sd - today).days
        if -7 <= diff <= days_before and (r["status"] in ("planned", "active") or int(r["course_cnt"] or 0) == 0):
            key = f"sem:{r['id']}:{sd.isoformat()}"
            candidates.append({
                "key": key,
                "semester_id": int(r["id"]),
                "name": str(r["name"]),
                "term": str(r["term"]),
                "year": int(r["year"]),
                "start_date": sd.isoformat(),
                "days_until": diff,
                "course_count": int(r["course_cnt"] or 0),
                "source": "semester",
            })

    # 2. Fallback: upcoming seasonal calendar term start
    if not candidates:
        for yr in (today.year, today.year + 1):
            for term, mmdd in merged_dates.items():
                if not re.fullmatch(r"\d{2}-\d{2}", mmdd):
                    continue
                try:
                    sd = dt.date.fromisoformat(f"{yr}-{mmdd}")
                except ValueError:
                    continue
                diff = (sd - today).days
                if -5 <= diff <= days_before:
                    key = f"term:{term}:{yr}:{sd.isoformat()}"
                    candidates.append({
                        "key": key,
                        "semester_id": None,
                        "name": f"{term} {yr}",
                        "term": term,
                        "year": yr,
                        "start_date": sd.isoformat(),
                        "days_until": diff,
                        "course_count": 0,
                        "source": "calendar",
                    })
                    break
            if candidates:
                break

    upcoming = candidates[0] if candidates else None
    should_prompt = bool(enabled and upcoming and upcoming["key"] != dismissed)
    return {
        "enabled": enabled,
        "days_before": days_before,
        "notify_time": notify_time,
        "term_dates": merged_dates,
        "dismissed_key": dismissed,
        "upcoming": upcoming,
        "should_prompt": should_prompt,
    }
