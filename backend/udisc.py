"""Offline UDisc CSV scorecard importer for Dylan's super awesome amazing tracker.

Supports classic and modern UDisc CSV exports:
- Classic: PlayerName, CourseName, LayoutName, Date, Total, +/-, Hole1..HoleN
- Extended: StartDate/EndDate, Par row, RoundRating, Comments, spaces in headers
Groups player rows by (Course, Layout, Date) into multi-player rounds with exact
hole_pars, course_par, hole_scores, aces, birdies, pars, and bogeys.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import re
from typing import Any


def _norm_key(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").strip().lower())


def _parse_date(raw: str) -> str:
    txt = (raw or "").strip()
    if not txt:
        return dt.date.today().isoformat()
    # Common UDisc formats: "2026-06-14 14:30", "2026-06-14T14:30:00", "2026-06-14", "06/14/2026"
    token = txt.replace("T", " ").split()[0]
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m-%d-%Y", "%Y/%m/%d", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(token, fmt).date().isoformat()
        except ValueError:
            continue
    return dt.date.today().isoformat()


def _parse_int(val: Any) -> int | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.lower() in ("—", "-", "n/a", "dnf", "none"):
        return None
    try:
        return int(round(float(s)))
    except ValueError:
        return None


def _extract_hole_cols(fieldnames: list[str]) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for col in fieldnames:
        m = re.fullmatch(r"hole\s*(\d+)", (col or "").strip(), flags=re.IGNORECASE)
        if m:
            found.append((int(m.group(1)), col))
    found.sort(key=lambda x: x[0])
    return found


def parse_udisc_csv(content: str, preferred_player: str = "") -> dict[str, Any]:
    """Parse a UDisc CSV string into grouped multi-player rounds."""
    text = (content or "").lstrip("\ufeff").strip()
    if not text:
        raise ValueError("CSV file is empty.")

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV file is missing a header row.")

    headers = list(reader.fieldnames)
    norm_map = {_norm_key(h): h for h in headers}

    def pick(row: dict[str, Any], *aliases: str) -> str:
        for a in aliases:
            orig = norm_map.get(a)
            if orig and row.get(orig) is not None:
                return str(row.get(orig) or "").strip()
        return ""

    hole_cols = _extract_hole_cols(headers)
    if not hole_cols and "total" not in norm_map:
        raise ValueError("This doesn't look like a UDisc CSV (missing CourseName / PlayerName / Hole columns).")

    rows = [r for r in reader if any(str(v or "").strip() for v in r.values())]
    if not rows:
        raise ValueError("CSV has no scorecard rows.")

    # Group rows in original order by (course, layout, date)
    groups: dict[tuple[str, str, str], dict[str, Any]] = {}
    player_names: list[str] = []
    seen_players: set[str] = set()

    for r in rows:
        pname = pick(r, "playername", "player", "name")
        course = pick(r, "coursename", "course") or "Unknown Course"
        layout = pick(r, "layoutname", "layout") or "Main"
        raw_date = pick(r, "startdate", "date", "enddate", "playedon")
        rdate = _parse_date(raw_date)
        key = (course, layout, rdate)
        grp = groups.setdefault(
            key,
            {
                "course_name": course,
                "layout": layout,
                "date": rdate,
                "par_row": None,
                "players": [],
                "comments": [],
            },
        )
        # Capture hole values present on this row
        holes_vals: list[int | None] = []
        for _, hcol in hole_cols:
            holes_vals.append(_parse_int(r.get(hcol)))

        total_val = _parse_int(pick(r, "total", "score", "totalscore"))
        comment = pick(r, "comments", "notes", "comment")
        if comment and comment not in grp["comments"]:
            grp["comments"].append(comment)

        if pname.lower() == "par":
            grp["par_row"] = {"holes": holes_vals, "total": total_val}
            continue

        if not pname:
            continue

        if pname not in seen_players:
            seen_players.add(pname)
            player_names.append(pname)

        grp["players"].append(
            {
                "player_name": pname,
                "holes": holes_vals,
                "total": total_val,
                "rating": _parse_int(pick(r, "roundrating", "rating")),
            }
        )

    # Determine which player name corresponds to "Me"
    pref_l = (preferred_player or "").strip().lower()
    auto_me = ""
    if pref_l:
        exact = next((p for p in player_names if p.lower() == pref_l), "")
        partial = next((p for p in player_names if pref_l in p.lower()), "")
        auto_me = exact or partial
    if not auto_me and player_names:
        auto_me = player_names[0]

    parsed_rounds: list[dict[str, Any]] = []
    for grp in groups.values():
        if not grp["players"]:
            continue

        # Determine active hole count for this round
        max_idx = 0
        for p in grp["players"]:
            for i, v in enumerate(p["holes"]):
                if v is not None and v > 0:
                    max_idx = max(max_idx, i + 1)
        if grp["par_row"]:
            for i, v in enumerate(grp["par_row"]["holes"]):
                if v is not None and v > 0:
                    max_idx = max(max_idx, i + 1)

        has_holes = max_idx > 0
        holes_count = max_idx if has_holes else 18

        par_list: list[int] = []
        if has_holes:
            for i in range(holes_count):
                pv = None
                if grp["par_row"] and i < len(grp["par_row"]["holes"]):
                    pv = grp["par_row"]["holes"][i]
                par_list.append(pv if pv and pv > 0 else 3)
            course_par = sum(par_list)
            hole_pars_str = ",".join(str(x) for x in par_list)
        else:
            course_par = (
                grp["par_row"]["total"]
                if grp["par_row"] and grp["par_row"]["total"]
                else holes_count * 3
            )
            hole_pars_str = ""

        scores_out: list[dict[str, Any]] = []
        for p in grp["players"]:
            hs = [v for v in p["holes"][:holes_count] if v is not None and v > 0] if has_holes else []
            if has_holes and len(hs) == holes_count:
                tot = sum(hs)
                aces = birdies = pars = bogeys = 0
                for i, val in enumerate(hs):
                    hp = par_list[i] if i < len(par_list) else 3
                    if val == 1:
                        aces += 1
                    elif val < hp:
                        birdies += 1
                    elif val == hp:
                        pars += 1
                    else:
                        bogeys += 1
                hs_str = ",".join(str(x) for x in hs)
            else:
                # Partial hole data or totals-only row
                tot = p["total"] if p["total"] is not None else sum(hs)
                aces = birdies = pars = bogeys = 0
                hs_str = ",".join(str(x) for x in hs) if hs else ""
                if hs:
                    for i, val in enumerate(hs):
                        hp = par_list[i] if i < len(par_list) else 3
                        if val == 1:
                            aces += 1
                        elif val < hp:
                            birdies += 1
                        elif val == hp:
                            pars += 1
                        else:
                            bogeys += 1

            scores_out.append(
                {
                    "player_name": p["player_name"],
                    "is_me": p["player_name"].lower() == auto_me.lower(),
                    "total_score": int(tot or course_par),
                    "hole_scores": hs_str,
                    "aces": aces,
                    "birdies": birdies,
                    "pars": pars,
                    "bogeys": bogeys,
                    "ob_strokes": 0,
                    "notes": f"UDisc rating: {p['rating']}" if p.get("rating") else "",
                }
            )

        parsed_rounds.append(
            {
                "date": grp["date"],
                "course_name": grp["course_name"],
                "layout": grp["layout"],
                "holes_count": holes_count,
                "course_par": int(course_par),
                "hole_pars": hole_pars_str,
                "weather": "",
                "wind": "",
                "notes": " • ".join(grp["comments"])[:300] or "Imported from UDisc CSV",
                "scores": scores_out,
            }
        )

    parsed_rounds.sort(key=lambda x: (x["date"], x["course_name"]), reverse=True)
    return {
        "rounds": parsed_rounds,
        "players": player_names,
        "auto_me_player": auto_me,
        "round_count": len(parsed_rounds),
    }
