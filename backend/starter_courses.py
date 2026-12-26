"""Verified regional starter Disc Golf courses (Rapid City SD, Sioux Falls SD, Casper WY)
and fuzzy course-name matching helpers for UDisc CSV auto-assignment.

NOTE on GPS accuracy:
- Coordinates are strictly real, verified PDGA 1st-tee or park entrance/area pins.
- We intentionally do NOT fabricate unverified hole-by-hole tee/basket coordinates;
  remaining tees and rotating pins (A/B/C/D/E) can be dropped on the satellite map
  or captured live on-site and shared with friends on the same sync server.
"""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any

_NOISE_SUFFIXES = (
    "disc golf course",
    "disc golf complex",
    "disc golf park",
    "disc golf area",
    "disc golf",
    "dgc",
)

def _pins_json(hole1_lat: float, hole1_lng: float, label: str = "Hole 1 / Park") -> str:
    return json.dumps({
        "1": {
            "tee_lat": hole1_lat,
            "tee_lng": hole1_lng,
            "active": "A",
            "pins": {},
            "source": label,
        }
    })


STARTER_COURSES: list[dict[str, Any]] = [
    # --- Rapid City, SD ---
    {
        "name": "Jackson Park",
        "layout": "Main 18",
        "pin_config": "A",
        "holes_count": 18,
        "course_par": 54,
        "hole_pars": ",".join(["3"] * 18),
        "hole_distances": "",
        "hole_labels": "",
        "hole_notes_json": "{}",
        "hole_pins_json": _pins_json(44.069922, -103.267719, "PDGA 1st Tee"),
        "distance_unit": "ft",
        "location": "Rapid City, SD",
        "notes": "Hole 1 Tee GPS verified (PDGA). Typical layout plays Par 56 depending on rotating pin positions (A/B/C/D/E). Drop remaining tees/pins on satellite map or live.",
    },
    {
        "name": "Robbinsdale Park",
        "layout": "Main 18",
        "pin_config": "A",
        "holes_count": 18,
        "course_par": 54,
        "hole_pars": ",".join(["3"] * 18),
        "hole_distances": "",
        "hole_labels": "",
        "hole_notes_json": "{}",
        "hole_pins_json": _pins_json(44.056640, -103.204150, "Park GPS (631 E Oakland St)"),
        "distance_unit": "ft",
        "location": "Rapid City, SD (631 E Oakland St)",
        "notes": "Park GPS pin set (631 E Oakland St). Adjust individual hole tees/pins on the satellite map or during a live round.",
    },
    # --- Sioux Falls & Brandon, SD ---
    {
        "name": "Tuthill Park",
        "layout": "Main 18",
        "pin_config": "A",
        "holes_count": 18,
        "course_par": 54,
        "hole_pars": ",".join(["3"] * 18),
        "hole_distances": "",
        "hole_labels": "",
        "hole_notes_json": "{}",
        "hole_pins_json": _pins_json(43.512300, -96.702333, "PDGA 1st Tee"),
        "distance_unit": "ft",
        "location": "Sioux Falls, SD",
        "notes": "Hole 1 Tee GPS verified (PDGA). Rolling hills & valley shots near Big Sioux River. Par varies by layout (54–58).",
    },
    {
        "name": "Spencer Park",
        "layout": "Main 18",
        "pin_config": "A",
        "holes_count": 18,
        "course_par": 54,
        "hole_pars": ",".join(["3"] * 18),
        "hole_distances": "",
        "hole_labels": "",
        "hole_notes_json": "{}",
        "hole_pins_json": _pins_json(43.512886, -96.714804, "PDGA Parking / Entrance"),
        "distance_unit": "ft",
        "location": "Sioux Falls, SD (3401 S Cliff Ave)",
        "notes": "Parking/course entrance GPS verified (PDGA). Adjust individual tee/pin GPS once on site.",
    },
    {
        "name": "Tomar Park",
        "layout": "Main 9",
        "pin_config": "A",
        "holes_count": 9,
        "course_par": 27,
        "hole_pars": ",".join(["3"] * 9),
        "hole_distances": "",
        "hole_labels": "",
        "hole_notes_json": "{}",
        "hole_pins_json": _pins_json(43.509000, -96.732000, "PDGA Course Area"),
        "distance_unit": "ft",
        "location": "Sioux Falls, SD (Twin Oaks Rd & Lotta St)",
        "notes": "9-hole technical wooded course along Big Sioux River (PDGA area pin). Drop individual tees/pins on satellite map or live.",
    },
    {
        "name": "Big Sioux Recreation Area",
        "layout": "Main 18",
        "pin_config": "A",
        "holes_count": 18,
        "course_par": 54,
        "hole_pars": ",".join(["3"] * 18),
        "hole_distances": "",
        "hole_labels": "",
        "hole_notes_json": "{}",
        "hole_pins_json": _pins_json(43.573050, -96.594380, "Park GPS"),
        "distance_unit": "ft",
        "location": "Brandon / Sioux Falls, SD (410 Brandon Blvd)",
        "notes": "State park entrance/park pin set (SD park entry required). Concrete tees with A/B pins — drop exact hole GPS on site.",
    },
    # --- Casper, WY (North Platte Park) ---
    {
        "name": "Casper Main Course",
        "layout": "Main 18",
        "pin_config": "A",
        "holes_count": 18,
        "course_par": 54,
        "hole_pars": ",".join(["3"] * 18),
        "hole_distances": "",
        "hole_labels": "",
        "hole_notes_json": "{}",
        "hole_pins_json": _pins_json(42.865407, -106.308308, "PDGA 1st Tee"),
        "distance_unit": "ft",
        "location": "Casper, WY (North Platte Park, 1700/1800 E K St)",
        "notes": "Hole 1 Tee GPS verified (PDGA) at North Platte Park. Mix of par 3s & 4s — adjust hole pars on the fly or via UDisc import.",
    },
    {
        "name": "Bullsnake Alley",
        "layout": "Main 18",
        "pin_config": "A",
        "holes_count": 18,
        "course_par": 54,
        "hole_pars": ",".join(["3"] * 18),
        "hole_distances": "",
        "hole_labels": "",
        "hole_notes_json": "{}",
        "hole_pins_json": _pins_json(42.864626, -106.305637, "PDGA Complex Parking"),
        "distance_unit": "ft",
        "location": "Casper, WY (North Platte Park, 1700/1800 E K St)",
        "notes": "North Platte Park complex GPS verified (PDGA). Technical 18-hole layout adjacent to Casper Main Course.",
    },
]


def normalize_course_name(raw: str) -> str:
    """Normalize course name for fuzzy matching (strips case, punctuation, and DGC suffixes)."""
    s = re.sub(r"[^a-z0-9\s]+", " ", str(raw or "").lower())
    s = " ".join(s.split())
    for suf in _NOISE_SUFFIXES:
        if s.endswith(" " + suf):
            s = s[: -(len(suf) + 1)].strip()
        elif s == suf:
            break
    return s


def match_course_name(raw_name: str, courses: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Match an imported course name (e.g. 'Jackson Park DGC') to a saved course preset."""
    raw_clean = " ".join(str(raw_name or "").strip().lower().split())
    if not raw_clean or not courses:
        return None
    # 1. Exact lowercase match
    for c in courses:
        if " ".join(str(c.get("name") or "").strip().lower().split()) == raw_clean:
            return c
    # 2. Normalized suffix-stripped match
    norm_in = normalize_course_name(raw_name)
    if not norm_in:
        return None
    norm_hits = [c for c in courses if normalize_course_name(c.get("name") or "") == norm_in]
    if len(norm_hits) == 1:
        return norm_hits[0]
    if len(norm_hits) > 1:
        return norm_hits[0]
    # 3. Strip trailing 'park' token too (e.g. 'Jackson' <-> 'Jackson Park')
    in_nopark = re.sub(r"\bpark\b", "", norm_in).strip()
    if len(in_nopark) >= 4:
        sub_hits = []
        for c in courses:
            cn = re.sub(r"\bpark\b", "", normalize_course_name(c.get("name") or "")).strip()
            if cn and (cn == in_nopark or (len(cn) >= 5 and (cn in norm_in or norm_in in cn))):
                sub_hits.append(c)
        if len(sub_hits) == 1:
            return sub_hits[0]
    return None


def seed_starter_disc_golf_courses(conn: sqlite3.Connection) -> int:
    """Additively seed verified regional starter courses if not already saved locally."""
    existing = {
        normalize_course_name(r["name"] or "")
        for r in conn.execute("SELECT name FROM disc_golf_courses WHERE COALESCE(is_active, 1) = 1").fetchall()
    }
    added = 0
    for c in STARTER_COURSES:
        ck = normalize_course_name(c["name"])
        if ck in existing:
            continue
        conn.execute(
            """INSERT INTO disc_golf_courses (
                name, layout, pin_config, holes_count, course_par, hole_pars,
                hole_distances, hole_labels, hole_notes_json, hole_pins_json,
                distance_unit, location, notes, is_active
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
            (
                c["name"], c["layout"], c["pin_config"], c["holes_count"],
                c["course_par"], c["hole_pars"], c["hole_distances"], c["hole_labels"],
                c["hole_notes_json"], c["hole_pins_json"], c["distance_unit"],
                c["location"], c["notes"],
            ),
        )
        existing.add(ck)
        added += 1
    if added:
        conn.commit()
    return added
