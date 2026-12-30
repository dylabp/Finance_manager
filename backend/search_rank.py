"""Global Search ranking: one scorer, mirrored by static/search_rank.js (window.LL_SEARCHRANK).

Integer maths only so the Python and JavaScript copies agree exactly; tests/test_search.py runs both.

A record matches when EVERY query token matches the title or one of the weighted fields (word order does
not matter). Each token scores its best hit; the scores add up, then a phrase bonus, a recency boost and
the record's state (open / in bag vs done / retired) are applied.
"""

from __future__ import annotations

import re
from datetime import date as _date

_NON = re.compile(r"[^a-z0-9+]+")
_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")


def norm(s) -> str:
    return _NON.sub(" ", str(s if s is not None else "").lower()).strip()


def tokens(q) -> list[str]:
    n = norm(q)
    return n.split(" ") if n else []


def within_edit_dist1(a: str, b: str) -> bool:
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    i = j = diff = 0
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            i += 1
            j += 1
            continue
        diff += 1
        if diff > 1:
            return False
        if len(a) == len(b) and i + 1 < len(a) and j + 1 < len(b) and a[i] == b[j + 1] and a[i + 1] == b[j]:
            i += 2
            j += 2
        elif len(a) > len(b):
            i += 1
        elif len(b) > len(a):
            j += 1
        else:
            i += 1
            j += 1
    return diff + (len(a) - i) + (len(b) - j) <= 1


def _fuzzy(t: str, words: list[str]) -> bool:
    return len(t) >= 5 and any(len(w) >= 4 and within_edit_dist1(t, w) for w in words)


def _title_score(t: str, tn: str, words: list[str]) -> int:
    if tn == t:
        return 100
    if tn.startswith(t):
        return 60
    if any(w.startswith(t) for w in words):
        return 40
    if t in tn:
        return 25
    if _fuzzy(t, words):
        return 19
    return 0


def _field_score(t: str, text, weight: int) -> int:
    fn = norm(text)
    if not fn:
        return 0
    words = fn.split(" ")
    if any(w.startswith(t) for w in words):
        return 4 * weight
    if t in fn:
        return 3 * weight
    if _fuzzy(t, words):
        return 2 * weight
    return 0


def day_number(iso, today_iso) -> int | None:
    """Days from today to the ISO date (negative = past), or None if it is not a date."""
    m, t = _ISO.match(str(iso or "")), _ISO.match(str(today_iso or ""))
    if not m or not t:
        return None
    try:
        d = _date(int(m.group(1)), int(m.group(2)), int(m.group(3))).toordinal()
        n = _date(int(t.group(1)), int(t.group(2)), int(t.group(3))).toordinal()
    except ValueError:
        return None
    return d - n


def recency_bonus(date_iso, today_iso) -> int:
    d = day_number(date_iso, today_iso)
    if d is None:
        return 0
    if d <= 0:
        age = -d
        return (10 * (90 - age)) // 90 if age <= 90 else 0
    return 8 if d <= 30 else 0


def score(query: str, title, fields=(), date=None, today=None, delta: int = 0):
    """Score one record for a query, or None when it does not match.

    title: display title. fields: iterable of (text, weight 1-5). date: ISO date for the recency boost.
    delta: state adjustment from the catalog (negative = done / retired).
    """
    toks = tokens(query)
    if not toks:
        return None
    tn = norm(title)
    twords = tn.split(" ") if tn else []
    flist = [(f[0], int(f[1])) for f in fields]
    total = 0
    for t in toks:
        best = _title_score(t, tn, twords) if tn else 0
        for text, w in flist:
            s = _field_score(t, text, w)
            if s > best:
                best = s
        if best <= 0:
            return None
        total += best
    qn = " ".join(toks)
    if tn and tn == qn and len(toks) > 1:
        total += 50
    elif tn and len(toks) > 1 and qn in tn:
        total += 30
    return total + recency_bonus(date, today) + int(delta)
