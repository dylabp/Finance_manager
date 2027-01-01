"""Unified Budget & Goals computation & CRUD engine.

Reuses existing LifeLedger stores without duplicating data:
- `transactions` (actual income/expenses/debt payments/savings)
- `subscriptions` (1-click link for fixed expenses)
- `accounts` (1-click link for debt payments & savings goal accounts)
- `goals` (existing Goals tab records, enriched by `analytics.compute_goals`)
- `budgets` (legacy weekly budgets surfaced seamlessly & kept in sync)
"""

from __future__ import annotations

import calendar
import datetime as dt
import json
import re
import sqlite3
from collections import defaultdict
from typing import Any

from .analytics import NOT_INVESTMENT_FLOW_SQL, compute_goals
from .category_matcher import (
    build_merchant_profiles,
    is_uncategorized,
    load_category_rules,
    match_rules_for_tx,
    suggest_for_tx,
)
from .subscriptions import monthly_equivalent

SECTIONS = ("income", "fixed_expense", "variable_expense", "debt", "savings")
DEBT_ACCOUNT_TYPES = {
    "credit_card", "auto_loan", "student_loan", "personal_loan",
    "mortgage", "pay_in_4", "loan", "debt", "medical_debt",
}
_YM_RE = re.compile(r"^\d{4}-\d{2}$")
_WEEKS_PER_MONTH = 52.0 / 12.0


def _read_budget_settings(conn: sqlite3.Connection) -> dict[str, Any]:
    rows = conn.execute(
        "SELECT key, value FROM settings WHERE key IN ('budget_shift_late_income','budget_shift_late_income_day','budget_savings_rate_mode','budget_starting_year')"
    ).fetchall()
    raw = {r["key"]: r["value"] for r in rows}
    shift_on = str(raw.get("budget_shift_late_income") or "false").strip().lower() == "true"
    try:
        shift_day = max(1, min(28, int(raw.get("budget_shift_late_income_day") or 21)))
    except (TypeError, ValueError):
        shift_day = 21
    sr_mode = str(raw.get("budget_savings_rate_mode") or "allocated").strip().lower()
    if sr_mode not in ("allocated", "unspent"):
        sr_mode = "allocated"
    try:
        start_yr = int(raw.get("budget_starting_year") or dt.date.today().year)
    except (TypeError, ValueError):
        start_yr = dt.date.today().year
    return {
        "budget_shift_late_income": shift_on,
        "budget_shift_late_income_day": shift_day,
        "budget_savings_rate_mode": sr_mode,
        "budget_starting_year": start_yr,
    }


def effective_ym(date_str: str, tx_type: str, shift_enabled: bool, shift_day: int) -> str:
    """Apply Excel `Budget - Copy.xlsx` late-income month shift rule."""
    s = str(date_str or "").strip()[:10]
    if len(s) < 7:
        return ""
    ym = s[:7]
    if shift_enabled and str(tx_type or "").lower() in ("income", "deposit", "paycheck") and len(s) == 10:
        try:
            d = dt.date.fromisoformat(s)
            if d.day >= shift_day:
                ny = d.year + (1 if d.month == 12 else 0)
                nm = 1 if d.month == 12 else d.month + 1
                return f"{ny:04d}-{nm:02d}"
        except ValueError:
            pass
    return ym


def _parse_overrides(raw: Any) -> dict[str, float]:
    if isinstance(raw, dict):
        src = raw
    else:
        try:
            src = json.loads(raw or "{}")
        except Exception:
            src = {}
    if not isinstance(src, dict):
        return {}
    out: dict[str, float] = {}
    for k, v in src.items():
        ks = str(k)[:7]
        if _YM_RE.match(ks):
            try:
                out[ks] = max(0.0, round(float(v), 2))
            except (TypeError, ValueError):
                continue
    return out


def _target_for_ym(line: dict[str, Any], ym: str) -> tuple[float, bool]:
    ov = line.get("_overrides") or {}
    if ym in ov:
        return float(ov[ym]), True
    return float(line.get("monthly_target") or 0.0), False


def _target_for_period(line: dict[str, Any], year: int, month: int | None) -> tuple[float, bool]:
    if month is not None:
        return _target_for_ym(line, f"{year:04d}-{month:02d}")
    total = 0.0
    any_ov = False
    for m in range(1, 13):
        t, is_ov = _target_for_ym(line, f"{year:04d}-{m:02d}")
        total += t
        if is_ov:
            any_ov = True
    return round(total, 2), any_ov


def _line_status(section: str, target: float, actual: float, pct_elapsed: float) -> tuple[str, float | None]:
    if target <= 0 and actual <= 0:
        return "idle", None
    if target <= 0:
        return ("met" if section in ("income", "savings", "debt") else "watch"), None
    pct = (actual / target) * 100.0
    pace_delta = round(pct - pct_elapsed, 1)
    if section in ("income", "savings", "debt"):
        if pct >= 100.0:
            return "met", pace_delta
        if pct >= max(0.0, pct_elapsed - 12.0):
            return "on_track", pace_delta
        if pct >= max(0.0, pct_elapsed - 30.0):
            return "watch", pace_delta
        return "under", pace_delta
    # Expense sections
    if pct > 100.0:
        return "over", pace_delta
    if pct >= max(90.0, pct_elapsed + 15.0):
        return "watch", pace_delta
    return "on_track", pace_delta


def _top_doughnut(items: list[dict[str, Any]], key: str = "actual") -> list[dict[str, Any]]:
    ranked = sorted([x for x in items if float(x.get(key) or 0) > 0], key=lambda x: float(x.get(key) or 0), reverse=True)
    top = [{"label": x["name"], "value": round(float(x[key]), 2)} for x in ranked[:5]]
    other_sum = sum(float(x[key]) for x in ranked[5:])
    if other_sum > 0.01:
        top.append({"label": "Other", "value": round(other_sum, 2)})
    return top


def compute_budget_dashboard(conn: sqlite3.Connection, *, year: int | None = None, month: int | None = None) -> dict[str, Any]:
    """Build the unified Budget & Goals payload for desktop and API clients."""
    today = dt.date.today()
    yr = int(year) if year else today.year
    is_year = month is None
    mo = None if is_year else max(1, min(12, int(month)))
    cfg = _read_budget_settings(conn)

    if is_year:
        days_in_period = 366 if calendar.isleap(yr) else 365
        if yr < today.year:
            days_passed = days_in_period
        elif yr > today.year:
            days_passed = 0
        else:
            days_passed = today.timetuple().tm_yday
        period_label = f"{yr} (Total Year)"
    else:
        days_in_period = calendar.monthrange(yr, mo)[1]
        if (yr, mo) < (today.year, today.month):
            days_passed = days_in_period
        elif (yr, mo) > (today.year, today.month):
            days_passed = 0
        else:
            days_passed = today.day
        period_label = f"{calendar.month_name[mo]} {yr}"
    pct_elapsed = round((days_passed / days_in_period * 100.0), 1) if days_in_period else 0.0

    # Load existing tables
    raw_lines = [dict(r) for r in conn.execute("SELECT * FROM budget_lines WHERE is_active = 1 ORDER BY section, sort_order, id").fetchall()]
    for ln in raw_lines:
        ln["_overrides"] = _parse_overrides(ln.get("month_overrides_json"))
        ln["is_virtual_legacy"] = False

    # Surface legacy `budgets` (weekly_limit) seamlessly when no budget_line covers that category
    cat_meta = {
        str(r["name"]).strip().lower(): dict(r)
        for r in conn.execute("SELECT name, icon, color_hex, cat_group, is_fixed FROM categories").fetchall()
    }
    covered_cats = {str(ln.get("category") or "").strip().lower() for ln in raw_lines}
    legacy_rows = conn.execute("SELECT id, category, weekly_limit FROM budgets WHERE weekly_limit > 0 ORDER BY category").fetchall()
    for br in legacy_rows:
        cname = str(br["category"] or "").strip()
        if not cname or cname.lower() in covered_cats:
            continue
        cm = cat_meta.get(cname.lower()) or {}
        if cm.get("cat_group") == "debt":
            sec = "debt"
        elif cm.get("cat_group") == "savings":
            sec = "savings"
        elif cm.get("cat_group") == "income":
            sec = "income"
        elif int(cm.get("is_fixed") or 0) == 1 or cm.get("cat_group") == "bills":
            sec = "fixed_expense"
        else:
            sec = "variable_expense"
        raw_lines.append({
            "id": -int(br["id"]),
            "name": cname,
            "section": sec,
            "category": cname,
            "monthly_target": round(float(br["weekly_limit"]) * _WEEKS_PER_MONTH, 2),
            "month_overrides_json": "{}",
            "_overrides": {},
            "linked_goal_id": None,
            "linked_account_id": None,
            "linked_subscription_id": None,
            "is_active": 1,
            "sort_order": 999,
            "notes": "From weekly category budget",
            "is_virtual_legacy": True,
        })

    goals_bundle = compute_goals(conn)
    goals = goals_bundle.get("goals") or []
    goal_acc_map = {int(g["id"]): g.get("linked_account_id") for g in goals if g.get("linked_account_id")}

    accounts = [dict(r) for r in conn.execute("SELECT * FROM accounts WHERE is_active = 1").fetchall()]
    subs = [dict(r) for r in conn.execute("SELECT * FROM subscriptions WHERE status IN ('active','trial')").fetchall()]
    rules = load_category_rules(conn, include_disabled=False)

    # Load transactions (filter year ±1 month to handle late-income shift into Jan of `yr`)
    tx_rows = [
        dict(r)
        for r in conn.execute(
            f"""SELECT * FROM transactions
                WHERE date >= ? AND date <= ?
                ORDER BY date DESC, id DESC""",
            (f"{yr - 1:04d}-12-01", f"{yr:04d}-12-31"),
        ).fetchall()
    ]
    all_recent_txns = [dict(r) for r in conn.execute("SELECT * FROM transactions ORDER BY date DESC, id DESC LIMIT 400").fetchall()]
    profiles = build_merchant_profiles(all_recent_txns)

    # Build lookup indexes so each tx maps to at most one budget_line
    by_id: dict[int, dict[str, Any]] = {int(ln["id"]): ln for ln in raw_lines if int(ln["id"]) > 0}
    by_cat_sec: dict[tuple[str, str], dict[str, Any]] = {}
    by_cat_any: dict[str, dict[str, Any]] = {}
    debt_by_acc: dict[int, dict[str, Any]] = {}
    savings_by_acc: dict[int, dict[str, Any]] = {}
    for ln in raw_lines:
        cl = str(ln.get("category") or "").strip().lower()
        sec = str(ln.get("section") or "variable_expense")
        if cl:
            by_cat_sec.setdefault((cl, sec), ln)
            by_cat_any.setdefault(cl, ln)
        if sec == "debt" and ln.get("linked_account_id"):
            debt_by_acc[int(ln["linked_account_id"])] = ln
        if sec == "savings":
            acc_id = ln.get("linked_account_id") or goal_acc_map.get(int(ln["linked_goal_id"] or 0))
            if acc_id:
                savings_by_acc[int(acc_id)] = ln

    # Accumulate actuals: line_id -> month(1..12) -> float
    line_month_actual: dict[int, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    # Also track unmapped section totals for accurate dashboard KPIs
    sec_month_actual: dict[str, dict[int, float]] = {s: defaultdict(float) for s in SECTIONS}
    unmapped_period_by_sec_cat: dict[tuple[str, str], float] = defaultdict(float)
    target_ym = f"{yr:04d}-{mo:02d}" if mo else None

    inv_cats = {"investment", "ira", "401k", "brokerage", "retirement", "crypto"}

    for tx in tx_rows:
        t_type = str(tx.get("type") or "expense").lower()
        is_xfer = int(tx.get("is_transfer") or 0) == 1
        amt = abs(float(tx.get("amount") or 0.0))
        if amt <= 0:
            continue
        ym = effective_ym(tx.get("date") or "", t_type, cfg["budget_shift_late_income"], cfg["budget_shift_late_income_day"])
        if not ym or not ym.startswith(f"{yr:04d}-"):
            continue
        m_num = int(ym[5:7])
        in_period = is_year or (m_num == mo)
        cat = str(tx.get("category") or "Other").strip()
        cat_low = cat.lower()
        to_acc = tx.get("to_account_id")

        matched_line: dict[str, Any] | None = None
        eff_sec: str | None = None

        # Explicit transfer to linked debt or savings account
        if is_xfer and to_acc is not None:
            to_i = int(to_acc)
            if to_i in debt_by_acc:
                matched_line = debt_by_acc[to_i]
                eff_sec = "debt"
            elif to_i in savings_by_acc:
                matched_line = savings_by_acc[to_i]
                eff_sec = "savings"
            else:
                continue
        elif is_xfer:
            continue
        else:
            # Rule explicit budget_line_id takes top priority
            rm = match_rules_for_tx(
                description=str(tx.get("description") or ""),
                merchant=str(tx.get("merchant") or ""),
                rules=rules,
                tx_type=t_type,
                account_id=tx.get("account_id"),
                amount=amt,
            )
            if rm and rm.get("budget_line_id") in by_id:
                matched_line = by_id[int(rm["budget_line_id"])]
                eff_sec = matched_line["section"]
            elif t_type in ("income", "deposit", "paycheck", "dividend", "interest"):
                matched_line = by_cat_sec.get((cat_low, "income")) or by_cat_any.get(cat_low)
                if matched_line and matched_line["section"] != "income":
                    matched_line = None
                eff_sec = "income"
            elif t_type == "payment" and tx.get("account_id") in debt_by_acc:
                matched_line = debt_by_acc[int(tx["account_id"])]
                eff_sec = "debt"
            elif cat_low in inv_cats or (cat_meta.get(cat_low) or {}).get("cat_group") == "savings":
                matched_line = by_cat_sec.get((cat_low, "savings")) or by_cat_any.get(cat_low)
                eff_sec = "savings"
            else:
                matched_line = (
                    by_cat_sec.get((cat_low, "fixed_expense"))
                    or by_cat_sec.get((cat_low, "variable_expense"))
                    or by_cat_sec.get((cat_low, "debt"))
                    or by_cat_any.get(cat_low)
                )
                if matched_line and matched_line["section"] == "income":
                    matched_line = None
                if matched_line:
                    eff_sec = matched_line["section"]
                elif (cat_meta.get(cat_low) or {}).get("cat_group") == "debt" or t_type == "payment":
                    eff_sec = "debt"
                elif (cat_meta.get(cat_low) or {}).get("is_fixed") or (cat_meta.get(cat_low) or {}).get("cat_group") == "bills":
                    eff_sec = "fixed_expense"
                else:
                    eff_sec = "variable_expense"

        if eff_sec:
            sec_month_actual[eff_sec][m_num] += amt
        if matched_line is not None:
            line_month_actual[int(matched_line["id"])][m_num] += amt
        elif in_period and eff_sec:
            unmapped_period_by_sec_cat[(eff_sec, cat)] += amt

    # Assemble section rows for selected period
    sections_out: dict[str, list[dict[str, Any]]] = {s: [] for s in SECTIONS}
    totals_planned = {s: 0.0 for s in SECTIONS}
    totals_actual = {s: 0.0 for s in SECTIONS}

    for ln in raw_lines:
        sec = ln["section"] if ln["section"] in SECTIONS else "variable_expense"
        lid = int(ln["id"])
        target, is_ov = _target_for_period(ln, yr, mo)
        actual = sum(line_month_actual[lid].values()) if is_year else float(line_month_actual[lid].get(mo, 0.0))
        actual = round(actual, 2)
        rem = round(max(0.0, target - actual), 2)
        excess = round(max(0.0, actual - target), 2)
        pct = round((actual / target * 100.0), 1) if target > 0 else None
        status, pace_delta = _line_status(sec, target, actual, pct_elapsed)
        totals_planned[sec] += target
        totals_actual[sec] += actual
        sections_out[sec].append({
            "id": lid,
            "name": ln["name"],
            "section": sec,
            "category": ln["category"],
            "monthly_target": round(float(ln.get("monthly_target") or 0.0), 2),
            "target": round(target, 2),
            "actual": actual,
            "remaining": rem,
            "excess": excess,
            "pct_complete": pct,
            "status": status,
            "pace_delta": pace_delta,
            "has_override": is_ov,
            "month_overrides": ln["_overrides"],
            "linked_goal_id": ln.get("linked_goal_id"),
            "linked_account_id": ln.get("linked_account_id"),
            "linked_subscription_id": ln.get("linked_subscription_id"),
            "notes": ln.get("notes") or "",
            "is_virtual_legacy": bool(ln.get("is_virtual_legacy")),
        })

    # Include unmapped spending/income in actual KPIs & doughnut charts (never hide real money!)
    for (sec, cat), amt in sorted(unmapped_period_by_sec_cat.items(), key=lambda kv: -kv[1]):
        if amt <= 0.01:
            continue
        totals_actual[sec] += amt
        sections_out[sec].append({
            "id": None,
            "name": cat,
            "section": sec,
            "category": cat,
            "monthly_target": 0.0,
            "target": 0.0,
            "actual": round(amt, 2),
            "remaining": 0.0,
            "excess": round(amt, 2),
            "pct_complete": None,
            "status": "unplanned",
            "pace_delta": None,
            "has_override": False,
            "month_overrides": {},
            "is_unplanned": True,
        })

    planned_income = round(totals_planned["income"], 2)
    actual_income = round(totals_actual["income"], 2)
    planned_exp = round(totals_planned["fixed_expense"] + totals_planned["variable_expense"], 2)
    actual_exp = round(totals_actual["fixed_expense"] + totals_actual["variable_expense"], 2)
    planned_debt = round(totals_planned["debt"], 2)
    actual_debt = round(totals_actual["debt"], 2)
    planned_sav = round(totals_planned["savings"], 2)
    actual_sav = round(totals_actual["savings"], 2)
    planned_out = round(planned_exp + planned_debt + planned_sav, 2)
    actual_out = round(actual_exp + actual_debt + actual_sav, 2)
    to_be_allocated = round(planned_income - planned_out, 2)
    actual_balance = round(actual_income - actual_out, 2)

    if actual_income > 0:
        if cfg["budget_savings_rate_mode"] == "unspent":
            savings_rate = round((actual_income - actual_exp - actual_debt) / actual_income * 100.0, 1)
        else:
            savings_rate = round(actual_sav / actual_income * 100.0, 1)
    else:
        savings_rate = None

    # 12-month stacked bar series for trends view
    monthly_series = []
    for m_num in range(1, 13):
        m_ym = f"{yr:04d}-{m_num:02d}"
        inc_b = sum(_target_for_ym(ln, m_ym)[0] for ln in raw_lines if ln["section"] == "income")
        exp_b = sum(_target_for_ym(ln, m_ym)[0] for ln in raw_lines if ln["section"] in ("fixed_expense", "variable_expense"))
        debt_b = sum(_target_for_ym(ln, m_ym)[0] for ln in raw_lines if ln["section"] == "debt")
        sav_b = sum(_target_for_ym(ln, m_ym)[0] for ln in raw_lines if ln["section"] == "savings")
        inc_a = float(sec_month_actual["income"].get(m_num, 0.0))
        exp_a = float(sec_month_actual["fixed_expense"].get(m_num, 0.0)) + float(sec_month_actual["variable_expense"].get(m_num, 0.0))
        debt_a = float(sec_month_actual["debt"].get(m_num, 0.0))
        sav_a = float(sec_month_actual["savings"].get(m_num, 0.0))
        monthly_series.append({
            "month": m_num,
            "ym": m_ym,
            "label": calendar.month_abbr[m_num],
            "income_budget": round(inc_b, 2),
            "income_actual": round(inc_a, 2),
            "expenses_budget": round(exp_b, 2),
            "expenses_actual": round(exp_a, 2),
            "debt_budget": round(debt_b, 2),
            "debt_actual": round(debt_a, 2),
            "savings_budget": round(sav_b, 2),
            "savings_actual": round(sav_a, 2),
            "in_focus": is_year or (m_num == mo),
        })

    # Unlinked sync candidates (so Plan & Inputs offers 1-click pulls without duplication)
    linked_subs = {int(ln["linked_subscription_id"]) for ln in raw_lines if ln.get("linked_subscription_id")}
    linked_accs = {int(ln["linked_account_id"]) for ln in raw_lines if ln.get("linked_account_id")}
    linked_goals = {int(ln["linked_goal_id"]) for ln in raw_lines if ln.get("linked_goal_id")}

    unlinked_subs = [
        {
            "id": int(s["id"]),
            "name": s["name"],
            "category": s.get("category") or "Phone & Subscriptions",
            "monthly_amount": round(monthly_equivalent(float(s.get("amount") or 0), str(s.get("frequency") or "monthly"), int(s.get("custom_days") or 30)), 2),
        }
        for s in subs
        if int(s["id"]) not in linked_subs and str(s.get("tx_type") or "expense") != "income"
    ]
    unlinked_debts = [
        {
            "id": int(a["id"]),
            "name": a["name"],
            "type": a["type"],
            "balance": round(float(a.get("balance") or 0), 2),
            "apr": float(a.get("apr") or 0),
            "monthly_payment": round(float(a.get("monthly_payment") or 0), 2),
        }
        for a in accounts
        if a.get("type") in DEBT_ACCOUNT_TYPES and int(a["id"]) not in linked_accs and float(a.get("balance") or 0) > 0
    ]
    unlinked_goals = [
        {
            "id": int(g["id"]),
            "name": g["name"],
            "monthly_needed": round(float(g.get("monthly_needed") or 0), 2),
            "remaining_amount": round(float(g.get("remaining_amount") or 0), 2),
            "linked_account_id": g.get("linked_account_id"),
        }
        for g in goals
        if not g.get("is_completed") and int(g["id"]) not in linked_goals
    ]

    # Easy Bank Transaction Assignment list (uncategorized or unplanned)
    unassigned_txns: list[dict[str, Any]] = []
    for tx in all_recent_txns:
        if int(tx.get("is_transfer") or 0) == 1:
            continue
        cat_l = str(tx.get("category") or "").strip().lower()
        needs_assign = is_uncategorized(cat_l) or (
            cat_l not in by_cat_any and len(raw_lines) > 0 and str(tx.get("source") or "").lower() in ("plaid", "teller", "csv", "ofx", "qfx")
        )
        if not needs_assign:
            continue
        sug = suggest_for_tx(tx, rules, profiles, allow_already_categorized=False)
        unassigned_txns.append({
            "id": int(tx["id"]),
            "date": str(tx.get("date") or ""),
            "merchant": str(tx.get("merchant") or tx.get("description") or "")[:64],
            "description": str(tx.get("description") or "")[:120],
            "amount": round(abs(float(tx.get("amount") or 0)), 2),
            "type": str(tx.get("type") or "expense"),
            "category": str(tx.get("category") or "Other"),
            "source": str(tx.get("source") or "manual"),
            "suggestion": sug,
        })
        if len(unassigned_txns) >= 80:
            break

    has_real_plan = any(not ln.get("is_virtual_legacy") for ln in raw_lines) or bool(legacy_rows)
    return {
        "settings": cfg,
        "period": {
            "year": yr,
            "month": mo,
            "is_year": is_year,
            "label": period_label,
            "days_in_period": days_in_period,
            "days_passed": days_passed,
            "pct_elapsed": pct_elapsed,
            "target_ym": target_ym or "",
        },
        "summary": {
            "has_plan": has_real_plan,
            "planned_income": planned_income,
            "actual_income": actual_income,
            "planned_fixed": round(totals_planned["fixed_expense"], 2),
            "actual_fixed": round(totals_actual["fixed_expense"], 2),
            "planned_variable": round(totals_planned["variable_expense"], 2),
            "actual_variable": round(totals_actual["variable_expense"], 2),
            "planned_expenses": planned_exp,
            "actual_expenses": actual_exp,
            "planned_debt": planned_debt,
            "actual_debt": actual_debt,
            "planned_savings": planned_sav,
            "actual_savings": actual_sav,
            "planned_total_out": planned_out,
            "actual_total_out": actual_out,
            "to_be_allocated": to_be_allocated,
            "actual_balance": actual_balance,
            "savings_rate": savings_rate,
            "savings_rate_mode": cfg["budget_savings_rate_mode"],
            "unassigned_count": len(unassigned_txns),
            "line_count": sum(1 for ln in raw_lines if not ln.get("is_virtual_legacy")),
        },
        "sections": sections_out,
        "doughnuts": {
            "income": _top_doughnut(sections_out["income"]),
            "expenses": _top_doughnut(sections_out["fixed_expense"] + sections_out["variable_expense"] + sections_out["debt"]),
            "savings": _top_doughnut(sections_out["savings"]),
        },
        "monthly_series": monthly_series,
        "sync_sources": {
            "subscriptions": unlinked_subs,
            "debts": unlinked_debts,
            "goals": unlinked_goals,
        },
        "unassigned_txns": unassigned_txns,
        "goals": goals_bundle,
    }


def upsert_budget_line(conn: sqlite3.Connection, payload: dict[str, Any], line_id: int | None = None) -> dict[str, Any]:
    name = str(payload.get("name") or payload.get("category") or "").strip()[:80]
    if not name:
        raise ValueError("Budget line name is required.")
    sec = str(payload.get("section") or "variable_expense").strip().lower()
    if sec not in SECTIONS:
        sec = "variable_expense"
    cat = str(payload.get("category") or name).strip()[:80]
    try:
        monthly = max(0.0, round(float(payload.get("monthly_target") or 0.0), 2))
    except (TypeError, ValueError):
        monthly = 0.0
    overrides = _parse_overrides(payload.get("month_overrides") if "month_overrides" in payload else payload.get("month_overrides_json"))
    l_goal = int(payload["linked_goal_id"]) if str(payload.get("linked_goal_id") or "").isdigit() else None
    l_acc = int(payload["linked_account_id"]) if str(payload.get("linked_account_id") or "").isdigit() else None
    l_sub = int(payload["linked_subscription_id"]) if str(payload.get("linked_subscription_id") or "").isdigit() else None
    sort_order = int(payload.get("sort_order") or 50)
    notes = str(payload.get("notes") or "")[:300]
    ov_json = json.dumps(overrides, separators=(",", ":"))

    if line_id is not None and int(line_id) > 0:
        conn.execute(
            """UPDATE budget_lines
               SET name=?, section=?, category=?, monthly_target=?, month_overrides_json=?,
                   linked_goal_id=?, linked_account_id=?, linked_subscription_id=?,
                   sort_order=?, notes=?, is_active=1, updated_at=datetime('now')
               WHERE id=?""",
            (name, sec, cat, monthly, ov_json, l_goal, l_acc, l_sub, sort_order, notes, int(line_id)),
        )
        lid = int(line_id)
    else:
        cur = conn.execute(
            """INSERT INTO budget_lines
               (name, section, category, monthly_target, month_overrides_json, linked_goal_id, linked_account_id, linked_subscription_id, sort_order, notes, is_active)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
            (name, sec, cat, monthly, ov_json, l_goal, l_acc, l_sub, sort_order, notes),
        )
        lid = int(cur.lastrowid)

    # Keep legacy weekly budgets in sync for expense categories that already exist in `budgets`
    if sec in ("fixed_expense", "variable_expense") and cat:
        ex_b = conn.execute("SELECT id FROM budgets WHERE LOWER(category)=LOWER(?)", (cat,)).fetchone()
        if ex_b:
            conn.execute(
                "UPDATE budgets SET weekly_limit=?, updated_at=datetime('now') WHERE id=?",
                (round(monthly / _WEEKS_PER_MONTH, 2), int(ex_b["id"])),
            )

    conn.commit()
    row = conn.execute("SELECT * FROM budget_lines WHERE id=?", (lid,)).fetchone()
    return dict(row) if row else {}


def set_month_override(conn: sqlite3.Connection, line_id: int, ym: str, amount: float | None) -> dict[str, Any]:
    if not _YM_RE.match(str(ym or "")):
        raise ValueError("Invalid month (expected YYYY-MM).")
    row = conn.execute("SELECT * FROM budget_lines WHERE id=?", (int(line_id),)).fetchone()
    if not row:
        raise ValueError("Budget line not found.")
    ov = _parse_overrides(row["month_overrides_json"])
    if amount is None or amount == "":
        ov.pop(ym, None)
    else:
        ov[ym] = max(0.0, round(float(amount), 2))
    conn.execute(
        "UPDATE budget_lines SET month_overrides_json=?, updated_at=datetime('now') WHERE id=?",
        (json.dumps(ov, separators=(",", ":")), int(line_id)),
    )
    conn.commit()
    return {"ok": True, "id": int(line_id), "month_overrides": ov}


def delete_budget_line(conn: sqlite3.Connection, line_id: int) -> bool:
    rc = conn.execute("DELETE FROM budget_lines WHERE id=?", (int(line_id),))
    conn.commit()
    return bool(rc.rowcount)


def sync_sources_into_budget(conn: sqlite3.Connection, kind: str) -> dict[str, Any]:
    """Idempotently pull active bills/subscriptions, debt accounts, or goals into `budget_lines`."""
    added = 0
    if kind in ("bills", "subscriptions", "all"):
        linked = {r["linked_subscription_id"] for r in conn.execute("SELECT linked_subscription_id FROM budget_lines WHERE linked_subscription_id IS NOT NULL").fetchall()}
        subs = conn.execute("SELECT * FROM subscriptions WHERE status IN ('active','trial')").fetchall()
        for s in subs:
            if s["id"] in linked or str(s["tx_type"] or "expense") == "income":
                continue
            mo_amt = round(monthly_equivalent(float(s["amount"] or 0), str(s["frequency"] or "monthly"), int(s["custom_days"] or 30)), 2)
            conn.execute(
                """INSERT INTO budget_lines (name, section, category, monthly_target, linked_subscription_id, linked_account_id, notes)
                   VALUES (?, 'fixed_expense', ?, ?, ?, ?, 'Linked from Bills & Subscriptions')""",
                (str(s["name"])[:80], str(s["category"] or "Phone & Subscriptions")[:80], mo_amt, int(s["id"]), s["account_id"]),
            )
            added += 1

    if kind in ("debts", "all"):
        linked = {r["linked_account_id"] for r in conn.execute("SELECT linked_account_id FROM budget_lines WHERE section='debt' AND linked_account_id IS NOT NULL").fetchall()}
        accs = conn.execute("SELECT * FROM accounts WHERE is_active=1").fetchall()
        for a in accs:
            if a["type"] not in DEBT_ACCOUNT_TYPES or a["id"] in linked or float(a["balance"] or 0) <= 0:
                continue
            pmt = round(float(a["monthly_payment"] or 0), 2)
            if pmt <= 0 and a["type"] == "pay_in_4":
                rem_i = max(1, int(a["installments_total"] or 4) - int(a["installments_paid"] or 0))
                pmt = round(float(a["balance"] or 0) / rem_i, 2)
            cat = "Credit Card Payment" if a["type"] == "credit_card" else "Loan Payment"
            conn.execute(
                """INSERT INTO budget_lines (name, section, category, monthly_target, linked_account_id, notes)
                   VALUES (?, 'debt', ?, ?, ?, 'Linked from Accounts & Debts')""",
                (str(a["name"])[:80], cat, pmt, int(a["id"])),
            )
            added += 1

    if kind in ("goals", "all"):
        linked = {r["linked_goal_id"] for r in conn.execute("SELECT linked_goal_id FROM budget_lines WHERE linked_goal_id IS NOT NULL").fetchall()}
        for g in compute_goals(conn).get("goals") or []:
            if g.get("is_completed") or g["id"] in linked:
                continue
            mo_amt = round(float(g.get("monthly_needed") or 0), 2)
            conn.execute(
                """INSERT INTO budget_lines (name, section, category, monthly_target, linked_goal_id, linked_account_id, notes)
                   VALUES (?, 'savings', 'Savings', ?, ?, ?, 'Linked from Goals')""",
                (str(g["name"])[:80], mo_amt, int(g["id"]), g.get("linked_account_id")),
            )
            added += 1

    conn.commit()
    return {"ok": True, "kind": kind, "added": added}
