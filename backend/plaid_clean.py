"""Optional bank / credit-union description parser for Plaid transactions.

Cleans verbose strings emitted by credit unions like BHFCU, e.g.:
  - "Purchase Visa Cash Back / GOOGLE ONE SUPPORT.GOOGL CA Date 12/24/26 Card 45 #8300"
      -> merchant: "Google One", card_last4: "8300", tx_prefix: "Purchase Visa Cash Back"
  - "Withdrawal Consumer Debit / APPLE CASH SENT MONEY 1INFINITELOOP CA Date 12/24/26 Card 15 #1314"
      -> merchant: "Apple Cash", description: "Apple Cash — Sent Money", card_last4: "1314"
  - "20261215000000[-7:MST]*-71.41*42**Withdrawal Consumer Debit / KLARNA"
      -> merchant: "Klarna"

Original raw bank strings are preserved separately in `raw_text` so nothing is ever lost.
"""

from __future__ import annotations

import re
from typing import Any

# Leading bank prefixes commonly seen before " / " in credit unions (BHFCU, etc.)
_PREFIX_SLASH_RE = re.compile(
    r"^\s*((?:Purchase|Withdrawal|Deposit|Recurring|POS|Point\s+of\s+Sale|Check|Transfer|Fee|Refund|Debit|Credit|ACH)"
    r"[^/]{0,48}?)\s*/\s*(.+)$",
    re.IGNORECASE,
)

# Leading OFX/timestamp header: "20261215000000[-7:MST]*-71.41*42**..." (or variations with spaces)
_OFX_HEAD_RE = re.compile(r"^\s*\d{10,16}(?:\[[^\]]*\])?\s*\*\s*[-+]?\d+(?:\.\d+)?\s*\*\s*[\w-]*\s*\*{1,3}\s*")

# Bare leading bank-action prefix when NO " / " separator is present
_BARE_ACTION_RE = re.compile(
    r"^\s*(?:(?:external|ext\.?|electronic|ach|pos|recurring|online|mobile|card|visa|consumer|debit|credit)\s+){0,3}"
    r"(?:withdrawal|deposit|purchase|payment|transfer|refund|fee|debit|credit|autopay|auto-pay|bill\s+pay)\s+"
    r"(?:(?:consumer|debit|credit|ach|pos|recurring|visa|cash\s+back|from|to|for)\s+){0,2}",
    re.IGNORECASE,
)

# Trailing metadata chunks emitted by BHFCU and similar processors
_DATE_TAIL_RE = re.compile(r"\s+\bDate\s+\d{1,4}[/-]\d{1,2}(?:[/-]\d{2,4})?\b.*$", re.IGNORECASE)
_CARD_TAIL_RE = re.compile(r"\bCard(?:\s+\d{1,4})?\s*#?(\d{4})\b", re.IGNORECASE)
_META_NOISE_RE = re.compile(
    r"\s+(?:CKCD|AUTH|CONF|TRACE|REF|TERM)\s*#?\s*[A-Z0-9-]+\b.*$",
    re.IGNORECASE,
)

# Common processor prefixes before merchant name
_PROC_PREFIX_RE = re.compile(
    r"^(?:TST\s*\*|SQ\s*\*|SP\s*\*|PAYPAL\s*\*|PP\s*\*|APL\s*\*|POS\s+(?:PURCHASE\s+)?|DBT\s+PURCHASE\s+|PURCHASE\s+)+",
    re.IGNORECASE,
)

# Phone numbers, URLs, support tokens, street addresses glued onto merchant names
_SUPPORT_URL_RE = re.compile(
    r"\s+(?:SUPPORT\.[A-Z0-9.-]*|HELP\.[A-Z0-9.-]*|HTTPS?://\S+|WWW\.\S+|[A-Z0-9-]+\.(?:COM|NET|ORG|IO|CO|AI|APP|US)(?:/\S*)?)\b",
    re.IGNORECASE,
)
_PHONE_RE = re.compile(r"\s+\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b")
_STREET_TOKEN_RE = re.compile(r"\s+\b\d+[A-Z]*[A-Z]+(?:LOOP|AVE|ST|RD|BLVD|DR|LN|WAY|PKWY|PL)\b", re.IGNORECASE)
_STATE_TAIL_RE = re.compile(r"\s+(?:AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC)\s*$")
_STORE_NUM_RE = re.compile(r"\s+#\d{2,6}\b")

# Brand normalization rules (ordered, first match wins for crisp canonical naming)
_BRAND_RULES: list[tuple[re.Pattern[str], str, str]] = [
    (re.compile(r"\bGOOGLE\s+ONE\b", re.I), "Google One", ""),
    (re.compile(r"\bGOOGLE\s+PLAY\b", re.I), "Google Play", ""),
    (re.compile(r"\bGOOGLE\s+(?:CLOUD|WORKSPACE|STORAGE|STORE)\b", re.I), "Google", ""),
    (re.compile(r"\bAPPLE\s+CASH\s+SENT\s+MONEY\b", re.I), "Apple Cash", "Sent Money"),
    (re.compile(r"\bAPPLE\s+CASH\s+RECEIVED\b", re.I), "Apple Cash", "Received Money"),
    (re.compile(r"\bAPPLE\s+CASH\b", re.I), "Apple Cash", ""),
    (re.compile(r"\bAPPLE\.COM(?:/BILL)?\b", re.I), "Apple", "App Store / Subscription"),
    (re.compile(r"\bSIRIUS\s*XM\b", re.I), "SiriusXM", ""),
    (re.compile(r"\bPAYPAL\b", re.I), "PayPal", ""),
    (re.compile(r"\bKLARNA\b", re.I), "Klarna", ""),
    (re.compile(r"\bROCKET\s+MONEY\b", re.I), "Rocket Money", ""),
    (re.compile(r"\bAMAZON(?:\.COM)?\b|\bAMZN\s+MKTP\b|\bPRIME\s+VIDEO\b", re.I), "Amazon", ""),
    (re.compile(r"\bWAL-?MART\b", re.I), "Walmart", ""),
    (re.compile(r"\bTACO\s+BELL\b", re.I), "Taco Bell", ""),
    (re.compile(r"\bMCDONALD'?S\b", re.I), "McDonald's", ""),
    (re.compile(r"\bSTARBUCKS\b", re.I), "Starbucks", ""),
    (re.compile(r"\bSPOTIFY\b", re.I), "Spotify", ""),
    (re.compile(r"\bNETFLIX\b", re.I), "Netflix", ""),
    (re.compile(r"\bDOORDASH\b", re.I), "DoorDash", ""),
    (re.compile(r"\bUBER\s*EATS\b", re.I), "Uber Eats", ""),
    (re.compile(r"\bUBER\b", re.I), "Uber", ""),
    (re.compile(r"\bVENMO\b", re.I), "Venmo", ""),
    (re.compile(r"\bCASH\s+APP\b", re.I), "Cash App", ""),
    (re.compile(r"\bAPPLE\s+CARD\b", re.I), "Apple Card", ""),
    (re.compile(r"\bCHATGPT\b|\bOPENAI\b", re.I), "OpenAI", ""),
    (re.compile(r"\bTARGET\b", re.I), "Target", ""),
    (re.compile(r"\bCOSTCO\b", re.I), "Costco", ""),
    (re.compile(r"\bFIFTH\s+THIRD(?:\s+BANK)?\b", re.I), "Fifth Third Bank", ""),
    (re.compile(r"\bCAPITAL\s+ONE\s+AUTO\b", re.I), "Capital One Auto", ""),
    (re.compile(r"\bALLY\s+(?:AUTO|FINANCIAL|BANK)\b", re.I), "Ally Financial", ""),
    (re.compile(r"\bHONDA\s+FIN(?:ANCIAL)?\b", re.I), "Honda Financial", ""),
    (re.compile(r"\bTOYOTA\s+FIN(?:ANCIAL)?\b", re.I), "Toyota Financial", ""),
    (re.compile(r"\bSANTANDER(?:\s+CONSUMER)?\b", re.I), "Santander Auto", ""),
    (re.compile(r"\bCHASE\s+AUTO\b", re.I), "Chase Auto", ""),
    (re.compile(r"\bWELLS\s+FARGO\s+AUTO\b", re.I), "Wells Fargo Auto", ""),
    (re.compile(r"\bCARMAX\s+AUTO\b", re.I), "CarMax Auto", ""),
    (re.compile(r"\bNAVY\s+FEDERAL\b", re.I), "Navy Federal", ""),
    (re.compile(r"\bBLACK\s+HILLS\s+FEDERAL|\bBHFCU\b", re.I), "BHFCU", ""),
    (re.compile(r"\bUSAA\b", re.I), "USAA", ""),
]

_SMALL_WORDS = {"of", "the", "and", "at", "in", "on", "for", "to", "by"}


def _smart_title(text: str) -> str:
    words = [w for w in text.strip().split() if w]
    if not words:
        return ""
    out: list[str] = []
    for i, w in enumerate(words):
        # Preserve mixed-case brands or short acronyms if already formatted reasonably
        if not w.isupper() and not w.islower():
            out.append(w)
        elif w.lower() in _SMALL_WORDS and i > 0:
            out.append(w.lower())
        elif len(w) <= 3 and w.isalpha() and w.isupper() and w.lower() not in {"the", "and", "one", "gas", "pay", "pos", "com"}:
            out.append(w)
        else:
            out.append(w.capitalize())
    return " ".join(out)


def clean_plaid_description(raw_name: str, raw_merchant: str = "") -> dict[str, Any]:
    """Parse and clean a verbose Plaid bank description while preserving raw metadata."""
    orig_name = str(raw_name or "").strip()
    orig_merch = str(raw_merchant or "").strip()
    source_str = orig_name or orig_merch or "Transaction"

    card_last4 = ""
    card_m = _CARD_TAIL_RE.search(source_str)
    if card_m:
        card_last4 = card_m.group(1)

    working = _OFX_HEAD_RE.sub("", source_str).strip()
    tx_prefix = ""
    m_pre = _PREFIX_SLASH_RE.match(working)
    if m_pre:
        tx_prefix = m_pre.group(1).strip()
        working = m_pre.group(2).strip()
    else:
        stripped = _BARE_ACTION_RE.sub("", working).strip()
        if stripped and stripped != working and len(stripped) >= 3:
            tx_prefix = working[: len(working) - len(stripped)].strip()
            working = stripped

    # Strip trailing Date/Card/Auth/Ref blocks
    working = _DATE_TAIL_RE.sub("", working).strip()
    working = _META_NOISE_RE.sub("", working).strip()
    working = re.sub(r"\s+\bCard(?:\s+\d{1,4})?\s*#?\d*\s*$", "", working, flags=re.IGNORECASE).strip()

    # Strip processor prefixes, URLs/support tags, phone numbers, glued street addresses & state tails
    working = _PROC_PREFIX_RE.sub("", working).strip()
    working = _SUPPORT_URL_RE.sub("", working).strip()
    working = _PHONE_RE.sub("", working).strip()
    working = _STREET_TOKEN_RE.sub("", working).strip()
    working = _STORE_NUM_RE.sub("", working).strip()
    working = _STATE_TAIL_RE.sub("", working).strip()
    working = re.sub(r"\s{2,}", " ", working).strip(" -/*,.")

    # Check canonical brand patterns first
    detail = ""
    brand_hit = ""
    check_str = f"{working} {orig_merch}".strip()
    for pat, label, extra in _BRAND_RULES:
        if pat.search(working) or (not working and pat.search(check_str)):
            brand_hit = label
            detail = extra
            break

    if brand_hit:
        merchant = brand_hit
        description = f"{brand_hit} — {detail}" if detail else brand_hit
    else:
        # Prefer Plaid's merchant_name if it's already clean (no "/", no "Date ", no "Card ")
        plaid_merch_clean = (
            bool(orig_merch)
            and "/" not in orig_merch
            and "date " not in orig_merch.lower()
            and "card " not in orig_merch.lower()
            and len(orig_merch) <= 48
        )
        cleaned = _smart_title(working) if working else _smart_title(orig_merch)
        if not cleaned:
            cleaned = orig_merch or orig_name or "Transaction"
        merchant = orig_merch[:120] if (plaid_merch_clean and not working) else cleaned[:120]
        description = cleaned[:160]

    changed = (description != orig_name) or (bool(orig_merch) and merchant != orig_merch)
    return {
        "merchant": merchant[:120],
        "description": description[:160],
        "card_last4": card_last4,
        "tx_prefix": tx_prefix,
        "raw_text": orig_name or orig_merch,
        "changed": changed,
    }
