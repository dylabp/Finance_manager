"""Offline UDisc CSV scorecard importer for LifeLedger.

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
import json
import re
from typing import Any


_TEAM_SPLIT_RE = re.compile(r"\s*\+\s*|\s+&\s+|\s+/\s+")
_CALI_RE = re.compile(r"\(\s*cali(?:fornia)?\s*\)|\bcali(?:fornia)?\b", re.IGNORECASE)
_SCRAMBLE_NOTE_RE = re.compile(r"\b(scramble|doubles|best[\s-]*shot|triples)\b", re.IGNORECASE)
_ALT_NOTE_RE = re.compile(r"\balternate[\s-]*shot\b|\balt[\s-]*shot\b", re.IGNORECASE)
_WORST_NOTE_RE = re.compile(r"\bworst[\s-]*shot\b", re.IGNORECASE)
_BEST_SCORE_RE = re.compile(r"\bbest[\s-]*score\b", re.IGNORECASE)
_NON_NAME_TOKENS = {"n/a", "na", "tbd", "none", "?", "-"}


def detect_team_members(player_name: str) -> tuple[list[str], bool]:
    """Return (team_members, is_cali) when player_name looks like a scramble/doubles team."""
    raw = (player_name or "").strip()
    if not raw:
        return [], False
    is_cali = bool(_CALI_RE.search(raw))
    cleaned = _CALI_RE.sub("", raw).strip(" -·,")
    # Also handle "Team Name: A + B"
    if ":" in cleaned and _TEAM_SPLIT_RE.search(cleaned.split(":", 1)[1]):
        cleaned = cleaned.split(":", 1)[1].strip()
    if not _TEAM_SPLIT_RE.search(cleaned):
        return ([cleaned] if is_cali and cleaned else []), is_cali
    parts = [p.strip() for p in _TEAM_SPLIT_RE.split(cleaned) if p.strip()]
    parts = [p for p in parts if p.lower() not in _NON_NAME_TOKENS and len(p) >= 2]
    if len(parts) >= 2:
        return parts, is_cali
    return [], is_cali


def detect_round_format(notes: str = "", layout: str = "", has_team: bool = False) -> tuple[str, int]:
    """Infer (round_format, is_scramble) from team players, layout, or comments."""
    blob = f"{layout or ''} {notes or ''}"
    if _ALT_NOTE_RE.search(blob):
        return "alternate", 1
    if _WORST_NOTE_RE.search(blob):
        return "worst_shot", 1
    if _BEST_SCORE_RE.search(blob):
        return "best_score", 1
    if has_team or _SCRAMBLE_NOTE_RE.search(blob):
        return "scramble", 1
    return "singles", 0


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
        # Preserve timestamp when grouping so two rounds at the same course on the same day never merge/overwrite!
        round_stamp = raw_date.strip()[:16] if len(raw_date.strip()) >= 13 else rdate
        key = (course, layout, round_stamp)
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
        plus_minus_val = _parse_int(pick(r, "plusminus", "pm", "topar", "rel"))
        comment = pick(r, "comments", "notes", "comment")
        if comment and comment not in grp["comments"]:
            grp["comments"].append(comment)

        if pname.lower() in ("par", "course par", "layout par"):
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
                "plus_minus": plus_minus_val,
                "rating": _parse_int(pick(r, "roundrating", "rating")),
            }
        )

    # Determine which player name corresponds to "Me" (also matches inside "Me + Partner" team names!)
    pref_l = (preferred_player or "").strip().lower()
    def _name_matches_pref(nm: str, target_l: str) -> bool:
        nl = (nm or "").strip().lower()
        if not target_l:
            return False
        if nl == target_l or target_l in nl:
            return True
        members, _ = detect_team_members(nm)
        return any(m.lower() == target_l or target_l in m.lower() for m in members)

    auto_me = ""
    if pref_l:
        exact = next((p for p in player_names if p.lower() == pref_l), "")
        partial = next((p for p in player_names if _name_matches_pref(p, pref_l)), "")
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
        round_played_counts: list[int] = []
        for p in grp["players"]:
            # Preserve exact hole index alignment! Use 0 for unplayed holes so later holes NEVER shift onto wrong pars.
            aligned = [(v if (v is not None and v > 0) else 0) for v in p["holes"][:holes_count]] if has_holes else []
            played_pairs = [(i, v) for i, v in enumerate(aligned) if v > 0]
            played_cnt = len(played_pairs)
            round_played_counts.append(played_cnt)
            played_par = sum((par_list[i] if i < len(par_list) else 3) for i, _ in played_pairs) if played_pairs else course_par

            aces = birdies = pars = bogeys = 0
            for i, val in played_pairs:
                hp = par_list[i] if i < len(par_list) else 3
                if val == 1:
                    aces += 1
                elif val < hp:
                    birdies += 1
                elif val == hp:
                    pars += 1
                else:
                    bogeys += 1

            hs_sum = sum(v for _, v in played_pairs)
            if played_pairs:
                # Prefer sum of actual played holes when UDisc total looks inconsistent or round is partial
                tot = hs_sum if (played_cnt < holes_count or p["total"] is None or p["total"] == 0) else p["total"]
                # Keep trailing zeros trimmed if partial round, preserving leading/middle placeholders
                last_played_idx = max(i for i, _ in played_pairs)
                hs_str = ",".join(str(x) for x in aligned[: last_played_idx + 1])
            else:
                tot = p["total"] if p["total"] is not None else course_par
                hs_str = ""

            # Cross-check UDisc +/- when no hole-by-hole data is available
            note_bits = []
            if p.get("rating"):
                note_bits.append(f"UDisc rating: {p['rating']}")
            if played_pairs and played_cnt < holes_count:
                note_bits.append(f"Partial ({played_cnt}/{holes_count} holes, played par {played_par})")
            elif not played_pairs and p.get("plus_minus") is not None and tot > 0:
                implied_par = int(tot) - int(p["plus_minus"])
                if 9 <= implied_par <= 200 and abs(implied_par - course_par) >= 1:
                    course_par = implied_par

            members, is_cali = detect_team_members(p["player_name"])
            is_team = len(members) >= 2
            me_l = auto_me.lower()
            is_me_hit = (
                p["player_name"].lower() == me_l
                or (pref_l and _name_matches_pref(p["player_name"], pref_l))
                or (is_team and me_l and any(m.lower() == me_l for m in members))
            )
            scores_out.append(
                {
                    "player_name": p["player_name"],
                    "is_me": bool(is_me_hit),
                    "is_team": 1 if is_team else 0,
                    "is_cali": 1 if is_cali else 0,
                    "team_members": members,
                    "team_members_json": json.dumps(members),
                    "total_score": int(tot or 0),
                    "hole_scores": hs_str,
                    "aces": aces,
                    "birdies": birdies,
                    "pars": pars,
                    "bogeys": bogeys,
                    "ob_strokes": 0,
                    "played_holes": played_cnt if played_pairs else holes_count,
                    "played_par": int(played_par if played_pairs else course_par),
                    "notes": " • ".join(note_bits),
                }
            )

        # If every player in this round only played a subset of holes, store the effective played par so to_par is accurate!
        eff_par = int(course_par)
        eff_holes = holes_count
        valid_counts = [c for c in round_played_counts if c > 0]
        if valid_counts and max(valid_counts) < holes_count:
            # All players stopped early — use the actual played holes count & par
            eff_holes = max(valid_counts)
            # Recompute par from the union of played holes
            played_idx_set = set()
            for sc in scores_out:
                for i, tok in enumerate(str(sc.get("hole_scores") or "").split(",")):
                    if tok.strip().isdigit() and int(tok.strip()) > 0:
                        played_idx_set.add(i)
            if played_idx_set:
                eff_par = sum((par_list[i] if i < len(par_list) else 3) for i in sorted(played_idx_set))
                hole_pars_str = ",".join(str(par_list[i] if i < len(par_list) else 3) for i in range(eff_holes))

        notes_out = " • ".join(grp["comments"])[:300] or "Imported from UDisc CSV"
        has_team = any(bool(sc.get("is_team") or sc.get("is_cali")) for sc in scores_out)
        rd_fmt, is_scr = detect_round_format(notes_out, grp["layout"], has_team)
        team_meta = {
            "teams": [
                {
                    "name": sc["player_name"],
                    "members": sc.get("team_members") or [],
                    "is_cali": bool(sc.get("is_cali")),
                    "is_my_team": bool(sc.get("is_me")),
                }
                for sc in scores_out
                if sc.get("is_team") or sc.get("is_cali")
            ],
            "holes": {},
        }
        parsed_rounds.append(
            {
                "date": grp["date"],
                "course_name": grp["course_name"],
                "layout": grp["layout"],
                "holes_count": eff_holes,
                "course_par": int(eff_par),
                "hole_pars": hole_pars_str,
                "round_format": rd_fmt,
                "is_scramble": is_scr,
                "team_stats_json": json.dumps(team_meta),
                "weather": "",
                "wind": "",
                "notes": notes_out,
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


def backfill_scramble_rounds(conn: Any, *, dry_run: bool = False) -> dict[str, Any]:
    """Detect & tag existing imported scramble/doubles rounds ('Player + Player')."""
    dg_cols = {r[1] for r in conn.execute("PRAGMA table_info(disc_golf_rounds)").fetchall()}
    dgs_cols = {r[1] for r in conn.execute("PRAGMA table_info(disc_golf_scores)").fetchall()}
    if "is_scramble" not in dg_cols or "team_members_json" not in dgs_cols:
        return {"tagged_rounds": 0, "tagged_scores": 0}
    saved_me_names: set[str] = set()
    try:
        for pr in conn.execute("SELECT name FROM saved_people WHERE is_active=1 AND is_me=1").fetchall():
            nm = str(pr[0] or "").strip().lower()
            if nm:
                saved_me_names.add(nm)
    except Exception:
        pass
    rounds = [dict(r) for r in conn.execute("SELECT id, layout, notes, round_format, is_scramble, team_stats_json FROM disc_golf_rounds").fetchall()]
    tagged_rounds = 0
    tagged_scores = 0
    for rd in rounds:
        rid = int(rd["id"])
        sc_rows = [dict(r) for r in conn.execute("SELECT id, player_name, is_me, is_team, is_cali, team_members_json FROM disc_golf_scores WHERE round_id=?", (rid,)).fetchall()]
        has_team = False
        teams_meta = []
        for sc in sc_rows:
            members, is_cali = detect_team_members(sc.get("player_name") or "")
            is_team = len(members) >= 2
            if is_team or is_cali:
                has_team = True
                me_match = bool(sc.get("is_me")) or any(m.lower() in saved_me_names for m in members)
                teams_meta.append({
                    "name": sc.get("player_name") or "",
                    "members": members,
                    "is_cali": is_cali,
                    "is_my_team": me_match,
                })
                cur_members = str(sc.get("team_members_json") or "[]")
                new_members = json.dumps(members)
                new_is_team = 1 if is_team else int(sc.get("is_team") or 0)
                new_is_cali = 1 if is_cali else int(sc.get("is_cali") or 0)
                new_is_me = 1 if me_match else int(sc.get("is_me") or 0)
                if cur_members != new_members or new_is_team != int(sc.get("is_team") or 0) or new_is_cali != int(sc.get("is_cali") or 0) or new_is_me != int(sc.get("is_me") or 0):
                    tagged_scores += 1
                    if not dry_run:
                        conn.execute(
                            "UPDATE disc_golf_scores SET team_members_json=?, is_team=?, is_cali=?, is_me=? WHERE id=?",
                            (new_members, new_is_team, new_is_cali, new_is_me, int(sc["id"])),
                        )
        inf_fmt, inf_scr = detect_round_format(rd.get("notes") or "", rd.get("layout") or "", has_team)
        cur_scr = int(rd.get("is_scramble") or 0)
        cur_fmt = str(rd.get("round_format") or "singles")
        if inf_scr and (cur_scr == 0 or cur_fmt == "singles"):
            tagged_rounds += 1
            if not dry_run:
                try:
                    ts = json.loads(rd.get("team_stats_json") or "{}")
                    if not isinstance(ts, dict):
                        ts = {}
                except Exception:
                    ts = {}
                if not ts.get("teams") and teams_meta:
                    ts["teams"] = teams_meta
                ts.setdefault("holes", {})
                conn.execute(
                    "UPDATE disc_golf_rounds SET round_format=?, is_scramble=1, team_stats_json=? WHERE id=?",
                    (inf_fmt, json.dumps(ts), rid),
                )
    if not dry_run and (tagged_rounds or tagged_scores):
        conn.commit()
    return {"tagged_rounds": tagged_rounds, "tagged_scores": tagged_scores}


def repair_disc_golf_rounds(conn: Any, *, dry_run: bool = False) -> dict[str, Any]:
    """Repair previously imported or partial disc golf rounds in-place.

    Fixes:
    1. Recalculates course_par and holes_count when every player only played a subset of holes
       (so a partial round like 12/18 holes no longer shows a bogus '-11' score vs full 18-hole par).
    2. Recalculates aces, birdies, pars, bogeys strictly from aligned played holes (val > 0),
       preventing 0/blank placeholders from generating fake eagles or shifting holes onto wrong pars.
    3. Reconciles total_score with sum(played_holes) when hole_scores are present and clearly mismatched.
    """
    rounds = [dict(r) for r in conn.execute("SELECT * FROM disc_golf_rounds ORDER BY date DESC").fetchall()]
    fixed_rounds = 0
    fixed_scores = 0
    previews: list[dict[str, Any]] = []

    for rd in rounds:
        rid = int(rd["id"])
        sc_rows = [dict(r) for r in conn.execute("SELECT * FROM disc_golf_scores WHERE round_id = ?", (rid,)).fetchall()]
        if not sc_rows:
            continue
        par_arr = [int(x.strip()) for x in str(rd.get("hole_pars") or "").split(",") if x.strip().isdigit() and int(x.strip()) > 0]
        old_hc = int(rd.get("holes_count") or len(par_arr) or 18)
        old_cpar = int(rd.get("course_par") or (sum(par_arr) if par_arr else old_hc * 3))

        played_indices: set[int] = set()
        any_holes = False
        sc_updates: list[tuple[int, dict[str, Any]]] = []
        for sc in sc_rows:
            raw_hs = str(sc.get("hole_scores") or "").strip()
            if not raw_hs:
                continue
            any_holes = True
            toks = raw_hs.split(",")
            aligned = [int(t.strip()) if (t.strip().isdigit() and int(t.strip()) > 0) else 0 for t in toks]
            pairs = [(i, v) for i, v in enumerate(aligned) if v > 0]
            if not pairs:
                continue
            for i, _ in pairs:
                played_indices.add(i)
            hs_sum = sum(v for _, v in pairs)
            aces = birdies = pars = bogeys = 0
            for i, v in pairs:
                hp = par_arr[i] if i < len(par_arr) else 3
                if v == 1:
                    aces += 1
                elif v < hp:
                    birdies += 1
                elif v == hp:
                    pars += 1
                else:
                    bogeys += 1
            old_tot = int(sc.get("total_score") or 0)
            new_tot = hs_sum if hs_sum > 0 else old_tot
            if (
                new_tot != old_tot
                or aces != int(sc.get("aces") or 0)
                or birdies != int(sc.get("birdies") or 0)
                or pars != int(sc.get("pars") or 0)
                or bogeys != int(sc.get("bogeys") or 0)
            ):
                sc_updates.append((int(sc["id"]), {
                    "total_score": new_tot, "aces": aces, "birdies": birdies, "pars": pars, "bogeys": bogeys,
                    "old_tot": old_tot, "player_name": sc.get("player_name") or "",
                }))

        new_cpar = old_cpar
        new_hc = old_hc
        new_hp_str = str(rd.get("hole_pars") or "")
        reason = ""
        if any_holes and played_indices:
            eff_par = sum((par_arr[i] if i < len(par_arr) else 3) for i in sorted(played_indices))
            eff_cnt = len(played_indices)
            if eff_cnt < old_hc and eff_par > 0 and eff_par != old_cpar:
                new_cpar = eff_par
                new_hc = eff_cnt
                if par_arr:
                    new_hp_str = ",".join(str(par_arr[i] if i < len(par_arr) else 3) for i in sorted(played_indices))
                reason = f"Partial round ({eff_cnt}/{old_hc} holes): Par {old_cpar} → {new_cpar}"
            elif par_arr and len(par_arr) == old_hc and sum(par_arr) != old_cpar:
                new_cpar = sum(par_arr)
                reason = f"Par mismatch: {old_cpar} → {new_cpar}"

        round_changed = (new_cpar != old_cpar) or (new_hc != old_hc) or (new_hp_str != str(rd.get("hole_pars") or ""))
        if round_changed or sc_updates:
            fixed_rounds += 1
            fixed_scores += len(sc_updates)
            if len(previews) < 20:
                me_sc = next((s for s in sc_rows if s.get("is_me")), sc_rows[0])
                previews.append({
                    "id": rid,
                    "date": rd.get("date") or "",
                    "course_name": rd.get("course_name") or "",
                    "old_par": old_cpar,
                    "new_par": new_cpar,
                    "old_holes": old_hc,
                    "new_holes": new_hc,
                    "reason": reason or f"Recalculated {len(sc_updates)} player score line(s)",
                    "score": int(me_sc.get("total_score") or 0),
                })
            if not dry_run:
                if round_changed:
                    conn.execute(
                        "UPDATE disc_golf_rounds SET holes_count=?, course_par=?, hole_pars=? WHERE id=?",
                        (new_hc, new_cpar, new_hp_str, rid),
                    )
                for sid, upd in sc_updates:
                    conn.execute(
                        "UPDATE disc_golf_scores SET total_score=?, aces=?, birdies=?, pars=?, bogeys=? WHERE id=?",
                        (upd["total_score"], upd["aces"], upd["birdies"], upd["pars"], upd["bogeys"], sid),
                    )

    scr_res = backfill_scramble_rounds(conn, dry_run=dry_run)
    if not dry_run and (fixed_rounds or fixed_scores):
        conn.commit()
    return {
        "ok": True,
        "dry_run": dry_run,
        "scanned_rounds": len(rounds),
        "fixed_rounds": fixed_rounds,
        "fixed_scores": fixed_scores,
        "scramble_rounds_tagged": scr_res["tagged_rounds"],
        "scramble_scores_tagged": scr_res["tagged_scores"],
        "previews": previews,
    }
