"""LifeLedger Year in Review ('Wrapped' / 'Replay') stats aggregator.

100% local-first computation from SQLite. Never sends data externally.
Summarizes every populated module for the requested year (default: active
wrapped year — current year in Dec, previous year in Jan 1–15).
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
from typing import Any


def default_wrapped_year(today: dt.date | None = None) -> int:
    d = today or dt.date.today()
    # Jan 1–15 reflects on the year that just finished
    if d.month == 1 and d.day <= 15:
        return d.year - 1
    return d.year


def is_in_wrapped_window(today: dt.date | None = None) -> bool:
    d = today or dt.date.today()
    return (d.month == 12) or (d.month == 1 and d.day <= 15)


def _safe_rows(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    try:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    except Exception:
        return []


def _pick_archetype(stats: dict[str, Any]) -> dict[str, str]:
    scores = [
        (stats["workouts"]["count"] * 4 + stats["running"]["miles"] * 2, "The Motion Maker", "🏃", "Consistency showed up in your miles, reps, and sweat."),
        (stats["disc_golf"]["rounds"] * 8, "The Chain Chaser", "🥏", "Park days, birdie runs, and scorecards defined your year."),
        (stats["medications"]["doses_taken"] * 1.5, "The Ritual Keeper", "💊", "Small daily check-ins added up to a remarkably steady year."),
        (stats["money"]["savings_rate"] * 2 if stats["money"]["income"] > 0 else 0, "The Wealth Builder", "💎", "You turned discipline into real breathing room this year."),
        (stats["life"]["reminders_done"] * 2 + stats["life"]["notes"] * 3, "The Life Architect", "🗂", "You captured ideas, cleared checklists, and kept life moving."),
        (stats["gig"]["trips"] * 2 + stats["work"]["paystubs"] * 10, "The Hustle Engine", "⚡", "Shifts, routes, and paydays powered your momentum all year."),
    ]
    scores.sort(key=lambda x: x[0], reverse=True)
    if scores[0][0] <= 0:
        return {"title": "The Fresh Starter", "emoji": "✨", "blurb": "Your story is just beginning — keep logging to unlock richer insights next year!"}
    return {"title": scores[0][1], "emoji": scores[0][2], "blurb": scores[0][3]}


def compute_year_wrapped(conn: sqlite3.Connection, year: int | None = None, today: dt.date | None = None) -> dict[str, Any]:
    td = today or dt.date.today()
    yr = int(year) if year else default_wrapped_year(td)
    y0 = f"{yr}-01-01"
    y1 = f"{yr}-12-31"
    prefix = f"{yr}-"

    s_rows = {
        r["key"]: r["value"]
        for r in _safe_rows(conn, "SELECT key, value FROM settings WHERE key IN ('feature_cycle_tracker_enabled','cycle_privacy_discreet','dev_wrapped_force_enabled','wrapped_dismissed_year')")
    }
    cycle_on = str(s_rows.get("feature_cycle_tracker_enabled") or "false").lower() == "true"
    cycle_discreet = str(s_rows.get("cycle_privacy_discreet") or "true").lower() != "false"
    force_on = str(s_rows.get("dev_wrapped_force_enabled") or "false").lower() == "true"
    dismissed_yr = str(s_rows.get("wrapped_dismissed_year") or "").strip()

    # Available years across transactions
    yr_rows = _safe_rows(conn, "SELECT DISTINCT SUBSTR(date, 1, 4) AS y FROM transactions WHERE LENGTH(date) >= 4 ORDER BY y DESC")
    years = sorted({int(r["y"]) for r in yr_rows if str(r["y"]).isdigit()} | {yr, td.year}, reverse=True)

    # Monthly activity & spending arrays (index 0 = Jan, 11 = Dec)
    monthly_spend = [0.0] * 12
    monthly_income = [0.0] * 12
    monthly_events = [0] * 12

    def _bump_month(date_val: Any, n: int = 1) -> None:
        s = str(date_val or "")
        if len(s) >= 7 and s.startswith(prefix):
            try:
                mi = int(s[5:7]) - 1
                if 0 <= mi < 12:
                    monthly_events[mi] += n
            except ValueError:
                pass

    # --- 1. Money / Transactions ---
    txs = _safe_rows(
        conn,
        """SELECT date, merchant, description, category, type, amount, COALESCE(is_transfer, 0) AS is_transfer
           FROM transactions WHERE date >= ? AND date <= ?""",
        (y0, y1),
    )
    income = 0.0
    spend = 0.0
    tx_count = 0
    merch_map: dict[str, dict[str, Any]] = {}
    cat_map: dict[str, float] = {}
    day_spend: dict[str, float] = {}
    biggest_tx: dict[str, Any] | None = None
    for tx in txs:
        tx_count += 1
        _bump_month(tx.get("date"))
        if int(tx.get("is_transfer") or 0) == 1:
            continue
        t = str(tx.get("type") or "").lower()
        amt = float(tx.get("amount") or 0.0)
        abs_a = abs(amt)
        m_idx = -1
        try:
            m_idx = int(str(tx.get("date") or "")[5:7]) - 1
        except Exception:
            pass
        if t in ("income", "deposit", "refund") or (t == "" and amt > 0):
            income += abs_a
            if 0 <= m_idx < 12:
                monthly_income[m_idx] += abs_a
        elif t in ("expense", "payment") or amt < 0:
            spend += abs_a
            if 0 <= m_idx < 12:
                monthly_spend[m_idx] += abs_a
            m_name = str(tx.get("merchant") or tx.get("description") or "Other").strip()[:48] or "Other"
            ent = merch_map.setdefault(m_name, {"name": m_name, "count": 0, "total": 0.0})
            ent["count"] += 1
            ent["total"] = round(ent["total"] + abs_a, 2)
            cat = str(tx.get("category") or "Other").strip()[:40] or "Other"
            cat_map[cat] = round(cat_map.get(cat, 0.0) + abs_a, 2)
            ds = str(tx.get("date") or "")[:10]
            day_spend[ds] = round(day_spend.get(ds, 0.0) + abs_a, 2)
            if biggest_tx is None or abs_a > biggest_tx["amount"]:
                biggest_tx = {"merchant": m_name, "amount": round(abs_a, 2), "date": ds}

    net_saved = round(income - spend, 2)
    savings_rate = round((net_saved / income) * 100.0, 1) if income > 0 else 0.0
    top_merchants = sorted(merch_map.values(), key=lambda x: (-x["count"], -x["total"]))[:5]
    top_categories = [{"name": k, "total": round(v, 2)} for k, v in sorted(cat_map.items(), key=lambda x: -x[1])[:5]]
    biggest_day = max(day_spend.items(), key=lambda x: x[1]) if day_spend else None

    # --- 2. Accounts & Goals ---
    accs = _safe_rows(conn, "SELECT id, name, type, balance, monthly_payment FROM accounts WHERE COALESCE(is_active, 1) = 1")
    liab_types = {"credit_card", "pay_in_4", "student_loan", "car_loan", "auto_loan", "loan", "mortgage", "debt", "personal_loan"}
    assets_now = sum(float(a["balance"] or 0.0) for a in accs if str(a.get("type") or "").lower() not in liab_types)
    debt_now = sum(abs(float(a["balance"] or 0.0)) for a in accs if str(a.get("type") or "").lower() in liab_types)
    goals = _safe_rows(conn, "SELECT name, current_amount, target_amount FROM goals")
    goals_hit = sum(1 for g in goals if float(g.get("target_amount") or 0) > 0 and float(g.get("current_amount") or 0) >= float(g.get("target_amount") or 0))
    snaps = _safe_rows(conn, "SELECT snapshot_date, net_worth FROM balance_snapshots WHERE snapshot_date >= ? AND snapshot_date <= ? ORDER BY snapshot_date ASC", (y0, y1))
    nw_change = round(float(snaps[-1]["net_worth"]) - float(snaps[0]["net_worth"]), 2) if len(snaps) >= 2 else None

    # --- 3. Work / Paystubs / Gig ---
    paystubs = _safe_rows(conn, "SELECT pay_date, gross_pay, net_pay FROM paystubs WHERE pay_date >= ? AND pay_date <= ?", (y0, y1))
    for p in paystubs:
        _bump_month(p.get("pay_date"))
    gross_pay = round(sum(float(p.get("gross_pay") or 0) for p in paystubs), 2)
    net_pay = round(sum(float(p.get("net_pay") or 0) for p in paystubs), 2)
    gigs = _safe_rows(conn, "SELECT date, miles, total_pay, tips, trips, hours FROM spark_trips WHERE date >= ? AND date <= ?", (y0, y1))
    if not gigs:
        gigs = _safe_rows(conn, "SELECT date, miles, pay AS total_pay, tips, trips, hours FROM gig_logs WHERE date >= ? AND date <= ?", (y0, y1))
    for g in gigs:
        _bump_month(g.get("date"))
    gig_pay = round(sum(float(g.get("total_pay") or 0) for g in gigs), 2)
    gig_tips = round(sum(float(g.get("tips") or 0) for g in gigs), 2)
    gig_miles = round(sum(float(g.get("miles") or 0) for g in gigs), 1)
    gig_trips = sum(int(g.get("trips") or 1) for g in gigs)

    # --- 4. Wellness, Workouts & Running ---
    w_logs = _safe_rows(conn, "SELECT date, sleep_hours, steps, water_oz, mood FROM wellness_logs WHERE date >= ? AND date <= ?", (y0, y1))
    for wl in w_logs:
        _bump_month(wl.get("date"))
    sleep_vals = [float(w["sleep_hours"]) for w in w_logs if w.get("sleep_hours") not in (None, "", 0)]
    step_vals = [float(w["steps"]) for w in w_logs if w.get("steps") not in (None, "", 0)]
    workouts = _safe_rows(conn, "SELECT date, type, duration_min, calories FROM workouts WHERE date >= ? AND date <= ?", (y0, y1))
    for wk in workouts:
        _bump_month(wk.get("date"))
    wk_mins = sum(int(wk.get("duration_min") or 0) for wk in workouts)
    wk_cals = sum(int(wk.get("calories") or 0) for wk in workouts)
    wk_types: dict[str, int] = {}
    for wk in workouts:
        wt = str(wk.get("type") or "Workout").strip()
        wk_types[wt] = wk_types.get(wt, 0) + 1
    top_wk = max(wk_types.items(), key=lambda x: x[1])[0] if wk_types else ""

    runs = _safe_rows(conn, "SELECT date, distance_mi, duration_sec FROM runs WHERE date >= ? AND date <= ?", (y0, y1))
    for rn in runs:
        _bump_month(rn.get("date"))
    run_miles = round(sum(float(r.get("distance_mi") or 0) for r in runs), 1)
    longest_run = round(max((float(r.get("distance_mi") or 0) for r in runs), default=0.0), 2)

    # --- 5. Medications ---
    med_logs = _safe_rows(conn, "SELECT log_date, med_id, status FROM medication_logs WHERE log_date >= ? AND log_date <= ?", (y0, y1))
    for ml in med_logs:
        _bump_month(ml.get("log_date"))
    doses_taken = sum(1 for ml in med_logs if str(ml.get("status") or "") == "taken")
    doses_total = len(med_logs)
    adherence = round((doses_taken / doses_total) * 100.0, 1) if doses_total else 0.0
    med_names = {int(m["id"]): str(m["name"]) for m in _safe_rows(conn, "SELECT id, name FROM medications")}
    med_cnt: dict[str, int] = {}
    for ml in med_logs:
        if str(ml.get("status") or "") == "taken":
            nm = med_names.get(int(ml.get("med_id") or 0), "Medication")
            med_cnt[nm] = med_cnt.get(nm, 0) + 1
    top_med = max(med_cnt.items(), key=lambda x: x[1])[0] if med_cnt else ""

    # --- 6. Disc Golf ---
    dg = _safe_rows(conn, "SELECT date, course_name, score_to_par FROM disc_golf_rounds WHERE date >= ? AND date <= ?", (y0, y1))
    for r in dg:
        _bump_month(r.get("date"))
    dg_best = min((int(r["score_to_par"]) for r in dg if r.get("score_to_par") is not None), default=None)
    dg_courses: dict[str, int] = {}
    for r in dg:
        cn = str(r.get("course_name") or "").strip()
        if cn:
            dg_courses[cn] = dg_courses.get(cn, 0) + 1
    fav_course = max(dg_courses.items(), key=lambda x: x[1])[0] if dg_courses else ""

    # --- 7. Cycle Tracker (only included if enabled & not hidden) ---
    cycle_data: dict[str, Any] | None = None
    if cycle_on:
        clogs = _safe_rows(conn, "SELECT date, period_flow, is_period_day, symptoms_json, intimacy_logged, intimacy_count FROM cycle_logs WHERE date >= ? AND date <= ? ORDER BY date ASC", (y0, y1))
        for cl in clogs:
            _bump_month(cl.get("date"))
        if clogs:
            sym_c: dict[str, int] = {}
            p_days = 0
            int_cnt = 0
            for cl in clogs:
                if int(cl.get("is_period_day") or 0) or str(cl.get("period_flow") or "") in ("light", "medium", "heavy"):
                    p_days += 1
                if int(cl.get("intimacy_logged") or 0):
                    int_cnt += max(1, int(cl.get("intimacy_count") or 1))
                try:
                    for sm in json.loads(cl.get("symptoms_json") or "[]"):
                        sym_c[str(sm)] = sym_c.get(str(sm), 0) + 1
                except Exception:
                    pass
            cycle_data = {
                "discreet": cycle_discreet,
                "days_logged": len(clogs),
                "period_days": p_days,
                "top_symptoms": [{"name": k, "count": v} for k, v in sorted(sym_c.items(), key=lambda x: -x[1])[:4]],
                "intimacy_total": 0 if cycle_discreet else int_cnt,
            }

    # --- 8. Life: Reminders, Notes, School, Check-ins ---
    rems = _safe_rows(conn, "SELECT due_date, completed_at, is_completed FROM reminders WHERE (due_date >= ? AND due_date <= ?) OR (completed_at >= ? AND completed_at <= ?)", (y0, y1, y0, y1))
    rems_done = sum(1 for r in rems if int(r.get("is_completed") or 0) == 1)
    notes = _safe_rows(conn, "SELECT created_at FROM notes WHERE created_at >= ? AND created_at <= ?", (y0, y1))
    assigns = _safe_rows(conn, "SELECT due_date, status FROM assignments WHERE due_date >= ? AND due_date <= ?", (y0, y1))
    assigns_done = sum(1 for a in assigns if str(a.get("status") or "").lower() in ("done", "completed", "submitted"))
    checkins = _safe_rows(conn, "SELECT date FROM daily_checkins WHERE date >= ? AND date <= ?", (y0, y1))
    for ch in checkins:
        _bump_month(ch.get("date"))

    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    peak_spend_idx = max(range(12), key=lambda i: monthly_spend[i]) if spend > 0 else 0
    peak_act_idx = max(range(12), key=lambda i: monthly_events[i]) if sum(monthly_events) > 0 else 0
    total_events = sum(monthly_events) + rems_done + len(notes) + assigns_done

    stats = {
        "year": yr,
        "available_years": years,
        "in_window": is_in_wrapped_window(td),
        "force_enabled": force_on,
        "dismissed_for_year": dismissed_yr == str(yr),
        "total_events": total_events,
        "money": {
            "tx_count": tx_count,
            "income": round(income, 2),
            "spend": round(spend, 2),
            "net_saved": net_saved,
            "savings_rate": savings_rate,
            "top_merchants": top_merchants,
            "top_categories": top_categories,
            "biggest_tx": biggest_tx,
            "biggest_day": {"date": biggest_day[0], "amount": round(biggest_day[1], 2)} if biggest_day else None,
            "peak_spend_month": month_names[peak_spend_idx] if spend > 0 else "",
            "peak_spend_amount": round(monthly_spend[peak_spend_idx], 2) if spend > 0 else 0.0,
        },
        "accounts": {
            "count": len(accs),
            "assets_now": round(assets_now, 2),
            "debt_now": round(debt_now, 2),
            "net_worth_now": round(assets_now - debt_now, 2),
            "net_worth_change": nw_change,
            "goals_total": len(goals),
            "goals_hit": goals_hit,
        },
        "work": {"paystubs": len(paystubs), "gross_pay": gross_pay, "net_pay": net_pay},
        "gig": {"entries": len(gigs), "trips": gig_trips, "pay": gig_pay, "tips": gig_tips, "miles": gig_miles},
        "workouts": {"count": len(workouts), "minutes": wk_mins, "calories": wk_cals, "top_type": top_wk},
        "running": {"runs": len(runs), "miles": run_miles, "longest_mi": longest_run},
        "wellness": {
            "days_logged": len(w_logs),
            "avg_sleep": round(sum(sleep_vals) / len(sleep_vals), 1) if sleep_vals else 0.0,
            "total_steps": int(sum(step_vals)),
            "avg_steps": int(sum(step_vals) / len(step_vals)) if step_vals else 0,
        },
        "medications": {"doses_taken": doses_taken, "doses_total": doses_total, "adherence_pct": adherence, "top_med": top_med},
        "disc_golf": {"rounds": len(dg), "best_to_par": dg_best, "fav_course": fav_course},
        "cycle": cycle_data,
        "life": {"reminders_done": rems_done, "notes": len(notes), "assignments_done": assigns_done, "checkins": len(checkins)},
        "monthly": [
            {"month": month_names[i], "spend": round(monthly_spend[i], 2), "income": round(monthly_income[i], 2), "events": monthly_events[i]}
            for i in range(12)
        ],
        "peak_activity_month": month_names[peak_act_idx] if sum(monthly_events) > 0 else "",
    }
    stats["archetype"] = _pick_archetype(stats)
    return stats
