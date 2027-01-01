"""CSV, TSV, JSON, and OFX/QFX transaction importer with:
- Auto-detected header row (handles BHFCU & credit-union metadata preamble rows)
- Smart merchant name cleaner (keeps raw description intact in DB)
- Live duplicate preview, date filtering, custom regex strip, delimiter & column mapping
- Auto-account matching and rule-based categorization
"""

from __future__ import annotations

import csv
import datetime as dt
import html
import io
import json
import re
import sqlite3
from typing import Any

from .db import compute_import_hash
from . import statement_reconcile as _sr

DATE_HEADERS = {
    "date", "transaction date", "trans date", "trans. date", "posting date",
    "post date", "effective date", "posted", "posted date", "time", "timestamp",
    "settlement date", "activity date",
}
DESC_HEADERS = {
    "description", "extended description", "merchant", "name", "payee",
    "memo", "details", "narrative", "title", "transaction description",
    "merchant name", "counterparty", "orig description",
}
MEMO_HEADERS = {"memo", "notes", "note", "comments", "comment", "addenda", "extended description", "reference"}
AMOUNT_HEADERS = {"amount", "amt", "value", "total", "transaction amount", "net amount", "usd"}
DEBIT_HEADERS = {"debit", "withdrawal", "withdrawals", "outflow", "charge", "spent", "amount debit", "dr"}
CREDIT_HEADERS = {"credit", "deposit", "deposits", "inflow", "payment received", "amount credit", "cr"}
CAT_HEADERS = {"category", "type", "group", "tag", "transaction type", "tran type"}
STATUS_HEADERS = {"status", "state", "cleared", "posting status"}
# Some exports (e.g. neobank / OnePay-style) list EVERY amount as a positive number and say the direction in a Type column.
DIRECTION_HEADERS = {"type", "transaction type", "tran type", "direction", "transaction direction", "debit/credit", "credit/debit", "dr/cr", "cr/dr"}
_DIRECTION_DEBIT_WORDS = ("withdraw", "debit", "purchase", "sent", "outgoing", "spent", "atm", "fee", "cash out", "payment out", "transfer out")
_DIRECTION_CREDIT_WORDS = ("deposit", "credit", "received", "incoming", "refund", "cash in", "payout", "transfer in")


def _direction_of(value: str) -> int:
    """-1 = money out (debit-like), +1 = money in, 0 = unknown / ambiguous."""
    v = (value or "").strip().lower()
    if not v:
        return 0
    out = any(w in v for w in _DIRECTION_DEBIT_WORDS)
    inn = any(w in v for w in _DIRECTION_CREDIT_WORDS)
    if out and not inn:
        return -1
    if inn and not out:
        return 1
    return 0
BALANCE_HEADERS = {"balance", "running balance", "available balance"}

_KNOWN_HEADER_SETS = (
    DATE_HEADERS, DESC_HEADERS, AMOUNT_HEADERS, DEBIT_HEADERS,
    CREDIT_HEADERS, CAT_HEADERS, STATUS_HEADERS, BALANCE_HEADERS,
)

# OFX/QFX FITID + timestamp + timezone + amount + sequence prefix embedded by credit unions (e.g. BHFCU):
# "20261215000000[-7:MST]*-71.41*42**Withdrawal Consumer Debit"
_OFX_PREFIX_RE = re.compile(
    r"^\s*\d{8,18}(?:\.\d+)?(?:\[[^\]]*\])?\*[+-]?\d+(?:\.\d+)?\*\d*\*+\s*",
    re.I,
)
_OFX_ALT_PREFIX_RE = re.compile(
    r"^\s*\d{8,14}(?:\.\d+)?\[[^\]]+\]\s*\*+\s*",
    re.I,
)
_GENERIC_ACTION_LABELS = {
    "withdrawal", "deposit", "consumer debit", "bill payment", "debit", "credit",
    "payment", "ach debit", "ach credit", "pos debit", "pos purchase", "pos",
    "electronic withdrawal", "electronic deposit", "check card", "debit card",
    "debit card purchase", "card purchase", "recurring debit", "recurring payment",
    "transfer", "external withdrawal", "ext withdrawal", "ext deposit", "ach",
    "withdrawal consumer debit", "withdrawal bill payment", "withdrawal debit",
    "deposit credit", "deposit ach", "atm withdrawal", "atm deposit",
}
_GENERIC_CAT_NOISE_RE = re.compile(
    r"^\s*(?:withdrawal|deposit|ext\.?\s*withdrawal|electronic\s+(?:withdrawal|deposit)|"
    r"ach\s+(?:debit|credit|withdrawal|deposit)|pos\s*(?:debit|purchase)?|"
    r"debit\s+card(?:\s+purchase)?|consumer\s+debit|bill\s+payment|debit|credit)\b",
    re.I,
)

# Common banking noise prefixes/suffixes stripped during merchant cleaning
_PREFIX_PATTERNS = [
    _OFX_PREFIX_RE,
    _OFX_ALT_PREFIX_RE,
    re.compile(r"^\s*\[\s*\d+\s*\]\s*[-–—:/|*\s]*", re.I),
    re.compile(r"^\s*(?:debit\s+card|credit\s+card|pos|dbt\s+crd|signature|recurring|ach)\s+(?:purchase|debit|credit|withdrawal|deposit|payment|pmt|tran|txn)?\s*[-–—:/|*\s]*", re.I),
    re.compile(r"^\s*purchase\s+authorized\s+on\s+\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\s*", re.I),
    re.compile(r"^\s*(?:checkcard|visa\s+checkcard|ext\.?\s*withdrawal|withdrawal|deposit|electronic\s+(?:withdrawal|deposit))\s*[-–—:/|*\s]*", re.I),
    re.compile(r"^\s*(?:sq|tst|sp|pp|paypal|venmo|amzn\s+mktp\s+us|amzn|toast|clover|intuit|uber\s*\*|lyft\s*\*|google\s*\*)\s*\*\s*", re.I),
    re.compile(r"^\s*(?:ext\.?\s*)?(?:ach|eft|wire|pos|dbt|crd)\s*[-–—:/|*\s]+", re.I),
    re.compile(r"^\s*#?\d{2,12}\s*[-–—:/|]\s*", re.I),
    re.compile(r"^\s*\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\s+", re.I),
]

_SUFFIX_PATTERNS = [
    re.compile(r"\s+(?:card|acct|account)\s*#?\s*(?:x{2,}|\*{2,})?\d{3,6}\b.*$", re.I),
    re.compile(r"\s+[x*]{3,}\d{3,6}\b.*$", re.I),
    re.compile(r"\s+\d{3}[-.\s]\d{3}[-.\s]\d{4}\b.*$"),
    re.compile(r"\s+\d{7,12}\b\s*$"),
    re.compile(r"\s+(?:[a-z]{2}\s+usa|[a-z]{2}\s+us|usa)\s*$", re.I),
    re.compile(r"\s+#\s*\d{2,8}\b.*$"),
    re.compile(r"\s+store\s*#?\s*\d{1,6}\b.*$", re.I),
    re.compile(r"\s*[-–—]\s*(?:\d{4,}|[a-z0-9]{8,})\s*$", re.I),
    re.compile(r"\s+\b(?:conf|ref|auth|trace|id)\s*[:#]?\s*[a-z0-9-]{4,}\b.*$", re.I),
    re.compile(r"\s+\d{1,2}:\d{2}(?::\d{2})?(?:\s*[ap]m)?\s*$", re.I),
    re.compile(r"\s+\d{2}/\d{2}(?:/\d{2,4})?\s*$"),
]

_ACRONYMS = {"ATM", "ACH", "IRS", "LLC", "INC", "CVS", "HEB", "KFC", "USA", "US", "UPS", "USPS", "DHL", "BP", "SHELL", "YMCA", "DMV", "EV", "TV", "HR", "POS", "BHFCU", "WIC"}
_BRAND_FIXES = {
    "mcdonalds": "McDonald's",
    "mcdonald s": "McDonald's",
    "walmart": "Walmart",
    "wal mart": "Walmart",
    "wm supercenter": "Walmart Supercenter",
    "target": "Target",
    "costco": "Costco",
    "starbucks": "Starbucks",
    "amazon": "Amazon",
    "amzn": "Amazon",
    "maverik": "Maverik",
    "chipotle": "Chipotle",
    "doordash": "DoorDash",
    "paypal": "PayPal",
    "rocket money": "Rocket Money",
    "siriusxm": "SiriusXM",
    "sirius xm": "SiriusXM",
    "klarna": "Klarna",
    "afterpay": "Afterpay",
    "affirm": "Affirm",
    "sezzle": "Sezzle",
    "venmo": "Venmo",
    "cash app": "Cash App",
    "zelle": "Zelle",
    "hulu": "Hulu",
    "disney plus": "Disney+",
    "paramount": "Paramount+",
    "peacock": "Peacock",
    "audible": "Audible",
    "kindle": "Kindle",
    "icloud": "iCloud",
    "google one": "Google One",
    "openai": "OpenAI",
    "chatgpt": "ChatGPT",
    "github": "GitHub",
    "dropbox": "Dropbox",
    "patreon": "Patreon",
    "planet fitness": "Planet Fitness",
    "verizon": "Verizon",
    "at t": "AT&T",
    "t mobile": "T-Mobile",
    "xfinity": "Xfinity",
    "comcast": "Comcast",
    "spectrum": "Spectrum",
    "geico": "GEICO",
    "progressive": "Progressive",
    "state farm": "State Farm",
    "allstate": "Allstate",
    "youtube": "YouTube",
    "spotify": "Spotify",
    "netflix": "Netflix",
    "apple com": "Apple",
    "apple": "Apple",
    "dunkin": "Dunkin'",
    "chick fil a": "Chick-fil-A",
    "taco bell": "Taco Bell",
    "panera": "Panera Bread",
    "safeway": "Safeway",
    "kroger": "Kroger",
    "albertsons": "Albertsons",
    "best buy": "Best Buy",
    "home depot": "Home Depot",
    "lowes": "Lowe's",
    "autozone": "AutoZone",
    "oreilly": "O'Reilly Auto",
}


def _norm_header(h: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", " ", (h or "").lower()).strip()


def strip_ofx_prefix(raw_text: str) -> str:
    """Remove embedded OFX/QFX FITID/timestamp/TZ/amount/stars prefix if present."""
    s = html.unescape(str(raw_text or "")).strip()
    s = _OFX_PREFIX_RE.sub("", s)
    s = _OFX_ALT_PREFIX_RE.sub("", s)
    return s.strip()


def has_ofx_prefix(raw_text: str) -> bool:
    s = str(raw_text or "")
    return bool(_OFX_PREFIX_RE.match(s) or _OFX_ALT_PREFIX_RE.match(s))


def is_generic_merchant(name: str) -> bool:
    low = re.sub(r"[^a-z0-9 ]+", " ", strip_ofx_prefix(name).lower()).strip()
    low = re.sub(r"\s{2,}", " ", low)
    if not low or len(low) < 2:
        return True
    return low in _GENERIC_ACTION_LABELS


def is_generic_category_noise(cat: str) -> bool:
    s = strip_ofx_prefix(cat).strip()
    if not s:
        return True
    low = re.sub(r"\s{2,}", " ", s.lower()).strip()
    if low in _GENERIC_ACTION_LABELS:
        return True
    return bool(_GENERIC_CAT_NOISE_RE.match(s))


def clean_merchant_name(
    raw_desc: str,
    enabled: bool = True,
    custom_strip_regex: str = "",
    title_case: bool = True,
) -> str:
    """Turn noisy bank strings like '[4821]-WALMART SUPERCENTER #1234-SD US' or
    '20261130000000[-7:MST]*-16.98*15**Withdrawal PAYPAL' into clean merchant names."""
    raw = html.unescape(str(raw_desc or "")).strip()
    if not raw or not enabled:
        return raw

    # Strip OFX/BHFCU FITID/timestamp/amount/stars prefix first and keep that as fallback
    # so we never revert to the giant raw timestamp string when only "Withdrawal" remains.
    after_ofx = strip_ofx_prefix(raw)
    fallback_raw = after_ofx if after_ofx and len(after_ofx) >= 2 else raw
    s = after_ofx if after_ofx else raw
    # If custom strip regex provided, apply safely first
    if custom_strip_regex and custom_strip_regex.strip():
        try:
            s = re.sub(custom_strip_regex.strip(), " ", s, flags=re.I)
        except re.error:
            pass

    # Strip bracketed/leading patterns repeatedly (e.g. "[042]-POS PURCHASE-...", "Withdrawal PAYPAL")
    for _ in range(4):
        prev = s
        for pat in _PREFIX_PATTERNS:
            nxt = pat.sub("", s).strip()
            # Keep action label if stripping it leaves nothing meaningful
            if nxt and len(nxt) >= 2:
                s = nxt
        if s == prev:
            break

    # Handle "[num]-name-extra-stuff" or "NUM-NAME-LOCATION-ID" hyphen-delimited forms
    if "-" in s and s.count("-") >= 2:
        parts = [p.strip() for p in re.split(r"\s*[-–—]+\s*", s) if p.strip()]
        # Drop leading purely numeric or short code tokens
        while len(parts) > 1 and re.fullmatch(r"[\[#]*\d+[\]]*|[A-Z]{1,3}\d{2,}", parts[0], re.I):
            parts.pop(0)
        # Drop trailing ref/code/state/date tokens
        while len(parts) > 1 and (
            re.fullmatch(r"[\d#xX* /:-]+", parts[-1])
            or re.fullmatch(r"[A-Za-z]{2}(?:\s+USA?)?", parts[-1])
            or re.fullmatch(r"[A-Z0-9]{6,}", parts[-1]) and any(ch.isdigit() for ch in parts[-1])
        ):
            parts.pop()
        if parts:
            # Prefer concise core merchant (first meaningful segment if 2nd looks like descriptor/city)
            s = parts[0] if len(parts[0]) >= 3 else " ".join(parts[:2])

    # Apply suffix stripping
    for _ in range(2):
        prev = s
        for pat in _SUFFIX_PATTERNS:
            s = pat.sub("", s)
        if s == prev:
            break

    # Remove stray punctuation/underscores/stars/multiple spaces
    s = re.sub(r"[_*|]+", " ", s)
    s = re.sub(r"\s*[-–—:]\s*$", "", s)
    s = re.sub(r"^\s*[-–—:,.*]+\s*", "", s)
    s = re.sub(r"\s{2,}", " ", s).strip()

    if not s or len(s) < 2:
        return fallback_raw

    # Smart brand replacement & title case
    low = re.sub(r"[^a-z0-9 ]+", " ", s.lower()).strip()
    low = re.sub(r"\s{2,}", " ", low)
    if low in _BRAND_FIXES:
        return _BRAND_FIXES[low]

    if title_case:
        words = s.split()
        out_words = []
        for i, w in enumerate(words):
            wu = w.upper()
            wl = w.lower()
            if wu in _ACRONYMS:
                out_words.append(wu)
            elif i > 0 and wl in ("of", "the", "and", "at", "in", "on", "to", "for", "by"):
                out_words.append(wl)
            elif w.isupper() or w.islower():
                out_words.append(w.capitalize())
            else:
                out_words.append(w)
        s = " ".join(out_words)
        # Apply common brand casing prefix if matched cleanly
        s_low = s.lower()
        for k, v in _BRAND_FIXES.items():
            if s_low == k or s_low.startswith(k + " "):
                s = v + s[len(k):]
                break
        if s_low == "at&t" or s_low.startswith("at&t "):
            s = "AT&T" + s[4:]

    return s


def _score_header_row(cells: list[str]) -> tuple[int, dict[str, str]]:
    """Score a CSV row on how strongly it looks like the transaction column header row."""
    non_empty = [c.strip() for c in cells if (c or "").strip()]
    if len(non_empty) < 2:
        return -10, {}

    score = 0
    matched_groups: set[int] = set()
    for c in non_empty:
        nh = _norm_header(c)
        if not nh:
            continue
        # Penalize values that look like metadata ("Account: 1234", dollar amounts, full dates)
        if re.match(r"^\$?\(?-?\d[\d,]*\.\d{2}\)?$", c.strip()):
            score -= 6
            continue
        if re.match(r"^\d{1,4}[/-]\d{1,2}[/-]\d{1,4}", c.strip()):
            score -= 6
            continue
        if ":" in c and len(c) > 18:
            score -= 4
            continue

        hit = False
        for gi, gset in enumerate(_KNOWN_HEADER_SETS):
            if nh in gset:
                score += 12 if gi not in matched_groups else 5
                matched_groups.add(gi)
                hit = True
                break
        if not hit:
            if any(k in nh for k in ("date", "posted", "effective")):
                score += 7
                matched_groups.add(0)
            elif any(k in nh for k in ("desc", "merch", "payee", "memo", "narrative")):
                score += 7
                matched_groups.add(1)
            elif any(k in nh for k in ("amount", "debit", "credit", "withdraw", "deposit")):
                score += 7
                matched_groups.add(2)
            elif any(k in nh for k in ("category", "balance", "status", "check")):
                score += 4

    # Must have at least 2 distinct known columns (ideally date + amount/debit/credit or description)
    if len(matched_groups) >= 3:
        score += 12
    elif len(matched_groups) == 2:
        score += 4
    else:
        score -= 8

    # Reward diverse non-empty headers
    if len(non_empty) >= 4:
        score += 3
    if len(set(_norm_header(c) for c in non_empty)) < len(non_empty) * 0.7:
        score -= 5

    mapping = detect_csv_mapping(cells)
    if mapping.get("date"):
        score += 5
    if mapping.get("description"):
        score += 5
    if mapping.get("amount") or mapping.get("debit") or mapping.get("credit"):
        score += 6
    return score, mapping


def detect_header_row(all_rows: list[list[str]], max_scan: int = 25) -> tuple[int, list[str], dict[str, str], list[str]]:
    """Find the true header row index inside CSV rows (handles BHFCU metadata preambles)."""
    best_idx = 0
    best_score = -999
    best_mapping: dict[str, str] = {}

    scan_limit = min(len(all_rows), max_scan)
    for i in range(scan_limit):
        sc, mp = _score_header_row(all_rows[i])
        if sc > best_score:
            best_score = sc
            best_idx = i
            best_mapping = mp

    headers = [c.strip() for c in all_rows[best_idx]] if all_rows else []
    # Deduplicate empty/duplicate headers so DictReader keys never collide
    seen: dict[str, int] = {}
    unique_headers: list[str] = []
    for idx, h in enumerate(headers):
        base = h or f"Column {idx + 1}"
        if base in seen:
            seen[base] += 1
            unique_headers.append(f"{base} ({seen[base]})")
        else:
            seen[base] = 1
            unique_headers.append(base)

    preamble = [
        " | ".join(c.strip() for c in r if c.strip())
        for r in all_rows[:best_idx]
        if any(c.strip() for c in r)
    ]
    return best_idx, unique_headers, detect_csv_mapping(unique_headers) if best_mapping else best_mapping, preamble


def strict_parse_date(raw: str) -> str | None:
    s = (raw or "").strip()
    if not s:
        return None
    m = re.match(r"^(\d{4})(\d{2})(\d{2})", s)
    if m:
        try:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
        except ValueError:
            return None
    token = s.split()[0] if " " in s and any(ch.isdigit() for ch in s.split()[0]) and ("/" in s.split()[0] or "-" in s.split()[0]) else s[:20].strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%Y/%m/%d", "%d/%m/%Y", "%b %d, %Y", "%B %d, %Y", "%m-%d-%Y"):
        try:
            return dt.datetime.strptime(token, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def parse_date_flex(raw: str) -> str:
    return strict_parse_date(raw) or dt.date.today().isoformat()


def parse_amount_flex(raw: str | float | int | None) -> float:
    if raw is None or raw == "":
        return 0.0
    if isinstance(raw, (int, float)):
        return float(raw)
    s = str(raw).strip()
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg = True
        s = s[1:-1]
    elif s.endswith("-"):
        neg = True
        s = s[:-1]
    s = s.replace("$", "").replace(",", "").replace(" ", "")
    try:
        val = float(s)
        return -val if neg and val > 0 else val
    except ValueError:
        return 0.0


def load_rules(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute("SELECT * FROM category_rules ORDER BY priority DESC, id ASC").fetchall()]


def apply_rules(
    description: str,
    rules: list[dict[str, Any]],
    fallback_cat: str = "",
    default_type: str = "expense",
    *,
    merchant: str = "",
    account_id: int | None = None,
    amount: float = 0.0,
) -> tuple[str, str, int]:
    if rules:
        from .category_matcher import match_rules_for_tx
        matched = match_rules_for_tx(
            description=description or "",
            merchant=merchant or "",
            rules=rules,
            tx_type=default_type or "expense",
            account_id=account_id,
            amount=amount,
        )
        if matched:
            return matched["category"], (matched["tx_type"] or default_type), int(matched["is_tax_deductible"] or 0)
    return (fallback_cat or ("Other Income" if default_type == "income" else "Other")), default_type, 0


def parse_ofx(content: str) -> list[dict[str, Any]]:
    """Lightweight OFX/QFX SGML/XML parser for <STMTTRN> blocks."""
    blocks = re.findall(r"<STMTTRN>(.*?)</STMTTRN>", content, flags=re.IGNORECASE | re.DOTALL)
    if not blocks:
        parts = re.split(r"<STMTTRN>", content, flags=re.IGNORECASE)[1:]
        blocks = parts

    def _tag(block: str, name: str) -> str:
        m = re.search(rf"<{name}>([^<\r\n]+)", block, flags=re.IGNORECASE)
        return html.unescape(m.group(1).strip()) if m else ""

    rows = []
    for b in blocks:
        raw_amt = parse_amount_flex(_tag(b, "TRNAMT"))
        raw_date = _tag(b, "DTPOSTED") or _tag(b, "DTUSER")
        name = _tag(b, "NAME")
        memo = _tag(b, "MEMO")
        name_clean = strip_ofx_prefix(name)
        memo_clean = strip_ofx_prefix(memo)
        desc = " — ".join([x for x in (name, memo) if x]) or _tag(b, "TRNTYPE") or "Imported transaction"
        # Prefer richer memo if NAME is just a generic bank action label like "Withdrawal Consumer Debit"
        if memo_clean and (not name_clean or is_generic_merchant(name_clean)) and not is_generic_merchant(memo_clean):
            merchant_src = memo_clean
        else:
            merchant_src = name_clean or memo_clean or desc
        rows.append(
            {
                "date": parse_date_flex(raw_date),
                "description": desc,
                "merchant": merchant_src,
                "signed_amount": raw_amt,
                "raw_category": "",
                "status": "cleared",
            }
        )
    return rows


def detect_csv_mapping(headers: list[str]) -> dict[str, str]:
    mapping = {"date": "", "description": "", "memo": "", "amount": "", "debit": "", "credit": "", "category": "", "status": ""}
    explicit_cat = ""
    for h in headers:
        nh = _norm_header(h)
        if not nh:
            continue
        if not mapping["date"] and (nh in DATE_HEADERS or "date" in nh):
            mapping["date"] = h
        elif not mapping["description"] and (nh in ("description", "merchant", "name", "payee", "merchant name", "transaction description") or ("desc" in nh and "extended" not in nh and "number" not in nh)):
            mapping["description"] = h
        elif not mapping["memo"] and ("number" not in nh and "num" != nh) and (nh in MEMO_HEADERS or "memo" in nh or "extended" in nh):
            mapping["memo"] = h
        elif not mapping["debit"] and (nh in DEBIT_HEADERS or "debit" in nh or "withdraw" in nh):
            mapping["debit"] = h
        elif not mapping["credit"] and (nh in CREDIT_HEADERS or "credit" in nh or "deposit" in nh):
            mapping["credit"] = h
        elif not mapping["amount"] and (nh in AMOUNT_HEADERS or "amount" in nh):
            mapping["amount"] = h
        elif nh == "category" or ("category" in nh and not explicit_cat):
            explicit_cat = h
            mapping["category"] = h
        elif not mapping["category"] and nh in CAT_HEADERS:
            mapping["category"] = h
        elif not mapping["status"] and nh in STATUS_HEADERS:
            mapping["status"] = h
    if explicit_cat:
        mapping["category"] = explicit_cat
    # Fallback if only extended description/memo matched
    if not mapping["description"] and mapping["memo"]:
        mapping["description"] = mapping["memo"]
        mapping["memo"] = ""
    return mapping


def extract_ofx_account_meta(content: str) -> dict[str, str]:
    def _first(tag: str) -> str:
        m = re.search(rf"<{tag}>([^<\r\n]+)", content, flags=re.IGNORECASE)
        return m.group(1).strip() if m else ""
    return {
        "acct_id": _first("ACCTID"),
        "org": _first("ORG"),
        "bank_id": _first("BANKID"),
        "acct_type": _first("ACCTTYPE"),
    }


def suggest_account_for_import(
    conn: sqlite3.Connection,
    filename: str,
    fmt: str,
    content: str,
) -> dict[str, Any]:
    accs = [dict(r) for r in conn.execute("SELECT id, name, institution, type, mask FROM accounts WHERE is_active = 1").fetchall()]
    if not accs:
        return {"account_id": None, "account_name": "", "reason": "", "confidence": "none"}

    fname_low = (filename or "").lower()
    ofx_meta = extract_ofx_account_meta(content) if fmt == "ofx" else {"acct_id": "", "org": "", "bank_id": "", "acct_type": ""}
    acct_id_digits = re.sub(r"\D+", "", ofx_meta.get("acct_id") or "")
    org_low = (ofx_meta.get("org") or "").lower()
    sample_low = (content or "")[:2500].lower()

    best: tuple[int, dict[str, Any] | None, str] = (0, None, "")
    apple_file = _sr.detect_profile_text(content) == "apple_card"
    for a in accs:
        score = 0
        reasons: list[str] = []
        mask = re.sub(r"\D+", "", str(a.get("mask") or ""))
        name_low = (a.get("name") or "").lower().strip()
        inst_low = (a.get("institution") or "").lower().strip()

        if mask and len(mask) >= 3 and acct_id_digits and acct_id_digits.endswith(mask):
            score += 100
            reasons.append(f"OFX account ••{mask}")
        if mask and len(mask) >= 3 and (mask in fname_low or mask in sample_low[:400]):
            score += 70
            reasons.append(f"matched ••{mask}")
        if inst_low and len(inst_low) >= 3:
            inst_tokens = [t for t in re.split(r"[^a-z0-9]+", inst_low) if len(t) >= 3]
            if org_low and (inst_low in org_low or any(t in org_low for t in inst_tokens)):
                score += 60
                reasons.append(f"OFX org '{ofx_meta['org']}'")
            if any(t in fname_low for t in inst_tokens if t not in ("local", "credit", "union", "bank", "auto", "the")):
                score += 45
                reasons.append(f"filename matches '{a['institution']}'")
        if name_low:
            name_tokens = [t for t in re.split(r"[^a-z0-9]+", name_low) if len(t) >= 4]
            matched_tok = [t for t in name_tokens if t in fname_low and t not in ("main", "high", "pending", "other", "account", "card")]
            if matched_tok:
                score += 35
                reasons.append(f"filename matches '{matched_tok[0]}'")
        if apple_file and ("apple" in inst_low or "apple" in name_low):
            score += 60
            reasons.append("Apple Card statement")
        # Known institution header fingerprints
        if ("bhfcu" in inst_low or "black hills" in inst_low) and ("effective date" in sample_low and ("extended description" in sample_low or "transaction number" in sample_low)):
            score += 45
            reasons.append("BHFCU CSV format")
        elif "discover" in inst_low and "trans. date" in sample_low and "post date" in sample_low and "category" in sample_low:
            score += 30
            reasons.append("Discover CSV format")
        elif "chase" in inst_low and "transaction date" in sample_low and "post date" in sample_low and "memo" in sample_low:
            score += 25
            reasons.append("Chase CSV format")

        if score > best[0]:
            best = (score, a, " + ".join(dict.fromkeys(reasons)))

    score, chosen, reason = best
    if not chosen or score < 25:
        return {"account_id": None, "account_name": "", "reason": "", "confidence": "none"}
    return {
        "account_id": chosen["id"],
        "account_name": chosen["name"],
        "mask": chosen.get("mask") or "",
        "reason": reason,
        "confidence": "high" if score >= 60 else "medium",
    }


def _detect_delimiter(text: str, ext: str) -> str:
    if ext == "tsv":
        return "\t"
    lines = [ln for ln in text.splitlines()[:30] if ln.strip()]
    sample = "\n".join(lines[-min(10, len(lines)):]) if lines else text[:4096]
    # Prefer delimiter with highest consistent column count across data rows
    best_d, best_score = ",", -1
    for delim in (",", "\t", ";", "|"):
        counts = [len(next(csv.reader([ln], delimiter=delim))) for ln in lines[:20]]
        max_c = max(counts) if counts else 0
        if max_c < 2:
            continue
        consistent = sum(1 for c in counts if c >= max(2, max_c - 1))
        sc = max_c * consistent
        if sc > best_score:
            best_score = sc
            best_d = delim
    return best_d


def _is_footer_row(desc: str, date_raw: str) -> bool:
    low = (desc or "").strip().lower()
    if low in ("total", "totals", "ending balance", "beginning balance", "balance forward", "summary"):
        return True
    if not (date_raw or "").strip() and low.startswith(("total", "ending balance", "statement balance")):
        return True
    return False


def _occurrence_hash(base: str, seen: dict[str, int]) -> str:
    """Identical lines inside one file are separate purchases (five $2.99 charges on one day). The first keeps the
    plain hash, later ones get `#2`, `#3`... so re-importing the same file still skips every one of them."""
    n = seen.get(base, 0) + 1
    seen[base] = n
    return base if n == 1 else f"{base}#{n}"


def _reconcile_enabled(conn: sqlite3.Connection) -> bool:
    """Setting `import_reconcile_shortcuts` (default on). Off = statements never touch tapped purchases."""
    try:
        r = conn.execute("SELECT value FROM settings WHERE key = 'import_reconcile_shortcuts'").fetchone()
    except sqlite3.OperationalError:
        return True
    return str(r[0] if r else "true").strip().lower() != "false"


def _tap_candidates(conn: sqlite3.Connection, account_id: int | None, date_lo: str, date_hi: str) -> list[dict[str, Any]]:
    """Tapped purchases (iPhone Shortcut rows) in one account that a statement could confirm. Locked rows are skipped."""
    from .locks import get_lock_info

    if not account_id or not date_lo or not date_hi:
        return []
    lo = _shift_day(date_lo, -_sr.EXACT_DAYS)
    hi = _shift_day(date_hi, _sr.EXACT_DAYS)
    rows = conn.execute(
        """SELECT id, date, merchant, description, amount, type, account_id FROM transactions
           WHERE source = ? AND account_id = ? AND COALESCE(is_transfer, 0) = 0 AND date >= ? AND date <= ?
           ORDER BY date, id""",
        (_sr.SHORTCUT_SOURCE, int(account_id), lo, hi),
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        if get_lock_info(conn, "transactions", record_id=int(d["id"]), lock_date=str(d.get("date") or "")):
            continue
        out.append(d)
    return out


def _shift_day(iso: str, days: int) -> str:
    try:
        return (dt.date.fromisoformat(str(iso)[:10]) + dt.timedelta(days=days)).isoformat()
    except ValueError:
        return str(iso)[:10]


def _preview_reconcile(conn: sqlite3.Connection, parsed_rows: list[dict[str, Any]], account_id: int | None) -> dict[str, Any]:
    """Mark preview rows that confirm an already-tapped purchase (adds confirm_tx_id/tier/note to those rows)."""
    info = {"enabled": _reconcile_enabled(conn), "exact": 0, "likely": 0, "candidates": 0}
    if not info["enabled"] or not parsed_rows:
        return info
    dates = [r["date"] for r in parsed_rows if r.get("date")]
    cands = _tap_candidates(conn, account_id, min(dates) if dates else "", max(dates) if dates else "")
    info["candidates"] = len(cands)
    if not cands:
        return info
    for p in _sr.reconcile(parsed_rows, cands):
        row = parsed_rows[p["row_index"]]
        row["confirm_tx_id"] = p["tx_id"]
        row["confirm"] = True
        row["confirm_tier"] = p["tier"]
        row["confirm_tap_amount"] = p["tx_amount"]
        row["confirm_note"] = p["note"]
        info[p["tier"]] += 1
    return info


def tap_already_recorded(conn: sqlite3.Connection, item: dict[str, Any]) -> str:
    """Why a tapped purchase from the iPhone Shortcut inbox should NOT be added, or "".

    "same_tap"     : the Shortcut sent a time and the same tap (account, minute, amount, shop) is already stored.
    "on_statement" : a statement import or bank feed already lists it (exact match, one to one, never a row that already
                     confirmed another tap). Typed-in rows never count. Off when `import_reconcile_shortcuts` is false.
    item = {date, account_id, merchant, description, amount, type, time}."""
    h = _sr.tap_hash(item.get("account_id"), item.get("time"), item.get("amount"), item.get("merchant") or item.get("description"))
    if h and conn.execute("SELECT 1 FROM transactions WHERE import_hash = ?", (h,)).fetchone():
        return "same_tap"
    acc = item.get("account_id")
    if not acc or not _reconcile_enabled(conn):
        return ""
    day = str(item.get("date") or "")[:10]
    lo, hi = _shift_day(day, -_sr.EXACT_DAYS), _shift_day(day, _sr.EXACT_DAYS)
    marks = ",".join("?" for _ in _sr.COMPLETE_SOURCES)
    rows = [dict(r) for r in conn.execute(
        f"""SELECT id, date, merchant, description, amount, type, source FROM transactions
            WHERE account_id = ? AND date >= ? AND date <= ? AND LOWER(source) IN ({marks})""",
        (int(acc), lo, hi, *sorted(_sr.COMPLETE_SOURCES)),
    ).fetchall()]
    if not rows:
        return ""
    try:
        claimed = {int(r[0]) for r in conn.execute("SELECT kept_id FROM transaction_merge_log WHERE reason = ?", (_sr.REASON_CONFIRMS,)).fetchall()}
    except sqlite3.OperationalError:
        claimed = set()
    return "on_statement" if _sr.already_recorded([item], rows, claimed) else ""


def _signed_effect(tx_type: str, amount: float) -> float:
    t = str(tx_type or "expense").lower()
    a = abs(float(amount or 0))
    return a if t in ("income", "deposit", "refund") else (-a if t in ("expense", "payment") else 0.0)


def _batch_merges(conn: sqlite3.Connection, log_id: int) -> list[dict[str, Any]]:
    """Tap rows a statement import absorbed (transaction_merge_log rows tagged run_id = import:<log id>)."""
    try:
        rows = conn.execute(
            "SELECT id, kept_id, removed_json FROM transaction_merge_log WHERE run_id = ? AND reason = ?",
            (f"import:{int(log_id)}", _sr.REASON_CONFIRMS),
        ).fetchall()
    except sqlite3.OperationalError:
        return []
    out = []
    for r in rows:
        try:
            removed = json.loads(r["removed_json"] or "{}")
        except ValueError:
            removed = {}
        out.append({"log_id": int(r["id"]), "kept_id": int(r["kept_id"]), "removed": removed})
    return out


def preview_import(
    content: str,
    filename: str,
    conn: sqlite3.Connection,
    custom_mapping: dict[str, str] | None = None,
    invert_sign: bool = False,
    options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    opts = options or {}
    clean_names = bool(opts.get("clean_names", True))
    title_case = bool(opts.get("title_case", True))
    custom_strip_regex = str(opts.get("custom_strip_regex") or "")
    delimiter_opt = str(opts.get("delimiter") or "auto")
    header_row_opt = opts.get("header_row")  # None/"auto" or 1-based row number
    date_from = str(opts.get("date_from") or "").strip()
    date_to = str(opts.get("date_to") or "").strip()
    skip_patterns = [p.strip().lower() for p in str(opts.get("skip_patterns") or "").split(",") if p.strip()]
    default_category = str(opts.get("default_category") or "").strip()
    account_id_hint = opts.get("account_id")
    try:
        account_id_hint = int(account_id_hint) if account_id_hint not in (None, "") else None
    except (TypeError, ValueError):
        account_id_hint = None

    ext = (filename.rsplit(".", 1)[-1] if "." in filename else "csv").lower()
    rules = load_rules(conn)
    headers: list[str] = []
    mapping: dict[str, str] = {}
    raw_rows: list[dict[str, Any]] = []
    preamble_lines: list[str] = []
    detected_header_row = 1
    used_delimiter = ","
    fmt = "csv"
    skipped_invalid = 0
    profile = ""

    if ext in ("ofx", "qfx"):
        fmt = "ofx"
        raw_rows = parse_ofx(content)
    elif ext == "json":
        fmt = "json"
        try:
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON file: {exc.msg}") from exc
        items = data if isinstance(data, list) else data.get("transactions", [])
        for it in items:
            signed = parse_amount_flex(it.get("amount"))
            if it.get("type") in ("expense", "payment") and signed > 0:
                signed = -signed
            raw_rows.append(
                {
                    "date": parse_date_flex(str(it.get("date", ""))),
                    "description": str(it.get("description") or it.get("merchant") or "Imported item"),
                    "merchant": str(it.get("merchant") or it.get("description") or ""),
                    "signed_amount": signed,
                    "raw_category": str(it.get("category") or ""),
                    "status": str(it.get("status") or "cleared").lower(),
                }
            )
    else:
        fmt = "tsv" if ext == "tsv" else "csv"
        cleaned = content.lstrip("\ufeff")
        used_delimiter = _detect_delimiter(cleaned, ext) if delimiter_opt == "auto" else ("\t" if delimiter_opt == "\\t" else delimiter_opt)
        all_rows = [r for r in csv.reader(io.StringIO(cleaned), delimiter=used_delimiter)]
        if all_rows:
            if header_row_opt not in (None, "", "auto"):
                try:
                    manual_idx = max(0, min(len(all_rows) - 1, int(header_row_opt) - 1))
                except (TypeError, ValueError):
                    manual_idx = 0
                raw_hdrs = [c.strip() for c in all_rows[manual_idx]]
                seen: dict[str, int] = {}
                headers = []
                for idx, h in enumerate(raw_hdrs):
                    base = h or f"Column {idx + 1}"
                    if base in seen:
                        seen[base] += 1
                        headers.append(f"{base} ({seen[base]})")
                    else:
                        seen[base] = 1
                        headers.append(base)
                h_idx = manual_idx
                preamble_lines = [
                    " | ".join(c.strip() for c in r if c.strip())
                    for r in all_rows[:h_idx]
                    if any(c.strip() for c in r)
                ]
                mapping = custom_mapping or detect_csv_mapping(headers)
            else:
                h_idx, headers, auto_map, preamble_lines = detect_header_row(all_rows)
                mapping = custom_mapping or auto_map
            detected_header_row = h_idx + 1  # 1-based for display
            profile = _sr.detect_profile(headers)
            _hn = {_norm_header(h): h for h in headers}
            _merchant_hdr, _type_hdr = _hn.get("merchant", ""), _hn.get("type", "")

            data_rows = all_rows[h_idx + 1:]
            for cols in data_rows:
                if not any((c or "").strip() for c in cols):
                    continue
                row = {headers[i]: (cols[i].strip() if i < len(cols) else "") for i in range(len(headers))}
                d_val = row.get(mapping.get("date", ""), "") if mapping.get("date") else ""
                desc_val = row.get(mapping.get("description", ""), "") if mapping.get("description") else ""
                memo_val = row.get(mapping.get("memo", ""), "") if mapping.get("memo") else ""
                if memo_val and memo_val != desc_val and mapping.get("memo") != mapping.get("description"):
                    full_desc = f"{desc_val} — {memo_val}".strip(" —") if desc_val else memo_val
                else:
                    full_desc = desc_val or memo_val
                cat_val = row.get(mapping.get("category", ""), "") if mapping.get("category") else ""
                stat_val = row.get(mapping.get("status", ""), "") if mapping.get("status") else "cleared"
                dir_hdr = next((h for h in headers if _norm_header(h) in DIRECTION_HEADERS), "")
                dir_val = _direction_of(row.get(dir_hdr, "")) if dir_hdr else 0

                if _is_footer_row(full_desc, d_val):
                    continue

                signed = 0.0
                if mapping.get("debit") or mapping.get("credit"):
                    deb = parse_amount_flex(row.get(mapping.get("debit", ""), "")) if mapping.get("debit") else 0.0
                    cred = parse_amount_flex(row.get(mapping.get("credit", ""), "")) if mapping.get("credit") else 0.0
                    if cred:
                        signed = abs(cred)
                    elif deb:
                        signed = -abs(deb)
                elif mapping.get("amount"):
                    signed = parse_amount_flex(row.get(mapping.get("amount", ""), ""))

                type_hint = ""
                if profile == "apple_card":
                    # Apple Card's file is positive for charges and negative for payments/credits: the opposite of our
                    # signed convention, so no "invert" tick is needed.
                    type_hint = _sr.apple_card_type_hint(row.get(_type_hdr, ""), signed)
                    signed = -signed

                if not full_desc and not signed:
                    continue
                parsed_d = strict_parse_date(d_val)
                if d_val.strip() and parsed_d is None and signed == 0.0:
                    skipped_invalid += 1
                    continue

                # Prefer richer memo/extended description if main description is generic bank noise
                d_clean = clean_merchant_name(desc_val, enabled=clean_names, custom_strip_regex=custom_strip_regex, title_case=title_case)
                m_clean = clean_merchant_name(memo_val, enabled=clean_names, custom_strip_regex=custom_strip_regex, title_case=title_case)
                if memo_val and (not d_clean or is_generic_merchant(d_clean)) and m_clean and not is_generic_merchant(m_clean):
                    merch_candidate = memo_val
                else:
                    merch_candidate = desc_val or full_desc or ""
                if profile == "apple_card" and _merchant_hdr and row.get(_merchant_hdr, "").strip():
                    merch_candidate = row[_merchant_hdr].strip()  # Apple already gives a clean shop name

                # Ignore bank transaction-type noise strings like "Withdrawal PAYPAL" if mapped to category
                raw_cat_clean = (cat_val or "").strip()
                if raw_cat_clean and (has_ofx_prefix(raw_cat_clean) or is_generic_category_noise(raw_cat_clean)):
                    raw_cat_clean = ""

                raw_rows.append(
                    {
                        "date": parsed_d or dt.date.today().isoformat(),
                        "description": (full_desc or "Imported transaction").strip(),
                        "merchant": merch_candidate.strip(),
                        "signed_amount": signed,
                        "direction": dir_val,
                        "raw_category": raw_cat_clean,
                        "status": "pending" if "pend" in (stat_val or "").lower() else "cleared",
                        "type_hint": type_hint,
                    }
                )

    # Unsigned file safeguard: when EVERY amount is positive and a Type/Direction column marks some rows as money out,
    # those rows are withdrawals (expenses), not income. Files that carry real negative amounts are never changed.
    if raw_rows and not any(r["signed_amount"] < 0 for r in raw_rows) and any(r.get("direction") == -1 for r in raw_rows):
        for r in raw_rows:
            if r.get("direction") == -1 and r["signed_amount"] > 0:
                r["signed_amount"] = -r["signed_amount"]

    suggested = suggest_account_for_import(conn, filename, fmt, content)
    check_acc_id = account_id_hint if account_id_hint is not None else suggested.get("account_id")
    existing_hashes = {
        r[0]
        for r in conn.execute("SELECT import_hash FROM transactions WHERE import_hash IS NOT NULL AND import_hash != ''").fetchall()
    }

    parsed_rows = []
    seen_in_file: dict[str, int] = {}
    filtered_out = 0
    dup_count = 0
    cleaned_count = 0
    for r in raw_rows:
        r_date = r["date"]
        raw_desc = r["description"]
        if date_from and r_date < date_from:
            filtered_out += 1
            continue
        if date_to and r_date > date_to:
            filtered_out += 1
            continue
        if skip_patterns and any(pat in raw_desc.lower() for pat in skip_patterns):
            filtered_out += 1
            continue

        cleaned_merch = clean_merchant_name(
            r.get("merchant") or raw_desc,
            enabled=clean_names,
            custom_strip_regex=custom_strip_regex,
            title_case=title_case,
        )
        if cleaned_merch != (r.get("merchant") or raw_desc):
            cleaned_count += 1

        signed = -r["signed_amount"] if invert_sign else r["signed_amount"]
        default_type = "income" if signed >= 0 else "expense"
        # Match rules against both cleaned name and stripped raw description
        rule_hay = f"{cleaned_merch} {strip_ofx_prefix(raw_desc)} {raw_desc}"
        fallback = r.get("raw_category") or default_category
        if fallback and (has_ofx_prefix(fallback) or is_generic_category_noise(fallback)):
            fallback = default_category
        cat, tx_type, is_ded = apply_rules(rule_hay, rules, fallback, default_type)
        if tx_type not in ("transfer", "payment", "investment"):
            tx_type = default_type
            if r.get("type_hint"):
                tx_type = r["type_hint"]

        ihash = _occurrence_hash(compute_import_hash(r_date, round(abs(signed), 2), raw_desc, check_acc_id), seen_in_file)
        is_dup = ihash in existing_hashes
        if is_dup:
            dup_count += 1

        parsed_rows.append(
            {
                "date": r_date,
                "description": raw_desc,
                "raw_description": raw_desc,
                "merchant": cleaned_merch,
                "amount": round(abs(signed), 2),
                "signed_amount": round(signed, 2),
                "type": tx_type,
                "category": cat,
                "status": r.get("status", "cleared"),
                "is_tax_deductible": is_ded,
                "is_duplicate": is_dup,
                "include": not is_dup,
            }
        )

    rec = _preview_reconcile(conn, parsed_rows, check_acc_id)
    return {
        "filename": filename,
        "format": fmt,
        "profile": profile or _sr.detect_profile_text(content),
        "reconcile": rec,
        "headers": headers,
        "mapping": mapping,
        "header_row": detected_header_row,
        "preamble_lines": preamble_lines[:8],
        "preamble_count": len(preamble_lines),
        "delimiter": "\\t" if used_delimiter == "\t" else used_delimiter,
        "suggested_account": suggested,
        "total_rows": len(parsed_rows),
        "new_count": len(parsed_rows) - dup_count,
        "duplicate_count": dup_count,
        "filtered_out": filtered_out,
        "skipped_invalid": skipped_invalid,
        "cleaned_count": cleaned_count,
        "options": {
            "clean_names": clean_names,
            "title_case": title_case,
            "custom_strip_regex": custom_strip_regex,
            "delimiter": delimiter_opt,
            "header_row": detected_header_row if header_row_opt in (None, "", "auto") else header_row_opt,
            "date_from": date_from,
            "date_to": date_to,
            "skip_patterns": str(opts.get("skip_patterns") or ""),
            "default_category": default_category,
        },
        "rows": parsed_rows,
    }


def _confirmed_tap(conn: sqlite3.Connection, row: dict[str, Any], account_id: int | None, claimed: set[int]) -> dict[str, Any] | None:
    """The tapped purchase a preview row says it confirms, if it is still valid at commit time (never trust the client)."""
    from .locks import get_lock_info

    try:
        tid = int(row.get("confirm_tx_id") or 0)
    except (TypeError, ValueError):
        return None
    if not tid or not account_id or tid in claimed:
        return None
    r = conn.execute(
        "SELECT id, date, account_id, type, amount, source, is_transfer FROM transactions WHERE id = ?", (tid,)
    ).fetchone()
    if not r or r["source"] != _sr.SHORTCUT_SOURCE or int(r["account_id"] or 0) != int(account_id) or int(r["is_transfer"] or 0):
        return None
    if get_lock_info(conn, "transactions", record_id=tid, lock_date=str(r["date"] or "")):
        return None
    return dict(r)


def commit_import(
    conn: sqlite3.Connection,
    rows: list[dict[str, Any]],
    account_id: int | None,
    filename: str,
    fmt: str,
    skip_duplicates: bool = True,
    update_balance: bool = False,
    protect_imported: bool | None = None,
) -> dict[str, Any]:
    from .locks import get_lock_info, get_protection_settings, lock_record

    prot_cfg = get_protection_settings(conn)
    if prot_cfg["locked_tables"].get("transactions"):
        return {
            "imported": 0,
            "skipped_duplicates": 0,
            "skipped_protected": len(rows),
            "excluded": 0,
            "error": "All Transactions are Protected (Locked). Disable table protection in Settings → Protected Data to import.",
        }
    do_lock = bool(prot_cfg["auto_protect_imported_tx"]) if protect_imported is None else bool(protect_imported)

    imported = 0
    imported_ids: list[int] = []
    pending_merges: list[tuple[int, dict[str, Any]]] = []  # (new statement row id, tapped row it confirms)
    reconcile_on = _reconcile_enabled(conn)
    claimed_taps: set[int] = set()
    seen_in_file: dict[str, int] = {}
    skipped = 0
    skipped_protected = 0
    excluded = 0
    locked_created = 0
    net_delta = 0.0
    source_tag = f"{fmt}_import" if fmt in ("csv", "ofx", "json", "tsv") else "csv_import"

    # Insert import_logs row first so every imported transaction is tagged with import_log_id
    log_cur = conn.execute(
        "INSERT INTO import_logs (filename, format, imported_count, skipped_duplicates, account_id) VALUES (?, ?, 0, 0, ?)",
        (filename or "upload.csv", fmt or "csv", account_id),
    )
    import_log_id = int(log_cur.lastrowid or 0) if log_cur.lastrowid else None

    for r in rows:
        if r.get("include") is False:
            excluded += 1
            continue
        date = parse_date_flex(str(r.get("date", "")))
        if date and get_lock_info(conn, "transactions", lock_date=date):
            skipped_protected += 1
            continue
        desc = str(r.get("raw_description") or r.get("description") or "Imported transaction").strip()
        merch = str(r.get("merchant") or desc).strip()
        amount = round(abs(parse_amount_flex(r.get("amount", 0))), 2)
        tx_type = str(r.get("type") or "expense")
        category = str(r.get("category") or "Other")
        status = str(r.get("status") or "cleared")
        is_ded = 1 if r.get("is_tax_deductible") else 0

        ihash = _occurrence_hash(compute_import_hash(date, amount, desc, account_id), seen_in_file)
        if skip_duplicates:
            exists = conn.execute("SELECT 1 FROM transactions WHERE import_hash = ?", (ihash,)).fetchone()
            if exists:
                skipped += 1
                continue
        else:
            ihash = f"{ihash}_{imported}_{skipped}"

        tap = _confirmed_tap(conn, r, account_id, claimed_taps) if (reconcile_on and r.get("confirm") is not False) else None
        cur = conn.execute(
            """INSERT INTO transactions (
                date, account_id, description, merchant, category, type, amount,
                source, status, is_tax_deductible, import_hash, import_log_id, is_demo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
            (date, account_id, desc, merch, category, tx_type, amount, source_tag, status, is_ded, ihash, import_log_id),
        )
        if cur.lastrowid:
            imported_ids.append(int(cur.lastrowid))
            if tap:
                claimed_taps.add(int(tap["id"]))
                pending_merges.append((int(cur.lastrowid), tap))
                # The tap already moved the balance, so only the difference (tip, hold) is new.
                net_delta -= _signed_effect(tap["type"], tap["amount"])
        if do_lock and cur.lastrowid:
            lock_record(
                conn,
                "transactions",
                int(cur.lastrowid),
                scope="record",
                lock_date=date,
                reason=f"Imported from {filename or 'file'}",
                source="import",
            )
            locked_created += 1
        imported += 1
        if tx_type in ("income", "deposit", "refund"):
            net_delta += amount
        elif tx_type in ("expense", "payment"):
            net_delta -= amount

    confirmed = 0
    if pending_merges:
        from .smart_detectors import merge_transactions

        for new_id, tap in pending_merges:
            try:
                merge_transactions(conn, new_id, int(tap["id"]), auto=True, run_id=f"import:{import_log_id}", reason=_sr.REASON_CONFIRMS)
                confirmed += 1
            except ValueError:
                # The tap vanished meanwhile: keep the statement row and give the tap's balance effect back.
                net_delta += _signed_effect(tap["type"], tap["amount"])

    if update_balance and account_id and abs(net_delta) > 0:
        acc = conn.execute("SELECT type, balance FROM accounts WHERE id=?", (account_id,)).fetchone()
        if acc:
            is_debt = acc["type"] in ("credit_card", "pay_in_4", "student_loan", "car_loan", "loan")
            new_bal = float(acc["balance"] or 0) + (-net_delta if is_debt else net_delta)
            conn.execute("UPDATE accounts SET balance=? WHERE id=?", (round(new_bal, 2), account_id))

    if import_log_id is not None:
        conn.execute(
            "UPDATE import_logs SET imported_count=?, skipped_duplicates=? WHERE id=?",
            (imported, skipped, import_log_id),
        )
    conn.commit()
    matched_transfers = 0
    if imported_ids:
        from .transfer_matcher import match_transfers
        tm_res = match_transfers(conn, focus_ids=imported_ids)
        matched_transfers = int(tm_res.get("matched_pairs") or 0)
        try:
            from .plaid_sync import _plaid_clean_enabled, clean_existing_plaid_transactions
            if _plaid_clean_enabled(conn):
                clean_existing_plaid_transactions(conn, dry_run=False)
        except Exception:
            pass
        try:
            from .subscriptions import reconcile_early_payments
            reconcile_early_payments(conn)
        except Exception:
            pass
        try:
            from .gig_platforms import reconcile_gig_deposits
            reconcile_gig_deposits(conn)
        except Exception:
            pass
        try:
            from .dup_automation import run_post_sync_automations
            run_post_sync_automations(conn, "import", categorize=False)  # no-op unless the user turned the duplicate automation on
        except Exception:
            pass
    return {
        "import_log_id": import_log_id,
        "imported": imported,
        "confirmed_taps": confirmed,
        "skipped_duplicates": skipped,
        "skipped_protected": skipped_protected,
        "locked_created": locked_created,
        "excluded": excluded,
        "matched_transfers": matched_transfers,
    }


def _find_import_batch_rows(conn: sqlite3.Connection, log_row: sqlite3.Row) -> tuple[str, list[dict[str, Any]]]:
    """Locate transactions belonging to an import_logs entry.

    Uses exact `import_log_id` matching when available, and falls back to a tight
    ±60s timestamp + account + source match for legacy pre-migration imports.
    """
    log_id = int(log_row["id"])
    exact = conn.execute(
        """SELECT id, date, merchant, description, amount, type, source, account_id, created_at
           FROM transactions WHERE import_log_id = ? ORDER BY date DESC, id DESC""",
        (log_id,),
    ).fetchall()
    if exact:
        return "exact", [dict(r) for r in exact]

    imported_count = int(log_row["imported_count"] or 0)
    if imported_count <= 0:
        return "none", []

    fmt = str(log_row["format"] or "csv").lower()
    src_candidates = [f"{fmt}_import", "csv_import", "ofx_import", "json_import", "tsv_import", "import"]
    placeholders = ",".join("?" for _ in src_candidates)
    acc_id = log_row["account_id"]
    created_at = str(log_row["created_at"] or "")
    if not created_at:
        return "none", []

    params: list[Any] = list(src_candidates)
    acc_clause = "AND account_id = ?" if acc_id is not None else "AND account_id IS NULL"
    if acc_id is not None:
        params.append(int(acc_id))
    params.extend([created_at, imported_count])

    legacy = conn.execute(
        f"""SELECT id, date, merchant, description, amount, type, source, account_id, created_at
            FROM transactions
            WHERE import_log_id IS NULL
              AND source IN ({placeholders})
              {acc_clause}
              AND abs((julianday(created_at) - julianday(?)) * 86400.0) <= 60.0
            ORDER BY id DESC
            LIMIT ?""",
        params,
    ).fetchall()
    if legacy:
        return "legacy_timestamp", [dict(r) for r in legacy]
    return "none", []


def _tap_restore_rows(merges: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pseudo rows with the OPPOSITE effect of each absorbed tap, so reverting an import counts a confirmed line as
    (statement - tap), which is all the import added to the balance."""
    out = []
    for m in merges:
        rem = m.get("removed") or {}
        t = str(rem.get("type") or "expense").lower()
        flipped = "income" if t in ("expense", "payment") else "expense"
        out.append({"amount": rem.get("amount") or 0, "type": flipped})
    return out


def _net_delta_for_rows(rows: list[dict[str, Any]]) -> float:
    net = 0.0
    for r in rows:
        amt = abs(float(r.get("amount") or 0))
        tp = str(r.get("type") or "expense").lower()
        if tp in ("income", "deposit", "refund"):
            net += amt
        elif tp in ("expense", "payment"):
            net -= amt
    return round(net, 2)


def preview_delete_import_batch(conn: sqlite3.Connection, log_id: int) -> dict[str, Any]:
    log_row = conn.execute(
        """SELECT l.*, a.name AS account_name, a.type AS account_type
           FROM import_logs l LEFT JOIN accounts a ON l.account_id = a.id
           WHERE l.id = ?""",
        (int(log_id),),
    ).fetchone()
    if not log_row:
        return {"ok": False, "error": "Import log entry not found."}
    mode, matched = _find_import_batch_rows(conn, log_row)
    merges = [m for m in _batch_merges(conn, log_id) if m["kept_id"] in {int(r["id"]) for r in matched}]
    net_delta = _net_delta_for_rows(matched + _tap_restore_rows(merges))
    samples = [
        {
            "id": r["id"],
            "date": r["date"],
            "merchant": clean_merchant_name(r.get("merchant") or r.get("description") or "")[:48],
            "amount": round(abs(float(r.get("amount") or 0)), 2),
            "type": r["type"],
        }
        for r in matched[:5]
    ]
    return {
        "ok": True,
        "log": dict(log_row),
        "match_mode": mode,
        "match_count": len(matched),
        "restores_taps": len(merges),
        "account_name": log_row["account_name"] or "",
        "net_balance_delta": net_delta,
        "can_revert_balance": bool(log_row["account_id"] and abs(net_delta) > 0.005),
        "sample_rows": samples,
    }


def delete_import_batch(
    conn: sqlite3.Connection,
    log_id: int,
    revert_balance: bool = True,
) -> dict[str, Any]:
    from .locks import get_lock_info

    log_row = conn.execute("SELECT * FROM import_logs WHERE id = ?", (int(log_id),)).fetchone()
    if not log_row:
        return {"ok": False, "error": "Import log entry not found."}

    mode, matched = _find_import_batch_rows(conn, log_row)
    deleted_ids: list[int] = []
    skipped_locked = 0
    reverted_rows: list[dict[str, Any]] = []
    for r in matched:
        if get_lock_info(conn, "transactions", record_id=int(r["id"]), lock_date=str(r.get("date") or "")):
            skipped_locked += 1
            continue
        conn.execute("DELETE FROM transactions WHERE id = ?", (int(r["id"]),))
        deleted_ids.append(int(r["id"]))
        reverted_rows.append(r)

    # Statement lines that confirmed a tapped purchase: bring the tap back (its balance effect was never undone).
    restored_taps = 0
    batch_merges = [m for m in _batch_merges(conn, log_id) if m["kept_id"] in set(deleted_ids)]
    if batch_merges:
        from .smart_detectors import undo_merge

        for m in batch_merges:
            try:
                undo_merge(conn, m["log_id"])
                restored_taps += 1
            except ValueError:
                pass  # already back, or its row is gone: nothing more to restore
        reverted_rows = reverted_rows + _tap_restore_rows(batch_merges)

    balance_reverted = 0.0
    if revert_balance and log_row["account_id"] and reverted_rows:
        net_delta = _net_delta_for_rows(reverted_rows)
        if abs(net_delta) > 0.005:
            acc = conn.execute("SELECT type, balance FROM accounts WHERE id = ?", (int(log_row["account_id"]),)).fetchone()
            if acc:
                is_debt = acc["type"] in ("credit_card", "pay_in_4", "student_loan", "car_loan", "loan")
                delta_to_undo = -net_delta if is_debt else net_delta
                new_bal = float(acc["balance"] or 0) - delta_to_undo
                conn.execute("UPDATE accounts SET balance = ? WHERE id = ?", (round(new_bal, 2), int(log_row["account_id"])))
                balance_reverted = round(-delta_to_undo, 2)

    log_removed = False
    if skipped_locked == 0:
        conn.execute("DELETE FROM import_logs WHERE id = ?", (int(log_id),))
        log_removed = True
    else:
        remaining = max(0, int(log_row["imported_count"] or 0) - len(deleted_ids))
        conn.execute("UPDATE import_logs SET imported_count = ? WHERE id = ?", (remaining, int(log_id)))

    conn.commit()
    return {
        "ok": True,
        "import_log_id": int(log_id),
        "match_mode": mode,
        "deleted_count": len(deleted_ids),
        "skipped_locked": skipped_locked,
        "balance_reverted": balance_reverted,
        "restored_taps": restored_taps,
        "log_removed": log_removed,
    }


def clean_existing_merchants(
    conn: sqlite3.Connection,
    clean_categories: bool = True,
) -> dict[str, Any]:
    """Retroactively clean OFX/BHFCU timestamp-star prefixes and bank action noise on
    existing transactions without overwriting manual user edits (`manual_override = 1`)."""
    rules = load_rules(conn)
    rows = conn.execute(
        """SELECT id, merchant, description, category, type, manual_override
           FROM transactions"""
    ).fetchall()
    updated_merchants = 0
    updated_categories = 0
    skipped_manual = 0
    samples: list[dict[str, str]] = []

    for r in rows:
        if int(r["manual_override"] or 0) == 1:
            skipped_manual += 1
            continue
        cur_m = str(r["merchant"] or "").strip()
        cur_d = str(r["description"] or "").strip()
        cur_c = str(r["category"] or "").strip()
        tx_type = str(r["type"] or "expense")
        src_for_clean = cur_m or cur_d

        # Only touch rows that clearly carry OFX prefix noise or leading bank action prefixes
        looks_noisy = has_ofx_prefix(src_for_clean) or bool(
            re.match(r"^\s*(?:withdrawal|deposit|ext\.?\s*withdrawal|electronic\s+(?:withdrawal|deposit)|pos\s+(?:debit|purchase)|ach\s+(?:debit|credit|withdrawal|deposit))\s+", src_for_clean, re.I)
        )
        new_m = cur_m
        if looks_noisy:
            cand = clean_merchant_name(src_for_clean, enabled=True, title_case=True)
            if cand and cand != cur_m:
                new_m = cand

        new_c = cur_c
        if clean_categories and cur_c and (has_ofx_prefix(cur_c) or is_generic_category_noise(cur_c)):
            # Only clean obviously bank-action categories like "Withdrawal PAYPAL" or "Withdrawal Consumer Debit"
            if has_ofx_prefix(cur_c) or re.match(r"^\s*(?:withdrawal|deposit|ext\.?\s*withdrawal|electronic\s+(?:withdrawal|deposit))\s+", cur_c, re.I):
                hay = f"{new_m} {strip_ofx_prefix(cur_d)}"
                default_fb = "Other Income" if tx_type == "income" else "Other"
                matched_cat, _, _ = apply_rules(hay, rules, default_fb, tx_type)
                if matched_cat and matched_cat != cur_c:
                    new_c = matched_cat

        if new_m != cur_m or new_c != cur_c:
            conn.execute(
                "UPDATE transactions SET merchant = ?, category = ? WHERE id = ?",
                (new_m, new_c, int(r["id"])),
            )
            if new_m != cur_m:
                updated_merchants += 1
                if len(samples) < 8:
                    samples.append({"before": cur_m or cur_d, "after": new_m})
            if new_c != cur_c:
                updated_categories += 1

    conn.commit()
    return {
        "ok": True,
        "updated_merchants": updated_merchants,
        "updated_categories": updated_categories,
        "skipped_manual": skipped_manual,
        "samples": samples,
    }
