"""Zero-dependency GPX & Garmin TCX GPS activity parser for the offline Running Log."""

from __future__ import annotations

import datetime as dt
import hashlib
import math
import xml.etree.ElementTree as ET
from typing import Any

METERS_TO_MILES = 0.000621371192
METERS_TO_FEET = 3.2808399


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def _parse_iso_ts(raw: str | None) -> dt.datetime | None:
    if not raw:
        return None
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        return dt.datetime.fromisoformat(s)
    except Exception:
        for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
            try:
                return dt.datetime.strptime(s[:19], fmt)
            except Exception:
                continue
    return None


def _compute_metrics_from_points(points: list[dict[str, Any]], filename: str, fmt: str, title: str, tcx_cals: int | None = None) -> dict[str, Any]:
    if not points:
        raise ValueError("No GPS trackpoints found in file.")

    total_dist_m = 0.0
    moving_sec = 0.0
    elapsed_sec = 0.0
    elev_gain_m = 0.0
    hrs: list[int] = []
    cads: list[int] = []

    splits: list[dict[str, Any]] = []
    next_mile = 1.0
    split_start_sec = 0.0
    split_start_elev = points[0].get("ele")
    split_hrs: list[int] = []

    # Prepare downsampled track for route map & elevation chart
    track_raw: list[list[Any]] = []
    prev_pt = points[0]
    if prev_pt.get("hr"):
        hrs.append(int(prev_pt["hr"]))
        split_hrs.append(int(prev_pt["hr"]))
    if prev_pt.get("cad"):
        cads.append(int(prev_pt["cad"]))

    track_raw.append([
        round(prev_pt["lat"], 6) if prev_pt.get("lat") is not None else None,
        round(prev_pt["lon"], 6) if prev_pt.get("lon") is not None else None,
        round(prev_pt["ele"] * METERS_TO_FEET, 1) if prev_pt.get("ele") is not None else None,
        0.0,
        prev_pt.get("hr"),
        None,
    ])

    for pt in points[1:]:
        step_d = 0.0
        if (
            prev_pt.get("lat") is not None
            and prev_pt.get("lon") is not None
            and pt.get("lat") is not None
            and pt.get("lon") is not None
        ):
            step_d = _haversine_m(prev_pt["lat"], prev_pt["lon"], pt["lat"], pt["lon"])
        elif pt.get("dist_m") is not None and prev_pt.get("dist_m") is not None:
            step_d = max(0.0, pt["dist_m"] - prev_pt["dist_m"])

        step_t = 0.0
        if prev_pt.get("ts") and pt.get("ts"):
            step_t = max(0.0, (pt["ts"] - prev_pt["ts"]).total_seconds())
            elapsed_sec += step_t

        # Auto-pause stopped intervals (speed < 0.4 m/s and gap <= 600s)
        if step_t > 0:
            speed_mps = step_d / step_t
            if speed_mps >= 0.4 and step_t <= 600:
                moving_sec += step_t
                total_dist_m += step_d
        else:
            total_dist_m += step_d

        # Elevation gain (filter tiny GPS noise < 0.8m)
        if prev_pt.get("ele") is not None and pt.get("ele") is not None:
            de = pt["ele"] - prev_pt["ele"]
            if de > 0.8:
                elev_gain_m += de

        if pt.get("hr"):
            hrs.append(int(pt["hr"]))
            split_hrs.append(int(pt["hr"]))
        if pt.get("cad"):
            cads.append(int(pt["cad"]))

        dist_mi = total_dist_m * METERS_TO_MILES
        inst_pace = round(step_t / (step_d * METERS_TO_MILES), 1) if (step_d > 3 and step_t > 0 and step_t / (step_d * METERS_TO_MILES) < 1800) else None
        track_raw.append([
            round(pt["lat"], 6) if pt.get("lat") is not None else None,
            round(pt["lon"], 6) if pt.get("lon") is not None else None,
            round(pt["ele"] * METERS_TO_FEET, 1) if pt.get("ele") is not None else None,
            round(dist_mi, 3),
            pt.get("hr"),
            inst_pace,
        ])

        # Record full mile split
        while dist_mi >= next_mile:
            seg_sec = max(1.0, moving_sec - split_start_sec)
            elev_diff_ft = ((pt.get("ele") or 0) - (split_start_elev or pt.get("ele") or 0)) * METERS_TO_FEET
            splits.append({
                "mile": int(next_mile),
                "distance_mi": 1.0,
                "pace_sec": round(seg_sec, 1),
                "elev_ft": round(elev_diff_ft, 0),
                "avg_hr": round(sum(split_hrs) / len(split_hrs)) if split_hrs else None,
            })
            split_start_sec = moving_sec
            split_start_elev = pt.get("ele")
            split_hrs = []
            next_mile += 1.0

        prev_pt = pt

    total_dist_mi = round(total_dist_m * METERS_TO_MILES, 2)
    # Final partial mile split
    rem_mi = total_dist_mi - (next_mile - 1.0)
    if rem_mi >= 0.08 and moving_sec > split_start_sec:
        seg_sec = max(1.0, moving_sec - split_start_sec)
        splits.append({
            "mile": int(next_mile),
            "distance_mi": round(rem_mi, 2),
            "pace_sec": round(seg_sec / rem_mi, 1),
            "elev_ft": round(((prev_pt.get("ele") or 0) - (split_start_elev or prev_pt.get("ele") or 0)) * METERS_TO_FEET, 0),
            "avg_hr": round(sum(split_hrs) / len(split_hrs)) if split_hrs else None,
        })

    # Downsample track to <= 260 points to keep SQLite crisp
    step_ds = max(1, len(track_raw) // 260)
    track = track_raw[::step_ds]
    if track and track_raw and track[-1] != track_raw[-1]:
        track.append(track_raw[-1])

    dur_sec = int(round(moving_sec if moving_sec > 0 else elapsed_sec))
    elap_sec = int(round(elapsed_sec if elapsed_sec > 0 else dur_sec))
    pace_sec = round(dur_sec / total_dist_mi, 1) if total_dist_mi > 0 else 0.0

    start_ts = points[0].get("ts")
    run_date = start_ts.date().isoformat() if start_ts else dt.date.today().isoformat()
    start_time = start_ts.strftime("%H:%M") if start_ts else ""
    avg_hr = round(sum(hrs) / len(hrs)) if hrs else None
    max_hr = max(hrs) if hrs else None
    avg_cad = round(sum(cads) / len(cads)) if cads else None
    calories = int(tcx_cals) if tcx_cals else (int(round(total_dist_mi * 105)) if total_dist_mi > 0 else None)

    ihash = hashlib.sha256(f"{run_date}|{start_time}|{total_dist_mi:.2f}|{dur_sec}".encode()).hexdigest()[:24]

    return {
        "date": run_date,
        "start_time": start_time,
        "title": title or f"{run_date} Run",
        "run_type": "long" if total_dist_mi >= 9.0 else "easy",
        "distance_mi": total_dist_mi,
        "duration_sec": dur_sec,
        "elapsed_sec": elap_sec,
        "pace_sec_per_mi": pace_sec,
        "elevation_gain_ft": round(elev_gain_m * METERS_TO_FEET, 0),
        "avg_hr": avg_hr,
        "max_hr": max_hr,
        "avg_cadence": avg_cad,
        "calories": calories,
        "splits": splits,
        "track": track,
        "source": f"{fmt}_import",
        "import_hash": ihash,
        "filename": filename,
        "points_parsed": len(points),
    }


def _safe_float(val: Any) -> float | None:
    try:
        return float(str(val).strip())
    except (TypeError, ValueError):
        return None


def parse_gpx(content: str, filename: str = "run.gpx") -> dict[str, Any]:
    try:
        _raw_gpx = (content or "").lstrip("\ufeff")
        if "<!DOCTYPE" in _raw_gpx.upper() or "<!ENTITY" in _raw_gpx.upper():
            raise ValueError("Unsafe XML DTD/ENTITY declarations are not permitted.")
        root = ET.fromstring(_raw_gpx)
    except ET.ParseError as exc:
        raise ValueError(f"Invalid GPX XML file: {exc}") from exc
    title = ""
    points: list[dict[str, Any]] = []

    for elem in root.iter():
        tag = _strip_ns(elem.tag)
        if tag == "name" and not title and elem.text:
            title = elem.text.strip()
        elif tag == "trkpt":
            lat = _safe_float(elem.attrib.get("lat")) if "lat" in elem.attrib else None
            lon = _safe_float(elem.attrib.get("lon")) if "lon" in elem.attrib else None
            ele = None
            ts = None
            hr = None
            cad = None
            for child in elem.iter():
                ct = _strip_ns(child.tag)
                if ct == "ele" and child.text:
                    ele = _safe_float(child.text)
                elif ct == "time" and child.text:
                    ts = _parse_iso_ts(child.text)
                elif ct == "hr" and child.text:
                    try:
                        hr = int(float(child.text.strip()))
                    except ValueError:
                        pass
                elif ct in ("cad", "cadence") and child.text:
                    try:
                        v = int(float(child.text.strip()))
                        # Garmin GPX sometimes reports one-foot cadence
                        cad = v * 2 if 40 <= v <= 105 else v
                    except ValueError:
                        pass
            points.append({"lat": lat, "lon": lon, "ele": ele, "ts": ts, "hr": hr, "cad": cad})

    return _compute_metrics_from_points(points, filename, "gpx", title or filename.rsplit(".", 1)[0])


def parse_tcx(content: str, filename: str = "run.tcx") -> dict[str, Any]:
    try:
        _raw_gpx = (content or "").lstrip("\ufeff")
        if "<!DOCTYPE" in _raw_gpx.upper() or "<!ENTITY" in _raw_gpx.upper():
            raise ValueError("Unsafe XML DTD/ENTITY declarations are not permitted.")
        root = ET.fromstring(_raw_gpx)
    except ET.ParseError as exc:
        raise ValueError(f"Invalid TCX XML file: {exc}") from exc
    title = ""
    tcx_cals = 0
    points: list[dict[str, Any]] = []

    for elem in root.iter():
        tag = _strip_ns(elem.tag)
        if tag == "Notes" and not title and elem.text:
            title = elem.text.strip()
        elif tag == "Calories" and elem.text:
            try:
                tcx_cals += int(float(elem.text.strip()))
            except ValueError:
                pass
        elif tag == "Trackpoint":
            lat = lon = ele = ts = hr = cad = dist_m = None
            for child in elem.iter():
                ct = _strip_ns(child.tag)
                if ct == "LatitudeDegrees" and child.text:
                    lat = _safe_float(child.text)
                elif ct == "LongitudeDegrees" and child.text:
                    lon = _safe_float(child.text)
                elif ct == "AltitudeMeters" and child.text:
                    ele = _safe_float(child.text)
                elif ct == "DistanceMeters" and child.text:
                    dist_m = _safe_float(child.text)
                elif ct == "Time" and child.text:
                    ts = _parse_iso_ts(child.text)
                elif ct == "HeartRateBpm":
                    for sub in child.iter():
                        if _strip_ns(sub.tag) == "Value" and sub.text:
                            try:
                                hr = int(float(sub.text.strip()))
                            except ValueError:
                                pass
                elif ct in ("RunCadence", "Cadence") and child.text:
                    try:
                        v = int(float(child.text.strip()))
                        cad = v * 2 if 40 <= v <= 105 else v
                    except ValueError:
                        pass
            if lat is not None or dist_m is not None or ts is not None:
                points.append({"lat": lat, "lon": lon, "ele": ele, "dist_m": dist_m, "ts": ts, "hr": hr, "cad": cad})

    return _compute_metrics_from_points(points, filename, "tcx", title or filename.rsplit(".", 1)[0], tcx_cals or None)


def parse_gps_file(content: str, filename: str) -> dict[str, Any]:
    ext = (filename.rsplit(".", 1)[-1] if "." in filename else "gpx").lower()
    if ext == "tcx":
        return parse_tcx(content, filename)
    if ext == "gpx":
        return parse_gpx(content, filename)
    if ext == "fit":
        raise ValueError(
            "Binary Garmin .FIT files aren't parsed directly in zero-dependency mode. "
            "In Garmin Connect (web), open the run → gear icon → 'Export to GPX' or 'Export to TCX' and drop that file here!"
        )
    # Auto-detect by XML contents
    low = (content or "")[:800].lower()
    if "trainingcenterdatabase" in low or "<trackpoint" in low:
        return parse_tcx(content, filename)
    return parse_gpx(content, filename)
