"""Cash-advance detection, classification and (optional, undoable) automation for LifeLedger.

A cash advance is borrowed money: a credit-card advance (ATM, bank transfer, convenience check) or an
advance from an app (EarnIn, Dave, ...). It must not count as income when it lands, and paying it back must
not count as spending; the fee and interest it costs are real spending.

How it is marked (no schema change, category is the marker):
  * `Cash Advance` category. A paired card -> cash-account transfer keeps `is_transfer = 1` on both legs, so
    it stays out of every income/spending total. An app advance gets `is_transfer = 1` (and so does its repayment).
    A card advance taken as ATM cash is not a transfer: the cash is going to be spent, so it counts as spending.
  * `Cash Advance Fees & Interest` category for the fee / interest. These are ordinary spending.

`detect_cash_advances` is a pure function (no DB access) so it can be unit-tested and mirrored in
`static/cash_advance_rules.js` for the mobile PWA. KEEP BOTH IN STEP (tests/test_cash_advance.py runs the same
fixtures through both).

Opt-in like the rest of Smart Detectors (`exp_smart_detectors_enabled`); `exp_cash_advance_mode` is
off | review | auto (default review). Auto only applies high-confidence card findings and every run is
recorded in `detector_runs` so it can be undone. The transfer-matcher repair at the bottom of this file is NOT
gated: it only undoes a wrong "this deposit was a card payment" label.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import secrets
import sqlite3
from typing import Any, Callable, Iterable

CASH_CAT = "Cash Advance"
FEE_CAT = "Cash Advance Fees & Interest"
KIND = "cash_advance"  # detector_dismissals.kind and detector_runs.kind

LOOKBACK_DAYS = 365
AUTO_MAX_PER_RUN = 25
APP_REPAY_DAYS = 45
FEE_WINDOW_BEFORE = 1   # a fee can post a day before the advance itself
FEE_WINDOW_AFTER = 3
FEE_FLAT_CAP = 15.0     # fees up to this are always plausible (most issuers charge a $10 minimum)
FEE_PCT_CAP = 0.10
ORPHAN_MIN_AMOUNT = 20.0

CARD_TYPES = {"credit_card"}
CASH_TYPES = {"checking", "savings", "cash", "deposit"}
LIABILITY_TYPES = {"credit_card", "pay_in_4", "student_loan", "car_loan", "auto_loan", "loan", "mortgage", "debt", "personal_loan"}
INFLOW = {"income", "deposit", "refund"}
OUTFLOW = {"expense", "payment"}
GENERIC_CATS = {"", "other", "uncategorized", "none", "general", "misc", "miscellaneous", "income", "transfer",
                "credit card payment", "debt & loan payment", "bank fees & interest"}

FEE_RE = re.compile(
    r"\bcash\s*adv(?:ance)?\b[\s.\-:*]*(?:fee|fees|chg|charge|interest|int|finance)\b|\badvance\s*fee\b",
    re.IGNORECASE,
)
STRONG_RE = re.compile(r"\bcash\s*adv(?:ance)?\b|\bconvenience\s*che(?:ck|que)s?\b|\bcash\s*disbursement\b", re.IGNORECASE)
EXCL_RE = re.compile(r"\badvance\s*auto\b|\bbalance\s*transfer\b|\bcash\s*back\b|\bcashback\b", re.IGNORECASE)
ATM_WORD_RE = re.compile(r"\batm\b", re.IGNORECASE)
ATM_CTX_RE = re.compile(r"withdraw|\bw/?d\b|\bcash\b", re.IGNORECASE)
ATM_FEE_RE = re.compile(r"\bfee\b|\bsurcharge\b", re.IGNORECASE)
CASH_WITHDRAWAL_RE = re.compile(r"\bcash\s*withdrawal\b", re.IGNORECASE)
PAIR_HINT_RE = re.compile(r"transfer|xfer|advance|\bfrom\s+(?:loan|card|credit|visa|mastercard|mc|amex|discover)|loan|\bshare\b|home\s*banking", re.IGNORECASE)

# (canonical app name, pattern). Kept deliberately tight: a wrong guess here would hide real income.
APP_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("earnin", re.compile(r"\bearnin\b", re.IGNORECASE)),
    ("brigit", re.compile(r"\bbrigit\b", re.IGNORECASE)),
    ("moneylion", re.compile(r"\bmoney\s*lion\b", re.IGNORECASE)),
    ("klover", re.compile(r"\bklover\b", re.IGNORECASE)),
    ("cleo", re.compile(r"\bcleo\s*(?:ai\s*)?(?:advance|cash)\b", re.IGNORECASE)),
    ("floatme", re.compile(r"\bfloat\s*me\b", re.IGNORECASE)),
    ("dave", re.compile(r"\bdave\s*(?:inc|\.com|extra\s*cash|advance)", re.IGNORECASE)),
    ("albert", re.compile(r"\balbert\s*(?:instant|advance)", re.IGNORECASE)),
    ("empower", re.compile(r"\bempower\s*(?:advance|cash)\b", re.IGNORECASE)),
    ("varo", re.compile(r"\bvaro\s*advance\b", re.IGNORECASE)),
]


def _parse_date(raw: Any) -> dt.date | None:
    s = str(raw or "").strip()[:10]
    try:
        return dt.date.fromisoformat(s) if len(s) == 10 else None
    except ValueError:
        return None


def _app_of(text: str) -> str | None:
    for name, rx in APP_PATTERNS:
        if rx.search(text):
            return name
    return None


def _is_atm(text: str) -> bool:
    if ATM_FEE_RE.search(text):
        return False
    return bool((ATM_WORD_RE.search(text) and ATM_CTX_RE.search(text)) or CASH_WITHDRAWAL_RE.search(text))


def parse_keywords(raw: Any) -> list[str]:
    """`cash_advance_keywords` is a comma/semicolon/newline list of the user's own bank wording."""
    out: list[str] = []
    for part in re.split(r"[,;\n]", str(raw or "")):
        k = " ".join(part.strip().lower().split())
        if len(k) >= 3 and k not in out:
            out.append(k)
    return out[:30]


def _norm_row(t: dict[str, Any], acc_type: dict[int, str]) -> dict[str, Any] | None:
    try:
        tid = int(t.get("id"))
    except (TypeError, ValueError):
        return None
    d = _parse_date(t.get("date"))
    if d is None:
        return None
    try:
        amt = abs(float(t.get("amount") or 0))
    except (TypeError, ValueError):
        return None
    aid = t.get("account_id")
    aid = int(aid) if aid not in (None, "") else None
    to_acc = t.get("to_account_id")
    to_acc = int(to_acc) if to_acc not in (None, "") else None
    link = t.get("linked_transaction_id")
    link = int(link) if link not in (None, "") else None
    text = f"{t.get('description') or ''} {t.get('merchant') or ''}".lower()
    return {
        "id": tid, "date": d, "aid": aid, "to": to_acc, "atype": acc_type.get(aid, "") if aid is not None else "",
        "type": str(t.get("type") or "").strip().lower(), "amt": amt, "cat": str(t.get("category") or "").strip(),
        "text": text, "label": " ".join(str(t.get("description") or t.get("merchant") or "").split()), "tr": int(t.get("is_transfer") or 0) == 1, "link": link, "mo": int(t.get("manual_override") or 0) == 1,
    }


def detect_cash_advances(
    txns: Iterable[dict[str, Any]],
    accounts: Iterable[dict[str, Any]],
    *,
    keywords: Iterable[str] = (),
    dismissed: Iterable[str] = (),
    is_locked: Callable[[int, str], bool] | None = None,
    today: dt.date | None = None,
    lookback_days: int = LOOKBACK_DAYS,
) -> list[dict[str, Any]]:
    """Return findings (see module docstring). Nothing is changed; `changes` / `create` say what applying one would do."""
    today = today or dt.date.today()
    cutoff = today - dt.timedelta(days=lookback_days)
    kws = [k.lower() for k in keywords if k]
    dis = set(dismissed)
    acc_type: dict[int, str] = {}
    acc_name: dict[int, str] = {}
    for a in accounts:
        try:
            acc_type[int(a["id"])] = str(a.get("type") or "").strip().lower()
            acc_name[int(a["id"])] = str(a.get("name") or "")
        except (KeyError, TypeError, ValueError):
            continue

    rows: dict[int, dict[str, Any]] = {}
    for t in txns:
        r = _norm_row(t, acc_type)
        if r and r["date"] >= cutoff and r["amt"] >= 0.005:
            rows[r["id"]] = r
    ordered = [rows[k] for k in sorted(rows)]
    cash_l, fee_l = CASH_CAT.lower(), FEE_CAT.lower()

    def ok(r: dict[str, Any]) -> bool:
        if r["mo"]:
            return False
        if is_locked is not None and is_locked(r["id"], r["date"].isoformat()):
            return False
        return True

    findings: list[dict[str, Any]] = []
    claimed: set[int] = set()
    adv_pool: list[dict[str, Any]] = []   # every known advance on a card: new findings and already-classified rows

    def finding(subtype: str, conf: str, ids: list[int], r0: dict[str, Any], changes: dict[int, dict[str, Any]], reason: str,
                title: str, *, fee_ids: list[int] | None = None, repayment_id: int | None = None, create: list[dict[str, Any]] | None = None,
                auto_capable: bool = False) -> dict[str, Any]:
        f = {
            "kind": KIND, "subtype": subtype, "confidence": conf, "transaction_ids": sorted(ids), "fee_ids": sorted(fee_ids or []),
            "repayment_id": repayment_id, "date": r0["date"].isoformat(), "amount": round(r0["amt"], 2), "account_id": r0["aid"],
            "account_name": acc_name.get(r0["aid"], "") if r0["aid"] is not None else "", "title": title, "reason": reason,
            "changes": changes, "create": create or [], "_auto_capable": auto_capable,
        }
        return f

    def cat_change(r: dict[str, Any], category: str, **extra: Any) -> dict[str, Any]:
        d: dict[str, Any] = {}
        if r["cat"].lower() != category.lower():
            d["category"] = category
        d.update(extra)
        return d

    # ---- 1) structural pairs: a card CHARGE linked to an INFLOW on a cash account (works without any "advance" wording)
    for r in ordered:
        if r["atype"] not in CARD_TYPES or r["type"] != "expense" or not r["tr"] or r["link"] is None:
            continue
        p = rows.get(r["link"])
        if not p or p["atype"] not in CASH_TYPES or abs(p["amt"] - r["amt"]) > 0.005:
            continue
        if not (p["type"] in INFLOW or (p["type"] == "payment" and p["to"] == r["aid"])):
            continue
        if FEE_RE.search(r["text"]) or EXCL_RE.search(r["text"] + " " + p["text"]):
            continue
        changes: dict[int, dict[str, Any]] = {}
        if ok(r):
            ch = cat_change(r, CASH_CAT)
            if ch:
                changes[r["id"]] = ch
        if ok(p):
            extra: dict[str, Any] = {}
            if p["type"] == "payment":
                extra = {"type": "income", "to_account_id": None}
            ch = cat_change(p, CASH_CAT, **extra)
            if ch:
                changes[p["id"]] = ch
        claimed.update((r["id"], p["id"]))
        adv_pool.append({"r": r, "f": None, "ids": (r["id"], p["id"])})
        if not changes:
            continue
        hinted = bool(PAIR_HINT_RE.search(r["text"] + " " + p["text"]) or STRONG_RE.search(r["text"] + " " + p["text"]))
        f = finding("card_pair", "high" if hinted else "medium", [r["id"], p["id"]], r, changes,
                    "Money moved from your card into a cash account" if hinted else "A card charge and a deposit of the same amount were matched as a transfer",
                    f"Cash advance: card → {acc_name.get(p['aid'], 'account')}", auto_capable=hinted)
        adv_pool[-1]["f"] = f
        findings.append(f)

    # already-classified card advances (so later fees still link, and an advance is never listed twice)
    for r in ordered:
        if r["atype"] in CARD_TYPES and r["type"] == "expense" and r["cat"].lower() == cash_l and r["id"] not in claimed:
            adv_pool.append({"r": r, "f": None, "ids": (r["id"],)})
            claimed.add(r["id"])

    # ---- 2) text on a card: "CASH ADVANCE", convenience checks, the user's own words, ATM cash
    for r in ordered:
        if r["id"] in claimed or r["atype"] not in CARD_TYPES or r["type"] != "expense":
            continue
        if FEE_RE.search(r["text"]) or EXCL_RE.search(r["text"]):
            continue
        strong = bool(STRONG_RE.search(r["text"])) or any(k in r["text"] for k in kws)
        atm = (not strong) and _is_atm(r["text"])
        if not (strong or atm) or not ok(r):
            continue
        ch = cat_change(r, CASH_CAT)
        claimed.add(r["id"])
        f = finding("card_text" if strong else "card_cash", "high" if strong else "medium", [r["id"]], r,
                    {r["id"]: ch} if ch else {},
                    "Your card statement calls this a cash advance" if strong else "A cash withdrawal on a credit card is billed as a cash advance",
                    f"Cash advance: {r['label'][:48] or 'card'}", auto_capable=strong)
        adv_pool.append({"r": r, "f": f, "ids": (r["id"],)})
        if ch:
            findings.append(f)

    # ---- 3) fees / interest, linked to the nearest advance on the same card
    fee_rows = [r for r in ordered if r["atype"] in CARD_TYPES | {""} and FEE_RE.search(r["text"]) and r["cat"].lower() != fee_l]
    used_fee: set[int] = set()
    for fr in fee_rows:
        if fr["type"] != "expense":
            continue
        best = None
        for adv in adv_pool:
            ar = adv["r"]
            if fr["aid"] is None or ar["aid"] != fr["aid"]:
                continue
            gap = (fr["date"] - ar["date"]).days
            if gap < -FEE_WINDOW_BEFORE or gap > FEE_WINDOW_AFTER:
                continue
            if fr["amt"] > max(FEE_PCT_CAP * ar["amt"], FEE_FLAT_CAP) + 0.005:
                continue
            key = (abs(gap), ar["id"])
            if best is None or key < best[0]:
                best = (key, adv)
        if best is None or not ok(fr):
            continue
        adv = best[1]
        used_fee.add(fr["id"])
        if adv["f"] is not None:
            adv["f"]["fee_ids"] = sorted(adv["f"]["fee_ids"] + [fr["id"]])
            adv["f"]["transaction_ids"] = sorted(adv["f"]["transaction_ids"] + [fr["id"]])
            adv["f"]["changes"][fr["id"]] = {"category": FEE_CAT}
        else:
            findings.append(finding("fee", "high", [fr["id"]], fr, {fr["id"]: {"category": FEE_CAT}},
                                    "Fee for a cash advance you already marked", f"Cash advance fee: ${fr['amt']:.2f}", fee_ids=[fr["id"]], auto_capable=True))

    for fr in fee_rows:
        if fr["id"] in used_fee or not ok(fr):
            continue
        if fr["type"] in INFLOW | {"payment"} and fr["atype"] in CARD_TYPES:
            ch = {"category": FEE_CAT, "type": "refund"}
            findings.append(finding("fee_reversal", "high", [fr["id"]], fr, {fr["id"]: ch}, "A cash advance fee or interest was credited back",
                                    f"Cash advance fee reversed: ${fr['amt']:.2f}", fee_ids=[fr["id"]], auto_capable=True))
            continue
        if fr["type"] != "expense":
            continue
        # orphan fee: a fee with no advance nearby. The biggest charge on that card the same/previous day is probably a cash-like purchase.
        orphan = None
        if fr["aid"] is not None and fr["atype"] in CARD_TYPES:
            cands = [c for c in ordered if c["aid"] == fr["aid"] and c["type"] == "expense" and c["id"] not in claimed and c["id"] != fr["id"]
                     and c["id"] not in used_fee and not FEE_RE.search(c["text"]) and c["cat"].lower() not in (cash_l, fee_l)
                     and 0 <= (fr["date"] - c["date"]).days <= 1 and c["amt"] >= ORPHAN_MIN_AMOUNT
                     and fr["amt"] <= max(FEE_PCT_CAP * c["amt"], FEE_FLAT_CAP) + 0.005 and ok(c)]
            cands.sort(key=lambda c: (-c["amt"], c["id"]))
            if cands and (len(cands) == 1 or cands[0]["amt"] - cands[1]["amt"] > 0.005):
                orphan = cands[0]
        if orphan is not None:
            fp = f"ca:cash_like:{orphan['id']}-{fr['id']}"
            if fp not in dis:
                ch = cat_change(orphan, CASH_CAT)
                findings.append(finding("cash_like", "medium", [orphan["id"], fr["id"]], orphan,
                                        {orphan["id"]: ch, fr["id"]: {"category": FEE_CAT}} if ch else {fr["id"]: {"category": FEE_CAT}},
                                        "This card was charged a cash advance fee the same day, so this purchase was probably billed as a cash advance (money transfer, money order, casino, ...)",
                                        f"Possible cash advance: {orphan['label'][:40]}", fee_ids=[fr["id"]]))
                claimed.add(orphan["id"])
                continue
        findings.append(finding("fee", "high" if fr["atype"] in CARD_TYPES else "medium", [fr["id"]], fr, {fr["id"]: {"category": FEE_CAT}},
                                "Cash advance fee or interest", f"Cash advance fee: ${fr['amt']:.2f}", fee_ids=[fr["id"]], auto_capable=fr["atype"] in CARD_TYPES))

    # ---- 4) advance apps: a deposit from EarnIn / Dave / ... into a cash account (always review, never automatic)
    apps: list[dict[str, Any]] = []     # {"r", "app", "f", "closed"}
    for r in ordered:
        if r["atype"] not in CASH_TYPES or r["type"] not in INFLOW or r["id"] in claimed:
            continue
        app = _app_of(r["text"])
        if r["cat"].lower() == cash_l and r["tr"] and r["link"] is None:
            if app:
                apps.append({"r": r, "app": app, "f": None, "closed": False})   # already classified earlier
            continue
        if r["tr"] or EXCL_RE.search(r["text"]) or not ok(r):
            continue
        if app is None and STRONG_RE.search(r["text"]) and not FEE_RE.search(r["text"]):
            app = "unknown"
        if app is None:
            continue
        f = finding("app_advance", "medium", [r["id"]], r, {r["id"]: {"category": CASH_CAT, "is_transfer": 1}},
                    f"A deposit from {app.title() if app != 'unknown' else 'a cash-advance service'}: borrowed money, not income",
                    f"Cash advance deposit: {app.title() if app != 'unknown' else r['label'][:40]}")
        apps.append({"r": r, "app": app, "f": f, "closed": False})
        findings.append(f)
        claimed.add(r["id"])
    apps.sort(key=lambda a: (a["r"]["date"], a["r"]["id"]))
    for r in ordered:
        if r["atype"] not in CASH_TYPES or r["type"] not in OUTFLOW or r["tr"] or r["id"] in claimed:
            continue
        app = _app_of(r["text"])
        if not app or not ok(r):
            continue
        match = None
        for a in apps:
            if a["closed"] or a["app"] != app:
                continue
            gap = (r["date"] - a["r"]["date"]).days
            if 0 <= gap <= APP_REPAY_DAYS and r["amt"] >= a["r"]["amt"] - 0.005:
                match = a
                break
        if match is None:
            continue
        match["closed"] = True
        claimed.add(r["id"])
        excess = round(r["amt"] - match["r"]["amt"], 2)
        create = []
        if excess > 0.005:
            create.append({"date": r["date"].isoformat(), "description": f"Cash advance tip / fee ({app.title()})", "category": FEE_CAT,
                           "type": "expense", "amount": excess, "account_id": None, "for": r["id"]})
        rch = {"category": CASH_CAT, "is_transfer": 1}
        if match["f"] is not None:
            match["f"]["repayment_id"] = r["id"]
            match["f"]["transaction_ids"] = sorted(match["f"]["transaction_ids"] + [r["id"]])
            match["f"]["changes"][r["id"]] = rch
            match["f"]["create"] = match["f"]["create"] + create
        else:
            findings.append(finding("app_repayment", "medium", [r["id"], match["r"]["id"]], r, {r["id"]: rch},
                                    f"Paying back a {app.title()} advance: not spending (the tip or fee below is)",
                                    f"Cash advance repayment: {app.title()}", repayment_id=r["id"], create=create))

    # ---- finish: stable ids, dismissals, auto flag, order
    out: list[dict[str, Any]] = []
    for f in findings:
        if not f["changes"] and not f["create"]:
            continue
        f["fingerprint"] = f"ca:{f['subtype']}:" + "-".join(str(i) for i in f["transaction_ids"])
        if f["fingerprint"] in dis:
            continue
        cats_ok = all(rows[i]["cat"].lower() in GENERIC_CATS for i in f["changes"] if i in rows)
        f["auto_ok"] = bool(f.pop("_auto_capable") and f["confidence"] == "high" and cats_ok)
        f["changes"] = {int(k): v for k, v in sorted(f["changes"].items())}
        out.append(f)
    out.sort(key=lambda f: (f["date"], f["transaction_ids"][0]), reverse=True)
    return out


# ------------------------------------------------------------------------------------------------ database side

def _setting(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    try:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    except sqlite3.Error:
        return default
    return str(row["value"] if row and row["value"] is not None else default)


def get_mode(conn: sqlite3.Connection) -> str:
    mode = _setting(conn, "exp_cash_advance_mode", "review").strip().lower()
    return mode if mode in ("off", "review", "auto") else "review"


def _ensure_categories(conn: sqlite3.Connection) -> None:
    for name, icon, color, group, fixed in ((CASH_CAT, "💳", "#a855f7", "transfer", 0), (FEE_CAT, "🏦", "#64748b", "bills", 0)):
        conn.execute(
            "INSERT OR IGNORE INTO categories (name, icon, color_hex, cat_group, is_fixed, is_system) VALUES (?, ?, ?, ?, ?, 1)",
            (name, icon, color, group, fixed),
        )


def _lock_checker(conn: sqlite3.Connection) -> Callable[[int, str], bool]:
    from .locks import get_lock_info

    def check(tid: int, date: str) -> bool:
        try:
            return bool(get_lock_info(conn, "transactions", tid, lock_date=date))
        except Exception:
            return False
    return check


def detect_for_conn(conn: sqlite3.Connection, dismissed_fps: Iterable[str] | None = None, *, today: dt.date | None = None) -> list[dict[str, Any]]:
    today = today or dt.date.today()
    cutoff = (today - dt.timedelta(days=LOOKBACK_DAYS)).isoformat()
    txns = [dict(r) for r in conn.execute(
        """SELECT id, date, account_id, to_account_id, description, merchant, category, type, amount,
                  COALESCE(is_transfer, 0) AS is_transfer, linked_transaction_id, COALESCE(manual_override, 0) AS manual_override
           FROM transactions WHERE date >= ?""", (cutoff,)).fetchall()]
    accounts = [dict(r) for r in conn.execute("SELECT id, name, type FROM accounts").fetchall()]
    if dismissed_fps is None:
        try:
            dismissed_fps = [str(r["fingerprint"]) for r in conn.execute("SELECT fingerprint FROM detector_dismissals WHERE kind = ?", (KIND,)).fetchall()]
        except sqlite3.OperationalError:
            dismissed_fps = []
    return detect_cash_advances(txns, accounts, keywords=parse_keywords(_setting(conn, "cash_advance_keywords", "")),
                                dismissed=dismissed_fps, is_locked=_lock_checker(conn), today=today)


_COLS = ("category", "type", "is_transfer", "to_account_id")


def _new_run_id() -> str:
    return f"cr_{dt.datetime.now().strftime('%Y%m%d%H%M%S')}_{secrets.token_hex(3)}"


def apply_findings(conn: sqlite3.Connection, findings: list[dict[str, Any]], *, trigger: str = "manual") -> dict[str, Any]:
    """Apply findings' `changes` / `create`. Rows the user protected, locked, or edited by hand are skipped.
    Everything touched is recorded in `detector_runs` (before and after values) so the whole run can be undone."""
    from .locks import get_lock_info

    _ensure_categories(conn)
    before: list[dict[str, Any]] = []
    created: list[int] = []
    items: list[dict[str, Any]] = []
    skipped = 0
    for f in findings:
        touched = 0
        for tid, ch in f["changes"].items():
            row = conn.execute("SELECT id, date, category, type, is_transfer, to_account_id, manual_override FROM transactions WHERE id = ?", (int(tid),)).fetchone()
            if not row or int(row["manual_override"] or 0) == 1 or get_lock_info(conn, "transactions", int(tid), lock_date=str(row["date"] or "")):
                skipped += 1
                continue
            cols = [c for c in _COLS if c in ch]
            if not cols:
                continue
            before.append({"id": int(tid), "before": {c: row[c] for c in cols}, "after": {c: ch[c] for c in cols}})
            conn.execute(f"UPDATE transactions SET {', '.join(c + ' = ?' for c in cols)} WHERE id = ?", (*[ch[c] for c in cols], int(tid)))
            touched += 1
        for c in f.get("create") or []:
            cur = conn.execute(
                """INSERT INTO transactions (date, account_id, description, merchant, category, type, amount, source, status, notes, is_demo)
                   VALUES (?, NULL, ?, ?, ?, 'expense', ?, 'cash_advance', 'cleared', 'Added by cash advance detector', 0)""",
                (c["date"], c["description"], c["description"], c["category"], float(c["amount"])),
            )
            created.append(int(cur.lastrowid))
            touched += 1
        if touched:
            items.append({"fingerprint": f["fingerprint"], "subtype": f["subtype"], "ids": f["transaction_ids"], "date": f["date"], "amount": f["amount"]})
    if not before and not created:
        conn.commit()
        return {"ok": True, "count": 0, "run_id": "", "skipped": skipped}
    run_id = _new_run_id()
    summary = {"count": len(items), "items": items[:50], "before": before, "created": created, "skipped": skipped}
    conn.execute("INSERT INTO detector_runs (run_id, kind, trigger, summary_json) VALUES (?, ?, ?, ?)", (run_id, KIND, str(trigger)[:40], json.dumps(summary)))
    conn.commit()
    return {"ok": True, "count": len(items), "run_id": run_id, "skipped": skipped}


def undo_run(conn: sqlite3.Connection, run_id: str, summary: dict[str, Any]) -> dict[str, Any]:
    """Put back what a run changed. A row you edited since (its category is no longer what we set) is left alone."""
    restored = kept = 0
    for b in summary.get("before") or []:
        row = conn.execute("SELECT id, category, type, is_transfer, to_account_id FROM transactions WHERE id = ?", (int(b["id"]),)).fetchone()
        if not row:
            kept += 1
            continue
        after = b.get("after") or {}
        if "category" in after and str(row["category"] or "") != str(after["category"]):
            kept += 1
            continue
        cols = [c for c in _COLS if c in (b.get("before") or {})]
        if cols:
            conn.execute(f"UPDATE transactions SET {', '.join(c + ' = ?' for c in cols)} WHERE id = ?", (*[b["before"][c] for c in cols], int(b["id"])))
        restored += 1
        if summary.get("trigger_repair"):
            conn.execute("INSERT OR IGNORE INTO detector_dismissals (kind, fingerprint, note) VALUES ('cash_advance_repair', ?, ?)", (str(b["id"]), f"undone:{run_id}"))
    for cid in summary.get("created") or []:
        cur = conn.execute("DELETE FROM transactions WHERE id = ? AND source = 'cash_advance'", (int(cid),))
        restored += int(cur.rowcount or 0)
    return {"restored": restored, "kept": kept}


def auto_classify_cash_advances(conn: sqlite3.Connection, trigger: str = "sync") -> dict[str, Any]:
    """Post-sync automation. A no-op unless Smart Detectors are on and the mode is `auto`; applies high-confidence card findings only."""
    try:
        if _setting(conn, "exp_smart_detectors_enabled", "false").lower() != "true":
            return {"ok": True, "skipped": True, "reason": "detectors_off", "count": 0}
        if get_mode(conn) != "auto":
            return {"ok": True, "skipped": True, "reason": "mode_not_auto", "count": 0}
        todo = [f for f in detect_for_conn(conn) if f["auto_ok"]][:AUTO_MAX_PER_RUN]
        if not todo:
            return {"ok": True, "count": 0}
        return apply_findings(conn, todo, trigger=trigger)
    except Exception as exc:  # an automation must never break a bank sync
        return {"ok": False, "error": str(exc)[:160], "count": 0}


def mark_transaction(conn: sqlite3.Connection, tx_id: int, on: bool) -> dict[str, Any]:
    """The transaction editor's "Cash advance" checkbox. Marks (or unmarks) the row and, for a matched transfer, its other leg."""
    from .locks import get_lock_info

    row = conn.execute(
        "SELECT t.id, t.date, t.category, t.type, t.is_transfer, t.to_account_id, t.linked_transaction_id, a.type AS atype "
        "FROM transactions t LEFT JOIN accounts a ON a.id = t.account_id WHERE t.id = ?", (int(tx_id),)).fetchone()
    if not row:
        raise ValueError("Transaction not found.")
    ids = [int(row["id"])]
    partner = None
    if row["linked_transaction_id"] is not None:
        partner = conn.execute(
            "SELECT t.id, t.date, t.category, t.type, t.is_transfer, t.to_account_id, t.linked_transaction_id, a.type AS atype "
            "FROM transactions t LEFT JOIN accounts a ON a.id = t.account_id WHERE t.id = ?", (int(row["linked_transaction_id"]),)).fetchone()
        if partner:
            ids.append(int(partner["id"]))
    findings_changes: dict[int, dict[str, Any]] = {}
    for r, other in [(row, partner)] + ([(partner, row)] if partner else []):
        if get_lock_info(conn, "transactions", int(r["id"]), lock_date=str(r["date"] or "")):
            raise ValueError("That transaction is Protected (Locked). Unlock it first.")
        atype = str(r["atype"] or "").lower()
        ch: dict[str, Any] = {}
        if on:
            ch["category"] = CASH_CAT
            if atype not in CARD_TYPES and r["linked_transaction_id"] is None and atype in CASH_TYPES:
                ch["is_transfer"] = 1   # an unmatched deposit / repayment: borrowed money, keep it out of income and spending
            if r["type"] == "payment" and r["to_account_id"] is not None and other and str(other["type"] or "").lower() == "expense":
                ch.update({"type": "income", "to_account_id": None})
        else:
            if str(r["category"] or "").lower() in (CASH_CAT.lower(), FEE_CAT.lower()):
                ch["category"] = "Other"
            if r["linked_transaction_id"] is None and int(r["is_transfer"] or 0) == 1 and atype in CASH_TYPES:
                ch["is_transfer"] = 0
        if ch:
            findings_changes[int(r["id"])] = ch
    if on:
        _ensure_categories(conn)
    fake = {"fingerprint": f"ca:manual:{tx_id}", "subtype": "manual", "transaction_ids": ids, "date": str(row["date"] or "")[:10], "amount": 0,
            "changes": findings_changes, "create": []}
    res = apply_findings(conn, [fake], trigger="editor")
    return {"ok": True, "marked": bool(on), "ids": ids, "run_id": res.get("run_id", "")}


# ------------------------------------------------------------------------------------------ matcher repair

def repair_misclassified_advances(conn: sqlite3.Connection) -> int:
    """Old versions treated a deposit that came from a card/loan charge as a payment to that card. Put those deposits back.

    A real payment never has a CHARGE (`expense`) on the liability leg, so only advance-shaped pairs are touched."""
    try:
        cand = conn.execute(
            """SELECT t.id, t.account_id, t.to_account_id, t.category, t.linked_transaction_id
               FROM transactions t WHERE t.type = 'payment' AND COALESCE(t.is_transfer, 0) = 1
                 AND t.linked_transaction_id IS NOT NULL AND t.to_account_id IS NOT NULL AND COALESCE(t.manual_override, 0) = 0"""
        ).fetchall()
    except sqlite3.OperationalError:
        return 0
    if not cand:
        return 0
    acc_type = {int(r["id"]): str(r["type"] or "").lower() for r in conn.execute("SELECT id, type FROM accounts").fetchall()}
    try:
        skip = {str(r["fingerprint"]) for r in conn.execute("SELECT fingerprint FROM detector_dismissals WHERE kind = 'cash_advance_repair'").fetchall()}
    except sqlite3.OperationalError:
        skip = set()
    before: list[dict[str, Any]] = []
    for c in cand:
        if str(c["id"]) in skip or c["account_id"] is None:
            continue
        if acc_type.get(int(c["account_id"]), "") in LIABILITY_TYPES:
            continue
        p = conn.execute("SELECT id, account_id, type FROM transactions WHERE id = ?", (int(c["linked_transaction_id"]),)).fetchone()
        if not p or p["account_id"] is None or int(p["account_id"]) != int(c["to_account_id"]):
            continue
        if acc_type.get(int(p["account_id"]), "") not in LIABILITY_TYPES or str(p["type"] or "").lower() != "expense":
            continue
        new_cat = "Other" if str(c["category"] or "") in ("Credit Card Payment", "Debt & Loan Payment") else str(c["category"] or "Other")
        before.append({"id": int(c["id"]), "before": {"type": "payment", "to_account_id": int(c["to_account_id"]), "category": str(c["category"] or "")},
                       "after": {"type": "income", "to_account_id": None, "category": new_cat}})
    for b in before:
        a = b["after"]
        conn.execute("UPDATE transactions SET type = ?, to_account_id = ?, category = ? WHERE id = ?", (a["type"], a["to_account_id"], a["category"], b["id"]))
    if before:
        conn.execute("INSERT INTO detector_runs (run_id, kind, trigger, summary_json) VALUES (?, ?, 'repair', ?)",
                     (_new_run_id(), KIND, json.dumps({"count": len(before), "items": [{"ids": [b["id"]], "subtype": "repair"} for b in before[:50]],
                                                         "before": before, "created": [], "trigger_repair": True})))
        conn.commit()
    return len(before)
