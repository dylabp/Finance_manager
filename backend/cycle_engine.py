"""Cycle & Period Tracker prediction engine and reminder/medication tie-ins.

100% local-first SQLite + E2EE sync compatible. Never sends data externally.
All features stay strictly hidden unless `feature_cycle_tracker_enabled == 'true'`.
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
from typing import Any

# Typical lifespans (days) for auto-computing expiration / replacement reminders
CONTRACEPTION_PRESETS: dict[str, dict[str, Any]] = {
    "Mirena": {"method": "iud_hormonal", "days": 2920, "string_check_days": 30},
    "Liletta": {"method": "iud_hormonal", "days": 2920, "string_check_days": 30},
    "Kyleena": {"method": "iud_hormonal", "days": 1825, "string_check_days": 30},
    "Skyla": {"method": "iud_hormonal", "days": 1095, "string_check_days": 30},
    "Paragard (Copper)": {"method": "iud_copper", "days": 3650, "string_check_days": 30},
    "Nexplanon (Implant)": {"method": "implant", "days": 1095, "string_check_days": 0},
    "Depo-Provera (Shot)": {"method": "injection", "days": 84, "string_check_days": 0},
    "NuvaRing / Annovera": {"method": "ring", "days": 28, "string_check_days": 0},
    "Xulane / Twirla (Patch)": {"method": "patch", "days": 28, "string_check_days": 0},
    "Daily Pill Pack": {"method": "pill", "days": 28, "string_check_days": 0},
}


def _parse_date(val: Any) -> dt.date | None:
    s = str(val or "").strip()[:10]
    try:
        return dt.date.fromisoformat(s)
    except Exception:
        return None


def _safe_json_list(raw: Any) -> list[str]:
    if isinstance(raw, list):
        return [str(x) for x in raw]
    try:
        v = json.loads(str(raw or "[]"))
        return [str(x) for x in v] if isinstance(v, list) else []
    except Exception:
        return []


def compute_cycle_summary(conn: sqlite3.Connection, today_str: str | None = None) -> dict[str, Any]:
    today = _parse_date(today_str) or dt.date.today()
    s_rows = {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM settings WHERE key LIKE 'cycle_%' OR key = 'feature_cycle_tracker_enabled'").fetchall()}
    enabled = str(s_rows.get("feature_cycle_tracker_enabled") or "false").lower() == "true"

    def _si(k: str, dflt: int, lo: int, hi: int) -> int:
        try:
            return max(lo, min(hi, int(s_rows.get(k, dflt))))
        except (TypeError, ValueError):
            return dflt

    cfg_avg_len = _si("cycle_avg_length", 28, 18, 60)
    cfg_avg_per = _si("cycle_avg_period_days", 5, 1, 14)
    luteal_days = _si("cycle_luteal_days", 14, 8, 20)
    remind_before = _si("cycle_remind_period_days_before", 2, 0, 14)
    remind_ov = str(s_rows.get("cycle_remind_ovulation") or "false").lower() == "true"
    discreet = str(s_rows.get("cycle_privacy_discreet") or "true").lower() != "false"

    logs = [
        {**dict(r), "symptoms": _safe_json_list(r["symptoms_json"])}
        for r in conn.execute("SELECT * FROM cycle_logs ORDER BY date ASC").fetchall()
    ]

    # Identify distinct period episodes (gap > 2 days starts a new cycle)
    period_dates: list[dt.date] = []
    for lg in logs:
        if lg.get("is_period_day") or str(lg.get("period_flow") or "none").lower() in ("light", "medium", "heavy"):
            d = _parse_date(lg.get("date"))
            if d:
                period_dates.append(d)

    episodes: list[list[dt.date]] = []
    for d in period_dates:
        if not episodes or (d - episodes[-1][-1]).days > 3:
            episodes.append([d])
        else:
            episodes[-1].append(d)

    # Compute cycle lengths (between consecutive episode start dates)
    cycles: list[dict[str, Any]] = []
    cycle_lens: list[int] = []
    period_lens: list[int] = []
    for i, ep in enumerate(episodes):
        start_d = ep[0]
        end_d = ep[-1]
        p_days = max(1, (end_d - start_d).days + 1)
        period_lens.append(p_days)
        c_len: int | None = None
        if i + 1 < len(episodes):
            diff = (episodes[i + 1][0] - start_d).days
            if 18 <= diff <= 65:
                c_len = diff
                cycle_lens.append(diff)
        cycles.append({
            "start_date": start_d.isoformat(),
            "end_date": end_d.isoformat(),
            "period_days": p_days,
            "cycle_length": c_len,
        })

    avg_cycle = round(sum(cycle_lens[-6:]) / len(cycle_lens[-6:])) if cycle_lens else cfg_avg_len
    avg_period = round(sum(period_lens[-6:]) / len(period_lens[-6:])) if period_lens else cfg_avg_per

    current_cycle_day: int | None = None
    next_period_date: str = ""
    days_until_period: int | None = None
    ovulation_date: str = ""
    fertile_start: str = ""
    fertile_end: str = ""
    phase = "unknown"
    is_on_period_today = False

    if episodes:
        last_start = episodes[-1][0]
        last_end = episodes[-1][-1]
        current_cycle_day = (today - last_start).days + 1
        if current_cycle_day >= 1:
            is_on_period_today = last_start <= today <= last_end
            nxt = last_start + dt.timedelta(days=avg_cycle)
            while nxt < today - dt.timedelta(days=2):
                nxt += dt.timedelta(days=avg_cycle)
            next_period_date = nxt.isoformat()
            days_until_period = (nxt - today).days
            ov = nxt - dt.timedelta(days=luteal_days)
            ovulation_date = ov.isoformat()
            fertile_start = (ov - dt.timedelta(days=5)).isoformat()
            fertile_end = (ov + dt.timedelta(days=1)).isoformat()

            if today <= last_end or (1 <= current_cycle_day <= avg_period):
                phase = "menstrual"
            elif ov - dt.timedelta(days=5) <= today <= ov + dt.timedelta(days=1):
                phase = "fertile"
            elif today < ov - dt.timedelta(days=5):
                phase = "follicular"
            else:
                phase = "luteal"

    # Symptom & intimacy statistics (last 90 days)
    cutoff_90 = (today - dt.timedelta(days=90)).isoformat()
    sym_counts: dict[str, int] = {}
    intimacy_events = 0
    protected_events = 0
    for lg in logs:
        if str(lg.get("date") or "") < cutoff_90:
            continue
        for s in lg.get("symptoms") or []:
            sym_counts[s] = sym_counts.get(s, 0) + 1
        if lg.get("intimacy_logged"):
            cnt = max(1, int(lg.get("intimacy_count") or 1))
            intimacy_events += cnt
            if str(lg.get("intimacy_protection") or "none").lower() not in ("", "none", "unprotected"):
                protected_events += cnt
    top_symptoms = [{"name": k, "count": v} for k, v in sorted(sym_counts.items(), key=lambda x: -x[1])[:8]]

    # Contraception / IUD records
    contra_rows = [dict(r) for r in conn.execute("SELECT * FROM cycle_contraception ORDER BY is_active DESC, id DESC").fetchall()]
    med_map = {int(r["id"]): dict(r) for r in conn.execute("SELECT id, name, dosage_amount, dosage_unit, times_json, is_active FROM medications").fetchall()}
    med_logs_today = {
        int(r["med_id"])
        for r in conn.execute("SELECT med_id FROM medication_logs WHERE log_date = ? AND status = 'taken'", (today.isoformat(),)).fetchall()
    }
    for cr in contra_rows:
        sd = _parse_date(cr.get("start_date"))
        ed = _parse_date(cr.get("expiration_date"))
        lchk = _parse_date(cr.get("last_string_check_date")) or sd
        cr["days_active"] = (today - sd).days if sd else None
        cr["days_until_expiry"] = (ed - today).days if ed else None
        interval = int(cr.get("string_check_interval_days") or 0)
        if interval > 0 and lchk:
            nxt_chk = lchk + dt.timedelta(days=interval)
            cr["next_string_check_date"] = nxt_chk.isoformat()
            cr["string_check_overdue"] = nxt_chk <= today
        else:
            cr["next_string_check_date"] = ""
            cr["string_check_overdue"] = False
        lm_id = cr.get("linked_med_id")
        if lm_id and int(lm_id) in med_map:
            m_obj = med_map[int(lm_id)]
            cr["linked_med_name"] = m_obj.get("name") or ""
            cr["linked_med_taken_today"] = int(lm_id) in med_logs_today
        else:
            cr["linked_med_name"] = ""
            cr["linked_med_taken_today"] = False

    # Linked / relevant medications (linked to contraception OR tagged with cycle/period/pms/birth control/iron/cramps)
    linked_med_ids = {int(c["linked_med_id"]) for c in contra_rows if c.get("linked_med_id")}
    related_kws = ("birth control", "pill", "cycle", "period", "cramp", "pms", "iud", "iron", "prenatal", "folate", "magnesium", "ibuprofen", "naproxen", "spironolactone", "estradiol", "progesterone")
    linked_meds = []
    for mid, m_obj in med_map.items():
        if not int(m_obj.get("is_active") or 0):
            continue
        hay = str(m_obj.get("name") or "").lower()
        if mid in linked_med_ids or any(kw in hay for kw in related_kws):
            linked_meds.append({
                "id": mid,
                "name": m_obj.get("name"),
                "dosage": f"{m_obj.get('dosage_amount') or ''} {m_obj.get('dosage_unit') or ''}".strip(),
                "taken_today": mid in med_logs_today,
                "is_contraception_link": mid in linked_med_ids,
            })

    return {
        "enabled": enabled,
        "today": today.isoformat(),
        "phase": phase,
        "current_cycle_day": current_cycle_day,
        "is_on_period_today": is_on_period_today,
        "avg_cycle_length": avg_cycle,
        "avg_period_days": avg_period,
        "luteal_days": luteal_days,
        "next_period_date": next_period_date,
        "days_until_period": days_until_period,
        "ovulation_date": ovulation_date,
        "fertile_start": fertile_start,
        "fertile_end": fertile_end,
        "discreet_mode": discreet,
        "remind_period_days_before": remind_before,
        "remind_ovulation": remind_ov,
        "cycle_history": list(reversed(cycles[-12:])),
        "top_symptoms": top_symptoms,
        "intimacy_90d": {"total": intimacy_events, "protected": protected_events},
        "contraception": contra_rows,
        "linked_medications": linked_meds,
        "logs": logs[-180:],
        "presets": CONTRACEPTION_PRESETS,
    }


def sync_cycle_reminders(conn: sqlite3.Connection, today_str: str | None = None) -> dict[str, Any]:
    """Create or refresh upcoming reminders tied to predictions & IUD/contraception."""
    summary = compute_cycle_summary(conn, today_str=today_str)
    if not summary.get("enabled"):
        return {"ok": False, "created": 0, "reason": "Cycle Tracker is disabled."}
    discreet = bool(summary.get("discreet_mode", True))
    remind_before = int(summary.get("remind_period_days_before", 2))
    today = _parse_date(summary.get("today")) or dt.date.today()

    # Replace only incomplete cycle-generated reminders (keeps user-completed history intact)
    conn.execute("DELETE FROM reminders WHERE notes LIKE '%[auto:cycle_tracker]%' AND is_completed = 0")

    to_add: list[tuple[str, str, int, str]] = []  # (title, due_date, priority_int, note)
    npd = _parse_date(summary.get("next_period_date"))
    if npd and npd >= today:
        rem_d = max(today, npd - dt.timedelta(days=remind_before))
        title = "Upcoming Cycle Check-In" if discreet else f"Predicted Period Start ({npd.isoformat()})"
        to_add.append((title, rem_d.isoformat(), 3, f"Expected {npd.isoformat()} [auto:cycle_tracker]"))

    if summary.get("remind_ovulation"):
        ovd = _parse_date(summary.get("ovulation_date"))
        if ovd and ovd >= today:
            title = "Window Check-In" if discreet else f"Predicted Ovulation ({ovd.isoformat()})"
            to_add.append((title, ovd.isoformat(), 2, f"Fertile window {summary.get('fertile_start')} → {summary.get('fertile_end')} [auto:cycle_tracker]"))

    for cr in summary.get("contraception") or []:
        if not cr.get("is_active"):
            continue
        lbl = str(cr.get("brand") or cr.get("method") or "Contraception")
        if cr.get("next_string_check_date"):
            scd = _parse_date(cr["next_string_check_date"])
            if scd:
                due = max(today, scd)
                title = "Monthly Health Check" if discreet else f"IUD String Check ({lbl})"
                to_add.append((title, due.isoformat(), 2, f"Routine check for {lbl} [auto:cycle_tracker]"))
        if cr.get("expiration_date"):
            ed = _parse_date(cr["expiration_date"])
            rb = int(cr.get("reminder_days_before") or 30)
            if ed:
                rem_e = max(today, ed - dt.timedelta(days=rb))
                if rem_e <= today + dt.timedelta(days=365):
                    title = "Device / Rx Renewal Check" if discreet else f"{lbl} Replacement / Refill Due ({ed.isoformat()})"
                    to_add.append((title, rem_e.isoformat(), 3, f"Due/expires {ed.isoformat()} [auto:cycle_tracker]"))

    for title, due_date, priority, note in to_add:
        conn.execute(
            "INSERT INTO reminders (title, due_date, priority, notes, is_completed) VALUES (?, ?, ?, ?, 0)",
            (title, due_date, priority, note),
        )
    if to_add:
        conn.commit()
    return {"ok": True, "created": len(to_add), "reminders": [{"title": t, "due_date": d} for t, d, _, _ in to_add]}
