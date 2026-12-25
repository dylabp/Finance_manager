"""Workout Plans backend module: CRUD, CSV/PDF/text parsing, experimental intensity scale,
routine assignment, and one-click workout logging. Zero external dependencies (Python stdlib).
"""

from __future__ import annotations

import base64
import csv
import datetime as dt
import io
import json
import re
import sqlite3
import zlib
from typing import Any

DAY_NAME_TO_IDX = {
    "mon": 1, "monday": 1,
    "tue": 2, "tues": 2, "tuesday": 2,
    "wed": 3, "wednesday": 3,
    "thu": 4, "thur": 4, "thurs": 4, "thursday": 4,
    "fri": 5, "friday": 5,
    "sat": 6, "saturday": 6,
    "sun": 0, "sunday": 0,
}

VALID_WORKOUT_TYPES = {
    "strength", "hypertrophy", "cardio", "running", "hiit",
    "mobility", "calisthenics", "hybrid", "sports", "other",
}


def compute_intensity_suggestion(
    sets: int = 0,
    reps: str = "",
    duration_mins: float = 0,
    workout_type: str = "strength",
) -> str:
    """Experimental heuristic that estimates a suggested RPE/effort label from reps or time."""
    rtxt = str(reps or "").strip().lower()
    wt = str(workout_type or "strength").lower()
    if "amrap" in rtxt or "failure" in rtxt:
        return "RPE 9–10 (Max)"
    m_rng = re.search(r"(\d+)\s*[-–to]+\s*(\d+)", rtxt)
    m_num = re.search(r"(\d+)", rtxt)
    if re.search(r"\b(?:s|sec|secs|second|seconds)\b", rtxt) and m_num and "set" not in rtxt:
        secs = int(m_num.group(1))
        if secs >= 60:
            return "RPE 7–8 (Endurance)"
        return "RPE 6–7 (Hold)"
    if duration_mins and duration_mins > 0 and not rtxt:
        if wt == "hiit":
            return "RPE 8–9 (Hard Intervals)"
        if duration_mins >= 45:
            return "RPE 6–7 (Steady)"
        return "RPE 5–6 (Moderate)"
    if m_rng or m_num:
        avg_reps = (int(m_rng.group(1)) + int(m_rng.group(2))) / 2.0 if m_rng else float(int(m_num.group(1)))
        if avg_reps <= 5:
            return "RPE 8–9 (Heavy / Low Rep)"
        if avg_reps <= 10:
            return "RPE 7.5–8.5 (Strength/Size)"
        if avg_reps <= 15:
            return "RPE 7 (Hypertrophy)"
        return "RPE 6–7 (High Rep / Endur.)"
    if sets >= 4:
        return "RPE 7–8"
    return ""


def _normalize_day_idx(label: str) -> int:
    low = str(label or "").lower()
    for name, idx in DAY_NAME_TO_IDX.items():
        if re.search(rf"\b{name}\b", low):
            return idx
    return -1


def _clean_item(raw: dict[str, Any], idx: int = 0, auto_intensity: bool = False) -> dict[str, Any]:
    ex = str(raw.get("exercise") or raw.get("title") or "").strip()[:140]
    wt = str(raw.get("workout_type") or "strength").strip().lower()
    if wt not in VALID_WORKOUT_TYPES:
        wt = "strength"
    try:
        sets = max(0, int(raw.get("sets") or 0))
    except (TypeError, ValueError):
        sets = 0
    reps = str(raw.get("reps") or "").strip()[:40]
    try:
        rest_sec = max(0, int(raw.get("rest_sec") or 0))
    except (TypeError, ValueError):
        rest_sec = 0
    try:
        dur = max(0.0, float(raw.get("duration_mins") or 0))
    except (TypeError, ValueError):
        dur = 0.0
    day_label = str(raw.get("day_label") or "Day 1").strip()[:60]
    dow = raw.get("day_of_week")
    if dow in (None, ""):
        dow_i = _normalize_day_idx(day_label)
    else:
        try:
            dow_i = int(dow)
        except (TypeError, ValueError):
            dow_i = _normalize_day_idx(day_label)
    if dow_i < -1 or dow_i > 6:
        dow_i = -1
    inten = str(raw.get("intensity_scale") or "").strip()[:40]
    if not inten and auto_intensity:
        inten = compute_intensity_suggestion(sets, reps, dur, wt)
    return {
        "day_label": day_label or "Day 1",
        "day_of_week": dow_i,
        "exercise": ex,
        "workout_type": wt,
        "sets": sets,
        "reps": reps,
        "rest_sec": rest_sec,
        "duration_mins": dur,
        "target_weight": str(raw.get("target_weight") or "").strip()[:40],
        "intensity_scale": inten,
        "sort_order": int(raw.get("sort_order", idx)),
        "notes": str(raw.get("notes") or "").strip()[:300],
    }


def _decode_pdf_literal(s: str) -> str:
    """Decode simple PDF literal string escapes."""
    out = []
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "\\" and i + 1 < n:
            nxt = s[i + 1]
            mapping = {"n": "\n", "r": "\n", "t": " ", "b": "", "f": "\n", "(": "(", ")": ")", "\\": "\\"}
            if nxt in mapping:
                out.append(mapping[nxt])
                i += 2
                continue
            if nxt.isdigit():
                oct_s = nxt
                j = i + 2
                while j < n and len(oct_s) < 3 and s[j].isdigit():
                    oct_s += s[j]
                    j += 1
                try:
                    out.append(chr(int(oct_s, 8)))
                except ValueError:
                    pass
                i = j
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def extract_pdf_text(pdf_bytes: bytes) -> tuple[str, str]:
    """Best-effort stdlib PDF text extractor for standard text-based PDFs (e.g. Gemini/Docs exports)."""
    if not pdf_bytes or not pdf_bytes.startswith(b"%PDF"):
        return "", "File does not look like a valid PDF header."
    chunks: list[str] = []
    # 1. Decompress FlateDecode streams and collect content blocks
    stream_pat = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.S)
    raw_streams = stream_pat.findall(pdf_bytes)
    decompressed_blobs: list[bytes] = []
    for st in raw_streams:
        for mode in (True, False):
            try:
                blob = zlib.decompress(st) if mode else st
                if b"Tj" in blob or b"TJ" in blob:
                    decompressed_blobs.append(blob)
                    break
            except Exception:
                continue
    if not decompressed_blobs:
        decompressed_blobs = [pdf_bytes]

    # Extract text from BT..ET blocks using (...) Tj and [...] TJ
    tj_pat = re.compile(r"\(((?:\\.|[^\\()])*)\)\s*Tj")
    tj_arr_pat = re.compile(r"\[((?:[^\[\]]|\((?:\\.|[^\\()])*\))*)\]\s*TJ")
    inner_str_pat = re.compile(r"\(((?:\\.|[^\\()])*)\)")

    for blob in decompressed_blobs:
        # Normalize Windows-1252 smart punctuation before converting bytes -> text
        cp1252_map = {
            0x91: "'", 0x92: "'", 0x93: '"', 0x94: '"',
            0x95: "•", 0x96: "–", 0x97: "—", 0xD7: "×",
        }
        txt = "".join(cp1252_map.get(b, chr(b)) for b in blob)
        # Normalize line breaks around Td/TD/T*/' operators
        lines_buf: list[str] = []
        for m in re.finditer(r"(\((?:\\.|[^\\()])*\)\s*Tj|\[(?:[^\[\]]|\((?:\\.|[^\\()])*\))*\]\s*TJ|T\*|Td|TD)", txt):
            tok = m.group(1)
            if tok in ("T*", "Td", "TD"):
                if lines_buf and lines_buf[-1] != "\n":
                    lines_buf.append("\n")
            elif tok.endswith("TJ"):
                am = tj_arr_pat.match(tok)
                if am:
                    parts = [_decode_pdf_literal(p) for p in inner_str_pat.findall(am.group(1))]
                    lines_buf.append("".join(parts))
            else:
                sm = tj_pat.match(tok)
                if sm:
                    lines_buf.append(_decode_pdf_literal(sm.group(1)))
        joined = "".join(lines_buf)
        if joined.strip():
            chunks.append(joined)

    full = "\n".join(chunks)
    # Keep printable ASCII + common Unicode symbols (×, –, —, •)
    full = re.sub(r"[^\x09\x0A\x20-\x7E\u00A0-\u00FF•–—‘’“”×]", " ", full)
    full = re.sub(r"[ \t]{2,}", " ", full)
    full = re.sub(r"\n{3,}", "\n\n", full).strip()

    if len(full) < 20:
        return full, (
            "Limited text could be extracted automatically (this PDF may be scanned or use custom font encoding). "
            "You can paste the workout text directly below or save the PDF filename as reference."
        )
    return full[:60000], "Extracted text from PDF (best-effort — please review rows before importing)."


def parse_csv_plan(csv_text: str, auto_intensity: bool = True) -> list[dict[str, Any]]:
    """Parse flexible CSV workout plans into structured items."""
    text = (csv_text or "").lstrip("\ufeff").strip()
    if not text:
        return []
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return []

    def _pick(row: dict[str, Any], keys: tuple[str, ...]) -> str:
        low_map = {str(k or "").strip().lower(): str(v or "").strip() for k, v in row.items()}
        for k in keys:
            if k in low_map and low_map[k]:
                return low_map[k]
        for lk, lv in low_map.items():
            if any(k in lk for k in keys) and lv:
                return lv
        return ""

    items: list[dict[str, Any]] = []
    for idx, row in enumerate(reader):
        ex = _pick(row, ("exercise", "movement", "workout", "name", "activity"))
        if not ex:
            continue
        day = _pick(row, ("day", "split", "session", "schedule")) or "Day 1"
        sets_raw = _pick(row, ("sets", "set"))
        reps_raw = _pick(row, ("reps", "rep"))
        dur_raw = _pick(row, ("duration", "minutes", "mins", "time"))
        rest_raw = _pick(row, ("rest", "rest_sec"))
        wt_raw = _pick(row, ("type", "category", "focus")) or "strength"
        w_raw = _pick(row, ("weight", "load"))
        int_raw = _pick(row, ("intensity", "rpe", "rir", "effort"))
        notes_raw = _pick(row, ("notes", "note", "cue", "instructions"))

        dur_val = 0.0
        if dur_raw:
            dm = re.search(r"(\d+(?:\.\d+)?)", dur_raw)
            if dm:
                dur_val = float(dm.group(1))
        rest_val = 0
        if rest_raw:
            rm = re.search(r"(\d+)", rest_raw)
            if rm:
                rest_val = int(rm.group(1))
                if "min" in rest_raw.lower():
                    rest_val *= 60
        items.append(
            _clean_item(
                {
                    "day_label": day,
                    "exercise": ex,
                    "workout_type": wt_raw,
                    "sets": sets_raw,
                    "reps": reps_raw,
                    "rest_sec": rest_val,
                    "duration_mins": dur_val,
                    "target_weight": w_raw,
                    "intensity_scale": int_raw,
                    "sort_order": idx,
                    "notes": notes_raw,
                },
                idx=idx,
                auto_intensity=auto_intensity,
            )
        )
    return items


def parse_text_plan(raw_text: str, auto_intensity: bool = True) -> list[dict[str, Any]]:
    """Smart parser for plain-text, Gemini markdown, AND multi-line table PDFs (e.g. Workout A / B guides)."""
    items: list[dict[str, Any]] = []
    cur_day = "Day 1"
    cur_type = "strength"
    cur_rest_sec = 0
    in_non_workout_section = False

    # Matches: "3. Workout A — Push & Squat Focus", "Day 1 - Push", "## Monday", "Upper Body"
    workout_hdr_re = re.compile(
        r"^(?:#{1,4}\s*|\*{2}|\d+[.)]\s+)?((?:workout\s+[a-z0-9]+|day\s*\d+|monday|tuesday|wednesday|thursday|friday|saturday|sunday|push\s+day|pull\s+day|leg\s+day|upper\s+body|lower\s+body|full\s*body)(?:\s*[—–\-:]\s*[^*\n]{0,55})?)(?:\*{2})?\s*:?\s*$",
        re.I,
    )
    # Matches non-exercise reference headers like "1. Six-Week Ramp-Up Schedule", "2. Tight-Room Setup & 4-Minute Warm-Up"
    ref_hdr_re = re.compile(r"^(?:\d+[.)]\s+|#{1,4}\s+)(?:.*?(?:schedule|ramp-?up|setup|warm-?up|getting started|overview|equipment|tips|notes|faq|nutrition|cool-?down))", re.I)
    # Pure standalone table column header / page footer / intro metadata
    skip_line_re = re.compile(r"^(?:exercise\s+sets\s*[×x]\s*reps|phase\s+frequency|page\s+\d+\s+of\s+\d+|.*workout\s+guide\s+page\s+\d+|equipment\s*:|getting\s+started\s*:)", re.I)
    # Inline or cell sets×reps token: "3 × 8–12", "3 × 10–12 / side", "3 × 8–10 / leg", "2 × 30–45 sec"
    sr_full_re = re.compile(
        r"^(\d+)\s*[x×]\s*(\d+(?:\s*[-–]\s*\d+)?(?:\s*(?:s|sec|secs|min|mins|ea|each)|\s*/\s*(?:side|leg|arm))?|amrap|failure)\b",
        re.I,
    )
    sets_reps_re = re.compile(
        r"(\d+)\s*(?:sets?\s*(?:of|x|×)\s*|[x×])\s*(\d+(?:\s*[-–]\s*[0-9]+)?(?:\s*(?:s|sec|secs|min|mins|ea|each)|\s*/\s*(?:side|leg|arm))?|amrap|failure)",
        re.I,
    )
    dur_re = re.compile(r"(\d+(?:\.\d+)?)\s*(?:min|mins|minute|minutes)\b", re.I)
    rest_re = re.compile(r"rest\s+(\d+)(?:\s*[-–]\s*(\d+))?\s*(s|sec|secs|seconds?|m|min|mins)?", re.I)
    int_re = re.compile(r"(rpe\s*\d+(?:\.\d+)?(?:\s*[-–]\s*\d+(?:\.\d+)?)?|\d+\s*rir|\d{2,3}\s*%\s*(?:1rm)?)", re.I)
    equip_re = re.compile(r"^(?:\d+\s+)?(?:dumbbell|dumbbells|kettlebell|kettlebells|barbell|bodyweight|band|bands|cable|bench|mat|pull-?up|ring|rings|trx|ez\s*bar|plate)\b", re.I)

    lines = [ln.strip() for ln in (raw_text or "").splitlines() if ln.strip()]
    i = 0
    while i < len(lines):
        line = lines[i]
        if skip_line_re.match(line):
            i += 1
            continue
        # Detect non-exercise reference sections (schedule / warm-up / setup)
        if ref_hdr_re.match(line) and not workout_hdr_re.match(line):
            in_non_workout_section = True
            i += 1
            continue
        # Detect workout day header (e.g., "3. Workout A — Push & Squat Focus")
        hm = workout_hdr_re.match(line)
        if hm and not sets_reps_re.search(line):
            lbl = hm.group(1).strip(" #*:-–—")
            if lbl and not re.search(r"alternate workout|perform on your next", line, re.I):
                cur_day = lbl[:55]
                in_non_workout_section = False
                ll = lbl.lower()
                if "cardio" in ll or "run" in ll:
                    cur_type = "cardio"
                elif "hiit" in ll:
                    cur_type = "hiit"
                elif "mobilit" in ll or "stretch" in ll:
                    cur_type = "mobility"
                else:
                    cur_type = "strength"
                i += 1
                continue

        # Track section rest interval ("Rest 60–90 seconds between sets.")
        rm_hdr = rest_re.search(line)
        if rm_hdr and not sets_reps_re.search(line):
            n1 = int(rm_hdr.group(1))
            n2 = int(rm_hdr.group(2)) if rm_hdr.group(2) else n1
            unit = (rm_hdr.group(3) or "s").lower()
            avg_r = round((n1 + n2) / 2)
            cur_rest_sec = avg_r * 60 if unit.startswith("m") else avg_r
            i += 1
            continue

        if in_non_workout_section:
            i += 1
            continue

        # CASE A: Multi-line table row — look ahead up to 3 lines for a standalone "3 × 8–12 ..." line!
        sr_table_idx = -1
        sr_table_match = None
        for look in range(1, min(4, len(lines) - i)):
            if skip_line_re.match(lines[i + look]) or workout_hdr_re.match(lines[i + look]):
                break
            m_cell = sr_full_re.match(lines[i + look])
            if m_cell:
                sr_table_idx = i + look
                sr_table_match = m_cell
                break
        if sr_table_match and not sr_full_re.match(line):
            header_lines = lines[i:sr_table_idx]
            name_parts: list[str] = []
            equip_parts: list[str] = []
            for hl in header_lines:
                if name_parts and (equip_re.match(hl) or re.match(r"^(?:or\s+)?bodyweight\b", hl, re.I)):
                    equip_parts.append(hl)
                elif name_parts and len(hl) <= 22 and hl.startswith("("):
                    name_parts.append(hl)
                else:
                    name_parts.append(hl)
            ex_name = " ".join(name_parts).strip(" :-–—")[:90]
            equip_txt = " ".join(equip_parts).strip()[:60]
            sets_v = int(sr_table_match.group(1))
            reps_v = sr_table_match.group(2).strip()
            # Collect description lines (How to Perform) until next exercise/header/footer
            # First line after sr_table_match might start with remainder of reps cell (ignore tiny trailing)
            j = sr_table_idx + 1
            desc_parts: list[str] = []
            while j < len(lines):
                cand = lines[j]
                if skip_line_re.match(cand) or workout_hdr_re.match(cand) or ref_hdr_re.match(cand):
                    break
                # Stop if THIS line begins the next exercise table row (look ahead 1–3 lines for next sets×reps cell)
                is_next_row = False
                for lk in range(1, min(4, len(lines) - j)):
                    if sr_full_re.match(lines[j + lk]):
                        # Avoid stopping if current line looks like a sentence ending in period
                        if len(cand) < 42 and not cand.endswith("."):
                            is_next_row = True
                        break
                if is_next_row:
                    break
                if len(desc_parts) < 10:
                    desc_parts.append(cand)
                j += 1
            notes_txt = " ".join(desc_parts).strip()[:300]
            im = int_re.search(line + " " + notes_txt)
            inten_v = im.group(1).strip().upper() if im else ""
            if ex_name and len(ex_name) >= 2 and not ex_name.lower().startswith("exercise"):
                items.append(
                    _clean_item(
                        {
                            "day_label": cur_day,
                            "exercise": ex_name,
                            "workout_type": cur_type,
                            "sets": sets_v,
                            "reps": reps_v,
                            "rest_sec": cur_rest_sec,
                            "duration_mins": 0.0,
                            "target_weight": equip_txt,
                            "intensity_scale": inten_v,
                            "sort_order": len(items),
                            "notes": notes_txt,
                        },
                        idx=len(items),
                        auto_intensity=auto_intensity,
                    )
                )
            i = j
            continue

        # CASE B: Single-line bullet / markdown / Gemini exercise line ("- Bench Press: 4x8-10 @ RPE 8")
        stripped = re.sub(r"^(?:[-•*●▪]|\d+[.)])\s+", "", line).replace("**", "").strip()
        if not stripped or len(stripped) < 3:
            i += 1
            continue
        sm = sets_reps_re.search(stripped)
        dm = dur_re.search(stripped)
        if not sm and not dm:
            i += 1
            continue
        # Skip prose lines like "Start with 30–40 minutes, 3–4 days per week"
        if re.match(r"^(?:start with|add a|focus on|perform |alternate |hold |lie |set hands|stand |take a|prop |brace |stop |watch |protect |week)", stripped, re.I):
            i += 1
            continue
        sets_v = int(sm.group(1)) if sm else 0
        reps_v = sm.group(2).strip() if sm else ""
        dur_v = float(dm.group(1)) if dm else 0.0
        rm = rest_re.search(stripped)
        rest_v = cur_rest_sec
        if rm:
            num = int(rm.group(1) or 0)
            unit = (rm.group(3) or "s").lower()
            rest_v = num * 60 if unit.startswith("m") else num
        im = int_re.search(stripped)
        inten_v = im.group(1).strip().upper() if im else ""
        cut_pos = len(stripped)
        for mobj in (sm, dm):
            if mobj:
                cut_pos = min(cut_pos, mobj.start())
        ex_name = stripped[:cut_pos].rstrip(" :-–—•|,(").strip()
        if not ex_name or len(ex_name) < 2:
            ex_name = stripped[:60]
        if len(ex_name) > 90:
            ex_name = ex_name[:90]
        if "rest day" in ex_name.lower() or ex_name.lower().startswith("note:"):
            i += 1
            continue
        items.append(
            _clean_item(
                {
                    "day_label": cur_day,
                    "exercise": ex_name,
                    "workout_type": cur_type,
                    "sets": sets_v,
                    "reps": reps_v,
                    "rest_sec": rest_v,
                    "duration_mins": dur_v,
                    "intensity_scale": inten_v,
                    "sort_order": len(items),
                    "notes": "",
                },
                idx=len(items),
                auto_intensity=auto_intensity,
            )
        )
        i += 1
    return items[:250]


def list_workout_plans(conn: sqlite3.Connection) -> dict[str, Any]:
    plans = [dict(r) for r in conn.execute("SELECT * FROM workout_plans ORDER BY is_active DESC, id DESC").fetchall()]
    all_items = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM workout_plan_items ORDER BY plan_id ASC, sort_order ASC, id ASC"
        ).fetchall()
    ]
    by_plan: dict[int, list[dict[str, Any]]] = {}
    for it in all_items:
        by_plan.setdefault(int(it["plan_id"]), []).append(it)
    routine_map = {
        int(r["id"]): dict(r)
        for r in conn.execute("SELECT id, name, frequency, days_json, scheduled_time, is_active FROM routines").fetchall()
    }
    for p in plans:
        p["items"] = by_plan.get(int(p["id"]), [])
        rid = p.get("routine_id")
        p["routine"] = routine_map.get(int(rid)) if rid else None
        days: list[str] = []
        seen = set()
        for it in p["items"]:
            dl = str(it.get("day_label") or "Day 1")
            if dl not in seen:
                seen.add(dl)
                days.append(dl)
        p["day_labels"] = days
    return {"plans": plans, "count": len(plans)}


def upsert_workout_plan(conn: sqlite3.Connection, body: dict[str, Any]) -> dict[str, Any]:
    pid = body.get("id")
    name = str(body.get("name") or "").strip()[:120]
    if not name:
        raise ValueError("Plan name is required.")
    wt = str(body.get("workout_type") or "strength").strip().lower()
    if wt not in VALID_WORKOUT_TYPES:
        wt = "strength"
    auto_int = bool(body.get("auto_intensity")) or str(body.get("intensity_mode") or "") != ""
    raw_pdf_b64 = ""
    if "source_pdf_base64" in body:
        cand_pdf = str(body.get("source_pdf_base64") or "").strip()
        if cand_pdf:
            if len(cand_pdf) > 3_600_000:
                raise ValueError("Attached PDF is too large for sync (max ~2.5 MB). You can still import its text without attaching the PDF.")
            raw_pdf_b64 = cand_pdf
    if pid:
        if "source_pdf_base64" in body:
            conn.execute(
                """UPDATE workout_plans SET
                    name=?, goal=?, difficulty=?, days_per_week=?, schedule_days=?, workout_type=?,
                    intensity_mode=?, start_date=?, source_kind=?, source_filename=?, raw_import_text=?,
                    source_pdf_base64=?, is_active=?, notes=?
                   WHERE id=?""",
                (
                    name,
                    str(body.get("goal") or "").strip()[:160],
                    str(body.get("difficulty") or "beginner").strip()[:40],
                    max(1, min(7, int(body.get("days_per_week") or 3))),
                    str(body.get("schedule_days") or "").strip()[:80],
                    wt,
                    str(body.get("intensity_mode") or "").strip()[:20],
                    str(body.get("start_date") or "").strip()[:10],
                    str(body.get("source_kind") or "manual").strip()[:20],
                    str(body.get("source_filename") or "").strip()[:120],
                    str(body.get("raw_import_text") or "")[:60000],
                    raw_pdf_b64,
                    1 if body.get("is_active", 1) in (1, True, "1", "true", "on") else 0,
                    str(body.get("notes") or "").strip()[:1000],
                    int(pid),
                ),
            )
        else:
            conn.execute(
                """UPDATE workout_plans SET
                    name=?, goal=?, difficulty=?, days_per_week=?, schedule_days=?, workout_type=?,
                    intensity_mode=?, start_date=?, source_kind=?, source_filename=?, raw_import_text=?,
                    is_active=?, notes=?
                   WHERE id=?""",
                (
                    name,
                    str(body.get("goal") or "").strip()[:160],
                    str(body.get("difficulty") or "beginner").strip()[:40],
                    max(1, min(7, int(body.get("days_per_week") or 3))),
                    str(body.get("schedule_days") or "").strip()[:80],
                    wt,
                    str(body.get("intensity_mode") or "").strip()[:20],
                    str(body.get("start_date") or "").strip()[:10],
                    str(body.get("source_kind") or "manual").strip()[:20],
                    str(body.get("source_filename") or "").strip()[:120],
                    str(body.get("raw_import_text") or "")[:60000],
                    1 if body.get("is_active", 1) in (1, True, "1", "true", "on") else 0,
                    str(body.get("notes") or "").strip()[:1000],
                    int(pid),
                ),
            )
        new_id = int(pid)
    else:
        cur = conn.execute(
            """INSERT INTO workout_plans (
                name, goal, difficulty, days_per_week, schedule_days, workout_type,
                intensity_mode, start_date, source_kind, source_filename, raw_import_text,
                source_pdf_base64, is_active, notes, is_demo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
            (
                name,
                str(body.get("goal") or "").strip()[:160],
                str(body.get("difficulty") or "beginner").strip()[:40],
                max(1, min(7, int(body.get("days_per_week") or 3))),
                str(body.get("schedule_days") or "").strip()[:80],
                wt,
                str(body.get("intensity_mode") or "").strip()[:20],
                str(body.get("start_date") or dt.date.today().isoformat()).strip()[:10],
                str(body.get("source_kind") or "manual").strip()[:20],
                str(body.get("source_filename") or "").strip()[:120],
                str(body.get("raw_import_text") or "")[:60000],
                raw_pdf_b64,
                1 if body.get("is_active", 1) in (1, True, "1", "true", "on") else 0,
                str(body.get("notes") or "").strip()[:1000],
            ),
        )
        new_id = int(cur.lastrowid)

    # Optionally save initial items array (e.g. from CSV/PDF import)
    if isinstance(body.get("items"), list):
        if pid:
            conn.execute("DELETE FROM workout_plan_items WHERE plan_id = ?", (new_id,))
        for idx, raw_it in enumerate(body["items"]):
            it = _clean_item(raw_it, idx=idx, auto_intensity=auto_int)
            if not it["exercise"]:
                continue
            conn.execute(
                """INSERT INTO workout_plan_items (
                    plan_id, day_label, day_of_week, exercise, workout_type, sets, reps,
                    rest_sec, duration_mins, target_weight, intensity_scale, sort_order, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    new_id, it["day_label"], it["day_of_week"], it["exercise"], it["workout_type"],
                    it["sets"], it["reps"], it["rest_sec"], it["duration_mins"], it["target_weight"],
                    it["intensity_scale"], it["sort_order"], it["notes"],
                ),
            )
    conn.commit()
    return dict(conn.execute("SELECT * FROM workout_plans WHERE id = ?", (new_id,)).fetchone())


def upsert_plan_item(conn: sqlite3.Connection, plan_id: int, body: dict[str, Any]) -> dict[str, Any]:
    plan = conn.execute("SELECT id, intensity_mode FROM workout_plans WHERE id = ?", (int(plan_id),)).fetchone()
    if not plan:
        raise ValueError("Workout plan not found.")
    it = _clean_item(body, auto_intensity=bool(plan["intensity_mode"]))
    if not it["exercise"]:
        raise ValueError("Exercise name is required.")
    iid = body.get("id")
    if iid:
        conn.execute(
            """UPDATE workout_plan_items SET
                day_label=?, day_of_week=?, exercise=?, workout_type=?, sets=?, reps=?,
                rest_sec=?, duration_mins=?, target_weight=?, intensity_scale=?, sort_order=?, notes=?
               WHERE id=? AND plan_id=?""",
            (
                it["day_label"], it["day_of_week"], it["exercise"], it["workout_type"],
                it["sets"], it["reps"], it["rest_sec"], it["duration_mins"], it["target_weight"],
                it["intensity_scale"], it["sort_order"], it["notes"], int(iid), int(plan_id),
            ),
        )
        new_id = int(iid)
    else:
        cur = conn.execute(
            """INSERT INTO workout_plan_items (
                plan_id, day_label, day_of_week, exercise, workout_type, sets, reps,
                rest_sec, duration_mins, target_weight, intensity_scale, sort_order, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                int(plan_id), it["day_label"], it["day_of_week"], it["exercise"], it["workout_type"],
                it["sets"], it["reps"], it["rest_sec"], it["duration_mins"], it["target_weight"],
                it["intensity_scale"], it["sort_order"], it["notes"],
            ),
        )
        new_id = int(cur.lastrowid)
    conn.commit()
    return dict(conn.execute("SELECT * FROM workout_plan_items WHERE id = ?", (new_id,)).fetchone())


def assign_plan_to_routine(
    conn: sqlite3.Connection,
    plan_id: int,
    scheduled_time: str = "",
    time_of_day: str = "morning",
) -> dict[str, Any]:
    """Create or update a linked Routine + Routine Steps from this Workout Plan."""
    plan_row = conn.execute("SELECT * FROM workout_plans WHERE id = ?", (int(plan_id),)).fetchone()
    if not plan_row:
        raise ValueError("Workout plan not found.")
    plan = dict(plan_row)
    items = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM workout_plan_items WHERE plan_id = ? ORDER BY sort_order ASC, id ASC",
            (int(plan_id),),
        ).fetchall()
    ]
    # Infer days_json from schedule_days or item day_of_week values
    d_set: set[int] = set()
    for part in re.split(r"[,;/ ]+", str(plan.get("schedule_days") or "")):
        idx = DAY_NAME_TO_IDX.get(part.strip().lower())
        if idx is not None:
            d_set.add(idx)
    for it in items:
        if it.get("day_of_week") is not None and int(it["day_of_week"]) >= 0:
            d_set.add(int(it["day_of_week"]))
    if not d_set:
        d_set = {1, 3, 5}
    days_json = json.dumps(sorted(d_set))
    freq = "daily" if len(d_set) == 7 else "weekly"
    rid = plan.get("routine_id")
    existing = conn.execute("SELECT id FROM routines WHERE id = ?", (int(rid),)).fetchone() if rid else None
    if existing:
        conn.execute(
            """UPDATE routines SET name=?, description=?, frequency=?, days_json=?,
               time_of_day=?, scheduled_time=?, is_active=1, updated_at=datetime('now') WHERE id=?""",
            (
                f"Workout: {plan['name']}",
                plan.get("goal") or f"{plan.get('workout_type', 'strength')} plan",
                freq, days_json, time_of_day or "morning", scheduled_time or "", int(rid),
            ),
        )
        routine_id = int(rid)
        conn.execute("DELETE FROM routine_steps WHERE routine_id = ?", (routine_id,))
    else:
        cur = conn.execute(
            """INSERT INTO routines (name, category, icon, color_hex, description, frequency, days_json, time_of_day, scheduled_time, is_active, notes)
               VALUES (?, 'fitness', '💪', '#0a84ff', ?, ?, ?, ?, ?, 1, ?)""",
            (
                f"Workout: {plan['name']}",
                plan.get("goal") or f"{plan.get('workout_type', 'strength')} plan",
                freq, days_json, time_of_day or "morning", scheduled_time or "",
                f"Linked to Workout Plan #{plan_id}",
            ),
        )
        routine_id = int(cur.lastrowid)
        conn.execute("UPDATE workout_plans SET routine_id = ? WHERE id = ?", (routine_id, int(plan_id)))

    for idx, it in enumerate(items[:40]):
        sr = ""
        if it.get("sets") and it.get("reps"):
            sr = f"{it['sets']}x{it['reps']}"
        elif it.get("reps"):
            sr = str(it["reps"])
        detail_parts = [str(it.get("day_label") or "")]
        if it.get("intensity_scale"):
            detail_parts.append(str(it["intensity_scale"]))
        if it.get("target_weight"):
            detail_parts.append(str(it["target_weight"]))
        conn.execute(
            """INSERT INTO routine_steps (routine_id, title, detail, duration_mins, sets_reps, sort_order)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                routine_id,
                str(it["exercise"])[:100],
                " • ".join([p for p in detail_parts if p]),
                int(round(float(it.get("duration_mins") or 0))),
                sr,
                idx,
            ),
        )
    conn.commit()
    return {"routine_id": routine_id, "days_json": days_json, "steps_added": min(40, len(items))}


def log_plan_day_to_workout(
    conn: sqlite3.Connection,
    plan_id: int,
    day_label: str = "",
    date_str: str = "",
    duration_mins: int = 45,
    intensity: str = "moderate",
) -> dict[str, Any]:
    plan_row = conn.execute("SELECT * FROM workout_plans WHERE id = ?", (int(plan_id),)).fetchone()
    if not plan_row:
        raise ValueError("Workout plan not found.")
    plan = dict(plan_row)
    items = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM workout_plan_items WHERE plan_id = ? ORDER BY sort_order ASC, id ASC",
            (int(plan_id),),
        ).fetchall()
    ]
    chosen = [it for it in items if not day_label or it["day_label"] == day_label] or items
    lines = []
    tot_dur = 0.0
    for it in chosen:
        parts = [it["exercise"]]
        if it["sets"] and it["reps"]:
            parts.append(f"{it['sets']}x{it['reps']}")
        elif it["reps"]:
            parts.append(it["reps"])
        if it["duration_mins"]:
            parts.append(f"{it['duration_mins']:g} min")
            tot_dur += float(it["duration_mins"])
        if it["intensity_scale"]:
            parts.append(f"[{it['intensity_scale']}]")
        lines.append(" — ".join(parts))
    final_dur = int(duration_mins or round(tot_dur) or 45)
    title = f"{plan['name']}" + (f" — {day_label}" if day_label else "")
    d = (date_str or dt.date.today().isoformat())[:10]
    wtype = plan.get("workout_type") or "strength"
    if wtype not in ("strength", "cardio", "hiit", "mobility", "running", "other"):
        wtype = "strength"
    cur = conn.execute(
        """INSERT INTO wellness_workouts (date, workout_type, title, duration_mins, intensity, exercises, notes, is_demo)
           VALUES (?, ?, ?, ?, ?, ?, ?, 0)""",
        (d, wtype, title[:120], final_dur, intensity or "moderate", "\n".join(lines), f"Logged from Workout Plan #{plan_id}"),
    )
    conn.commit()
    return {"workout_id": int(cur.lastrowid), "title": title, "duration_mins": final_dur}


def parse_import_payload(body: dict[str, Any]) -> dict[str, Any]:
    """Handle CSV text, pasted text, or base64-encoded PDF import preview."""
    auto_int = bool(body.get("auto_intensity", True))
    filename = str(body.get("filename") or "").strip()
    if body.get("pdf_base64"):
        raw_b64 = str(body["pdf_base64"]).split(",")[-1]
        if len(raw_b64) > 12_000_000:
            raise ValueError("PDF is too large (max ~8 MB).")
        pdf_bytes = base64.b64decode(raw_b64)
        extracted, note = extract_pdf_text(pdf_bytes)
        items = parse_text_plan(extracted, auto_intensity=auto_int) if extracted else []
        return {
            "source_kind": "pdf",
            "filename": filename or "workout-plan.pdf",
            "extracted_text": extracted,
            "items": items,
            "note": note,
        }
    if body.get("csv_text"):
        csv_txt = str(body["csv_text"])
        items = parse_csv_plan(csv_txt, auto_intensity=auto_int)
        return {
            "source_kind": "csv",
            "filename": filename or "workout-plan.csv",
            "extracted_text": csv_txt[:60000],
            "items": items,
            "note": f"Parsed {len(items)} exercise row(s) from CSV." if items else "No matching CSV rows found. Expected columns like: Day, Exercise, Sets, Reps, Duration, Intensity.",
        }
    txt = str(body.get("text") or "")
    items = parse_text_plan(txt, auto_intensity=auto_int)
    return {
        "source_kind": "text",
        "filename": filename,
        "extracted_text": txt[:60000],
        "items": items,
        "note": f"Detected {len(items)} exercise line(s). Review & edit before saving." if items else "No structured exercise lines detected — you can still save the text inside the plan as reference!",
    }
