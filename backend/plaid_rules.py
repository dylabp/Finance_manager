"""Pure Plaid rules shared (by parity test) with the phone: static/plaid_rules.js = window.LL_PLAIDRULES.

Keep this file and static/plaid_rules.js in step; tests/test_plaid_relink.py runs both on the same cases.
No database or network access here, only decisions:

* which Plaid products an Item may be asked for (no /transactions/sync on an investments-only Item),
* which Plaid errors mean "this Item simply doesn't have that product" (not a broken connection),
* how a freshly linked Plaid account is matched to an account we already know (re-link = update, not duplicate).
"""

from __future__ import annotations

import re
from typing import Any, Iterable

# Plaid answers these when an Item was linked without the product being called (e.g. Robinhood with
# products=["investments"] asked for /transactions/sync). They are NOT connection problems.
PRODUCT_UNAVAILABLE_CODES = frozenset({
    "PRODUCTS_NOT_SUPPORTED",
    "NO_AUTH_ACCOUNTS",
    "NO_TRANSACTION_ACCOUNTS",
    "NO_INVESTMENT_ACCOUNTS",
    "PRODUCT_NOT_READY",
    "PRODUCT_NOT_ENABLED",
    "INVALID_PRODUCT",
    "ADDITIONAL_CONSENT_REQUIRED",
})


def is_product_unavailable(code: str = "", message: str = "") -> bool:
    """True when Plaid says the Item lacks a product/consent (as opposed to needing a reconnect)."""
    if str(code or "").upper() in PRODUCT_UNAVAILABLE_CODES:
        return True
    # Seen in the wild: "client does not have user consent to access the PRODUCT_TRANSACTIONS product."
    return "user consent to access" in str(message or "").lower()


def _lower_set(values: Iterable[Any] | None) -> set[str]:
    return {str(v).strip().lower() for v in (values or []) if str(v).strip()}


def has_product(product: str, products: Iterable[Any] | None = None, consented: Iterable[Any] | None = None,
                tx_supported: Any = None) -> bool:
    """May we call this product's endpoints on the Item?

    products   = Item.products + Item.billed_products, consented = Item.consented_products.
    tx_supported 0 = Plaid already refused transactions for this Item.
    Nothing known yet (old rows) = True, so the first sync can try once and learn.
    """
    p = str(product or "").strip().lower()
    if p == "transactions" and tx_supported is not None and str(tx_supported) in ("0", "False", "false"):
        return False
    have = _lower_set(products) | _lower_set(consented)
    if not have:
        return True
    return p in have


def norm_inst(name: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(name or "").lower())


def same_institution(name_a: Any, id_a: Any, name_b: Any, id_b: Any) -> bool:
    ia, ib = str(id_a or "").strip(), str(id_b or "").strip()
    if ia and ib:
        return ia == ib
    na, nb = norm_inst(name_a), norm_inst(name_b)
    return bool(na) and na == nb


def local_type_for(p_type: Any, p_subtype: Any) -> str:
    """Plaid (type, subtype) -> LifeLedger account type (same table as the old _map_plaid_local_type)."""
    t = str(p_type or "").lower()
    st = str(p_subtype or "").lower()
    if t == "credit" or "credit" in st:
        return "credit_card"
    if t == "loan":
        if "student" in st:
            return "student_loan"
        if "auto" in st:
            return "car_loan"
        if "mortgage" in st:
            return "mortgage"
        return "loan"
    if t == "investment":
        if "roth" in st and "401" not in st:
            return "roth_ira"
        if any(k in st for k in ("401k", "401(k)", "403b", "457b", "tsp", "pension", "retirement")):
            return "401k"
        if any(k in st for k in ("ira", "sep", "simple", "rollover", "keogh")):
            return "traditional_ira"
        if "crypto" in st:
            return "crypto"
        return "brokerage"
    if "savings" in st or "money market" in st or "cd" in st:
        return "savings"
    return "checking"


def _eq(a: Any, b: Any) -> bool:
    return str(a or "").strip().lower() == str(b or "").strip().lower()


def match_plaid_row(acc: dict[str, Any], inst_name: Any, inst_id: Any, rows: list[dict[str, Any]]) -> Any:
    """Find the existing plaid_accounts row a newly linked Plaid account really is.

    acc  = {account_id, persistent_account_id, name, type, subtype, mask}
    rows = [{key, account_id, persistent_account_id, name, type, subtype, mask, inst_name, inst_id}]
    Returns the row's `key`, or None when nothing (unambiguous) matches.
    Order: same account_id -> same persistent_account_id -> same institution + mask + type + subtype
    (+ name when several match or the mask is empty).
    """
    aid = str(acc.get("account_id") or "").strip()
    pid = str(acc.get("persistent_account_id") or "").strip()
    if aid:
        for r in rows:
            if str(r.get("account_id") or "").strip() == aid:
                return r["key"]
    if pid:
        hits = [r for r in rows if str(r.get("persistent_account_id") or "").strip() == pid]
        if len(hits) == 1:
            return hits[0]["key"]
    mask = str(acc.get("mask") or "").strip()
    cands = [
        r for r in rows
        if same_institution(inst_name, inst_id, r.get("inst_name"), r.get("inst_id"))
        and _eq(r.get("type"), acc.get("type")) and _eq(r.get("subtype"), acc.get("subtype"))
        and (_eq(r.get("mask"), mask) if mask else True)
    ]
    if len(cands) > 1 or (len(cands) == 1 and not mask):
        cands = [r for r in cands if _eq(r.get("name"), acc.get("name"))]
    return cands[0]["key"] if len(cands) == 1 else None


def match_local_account(pa: dict[str, Any], inst_name: Any, locals_: list[dict[str, Any]],
                        taken: Iterable[Any] | None = None) -> Any:
    """Find the existing LifeLedger account a Plaid account should link to instead of creating a new one.

    pa      = {name, type, subtype, mask}
    locals_ = [{id, name, institution, type, mask, is_active}]
    taken   = local ids already owned by another Plaid account.
    Needs same institution + same mapped type + same mask (name instead of mask when the mask is empty),
    and exactly one candidate. Returns the local id or None.
    """
    taken_set = {str(t) for t in (taken or [])}
    ltype = local_type_for(pa.get("type"), pa.get("subtype"))
    mask = str(pa.get("mask") or "").strip()
    name = str(pa.get("name") or "").strip()
    cands = [
        a for a in locals_
        if str(a.get("id")) not in taken_set
        and int(a.get("is_active") if a.get("is_active") is not None else 1) == 1
        and same_institution(inst_name, "", a.get("institution"), "")
        and _eq(a.get("type"), ltype)
        and (_eq(a.get("mask"), mask) if mask else True)
    ]

    def _named(a: dict[str, Any]) -> bool:
        an = str(a.get("name") or "").strip().lower()
        base = name.lower()
        return bool(base) and (an == base or an == f"{base} (••{mask})".lower())

    if len(cands) > 1 or (len(cands) == 1 and not mask):
        cands = [a for a in cands if _named(a)]
    return cands[0]["id"] if len(cands) == 1 else None
