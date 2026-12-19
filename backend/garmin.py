"""Optional Garmin Connect direct sync using the `garminconnect` Python library.

Core app remains 100% zero-dependency if `garminconnect` is not installed.
Credentials: raw passwords are NEVER saved to SQLite or backups — only local OAuth
tokens are persisted under `data/garmin_tokens/` (excluded from ZIPs & JSON exports).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import shutil
import sqlite3
import sys
import threading
from pathlib import Path
from typing import Any

from .db import DATA_DIR, get_settings, update_settings
from .gps import parse_gps_file

TOKEN_DIR = DATA_DIR / "garmin_tokens"
_SYNC_LOCK = threading.Lock()
_PENDING_MFA: dict[str, Any] = {}  # email -> temporary MFA client_state (memory only)

RUNNING_TYPE_MAP = {
    "running": "easy",
    "street_running": "easy",
    "road_running": "easy",
    "trail_running": "trail",
    "ultra_run": "long",
    "treadmill_running": "treadmill",
    "indoor_running": "treadmill",
    "virtual_run": "treadmill",
    "track_running": "intervals",
}

METERS_TO_MILES = 0.000621371192
METERS_TO_FEET = 3.2808399


def is_garmin_installed() -> tuple[bool, str]:
    try:
        import garminconnect  # type: ignore

        ver = getattr(garminconnect, "__version__", "installed")
        return True, str(ver)
    except Exception:
        return False, ""


def has_saved_tokens() -> bool:
    if not TOKEN_DIR.is_dir():
        return False
    return any(TOKEN_DIR.iterdir())


def _install_command() -> str:
    if sys.platform == "win32":
        return "py -3 -m pip install garminconnect"
    return "python3 -m pip install garminconnect"


def get_garmin_status(conn: sqlite3.Connection | None = None) -> dict[str, Any]:
    installed, version = is_garmin_installed()
    settings = get_settings(conn)
    connected = installed and has_saved_tokens()
    return {
        "installed": installed,
        "version": version,
        "connected": connected,
        "install_cmd": _install_command(),
        "email": settings.get("garmin_email", ""),
        "auto_sync": settings.get("garmin_auto_sync", "false") == "true",
        "sync_wellness": settings.get("garmin_sync_wellness", "true") == "true",
        "lookback_days": int(settings.get("garmin_lookback_days") or 14),
        "default_shoe_id": settings.get("garmin_default_shoe_id", ""),
        "last_sync_date": settings.get("garmin_last_sync_date", ""),
        "last_sync_at": settings.get("garmin_last_sync_at", ""),
        "last_status": settings.get("garmin_last_status", ""),
        "token_dir": str(TOKEN_DIR),
        "platform": sys.platform,
    }


def _save_tokens(client: Any) -> None:
    TOKEN_DIR.mkdir(parents=True, exist_ok=True)
    garth = getattr(client, "garth", None)
    if garth is not None and hasattr(garth, "dump"):
        garth.dump(str(TOKEN_DIR))
        return
    raise RuntimeError("This version of garminconnect did not expose garth.dump() to persist session tokens.")


def connect_garmin(email: str, password: str, mfa_code: str = "") -> dict[str, Any]:
    installed, _ = is_garmin_installed()
    if not installed:
        raise RuntimeError(
            f"The optional 'garminconnect' package is not installed yet. Run: {_install_command()}"
        )

    email_clean = (email or "").strip()
    if not email_clean:
        raise ValueError("Garmin Connect email is required.")

    from garminconnect import Garmin  # type: ignore

    # Step 2: resume pending MFA login if code provided
    if mfa_code and mfa_code.strip():
        state = _PENDING_MFA.get(email_clean.lower())
        if not state:
            raise ValueError("No pending MFA login found for that email. Please enter your password again.")
        client = state["client"]
        res = client.resume_login(state["mfa_state"], mfa_code.strip())
        if isinstance(res, tuple) and len(res) >= 1 and res[0] == "needs_mfa":
            raise ValueError("Invalid or expired MFA code. Please try again.")
        _save_tokens(client)
        _PENDING_MFA.pop(email_clean.lower(), None)
        update_settings(
            {
                "garmin_email": email_clean,
                "garmin_last_status": "Connected to Garmin Connect (MFA verified)",
            }
        )
        return {"ok": True, "connected": True, "email": email_clean}

    if not password:
        raise ValueError("Garmin Connect password is required.")

    # Step 1: initial login with MFA support when library supports return_on_mfa
    try:
        client = Garmin(email=email_clean, password=password, is_cn=False, return_on_mfa=True)
        login_res = client.login()
    except TypeError:
        # Older garminconnect without return_on_mfa kwarg
        client = Garmin(email=email_clean, password=password)
        login_res = client.login()

    if isinstance(login_res, tuple) and len(login_res) >= 2 and login_res[0] == "needs_mfa":
        _PENDING_MFA[email_clean.lower()] = {"client": client, "mfa_state": login_res[1]}
        return {
            "ok": False,
            "needs_mfa": True,
            "email": email_clean,
            "message": "Garmin Connect sent a 2-step verification (MFA) code. Enter it below to finish connecting.",
        }

    _save_tokens(client)
    update_settings(
        {
            "garmin_email": email_clean,
            "garmin_last_status": "Connected to Garmin Connect",
        }
    )
    return {"ok": True, "connected": True, "email": email_clean}


def disconnect_garmin() -> dict[str, Any]:
    _PENDING_MFA.clear()
    if TOKEN_DIR.exists():
        shutil.rmtree(TOKEN_DIR, ignore_errors=True)
    update_settings(
        {
            "garmin_auto_sync": "false",
            "garmin_last_sync_date": "",
            "garmin_last_sync_at": "",
            "garmin_last_status": "Disconnected",
        }
    )
    return {"ok": True, "connected": False}


def _load_client() -> Any:
    installed, _ = is_garmin_installed()
    if not installed:
        raise RuntimeError(f"garminconnect is not installed. Run: {_install_command()}")
    if not has_saved_tokens():
        raise RuntimeError("Not connected to Garmin Connect. Sign in from Running Log → Import GPS.")

    from garminconnect import Garmin  # type: ignore

    client = Garmin()
    client.login(str(TOKEN_DIR))
    return client


def _garmin_run_hash(activity_id: Any) -> str:
    return hashlib.sha256(f"garmin|{activity_id}".encode("utf-8")).hexdigest()[:24]


def _classify_run_type(type_key: str, distance_mi: float) -> str:
    key = (type_key or "").lower()
    mapped = RUNNING_TYPE_MAP.get(key)
    if mapped == "easy" and distance_mi >= 9.0:
        return "long"
    return mapped or ("long" if distance_mi >= 9.0 else "easy")


def _extract_activity_summary(act: dict[str, Any]) -> dict[str, Any]:
    act_type = ((act.get("activityType") or {}).get("typeKey") or "running").lower()
    dist_m = float(act.get("distance") or 0.0)
    dist_mi = round(dist_m * METERS_TO_MILES, 2)
    dur_sec = int(round(float(act.get("movingDuration") or act.get("duration") or 0.0)))
    elap_sec = int(round(float(act.get("elapsedDuration") or act.get("duration") or dur_sec)))
    if elap_sec < dur_sec:
        elap_sec = dur_sec
    pace = round(dur_sec / dist_mi, 1) if dist_mi > 0 and dur_sec > 0 else 0.0
    elev_ft = round(float(act.get("elevationGain") or 0.0) * METERS_TO_FEET, 0)
    raw_cad = act.get("averageRunningCadenceInStepsPerMinute") or act.get("avgCadence")
    avg_cad = None
    if raw_cad:
        cv = int(round(float(raw_cad)))
        avg_cad = cv * 2 if 40 <= cv <= 105 else cv
    start_local = str(act.get("startTimeLocal") or "")
    date_s = start_local[:10] if len(start_local) >= 10 else dt.date.today().isoformat()
    time_s = start_local[11:16] if len(start_local) >= 16 else ""
    avg_hr = int(round(float(act["averageHR"]))) if act.get("averageHR") else None
    max_hr = int(round(float(act["maxHR"]))) if act.get("maxHR") else None
    cals = int(round(float(act["calories"]))) if act.get("calories") else (int(round(dist_mi * 105)) if dist_mi > 0 else None)

    return {
        "date": date_s,
        "start_time": time_s,
        "title": (act.get("activityName") or f"Garmin {date_s} Run").strip(),
        "run_type": _classify_run_type(act_type, dist_mi),
        "distance_mi": dist_mi,
        "duration_sec": dur_sec,
        "elapsed_sec": elap_sec,
        "pace_sec_per_mi": pace,
        "elevation_gain_ft": elev_ft,
        "avg_hr": avg_hr,
        "max_hr": max_hr,
        "avg_cadence": avg_cad,
        "calories": cals,
        "surface": "treadmill" if "treadmill" in act_type or "indoor" in act_type else ("trail" if "trail" in act_type else ("track" if "track" in act_type else "road")),
        "location": (act.get("locationName") or "").strip(),
        "splits": [],
        "track": [],
        "source": "garmin_sync",
    }


def _try_download_gpx(client: Any, activity_id: Any, act_title: str) -> dict[str, Any] | None:
    try:
        fmt_enum = None
        try:
            from garminconnect import Garmin  # type: ignore

            fmt_enum = Garmin.ActivityDownloadFormat.GPX
        except Exception:
            fmt_enum = "GPX"
        raw = client.download_activity(activity_id, dl_fmt=fmt_enum)
        if not raw:
            return None
        xml_text = raw.decode("utf-8", errors="ignore") if isinstance(raw, (bytes, bytearray)) else str(raw)
        if "<trkpt" not in xml_text:
            return None
        parsed = parse_gps_file(xml_text, f"garmin_{activity_id}.gpx")
        if parsed.get("distance_mi", 0) <= 0:
            return None
        if act_title:
            parsed["title"] = act_title
        parsed["source"] = "garmin_sync"
        return parsed
    except Exception:
        return None


def _sync_wellness_days(conn: sqlite3.Connection, client: Any, days: int) -> int:
    today = dt.date.today()
    updated = 0
    for i in range(max(1, min(days, 14))):
        d_str = (today - dt.timedelta(days=i)).isoformat()
        steps = None
        sleep_hrs = None
        cals_note = None
        try:
            stats = client.get_stats(d_str)
            if isinstance(stats, dict) and stats.get("totalSteps"):
                steps = int(stats["totalSteps"])
            if isinstance(stats, dict) and stats.get("restingHeartRate"):
                cals_note = f"RHR {int(stats['restingHeartRate'])} bpm"
        except Exception:
            pass
        try:
            sleep = client.get_sleep_data(d_str)
            if isinstance(sleep, dict):
                dto = sleep.get("dailySleepDTO") or {}
                sleep_sec = dto.get("sleepTimeSeconds")
                if sleep_sec and float(sleep_sec) > 0:
                    sleep_hrs = round(float(sleep_sec) / 3600.0, 2)
        except Exception:
            pass
        if steps is None and sleep_hrs is None:
            continue
        conn.execute(
            """INSERT INTO wellness_daily (date, sleep_hours, steps, notes, is_demo)
            VALUES (?, ?, ?, ?, 0)
            ON CONFLICT(date) DO UPDATE SET
                sleep_hours = COALESCE(excluded.sleep_hours, wellness_daily.sleep_hours),
                steps = COALESCE(excluded.steps, wellness_daily.steps)""",
            (d_str, sleep_hrs, steps, f"Garmin sync ({cals_note})" if cals_note else "Garmin sync"),
        )
        updated += 1
    return updated


def sync_garmin(
    conn: sqlite3.Connection,
    force: bool = False,
    lookback_days: int | None = None,
    client_override: Any = None,
) -> dict[str, Any]:
    """Pull recent Garmin Connect runs (+ optional daily steps/sleep) into SQLite."""
    if not _SYNC_LOCK.acquire(blocking=False):
        return {"ok": False, "skipped": True, "reason": "Garmin sync already in progress"}

    try:
        settings = get_settings(conn)
        today = dt.date.today()
        today_s = today.isoformat()

        if not force:
            if settings.get("garmin_auto_sync", "false") != "true":
                return {"ok": True, "skipped": True, "reason": "Auto-sync disabled"}
            if settings.get("garmin_last_sync_date") == today_s:
                return {"ok": True, "skipped": True, "reason": "Already synced today"}
            if client_override is None and not (is_garmin_installed()[0] and has_saved_tokens()):
                return {"ok": True, "skipped": True, "reason": "Garmin not connected"}

        days = max(1, min(365, int(lookback_days or settings.get("garmin_lookback_days") or 14)))
        cutoff_s = (today - dt.timedelta(days=days)).isoformat()
        default_shoe_raw = settings.get("garmin_default_shoe_id") or ""
        default_shoe_id = int(default_shoe_raw) if default_shoe_raw.isdigit() else None

        client = client_override if client_override is not None else _load_client()
        activities = client.get_activities(0, 60) or []

        imported_runs = 0
        skipped_runs = 0
        errors: list[str] = []

        for act in activities:
            if not isinstance(act, dict):
                continue
            act_type = ((act.get("activityType") or {}).get("typeKey") or "").lower()
            if act_type not in RUNNING_TYPE_MAP and "run" not in act_type:
                continue
            start_local = str(act.get("startTimeLocal") or "")
            act_date = start_local[:10] if len(start_local) >= 10 else ""
            if act_date and act_date < cutoff_s:
                continue
            act_id = act.get("activityId")
            if act_id is None:
                continue
            ihash = _garmin_run_hash(act_id)
            exists = conn.execute("SELECT id FROM runs WHERE import_hash = ?", (ihash,)).fetchone()
            if exists:
                skipped_runs += 1
                continue

            try:
                summary = _extract_activity_summary(act)
                gpx_data = _try_download_gpx(client, act_id, summary["title"])
                if gpx_data:
                    # Merge richer summary metadata with full GPS route & splits
                    rec = {
                        **summary,
                        "distance_mi": gpx_data["distance_mi"],
                        "duration_sec": gpx_data["duration_sec"],
                        "elapsed_sec": gpx_data["elapsed_sec"],
                        "pace_sec_per_mi": gpx_data["pace_sec_per_mi"],
                        "elevation_gain_ft": gpx_data["elevation_gain_ft"] or summary["elevation_gain_ft"],
                        "avg_hr": gpx_data["avg_hr"] or summary["avg_hr"],
                        "max_hr": gpx_data["max_hr"] or summary["max_hr"],
                        "avg_cadence": gpx_data["avg_cadence"] or summary["avg_cadence"],
                        "calories": summary["calories"] or gpx_data["calories"],
                        "splits": gpx_data["splits"],
                        "track": gpx_data["track"],
                    }
                else:
                    rec = summary

                if rec["distance_mi"] <= 0 or rec["duration_sec"] <= 0:
                    continue

                conn.execute(
                    """INSERT INTO runs (
                        date, start_time, title, run_type, distance_mi, duration_sec, elapsed_sec,
                        pace_sec_per_mi, elevation_gain_ft, avg_hr, max_hr, avg_cadence, calories,
                        shoe_id, surface, location, splits_json, track_json, source, import_hash,
                        notes, is_demo
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                    (
                        rec["date"],
                        rec["start_time"],
                        rec["title"],
                        rec["run_type"],
                        rec["distance_mi"],
                        rec["duration_sec"],
                        rec["elapsed_sec"],
                        rec["pace_sec_per_mi"],
                        rec["elevation_gain_ft"],
                        rec["avg_hr"],
                        rec["max_hr"],
                        rec["avg_cadence"],
                        rec["calories"],
                        default_shoe_id,
                        rec["surface"],
                        rec["location"],
                        json.dumps(rec.get("splits") or []),
                        json.dumps(rec.get("track") or []),
                        "garmin_sync",
                        ihash,
                        f"Synced from Garmin Connect (Activity #{act_id})",
                    ),
                )
                imported_runs += 1
            except Exception as exc:
                errors.append(f"Activity {act_id}: {exc}")

        wellness_days = 0
        if settings.get("garmin_sync_wellness", "true") == "true":
            try:
                wellness_days = _sync_wellness_days(conn, client, min(days, 7))
            except Exception as exc:
                errors.append(f"Wellness sync: {exc}")

        conn.commit()
        now_ts = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
        status_msg = f"Synced {imported_runs} new run(s)"
        if skipped_runs:
            status_msg += f", {skipped_runs} already logged"
        if wellness_days:
            status_msg += f", {wellness_days} wellness day(s)"
        if errors:
            status_msg += f" ({len(errors)} warning(s))"

        update_settings(
            {
                "garmin_last_sync_date": today_s,
                "garmin_last_sync_at": now_ts,
                "garmin_last_status": status_msg,
            }
        )
        return {
            "ok": True,
            "skipped": False,
            "imported_runs": imported_runs,
            "skipped_runs": skipped_runs,
            "wellness_days": wellness_days,
            "errors": errors,
            "status": status_msg,
            "synced_at": now_ts,
        }
    except Exception as exc:
        msg = f"Sync error: {exc}"
        try:
            update_settings({"garmin_last_status": msg})
        except Exception:
            pass
        return {"ok": False, "error": str(exc), "status": msg}
    finally:
        _SYNC_LOCK.release()
