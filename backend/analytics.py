"""Financial analytics, Robinhood-style time series, Spark/W-2 calculators, and 2026 tax engine."""

from __future__ import annotations

import datetime as dt
import json
import math
import sqlite3
import statistics
from collections import defaultdict
from typing import Any

from .db import ACCOUNT_TYPES, account_group, get_settings, is_liability_type
from .integrations import integration_on, kind_on
from .subscriptions import advance_due_date, frequency_label, monthly_equivalent
from .vehicle_service import (
    effective_last as _vs_effective_last,
    record_matches_item as _vs_record_matches,
    seed_fix_count as _vs_seed_fix_count,
)

# 2026 Federal Income Tax Brackets (upper bound, rate)
FEDERAL_BRACKETS_2026: dict[str, list[tuple[float, float]]] = {
    "single": [
        (12400.0, 0.10),
        (50400.0, 0.12),
        (105700.0, 0.22),
        (201775.0, 0.24),
        (256225.0, 0.32),
        (640600.0, 0.35),
        (float("inf"), 0.37),
    ],
    "married_joint": [
        (24800.0, 0.10),
        (100800.0, 0.12),
        (211400.0, 0.22),
        (403550.0, 0.24),
        (512500.0, 0.32),
        (768700.0, 0.35),
        (float("inf"), 0.37),
    ],
    "head_of_household": [
        (17700.0, 0.10),
        (67450.0, 0.12),
        (105700.0, 0.22),
        (201775.0, 0.24),
        (256225.0, 0.32),
        (640600.0, 0.35),
        (float("inf"), 0.37),
    ],
    "married_separate": [
        (12400.0, 0.10),
        (50400.0, 0.12),
        (105700.0, 0.22),
        (201775.0, 0.24),
        (256225.0, 0.32),
        (640600.0, 0.35),
        (float("inf"), 0.37),
    ],
}

STANDARD_DEDUCTION_2026: dict[str, float] = {
    "single": 16100.0,
    "married_joint": 32200.0,
    "head_of_household": 24150.0,
    "married_separate": 16100.0,
}

# Expenses that count as actual cash outflow (transfers excluded from spending)
SPENDING_TYPES = {"expense", "payment"}
INCOME_TYPES = {"income", "deposit", "refund"}

# Categories the investment rules (category_packs / db DEFAULT rules) file under type "investment".
INVESTMENT_CATEGORIES = ("Investment", "401(k) & Retirement", "Crypto")

# SQL twin of cashflow_bucket()'s "ignore" cases, for the few queries that sum in SQL.
# It leaves a transaction out of income/spending totals when it is brokerage-internal or a
# bank-side investment contribution (see cashflow_bucket). Keep the two in step (tests/test_spending_breakdown.py).
_INV_CATS_SQL = ", ".join("'" + c.replace("'", "''") + "'" for c in INVESTMENT_CATEGORIES)
NOT_INVESTMENT_FLOW_SQL = (
    "NOT (COALESCE(source, '') = 'plaid_inv' AND category = 'Investment') "
    f"AND NOT (COALESCE(source, '') = 'plaid' AND type = 'expense' AND COALESCE(manual_override, 0) = 0 AND category IN ({_INV_CATS_SQL}))"
)


def cashflow_bucket(t: dict[str, Any]) -> str:
    """Which cash-flow total a transaction belongs to: income | spending | invested | transfer | internal.

    Only real income and real spending reach the Spending Breakdown and savings rate:
    - is_transfer rows (matched account-to-account moves, card payments) are never counted.
    - type "investment" is money put into investments: counted as "invested", never as spending.
    - Plaid brokerage activity (source "plaid_inv", category "Investment": buys, sells, rebalances,
      reinvested dividends, cash moved in/out of the brokerage) is the same money changing form inside
      the brokerage, so it is "internal" (not income, not spending). Dividends, interest and fees on those
      accounts keep their own categories and still count.
    - A Plaid bank-side outflow that an investment rule categorised (e.g. a deposit to a brokerage) was
      stored as type "expense" because the rule's type was dropped on import; treat it as "invested".
      Rows the user edited by hand (manual_override) are respected as they are.
    """
    if int(_safe_float(t.get("is_transfer"))) == 1:
        return "transfer"
    tp = str(t.get("type") or "").lower()
    src = str(t.get("source") or "").lower()
    cat = str(t.get("category") or "")
    if src == "plaid_inv" and cat == "Investment":
        return "internal"
    if tp == "investment":
        return "invested"
    if tp == "expense" and src == "plaid" and not int(_safe_float(t.get("manual_override"))) and cat in INVESTMENT_CATEGORIES:
        return "invested"
    if tp in INCOME_TYPES:
        return "income"
    if tp in SPENDING_TYPES:
        return "spending"
    return "transfer"


def _parse_date(s: str | None) -> dt.date:
    if not s:
        return dt.date.today()
    try:
        return dt.date.fromisoformat(s[:10])
    except Exception:
        return dt.date.today()


def _monday_of(d: dt.date) -> dt.date:
    return d - dt.timedelta(days=d.weekday())


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None or v == "":
            return default
        return float(v)
    except Exception:
        return default


def _acc_due_override(conn: sqlite3.Connection, account: dict[str, Any], overrides: dict[str, Any]) -> dt.date | None:
    """User's one-time next-payment date for a loan/card (see subscriptions.set_due_override); None when not set/used up."""
    try:
        if not overrides or f"acc:{int(account['id'])}" not in overrides:
            return None
        from .subscriptions import account_due_override
        return account_due_override(conn, account, overrides)
    except Exception:
        return None


def _range_start_date(range_key: str, today: dt.date) -> dt.date:
    rk = (range_key or "3M").upper()
    if rk == "1W":
        return today - dt.timedelta(days=7)
    if rk == "1M":
        return today - dt.timedelta(days=30)
    if rk == "3M":
        return today - dt.timedelta(days=90)
    if rk == "6M":
        return today - dt.timedelta(days=180)
    if rk == "YTD":
        return dt.date(today.year, 1, 1)
    if rk == "1Y":
        return today - dt.timedelta(days=365)
    return dt.date(2000, 1, 1)


def get_mileage_rate_for_date(date_str: str, settings: dict[str, str]) -> float:
    mode = settings.get("mileage_rate_mode", "irs_2026_split")
    if mode == "custom":
        return max(0.0, _safe_float(settings.get("mileage_rate_custom"), 0.76))
    d = _parse_date(date_str)
    if d.year == 2026:
        # IRS 2026 mid-year business mileage rate adjustment
        return 0.725 if d < dt.date(2026, 7, 1) else 0.76
    return max(0.0, _safe_float(settings.get("mileage_rate_custom"), 0.76))


def fetch_accounts_summary(conn: sqlite3.Connection) -> dict[str, Any]:
    rows = [dict(r) for r in conn.execute("SELECT * FROM accounts WHERE is_active = 1 ORDER BY type, name").fetchall()]
    cash_total = 0.0
    inv_total = 0.0
    debt_total = 0.0
    cc_balance = 0.0
    cc_limit = 0.0
    pay_in_4_balance = 0.0
    student_loan_balance = 0.0
    car_loan_balance = 0.0
    other_loan_balance = 0.0
    pending_deposits = 0.0

    try:
        from .subscriptions import load_due_overrides as _load_due_ovs_fas
        _ovs_fas = _load_due_ovs_fas(conn)
    except Exception:
        _ovs_fas = {}
    for a in rows:
        bal = _safe_float(a["balance"])
        t = a["type"]
        meta = ACCOUNT_TYPES.get(t, {"label": t, "group": "cash", "is_liability": False})
        _ovd = _acc_due_override(conn, a, _ovs_fas) if (t != "pay_in_4" and meta["is_liability"]) else None
        a["due_override"] = _ovd.isoformat() if _ovd else ""
        a["type_label"] = meta["label"]
        a["group"] = meta["group"]
        a["is_liability"] = meta["is_liability"]
        psd = str(a.get("payment_start_date") or "").strip()
        is_def_flag = bool(int(a.get("is_deferred") or 0))
        a["is_deferred"] = 1 if is_def_flag else 0
        a["loan_subsidy_type"] = str(a.get("loan_subsidy_type") or "").strip().lower()
        a["is_currently_deferred"] = bool(is_def_flag or (psd and psd > dt.date.today().isoformat()))

        if meta["is_liability"]:
            debt_total += bal
            if t == "credit_card":
                cc_balance += bal
                cc_limit += _safe_float(a.get("credit_limit"))
                a["utilization"] = (bal / a["credit_limit"] * 100.0) if _safe_float(a.get("credit_limit")) > 0 else 0.0
                try:  # cash advances taken on this card in the last 90 days, and what they cost (shown on the card)
                    _since = (dt.date.today() - dt.timedelta(days=90)).isoformat()
                    _ca = conn.execute(
                        "SELECT COALESCE(SUM(CASE WHEN category = 'Cash Advance' AND type = 'expense' THEN amount END), 0) AS adv, "
                        "COALESCE(SUM(CASE WHEN category = 'Cash Advance Fees & Interest' THEN (CASE WHEN type = 'refund' THEN -amount ELSE amount END) END), 0) AS fees "
                        "FROM transactions WHERE account_id = ? AND date >= ?", (a["id"], _since)).fetchone()
                    a["cash_advance_90d"] = round(_safe_float(_ca["adv"]), 2)
                    a["cash_advance_fees_90d"] = round(_safe_float(_ca["fees"]), 2)
                except Exception:
                    a["cash_advance_90d"] = a["cash_advance_fees_90d"] = 0.0
            elif t == "pay_in_4":
                pay_in_4_balance += bal
            elif t == "student_loan":
                student_loan_balance += bal
            elif t == "car_loan":
                car_loan_balance += bal
            else:
                other_loan_balance += bal
        else:
            if meta["group"] == "investments":
                inv_total += bal
            else:
                cash_total += bal
                if t == "deposit":
                    pending_deposits += bal

    total_assets = cash_total + inv_total
    net_worth = total_assets - debt_total
    credit_util = (cc_balance / cc_limit * 100.0) if cc_limit > 0 else 0.0

    return {
        "accounts": rows,
        "totals": {
            "cash": round(cash_total, 2),
            "pending_deposits": round(pending_deposits, 2),
            "investments": round(inv_total, 2),
            "assets": round(total_assets, 2),
            "debt": round(debt_total, 2),
            "credit_cards": round(cc_balance, 2),
            "credit_limit": round(cc_limit, 2),
            "credit_utilization": round(credit_util, 1),
            "pay_in_4": round(pay_in_4_balance, 2),
            "student_loans": round(student_loan_balance, 2),
            "car_loans": round(car_loan_balance, 2),
            "other_loans": round(other_loan_balance, 2),
            "net_worth": round(net_worth, 2),
        },
    }


def build_account_history_series(conn: sqlite3.Connection, account_id: int) -> dict[str, Any]:
    """Return editable snapshots plus a chart series combining snapshots, transactions, and current balance."""
    acc_row = conn.execute("SELECT * FROM accounts WHERE id = ?", (int(account_id),)).fetchone()
    if not acc_row:
        return {"account": None, "snapshots": [], "points": [], "tx_count": 0}
    acc = dict(acc_row)
    aid = int(acc["id"])
    is_liab = is_liability_type(acc.get("type"))
    today_iso = dt.date.today().isoformat()

    snap_rows = conn.execute(
        "SELECT id, date, account_id, balance FROM balance_snapshots WHERE account_id = ? ORDER BY date ASC, id ASC",
        (aid,),
    ).fetchall()
    snaps = [dict(r) for r in snap_rows]
    snap_by_date: dict[str, float] = {}
    for s in snaps:
        ds = str(s.get("date") or "")[:10]
        if ds:
            snap_by_date[ds] = _safe_float(s.get("balance"))

    tx_rows = conn.execute(
        """SELECT date, account_id, to_account_id, type, amount
           FROM transactions
           WHERE (account_id = ? OR to_account_id = ?)
             AND date IS NOT NULL AND date != ''
           ORDER BY date DESC, id DESC""",
        (aid, aid),
    ).fetchall()
    delta_by_date: dict[str, float] = defaultdict(float)
    for r in tx_rows:
        ds = str(r["date"] or "")[:10]
        if not ds or ds > today_iso:
            continue
        amt = abs(_safe_float(r["amount"]))
        if amt <= 0:
            continue
        typ = str(r["type"] or "").lower()
        src_id = int(r["account_id"]) if r["account_id"] is not None else -1
        dst_id = int(r["to_account_id"]) if r["to_account_id"] is not None else -1
        chg = 0.0
        if src_id == aid and dst_id != aid:
            if is_liab:
                chg = amt if typ in ("expense", "charge", "fee", "interest", "transfer") else (-amt if typ in ("payment", "refund", "income", "deposit") else 0.0)
            else:
                chg = amt if typ in ("income", "deposit", "refund", "interest", "dividend") else (-amt if typ in ("expense", "payment", "withdrawal", "fee", "transfer") else 0.0)
        elif dst_id == aid and src_id != aid:
            chg = -amt if is_liab else amt
        if chg != 0.0:
            delta_by_date[ds] += chg

    # Collect every relevant date (snapshots + tx dates + today's live balance)
    all_dates = sorted({d for d in list(snap_by_date.keys()) + list(delta_by_date.keys()) + [today_iso] if d})
    # Walk backward from today's live balance, snapping to real balance_snapshots whenever present
    cur_bal = _safe_float(acc.get("balance"))
    running = cur_bal
    points_rev: list[dict[str, Any]] = []
    for ds in reversed(all_dates):
        if ds in snap_by_date:
            running = snap_by_date[ds]
            src = "snapshot"
        elif ds == today_iso:
            running = cur_bal
            src = "current"
        else:
            src = "tx"
        points_rev.append({
            "date": ds,
            "label": ds,
            "value": round(running, 2),
            "source": src,
        })
        if ds in delta_by_date:
            running -= delta_by_date[ds]
    # Include opening balance right before the earliest transaction so single-tx accounts show the real drop/rise
    if all_dates and all_dates[0] in delta_by_date and all_dates[0] not in snap_by_date:
        try:
            prev_ds = (dt.date.fromisoformat(all_dates[0]) - dt.timedelta(days=1)).isoformat()
            points_rev.append({
                "date": prev_ds,
                "label": prev_ds,
                "value": round(running, 2),
                "source": "tx",
            })
        except Exception:
            pass
    points = list(reversed(points_rev))
    return {
        "account": acc,
        "snapshots": snaps,
        "points": points,
        "tx_count": len(tx_rows),
    }


def build_net_worth_series(conn: sqlite3.Connection, range_key: str = "3M") -> list[dict[str, Any]]:
    """Build rich, timeframe-responsive financial time series from snapshots + transaction history backfill."""
    rk = (range_key or "3M").upper()
    today = dt.date.today()
    acc_rows = {
        int(r["id"]): dict(r)
        for r in conn.execute("SELECT id, type, balance FROM accounts WHERE is_active = 1").fetchall()
    }
    if not acc_rows:
        return []

    def _is_inv_type(t: str) -> bool:
        return str(t or "").lower() in ("brokerage", "roth_ira", "traditional_ira", "401k", "investment", "ira", "crypto", "retirement", "hsa")

    def _is_cash_type(t: str) -> bool:
        return not is_liability_type(t) and not _is_inv_type(t)

    # Determine start date (for ALL, inspect earliest transaction or snapshot)
    start = _range_start_date(rk, today)
    if rk == "ALL":
        e_tx = conn.execute("SELECT MIN(date) FROM transactions WHERE date IS NOT NULL AND date != ''").fetchone()[0]
        e_sn = conn.execute("SELECT MIN(date) FROM balance_snapshots WHERE date IS NOT NULL AND date != ''").fetchone()[0]
        cands = [_parse_date(x) for x in (e_tx, e_sn) if x]
        start = min(cands) if cands else (today - dt.timedelta(days=90))
        if (today - start).days < 7:
            start = today - dt.timedelta(days=7)

    total_days = max(1, (today - start).days)
    # Choose bucket step so charts stay crisp and responsive across every timeframe
    if total_days <= 45:
        step = 1
    elif total_days <= 120:
        step = 2
    elif total_days <= 240:
        step = 4
    elif total_days <= 420:
        step = 7
    else:
        step = max(7, total_days // 65)

    # Load all snapshots (for dates with real snapshots)
    snap_rows = conn.execute(
        "SELECT date, account_id, balance FROM balance_snapshots ORDER BY date ASC"
    ).fetchall()
    snaps_by_date: dict[str, dict[int, float]] = defaultdict(dict)
    for r in snap_rows:
        aid = int(r["account_id"])
        if aid in acc_rows and r["date"]:
            snaps_by_date[str(r["date"])[:10]][aid] = _safe_float(r["balance"])

    # Load transactions to reconstruct historical balances when snapshots are sparse & populate income/spending
    tx_rows = conn.execute(
        "SELECT date, account_id, type, amount, category, source, manual_override, COALESCE(is_transfer, 0) AS is_transfer "
        "FROM transactions WHERE date >= ? AND date <= ? ORDER BY date DESC, id DESC",
        (start.isoformat(), today.isoformat()),
    ).fetchall()
    inc_by_date: dict[str, float] = defaultdict(float)
    spd_by_date: dict[str, float] = defaultdict(float)
    delta_by_date_acc: dict[str, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    for r in tx_rows:
        ds = str(r["date"] or "")[:10]
        if not ds:
            continue
        amt = abs(_safe_float(r["amount"]))
        typ = str(r["type"] or "").lower()
        kind = cashflow_bucket(dict(r))
        if kind == "income":
            inc_by_date[ds] += amt
        elif kind == "spending":
            spd_by_date[ds] += amt
        aid = int(r["account_id"]) if r["account_id"] is not None else -1
        if aid in acc_rows:
            is_liab = is_liability_type(acc_rows[aid]["type"])
            if is_liab:
                # Charges increase debt; payments/refunds decrease debt
                chg = amt if typ in ("expense", "charge", "fee", "interest") else (-amt if typ in ("payment", "refund", "income", "deposit") else 0.0)
            else:
                # Income/deposits increase asset; expenses/payments decrease asset
                chg = amt if typ in ("income", "deposit", "refund", "interest", "dividend") else (-amt if typ in ("expense", "payment", "withdrawal", "fee") else 0.0)
            delta_by_date_acc[ds][aid] += chg

    # Walk BACKWARD from today's live balances day-by-day using transactions, snapping to real balance_snapshots whenever present
    running_bal: dict[int, float] = {aid: _safe_float(a["balance"]) for aid, a in acc_rows.items()}
    daily_state: dict[str, dict[str, float]] = {}
    d_cur = today
    used_snap = False
    used_tx = bool(tx_rows)
    while d_cur >= start:
        ds = d_cur.isoformat()
        if ds in snaps_by_date:
            used_snap = True
            for aid, sbal in snaps_by_date[ds].items():
                running_bal[aid] = sbal
        assets = debt = cash = inv = 0.0
        for aid, a in acc_rows.items():
            val = running_bal[aid]
            if is_liability_type(a["type"]):
                debt += max(0.0, val)
            else:
                assets += val
                if _is_inv_type(a["type"]):
                    inv += val
                else:
                    cash += val
        daily_state[ds] = {
            "assets": assets,
            "debt": debt,
            "cash": cash,
            "investments": inv,
            "value": assets - debt,
        }
        # Step backward to previous day by reversing today's transactions
        for aid, chg in delta_by_date_acc.get(ds, {}).items():
            running_bal[aid] -= chg
        d_cur -= dt.timedelta(days=1)

    # Aggregate into clean evenly-spaced buckets ending exactly on today
    bucket_dates: list[dt.date] = []
    d_it = start
    while d_it < today:
        bucket_dates.append(d_it)
        d_it += dt.timedelta(days=step)
    bucket_dates.append(today)

    # Compute period cashflow per bucket
    all_dates_asc = sorted(daily_state.keys())
    series: list[dict[str, Any]] = []
    cum_cf = 0.0
    prev_cut = start - dt.timedelta(days=1)
    for bd in bucket_dates:
        ds = bd.isoformat()
        st = daily_state.get(ds)
        if not st and all_dates_asc:
            # Find nearest prior/next date
            near = next((x for x in reversed(all_dates_asc) if x <= ds), all_dates_asc[0])
            st = daily_state[near]
        b_inc = 0.0
        b_spd = 0.0
        cd = prev_cut + dt.timedelta(days=1)
        while cd <= bd:
            cds = cd.isoformat()
            b_inc += inc_by_date.get(cds, 0.0)
            b_spd += spd_by_date.get(cds, 0.0)
            cd += dt.timedelta(days=1)
        b_net = b_inc - b_spd
        cum_cf += b_net
        prev_cut = bd
        series.append(
            {
                "date": ds,
                "label": bd.strftime("%b %d") if total_days <= 370 else bd.strftime("%b '%y"),
                "value": round(st["value"], 2),
                "assets": round(st["assets"], 2),
                "debt": round(st["debt"], 2),
                "cash": round(st["cash"], 2),
                "investments": round(st["investments"], 2),
                "income": round(b_inc, 2),
                "spending": round(b_spd, 2),
                "net_cashflow": round(b_net, 2),
                "cum_cashflow": round(cum_cf, 2),
                "source": "hybrid" if (used_snap and used_tx) else ("tx" if used_tx else "snapshots"),
            }
        )

    # Guarantee final point matches live account totals accurately
    curr_assets = sum(_safe_float(a["balance"]) for a in acc_rows.values() if not is_liability_type(a["type"]))
    curr_inv = sum(_safe_float(a["balance"]) for a in acc_rows.values() if _is_inv_type(a["type"]))
    curr_cash = curr_assets - curr_inv
    curr_debt = sum(_safe_float(a["balance"]) for a in acc_rows.values() if is_liability_type(a["type"]))
    if series:
        series[-1]["assets"] = round(curr_assets, 2)
        series[-1]["cash"] = round(curr_cash, 2)
        series[-1]["investments"] = round(curr_inv, 2)
        series[-1]["debt"] = round(curr_debt, 2)
        series[-1]["value"] = round(curr_assets - curr_debt, 2)
    return series


def _contact_lens_alerts(settings: dict[str, str], today: dt.date | None = None) -> dict[str, Any]:
    """Compute contact lens replacement & supply alerts (exact mirror of static/contact_lens.js)."""
    t = today or dt.date.today()
    enabled = str(settings.get("feature_contact_lens_enabled") or "false").strip().lower() == "true"
    if not enabled:
        return {"enabled": False, "set": False, "last_day": "", "run_out_date": "", "stock_level": "untracked", "alerts": []}
    try:
        o = json.loads(settings.get("contact_lens_json") or "{}") or {}
    except Exception:
        o = {}
    if not isinstance(o, dict):
        o = {}
    try:
        c_raw = int(round(float(o.get("cycle") if o.get("cycle") not in (None, "") else 14)))
        cycle = c_raw if 1 <= c_raw <= 365 else 14
    except Exception:
        cycle = 14

    def _opt_int(v: Any) -> int | None:
        if v is None or v == "":
            return None
        try:
            return max(0, min(999, int(round(float(v)))))
        except Exception:
            return None

    track_eyes = bool(o.get("trackEyes"))
    pairs = _opt_int(o.get("pairs"))
    left = _opt_int(o.get("left"))
    right = _opt_int(o.get("right"))
    try:
        reorder_at = max(0, min(100, int(round(float(o.get("reorderAt") if o.get("reorderAt") not in (None, "") else 2)))))
    except Exception:
        reorder_at = 2

    start_s = str(o.get("start") or "").strip()[:10]
    start_d: dt.date | None = None
    if len(start_s) == 10:
        try:
            start_d = dt.date.fromisoformat(start_s)
        except ValueError:
            start_d = None

    day = 0
    days_left = cycle
    due_level = "ok"
    over = 0
    last_day_s = ""
    if start_d is not None:
        day = max(1, (t - start_d).days + 1)
        days_left = cycle - day
        soon_win = 0 if cycle <= 1 else (1 if cycle <= 7 else 2)
        due_level = "overdue" if days_left < 0 else ("due" if days_left == 0 else ("soon" if days_left <= soon_win else "ok"))
        over = max(0, -days_left)
        last_day_s = (start_d + dt.timedelta(days=cycle - 1)).isoformat()

    tracking = (left is not None or right is not None) if track_eyes else (pairs is not None)
    stock_level = "untracked"
    pairs_left: int | None = None
    run_out_s = ""
    stock_summary = ""
    if tracking:
        if track_eyes:
            lv = 0 if left is None else left
            rv = 0 if right is None else right
            pairs_left = min(lv, rv)
            out_eye = "both" if (lv == 0 and rv == 0) else ("left" if lv == 0 else ("right" if rv == 0 else ""))
        else:
            pairs_left = 0 if pairs is None else pairs
            out_eye = "both" if pairs_left == 0 else ""
        stock_level = "out" if pairs_left == 0 else ("low" if pairs_left <= reorder_at else "ok")
        base_days = max(0, days_left) if start_d is not None else 0
        run_out_s = (t + dt.timedelta(days=base_days + pairs_left * cycle)).isoformat()
        if stock_level == "out":
            stock_summary = "Out of left eye lenses" if out_eye == "left" else ("Out of right eye lenses" if out_eye == "right" else "Out of contact lenses")
        elif track_eyes:
            stock_summary = f"{pairs_left} pair{'s' if pairs_left != 1 else ''} left (L: {left or 0}, R: {right or 0})"
        else:
            stock_summary = f"{pairs_left} pair{'s' if pairs_left != 1 else ''} left"

    alerts: list[dict[str, Any]] = []
    if stock_level == "out":
        alerts.append({
            "id": "stock-out",
            "kind": "stock",
            "level": "out",
            "date": t.isoformat(),
            "title": f"👁 {stock_summary} — reorder now",
            "detail": f"0 usable pairs remaining ({cycle}-day schedule)",
            "priority": 4,
            "color": "#ef4444",
        })
    elif stock_level == "low":
        alerts.append({
            "id": "stock-low",
            "kind": "stock",
            "level": "low",
            "date": t.isoformat(),
            "title": f"👁 Low on contacts ({pairs_left} pair{'s' if pairs_left != 1 else ''} left)",
            "detail": f"Order soon • supply runs out ~{run_out_s}" if run_out_s else "Order soon before you run out",
            "priority": 3,
            "color": "#f59e0b",
        })
    if start_d is not None and due_level in ("overdue", "due", "soon"):
        alerts.append({
            "id": "replace-due",
            "kind": "due",
            "level": due_level,
            "date": t.isoformat() if due_level == "overdue" else last_day_s,
            "title": (
                f"👁 Replace contacts ({over}d overdue)"
                if due_level == "overdue"
                else ("👁 Replace contact lenses today" if due_level == "due" else f"👁 Replace contacts in {days_left}d")
            ),
            "detail": f"{cycle}-day pair • last day {last_day_s}",
            "priority": 4 if due_level == "overdue" else (3 if due_level == "due" else 2),
            "color": "#ef4444" if due_level in ("overdue", "due") else "#f59e0b",
        })
    return {
        "enabled": True,
        "set": start_d is not None,
        "cycle": cycle,
        "day": day,
        "days_left": days_left,
        "due_level": due_level,
        "last_day": last_day_s,
        "tracking": tracking,
        "pairs_left": pairs_left,
        "stock_level": stock_level,
        "stock_summary": stock_summary,
        "run_out_date": run_out_s,
        "alerts": alerts,
    }


def _spark_odo_reminder(settings: dict[str, str], today: dt.date | None = None, conn: sqlite3.Connection | None = None) -> dict[str, Any]:
    """Annual December 31st Spark odometer photo reminder (tax mileage proof).

    One rule for every surface (pop-up, My Day, Reminders feed, Spark card):
    - shown (``is_active_window``) Dec 24 - Jan 7, for the year that ends Dec 31;
    - pop-ups (``should_notify``) only Dec 30 - Jan 2;
    - silent for the rest of that year once marked recorded, dismissed, or a real
      (non-demo) odometer log dated Dec 30 - Jan 2 exists. Next December re-arms it.
    """
    t = today or dt.date.today()
    done_year = str(settings.get("spark_odo_reminder_done_year") or "").strip()
    dismissed_year = str(settings.get("spark_odo_reminder_dismissed_year") or "").strip()
    # Jan 1-7 still belongs to the year that just ended
    rem_year = t.year - 1 if (t.month == 1 and t.day <= 7) else t.year
    due_d = dt.date(rem_year, 12, 31)
    days_until = (due_d - t).days
    is_logged = False
    if conn is not None:
        try:
            row = conn.execute(
                "SELECT 1 FROM vehicle_odometer_logs WHERE COALESCE(is_demo, 0) = 0 AND date >= ? AND date <= ? LIMIT 1",
                (f"{rem_year}-12-30", f"{rem_year + 1}-01-02"),
            ).fetchone()
            is_logged = row is not None
        except sqlite3.Error:
            is_logged = False
    is_dismissed = dismissed_year == str(rem_year)
    is_done = done_year == str(rem_year) or is_logged
    is_active_window = -7 <= days_until <= 7
    should_notify = (-2 <= days_until <= 1) and not is_done and not is_dismissed
    is_urgent = (not is_done) and (not is_dismissed) and (days_until <= 11)
    return {
        "year": rem_year,
        "due_date": due_d.isoformat(),
        "days_until": days_until,
        "is_done": is_done,
        "is_logged": is_logged,
        "is_dismissed": is_dismissed,
        "is_active_window": is_active_window,
        "should_notify": should_notify,
        "is_urgent": is_urgent,
        "title": f"Spark: Record Dec 31 {rem_year} Odometer Photo",
    }


def compute_spark_analytics(conn: sqlite3.Connection, tax_year: int | None = None, settings: dict[str, str] | None = None) -> dict[str, Any]:
    if settings is None:
        settings = get_settings(conn)
    year = tax_year or int(settings.get("tax_year", dt.date.today().year))
    rows = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM spark_entries ORDER BY week_start DESC, id DESC"
        ).fetchall()
    ]

    total_base = total_tips = total_inc = total_gross = 0.0
    total_miles = total_hours = total_gas = total_other = total_mileage_ded = 0.0
    total_trips = 0
    ytd_entries = []
    enriched = []

    for r in rows:
        base = _safe_float(r["base_pay"])
        tips = _safe_float(r["tips"])
        inc = _safe_float(r["incentives"])
        gross = base + tips + inc
        miles = _safe_float(r["mileage"])
        hrs = _safe_float(r["hours_worked"])
        gas = _safe_float(r["gas_expense"])
        other = _safe_float(r["other_expenses"])
        expenses = gas + other
        rate = get_mileage_rate_for_date(r["week_end"] or r["week_start"], settings)
        mil_ded = miles * rate
        net_after_cash_exp = gross - expenses
        net_taxable_mileage = max(0.0, gross - mil_ded)
        eff_hr = (gross / hrs) if hrs > 0 else 0.0
        net_hr = (net_after_cash_exp / hrs) if hrs > 0 else 0.0
        per_mile = (gross / miles) if miles > 0 else 0.0
        tip_pct = (tips / gross * 100.0) if gross > 0 else 0.0
        tax_set_aside = net_taxable_mileage * (_safe_float(settings.get("tax_savings_pct_spark"), 22.0) / 100.0)

        r.update(
            {
                "gross_pay": round(gross, 2),
                "total_expenses": round(expenses, 2),
                "mileage_rate_used": rate,
                "mileage_deduction": round(mil_ded, 2),
                "net_after_expenses": round(net_after_cash_exp, 2),
                "net_taxable_mileage": round(net_taxable_mileage, 2),
                "effective_hourly": round(eff_hr, 2),
                "net_hourly": round(net_hr, 2),
                "pay_per_mile": round(per_mile, 2),
                "tip_pct": round(tip_pct, 1),
                "suggested_tax_set_aside": round(tax_set_aside, 2),
            }
        )
        enriched.append(r)

        entry_year = _parse_date(r["week_end"] or r["week_start"]).year
        if entry_year == year:
            ytd_entries.append(r)
            total_base += base
            total_tips += tips
            total_inc += inc
            total_gross += gross
            total_miles += miles
            total_hours += hrs
            total_gas += gas
            total_other += other
            total_mileage_ded += mil_ded
            total_trips += int(r.get("trips_count") or 0)

    actual_exp = total_gas + total_other
    better_method = "mileage" if total_mileage_ded >= actual_exp else "actual"
    best_deduction = max(total_mileage_ded, actual_exp)
    net_profit = max(0.0, total_gross - best_deduction)
    # Schedule C SE tax preview
    se_base = net_profit * 0.9235
    se_tax = se_base * 0.153

    # Weekly trend series (oldest -> newest)
    trend = []
    for r in reversed(enriched[:26]):
        ws = _parse_date(r["week_start"])
        trend.append(
            {
                "date": r["week_end"],
                "label": ws.strftime("%b %d"),
                "value": r["gross_pay"],
                "net": r["net_after_expenses"],
                "tips": round(_safe_float(r["tips"]), 2),
                "base": round(_safe_float(r["base_pay"]) + _safe_float(r["incentives"]), 2),
                "mileage": round(_safe_float(r["mileage"]), 1),
                "hourly": r["effective_hourly"],
                "pay_per_mile": r["pay_per_mile"],
            }
        )

    return {
        "tax_year": year,
        "odo_reminder": _spark_odo_reminder(settings, dt.date.today(), conn),
        "entries": enriched,
        "summary": {
            "weeks_logged": len(ytd_entries),
            "base_pay": round(total_base, 2),
            "tips": round(total_tips, 2),
            "incentives": round(total_inc, 2),
            "gross_pay": round(total_gross, 2),
            "avg_weekly_gross": round(total_gross / len(ytd_entries), 2) if ytd_entries else 0.0,
            "mileage": round(total_miles, 1),
            "hours_worked": round(total_hours, 1),
            "trips_count": total_trips,
            "gas_expense": round(total_gas, 2),
            "other_expenses": round(total_other, 2),
            "actual_expenses": round(actual_exp, 2),
            "mileage_deduction": round(total_mileage_ded, 2),
            "better_deduction_method": better_method,
            "best_deduction": round(best_deduction, 2),
            "net_after_cash_expenses": round(total_gross - actual_exp, 2),
            "net_taxable_profit": round(net_profit, 2),
            "estimated_se_tax": round(se_tax, 2),
            "avg_hourly": round(total_gross / total_hours, 2) if total_hours > 0 else 0.0,
            "avg_net_hourly": round((total_gross - actual_exp) / total_hours, 2) if total_hours > 0 else 0.0,
            "avg_per_mile": round(total_gross / total_miles, 2) if total_miles > 0 else 0.0,
            "tip_pct": round(total_tips / total_gross * 100.0, 1) if total_gross > 0 else 0.0,
            "current_mileage_rate": get_mileage_rate_for_date(dt.date.today().isoformat(), settings),
        },
        "trend": trend,
        "deposit_auto": {
            "enabled": str(settings.get("spark_auto_recognize_deposits", "true")).lower() not in ("false", "0", "off", "no"),
            "mode": str(settings.get("spark_deposit_mode") or "auto").lower(),
            "account_id": str(settings.get("spark_deposit_account_id") or ""),
            "keywords": str(settings.get("spark_deposit_keywords") or "spark,onepay,one pay,walmart spark,branch,ddi,doordash,instacart,uber,lyft,grubhub,amazon flex,shipt"),
            "accounts": [dict(r) for r in conn.execute("SELECT id, name, institution, type FROM accounts WHERE is_active = 1 AND type NOT IN ('credit_card','car_loan','student_loan','loan','pay_in_4','mortgage') ORDER BY name ASC").fetchall()],
        },
    }


def compute_paystub_analytics(
    conn: sqlite3.Connection,
    tax_year: int | None = None,
    settings: dict[str, str] | None = None,
    job_id: int | None = None,
) -> dict[str, Any]:
    if settings is None:
        settings = get_settings(conn)
    year = tax_year or int(settings.get("tax_year", dt.date.today().year))
    jobs_rows = [dict(r) for r in conn.execute("SELECT * FROM jobs ORDER BY is_active DESC, id ASC").fetchall()]
    job_map = {j["id"]: j for j in jobs_rows}

    all_rows = [dict(r) for r in conn.execute("SELECT * FROM paystubs ORDER BY pay_date DESC, id DESC").fetchall()]
    rows = [r for r in all_rows if r.get("job_id") == job_id] if job_id else list(all_rows)

    # Per-job YTD stats
    per_job: dict[int, dict[str, float]] = {}
    for j in jobs_rows:
        per_job[j["id"]] = {"count": 0, "gross": 0.0, "net": 0.0, "hours": 0.0, "taxes": 0.0}

    for r in all_rows:
        if _parse_date(r["pay_date"]).year == year and r.get("job_id") in per_job:
            pj = per_job[r["job_id"]]
            pj["count"] += 1
            pj["gross"] += _safe_float(r["gross_pay"])
            pj["net"] += _safe_float(r["net_pay"])
            pj["hours"] += _safe_float(r["regular_hours"]) + _safe_float(r["overtime_hours"])
            pj["taxes"] += (
                _safe_float(r["federal_tax"])
                + _safe_float(r["state_tax"])
                + _safe_float(r["social_security"])
                + _safe_float(r["medicare"])
            )

    freq_periods = {"weekly": 52, "biweekly": 26, "semimonthly": 24, "monthly": 12}
    for j in jobs_rows:
        pj = per_job[j["id"]]
        cnt = int(pj["count"])
        ppy = freq_periods.get(j.get("pay_frequency") or "biweekly", 26)
        avg_g = pj["gross"] / cnt if cnt else 0.0
        avg_n = pj["net"] / cnt if cnt else 0.0
        if j.get("pay_type") == "salary":
            est_ann = _safe_float(j.get("salary_annual")) or avg_g * ppy
        else:
            est_ann = avg_g * ppy if cnt else (_safe_float(j.get("hourly_rate")) * _safe_float(j.get("default_hours")) * ppy)
        j["paystubs_count"] = cnt
        j["ytd_gross"] = round(pj["gross"], 2)
        j["ytd_net"] = round(pj["net"], 2)
        j["ytd_hours"] = round(pj["hours"], 1)
        j["ytd_taxes"] = round(pj["taxes"], 2)
        j["avg_check_gross"] = round(avg_g, 2)
        j["avg_check_net"] = round(avg_n, 2)
        j["projected_annual_gross"] = round(est_ann, 2)

    ytd_gross = ytd_net = ytd_fed = ytd_state = ytd_ss = ytd_med = ytd_other = 0.0
    ytd_reg_hrs = ytd_ot_hrs = ytd_bonus = 0.0
    ytd_count = 0

    for r in rows:
        gross = _safe_float(r["gross_pay"])
        net = _safe_float(r["net_pay"])
        fed = _safe_float(r["federal_tax"])
        st = _safe_float(r["state_tax"])
        ss = _safe_float(r["social_security"])
        med = _safe_float(r["medicare"])
        oth = _safe_float(r["other_deductions"])
        reg_h = _safe_float(r["regular_hours"])
        ot_h = _safe_float(r["overtime_hours"])
        tot_h = reg_h + ot_h
        taxes = fed + st + ss + med
        r["job_name"] = job_map.get(r.get("job_id"), {}).get("name") or r.get("employer") or ""
        r["job_color"] = job_map.get(r.get("job_id"), {}).get("color") or "#3b82f6"
        r["total_hours"] = round(tot_h, 2)
        r["total_taxes"] = round(taxes, 2)
        r["effective_tax_pct"] = round(taxes / gross * 100.0, 1) if gross > 0 else 0.0
        r["take_home_pct"] = round(net / gross * 100.0, 1) if gross > 0 else 0.0
        r["effective_hourly_net"] = round(net / tot_h, 2) if tot_h > 0 else 0.0
        r["effective_hourly_gross"] = round(gross / tot_h, 2) if tot_h > 0 else 0.0

        if _parse_date(r["pay_date"]).year == year:
            ytd_count += 1
            ytd_gross += gross
            ytd_net += net
            ytd_fed += fed
            ytd_state += st
            ytd_ss += ss
            ytd_med += med
            ytd_other += oth
            ytd_reg_hrs += reg_h
            ytd_ot_hrs += ot_h
            ytd_bonus += _safe_float(r["bonus_pay"])

    selected_job = job_map.get(job_id) if job_id else None
    freq = (selected_job.get("pay_frequency") if selected_job else settings.get("employer_pay_freq", "biweekly")) or "biweekly"
    avg_gross = ytd_gross / ytd_count if ytd_count else 0.0
    avg_net = ytd_net / ytd_count if ytd_count else 0.0
    periods_per_year = freq_periods.get(freq, 26)
    ytd_hrs = ytd_reg_hrs + ytd_ot_hrs
    ytd_taxes = ytd_fed + ytd_state + ytd_ss + ytd_med

    # Total projected annual across all active jobs when unfiltered
    if job_id is None and jobs_rows:
        proj_gross = sum(j["projected_annual_gross"] for j in jobs_rows if j.get("is_active"))
        ratio = (ytd_net / ytd_gross) if ytd_gross > 0 else 0.78
        proj_net = round(proj_gross * ratio, 2)
    else:
        proj_gross = avg_gross * periods_per_year
        proj_net = avg_net * periods_per_year

    trend = []
    for r in reversed(rows[:26]):
        pd = _parse_date(r["pay_date"])
        trend.append(
            {
                "date": r["pay_date"],
                "label": pd.strftime("%b %d"),
                "value": round(_safe_float(r["net_pay"]), 2),
                "gross": round(_safe_float(r["gross_pay"]), 2),
                "taxes": r["total_taxes"],
                "hours": r["total_hours"],
                "employer": r["job_name"],
            }
        )

    return {
        "tax_year": year,
        "selected_job_id": job_id,
        "employer_name": selected_job["name"] if selected_job else (jobs_rows[0]["name"] if len(jobs_rows) == 1 else "All Jobs"),
        "pay_frequency": freq,
        "jobs": jobs_rows,
        "paystubs": rows,
        "summary": {
            "jobs_count": len(jobs_rows),
            "paystubs_count": ytd_count,
            "ytd_gross": round(ytd_gross, 2),
            "ytd_net": round(ytd_net, 2),
            "ytd_federal_tax": round(ytd_fed, 2),
            "ytd_state_tax": round(ytd_state, 2),
            "ytd_social_security": round(ytd_ss, 2),
            "ytd_medicare": round(ytd_med, 2),
            "ytd_total_taxes": round(ytd_taxes, 2),
            "ytd_other_deductions": round(ytd_other, 2),
            "ytd_hours": round(ytd_hrs, 1),
            "ytd_overtime_hours": round(ytd_ot_hrs, 1),
            "ytd_bonus": round(ytd_bonus, 2),
            "avg_biweekly_gross": round(avg_gross, 2),
            "avg_biweekly_net": round(avg_net, 2),
            "projected_annual_gross": round(proj_gross, 2),
            "projected_annual_net": round(proj_net, 2),
            "effective_tax_rate": round(ytd_taxes / ytd_gross * 100.0, 1) if ytd_gross > 0 else 0.0,
            "avg_hourly_gross": round(ytd_gross / ytd_hrs, 2) if ytd_hrs > 0 else 0.0,
            "avg_hourly_net": round(ytd_net / ytd_hrs, 2) if ytd_hrs > 0 else 0.0,
        },
        "trend": trend,
    }


def _calc_federal_brackets(taxable_income: float, filing_status: str) -> tuple[float, list[dict[str, Any]], float]:
    brackets = FEDERAL_BRACKETS_2026.get(filing_status, FEDERAL_BRACKETS_2026["single"])
    remaining = max(0.0, taxable_income)
    prev_limit = 0.0
    total_tax = 0.0
    marginal_rate = 0.10 if taxable_income > 0 else 0.0
    breakdown = []

    for upper, rate in brackets:
        if upper == float("inf"):
            span = max(0.0, remaining)
            bracket_label = f"${prev_limit:,.0f}+"
        else:
            width = upper - prev_limit
            span = min(max(0.0, remaining), width)
            bracket_label = f"${prev_limit:,.0f}–${upper:,.0f}"
        tax_in_bracket = span * rate
        if span > 0:
            total_tax += tax_in_bracket
            marginal_rate = rate
        breakdown.append(
            {
                "rate_pct": int(round(rate * 100)),
                "range": bracket_label,
                "taxable_in_bracket": round(span, 2),
                "tax": round(tax_in_bracket, 2),
                "filled": span > 0,
            }
        )
        remaining -= span
        prev_limit = upper
        if upper != float("inf") and taxable_income <= upper:
            # keep listing remaining brackets as unfilled for chart clarity
            remaining = 0.0

    return round(total_tax, 2), breakdown, round(marginal_rate * 100.0, 1)


def compute_tax_center(conn: sqlite3.Connection, tax_year: int | None = None) -> dict[str, Any]:
    """One-stop Tax Filing Center aggregating W-2 work, Walmart Spark/1099-NEC,
    School/1098-T, Investments/IRA, tax-deductible transactions, key dates, and
    a persistent filing checklist + return tracker."""
    settings = get_settings(conn)
    today = dt.date.today()
    default_yr = today.year - 1 if (today.month <= 4 and today.day <= 15) else today.year
    year = int(tax_year or settings.get("tax_year") or default_yr)
    year_s = str(year)

    tax_sum = compute_tax_summary(conn, year, settings)
    spark = compute_spark_analytics(conn, year, settings)
    paystubs = compute_paystub_analytics(conn, year)
    school = compute_school(conn)

    # School semesters overlapping the selected tax year (1098-T helper)
    yr_sems = []
    tot_tuition_fees = 0.0
    tot_books_supplies = 0.0
    tot_aid = 0.0
    for sem in school.get("semesters") or []:
        s_yr = _parse_date(sem.get("start_date") or "").year if sem.get("start_date") else None
        e_yr = _parse_date(sem.get("end_date") or "").year if sem.get("end_date") else None
        label_has_yr = year_s in str(sem.get("name") or "")
        if s_yr == year or e_yr == year or label_has_yr:
            items = sem.get("items") or []
            tuition_fees = sum(_safe_float(it.get("amount")) for it in items if str(it.get("category") or "").lower() in ("tuition", "fees"))
            books_sup = sum(_safe_float(it.get("amount")) for it in items if str(it.get("category") or "").lower() in ("books", "supplies", "software"))
            grants = sum(_safe_float(a.get("amount")) for a in (sem.get("aid") or []) if str(a.get("aid_type") or "").lower() in ("grant", "scholarship"))
            tot_tuition_fees += tuition_fees
            tot_books_supplies += books_sup
            tot_aid += grants
            yr_sems.append({
                "id": sem.get("id"),
                "name": sem.get("name"),
                "tuition_fees": round(tuition_fees, 2),
                "books_supplies": round(books_sup, 2),
                "grants_scholarships": round(grants, 2),
                "qualified_out_of_pocket": round(max(0.0, tuition_fees + books_sup - grants), 2),
            })

    # Tax-deductible transactions for this year
    ded_txs = [
        dict(r)
        for r in conn.execute(
            """SELECT id, date, merchant, description, category, tax_category, amount
               FROM transactions
               WHERE is_tax_deductible = 1 AND date >= ? AND date <= ?
               ORDER BY date DESC""",
            (f"{year}-01-01", f"{year}-12-31"),
        ).fetchall()
    ]
    ded_by_cat: dict[str, dict[str, Any]] = {}
    for t in ded_txs:
        k = (t.get("tax_category") or t.get("category") or "General Deduction").strip()
        if k not in ded_by_cat:
            ded_by_cat[k] = {"category": k, "count": 0, "total": 0.0}
        ded_by_cat[k]["count"] += 1
        ded_by_cat[k]["total"] = round(ded_by_cat[k]["total"] + _safe_float(t.get("amount")), 2)

    # Investments & IRA contributions for this year
    ira_rows = [
        dict(r)
        for r in conn.execute(
            "SELECT contribution_type, COALESCE(SUM(amount), 0) AS total FROM ira_contributions WHERE tax_year = ? GROUP BY contribution_type",
            (year,),
        ).fetchall()
    ]
    ira_map = {str(r["contribution_type"]).lower(): round(_safe_float(r["total"]), 2) for r in ira_rows}
    holdings_cnt = int(conn.execute("SELECT COUNT(*) FROM holdings").fetchone()[0])

    # Jobs & W-2 summary
    w2_jobs = []
    for j in paystubs.get("jobs") or []:
        if _safe_float(j.get("ytd_gross")) > 0 or int(j.get("paystub_count") or 0) > 0:
            w2_jobs.append({
                "id": j.get("id"),
                "name": j.get("name"),
                "paystub_count": int(j.get("paystub_count") or 0),
                "ytd_gross": round(_safe_float(j.get("ytd_gross")), 2),
                "ytd_taxes": round(_safe_float(j.get("ytd_taxes")), 2),
            })

    # Dynamic checklist tailored to what this user actually has in LifeLedger
    checked_raw = settings.get(f"tax_center_checked_{year}") or "[]"
    try:
        checked_set = set(json.loads(checked_raw))
    except Exception:
        checked_set = set()

    checklist: list[dict[str, Any]] = []
    for j in w2_jobs:
        checklist.append({"id": f"w2-{j['id']}", "group": "W-2 Work", "label": f"Download W-2 from {j['name']}", "sub": f"{j['paystub_count']} paystubs • ${j['ytd_gross']:,.2f} gross logged", "nav": "paystubs"})
    if not w2_jobs:
        checklist.append({"id": "w2-none", "group": "W-2 Work", "label": "Collect all employer W-2 forms (due Jan 31)", "sub": "No W-2 paystubs logged yet for this year", "nav": "paystubs"})

    if spark["summary"]["weeks_logged"] > 0 or spark["summary"]["gross_pay"] > 0:
        checklist.append({"id": "spark-1099", "group": "Walmart Spark / 1099", "label": "Download 1099-NEC / annual earnings summary from Spark / ONE", "sub": f"${spark['summary']['gross_pay']:,.2f} gross • {spark['summary']['mileage']:,.1f} mi logged", "nav": "spark"})
        checklist.append({"id": "spark-odo", "group": "Walmart Spark / 1099", "label": f"Save Dec 31, {year} odometer photo to Safe & Vault", "sub": "IRS mileage proof for Schedule C", "nav": "safe_vault", "auto_done": str(settings.get("spark_odo_reminder_done_year") or "") == year_s})
        checklist.append({"id": "spark-method", "group": "Walmart Spark / 1099", "label": f"Confirm deduction method ({spark['summary']['better_deduction_method'].title()} looks best)", "sub": f"Mileage ${spark['summary']['mileage_deduction']:,.2f} vs Actual ${spark['summary']['actual_expenses']:,.2f}", "nav": "taxes"})

    if yr_sems:
        checklist.append({"id": "school-1098t", "group": "School & Education", "label": "Download Form 1098-T from university portal", "sub": f"Est. out-of-pocket qualified: ${max(0.0, tot_tuition_fees + tot_books_supplies - tot_aid):,.2f}", "nav": "school"})
        checklist.append({"id": "school-1098e", "group": "School & Education", "label": "Check for Form 1098-E (student loan interest paid)", "sub": "Check Nelnet / loan servicer portal", "nav": "accounts"})
    if holdings_cnt > 0:
        checklist.append({"id": "inv-1099b", "group": "Investments & Retirement", "label": "Download 1099-B & 1099-DIV from brokerage(s)", "sub": f"{holdings_cnt} active holding(s) tracked", "nav": "investments"})
    if sum(ira_map.values()) > 0:
        checklist.append({"id": "inv-5498", "group": "Investments & Retirement", "label": "Save IRA contribution totals (Form 5498 arrives May)", "sub": f"Roth ${ira_map.get('roth', 0):,.2f} • Trad ${ira_map.get('traditional', 0):,.2f}", "nav": "investments"})
    if ded_txs:
        checklist.append({"id": "tx-ded", "group": "Deductions & Records", "label": f"Review {len(ded_txs)} tax-deductible transaction(s)", "sub": f"Total: ${sum(_safe_float(t['amount']) for t in ded_txs):,.2f}", "nav": "transactions"})

    checklist.extend([
        {"id": "bank-1099int", "group": "Final Filing", "label": "Check savings/HYSA for Form 1099-INT (interest >= $10)", "sub": "SoFi / credit union / bank statements", "nav": "accounts"},
        {"id": "file-return", "group": "Final Filing", "label": f"File {year} Federal & State tax return (by Apr 15, {year + 1})", "sub": "IRS Free File, FreeTaxUSA, or CPA", "nav": "taxes"},
        {"id": "vault-pdf", "group": "Final Filing", "label": f"Archive signed {year} tax return PDF in Safe & Vault", "sub": "Keep encrypted copy for 7 years", "nav": "safe_vault"},
    ])

    for it in checklist:
        it["done"] = bool(it.get("auto_done")) or (it["id"] in checked_set)
    done_cnt = sum(1 for it in checklist if it["done"])
    readiness_pct = round(done_cnt / len(checklist) * 100.0) if checklist else 0

    # Return tracker metadata stored in settings
    meta_raw = settings.get(f"tax_center_meta_{year}") or "{}"
    try:
        return_meta = json.loads(meta_raw)
    except Exception:
        return_meta = {}

    deadline = dt.date(year + 1, 4, 15)
    days_to_deadline = (deadline - today).days

    # Tax Season flash banner logic: Jan 1 – Apr 15 (or forced in settings)
    is_in_season = (today.month in (1, 2, 3)) or (today.month == 4 and today.day <= 15)
    flash_enabled = settings.get("tax_season_flash_enabled", "true") != "false"
    flash_forced = settings.get("tax_season_force_show", "false") == "true"

    return {
        "tax_year": year,
        "filing_deadline": deadline.isoformat(),
        "days_to_deadline": days_to_deadline,
        "is_tax_season": is_in_season,
        "flash_active": flash_enabled and (is_in_season or flash_forced),
        "readiness_pct": readiness_pct,
        "done_count": done_cnt,
        "total_count": len(checklist),
        "checklist": checklist,
        "w2_jobs": w2_jobs,
        "w2_summary": paystubs.get("summary") or {},
        "spark_summary": spark.get("summary") or {},
        "spark_odo_reminder": spark.get("odo_reminder") or {},
        "school": {
            "semesters": yr_sems,
            "tuition_fees": round(tot_tuition_fees, 2),
            "books_supplies": round(tot_books_supplies, 2),
            "grants_scholarships": round(tot_aid, 2),
            "qualified_out_of_pocket": round(max(0.0, tot_tuition_fees + tot_books_supplies - tot_aid), 2),
        },
        "investments": {
            "holdings_count": holdings_cnt,
            "roth_ira": ira_map.get("roth", 0.0),
            "traditional_ira": ira_map.get("traditional", 0.0),
            "ira_total": round(sum(ira_map.values()), 2),
        },
        "deductible_transactions": {
            "count": len(ded_txs),
            "total": round(sum(_safe_float(t.get("amount")) for t in ded_txs), 2),
            "by_category": sorted(ded_by_cat.values(), key=lambda x: x["total"], reverse=True),
            "items": ded_txs[:50],
        },
        "tax_estimate": tax_sum.get("totals") or {},
        "key_dates": [
            {"date": f"{year + 1}-01-15", "label": f"Q4 {year} Estimated Tax Payment Due"},
            {"date": f"{year + 1}-01-31", "label": "Employers/Spark Deadline to Send W-2 & 1099-NEC"},
            {"date": f"{year + 1}-02-15", "label": "Brokerage 1099-B / 1099-DIV Usually Available"},
            {"date": f"{year + 1}-04-15", "label": f"Federal & State Filing Deadline (+ Q1 {year + 1} Est.)"},
            {"date": f"{year + 1}-06-15", "label": f"Q2 {year + 1} Estimated Tax Payment Due"},
            {"date": f"{year + 1}-09-15", "label": f"Q3 {year + 1} Estimated Tax Payment Due"},
            {"date": f"{year + 1}-10-15", "label": "Extension Filing Deadline"},
        ],
        "return_meta": {
            "status": return_meta.get("status") or "Not Started",
            "fed_result": return_meta.get("fed_result") or "",
            "state_result": return_meta.get("state_result") or "",
            "filed_date": return_meta.get("filed_date") or "",
            "provider": return_meta.get("provider") or "",
            "notes": return_meta.get("notes") or "",
        },
    }


def compute_tax_summary(conn: sqlite3.Connection, tax_year: int | None = None, settings: dict[str, str] | None = None) -> dict[str, Any]:
    if settings is None:
        settings = get_settings(conn)
    year = tax_year or int(settings.get("tax_year", dt.date.today().year))
    filing_status = settings.get("filing_status", "single")
    if filing_status not in FEDERAL_BRACKETS_2026:
        filing_status = "single"
    state_rate = max(0.0, _safe_float(settings.get("state_tax_rate"), 4.5)) / 100.0

    spark = compute_spark_analytics(conn, year, settings)["summary"]
    w2 = compute_paystub_analytics(conn, year, settings)["summary"]

    # Extra taxable transactions in that year marked deductible or other income
    year_start = f"{year}-01-01"
    year_end = f"{year}-12-31"
    deductible_tx_rows = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) AS total, category FROM transactions "
        "WHERE is_tax_deductible = 1 AND COALESCE(is_transfer, 0) = 0 AND type IN ('expense', 'payment') AND date BETWEEN ? AND ? "
        "GROUP BY category ORDER BY total DESC",
        (year_start, year_end),
    ).fetchall()
    extra_deductible_by_cat = [{"category": r["category"], "amount": round(_safe_float(r["total"]), 2)} for r in deductible_tx_rows]
    # Note: Spark gas/other are already tracked on Spark entries; show separately so user can avoid double-counting
    tx_deductible_total = sum(x["amount"] for x in extra_deductible_by_cat)

    other_income_row = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM transactions "
        "WHERE COALESCE(is_transfer, 0) = 0 AND type IN ('income', 'deposit') AND source NOT IN ('spark', 'paystub') AND date BETWEEN ? AND ?",
        (year_start, year_end),
    ).fetchone()
    other_income = _safe_float(other_income_row[0] if other_income_row else 0.0)

    # Traditional IRA deduction check
    trad_ira_row = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM ira_contributions "
        "WHERE tax_year = ? AND contribution_type = 'traditional'",
        (year,),
    ).fetchone()
    trad_ira_ded = _safe_float(trad_ira_row[0] if trad_ira_row else 0.0)

    w2_gross = w2["ytd_gross"]
    spark_gross = spark["gross_pay"]
    spark_mileage_ded = spark["mileage_deduction"]
    spark_actual_exp = spark["actual_expenses"]
    spark_best_ded = max(spark_mileage_ded, spark_actual_exp)
    spark_net_profit = max(0.0, spark_gross - spark_best_ded)

    # Self-Employment tax (Schedule SE)
    se_taxable_earnings = spark_net_profit * 0.9235
    se_social_security = se_taxable_earnings * 0.124
    se_medicare = se_taxable_earnings * 0.029
    se_tax_total = se_social_security + se_medicare
    half_se_deduction = se_tax_total * 0.5

    # AGI & Standard Deduction & QBI
    total_gross_income = w2_gross + spark_gross + other_income
    agi = max(0.0, w2_gross + spark_net_profit + other_income - half_se_deduction - trad_ira_ded)
    std_deduction = STANDARD_DEDUCTION_2026.get(filing_status, 16100.0)
    pre_qbi_taxable = max(0.0, agi - std_deduction)
    # QBI (20% of qualified business income, capped at 20% of pre-QBI taxable income)
    qbi_deduction = min(max(0.0, spark_net_profit - half_se_deduction) * 0.20, pre_qbi_taxable * 0.20)
    federal_taxable = max(0.0, pre_qbi_taxable - qbi_deduction)

    fed_income_tax, bracket_breakdown, marginal_rate = _calc_federal_brackets(federal_taxable, filing_status)
    state_income_tax = round(max(0.0, agi - (std_deduction * 0.0 if state_rate == 0 else 0.0)) * state_rate, 2)
    # Note: keep state estimate transparent — apply rate to AGI minus state-like simple taxable base or AGI
    # Using federal_taxable gives a reasonable ballpark for states conforming to federal taxable income
    state_tax_on_taxable = round(pre_qbi_taxable * state_rate, 2)

    total_federal_liability = round(fed_income_tax + se_tax_total, 2)
    total_tax_liability = round(total_federal_liability + state_tax_on_taxable, 2)

    # Withholding already paid from W-2 paystubs
    fed_withheld = w2["ytd_federal_tax"]
    state_withheld = w2["ytd_state_tax"]
    fica_withheld = w2["ytd_social_security"] + w2["ytd_medicare"]

    fed_balance = round(total_federal_liability - fed_withheld, 2)  # >0 owes, <0 refund
    state_balance = round(state_tax_on_taxable - state_withheld, 2)
    net_balance = round(fed_balance + state_balance, 2)

    effective_total_rate = round(total_tax_liability / (w2_gross + spark_net_profit + other_income) * 100.0, 1) if (w2_gross + spark_net_profit + other_income) > 0 else 0.0

    # Recommended Spark set-aside % (SE + marginal federal + state)
    rec_spark_set_aside_pct = round(min(45.0, max(15.0, 14.13 + (marginal_rate * 0.85) + (state_rate * 100.0))), 1)
    recommended_set_aside_dollars = round(spark_net_profit * (rec_spark_set_aside_pct / 100.0), 2)

    # Quarterly Estimated Tax Payments (for 1099 / underwithholding)
    quarterly_amt = round(max(0.0, fed_balance) / 4.0, 2)
    quarterly_schedule = [
        {"quarter": "Q1", "period": f"Jan 1 – Mar 31, {year}", "due_date": f"Apr 15, {year}", "amount": quarterly_amt},
        {"quarter": "Q2", "period": f"Apr 1 – May 31, {year}", "due_date": f"Jun 15, {year}", "amount": quarterly_amt},
        {"quarter": "Q3", "period": f"Jun 1 – Aug 31, {year}", "due_date": f"Sep 15, {year}", "amount": quarterly_amt},
        {"quarter": "Q4", "period": f"Sep 1 – Dec 31, {year}", "due_date": f"Jan 15, {year + 1}", "amount": quarterly_amt},
    ]

    return {
        "tax_year": year,
        "filing_status": filing_status,
        "state_name": settings.get("state_name", "General / Custom"),
        "state_tax_rate_pct": round(state_rate * 100.0, 2),
        "income": {
            "w2_gross": round(w2_gross, 2),
            "spark_gross": round(spark_gross, 2),
            "other_income": round(other_income, 2),
            "total_gross": round(total_gross_income, 2),
        },
        "spark_deductions": {
            "mileage": spark["mileage"],
            "mileage_deduction": round(spark_mileage_ded, 2),
            "actual_expenses": round(spark_actual_exp, 2),
            "gas_expense": spark["gas_expense"],
            "other_expenses": spark["other_expenses"],
            "better_method": spark["better_deduction_method"],
            "applied_deduction": round(spark_best_ded, 2),
            "savings_vs_other": round(abs(spark_mileage_ded - spark_actual_exp), 2),
            "net_schedule_c_profit": round(spark_net_profit, 2),
            "tagged_tx_deductible": round(tx_deductible_total, 2),
            "tagged_by_category": extra_deductible_by_cat,
        },
        "self_employment": {
            "se_taxable_earnings": round(se_taxable_earnings, 2),
            "social_security_tax": round(se_social_security, 2),
            "medicare_tax": round(se_medicare, 2),
            "total_se_tax": round(se_tax_total, 2),
            "half_se_deduction": round(half_se_deduction, 2),
        },
        "federal": {
            "agi": round(agi, 2),
            "standard_deduction": round(std_deduction, 2),
            "traditional_ira_deduction": round(trad_ira_ded, 2),
            "qbi_deduction": round(qbi_deduction, 2),
            "taxable_income": round(federal_taxable, 2),
            "income_tax": fed_income_tax,
            "marginal_rate_pct": marginal_rate,
            "brackets": bracket_breakdown,
        },
        "state": {
            "estimated_tax": state_tax_on_taxable,
            "withheld": round(state_withheld, 2),
            "balance": state_balance,
            "note": "Estimated using your configured flat/effective state rate on taxable income.",
        },
        "totals": {
            "total_federal_liability": total_federal_liability,
            "total_tax_liability": total_tax_liability,
            "w2_federal_withheld": round(fed_withheld, 2),
            "w2_state_withheld": round(state_withheld, 2),
            "w2_fica_withheld": round(fica_withheld, 2),
            "federal_balance_owed": fed_balance,  # positive = owe, negative = refund
            "state_balance_owed": state_balance,
            "net_balance_owed": net_balance,
            "effective_tax_rate_pct": effective_total_rate,
            "recommended_spark_set_aside_pct": rec_spark_set_aside_pct,
            "recommended_spark_set_aside_dollars": recommended_set_aside_dollars,
        },
        "quarterly_schedule": quarterly_schedule,
        "disclaimer": "Estimates are for personal planning only and do not constitute tax advice. Rules vary by state and individual situation (credits like EITC, education credits, student loan interest deduction, etc. can reduce taxes further).",
    }


def compute_investments(conn: sqlite3.Connection, tax_year: int | None = None, settings: dict[str, str] | None = None) -> dict[str, Any]:
    if settings is None:
        settings = get_settings(conn)
    year = tax_year or int(settings.get("tax_year", dt.date.today().year))
    inv_accounts = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM accounts WHERE is_active = 1 AND type IN ('roth_ira','traditional_ira','brokerage','401k','crypto') ORDER BY type, name"
        ).fetchall()
    ]
    acc_map = {a["id"]: a for a in inv_accounts}
    holdings = [dict(r) for r in conn.execute("SELECT * FROM holdings ORDER BY account_id, symbol").fetchall()]

    total_value = total_cost = total_div = 0.0
    total_day_change = 0.0
    by_asset: dict[str, float] = defaultdict(float)
    by_account: dict[int, float] = defaultdict(float)

    # Load saved daily price history
    hist_rows = conn.execute(
        "SELECT UPPER(symbol) AS symbol, date, price, prev_close, source FROM holding_price_history ORDER BY date ASC"
    ).fetchall()
    hist_by_sym: dict[str, list[dict[str, Any]]] = defaultdict(list)
    all_dates: set[str] = set()
    for hr in hist_rows:
        hist_by_sym[hr["symbol"]].append(dict(hr))
        all_dates.add(hr["date"])

    latest_price_date = ""
    for h in holdings:
        sym = (h["symbol"] or "").upper().strip()
        shares = _safe_float(h["shares"])
        avg_cost = _safe_float(h["avg_cost"])
        curr = _safe_float(h["current_price"])
        cost = shares * avg_cost
        val = shares * curr
        gain = val - cost
        gain_pct = (gain / cost * 100.0) if cost > 0 else 0.0

        s_hist = hist_by_sym.get(sym, [])
        day_chg = 0.0
        day_chg_pct = 0.0
        p_date = ""
        p_src = "manual"
        if s_hist:
            last_h = s_hist[-1]
            p_date = last_h["date"]
            p_src = last_h["source"]
            if p_date > latest_price_date:
                latest_price_date = p_date
            prev_p = _safe_float(last_h.get("prev_close"))
            if prev_p <= 0 and len(s_hist) >= 2:
                prev_p = _safe_float(s_hist[-2]["price"])
            if prev_p > 0:
                day_chg = (curr - prev_p) * shares
                day_chg_pct = (curr - prev_p) / prev_p * 100.0

        h["account_name"] = acc_map.get(h["account_id"], {}).get("name", "Unknown")
        h["cost_basis"] = round(cost, 2)
        h["market_value"] = round(val, 2)
        h["unrealized_gain"] = round(gain, 2)
        h["unrealized_gain_pct"] = round(gain_pct, 2)
        h["day_change"] = round(day_chg, 2)
        h["day_change_pct"] = round(day_chg_pct, 2)
        h["last_price_date"] = p_date
        h["price_source"] = p_src
        total_value += val
        total_cost += cost
        total_div += _safe_float(h["annual_dividend"])
        total_day_change += day_chg
        by_asset[h["asset_type"]] += val
        by_account[h["account_id"]] += val

    # Build portfolio value history series from saved daily snapshots
    history_series: list[dict[str, Any]] = []
    if all_dates and holdings:
        sorted_dates = sorted(all_dates)[-90:]
        latest_known: dict[str, float] = {}
        # Index by date -> sym -> price
        p_lookup: dict[str, dict[str, float]] = defaultdict(dict)
        for sym, rows_s in hist_by_sym.items():
            for row_s in rows_s:
                p_lookup[row_s["date"]][sym] = _safe_float(row_s["price"])
        for d_str in sorted_dates:
            for sym, p in p_lookup[d_str].items():
                latest_known[sym] = p
            day_total = sum(
                _safe_float(h["shares"]) * latest_known.get((h["symbol"] or "").upper().strip(), _safe_float(h["current_price"]))
                for h in holdings
            )
            d_obj = _parse_date(d_str)
            history_series.append(
                {
                    "date": d_str,
                    "label": d_obj.strftime("%b %d"),
                    "value": round(day_total, 2),
                }
            )

    prev_total = total_value - total_day_change
    day_change_pct = (total_day_change / prev_total * 100.0) if prev_total > 0 else 0.0

    # Fall back to account balance for accounts without itemized holdings
    account_total_balance = sum(_safe_float(a["balance"]) for a in inv_accounts)
    cash_uninvested = max(0.0, account_total_balance - total_value)

    total_gain = total_value - total_cost
    total_gain_pct = (total_gain / total_cost * 100.0) if total_cost > 0 else 0.0

    # IRA Contribution tracker
    ira_limit = _safe_float(settings.get("ira_annual_limit"), 7500.0)
    if settings.get("age_50_plus") == "true" and ira_limit <= 7500.0:
        ira_limit = 8600.0
    ira_rows = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM ira_contributions WHERE tax_year = ? ORDER BY date DESC", (year,)
        ).fetchall()
    ]
    ira_contributed = sum(_safe_float(r["amount"]) for r in ira_rows)
    ira_remaining = max(0.0, ira_limit - ira_contributed)

    allocation = [
        {"label": k.replace("_", " ").title(), "value": round(v, 2), "pct": round(v / max(1.0, total_value) * 100.0, 1)}
        for k, v in sorted(by_asset.items(), key=lambda kv: -kv[1])
    ]
    if cash_uninvested > 1.0:
        allocation.append(
            {
                "label": "Cash / Unallocated",
                "value": round(cash_uninvested, 2),
                "pct": round(cash_uninvested / max(1.0, account_total_balance) * 100.0, 1),
            }
        )

    for a in inv_accounts:
        a["type_label"] = ACCOUNT_TYPES.get(a["type"], {}).get("label", a["type"])
        a["holdings_value"] = round(by_account.get(a["id"], 0.0), 2)

    return {
        "accounts": inv_accounts,
        "holdings": holdings,
        "history_series": history_series,
        "price_status": {
            "last_price_date": latest_price_date,
            "auto_fetch_enabled": settings.get("auto_fetch_stock_prices", "true") == "true",
        },
        "summary": {
            "total_account_balance": round(account_total_balance, 2),
            "invested_market_value": round(total_value, 2),
            "cash_uninvested": round(cash_uninvested, 2),
            "total_cost_basis": round(total_cost, 2),
            "unrealized_gain": round(total_gain, 2),
            "unrealized_gain_pct": round(total_gain_pct, 2),
            "day_change": round(total_day_change, 2),
            "day_change_pct": round(day_change_pct, 2),
            "estimated_annual_dividends": round(total_div, 2),
            "dividend_yield_pct": round(total_div / total_value * 100.0, 2) if total_value > 0 else 0.0,
        },
        "ira": {
            "tax_year": year,
            "limit": round(ira_limit, 2),
            "contributed": round(ira_contributed, 2),
            "remaining": round(ira_remaining, 2),
            "progress_pct": round(min(100.0, ira_contributed / ira_limit * 100.0), 1) if ira_limit > 0 else 0.0,
            "contributions": ira_rows,
        },
        "allocation": allocation,
    }


def compute_personalized_insights(conn: sqlite3.Connection, settings: dict[str, str]) -> list[dict[str, str]]:
    today = dt.date.today()
    this_monday = _monday_of(today)
    last_monday = this_monday - dt.timedelta(days=7)
    last_sunday = this_monday - dt.timedelta(days=1)

    insights: list[dict[str, str]] = []
    acc_summary = fetch_accounts_summary(conn)
    totals = acc_summary["totals"]
    spark = compute_spark_analytics(conn, today.year, settings)["summary"]
    taxes = compute_tax_summary(conn, today.year, settings)["totals"]

    # 1. Credit card utilization insight
    if totals["credit_limit"] > 0:
        u = totals["credit_utilization"]
        if u < 10:
            insights.append({"tone": "positive", "title": "Excellent credit utilization", "body": f"You're using only {u:.1f}% of your ${totals['credit_limit']:,.0f} credit limit — great for keeping your credit score high."})
        elif u < 30:
            insights.append({"tone": "positive", "title": "Healthy credit utilization", "body": f"Card utilization is {u:.1f}% (${totals['credit_cards']:,.0f} / ${totals['credit_limit']:,.0f}). Under 10% maximizes score gains."})
        else:
            insights.append({"tone": "warning", "title": "High credit utilization", "body": f"You're at {u:.1f}% utilization. Paying down ${max(0, totals['credit_cards'] - totals['credit_limit'] * 0.29):,.0f} gets you under 30%."})

    # 2. Upcoming Pay in 4 alert
    upcoming_p4 = [
        a for a in acc_summary["accounts"]
        if a["type"] == "pay_in_4" and _safe_float(a["balance"]) > 0 and a.get("next_due_date")
    ]
    soon = sorted(upcoming_p4, key=lambda x: x["next_due_date"])
    if soon:
        nxt = soon[0]
        days_left = (_parse_date(nxt["next_due_date"]) - today).days
        when = "today" if days_left == 0 else (f"in {days_left} days" if days_left > 0 else f"{abs(days_left)}d overdue")
        pmt = _safe_float(nxt.get("monthly_payment") or (nxt["balance"] / max(1, (nxt.get("installments_total") or 4) - (nxt.get("installments_paid") or 0))))
        insights.append({"tone": "info" if days_left > 3 else "warning", "title": f"Next Pay in 4 due {when}", "body": f"{nxt['name']} — est. ${pmt:,.2f} due {nxt['next_due_date']}. Total BNPL owed: ${totals['pay_in_4']:,.2f}."})

    # 3. Spark tax set-aside reminder
    if spark["gross_pay"] > 0:
        if taxes["federal_balance_owed"] > 50:
            insights.append({"tone": "warning", "title": "Set aside money for Spark taxes", "body": f"Estimated remaining federal balance is ${taxes['federal_balance_owed']:,.0f}. Aim to save {taxes['recommended_spark_set_aside_pct']:.0f}% of net Spark profit."})
        else:
            insights.append({"tone": "positive", "title": "W-2 withholding covers Spark taxes", "body": f"Right now your paycheck withholding keeps your estimated federal balance near ${taxes['federal_balance_owed']:,.0f}."})
        if spark["avg_hourly"] > 0:
            insights.append({"tone": "info", "title": f"Spark earns ${spark['avg_hourly']:.2f}/hr gross", "body": f"After gas & expenses you net ${spark['avg_net_hourly']:.2f}/hr (${spark['avg_per_mile']:.2f}/mi). Tips make up {spark['tip_pct']:.0f}% of your Spark pay."})

    # 4. Week-over-week spending check
    def _spend_between(d1: dt.date, d2: dt.date) -> float:
        r = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE COALESCE(is_transfer, 0) = 0 AND type IN ('expense','payment') AND " + NOT_INVESTMENT_FLOW_SQL + " AND date BETWEEN ? AND ?",
            (d1.isoformat(), d2.isoformat()),
        ).fetchone()
        return _safe_float(r[0] if r else 0.0)

    this_w = _spend_between(this_monday, today)
    last_w = _spend_between(last_monday, last_sunday)
    budget = _safe_float(settings.get("weekly_spending_budget"), 500.0)
    if budget > 0 and this_w > budget:
        insights.append({"tone": "warning", "title": "Over weekly spending target", "body": f"You've spent ${this_w:,.2f} this week vs. your ${budget:,.0f} target (${this_w - budget:,.2f} over)."})
    elif last_w > 0 and this_w < last_w * 0.8:
        insights.append({"tone": "positive", "title": "Spending pace is down this week", "body": f"${this_w:,.2f} spent so far vs. ${last_w:,.2f} last week."})

    # 5. Emergency fund progress
    ef_goal = _safe_float(settings.get("emergency_fund_goal"), 5000.0)
    savings_bal = sum(_safe_float(a["balance"]) for a in acc_summary["accounts"] if a["type"] == "savings")
    if ef_goal > 0:
        pct = min(100.0, savings_bal / ef_goal * 100.0)
        insights.append({"tone": "positive" if pct >= 80 else "info", "title": f"Emergency fund is {pct:.0f}% funded", "body": f"${savings_bal:,.2f} saved toward your ${ef_goal:,.0f} goal."})

    return insights[:6]


def compute_dashboard(conn: sqlite3.Connection, range_key: str = "3M") -> dict[str, Any]:
    settings = get_settings(conn)
    today = dt.date.today()
    this_monday = _monday_of(today)
    this_sunday = this_monday + dt.timedelta(days=6)

    acc_summary = fetch_accounts_summary(conn)
    nw_series = build_net_worth_series(conn, range_key)

    first_val = nw_series[0]["value"] if nw_series else 0.0
    last_val = nw_series[-1]["value"] if nw_series else 0.0
    delta = round(last_val - first_val, 2)
    delta_pct = round((delta / abs(first_val) * 100.0), 2) if abs(first_val) > 0.01 else 0.0

    # Weekly cash flow for Basic Mode (last 8 weeks)
    weekly_rows = []
    for w in range(7, -1, -1):
        ws = this_monday - dt.timedelta(days=7 * w)
        we = ws + dt.timedelta(days=6)
        inc = _safe_float(
            conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE COALESCE(is_transfer, 0) = 0 AND type IN ('income','deposit','refund') AND " + NOT_INVESTMENT_FLOW_SQL + " AND date BETWEEN ? AND ?",
                (ws.isoformat(), we.isoformat()),
            ).fetchone()[0]
        )
        spd = _safe_float(
            conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE COALESCE(is_transfer, 0) = 0 AND type IN ('expense','payment') AND " + NOT_INVESTMENT_FLOW_SQL + " AND date BETWEEN ? AND ?",
                (ws.isoformat(), we.isoformat()),
            ).fetchone()[0]
        )
        inv = _safe_float(
            conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE type = 'investment' AND date BETWEEN ? AND ?",
                (ws.isoformat(), we.isoformat()),
            ).fetchone()[0]
        )
        weekly_rows.append(
            {
                "week_start": ws.isoformat(),
                "week_end": we.isoformat(),
                "label": ws.strftime("%b %d"),
                "is_current": w == 0,
                "income": round(inc, 2),
                "spending": round(spd, 2),
                "invested": round(inv, 2),
                "net": round(inc - spd, 2),
            }
        )

    current_week = weekly_rows[-1]
    prev_week = weekly_rows[-2] if len(weekly_rows) > 1 else {"income": 0, "spending": 0, "net": 0}

    # Current week spending by category + budget progress
    cat_spend = conn.execute(
        "SELECT category, SUM(amount) AS total FROM transactions "
        "WHERE COALESCE(is_transfer, 0) = 0 AND type IN ('expense','payment') AND " + NOT_INVESTMENT_FLOW_SQL + " AND date BETWEEN ? AND ? "
        "GROUP BY category ORDER BY total DESC",
        (this_monday.isoformat(), this_sunday.isoformat()),
    ).fetchall()
    budget_rows = {r["category"]: _safe_float(r["weekly_limit"]) for r in conn.execute("SELECT category, weekly_limit FROM budgets").fetchall()}
    week_categories = []
    seen_cats = set()
    for r in cat_spend:
        c = r["category"]
        seen_cats.add(c)
        amt = _safe_float(r["total"])
        lim = budget_rows.get(c, 0.0)
        week_categories.append({"category": c, "spent": round(amt, 2), "limit": round(lim, 2), "pct": round(amt / lim * 100.0, 1) if lim > 0 else None})
    for c, lim in budget_rows.items():
        if c not in seen_cats and lim > 0:
            week_categories.append({"category": c, "spent": 0.0, "limit": round(lim, 2), "pct": 0.0})

    # Upcoming Pay in 4 & bills
    upcoming = []
    try:
        from .subscriptions import load_due_overrides as _load_due_ovs
        _due_ovs = _load_due_ovs(conn)
    except Exception:
        _due_ovs = {}
    for a in acc_summary["accounts"]:
        if a["type"] == "pay_in_4" and _safe_float(a["balance"]) > 0:
            rem_inst = max(1, int(a.get("installments_total") or 4) - int(a.get("installments_paid") or 0))
            pmt = _safe_float(a.get("monthly_payment")) or round(_safe_float(a["balance"]) / rem_inst, 2)
            upcoming.append(
                {
                    "id": a["id"],
                    "name": a["name"],
                    "institution": a["institution"],
                    "type": "pay_in_4",
                    "due_date": a.get("next_due_date") or "",
                    "amount": round(min(pmt, _safe_float(a["balance"])), 2),
                    "remaining_balance": round(_safe_float(a["balance"]), 2),
                    "progress": f"{a.get('installments_paid') or 0}/{a.get('installments_total') or 4}",
                }
            )
        elif a["is_liability"] and (a.get("due_day") or _acc_due_override(conn, a, _due_ovs)) and _safe_float(a["balance"]) > 0:
            _ov_d = _acc_due_override(conn, a, _due_ovs)
            due_day = int(a.get("due_day") or (_ov_d.day if _ov_d else 1))
            cand_year, cand_month = today.year, today.month
            try:
                due_d = dt.date(cand_year, cand_month, min(due_day, 28))
            except Exception:
                due_d = today
            if due_d < today:
                nm = cand_month + 1
                ny = cand_year + (1 if nm > 12 else 0)
                nm = 1 if nm > 12 else nm
                due_d = dt.date(ny, nm, min(due_day, 28))
            if _ov_d:
                due_d = _ov_d  # one-time date the user set: no payment since then, so don't skip ahead
            try:
                from .subscriptions import find_account_payment_in_cycle
                if not _ov_d and find_account_payment_in_cycle(conn, a, due_d, window_days=25):
                    nm2 = due_d.month + 1
                    ny2 = due_d.year + (1 if nm2 > 12 else 0)
                    nm2 = 1 if nm2 > 12 else nm2
                    due_d = dt.date(ny2, nm2, min(due_day, 28))
            except Exception:
                pass
            upcoming.append(
                {
                    "id": a["id"],
                    "name": a["name"],
                    "institution": a["institution"],
                    "type": a["type"],
                    "due_date": due_d.isoformat(),
                    "amount": round(_safe_float(a.get("monthly_payment") or 0.0), 2),
                    "remaining_balance": round(_safe_float(a["balance"]), 2),
                    "progress": "",
                }
            )
    upcoming.sort(key=lambda x: x["due_date"] or "9999-99-99")

    # Recent transactions
    recent_tx = [
        dict(r)
        for r in conn.execute(
            """SELECT t.*, a.name AS account_name, a.type AS account_type
            FROM transactions t LEFT JOIN accounts a ON t.account_id = a.id
            ORDER BY t.date DESC, t.id DESC LIMIT 10"""
        ).fetchall()
    ]

    # Quick Spark & Job snapshots
    spark_latest = compute_spark_analytics(conn, today.year, settings)
    paystub_latest = compute_paystub_analytics(conn, today.year, settings)
    tax_snap = compute_tax_summary(conn, today.year, settings)
    inv_snap = compute_investments(conn, today.year, settings)

    weekly_income_goal = _safe_float(settings.get("weekly_income_goal"), 900.0)
    weekly_budget = _safe_float(settings.get("weekly_spending_budget"), 500.0)

    return {
        "settings": settings,
        "range": range_key,
        "net_worth": {
            "current": acc_summary["totals"]["net_worth"],
            "delta": delta,
            "delta_pct": delta_pct,
            "series": nw_series,
        },
        "totals": acc_summary["totals"],
        "accounts": acc_summary["accounts"],
        "current_week": {
            **current_week,
            "income_goal": weekly_income_goal,
            "spending_budget": weekly_budget,
            "safe_to_spend": round(max(0.0, weekly_budget - current_week["spending"]), 2),
            "prev_income": prev_week["income"],
            "prev_spending": prev_week["spending"],
            "prev_net": prev_week["net"],
            "categories": week_categories,
        },
        "weekly_history": weekly_rows,
        "upcoming_bills": upcoming[:6],
        "recent_transactions": recent_tx,
        "spark_summary": spark_latest["summary"],
        "paystub_summary": paystub_latest["summary"],
        "tax_snapshot": {
            "federal_balance_owed": tax_snap["totals"]["federal_balance_owed"],
            "net_balance_owed": tax_snap["totals"]["net_balance_owed"],
            "recommended_spark_set_aside_pct": tax_snap["totals"]["recommended_spark_set_aside_pct"],
            "effective_tax_rate_pct": tax_snap["totals"]["effective_tax_rate_pct"],
        },
        "investments_summary": inv_snap["summary"],
        "ira_summary": {
            "contributed": inv_snap["ira"]["contributed"],
            "limit": inv_snap["ira"]["limit"],
            "progress_pct": inv_snap["ira"]["progress_pct"],
        },
        "insights": compute_personalized_insights(conn, settings),
    }


def compute_metrics(conn: sqlite3.Connection, range_key: str = "3M") -> dict[str, Any]:
    settings = get_settings(conn)
    today = dt.date.today()
    start = _range_start_date(range_key, today)
    start_s = start.isoformat()

    txs = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM transactions WHERE date >= ? ORDER BY date ASC", (start_s,)
        ).fetchall()
    ]

    nw_series = build_net_worth_series(conn, range_key)

    # Group by week (for <= 6M) or month (for > 6M)
    use_weekly = range_key.upper() in ("1W", "1M", "3M", "6M")
    buckets: dict[str, dict[str, float]] = defaultdict(lambda: {"income": 0.0, "spending": 0.0, "invested": 0.0, "transfers": 0.0})
    cat_spend: dict[str, float] = defaultdict(float)
    income_sources: dict[str, float] = defaultdict(float)
    merchant_spend: dict[str, float] = defaultdict(float)

    total_income = total_spending = total_invested = 0.0
    for t in txs:
        d = _parse_date(t["date"])
        key = _monday_of(d).isoformat() if use_weekly else d.strftime("%Y-%m-01")
        amt = _safe_float(t["amount"])
        kind = cashflow_bucket(t)
        if kind == "income":
            buckets[key]["income"] += amt
            total_income += amt
            income_sources[t["category"] or "Other Income"] += amt
        elif kind == "spending":
            buckets[key]["spending"] += amt
            total_spending += amt
            cat_spend[t["category"] or "Other"] += amt
            merch = (t.get("merchant") or t.get("description") or "Other").strip()
            merchant_spend[merch] += amt
        elif kind == "invested":
            buckets[key]["invested"] += amt
            total_invested += amt
        else:  # transfer | internal brokerage activity: in no total
            buckets[key]["transfers"] += amt

    trend_series = []
    running_cashflow = 0.0
    for k in sorted(buckets.keys()):
        b = buckets[k]
        d = _parse_date(k)
        net = b["income"] - b["spending"]
        running_cashflow += net
        sr = (net / b["income"] * 100.0) if b["income"] > 0 else 0.0
        trend_series.append(
            {
                "date": k,
                "label": d.strftime("%b %d") if use_weekly else d.strftime("%b %Y"),
                "income": round(b["income"], 2),
                "spending": round(b["spending"], 2),
                "net": round(net, 2),
                "cumulative_net": round(running_cashflow, 2),
                "invested": round(b["invested"], 2),
                "savings_rate": round(sr, 1),
            }
        )

    days_span = max(7, (today - start).days if range_key.upper() != "ALL" else max(30, (today - _parse_date(txs[0]["date"])).days if txs else 30))
    months_span = days_span / 30.4375
    net_cashflow = total_income - total_spending
    savings_rate = (net_cashflow / total_income * 100.0) if total_income > 0 else 0.0
    avg_daily_spend = total_spending / days_span
    avg_monthly_spend = total_spending / max(1.0, months_span)
    avg_monthly_income = total_income / max(1.0, months_span)

    totals = fetch_accounts_summary(conn)["totals"]
    debt_to_asset = (totals["debt"] / totals["assets"] * 100.0) if totals["assets"] > 0 else 0.0
    runway_months = (totals["cash"] / avg_monthly_spend) if avg_monthly_spend > 0 else 0.0

    spending_by_cat = [
        {"category": k, "amount": round(v, 2), "pct": round(v / max(0.01, total_spending) * 100.0, 1)}
        for k, v in sorted(cat_spend.items(), key=lambda kv: -kv[1])
    ]
    income_by_source = [
        {"source": k, "amount": round(v, 2), "pct": round(v / max(0.01, total_income) * 100.0, 1)}
        for k, v in sorted(income_sources.items(), key=lambda kv: -kv[1])
    ]
    top_merchants = [
        {"merchant": k, "amount": round(v, 2)}
        for k, v in sorted(merchant_spend.items(), key=lambda kv: -kv[1])[:8]
    ]

    return {
        "range": range_key,
        "granularity": "weekly" if use_weekly else "monthly",
        "kpis": {
            "total_income": round(total_income, 2),
            "total_spending": round(total_spending, 2),
            "net_cash_flow": round(net_cashflow, 2),
            "total_invested": round(total_invested, 2),
            "savings_rate_pct": round(savings_rate, 1),
            "avg_daily_spend": round(avg_daily_spend, 2),
            "avg_monthly_spend": round(avg_monthly_spend, 2),
            "avg_monthly_income": round(avg_monthly_income, 2),
            "debt_to_asset_pct": round(debt_to_asset, 1),
            "cash_runway_months": round(runway_months, 1),
        },
        "net_worth_series": nw_series,
        "cashflow_series": trend_series,
        "spending_by_category": spending_by_cat,
        "income_by_source": income_by_source,
        "top_merchants": top_merchants,
        "insights": compute_personalized_insights(conn, settings),
    }


def compute_goals(conn: sqlite3.Connection) -> dict[str, Any]:
    today = dt.date.today()
    acc_map = {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM accounts").fetchall()}
    rows = [dict(r) for r in conn.execute("SELECT * FROM goals ORDER BY (current_amount >= target_amount) ASC, target_date IS NULL ASC, target_date ASC, id DESC").fetchall()]

    total_target = 0.0
    total_saved = 0.0
    completed = 0

    for g in rows:
        target = max(0.0, _safe_float(g["target_amount"]))
        raw_current = _safe_float(g["current_amount"])
        remaining = max(0.0, target - raw_current)
        prog = max(0.0, min(100.0, (raw_current / target * 100.0))) if target > 0 else 0.0
        is_done = target > 0 and raw_current >= target
        if is_done:
            completed += 1
        total_target += target
        total_saved += min(max(0.0, raw_current), target) if target > 0 else max(0.0, raw_current)

        days_left = None
        weekly_needed = None
        monthly_needed = None
        if g.get("target_date") and not is_done:
            td = _parse_date(g["target_date"])
            days_left = (td - today).days
            if days_left > 0:
                weekly_needed = round(remaining / max(1.0, days_left / 7.0), 2)
                monthly_needed = round(remaining / max(1.0, days_left / 30.4375), 2)

        g.update(
            {
                "remaining_amount": round(remaining, 2),
                "progress_pct": round(prog, 1),
                "is_completed": is_done,
                "days_left": days_left,
                "weekly_needed": weekly_needed,
                "monthly_needed": monthly_needed,
                "linked_account_name": acc_map.get(g.get("linked_account_id")) or "",
            }
        )

    overall_pct = round(min(100.0, total_saved / total_target * 100.0), 1) if total_target > 0 else 0.0
    return {
        "goals": rows,
        "summary": {
            "total_goals": len(rows),
            "active_goals": len(rows) - completed,
            "completed_goals": completed,
            "total_saved": round(total_saved, 2),
            "total_target": round(total_target, 2),
            "overall_pct": overall_pct,
        },
    }


FREE_AID_TYPES = {"scholarship", "grant", "waiver"}
LOAN_AID_TYPES = {"federal_subsidized", "federal_unsubsidized", "private_loan", "parent_plus"}
OOP_AID_TYPES = {"cash_payment", "family_529", "work_study"}
GRADE_POINTS = {
    "A+": 4.0, "A": 4.0, "A-": 3.7,
    "B+": 3.3, "B": 3.0, "B-": 2.7,
    "C+": 2.3, "C": 2.0, "C-": 1.7,
    "D+": 1.3, "D": 1.0, "D-": 0.7,
    "F": 0.0,
}


def _monthly_payment_10yr(principal: float, apr_pct: float) -> float:
    if principal <= 0:
        return 0.0
    n = 120
    r = (max(0.0, apr_pct) / 100.0) / 12.0
    if r <= 0:
        return principal / n
    return principal * (r * (1 + r) ** n) / ((1 + r) ** n - 1)


def compute_school(conn: sqlite3.Connection) -> dict[str, Any]:
    acc_rows = [dict(r) for r in conn.execute("SELECT * FROM accounts WHERE is_active = 1 ORDER BY type, name").fetchall()]
    acc_map = {a["id"]: a for a in acc_rows}
    student_loans = [a for a in acc_rows if a["type"] in ("student_loan", "loan")]

    term_order = {"Winter": 1, "Spring": 2, "Summer": 3, "Fall": 4}
    semesters = [dict(r) for r in conn.execute("SELECT * FROM school_semesters ORDER BY year ASC, id ASC").fetchall()]
    semesters.sort(key=lambda s: (int(s.get("year") or 0), term_order.get(s.get("term") or "Fall", 4), s["id"]))

    items_by_sem: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in conn.execute("SELECT * FROM school_items ORDER BY category, id ASC").fetchall():
        items_by_sem[r["semester_id"]].append(dict(r))

    aid_by_sem: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in conn.execute("SELECT * FROM school_aid ORDER BY id ASC").fetchall():
        d = dict(r)
        la = acc_map.get(d.get("linked_account_id"))
        d["linked_account_name"] = la["name"] if la else ""
        d["linked_account_type"] = la["type"] if la else ""
        d["is_loan"] = d["aid_type"] in LOAN_AID_TYPES
        d["is_free_aid"] = d["aid_type"] in FREE_AID_TYPES
        aid_by_sem[r["semester_id"]].append(d)

    courses_by_sem: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in conn.execute("SELECT * FROM school_courses ORDER BY code, id ASC").fetchall():
        courses_by_sem[r["semester_id"]].append(dict(r))

    grand_costs = grand_free = grand_loans = grand_oop = grand_paid_items = 0.0
    grand_unsynced_loans = 0.0
    grand_credits = 0.0
    gpa_pts = 0.0
    gpa_creds = 0.0
    cost_by_cat: dict[str, float] = defaultdict(float)
    loan_planned_by_acc: dict[int, float] = defaultdict(float)
    chart_series = []

    for sem in semesters:
        sid = sem["id"]
        s_items = items_by_sem.get(sid, [])
        s_aid = aid_by_sem.get(sid, [])
        s_courses = courses_by_sem.get(sid, [])

        tot_cost = sum(_safe_float(x["amount"]) for x in s_items)
        paid_cost = sum(_safe_float(x["amount"]) for x in s_items if x["is_paid"])
        unpaid_cost = max(0.0, tot_cost - paid_cost)

        for x in s_items:
            cost_by_cat[x["category"]] += _safe_float(x["amount"])

        free_aid = sum(_safe_float(x["amount"]) for x in s_aid if x["aid_type"] in FREE_AID_TYPES and x["status"] != "declined")
        loans_amt = sum(_safe_float(x["amount"]) for x in s_aid if x["aid_type"] in LOAN_AID_TYPES and x["status"] != "declined")
        oop_amt = sum(_safe_float(x["amount"]) for x in s_aid if x["aid_type"] in OOP_AID_TYPES and x["status"] != "declined")
        unsynced = sum(_safe_float(x["amount"]) for x in s_aid if x["aid_type"] in LOAN_AID_TYPES and x["status"] != "declined" and not x["synced_to_loan"])

        for x in s_aid:
            if x["aid_type"] in LOAN_AID_TYPES and x["status"] != "declined" and not x["synced_to_loan"] and x.get("linked_account_id"):
                loan_planned_by_acc[x["linked_account_id"]] += _safe_float(x["amount"])

        total_covered = free_aid + loans_amt + oop_amt
        remaining_gap = tot_cost - total_covered  # >0 owes, <0 refund check

        course_credits = sum(_safe_float(c["credits"]) for c in s_courses)
        eff_credits = course_credits if course_credits > 0 else _safe_float(sem["credits"])
        sem_gpa_pts = 0.0
        sem_gpa_creds = 0.0
        for c in s_courses:
            g = (c.get("grade") or "").upper().strip()
            if g in GRADE_POINTS:
                cr = _safe_float(c["credits"])
                sem_gpa_pts += GRADE_POINTS[g] * cr
                sem_gpa_creds += cr
                gpa_pts += GRADE_POINTS[g] * cr
                gpa_creds += cr

        sem_gpa = round(sem_gpa_pts / sem_gpa_creds, 2) if sem_gpa_creds > 0 else None

        sem.update(
            {
                "items": s_items,
                "aid": s_aid,
                "courses": s_courses,
                "total_cost": round(tot_cost, 2),
                "paid_cost": round(paid_cost, 2),
                "unpaid_cost": round(unpaid_cost, 2),
                "free_aid": round(free_aid, 2),
                "loans_total": round(loans_amt, 2),
                "out_of_pocket": round(oop_amt, 2),
                "unsynced_loans": round(unsynced, 2),
                "remaining_gap": round(remaining_gap, 2),
                "cost_per_credit": round(tot_cost / eff_credits, 2) if eff_credits > 0 else 0.0,
                "net_cost_per_credit": round(max(0.0, tot_cost - free_aid) / eff_credits, 2) if eff_credits > 0 else 0.0,
                "course_credits": round(course_credits, 1),
                "semester_gpa": sem_gpa,
            }
        )

        grand_costs += tot_cost
        grand_paid_items += paid_cost
        grand_free += free_aid
        grand_loans += loans_amt
        grand_oop += oop_amt
        grand_unsynced_loans += unsynced
        grand_credits += eff_credits

        chart_series.append(
            {
                "label": sem["name"],
                "costs": round(tot_cost, 2),
                "free_aid": round(free_aid, 2),
                "loans": round(loans_amt, 2),
                "oop": round(oop_amt, 2),
            }
        )

    # Linked student/private loan projections
    loan_summaries = []
    curr_loan_bal = 0.0
    proj_grad_debt = 0.0
    weighted_apr_num = 0.0
    for la in student_loans:
        bal = _safe_float(la["balance"])
        planned_add = loan_planned_by_acc.get(la["id"], 0.0)
        proj = bal + planned_add
        apr = _safe_float(la.get("apr"), 5.5)
        est_pmt = _monthly_payment_10yr(proj, apr)
        curr_loan_bal += bal
        proj_grad_debt += proj
        weighted_apr_num += proj * apr
        loan_summaries.append(
            {
                "id": la["id"],
                "name": la["name"],
                "institution": la["institution"],
                "type": la["type"],
                "current_balance": round(bal, 2),
                "planned_future_disbursements": round(planned_add, 2),
                "projected_total": round(proj, 2),
                "apr": apr,
                "est_10yr_monthly": round(est_pmt, 2),
                "loan_subsidy_type": str(la.get("loan_subsidy_type") or "").strip().lower(),
                "payment_start_date": str(la.get("payment_start_date") or "").strip(),
                "is_deferred": bool(int(la.get("is_deferred") or 0) or (str(la.get("payment_start_date") or "").strip() > dt.date.today().isoformat())),
            }
        )

    # Include any unsynced loans not linked to a specific account in graduation projection
    unlinked_unsynced = max(0.0, grand_unsynced_loans - sum(loan_planned_by_acc.values()))
    total_proj_debt = proj_grad_debt + unlinked_unsynced
    avg_apr = (weighted_apr_num / proj_grad_debt) if proj_grad_debt > 0 else 5.5
    total_est_monthly = _monthly_payment_10yr(total_proj_debt, avg_apr)

    cost_breakdown = [
        {"label": k.replace("_", " ").title(), "value": round(v, 2), "pct": round(v / max(0.01, grand_costs) * 100.0, 1)}
        for k, v in sorted(cost_by_cat.items(), key=lambda kv: -kv[1])
    ]

    return {
        "semesters": semesters,
        "loans": loan_summaries,
        "summary": {
            "semesters_count": len(semesters),
            "total_credits": round(grand_credits, 1),
            "cumulative_gpa": round(gpa_pts / gpa_creds, 2) if gpa_creds > 0 else None,
            "total_degree_cost": round(grand_costs, 2),
            "total_paid_items": round(grand_paid_items, 2),
            "total_free_aid": round(grand_free, 2),
            "free_aid_pct": round(grand_free / grand_costs * 100.0, 1) if grand_costs > 0 else 0.0,
            "total_semester_loans": round(grand_loans, 2),
            "total_out_of_pocket": round(grand_oop, 2),
            "total_remaining_gap": round(grand_costs - grand_free - grand_loans - grand_oop, 2),
            "current_loan_balance": round(curr_loan_bal, 2),
            "unsynced_future_loans": round(grand_unsynced_loans, 2),
            "projected_graduation_debt": round(total_proj_debt, 2),
            "avg_loan_apr": round(avg_apr, 2),
            "est_10yr_monthly_payment": round(total_est_monthly, 2),
        },
        "chart_series": chart_series,
        "cost_breakdown": cost_breakdown,
    }


def compute_notes(
    conn: sqlite3.Connection,
    folder_id: str | None = None,
    account_id: str | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    folders = [dict(r) for r in conn.execute("SELECT * FROM note_folders ORDER BY name ASC").fetchall()]
    folder_map = {f["id"]: f for f in folders}
    acc_map = {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM accounts").fetchall()}

    counts_by_folder: dict[int, int] = defaultdict(int)
    unfiled_count = 0
    all_notes = [dict(r) for r in conn.execute("SELECT * FROM notes ORDER BY is_pinned DESC, updated_at DESC, id DESC").fetchall()]
    for n in all_notes:
        if n.get("folder_id") in folder_map:
            counts_by_folder[n["folder_id"]] += 1
        else:
            unfiled_count += 1
        n["folder_name"] = folder_map.get(n.get("folder_id"), {}).get("name", "")
        n["folder_color"] = folder_map.get(n.get("folder_id"), {}).get("color", "#656f78")
        n["account_name"] = acc_map.get(n.get("linked_account_id")) or ""

    for f in folders:
        f["count"] = counts_by_folder.get(f["id"], 0)

    filtered = all_notes
    if folder_id == "unfiled":
        filtered = [n for n in filtered if not n.get("folder_id")]
    elif folder_id:
        try:
            fid = int(folder_id)
            filtered = [n for n in filtered if n.get("folder_id") == fid]
        except ValueError:
            pass
    if account_id:
        try:
            aid = int(account_id)
            filtered = [n for n in filtered if n.get("linked_account_id") == aid]
        except ValueError:
            pass
    if search and search.strip():
        q = search.strip().lower()
        filtered = [
            n for n in filtered
            if q in (n.get("title") or "").lower()
            or q in (n.get("content") or "").lower()
            or q in (n.get("tags") or "").lower()
            or q in (n.get("account_name") or "").lower()
        ]

    return {
        "folders": folders,
        "notes": filtered,
        "total_count": len(all_notes),
        "unfiled_count": unfiled_count,
    }


def _add_months(d: dt.date, months: int) -> dt.date:
    m = d.month - 1 + months
    y = d.year + m // 12
    m = m % 12 + 1
    day = min(d.day, 28)
    return dt.date(y, m, day)


def compute_vehicles(conn: sqlite3.Connection) -> dict[str, Any]:
    today = dt.date.today()
    settings = get_settings(conn)
    soon_miles = max(50, int(_safe_float(settings.get("vehicle_due_soon_miles"), 600)))
    acc_map = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM accounts").fetchall()}
    vehicles = [dict(r) for r in conn.execute("SELECT * FROM vehicles ORDER BY id ASC").fetchall()]

    odo_by_v: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in conn.execute("SELECT * FROM vehicle_odometer_logs ORDER BY date DESC, odometer DESC, id DESC").fetchall():
        odo_by_v[r["vehicle_id"]].append(dict(r))

    maint_by_v: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in conn.execute("SELECT * FROM vehicle_maintenance ORDER BY id ASC").fetchall():
        maint_by_v[r["vehicle_id"]].append(dict(r))

    rec_by_v: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in conn.execute("SELECT * FROM vehicle_records ORDER BY date DESC, id DESC").fetchall():
        rec_by_v[r["vehicle_id"]].append(dict(r))

    total_fleet_spend = 0.0
    total_overdue = 0
    total_due_soon = 0

    for v in vehicles:
        vid = v["id"]
        curr_odo = int(v.get("odometer") or 0)
        loan = acc_map.get(v.get("linked_loan_id"))
        v["linked_loan_name"] = loan["name"] if loan else ""
        v["linked_loan_balance"] = round(_safe_float(loan["balance"]), 2) if loan else 0.0
        v["linked_loan_apr"] = _safe_float(loan.get("apr")) if loan else 0.0

        maint_list = []
        v_overdue = 0
        v_due_soon = 0
        v_records = rec_by_v.get(vid, [])
        for m in maint_by_v.get(vid, []):
            int_mi = int(m["interval_miles"]) if m.get("interval_miles") else None
            int_mo = int(m["interval_months"]) if m.get("interval_months") else None
            # Real last service if there is one, else the tracking-start baseline (an estimate, flagged for the UI)
            eff = _vs_effective_last(m)
            last_mi = eff["miles"]
            last_dt = _parse_date(eff["date"]) if eff["date"] else None

            next_mi = (last_mi + int_mi) if (int_mi and last_mi is not None) else None
            miles_left = (next_mi - curr_odo) if next_mi is not None else None
            mi_pct = (
                min(100.0, max(0.0, ((curr_odo - last_mi) / int_mi) * 100.0))
                if (int_mi and last_mi is not None and int_mi > 0)
                else 0.0
            )

            next_dt = _add_months(last_dt, int_mo) if (int_mo and last_dt) else None
            days_left = (next_dt - today).days if next_dt else None
            dt_pct = (
                min(100.0, max(0.0, ((today - last_dt).days / max(1, (next_dt - last_dt).days)) * 100.0))
                if (next_dt and last_dt)
                else 0.0
            )

            status = "ok"
            if (miles_left is not None and miles_left <= 0) or (days_left is not None and days_left <= 0):
                status = "overdue"
                v_overdue += 1
            elif (miles_left is not None and miles_left <= soon_miles) or (days_left is not None and days_left <= 30):
                status = "due_soon"
                v_due_soon += 1

            m.update(
                {
                    "next_due_miles": next_mi,
                    "miles_left": miles_left,
                    "next_due_date": next_dt.isoformat() if next_dt else None,
                    "days_left": days_left,
                    "progress_pct": round(max(mi_pct, dt_pct), 1),
                    "status": status,
                    "last_done_estimated": bool(eff["estimated"]),
                    "effective_last_date": eff["date"] or None,
                    "effective_last_miles": eff["miles"],
                    # newest first (records are already date DESC): the services that count toward this item
                    "history": [{"id": r["id"], "date": r["date"], "odometer": r["odometer"], "cost": r["cost"],
                                 "shop_or_store": r["shop_or_store"]}
                                for r in v_records if _vs_record_matches(r, m)],
                }
            )
            maint_list.append(m)

        # Sort overdue first, then due_soon, then ok
        rank = {"overdue": 0, "due_soon": 1, "ok": 2}
        maint_list.sort(key=lambda x: (rank.get(x["status"], 3), -(x["progress_pct"] or 0)))

        records = rec_by_v.get(vid, [])
        total_spent = sum(_safe_float(r["cost"]) for r in records)
        odo_logs = odo_by_v.get(vid, [])
        tracked_miles = 0
        if len(odo_logs) >= 2:
            vals = [int(x["odometer"]) for x in odo_logs]
            tracked_miles = max(vals) - min(vals)

        total_fleet_spend += total_spent
        total_overdue += v_overdue
        total_due_soon += v_due_soon

        v.update(
            {
                "maintenance": maint_list,
                "records": records,
                "odometer_logs": odo_logs,
                "total_spent": round(total_spent, 2),
                "cost_per_mile": round(total_spent / tracked_miles, 2) if tracked_miles > 0 else 0.0,
                "overdue_count": v_overdue,
                "due_soon_count": v_due_soon,
            }
        )

    return {
        "vehicles": vehicles,
        "summary": {
            "vehicle_count": len(vehicles),
            "total_spent": round(total_fleet_spend, 2),
            "overdue_count": total_overdue,
            "due_soon_count": total_due_soon,
        },
        "moved_upkeep_count": _moved_upkeep_count(conn),
        "seed_fix_count": _vs_seed_fix_count(conn),
    }


def _moved_upkeep_count(conn: sqlite3.Connection) -> int:
    """Car items auto-moved from Home Upkeep into maintenance (restorable while the backup exists)."""
    try:
        r = conn.execute("SELECT value FROM settings WHERE key = 'car_upkeep_moved_v1_backup'").fetchone()
        return len(json.loads(r["value"])) if r and r["value"] else 0
    except Exception:
        return 0


def _advance_interval(d: dt.date, value: int, unit: str) -> dt.date:
    v = max(1, int(value or 1))
    u = (unit or "months").lower()
    if u == "days":
        return d + dt.timedelta(days=v)
    if u == "weeks":
        return d + dt.timedelta(days=7 * v)
    if u == "years":
        try:
            return dt.date(d.year + v, d.month, d.day)
        except ValueError:
            return dt.date(d.year + v, d.month, 28)
    return _add_months(d, v)


def compute_schedule(conn: sqlite3.Connection) -> dict[str, Any]:
    today = dt.date.today()
    settings = get_settings(conn)
    custom_soon_days = max(1, int(_safe_float(settings.get("upkeep_due_soon_days"), 14)))

    upkeep_rows = [dict(r) for r in conn.execute("SELECT * FROM upkeep_items ORDER BY id ASC").fetchall()]
    overdue_cnt = due_soon_cnt = 0
    for u in upkeep_rows:
        last_d = _parse_date(u["last_done_date"]) if u.get("last_done_date") else None
        if u.get("next_due_date"):
            next_d = _parse_date(u["next_due_date"])
        elif last_d:
            next_d = _advance_interval(last_d, u["interval_value"], u["interval_unit"])
        else:
            next_d = today
        days_left = (next_d - today).days

        # Elapsed progress %
        prog = 0.0
        if last_d and next_d > last_d:
            span = (next_d - last_d).days
            elapsed = (today - last_d).days
            prog = min(100.0, max(0.0, elapsed / max(1, span) * 100.0))

        soon_threshold = 3 if u.get("interval_unit") in ("days", "weeks") else custom_soon_days
        if days_left < 0:
            status = "overdue"
            overdue_cnt += 1
        elif days_left <= soon_threshold:
            status = "due_soon"
            due_soon_cnt += 1
        else:
            status = "ok"

        u.update(
            {
                "next_due_date": next_d.isoformat(),
                "days_left": days_left,
                "progress_pct": round(prog, 1),
                "status": status,
                "interval_label": f"Every {u['interval_value']} {u['interval_unit'] if u['interval_value'] != 1 else u['interval_unit'].rstrip('s')}",
            }
        )

    rank = {"overdue": 0, "due_soon": 1, "ok": 2}
    upkeep_rows.sort(key=lambda x: (rank.get(x["status"], 3), x["days_left"]))

    appt_rows = [dict(r) for r in conn.execute("SELECT * FROM appointments ORDER BY date ASC, time ASC, id ASC").fetchall()]
    upcoming_appts = []
    past_appts = []
    this_week_appts = 0
    for ap in appt_rows:
        ad = _parse_date(ap["date"])
        days_until = (ad - today).days
        ap["days_until"] = days_until
        if ap.get("status") == "upcoming" and days_until >= -1:
            if 0 <= days_until <= 7:
                this_week_appts += 1
            upcoming_appts.append(ap)
        else:
            past_appts.append(ap)
    past_appts.reverse()

    return {
        "upkeep": upkeep_rows,
        "upcoming_appointments": upcoming_appts,
        "past_appointments": past_appts,
        "summary": {
            "upkeep_count": len(upkeep_rows),
            "overdue_upkeep": overdue_cnt,
            "due_soon_upkeep": due_soon_cnt,
            "upcoming_appointments": len(upcoming_appts),
            "appointments_next_7d": this_week_appts,
        },
    }


def _calc_shift_hours(start_time: str, end_time: str, unpaid_break_mins: int = 0, override: float | None = None) -> float:
    if override is not None and override > 0:
        return round(float(override), 2)
    try:
        sh, sm = [int(x) for x in (start_time or "09:00").split(":")[:2]]
        eh, em = [int(x) for x in (end_time or "17:00").split(":")[:2]]
        mins = (eh * 60 + em) - (sh * 60 + sm)
        if mins <= 0:
            mins += 24 * 60  # overnight shift
        mins = max(0, mins - max(0, int(unpaid_break_mins or 0)))
        return round(mins / 60.0, 2)
    except Exception:
        return 0.0


def compute_assignments(
    conn: sqlite3.Connection,
    sort_by: str = "due_date",
    status_filter: str = "active",
    course_filter: str = "",
    priority_filter: str = "",
    search: str = "",
) -> dict[str, Any]:
    today = dt.date.today()
    courses = [
        dict(r)
        for r in conn.execute(
            """SELECT c.*, s.name AS semester_name
            FROM school_courses c LEFT JOIN school_semesters s ON c.semester_id = s.id
            ORDER BY s.year DESC, c.code ASC"""
        ).fetchall()
    ]
    course_map = {c["id"]: c for c in courses}
    rows = [dict(r) for r in conn.execute("SELECT * FROM assignments").fetchall()]

    total_count = len(rows)
    completed_count = 0
    overdue_count = 0
    due_today_count = 0
    due_week_count = 0
    by_class: dict[str, dict[str, Any]] = {}

    for r in rows:
        c = course_map.get(r.get("course_id"))
        cls_code = c["code"] if c and c.get("code") else (r.get("course_label") or "General")
        cls_name = c["name"] if c else cls_code
        r["course_code"] = cls_code
        r["course_name"] = cls_name
        r["semester_name"] = c["semester_name"] if c else ""

        is_done = r["status"] == "completed"
        d_left = None
        is_overdue = False
        if r.get("due_date"):
            dd = _parse_date(r["due_date"])
            d_left = (dd - today).days
            if not is_done and d_left < 0:
                is_overdue = True
        r["days_left"] = d_left
        r["is_overdue"] = is_overdue

        if is_done:
            completed_count += 1
        else:
            if is_overdue:
                overdue_count += 1
            if d_left == 0:
                due_today_count += 1
            if d_left is not None and 0 <= d_left <= 7:
                due_week_count += 1

        bk = by_class.setdefault(cls_code, {"code": cls_code, "name": cls_name, "total": 0, "done": 0, "overdue": 0})
        bk["total"] += 1
        if is_done:
            bk["done"] += 1
        if is_overdue:
            bk["overdue"] += 1

    class_stats = []
    for bk in sorted(by_class.values(), key=lambda x: x["code"]):
        bk["pct"] = round(bk["done"] / max(1, bk["total"]) * 100.0, 1)
        class_stats.append(bk)

    # Filter
    filtered = rows
    if status_filter == "active":
        filtered = [r for r in filtered if r["status"] != "completed"]
    elif status_filter == "completed":
        filtered = [r for r in filtered if r["status"] == "completed"]
    elif status_filter == "overdue":
        filtered = [r for r in filtered if r["is_overdue"]]
    elif status_filter in ("todo", "in_progress"):
        filtered = [r for r in filtered if r["status"] == status_filter]

    if course_filter:
        filtered = [r for r in filtered if r["course_code"] == course_filter or str(r.get("course_id")) == course_filter]
    if priority_filter:
        filtered = [r for r in filtered if r["priority"] == priority_filter]
    if search and search.strip():
        q = search.strip().lower()
        filtered = [
            r for r in filtered
            if q in (r.get("title") or "").lower()
            or q in (r.get("course_code") or "").lower()
            or q in (r.get("course_name") or "").lower()
            or q in (r.get("notes") or "").lower()
        ]

    # Multi-way sorting
    prio_rank = {"high": 0, "medium": 1, "low": 2}
    stat_rank = {"in_progress": 0, "todo": 1, "completed": 2}
    if sort_by == "priority":
        filtered.sort(key=lambda r: (prio_rank.get(r["priority"], 3), r.get("due_date") or "9999-99-99"))
    elif sort_by == "class":
        filtered.sort(key=lambda r: (r["course_code"].lower(), r.get("due_date") or "9999-99-99"))
    elif sort_by == "type":
        filtered.sort(key=lambda r: (r["assignment_type"], r.get("due_date") or "9999-99-99"))
    elif sort_by == "status":
        filtered.sort(key=lambda r: (stat_rank.get(r["status"], 3), r.get("due_date") or "9999-99-99"))
    elif sort_by == "title":
        filtered.sort(key=lambda r: (r.get("title") or "").lower())
    else:  # due_date
        filtered.sort(key=lambda r: (r["status"] == "completed", r.get("due_date") or "9999-99-99", prio_rank.get(r["priority"], 3)))

    return {
        "assignments": filtered,
        "courses": courses,
        "class_stats": class_stats,
        "summary": {
            "total": total_count,
            "open": total_count - completed_count,
            "completed": completed_count,
            "completion_pct": round(completed_count / max(1, total_count) * 100.0, 1) if total_count else 0.0,
            "overdue": overdue_count,
            "due_today": due_today_count,
            "due_this_week": due_week_count,
        },
    }


def compute_work_schedule(conn: sqlite3.Connection, job_id: int | None = None) -> dict[str, Any]:
    today = dt.date.today()
    this_monday = _monday_of(today)
    this_sunday = this_monday + dt.timedelta(days=6)
    two_weeks_end = today + dt.timedelta(days=13)
    month_start = dt.date(today.year, today.month, 1)
    month_end = _add_months(month_start, 1) - dt.timedelta(days=1)

    jobs = [dict(r) for r in conn.execute("SELECT * FROM jobs ORDER BY is_active DESC, id ASC").fetchall()]
    job_map = {j["id"]: j for j in jobs}

    all_shifts = [dict(r) for r in conn.execute("SELECT * FROM work_shifts ORDER BY date ASC, start_time ASC, id ASC").fetchall()]
    shifts = [s for s in all_shifts if s.get("job_id") == job_id] if job_id else all_shifts

    try:
        all_to = [dict(r) for r in conn.execute("SELECT * FROM work_time_off ORDER BY start_date DESC, id DESC").fetchall()]
    except Exception:
        all_to = []
    time_off = [t for t in all_to if t.get("job_id") in (None, "", job_id)] if job_id else all_to
    for to in time_off:
        tj = job_map.get(to.get("job_id"))
        to["job_name"] = tj["name"] if tj else (to.get("job_name") or "All Jobs")
        to["job_color"] = tj["color"] if tj else "#f59e0b"
        trate = _safe_float(to.get("hourly_rate")) or (_safe_float(tj["hourly_rate"]) if tj else 0.0)
        to["hourly_rate"] = trate
        to["est_pay"] = round(_safe_float(to.get("paid_hours")) * trate, 2)
        try:
            d0 = _parse_date(to["start_date"])
            d1 = _parse_date(to["end_date"])
            to["days"] = max(1, (d1 - d0).days + 1)
        except Exception:
            to["days"] = 1

    def _find_time_off(sh_date: str, sh_job_id: Any) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        approved_match = pending_match = None
        for to in time_off:
            if to.get("job_id") and sh_job_id and int(to["job_id"]) != int(sh_job_id):
                continue
            if to["start_date"] <= sh_date <= to["end_date"]:
                if to["status"] == "approved" and approved_match is None:
                    approved_match = to
                elif to["status"] == "pending" and pending_match is None:
                    pending_match = to
        return approved_match, pending_match

    week_hrs = week_pay = 0.0
    biweek_hrs = biweek_pay = 0.0
    month_hrs = month_pay = 0.0
    completed_cnt = scheduled_cnt = overridden_cnt = 0

    for s in shifts:
        j = job_map.get(s.get("job_id"))
        rate = _safe_float(s.get("hourly_rate")) or (_safe_float(j["hourly_rate"]) if j else 0.0)
        hrs = _calc_shift_hours(s["start_time"], s["end_time"], int(s.get("unpaid_break_mins") or 0), s.get("hours_override"))
        est_gross = round(hrs * rate, 2)
        est_net = round(est_gross * 0.785, 2)
        s["job_name"] = j["name"] if j else (s.get("job_name") or "Work Shift")
        s["job_color"] = j["color"] if j else "#3b82f6"
        s["hourly_rate"] = rate
        s["hours"] = hrs
        s["est_gross"] = est_gross
        s["est_net"] = est_net
        sd = _parse_date(s["date"])
        s["day_name"] = sd.strftime("%a")
        s["is_past"] = sd < today

        approved_to, pending_to = _find_time_off(s["date"], s.get("job_id"))
        s["time_off_override"] = approved_to
        s["time_off_pending"] = pending_to
        s["overridden_by_time_off"] = bool(approved_to)

        if s["status"] == "called_off" or approved_to:
            if approved_to:
                overridden_cnt += 1
            continue
        if s["status"] == "completed":
            completed_cnt += 1
        else:
            scheduled_cnt += 1

        if this_monday <= sd <= this_sunday:
            week_hrs += hrs
            week_pay += est_gross
        if today <= sd <= two_weeks_end:
            biweek_hrs += hrs
            biweek_pay += est_gross
        if month_start <= sd <= month_end:
            month_hrs += hrs
            month_pay += est_gross

    # Add approved paid time off (PTO / paid sick) into period totals
    pto_hours_total = pto_pay_total = 0.0
    approved_days = pending_cnt = approved_cnt = declined_cnt = 0
    for to in time_off:
        st = to.get("status", "pending")
        if st == "approved":
            approved_cnt += 1
            approved_days += int(to.get("days") or 1)
            ph = _safe_float(to.get("paid_hours"))
            pp = _safe_float(to.get("est_pay"))
            pto_hours_total += ph
            pto_pay_total += pp
            if ph > 0 or pp > 0:
                d0 = _parse_date(to["start_date"])
                if this_monday <= d0 <= this_sunday:
                    week_hrs += ph
                    week_pay += pp
                if today <= d0 <= two_weeks_end:
                    biweek_hrs += ph
                    biweek_pay += pp
                if month_start <= d0 <= month_end:
                    month_hrs += ph
                    month_pay += pp
        elif st == "pending":
            pending_cnt += 1
        elif st == "declined":
            declined_cnt += 1

    return {
        "shifts": shifts,
        "jobs": jobs,
        "time_off": time_off,
        "time_off_summary": {
            "pending": pending_cnt,
            "approved": approved_cnt,
            "declined": declined_cnt,
            "approved_days": approved_days,
            "overridden_shifts": overridden_cnt,
            "pto_hours": round(pto_hours_total, 1),
            "pto_pay": round(pto_pay_total, 2),
        },
        "summary": {
            "this_week_hours": round(week_hrs, 1),
            "this_week_gross": round(week_pay, 2),
            "this_week_net_est": round(week_pay * 0.785, 2),
            "next_14d_hours": round(biweek_hrs, 1),
            "next_14d_gross": round(biweek_pay, 2),
            "next_14d_net_est": round(biweek_pay * 0.785, 2),
            "this_month_hours": round(month_hrs, 1),
            "this_month_gross": round(month_pay, 2),
            "scheduled_count": scheduled_cnt,
            "completed_count": completed_cnt,
            "overridden_count": overridden_cnt,
        },
    }


def compute_calendar(conn: sqlite3.Connection, year: int | None = None, month: int | None = None) -> dict[str, Any]:
    import calendar as cal_mod

    today = dt.date.today()
    yr = year or today.year
    mo = month or today.month
    if mo < 1:
        yr -= 1
        mo = 12
    elif mo > 12:
        yr += 1
        mo = 1

    last_day = cal_mod.monthrange(yr, mo)[1]
    start_s = f"{yr:04d}-{mo:02d}-01"
    end_s = f"{yr:04d}-{mo:02d}-{last_day:02d}"
    month_start_d = dt.date(yr, mo, 1)
    month_end_d = dt.date(yr, mo, last_day)

    events: list[dict[str, Any]] = []
    cashflow_events: list[dict[str, Any]] = []

    settings = get_settings(conn)

    def _disabled_set() -> set[str]:
        raw = settings.get("disabled_sections") or ""
        return {x.strip() for x in raw.split(",") if x.strip()}

    disabled = _disabled_set()

    def _add(
        date_s: str | None,
        kind: str,
        title: str,
        color: str,
        subtitle: str = "",
        nav: str = "overview",
        amount: float | None = None,
        start_time: str = "",
        end_time: str = "",
        src: str | None = None,
    ):
        if not date_s:
            return
        nav_check = "work_schedule" if nav == "schedule_work" else nav
        if nav_check in disabled:
            return
        ds = str(date_s)[:10]
        if start_s <= ds <= end_s:
            ev = {
                "date": ds,
                "kind": kind,
                "title": title,
                "color": color,
                "subtitle": subtitle,
                "nav": nav,
                "amount": amount,
                "start_time": (start_time or "").strip(),
                "end_time": (end_time or "").strip(),
            }
            # Cash-flow math must not change when a layer is merely hidden from the Calendar
            if kind in ("payday", "shift", "bill", "subscription"):
                cashflow_events.append(ev)
            # Integrations hub: per-source Calendar toggles (Settings -> Integrations)
            visible = integration_on(settings, "calendar", src) if src else kind_on(settings, "calendar", kind)
            if visible:
                events.append(ev)

    # 1. Work shifts (respecting Approved Time Off overrides)
    _ws = compute_work_schedule(conn)
    for s in _ws["shifts"]:
        if s["status"] == "called_off" or s.get("overridden_by_time_off"):
            continue
        pend_note = " • Time Off Pending" if s.get("time_off_pending") else ""
        _add(
            s["date"], "shift", f"{s['job_name']} ({s['hours']:.1f}h){' ?' if s.get('time_off_pending') else ''}", s["job_color"],
            f"{s['start_time']}–{s['end_time']} • Est ${s['est_gross']:.0f}{pend_note}",
            "schedule_work", s["est_gross"], s.get("start_time") or "", s.get("end_time") or "",
        )
    for to in _ws.get("time_off") or []:
        if to["status"] not in ("approved", "pending"):
            continue
        d_cur = max(_parse_date(to["start_date"]), month_start_d)
        d_end = min(_parse_date(to["end_date"]), month_end_d)
        col = "#22c55e" if to["status"] == "approved" else "#f59e0b"
        while d_cur <= d_end:
            is_first = d_cur == _parse_date(to["start_date"])
            amt = _safe_float(to.get("est_pay")) if (to["status"] == "approved" and is_first) else None
            _add(
                d_cur.isoformat(), "shift",
                f"🌴 {to['time_off_type']} ({to['status'].title()}) — {to['job_name']}",
                col,
                f"Overrides scheduled shifts" + (f" • PTO ${to['est_pay']:,.0f}" if amt else ""),
                "schedule_work", amt,
            )
            d_cur += dt.timedelta(days=1)

    # 2. Paystubs / paydays
    for r in conn.execute("SELECT employer, pay_date, net_pay FROM paystubs WHERE pay_date BETWEEN ? AND ?", (start_s, end_s)).fetchall():
        _add(r["pay_date"], "payday", f"Payday — {r['employer']}", "#00c805", f"Net ${float(r['net_pay'] or 0):,.2f}", "paystubs", float(r["net_pay"] or 0))

    # 3. Bills, Pay in 4s & Debt Due Dates
    try:
        from .subscriptions import load_due_overrides as _load_due_ovs_cal
        _due_ovs_cal = _load_due_ovs_cal(conn)
    except Exception:
        _due_ovs_cal = {}
    for a in conn.execute("SELECT id, name, institution, type, balance, monthly_payment, due_day, next_due_date, mask, COALESCE(payment_match_code, '') AS payment_match_code FROM accounts WHERE is_active = 1").fetchall():
        if float(a["balance"] or 0) <= 0:
            continue
        _ov_cal = _acc_due_override(conn, dict(a), _due_ovs_cal) if a["type"] in ("credit_card", "car_loan", "student_loan", "loan") else None
        if _ov_cal:
            if f"{_ov_cal.year:04d}-{_ov_cal.month:02d}" == f"{yr:04d}-{mo:02d}":
                _add(_ov_cal.isoformat(), "bill", f"Bill: {a['name']}", "#ff5000", f"~${float(a['monthly_payment'] or 0):,.2f}/mo (date set by you)", "accounts", float(a["monthly_payment"] or 0))
                continue
            # override falls in another month: that month's normal bill is replaced only when it is the same month, so keep the usual rule
        if a["type"] == "pay_in_4" and a["next_due_date"]:
            _add(a["next_due_date"], "bill", f"Pay in 4: {a['name']}", "#ff5000", f"Due ~${float(a['monthly_payment'] or 0):,.2f}", "accounts", float(a["monthly_payment"] or 0))
        elif a["type"] in ("credit_card", "car_loan", "student_loan", "loan") and a["due_day"]:
            d_num = min(int(a["due_day"]), last_day)
            _add(f"{yr:04d}-{mo:02d}-{d_num:02d}", "bill", f"Bill: {a['name']}", "#ff5000", f"~${float(a['monthly_payment'] or 0):,.2f}/mo", "accounts", float(a["monthly_payment"] or 0))

    # 4. Assignments
    for r in conn.execute("SELECT title, course_label, priority, due_date, due_time, status FROM assignments WHERE due_date BETWEEN ? AND ?", (start_s, end_s)).fetchall():
        if r["status"] == "completed":
            continue
        _add(r["due_date"], "assignment", f"{r['course_label'] or 'Class'}: {r['title']}", "#a78bfa", f"{r['priority']} priority {r['due_time'] or ''}".strip(), "assignments")

    # 5. Appointments (live inside Calendar — never hide behind legacy 'schedule' key)
    for r in conn.execute("SELECT title, date, time, location, status FROM appointments WHERE date BETWEEN ? AND ?", (start_s, end_s)).fetchall():
        if r["status"] == "cancelled":
            continue
        ap_t = (r["time"] or "").strip()
        _add(r["date"], "appointment", r["title"], "#14b8a6", f"{ap_t} {r['location'] or ''}".strip(), "calendar", None, ap_t, "")

    # 5b. Native Reminders with a due date (toggle: Settings -> cal_show_reminders, default on)
    if kind_on(settings, "calendar", "reminder"):
        for r in conn.execute(
            """SELECT r.title, r.due_date, r.due_time, r.priority, r.is_flagged, r.is_completed,
                      COALESCE(l.name, 'Inbox') AS list_name, COALESCE(l.color_hex, '#0a84ff') AS color_hex
               FROM reminders r LEFT JOIN reminder_lists l ON l.id = r.list_id
               WHERE r.due_date BETWEEN ? AND ? AND r.is_completed = 0""",
            (start_s, end_s),
        ).fetchall():
            rt = (r["due_time"] or "").strip()
            flag = "⚑ " if r["is_flagged"] else ""
            _add(r["due_date"], "reminder", f"{flag}{r['title']}", r["color_hex"], str(r["list_name"]), "reminders", None, rt, "")

    # 5c. Bank transactions on their date (toggle: Integrations -> Calendar -> Bank transactions)
    if kind_on(settings, "calendar", "transaction") and "transactions" not in disabled:
        for t in conn.execute(
            """SELECT date, merchant, description, amount, type, category FROM transactions
               WHERE date BETWEEN ? AND ? AND type != 'transfer' ORDER BY date ASC, id ASC LIMIT 600""",
            (start_s, end_s),
        ).fetchall():
            amt = float(t["amount"] or 0.0)
            signed = amt if t["type"] == "income" else -abs(amt)
            _add(
                t["date"], "transaction", (t["merchant"] or t["description"] or "Transaction"),
                "#00c805" if signed > 0 else "#94a3b8",
                f"{'+' if signed > 0 else '-'}${abs(amt):,.2f}" + (f" • {t['category']}" if t["category"] else ""),
                "transactions", None,
            )

    # 6. Recurring Upkeep (live inside Vehicles & Upkeep — never hide behind legacy 'schedule' key)
    for u in compute_schedule(conn)["upkeep"]:
        _add(u["next_due_date"], "upkeep", u["title"], "#f5b942", f"{u['interval_label']} ({u['status']})", "vehicles")

    # 7. School semester start & tuition due dates + recurring class meetings
    for r in conn.execute("SELECT name, start_date, payment_due_date FROM school_semesters").fetchall():
        _add(r["start_date"], "school", f"Starts: {r['name']}", "#3b82f6", "Semester start", "school")
        _add(r["payment_due_date"], "school", f"Tuition Due: {r['name']}", "#ff5000", "Payment deadline", "school")

    import re as _re
    _DOW_MAP = {"mon": 0, "mo": 0, "monday": 0, "tue": 1, "tu": 1, "tues": 1, "tuesday": 1, "wed": 2, "we": 2, "wednesday": 2, "thu": 3, "th": 3, "thur": 3, "thurs": 3, "thursday": 3, "fri": 4, "fr": 4, "friday": 4, "sat": 5, "sa": 5, "saturday": 5, "sun": 6, "su": 6, "sunday": 6}
    def _to_24h(t_raw: str, fallback_meridiem: str = "") -> str:
        ts = (t_raw or "").strip().upper()
        m24 = _re.match(r"^(\d{1,2}):(\d{2})$", ts)
        if m24:
            hh = int(m24.group(1))
            mm = m24.group(2)
            if fallback_meridiem == "PM" and 1 <= hh < 12:
                hh += 12
            elif fallback_meridiem == "AM" and hh == 12:
                hh = 0
            return f"{hh:02d}:{mm}"
        m12 = _re.match(r"^(\d{1,2})(?::(\d{2}))?\s*(AM|PM)$", ts)
        if m12:
            hh = int(m12.group(1))
            mm = int(m12.group(2) or 0)
            if m12.group(3) == "PM" and hh < 12:
                hh += 12
            if m12.group(3) == "AM" and hh == 12:
                hh = 0
            return f"{hh:02d}:{mm:02d}"
        if fallback_meridiem:
            m_bare = _re.match(r"^(\d{1,2})(?::(\d{2}))?$", ts)
            if m_bare:
                hh = int(m_bare.group(1))
                mm = int(m_bare.group(2) or 0)
                if fallback_meridiem == "PM" and hh < 12:
                    hh += 12
                elif fallback_meridiem == "AM" and hh == 12:
                    hh = 0
                return f"{hh:02d}:{mm:02d}"
        return ""

    def _fmt_12h(hhmm: str) -> str:
        if not hhmm or ":" not in hhmm:
            return ""
        try:
            hh, mm = [int(x) for x in hhmm.split(":", 1)]
            suf = "PM" if hh >= 12 else "AM"
            h12 = hh % 12 or 12
            return f"{h12}:{mm:02d} {suf}"
        except Exception:
            return hhmm

    try:
        course_rows = conn.execute(
            """SELECT c.code, c.name, c.meeting_days, c.start_time, c.end_time, c.room, c.instructor, c.is_online, c.notes,
                      s.start_date AS sem_start, s.end_date AS sem_end, s.status AS sem_status
               FROM school_courses c
               LEFT JOIN school_semesters s ON s.id = c.semester_id"""
        ).fetchall()
    except Exception:
        course_rows = []
    for cr in course_rows:
        if int(cr["is_online"] or 0) == 1:
            continue
        days_set: set[int] = set()
        st_24 = _to_24h(str(cr["start_time"] or ""))
        en_24 = _to_24h(str(cr["end_time"] or ""))
        raw_days = str(cr["meeting_days"] or "").strip()
        if raw_days:
            for tok in _re.split(r"[\s,/|]+", raw_days):
                dk = tok.strip().lower()
                if dk in _DOW_MAP:
                    days_set.add(_DOW_MAP[dk])
        elif cr["notes"]:
            # Fallback: parse legacy "Schedule: MWF 10:00 AM" / "TR 1:30–2:45 PM"
            ms = _re.search(r"Schedule\s*:\s*([^\n]+)", str(cr["notes"]), _re.I)
            if ms:
                stxt = ms.group(1)
                if not _re.search(r"\bonline\b|\basync\b", stxt, _re.I):
                    m_tok = _re.match(r"^\s*([A-Za-z/, ]+?)(?:\s+(\d{1,2}(?::\d{2})?\s*(?:AM|PM)?)(?:\s*[-–to]+\s*(\d{1,2}(?::\d{2})?\s*(?:AM|PM)?))?)?$", stxt.strip(), _re.I)
                    if m_tok:
                        code_blk = m_tok.group(1).strip()
                        if _re.fullmatch(r"[MTWRFSUmtwrfsu]+", code_blk):
                            char_map = {"M": 0, "T": 1, "W": 2, "R": 3, "F": 4, "S": 5, "U": 6}
                            for ch in code_blk.upper():
                                if ch in char_map:
                                    days_set.add(char_map[ch])
                        else:
                            for tok in _re.split(r"[\s,/]+", code_blk):
                                dk = tok.lower()
                                if dk in _DOW_MAP:
                                    days_set.add(_DOW_MAP[dk])
                        end_raw = m_tok.group(3) or ""
                        end_mer = _re.search(r"(AM|PM)", end_raw, _re.I)
                        fb_mer = end_mer.group(1).upper() if end_mer else ""
                        if not st_24 and m_tok.group(2):
                            st_24 = _to_24h(m_tok.group(2), fb_mer)
                        if not en_24 and end_raw:
                            en_24 = _to_24h(end_raw)
        if not days_set:
            continue
        sem_st = _parse_date(cr["sem_start"]) if cr["sem_start"] else None
        sem_en = _parse_date(cr["sem_end"]) if cr["sem_end"] else None
        if not sem_st and (cr["sem_status"] or "").lower() not in ("active", "planned", "in_progress"):
            continue
        span_lo = max(_parse_date(start_s), sem_st) if sem_st else _parse_date(start_s)
        span_hi = min(_parse_date(end_s), sem_en) if sem_en else _parse_date(end_s)
        c_title = f"📚 {cr['code'] or cr['name']}"
        time_lbl = _fmt_12h(st_24)
        if time_lbl and en_24:
            time_lbl = f"{time_lbl}–{_fmt_12h(en_24)}"
        sub_parts = [p for p in [time_lbl, str(cr["room"] or "").strip(), str(cr["name"] if cr["code"] else "").strip()] if p]
        sub_txt = " • ".join(sub_parts)
        d_it = span_lo
        while d_it <= span_hi:
            if d_it.weekday() in days_set:
                _add(d_it.isoformat(), "school", c_title, "#3b82f6", sub_txt, "school", None, st_24, en_24)
            d_it += dt.timedelta(days=1)

    # 8. Vehicle registration & inspection dates
    for r in conn.execute("SELECT name, registration_due, inspection_due FROM vehicles").fetchall():
        _add(r["registration_due"], "vehicle", f"{r['name']} Reg. Due", "#f5b942", "Vehicle registration", "vehicles")
        if r["inspection_due"] and r["inspection_due"] != r["registration_due"]:
            _add(r["inspection_due"], "vehicle", f"{r['name']} Inspection", "#f5b942", "Vehicle inspection", "vehicles")

    # 9. Goals target dates
    for r in conn.execute("SELECT name, target_date, target_amount, current_amount, icon FROM goals WHERE target_date BETWEEN ? AND ?", (start_s, end_s)).fetchall():
        _add(r["target_date"], "goal", f"{r['icon']} Goal: {r['name']}", "#00c805", f"${float(r['current_amount']):,.0f} / ${float(r['target_amount']):,.0f}", "goals")

    # 10. Disc Golf rounds
    for r in conn.execute("SELECT date, course_name, layout FROM disc_golf_rounds WHERE date BETWEEN ? AND ?", (start_s, end_s)).fetchall():
        _add(r["date"], "disc_golf", f"Disc Golf: {r['course_name']}", "#a78bfa", r["layout"] or "", "disc_golf")

    # 11. Wellness workouts
    for r in conn.execute("SELECT date, title, duration_mins FROM wellness_workouts WHERE date BETWEEN ? AND ?", (start_s, end_s)).fetchall():
        _add(r["date"], "wellness", f"Workout: {r['title']}", "#14b8a6", f"{r['duration_mins']} min", "wellness")

    # 12. Runs
    month_run_miles = 0.0
    for r in conn.execute("SELECT date, title, distance_mi, duration_sec FROM runs WHERE date BETWEEN ? AND ?", (start_s, end_s)).fetchall():
        dm = float(r["distance_mi"] or 0)
        month_run_miles += dm
        ds = int(r["duration_sec"] or 0)
        pace_s = int(round(ds / dm)) if dm > 0 and ds > 0 else 0
        sub = f"{dm:.2f} mi • {pace_s // 60}:{pace_s % 60:02d}/mi" if pace_s else f"{dm:.2f} mi"
        _add(r["date"], "running", f"Run: {r['title']}", "#ff5000", sub, "running")

    # 13. Subscriptions, Auto-Renewals & Recurring Bills (projected inside viewed month)
    if "subscriptions" not in disabled:
        for sb in conn.execute(
            "SELECT name, amount, split_count, charge_mode, frequency, custom_days, next_due_date, auto_deduct, status, color_hex FROM subscriptions WHERE status IN ('active', 'trial')"
        ).fetchall():
            nd = _parse_date(sb["next_due_date"])
            freq = sb["frequency"] or "monthly"
            cdays = int(sb["custom_days"] or 30)
            eff_amt = float(sb["amount"] or 0) / max(1, int(sb["split_count"] or 1)) if sb["charge_mode"] == "share" else float(sb["amount"] or 0)
            # Walk forward up to 36 steps from next_due_date (or if far ahead, check directly)
            cursor_d = nd
            steps = 0
            while cursor_d <= month_end_d and steps < 36:
                if cursor_d >= month_start_d:
                    tag = "Auto-Pay" if sb["auto_deduct"] else "Manual"
                    _add(cursor_d.isoformat(), "subscription", f"{sb['name']}", sb["color_hex"] or "#ec4899", f"${eff_amt:,.2f} • {tag}", "subscriptions", eff_amt)
                cursor_d = advance_due_date(cursor_d, freq, cdays)
                steps += 1

    # 14. Credit Score Check-ins
    if "credit" not in disabled:
        for r in conn.execute("SELECT date, bureau, score FROM credit_scores WHERE date BETWEEN ? AND ?", (start_s, end_s)).fetchall():
            _add(r["date"], "credit", f"Credit ({r['bureau'].title()}): {r['score']}", "#38bdf8", "Score snapshot", "credit")

    # 15. External Synced Calendars (iCloud, Google, Outlook, Canvas, .ics)
    feeds = [dict(r) for r in conn.execute("SELECT * FROM calendar_feeds ORDER BY name ASC").fetchall()]
    enabled_feed_ids = {f["id"]: f for f in feeds if f.get("is_enabled")}
    if enabled_feed_ids:
        placeholders = ",".join("?" * len(enabled_feed_ids))
        ext_rows = conn.execute(
            f"""SELECT * FROM external_events
            WHERE feed_id IN ({placeholders})
              AND ((start_date BETWEEN ? AND ?) OR (end_date BETWEEN ? AND ?))
            ORDER BY start_date ASC, start_time ASC""",
            (*enabled_feed_ids.keys(), start_s, end_s, start_s, end_s),
        ).fetchall()
        for er in ext_rows:
            finfo = enabled_feed_ids.get(er["feed_id"], {})
            d_cur = max(month_start_d, _parse_date(er["start_date"]))
            d_end = min(month_end_d, _parse_date(er["end_date"] or er["start_date"]))
            sub_parts = [finfo.get("name") or (er["provider"] or "iCal").title()]
            if er["start_time"]:
                sub_parts.append(er["start_time"] + (f"–{er['end_time']}" if er["end_time"] else ""))
            if er["location"]:
                sub_parts.append(er["location"])
            span_guard = 0
            while d_cur <= d_end and span_guard < 32:
                ev_st = "" if er["is_all_day"] else (er["start_time"] or "")
                ev_et = "" if er["is_all_day"] else (er["end_time"] or "")
                _add(d_cur.isoformat(), "external", er["title"], er["color_hex"] or finfo.get("color_hex") or "#38bdf8", " • ".join(sub_parts), "calendar", None, ev_st, ev_et)
                d_cur += dt.timedelta(days=1)
                span_guard += 1

    # Annual December 31st Spark odometer photo reminder
    if "spark" not in disabled:
        done_yr = str(settings.get("spark_odo_reminder_done_year") or "").strip()
        if mo == 12:
            ds_dec31 = f"{yr:04d}-12-31"
            sub_txt = f"Recorded for {yr} ✓" if done_yr == str(yr) else "Annual tax mileage proof — snap odometer photo"
            _add(ds_dec31, "upkeep", "📸 Spark: Odometer Photo", "#f5b942", sub_txt, "spark", None, "", "", "spark_odo")

    # Contact lenses: replacement date, run-out date, and out/low reorder warnings
    if "wellness" not in disabled:
        cl = _contact_lens_alerts(settings, today)
        if cl["enabled"]:
            if cl["last_day"] and cl["last_day"].startswith(f"{yr:04d}-{mo:02d}"):
                col_ld = "#ef4444" if cl["due_level"] in ("overdue", "due") else "#38bdf8"
                _add(cl["last_day"], "upkeep", "👁 Replace Contact Lenses", col_ld, f"{cl['cycle']}-day pair ends", "wellness", None, "", "", "contact_lenses")
            if cl["due_level"] == "overdue" and today.year == yr and today.month == mo:
                _add(today.isoformat(), "upkeep", f"👁 Contacts Overdue ({abs(cl['days_left'])}d)", "#ef4444", f"Replace now • ended {cl['last_day']}", "wellness", None, "", "", "contact_lenses")
            if cl["stock_level"] == "out" and today.year == yr and today.month == mo:
                _add(today.isoformat(), "upkeep", f"👁 {cl['stock_summary']} — Reorder", "#ef4444", "0 usable pairs remaining", "wellness", None, "", "", "contact_lenses")
            elif cl["stock_level"] == "low" and today.year == yr and today.month == mo:
                _add(today.isoformat(), "upkeep", f"👁 Low Contacts ({cl['pairs_left']} left)", "#f59e0b", f"Runs out ~{cl['run_out_date']}" if cl["run_out_date"] else "Order soon", "wellness", None, "", "", "contact_lenses")
            if cl["run_out_date"] and cl["stock_level"] not in ("out", "untracked") and cl["run_out_date"].startswith(f"{yr:04d}-{mo:02d}"):
                _add(cl["run_out_date"], "upkeep", "👁 Contacts Supply Runs Out", "#f59e0b", f"Est. last day of {cl['stock_summary']}", "wellness", None, "", "", "contact_lenses")

    # Upcoming 30-day agenda (all enabled sources including synced calendars)
    agenda_end_s = (today + dt.timedelta(days=30)).isoformat()
    agenda_items: list[dict[str, Any]] = []
    for ev in events:
        if today.isoformat() <= ev["date"] <= agenda_end_s:
            agenda_items.append(ev)
    if enabled_feed_ids and month_end_d.isoformat() < agenda_end_s:
        placeholders = ",".join("?" * len(enabled_feed_ids))
        for er in conn.execute(
            f"SELECT * FROM external_events WHERE feed_id IN ({placeholders}) AND start_date > ? AND start_date <= ? ORDER BY start_date ASC, start_time ASC",
            (*enabled_feed_ids.keys(), month_end_d.isoformat(), agenda_end_s),
        ).fetchall():
            finfo = enabled_feed_ids.get(er["feed_id"], {})
            sub = (finfo.get("name") or (er["provider"] or "iCal").title()) + (f" • {er['start_time']}" if er["start_time"] else "")
            agenda_items.append({"date": er["start_date"], "kind": "external", "title": er["title"], "color": er["color_hex"] or "#38bdf8", "subtitle": sub, "nav": "calendar"})
    agenda_items.sort(key=lambda e: (e["date"], e["kind"], e["title"]))

    events.sort(key=lambda e: (e["date"], e["kind"], e["title"]))

    by_day: dict[str, list[dict[str, Any]]] = defaultdict(list)
    counts_by_kind: dict[str, int] = defaultdict(int)
    for ev in events:
        by_day[ev["date"]].append(ev)
        counts_by_kind[ev["kind"]] += 1
    cf_by_day: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for ev in cashflow_events:
        cf_by_day[ev["date"]].append(ev)

    # Read-only Daily Cash Flow & Projected Checking Balance overlay
    chk_row = conn.execute("SELECT COALESCE(SUM(balance), 0) FROM accounts WHERE is_active = 1 AND type = 'checking'").fetchone()
    checking_balance = round(float(chk_row[0] or 0.0), 2)
    if checking_balance == 0.0:
        cash_cnt = conn.execute("SELECT COUNT(*) FROM accounts WHERE is_active = 1 AND type = 'checking'").fetchone()[0]
        if cash_cnt == 0:
            c_row = conn.execute("SELECT COALESCE(SUM(balance), 0) FROM accounts WHERE is_active = 1 AND type = 'cash'").fetchone()
            checking_balance = round(float(c_row[0] or 0.0), 2)

    daily_cashflow: dict[str, dict[str, float]] = {}
    running_bal = checking_balance
    today_s = today.isoformat()
    shift_est_total = 0.0
    payday_net_total = 0.0
    bills_total = 0.0
    subs_total = 0.0

    for d_num in range(1, last_day + 1):
        ds = f"{yr:04d}-{mo:02d}-{d_num:02d}"
        in_d = 0.0
        out_d = 0.0
        for ev in cf_by_day.get(ds, []):
            amt = float(ev.get("amount") or 0.0)
            if amt <= 0:
                continue
            if ev["kind"] == "payday":
                in_d += amt
                payday_net_total += amt
            elif ev["kind"] == "shift":
                in_d += amt
                shift_est_total += amt
            elif ev["kind"] == "bill":
                out_d += amt
                bills_total += amt
            elif ev["kind"] == "subscription":
                out_d += amt
                subs_total += amt
        net_d = round(in_d - out_d, 2)
        if ds >= today_s:
            running_bal = round(running_bal + net_d, 2)
            proj_b = running_bal
        else:
            proj_b = checking_balance
        daily_cashflow[ds] = {
            "inflow": round(in_d, 2),
            "outflow": round(out_d, 2),
            "net": net_d,
            "projected_balance": proj_b,
        }

    rollup = {
        "shift_est": round(shift_est_total, 2),
        "payday_net": round(payday_net_total, 2),
        "income_total": round(shift_est_total + payday_net_total, 2),
        "bills_total": round(bills_total, 2),
        "subs_total": round(subs_total, 2),
        "bills_subs_total": round(bills_total + subs_total, 2),
        "assignments_count": counts_by_kind.get("assignment", 0),
        "runs_count": counts_by_kind.get("running", 0),
        "workouts_count": counts_by_kind.get("wellness", 0),
        "runs_workouts_count": counts_by_kind.get("running", 0) + counts_by_kind.get("wellness", 0),
        "run_miles": round(month_run_miles, 1),
    }

    return {
        "year": yr,
        "month": mo,
        "month_name": cal_mod.month_name[mo],
        "first_weekday": (cal_mod.monthrange(yr, mo)[0] + 1) % 7,  # 0=Sun..6=Sat
        "days_in_month": last_day,
        "today": today_s,
        "events": events,
        "agenda": agenda_items[:120],
        "feeds": feeds,
        "by_day": dict(by_day),
        "counts_by_kind": dict(counts_by_kind),
        "checking_balance": checking_balance,
        "daily_cashflow": daily_cashflow,
        "rollup": rollup,
        "total_events": len(events),
    }


def my_day_top_items(md: dict[str, Any], n: int = 3) -> list[dict[str, Any]]:
    """The few most pressing items from a My Day payload (overdue first), for compact 'Today' strips."""
    items: list[dict[str, Any]] = []
    for r in md.get("reminders_due") or []:
        items.append({"icon": "☑", "title": r.get("title"), "overdue": bool(r.get("overdue")), "nav": "reminders"})
    for b in md.get("bills_due") or []:
        items.append({"icon": "💳", "title": b.get("title"), "overdue": bool(b.get("overdue")), "nav": "accounts"})
    for a in md.get("assignments_due") or []:
        items.append({"icon": "📝", "title": a.get("title"), "overdue": bool(a.get("is_overdue")), "nav": "assignments"})
    for sh in md.get("shifts_today") or []:
        items.append({"icon": "💼", "title": f"{sh.get('job_name')} {sh.get('start_time')}", "overdue": False, "nav": "work_schedule"})
    for ap in md.get("appointments") or []:
        items.append({"icon": "📅", "title": ap.get("title"), "overdue": False, "nav": "calendar"})
    for u in md.get("upkeep_due") or []:
        items.append({"icon": "🧹", "title": u.get("title"), "overdue": u.get("status") == "overdue", "nav": "vehicles"})
    items.sort(key=lambda i: not i["overdue"])  # stable: overdue first, then the order above
    return items[:n]


def compute_complete_overview(conn: sqlite3.Connection, range_key: str = "3M") -> dict[str, Any]:
    """Master hub combining every enabled section across finance, work, school & life."""
    settings = get_settings(conn)
    disabled = {x.strip() for x in (settings.get("disabled_sections") or "").split(",") if x.strip()}
    today = dt.date.today()

    dash = compute_dashboard(conn, range_key)
    out: dict[str, Any] = {
        "today": today.isoformat(),
        "disabled_sections": sorted(disabled),
        "range": range_key,
        "finance": {
            "net_worth": dash["net_worth"],
            "totals": dash["totals"],
            "current_week": dash["current_week"],
            "upcoming_bills": dash["upcoming_bills"],
            "spark_summary": dash["spark_summary"] if "spark" not in disabled else None,
            "tax_snapshot": dash["tax_snapshot"] if "taxes" not in disabled else None,
            "ira_summary": dash["ira_summary"] if "investments" not in disabled else None,
            "insights": dash["insights"][:4],
        },
        "goals": compute_goals(conn) if "goals" not in disabled else None,
        "school": None,
        "assignments": None,
        "work_schedule": None,
        "vehicles": None,
        "schedule": None,
        "notes": None,
        "disc_golf": None,
        "wellness": None,
        "running": None,
        "subscriptions": None,
        "credit": None,
        "my_day": None,
        "daily_checkin": None,
    }

    if "school" not in disabled:
        sc = compute_school(conn)
        out["school"] = {
            "summary": sc["summary"],
            "active_semesters": [
                {
                    "id": s["id"],
                    "name": s["name"],
                    "status": s["status"],
                    "total_cost": s["total_cost"],
                    "free_aid": s["free_aid"],
                    "remaining_gap": s["remaining_gap"],
                    "credits": s["course_credits"] or s["credits"],
                    "gpa": s["semester_gpa"],
                }
                for s in sc["semesters"]
                if s["status"] in ("in_progress", "enrolled", "planned")
            ][:3],
        }

    if "assignments" not in disabled:
        asg = compute_assignments(conn, sort_by="due_date", status_filter="active")
        out["assignments"] = {
            "summary": asg["summary"],
            "upcoming": asg["assignments"][:6],
        }

    if "work_schedule" not in disabled:
        ws = compute_work_schedule(conn)
        end_7d = (today + dt.timedelta(days=7)).isoformat()
        today_s = today.isoformat()
        out["work_schedule"] = {
            "summary": ws["summary"],
            "next_shifts": [
                sh for sh in ws["shifts"]
                if sh["status"] == "scheduled" and today_s <= sh["date"] <= end_7d
            ][:5],
        }

    if "vehicles" not in disabled:
        vh = compute_vehicles(conn)
        alerts = []
        for v in vh["vehicles"]:
            for m in v["maintenance"]:
                if m["status"] in ("overdue", "due_soon"):
                    alerts.append({
                        "vehicle": v["name"],
                        "item": m["name"],
                        "status": m["status"],
                        "miles_left": m["miles_left"],
                        "days_left": m["days_left"],
                    })
        out["vehicles"] = {
            "summary": vh["summary"],
            "alerts": alerts[:5],
            "primary": [
                {"name": v["name"], "odometer": v["odometer"], "overdue": v["overdue_count"], "due_soon": v["due_soon_count"]}
                for v in vh["vehicles"][:3]
            ],
        }

    if "calendar" not in disabled or "vehicles" not in disabled:
        sch = compute_schedule(conn)
        out["schedule"] = {
            "summary": sch["summary"],
            "due_upkeep": [u for u in sch["upkeep"] if u["status"] in ("overdue", "due_soon")][:5],
            "next_appointments": sch["upcoming_appointments"][:4],
        }

    if "notes" not in disabled:
        nt = compute_notes(conn)
        out["notes"] = {
            "total_count": nt["total_count"],
            "pinned": [n for n in nt["notes"] if n["is_pinned"]][:4] or nt["notes"][:3],
        }

    if "disc_golf" not in disabled:
        dg = compute_disc_golf(conn)
        out["disc_golf"] = {"summary": dg["summary"], "recent_rounds": dg["rounds"][:3]}

    if "wellness" not in disabled:
        wl = compute_wellness(conn)
        out["wellness"] = {"summary": wl["summary"], "recent_workouts": wl["workouts"][:3]}

    if "running" not in disabled:
        rn = compute_running(conn)
        out["running"] = {"summary": rn["summary"], "recent_runs": rn["runs"][:3]}

    if "subscriptions" not in disabled:
        sb = compute_subscriptions(conn)
        out["subscriptions"] = {
            "summary": sb["summary"],
            "upcoming": sb["upcoming_14d"][:4],
        }

    if "credit" not in disabled:
        cr = compute_credit(conn)
        out["credit"] = {"summary": cr["summary"], "bureaus": cr["bureaus"]}

    if "my_day" not in disabled:
        md = compute_my_day(conn)
        out["my_day"] = {"summary": md["summary"], "top_items": my_day_top_items(md)}

    if "daily_checkin" not in disabled:
        dc = compute_daily_checkin(conn, my_day=md if "my_day" not in disabled else None)
        out["daily_checkin"] = {"streak_days": dc["streak_days"], "completion_pct": dc["completion_pct"], "completed_today": dc["completed_today"]}

    return out


def compute_disc_golf(conn: sqlite3.Connection) -> dict[str, Any]:
    discs = [dict(r) for r in conn.execute("SELECT * FROM disc_golf_discs ORDER BY status = 'in_bag' DESC, speed DESC, name ASC").fetchall()]
    rounds = [dict(r) for r in conn.execute("SELECT * FROM disc_golf_rounds ORDER BY date DESC, id DESC").fetchall()]
    scores_all = [dict(r) for r in conn.execute("SELECT * FROM disc_golf_scores ORDER BY total_score ASC, id ASC").fetchall()]

    scores_by_round: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for sc in scores_all:
        scores_by_round[sc["round_id"]].append(sc)

    # Bag analytics
    in_bag = [d for d in discs if d["status"] == "in_bag"]
    cat_counts: dict[str, int] = defaultdict(int)
    stab_counts = {"Overstable": 0, "Stable / Neutral": 0, "Understable": 0}
    speed_buckets = {"1–3 (Putt/App)": 0, "4–6 (Mid)": 0, "7–9 (Fairway)": 0, "10+ (Distance)": 0}
    total_bag_value = 0.0
    total_disc_aces = 0
    weights = []

    from .db import auto_disc_category, normalize_disc_category
    valid_overrides = {"Overstable", "Stable / Neutral", "Understable"}
    for d in discs:
        auto_cat = auto_disc_category(d.get("speed"), d.get("glide"), d.get("turn"), d.get("fade"))
        cat_ov = normalize_disc_category(d.get("category_override"))
        if cat_ov:
            eff_cat = cat_ov
            cat_is_ov = True
        else:
            eff_cat = auto_cat
            cat_is_ov = False
        d["auto_category"] = auto_cat
        d["category"] = eff_cat
        d["category_is_override"] = cat_is_ov
        is_gear = eff_cat in ("mini_marker", "towel", "retriever", "grip_bag", "rangefinder", "umbrella", "stool", "accessory")
        d["is_gear"] = is_gear

        has_tf = d.get("turn") not in (None, "") or d.get("fade") not in (None, "")
        if has_tf:
            net_stab = _safe_float(d.get("turn")) + _safe_float(d.get("fade"))
            if net_stab >= 2.0:
                auto_stab = "Overstable"
            elif net_stab <= -0.5:
                auto_stab = "Understable"
            else:
                auto_stab = "Stable / Neutral"
        else:
            net_stab = None
            auto_stab = "Unlisted"
        ov = (d.get("stability_override") or "").strip()
        if ov in valid_overrides:
            stab = ov
            is_ov = True
        else:
            stab = auto_stab
            is_ov = False
        d["auto_stability"] = auto_stab
        d["stability"] = stab
        d["stability_is_override"] = is_ov
        d["net_stability"] = round(net_stab, 1) if net_stab is not None else None
        total_disc_aces += int(d.get("aces") or 0)
        if d["status"] == "in_bag":
            cat_counts[d["category"]] += 1
            total_bag_value += _safe_float(d.get("price"))
            if not is_gear:
                if stab in stab_counts:
                    stab_counts[stab] += 1
                if d.get("speed") not in (None, ""):
                    sp = _safe_float(d["speed"])
                    if sp <= 3:
                        speed_buckets["1–3 (Putt/App)"] += 1
                    elif sp <= 6:
                        speed_buckets["4–6 (Mid)"] += 1
                    elif sp <= 9:
                        speed_buckets["7–9 (Fairway)"] += 1
                    else:
                        speed_buckets["10+ (Distance)"] += 1
                if d.get("weight_g"):
                    weights.append(float(d["weight_g"]))

    # Load user's saved "Me" player names so multi-player imports without is_me flag match the right player
    saved_me_names: set[str] = set()
    try:
        for _pr in conn.execute("SELECT name FROM saved_people WHERE is_active=1 AND is_me=1").fetchall():
            _nm = str(_pr["name"] or "").strip().lower()
            if _nm:
                saved_me_names.add(_nm)
    except Exception:
        pass
    # Also infer user's name(s) from solo rounds marked is_me=1 so Partner Synergy & Leaderboards never duplicate "You" vs "Dylan"
    preferred_me_name = ""
    try:
        for _pr in conn.execute("SELECT name FROM saved_people WHERE is_active=1 AND is_me=1 ORDER BY id ASC").fetchall():
            _raw = str(_pr["name"] or "").strip()
            if _raw and _raw.lower() not in ("you", "me"):
                preferred_me_name = _raw
                break
    except Exception:
        pass
    for _sc in scores_all:
        if _sc.get("is_me") and not _sc.get("is_team"):
            _raw = str(_sc.get("player_name") or "").strip()
            _sn = _raw.lower()
            if _sn and "+" not in _sn and "&" not in _sn:
                saved_me_names.add(_sn)
                if not preferred_me_name and _sn not in ("you", "me"):
                    preferred_me_name = _raw
    if not preferred_me_name:
        preferred_me_name = "You"

    import re as _re_lb
    def _lb_canon(raw_name: str) -> str:
        s = _re_lb.sub(r"[^a-z0-9\s]+", " ", str(raw_name or "").lower())
        return " ".join(s.split())

    saved_me_canon = {_lb_canon(n) for n in saved_me_names if _lb_canon(n)} | {"you", "me"}

    def _lb_key_and_name(sc: dict[str, Any]) -> tuple[str, str, bool]:
        raw = str(sc.get("player_name") or "").strip()
        ck = _lb_canon(raw)
        is_me_row = bool(sc.get("is_me")) or (ck in saved_me_canon)
        if is_me_row and not sc.get("is_team"):
            return ("__me__", preferred_me_name, True)
        return (ck or raw.lower(), raw or "Player", is_me_row)

    def _norm_team_label(raw_team: str) -> tuple[str, str]:
        import re as _re_tm
        raw = str(raw_team or "").strip()
        parts = [p.strip() for p in _re_tm.split(r"\s*[+&/]\s*", raw) if p.strip()]
        if len(parts) < 2:
            ck = _lb_canon(raw)
            if ck in saved_me_canon:
                return ("__me__", preferred_me_name)
            return (ck or raw.lower(), raw)
        mapped = [preferred_me_name if _lb_canon(p) in saved_me_canon else p for p in parts]
        key = " + ".join(sorted(_lb_canon(p) for p in mapped))
        return (key, " + ".join(mapped))

    def _pick_me(sc_list: list[dict[str, Any]]) -> dict[str, Any] | None:
        if not sc_list:
            return None
        hit = next((x for x in sc_list if x.get("is_me")), None)
        if hit:
            return hit
        if saved_me_names:
            hit = next((x for x in sc_list if str(x.get("player_name") or "").strip().lower() in saved_me_names), None)
            if hit:
                return hit
            hit = next((x for x in sc_list if any(str(m).strip().lower() in saved_me_names for m in (x.get("team_members") or []))), None)
            if hit:
                return hit
        # Only fall back to sc_list[0] for solo rounds; never silently claim a friend's score on a multi-player card!
        return sc_list[0] if len(sc_list) == 1 else None

    # Round + player stats (keep solo 18h, solo non-18, & scramble cleanly separated!)
    from .udisc import detect_team_members as _det_team
    my_scores: list[int] = []
    my_to_par: list[int] = []
    my_scores_18: list[int] = []
    my_to_par_18: list[int] = []
    best_round_info: dict[str, Any] | None = None
    best_round_18: dict[str, Any] | None = None
    non18_scores: list[int] = []
    non18_to_par: list[int] = []
    non18_best: dict[str, Any] | None = None
    non18_trend: list[dict[str, Any]] = []
    non18_rounds_count = 0
    non18_by_holes: dict[int, int] = defaultdict(int)
    trend_18: list[dict[str, Any]] = []
    total_birdies = total_aces = total_holes = total_obs = 0
    total_doubles = total_triples = total_fly_bogeys = 0
    excluded_rounds_count = 0
    # Scramble tracking
    scr_scores: list[int] = []
    scr_to_par: list[int] = []
    scr_wins = scr_birdies = scr_aces = scr_cali_rounds = 0
    scr_best: dict[str, Any] | None = None
    scr_trend: list[dict[str, Any]] = []
    scr_partner_map: dict[str, dict[str, Any]] = {}
    scr_team_map: dict[str, dict[str, Any]] = {}
    scr_drive_counts: dict[str, int] = defaultdict(int)
    scr_app_counts: dict[str, int] = defaultdict(int)
    scr_putt_counts: dict[str, int] = defaultdict(int)
    scr_rounds_count = 0
    lifetime_dist = {"ace": 0, "eagle": 0, "birdie": 0, "par": 0, "bogey": 0, "double": 0, "triple": 0, "fly_bogey": 0}
    lifetime_throws_ft: list[int] = []
    lifetime_disc_stats: dict[str, list[int]] = defaultdict(list)
    lifetime_disc_throws: dict[str, int] = defaultdict(int)
    lifetime_lie_counts: dict[str, int] = defaultdict(int)
    lifetime_water = lifetime_mull = lifetime_prov = lifetime_pen = lifetime_shots = lifetime_gps_shots = 0
    lifetime_missing_tee = lifetime_backfilled = gps_rounds_count = 0
    hole_agg_by_course: dict[str, dict[int, dict[str, Any]]] = {}
    hole_agg_by_course_non18: dict[str, dict[int, dict[str, Any]]] = {}
    non18_dist: dict[str, int] = {k: 0 for k in ("ace", "eagle", "birdie", "par", "bogey", "double", "triple", "fly_bogey")}
    course_map: dict[str, dict[str, Any]] = {}
    player_map: dict[str, dict[str, Any]] = {}
    trend = []

    for rd in rounds:
        rid = rd["id"]
        par = int(rd.get("course_par") or 54)
        _par_arr_r = [int(x.strip()) if (x.strip().isdigit() and int(x.strip()) > 0) else 3 for x in str(rd.get("hole_pars") or "").split(",") if x.strip()]
        sc_list = scores_by_round.get(rid, [])
        for sc in sc_list:
            # Parse team_members cleanly (and auto-detect if legacy import missed backfill)
            try:
                _tm = json.loads(sc.get("team_members_json") or "[]")
                if not isinstance(_tm, list):
                    _tm = []
            except Exception:
                _tm = []
            if not _tm:
                _det_m, _det_c = _det_team(sc.get("player_name") or "")
                if _det_m:
                    _tm = _det_m
                    if _det_c:
                        sc["is_cali"] = 1
                    if len(_det_m) >= 2:
                        sc["is_team"] = 1
            sc["team_members"] = _tm
            sc["is_team"] = bool(sc.get("is_team") or len(_tm) >= 2)
            sc["is_cali"] = bool(sc.get("is_cali"))
            # Align score to exact played holes so partial rounds & 0/blank placeholders never skew to_par or trigger fake eagles!
            _raw_hs = str(sc.get("hole_scores") or "").strip()
            if _raw_hs:
                _toks = _raw_hs.split(",")
                _played = [(i, int(t.strip())) for i, t in enumerate(_toks) if t.strip().isdigit() and int(t.strip()) > 0]
                if _played and len(_played) < len(_par_arr_r):
                    _played_par = sum(_par_arr_r[i] if i < len(_par_arr_r) else 3 for i, _ in _played)
                    sc["played_holes"] = len(_played)
                    sc["played_par"] = _played_par
                    sc["is_partial"] = True
                    sc["to_par"] = sum(v for _, v in _played) - _played_par
                elif _played:
                    sc["played_holes"] = len(_played)
                    sc["played_par"] = par
                    sc["is_partial"] = False
                    sc["to_par"] = int(sc["total_score"]) - par
                else:
                    sc["to_par"] = int(sc["total_score"]) - par
            else:
                sc["to_par"] = int(sc["total_score"]) - par
        rd["scores"] = sc_list
        rd_fmt = str(rd.get("round_format") or "singles")
        is_scr = bool(int(rd.get("is_scramble") or 0) or rd_fmt != "singles" or any(sc.get("is_team") for sc in sc_list))
        rd["is_scramble"] = is_scr
        rd["round_format"] = rd_fmt if rd_fmt != "singles" or not is_scr else "scramble"
        try:
            _ts = json.loads(rd.get("team_stats_json") or "{}")
            if not isinstance(_ts, dict):
                _ts = {}
        except Exception:
            _ts = {}
        rd["team_stats"] = _ts
        me = _pick_me(sc_list)
        rd["my_score"] = me["total_score"] if me else None
        rd["my_to_par"] = me["to_par"] if me else None
        rd["is_partial"] = bool(me and me.get("is_partial"))
        winner_score = min((x["total_score"] for x in sc_list), default=None)
        is_excluded = bool(int(rd.get("exclude_from_stats") or 0))
        if is_excluded:
            excluded_rounds_count += 1
            continue

        # Aggregate scramble/doubles rounds separately so solo PBs & solo averages stay honest!
        if is_scr:
            scr_rounds_count += 1
            if me and not rd["is_partial"] and int(me["total_score"]) > 0:
                scr_scores.append(int(me["total_score"]))
                scr_to_par.append(int(me["to_par"]))
                scr_birdies += int(me.get("birdies") or 0)
                scr_aces += int(me.get("aces") or 0)
                if me.get("is_cali"):
                    scr_cali_rounds += 1
                if winner_score is not None and me["total_score"] == winner_score and len(sc_list) > 1:
                    scr_wins += 1
                cand_tp = int(me["to_par"])
                cand_sc = int(me["total_score"])
                if scr_best is None or (cand_tp, cand_sc) < (scr_best["to_par"], scr_best["score"]):
                    scr_best = {
                        "round_id": rid,
                        "date": rd["date"],
                        "course_name": rd["course_name"],
                        "layout": rd.get("layout") or "",
                        "format": rd["round_format"],
                        "team_name": me.get("player_name") or "Team",
                        "score": cand_sc,
                        "par": par,
                        "to_par": cand_tp,
                    }
                scr_trend.append({
                    "date": rd["date"],
                    "label": _parse_date(rd["date"]).strftime("%b %d"),
                    "value": cand_sc,
                    "to_par": cand_tp,
                    "course": rd["course_name"],
                    "team": me.get("player_name") or "Team",
                    "par": par,
                })
                # Credit individual partners (skipping "You" / saved_me_names)
                for _m in (me.get("team_members") or []):
                    _ml = str(_m).strip().lower()
                    if not _ml or _ml == "you" or _ml in saved_me_names:
                        continue
                    _pt = scr_partner_map.setdefault(_m, {"name": _m, "rounds": 0, "wins": 0, "to_pars": [], "scores": []})
                    _pt["rounds"] += 1
                    _pt["to_pars"].append(cand_tp)
                    _pt["scores"].append(cand_sc)
                    if winner_score is not None and me["total_score"] == winner_score and len(sc_list) > 1:
                        _pt["wins"] += 1
            for sc in sc_list:
                _tk, _tn = _norm_team_label(sc["player_name"])
                _tm_e = scr_team_map.setdefault(_tk, {"team": _tn, "members": sc.get("team_members") or [], "rounds": 0, "wins": 0, "scores": [], "to_pars": [], "birdies": 0, "aces": 0})
                _tm_e["rounds"] += 1
                if winner_score is not None and sc["total_score"] == winner_score and len(sc_list) > 1:
                    _tm_e["wins"] += 1
                _tm_e["scores"].append(int(sc["total_score"]))
                _tm_e["to_pars"].append(int(sc["to_par"]))
                _tm_e["birdies"] += int(sc.get("birdies") or 0)
                _tm_e["aces"] += int(sc.get("aces") or 0)
            for _hv in ((_ts.get("holes") or {}).values() if isinstance(_ts.get("holes"), dict) else []):
                if not isinstance(_hv, dict):
                    continue
                if _hv.get("drive"):
                    scr_drive_counts[str(_hv["drive"]).strip()] += 1
                if _hv.get("approach"):
                    scr_app_counts[str(_hv["approach"]).strip()] += 1
                if _hv.get("putt"):
                    scr_putt_counts[str(_hv["putt"]).strip()] += 1
            continue

        if me and not rd["is_partial"] and int(me["total_score"]) > 0:
            _hs_raw_str = str(me.get("hole_scores") or "").strip()
            _hs_toks = _hs_raw_str.split(",") if _hs_raw_str else []
            _hs_valid_cnt = sum(1 for _t in _hs_toks if _t.strip().isdigit() and int(_t.strip()) > 0)
            _hc_declared = int(rd.get("holes_count") or 18)
            _hc_r = max(_hc_declared, _hs_valid_cnt) if _hs_valid_cnt > 18 else _hc_declared
            _is_18 = (_hc_r == 18)
            if _hc_r != _hc_declared:
                rd["holes_count"] = _hc_r
                rd["is_extra_holes"] = True
            elif _hc_r > 18:
                rd["is_extra_holes"] = True
            cand_tp = int(me["to_par"])
            cand_sc = int(me["total_score"])
            my_scores.append(cand_sc)
            my_to_par.append(cand_tp)
            _rd_info = {
                "round_id": rid,
                "date": rd["date"],
                "course_name": rd["course_name"],
                "layout": rd.get("layout") or "",
                "holes_count": _hc_r,
                "player_name": me.get("player_name") or "You",
                "score": cand_sc,
                "par": par,
                "to_par": cand_tp,
            }
            if best_round_info is None or (cand_tp, cand_sc) < (best_round_info["to_par"], best_round_info["score"]):
                best_round_info = _rd_info
            if _is_18:
                my_scores_18.append(cand_sc)
                my_to_par_18.append(cand_tp)
                if best_round_18 is None or (cand_tp, cand_sc) < (best_round_18["to_par"], best_round_18["score"]):
                    best_round_18 = _rd_info
                total_birdies += int(me.get("birdies") or 0)
                total_aces += int(me.get("aces") or 0)
                total_obs += int(me.get("ob_strokes") or 0)
                total_holes += _hc_r
            else:
                non18_rounds_count += 1
                non18_by_holes[_hc_r] += 1
                non18_scores.append(cand_sc)
                non18_to_par.append(cand_tp)
                if non18_best is None or (cand_tp, cand_sc) < (non18_best["to_par"], non18_best["score"]):
                    non18_best = _rd_info
                non18_trend.append({
                    "date": rd["date"],
                    "label": _parse_date(rd["date"]).strftime("%b %d"),
                    "value": cand_sc,
                    "to_par": cand_tp,
                    "course": rd["course_name"],
                    "par": par,
                    "holes_count": _hc_r,
                })
            _par_arr = [int(x.strip()) if (x.strip().isdigit() and int(x.strip()) > 0) else 3 for x in str(rd.get("hole_pars") or "").split(",") if x.strip()]
            for _i, _tok in enumerate(_hs_toks):
                _ts = _tok.strip()
                if not _ts.isdigit():
                    continue
                _v = int(_ts)
                if _v <= 0:
                    continue
                _p = _par_arr[_i] if _i < len(_par_arr) else 3
                _d = _v - _p
                # Keep non-18 (e.g. Jackson Park 21H with 3 extra hard holes) in its OWN bucket so hole numbers never offset!
                if _is_18:
                    _hc_map = hole_agg_by_course.setdefault(rd["course_name"], {})
                else:
                    _n18_key = f"{rd['course_name']} ({_hc_r}H)"
                    _hc_map = hole_agg_by_course_non18.setdefault(_n18_key, {})
                _he = _hc_map.setdefault(_i + 1, {"hole": _i + 1, "pars": [], "scores": [], "diffs": [], "birdies": 0, "pars_hit": 0, "bogeys_plus": 0})
                _he["pars"].append(_p)
                _he["scores"].append(_v)
                _he["diffs"].append(_d)
                if _d < 0:
                    _he["birdies"] += 1
                elif _d == 0:
                    _he["pars_hit"] += 1
                else:
                    _he["bogeys_plus"] += 1
                _dist_target = lifetime_dist if _is_18 else non18_dist
                if _v == 1:
                    _dist_target["ace"] += 1
                elif _d <= -2:
                    _dist_target["eagle"] += 1
                elif _d == -1:
                    _dist_target["birdie"] += 1
                elif _d == 0:
                    _dist_target["par"] += 1
                elif _d == 1:
                    _dist_target["bogey"] += 1
                elif _d == 2:
                    _dist_target["double"] += 1
                    if _is_18:
                        total_doubles += 1
                elif _d == 3:
                    _dist_target["triple"] += 1
                    if _is_18:
                        total_triples += 1
                else:
                    _dist_target["fly_bogey"] += 1
                    if _is_18:
                        total_fly_bogeys += 1
            _shots_raw = []
            try:
                _shots_raw = json.loads(rd.get("shot_log_json") or "[]") if isinstance(rd.get("shot_log_json"), str) else (rd.get("shot_log_json") or [])
            except Exception:
                _shots_raw = []
            if isinstance(_shots_raw, list) and _shots_raw:
                _dists = [int(s.get("dist_ft") or 0) for s in _shots_raw if int(s.get("dist_ft") or 0) > 0]
                _by_disc: dict[str, dict[str, Any]] = {}
                _by_lie: dict[str, int] = defaultdict(int)
                _water = _mull = _pen = _prov = 0
                _seen_h_miss: set[int] = set()
                _rd_has_gps = False
                for _s in _shots_raw:
                    _df = int(_s.get("dist_ft") or 0)
                    _dn = str(_s.get("disc_name") or "").strip()
                    _lie = str(_s.get("lie") or "Shot").strip()
                    _tag = str(_s.get("tag") or "").lower()
                    _has_g = _s.get("lat") is not None and _s.get("lng") is not None
                    if _has_g:
                        _rd_has_gps = True
                        lifetime_gps_shots += 1
                    lifetime_shots += 1
                    lifetime_lie_counts[_lie] += 1
                    if _s.get("backfilled_from_tee"):
                        lifetime_backfilled += 1
                    if not _s.get("is_mulligan") and not _s.get("ignore_missing"):
                        _hn = int(_s.get("hole") or 0)
                        if _hn and _hn not in _seen_h_miss:
                            _seen_h_miss.add(_hn)
                            if _has_g and _df <= 0:
                                lifetime_missing_tee += 1
                    _by_lie[_lie] += 1
                    if "water" in _tag or "water" in _lie.lower():
                        _water += 1
                        lifetime_water += 1
                    if _s.get("is_mulligan") and "provisional" not in _tag and not _s.get("is_practice"):
                        _mull += 1
                        lifetime_mull += 1
                    if "provisional" in _tag:
                        _prov += 1
                        lifetime_prov += 1
                    _pen += int(_s.get("penalty") or 0)
                    lifetime_pen += int(_s.get("penalty") or 0)
                    if _df > 0:
                        lifetime_throws_ft.append(_df)
                    if _dn:
                        lifetime_disc_throws[_dn] += 1
                        _bd = _by_disc.setdefault(_dn, {"disc": _dn, "throws": 0, "dists": []})
                        _bd["throws"] += 1
                        if _df > 0:
                            _bd["dists"].append(_df)
                            lifetime_disc_stats[_dn].append(_df)
                if _rd_has_gps:
                    gps_rounds_count += 1
                rd["shot_analytics"] = {
                    "shot_count": len(_shots_raw),
                    "counted_strokes": sum(1 + int(s.get("penalty") or 0) for s in _shots_raw if not s.get("is_mulligan")),
                    "avg_throw_ft": round(sum(_dists) / len(_dists)) if _dists else 0,
                    "longest_throw_ft": max(_dists) if _dists else 0,
                    "total_distance_ft": sum(_dists),
                    "gps_shots_count": sum(1 for s in _shots_raw if s.get("lat") is not None and s.get("lng") is not None),
                    "water_count": _water,
                    "mulligan_count": _mull,
                    "provisional_count": _prov,
                    "penalty_count": _pen,
                    "by_disc": sorted([
                        {
                            "disc": v["disc"],
                            "throws": v["throws"],
                            "avg_ft": round(sum(v["dists"]) / len(v["dists"])) if v["dists"] else 0,
                            "max_ft": max(v["dists"]) if v["dists"] else 0,
                        }
                        for v in _by_disc.values()
                    ], key=lambda x: (-x["max_ft"], -x["throws"])),
                    "by_lie": [{"lie": k, "count": v} for k, v in sorted(_by_lie.items(), key=lambda kv: -kv[1])],
                }
            _tr_pt = {
                "date": rd["date"],
                "label": _parse_date(rd["date"]).strftime("%b %d"),
                "value": int(me["total_score"]),
                "to_par": int(me["to_par"]),
                "course": rd["course_name"],
                "par": par,
                "holes_count": int(rd.get("holes_count") or 18),
            }
            trend.append(_tr_pt)
            if int(rd.get("holes_count") or 18) == 18:
                trend_18.append(_tr_pt)
                cm = course_map.setdefault(rd["course_name"], {"course": rd["course_name"], "rounds": 0, "scores": [], "to_pars": []})
                cm["rounds"] += 1
                cm["scores"].append(int(me["total_score"]))
                cm["to_pars"].append(int(me["to_par"]))

        if int(rd.get("holes_count") or 18) == 18:
            for sc in sc_list:
                if sc.get("is_partial"):
                    continue
                _pk, _pn, _pis_me = _lb_key_and_name(sc)
                pm = player_map.setdefault(_pk, {"player": _pn, "is_me": _pis_me, "rounds": 0, "wins": 0, "scores": [], "to_pars": [], "birdies": 0, "aces": 0})
                if _pis_me:
                    pm["is_me"] = True
                    pm["player"] = preferred_me_name
                elif pm["player"].islower() and _pn[:1].isupper():
                    pm["player"] = _pn
                pm["rounds"] += 1
                if winner_score is not None and sc["total_score"] == winner_score and len(sc_list) > 1:
                    pm["wins"] += 1
                pm["scores"].append(int(sc["total_score"]))
                pm["to_pars"].append(int(sc["to_par"]))
                pm["birdies"] += int(sc.get("birdies") or 0)
                pm["aces"] += int(sc.get("aces") or 0)

    trend.reverse()  # oldest -> newest
    trend_18.reverse()
    non18_trend.reverse()
    # Keep 18-hole progression & overall avg clean so 9-hole courses never cause a fake raw-score dip!
    use_18_only = len(my_scores_18) > 0
    eff_scores = my_scores_18 if use_18_only else my_scores
    eff_to_par = my_to_par_18 if use_18_only else my_to_par
    eff_best = best_round_18 if use_18_only else best_round_info
    eff_trend = trend_18 if use_18_only else trend

    courses = []
    for cm in course_map.values():
        courses.append(
            {
                "course": cm["course"],
                "rounds": cm["rounds"],
                "avg_score": round(sum(cm["scores"]) / len(cm["scores"]), 1),
                "best_score": min(cm["scores"]),
                "avg_to_par": round(sum(cm["to_pars"]) / len(cm["to_pars"]), 1),
            }
        )
    courses.sort(key=lambda x: -x["rounds"])

    leaderboard = []
    for pm in player_map.values():
        leaderboard.append(
            {
                "player": pm["player"],
                "is_me": pm["is_me"],
                "rounds": pm["rounds"],
                "wins": pm["wins"],
                "avg_score": round(sum(pm["scores"]) / len(pm["scores"]), 1),
                "best_score": min(pm["scores"]),
                "avg_to_par": round(sum(pm["to_pars"]) / len(pm["to_pars"]), 1),
                "birdies": pm["birdies"],
                "aces": pm["aces"],
            }
        )
    leaderboard.sort(key=lambda x: (x["avg_to_par"], -x["wins"]))

    bag_categories = [
        {"label": k.replace("_", " ").title(), "value": v, "pct": round(v / max(1, len(in_bag)) * 100.0, 1)}
        for k, v in sorted(cat_counts.items(), key=lambda kv: -kv[1])
    ]

    # Disc Golf Personal Bests (auto-calculated + manual overrides)
    dg_auto: dict[str, dict[str, Any] | None] = {
        "best_18": None,
        "best_to_par": None,
        "best_9": None,
        "best_front9": None,
        "best_back9": None,
        "most_birdies": None,
        "most_aces_round": None,
        "career_aces": None,
        "bogey_free_streak": None,
        "lowest_ob_18": None,
        "best_par_or_better_pct": None,
        "biggest_win_margin": None,
    }
    def _fmt_par(v: Any) -> str:
        fv = float(v or 0)
        if abs(fv) < 0.05:
            return "E"
        if fv.is_integer():
            iv = int(fv)
            return f"+{iv}" if iv > 0 else str(iv)
        return f"+{fv:.1f}" if fv > 0 else f"{fv:.1f}"

    for rd in rounds:
        if int(rd.get("exclude_from_stats") or 0):
            continue
        if rd.get("is_partial") or rd.get("is_scramble"):
            continue
        sc_list = rd.get("scores") or []
        me = _pick_me(sc_list)
        if not me or int(me["total_score"]) <= 0:
            continue
        hc = int(rd.get("holes_count") or 18)
        tot = int(me["total_score"])
        tp = int(me["to_par"])
        birds = int(me.get("birdies") or 0)
        aces_r = int(me.get("aces") or 0)
        obs = int(me.get("ob_strokes") or 0)
        cname = rd["course_name"]
        rdate = rd["date"]

        if hc >= 18 and (dg_auto["best_18"] is None or tot < dg_auto["best_18"]["value"]):
            dg_auto["best_18"] = {"value": tot, "label": f"{tot} ({_fmt_par(tp)})", "date": rdate, "title": cname, "round_id": rd["id"]}
        if dg_auto["best_to_par"] is None or tp < dg_auto["best_to_par"]["value"]:
            dg_auto["best_to_par"] = {"value": tp, "label": f"{_fmt_par(tp)} ({tot})", "date": rdate, "title": f"{cname} ({hc}h)", "round_id": rd["id"]}
        if hc <= 9 and (dg_auto["best_9"] is None or tot < dg_auto["best_9"]["value"]):
            dg_auto["best_9"] = {"value": tot, "label": f"{tot} ({_fmt_par(tp)})", "date": rdate, "title": cname, "round_id": rd["id"]}
        if birds > 0 and (dg_auto["most_birdies"] is None or birds > dg_auto["most_birdies"]["value"]):
            dg_auto["most_birdies"] = {"value": birds, "label": f"{birds} birdies", "date": rdate, "title": cname, "round_id": rd["id"]}
        if aces_r > 0 and (dg_auto["most_aces_round"] is None or aces_r > dg_auto["most_aces_round"]["value"]):
            dg_auto["most_aces_round"] = {"value": aces_r, "label": f"{aces_r} ace{'s' if aces_r != 1 else ''}", "date": rdate, "title": cname, "round_id": rd["id"]}
        if hc >= 18 and (dg_auto["lowest_ob_18"] is None or obs < dg_auto["lowest_ob_18"]["value"]):
            dg_auto["lowest_ob_18"] = {"value": obs, "label": f"{obs} OB", "date": rdate, "title": cname, "round_id": rd["id"]}

        # Multi-player win margin
        if len(sc_list) > 1:
            others = [int(x["total_score"]) for x in sc_list if x is not me]
            if others:
                margin = min(others) - tot
                if margin > 0 and (dg_auto["biggest_win_margin"] is None or margin > dg_auto["biggest_win_margin"]["value"]):
                    dg_auto["biggest_win_margin"] = {"value": margin, "label": f"+{margin} strokes", "date": rdate, "title": cname, "round_id": rd["id"]}

        # Hole-by-hole derived PBs
        raw_hs = (me.get("hole_scores") or "").strip()
        if raw_hs:
            hs_toks = [t.strip() for t in raw_hs.split(",")]
            hs_vals = [int(t) if (t.isdigit() and int(t) > 0) else 0 for t in hs_toks]
            raw_ps = (rd.get("hole_pars") or "").strip()
            ps_vals = [int(x.strip()) if (x.strip().isdigit() and int(x.strip()) > 0) else 3 for x in raw_ps.split(",") if x.strip()] if raw_ps else []
            par_of = lambda idx: ps_vals[idx] if idx < len(ps_vals) else 3
            if len(hs_vals) >= 9 and all(v > 0 for v in hs_vals[:9]):
                f9 = sum(hs_vals[:9])
                f9p = f9 - sum(par_of(i) for i in range(9))
                if dg_auto["best_front9"] is None or f9 < dg_auto["best_front9"]["value"]:
                    dg_auto["best_front9"] = {"value": f9, "label": f"{f9} ({_fmt_par(f9p)})", "date": rdate, "title": cname, "round_id": rd["id"]}
            if len(hs_vals) >= 18 and all(v > 0 for v in hs_vals[9:18]):
                b9 = sum(hs_vals[9:18])
                b9p = b9 - sum(par_of(i) for i in range(9, 18))
                if dg_auto["best_back9"] is None or b9 < dg_auto["best_back9"]["value"]:
                    dg_auto["best_back9"] = {"value": b9, "label": f"{b9} ({_fmt_par(b9p)})", "date": rdate, "title": cname, "round_id": rd["id"]}
            played_pairs = [(idx, v) for idx, v in enumerate(hs_vals) if v > 0]
            if played_pairs:
                cur_bf = max_bf = par_or_better = 0
                for idx, v in played_pairs:
                    if v <= par_of(idx):
                        cur_bf += 1
                        par_or_better += 1
                        max_bf = max(max_bf, cur_bf)
                    else:
                        cur_bf = 0
                if max_bf > 0 and (dg_auto["bogey_free_streak"] is None or max_bf > dg_auto["bogey_free_streak"]["value"]):
                    dg_auto["bogey_free_streak"] = {"value": max_bf, "label": f"{max_bf} holes", "date": rdate, "title": cname, "round_id": rd["id"]}
                pob_pct = round(par_or_better / len(played_pairs) * 100.0, 1)
                if dg_auto["best_par_or_better_pct"] is None or pob_pct > dg_auto["best_par_or_better_pct"]["value"]:
                    dg_auto["best_par_or_better_pct"] = {"value": pob_pct, "label": f"{pob_pct}%", "date": rdate, "title": cname, "round_id": rd["id"]}
        elif hc > 0:
            pob_cnt = int(me.get("aces") or 0) + int(me.get("birdies") or 0) + int(me.get("pars") or 0)
            if pob_cnt > 0:
                pob_pct = round(min(100.0, pob_cnt / hc * 100.0), 1)
                if dg_auto["best_par_or_better_pct"] is None or pob_pct > dg_auto["best_par_or_better_pct"]["value"]:
                    dg_auto["best_par_or_better_pct"] = {"value": pob_pct, "label": f"{pob_pct}%", "date": rdate, "title": cname, "round_id": rd["id"]}

    career_aces_val = max(total_aces, total_disc_aces)
    if career_aces_val > 0:
        dg_auto["career_aces"] = {"value": career_aces_val, "label": f"{career_aces_val} ace{'s' if career_aces_val != 1 else ''}", "date": "", "title": "All Rounds / Bag"}

    dg_ov_rows = [dict(r) for r in conn.execute("SELECT * FROM personal_best_overrides WHERE domain='disc_golf'").fetchall()]
    dg_ov_map = {r["metric_key"]: r for r in dg_ov_rows}

    dg_pb_defs = [
        ("best_18", "Best 18-Hole Score", "scoring"),
        ("best_to_par", "Best Round vs. Par", "scoring"),
        ("best_9", "Best 9-Hole Round", "scoring"),
        ("best_front9", "Best Front 9", "holes"),
        ("best_back9", "Best Back 9", "holes"),
        ("most_birdies", "Most Birdies (Round)", "scoring"),
        ("most_aces_round", "Most Aces (Round)", "scoring"),
        ("career_aces", "Career Aces", "career"),
        ("bogey_free_streak", "Bogey-Free Streak", "holes"),
        ("best_par_or_better_pct", "Best Par or Better %", "scoring"),
        ("lowest_ob_18", "Fewest OBs (18 Holes)", "scoring"),
        ("biggest_win_margin", "Biggest Win Margin", "career"),
    ]
    personal_bests = []
    for key, label, grp in dg_pb_defs:
        auto_item = dg_auto.get(key)
        ov = dg_ov_map.get(key)
        if ov:
            personal_bests.append({
                "key": key, "label": label, "group": grp,
                "display_value": ov["display_value"],
                "value": ov["value_num"],
                "date": ov.get("date") or "",
                "title": ov.get("title") or "Manual override",
                "notes": ov.get("notes") or "",
                "is_override": True,
                "override_id": ov["id"],
                "auto_label": auto_item["label"] if auto_item else "",
                "round_id": auto_item.get("round_id") if auto_item else None,
            })
        elif auto_item:
            personal_bests.append({
                "key": key, "label": label, "group": grp,
                "display_value": auto_item["label"],
                "value": auto_item["value"],
                "date": auto_item.get("date") or "",
                "title": auto_item.get("title") or "",
                "notes": "",
                "is_override": False,
                "override_id": None,
                "auto_label": auto_item["label"],
                "round_id": auto_item.get("round_id"),
            })
        else:
            personal_bests.append({
                "key": key, "label": label, "group": grp,
                "display_value": "",
                "value": None, "date": "", "title": "", "notes": "",
                "is_override": False, "override_id": None, "auto_label": "", "round_id": None,
            })

    course_bests = []
    for cname, cm in course_map.items():
        course_bests.append({
            "course": cname,
            "rounds": cm["rounds"],
            "best_score": min(cm["scores"]),
            "best_to_par": min(cm["to_pars"]),
            "avg_score": round(sum(cm["scores"]) / len(cm["scores"]), 1),
            "avg_to_par": round(sum(cm["to_pars"]) / len(cm["to_pars"]), 1),
        })
    course_bests.sort(key=lambda x: (x["best_to_par"], x["best_score"]))

    # Load saved people presets (for disc golf) & course presets
    try:
        import re as _re_ppl
        saved_people_raw = [dict(r) for r in conn.execute("SELECT * FROM saved_people WHERE is_active=1 ORDER BY is_me DESC, name ASC").fetchall()]
        _seen_dg_ppl: dict[str, dict[str, Any]] = {}
        for p in saved_people_raw:
            try:
                sports = json.loads(p.get("sports_json") or '["disc_golf","running"]')
            except Exception:
                sports = ["disc_golf", "running"]
            ck = _re_ppl.sub(r"[^a-z0-9\s]+", " ", str(p.get("name") or "").lower())
            ck = " ".join(ck.split())
            if not ck:
                continue
            if ck in _seen_dg_ppl:
                keep = _seen_dg_ppl[ck]
                merged_sp = list(dict.fromkeys([*(keep.get("sports") or []), *(sports or [])]))
                keep["sports"] = merged_sp
                nm_k = str(keep.get("name") or "").strip()
                nm_p = str(p.get("name") or "").strip()
                if (nm_p[:1].isupper() and nm_p == " ".join(nm_p.split())) and not (nm_k[:1].isupper() and nm_k == " ".join(nm_k.split())):
                    keep["name"] = nm_p
                if int(p.get("is_me") or 0) == 1:
                    keep["is_me"] = 1
                if not (keep.get("nickname") or "").strip() and (p.get("nickname") or "").strip():
                    keep["nickname"] = p.get("nickname")
                continue
            p["sports"] = list(sports or [])
            _seen_dg_ppl[ck] = p
        dg_people = [p for p in _seen_dg_ppl.values() if "disc_golf" in (p.get("sports") or []) or not (p.get("sports") or [])]
    except Exception:
        dg_people = []
    try:
        from .starter_courses import dedupe_courses_list as _dedupe_dg_courses
        saved_courses_raw = [dict(r) for r in conn.execute("SELECT * FROM disc_golf_courses WHERE COALESCE(is_active, 1)=1 ORDER BY id ASC").fetchall()]
        saved_courses = sorted(_dedupe_dg_courses(saved_courses_raw), key=lambda x: str(x.get("name") or "").lower())
    except Exception:
        saved_courses = []

    # Build advanced Analytics structures
    hole_stats_by_course: dict[str, list[dict[str, Any]]] = {}
    for cname, hmap in hole_agg_by_course.items():
        rows_h = []
        for hnum in sorted(hmap.keys()):
            he = hmap[hnum]
            n = max(1, len(he["scores"]))
            rows_h.append({
                "hole": hnum,
                "par": round(sum(he["pars"]) / len(he["pars"])),
                "rounds": len(he["scores"]),
                "avg_score": round(sum(he["scores"]) / n, 2),
                "avg_to_par": round(sum(he["diffs"]) / n, 2),
                "birdie_pct": round(he["birdies"] / n * 100, 1),
                "par_pct": round(he["pars_hit"] / n * 100, 1),
                "bogey_plus_pct": round(he["bogeys_plus"] / n * 100, 1),
                "best": min(he["scores"]),
                "worst": max(he["scores"]),
            })
        hole_stats_by_course[cname] = rows_h

    non_18_hole_stats_by_course: dict[str, list[dict[str, Any]]] = {}
    for cname, hmap in hole_agg_by_course_non18.items():
        rows_h = []
        for hnum in sorted(hmap.keys()):
            he = hmap[hnum]
            n = max(1, len(he["scores"]))
            rows_h.append({
                "hole": hnum,
                "par": round(sum(he["pars"]) / len(he["pars"])),
                "rounds": len(he["scores"]),
                "avg_score": round(sum(he["scores"]) / n, 2),
                "avg_to_par": round(sum(he["diffs"]) / n, 2),
                "birdie_pct": round(he["birdies"] / n * 100, 1),
                "par_pct": round(he["pars_hit"] / n * 100, 1),
                "bogey_plus_pct": round(he["bogeys_plus"] / n * 100, 1),
                "best": min(he["scores"]),
                "worst": max(he["scores"]),
            })
        non_18_hole_stats_by_course[cname] = rows_h

    disc_distance_stats = sorted(
        [
            {
                "disc": dn,
                "throws": lifetime_disc_throws[dn],
                "measured": len(lifetime_disc_stats[dn]),
                "avg_ft": round(sum(lifetime_disc_stats[dn]) / len(lifetime_disc_stats[dn])) if lifetime_disc_stats[dn] else 0,
                "max_ft": max(lifetime_disc_stats[dn]) if lifetime_disc_stats[dn] else 0,
                "min_ft": min(lifetime_disc_stats[dn]) if lifetime_disc_stats[dn] else 0,
                "total_ft": sum(lifetime_disc_stats[dn]),
            }
            for dn in set(list(lifetime_disc_throws.keys()) + list(lifetime_disc_stats.keys()))
        ],
        key=lambda x: (-x["max_ft"], -x["throws"]),
    )

    lie_total = max(1, sum(lifetime_lie_counts.values()))
    lie_breakdown = sorted(
        [{"lie": k, "count": v, "pct": round(v / lie_total * 100, 1)} for k, v in lifetime_lie_counts.items()],
        key=lambda x: -x["count"],
    )

    last5 = eff_trend[-5:] if eff_trend else []
    prev5 = eff_trend[-10:-5] if len(eff_trend) > 5 else []
    l5_avg = round(sum(x["to_par"] for x in last5) / len(last5), 1) if last5 else None
    p5_avg = round(sum(x["to_par"] for x in prev5) / len(prev5), 1) if prev5 else None
    all_avg_tp = round(sum(eff_to_par) / len(eff_to_par), 1) if eff_to_par else None
    rolling_form = {
        "last5_rounds": len(last5),
        "last5_avg_to_par": l5_avg,
        "prev5_avg_to_par": p5_avg,
        "all_avg_to_par": all_avg_tp,
        "delta_last5_vs_prev5": round(l5_avg - p5_avg, 1) if (l5_avg is not None and p5_avg is not None) else None,
        "delta_last5_vs_all": round(l5_avg - all_avg_tp, 1) if (l5_avg is not None and all_avg_tp is not None) else None,
    }
    shot_summary = {
        "total_shots": lifetime_shots,
        "gps_shots": lifetime_gps_shots,
        "gps_rounds_count": gps_rounds_count,
        "water_count": lifetime_water,
        "mulligan_count": lifetime_mull,
        "provisional_count": lifetime_prov,
        "penalty_count": lifetime_pen,
        "missing_tee_count": lifetime_missing_tee,
        "backfilled_count": lifetime_backfilled,
    }

    scr_trend.reverse()
    scr_partners = sorted([
        {
            "name": v["name"],
            "rounds": v["rounds"],
            "wins": v["wins"],
            "avg_to_par": round(sum(v["to_pars"]) / len(v["to_pars"]), 1),
            "best_to_par": min(v["to_pars"]),
            "avg_score": round(sum(v["scores"]) / len(v["scores"]), 1),
        }
        for v in scr_partner_map.values()
    ], key=lambda x: (x["avg_to_par"], -x["rounds"]))
    team_leaderboard = sorted([
        {
            "team": v["team"],
            "members": v["members"],
            "rounds": v["rounds"],
            "wins": v["wins"],
            "avg_score": round(sum(v["scores"]) / len(v["scores"]), 1),
            "best_score": min(v["scores"]),
            "avg_to_par": round(sum(v["to_pars"]) / len(v["to_pars"]), 1),
            "birdies": v["birdies"],
            "aces": v["aces"],
        }
        for v in scr_team_map.values()
    ], key=lambda x: (x["avg_to_par"], -x["wins"]))
    _d_tot = sum(scr_drive_counts.values())
    _a_tot = sum(scr_app_counts.values())
    _p_tot = sum(scr_putt_counts.values())
    _all_attr_names = sorted(set(list(scr_drive_counts.keys()) + list(scr_app_counts.keys()) + list(scr_putt_counts.keys())))
    scr_shot_usage = [
        {
            "player": nm,
            "drives": scr_drive_counts.get(nm, 0),
            "drive_pct": round(scr_drive_counts.get(nm, 0) / max(1, _d_tot) * 100, 1) if _d_tot else 0.0,
            "approaches": scr_app_counts.get(nm, 0),
            "approach_pct": round(scr_app_counts.get(nm, 0) / max(1, _a_tot) * 100, 1) if _a_tot else 0.0,
            "putts": scr_putt_counts.get(nm, 0),
            "putt_pct": round(scr_putt_counts.get(nm, 0) / max(1, _p_tot) * 100, 1) if _p_tot else 0.0,
        }
        for nm in _all_attr_names
    ]
    scr_shot_usage.sort(key=lambda x: (-x["drives"], -x["putts"], x["player"]))

    return {
        "discs": discs,
        "rounds": rounds,
        "trend": eff_trend,
        "trend_all": trend,
        "non_18": {
            "rounds_played": non18_rounds_count,
            "avg_score": round(sum(non18_scores) / len(non18_scores), 1) if non18_scores else 0,
            "avg_to_par": round(sum(non18_to_par) / len(non18_to_par), 1) if non18_to_par else 0,
            "best_round_info": non18_best,
            "trend": non18_trend,
            "by_holes": [{"holes": h, "count": c} for h, c in sorted(non18_by_holes.items())],
        },
        "courses": courses,
        "course_presets": saved_courses,
        "saved_people": dg_people,
        "course_bests": course_bests,
        "personal_bests": personal_bests,
        "leaderboard": leaderboard,
        "team_leaderboard": team_leaderboard,
        "scramble": {
            "rounds_played": scr_rounds_count,
            "my_team_rounds": len(scr_scores),
            "wins": scr_wins,
            "cali_rounds": scr_cali_rounds,
            "avg_score": round(sum(scr_scores) / len(scr_scores), 1) if scr_scores else 0,
            "avg_to_par": round(sum(scr_to_par) / len(scr_to_par), 1) if scr_to_par else 0,
            "best_round": scr_best,
            "total_birdies": scr_birdies,
            "total_aces": scr_aces,
            "trend": scr_trend,
            "partners": scr_partners,
            "team_leaderboard": team_leaderboard,
            "shot_usage": scr_shot_usage,
            "attributed_holes": max(_d_tot, _a_tot, _p_tot),
        },
        "hole_stats_by_course": hole_stats_by_course,
        "non_18_hole_stats_by_course": non_18_hole_stats_by_course,
        "disc_distance_stats": disc_distance_stats,
        "lie_breakdown": lie_breakdown,
        "rolling_form": rolling_form,
        "shot_summary": shot_summary,
        "bag_analytics": {
            "in_bag_count": len(in_bag),
            "total_discs": len(discs),
            "avg_weight_g": round(sum(weights) / len(weights), 1) if weights else 0,
            "total_bag_value": round(total_bag_value, 2),
            "total_disc_aces": total_disc_aces,
            "categories": bag_categories,
            "stability": [{"label": k, "value": v} for k, v in stab_counts.items()],
            "speed_buckets": [{"label": k, "value": v} for k, v in speed_buckets.items()],
        },
        "summary": {
            "rounds_played": len(rounds) - excluded_rounds_count,
            "solo_rounds_played": len(rounds) - excluded_rounds_count - scr_rounds_count,
            "scramble_rounds_played": scr_rounds_count,
            "rounds_total": len(rounds),
            "excluded_rounds_count": excluded_rounds_count,
            "total_holes": total_holes,
            "unique_courses": len(courses),
            "avg_score": round(sum(eff_scores) / len(eff_scores), 1) if eff_scores else 0,
            "best_score": eff_best["score"] if eff_best else 0,
            "avg_to_par": round(sum(eff_to_par) / len(eff_to_par), 1) if eff_to_par else 0,
            "best_to_par": eff_best["to_par"] if eff_best else 0,
            "best_round_info": eff_best,
            "stats_scope": "18h" if use_18_only else "all",
            "standard_18_rounds_count": len(my_scores_18),
            "non_18_rounds_count": non18_rounds_count,
            "total_birdies": total_birdies,
            "total_aces": max(total_aces, total_disc_aces),
            "total_doubles": total_doubles,
            "total_triples": total_triples,
            "total_fly_bogeys": total_fly_bogeys,
            "score_distribution": lifetime_dist,
            "longest_throw_ft": max(lifetime_throws_ft) if lifetime_throws_ft else 0,
            "avg_throw_ft": round(sum(lifetime_throws_ft) / len(lifetime_throws_ft)) if lifetime_throws_ft else 0,
            "total_obs": total_obs,
            "discs_in_bag": len(in_bag),
        },
    }


def compute_wellness(conn: sqlite3.Connection) -> dict[str, Any]:
    today = dt.date.today()
    this_monday = _monday_of(today)
    d30 = today - dt.timedelta(days=30)

    workouts = [dict(r) for r in conn.execute("SELECT * FROM wellness_workouts ORDER BY date DESC, id DESC").fetchall()]
    daily = [dict(r) for r in conn.execute("SELECT * FROM wellness_daily ORDER BY date DESC").fetchall()]

    week_workouts = week_mins = 0
    mins_30 = cals_30 = 0
    dist_30 = 0.0
    type_counts: dict[str, int] = defaultdict(int)
    type_mins: dict[str, int] = defaultdict(int)
    workout_dates: set[str] = set()
    weekly_mins_map: dict[str, int] = defaultdict(int)

    for w in workouts:
        wd = _parse_date(w["date"])
        dur = int(w.get("duration_mins") or 0)
        cal = int(w.get("calories") or 0)
        dst = _safe_float(w.get("distance_mi"))
        workout_dates.add(w["date"])
        type_counts[w["workout_type"]] += 1
        type_mins[w["workout_type"]] += dur
        wk_lbl = _monday_of(wd).isoformat()
        weekly_mins_map[wk_lbl] += dur

        if wd >= this_monday:
            week_workouts += 1
            week_mins += dur
        if wd >= d30:
            mins_30 += dur
            cals_30 += cal
            dist_30 += dst

    # Consecutive active-day streak ending today or yesterday
    streak = 0
    cursor = today if today.isoformat() in workout_dates else (today - dt.timedelta(days=1))
    while cursor.isoformat() in workout_dates:
        streak += 1
        cursor -= dt.timedelta(days=1)

    # Last 8 weeks active minutes bars
    weekly_bars = []
    for i in range(7, -1, -1):
        ws = this_monday - dt.timedelta(days=7 * i)
        weekly_bars.append({"label": ws.strftime("%b %d"), "value": weekly_mins_map.get(ws.isoformat(), 0)})

    total_mins_all = sum(type_mins.values())
    type_breakdown = [
        {"label": k.replace("_", " ").title(), "value": v, "count": type_counts[k], "pct": round(v / max(1, total_mins_all) * 100.0, 1)}
        for k, v in sorted(type_mins.items(), key=lambda kv: -kv[1])
    ]

    # Daily check-in stats (last 14–30 days)
    recent_daily = [d for d in daily if _parse_date(d["date"]) >= d30]
    weights = [(_parse_date(d["date"]).isoformat(), _safe_float(d["weight_lbs"])) for d in reversed(daily) if d.get("weight_lbs")]
    latest_weight = weights[-1][1] if weights else None
    weight_delta = round(weights[-1][1] - weights[0][1], 1) if len(weights) >= 2 else 0.0

    sleeps = [_safe_float(d["sleep_hours"]) for d in recent_daily if d.get("sleep_hours")]
    waters = [int(d["water_oz"]) for d in recent_daily if d.get("water_oz")]
    steps = [int(d["steps"]) for d in recent_daily if d.get("steps")]
    moods = [int(d["mood"]) for d in recent_daily if d.get("mood")]
    energies = [int(d["energy"]) for d in recent_daily if d.get("energy")]

    daily_asc = list(reversed(daily[:30]))
    trends = {
        "weight": [{"date": d["date"], "label": _parse_date(d["date"]).strftime("%b %d"), "value": _safe_float(d["weight_lbs"])} for d in daily_asc if d.get("weight_lbs")],
        "sleep": [{"date": d["date"], "label": _parse_date(d["date"]).strftime("%b %d"), "value": _safe_float(d["sleep_hours"])} for d in daily_asc if d.get("sleep_hours")],
        "steps": [{"date": d["date"], "label": _parse_date(d["date"]).strftime("%b %d"), "value": int(d["steps"])} for d in daily_asc if d.get("steps")],
        "water": [{"date": d["date"], "label": _parse_date(d["date"]).strftime("%b %d"), "value": int(d["water_oz"])} for d in daily_asc if d.get("water_oz")],
    }

    today_daily = next((d for d in daily if d.get("date") == today.isoformat()), None)
    meds_due_today: list[dict[str, Any]] = []
    meds_stats: dict[str, Any] = {}
    try:
        med_res = compute_medications(conn, today.isoformat())
        meds_due_today = med_res.get("due_today") or []
        meds_stats = med_res.get("stats") or {}
    except Exception:
        meds_due_today = []
        meds_stats = {}

    return {
        "workouts": workouts,
        "daily": daily,
        "today_daily": today_daily,
        "meds_due_today": meds_due_today,
        "meds_stats": meds_stats,
        "weekly_bars": weekly_bars,
        "type_breakdown": type_breakdown,
        "trends": trends,
        "summary": {
            "total_workouts": len(workouts),
            "week_workouts": week_workouts,
            "week_minutes": week_mins,
            "minutes_30d": mins_30,
            "calories_30d": cals_30,
            "distance_30d": round(dist_30, 1),
            "streak_days": streak,
            "latest_weight": latest_weight,
            "weight_delta": weight_delta,
            "avg_sleep": round(sum(sleeps) / len(sleeps), 1) if sleeps else 0,
            "avg_water_oz": round(sum(waters) / len(waters)) if waters else 0,
            "avg_steps": round(sum(steps) / len(steps)) if steps else 0,
            "avg_mood": round(sum(moods) / len(moods), 1) if moods else 0,
            "avg_energy": round(sum(energies) / len(energies), 1) if energies else 0,
        },
    }


def _fmt_duration(sec: int | float | None) -> str:
    s = max(0, int(round(sec or 0)))
    h, rem = divmod(s, 3600)
    m, ss = divmod(rem, 60)
    return f"{h}:{m:02d}:{ss:02d}" if h > 0 else f"{m}:{ss:02d}"


def _fmt_pace(pace_sec: float | None) -> str:
    if not pace_sec or pace_sec <= 0:
        return "—"
    p = int(round(pace_sec))
    return f"{p // 60}:{p % 60:02d}/mi"


def compute_running(conn: sqlite3.Connection, weekly_weeks: int = 12) -> dict[str, Any]:
    weekly_weeks = max(1, min(52, int(weekly_weeks or 12)))
    today = dt.date.today()
    this_monday = _monday_of(today)
    month_start = dt.date(today.year, today.month, 1)
    year_start = dt.date(today.year, 1, 1)

    shoes = [dict(r) for r in conn.execute("SELECT * FROM running_shoes ORDER BY status = 'active' DESC, id ASC").fetchall()]
    shoe_map = {s["id"]: s for s in shoes}
    shoe_miles: dict[int, float] = defaultdict(float)
    shoe_runs: dict[int, int] = defaultdict(int)

    runs_raw = [dict(r) for r in conn.execute("SELECT * FROM runs ORDER BY date DESC, start_time DESC, id DESC").fetchall()]

    total_miles = 0.0
    total_dur = 0
    total_elev = 0.0
    total_cals = 0
    week_miles = 0.0
    week_runs = 0
    month_miles = 0.0
    month_runs = 0
    ytd_miles = 0.0
    ytd_runs = 0
    hrs: list[int] = []
    cads: list[int] = []
    weekly_miles_map: dict[str, float] = defaultdict(float)
    weekly_runs_map: dict[str, int] = defaultdict(int)
    monthly_miles_map: dict[str, float] = defaultdict(float)
    type_miles: dict[str, float] = defaultdict(float)
    type_counts: dict[str, int] = defaultdict(int)
    active_weeks: set[str] = set()

    # PR trackers (18 distances + 6 volume/effort PBs)
    RUN_PB_DISTS = [
        ("400m", "400m", 0.248548, "speed"),
        ("800m", "800m", 0.497097, "speed"),
        ("1k", "1K", 0.621371, "speed"),
        ("1500m", "1,500m", 0.932057, "speed"),
        ("1mi", "1 Mile", 1.0, "speed"),
        ("2k", "2K", 1.24274, "middle"),
        ("3k", "3K", 1.86411, "middle"),
        ("2mi", "2 Mile", 2.0, "middle"),
        ("5k", "5K", 3.10686, "distance"),
        ("4mi", "4 Mile", 4.0, "distance"),
        ("5mi", "5 Mile", 5.0, "distance"),
        ("10k", "10K", 6.21371, "distance"),
        ("15k", "15K", 9.32057, "distance"),
        ("10mi", "10 Mile", 10.0, "distance"),
        ("half", "Half Marathon", 13.1094, "endurance"),
        ("20mi", "20 Mile", 20.0, "endurance"),
        ("marathon", "Marathon", 26.2188, "endurance"),
        ("50k", "50K", 31.0686, "endurance"),
    ]
    dist_pbs: dict[str, dict[str, Any] | None] = {k: None for k, _, _, _ in RUN_PB_DISTS}
    best_1mi: dict[str, Any] | None = None
    best_5k: dict[str, Any] | None = None
    best_10k: dict[str, Any] | None = None
    best_half: dict[str, Any] | None = None
    longest_run: dict[str, Any] | None = None
    longest_dur: dict[str, Any] | None = None
    most_elev: dict[str, Any] | None = None
    fastest_avg: dict[str, Any] | None = None

    def _consider_pb(key: str, sec: float, r_date: str, r_title: str, r_id: int, exact: bool = False) -> None:
        if sec <= 0:
            return
        cur = dist_pbs.get(key)
        if cur is None or sec < cur["value"]:
            dist_pbs[key] = {
                "value": round(sec, 1),
                "label": _fmt_duration(sec),
                "date": r_date,
                "title": r_title,
                "run_id": r_id,
                "source_kind": "exact" if exact else "est",
            }

    def _track_best_segment(track_pts: list[Any], target_mi: float, fallback_pace: float) -> float | None:
        if len(track_pts) < 3 or target_mi <= 0:
            return None
        cd: list[float] = [0.0]
        ct: list[float] = [0.0]
        prev_d = _safe_float(track_pts[0][3] if len(track_pts[0]) > 3 else 0.0)
        for pt in track_pts[1:]:
            if not isinstance(pt, list) or len(pt) < 4:
                continue
            d_now = _safe_float(pt[3], prev_d)
            dd = d_now - prev_d
            if dd <= 0:
                continue
            inst_p = _safe_float(pt[5] if len(pt) > 5 else 0.0)
            seg_p = inst_p if 180.0 <= inst_p <= 1500.0 else fallback_pace
            if seg_p <= 0:
                return None
            cd.append(cd[-1] + dd)
            ct.append(ct[-1] + dd * seg_p)
            prev_d = d_now
        if cd[-1] < target_mi:
            return None
        best_t: float | None = None
        j = 0
        for i in range(len(cd)):
            need = cd[i] + target_mi
            while j < len(cd) and cd[j] < need:
                j += 1
            if j >= len(cd):
                break
            if j > 0 and cd[j] > cd[j - 1]:
                frac = (need - cd[j - 1]) / (cd[j] - cd[j - 1])
                t_end = ct[j - 1] + frac * (ct[j] - ct[j - 1])
            else:
                t_end = ct[j]
            seg_t = t_end - ct[i]
            if seg_t > 0 and (best_t is None or seg_t < best_t):
                best_t = seg_t
        return best_t

    runs: list[dict[str, Any]] = []
    for r in runs_raw:
        try:
            splits = json.loads(r.get("splits_json") or "[]")
            if not isinstance(splits, list):
                splits = []
        except Exception:
            splits = []
        try:
            track = json.loads(r.get("track_json") or "[]")
            if not isinstance(track, list):
                track = []
        except Exception:
            track = []

        dist = round(_safe_float(r.get("distance_mi")), 2)
        dur = int(r.get("duration_sec") or 0)
        elap = int(r.get("elapsed_sec") or dur)
        pace = _safe_float(r.get("pace_sec_per_mi"))
        if pace <= 0 and dist > 0 and dur > 0:
            pace = round(dur / dist, 1)
        elev = round(_safe_float(r.get("elevation_gain_ft")), 0)
        cals = int(r.get("calories") or 0)

        shoe = shoe_map.get(r.get("shoe_id"))
        if shoe:
            shoe_miles[shoe["id"]] += dist
            shoe_runs[shoe["id"]] += 1

        rd = _parse_date(r.get("date"))
        wk = _monday_of(rd).isoformat()
        mo = rd.strftime("%Y-%m")
        active_weeks.add(wk)

        total_miles += dist
        total_dur += dur
        total_elev += elev
        total_cals += cals
        weekly_miles_map[wk] += dist
        weekly_runs_map[wk] += 1
        monthly_miles_map[mo] += dist
        rtype = (r.get("run_type") or "easy").lower()
        type_miles[rtype] += dist
        type_counts[rtype] += 1

        if rd >= this_monday:
            week_miles += dist
            week_runs += 1
        if rd >= month_start:
            month_miles += dist
            month_runs += 1
        if rd >= year_start:
            ytd_miles += dist
            ytd_runs += 1

        if r.get("avg_hr"):
            hrs.append(int(r["avg_hr"]))
        if r.get("avg_cadence"):
            cads.append(int(r["avg_cadence"]))

        # PR updates
        if longest_run is None or dist > longest_run["value"]:
            longest_run = {"value": dist, "label": f"{dist:.2f} mi", "date": r["date"], "title": r["title"], "run_id": r["id"]}
        if dur > 0 and (longest_dur is None or dur > longest_dur["value"]):
            longest_dur = {"value": dur, "label": _fmt_duration(dur), "date": r["date"], "title": r["title"], "run_id": r["id"]}
        if elev > 0 and (most_elev is None or elev > most_elev["value"]):
            most_elev = {"value": elev, "label": f"{int(elev):,} ft", "date": r["date"], "title": r["title"], "run_id": r["id"]}
        if dist >= 1.0 and pace > 0 and (fastest_avg is None or pace < fastest_avg["value"]):
            fastest_avg = {"value": pace, "label": _fmt_pace(pace), "date": r["date"], "title": r["title"], "run_id": r["id"]}

        # Best 1-mile split
        for sp in splits:
            if _safe_float(sp.get("distance_mi")) >= 0.99 and _safe_float(sp.get("pace_sec")) > 0:
                sp_sec = float(sp["pace_sec"])
                _consider_pb("1mi", sp_sec, r["date"], f"{r['title']} (Mi {sp.get('mile', 1)})", r["id"], exact=True)

        # Sliding-window track segment detection + exact race distance checks for all 18 distances
        has_trk = len(track) >= 4
        for pkey, _, tmi, _ in RUN_PB_DISTS:
            if pace <= 0:
                continue
            if 0.97 * tmi <= dist <= 1.04 * tmi and dur > 0:
                adj = dur * (tmi / dist)
                _consider_pb(pkey, adj, r["date"], r["title"], r["id"], exact=True)
            elif dist >= tmi:
                seg_t = _track_best_segment(track, tmi, pace) if has_trk else None
                if seg_t is not None:
                    _consider_pb(pkey, seg_t, r["date"], f"{r['title']} (GPS segment)", r["id"], exact=False)
                elif tmi >= 0.98:
                    _consider_pb(pkey, pace * tmi, r["date"], f"{r['title']} (est.)", r["id"], exact=False)

        best_1mi = dist_pbs.get("1mi")
        best_5k = dist_pbs.get("5k")
        best_10k = dist_pbs.get("10k")
        best_half = dist_pbs.get("half")

        try:
            teammates = json.loads(r.get("teammates_json") or "[]")
            if not isinstance(teammates, list):
                teammates = []
        except Exception:
            teammates = []
        r_out = dict(r)
        r_out.update({
            "distance_mi": dist,
            "duration_sec": dur,
            "elapsed_sec": elap,
            "pace_sec_per_mi": round(pace, 1),
            "pace_str": _fmt_pace(pace),
            "duration_str": _fmt_duration(dur),
            "elapsed_str": _fmt_duration(elap),
            "elevation_gain_ft": elev,
            "shoe_name": shoe["name"] if shoe else "",
            "shoe_color": shoe.get("color_hex", "#ff5000") if shoe else "#ff5000",
            "splits": splits,
            "track": track,
            "teammates": teammates,
            "has_gps": len(track) >= 2,
        })
        r_out.pop("splits_json", None)
        r_out.pop("track_json", None)
        runs.append(r_out)

    # Shoe rollup
    for s in shoes:
        sid = s["id"]
        linked = round(shoe_miles.get(sid, 0.0), 1)
        init_m = round(_safe_float(s.get("initial_miles")), 1)
        max_m = max(1.0, _safe_float(s.get("max_miles"), 400.0))
        tot_m = round(init_m + linked, 1)
        s.update({
            "logged_miles": linked,
            "run_count": shoe_runs.get(sid, 0),
            "total_miles": tot_m,
            "miles_left": round(max(0.0, max_m - tot_m), 1),
            "wear_pct": round(min(100.0, tot_m / max_m * 100.0), 1),
        })

    # Weekly streak
    streak_weeks = 0
    cursor_wk = this_monday if this_monday.isoformat() in active_weeks else (this_monday - dt.timedelta(days=7))
    while cursor_wk.isoformat() in active_weeks:
        streak_weeks += 1
        cursor_wk -= dt.timedelta(days=7)

    # Last N weeks bars (clamped 1..52, i.e., up to 1 year max)
    weekly_bars = []
    for i in range(weekly_weeks - 1, -1, -1):
        ws = this_monday - dt.timedelta(days=7 * i)
        wk_k = ws.isoformat()
        weekly_bars.append({
            "label": ws.strftime("%b %d") if weekly_weeks <= 26 else ws.strftime("%m/%d"),
            "full_label": ws.strftime("%b %d, %Y"),
            "value": round(weekly_miles_map.get(wk_k, 0.0), 1),
            "runs": weekly_runs_map.get(wk_k, 0),
        })

    # Last 6 months bars
    monthly_bars = []
    for i in range(5, -1, -1):
        ms = _add_months(month_start, -i)
        mk = ms.strftime("%Y-%m")
        monthly_bars.append({"label": ms.strftime("%b"), "value": round(monthly_miles_map.get(mk, 0.0), 1)})

    # Pace trend (last 20 runs >= 1.0 mi, oldest -> newest)
    pace_trend = [
        {
            "date": r["date"],
            "label": _parse_date(r["date"]).strftime("%b %d"),
            "value": round(r["pace_sec_per_mi"], 1),
            "pace_str": r["pace_str"],
            "dist": r["distance_mi"],
            "title": r["title"],
        }
        for r in reversed([x for x in runs if x["distance_mi"] >= 1.0 and x["pace_sec_per_mi"] > 0][:20])
    ]

    type_breakdown = [
        {
            "label": k.replace("_", " ").title(),
            "key": k,
            "value": round(v, 1),
            "count": type_counts[k],
            "pct": round(v / max(0.01, total_miles) * 100.0, 1) if total_miles > 0 else 0.0,
        }
        for k, v in sorted(type_miles.items(), key=lambda kv: -kv[1])
    ]

    avg_pace = (total_dur / total_miles) if total_miles > 0 else 0.0

    # Advanced & Data Analyst running telemetry (Riegel predictions, ACWR, pace CV, negative splits, surface averages)
    d7 = today - dt.timedelta(days=7)
    d28 = today - dt.timedelta(days=28)
    mi_7d = sum(r["distance_mi"] for r in runs if _parse_date(r["date"]) >= d7)
    mi_28d = sum(r["distance_mi"] for r in runs if _parse_date(r["date"]) >= d28)
    chronic_wk = mi_28d / 4.0 if mi_28d > 0 else 0.0
    acwr = round(mi_7d / chronic_wk, 2) if chronic_wk > 0 else 0.0

    run_paces = [r["pace_sec_per_mi"] for r in runs if r["distance_mi"] >= 1.0 and r["pace_sec_per_mi"] > 0]
    pace_cv = round((statistics.stdev(run_paces) / statistics.mean(run_paces)) * 100.0, 1) if len(run_paces) >= 2 and statistics.mean(run_paces) > 0 else 0.0
    elev_per_mi = round(total_elev / max(0.01, total_miles), 1) if total_miles > 0 else 0.0

    # Negative-split percentage (runs with >=2 full splits where 2nd half avg pace <= 1st half avg pace)
    neg_cnt = elig_cnt = 0
    for r in runs:
        sp = [s for s in (r.get("splits") or []) if _safe_float(s.get("distance_mi")) >= 0.8 and _safe_float(s.get("pace_sec")) > 0]
        if len(sp) >= 2:
            elig_cnt += 1
            mid = len(sp) // 2
            first_h = sum(float(x["pace_sec"]) for x in sp[:mid]) / max(1, mid)
            sec_h = sum(float(x["pace_sec"]) for x in sp[mid:]) / max(1, len(sp) - mid)
            if sec_h <= first_h:
                neg_cnt += 1
    neg_split_pct = round(neg_cnt / elig_cnt * 100.0, 1) if elig_cnt else 0.0

    # Cardiac efficiency (meters per heartbeat proxy across runs with HR)
    hr_runs = [r for r in runs if r.get("avg_hr") and r["duration_sec"] > 0 and r["distance_mi"] > 0]
    cardiac_eff = 0.0
    if hr_runs:
        total_beats = sum((r["duration_sec"] / 60.0) * float(r["avg_hr"]) for r in hr_runs)
        total_m = sum(r["distance_mi"] * 1609.344 for r in hr_runs)
        cardiac_eff = round(total_m / max(1.0, total_beats), 2)

    # Surface averages
    surf_map: dict[str, dict[str, Any]] = {}
    for r in runs:
        sf = (r.get("surface") or "road").lower()
        sm = surf_map.setdefault(sf, {"surface": sf, "runs": 0, "miles": 0.0, "dur": 0, "elev": 0.0})
        sm["runs"] += 1
        sm["miles"] += r["distance_mi"]
        sm["dur"] += r["duration_sec"]
        sm["elev"] += r["elevation_gain_ft"]
    surface_breakdown = [
        {
            "surface": sm["surface"].title(),
            "runs": sm["runs"],
            "miles": round(sm["miles"], 1),
            "avg_pace_str": _fmt_pace(sm["dur"] / sm["miles"]) if sm["miles"] > 0 else "—",
            "elev_ft": round(sm["elev"], 0),
        }
        for sm in sorted(surf_map.values(), key=lambda x: -x["miles"])
    ]

    # Riegel race predictions from fastest valid effort (5K preferred, else 1mi or longest)
    riegel = None
    ref = best_5k or best_10k or best_1mi
    if ref and ref.get("value"):
        d_ref = 3.10686 if ref is best_5k else (6.21371 if ref is best_10k else 1.0)
        t_ref = float(ref["value"])
        proj = lambda target_d: _fmt_duration(t_ref * ((target_d / d_ref) ** 1.06))
        riegel = {
            "source": f"{'5K' if ref is best_5k else ('10K' if ref is best_10k else '1 mi')} ({ref['label']})",
            "pred_5k": proj(3.10686),
            "pred_10k": proj(6.21371),
            "pred_half": proj(13.1094),
            "pred_marathon": proj(26.2188),
        }

    # Avg volume delta (last 4w vs prior 4w, independent of chart window)
    last_4w = sum(weekly_miles_map.get((this_monday - dt.timedelta(days=7 * i)).isoformat(), 0.0) for i in range(4))
    prev_4w = sum(weekly_miles_map.get((this_monday - dt.timedelta(days=7 * i)).isoformat(), 0.0) for i in range(4, 8))
    vol_delta_pct = round(((last_4w - prev_4w) / prev_4w) * 100.0, 1) if prev_4w > 0 else 0.0

    # Highest weekly & monthly mileage PBs
    best_week = None
    if weekly_miles_map:
        wk_k, wk_v = max(weekly_miles_map.items(), key=lambda kv: kv[1])
        if wk_v > 0:
            best_week = {"value": round(wk_v, 1), "label": f"{wk_v:.1f} mi", "date": wk_k, "title": f"Week of {wk_k}", "run_id": None}
    best_month = None
    if monthly_miles_map:
        mo_k, mo_v = max(monthly_miles_map.items(), key=lambda kv: kv[1])
        if mo_v > 0:
            best_month = {"value": round(mo_v, 1), "label": f"{mo_v:.1f} mi", "date": mo_k, "title": f"Month {mo_k}", "run_id": None}

    run_ov_rows = [dict(r) for r in conn.execute("SELECT * FROM personal_best_overrides WHERE domain='running'").fetchall()]
    run_ov_map = {r["metric_key"]: r for r in run_ov_rows}

    def _build_run_pb(key: str, label: str, group: str, auto_item: dict[str, Any] | None, target_mi: float | None = None) -> dict[str, Any]:
        ov = run_ov_map.get(key)
        if ov:
            pace_str = ""
            if target_mi and ov.get("value_num") and float(ov["value_num"]) > 0:
                pace_str = _fmt_pace(float(ov["value_num"]) / target_mi)
            return {
                "key": key, "label": label, "group": group, "target_mi": target_mi,
                "display_value": ov["display_value"],
                "value": ov["value_num"],
                "pace_str": pace_str,
                "date": ov.get("date") or "",
                "title": ov.get("title") or "Manual override",
                "notes": ov.get("notes") or "",
                "is_override": True,
                "override_id": ov["id"],
                "auto_label": auto_item["label"] if auto_item else "",
                "run_id": auto_item.get("run_id") if auto_item else None,
                "source_kind": "manual",
            }
        if auto_item:
            pace_str = ""
            if target_mi and auto_item.get("value") and float(auto_item["value"]) > 0:
                pace_str = _fmt_pace(float(auto_item["value"]) / target_mi)
            return {
                "key": key, "label": label, "group": group, "target_mi": target_mi,
                "display_value": auto_item["label"],
                "value": auto_item["value"],
                "pace_str": pace_str,
                "date": auto_item.get("date") or "",
                "title": auto_item.get("title") or "",
                "notes": "",
                "is_override": False,
                "override_id": None,
                "auto_label": auto_item["label"],
                "run_id": auto_item.get("run_id"),
                "source_kind": auto_item.get("source_kind", "auto"),
            }
        return {
            "key": key, "label": label, "group": group, "target_mi": target_mi,
            "display_value": "", "value": None, "pace_str": "", "date": "", "title": "",
            "notes": "", "is_override": False, "override_id": None, "auto_label": "",
            "run_id": None, "source_kind": "none",
        }

    personal_bests = [
        _build_run_pb(k, lbl, grp, dist_pbs.get(k), tmi)
        for k, lbl, tmi, grp in RUN_PB_DISTS
    ] + [
        _build_run_pb("longest_run", "Longest Run", "volume", longest_run),
        _build_run_pb("longest_dur", "Longest Time on Feet", "volume", longest_dur),
        _build_run_pb("most_elev", "Most Elevation Gain", "volume", most_elev),
        _build_run_pb("fastest_avg_pace", "Best Avg Run Pace", "volume", fastest_avg),
        _build_run_pb("best_week", "Best Week Mileage", "volume", best_week),
        _build_run_pb("best_month", "Best Month Mileage", "volume", best_month),
    ]

    pb_lookup = {x["key"]: x for x in personal_bests}
    def _to_pr_card(key: str, fallback: dict[str, Any] | None) -> dict[str, Any] | None:
        item = pb_lookup.get(key)
        if item and item["display_value"]:
            return {"value": item["value"], "label": item["display_value"], "date": item["date"], "title": item["title"], "run_id": item.get("run_id"), "is_override": item["is_override"]}
        return fallback

    try:
        saved_people_raw = [dict(r) for r in conn.execute("SELECT * FROM saved_people WHERE is_active=1 ORDER BY is_me DESC, name ASC").fetchall()]
        run_people = []
        for p in saved_people_raw:
            try:
                sports = json.loads(p.get("sports_json") or '["disc_golf","running"]')
            except Exception:
                sports = ["disc_golf", "running"]
            if "running" in sports or not sports:
                p["sports"] = sports
                run_people.append(p)
    except Exception:
        run_people = []

    return {
        "runs": runs,
        "shoes": shoes,
        "saved_people": run_people,
        "weekly_weeks": weekly_weeks,
        "weekly_bars": weekly_bars,
        "monthly_bars": monthly_bars,
        "pace_trend": pace_trend,
        "type_breakdown": type_breakdown,
        "surface_breakdown": surface_breakdown,
        "riegel": riegel,
        "personal_bests": personal_bests,
        "analyst": {
            "miles_7d": round(mi_7d, 1),
            "miles_28d": round(mi_28d, 1),
            "chronic_weekly_mi": round(chronic_wk, 1),
            "acwr": acwr,
            "pace_cv_pct": pace_cv,
            "elev_per_mi": elev_per_mi,
            "negative_split_pct": neg_split_pct,
            "cardiac_eff_m_per_beat": cardiac_eff,
            "volume_4w_delta_pct": vol_delta_pct,
            "avg_calories_per_mi": round(total_cals / max(0.01, total_miles), 0) if total_miles > 0 else 0,
        },
        "prs": {
            "fastest_1mi": _to_pr_card("1mi", best_1mi),
            "fastest_5k": _to_pr_card("5k", best_5k),
            "fastest_10k": _to_pr_card("10k", best_10k),
            "fastest_half": _to_pr_card("half", best_half),
            "fastest_marathon": _to_pr_card("marathon", dist_pbs.get("marathon")),
            "longest_run": _to_pr_card("longest_run", longest_run),
            "most_elev": _to_pr_card("most_elev", most_elev),
            "fastest_avg_pace": _to_pr_card("fastest_avg_pace", fastest_avg),
        },
        "summary": {
            "total_runs": len(runs),
            "total_miles": round(total_miles, 1),
            "total_duration_sec": total_dur,
            "total_duration_str": _fmt_duration(total_dur),
            "total_elevation_ft": round(total_elev, 0),
            "total_calories": total_cals,
            "avg_pace_sec": round(avg_pace, 1),
            "avg_pace_str": _fmt_pace(avg_pace),
            "avg_distance_mi": round(total_miles / max(1, len(runs)), 2) if runs else 0.0,
            "avg_hr": round(sum(hrs) / len(hrs)) if hrs else None,
            "avg_cadence": round(sum(cads) / len(cads)) if cads else None,
            "week_miles": round(week_miles, 1),
            "week_runs": week_runs,
            "month_miles": round(month_miles, 1),
            "month_runs": month_runs,
            "ytd_miles": round(ytd_miles, 1),
            "ytd_runs": ytd_runs,
            "weekly_streak": streak_weeks,
            "active_shoes": sum(1 for s in shoes if s["status"] == "active"),
            "gps_runs": sum(1 for r in runs if r["has_gps"]),
        },
    }


def compute_subscriptions(conn: sqlite3.Connection) -> dict[str, Any]:
    today = dt.date.today()
    yr_start = f"{today.year}-01-01"
    settings = get_settings(conn)

    accounts = [dict(r) for r in conn.execute("SELECT id, name, type, balance FROM accounts WHERE is_active = 1").fetchall()]
    acc_map = {a["id"]: a for a in accounts}

    subs = [dict(r) for r in conn.execute("SELECT * FROM subscriptions ORDER BY status IN ('active','trial') DESC, next_due_date ASC, id ASC").fetchall()]
    charges_raw = [
        dict(r)
        for r in conn.execute(
            """SELECT c.*, s.name AS sub_name, s.color_hex, s.category, a.name AS account_name
            FROM subscription_charges c
            LEFT JOIN subscriptions s ON c.subscription_id = s.id
            LEFT JOIN accounts a ON c.account_id = a.id
            ORDER BY c.charge_date DESC, c.id DESC
            LIMIT 60"""
        ).fetchall()
    ]

    paid_ytd_by_sub: dict[int, float] = defaultdict(float)
    cnt_by_sub: dict[int, int] = defaultdict(int)
    vals_by_sub: dict[int, list[float]] = defaultdict(list)
    last_amt_by_sub: dict[int, float] = {}
    auto_paid_ytd = 0.0
    for ch in conn.execute("SELECT subscription_id, charge_date, amount FROM subscription_charges ORDER BY charge_date DESC, id DESC").fetchall():
        sid_c = ch["subscription_id"]
        amt_c = _safe_float(ch["amount"])
        cnt_by_sub[sid_c] += 1
        vals_by_sub[sid_c].append(amt_c)
        if sid_c not in last_amt_by_sub:
            last_amt_by_sub[sid_c] = amt_c
        if str(ch["charge_date"]) >= yr_start:
            paid_ytd_by_sub[sid_c] += amt_c
            auto_paid_ytd += amt_c

    monthly_burn = 0.0
    paused_savings_mo = 0.0
    due_7d_total = 0.0
    due_7d_count = 0
    due_30d_total = 0.0
    active_count = 0
    auto_pay_count = 0
    trial_count = 0
    paused_count = 0
    missing_due_count = 0
    paid_early_count = 0

    cat_mo: dict[str, float] = defaultdict(float)
    type_mo: dict[str, float] = defaultdict(float)
    upcoming_14d: list[dict[str, Any]] = []

    for s in subs:
        base_amt = round(_safe_float(s.get("amount")), 2)
        prev_vals = vals_by_sub.get(s["id"], [])
        is_var = bool(s.get("is_variable"))
        is_var_avg = bool(is_var and len(prev_vals) > 0)
        avg_amt = round(sum(prev_vals) / len(prev_vals), 2) if prev_vals else base_amt
        amt = avg_amt if is_var_avg else base_amt
        split_n = max(1, int(s.get("split_count") or 1))
        your_amt = round(amt / split_n, 2)
        charge_amt = your_amt if s.get("charge_mode") == "share" else amt
        freq = s.get("frequency") or "monthly"
        cdays = int(s.get("custom_days") or 30)
        mo_cost = round(monthly_equivalent(charge_amt, freq, cdays), 2)
        yr_cost = round(mo_cost * 12.0, 2)
        nd = _parse_date(s.get("next_due_date"))
        days_until = (nd - today).days
        early_pd = str(s.get("early_paid_date") or "")[:10]
        early_for = str(s.get("early_paid_for_due") or "")[:10]
        days_early = 0
        is_paid_early = False
        if early_pd and early_for:
            try:
                ep_d = _parse_date(early_pd)
                ef_d = _parse_date(early_for)
                if ep_d < ef_d and (today - ep_d).days <= 35:
                    is_paid_early = True
                    days_early = (ef_d - ep_d).days
            except Exception:
                pass
        has_due_day = bool(s.get("due_day"))
        is_confirmed = bool(s.get("due_date_confirmed"))
        needs_due_date = s["status"] in ("active", "trial") and not is_confirmed

        acc = acc_map.get(s.get("account_id"))
        s.update({
            "amount": amt,
            "base_amount": base_amt,
            "avg_amount": avg_amt if prev_vals else None,
            "avg_sample_count": len(prev_vals),
            "last_charge_amount": round(last_amt_by_sub[s["id"]], 2) if s["id"] in last_amt_by_sub else None,
            "is_variable_avg": is_var_avg,
            "your_amount": your_amt,
            "effective_charge": charge_amt,
            "monthly_cost": mo_cost,
            "annual_cost": yr_cost,
            "frequency_label": frequency_label(freq, cdays),
            "account_name": acc["name"] if acc else "Unassigned",
            "account_type": acc["type"] if acc else "",
            "days_until": days_until,
            "is_overdue": s["status"] in ("active", "trial") and days_until < 0,
            "is_due_soon": s["status"] in ("active", "trial") and 0 <= days_until <= int(s.get("reminder_days") or 3),
            "is_paid_early": is_paid_early,
            "days_early": days_early,
            "early_paid_date": early_pd or None,
            "early_paid_for_due": early_for or None,
            "due_day": int(s["due_day"]) if s.get("due_day") else None,
            "due_date_confirmed": 1 if is_confirmed else 0,
            "needs_due_date": needs_due_date,
            "charge_count": cnt_by_sub.get(s["id"], 0),
            "total_paid_ytd": round(paid_ytd_by_sub.get(s["id"], 0.0), 2),
        })
        if needs_due_date:
            missing_due_count += 1
        if is_paid_early:
            paid_early_count += 1

        if s["status"] == "active":
            active_count += 1
            monthly_burn += mo_cost
            cat_mo[s["category"] or "Other"] += mo_cost
            type_mo[s["sub_type"] or "subscription"] += mo_cost
            if s["auto_deduct"]:
                auto_pay_count += 1
        elif s["status"] == "trial":
            trial_count += 1
            monthly_burn += mo_cost
            cat_mo[s["category"] or "Other"] += mo_cost
            type_mo[s["sub_type"] or "subscription"] += mo_cost
            if s["auto_deduct"]:
                auto_pay_count += 1
        elif s["status"] == "paused":
            paused_count += 1
            paused_savings_mo += mo_cost

        if s["status"] in ("active", "trial"):
            if days_until <= 7:
                due_7d_total += charge_amt
                due_7d_count += 1
            if days_until <= 30:
                due_30d_total += charge_amt
            if days_until <= 14:
                upcoming_14d.append(s)

    upcoming_14d.sort(key=lambda x: (x["days_until"], -x["effective_charge"]))

    # 12-month projected cash outflow bars
    proj_months = []
    for i in range(12):
        ms = _add_months(dt.date(today.year, today.month, 1), i)
        me = _add_months(ms, 1) - dt.timedelta(days=1)
        mo_sum = 0.0
        for s in subs:
            if s["status"] not in ("active", "trial"):
                continue
            cur_d = _parse_date(s["next_due_date"])
            freq = s.get("frequency") or "monthly"
            cdays = int(s.get("custom_days") or 30)
            steps = 0
            while cur_d <= me and steps < 60:
                if cur_d >= ms:
                    mo_sum += s["effective_charge"]
                cur_d = advance_due_date(cur_d, freq, cdays)
                steps += 1
        proj_months.append({"label": ms.strftime("%b '%y"), "value": round(mo_sum, 2)})

    cat_breakdown = [
        {"label": k, "value": round(v, 2), "pct": round(v / max(0.01, monthly_burn) * 100.0, 1) if monthly_burn > 0 else 0.0}
        for k, v in sorted(cat_mo.items(), key=lambda kv: -kv[1])
    ]
    type_breakdown = [
        {"label": k.replace("_", " ").title(), "key": k, "value": round(v, 2), "pct": round(v / max(0.01, monthly_burn) * 100.0, 1) if monthly_burn > 0 else 0.0}
        for k, v in sorted(type_mo.items(), key=lambda kv: -kv[1])
    ]

    return {
        "subscriptions": subs,
        "charges": charges_raw,
        "upcoming_14d": upcoming_14d,
        "category_breakdown": cat_breakdown,
        "type_breakdown": type_breakdown,
        "monthly_projection": proj_months,
        "auto_process_enabled": settings.get("auto_process_subscriptions", "true") == "true",
        "summary": {
            "total_count": len(subs),
            "active_count": active_count,
            "auto_pay_count": auto_pay_count,
            "trial_count": trial_count,
            "paused_count": paused_count,
            "monthly_burn": round(monthly_burn, 2),
            "annual_burn": round(monthly_burn * 12.0, 2),
            "due_7d_total": round(due_7d_total, 2),
            "due_7d_count": due_7d_count,
            "due_30d_total": round(due_30d_total, 2),
            "auto_paid_ytd": round(auto_paid_ytd, 2),
            "paused_savings_mo": round(paused_savings_mo, 2),
            "missing_due_count": missing_due_count,
            "paid_early_count": paid_early_count,
        },
    }


def _score_band(score: int | None) -> tuple[str, str]:
    if not score:
        return "Unrated", "#656f78"
    if score >= 800:
        return "Exceptional", "#00c805"
    if score >= 740:
        return "Very Good", "#22c55e"
    if score >= 670:
        return "Good", "#38bdf8"
    if score >= 580:
        return "Fair", "#f5b942"
    return "Poor", "#ff5000"


def compute_credit(conn: sqlite3.Connection) -> dict[str, Any]:
    today = dt.date.today()
    settings = get_settings(conn)
    target_score = int(_safe_float(settings.get("credit_target_score"), 750))
    util_target = _safe_float(settings.get("credit_util_target_pct"), 10.0)
    checkin_days = max(1, int(_safe_float(settings.get("credit_checkin_days"), 30)))

    rows = [dict(r) for r in conn.execute("SELECT * FROM credit_scores ORDER BY date DESC, id DESC").fetchall()]
    by_bureau: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_bureau[(r.get("bureau") or "other").lower()].append(r)

    bureaus = {}
    latest_scores = []
    for bkey in ("experian", "equifax", "transunion"):
        b_rows = by_bureau.get(bkey, [])
        if b_rows:
            latest = b_rows[0]
            prev = b_rows[1] if len(b_rows) >= 2 else None
            delta = (int(latest["score"]) - int(prev["score"])) if prev else 0
            band, color = _score_band(int(latest["score"]))
            bureaus[bkey] = {
                "bureau": bkey,
                "label": bkey.title(),
                "score": int(latest["score"]),
                "delta": delta,
                "model": latest.get("model") or "FICO 8",
                "source": latest.get("source") or "",
                "date": latest["date"],
                "band": band,
                "color": color,
                "count": len(b_rows),
            }
            latest_scores.append(int(latest["score"]))
        else:
            bureaus[bkey] = {
                "bureau": bkey, "label": bkey.title(), "score": None, "delta": 0,
                "model": "", "source": "", "date": None, "band": "Not logged", "color": "#656f78", "count": 0,
            }

    avg_score = round(sum(latest_scores) / len(latest_scores)) if latest_scores else None
    spread = (max(latest_scores) - min(latest_scores)) if len(latest_scores) >= 2 else 0
    avg_band, avg_color = _score_band(avg_score)
    latest_date = rows[0]["date"] if rows else None
    days_since = (today - _parse_date(latest_date)).days if latest_date else None

    # Trends sorted oldest -> newest
    trends: dict[str, list[dict[str, Any]]] = {"experian": [], "equifax": [], "transunion": [], "average": []}
    date_avg: dict[str, list[int]] = defaultdict(list)
    for r in reversed(rows):
        bk = (r.get("bureau") or "other").lower()
        pt = {"date": r["date"], "label": _parse_date(r["date"]).strftime("%b %d"), "value": int(r["score"]), "model": r.get("model") or ""}
        if bk in trends:
            trends[bk].append(pt)
        date_avg[r["date"]].append(int(r["score"]))
    for ds in sorted(date_avg.keys()):
        vals = date_avg[ds]
        trends["average"].append({"date": ds, "label": _parse_date(ds).strftime("%b %d"), "value": round(sum(vals) / len(vals), 1)})

    # Live credit card utilization from accounts table
    cards = [
        dict(r)
        for r in conn.execute(
            "SELECT id, name, balance, credit_limit, apr, due_day, monthly_payment FROM accounts WHERE type = 'credit_card' AND is_active = 1 ORDER BY balance DESC"
        ).fetchall()
    ]
    total_cc_bal = sum(_safe_float(c["balance"]) for c in cards)
    total_cc_lim = sum(_safe_float(c["credit_limit"]) for c in cards)
    live_util = round((total_cc_bal / total_cc_lim) * 100.0, 1) if total_cc_lim > 0 else 0.0
    for c in cards:
        bal = _safe_float(c["balance"])
        lim = _safe_float(c["credit_limit"])
        c["util_pct"] = round((bal / lim) * 100.0, 1) if lim > 0 else 0.0
        c["to_30_pct"] = round(max(0.0, bal - lim * 0.30), 2) if lim > 0 else 0.0
        c["to_10_pct"] = round(max(0.0, bal - lim * 0.10), 2) if lim > 0 else 0.0

    # Latest factor snapshot (most recent entry carrying factors)
    latest_factors = next(
        (r for r in rows if any(r.get(k) is not None for k in ("hard_inquiries", "open_accounts", "oldest_age_months", "payment_history_pct", "derogatory_marks"))),
        None,
    )

    return {
        "scores": rows,
        "bureaus": bureaus,
        "trends": trends,
        "cards": cards,
        "latest_factors": latest_factors,
        "paydown_targets": {
            "to_30": round(max(0.0, total_cc_bal - total_cc_lim * 0.30), 2) if total_cc_lim > 0 else 0.0,
            "to_10": round(max(0.0, total_cc_bal - total_cc_lim * 0.10), 2) if total_cc_lim > 0 else 0.0,
            "to_1": round(max(0.0, total_cc_bal - total_cc_lim * 0.01), 2) if total_cc_lim > 0 else 0.0,
            "target_util_pct": util_target,
            "to_custom": round(max(0.0, total_cc_bal - total_cc_lim * (util_target / 100.0)), 2) if total_cc_lim > 0 else 0.0,
        },
        "summary": {
            "avg_score": avg_score,
            "band": avg_band,
            "band_color": avg_color,
            "spread": spread,
            "target_score": target_score,
            "points_to_target": max(0, target_score - avg_score) if avg_score is not None else None,
            "live_util_pct": live_util,
            "total_cc_balance": round(total_cc_bal, 2),
            "total_cc_limit": round(total_cc_lim, 2),
            "available_credit": round(max(0.0, total_cc_lim - total_cc_bal), 2),
            "latest_date": latest_date,
            "days_since_update": days_since,
            "checkin_interval_days": checkin_days,
            "is_stale": (days_since is not None and days_since >= checkin_days) or latest_date is None,
            "total_entries": len(rows),
        },
    }


def _next_repeat_date(iso_date: str, repeat_rule: str) -> str:
    """Compute the next due date for a recurring reminder."""
    import calendar as cal_mod
    base = _parse_date(iso_date) if iso_date else dt.date.today()
    r = (repeat_rule or "").strip().lower()
    if r == "daily":
        return (base + dt.timedelta(days=1)).isoformat()
    if r == "weekdays":
        nxt = base + dt.timedelta(days=1)
        while nxt.weekday() >= 5:
            nxt += dt.timedelta(days=1)
        return nxt.isoformat()
    if r == "weekly":
        return (base + dt.timedelta(days=7)).isoformat()
    if r == "biweekly":
        return (base + dt.timedelta(days=14)).isoformat()
    if r == "monthly":
        mo = base.month + 1
        yr = base.year + (1 if mo > 12 else 0)
        mo = 1 if mo > 12 else mo
        day = min(base.day, cal_mod.monthrange(yr, mo)[1])
        return dt.date(yr, mo, day).isoformat()
    if r == "yearly":
        yr = base.year + 1
        day = min(base.day, cal_mod.monthrange(yr, base.month)[1])
        return dt.date(yr, base.month, day).isoformat()
    return ""


import time as _time

_REM_RECONCILE_AT = float("-inf")
_REM_RECONCILE_EVERY_S = 120.0  # at most once per 2 minutes


def compute_reminders(conn: sqlite3.Connection) -> dict[str, Any]:
    """Full-featured Reminders hub combining native Apple Reminders/Todoist-style tasks
    with toggleable read-only feeds from Assignments, Bills/BNPL, Subscriptions, Upkeep,
    Appointments, Vehicles, Work Shifts, Goals, Synced Calendars, and Spark Dec 31."""
    import calendar as cal_mod
    settings = get_settings(conn)
    disabled = {x.strip() for x in (settings.get("disabled_sections") or "").split(",") if x.strip()}
    today = dt.date.today()
    today_s = today.isoformat()
    tomorrow_s = (today + dt.timedelta(days=1)).isoformat()
    plus7_s = (today + dt.timedelta(days=7)).isoformat()
    minus7_s = (today - dt.timedelta(days=7)).isoformat()
    minus30_s = (today - dt.timedelta(days=30)).isoformat()

    toggles = {
        # Integrations hub: catalog source id -> reminder-feed key used below
        "assignments": integration_on(settings, "reminders", "school"),
        "bills": integration_on(settings, "reminders", "bills"),
        "subscriptions": integration_on(settings, "reminders", "subscriptions"),
        "upkeep": integration_on(settings, "reminders", "upkeep"),
        "appointments": integration_on(settings, "reminders", "appointments"),
        "vehicles": integration_on(settings, "reminders", "vehicles"),
        "shifts": integration_on(settings, "reminders", "shifts"),
        "goals": integration_on(settings, "reminders", "goals"),
        "calendar": integration_on(settings, "reminders", "feeds"),
        "spark_odo": integration_on(settings, "reminders", "spark_odo"),
        "contact_lenses": integration_on(settings, "reminders", "contact_lenses"),
    }

    # Proactively reconcile transfers, Loan # match codes, auto-pays & reminders so Reminders is always accurate
    from .subscriptions import find_account_payment_in_cycle, reconcile_early_payments
    from .transfer_matcher import match_loan_payments, match_transfers
    # Throttled: these matchers WRITE to the DB, so don't re-run them on every page load.
    global _REM_RECONCILE_AT
    _now = _time.monotonic()
    if _now - _REM_RECONCILE_AT >= _REM_RECONCILE_EVERY_S:
        _REM_RECONCILE_AT = _now
        try:
            match_transfers(conn)
            match_loan_payments(conn, require_enabled=True)
            reconcile_early_payments(conn, as_of_date=today)
        except Exception:
            pass

    lists = [dict(r) for r in conn.execute("SELECT * FROM reminder_lists ORDER BY sort_order ASC, id ASC").fetchall()]
    list_map = {int(l["id"]): l for l in lists}

    raw_rems = [dict(r) for r in conn.execute("SELECT * FROM reminders ORDER BY is_completed ASC, due_date ASC, priority DESC, id DESC").fetchall()]
    items: list[dict[str, Any]] = []
    tags_set: set[str] = set()
    completed_7d = 0
    completed_30d = 0
    comp_durations_days: list[float] = []
    active_by_list: dict[str, int] = defaultdict(int)
    active_by_priority: dict[int, int] = defaultdict(int)
    total_est_mins_today = 0

    for r in raw_rems:
        try:
            subtasks = json.loads(r.get("subtasks_json") or "[]")
            if not isinstance(subtasks, list):
                subtasks = []
        except Exception:
            subtasks = []
        st_total = len(subtasks)
        st_done = sum(1 for st in subtasks if isinstance(st, dict) and st.get("done"))
        tlist = [t.strip() for t in str(r.get("tags") or "").split(",") if t.strip()]
        for t in tlist:
            tags_set.add(t)
        linfo = list_map.get(int(r["list_id"])) if r.get("list_id") else None
        due_d = str(r.get("due_date") or "").strip()
        is_done = bool(r.get("is_completed"))
        is_overdue = (not is_done) and bool(due_d) and due_d < today_s
        days_left = (_parse_date(due_d) - today).days if due_d else None

        if is_done:
            ca = str(r.get("completed_at") or "")[:10]
            if ca >= minus7_s:
                completed_7d += 1
            if ca >= minus30_s:
                completed_30d += 1
            if ca and r.get("created_at"):
                try:
                    c_dt = _parse_date(str(r["created_at"])[:10])
                    f_dt = _parse_date(ca)
                    comp_durations_days.append(max(0.0, float((f_dt - c_dt).days)))
                except Exception:
                    pass
        else:
            active_by_list[linfo["name"] if linfo else "Inbox"] += 1
            active_by_priority[int(r.get("priority") or 0)] += 1
            if due_d and due_d <= today_s:
                total_est_mins_today += int(r.get("est_minutes") or 0)

        items.append({
            **r,
            "source": "reminder",
            "source_label": linfo["name"] if linfo else "Inbox",
            "source_icon": linfo["icon"] if linfo else "📥",
            "source_color": linfo["color_hex"] if linfo else "#3b82f6",
            "is_external": False,
            "nav": "reminders",
            "subtasks": subtasks,
            "subtasks_total": st_total,
            "subtasks_done": st_done,
            "tags_list": tlist,
            "is_overdue": is_overdue,
            "days_left": days_left,
        })

    # External read-only items from every hub module (individually toggleable!)
    external_items: list[dict[str, Any]] = []
    source_counts: dict[str, int] = defaultdict(int)

    def _ext(src: str, ext_id: str, title: str, due_date: str, due_time: str = "", subtitle: str = "", color: str = "#60a5fa", icon: str = "📌", priority: int = 1, nav: str = "overview", amount: float | None = None, label: str = "", extra: dict[str, Any] | None = None):
        is_od = bool(due_date) and due_date < today_s
        dl = (_parse_date(due_date) - today).days if due_date else None
        source_counts[src] += 1
        if not toggles.get(src, False):
            return
        external_items.append({
            "id": f"ext-{src}-{ext_id}",
            "source": src,
            "source_label": label or src.replace("_", " ").title(),
            "source_icon": icon,
            "source_color": color,
            "is_external": True,
            "is_completed": 0,
            "is_flagged": 1 if is_od or priority >= 3 else 0,
            "priority": priority,
            "title": title,
            "notes": subtitle,
            "due_date": due_date or "",
            "due_time": due_time or "",
            "is_overdue": is_od,
            "days_left": dl,
            "nav": nav,
            "amount": amount,
            "tags_list": [],
            "subtasks": [],
            "subtasks_total": 0,
            "subtasks_done": 0,
            "repeat_rule": "",
            **(extra or {}),
        })

    # 1. School Assignments
    if "assignments" not in disabled:
        # Finished work never shows: the same four statuses School, the notifier and the phone treat as closed.
        for r in conn.execute("SELECT id, title, course_label, due_date, due_time, priority, status FROM assignments WHERE LOWER(COALESCE(status, 'todo')) NOT IN ('done', 'completed', 'submitted', 'graded') AND due_date IS NOT NULL AND due_date != ''").fetchall():
            pr = {"urgent": 4, "high": 3, "medium": 2, "low": 1}.get(str(r["priority"] or "").lower(), 2)
            _ext("assignments", str(r["id"]), r["title"], r["due_date"], r["due_time"] or "", r["course_label"] or "Assignment", "#a78bfa", "📚", pr, "assignments",
                 label="School", extra={"assignment_id": r["id"], "course_label": r["course_label"] or ""})

    # 2. Finance Bills & Pay-in-4 (skip paid-in-cycle, $0 balance, and deferred accounts)
    acc_cols_rem = {r["name"] for r in conn.execute("PRAGMA table_info(accounts)").fetchall()}
    sel_pmc_rem = "COALESCE(payment_match_code, '') AS payment_match_code" if "payment_match_code" in acc_cols_rem else "'' AS payment_match_code"
    sel_def_rem = "COALESCE(is_deferred, 0) AS is_deferred" if "is_deferred" in acc_cols_rem else "0 AS is_deferred"
    sel_psd_rem = "payment_start_date" if "payment_start_date" in acc_cols_rem else "NULL AS payment_start_date"
    try:
        from .subscriptions import load_due_overrides as _load_due_ovs_rem
        _due_ovs_rem = _load_due_ovs_rem(conn)
    except Exception:
        _due_ovs_rem = {}
    for r in conn.execute(
        f"""SELECT id, name, institution, type, balance, mask, next_due_date, monthly_payment, original_amount,
                   installments_total, due_day, {sel_pmc_rem}, {sel_def_rem}, {sel_psd_rem}
            FROM accounts
            WHERE is_active=1 AND type IN ('credit_card','pay_in_4','car_loan','student_loan','personal_loan','loan')"""
    ).fetchall():
        rd = dict(r)
        if _safe_float(rd.get("balance")) <= 0:
            continue
        psd_s = str(rd.get("payment_start_date") or "").strip()
        if int(rd.get("is_deferred") or 0) == 1 or (psd_s and psd_s > today_s):
            continue
        due_s = str(rd.get("next_due_date") or "").strip()
        _ov_d = _acc_due_override(conn, rd, _due_ovs_rem) if rd["type"] != "pay_in_4" else None
        if _ov_d:
            due_s = _ov_d.isoformat()
        elif not due_s and rd.get("due_day"):
            dd = min(int(rd["due_day"]), cal_mod.monthrange(today.year, today.month)[1])
            cand = dt.date(today.year, today.month, dd)
            if cand < today - dt.timedelta(days=5):
                mo = today.month + 1
                yr = today.year + (1 if mo > 12 else 0)
                mo = 1 if mo > 12 else mo
                cand = dt.date(yr, mo, min(int(rd["due_day"]), cal_mod.monthrange(yr, mo)[1]))
            due_s = cand.isoformat()
        if due_s and due_s <= (today + dt.timedelta(days=45)).isoformat():
            due_d_obj = _parse_date(due_s)
            if not _ov_d and find_account_payment_in_cycle(conn, rd, due_d_obj, window_days=25):
                continue
            amt = _safe_float(rd.get("monthly_payment"))
            if amt <= 0 and rd["type"] == "pay_in_4" and rd.get("installments_total"):
                amt = _safe_float(rd.get("original_amount")) / max(1, int(rd["installments_total"]))
            _ext("bills", str(rd["id"]), f"Pay {rd['name']}", due_s, "", f"{rd['type'].replace('_', ' ').title()}{f' • ${amt:,.2f}' if amt > 0 else ''}", "#ff5000", "💳", 3, "accounts", amt)

    # 3. Subscriptions & Auto-Pay
    if "subscriptions" not in disabled:
        for sb in compute_subscriptions(conn)["subscriptions"]:
            if sb["status"] in ("active", "trial") and sb.get("days_until") is not None and sb["days_until"] <= 30:
                _ext("subscriptions", str(sb["id"]), f"{sb['name']} renewal", sb["next_due_date"], "", f"${sb['effective_charge']:,.2f} • {'Auto-pay' if sb['auto_deduct'] else 'Manual'}", "#ec4899", "↻", 2, "subscriptions", sb["effective_charge"])

    # 4. Appointments (Calendar) & Upkeep (Vehicles)
    if "vehicles" not in disabled:
        for u in compute_schedule(conn)["upkeep"]:
            if u.get("days_left") is not None and u["days_left"] <= 30:
                _ext("upkeep", str(u["id"]), u["title"], u["next_due_date"], "", u.get("interval_label") or "Recurring upkeep", "#f5b942", "🧹", 3 if u["status"] == "overdue" else 1, "vehicles")
    if "calendar" not in disabled:
        for ap in conn.execute("SELECT id, title, date, time, location FROM appointments WHERE status='upcoming' AND date >= ? AND date <= ?", (minus7_s, (today + dt.timedelta(days=45)).isoformat())).fetchall():
            _ext("appointments", str(ap["id"]), ap["title"], ap["date"], ap["time"] or "", ap["location"] or "Appointment", "#14b8a6", "◷", 2, "calendar")

    # 5. Vehicle Maintenance Due Soon / Overdue
    if "vehicles" not in disabled:
        for v in compute_vehicles(conn)["vehicles"]:
            for m in v["maintenance"]:
                if m["status"] in ("overdue", "due_soon"):
                    sub = f"{v['name']} • {m['status'].replace('_', ' ').title()}"
                    due_d = m.get("next_due_date") or today_s
                    m_label = m.get("name") or m.get("title") or "Maintenance"
                    _ext("vehicles", str(m["id"]), f"{v['name']}: {m_label}", due_d, "", sub, "#f59e0b", "🚗", 3 if m["status"] == "overdue" else 2, "vehicles")

    # 6. Work Shifts (next 14 days)
    if "work_schedule" not in disabled:
        for sh in conn.execute("SELECT id, job_name, date, start_time, end_time FROM work_shifts WHERE status='scheduled' AND date >= ? AND date <= ?", (today_s, (today + dt.timedelta(days=14)).isoformat())).fetchall():
            _ext("shifts", str(sh["id"]), f"Shift: {sh['job_name'] or 'Work'}", sh["date"], sh["start_time"] or "", f"{sh['start_time']}–{sh['end_time']}", "#3b82f6", "💼", 1, "work_schedule")

    # 7. Savings Goals with target date
    if "goals" not in disabled:
        for g in conn.execute("SELECT id, name, target_date, target_amount, current_amount FROM goals WHERE target_date IS NOT NULL AND target_date != '' AND current_amount < target_amount").fetchall():
            _ext("goals", str(g["id"]), f"Goal: {g['name']}", g["target_date"], "", f"${_safe_float(g['current_amount']):,.0f} / ${_safe_float(g['target_amount']):,.0f}", "#22c55e", "◎", 1, "goals")

    # 8. Synced External Calendars (.ics / iCloud / Google)
    if "calendar" not in disabled:
        for er in conn.execute("SELECT id, title, start_date, start_time, location, color_hex FROM external_events WHERE start_date >= ? AND start_date <= ? ORDER BY start_date ASC LIMIT 60", (today_s, (today + dt.timedelta(days=30)).isoformat())).fetchall():
            _ext("calendar", str(er["id"]), er["title"], er["start_date"], er["start_time"] or "", er["location"] or "Synced calendar event", er["color_hex"] or "#38bdf8", "📅", 1, "calendar")

    # 9. Spark Dec 31 Odometer Photo
    if "spark" not in disabled:
        srem = _spark_odo_reminder(settings, today, conn)
        if not srem["is_done"] and not srem["is_dismissed"] and srem["is_active_window"]:
            _ext("spark_odo", str(srem["year"]), srem["title"], srem["due_date"], "", "Annual Schedule C tax mileage proof", "#f5b942", "📸", 4 if srem["days_until"] <= 3 else 3, "spark")

    # 10. Contact Lenses (replacement due/overdue + low/out reorder alerts)
    if "wellness" not in disabled:
        cl_rem = _contact_lens_alerts(settings, today)
        for al in cl_rem.get("alerts") or []:
            _ext("contact_lenses", al["id"], al["title"], al["date"], "", al["detail"], al["color"], "👁", al["priority"], "wellness")

    all_active = [x for x in items if not x["is_completed"]] + external_items
    smart_counts = {
        "today": sum(1 for x in all_active if x.get("due_date") and x["due_date"] <= today_s),
        "overdue": sum(1 for x in all_active if x.get("is_overdue")),
        "scheduled": sum(1 for x in all_active if x.get("due_date")),
        "flagged": sum(1 for x in all_active if x.get("is_flagged")),
        "all": len(all_active),
        "inbox": sum(1 for x in items if not x["is_completed"] and not x.get("due_date")),
        "completed": sum(1 for x in items if x["is_completed"]),
    }

    # Analyst: workload minutes over next 7 days + completion rate
    upcoming_load = []
    for i in range(7):
        d_s = (today + dt.timedelta(days=i)).isoformat()
        day_label = (today + dt.timedelta(days=i)).strftime("%a %d")
        cnt = sum(1 for x in all_active if x.get("due_date") == d_s)
        mins = sum(int(x.get("est_minutes") or 0) for x in items if not x["is_completed"] and x.get("due_date") == d_s)
        upcoming_load.append({"date": d_s, "label": day_label, "count": cnt, "minutes": mins})

    total_native = len(items)
    comp_rate = round(sum(1 for x in items if x["is_completed"]) / total_native * 100.0, 1) if total_native else 0.0
    avg_days_to_done = round(sum(comp_durations_days) / len(comp_durations_days), 1) if comp_durations_days else 0.0

    # Counts per list
    for l in lists:
        lid = int(l["id"])
        l["active_count"] = sum(1 for x in items if not x["is_completed"] and x.get("list_id") == lid)

    return {
        "today": today_s,
        "tomorrow": tomorrow_s,
        "lists": lists,
        "items": items,
        "external_items": external_items,
        "tags": sorted(tags_set),
        "toggles": toggles,
        "source_counts": dict(source_counts),
        "smart_counts": smart_counts,
        "analyst": {
            "total_native": total_native,
            "completed_total": sum(1 for x in items if x["is_completed"]),
            "completed_7d": completed_7d,
            "completed_30d": completed_30d,
            "completion_rate_pct": comp_rate,
            "avg_days_to_complete": avg_days_to_done,
            "overdue_count": smart_counts["overdue"],
            "est_minutes_today": total_est_mins_today,
            "by_list": dict(active_by_list),
            "by_priority": {str(k): v for k, v in active_by_priority.items()},
            "upcoming_7d": upcoming_load,
        },
    }


def compute_my_day(conn: sqlite3.Connection, target_date: str | None = None) -> dict[str, Any]:
    today = _parse_date(target_date) if target_date else dt.date.today()
    today_s = today.isoformat()
    tomorrow = today + dt.timedelta(days=1)
    tomorrow_s = tomorrow.isoformat()
    plus3_s = (today + dt.timedelta(days=3)).isoformat()
    settings = get_settings(conn)
    disabled = {x.strip() for x in (settings.get("disabled_sections") or "").split(",") if x.strip()}
    # Integrations hub: per-source My Day toggles (Settings -> Integrations -> My Day)
    md_on = lambda src: integration_on(settings, "my_day", src)  # noqa: E731

    # Work shifts
    shifts_today, shifts_tomorrow = [], []
    if "work_schedule" not in disabled and md_on("shifts"):
        for s in compute_work_schedule(conn)["shifts"]:
            if s["status"] == "called_off":
                continue
            if s["date"] == today_s:
                shifts_today.append(s)
            elif s["date"] == tomorrow_s:
                shifts_tomorrow.append(s)

    # Bills / Debt due today or overdue + Subscriptions due today/overdue
    # First auto-reconcile any Plaid/bank/imported payments made early or on time so My Day never prompts to double-pay!
    from .subscriptions import find_account_payment_in_cycle, reconcile_early_payments_if_changed
    try:
        reconcile_early_payments_if_changed(conn, as_of_date=today)
    except Exception:
        pass
    bills_due = []
    bills_due_paid = []
    seen_paid_names: set[str] = set()
    if "subscriptions" not in disabled and md_on("subscriptions"):
        for sb in compute_subscriptions(conn)["subscriptions"]:
            if sb["status"] not in ("active", "trial"):
                continue
            if sb.get("is_paid_early") and sb.get("early_paid_for_due"):
                ef = str(sb["early_paid_for_due"])[:10]
                if ef >= (today - dt.timedelta(days=3)).isoformat() and ef <= (today + dt.timedelta(days=30)).isoformat():
                    bills_due_paid.append({
                        "kind": "subscription",
                        "id": sb["id"],
                        "title": sb["name"],
                        "amount": sb["effective_charge"],
                        "account": sb["account_name"],
                        "due_date": ef,
                        "paid_date": sb.get("early_paid_date"),
                        "days_early": int(sb.get("days_early") or 0),
                        "paid_source": "bank",
                        "already_paid": True,
                    })
                    seen_paid_names.add(str(sb["name"] or "").strip().lower())
            if sb["days_until"] <= 0:
                bills_due.append({
                    "kind": "subscription",
                    "id": sb["id"],
                    "title": sb["name"],
                    "amount": sb["effective_charge"],
                    "account": sb["account_name"],
                    "auto_deduct": bool(sb["auto_deduct"]),
                    "days_until": sb["days_until"],
                    "overdue": sb["days_until"] < 0,
                    "due_date": sb["next_due_date"],
                    "needs_due_date": bool(sb.get("needs_due_date")),
                })
    acc_cols_md = {r["name"] for r in conn.execute("PRAGMA table_info(accounts)").fetchall()}
    try:
        from .subscriptions import load_due_overrides as _load_due_ovs_md
        _due_ovs_md = _load_due_ovs_md(conn)
    except Exception:
        _due_ovs_md = {}
    sel_pmc_md = "COALESCE(payment_match_code, '') AS payment_match_code" if "payment_match_code" in acc_cols_md else "'' AS payment_match_code"
    for a in conn.execute(f"SELECT id, name, institution, type, balance, monthly_payment, due_day, next_due_date, mask, {sel_pmc_md} FROM accounts WHERE is_active = 1").fetchall() if md_on("bills") else []:
        bal = _safe_float(a["balance"])
        if bal <= 0:
            continue
        ad = dict(a)
        due_d_obj: dt.date | None = None
        title_str = ""
        _ov_d = None
        if ad["type"] == "pay_in_4" and ad["next_due_date"] and ad["next_due_date"] <= today_s:
            due_d_obj = _parse_date(ad["next_due_date"])
            title_str = f"Pay in 4: {ad['name']}"
        elif ad["type"] in ("credit_card", "car_loan", "student_loan", "loan") and _acc_due_override(conn, ad, _due_ovs_md):
            _ov_d = _acc_due_override(conn, ad, _due_ovs_md)  # user set the next payment date once: it replaces the due-day rule
            if _ov_d <= today:
                due_d_obj = _ov_d
                title_str = f"Payment due: {ad['name']}"
        elif ad["type"] in ("credit_card", "car_loan", "student_loan", "loan") and ad["due_day"] and int(ad["due_day"]) == today.day:
            due_d_obj = today
            title_str = f"Payment due: {ad['name']}"
        if not due_d_obj:
            continue
        paid_tx = None if (_ov_d and due_d_obj == _ov_d) else find_account_payment_in_cycle(conn, ad, due_d_obj, window_days=25)
        if paid_tx:
            if str(ad["name"] or "").strip().lower() not in seen_paid_names:
                bills_due_paid.append({
                    "kind": "account",
                    "id": ad["id"],
                    "title": ad["name"],
                    "amount": round(abs(_safe_float(paid_tx.get("amount") or ad.get("monthly_payment"))), 2),
                    "account": ad["name"],
                    "due_date": due_d_obj.isoformat(),
                    "paid_date": str(paid_tx.get("date") or "")[:10],
                    "days_early": int(paid_tx.get("days_early") or 0),
                    "paid_source": str(paid_tx.get("paid_source") or "bank"),
                    "matched_tx_id": int(paid_tx["id"]),
                    "already_paid": True,
                })
        else:
            du = (due_d_obj - today).days
            bills_due.append({
                "kind": "account",
                "id": ad["id"],
                "title": title_str,
                "amount": _safe_float(ad["monthly_payment"]),
                "account": ad["name"],
                "auto_deduct": False,
                "days_until": du,
                "overdue": du < 0,
                "due_date": due_d_obj.isoformat(),
            })

    # Assignments due today or overdue (and tomorrow preview)
    assign_due, assign_tomorrow = [], []
    if "assignments" not in disabled and md_on("school"):
        for a in compute_assignments(conn, sort_by="due_date", status_filter="active")["assignments"]:
            d = a.get("due_date") or ""
            if d and d <= today_s:
                assign_due.append(a)
            elif d == tomorrow_s:
                assign_tomorrow.append(a)

    # Appointments today or next 3d + synced external calendar events (iCloud / Google / .ics)
    appts = []
    if "calendar" not in disabled and md_on("appointments"):
        for ap in compute_schedule(conn)["upcoming_appointments"]:
            if today_s <= ap["date"] <= plus3_s:
                appts.append(ap)
    ext_today = [
        dict(r)
        for r in conn.execute(
            """SELECT e.*, f.name AS feed_name FROM external_events e
            JOIN calendar_feeds f ON e.feed_id = f.id
            WHERE f.is_enabled = 1 AND e.start_date <= ? AND e.end_date >= ?
            ORDER BY e.is_all_day DESC, e.start_time ASC""",
            (today_s, today_s),
        ).fetchall()
    ] if md_on("feeds") else []
    for ex in ext_today:
        appts.append({
            "id": ex["id"],
            "title": ex["title"],
            "date": ex["start_date"],
            "time": ex["start_time"] or "All day",
            "location": ex["location"] or ex["feed_name"],
            "days_until": 0,
            "is_external": True,
            "color": ex["color_hex"] or "#38bdf8",
        })

    # Upkeep due/overdue
    upkeep_due = []
    if "vehicles" not in disabled and md_on("upkeep"):
        for u in compute_schedule(conn)["upkeep"]:
            if u["status"] == "overdue" or u["days_left"] <= 0:
                upkeep_due.append(u)

    spark_reminder: dict[str, Any] = {"enabled": False}
    gig_reminders: list[dict[str, Any]] = []
    if "spark" not in disabled:
        from .gig_platforms import is_platform_due_on_date, load_gig_platforms
        rem = _spark_odo_reminder(settings, today, conn)
        if rem["is_active_window"] and not rem["is_done"] and not rem["is_dismissed"] and md_on("spark_odo"):
            upkeep_due.append({
                "id": "spark-odo-dec31",
                "title": rem["title"],
                "interval_label": "Annual tax mileage record (Dec 31)",
                "days_left": rem["days_until"],
                "status": "overdue" if rem["days_until"] < 0 else "due_soon",
                "nav": "spark",
            })

    if "wellness" not in disabled and md_on("contact_lenses"):
        cl_md = _contact_lens_alerts(settings, today)
        for al in cl_md.get("alerts") or []:
            if al["level"] in ("out", "low", "overdue", "due"):
                upkeep_due.append({
                    "id": f"contact-lens-{al['id']}",
                    "title": al["title"],
                    "interval_label": al["detail"],
                    "days_left": 0 if al["level"] != "overdue" else -max(1, abs(cl_md["days_left"])),
                    "status": "overdue" if al["level"] in ("out", "overdue") else "due_soon",
                    "nav": "wellness",
                })
        wk_start = (today - dt.timedelta(days=today.weekday())).isoformat()
        for plat in load_gig_platforms(settings):
            if not plat.get("enabled"):
                continue
            pid = plat["id"]
            sched = str(plat.get("schedule") or "off").lower()
            try:
                logged_wk = int(conn.execute("SELECT COUNT(*) FROM spark_entries WHERE COALESCE(platform, 'spark') = ? AND (week_end >= ? OR week_start >= ?)", (pid, wk_start, wk_start)).fetchone()[0]) > 0
                logged_today = int(conn.execute("SELECT COUNT(*) FROM spark_entries WHERE COALESCE(platform, 'spark') = ? AND (week_start = ? OR week_end = ?)", (pid, today_s, today_s)).fetchone()[0]) > 0
            except Exception:
                logged_wk = int(conn.execute("SELECT COUNT(*) FROM spark_entries WHERE week_end >= ? OR week_start >= ?", (wk_start, wk_start)).fetchone()[0]) > 0
                logged_today = int(conn.execute("SELECT COUNT(*) FROM spark_entries WHERE week_start = ? OR week_end = ?", (today_s, today_s)).fetchone()[0]) > 0
            due_sched = is_platform_due_on_date(plat, today)
            due_now = due_sched and (not logged_today if sched == "daily" else not logged_wk)
            entry = {
                "id": pid,
                "name": plat["name"],
                "emoji": plat["emoji"],
                "color": plat["color"],
                "schedule": sched,
                "weekly_day": plat.get("weekly_day", 0),
                "custom_days": plat.get("custom_days", []),
                "reminder_time": plat.get("reminder_time", "19:00"),
                "enabled": sched != "off",
                "logged_this_week": logged_wk,
                "logged_today": logged_today,
                "due_today": due_now,
                "week_start": wk_start,
                "message": f"Log today's {plat['name']} miles & pay" if sched == "daily" else f"Log this week's {plat['name']} miles & pay",
                "odo_reminder": (rem if (pid == "spark" and rem["is_active_window"] and not rem["is_done"]) else None),
            }
            gig_reminders.append(entry)
            if pid == "spark":
                spark_reminder = entry
        if not spark_reminder.get("id") and gig_reminders:
            spark_reminder = gig_reminders[0]

    # Vehicle maintenance overdue
    veh_alerts = []
    if "vehicles" not in disabled:
        for v in compute_vehicles(conn)["vehicles"]:
            for m in v["maintenance"]:
                if m["status"] == "overdue":
                    veh_alerts.append({"vehicle_name": v["name"], **m})

    # Today's transactions
    tx_today = [
        dict(r)
        for r in conn.execute(
            """SELECT t.*, a.name AS account_name FROM transactions t
            LEFT JOIN accounts a ON t.account_id = a.id
            WHERE t.date = ? ORDER BY t.id DESC""",
            (today_s,),
        ).fetchall()
    ]
    tx_in = sum(_safe_float(t["amount"]) for t in tx_today if cashflow_bucket(t) == "income")
    tx_out = sum(_safe_float(t["amount"]) for t in tx_today if cashflow_bucket(t) == "spending")

    # Today's workouts, runs, wellness
    workouts_today = [dict(r) for r in conn.execute("SELECT * FROM wellness_workouts WHERE substr(date, 1, 10) = ? ORDER BY id DESC", (today_s,)).fetchall()] if "wellness" not in disabled else []
    runs_today = [dict(r) for r in conn.execute("SELECT id, title, distance_mi, duration_sec, pace_sec_per_mi, run_type FROM runs WHERE date = ? ORDER BY id DESC", (today_s,)).fetchall()] if "running" not in disabled else []
    for rn in runs_today:
        rn["pace_str"] = _fmt_pace(rn.get("pace_sec_per_mi"))
        rn["duration_str"] = _fmt_duration(rn.get("duration_sec"))
    well_row = conn.execute("SELECT * FROM wellness_daily WHERE date = ?", (today_s,)).fetchone()
    well_today = dict(well_row) if well_row else None

    # Native Reminders due today or overdue (Integrations hub: My Day -> Reminders)
    reminders_due: list[dict[str, Any]] = []
    if "reminders" not in disabled and md_on("reminders"):
        for r in conn.execute(
            """SELECT r.id, r.title, r.due_date, r.due_time, r.priority, r.is_flagged,
                      COALESCE(l.name, 'Inbox') AS list_name, COALESCE(l.color_hex, '#0a84ff') AS color_hex
               FROM reminders r LEFT JOIN reminder_lists l ON l.id = r.list_id
               WHERE r.is_completed = 0 AND r.due_date != '' AND substr(r.due_date, 1, 10) <= ?
                 AND (r.snoozed_until IS NULL OR r.snoozed_until = '' OR substr(r.snoozed_until, 1, 10) <= ?)
               ORDER BY r.due_date ASC, r.due_time ASC, r.id ASC LIMIT 50""",
            (today_s, today_s),
        ).fetchall():
            rd = dict(r)
            rd["overdue"] = str(rd["due_date"])[:10] < today_s
            reminders_due.append(rd)

    overdue_cnt = (
        sum(1 for b in bills_due if b["overdue"])
        + sum(1 for a in assign_due if a.get("is_overdue"))
        + sum(1 for u in upkeep_due if u["status"] == "overdue")
        + len(veh_alerts)
        + sum(1 for r in reminders_due if r["overdue"])
    )
    items_left = (
        sum(1 for s in shifts_today if s["status"] == "scheduled")
        + len(bills_due)
        + len(assign_due)
        + sum(1 for ap in appts if ap["date"] == today_s)
        + len(upkeep_due)
        + len(veh_alerts)
        + len(reminders_due)
    )

    return {
        "date": today_s,
        "day_label": today.strftime("%A, %B %d, %Y"),
        "tomorrow_label": tomorrow.strftime("%A, %b %d"),
        "shifts_today": shifts_today,
        "shifts_tomorrow": shifts_tomorrow,
        "bills_due": bills_due,
        "bills_due_paid": bills_due_paid,
        "assignments_due": assign_due,
        "assignments_tomorrow": assign_tomorrow,
        "appointments": appts,
        "upkeep_due": upkeep_due,
        "reminders_due": reminders_due,
        "vehicle_alerts": veh_alerts,
        "transactions_today": tx_today,
        "workouts_today": workouts_today,
        "runs_today": runs_today,
        "wellness_today": well_today,
        "spark_reminder": spark_reminder,
        "gig_reminders": gig_reminders,
        "summary": {
            "items_left": items_left,
            "overdue_count": overdue_cnt,
            "today_spending": round(tx_out, 2),
            "today_income": round(tx_in, 2),
            "today_net": round(tx_in - tx_out, 2),
            "tx_count": len(tx_today),
            "activity_count": len(workouts_today) + len(runs_today),
        },
    }


def compute_daily_checkin(conn: sqlite3.Connection, target_date: str | None = None, *, my_day: dict[str, Any] | None = None) -> dict[str, Any]:
    today = dt.date.today()
    d_obj = _parse_date(target_date) if target_date else today
    ds = d_obj.isoformat()
    settings = get_settings(conn)

    # Callers that already computed My Day for this date (Life Hub, Planner) pass it in so it is only built once.
    day_data = my_day if my_day is not None and my_day.get("date") == ds else compute_my_day(conn, ds)
    ci_row = conn.execute("SELECT * FROM daily_checkins WHERE date = ?", (ds,)).fetchone()
    checkin = dict(ci_row) if ci_row else None

    # Calculate consecutive check-in streak ending today or yesterday
    done_dates = {r[0] for r in conn.execute("SELECT date FROM daily_checkins WHERE completed_at IS NOT NULL OR reflection != ''").fetchall()}
    streak = 0
    cursor = today if today.isoformat() in done_dates else (today - dt.timedelta(days=1))
    while cursor.isoformat() in done_dates:
        streak += 1
        cursor -= dt.timedelta(days=1)

    well = day_data["wellness_today"]
    meds_enabled = settings.get("checkin_auto_meds", "true") != "false"
    show_tx_adder = settings.get("checkin_show_tx_adder", "false") == "true"
    meds_due_today: list[dict[str, Any]] = []
    meds_stats: dict[str, Any] = {}
    meds_total_active = 0
    if meds_enabled:
        try:
            med_res = compute_medications(conn, ds)
            meds_due_today = med_res.get("due_today") or []
            meds_stats = med_res.get("stats") or {}
            meds_total_active = int(meds_stats.get("active_count") or 0)
        except Exception:
            meds_due_today = []
            meds_stats = {}
            meds_total_active = 0

    checks = {
        "wellness": bool(well and any(well.get(k) for k in ("sleep_hours", "water_oz", "steps", "energy", "mood", "weight_lbs"))),
        "transactions": bool(day_data["transactions_today"] or (checkin and checkin.get("tx_reviewed"))),
        "activity": bool(day_data["workouts_today"] or day_data["runs_today"]),
        "bills": bool((not day_data["bills_due"]) or (checkin and checkin.get("bills_reviewed"))),
        "assignments": bool((not day_data["assignments_due"]) or (checkin and checkin.get("assignments_reviewed"))),
        "reflection": bool(checkin and ((checkin.get("reflection") or "").strip() or (checkin.get("highlight") or "").strip())),
    }
    if meds_enabled and meds_due_today:
        checks["medications"] = all(m.get("status") in ("taken", "skipped") for m in meds_due_today)
    comp_pct = round(sum(1 for v in checks.values() if v) / len(checks) * 100.0)
    history = [dict(r) for r in conn.execute("SELECT * FROM daily_checkins ORDER BY date DESC LIMIT 14").fetchall()]

    # Spark / Shifts quick reference
    plus3_s = (d_obj + dt.timedelta(days=3)).isoformat()
    upcoming_subs = [
        sb for sb in compute_subscriptions(conn)["subscriptions"]
        if sb["status"] in ("active", "trial") and sb["next_due_date"] <= plus3_s
    ][:6]

    # Actual shift time worked (unintrusive — falls back to scheduled shift data if blank)
    shifts_today = day_data.get("shifts_today") or []
    sched_start = shifts_today[0].get("start_time", "") if shifts_today else ""
    sched_end = shifts_today[-1].get("end_time", "") if shifts_today else ""
    sched_hours = round(sum(_safe_float(s.get("hours")) for s in shifts_today), 2)
    act_start = str((checkin or {}).get("actual_shift_start") or "").strip()
    act_end = str((checkin or {}).get("actual_shift_end") or "").strip()
    act_hours_raw = (checkin or {}).get("actual_shift_hours")
    act_hours = None
    if act_hours_raw not in (None, ""):
        act_hours = round(_safe_float(act_hours_raw), 2)
    elif act_start and act_end:
        try:
            sh1, sm1 = [int(x) for x in act_start.split(":")[:2]]
            sh2, sm2 = [int(x) for x in act_end.split(":")[:2]]
            diff_mins = (sh2 * 60 + sm2) - (sh1 * 60 + sm1)
            if diff_mins < 0:
                diff_mins += 24 * 60
            act_hours = round(diff_mins / 60.0, 2)
        except Exception:
            act_hours = None
    used_fallback = act_hours is None
    effective_hours = sched_hours if used_fallback else act_hours
    shift_summary = {
        "has_scheduled": bool(shifts_today),
        "job_name": shifts_today[0].get("job_name", "") if shifts_today else "",
        "scheduled_start": sched_start,
        "scheduled_end": sched_end,
        "scheduled_hours": sched_hours,
        "actual_start": act_start,
        "actual_end": act_end,
        "actual_hours": act_hours,
        "effective_hours": effective_hours,
        "used_fallback": used_fallback,
    }

    blink_overridden = bool(checkin and checkin.get("blink_overridden"))
    is_completed_today = bool(checkin and checkin.get("completed_at"))
    needs_attention = (not is_completed_today) and (not blink_overridden)

    diet_enabled = settings.get("feature_diet_tracker_enabled") == "true"
    diet_summary = None
    if diet_enabled:
        try:
            from .diet_tracker import compute_diet_summary
            d_full = compute_diet_summary(conn, ds)
            diet_summary = {
                "calories": d_full["totals"]["calories"],
                "target_calories": d_full["goals"]["daily_calories"],
                "remaining_calories": d_full["remaining_calories"],
                "protein_g": d_full["totals"]["protein_g"],
                "carbs_g": d_full["totals"]["carbs_g"],
                "fat_g": d_full["totals"]["fat_g"],
                "entries_count": len(d_full["entries"]),
                "water_oz": d_full["effective_water_oz"],
            }
        except Exception:
            diet_summary = None

    return {
        "date": ds,
        "day_label": d_obj.strftime("%A, %B %d, %Y"),
        "is_today": ds == today.isoformat(),
        "checkin": checkin,
        "wellness": well,
        "shift_summary": shift_summary,
        "blink_overridden": blink_overridden,
        "needs_attention": needs_attention,
        "goals": {
            "water_oz": int(_safe_float(settings.get("checkin_water_goal_oz"), 80)),
            "steps": int(_safe_float(settings.get("checkin_steps_goal"), 8000)),
            "sleep_hrs": _safe_float(settings.get("checkin_sleep_goal_hrs"), 7.5),
            "reminder_time": settings.get("checkin_reminder_time", "20:00"),
        },
        "checks": checks,
        "completion_pct": comp_pct,
        "completed_today": is_completed_today,
        "streak_days": streak,
        "history": history,
        "my_day": day_data,
        "upcoming_subs": upcoming_subs,
        "meds_enabled": meds_enabled,
        "meds_due_today": meds_due_today,
        "meds_stats": meds_stats,
        "meds_total_active": meds_total_active,
        "show_tx_adder": show_tx_adder,
        "diet_enabled": diet_enabled,
        "diet_summary": diet_summary,
    }


def compute_analyst_report(conn: sqlite3.Connection, range_key: str = "3M") -> dict[str, Any]:
    """Deep Data Analyst metrics across finances, debt payoff, cash velocity, volatility & cross-domain hub KPIs."""
    today = dt.date.today()
    start_d = _range_start_date(range_key, today)
    start_s = start_d.isoformat()
    days_span = max(1, (today - max(start_d, dt.date(today.year - 2, 1, 1))).days + 1)

    txs = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM transactions WHERE date >= ? AND date <= ? ORDER BY date ASC, id ASC",
            (start_s, today.isoformat()),
        ).fetchall()
    ]
    spend_txs = [t for t in txs if cashflow_bucket(t) == "spending" and _safe_float(t["amount"]) > 0]
    inc_txs = [t for t in txs if cashflow_bucket(t) == "income" and _safe_float(t["amount"]) > 0]

    spend_vals = sorted(_safe_float(t["amount"]) for t in spend_txs)
    total_spend = sum(spend_vals)
    total_inc = sum(_safe_float(t["amount"]) for t in inc_txs)

    def _pct(vals: list[float], p: float) -> float:
        if not vals:
            return 0.0
        idx = (len(vals) - 1) * (p / 100.0)
        lo = int(math.floor(idx))
        hi = min(len(vals) - 1, lo + 1)
        return vals[lo] + (vals[hi] - vals[lo]) * (idx - lo)

    mean_tx = statistics.mean(spend_vals) if spend_vals else 0.0
    med_tx = statistics.median(spend_vals) if spend_vals else 0.0
    std_tx = statistics.stdev(spend_vals) if len(spend_vals) >= 2 else 0.0
    p75 = _pct(spend_vals, 75)
    p90 = _pct(spend_vals, 90)
    p95 = _pct(spend_vals, 95)
    iqr = p75 - _pct(spend_vals, 25)

    # Zero-spend days
    spend_days = {t["date"] for t in spend_txs}
    zero_spend_days = max(0, days_span - len(spend_days))
    zero_spend_pct = round(zero_spend_days / days_span * 100.0, 1)

    # Weekday spending pattern (Mon=0..Sun=6)
    wd_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    wd_tot = [0.0] * 7
    wd_cnt = [0] * 7
    for t in spend_txs:
        wd = _parse_date(t["date"]).weekday()
        wd_tot[wd] += _safe_float(t["amount"])
        wd_cnt[wd] += 1
    weekday_pattern = [
        {"day": wd_names[i], "total": round(wd_tot[i], 2), "count": wd_cnt[i], "avg": round(wd_tot[i] / max(1, wd_cnt[i]), 2) if wd_cnt[i] else 0.0}
        for i in range(7)
    ]

    # Merchant concentration (HHI & top-5 share)
    merch_map: dict[str, float] = defaultdict(float)
    for t in spend_txs:
        m = (t.get("merchant") or t.get("description") or "Unknown").strip()
        merch_map[m] += _safe_float(t["amount"])
    merch_sorted = sorted(merch_map.items(), key=lambda kv: -kv[1])
    hhi = 0.0
    if total_spend > 0:
        for _, v in merch_sorted:
            sh = (v / total_spend) * 100.0
            hhi += sh * sh
    top5_share = round(sum(v for _, v in merch_sorted[:5]) / total_spend * 100.0, 1) if total_spend > 0 else 0.0

    # Outliers (> mean + 2 * stddev)
    outlier_thresh = mean_tx + 2.0 * std_tx if std_tx > 0 else float("inf")
    outliers = [
        {"date": t["date"], "merchant": t.get("merchant") or t.get("description") or "", "category": t.get("category") or "", "amount": round(_safe_float(t["amount"]), 2), "z_score": round((_safe_float(t["amount"]) - mean_tx) / std_tx, 2) if std_tx > 0 else 0.0}
        for t in spend_txs
        if _safe_float(t["amount"]) > outlier_thresh
    ]
    outliers.sort(key=lambda x: -x["amount"])

    # Rolling 6-month velocity & income volatility (CV%)
    monthly_vel = []
    mo_incomes = []
    for i in range(5, -1, -1):
        ms = _add_months(dt.date(today.year, today.month, 1), -i)
        me = _add_months(ms, 1) - dt.timedelta(days=1)
        m_rows = [dict(r) for r in conn.execute("SELECT type, amount, category, source, manual_override, is_transfer FROM transactions WHERE date BETWEEN ? AND ?", (ms.isoformat(), me.isoformat())).fetchall()]
        m_inc = sum(_safe_float(r["amount"]) for r in m_rows if cashflow_bucket(r) == "income")
        m_spd = sum(_safe_float(r["amount"]) for r in m_rows if cashflow_bucket(r) == "spending")
        m_net = m_inc - m_spd
        sr = round((m_net / m_inc) * 100.0, 1) if m_inc > 0 else 0.0
        mo_incomes.append(m_inc)
        monthly_vel.append({"label": ms.strftime("%b '%y"), "income": round(m_inc, 2), "spend": round(m_spd, 2), "net": round(m_net, 2), "savings_rate": sr})

    nonzero_inc = [x for x in mo_incomes if x > 0]
    inc_cv = round((statistics.stdev(nonzero_inc) / statistics.mean(nonzero_inc)) * 100.0, 1) if len(nonzero_inc) >= 2 and statistics.mean(nonzero_inc) > 0 else 0.0

    # Balance sheet ratios & debt matrix
    accts = fetch_accounts_summary(conn)
    tot = accts["totals"]
    cash = _safe_float(tot["cash"])
    inv = _safe_float(tot["investments"])
    debt = _safe_float(tot["debt"])
    assets = cash + inv
    daily_burn = total_spend / days_span
    monthly_burn_est = daily_burn * 30.4375
    runway_months = round(cash / monthly_burn_est, 1) if monthly_burn_est > 0 else 0.0
    debt_to_assets = round((debt / assets) * 100.0, 1) if assets > 0 else 0.0
    savings_rate = round(((total_inc - total_spend) / total_inc) * 100.0, 1) if total_inc > 0 else 0.0

    liab_rows = [
        dict(r)
        for r in conn.execute(
            "SELECT id, name, type, balance, apr, monthly_payment FROM accounts WHERE is_active = 1 AND balance > 0 AND type IN ('credit_card', 'pay_in_4', 'student_loan', 'car_loan', 'loan')"
        ).fetchall()
    ]
    w_apr_num = sum(_safe_float(d["balance"]) * _safe_float(d["apr"]) for d in liab_rows)
    w_apr = round(w_apr_num / debt, 2) if debt > 0 else 0.0
    monthly_interest_est = round(sum(_safe_float(d["balance"]) * (_safe_float(d["apr"]) / 100.0 / 12.0) for d in liab_rows), 2)
    total_min_payments = round(sum(_safe_float(d["monthly_payment"]) for d in liab_rows), 2)

    avalanche = sorted(
        [{"name": d["name"], "type": d["type"], "balance": round(_safe_float(d["balance"]), 2), "apr": round(_safe_float(d["apr"]), 2), "min_payment": round(_safe_float(d["monthly_payment"]), 2), "est_interest_mo": round(_safe_float(d["balance"]) * (_safe_float(d["apr"]) / 100.0 / 12.0), 2)} for d in liab_rows],
        key=lambda x: (-x["apr"], x["balance"]),
    )
    snowball = sorted(list(avalanche), key=lambda x: (x["balance"], -x["apr"]))

    # Cross-domain Hub metrics
    subs_data = compute_subscriptions(conn)
    sub_mo = _safe_float(subs_data["summary"]["monthly_burn"])
    avg_mo_inc = statistics.mean(nonzero_inc) if nonzero_inc else 0.0
    sub_drag_pct = round((sub_mo / avg_mo_inc) * 100.0, 1) if avg_mo_inc > 0 else 0.0

    rn = compute_running(conn)
    run_paces = [r["pace_sec_per_mi"] for r in rn["runs"] if r["distance_mi"] >= 1.0 and r["pace_sec_per_mi"] > 0]
    pace_cv = round((statistics.stdev(run_paces) / statistics.mean(run_paces)) * 100.0, 1) if len(run_paces) >= 2 and statistics.mean(run_paces) > 0 else 0.0
    elev_per_mi = round(rn["summary"]["total_elevation_ft"] / max(0.01, rn["summary"]["total_miles"]), 1) if rn["summary"]["total_miles"] > 0 else 0.0

    wl = compute_wellness(conn)
    cr = compute_credit(conn)
    asg = compute_assignments(conn)
    ci = compute_daily_checkin(conn)

    return {
        "range": range_key,
        "days_span": days_span,
        "tx_stats": {
            "spend_count": len(spend_txs),
            "income_count": len(inc_txs),
            "total_spend": round(total_spend, 2),
            "total_income": round(total_inc, 2),
            "net_cashflow": round(total_inc - total_spend, 2),
            "mean_tx": round(mean_tx, 2),
            "median_tx": round(med_tx, 2),
            "stddev_tx": round(std_tx, 2),
            "iqr_tx": round(iqr, 2),
            "p75_tx": round(p75, 2),
            "p90_tx": round(p90, 2),
            "p95_tx": round(p95, 2),
            "max_tx": round(max(spend_vals), 2) if spend_vals else 0.0,
            "zero_spend_days": zero_spend_days,
            "zero_spend_pct": zero_spend_pct,
            "daily_burn": round(daily_burn, 2),
            "monthly_burn_est": round(monthly_burn_est, 2),
            "savings_rate_pct": savings_rate,
            "income_cv_pct": inc_cv,
            "merchant_hhi": round(hhi, 0),
            "top5_merchant_share_pct": top5_share,
            "subscription_drag_pct": sub_drag_pct,
        },
        "ratios": {
            "runway_months": runway_months,
            "debt_to_assets_pct": debt_to_assets,
            "weighted_apr": w_apr,
            "monthly_interest_est": monthly_interest_est,
            "total_min_payments": total_min_payments,
            "net_worth": round(assets - debt, 2),
            "liquid_cash": round(cash, 2),
            "investments": round(inv, 2),
            "total_debt": round(debt, 2),
            "credit_util_pct": cr["summary"]["live_util_pct"],
            "credit_avg_score": cr["summary"]["avg_score"],
        },
        "weekday_pattern": weekday_pattern,
        "monthly_velocity": monthly_vel,
        "outliers": outliers[:10],
        "top_merchants": [{"merchant": m, "total": round(v, 2), "share_pct": round(v / max(0.01, total_spend) * 100.0, 1)} for m, v in merch_sorted[:10]],
        "debt_avalanche": avalanche,
        "debt_snowball": snowball,
        "hub_metrics": {
            "sub_monthly_burn": sub_mo,
            "sub_daily_cost": round(sub_mo / 30.4375, 2),
            "run_pace_cv_pct": pace_cv,
            "run_elev_per_mi": elev_per_mi,
            "run_weekly_streak": rn["summary"]["weekly_streak"],
            "wellness_streak_days": wl["summary"]["streak_days"],
            "wellness_avg_sleep": wl["summary"]["avg_sleep"],
            "wellness_avg_mood": wl["summary"]["avg_mood"],
            "wellness_avg_steps": wl["summary"]["avg_steps"],
            "assignment_completion_pct": asg["summary"]["completion_pct"],
            "assignment_overdue": asg["summary"]["overdue"],
            "checkin_streak_days": ci["streak_days"],
        },
    }


def compute_planner(
    conn: sqlite3.Connection,
    target_date_str: str | None = None,
    view_mode: str = "week",
) -> dict[str, Any]:
    """Unified Planner view uniting custom time blocks, daily Top 3, Calendar, Reminders & Assignments."""
    today = dt.date.today()
    today_s = today.isoformat()
    try:
        focus = dt.date.fromisoformat(target_date_str) if target_date_str else today
    except Exception:
        focus = today
    focus_s = focus.isoformat()

    # Week window: Sunday..Saturday (matching LifeLedger Calendar)
    days_since_sun = (focus.weekday() + 1) % 7
    week_start = focus - dt.timedelta(days=days_since_sun)
    week_end = week_start + dt.timedelta(days=6)
    agenda_end = focus + dt.timedelta(days=13)

    # Collect Calendar events for all months touched by [min(week_start, focus), max(week_end, agenda_end)]
    span_start = min(week_start, focus)
    span_end = max(week_end, agenda_end)
    months_needed: set[tuple[int, int]] = set()
    cur_m = dt.date(span_start.year, span_start.month, 1)
    while cur_m <= span_end:
        months_needed.add((cur_m.year, cur_m.month))
        if cur_m.month == 12:
            cur_m = dt.date(cur_m.year + 1, 1, 1)
        else:
            cur_m = dt.date(cur_m.year, cur_m.month + 1, 1)

    cal_events_by_day: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for yr, mo in sorted(months_needed):
        c_data = compute_calendar(conn, year=yr, month=mo)
        for ev in c_data.get("events", []):
            if ev.get("kind") == "transaction":
                continue  # individual transactions live on the Calendar; the Planner is for time-blocking (matches mobile)
            ds = ev.get("date") or ""
            if span_start.isoformat() <= ds <= span_end.isoformat():
                cal_events_by_day[ds].append(ev)

    # Load custom planner blocks in span
    block_rows = conn.execute(
        """SELECT * FROM planner_blocks
        WHERE block_date BETWEEN ? AND ?
        ORDER BY block_date ASC, CASE WHEN start_time = '' THEN '99:99' ELSE start_time END ASC, id ASC""",
        (span_start.isoformat(), span_end.isoformat()),
    ).fetchall()
    blocks_by_day: dict[str, list[dict[str, Any]]] = defaultdict(list)
    all_blocks: list[dict[str, Any]] = []
    for br in block_rows:
        bd = dict(br)
        bd["is_done"] = bool(bd.get("is_done"))
        blocks_by_day[bd["block_date"]].append(bd)
        all_blocks.append(bd)

    # Load daily focus sheet (Top 3 priorities, intention word, brain dump)
    drow = conn.execute("SELECT * FROM planner_daily WHERE note_date = ?", (focus_s,)).fetchone()
    daily_note = (
        {
            "note_date": drow["note_date"],
            "theme_word": drow["theme_word"] or "",
            "top1": drow["top1"] or "",
            "top1_done": bool(drow["top1_done"]),
            "top2": drow["top2"] or "",
            "top2_done": bool(drow["top2_done"]),
            "top3": drow["top3"] or "",
            "top3_done": bool(drow["top3_done"]),
            "brain_dump": drow["brain_dump"] or "",
            "energy_level": drow["energy_level"],
        }
        if drow
        else {
            "note_date": focus_s,
            "theme_word": "",
            "top1": "",
            "top1_done": False,
            "top2": "",
            "top2_done": False,
            "top3": "",
            "top3_done": False,
            "brain_dump": "",
            "energy_level": None,
        }
    )

    # Pull active Reminders (dated in window + inbox/overdue)
    rem_rows = conn.execute(
        """SELECT r.id, r.title, r.due_date, r.due_time, r.priority, r.is_flagged, r.is_completed, r.notes,
                  COALESCE(l.name, 'Inbox') AS list_name, COALESCE(l.color_hex, '#0a84ff') AS color_hex
        FROM reminders r
        LEFT JOIN reminder_lists l ON l.id = r.list_id
        WHERE r.is_completed = 0
        ORDER BY CASE WHEN r.due_date = '' OR r.due_date IS NULL THEN 1 ELSE 0 END, r.due_date ASC, r.priority DESC"""
    ).fetchall()
    reminders_inbox: list[dict[str, Any]] = []
    reminders_by_day: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rr in rem_rows:
        rd = dict(rr)
        due = (rd.get("due_date") or "").strip()
        if due and span_start.isoformat() <= due <= span_end.isoformat():
            reminders_by_day[due].append(rd)
        if not due or due < today_s:
            reminders_inbox.append({**rd, "is_overdue": bool(due and due < today_s)})

    # Pull open Assignments (overdue + upcoming inbox)
    asg_rows = conn.execute(
        """SELECT id, title, course_label AS course, due_date, due_time, priority, status, notes
        FROM assignments
        WHERE status != 'completed' AND status != 'done'
        ORDER BY due_date ASC, id ASC"""
    ).fetchall()
    assignments_inbox: list[dict[str, Any]] = []
    assignments_by_day: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for ar in asg_rows:
        ad = dict(ar)
        due = (ad.get("due_date") or "").strip()
        if due and span_start.isoformat() <= due <= span_end.isoformat():
            assignments_by_day[due].append(ad)
        if not due or due < today_s or (due <= agenda_end.isoformat()):
            assignments_inbox.append({**ad, "is_overdue": bool(due and due < today_s)})

    # Build normalized day payload helper
    def _parse_hhmm_min(s: str) -> int | None:
        if not s or ":" not in s:
            return None
        try:
            hh, mm = s.strip().split(":", 1)
            return int(hh) * 60 + int(mm[:2])
        except Exception:
            return None

    def _build_day(d: dt.date) -> dict[str, Any]:
        ds = d.isoformat()
        ev_list = list(cal_events_by_day.get(ds, []))
        bl_list = list(blocks_by_day.get(ds, []))
        rm_list = list(reminders_by_day.get(ds, []))
        ag_list = list(assignments_by_day.get(ds, []))

        timed_items: list[dict[str, Any]] = []
        all_day_items: list[dict[str, Any]] = []
        shift_minutes = 0
        focus_minutes = 0
        done_count = 0
        total_actionable = 0

        for b in bl_list:
            total_actionable += 1
            if b["is_done"]:
                done_count += 1
            dur = int(b.get("duration_min") or 60)
            st_m = _parse_hhmm_min(b.get("start_time") or "")
            en_m = _parse_hhmm_min(b.get("end_time") or "")
            if st_m is not None and en_m is not None and en_m > st_m:
                dur = en_m - st_m
            if b.get("block_type") in ("timeblock", "focus", "routine"):
                focus_minutes += dur
            item = {
                "uid": f"blk-{b['id']}",
                "source": "planner",
                "id": b["id"],
                "title": b["title"],
                "kind": b.get("block_type") or "timeblock",
                "category": b.get("category") or "focus",
                "start_time": b.get("start_time") or "",
                "end_time": b.get("end_time") or "",
                "duration_min": dur,
                "color": b.get("color_hex") or "#00c805",
                "priority": b.get("priority") or "normal",
                "is_done": b["is_done"],
                "subtitle": b.get("notes") or (b.get("category") or "focus").title(),
                "nav": "planner",
            }
            if st_m is not None:
                timed_items.append(item)
            else:
                all_day_items.append(item)

        # Track IDs already represented by calendar events so we never duplicate
        seen_rem_ids = set()
        seen_asg_ids = set()
        bill_total = 0.0
        for ev in ev_list:
            ek = ev.get("kind") or "event"
            if ek in ("bill", "subscription"):
                bill_total += float(ev.get("amount") or 0.0)
            st = ev.get("start_time") or ""
            en = ev.get("end_time") or ""
            st_m = _parse_hhmm_min(st)
            en_m = _parse_hhmm_min(en)
            dur = (en_m - st_m) if (st_m is not None and en_m is not None and en_m > st_m) else 60
            if ek == "shift" and st_m is not None and en_m is not None and en_m > st_m:
                shift_minutes += dur
            item = {
                "uid": f"cal-{ek}-{ev.get('title','')}-{st}",
                "source": "calendar",
                "title": ev.get("title") or "Event",
                "kind": ek,
                "start_time": st,
                "end_time": en,
                "duration_min": dur,
                "color": ev.get("color") or "#3b82f6",
                "subtitle": ev.get("subtitle") or ek.title(),
                "amount": ev.get("amount"),
                "nav": ev.get("nav") or "calendar",
                "is_done": False,
            }
            if ek == "assignment" and ev.get("id"):
                seen_asg_ids.add(ev.get("id"))
            if st_m is not None:
                timed_items.append(item)
            else:
                all_day_items.append(item)

        for r in rm_list:
            if r["id"] in seen_rem_ids:
                continue
            total_actionable += 1
            st = (r.get("due_time") or "").strip()
            item = {
                "uid": f"rem-{r['id']}",
                "source": "reminder",
                "id": r["id"],
                "title": r["title"],
                "kind": "reminder",
                "start_time": st,
                "end_time": "",
                "duration_min": 30,
                "color": r.get("color_hex") or "#0a84ff",
                "priority": "high" if (r.get("priority") or 0) >= 2 else ("normal" if (r.get("priority") or 0) == 1 else "low"),
                "is_done": bool(r.get("is_completed")),
                "subtitle": f"Reminder • {r.get('list_name') or 'Inbox'}",
                "nav": "reminders",
            }
            if _parse_hhmm_min(st) is not None:
                timed_items.append(item)
            else:
                all_day_items.append(item)

        for a in ag_list:
            if a["id"] in seen_asg_ids:
                continue
            total_actionable += 1
            # Avoid duplicating if Calendar already emitted an assignment with this title (e.g. "COURSE: Title")
            a_title_l = (a.get("title") or "").strip().lower()
            if a_title_l and any(x["kind"] == "assignment" and a_title_l in (x.get("title") or "").lower() for x in all_day_items):
                continue
            all_day_items.append(
                {
                    "uid": f"asg-{a['id']}",
                    "source": "assignment",
                    "id": a["id"],
                    "title": a["title"],
                    "kind": "assignment",
                    "start_time": "",
                    "end_time": "",
                    "duration_min": 45,
                    "color": "#a78bfa",
                    "priority": a.get("priority") or "medium",
                    "is_done": False,
                    "subtitle": f"Assignment • {a.get('course') or 'School'}",
                    "nav": "assignments",
                }
            )

        timed_items.sort(key=lambda x: (_parse_hhmm_min(x.get("start_time") or "") or 0, x.get("title") or ""))
        return {
            "date": ds,
            "weekday": d.strftime("%a"),
            "day_num": d.day,
            "month_short": d.strftime("%b"),
            "is_today": ds == today_s,
            "is_selected": ds == focus_s,
            "timed": timed_items,
            "all_day": all_day_items,
            "shift_hours": round(shift_minutes / 60.0, 2),
            "focus_hours": round(focus_minutes / 60.0, 2),
            "total_hours": round((shift_minutes + focus_minutes) / 60.0, 2),
            "bills_due": round(bill_total, 2),
            "total_items": len(timed_items) + len(all_day_items),
            "done_count": done_count,
            "actionable_count": total_actionable,
            "completion_pct": round((done_count / total_actionable * 100.0), 1) if total_actionable else 0.0,
        }

    week_days = [_build_day(week_start + dt.timedelta(days=i)) for i in range(7)]
    agenda_days = [_build_day(focus + dt.timedelta(days=i)) for i in range(14)]
    selected_day = _build_day(focus)

    wk_focus_hrs = round(sum(d["focus_hours"] for d in week_days), 2)
    wk_shift_hrs = round(sum(d["shift_hours"] for d in week_days), 2)
    wk_done = sum(d["done_count"] for d in week_days)
    wk_act = sum(d["actionable_count"] for d in week_days)
    wk_bills = round(sum(d["bills_due"] for d in week_days), 2)
    peak_day = max(week_days, key=lambda x: x["total_items"]) if week_days else None

    return {
        "today": today_s,
        "focus_date": focus_s,
        "view_mode": view_mode if view_mode in ("day", "week", "agenda") else "week",
        "week_start": week_start.isoformat(),
        "week_end": week_end.isoformat(),
        "selected_day": selected_day,
        "week_days": week_days,
        "agenda_days": agenda_days,
        "daily_note": daily_note,
        "inbox": {
            "reminders": reminders_inbox[:25],
            "assignments": assignments_inbox[:20],
            "overdue_count": sum(1 for x in reminders_inbox if x.get("is_overdue")) + sum(1 for x in assignments_inbox if x.get("is_overdue")),
        },
        "stats": {
            "week_focus_hours": wk_focus_hrs,
            "week_shift_hours": wk_shift_hrs,
            "week_total_hours": round(wk_focus_hrs + wk_shift_hrs, 2),
            "week_bills_due": wk_bills,
            "week_blocks": len([b for b in all_blocks if week_start.isoformat() <= b["block_date"] <= week_end.isoformat()]),
            "week_done": wk_done,
            "week_actionable": wk_act,
            "week_completion_pct": round((wk_done / wk_act * 100.0), 1) if wk_act else 0.0,
            "peak_day": f"{peak_day['weekday']} {peak_day['day_num']} ({peak_day['total_items']} items)" if peak_day else "—",
            "focus_ratio_pct": round((wk_focus_hrs / max(0.01, wk_focus_hrs + wk_shift_hrs) * 100.0), 1) if (wk_focus_hrs + wk_shift_hrs) else 0.0,
        },
    }


def _compute_med_plan_state(
    pr: dict[str, Any],
    focus: dt.date,
    med_name_map: dict[int, str],
    med_icon_map: dict[int, str],
) -> dict[str, Any]:
    """Compute active phase, day progress, next step, and overall dates for a custom medication plan."""
    try:
        raw_steps = json.loads(pr.get("steps_json") or "[]")
        if not isinstance(raw_steps, list):
            raw_steps = []
    except Exception:
        raw_steps = []
    steps: list[dict[str, Any]] = []
    for i, st in enumerate(raw_steps):
        if not isinstance(st, dict):
            continue
        dur = max(1, int(st.get("duration_days") or 1))
        times_v = st.get("times")
        if isinstance(times_v, str):
            t_list = [x.strip() for x in times_v.split(",") if x.strip()]
        elif isinstance(times_v, list):
            t_list = [str(x).strip() for x in times_v if str(x).strip()]
        else:
            t_list = []
        steps.append({
            "label": str(st.get("label") or f"Step {i + 1}").strip(),
            "duration_days": dur,
            "dosage": str(st.get("dosage") or "").strip(),
            "times": t_list,
            "with_food": bool(st.get("with_food")),
            "instructions": str(st.get("instructions") or "").strip(),
        })
    try:
        start_d = dt.date.fromisoformat(str(pr.get("start_date") or "")[:10])
    except Exception:
        start_d = focus
    repeat_loop = bool(pr.get("repeat_loop"))
    hold_final = bool(pr.get("hold_final_step"))
    override_med = bool(pr.get("override_med_dose", 1))
    is_active = bool(pr.get("is_active", 1))
    total_days = sum(s["duration_days"] for s in steps)
    elapsed = (focus - start_d).days

    def _parse_dose_num(txt: str) -> float | None:
        import re as _re
        m = _re.search(r"(\d+(?:\.\d+)?)", str(txt or ""))
        if not m:
            return None
        try:
            return float(m.group(1))
        except Exception:
            return None

    for st in steps:
        st["dose_num"] = _parse_dose_num(st.get("dosage") or st.get("label") or "")
        try:
            st["pills_per_dose"] = max(0.0, float(st.get("pills_per_dose") if st.get("pills_per_dose") not in (None, "") else 1))
        except Exception:
            st["pills_per_dose"] = 1.0
    total_pills_needed = round(sum(
        max(1, len(st.get("times") or ["08:00"])) * float(st.get("pills_per_dose") or 1.0) * int(st.get("duration_days") or 1)
        for st in steps
        if (st.get("dosage") or "").strip().lower() not in ("skip", "rest", "off", "0", "0 mg")
    ), 1)

    status = "active"
    active_step = None
    next_step = None
    step_idx = -1
    day_in_step = 0
    days_left_in_step = 0
    step_end_date = ""
    progress_pct = 0.0
    end_date = (start_d + dt.timedelta(days=max(0, total_days - 1))).isoformat() if total_days > 0 else ""

    if not steps or total_days <= 0:
        status = "empty"
    elif not is_active:
        status = "paused"
    elif elapsed < 0:
        status = "upcoming"
        next_step = steps[0]
        days_left_in_step = abs(elapsed)
    else:
        if repeat_loop:
            pos = elapsed % total_days
            cycle_num = (elapsed // total_days) + 1
            progress_pct = round(((pos + 1) / total_days) * 100.0, 1)
            cursor = 0
            for idx, st in enumerate(steps):
                if pos < cursor + st["duration_days"]:
                    step_idx = idx
                    active_step = st
                    day_in_step = (pos - cursor) + 1
                    days_left_in_step = st["duration_days"] - day_in_step + 1
                    step_end_date = (focus + dt.timedelta(days=days_left_in_step - 1)).isoformat()
                    next_step = steps[(idx + 1) % len(steps)] if len(steps) > 1 else st
                    break
                cursor += st["duration_days"]
            pr = {**pr, "cycle_num": cycle_num}
        elif elapsed >= total_days:
            if hold_final and steps:
                status = "active"
                step_idx = len(steps) - 1
                active_step = steps[-1]
                next_step = None
                day_in_step = (elapsed - (total_days - steps[-1]["duration_days"])) + 1
                days_left_in_step = 0
                step_end_date = "ongoing"
                progress_pct = 100.0
            else:
                status = "completed"
                progress_pct = 100.0
        else:
            pos = elapsed
            progress_pct = round(((pos + 1) / total_days) * 100.0, 1)
            cursor = 0
            for idx, st in enumerate(steps):
                if pos < cursor + st["duration_days"]:
                    step_idx = idx
                    active_step = st
                    day_in_step = (pos - cursor) + 1
                    days_left_in_step = st["duration_days"] - day_in_step + 1
                    step_end_date = (focus + dt.timedelta(days=days_left_in_step - 1)).isoformat()
                    next_step = steps[idx + 1] if (idx + 1) < len(steps) else None
                    break
                cursor += st["duration_days"]

    # Build dated timeline preview (only for non-looping or single cycle)
    cursor_d = start_d
    timeline = []
    for idx, st in enumerate(steps):
        s_end = cursor_d + dt.timedelta(days=st["duration_days"] - 1)
        timeline.append({
            **st,
            "index": idx,
            "start_date": cursor_d.isoformat(),
            "end_date": s_end.isoformat(),
            "is_current": (status == "active" and idx == step_idx),
            "is_done": (status == "completed") or (status == "active" and not repeat_loop and idx < step_idx),
        })
        cursor_d = s_end + dt.timedelta(days=1)

    mid = pr.get("med_id")
    return {
        "id": pr.get("id"),
        "name": pr.get("name") or "",
        "med_id": mid,
        "med_name": med_name_map.get(int(mid), "") if mid else "",
        "med_icon": med_icon_map.get(int(mid), "💊") if mid else "📋",
        "plan_type": pr.get("plan_type") or "taper",
        "start_date": start_d.isoformat(),
        "end_date": end_date,
        "repeat_loop": repeat_loop,
        "hold_final_step": hold_final,
        "override_med_dose": override_med,
        "total_pills_needed": total_pills_needed,
        "end_date": "ongoing" if (hold_final and not repeat_loop) else end_date,
        "notes": pr.get("notes") or "",
        "color_hex": pr.get("color_hex") or "#30d158",
        "is_active": is_active,
        "steps": steps,
        "timeline": timeline,
        "total_days": total_days,
        "elapsed_days": elapsed,
        "status": status,
        "step_index": step_idx,
        "active_step": active_step,
        "next_step": next_step,
        "day_in_step": day_in_step,
        "days_left_in_step": days_left_in_step,
        "step_end_date": step_end_date,
        "progress_pct": progress_pct,
        "cycle_num": pr.get("cycle_num", 1),
    }


def compute_medications(conn: sqlite3.Connection, target_date_str: str | None = None) -> dict[str, Any]:
    """Apple Health-style medications tracker with schedules, logs, refills & adherence analytics."""
    today = dt.date.today()
    today_s = today.isoformat()
    try:
        focus = dt.date.fromisoformat(target_date_str) if target_date_str else today
    except Exception:
        focus = today
    focus_s = focus.isoformat()

    def _safe_json(raw: Any, fallback: Any) -> Any:
        try:
            v = json.loads(raw) if raw else fallback
            return v if isinstance(v, type(fallback)) else fallback
        except Exception:
            return fallback

    def _slot_label(hhmm: str) -> str:
        s = (hhmm or "").strip()
        if not s or ":" not in s:
            return "Anytime"
        try:
            hh, mm = s.split(":", 1)
            h = int(hh)
            m = int(mm[:2])
            ampm = "AM" if h < 12 else "PM"
            h12 = 12 if (h % 12 == 0) else (h % 12)
            return f"{h12}:{m:02d} {ampm}"
        except Exception:
            return s

    med_rows = conn.execute(
        "SELECT * FROM medications ORDER BY is_active DESC, schedule_type ASC, name ASC"
    ).fetchall()

    # Load multi-step plans early so active linked plans can drive live doses, times & supply forecasts!
    raw_plan_rows: list[dict[str, Any]] = []
    try:
        raw_plan_rows = [dict(r) for r in conn.execute("SELECT * FROM medication_plans ORDER BY is_active DESC, start_date DESC, id DESC").fetchall()]
    except sqlite3.OperationalError:
        raw_plan_rows = []
    _mname_pre = {int(r["id"]): str(r["name"] or "") for r in med_rows}
    _micon_pre = {int(r["id"]): str(r["icon"] or "💊") for r in med_rows}
    computed_plans = [_compute_med_plan_state(pr, focus, _mname_pre, _micon_pre) for pr in raw_plan_rows]
    active_plan_by_med: dict[int, dict[str, Any]] = {}
    for cp in computed_plans:
        mid_k = cp.get("med_id")
        if mid_k and cp.get("status") == "active" and cp.get("override_med_dose", True) and int(mid_k) not in active_plan_by_med:
            active_plan_by_med[int(mid_k)] = cp

    # Load recent dose change history
    dose_changes: list[dict[str, Any]] = []
    try:
        dc_rows = conn.execute(
            """SELECT c.*, m.name AS med_name, m.icon AS med_icon
               FROM medication_dose_changes c
               JOIN medications m ON m.id = c.med_id
               ORDER BY c.change_date DESC, c.id DESC LIMIT 40"""
        ).fetchall()
        dose_changes = [dict(r) for r in dc_rows]
    except sqlite3.OperationalError:
        dose_changes = []

    # Load last 30 days of logs (+ any focus_date logs)
    start_30 = (today - dt.timedelta(days=29)).isoformat()
    min_d = min(start_30, focus_s)
    max_d = max(today_s, focus_s)
    log_rows = conn.execute(
        """SELECT l.*, m.name AS med_name, m.form AS med_form, m.dosage_amount, m.dosage_unit,
                  m.color_hex, m.icon, m.schedule_type
        FROM medication_logs l
        JOIN medications m ON m.id = l.med_id
        WHERE l.log_date BETWEEN ? AND ?
        ORDER BY l.log_date DESC, l.log_time DESC, l.id DESC""",
        (min_d, max_d),
    ).fetchall()
    all_logs = [dict(r) for r in log_rows]

    # Map logs by (med_id, log_date, scheduled_slot)
    slot_log_map: dict[tuple[int, str, str], dict[str, Any]] = {}
    logs_by_date_med: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    for lg in all_logs:
        slot_key = (int(lg["med_id"]), lg["log_date"], (lg.get("scheduled_slot") or "").strip())
        if slot_key not in slot_log_map:
            slot_log_map[slot_key] = lg
        logs_by_date_med[(lg["log_date"], int(lg["med_id"]))].append(lg)

    def _hhmm_to_mins(val: str) -> int | None:
        import re as _re
        m_t = _re.match(r"^(\d{1,2}):(\d{2})$", (val or "").strip())
        if not m_t:
            return None
        return int(m_t.group(1)) * 60 + int(m_t.group(2))

    def _match_slot_logs(med_id: int, ds: str, slots: list[str]) -> dict[str, dict[str, Any]]:
        """Match scheduled slots to logs, letting leftover unslotted 'taken' logs satisfy remaining pending slots."""
        matched: dict[str, dict[str, Any]] = {}
        used_ids: set[int] = set()
        for sl in slots:
            lg = slot_log_map.get((med_id, ds, sl))
            if lg:
                matched[sl] = lg
                if lg.get("id") is not None:
                    used_ids.add(int(lg["id"]))
        unmatched_slots = [sl for sl in slots if sl not in matched]
        if unmatched_slots:
            unslotted = [
                lg
                for lg in logs_by_date_med.get((ds, med_id), [])
                if not (lg.get("scheduled_slot") or "").strip()
                and lg.get("status") == "taken"
                and (lg.get("id") is None or int(lg["id"]) not in used_ids)
            ]
            # Pair globally closest (slot_time, log_time) first so a 19:50 log claims 20:00 rather than 08:00
            pairs: list[tuple[int, int, int]] = []
            for s_idx, sl in enumerate(unmatched_slots):
                sl_m = _hhmm_to_mins(sl)
                for l_idx, lg in enumerate(unslotted):
                    lg_m = _hhmm_to_mins(lg.get("log_time") or "")
                    dist = abs(lg_m - sl_m) if (sl_m is not None and lg_m is not None) else 9999
                    pairs.append((dist, s_idx, l_idx))
            pairs.sort()
            used_s: set[int] = set()
            used_l: set[int] = set()
            for _, s_idx, l_idx in pairs:
                if s_idx in used_s or l_idx in used_l:
                    continue
                used_s.add(s_idx)
                used_l.add(l_idx)
                pick = unslotted[l_idx]
                matched[unmatched_slots[s_idx]] = pick
                if pick.get("id") is not None:
                    used_ids.add(int(pick["id"]))
        return matched

    def _is_due_on_date(m: dict[str, Any], d: dt.date) -> list[str]:
        if not m.get("is_active"):
            return []
        st = (m.get("start_date") or "").strip()
        en = (m.get("end_date") or "").strip()
        ds = d.isoformat()
        if st and ds < st:
            return []
        if en and ds > en:
            return []
        stype = (m.get("schedule_type") or "daily").lower()
        times = _safe_json(m.get("times_json"), ["08:00"])
        if not times:
            times = ["08:00"]
        if stype == "daily":
            return [str(t).strip() for t in times if str(t).strip()]
        if stype == "weekly":
            # Python weekday: Mon=0..Sun=6; convert to Sun=0..Sat=6
            dow = (d.weekday() + 1) % 7
            days = _safe_json(m.get("days_json"), [0, 1, 2, 3, 4, 5, 6])
            if dow in [int(x) for x in days if str(x).isdigit()]:
                return [str(t).strip() for t in times if str(t).strip()]
            return []
        if stype == "interval":
            if st:
                try:
                    sd = dt.date.fromisoformat(st)
                    ih = max(1, int(m.get("interval_hours") or 24))
                    step_days = max(1, round(ih / 24))
                    if (d - sd).days >= 0 and (d - sd).days % step_days == 0:
                        return [str(t).strip() for t in times if str(t).strip()]
                    return []
                except Exception:
                    return [str(t).strip() for t in times if str(t).strip()]
            return [str(t).strip() for t in times if str(t).strip()]
        if stype == "one_time":
            if st and ds == st:
                return [str(t).strip() for t in times if str(t).strip()]
            if not st and ds == today_s:
                return [str(t).strip() for t in times if str(t).strip()]
            return []
        return []  # as_needed has no forced slots

    medications: list[dict[str, Any]] = []
    due_today: list[dict[str, Any]] = []
    low_supply_count = 0

    for mr in med_rows:
        m = dict(mr)
        m["is_active"] = bool(m.get("is_active"))
        m["take_with_food"] = bool(m.get("take_with_food"))
        m["times"] = _safe_json(m.get("times_json"), ["08:00"])
        m["days"] = _safe_json(m.get("days_json"), [0, 1, 2, 3, 4, 5, 6])
        dose_amt = m.get("dosage_amount")
        m["dosage_display"] = (
            f"{dose_amt:g} {m.get('dosage_unit') or ''}".strip()
            if dose_amt not in (None, "")
            else (m.get("dosage_unit") or "")
        )

        # Estimate days supply remaining
        rem = m.get("pills_remaining")
        remind_at = float(m.get("refill_remind_at") if m.get("refill_remind_at") not in (None, "") else 7)
        doses_per_day = 0.0
        if m["schedule_type"] == "daily":
            doses_per_day = float(max(1, len(m["times"])))
        elif m["schedule_type"] == "weekly":
            doses_per_day = float(max(1, len(m["days"])) * max(1, len(m["times"]))) / 7.0
        elif m["schedule_type"] == "interval":
            ih = max(1, float(m.get("interval_hours") or 24))
            doses_per_day = 24.0 / ih
        days_left = round(float(rem) / doses_per_day, 1) if (rem not in (None, "") and doses_per_day > 0) else None
        is_low = bool(m["is_active"] and rem not in (None, "") and float(rem) <= remind_at)
        if is_low:
            low_supply_count += 1
        m["days_supply"] = days_left
        m["is_low_supply"] = is_low
        ap = active_plan_by_med.get(int(m["id"]))
        if ap and ap.get("active_step"):
            ast = ap["active_step"]
            m["active_plan"] = {
                "id": ap["id"],
                "name": ap["name"],
                "plan_type": ap["plan_type"],
                "step_label": ast.get("label") or "",
                "step_index": ap.get("step_index", 0),
                "total_steps": len(ap.get("steps") or []),
                "dosage": ast.get("dosage") or "",
                "times": ast.get("times") or [],
                "with_food": bool(ast.get("with_food")),
                "instructions": ast.get("instructions") or "",
                "day_in_step": ap.get("day_in_step", 1),
                "days_left_in_step": ap.get("days_left_in_step", 0),
                "step_end_date": ap.get("step_end_date") or "",
                "hold_final_step": bool(ap.get("hold_final_step")),
                "next_step": ap.get("next_step"),
            }
            if ast.get("dosage"):
                m["base_dosage_display"] = m["dosage_display"]
                m["dosage_display"] = ast["dosage"]
            if ast.get("with_food"):
                m["take_with_food"] = True
            # Plan-aware supply forecast factoring in step transitions & pills_per_dose
            if rem not in (None, "") and float(rem) > 0:
                left_p = float(rem)
                sim_days = 0
                tl = ap.get("timeline") or []
                for step_off in range(365):
                    sd = today + dt.timedelta(days=step_off)
                    sds = sd.isoformat()
                    st_match = next((x for x in tl if x["start_date"] <= sds <= x["end_date"]), None)
                    if not st_match and ap.get("hold_final_step") and tl:
                        st_match = tl[-1]
                    if st_match:
                        if (st_match.get("dosage") or "").strip().lower() in ("skip", "rest", "off", "0", "0 mg"):
                            daily_need = 0.0
                        else:
                            daily_need = max(1, len(st_match.get("times") or m["times"] or ["08:00"])) * max(0.0, float(st_match.get("pills_per_dose") or 1.0))
                    else:
                        daily_need = doses_per_day
                    if left_p - daily_need < 0:
                        break
                    left_p -= daily_need
                    sim_days += 1
                m["days_supply"] = float(sim_days)
                m["projected_runout_date"] = (today + dt.timedelta(days=sim_days)).isoformat()
        elif days_left is not None:
            m["projected_runout_date"] = (today + dt.timedelta(days=int(days_left))).isoformat()
        else:
            m["projected_runout_date"] = ""

        # Per-med 30-day adherence
        due_30 = 0
        taken_30 = 0
        if m["is_active"] and m["schedule_type"] in ("daily", "weekly", "interval"):
            for i in range(30):
                d_chk = today - dt.timedelta(days=i)
                slots = _is_due_on_date(m, d_chk)
                matched_30 = _match_slot_logs(m["id"], d_chk.isoformat(), slots)
                for sl in slots:
                    due_30 += 1
                    lg = matched_30.get(sl)
                    if lg and lg.get("status") == "taken":
                        taken_30 += 1
        m["due_30d"] = due_30
        m["taken_30d"] = taken_30
        m["adherence_30d"] = round(taken_30 / due_30 * 100.0, 1) if due_30 > 0 else None
        m["logs_30d"] = sum(1 for lg in all_logs if lg["med_id"] == m["id"] and lg["status"] == "taken")

        medications.append(m)

        # Build focus_date checklist slots (active linked plan step can override dose, times & instructions!)
        slots_today = _is_due_on_date(m, focus)
        ap_cur = m.get("active_plan")
        if ap_cur and ap_cur.get("times"):
            slots_today = [str(t).strip() for t in ap_cur["times"] if str(t).strip()] or slots_today
        matched_today = _match_slot_logs(m["id"], focus_s, slots_today)
        for sl in slots_today:
            lg = matched_today.get(sl)
            due_today.append(
                {
                    "med_id": m["id"],
                    "name": m["name"],
                    "med_type": m["med_type"],
                    "form": m["form"],
                    "dosage_display": m["dosage_display"],
                    "color_hex": m["color_hex"] or "#0a84ff",
                    "icon": m["icon"] or "💊",
                    "take_with_food": m["take_with_food"],
                    "spacing_note": m.get("spacing_note") or "",
                    "schedule_type": m["schedule_type"],
                    "scheduled_slot": sl,
                    "slot_label": _slot_label(sl),
                    "status": lg["status"] if lg else "pending",
                    "log_id": lg["id"] if lg else None,
                    "logged_time": lg["log_time"] if lg else "",
                    "side_effect_note": lg.get("side_effect_note") or "" if lg else "",
                    "rating": lg.get("rating") if lg else None,
                    "is_low_supply": is_low,
                    "pills_remaining": rem,
                    "purpose": m.get("purpose") or "",
                    "plan_badge": f"Step {ap_cur['step_index'] + 1}/{ap_cur['total_steps']}: {ap_cur['step_label']}" if ap_cur else "",
                    "plan_instructions": ap_cur.get("instructions") or "" if ap_cur else "",
                    "next_step_preview": (
                        f"{ap_cur['next_step']['label']} ({ap_cur['next_step'].get('dosage') or ''}) in {ap_cur['days_left_in_step']}d"
                        if ap_cur and ap_cur.get("next_step") and 0 < int(ap_cur.get("days_left_in_step") or 0) <= 14
                        else ""
                    ),
                }
            )

    due_today.sort(key=lambda x: (x["status"] == "taken", x["scheduled_slot"] or "99:99", x["name"]))

    # 30-day & 7-day overall adherence + daily series for Analyst chart
    daily_series: list[dict[str, Any]] = []
    tot_due_30 = 0
    tot_taken_30 = 0
    tot_due_7 = 0
    tot_taken_7 = 0
    skipped_30 = 0
    active_sched = [m for m in medications if m["is_active"] and m["schedule_type"] in ("daily", "weekly", "interval")]
    for i in range(29, -1, -1):
        d_chk = today - dt.timedelta(days=i)
        ds = d_chk.isoformat()
        d_due = 0
        d_taken = 0
        d_skip = 0
        for m in active_sched:
            d_slots = _is_due_on_date(m, d_chk)
            d_matched = _match_slot_logs(m["id"], ds, d_slots)
            for sl in d_slots:
                d_due += 1
                lg = d_matched.get(sl)
                if lg:
                    if lg["status"] == "taken":
                        d_taken += 1
                    elif lg["status"] == "skipped":
                        d_skip += 1
        tot_due_30 += d_due
        tot_taken_30 += d_taken
        skipped_30 += d_skip
        if i < 7:
            tot_due_7 += d_due
            tot_taken_7 += d_taken
        daily_series.append(
            {
                "date": ds,
                "label": d_chk.strftime("%m/%d"),
                "due": d_due,
                "taken": d_taken,
                "skipped": d_skip,
                "pct": round(d_taken / d_due * 100.0, 1) if d_due > 0 else 0.0,
            }
        )

    # Current streak of days with >=100% scheduled taken (or today pending doesn't break yesterday's streak)
    streak = 0
    for idx in range(len(daily_series) - 1, -1, -1):
        row = daily_series[idx]
        if row["due"] == 0:
            continue
        if row["taken"] >= row["due"]:
            streak += 1
        elif idx == len(daily_series) - 1 and row["taken"] == 0:
            continue
        else:
            break

    taken_today = sum(1 for x in due_today if x["status"] == "taken")
    skipped_today = sum(1 for x in due_today if x["status"] == "skipped")
    total_due_today = len(due_today)
    prn_logs_30 = sum(1 for lg in all_logs if lg["schedule_type"] in ("as_needed", "one_time") and lg["status"] == "taken")
    one_time_count = sum(1 for m in medications if m["schedule_type"] == "one_time")

    # Multi-step Medication Plans + Upcoming 14-day Dose Change Alerts
    plans = computed_plans
    upcoming_changes: list[dict[str, Any]] = []
    win_end = (today + dt.timedelta(days=14)).isoformat()
    for p in plans:
        if not p.get("is_active") or p.get("status") not in ("active", "upcoming"):
            continue
        tl = p.get("timeline") or []
        for idx, st in enumerate(tl):
            sd_str = st.get("start_date") or ""
            if today_s < sd_str <= win_end:
                prev_st = tl[idx - 1] if idx > 0 else None
                days_away = (dt.date.fromisoformat(sd_str) - today).days
                upcoming_changes.append({
                    "plan_id": p["id"],
                    "plan_name": p["name"],
                    "med_id": p.get("med_id"),
                    "med_name": p.get("med_name") or p["name"],
                    "med_icon": p.get("med_icon") or "📋",
                    "change_date": sd_str,
                    "days_away": days_away,
                    "from_dose": (prev_st.get("dosage") or prev_st.get("label") or "") if prev_st else "",
                    "to_dose": st.get("dosage") or st.get("label") or "",
                    "step_label": st.get("label") or "",
                    "direction": (
                        "up" if (prev_st and prev_st.get("dose_num") is not None and st.get("dose_num") is not None and st["dose_num"] > prev_st["dose_num"])
                        else ("down" if (prev_st and prev_st.get("dose_num") is not None and st.get("dose_num") is not None and st["dose_num"] < prev_st["dose_num"]) else "step")
                    ),
                })
    upcoming_changes.sort(key=lambda x: (x["days_away"], x["med_name"]))

    return {
        "today": today_s,
        "focus_date": focus_s,
        "due_today": due_today,
        "medications": medications,
        "plans": plans,
        "upcoming_changes": upcoming_changes,
        "dose_changes": dose_changes,
        "recent_logs": all_logs[:60],
        "daily_series": daily_series,
        "stats": {
            "active_count": sum(1 for m in medications if m["is_active"]),
            "scheduled_count": len(active_sched),
            "as_needed_count": sum(1 for m in medications if m["is_active"] and m["schedule_type"] == "as_needed"),
            "one_time_count": one_time_count,
            "taken_today": taken_today,
            "skipped_today": skipped_today,
            "total_due_today": total_due_today,
            "pct_today": round(taken_today / total_due_today * 100.0, 1) if total_due_today > 0 else 0.0,
            "adherence_7d": round(tot_taken_7 / tot_due_7 * 100.0, 1) if tot_due_7 > 0 else 0.0,
            "adherence_30d": round(tot_taken_30 / tot_due_30 * 100.0, 1) if tot_due_30 > 0 else 0.0,
            "streak_days": streak,
            "low_supply_count": low_supply_count,
            "skipped_30d": skipped_30,
            "prn_logs_30d": prn_logs_30,
            "total_taken_30d": tot_taken_30,
            "total_due_30d": tot_due_30,
        },
    }


def compute_401k(conn) -> dict[str, Any]:
    """Compute comprehensive 401(k) & retirement metrics for Simple/Basic/Advanced/Analyst modes."""
    s = {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM settings").fetchall()}

    def _sf(k: str, d: float) -> float:
        try:
            return float(s.get(k, d))
        except (TypeError, ValueError):
            return d

    salary = max(0.0, _sf("k401_annual_salary", 55000.0))
    emp_pct = max(0.0, min(100.0, _sf("k401_employee_pct", 6.0)))
    match_pct = max(0.0, min(200.0, _sf("k401_match_pct", 100.0)))
    match_cap_pct = max(0.0, min(100.0, _sf("k401_match_cap_pct", 4.0)))
    base_limit = max(1.0, _sf("k401_irs_limit", 23500.0))
    age = int(max(16, min(90, _sf("k401_age", 24))))
    target_age = int(max(age + 1, min(95, _sf("k401_target_age", 65))))
    vesting_pct = max(0.0, min(100.0, _sf("k401_vesting_pct", 100.0)))
    exp_return = max(0.0, min(20.0, _sf("k401_expected_return", 7.0)))
    tax_bracket = max(0.0, min(50.0, _sf("k401_tax_bracket", 22.0)))
    paychecks_yr = max(1, int(_sf("k401_paychecks_per_year", 26)))

    catchup_bonus = 7500.0 if age >= 50 else 0.0
    effective_limit = base_limit + catchup_bonus

    holdings = [dict(r) for r in conn.execute("SELECT * FROM four01k_holdings ORDER BY balance DESC, id DESC").fetchall()]
    contributions = [dict(r) for r in conn.execute("SELECT * FROM four01k_contributions ORDER BY date DESC, id DESC").fetchall()]
    k401_accounts = [dict(r) for r in conn.execute("SELECT id, name, balance, institution FROM accounts WHERE type = '401k' ORDER BY name").fetchall()]

    holdings_total = round(sum(float(h.get("balance") or 0) for h in holdings), 2)
    accounts_total = round(sum(float(a.get("balance") or 0) for a in k401_accounts), 2)
    cur_year = str(dt.date.today().year)
    ytd_rows = [c for c in contributions if str(c.get("date") or "").startswith(cur_year)]

    ytd_pretax = round(sum(float(c.get("employee_pretax") or 0) for c in ytd_rows), 2)
    ytd_roth = round(sum(float(c.get("employee_roth") or 0) for c in ytd_rows), 2)
    ytd_match = round(sum(float(c.get("employer_match") or 0) for c in ytd_rows), 2)
    ytd_ps = round(sum(float(c.get("employer_profit_share") or 0) for c in ytd_rows), 2)
    ytd_fees = round(sum(float(c.get("fees") or 0) for c in ytd_rows), 2)
    ytd_emp_total = round(ytd_pretax + ytd_roth, 2)
    ytd_er_total = round(ytd_match + ytd_ps, 2)
    ytd_all_total = round(ytd_emp_total + ytd_er_total, 2)

    all_match_ps = sum(float(c.get("employer_match") or 0) + float(c.get("employer_profit_share") or 0) for c in contributions)
    all_contrib_sum = sum(
        float(c.get("employee_pretax") or 0)
        + float(c.get("employee_roth") or 0)
        + float(c.get("employer_match") or 0)
        + float(c.get("employer_profit_share") or 0)
        for c in contributions
    )
    balance = holdings_total if holdings_total > 0 else (accounts_total if accounts_total > 0 else round(all_contrib_sum, 2))
    unvested_est = round(min(balance, all_match_ps * (1.0 - vesting_pct / 100.0)), 2) if all_match_ps > 0 else round(balance * (1.0 - vesting_pct / 100.0) * 0.25, 2)
    if vesting_pct >= 100.0:
        unvested_est = 0.0
    vested_balance = round(max(0.0, balance - unvested_est), 2)

    remaining_limit = round(max(0.0, effective_limit - ytd_emp_total), 2)
    limit_pct = round(min(100.0, (ytd_emp_total / effective_limit) * 100.0), 1) if effective_limit > 0 else 0.0

    # Paychecks left in calendar year
    today = dt.date.today()
    days_left = max(1, (dt.date(today.year, 12, 31) - today).days)
    paychecks_left = max(1, int(round(days_left / (365.0 / paychecks_yr))))
    req_per_paycheck_to_max = round(remaining_limit / paychecks_left, 2)

    # Employer match optimizer
    max_match_annual = round(salary * (match_cap_pct / 100.0) * (match_pct / 100.0), 2)
    captured_match_annual = round(salary * (min(emp_pct, match_cap_pct) / 100.0) * (match_pct / 100.0), 2)
    money_left_on_table = round(max(0.0, max_match_annual - captured_match_annual), 2)
    planned_emp_annual = round(min(effective_limit, salary * (emp_pct / 100.0)), 2)
    planned_total_annual = round(planned_emp_annual + captured_match_annual, 2)

    # Weighted expense ratio & fee drag vs 0.03% index baseline
    if holdings_total > 0:
        weighted_er = sum(float(h.get("balance") or 0) * float(h.get("expense_ratio") or 0) for h in holdings) / holdings_total
    else:
        weighted_er = 0.05
    annual_fee_dollars = round(balance * (weighted_er / 100.0), 2)
    baseline_er = 0.03

    def _project(years: int, rate_pct: float) -> float:
        r = rate_pct / 100.0
        bal = balance
        for _ in range(years):
            bal = bal * (1.0 + r) + planned_total_annual
        return round(bal, 2)

    years_to_ret = max(1, target_age - age)
    projections = []
    for yr in range(0, years_to_ret + 1):
        projections.append({
            "year": today.year + yr,
            "age": age + yr,
            "conservative": _project(yr, max(1.0, exp_return - 2.0)),
            "base": _project(yr, exp_return),
            "aggressive": _project(yr, exp_return + 2.0),
        })

    fee_drag_20 = round(max(0.0, _project(20, exp_return - baseline_er) - _project(20, exp_return - weighted_er)), 2)
    fee_drag_30 = round(max(0.0, _project(30, exp_return - baseline_er) - _project(30, exp_return - weighted_er)), 2)
    ret_base_bal = projections[-1]["base"] if projections else balance
    monthly_4pct_income = round((ret_base_bal * 0.04) / 12.0, 2)

    # Allocation & drift
    alloc_map: dict[str, dict[str, float]] = {}
    for h in holdings:
        ac = h.get("asset_class") or "US Equity"
        cur = alloc_map.setdefault(ac, {"balance": 0.0, "target_pct": 0.0})
        cur["balance"] += float(h.get("balance") or 0)
        cur["target_pct"] += float(h.get("target_pct") or 0)
    allocation = []
    for ac, v in sorted(alloc_map.items(), key=lambda kv: -kv[1]["balance"]):
        act_pct = round((v["balance"] / holdings_total) * 100.0, 1) if holdings_total > 0 else 0.0
        tgt_pct = round(v["target_pct"], 1)
        allocation.append({
            "asset_class": ac,
            "balance": round(v["balance"], 2),
            "actual_pct": act_pct,
            "target_pct": tgt_pct,
            "drift_pct": round(act_pct - tgt_pct, 1) if tgt_pct > 0 else 0.0,
        })

    # Monthly contributions history (last 12 months)
    monthly_map: dict[str, dict[str, float]] = {}
    for c in contributions:
        ym = str(c.get("date") or "")[:7]
        if not ym:
            continue
        m = monthly_map.setdefault(ym, {"employee": 0.0, "employer": 0.0, "total": 0.0})
        emp_v = float(c.get("employee_pretax") or 0) + float(c.get("employee_roth") or 0)
        er_v = float(c.get("employer_match") or 0) + float(c.get("employer_profit_share") or 0)
        m["employee"] += emp_v
        m["employer"] += er_v
        m["total"] += emp_v + er_v
    monthly_series = [{"month": k, **{kk: round(vv, 2) for kk, vv in v.items()}} for k, v in sorted(monthly_map.items())[-12:]]

    return {
        "year": today.year,
        "balance": balance,
        "holdings_total": holdings_total,
        "accounts_total": accounts_total,
        "vested_balance": vested_balance,
        "unvested_balance": unvested_est,
        "vesting_pct": vesting_pct,
        "ytd_pretax": ytd_pretax,
        "ytd_roth": ytd_roth,
        "ytd_employee_total": ytd_emp_total,
        "ytd_match": ytd_match,
        "ytd_profit_share": ytd_ps,
        "ytd_employer_total": ytd_er_total,
        "ytd_total": ytd_all_total,
        "ytd_fees": ytd_fees,
        "ytd_tax_savings_est": round(ytd_pretax * (tax_bracket / 100.0), 2),
        "irs_limit_base": base_limit,
        "catchup_bonus": catchup_bonus,
        "irs_limit_effective": effective_limit,
        "remaining_limit": remaining_limit,
        "limit_pct": limit_pct,
        "paychecks_left": paychecks_left,
        "req_per_paycheck_to_max": req_per_paycheck_to_max,
        "annual_salary": salary,
        "employee_pct": emp_pct,
        "match_pct": match_pct,
        "match_cap_pct": match_cap_pct,
        "paychecks_per_year": paychecks_yr,
        "max_match_annual": max_match_annual,
        "captured_match_annual": captured_match_annual,
        "money_left_on_table": money_left_on_table,
        "planned_emp_annual": planned_emp_annual,
        "planned_total_annual": planned_total_annual,
        "weighted_expense_ratio": round(weighted_er, 4),
        "annual_fee_dollars": annual_fee_dollars,
        "fee_drag_20y": fee_drag_20,
        "fee_drag_30y": fee_drag_30,
        "age": age,
        "target_age": target_age,
        "years_to_retirement": years_to_ret,
        "expected_return": exp_return,
        "tax_bracket": tax_bracket,
        "projected_retirement_base": ret_base_bal,
        "projected_retirement_conservative": projections[-1]["conservative"] if projections else balance,
        "projected_retirement_aggressive": projections[-1]["aggressive"] if projections else balance,
        "monthly_4pct_income": monthly_4pct_income,
        "projections": projections,
        "allocation": allocation,
        "monthly_series": monthly_series,
        "holdings": holdings,
        "contributions": contributions,
        "k401_accounts": k401_accounts,
    }


# =====================================================
# ROUTINES (Chores, Workouts, Daily & Custom Routines)
# =====================================================

ROUTINE_STARTER_TEMPLATES: dict[str, dict[str, Any]] = {
    "morning_reset": {
        "name": "Morning Reset",
        "category": "morning",
        "icon": "☀",
        "color_hex": "#f59e0b",
        "description": "Quick energizing start to the day.",
        "frequency": "daily",
        "days": [0, 1, 2, 3, 4, 5, 6],
        "time_of_day": "morning",
        "scheduled_time": "07:30",
        "target_minutes": 25,
        "steps": [
            {"title": "Drink a full glass of water", "duration_mins": 1, "is_required": 1},
            {"title": "Make bed & open blinds", "duration_mins": 2, "is_required": 1},
            {"title": "Brush teeth & wash face", "duration_mins": 5, "is_required": 1},
            {"title": "Review My Day & top 3 priorities", "duration_mins": 5, "is_required": 1},
            {"title": "Light stretch / mobility", "duration_mins": 7, "is_required": 0},
        ],
    },
    "evening_winddown": {
        "name": "Evening Wind-Down",
        "category": "evening",
        "icon": "🌙",
        "color_hex": "#6366f1",
        "description": "Calm shutdown routine before sleep.",
        "frequency": "daily",
        "days": [0, 1, 2, 3, 4, 5, 6],
        "time_of_day": "evening",
        "scheduled_time": "22:00",
        "target_minutes": 20,
        "steps": [
            {"title": "Complete LifeLedger Daily Check-In", "duration_mins": 3, "is_required": 1},
            {"title": "Quick 5-min tidy & plug in devices", "duration_mins": 5, "is_required": 1},
            {"title": "Brush & floss", "duration_mins": 4, "is_required": 1},
            {"title": "Prep tomorrow's clothes / bag", "duration_mins": 4, "is_required": 0},
            {"title": "Read or stretch (no phone)", "duration_mins": 10, "is_required": 0},
        ],
    },
    "weekly_chores": {
        "name": "Weekly Home Chores",
        "category": "chores",
        "icon": "🧹",
        "color_hex": "#14b8a6",
        "description": "Sunday reset to keep home clean all week.",
        "frequency": "weekly",
        "days": [0],
        "time_of_day": "afternoon",
        "scheduled_time": "14:00",
        "target_minutes": 60,
        "steps": [
            {"title": "Laundry: wash, dry & fold", "duration_mins": 15, "is_required": 1},
            {"title": "Vacuum & sweep floors", "duration_mins": 15, "is_required": 1},
            {"title": "Wipe kitchen counters & sink", "duration_mins": 10, "is_required": 1},
            {"title": "Clean bathroom vanity & mirror", "duration_mins": 10, "is_required": 1},
            {"title": "Take out trash & recycling", "duration_mins": 5, "is_required": 1},
            {"title": "Change bed sheets", "duration_mins": 5, "is_required": 0},
        ],
    },
    "upper_body_workout": {
        "name": "Strength Workout (Upper Body)",
        "category": "workout",
        "icon": "🏋",
        "color_hex": "#ef4444",
        "description": "Balanced strength session with sets & reps.",
        "frequency": "custom_days",
        "days": [1, 3, 5],
        "time_of_day": "afternoon",
        "scheduled_time": "17:00",
        "target_minutes": 45,
        "steps": [
            {"title": "Warm-up & shoulder mobility", "duration_mins": 5, "sets_reps": "5 min", "is_required": 1},
            {"title": "Bench Press / Push-Ups", "duration_mins": 10, "sets_reps": "3 × 8–10", "is_required": 1},
            {"title": "Dumbbell Rows", "duration_mins": 10, "sets_reps": "3 × 10", "is_required": 1},
            {"title": "Overhead Press", "duration_mins": 8, "sets_reps": "3 × 10", "is_required": 1},
            {"title": "Bicep Curls & Tricep Extensions", "duration_mins": 7, "sets_reps": "2 × 12", "is_required": 0},
            {"title": "Cool-down stretch", "duration_mins": 5, "sets_reps": "5 min", "is_required": 0},
        ],
    },
    "study_block": {
        "name": "Focused Study Block",
        "category": "study",
        "icon": "📚",
        "color_hex": "#8b5cf6",
        "description": "Distraction-free Pomodoro-style study routine.",
        "frequency": "weekdays",
        "days": [1, 2, 3, 4, 5],
        "time_of_day": "evening",
        "scheduled_time": "19:00",
        "target_minutes": 50,
        "steps": [
            {"title": "Phone on Do Not Disturb & clear desk", "duration_mins": 2, "is_required": 1},
            {"title": "Check Assignments due this week", "duration_mins": 3, "is_required": 1},
            {"title": "Deep focus sprint #1", "duration_mins": 25, "is_required": 1},
            {"title": "Short water / stand break", "duration_mins": 5, "is_required": 1},
            {"title": "Deep focus sprint #2", "duration_mins": 20, "is_required": 0},
        ],
    },
}


def _routine_days_list(raw: str | None) -> list[int]:
    try:
        arr = json.loads(raw or "[0,1,2,3,4,5,6]")
        if isinstance(arr, list):
            return sorted({int(x) for x in arr if 0 <= int(x) <= 6})
    except Exception:
        pass
    return [0, 1, 2, 3, 4, 5, 6]


def _routine_is_due(freq: str, days: list[int], d_obj: dt.date) -> bool:
    # Python weekday(): Mon=0..Sun=6 -> convert to JS Sun=0..Sat=6
    js_dow = (d_obj.weekday() + 1) % 7
    f = (freq or "daily").lower()
    if f == "daily":
        return True
    if f == "weekdays":
        return js_dow in (1, 2, 3, 4, 5)
    if f == "weekends":
        return js_dow in (0, 6)
    if f in ("weekly", "custom_days"):
        return js_dow in (days or [0, 1, 2, 3, 4, 5, 6])
    return True


def compute_routines_summary(conn: sqlite3.Connection, target_date: str | None = None) -> dict[str, Any]:
    """Lightweight summary for My Day, Daily Check-In & Life Hub Overview."""
    try:
        td = dt.date.fromisoformat(str(target_date)[:10]) if target_date else dt.date.today()
    except Exception:
        td = dt.date.today()
    td_s = td.isoformat()
    rows = conn.execute("SELECT id, name, category, icon, color_hex, frequency, days_json, time_of_day FROM routines WHERE is_active = 1 ORDER BY sort_order ASC, id ASC").fetchall()
    if not rows:
        return {"active_count": 0, "due_today": 0, "completed_today": 0, "pct": 0, "items": []}
    logs = {
        r["routine_id"]: dict(r)
        for r in conn.execute("SELECT routine_id, status, completed_steps_json, total_steps FROM routine_logs WHERE log_date = ?", (td_s,)).fetchall()
    }
    due_items = []
    done_cnt = 0
    for r in rows:
        days = _routine_days_list(r["days_json"])
        if not _routine_is_due(r["frequency"], days, td):
            continue
        lg = logs.get(r["id"])
        st = lg["status"] if lg else "pending"
        if st == "completed":
            done_cnt += 1
        due_items.append({
            "id": r["id"],
            "name": r["name"],
            "category": r["category"],
            "icon": r["icon"] or "🔁",
            "color_hex": r["color_hex"] or "#10b981",
            "time_of_day": r["time_of_day"] or "anytime",
            "status": st,
        })
    due_cnt = len(due_items)
    pct = round((done_cnt / due_cnt) * 100) if due_cnt else 0
    return {
        "active_count": len(rows),
        "due_today": due_cnt,
        "completed_today": done_cnt,
        "pct": pct,
        "items": due_items[:8],
    }


def compute_routines(conn: sqlite3.Connection, target_date: str | None = None) -> dict[str, Any]:
    try:
        td = dt.date.fromisoformat(str(target_date)[:10]) if target_date else dt.date.today()
    except Exception:
        td = dt.date.today()
    td_s = td.isoformat()
    start_30 = (td - dt.timedelta(days=29)).isoformat()
    start_90 = (td - dt.timedelta(days=89)).isoformat()

    r_rows = [dict(r) for r in conn.execute("SELECT * FROM routines ORDER BY is_active DESC, sort_order ASC, id ASC").fetchall()]
    step_rows = [dict(s) for s in conn.execute("SELECT * FROM routine_steps ORDER BY sort_order ASC, id ASC").fetchall()]
    steps_by_rid: dict[int, list[dict[str, Any]]] = {}
    for s in step_rows:
        steps_by_rid.setdefault(int(s["routine_id"]), []).append(s)

    log_rows = [dict(l) for l in conn.execute("SELECT * FROM routine_logs WHERE log_date >= ? AND log_date <= ?", (start_90, td_s)).fetchall()]
    logs_by_rid_date: dict[int, dict[str, dict[str, Any]]] = {}
    for l in log_rows:
        try:
            comp_ids = [int(x) for x in json.loads(l.get("completed_steps_json") or "[]")]
        except Exception:
            comp_ids = []
        l["completed_steps"] = comp_ids
        logs_by_rid_date.setdefault(int(l["routine_id"]), {})[l["log_date"]] = l

    enriched: list[dict[str, Any]] = []
    due_today_cnt = 0
    done_today_cnt = 0
    in_prog_today_cnt = 0
    skip_today_cnt = 0
    mins_7d = 0
    mins_30d = 0
    due_7d_tot = 0
    done_7d_tot = 0
    due_30d_tot = 0
    done_30d_tot = 0
    cat_stats: dict[str, dict[str, Any]] = {}
    dow_due = [0] * 7
    dow_done = [0] * 7
    step_bottlenecks: list[dict[str, Any]] = []

    for r in r_rows:
        rid = int(r["id"])
        days = _routine_days_list(r.get("days_json"))
        r["days"] = days
        r_steps = steps_by_rid.get(rid, [])
        r["steps"] = r_steps
        r_logs = logs_by_rid_date.get(rid, {})
        is_due = bool(r["is_active"]) and _routine_is_due(r.get("frequency"), days, td)
        r["is_due_today"] = is_due

        td_log = r_logs.get(td_s)
        comp_today = td_log["completed_steps"] if td_log else []
        comp_set = set(comp_today)
        step_total = len(r_steps)
        valid_done = sum(1 for stp in r_steps if int(stp["id"]) in comp_set) if step_total else (1 if (td_log and td_log["status"] == "completed") else 0)
        denom = step_total if step_total else 1
        r_pct = round((valid_done / denom) * 100) if denom else 0
        status_today = td_log["status"] if td_log else "pending"
        r["today_log"] = {
            "completed_steps": comp_today,
            "completed_count": valid_done,
            "total_steps": step_total,
            "pct": 100 if status_today == "completed" else r_pct,
            "status": status_today,
            "duration_mins": int(td_log["duration_mins"]) if td_log else 0,
            "effort_rating": int(td_log["effort_rating"]) if td_log else 0,
            "notes": (td_log.get("notes") or "") if td_log else "",
            "completed_at": (td_log.get("completed_at") or "") if td_log else "",
        }

        # Streaks (consecutive scheduled days completed)
        cur_streak = 0
        best_streak = 0
        run_streak = 0
        streak_broken = False
        for offset in range(0, 90):
            d_chk = td - dt.timedelta(days=offset)
            if not _routine_is_due(r.get("frequency"), days, d_chk):
                continue
            ds = d_chk.isoformat()
            lg = r_logs.get(ds)
            is_done = bool(lg and lg.get("status") == "completed")
            if is_done:
                if not streak_broken:
                    cur_streak += 1
            else:
                # Don't break current streak on today if still pending
                if offset == 0:
                    continue
                streak_broken = True

        # Best streak chronologically over 90d
        for offset in range(89, -1, -1):
            d_chk = td - dt.timedelta(days=offset)
            if not _routine_is_due(r.get("frequency"), days, d_chk):
                continue
            lg = r_logs.get(d_chk.isoformat())
            if lg and lg.get("status") == "completed":
                run_streak += 1
                if run_streak > best_streak:
                    best_streak = run_streak
            else:
                run_streak = 0

        d7_due = d7_done = d30_due = d30_done = 0
        r_mins_30 = 0
        effort_vals: list[int] = []
        dur_vals: list[int] = []
        step_hits: dict[int, int] = {int(st["id"]): 0 for st in r_steps}
        active_log_days = 0
        last_comp = ""
        for offset in range(0, 30):
            d_chk = td - dt.timedelta(days=offset)
            ds = d_chk.isoformat()
            js_dow = (d_chk.weekday() + 1) % 7
            lg = r_logs.get(ds)
            if lg:
                active_log_days += 1
                for sid in lg.get("completed_steps", []):
                    if sid in step_hits:
                        step_hits[sid] += 1
                if lg.get("duration_mins"):
                    r_mins_30 += int(lg["duration_mins"])
                    dur_vals.append(int(lg["duration_mins"]))
                if lg.get("effort_rating"):
                    effort_vals.append(int(lg["effort_rating"]))
            if r["is_active"] and _routine_is_due(r.get("frequency"), days, d_chk):
                d30_due += 1
                dow_due[js_dow] += 1
                if offset < 7:
                    d7_due += 1
                if lg and lg.get("status") == "completed":
                    d30_done += 1
                    dow_done[js_dow] += 1
                    if not last_comp:
                        last_comp = ds
                    if offset < 7:
                        d7_done += 1
                        if lg.get("duration_mins"):
                            mins_7d += int(lg["duration_mins"])

        r["current_streak"] = cur_streak
        r["best_streak"] = best_streak
        r["adherence_7d"] = round((d7_done / d7_due) * 100) if d7_due else 0
        r["adherence_30d"] = round((d30_done / d30_due) * 100) if d30_due else 0
        r["completions_30d"] = d30_done
        r["minutes_30d"] = r_mins_30
        r["avg_duration_mins"] = round(sum(dur_vals) / len(dur_vals), 1) if dur_vals else int(r.get("target_minutes") or 0)
        r["avg_effort"] = round(sum(effort_vals) / len(effort_vals), 1) if effort_vals else 0
        r["last_completed_date"] = last_comp

        if r["is_active"] and active_log_days >= 2:
            for stp in r_steps:
                hits = step_hits.get(int(stp["id"]), 0)
                rate = round((hits / max(1, active_log_days)) * 100)
                if rate < 80:
                    step_bottlenecks.append({
                        "routine_name": r["name"],
                        "routine_icon": r.get("icon") or "🔁",
                        "step_title": stp["title"],
                        "completion_rate": rate,
                        "hits": hits,
                        "logged_days": active_log_days,
                    })

        if r["is_active"]:
            due_7d_tot += d7_due
            done_7d_tot += d7_done
            due_30d_tot += d30_due
            done_30d_tot += d30_done
            mins_30d += r_mins_30
            cat = r.get("category") or "custom"
            cs = cat_stats.setdefault(cat, {"category": cat, "count": 0, "due_today": 0, "completed_today": 0, "due_30d": 0, "done_30d": 0, "minutes_30d": 0})
            cs["count"] += 1
            cs["due_30d"] += d30_due
            cs["done_30d"] += d30_done
            cs["minutes_30d"] += r_mins_30
            if is_due:
                due_today_cnt += 1
                cs["due_today"] += 1
                if status_today == "completed":
                    done_today_cnt += 1
                    cs["completed_today"] += 1
                elif status_today == "skipped":
                    skip_today_cnt += 1
                elif valid_done > 0:
                    in_prog_today_cnt += 1

        enriched.append(r)

    # 30-day heatmap
    heatmap: list[dict[str, Any]] = []
    for offset in range(29, -1, -1):
        d_chk = td - dt.timedelta(days=offset)
        ds = d_chk.isoformat()
        h_due = 0
        h_done = 0
        for r in enriched:
            if not r["is_active"]:
                continue
            if _routine_is_due(r.get("frequency"), r["days"], d_chk):
                h_due += 1
                lg = logs_by_rid_date.get(int(r["id"]), {}).get(ds)
                if lg and lg.get("status") == "completed":
                    h_done += 1
        heatmap.append({
            "date": ds,
            "due": h_due,
            "completed": h_done,
            "pct": round((h_done / h_due) * 100) if h_due else 0,
        })

    day_names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    dow_stats = [
        {"day": day_names[i], "due": dow_due[i], "done": dow_done[i], "pct": round((dow_done[i] / dow_due[i]) * 100) if dow_due[i] else 0}
        for i in range(7)
    ]

    cat_breakdown = []
    for cs in cat_stats.values():
        cs["adherence_30d"] = round((cs["done_30d"] / cs["due_30d"]) * 100) if cs["due_30d"] else 0
        cat_breakdown.append(cs)
    cat_breakdown.sort(key=lambda x: x["count"], reverse=True)
    step_bottlenecks.sort(key=lambda x: x["completion_rate"])

    best_cur_streak = max((int(r["current_streak"]) for r in enriched if r["is_active"]), default=0)
    return {
        "focus_date": td_s,
        "day_label": td.strftime("%A, %b %-d"),
        "routines": enriched,
        "templates": [
            {"key": k, "name": v["name"], "category": v["category"], "icon": v["icon"], "color_hex": v["color_hex"], "description": v["description"], "step_count": len(v["steps"]), "target_minutes": v["target_minutes"]}
            for k, v in ROUTINE_STARTER_TEMPLATES.items()
        ],
        "summary": {
            "active_count": sum(1 for r in enriched if r["is_active"]),
            "total_count": len(enriched),
            "due_today": due_today_cnt,
            "completed_today": done_today_cnt,
            "in_progress_today": in_prog_today_cnt,
            "skipped_today": skip_today_cnt,
            "today_pct": round((done_today_cnt / due_today_cnt) * 100) if due_today_cnt else 0,
            "adherence_7d_pct": round((done_7d_tot / due_7d_tot) * 100) if due_7d_tot else 0,
            "adherence_30d_pct": round((done_30d_tot / due_30d_tot) * 100) if due_30d_tot else 0,
            "best_active_streak": best_cur_streak,
            "minutes_7d": mins_7d,
            "minutes_30d": mins_30d,
        },
        "heatmap_30d": heatmap,
        "dow_stats": dow_stats,
        "category_breakdown": cat_breakdown,
        "step_bottlenecks": step_bottlenecks[:8],
    }
