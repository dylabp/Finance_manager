"""Experimental Smart Detectors & Safe Non-Destructive Automations for LifeLedger.

Strictly opt-in (gated by `exp_smart_detectors_enabled` / `exp_auto_categorize_on_sync`,
both OFF by default). Scanning is 100% read-only; mutations only occur on explicit user
action (or safe post-sync auto-categorization strictly limited to uncategorized/'Other'
rows with `manual_override = 0`).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import re
import sqlite3
import statistics
from collections import Counter, defaultdict
from typing import Any

from .importer import (
    apply_rules,
    clean_merchant_name,
    is_generic_category_noise,
    is_generic_merchant,
    load_rules,
)

FEE_KEYWORD_RE = re.compile(
    r"\b(overdraft|nsf\s*fee|insufficient\s*funds|late\s*fee|returned\s*(?:item|check)|"
    r"monthly\s*(?:maintenance|service)\s*fee|atm\s*fee|foreign\s*transaction\s*fee|"
    r"wire\s*(?:transfer\s*)?fee|annual\s*fee|finance\s*charge|interest\s*charge|penalty\s*fee)\b",
    re.IGNORECASE,
)

UNCATEGORIZED_LABELS = {"", "other", "uncategorized", "none", "general", "misc", "miscellaneous"}

_NOISE_RE = re.compile(r"(#\d+|\*+[a-z0-9]+|\b\d{4,}\b|\s+x{2,}\d*|\s+inc\.?|\s+llc\.?|\s+corp\.?|\s+pos\b|\s+debit\b|\s+ach\b)", re.IGNORECASE)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9 ]+")

CADENCE_BANDS: list[tuple[str, int, int, int, int]] = [
    # (frequency, min_days, max_days, min_occurrences, approx_interval_days)
    ("weekly", 5, 9, 3, 7),
    ("biweekly", 12, 17, 2, 14),
    ("monthly", 25, 36, 2, 30),
    ("quarterly", 80, 102, 2, 91),
    ("semiannual", 168, 198, 2, 182),
    ("annual", 345, 385, 2, 365),
]

MONTHLY_MULTIPLIERS = {
    "weekly": 52.0 / 12.0,
    "biweekly": 26.0 / 12.0,
    "monthly": 1.0,
    "quarterly": 1.0 / 3.0,
    "semiannual": 1.0 / 6.0,
    "annual": 1.0 / 12.0,
}


def _parse_iso_date(raw: Any) -> dt.date | None:
    s = str(raw or "").strip()[:10]
    if len(s) != 10:
        return None
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        return None


def _norm_merchant(tx: dict[str, Any]) -> tuple[str, str]:
    raw_m = str(tx.get("merchant") or "").strip()
    raw_d = str(tx.get("description") or "").strip()
    clean_m = clean_merchant_name(raw_m) if raw_m else ""
    clean_d = clean_merchant_name(raw_d) if raw_d else ""
    if clean_m and (not is_generic_merchant(clean_m) or not clean_d or is_generic_merchant(clean_d)):
        base = clean_m
    else:
        base = clean_d or clean_m or raw_d
    key = _NOISE_RE.sub(" ", base.lower())
    key = _NON_ALNUM_RE.sub(" ", key)
    key = re.sub(r"\s+", " ", key).strip()
    if len(key) < 2:
        key = _NON_ALNUM_RE.sub(" ", base.lower()).strip()
    display = base[:64] if base else (raw_d[:48] or "Unknown")
    return key[:64], display[:64]


def _fp(*parts: Any) -> str:
    joined = "|".join(str(p or "").strip().lower() for p in parts)
    return hashlib.sha1(joined.encode("utf-8", errors="ignore")).hexdigest()[:20]


def _load_dismissals(conn: sqlite3.Connection) -> set[tuple[str, str]]:
    try:
        rows = conn.execute("SELECT kind, fingerprint FROM detector_dismissals").fetchall()
        return {(str(r["kind"]), str(r["fingerprint"])) for r in rows}
    except sqlite3.OperationalError:
        return set()


def _detect_cadence(gaps: list[int], count: int) -> tuple[str, int] | None:
    if not gaps:
        return None
    med = statistics.median(gaps)
    for freq, lo, hi, min_occ, approx in CADENCE_BANDS:
        if lo <= med <= hi and count >= min_occ:
            # Ensure gaps are reasonably consistent
            in_band = sum(1 for g in gaps if lo - 3 <= g <= hi + 3)
            if in_band >= max(1, math.ceil(len(gaps) * 0.65)):
                return freq, approx
    return None


def _sub_matches_merchant(merchant_key: str, display: str, existing_subs: list[dict[str, Any]]) -> bool:
    mk = merchant_key.replace(" ", "")
    dk = _NON_ALNUM_RE.sub("", display.lower())
    for s in existing_subs:
        for cand in (s.get("name") or "", s.get("vendor") or ""):
            ck = _NON_ALNUM_RE.sub("", str(cand).lower())
            if not ck:
                continue
            if ck == mk or ck == dk:
                return True
            if len(ck) >= 4 and len(mk) >= 4 and (ck in mk or mk in ck):
                return True
    return False


def _detect_recurring(
    txns: list[dict[str, Any]],
    existing_subs: list[dict[str, Any]],
    dismissed: set[tuple[str, str]],
    *,
    today: dt.date,
    tx_type_target: str,
    kind: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Detect recurring expense bills/subscriptions or recurring income streams.

    Returns (findings, tracked_price_hike_alerts).
    """
    cutoff = today - dt.timedelta(days=560)
    groups: dict[str, list[tuple[dt.date, dict[str, Any]]]] = defaultdict(list)
    display_counts: dict[str, Counter[str]] = defaultdict(Counter)

    for tx in txns:
        if tx.get("is_transfer"):
            continue
        if str(tx.get("type") or "").lower() != tx_type_target:
            continue
        amt = abs(float(tx.get("amount") or 0))
        if amt <= 0.01:
            continue
        d = _parse_iso_date(tx.get("date"))
        if not d or d < cutoff:
            continue
        key, disp = _norm_merchant(tx)
        if not key or len(key) < 3:
            continue
        groups[key].append((d, tx))
        display_counts[key][disp] += 1

    findings: list[dict[str, Any]] = []
    price_hikes: list[dict[str, Any]] = []

    for key, items in groups.items():
        if len(items) < 2:
            continue
        items.sort(key=lambda pair: pair[0])
        # Collapse same-day duplicate charges of same merchant for cadence math
        dedup_dates: list[dt.date] = []
        dedup_txns: list[tuple[dt.date, dict[str, Any]]] = []
        for d, tx in items:
            if dedup_dates and (d - dedup_dates[-1]).days <= 2:
                continue
            dedup_dates.append(d)
            dedup_txns.append((d, tx))
        if len(dedup_dates) < 2:
            continue
        gaps = [(dedup_dates[i] - dedup_dates[i - 1]).days for i in range(1, len(dedup_dates))]
        cad = _detect_cadence(gaps, len(dedup_dates))
        if not cad:
            continue
        freq, approx_days = cad
        amts = [abs(float(tx.get("amount") or 0)) for _, tx in dedup_txns]
        med_amt = statistics.median(amts)
        latest_date, latest_tx = dedup_txns[-1]
        latest_amt = abs(float(latest_tx.get("amount") or 0))

        # Ignore completely stale items (> 2.2x interval overdue, min 45d grace)
        max_stale = max(45, int(approx_days * 2.2))
        if (today - latest_date).days > max_stale:
            continue

        spread = (max(amts) - min(amts)) / max(med_amt, 0.01)
        is_variable = spread > 0.15
        display = display_counts[key].most_common(1)[0][0]
        next_due = latest_date + dt.timedelta(days=approx_days)
        while next_due < today - dt.timedelta(days=7):
            next_due += dt.timedelta(days=approx_days)

        # Price hike check for recurring expenses (tracked or untracked)
        if tx_type_target == "expense" and len(amts) >= 3:
            prior_avg = statistics.mean(amts[:-1])
            diff = latest_amt - prior_avg
            if prior_avg > 0 and diff >= 2.0 and (diff / prior_avg) >= 0.10 and (today - latest_date).days <= 65:
                ah_fp = _fp("price_hike", key, latest_date.isoformat(), f"{latest_amt:.2f}")
                if ("anomaly", ah_fp) not in dismissed:
                    price_hikes.append({
                        "kind": "anomaly",
                        "subtype": "price_hike",
                        "fingerprint": ah_fp,
                        "severity": "warn" if (diff / prior_avg) < 0.25 else "high",
                        "title": f"{display} charge increased (+${diff:.2f})",
                        "detail": f"Latest charge ${latest_amt:.2f} on {latest_date.isoformat()} vs prior avg ${prior_avg:.2f} (+{(diff / prior_avg) * 100:.0f}%).",
                        "date": latest_date.isoformat(),
                        "amount": round(latest_amt, 2),
                        "transaction_id": latest_tx.get("id"),
                    })

        if tx_type_target == "expense" and _sub_matches_merchant(key, display, existing_subs):
            continue

        fp = _fp(kind, key, freq)
        if (kind, fp) in dismissed:
            continue

        cats = Counter(
            str(tx.get("category") or "").strip()
            for _, tx in dedup_txns
            if str(tx.get("category") or "").strip() and not is_generic_category_noise(str(tx.get("category") or ""))
        )
        accs = Counter(tx.get("account_id") for _, tx in dedup_txns if tx.get("account_id"))
        dom_cat = cats.most_common(1)[0][0] if cats else ("Income" if tx_type_target == "income" else "Phone & Subscriptions")
        dom_acc = accs.most_common(1)[0][0] if accs else None
        est_monthly = round(med_amt * MONTHLY_MULTIPLIERS.get(freq, 1.0), 2)
        confidence = "high" if (len(dedup_dates) >= 3 and not is_variable) else "medium"
        if spread > 0.75 and len(dedup_dates) < 3:
            continue  # too erratic to be confident with only 2 occurrences

        findings.append({
            "kind": kind,
            "fingerprint": fp,
            "merchant_key": key,
            "name": display,
            "frequency": freq,
            "amount": round(statistics.mean(amts), 2) if is_variable else round(latest_amt, 2),
            "median_amount": round(med_amt, 2),
            "monthly_est": est_monthly,
            "is_variable": is_variable,
            "category": dom_cat,
            "account_id": dom_acc,
            "occurrences": len(dedup_dates),
            "last_date": latest_date.isoformat(),
            "next_due_date": next_due.isoformat(),
            "confidence": confidence,
            "sample_dates": [d.isoformat() for d, _ in dedup_txns[-4:]],
            "sample_amounts": [round(abs(float(t.get("amount") or 0)), 2) for _, t in dedup_txns[-4:]],
        })

    # Suppress generic recurring bank-label candidates (e.g. "Consumer Debit" / "Bill Payment")
    # when a specific merchant recurring charge matches the same cadence, amount, and date window.
    specific_findings = [f for f in findings if not is_generic_merchant(f["name"])]
    if specific_findings:
        filtered: list[dict[str, Any]] = []
        for f in findings:
            if is_generic_merchant(f["name"]):
                f_date = _parse_iso_date(f.get("last_date"))
                f_amt = float(f.get("median_amount") or f.get("amount") or 0)
                dup_of_specific = False
                for sf in specific_findings:
                    if sf["frequency"] != f["frequency"]:
                        continue
                    s_amt = float(sf.get("median_amount") or sf.get("amount") or 0)
                    tol = max(0.05, 0.02 * max(f_amt, s_amt))
                    if abs(f_amt - s_amt) > tol:
                        continue
                    s_date = _parse_iso_date(sf.get("last_date"))
                    if f_date and s_date and abs((f_date - s_date).days) <= 3:
                        dup_of_specific = True
                        break
                if dup_of_specific:
                    continue
            filtered.append(f)
        findings = filtered

    findings.sort(key=lambda x: (0 if x["confidence"] == "high" else 1, -x["monthly_est"], x["name"].lower()))
    return findings, price_hikes


def _detect_duplicates(txns: list[dict[str, Any]], dismissed: set[tuple[str, str]], today: dt.date) -> list[dict[str, Any]]:
    cutoff = today - dt.timedelta(days=150)
    buckets: dict[tuple[Any, str, int], list[tuple[dt.date, dict[str, Any], str]]] = defaultdict(list)
    for tx in txns:
        if tx.get("is_transfer"):
            continue
        d = _parse_iso_date(tx.get("date"))
        if not d or d < cutoff:
            continue
        amt_cents = int(round(abs(float(tx.get("amount") or 0)) * 100))
        if amt_cents <= 0:
            continue
        key, _ = _norm_merchant(tx)
        buckets[(tx.get("account_id"), str(tx.get("type") or "expense").lower(), amt_cents)].append((d, tx, key))

    out: list[dict[str, Any]] = []
    seen_pairs: set[tuple[int, int]] = set()
    for _, entries in buckets.items():
        if len(entries) < 2:
            continue
        entries.sort(key=lambda e: (e[0], int(e[1].get("id") or 0)))
        for i in range(len(entries)):
            d1, t1, k1 = entries[i]
            id1 = int(t1.get("id") or 0)
            for j in range(i + 1, len(entries)):
                d2, t2, k2 = entries[j]
                if (d2 - d1).days > 2:
                    break
                id2 = int(t2.get("id") or 0)
                if id1 == id2:
                    continue
                pair = (min(id1, id2), max(id1, id2))
                if pair in seen_pairs:
                    continue
                # Require matching or overlapping merchant text (avoid flagging two distinct $5 coffees with totally different vendors)
                if k1 and k2 and k1 != k2 and k1 not in k2 and k2 not in k1:
                    continue
                # Tighter rules: a pending charge that later posts is the same purchase settling, not a double charge,
                # and rows from the same source only count as doubles on the same or next day.
                stat = {str(t1.get("status") or "").lower(), str(t2.get("status") or "").lower()}
                if "pending" in stat and stat != {"pending"}:
                    continue
                if str(t1.get("source") or "manual") == str(t2.get("source") or "manual") and (d2 - d1).days > 1:
                    continue
                fp = _fp("duplicate", pair[0], pair[1])
                if ("duplicate", fp) in dismissed:
                    continue
                seen_pairs.add(pair)
                out.append({
                    "kind": "duplicate",
                    "fingerprint": fp,
                    "amount": round(abs(float(t1.get("amount") or 0)), 2),
                    "type": str(t1.get("type") or "expense"),
                    "account_id": t1.get("account_id"),
                    "days_apart": (d2 - d1).days,
                    "tx_a": {
                        "id": id1,
                        "date": str(t1.get("date") or ""),
                        "description": str(t1.get("description") or ""),
                        "merchant": str(t1.get("merchant") or ""),
                        "source": str(t1.get("source") or "manual"),
                        "category": str(t1.get("category") or ""),
                    },
                    "tx_b": {
                        "id": id2,
                        "date": str(t2.get("date") or ""),
                        "description": str(t2.get("description") or ""),
                        "merchant": str(t2.get("merchant") or ""),
                        "source": str(t2.get("source") or "manual"),
                        "category": str(t2.get("category") or ""),
                    },
                })
    out.sort(key=lambda x: x["tx_b"]["date"], reverse=True)
    return out[:60]


def _detect_fees_and_spikes(
    txns: list[dict[str, Any]],
    dismissed: set[tuple[str, str]],
    today: dt.date,
) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    recent_cut = today - dt.timedelta(days=65)
    by_merchant: dict[str, list[tuple[dt.date, dict[str, Any]]]] = defaultdict(list)

    for tx in txns:
        if tx.get("is_transfer"):
            continue
        if str(tx.get("type") or "").lower() != "expense":
            continue
        d = _parse_iso_date(tx.get("date"))
        if not d:
            continue
        amt = abs(float(tx.get("amount") or 0))
        if amt <= 0:
            continue
        key, disp = _norm_merchant(tx)
        txt = f"{tx.get('merchant') or ''} {tx.get('description') or ''}"
        if d >= recent_cut and FEE_KEYWORD_RE.search(txt):
            fp = _fp("fee", tx.get("id"), d.isoformat())
            if ("anomaly", fp) not in dismissed:
                alerts.append({
                    "kind": "anomaly",
                    "subtype": "fee",
                    "fingerprint": fp,
                    "severity": "high" if amt >= 15 else "warn",
                    "title": f"Bank / penalty fee detected: {disp}",
                    "detail": f"${amt:.2f} charged on {d.isoformat()} ({str(tx.get('description') or '')[:70]}).",
                    "date": d.isoformat(),
                    "amount": round(amt, 2),
                    "transaction_id": tx.get("id"),
                })
        if key:
            by_merchant[key].append((d, tx))

    for key, items in by_merchant.items():
        if len(items) < 4:
            continue
        items.sort(key=lambda e: e[0])
        amts = [abs(float(t.get("amount") or 0)) for _, t in items]
        prior = amts[:-1]
        med = statistics.median(prior)
        if med < 5.0:
            continue
        latest_d, latest_tx = items[-1]
        latest_amt = amts[-1]
        if latest_d >= recent_cut and latest_amt >= med * 2.5 and (latest_amt - med) >= 25.0:
            _, disp = _norm_merchant(latest_tx)
            fp = _fp("spike", key, latest_d.isoformat(), f"{latest_amt:.2f}")
            if ("anomaly", fp) not in dismissed:
                alerts.append({
                    "kind": "anomaly",
                    "subtype": "spike",
                    "fingerprint": fp,
                    "severity": "warn",
                    "title": f"Unusually high charge at {disp}",
                    "detail": f"${latest_amt:.2f} on {latest_d.isoformat()} is {latest_amt / med:.1f}× your typical ${med:.2f}.",
                    "date": latest_d.isoformat(),
                    "amount": round(latest_amt, 2),
                    "transaction_id": latest_tx.get("id"),
                })

    alerts.sort(key=lambda x: (0 if x["severity"] == "high" else 1, x["date"]), reverse=False)
    return alerts[:50]


def _build_category_suggestions(
    conn: sqlite3.Connection,
    txns: list[dict[str, Any]],
    dismissed: set[tuple[str, str]],
) -> list[dict[str, Any]]:
    rules = load_rules(conn)
    merchant_cats: dict[str, Counter[str]] = defaultdict(Counter)
    for tx in txns:
        if tx.get("is_transfer"):
            continue
        cat = str(tx.get("category") or "").strip()
        if cat.lower() in UNCATEGORIZED_LABELS:
            continue
        key, _ = _norm_merchant(tx)
        if key:
            merchant_cats[key][cat] += 1

    learned: dict[str, tuple[str, str, int]] = {}
    for key, cnt in merchant_cats.items():
        top_cat, top_n = cnt.most_common(1)[0]
        total = sum(cnt.values())
        if top_n >= 2 and (top_n / total) >= 0.75:
            conf = "high" if (top_n >= 3 and (top_n / total) >= 0.85) else "medium"
            learned[key] = (top_cat, conf, top_n)

    suggestions: list[dict[str, Any]] = []
    for tx in txns:
        if tx.get("is_transfer"):
            continue
        if int(tx.get("manual_override") or 0) == 1:
            continue
        cur_cat = str(tx.get("category") or "").strip()
        if cur_cat.lower() not in UNCATEGORIZED_LABELS:
            continue
        desc = str(tx.get("description") or tx.get("merchant") or "")
        key, disp = _norm_merchant(tx)
        sug_cat = ""
        conf = ""
        reason = ""

        if rules:
            r_cat, _, _ = apply_rules(desc, rules, fallback_cat="", default_type=str(tx.get("type") or "expense"))
            if r_cat and r_cat.lower() not in UNCATEGORIZED_LABELS:
                sug_cat = r_cat
                conf = "high"
                reason = "Matches category rule"
        if not sug_cat and key in learned:
            sug_cat, conf, top_n = learned[key]
            reason = f"{top_n} past '{disp}' txns"
        if not sug_cat:
            continue
        fp = _fp("cat_suggest", tx.get("id"), sug_cat)
        if ("cat_suggest", fp) in dismissed:
            continue
        suggestions.append({
            "kind": "cat_suggest",
            "fingerprint": fp,
            "transaction_id": int(tx.get("id") or 0),
            "date": str(tx.get("date") or ""),
            "description": str(tx.get("description") or ""),
            "merchant": disp,
            "amount": round(abs(float(tx.get("amount") or 0)), 2),
            "current_category": cur_cat or "Other",
            "suggested_category": sug_cat,
            "confidence": conf,
            "reason": reason,
        })
    suggestions.sort(key=lambda x: (0 if x["confidence"] == "high" else 1, x["date"]))
    return suggestions[:100]


def _detect_cashflow_alerts(
    accounts: list[dict[str, Any]],
    subs: list[dict[str, Any]],
    dismissed: set[tuple[str, str]],
    today: dt.date,
) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    horizon = today + dt.timedelta(days=14)
    checking = [a for a in accounts if int(a.get("is_active") or 0) == 1 and str(a.get("type") or "") in ("checking", "cash")]
    acc_map = {int(a["id"]): a for a in checking if a.get("id")}
    due_by_acc: dict[int, list[dict[str, Any]]] = defaultdict(list)
    unlinked_due: list[dict[str, Any]] = []

    for s in subs:
        if str(s.get("status") or "") != "active":
            continue
        if str(s.get("tx_type") or "expense") != "expense":
            continue
        d = _parse_iso_date(s.get("next_due_date"))
        if not d or d < today - dt.timedelta(days=3) or d > horizon:
            continue
        amt = float(s.get("amount") or 0)
        if str(s.get("charge_mode") or "full") == "share":
            sc = max(1, int(s.get("split_count") or 1))
            amt = amt / sc
        if amt <= 0:
            continue
        item = {"name": s.get("name"), "due": d.isoformat(), "amount": round(amt, 2)}
        aid = s.get("account_id")
        if aid and int(aid) in acc_map:
            due_by_acc[int(aid)].append(item)
        else:
            unlinked_due.append(item)

    for aid, items in due_by_acc.items():
        acc = acc_map[aid]
        bal = float(acc.get("balance") or 0)
        total_due = round(sum(i["amount"] for i in items), 2)
        projected = round(bal - total_due, 2)
        if projected < 100.0:
            fp = _fp("cashflow", aid, today.isoformat()[:7], "shortfall" if projected < 0 else "low")
            if ("cashflow", fp) in dismissed:
                continue
            sev = "high" if projected < 0 else "warn"
            names = ", ".join(f"{i['name']} (${i['amount']:.2f})" for i in items[:4])
            alerts.append({
                "kind": "cashflow",
                "fingerprint": fp,
                "severity": sev,
                "account_id": aid,
                "title": f"{acc.get('name')}: {'Shortfall' if projected < 0 else 'Low cushion'} after upcoming bills",
                "detail": f"Balance ${bal:.2f} − ${total_due:.2f} due in 14d = ${projected:.2f}. Bills: {names}",
                "projected_balance": projected,
                "upcoming_total": total_due,
                "due_date": items[0]["due"],
            })

    if checking and unlinked_due:
        pool_bal = sum(float(a.get("balance") or 0) for a in checking)
        total_unlinked = round(sum(i["amount"] for i in unlinked_due), 2)
        if pool_bal - total_unlinked < 0:
            fp = _fp("cashflow_pool", today.isoformat()[:7])
            if ("cashflow", fp) not in dismissed:
                alerts.append({
                    "kind": "cashflow",
                    "fingerprint": fp,
                    "severity": "high",
                    "title": "Total checking/cash may not cover unlinked bills",
                    "detail": f"Checking/cash total ${pool_bal:.2f} vs ${total_unlinked:.2f} in unlinked bills due within 14 days.",
                    "projected_balance": round(pool_bal - total_unlinked, 2),
                    "upcoming_total": total_unlinked,
                    "due_date": unlinked_due[0]["due"],
                })
    return alerts


def _detect_life_alerts(conn: sqlite3.Connection, dismissed: set[tuple[str, str]], today: dt.date) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []

    def push(subtype: str, key: str, severity: str, title: str, detail: str, view: str = "", due_date: str = "") -> None:
        fp = _fp("life", subtype, key)
        if ("life", fp) in dismissed:
            return
        alerts.append({
            "kind": "life",
            "subtype": subtype,
            "fingerprint": fp,
            "severity": severity,
            "title": title,
            "detail": detail,
            "view": view,
            "due_date": due_date,
        })

    # 1. Credit utilization watch
    try:
        for a in conn.execute("SELECT id, name, type, balance, credit_limit FROM accounts WHERE is_active = 1 AND credit_limit > 0").fetchall():
            if str(a["type"] or "") != "credit_card":
                continue
            lim = float(a["credit_limit"] or 0)
            bal = float(a["balance"] or 0)
            if lim <= 0 or bal <= 0:
                continue
            util = (bal / lim) * 100.0
            if util >= 30.0:
                sev = "high" if util >= 70.0 else "warn"
                push("credit_util", f"{a['id']}:{int(util // 10)}", sev,
                     f"{a['name']} credit utilization is {util:.0f}%",
                     f"Balance ${bal:.2f} of ${lim:.2f} limit. Keeping under 30% helps credit score.",
                     "accounts")
    except sqlite3.Error:
        pass

    # 2. Weekly budget pace watch (last 7 days vs weekly_limit)
    try:
        wk_start = (today - dt.timedelta(days=today.weekday())).isoformat()
        spend_rows = conn.execute(
            "SELECT category, SUM(ABS(amount)) AS tot FROM transactions WHERE type='expense' AND COALESCE(is_transfer,0)=0 AND date >= ? GROUP BY category",
            (wk_start,),
        ).fetchall()
        spent = {str(r["category"]): float(r["tot"] or 0) for r in spend_rows}
        for b in conn.execute("SELECT category, weekly_limit FROM budgets WHERE weekly_limit > 0").fetchall():
            cat = str(b["category"])
            lim = float(b["weekly_limit"] or 0)
            cur = spent.get(cat, 0.0)
            pct = (cur / lim) * 100.0 if lim > 0 else 0
            if pct >= 85.0:
                sev = "high" if pct >= 100.0 else "warn"
                push("budget", f"{cat}:{wk_start}", sev,
                     f"Weekly '{cat}' budget at {pct:.0f}%",
                     f"Spent ${cur:.2f} of ${lim:.2f} this week (since {wk_start}).",
                     "transactions")
    except sqlite3.Error:
        pass

    # 3. Savings goals milestones & overdue targets
    try:
        for g in conn.execute("SELECT id, name, target_amount, current_amount, target_date FROM goals WHERE target_amount > 0").fetchall():
            tgt = float(g["target_amount"] or 0)
            cur = float(g["current_amount"] or 0)
            pct = (cur / tgt) * 100.0 if tgt > 0 else 0
            td = _parse_iso_date(g["target_date"])
            if 85.0 <= pct < 100.0:
                push("goal", f"{g['id']}:near", "info",
                     f"Goal almost reached: {g['name']} ({pct:.0f}%)",
                     f"${cur:.2f} saved of ${tgt:.2f} — only ${tgt - cur:.2f} left!",
                     "goals")
            elif td and td < today and pct < 100.0:
                push("goal", f"{g['id']}:overdue:{td.isoformat()}", "warn",
                     f"Goal target date passed: {g['name']}",
                     f"Target was {td.isoformat()} (${cur:.2f} / ${tgt:.2f}, {pct:.0f}%).",
                     "goals", td.isoformat())
    except sqlite3.Error:
        pass

    # 4. Vehicle registration & maintenance due
    try:
        vehs = conn.execute("SELECT id, name, odometer, registration_due FROM vehicles").fetchall()
        vmap = {int(v["id"]): dict(v) for v in vehs}
        for v in vehs:
            rd = _parse_iso_date(v["registration_due"])
            if rd and (rd - today).days <= 30:
                diff = (rd - today).days
                push("vehicle_reg", f"{v['id']}:{rd.isoformat()}", "high" if diff < 7 else "warn",
                     f"Registration {'overdue' if diff < 0 else 'due soon'}: {v['name']}",
                     f"Due {rd.isoformat()} ({'overdue' if diff < 0 else f'in {diff} days'}).",
                     "vehicles", rd.isoformat())
        for m in conn.execute("SELECT id, vehicle_id, name, interval_miles, interval_months, last_done_date, last_done_miles FROM vehicle_maintenance").fetchall():
            v = vmap.get(int(m["vehicle_id"] or 0))
            if not v:
                continue
            due_msg = []
            sev = "warn"
            if m["interval_miles"] and m["last_done_miles"] is not None:
                next_mi = int(m["last_done_miles"]) + int(m["interval_miles"])
                rem = next_mi - int(v.get("odometer") or 0)
                if rem <= 500:
                    due_msg.append(f"{'overdue by ' + str(abs(rem)) if rem < 0 else 'due in ' + str(rem)} mi")
                    if rem <= 0:
                        sev = "high"
            if m["interval_months"] and m["last_done_date"]:
                ld = _parse_iso_date(m["last_done_date"])
                if ld:
                    next_dt = ld + dt.timedelta(days=int(m["interval_months"]) * 30)
                    rem_d = (next_dt - today).days
                    if rem_d <= 21:
                        due_msg.append(f"{'overdue' if rem_d < 0 else f'in {rem_d}d'} ({next_dt.isoformat()})")
                        if rem_d <= 0:
                            sev = "high"
            if due_msg:
                push("vehicle_maint", f"{m['id']}:{today.isoformat()[:7]}", sev,
                     f"{v['name']}: {m['name']} due",
                     ", ".join(due_msg),
                     "vehicles")
    except sqlite3.Error:
        pass

    # 5. Medication refill / low supply watch
    try:
        for med in conn.execute("SELECT id, name, pills_remaining, refill_remind_at FROM medications WHERE is_active = 1 AND pills_remaining IS NOT NULL").fetchall():
            rem = float(med["pills_remaining"])
            thr = float(med["refill_remind_at"] if med["refill_remind_at"] is not None else 7)
            if rem <= thr:
                push("med_refill", f"{med['id']}:{int(rem)}", "high" if rem <= 2 else "warn",
                     f"Medication running low: {med['name']}",
                     f"{rem:g} remaining (reminder threshold: {thr:g}).",
                     "medications")
    except sqlite3.Error:
        pass

    # 6. Running shoe mileage watch
    try:
        shoe_miles = {
            int(r["shoe_id"]): float(r["tot"] or 0)
            for r in conn.execute("SELECT shoe_id, SUM(distance_mi) AS tot FROM runs WHERE shoe_id IS NOT NULL GROUP BY shoe_id").fetchall()
        }
        for sh in conn.execute("SELECT id, name, initial_miles, max_miles FROM running_shoes WHERE status = 'active' AND max_miles > 0").fetchall():
            total = float(sh["initial_miles"] or 0) + shoe_miles.get(int(sh["id"]), 0.0)
            max_m = float(sh["max_miles"] or 0)
            if max_m > 0 and total >= max_m * 0.85:
                push("shoe_miles", f"{sh['id']}:{'over' if total >= max_m else 'near'}", "warn" if total >= max_m else "info",
                     f"Running shoes {'at max' if total >= max_m else 'near'} mileage: {sh['name']}",
                     f"{total:.1f} / {max_m:.0f} mi logged ({(total / max_m) * 100:.0f}%).",
                     "running")
    except sqlite3.Error:
        pass

    # 7. Bank sync enrollment health
    for tbl_nm, label in (("plaid_enrollments", "Plaid"), ("teller_enrollments", "Teller")):
        try:
            for enr in conn.execute(f"SELECT id, institution_name, status, last_error FROM {tbl_nm} WHERE status != 'active'").fetchall():
                push("bank_sync", f"{tbl_nm}:{enr['id']}:{enr['status']}", "high",
                     f"{label} link needs attention: {enr['institution_name']}",
                     f"Status: {enr['status']}. {str(enr['last_error'] or '')[:120]}".strip(),
                     "settings")
        except sqlite3.Error:
            pass

    sev_rank = {"high": 0, "warn": 1, "info": 2}
    alerts.sort(key=lambda x: sev_rank.get(x["severity"], 3))
    return alerts


def run_all_detectors(conn: sqlite3.Connection, *, include_dismissed: bool = False) -> dict[str, Any]:
    today = dt.date.today()
    dismissed = set() if include_dismissed else _load_dismissals(conn)

    txns = [dict(r) for r in conn.execute("SELECT * FROM transactions ORDER BY date DESC, id DESC").fetchall()]
    accounts = [dict(r) for r in conn.execute("SELECT * FROM accounts").fetchall()]
    subs = [dict(r) for r in conn.execute("SELECT * FROM subscriptions").fetchall()]

    recurring_bills, price_hikes = _detect_recurring(
        txns, subs, dismissed, today=today, tx_type_target="expense", kind="recurring_bill"
    )
    income_streams, _ = _detect_recurring(
        txns, [], dismissed, today=today, tx_type_target="income", kind="income_stream"
    )
    duplicates = _detect_duplicates(txns, dismissed, today)
    fee_spikes = _detect_fees_and_spikes(txns, dismissed, today)
    anomalies = price_hikes + fee_spikes
    category_suggestions = _build_category_suggestions(conn, txns, dismissed)
    cashflow_alerts = _detect_cashflow_alerts(accounts, subs, dismissed, today)
    life_alerts = _detect_life_alerts(conn, dismissed, today)

    dismissed_count = 0
    try:
        dismissed_count = int(conn.execute("SELECT COUNT(*) FROM detector_dismissals").fetchone()[0])
    except sqlite3.Error:
        pass

    return {
        "scanned_at": dt.datetime.now().isoformat(timespec="seconds"),
        "transactions_scanned": len(txns),
        "dismissed_count": dismissed_count,
        "summary": {
            "recurring_bills": len(recurring_bills),
            "duplicates": len(duplicates),
            "anomalies": len(anomalies),
            "income_streams": len(income_streams),
            "category_suggestions": len(category_suggestions),
            "cashflow_alerts": len(cashflow_alerts),
            "life_alerts": len(life_alerts),
            "total": len(recurring_bills) + len(duplicates) + len(anomalies) + len(category_suggestions) + len(cashflow_alerts) + len(life_alerts),
        },
        "recurring_bills": recurring_bills,
        "duplicates": duplicates,
        "anomalies": anomalies,
        "income_streams": income_streams,
        "category_suggestions": category_suggestions,
        "cashflow_alerts": cashflow_alerts,
        "life_alerts": life_alerts,
    }


_GENERIC_CATS = {"", "other", "uncategorized"}


def merge_transactions(conn: sqlite3.Connection, kept_id: int, removed_id: int) -> dict[str, Any]:
    """Merge a duplicate into the transaction to keep. The removed row is stored whole in transaction_merge_log so it can be restored."""
    if int(kept_id) == int(removed_id):
        raise ValueError("Pick two different transactions.")
    kept = conn.execute("SELECT * FROM transactions WHERE id = ?", (int(kept_id),)).fetchone()
    gone = conn.execute("SELECT * FROM transactions WHERE id = ?", (int(removed_id),)).fetchone()
    if not kept or not gone:
        raise ValueError("One of those transactions no longer exists.")
    kd, gd = dict(kept), dict(gone)
    patch: dict[str, Any] = {}
    if str(kd.get("category") or "").strip().lower() in _GENERIC_CATS and str(gd.get("category") or "").strip().lower() not in _GENERIC_CATS:
        patch["category"] = gd.get("category")
    for col in ("notes", "tags"):
        if not str(kd.get(col) or "").strip() and str(gd.get(col) or "").strip():
            patch[col] = gd.get(col)
    cur = conn.execute(
        "INSERT INTO transaction_merge_log (kept_id, removed_id, removed_json, kept_before_json) VALUES (?, ?, ?, ?)",
        (int(kept_id), int(removed_id), json.dumps(gd, default=str), json.dumps({k: kd.get(k) for k in patch}, default=str)),
    )
    if patch:
        sets = ", ".join(f"{c} = ?" for c in patch)
        conn.execute(f"UPDATE transactions SET {sets} WHERE id = ?", (*patch.values(), int(kept_id)))
    conn.execute("DELETE FROM transactions WHERE id = ?", (int(removed_id),))
    conn.commit()
    return {"ok": True, "log_id": cur.lastrowid, "filled": sorted(patch)}


def undo_merge(conn: sqlite3.Connection, log_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM transaction_merge_log WHERE id = ?", (int(log_id),)).fetchone()
    if not row:
        raise ValueError("That merge is no longer in the log.")
    removed = json.loads(row["removed_json"] or "{}")
    if not removed or removed.get("id") is None:
        raise ValueError("Nothing to restore for that merge.")
    if conn.execute("SELECT 1 FROM transactions WHERE id = ?", (int(removed["id"]),)).fetchone():
        raise ValueError("That transaction is already back.")
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(transactions)").fetchall()}
    data = {k: v for k, v in removed.items() if k in cols}
    def _insert(d: dict[str, Any]) -> None:
        names = ", ".join(d)
        conn.execute(f"INSERT INTO transactions ({names}) VALUES ({', '.join('?' for _ in d)})", tuple(d.values()))
    try:
        _insert(data)
    except sqlite3.IntegrityError:
        data["import_hash"] = None  # a re-import already used this hash
        _insert(data)
    before = json.loads(row["kept_before_json"] or "{}")
    if before and conn.execute("SELECT 1 FROM transactions WHERE id = ?", (int(row["kept_id"]),)).fetchone():
        sets = ", ".join(f"{c} = ?" for c in before if c in cols)
        if sets:
            conn.execute(f"UPDATE transactions SET {sets} WHERE id = ?", (*[before[c] for c in before if c in cols], int(row["kept_id"])))
    conn.execute("DELETE FROM transaction_merge_log WHERE id = ?", (int(log_id),))
    conn.commit()
    return {"ok": True, "restored_id": int(removed["id"])}


def list_merges(conn: sqlite3.Connection, limit: int = 20) -> list[dict[str, Any]]:
    out = []
    try:
        rows = conn.execute("SELECT * FROM transaction_merge_log ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()
    except sqlite3.OperationalError:
        return out
    for r in rows:
        try:
            rem = json.loads(r["removed_json"] or "{}")
        except ValueError:
            rem = {}
        out.append({"id": r["id"], "kept_id": r["kept_id"], "removed_id": r["removed_id"], "merged_at": r["merged_at"],
                    "date": rem.get("date"), "merchant": rem.get("merchant") or rem.get("description"), "amount": rem.get("amount")})
    return out


def dismiss_finding(conn: sqlite3.Connection, kind: str, fingerprint: str, note: str = "") -> None:
    k = str(kind or "").strip()[:40]
    fp = str(fingerprint or "").strip()[:64]
    if not k or not fp:
        raise ValueError("kind and fingerprint are required.")
    conn.execute(
        "INSERT OR IGNORE INTO detector_dismissals (kind, fingerprint, note) VALUES (?, ?, ?)",
        (k, fp, str(note or "")[:200]),
    )
    conn.commit()


def clear_dismissals(conn: sqlite3.Connection, kind: str | None = None) -> int:
    if kind:
        rc = conn.execute("DELETE FROM detector_dismissals WHERE kind = ?", (str(kind).strip(),))
    else:
        rc = conn.execute("DELETE FROM detector_dismissals")
    conn.commit()
    return int(rc.rowcount or 0)


def accept_recurring_bill(conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    name = str(payload.get("name") or "").strip()[:120]
    if not name:
        raise ValueError("Bill/subscription name is required.")
    freq = str(payload.get("frequency") or "monthly").strip().lower()
    if freq not in ("weekly", "biweekly", "monthly", "quarterly", "semiannual", "annual", "custom_days"):
        freq = "monthly"
    amt = max(0.0, float(payload.get("amount") or 0))
    is_var = 1 if payload.get("is_variable") else 0
    next_due = str(payload.get("next_due_date") or dt.date.today().isoformat())[:10]
    raw_dd = payload.get("due_day")
    due_day = int(raw_dd) if str(raw_dd or "").isdigit() and 1 <= int(raw_dd) <= 31 else None
    due_confirmed = 1 if payload.get("due_date_confirmed") in (True, 1, "1", "true", "on") or due_day else 0
    if due_day is None and due_confirmed:
        try:
            due_day = dt.date.fromisoformat(next_due).day
        except Exception:
            due_day = None
    cat = str(payload.get("category") or "Phone & Subscriptions").strip()[:80]
    acc_id = int(payload["account_id"]) if str(payload.get("account_id") or "").isdigit() else None
    sub_type = "bill" if is_var else "subscription"
    cur = conn.execute(
        """INSERT INTO subscriptions
           (name, vendor, category, sub_type, amount, is_variable, frequency, next_due_date, due_day, due_date_confirmed, account_id, tx_type, auto_deduct, status, notes)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'expense', 0, 'active', ?)""",
        (name, name, cat, sub_type, amt, is_var, freq, next_due, due_day, due_confirmed, acc_id, "Added via Smart Detector"),
    )
    sub_id = int(cur.lastrowid)
    fp = str(payload.get("fingerprint") or "").strip()
    if fp:
        conn.execute(
            "INSERT OR IGNORE INTO detector_dismissals (kind, fingerprint, note) VALUES ('recurring_bill', ?, 'accepted')",
            (fp[:64],),
        )
    conn.commit()
    row = conn.execute("SELECT * FROM subscriptions WHERE id = ?", (sub_id,)).fetchone()
    return dict(row) if row else {}


def apply_category_suggestions(
    conn: sqlite3.Connection,
    tx_ids: list[int] | None = None,
    *,
    min_confidence: str = "medium",
) -> dict[str, Any]:
    txns = [dict(r) for r in conn.execute("SELECT * FROM transactions").fetchall()]
    dismissed = _load_dismissals(conn)
    sugs = _build_category_suggestions(conn, txns, dismissed)
    allow_ids = {int(x) for x in tx_ids} if tx_ids else None
    updated = 0
    for s in sugs:
        tid = int(s["transaction_id"])
        if allow_ids is not None and tid not in allow_ids:
            continue
        if min_confidence == "high" and s["confidence"] != "high":
            continue
        # Double-guard in SQL: never overwrite manually overridden or already-categorized rows
        rc = conn.execute(
            """UPDATE transactions
               SET category = ?
               WHERE id = ?
                 AND COALESCE(manual_override, 0) = 0
                 AND LOWER(TRIM(COALESCE(category, ''))) IN ('', 'other', 'uncategorized', 'none', 'general', 'misc', 'miscellaneous')""",
            (s["suggested_category"], tid),
        )
        updated += int(rc.rowcount or 0)
    conn.commit()
    return {"ok": True, "updated": updated}


def auto_categorize_after_sync(conn: sqlite3.Connection) -> dict[str, Any]:
    """Safe opt-in post-sync automation. No-op unless `exp_auto_categorize_on_sync` is 'true'."""
    try:
        row = conn.execute("SELECT value FROM settings WHERE key = 'exp_auto_categorize_on_sync'").fetchone()
        if not row or str(row["value"] or "").strip().lower() != "true":
            return {"ok": True, "skipped": True, "updated": 0}
        return apply_category_suggestions(conn, None, min_confidence="high")
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:160], "updated": 0}
