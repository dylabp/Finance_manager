"""Unified, sophisticated auto-categorization engine for LifeLedger.

Single backend source of truth (mirrored by `static/category_matcher.js` for the Mobile PWA).
Features:
- Bank/OFX merchant & description normalization (reuses `importer.clean_merchant_name`)
- Scored rule matching across match modes: `exact`, `word`, `starts_with`, `regex`, `contains`
- Optional rule scoping: `tx_type`, `account_id`, `min_amount`, `max_amount`, `budget_line_id`
- Rule source precedence: `manual` > `learned` > `system`
- Multi-signal history learning (normalized merchant + direction + amount similarity + manual_override weight)
- Safe bulk apply that strictly respects `manual_override = 1` and record locks
"""

from __future__ import annotations

import datetime as dt
import re
import sqlite3
import statistics
from collections import Counter, defaultdict
from typing import Any

from .importer import (
    clean_merchant_name,
    is_generic_merchant,
    strip_ofx_prefix,
)
from .locks import get_lock_info

UNCATEGORIZED_LABELS = {
    "",
    "other",
    "other income",
    "uncategorized",
    "none",
    "general",
    "misc",
    "miscellaneous",
}

VALID_MATCH_TYPES = {"contains", "word", "exact", "starts_with", "regex"}
VALID_RULE_SOURCES = {"manual", "learned", "system"}

_SOURCE_WEIGHT = {"manual": 300, "learned": 200, "system": 100}
_MATCH_WEIGHT = {"exact": 60, "word": 45, "starts_with": 38, "regex": 30, "contains": 20}

_NOISE_RE = re.compile(
    r"(#\s*\d+|\*+[a-z0-9]+|\b\d{4,}\b|\bsq\s*\*|\btst\s*\*|\bpp\s*\*|\bsp\s+|\bpaypal\s*\*|"
    r"\s+x{2,}\d*|\s+inc\.?|\s+llc\.?|\s+ltd\.?|\s+corp\.?|\s+co\.?|"
    r"\b(?:pos|debit|ach|web|pmt|pymt|purchase|withdrawal|deposit|recurring|autopay|auto\s*pay)\b|"
    r"\.com\b|\.net\b|\.org\b)",
    re.IGNORECASE,
)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9 ]+")
_STATE_TAIL_RE = re.compile(r"\s+(?:[a-z]{2}|usa|us)\s*$")
_NESTED_QUANT_RE = re.compile(r"\([^)]*[+*][^)]*\)[+*?]")


def is_uncategorized(category: Any) -> bool:
    return str(category or "").strip().lower() in UNCATEGORIZED_LABELS


def normalize_merchant_key(merchant: Any = "", description: Any = "") -> tuple[str, str]:
    """Return `(normalized_key, display_name)` stripped of bank/processor/store noise."""
    raw_m = str(merchant or "").strip()
    raw_d = str(description or "").strip()
    clean_m = clean_merchant_name(raw_m) if raw_m else ""
    clean_d = clean_merchant_name(raw_d) if raw_d else ""
    if clean_m and (not is_generic_merchant(clean_m) or not clean_d or is_generic_merchant(clean_d)):
        base = clean_m
    else:
        base = clean_d or clean_m or raw_d
    stripped = strip_ofx_prefix(base)
    key = _NOISE_RE.sub(" ", stripped.lower())
    key = _NON_ALNUM_RE.sub(" ", key)
    key = re.sub(r"\s+", " ", key).strip()
    key = _STATE_TAIL_RE.sub("", key).strip()
    if len(key) < 2:
        key = _NON_ALNUM_RE.sub(" ", stripped.lower()).strip()
    display = (stripped or base or raw_d or "Unknown")[:64].strip()
    return key[:64], display


def suggest_pattern_from_tx(tx: dict[str, Any]) -> str:
    """Derive a clean reusable keyword pattern from a transaction."""
    key, _ = normalize_merchant_key(tx.get("merchant") or "", tx.get("description") or "")
    if not key:
        return ""
    tokens = [t for t in key.split() if len(t) >= 2 and not t.isdigit()]
    if not tokens:
        return key[:40]
    return " ".join(tokens[:3])[:48]


def validate_regex_pattern(pattern: str) -> str | None:
    """Return error string if unsafe/invalid regex, else None."""
    p = str(pattern or "").strip()
    if not p:
        return "Pattern cannot be empty."
    if len(p) > 120:
        return "Regex pattern must be 120 characters or fewer."
    if _NESTED_QUANT_RE.search(p):
        return "Nested quantifiers in regex are not allowed."
    try:
        re.compile(p, re.IGNORECASE)
    except re.error as exc:
        return f"Invalid regex: {exc}"
    return None


def _norm_direction(tx_type: Any) -> str:
    t = str(tx_type or "expense").strip().lower()
    if t in ("income", "deposit", "refund", "paycheck", "dividend", "interest"):
        return "income"
    if t in ("transfer",):
        return "transfer"
    return "expense"


def _rule_haystack(merchant: Any, description: Any, norm_key: str) -> str:
    parts = [
        str(merchant or ""),
        strip_ofx_prefix(str(description or "")),
        str(description or ""),
        norm_key,
    ]
    return " ".join(p for p in parts if p).lower()


def _matches_pattern(pattern: str, match_type: str, haystack: str, norm_key: str, raw_merchant: str) -> bool:
    pat = (pattern or "").strip()
    if not pat:
        return False
    mt = match_type if match_type in VALID_MATCH_TYPES else "contains"
    pl = pat.lower()
    if mt == "exact":
        return norm_key == pl or raw_merchant.strip().lower() == pl or haystack.strip() == pl
    if mt == "starts_with":
        return norm_key.startswith(pl) or raw_merchant.strip().lower().startswith(pl)
    if mt == "word":
        try:
            return re.search(rf"(?<![a-z0-9]){re.escape(pl)}(?![a-z0-9])", haystack) is not None
        except re.error:
            return False
    if mt == "regex":
        if len(pat) > 120 or _NESTED_QUANT_RE.search(pat):
            return False
        try:
            return re.search(pat, haystack, re.IGNORECASE) is not None
        except re.error:
            return False
    return pl in haystack


def load_category_rules(conn: sqlite3.Connection, *, include_disabled: bool = True) -> list[dict[str, Any]]:
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(category_rules)").fetchall()}
    sql = "SELECT * FROM category_rules"
    if not include_disabled and "enabled" in cols:
        sql += " WHERE COALESCE(enabled, 1) = 1"
    sql += " ORDER BY priority DESC, id ASC"
    return [dict(r) for r in conn.execute(sql).fetchall()]


def _safe_float_opt(v: Any) -> float | None:
    if v in (None, ""):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _safe_int_opt(v: Any) -> int | None:
    if v in (None, ""):
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def score_rule_match(
    rule: dict[str, Any],
    *,
    haystack: str,
    norm_key: str,
    raw_merchant: str,
    tx_type: str,
    account_id: int | None,
    amount: float,
) -> int | None:
    """Return numeric score if `rule` matches transaction fields, else None."""
    if int(rule.get("enabled", 1) or 0) == 0:
        return None
    pat = str(rule.get("pattern") or "").strip()
    if not pat:
        return None

    r_type = str(rule.get("tx_type") or "").strip().lower()
    if r_type and r_type != tx_type.lower():
        # Allow income/expense directional match for legacy rules if exact differs only on payment vs expense
        if not (r_type == "expense" and tx_type.lower() == "payment"):
            return None

    r_acc = _safe_int_opt(rule.get("account_id"))
    if r_acc is not None and (account_id is None or r_acc != int(account_id)):
        return None

    abs_amt = abs(float(amount or 0.0))
    min_amt = _safe_float_opt(rule.get("min_amount"))
    max_amt = _safe_float_opt(rule.get("max_amount"))
    if min_amt is not None and abs_amt < min_amt - 1e-6:
        return None
    if max_amt is not None and abs_amt > max_amt + 1e-6:
        return None

    mt = str(rule.get("match_type") or "contains").strip().lower()
    if mt not in VALID_MATCH_TYPES:
        mt = "contains"
    if not _matches_pattern(pat, mt, haystack, norm_key, raw_merchant):
        return None

    src = str(rule.get("source") or "manual").strip().lower()
    if src not in VALID_RULE_SOURCES:
        src = "manual"
    prio = max(0, min(200, int(rule.get("priority") or 50)))
    score = (
        _SOURCE_WEIGHT.get(src, 200)
        + _MATCH_WEIGHT.get(mt, 20)
        + prio
        + min(30, len(pat))
        + (40 if r_acc is not None else 0)
        + (25 if (min_amt is not None or max_amt is not None) else 0)
        + (15 if r_type else 0)
    )
    return score


def match_rules_for_tx(
    *,
    description: str,
    rules: list[dict[str, Any]],
    merchant: str = "",
    tx_type: str = "expense",
    account_id: int | None = None,
    amount: float = 0.0,
) -> dict[str, Any] | None:
    """Return best scored rule match dict or None."""
    norm_key, _ = normalize_merchant_key(merchant, description)
    haystack = _rule_haystack(merchant, description, norm_key)
    best: dict[str, Any] | None = None
    best_score = -1
    for r in rules:
        sc = score_rule_match(
            r,
            haystack=haystack,
            norm_key=norm_key,
            raw_merchant=merchant,
            tx_type=tx_type,
            account_id=account_id,
            amount=amount,
        )
        if sc is not None and sc > best_score:
            best_score = sc
            src = str(r.get("source") or "manual").strip().lower()
            mt = str(r.get("match_type") or "contains").strip().lower()
            conf = "high" if (src in ("manual", "learned") or mt in ("exact", "word", "starts_with") or sc >= 280) else "medium"
            best = {
                "rule_id": _safe_int_opt(r.get("id")),
                "pattern": str(r.get("pattern") or ""),
                "match_type": mt if mt in VALID_MATCH_TYPES else "contains",
                "category": str(r.get("category") or "Other"),
                "tx_type": str(r.get("tx_type") or "") or tx_type,
                "is_tax_deductible": int(r.get("is_tax_deductible") or 0),
                "budget_line_id": _safe_int_opt(r.get("budget_line_id")),
                "source": src if src in VALID_RULE_SOURCES else "manual",
                "score": sc,
                "confidence": conf,
                "reason": f"Matches {mt.replace('_', ' ')} rule '{r.get('pattern')}'",
            }
    return best


def build_merchant_profiles(txns: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    """Build multi-signal learned profiles keyed by `(norm_merchant_key, direction)`."""
    buckets: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for tx in txns:
        if tx.get("is_transfer"):
            continue
        cat = str(tx.get("category") or "").strip()
        if is_uncategorized(cat):
            continue
        key, disp = normalize_merchant_key(tx.get("merchant") or "", tx.get("description") or "")
        if not key or len(key) < 2:
            continue
        direction = _norm_direction(tx.get("type"))
        if direction == "transfer":
            continue
        buckets[(key, direction)].append({
            "category": cat,
            "amount": abs(float(tx.get("amount") or 0.0)),
            "manual": int(tx.get("manual_override") or 0) == 1,
            "display": disp,
        })

    profiles: dict[tuple[str, str], dict[str, Any]] = {}
    for (key, direction), items in buckets.items():
        weights: Counter[str] = Counter()
        counts: Counter[str] = Counter()
        manual_counts: Counter[str] = Counter()
        cat_amounts: dict[str, list[float]] = defaultdict(list)
        for it in items:
            c = it["category"]
            w = 2 if it["manual"] else 1
            weights[c] += w
            counts[c] += 1
            if it["manual"]:
                manual_counts[c] += 1
            if it["amount"] > 0:
                cat_amounts[c].append(it["amount"])
        top_cat, top_w = weights.most_common(1)[0]
        total_w = sum(weights.values())
        share = top_w / total_w if total_w > 0 else 0.0
        top_n = counts[top_cat]
        man_n = manual_counts[top_cat]
        amts = cat_amounts.get(top_cat) or []
        med = statistics.median(amts) if amts else 0.0
        spread = (statistics.pstdev(amts) / med) if (len(amts) >= 2 and med > 0) else 0.0

        if (top_n >= 3 and share >= 0.85) or (man_n >= 2 and share >= 0.99):
            conf = "high"
        elif top_n >= 2 and share >= 0.70:
            conf = "medium"
        elif man_n >= 1 and top_n == 1 and len(items) == 1:
            conf = "low"
        else:
            continue

        profiles[(key, direction)] = {
            "category": top_cat,
            "display": items[0]["display"],
            "count": top_n,
            "total": len(items),
            "manual_count": man_n,
            "share": round(share, 3),
            "median_amount": round(med, 2),
            "amount_cv": round(spread, 3),
            "confidence": conf,
        }
    return profiles


def suggest_for_tx(
    tx: dict[str, Any],
    rules: list[dict[str, Any]],
    profiles: dict[tuple[str, str], dict[str, Any]],
    *,
    allow_already_categorized: bool = False,
) -> dict[str, Any] | None:
    """Return best category/budget-line suggestion for a single transaction."""
    if tx.get("is_transfer"):
        return None
    if int(tx.get("manual_override") or 0) == 1:
        return None
    cur_cat = str(tx.get("category") or "").strip()
    if not allow_already_categorized and not is_uncategorized(cur_cat):
        return None
    tx_type = str(tx.get("type") or "expense").strip().lower()
    acc_id = _safe_int_opt(tx.get("account_id"))
    amt = abs(float(tx.get("amount") or 0.0))

    rm = match_rules_for_tx(
        description=str(tx.get("description") or ""),
        merchant=str(tx.get("merchant") or ""),
        rules=rules,
        tx_type=tx_type,
        account_id=acc_id,
        amount=amt,
    )
    if rm and (not is_uncategorized(rm["category"]) or rm.get("budget_line_id")):
        if allow_already_categorized and rm["category"].lower() == cur_cat.lower() and not rm.get("budget_line_id"):
            return None
        return {
            "transaction_id": int(tx.get("id") or 0),
            "date": str(tx.get("date") or ""),
            "merchant": str(tx.get("merchant") or tx.get("description") or "")[:64],
            "description": str(tx.get("description") or "")[:120],
            "amount": round(amt, 2),
            "tx_type": tx_type,
            "current_category": cur_cat or "Other",
            "suggested_category": rm["category"],
            "budget_line_id": rm.get("budget_line_id"),
            "rule_id": rm.get("rule_id"),
            "confidence": rm["confidence"],
            "source": f"rule:{rm['source']}",
            "reason": rm["reason"],
            "suggested_pattern": rm["pattern"],
        }

    key, disp = normalize_merchant_key(tx.get("merchant") or "", tx.get("description") or "")
    direction = _norm_direction(tx_type)
    prof = profiles.get((key, direction))
    if not prof:
        return None
    if allow_already_categorized and prof["category"].lower() == cur_cat.lower():
        return None

    conf = prof["confidence"]
    reason = f"{prof['count']} past '{prof['display']}' {direction}s ({int(round(prof['share'] * 100))}%)"
    med = float(prof.get("median_amount") or 0.0)
    if med > 0 and amt > 0:
        rel = abs(amt - med) / med
        if rel <= 0.15 and prof["count"] >= 2:
            if conf == "medium":
                conf = "high"
            reason += f" • similar amount (~${med:.0f})"

    return {
        "transaction_id": int(tx.get("id") or 0),
        "date": str(tx.get("date") or ""),
        "merchant": disp,
        "description": str(tx.get("description") or "")[:120],
        "amount": round(amt, 2),
        "tx_type": tx_type,
        "current_category": cur_cat or "Other",
        "suggested_category": prof["category"],
        "budget_line_id": None,
        "rule_id": None,
        "confidence": conf,
        "source": "history",
        "reason": reason,
        "suggested_pattern": suggest_pattern_from_tx(tx),
    }


def apply_rules_safe(
    conn: sqlite3.Connection,
    *,
    only_uncategorized: bool = False,
    respect_manual: bool = True,
    include_learned: bool = False,
    min_confidence: str = "medium",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Apply rules (and optionally learned history) without clobbering manual overrides or locks."""
    rules = load_category_rules(conn, include_disabled=False)
    tx_rows = [dict(r) for r in conn.execute("SELECT * FROM transactions ORDER BY date DESC, id DESC").fetchall()]
    profiles = build_merchant_profiles(tx_rows) if include_learned else {}

    conf_rank = {"high": 3, "medium": 2, "low": 1}
    min_rank = conf_rank.get(min_confidence, 2)

    changes: list[dict[str, Any]] = []
    skipped_manual = 0
    skipped_locked = 0
    rule_hits: Counter[int] = Counter()

    for tx in tx_rows:
        if tx.get("is_transfer"):
            continue
        if respect_manual and int(tx.get("manual_override") or 0) == 1:
            skipped_manual += 1
            continue
        if only_uncategorized and not is_uncategorized(tx.get("category")):
            continue
        tx_id = int(tx["id"])
        tx_date = str(tx.get("date") or "")
        if respect_manual and get_lock_info(conn, "transactions", tx_id, lock_date=tx_date):
            skipped_locked += 1
            continue

        rm = match_rules_for_tx(
            description=str(tx.get("description") or ""),
            merchant=str(tx.get("merchant") or ""),
            rules=rules,
            tx_type=str(tx.get("type") or "expense"),
            account_id=_safe_int_opt(tx.get("account_id")),
            amount=float(tx.get("amount") or 0.0),
        )
        new_cat = ""
        new_type = str(tx.get("type") or "expense")
        new_ded = int(tx.get("is_tax_deductible") or 0)
        reason = ""
        hit_rid: int | None = None

        if rm:
            new_cat = rm["category"]
            new_type = rm["tx_type"] or new_type
            new_ded = 1 if rm["is_tax_deductible"] else new_ded
            reason = rm["reason"]
            hit_rid = rm.get("rule_id")
        elif include_learned:
            sug = suggest_for_tx(tx, [], profiles, allow_already_categorized=not only_uncategorized)
            if sug and conf_rank.get(sug["confidence"], 0) >= min_rank:
                new_cat = sug["suggested_category"]
                reason = sug["reason"]

        if not new_cat:
            continue
        cur_cat = str(tx.get("category") or "")
        cur_type = str(tx.get("type") or "expense")
        cur_ded = int(tx.get("is_tax_deductible") or 0)
        if new_cat == cur_cat and new_type == cur_type and new_ded == cur_ded:
            continue

        changes.append({
            "id": tx_id,
            "date": tx_date,
            "merchant": str(tx.get("merchant") or tx.get("description") or "")[:64],
            "from_category": cur_cat,
            "to_category": new_cat,
            "to_type": new_type,
            "reason": reason,
        })
        if hit_rid is not None:
            rule_hits[hit_rid] += 1
        if not dry_run:
            conn.execute(
                "UPDATE transactions SET category=?, type=?, is_tax_deductible=? WHERE id=?",
                (new_cat, new_type, new_ded, tx_id),
            )

    if not dry_run:
        now_iso = dt.datetime.now().isoformat(timespec="seconds")
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(category_rules)").fetchall()}
        if "hit_count" in cols and "last_hit_at" in cols:
            for rid, cnt in rule_hits.items():
                conn.execute(
                    "UPDATE category_rules SET hit_count = COALESCE(hit_count, 0) + ?, last_hit_at = ? WHERE id = ?",
                    (int(cnt), now_iso, int(rid)),
                )
        conn.commit()

    return {
        "ok": True,
        "dry_run": dry_run,
        "scanned_count": len(tx_rows),
        "updated_count": len(changes),
        "skipped_manual": skipped_manual,
        "skipped_locked": skipped_locked,
        "preview": changes[:60],
    }


def upsert_rule(conn: sqlite3.Connection, payload: dict[str, Any], rule_id: int | None = None) -> dict[str, Any]:
    """Create or update a category rule with validation for advanced match fields."""
    pat = str(payload.get("pattern") or "").strip()
    if not pat:
        raise ValueError("Keyword pattern is required.")
    match_type = str(payload.get("match_type") or "contains").strip().lower()
    if match_type not in VALID_MATCH_TYPES:
        match_type = "contains"
    if match_type == "regex":
        err = validate_regex_pattern(pat)
        if err:
            raise ValueError(err)
    else:
        pat = pat.lower()

    cat = str(payload.get("category") or "Other").strip()[:80]
    tx_type = str(payload.get("tx_type") or "").strip().lower()
    is_ded = 1 if payload.get("is_tax_deductible") in (True, 1, "1", "true", "on") else 0
    prio = max(0, min(200, int(_safe_float_opt(payload.get("priority")) or 50)))
    acc_id = _safe_int_opt(payload.get("account_id"))
    min_amt = _safe_float_opt(payload.get("min_amount"))
    max_amt = _safe_float_opt(payload.get("max_amount"))
    if min_amt is not None and max_amt is not None and min_amt > max_amt:
        min_amt, max_amt = max_amt, min_amt
    bl_id = _safe_int_opt(payload.get("budget_line_id"))
    source = str(payload.get("source") or "manual").strip().lower()
    if source not in VALID_RULE_SOURCES:
        source = "manual"
    enabled = 0 if payload.get("enabled") in (False, 0, "0", "false") else 1

    if rule_id is not None:
        conn.execute(
            """UPDATE category_rules
               SET pattern=?, category=?, tx_type=?, is_tax_deductible=?, priority=?,
                   match_type=?, account_id=?, min_amount=?, max_amount=?, budget_line_id=?, source=?, enabled=?
               WHERE id=?""",
            (pat, cat, tx_type, is_ded, prio, match_type, acc_id, min_amt, max_amt, bl_id, source, enabled, int(rule_id)),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM category_rules WHERE id=?", (int(rule_id),)).fetchone()
        return dict(row) if row else {}

    cur = conn.execute(
        """INSERT INTO category_rules
           (pattern, category, tx_type, is_tax_deductible, priority, match_type, account_id, min_amount, max_amount, budget_line_id, source, enabled)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (pat, cat, tx_type, is_ded, prio, match_type, acc_id, min_amt, max_amt, bl_id, source, enabled),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM category_rules WHERE id=?", (int(cur.lastrowid),)).fetchone()
    return dict(row) if row else {}


def assign_transaction_and_learn(
    conn: sqlite3.Connection,
    tx_id: int,
    *,
    category: str,
    budget_line_id: int | None = None,
    remember_rule: bool = False,
    match_type: str = "contains",
    pattern: str = "",
    apply_similar: bool = False,
) -> dict[str, Any]:
    """Assign a transaction to a category/budget line, protect it, and optionally learn a rule."""
    tx_row = conn.execute("SELECT * FROM transactions WHERE id=?", (int(tx_id),)).fetchone()
    if not tx_row:
        raise ValueError("Transaction not found.")
    tx = dict(tx_row)
    cat = str(category or "").strip()[:80]
    if budget_line_id is not None and not cat:
        bl = conn.execute("SELECT category, name FROM budget_lines WHERE id=?", (int(budget_line_id),)).fetchone()
        if bl:
            cat = str(bl["category"] or bl["name"] or "Other").strip()
    if not cat:
        raise ValueError("Category is required.")

    conn.execute(
        "UPDATE transactions SET category=?, manual_override=1 WHERE id=?",
        (cat, int(tx_id)),
    )
    created_rule: dict[str, Any] | None = None
    similar_updated = 0

    if remember_rule:
        pat = (pattern or suggest_pattern_from_tx(tx)).strip()
        if pat:
            existing = conn.execute(
                "SELECT id FROM category_rules WHERE LOWER(pattern)=LOWER(?) AND COALESCE(tx_type,'')=?",
                (pat, str(tx.get("type") or "")),
            ).fetchone()
            payload = {
                "pattern": pat,
                "category": cat,
                "tx_type": str(tx.get("type") or "") if str(tx.get("type") or "") in ("income", "expense", "payment") else "",
                "priority": 90,
                "match_type": match_type if match_type in VALID_MATCH_TYPES else "contains",
                "budget_line_id": budget_line_id,
                "source": "learned",
                "enabled": 1,
            }
            if existing:
                created_rule = upsert_rule(conn, payload, rule_id=int(existing["id"]))
            else:
                created_rule = upsert_rule(conn, payload)
            if apply_similar:
                res = apply_rules_safe(conn, only_uncategorized=True, respect_manual=True, include_learned=False)
                similar_updated = int(res.get("updated_count") or 0)
    else:
        conn.commit()

    return {
        "ok": True,
        "transaction_id": int(tx_id),
        "category": cat,
        "budget_line_id": budget_line_id,
        "rule": created_rule,
        "similar_updated": similar_updated,
    }
