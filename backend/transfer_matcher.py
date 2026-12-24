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


LOAN_PAYMENT_KEYWORDS = (
    "LOAN",
    "AUTO",
    "CAR ",
    "VEHICLE",
    "FINANCE",
    "FINANCIAL",
    "PAYMENT",
    "AUTOPAY",
    "ONLINE PMT",
    "PMT",
    "MORTGAGE",
    "STUDENT",
    "NAVIENT",
    "NELNET",
    "MOHELA",
    "SOFI",
    "AFFIRM",
    "KLARNA",
    "AFTERPAY",
    "SEZZLE",
    "DEBT",
)


def _loan_match_score(tx: dict[str, Any], loan: dict[str, Any]) -> int:
    hay = f"{tx.get('description') or ''} {tx.get('merchant') or ''} {tx.get('category') or ''}".upper()
    score = 0
    for kw in LOAN_PAYMENT_KEYWORDS:
        if kw in hay:
            score += 1
    # Boost strongly when loan's own name or institution words appear in the transaction
    for src in (loan.get("name") or "", loan.get("institution") or ""):
        for w in str(src).upper().replace("-", " ").replace("_", " ").split():
            if len(w) >= 3 and w not in ("THE", "AND", "FOR", "MY", "LOAN", "BANK", "CARD", "AUTO"):
                if w in hay:
                    score += 3
    return score


def _near_due_day(tx_date: dt.date, loan: dict[str, Any], window: int = 7) -> bool:
    nd = _parse_iso_date(loan.get("next_due_date"))
    if nd is not None:
        return abs((tx_date - nd).days) <= window
    raw_dd = loan.get("due_day")
    try:
        dd = int(raw_dd) if raw_dd is not None and str(raw_dd).strip() != "" else 0
    except (TypeError, ValueError):
        dd = 0
    if 1 <= dd <= 31:
        # Check distance to due_day in current, previous, and next month (handles month-end wrap)
        for delta_m in (-1, 0, 1):
            y = tx_date.year + (tx_date.month - 1 + delta_m) // 12
            m = (tx_date.month - 1 + delta_m) % 12 + 1
            # Clamp day (e.g. due_day 31 in Feb -> 28/29)
            if m == 2:
                max_d = 29 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 28
            elif m in (4, 6, 9, 11):
                max_d = 30
            else:
                max_d = 31
            cand = dt.date(y, m, min(dd, max_d))
            if abs((tx_date - cand).days) <= window:
                return True
        return False
    return False


def match_loan_payments(
    conn: sqlite3.Connection,
    focus_ids: Iterable[int] | None = None,
    day_window: int = 7,
    require_enabled: bool = False,
) -> dict[str, Any]:
    """Experimental: auto-recognize unlinked bank outflows matching a loan/debt monthly_payment.

    Strictly opt-in via setting `exp_auto_loan_payment_enabled = 'true'` when
    `require_enabled=True`. Tags the matching deduction transaction with
    `type = 'payment'` and `to_account_id = loan.id` without modifying the
    loan's balance (safe when the loan itself is also synced via Plaid).
    """
    if require_enabled:
        srow = conn.execute("SELECT value FROM settings WHERE key = 'exp_auto_loan_payment_enabled'").fetchone()
        if not srow or str(srow["value"] or "").strip().lower() != "true":
            return {"enabled": False, "matched_payments": 0, "matches": []}

    loans = [
        dict(r)
        for r in conn.execute(
            """SELECT id, name, institution, type, monthly_payment, due_day, next_due_date
               FROM accounts
               WHERE COALESCE(is_active, 1) = 1
                 AND monthly_payment IS NOT NULL
                 AND monthly_payment > 0"""
        ).fetchall()
        if str(r["type"] or "").strip().lower() in LIABILITY_ACCOUNT_TYPES
    ]
    if not loans:
        return {"enabled": True, "matched_payments": 0, "matches": []}

    acc_types = _load_account_types(conn)
    tx_rows = [
        dict(r)
        for r in conn.execute(
            """SELECT id, date, account_id, to_account_id, description, merchant, category,
                      type, amount, notes, COALESCE(manual_override, 0) AS manual_override
               FROM transactions
               WHERE COALESCE(is_transfer, 0) = 0
                 AND linked_transaction_id IS NULL
                 AND to_account_id IS NULL
                 AND account_id IS NOT NULL
                 AND COALESCE(manual_override, 0) = 0
                 AND LOWER(type) IN ('expense', 'payment')
               ORDER BY date DESC, id DESC"""
        ).fetchall()
    ]
    focus_set = {int(i) for i in focus_ids} if focus_ids else None
    locked_ids: set[int] = set()
    try:
        for lr in conn.execute("SELECT record_id FROM record_locks WHERE table_name = 'transactions'").fetchall():
            locked_ids.add(int(lr[0]))
    except Exception:
        pass

    generic_cats = {"", "other", "uncategorized", "transfer", "general"}
    matches: list[dict[str, Any]] = []

    for tx in tx_rows:
        tid = int(tx["id"])
        if focus_set is not None and tid not in focus_set:
            continue
        if tid in locked_ids:
            continue
        aid = int(tx["account_id"])
        # Only match outflows leaving a funding/non-liability account (or different account than loan)
        tx_date = _parse_iso_date(tx.get("date"))
        if tx_date is None:
            continue
        amt = abs(float(tx.get("amount") or 0.0))
        if amt < 0.01:
            continue

        cands: list[tuple[int, int, dict[str, Any]]] = []
        for loan in loans:
            if int(loan["id"]) == aid:
                continue
            mp = float(loan["monthly_payment"] or 0.0)
            tol = max(0.05, mp * 0.005)
            if abs(amt - mp) > tol:
                continue
            kw_score = _loan_match_score(tx, loan)
            near_due = 1 if _near_due_day(tx_date, loan, window=day_window) else 0
            cands.append((kw_score, near_due, loan))

        if not cands:
            continue

        chosen_loan: dict[str, Any] | None = None
        if len(cands) == 1:
            kw_s, near_d, loan_only = cands[0]
            l_type = str(loan_only.get("type") or "").strip().lower()
            # Never auto-match a random utility/store bill to a loan without either
            # a payment/institution keyword OR proximity to the loan's due date.
            # Credit cards require keyword confirmation (cross-account transfers handle exact pairs).
            if l_type == "credit_card":
                if kw_s > 0:
                    chosen_loan = loan_only
            elif kw_s > 0 or near_d > 0:
                chosen_loan = loan_only
        else:
            cands.sort(key=lambda x: (x[0], x[1]), reverse=True)
            top_key = (cands[0][0], cands[0][1])
            best = [c for c in cands if (c[0], c[1]) == top_key]
            # Only break multi-loan ties when keyword/due-day gives a unique winner
            if len(best) == 1 and (top_key[0] > 0 or top_key[1] > 0):
                chosen_loan = best[0][2]

        if chosen_loan is None:
            continue

        loan_id = int(chosen_loan["id"])
        loan_name = str(chosen_loan["name"] or "Loan")
        tag = f"[Auto-matched payment → {loan_name}]"
        cur_notes = str(tx.get("notes") or "").strip()
        new_notes = cur_notes if tag in cur_notes else (f"{cur_notes} {tag}".strip() if cur_notes else tag)
        cur_cat = str(tx.get("category") or "").strip()
        new_cat = "Debt & Loan Payment" if cur_cat.lower() in generic_cats else cur_cat
        conn.execute(
            "UPDATE transactions SET type = 'payment', to_account_id = ?, category = ?, notes = ? WHERE id = ?",
            (loan_id, new_cat, new_notes, tid),
        )
        matches.append({
            "tx_id": tid,
            "date": str(tx.get("date") or ""),
            "merchant": str(tx.get("merchant") or tx.get("description") or ""),
            "amount": round(amt, 2),
            "loan_id": loan_id,
            "loan_name": loan_name,
        })

    if matches:
        conn.commit()

    return {"enabled": True, "matched_payments": len(matches), "matches": matches}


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
