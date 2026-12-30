"""Statement reconciliation: a card statement CONFIRMS purchases an iPhone Shortcut already logged, instead of copying them.

Why: a Wallet tap-to-pay automation logs "Starbucks $12.50" the moment you pay. The monthly statement later lists the same
purchase as "STARBUCKS STORE 1234 ...". The importer's hash (date|amount|description|account) can never match those two, so
every tapped purchase used to appear twice.

Everything here is a pure function (no database, no network) so it can be unit-tested and mirrored in
`static/statement_reconcile.js` for the Mobile PWA. KEEP BOTH IN STEP: `tests/test_statement_reconcile.py` runs the same
fixtures through both. The database side (merging, balances, undo) lives in `importer.py`.

Rules, in plain words:
  * exact  = same account, same direction, same cents, same shop, 0-3 days apart. Confirmed automatically.
  * likely = same account, direction and shop, at most 1 day apart, and the statement is higher by up to 30% (a tip) or the
             tap logged a $1.00 gas-pump hold. Shown ticked in the import preview so the user can untick it.
  * One-to-one: a tapped purchase confirms at most one statement line, so two real coffees stay two.
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Any

SHORTCUT_SOURCE = "ios_shortcut"
EXACT_DAYS = 3
LIKELY_DAYS = 1
TIP_MAX_RATIO = 0.30
GAS_HOLD = 1.00
GAS_HOLD_MAX = 150.00
MIN_KEY_LEN = 3
# Rows from these sources are complete records of a card (a statement file or a bank feed), so a tap that matches one of
# them exactly is redundant. Typed-in rows are not complete, so they never swallow a tap.
COMPLETE_SOURCES = {"csv_import", "mobile_csv", "ofx_import", "json_import", "tsv_import", "plaid", "teller"}

REASON_CONFIRMS = "statement_confirms_shortcut"

_IN_TYPES = {"income", "deposit", "refund"}
_OUT_TYPES = {"expense", "payment"}
_NOISE_RE = re.compile(r"(#\d+|\*+[a-z0-9]+|\b\d{4,}\b|\s+x{2,}\d*|\s+inc\.?|\s+llc\.?|\s+corp\.?|\s+pos\b|\s+debit\b|\s+ach\b)", re.IGNORECASE)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9 ]+")
_STOP = {"the", "and", "store", "shop", "pay", "payment", "purchase", "card"}


# ── Apple Card statement profile ──────────────────────────────────────────────────────────────────────────────

def _norm_header(h: str) -> str:
    return re.sub(r"\s+", " ", str(h or "").strip().lower())


def detect_profile(headers: list[str]) -> str:
    """"apple_card" when the CSV header row is Apple Card's export, else "". Needs Clearing Date + Merchant + Amount (USD)."""
    hs = {_norm_header(h) for h in headers or []}
    if "clearing date" in hs and "merchant" in hs and "amount (usd)" in hs:
        return "apple_card"
    return ""


def detect_profile_text(content: str) -> str:
    """Same check on raw file text (account suggestion runs before the CSV is parsed)."""
    low = (content or "")[:2500].lower()
    if "clearing date" in low and "amount (usd)" in low and "merchant" in low:
        return "apple_card"
    m = re.search(r"<org>([^<\r\n]+)", low)
    if m and "apple" in m.group(1):
        return "apple_card"
    return ""


def apple_card_type_hint(type_value: str, signed_file_amount: float) -> str:
    """Our transaction type for one Apple Card line, or "" to keep the importer's default.

    Apple's file is positive for charges and negative for money back to the card. Only a merchant credit is hinted as a
    refund; a card payment keeps the default (income on the card side) so the transfer matcher can pair it with checking."""
    t = str(type_value or "").strip().lower()
    if t == "credit" or (signed_file_amount < 0 and t not in ("purchase", "installment", "interest", "debit", "payment")):
        return "refund"
    return ""


# ── matching ───────────────────────────────────────────────────────────────────────────────────────────────────

def merchant_key(*texts: Any) -> str:
    """A loose shop key: lower-case, store numbers and legal noise removed."""
    base = ""
    for t in texts:
        s = str(t or "").strip()
        if s:
            base = s
            break
    key = _NOISE_RE.sub(" ", base.lower())
    key = _NON_ALNUM_RE.sub(" ", key)
    key = re.sub(r"\s+", " ", key).strip()
    return key[:64]


def _first_word(key: str) -> str:
    for w in key.split():
        if w not in _STOP and len(w) >= 4:
            return w
    return ""


def keys_match(a: str, b: str) -> bool:
    if not a or not b:
        return False
    if a == b:
        return True
    if len(a) >= MIN_KEY_LEN and len(b) >= MIN_KEY_LEN and (a in b or b in a):
        return True
    fa, fb = _first_word(a), _first_word(b)
    return bool(fa) and fa == fb


def shop_keys(tx: dict[str, Any]) -> list[str]:
    """Both the merchant and the description can carry the shop name, so match on either."""
    out: list[str] = []
    for src in (tx.get("merchant"), tx.get("description")):
        k = merchant_key(src)
        if k and k not in out:
            out.append(k)
    return out


def same_shop(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return any(keys_match(x, y) for x in shop_keys(a) for y in shop_keys(b))


def direction(tx_type: Any) -> int:
    t = str(tx_type or "expense").strip().lower()
    return 1 if t in _IN_TYPES else (-1 if t in _OUT_TYPES else 0)


def cents(amount: Any) -> int:
    try:
        return int(round(abs(float(amount or 0)) * 100))
    except (TypeError, ValueError):
        return 0


def day_number(raw: Any) -> int | None:
    s = str(raw or "").strip()[:10]
    if len(s) != 10:
        return None
    try:
        return dt.date.fromisoformat(s).toordinal()
    except ValueError:
        return None


def _tier(stmt: dict[str, Any], cand: dict[str, Any]) -> tuple[int, int, str] | None:
    """(tier, gap_days, note) for a statement line vs. a candidate row, or None. tier 0 = exact, 1 = likely."""
    sd, cd = day_number(stmt.get("date")), day_number(cand.get("date"))
    if sd is None or cd is None:
        return None
    gap = abs(sd - cd)
    if gap > EXACT_DAYS:
        return None
    ds, dc = direction(stmt.get("type")), direction(cand.get("type"))
    if ds == 0 or ds != dc:
        return None
    if not same_shop(stmt, cand):
        return None
    sc, cc = cents(stmt.get("amount")), cents(cand.get("amount"))
    if sc <= 0 or cc <= 0:
        return None
    if sc == cc:
        return 0, gap, ""
    if gap > LIKELY_DAYS:
        return None
    if cc == int(round(GAS_HOLD * 100)) and sc > cc and sc <= int(round(GAS_HOLD_MAX * 100)):
        return 1, gap, "gas hold"
    if sc > cc and (sc - cc) <= cc * TIP_MAX_RATIO:
        return 1, gap, "tip"
    return None


def reconcile(statement_rows: list[dict[str, Any]], candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pair statement lines with tapped purchases already in the ledger, one to one.

    statement_rows: dicts with date, merchant, description, amount, type, and optionally is_duplicate / include=False
                    (those are never matched). candidates: tapped rows (id, date, merchant, description, amount, type).
    Returns [{row_index, tx_id, tier: "exact"|"likely", days, stmt_amount, tx_amount, note}], best pairs first assigned."""
    edges: list[tuple[int, int, int, int, str]] = []
    for i, s in enumerate(statement_rows):
        if s.get("is_duplicate") or s.get("include") is False:
            continue
        for c in candidates:
            t = _tier(s, c)
            if t:
                edges.append((t[0], t[1], i, int(c.get("id") or 0), t[2]))
    edges.sort(key=lambda e: (e[0], e[1], e[2], e[3]))
    used_rows: set[int] = set()
    used_tx: set[int] = set()
    out: list[dict[str, Any]] = []
    by_id = {int(c.get("id") or 0): c for c in candidates}
    for tier, gap, i, tid, note in edges:
        if i in used_rows or tid in used_tx:
            continue
        used_rows.add(i)
        used_tx.add(tid)
        out.append({
            "row_index": i, "tx_id": tid, "tier": "exact" if tier == 0 else "likely", "days": gap,
            "stmt_amount": round(abs(float(statement_rows[i].get("amount") or 0)), 2),
            "tx_amount": round(abs(float(by_id[tid].get("amount") or 0)), 2),
            "note": note,
        })
    out.sort(key=lambda p: p["row_index"])
    return out


def already_recorded(items: list[dict[str, Any]], existing: list[dict[str, Any]], claimed_ids: set[int] | None = None) -> list[int]:
    """Indexes of tapped purchases (`items`) that an existing complete row (statement import or bank feed) already records.

    Used when a tap is pulled AFTER the statement. Exact matches only, one to one (two taps need two rows), and rows that
    already confirmed an earlier tap (`claimed_ids`) cannot absorb another."""
    claimed = set(claimed_ids or ())
    pool = [e for e in existing if str(e.get("source") or "").lower() in COMPLETE_SOURCES and int(e.get("id") or 0) not in claimed]
    edges: list[tuple[int, int, int]] = []
    for i, it in enumerate(items):
        for e in pool:
            t = _tier(it, e)
            if t and t[0] == 0:
                edges.append((t[1], i, int(e.get("id") or 0)))
    edges.sort()
    used_items: set[int] = set()
    used_rows: set[int] = set()
    for _gap, i, eid in edges:
        if i in used_items or eid in used_rows:
            continue
        used_items.add(i)
        used_rows.add(eid)
    return sorted(used_items)


def tap_hash(account_id: Any, when: Any, amount: Any, merchant: Any) -> str:
    """Stable id for one Wallet firing, so the same tap logged twice (Wallet sometimes fires twice) is stored once.
    `when` is the optional ISO time the Shortcut sends; without it there is no hash and nothing changes."""
    w = str(when or "").strip()
    if not w:
        return ""
    minute = re.sub(r"[^0-9T]", "", w.replace(" ", "T"))[:13]  # YYYYMMDDTHHMM
    if not re.fullmatch(r"\d{8}T\d{4}", minute):
        return ""  # a bare date can't tell two real purchases from one tap logged twice
    return f"ios_tap:{int(account_id or 0)}|{minute}|{cents(amount)}|{merchant_key(merchant)}"
