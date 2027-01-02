"""Read-only data tools for the AI assistant.

The model never gets a database handle. It calls these tools by name and receives compact text.
Every tool is:
  * read-only (the only write path is `propose_actions`, which just records proposals that the
    existing review queue in ai_integration validates, backs up and lets the user approve),
  * gated by the AI's enabled data domains (Settings -> AI -> What AI can see), so a domain the user
    switched off is invisible to every tool,
  * built on the same analytics functions the app's screens use, so numbers match what the user sees,
  * size-capped, with hints on how to narrow a query that was cut short.

Hard-blocked data (passwords, vault secrets, tokens, API keys, raw files) is never reachable: tables are
only readable when they appear in an enabled DATA_DOMAIN, and rows pass through the same sanitizer
(`ai_integration._sanitize_row`) as the briefing.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
from typing import Any

from . import analytics as A
from .search import load_catalog, search_everything

# Global Search category -> AI data domain (search results must respect the AI's domain switches).
SEARCH_CAT_DOMAIN: dict[str, str] = {
    "transactions": "transactions", "accounts": "accounts", "bills": "subscriptions", "goals": "budgets_goals",
    "investments": "investments", "reminders": "reminders_routines", "routines": "reminders_routines",
    "calendar": "calendar_planner", "notes": "notes", "shopping": "reminders_routines",
    "files": "sensitive_file_cabinet", "meds": "medications", "workouts": "wellness", "diet": "diet",
    "cycle": "sensitive_cycle", "discs": "running_disc_golf", "courses": "running_disc_golf",
    "rounds": "running_disc_golf", "people": "household_misc", "running": "running_disc_golf",
    "classes": "school", "assignments": "school", "vehicles": "vehicles", "work": "jobs_income",
}

# Tables get_records must never open even when their domain is on (encrypted indexes, raw blobs).
_NEVER_TABLES = {"vault_items", "vault_files", "file_cabinet_blobs", "file_cabinet_security", "vault_config", "email_accounts",
                 "plaid_enrollments", "plaid_accounts", "teller_enrollments", "teller_accounts", "record_locks"}

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
RESULT_CAP = 4000


def _ai() -> Any:
    from . import ai_integration as m  # imported lazily: ai_integration imports this module

    return m


# ---------------------------------------------------------------------------
# Compaction helpers
# ---------------------------------------------------------------------------


def _clean(o: Any, list_cap: int, depth: int = 0) -> Any:
    if isinstance(o, dict):
        drop = _ai()._DROP_COLS_GENERIC
        return {str(k): _clean(v, list_cap, depth + 1) for k, v in o.items()
                if v not in (None, "", [], {}) and str(k).lower() not in drop}
    if isinstance(o, (list, tuple)):
        items = [_clean(v, list_cap, depth + 1) for v in o[:list_cap]]
        if len(o) > list_cap:
            items.append(f"… {len(o) - list_cap} more")
        return items
    if isinstance(o, float):
        return round(o, 2)
    if isinstance(o, str):
        return o if len(o) <= 160 else o[:160] + "…"
    return o


def compact_json(obj: Any, max_chars: int = RESULT_CAP) -> str:
    """JSON that fits `max_chars`: drops empties, rounds floats and shortens lists step by step."""
    s = ""
    for cap in (25, 15, 10, 6, 4, 2):
        s = json.dumps(_clean(obj, cap), separators=(",", ":"), default=str, ensure_ascii=False)
        if len(s) <= max_chars:
            return s
    return s[: max(0, max_chars - 40)] + "…(cut: ask for a narrower section)"


def _money(v: float) -> str:
    return f"${v:,.2f}"


def _res(text: str, summary: str, ok: bool = True) -> dict[str, Any]:
    return {"ok": ok, "text": text, "summary": summary}


def _bad_date(v: Any) -> bool:
    return bool(v) and not _DATE.match(str(v))


# ---------------------------------------------------------------------------
# Relative periods: small models get "this month vs last month" wrong (Nov/Oct on Dec 30), so the
# app resolves the dates and the model only names the period.
# ---------------------------------------------------------------------------

PERIODS = ("today", "yesterday", "this_week", "last_week", "last_7d", "last_30d", "last_90d", "this_month", "last_month", "this_year", "last_year")
_YM = re.compile(r"^(\d{4})-(\d{2})$")
_Y = re.compile(r"^(\d{4})$")


def _month_end(y: int, m: int) -> dt.date:
    return (dt.date(y + (m == 12), m % 12 + 1, 1)) - dt.timedelta(days=1)


def resolve_period(name: Any, today: dt.date | None = None) -> tuple[str, str] | None:
    """(start, end) ISO dates for a period name, or None when it isn't one. `ytd` = this_year."""
    t = today or dt.date.today()
    n = str(name or "").strip().lower().replace(" ", "_")
    if _YM.match(n):
        y, m = int(n[:4]), int(n[5:7])
        if not 1 <= m <= 12:
            return None
        return dt.date(y, m, 1).isoformat(), _month_end(y, m).isoformat()
    if _Y.match(n):
        y = int(n)
        return dt.date(y, 1, 1).isoformat(), dt.date(y, 12, 31).isoformat()
    n = {"ytd": "this_year", "year_to_date": "this_year", "month_to_date": "this_month", "mtd": "this_month", "past_month": "last_30d",
         "last_year_total": "last_year", "week": "this_week", "month": "this_month", "year": "this_year"}.get(n, n)
    mon = t - dt.timedelta(days=t.weekday())
    if n == "today":
        return t.isoformat(), t.isoformat()
    if n == "yesterday":
        y = t - dt.timedelta(days=1)
        return y.isoformat(), y.isoformat()
    if n == "this_week":
        return mon.isoformat(), t.isoformat()
    if n == "last_week":
        return (mon - dt.timedelta(days=7)).isoformat(), (mon - dt.timedelta(days=1)).isoformat()
    if n in ("last_7d", "last_30d", "last_90d"):
        return (t - dt.timedelta(days=int(n[5:-1]) - 1)).isoformat(), t.isoformat()
    if n == "this_month":
        return t.replace(day=1).isoformat(), t.isoformat()
    if n == "last_month":
        first = t.replace(day=1)
        end = first - dt.timedelta(days=1)
        return end.replace(day=1).isoformat(), end.isoformat()
    if n == "this_year":
        return t.replace(month=1, day=1).isoformat(), t.isoformat()
    if n == "last_year":
        return dt.date(t.year - 1, 1, 1).isoformat(), dt.date(t.year - 1, 12, 31).isoformat()
    return None


_PERIOD_HELP = "Use one of: " + ", ".join(PERIODS) + ", or YYYY-MM / YYYY."


def _bucket_totals(conn: sqlite3.Connection, start: str, end: str, kind: str, group_by: str) -> tuple[float, int, dict[str, list[float]]]:
    """Total, count and per-group sums of one cashflow kind in a date range (same rules as the app's charts)."""
    rows = conn.execute(
        "SELECT id, date, account_id, to_account_id, description, merchant, category, type, amount, source, manual_override, is_transfer "
        "FROM transactions WHERE date >= ? AND date <= ?", (start, end)).fetchall()
    total, count, groups = 0.0, 0, {}
    for r in rows:
        d = dict(r)
        if A.cashflow_bucket(d) != kind:
            continue
        amt = float(d["amount"] or 0)
        total += amt
        count += 1
        if group_by == "merchant":
            key = str(d["merchant"] or d["description"] or "Unknown").strip().title()[:40]
        else:
            key = str(d["category"] or "Uncategorized")
        g = groups.setdefault(key, [0.0, 0])
        g[0] += amt
        g[1] += 1
    return total, count, groups


def _pct(new: float, old: float) -> str:
    if not old:
        return "new" if new else "0%"
    return f"{(new - old) / abs(old) * 100:+.1f}%"


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------


def _t_describe_data(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], args: dict[str, Any], cap: int) -> dict[str, Any]:
    ai = _ai()
    lines: list[str] = []
    for d in ai.DATA_DOMAINS:
        if d["key"] not in enabled:
            continue
        parts: list[str] = []
        for tbl in d["tables"]:
            if tbl in _NEVER_TABLES:
                continue
            try:
                n = int(conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
                cols = [r[1] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall() if r[1].lower() not in ai._DROP_COLS_GENERIC]
            except sqlite3.Error:
                continue
            shown = ", ".join(cols[:16]) + (", …" if len(cols) > 16 else "")
            parts.append(f"{tbl} ({n} rows): {shown}")
        if parts:
            lines.append(f"[{d['key']}] {d['label']}\n  " + "\n  ".join(parts))
    text = "\n".join(lines)[:cap]
    return _res(text or "No data areas are switched on for the AI.", f"Looked at which data areas exist ({len(lines)} on)")


def _t_search(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], args: dict[str, Any], cap: int) -> dict[str, Any]:
    q = str(args.get("query") or "").strip()
    if not q:
        return _res("Give a search `query`.", "search: empty query", False)
    limit = max(1, min(30, int(args.get("limit") or 12)))
    cat = str(args.get("category") or "").strip()
    # The AI's own data-domain switches decide what it may see, not which apps the user hid in the
    # sidebar, so open every search category/section here and filter by AI domain below.
    st = dict(settings)
    st["disabled_sections"] = ""
    st["global_search_json"] = json.dumps({"cats": {k: True for k in SEARCH_CAT_DOMAIN}, "include_done": True})
    for c in load_catalog().get("categories", []):
        for g in [c.get("gate")] + [src.get("gate") for src in c.get("sources", [])]:
            if g and g.get("feat"):
                st[g["feat"]] = "true"
    r = search_everything(conn, q, settings=st, cat=cat, limit=60)
    rows: list[str] = []
    skipped = 0
    for it in r.get("results") or []:
        dom = SEARCH_CAT_DOMAIN.get(str(it.get("cat")))
        if not dom or dom not in enabled:
            skipped += 1
            continue
        rows.append(f"[{it.get('cat')} #{it.get('id')}] {it.get('title')} — {it.get('subtitle')}" + (f" ({it['badge']})" if it.get("badge") else ""))
        if len(rows) >= limit:
            break
    counts = ", ".join(f"{c.get('key')}={c.get('count')}" for c in (r.get("categories") or []) if c.get("count") and SEARCH_CAT_DOMAIN.get(str(c.get("key"))) in enabled)
    text = (f"{len(rows)} match(es) for “{q}”" + (f" (by area: {counts})" if counts else "") + ":\n" + "\n".join(rows)) if rows else f"Nothing found for “{q}”."
    return _res(text[:cap], f"Searched everything for “{q}”: {len(rows)} hit(s)")


def _t_query_transactions(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], args: dict[str, Any], cap: int) -> dict[str, Any]:
    start, end = args.get("start"), args.get("end")
    period = str(args.get("period") or "").strip()
    if period and not (start or end):
        pr = resolve_period(period)
        if not pr:
            return _res(f"Unknown period “{period}”. {_PERIOD_HELP}", "query_transactions: bad period", False)
        start, end = pr
    if _bad_date(start) or _bad_date(end):
        return _res("Dates must be YYYY-MM-DD.", "query_transactions: bad date", False)
    kind = str(args.get("kind") or "spending").lower()
    if kind not in ("spending", "income", "invested", "transfer", "all"):
        kind = "spending"
    group_by = str(args.get("group_by") or "none").lower()
    if group_by not in ("none", "category", "merchant", "month", "week", "account"):
        group_by = "none"
    limit = max(0, min(40, int(args.get("limit") if args.get("limit") is not None else 12)))
    order = "amount" if str(args.get("order") or "").lower().startswith("amount") else "date"

    where, params = ["1=1"], []
    if start:
        where.append("date >= ?"); params.append(start)
    if end:
        where.append("date <= ?"); params.append(end)
    if args.get("category"):
        where.append("category = ? COLLATE NOCASE"); params.append(str(args["category"]))
    if args.get("merchant"):
        where.append("(merchant LIKE ? OR description LIKE ?)"); params += [f"%{args['merchant']}%"] * 2
    if args.get("account_id") not in (None, ""):
        where.append("(account_id = ? OR to_account_id = ?)"); params += [int(args["account_id"])] * 2
    if args.get("min_amount") not in (None, ""):
        where.append("amount >= ?"); params.append(float(args["min_amount"]))
    if args.get("max_amount") not in (None, ""):
        where.append("amount <= ?"); params.append(float(args["max_amount"]))
    rows = [dict(r) for r in conn.execute(
        f"SELECT id, date, account_id, to_account_id, description, merchant, category, type, amount, source, manual_override, is_transfer "
        f"FROM transactions WHERE {' AND '.join(where)} ORDER BY date DESC, id DESC LIMIT 60000", params).fetchall()]
    totals: dict[str, list[float]] = {}
    picked: list[dict[str, Any]] = []
    for r in rows:
        b = A.cashflow_bucket(r)
        r["_bucket"] = b
        t = totals.setdefault(b, [0.0, 0])
        t[0] += float(r["amount"] or 0)
        t[1] += 1
        if kind == "all" or b == kind:
            picked.append(r)

    acct_names: dict[int, str] = {}
    if group_by == "account":
        acct_names = {int(a["id"]): a["name"] for a in conn.execute("SELECT id, name FROM accounts").fetchall()}

    def key_of(r: dict[str, Any]) -> str:
        if group_by == "category":
            return str(r["category"] or "Uncategorized")
        if group_by == "merchant":
            return str(r["merchant"] or r["description"] or "Unknown").strip().title()[:40]
        if group_by == "month":
            return str(r["date"])[:7]
        if group_by == "week":
            d = dt.date.fromisoformat(str(r["date"])[:10])
            return (d - dt.timedelta(days=d.weekday())).isoformat()
        return acct_names.get(int(r["account_id"] or 0), f"account {r['account_id']}")

    out: list[str] = []
    span = f"{start or 'the beginning'} to {end or 'today'}"
    out.append(f"Transactions {span}" + (f", category={args['category']}" if args.get("category") else "") + (f", merchant~{args['merchant']}" if args.get("merchant") else "") + f" ({len(rows)} matched)")
    out.append("Totals by type (same rules as the app's charts): " + (" | ".join(f"{b}: {_money(v[0])} ({int(v[1])} tx)" for b, v in sorted(totals.items())) or "none"))
    if kind != "all":
        k = totals.get(kind, [0.0, 0])
        out.append(f"=> {kind.upper()} total: {_money(k[0])} over {int(k[1])} transactions" + (f" (avg {_money(k[0] / k[1])})" if k[1] else ""))
    if group_by != "none" and picked:
        groups: dict[str, list[float]] = {}
        for r in picked:
            g = groups.setdefault(key_of(r), [0.0, 0])
            g[0] += float(r["amount"] or 0)
            g[1] += 1
        ordered = sorted(groups.items(), key=(lambda kv: kv[0]) if group_by in ("month", "week") else (lambda kv: -kv[1][0]))
        out.append(f"By {group_by} ({len(ordered)} groups" + (", top 25 shown" if len(ordered) > 25 else "") + "):")
        out += [f"  {k}: {_money(v[0])} ({int(v[1])} tx)" for k, v in ordered[:25]]
    if limit and picked:
        sample = sorted(picked, key=(lambda r: -float(r["amount"] or 0)) if order == "amount" else (lambda r: (r["date"], r["id"])), reverse=(order == "date"))[:limit]
        out.append(f"{'Largest' if order == 'amount' else 'Most recent'} {len(sample)}:")
        out += [f"  #{r['id']} {r['date']} {(r['merchant'] or r['description'] or '')[:34]} | {r['category'] or '-'} | {_money(float(r['amount'] or 0))} | {r['type']}" for r in sample]
    if len(rows) >= 60000:
        out.append("(more than 60,000 matched: narrow the dates)")
    summ = f"Checked transactions {span}: {len(rows)} matched" + (f", {kind} {_money(totals.get(kind, [0.0])[0])}" if kind != "all" else "")
    return _res("\n".join(out)[:cap], summ)


def _move(old: float, new: float) -> str:
    """'UP $12.00, +5.0%' / 'DOWN $12.00, -5.0%' going from `old` to `new` (words, so no model has to read a sign)."""
    d = new - old
    word = "UP" if d > 0.004 else "DOWN" if d < -0.004 else "SAME"
    if word == "SAME":
        return "SAME"
    return f"{word} {_money(abs(d))}, {_pct(new, old)}"


def _t_compare_spending(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], args: dict[str, Any], cap: int) -> dict[str, Any]:
    pa, pb = str(args.get("period_a") or "this_month").strip(), str(args.get("period_b") or "last_month").strip()
    ra, rb = resolve_period(pa), resolve_period(pb)
    for nm, r in ((pa, ra), (pb, rb)):
        if not r:
            return _res(f"Unknown period “{nm}”. {_PERIOD_HELP}", "compare_spending: bad period", False)
    kind = str(args.get("kind") or "spending").lower()
    if kind not in ("spending", "income", "invested", "transfer"):
        kind = "spending"
    group_by = "merchant" if str(args.get("group_by") or "").lower() == "merchant" else "category"
    limit = max(1, min(25, int(args.get("limit") or 8)))
    # Always read the comparison forward in time (earlier period -> later period) whatever order the
    # model named them in: small models flip the direction of "A minus B" about half the time.
    (p_from, r_from), (p_to, r_to) = sorted(((pb, rb), (pa, ra)), key=lambda x: x[1][0])
    t_from, c_from, g_from = _bucket_totals(conn, r_from[0], r_from[1], kind, group_by)
    t_to, c_to, g_to = _bucket_totals(conn, r_to[0], r_to[1], kind, group_by)
    out = [f"{kind.capitalize()} by {group_by}, going from {p_from} to {p_to} (today is {dt.date.today().isoformat()}):",
           f"FROM {p_from} ({r_from[0]} to {r_from[1]}): {_money(t_from)} over {c_from} transactions",
           f"TO {p_to} ({r_to[0]} to {r_to[1]}): {_money(t_to)} over {c_to} transactions",
           f"Overall: {_move(t_from, t_to)}"]
    if {pa.lower(), pb.lower()} == {"this_month", "last_month"}:
        # Like-for-like: this month so far against the same number of days last month.
        days = dt.date.today().day
        lm = resolve_period("last_month") or ("", "")
        lm_end = min(dt.date.fromisoformat(lm[0]) + dt.timedelta(days=days - 1), dt.date.fromisoformat(lm[1]))
        tm_total = _bucket_totals(conn, resolve_period("this_month")[0], resolve_period("this_month")[1], kind, group_by)[0]
        lm_td = _bucket_totals(conn, lm[0], lm_end.isoformat(), kind, group_by)[0]
        out.append(f"Pace (first {days} days of each month): last month {_money(lm_td)} -> this month {_money(tm_total)}: {_move(lm_td, tm_total)}.")
        today = dt.date.today()
        month_days = _month_end(today.year, today.month).day
        if days < month_days and kind == "spending":
            proj = tm_total / days * month_days
            lm_full = _bucket_totals(conn, lm[0], lm[1], kind, group_by)[0]
            out.append(f"At this rate this month ends near {_money(proj)} (last month ended at {_money(lm_full)}: {_move(lm_full, proj)}).")
    keys = set(g_from) | set(g_to)
    rows = sorted(((k, g_from.get(k, [0.0, 0])[0], g_to.get(k, [0.0, 0])[0]) for k in keys), key=lambda r: -abs(r[2] - r[1]))
    out.append(f"Biggest changes, top {min(limit, len(rows))} of {len(rows)} ({p_from} -> {p_to}):")
    out += [f"  {k}: {_money(a)} -> {_money(b)} ({_move(a, b)})" for k, a, b in rows[:limit]]
    return _res("\n".join(out)[:cap], f"Compared {kind} {p_from} vs {p_to}: {_money(t_from)} -> {_money(t_to)}")


def _t_get_accounts(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], args: dict[str, Any], cap: int) -> dict[str, Any]:
    data = A.fetch_accounts_summary(conn)
    keep = ("id", "name", "institution", "type", "balance", "monthly_payment", "apr", "credit_limit", "due_day", "original_amount", "is_deferred", "last_four")
    accts = [{k: a.get(k) for k in keep if a.get(k) not in (None, "", 0)} for a in data.get("accounts") or [] if a.get("is_active", 1)]
    text = compact_json({"accounts": accts, "totals": data.get("totals")}, cap)
    return _res(text, f"Read {len(accts)} accounts")


def _t_get_bills(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], args: dict[str, Any], cap: int) -> dict[str, Any]:
    days = max(1, min(365, int(args.get("days_ahead") or 30)))
    subs = A.compute_subscriptions(conn).get("subscriptions") or []
    keep = ("id", "name", "amount", "effective_charge", "frequency", "next_due_date", "days_until", "is_overdue", "auto_deduct", "status", "account_name", "is_paid_early")
    rows = [s for s in subs if str(s.get("status")) in ("active", "trial") and s.get("days_until") is not None and int(s["days_until"]) <= days]
    rows.sort(key=lambda s: int(s["days_until"]))
    lite = [{k: s.get(k) for k in keep if s.get(k) not in (None, "")} for s in rows]
    total = sum(float(s.get("effective_charge") or s.get("amount") or 0) for s in rows)
    text = f"Bills/subscriptions due within {days} days: {len(rows)}, about {_money(total)} in total.\n" + compact_json(lite, cap - 120)
    return _res(text, f"Looked at bills due in the next {days} days ({len(rows)})")


def _t_get_budget_status(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], args: dict[str, Any], cap: int) -> dict[str, Any]:
    cw = A.compute_dashboard(conn, "3M").get("current_week") or {}
    return _res(compact_json(cw, cap), "Read this week's budget status")


def _mod(fn: Any) -> Any:
    return fn


def _modules() -> dict[str, tuple[str, Any]]:
    """name -> (domain that must be on, callable(conn, settings, args))."""
    from . import diet_tracker as D

    def year_month(a: dict[str, Any]) -> tuple[int | None, int | None]:
        return (int(a["year"]) if a.get("year") else None, int(a["month"]) if a.get("month") else None)

    return {
        "dashboard": ("accounts", lambda c, s, a: A.compute_dashboard(c, str(a.get("range") or "3M"))),
        "metrics": ("transactions", lambda c, s, a: A.compute_metrics(c, str(a.get("range") or "3M"))),
        "goals": ("budgets_goals", lambda c, s, a: A.compute_goals(c)),
        "subscriptions": ("subscriptions", lambda c, s, a: A.compute_subscriptions(c)),
        "investments": ("investments", lambda c, s, a: A.compute_investments(c, None, s)),
        "credit": ("credit", lambda c, s, a: A.compute_credit(c)),
        "gig": ("jobs_income", lambda c, s, a: A.compute_spark_analytics(c, int(a["year"]) if a.get("year") else None, s)),
        "paystubs": ("jobs_income", lambda c, s, a: A.compute_paystub_analytics(c, int(a["year"]) if a.get("year") else None, s)),
        "taxes": ("jobs_income", lambda c, s, a: A.compute_tax_summary(c, int(a["year"]) if a.get("year") else None, s)),
        "school": ("school", lambda c, s, a: A.compute_school(c)),
        "assignments": ("school", lambda c, s, a: A.compute_assignments(c)),
        "vehicles": ("vehicles", lambda c, s, a: A.compute_vehicles(c)),
        "wellness": ("wellness", lambda c, s, a: A.compute_wellness(c)),
        "running": ("running_disc_golf", lambda c, s, a: A.compute_running(c)),
        "disc_golf": ("running_disc_golf", lambda c, s, a: A.compute_disc_golf(c)),
        "diet": ("diet", lambda c, s, a: D.compute_diet_summary(c, str(a["date"]) if a.get("date") else None)),
        "calendar": ("calendar_planner", lambda c, s, a: A.compute_calendar(c, *year_month(a))),
        "my_day": ("reminders_routines", lambda c, s, a: A.compute_my_day(c, str(a["date"]) if a.get("date") else None)),
        "reminders": ("reminders_routines", lambda c, s, a: A.compute_reminders(c)),
        "insights": ("accounts", lambda c, s, a: A.compute_personalized_insights(c, s)),
    }


def _describe(v: Any) -> str:
    if isinstance(v, list):
        ex = ""
        if v and isinstance(v[0], dict):
            ex = " of {" + ", ".join(list(v[0].keys())[:8]) + "}"
        return f"list[{len(v)}]{ex}"
    if isinstance(v, dict):
        return "object{" + ", ".join(list(v.keys())[:8]) + ("…" if len(v) > 8 else "") + "}"
    return str(v)[:40]


def _t_get_module(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], args: dict[str, Any], cap: int) -> dict[str, Any]:
    mods = _modules()
    name = str(args.get("name") or "").strip().lower()
    avail = {k: v for k, v in mods.items() if v[0] in enabled}
    if name not in avail:
        return _res(f"Unknown or switched-off module “{name}”. Available: {', '.join(sorted(avail))}.", f"get_module: {name} unavailable", False)
    data = avail[name][1](conn, settings, args)
    section = str(args.get("section") or "").strip()
    if not section:
        summary_obj = data.get("summary") if isinstance(data, dict) and isinstance(data.get("summary"), (dict, list)) else None
        others = {k: _describe(v) for k, v in data.items() if k != "summary"} if isinstance(data, dict) else {}
        scalars = {k: v for k, v in (data.items() if isinstance(data, dict) else []) if isinstance(v, (int, float, str)) and k != "summary"}
        body = {"summary": summary_obj if summary_obj is not None else (data if not isinstance(data, dict) else None), **scalars}
        text = compact_json(body, cap - 700) + "\nMore detail: call get_module again with section=<one of> " + compact_json(others, 650)
        return _res(text, f"Read the {name} overview")
    if not isinstance(data, dict) or section not in data:
        keys = ", ".join(data.keys()) if isinstance(data, dict) else ""
        return _res(f"No section “{section}” in {name}. Sections: {keys}.", f"get_module: bad section {section}", False)
    val = data[section]
    limit = max(1, min(60, int(args.get("limit") or 15)))
    offset = max(0, int(args.get("offset") or 0))
    if isinstance(val, list):
        page = val[offset: offset + limit]
        more = max(0, len(val) - offset - len(page))
        text = f"{name}.{section}: showing {len(page)} of {len(val)} (offset {offset})" + (f"; pass offset={offset + len(page)} for the next {min(limit, more)}" if more else "") + "\n" + compact_json(page, cap - 200)
    else:
        text = f"{name}.{section}:\n" + compact_json(val, cap - 100)
    return _res(text, f"Read {name} › {section}")


_OPS = {"=": "=", "==": "=", "!=": "!=", ">": ">", ">=": ">=", "<": "<", "<=": "<=", "like": "LIKE", "contains": "LIKE"}


def _t_get_records(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], args: dict[str, Any], cap: int) -> dict[str, Any]:
    ai = _ai()
    allowed: dict[str, str] = {}
    for d in ai.DATA_DOMAINS:
        if d["key"] in enabled:
            for t in d["tables"]:
                if t not in _NEVER_TABLES:
                    allowed.setdefault(t, d["key"])
    tbl = str(args.get("table") or "").strip()
    if tbl not in allowed:
        return _res(f"Table “{tbl}” isn't available. Call describe_data to see readable tables.", f"get_records: {tbl} unavailable", False)
    cols = [r[1] for r in conn.execute(f"PRAGMA table_info({tbl})").fetchall()]
    where, params = ["1=1"], []
    for f in (args.get("filters") or [])[:8]:
        if not isinstance(f, dict):
            continue
        col, op, val = str(f.get("column") or ""), str(f.get("op") or "=").lower(), f.get("value")
        if col not in cols or not _IDENT.match(col):
            return _res(f"Unknown column “{col}” in {tbl}. Columns: {', '.join(cols)}.", "get_records: bad column", False)
        if op in ("is_null", "not_null"):
            where.append(f"({col} IS NULL OR {col} = '')" if op == "is_null" else f"({col} IS NOT NULL AND {col} != '')")
        elif op in _OPS:
            where.append(f"{col} {_OPS[op]} ?")
            params.append(f"%{val}%" if _OPS[op] == "LIKE" and "%" not in str(val) else val)
    if args.get("contains"):
        text_cols = [c for c in cols if c.lower() not in ai._DROP_COLS_GENERIC and not c.endswith("_id") and c != "id"][:8]
        if text_cols:
            where.append("(" + " OR ".join(f"CAST({c} AS TEXT) LIKE ?" for c in text_cols) + ")")
            params += [f"%{args['contains']}%"] * len(text_cols)
    order_col = str(args.get("order_by") or ("date" if "date" in cols else "id" if "id" in cols else cols[0]))
    if order_col not in cols:
        order_col = "id" if "id" in cols else cols[0]
    direction = "ASC" if args.get("descending") is False else "DESC"
    limit = max(1, min(50, int(args.get("limit") or 15)))
    total = int(conn.execute(f"SELECT COUNT(*) FROM {tbl} WHERE {' AND '.join(where)}", params).fetchone()[0])
    pick = [c for c in (args.get("columns") or []) if c in cols] or None
    sel = ", ".join(pick) if pick else "*"
    rows = conn.execute(f"SELECT {sel} FROM {tbl} WHERE {' AND '.join(where)} ORDER BY {order_col} {direction} LIMIT ?", params + [limit]).fetchall()
    clean = [r for r in (ai._sanitize_row(tbl, dict(r)) for r in rows) if r]
    text = f"{tbl}: {total} matching row(s), showing {len(clean)} (ordered by {order_col} {direction.lower()})" + (" — narrow with filters/contains or raise `limit`" if total > len(clean) else "") + "\n" + compact_json(clean, cap - 160)
    return _res(text, f"Read {len(clean)} of {total} rows from {tbl}")


def _t_money(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], args: dict[str, Any], cap: int) -> dict[str, Any]:
    """Router tool for Lite models: dispatches query/compare/accounts/bills/budget to existing handlers."""
    kind = str(args.get("op") or args.get("kind_op") or args.get("view") or args.get("kind") or "query").strip().lower()
    alias = {"tx": "query", "transactions": "query", "spending": "query", "income": "query",
             "cmp": "compare", "diff": "compare", "account": "accounts", "balances": "accounts",
             "bill": "bills", "subscriptions": "bills", "subs": "bills", "budgets": "budget"}
    op = alias.get(kind, kind)
    dom_map = {"query": "transactions", "compare": "transactions", "accounts": "accounts",
               "bills": "subscriptions", "budget": "budgets_goals"}
    if op not in dom_map:
        return _res("Unknown money op. Use one of: query, compare, accounts, bills, budget.", f"money: unknown op {op}", False)
    if dom_map[op] not in enabled:
        return _res(f"The {dom_map[op]} area is switched off for the AI.", f"money.{op}: domain off", False)
    if op == "query":
        q_args = dict(args)
        if kind in ("spending", "income"):
            q_args["kind"] = kind
        elif str(args.get("tx_kind") or "").lower() in ("spending", "income", "invested", "transfer", "all"):
            q_args["kind"] = str(args["tx_kind"]).lower()
        return _t_query_transactions(conn, settings, enabled, q_args, cap)
    if op == "compare":
        c_args = dict(args)
        if str(args.get("tx_kind") or "").lower() in ("spending", "income", "invested", "transfer"):
            c_args["kind"] = str(args["tx_kind"]).lower()
        return _t_compare_spending(conn, settings, enabled, c_args, cap)
    if op == "accounts":
        return _t_get_accounts(conn, settings, enabled, args, cap)
    if op == "bills":
        return _t_get_bills(conn, settings, enabled, args, cap)
    return _t_get_budget_status(conn, settings, enabled, args, cap)


def _t_get_preferences(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], args: dict[str, Any], cap: int) -> dict[str, Any]:
    from . import ai_customize
    group = str(args.get("group") or "").strip().lower()
    data = ai_customize.get_preferences(settings, group=group)
    return _res(compact_json(data, max_chars=cap), f"Read app preferences ({group or 'all'})")


def _summary_money(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], period: str, depth: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    pr = resolve_period(period) or resolve_period("last_30d")
    start, end = pr
    if "transactions" in enabled:
        sp, sp_n, sp_g = _bucket_totals(conn, start, end, "spending", "category")
        inc, inc_n, _ = _bucket_totals(conn, start, end, "income", "category")
        out["period"] = f"{start}..{end}"
        out["spending"] = round(sp, 2)
        out["spending_tx"] = sp_n
        out["income"] = round(inc, 2)
        out["net"] = round(inc - sp, 2)
        if depth == "detail":
            out["top_categories"] = [[k, round(v[0], 2)] for k, v in sorted(sp_g.items(), key=lambda x: -x[1][0])[:6]]
    if "accounts" in enabled:
        d = A.compute_dashboard(conn, "3M") or {}
        s = d.get("summary") or d.get("kpis") or {}
        if s:
            out["net_worth"] = round(float(s.get("net_worth") or 0), 2)
    if "subscriptions" in enabled:
        bs = (A.compute_subscriptions(conn) or {}).get("summary") or {}
        out["bills_due_7d"] = bs.get("due_7d_count", 0)
        out["bills_due_7d_total"] = round(float(bs.get("due_7d_total") or 0), 2)
    return out


def _t_get_summary(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], args: dict[str, Any], cap: int) -> dict[str, Any]:
    raw_mods = args.get("modules")
    if isinstance(raw_mods, list) and raw_mods:
        wanted = [str(m).strip().lower() for m in raw_mods if str(m).strip()]
    else:
        wanted = ["money", "wellness", "running", "disc_golf", "school", "vehicles", "reminders", "calendar"]
    period = str(args.get("period") or "last_30d").strip()
    depth = "detail" if str(args.get("depth") or "summary").strip().lower() == "detail" else "summary"
    mods_fn = _modules()
    alias = {"health": "wellness", "bills": "subscriptions", "budget": "goals", "tasks": "reminders"}
    sections: dict[str, Any] = {}
    skipped: list[str] = []

    for m_raw in wanted[:12]:
        m = alias.get(m_raw, m_raw)
        if m == "money":
            if {"transactions", "accounts", "subscriptions"} & enabled:
                sections["money"] = _summary_money(conn, settings, enabled, period, depth)
            else:
                skipped.append("money (off)")
            continue
        if m == "email":
            if "sensitive_mail" not in enabled:
                skipped.append("email (needs Mail consent)")
                continue
            rows = conn.execute(
                "SELECT subject, from_addr, date_iso, snippet FROM mail_cache ORDER BY date_iso DESC, id DESC LIMIT ?",
                (10 if depth == "detail" else 5,),
            ).fetchall()
            sections["email"] = [dict(r) for r in rows]
            continue
        entry = mods_fn.get(m)
        if not entry:
            skipped.append(f"{m} (unknown)")
            continue
        dom, loader = entry
        if dom not in enabled:
            skipped.append(f"{m} (off)")
            continue
        try:
            data = loader(conn, settings, {})
            if not isinstance(data, dict):
                continue
            picked = data.get("summary") or data.get("smart_counts") or data.get("kpis") or data.get("totals")
            if isinstance(picked, dict):
                items = list(picked.items())[: (10 if depth == "detail" else 5)]
                sections[m] = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in items if v not in (None, "")}
            else:
                sections[m] = _clean(data, 4 if depth == "summary" else 8)
        except Exception:
            skipped.append(f"{m} (error)")

    out: dict[str, Any] = {"period": period, "depth": depth, "modules": sections}
    if skipped:
        out["skipped"] = skipped
    txt = compact_json(out, max_chars=cap)
    return _res(txt, f"Summary across {len(sections)} module(s) ({period}, {depth})")


def _t_suggest_automations(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], args: dict[str, Any], cap: int) -> dict[str, Any]:
    focus = str(args.get("focus") or "all").strip().lower()
    today = dt.date.today()
    d90 = (today - dt.timedelta(days=90)).isoformat()
    d180 = (today - dt.timedelta(days=180)).isoformat()
    suggestions: list[dict[str, Any]] = []

    # 1. Repeated merchants without a category_rules entry -> add_category_rule
    if focus in ("all", "categories") and "transactions" in enabled:
        existing_pats = [
            str(r[0] or "").strip().lower()
            for r in conn.execute("SELECT pattern FROM category_rules WHERE COALESCE(enabled, 1) = 1").fetchall()
            if str(r[0] or "").strip()
        ]
        rows = conn.execute(
            "SELECT merchant, description, category, type FROM transactions WHERE date >= ? AND type IN ('expense','payment','withdrawal','fee')",
            (d180,),
        ).fetchall()
        by_m: dict[str, dict[str, int]] = {}
        for r in rows:
            m = str(r["merchant"] or r["description"] or "").strip()
            cat = str(r["category"] or "").strip()
            if not m or not cat or cat.lower() in ("other", "uncategorized"):
                continue
            key = m.lower()[:40]
            if any(p in key or key in p for p in existing_pats):
                continue
            b = by_m.setdefault(key, {"_label": m[:40], "_total": 0})
            b["_total"] += 1
            b[cat] = b.get(cat, 0) + 1
        for key, b in sorted(by_m.items(), key=lambda x: -x[1]["_total"]):
            tot = int(b["_total"])
            if tot < 3:
                continue
            cats = [(k, v) for k, v in b.items() if not k.startswith("_")]
            best_cat, best_n = max(cats, key=lambda x: x[1])
            if best_n / tot >= 0.7:
                suggestions.append({
                    "kind": "category_rule",
                    "reason": f"{b['_label']} appeared {tot} times in 180d ({best_n}/{tot} as {best_cat}) with no rule.",
                    "proposed_action": {
                        "action_type": "add_category_rule",
                        "summary": f"Auto-categorize {b['_label']} as {best_cat}",
                        "payload": {"pattern": key, "category": best_cat, "tx_type": "expense", "match_type": "contains"},
                    },
                })
                if len(suggestions) >= 5:
                    break

    # 2. Untracked monthly recurring charges -> add_subscription
    if focus in ("all", "bills") and "transactions" in enabled and "subscriptions" in enabled:
        active_subs = [
            str(r[0] or "").strip().lower() + " " + str(r[1] or "").strip().lower()
            for r in conn.execute("SELECT name, vendor FROM subscriptions WHERE COALESCE(status, 'active') = 'active'").fetchall()
        ]
        txs = conn.execute(
            "SELECT date, merchant, description, amount FROM transactions WHERE date >= ? AND type IN ('expense','payment','withdrawal') AND amount > 0 ORDER BY date ASC",
            (d180,),
        ).fetchall()
        groups: dict[str, list[tuple[dt.date, float, str]]] = {}
        for r in txs:
            label = str(r["merchant"] or r["description"] or "").strip()
            if not label:
                continue
            key = label.lower()[:32]
            if any(key in s or (s.strip() and s.strip().split()[0] in key) for s in active_subs if len(s.strip()) >= 3):
                continue
            try:
                dt_obj = dt.date.fromisoformat(str(r["date"])[:10])
            except ValueError:
                continue
            groups.setdefault(key, []).append((dt_obj, float(r["amount"]), label[:40]))
        for key, pts in groups.items():
            if len(pts) < 2:
                continue
            pts.sort(key=lambda x: x[0])
            gap = (pts[-1][0] - pts[-2][0]).days
            a1, a2 = pts[-2][1], pts[-1][1]
            if 24 <= gap <= 36 and a1 > 0 and abs(a2 - a1) / a1 <= 0.12:
                suggestions.append({
                    "kind": "untracked_bill",
                    "reason": f"{pts[-1][2]} charged ~${a2:.2f} about {gap} days apart and isn't in Bills.",
                    "proposed_action": {
                        "action_type": "add_subscription",
                        "summary": f"Track recurring bill: {pts[-1][2]} (${a2:.2f}/mo)",
                        "payload": {"name": pts[-1][2], "vendor": pts[-1][2], "amount": round(a2, 2), "frequency": "monthly"},
                    },
                })
                if len([x for x in suggestions if x["kind"] == "untracked_bill"]) >= 4:
                    break

    # 3. Modules with zero rows in the last 90 days -> set_modules off
    if focus in ("all", "modules"):
        dis = {x.strip() for x in str(settings.get("disabled_sections") or "").split(",") if x.strip()}
        checks = (
            ("school", "school", ("SELECT COUNT(*) FROM assignments WHERE COALESCE(created_at, due_date) >= ?", "SELECT COUNT(*) FROM school_items WHERE COALESCE(created_at, due_date) >= ?")),
            ("vehicles", "vehicles", ("SELECT COUNT(*) FROM vehicle_records WHERE date >= ?", "SELECT COUNT(*) FROM vehicle_odometer_logs WHERE date >= ?")),
            ("disc_golf", "disc_golf", ("SELECT COUNT(*) FROM disc_golf_rounds WHERE date >= ?",)),
            ("running", "running", ("SELECT COUNT(*) FROM runs WHERE date >= ?",)),
            ("shopping", "shopping", ("SELECT COUNT(*) FROM shopping_items WHERE created_at >= ?",)),
        )
        unused: list[str] = []
        for mod_key, sec_key, queries in checks:
            if sec_key in dis:
                continue
            total_90 = 0
            for qsql in queries:
                try:
                    total_90 += int(conn.execute(qsql, (d90,)).fetchone()[0])
                except sqlite3.Error:
                    continue
            if total_90 == 0:
                unused.append(mod_key)
        if unused:
            suggestions.append({
                "kind": "unused_modules",
                "reason": f"No entries in the last 90 days for: {', '.join(unused)}.",
                "proposed_action": {
                    "action_type": "set_modules",
                    "summary": f"Hide unused module(s): {', '.join(unused)}",
                    "payload": {"off": unused},
                },
            })

    # 4. Recurring overdue reminders -> routine / automation suggestion
    if focus in ("all", "reminders") and "reminders_routines" in enabled:
        overdue = conn.execute(
            "SELECT id, title, due_date, repeat_rule FROM reminders WHERE COALESCE(is_completed, 0) = 0 AND due_date != '' AND due_date < ? ORDER BY due_date ASC LIMIT 5",
            (today.isoformat(),),
        ).fetchall()
        if len(overdue) >= 2:
            titles = ", ".join(str(r["title"])[:28] for r in overdue[:3])
            suggestions.append({
                "kind": "overdue_reminders",
                "reason": f"{len(overdue)} overdue reminders (e.g. {titles}).",
                "proposed_action": {
                    "action_type": "add_ai_automation",
                    "summary": "Weekly overdue reminder triage",
                    "payload": {
                        "name": "Weekly Overdue Triage",
                        "cadence": "weekly",
                        "prompt": "Review my overdue reminders and help me reschedule or complete the top 3.",
                    },
                },
            })

    payload = {"count": len(suggestions), "focus": focus, "suggestions": suggestions}
    return _res(compact_json(payload, max_chars=cap), f"Found {len(suggestions)} automation suggestion(s)")


def _t_propose_actions(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], args: dict[str, Any], cap: int) -> dict[str, Any]:
    from . import ai_customize
    ai = _ai()
    good, bad = [], []
    hints: list[str] = []
    for a in (args.get("actions") or [])[:20]:
        if not (isinstance(a, dict) and str(a.get("action_type") or "") in ai.ACTION_SPECS):
            bad.append(str((a or {}).get("action_type") if isinstance(a, dict) else a)[:40])
            continue
        atype = str(a["action_type"])
        pl = a.get("payload") if isinstance(a.get("payload"), dict) else {}
        if atype == "update_setting":
            ok, norm, err = ai_customize.validate_setting(str(pl.get("key") or ""), pl.get("value"))
            if not ok:
                hints.append(err)
                continue
            a = {**a, "payload": {"key": str(pl.get("key") or "").strip(), "value": norm}}
        elif atype == "update_settings":
            upd = pl.get("updates") if isinstance(pl.get("updates"), dict) else {k: v for k, v in pl.items() if k != "updates"}
            cleaned: dict[str, str] = {}
            bad_u = False
            for sk, sv in upd.items():
                ok, norm, err = ai_customize.validate_setting(sk, sv)
                if not ok:
                    hints.append(err)
                    bad_u = True
                else:
                    cleaned[str(sk).strip()] = norm
            if bad_u or not cleaned:
                continue
            a = {**a, "payload": {"updates": cleaned}}
        elif atype == "set_theme":
            ok, upd, err = ai_customize.validate_theme_payload(pl, settings)
            if not ok:
                hints.append(err)
                continue
            a = {**a, "payload": {**pl, "_validated": upd}}
        elif atype == "set_modules":
            ok, cleaned_m, err = ai_customize.validate_modules_payload(pl)
            if not ok:
                hints.append(err)
                continue
            a = {**a, "payload": cleaned_m}
        elif atype == "run_task":
            ok, cleaned_t, err = ai_customize.validate_task_payload(pl)
            if not ok:
                hints.append(err)
                continue
            a = {**a, "payload": cleaned_t}
        good.append(a)
    if not good:
        msg = "No valid actions."
        if hints:
            msg += " " + " ".join(hints[:3])
        else:
            msg += " Allowed action_type values: " + ", ".join(sorted(ai.ACTION_SPECS))
        return _res(msg, "Proposed changes: invalid", False)
    # The engine queues these into the user's Review Queue (or auto-applies safe ones per autonomy level).
    note = f"Recorded {len(good)} proposal(s)." + (f" Ignored invalid: {', '.join(bad)}." if bad else "") + (f" Rejected: {' '.join(hints[:3])}" if hints else "")
    r = _res(note, f"Proposed {len(good)} change(s)")
    r["actions"] = good
    return r


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

_DATE_P = {"type": "string", "description": "YYYY-MM-DD"}

_TOOLS: dict[str, dict[str, Any]] = {
    "describe_data": {
        "domains": None, "fn": _t_describe_data,
        "description": "List the data areas, tables and column names the assistant can read. Call this first when unsure which table or module holds something.",
        "parameters": {"type": "object", "properties": {}},
    },
    "search": {
        "domains": None, "fn": _t_search,
        "description": "Search everything (transactions, bills, reminders, notes, classes, vehicles, workouts, courses, ...) by keyword. Best for 'find X' or when you don't know where something lives. Returns ids you can open with get_records.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "words to look for"},
            "category": {"type": "string", "description": "optional: limit to one area, e.g. transactions, bills, notes, reminders, assignments, vehicles"},
            "limit": {"type": "integer", "description": "max results (default 12)"}}, "required": ["query"]},
    },
    "query_transactions": {
        "domains": {"transactions"}, "fn": _t_query_transactions,
        "description": "Exact spending/income maths over any date range, computed with the same rules as the app's charts (transfers and investment moves are excluded from spending). Use for any 'how much did I spend/earn' question, per-category or per-merchant breakdowns, trends by month, biggest purchases.",
        "parameters": {"type": "object", "properties": {
            "period": {"type": "string", "description": "PREFERRED over start/end. " + ", ".join(PERIODS) + ", or YYYY-MM. The app works out the dates."},
            "start": _DATE_P, "end": _DATE_P,
            "kind": {"type": "string", "enum": ["spending", "income", "invested", "transfer", "all"], "description": "default spending"},
            "category": {"type": "string"}, "merchant": {"type": "string", "description": "substring of merchant/description"},
            "account_id": {"type": "integer"}, "min_amount": {"type": "number"}, "max_amount": {"type": "number"},
            "group_by": {"type": "string", "enum": ["none", "category", "merchant", "month", "week", "account"]},
            "order": {"type": "string", "enum": ["date", "amount"], "description": "how to pick the sample rows"},
            "limit": {"type": "integer", "description": "sample rows to list (default 12, 0 for none)"}}},
    },
    "compare_spending": {
        "domains": {"transactions"}, "fn": _t_compare_spending,
        "description": "Compare spending (or income) between two periods, e.g. this month vs last month, with totals, a like-for-like pace line and the biggest per-category changes already worked out and labelled UP or DOWN (read forward in time, earlier period to later). Use for any 'compare', 'versus', 'more than last time', 'am I on pace' question. Defaults: this_month vs last_month.",
        "parameters": {"type": "object", "properties": {
            "period_a": {"type": "string", "description": "default this_month. " + ", ".join(PERIODS) + ", or YYYY-MM"},
            "period_b": {"type": "string", "description": "default last_month"},
            "kind": {"type": "string", "enum": ["spending", "income", "invested", "transfer"]},
            "group_by": {"type": "string", "enum": ["category", "merchant"]},
            "limit": {"type": "integer", "description": "rows of biggest changes (default 8)"}}},
    },
    "get_accounts": {
        "domains": {"accounts"}, "fn": _t_get_accounts,
        "description": "All active accounts with balances, APR, payments, limits, plus net-worth totals.",
        "parameters": {"type": "object", "properties": {}},
    },
    "get_bills": {
        "domains": {"subscriptions"}, "fn": _t_get_bills,
        "description": "Bills and subscriptions due in the next N days (with amounts, due dates, overdue/paid-early flags).",
        "parameters": {"type": "object", "properties": {"days_ahead": {"type": "integer", "description": "default 30"}}},
    },
    "get_budget_status": {
        "domains": {"budgets_goals"}, "fn": _t_get_budget_status,
        "description": "This week's budget status per category (limit vs spent).",
        "parameters": {"type": "object", "properties": {}},
    },
    "get_module": {
        "domains": None, "fn": _t_get_module,
        "description": "Open one of the app's own analytics views (the same numbers as its screens). With only `name` you get the overview plus a list of sections; pass `section` (and limit/offset for lists) to drill in. Names: dashboard, metrics, goals, subscriptions, investments, credit, gig, paystubs, taxes, school, assignments, vehicles, wellness, running, disc_golf, diet, calendar, my_day, reminders, insights.",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string"}, "section": {"type": "string"},
            "limit": {"type": "integer"}, "offset": {"type": "integer"},
            "range": {"type": "string", "description": "dashboard/metrics only: 1M, 3M, 6M, 1Y, ALL"},
            "year": {"type": "integer"}, "month": {"type": "integer"}, "date": _DATE_P}, "required": ["name"]},
    },
    "get_records": {
        "domains": None, "fn": _t_get_records,
        "description": "Read raw rows from one readable table with filters. Use after describe_data/search when you need specific records or columns the overviews don't show.",
        "parameters": {"type": "object", "properties": {
            "table": {"type": "string"},
            "filters": {"type": "array", "items": {"type": "object", "properties": {
                "column": {"type": "string"}, "op": {"type": "string", "enum": ["=", "!=", ">", ">=", "<", "<=", "like", "is_null", "not_null"]}, "value": {}}, "required": ["column"]}},
            "contains": {"type": "string", "description": "keyword matched across the table's text columns"},
            "columns": {"type": "array", "items": {"type": "string"}},
            "order_by": {"type": "string"}, "descending": {"type": "boolean"}, "limit": {"type": "integer"}}, "required": ["table"]},
    },
    "money": {
        "domains": {"transactions", "accounts", "subscriptions", "budgets_goals"}, "fn": _t_money,
        "description": "Money router (one tool for Lite models). op='query' (transactions), 'compare' (two periods), 'accounts' (balances/net worth), 'bills' (due soon), or 'budget' (this week).",
        "parameters": {"type": "object", "properties": {
            "op": {"type": "string", "enum": ["query", "compare", "accounts", "bills", "budget"]},
            "period": {"type": "string", "description": "query: " + ", ".join(PERIODS) + ", or YYYY-MM"},
            "period_a": {"type": "string", "description": "compare: default this_month"},
            "period_b": {"type": "string", "description": "compare: default last_month"},
            "tx_kind": {"type": "string", "enum": ["spending", "income", "invested", "transfer", "all"]},
            "category": {"type": "string"},
            "merchant": {"type": "string"},
            "group_by": {"type": "string", "enum": ["none", "category", "merchant", "month", "week", "account"]},
            "days_ahead": {"type": "integer"},
            "limit": {"type": "integer"}}, "required": ["op"]},
    },
    "get_preferences": {
        "domains": None, "fn": _t_get_preferences,
        "description": "Read current non-secret app preferences (theme, layout, home screen, notifications, module prefs), available theme preset IDs, module keys (for set_modules), and runnable tasks. Call first on vague customization requests.",
        "parameters": {"type": "object", "properties": {
            "group": {"type": "string", "description": "optional: theme, layout, home, mode, notifications, modules, or all"}}},
    },
    "get_summary": {
        "domains": None, "fn": _t_get_summary,
        "description": "Cross-module summary in one call (money, wellness/health, running, disc_golf, school, vehicles, reminders, calendar, goals, investments, credit, gig, diet; email only with sensitive_mail consent). Use depth='summary' for compact overviews or 'detail' for breakdowns.",
        "parameters": {"type": "object", "properties": {
            "modules": {"type": "array", "items": {"type": "string"}, "description": "e.g. ['money','health','disc_golf','school']"},
            "period": {"type": "string", "description": "e.g. this_week, last_7d, last_30d, this_month"},
            "depth": {"type": "string", "enum": ["summary", "detail"]}}},
    },
    "suggest_automations": {
        "domains": None, "fn": _t_suggest_automations,
        "description": "Compute real automation suggestions in Python from the user's data: repeated merchants missing category rules, untracked recurring charges, modules unused for 90 days, and overdue reminders. Returns ready-to-propose actions.",
        "parameters": {"type": "object", "properties": {
            "focus": {"type": "string", "enum": ["all", "categories", "bills", "modules", "reminders"]}}},
    },
    "propose_actions": {
        "domains": None, "fn": _t_propose_actions,
        "description": "Propose changes (add/update records, reminders, notes, goals, budgets, update_settings batch, set_theme, set_modules, run_task). Safe low-risk adds auto-apply under Smart Auto with Undo; higher-risk changes wait in the Review Queue.",
        "parameters": {"type": "object", "properties": {"actions": {"type": "array", "items": {"type": "object", "properties": {
            "action_type": {"type": "string"}, "summary": {"type": "string"}, "reason": {"type": "string"},
            "target_id": {"type": "integer"}, "payload": {"type": "object"}}, "required": ["action_type", "payload"]}}}, "required": ["actions"]},
    },
}


# Tool sets per capability tier (ai_capability.py).
# Any tool in _TOOLS whose domain is enabled can still execute if called even if omitted from the tier schema.
TOOL_SETS: dict[str, tuple[str, ...]] = {
    "lite": ("search", "money", "get_module", "get_preferences", "get_summary", "propose_actions"),
    "standard_core": ("search", "query_transactions", "compare_spending", "get_module", "get_preferences", "get_summary", "propose_actions"),
    "standard_extra": ("get_accounts", "get_bills", "get_budget_status", "suggest_automations", "get_records", "describe_data"),
}

_TOOL_DOMAIN_HINTS: dict[str, tuple[str, ...]] = {
    "get_accounts": ("accounts",),
    "get_bills": ("subscriptions",),
    "get_budget_status": ("budgets_goals",),
    "get_records": (),
    "describe_data": (),
}


def tool_specs(
    enabled: set[str],
    tier: str = "max",
    prompt: str = "",
    history: list[dict[str, str]] | None = None,
) -> list[dict[str, Any]]:
    """Tool definitions to send to the model, filtered by enabled domains and capability tier."""
    allowed_names = {
        n for n, d in _TOOLS.items()
        if d["domains"] is None or (d["domains"] & enabled)
    }
    t = str(tier or "max").strip().lower()
    if t == "lite":
        chosen = [n for n in TOOL_SETS["lite"] if n in allowed_names]
    elif t == "standard":
        chosen = [n for n in TOOL_SETS["standard_core"] if n in allowed_names]
        # Score optional tools against prompt + last 2 turns so Standard stays compact (<= 10 tools).
        recent_txt = " ".join(
            [str(prompt or "")] + [str((m or {}).get("content") or "") for m in (history or [])[-2:]]
        ).lower()
        ai = _ai()
        dom_by_key = {d["key"]: d for d in ai.DATA_DOMAINS}
        def _rank(tn: str) -> tuple[int, str]:
            sc = 0
            for dk in _TOOL_DOMAIN_HINTS.get(tn, ()):
                dom = dom_by_key.get(dk)
                if dom:
                    sc += ai._score_domain_relevance(dom, recent_txt)
            if tn == "get_accounts" and any(w in recent_txt for w in ("account", "balance", "net worth", "debt", "loan", "apr", "bank", "card")):
                sc += 5
            if tn == "get_bills" and any(w in recent_txt for w in ("bill", "sub", "subscription", "due", "renew", "autopay")):
                sc += 5
            if tn == "get_budget_status" and any(w in recent_txt for w in ("budget", "weekly", "limit", "overspend")):
                sc += 5
            if tn == "get_records" and any(w in recent_txt for w in ("row", "list", "record", "table", "find", "id", "exact", "filter")):
                sc += 3
            if tn == "describe_data" and any(w in recent_txt for w in ("what data", "can you see", "tables", "columns", "schema")):
                sc += 4
            return (-sc, tn)
        extras = sorted((n for n in TOOL_SETS["standard_extra"] if n in allowed_names), key=_rank)
        for ex in extras:
            if len(chosen) >= 10:
                break
            chosen.append(ex)
    else:
        chosen = [n for n in _TOOLS if n in allowed_names and n != "money"]
    return [
        {"name": n, "description": _TOOLS[n]["description"], "parameters": _TOOLS[n]["parameters"]}
        for n in chosen
    ]


def tool_names(enabled: set[str]) -> list[str]:
    return [t["name"] for t in tool_specs(enabled)]


def validate_args(name: str, args: Any) -> tuple[dict[str, Any], str]:
    """Check a call against the tool's schema. Returns (cleaned args, "") or (args, reason).

    Small models send numbers as strings, arrays as JSON text or drop a required field; fix what is safe to fix
    and explain the rest in one short sentence the model can act on.
    """
    spec = _TOOLS.get(name)
    if not spec:
        return (args if isinstance(args, dict) else {}), ""
    sch = spec["parameters"]
    props = sch.get("properties") or {}
    out = dict(args) if isinstance(args, dict) else {}
    for k, ps in props.items():
        if k not in out or out[k] is None:
            continue
        v, t = out[k], ps.get("type")
        try:
            if t == "integer" and not isinstance(v, bool) and not isinstance(v, int):
                out[k] = int(float(str(v).strip()))
            elif t == "number" and not isinstance(v, (int, float)):
                out[k] = float(str(v).strip())
            elif t == "boolean" and not isinstance(v, bool):
                sv = str(v).strip().lower()
                if sv not in ("true", "false"):
                    raise ValueError
                out[k] = sv == "true"
            elif t == "array" and not isinstance(v, list):
                parsed = json.loads(v) if isinstance(v, str) else None
                out[k] = parsed if isinstance(parsed, list) else [v]
            elif t == "object" and not isinstance(v, dict):
                parsed = json.loads(v) if isinstance(v, str) else None
                if not isinstance(parsed, dict):
                    raise ValueError
                out[k] = parsed
            elif t == "string" and not isinstance(v, str):
                out[k] = str(v)
        except (ValueError, TypeError):
            return out, f"'{k}' must be a {t}"
        if ps.get("enum") and out[k] not in ps["enum"]:
            return out, f"'{k}' must be one of: {', '.join(map(str, ps['enum']))}"
    for k in sch.get("required") or []:
        if k not in out or out[k] in (None, ""):
            return out, f"'{k}' is required"
    return out, ""


def run_tool(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str], name: str, args: Any, max_chars: int = RESULT_CAP) -> dict[str, Any]:
    """Run one tool call. Never raises: failures come back as text the model can react to."""
    spec = _TOOLS.get(name)
    if not spec or not (spec["domains"] is None or (spec["domains"] & enabled)):
        return _res(f"Tool “{name}” isn't available. Available: {', '.join(tool_names(enabled))}.", f"{name}: not available", False)
    if not isinstance(args, dict):
        args = {}
    cap = max(600, int(max_chars))
    args, bad = validate_args(name, args)
    if bad:
        return _res(f"Bad arguments for {name}: {bad}. Call it again with corrected arguments.", f"{name}: bad arguments", False)
    try:
        return spec["fn"](conn, settings, enabled, args, cap)
    except (ValueError, TypeError) as exc:
        return _res(f"Bad arguments for {name}: {exc}", f"{name}: bad arguments", False)
    except sqlite3.Error as exc:
        return _res(f"Database error in {name}: {str(exc)[:120]}", f"{name}: database error", False)
    except Exception as exc:  # a tool bug must never kill the chat
        return _res(f"{name} failed: {str(exc)[:160]}", f"{name}: failed", False)


# ---------------------------------------------------------------------------
# Always-on briefing: one headline line per module (numbers from the app's own analytics)
# ---------------------------------------------------------------------------

# label, domain, loader(conn, settings) -> dict, key path to the dict of headline numbers, keys to show
_HEADLINES: list[tuple[str, str, Any, str | None, tuple[str, ...]]] = [
    ("Goals", "budgets_goals", lambda c, s: A.compute_goals(c), "summary", ("active_goals", "total_saved", "total_target", "overall_pct")),
    ("Bills & subscriptions", "subscriptions", lambda c, s: A.compute_subscriptions(c), "summary", ("active_count", "monthly_burn", "due_7d_count", "due_7d_total", "due_30d_total", "paused_savings_mo")),
    ("Credit", "credit", lambda c, s: A.compute_credit(c), "summary", ("avg_score", "band", "live_util_pct", "points_to_target", "total_cc_balance", "total_cc_limit", "days_since_update")),
    ("Investments", "investments", lambda c, s: A.compute_investments(c, None, s), "summary", ("total_account_balance", "invested_market_value", "unrealized_gain", "unrealized_gain_pct", "day_change")),
    ("Metrics (3M)", "transactions", lambda c, s: A.compute_metrics(c, "3M"), "kpis", ("total_income", "total_spending", "net_cash_flow", "savings_rate_pct", "avg_monthly_spend", "avg_monthly_income", "cash_runway_months", "debt_to_asset_pct")),
    ("Taxes (est.)", "jobs_income", lambda c, s: A.compute_tax_summary(c, None, s), "totals", ("total_tax_liability", "net_balance_owed", "effective_tax_rate_pct", "recommended_spark_set_aside_pct")),
    ("School", "school", lambda c, s: A.compute_school(c), "summary", ("cumulative_gpa", "total_credits", "current_loan_balance", "projected_graduation_debt", "total_remaining_gap")),
    ("Assignments", "school", lambda c, s: A.compute_assignments(c), "summary", ("open", "overdue", "due_today", "due_this_week")),
    ("Vehicles", "vehicles", lambda c, s: A.compute_vehicles(c), "summary", ("vehicle_count", "overdue_count", "due_soon_count", "total_spent")),
    ("Health", "wellness", lambda c, s: A.compute_wellness(c), "summary", ("week_workouts", "minutes_30d", "streak_days", "latest_weight", "weight_delta", "avg_sleep", "avg_water_oz", "avg_steps")),
    ("Running", "running_disc_golf", lambda c, s: A.compute_running(c), "summary", ("total_runs", "total_miles", "week_miles", "month_miles", "ytd_miles", "avg_pace_str", "weekly_streak")),
    ("Today (My Day)", "reminders_routines", lambda c, s: A.compute_my_day(c), "summary", ("items_left", "overdue_count", "today_spending", "today_income")),
    ("Reminders", "reminders_routines", lambda c, s: A.compute_reminders(c), "smart_counts", ("today", "overdue", "scheduled", "flagged")),
]


def _fmt_val(v: Any) -> str:
    if isinstance(v, float):
        return f"{v:.2f}".rstrip("0").rstrip(".")
    return str(v)


def headline_lines(conn: sqlite3.Connection, settings: dict[str, str], enabled: set[str]) -> list[str]:
    """One compact line per module the AI may see. A module that errors is skipped, never fatal."""
    out: list[str] = []
    for label, dom, loader, path, keys in _HEADLINES:
        if dom not in enabled:
            continue
        try:
            data = loader(conn, settings)
            block = data.get(path) if path else data
            if not isinstance(block, dict):
                continue
            bits = [f"{k}={_fmt_val(block[k])}" for k in keys if block.get(k) not in (None, "")]
            if bits:
                out.append(f"- {label}: " + ", ".join(bits))
        except Exception:
            continue
    return out
