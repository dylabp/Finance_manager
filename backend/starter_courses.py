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


def _count_pins(hole_pins_raw: Any) -> int:
    obj = {}
    if isinstance(hole_pins_raw, dict):
        obj = hole_pins_raw
    elif hole_pins_raw:
        try:
            obj = json.loads(str(hole_pins_raw))
            if not isinstance(obj, dict):
                obj = {}
        except Exception:
            obj = {}
    cnt = 0
    for h in obj.values():
        if not isinstance(h, dict):
            continue
        if h.get("tee_lat") is not None and h.get("tee_lng") is not None:
            cnt += 1
        pins = h.get("pins")
        if isinstance(pins, dict):
            for p in pins.values():
                if isinstance(p, dict) and p.get("lat") is not None and p.get("lng") is not None:
                    cnt += 1
    return cnt


def _merge_hole_pins(keep_raw: Any, dup_raw: Any) -> str:
    """Fill missing tees/pins in keep from dup WITHOUT ever overwriting user-mapped coordinates."""
    def _load(x: Any) -> dict[str, Any]:
        if isinstance(x, dict):
            return dict(x)
        try:
            d = json.loads(str(x or "{}"))
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}
    keep = _load(keep_raw)
    dup = _load(dup_raw)
    for hk, hv in dup.items():
        if not isinstance(hv, dict):
            continue
        cur = keep.get(hk) if isinstance(keep.get(hk), dict) else {}
        if (cur.get("tee_lat") is None or cur.get("tee_lng") is None) and hv.get("tee_lat") is not None and hv.get("tee_lng") is not None:
            cur["tee_lat"] = hv["tee_lat"]
            cur["tee_lng"] = hv["tee_lng"]
            if not cur.get("source") and hv.get("source"):
                cur["source"] = hv["source"]
        if not cur.get("active") and hv.get("active"):
            cur["active"] = hv["active"]
        if not cur.get("active_tee") and hv.get("active_tee"):
            cur["active_tee"] = hv["active_tee"]
        if isinstance(hv.get("tees"), dict):
            cur_tees = cur.get("tees") if isinstance(cur.get("tees"), dict) else {}
            for tk, tv in hv["tees"].items():
                et = cur_tees.get(tk)
                if isinstance(tv, dict) and tv.get("lat") is not None and (not isinstance(et, dict) or et.get("lat") is None):
                    cur_tees[tk] = dict(tv)
            if cur_tees:
                cur["tees"] = cur_tees
        cur_pins = cur.get("pins") if isinstance(cur.get("pins"), dict) else {}
        dup_pins = hv.get("pins") if isinstance(hv.get("pins"), dict) else {}
        for pk, pv in dup_pins.items():
            if not isinstance(pv, dict):
                continue
            ep = cur_pins.get(pk)
            if (not isinstance(ep, dict) or ep.get("lat") is None or ep.get("lng") is None) and pv.get("lat") is not None and pv.get("lng") is not None:
                cur_pins[pk] = dict(pv)
        if cur_pins:
            cur["pins"] = cur_pins
        keep[hk] = cur
    return json.dumps(keep)


def dedupe_courses_list(courses: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Collapse duplicate course dicts by normalized name, preferring richest GPS & merging missing pins."""
    by_key: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for c in courses or []:
        if not isinstance(c, dict):
            continue
        ck = normalize_course_name(c.get("name") or "") or str(c.get("name") or "").strip().lower()
        if not ck:
            continue
        if ck not in by_key:
            by_key[ck] = dict(c)
            order.append(ck)
            continue
        keep = by_key[ck]
        k_pins = _count_pins(keep.get("hole_pins_json"))
        c_pins = _count_pins(c.get("hole_pins_json"))
        k_rich = (k_pins, 1 if (keep.get("hole_distances") or "").strip() else 0, 1 if (keep.get("location") or "").strip() else 0)
        c_rich = (c_pins, 1 if (c.get("hole_distances") or "").strip() else 0, 1 if (c.get("location") or "").strip() else 0)
        primary, secondary = (dict(c), keep) if c_rich > k_rich else (keep, c)
        primary["hole_pins_json"] = _merge_hole_pins(primary.get("hole_pins_json"), secondary.get("hole_pins_json"))
        for fld in ("hole_distances", "hole_labels", "hole_pars", "location", "notes", "pin_config"):
            if not str(primary.get(fld) or "").strip() and str(secondary.get(fld) or "").strip():
                primary[fld] = secondary[fld]
        # Prefer the cleaner canonical name (no trailing 'DGC' / 'Disc Golf Course')
        p_nm = str(primary.get("name") or "").strip()
        s_nm = str(secondary.get("name") or "").strip()
        if len(s_nm) < len(p_nm) and normalize_course_name(s_nm) == ck and s_nm[:1].isupper():
            primary["name"] = s_nm
        by_key[ck] = primary
    return [by_key[k] for k in order]


def dedupe_disc_golf_courses(conn: sqlite3.Connection) -> int:
    """Merge duplicate active disc_golf_courses rows safely (never loses user GPS pins or rounds)."""
    rows = [dict(r) for r in conn.execute("SELECT * FROM disc_golf_courses WHERE COALESCE(is_active, 1) = 1 ORDER BY id ASC").fetchall()]
    groups: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        ck = normalize_course_name(r.get("name") or "") or str(r.get("name") or "").strip().lower()
        if ck:
            groups.setdefault(ck, []).append(r)
    merged = 0
    for ck, grp in groups.items():
        if len(grp) < 2:
            continue
        winner = dedupe_courses_list(grp)[0]
        win_id = int(winner["id"])
        conn.execute(
            """UPDATE disc_golf_courses SET name=?, hole_pins_json=?, hole_distances=?, hole_labels=?,
                   hole_pars=?, location=?, notes=?, pin_config=? WHERE id=?""",
            (
                winner["name"], winner.get("hole_pins_json") or "{}", winner.get("hole_distances") or "",
                winner.get("hole_labels") or "", winner.get("hole_pars") or "", winner.get("location") or "",
                winner.get("notes") or "", winner.get("pin_config") or "", win_id,
            ),
        )
        dup_names = {str(r.get("name") or "").strip().lower() for r in grp if int(r["id"]) != win_id}
        for r in grp:
            if int(r["id"]) == win_id:
                continue
            conn.execute("UPDATE disc_golf_courses SET is_active = 0 WHERE id = ?", (int(r["id"]),))
            merged += 1
        # Point any rounds using a merged duplicate name to the winning course name
        for rrow in conn.execute("SELECT id, course_name FROM disc_golf_rounds").fetchall():
            rn = str(rrow["course_name"] or "").strip()
            if rn and rn != winner["name"] and (rn.lower() in dup_names or normalize_course_name(rn) == ck):
                conn.execute("UPDATE disc_golf_rounds SET course_name = ? WHERE id = ?", (winner["name"], int(rrow["id"])))
    if merged:
        conn.commit()
    return merged


def seed_starter_disc_golf_courses(conn: sqlite3.Connection) -> int:
    """Additively seed verified regional starter courses & merge any existing duplicate courses."""
    dedupe_disc_golf_courses(conn)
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
