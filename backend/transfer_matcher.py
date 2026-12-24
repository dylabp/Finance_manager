"""Cross-account transfer & credit-card payment matcher for LifeLedger.

Automatically pairs internal transfers and credit-card payments across DIFFERENT
local accounts so they are never double-counted in spending, income, cash-flow,
or budget totals — while keeping them visible in account ledgers and balances.

Matching rules:
1. Both transactions must be unlinked (is_transfer = 0, linked_transaction_id IS NULL)
   and belong to DIFFERENT non-null local account_ids.
2. Amounts are equal in magnitude (within $0.005) and opposite in economic sign.
3. Dates are within +/- 4 days (handles ACH / bank clearing lag).
4. If multiple candidates match, prioritize transfer/payment keywords:
   PAYMENT, AUTOPAY, TRANSFER, THANK YOU, ONLINE PMT, CR CD.
   If still tied/ambiguous, leave unlinked for manual review.
"""

from __future__ import annotations

import datetime as dt
import sqlite3
from typing import Any, Iterable

LIABILITY_ACCOUNT_TYPES = {
    "credit_card",
    "pay_in_4",
    "student_loan",
    "car_loan",
    "auto_loan",
    "loan",
    "mortgage",
    "debt",
    "personal_loan",
}

TRANSFER_KEYWORDS = (
    "PAYMENT",
    "AUTOPAY",
    "TRANSFER",
    "THANK YOU",
    "ONLINE PMT",
    "CR CD",
    "CREDIT CRD",
    "CARD PMT",
    "XFER",
    "EPAY",
    "PAYOFF",
)


def _parse_iso_date(val: Any) -> dt.date | None:
    s = str(val or "").strip()[:10]
    try:
        return dt.date.fromisoformat(s)
    except Exception:
        return None


def _signed_cashflow(tx: dict[str, Any], account_type: str) -> float | None:
    """Return signed economic direction (+inflow/debt-reduction, -outflow/charge)."""
    try:
        amt = abs(float(tx.get("amount") or 0.0))
    except (TypeError, ValueError):
        return None
    if amt < 0.005:
        return None
    t = str(tx.get("type") or "").strip().lower()
    atype = str(account_type or "").strip().lower()
    is_liab = atype in LIABILITY_ACCOUNT_TYPES

    if t in ("income", "deposit", "refund"):
        return +amt
    if t == "payment":
        # On a liability (e.g. credit card), a payment REDUCES debt (+);
        # on checking/savings, a payment LEAVES the account (-).
        return +amt if is_liab else -amt
    if t == "expense":
        return -amt
    return None


def _keyword_score(tx: dict[str, Any]) -> int:
    hay = f"{tx.get('description') or ''} {tx.get('merchant') or ''} {tx.get('category') or ''}".upper()
    return sum(1 for kw in TRANSFER_KEYWORDS if kw in hay)


def _load_account_types(conn: sqlite3.Connection) -> dict[int, str]:
    rows = conn.execute("SELECT id, type FROM accounts").fetchall()
    return {int(r["id"]): str(r["type"] or "") for r in rows}


def match_transfers(
    conn: sqlite3.Connection,
    focus_ids: Iterable[int] | None = None,
    day_window: int = 4,
) -> dict[str, Any]:
    """Scan unlinked transactions and auto-pair unambiguous transfers/CC payments."""
    acc_types = _load_account_types(conn)
    rows = [
        dict(r)
        for r in conn.execute(
            """SELECT id, date, account_id, description, merchant, category, type, amount,
                      status, is_transfer, linked_transaction_id
               FROM transactions
               WHERE COALESCE(is_transfer, 0) = 0
                 AND linked_transaction_id IS NULL
                 AND account_id IS NOT NULL
               ORDER BY date DESC, id DESC"""
        ).fetchall()
    ]

    by_id: dict[int, dict[str, Any]] = {}
    parsed: dict[int, tuple[dt.date, float, int]] = {}
    for r in rows:
        tid = int(r["id"])
        d = _parse_iso_date(r.get("date"))
        aid = int(r["account_id"])
        sig = _signed_cashflow(r, acc_types.get(aid, ""))
        if d is None or sig is None:
            continue
        by_id[tid] = r
        parsed[tid] = (d, sig, aid)

    # Index by rounded absolute cent amount for fast O(N) candidate lookup
    by_cents: dict[int, list[int]] = {}
    for tid, (_, sig, _) in parsed.items():
        cents = int(round(abs(sig) * 100))
        by_cents.setdefault(cents, []).append(tid)

    focus_set = {int(i) for i in focus_ids} if focus_ids else None
    ordered_ids = (
        [tid for tid in parsed.keys() if tid in focus_set]
        if focus_set is not None
        else list(parsed.keys())
    )

    paired: set[int] = set()
    matches: list[tuple[int, int]] = []

    for tid in ordered_ids:
        if tid in paired or tid not in parsed:
            continue
        d_a, sig_a, aid_a = parsed[tid]
        cents = int(round(abs(sig_a) * 100))
        candidates: list[int] = []
        for cid in by_cents.get(cents, ()):
            if cid == tid or cid in paired:
                continue
            d_b, sig_b, aid_b = parsed[cid]
            if aid_b == aid_a:
                continue
            if abs(sig_a + sig_b) > 0.005:
                continue
            if abs((d_a - d_b).days) > day_window:
                continue
            candidates.append(cid)

        if not candidates:
            continue

        chosen: int | None = None
        if len(candidates) == 1:
            chosen = candidates[0]
        else:
            # Disambiguate using transfer/payment keywords; if still tied, leave unlinked
            kw_a = _keyword_score(by_id[tid])
            scored = sorted(
                ((_keyword_score(by_id[cid]) + kw_a, -abs((d_a - parsed[cid][0]).days), cid) for cid in candidates),
                key=lambda x: (x[0], x[1]),
                reverse=True,
            )
            top_kw = scored[0][0]
            # Must actually carry transfer/payment keyword signal to break a tie
            if top_kw > 0:
                best_kw_only = [s for s in scored if s[0] == top_kw]
                if len(best_kw_only) == 1:
                    chosen = best_kw_only[0][2]

        if chosen is not None:
            # Symmetric ambiguity guard: ensure `chosen` doesn't ALSO have multiple
            # equally ambiguous candidates pointing to it when we only had 1 candidate.
            if len(candidates) == 1:
                d_b, sig_b, aid_b = parsed[chosen]
                rev_cands = [
                    rid for rid in by_cents.get(cents, ())
                    if rid != chosen and rid not in paired
                    and parsed[rid][2] != aid_b
                    and abs(parsed[rid][1] + sig_b) <= 0.005
                    and abs((parsed[rid][0] - d_b).days) <= day_window
                ]
                if len(rev_cands) > 1:
                    kw_b = _keyword_score(by_id[chosen])
                    rev_scored = sorted(
                        ((_keyword_score(by_id[rid]) + kw_b, -abs((d_b - parsed[rid][0]).days), rid) for rid in rev_cands),
                        key=lambda x: (x[0], x[1]),
                        reverse=True,
                    )
                    top_rk = rev_scored[0][0]
                    best_rk = [s for s in rev_scored if s[0] == top_rk]
                    if top_rk == 0 or len(best_rk) > 1 or best_rk[0][2] != tid:
                        continue
            paired.add(tid)
            paired.add(chosen)
            matches.append((tid, chosen))

    for id_a, id_b in matches:
        conn.execute(
            "UPDATE transactions SET is_transfer = 1, linked_transaction_id = ? WHERE id = ?",
            (id_b, id_a),
        )
        conn.execute(
            "UPDATE transactions SET is_transfer = 1, linked_transaction_id = ? WHERE id = ?",
            (id_a, id_b),
        )

    if matches:
        conn.commit()

    return {
        "matched_pairs": len(matches),
        "pairs": [{"id_a": a, "id_b": b} for a, b in matches],
    }


def link_transactions(conn: sqlite3.Connection, id_a: int, id_b: int) -> dict[str, Any]:
    """Manually pair two distinct transactions as a transfer."""
    a, b = int(id_a), int(id_b)
    if a == b:
        return {"ok": False, "error": "Cannot link a transaction to itself."}
    ra = conn.execute("SELECT id, linked_transaction_id FROM transactions WHERE id = ?", (a,)).fetchone()
    rb = conn.execute("SELECT id, linked_transaction_id FROM transactions WHERE id = ?", (b,)).fetchone()
    if not ra or not rb:
        return {"ok": False, "error": "One or both transactions were not found."}

    # Cleanly unlink any prior counterparts first
    for old_id in (ra["linked_transaction_id"], rb["linked_transaction_id"]):
        if old_id is not None and int(old_id) not in (a, b):
            conn.execute(
                "UPDATE transactions SET is_transfer = 0, linked_transaction_id = NULL WHERE id = ?",
                (int(old_id),),
            )

    conn.execute("UPDATE transactions SET is_transfer = 1, linked_transaction_id = ? WHERE id = ?", (b, a))
    conn.execute("UPDATE transactions SET is_transfer = 1, linked_transaction_id = ? WHERE id = ?", (a, b))
    conn.commit()
    return {"ok": True, "id_a": a, "id_b": b}


def unlink_transaction(conn: sqlite3.Connection, tx_id: int) -> dict[str, Any]:
    """Unlink a transaction (and its counterpart) so both count normally again."""
    tid = int(tx_id)
    row = conn.execute("SELECT id, linked_transaction_id FROM transactions WHERE id = ?", (tid,)).fetchone()
    if not row:
        return {"ok": False, "error": "Transaction not found."}
    other = row["linked_transaction_id"]
    conn.execute("UPDATE transactions SET is_transfer = 0, linked_transaction_id = NULL WHERE id = ?", (tid,))
    if other is not None:
        conn.execute(
            "UPDATE transactions SET is_transfer = 0, linked_transaction_id = NULL WHERE id = ?",
            (int(other),),
        )
    conn.commit()
    return {"ok": True, "unlinked_ids": [tid] + ([int(other)] if other is not None else [])}


def find_link_candidates(conn: sqlite3.Connection, tx_id: int, day_window: int = 10) -> list[dict[str, Any]]:
    """Return candidate transactions in other accounts for manual transfer linking."""
    row = conn.execute(
        """SELECT id, date, account_id, description, merchant, category, type, amount
           FROM transactions WHERE id = ?""",
        (int(tx_id),),
    ).fetchone()
    if not row:
        return []
    src = dict(row)
    d_src = _parse_iso_date(src.get("date"))
    amt_src = abs(float(src.get("amount") or 0.0))
    aid_src = src.get("account_id")
    acc_types = _load_account_types(conn)
    sig_src = _signed_cashflow(src, acc_types.get(int(aid_src), "")) if aid_src is not None else None

    cands = [
        dict(r)
        for r in conn.execute(
            """SELECT t.id, t.date, t.account_id, a.name AS account_name, a.type AS account_type,
                      t.description, t.merchant, t.category, t.type, t.amount, t.is_transfer
               FROM transactions t
               LEFT JOIN accounts a ON t.account_id = a.id
               WHERE t.id != ?
                 AND COALESCE(t.is_transfer, 0) = 0
                 AND t.linked_transaction_id IS NULL
                 AND (? IS NULL OR t.account_id != ?)
               ORDER BY t.date DESC, t.id DESC
               LIMIT 250""",
            (int(tx_id), aid_src, aid_src),
        ).fetchall()
    ]

    scored: list[tuple[int, dict[str, Any]]] = []
    for c in cands:
        amt_c = abs(float(c.get("amount") or 0.0))
        d_c = _parse_iso_date(c.get("date"))
        day_diff = abs((d_src - d_c).days) if (d_src and d_c) else 999
        same_amt = abs(amt_c - amt_src) < 0.005
        if not same_amt and day_diff > day_window:
            continue
        sig_c = _signed_cashflow(c, str(c.get("account_type") or ""))
        opp_sign = bool(sig_src is not None and sig_c is not None and abs(sig_src + sig_c) < 0.005)
        score = (100 if same_amt else 0) + (50 if opp_sign else 0) + max(0, 20 - day_diff * 2) + _keyword_score(c) * 10
        c["day_diff"] = day_diff if day_diff < 999 else None
        c["exact_match"] = bool(same_amt and opp_sign and day_diff <= 4)
        scored.append((score, c))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:25]]
