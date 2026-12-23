"""Smart CSV / JSON statement importer for 401(k) holdings & contributions.

Auto-detects header rows & common column names from Fidelity, Vanguard, Schwab,
Empower, Principal, and generic exports. Zero external dependencies.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import re
from typing import Any


def _clean_num(val: Any) -> float:
    if val is None or val == "":
        return 0.0
    s = str(val).strip()
    neg = s.startswith("(") and s.endswith(")")
    s = re.sub(r"[^0-9.\-]", "", s)
    if not s or s in ("-", ".", "-."):
        return 0.0
    try:
        n = float(s)
        return -abs(n) if neg else n
    except ValueError:
        return 0.0


def _clean_date(val: Any) -> str:
    s = str(val or "").strip()
    if not s:
        return dt.date.today().isoformat()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%Y/%m/%d", "%b %d, %Y", "%B %d, %Y"):
        try:
            return dt.datetime.strptime(s[:16], fmt).date().isoformat()
        except ValueError:
            pass
    m = re.search(r"(\d{4}-\d{2}-\d{2})", s)
    if m:
        return m.group(1)
    m2 = re.search(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", s)
    if m2:
        mm, dd, yy = int(m2.group(1)), int(m2.group(2)), int(m2.group(3))
        if yy < 100:
            yy += 2000
        try:
            return dt.date(yy, mm, dd).isoformat()
        except ValueError:
            pass
    return dt.date.today().isoformat()


def _infer_asset_class(name: str, ticker: str) -> str:
    hay = f"{ticker} {name}".lower()
    if any(k in hay for k in ("target", "freedom", "retire", "lifepath", "205", "206", "204")):
        return "Target Date"
    if any(k in hay for k in ("bond", "fixed income", "treasury", "agg", "bnd", "vbtsx", "fxnax")):
        return "Bonds"
    if any(k in hay for k in ("intl", "international", "total world", "foreign", "ex-us", "vxus", "vtiax", "fspsx", "emerging")):
        return "International"
    if any(k in hay for k in ("money market", "stable value", "cash", "settlement", "spaxx", "vmfxx")):
        return "Cash / Stable"
    if any(k in hay for k in ("reit", "real estate", "vnq")):
        return "Real Estate"
    return "US Equity"


def _find_header_idx(rows: list[list[str]]) -> int:
    keywords = ("symbol", "ticker", "fund", "investment", "shares", "quantity", "balance", "market value", "date", "pre-tax", "pretax", "roth", "match", "contribution", "expense")
    best_i, best_score = 0, -1
    for i, r in enumerate(rows[:15]):
        non_empty = [c.strip().lower() for c in r if c and c.strip()]
        if len(non_empty) < 2:
            continue
        score = sum(1 for c in non_empty if any(k in c for k in keywords))
        if score > best_score:
            best_score = score
            best_i = i
    return best_i


def _pick_col(headers: list[str], candidates: tuple[str, ...]) -> int | None:
    low = [h.strip().lower() for h in headers]
    for cand in candidates:
        for idx, h in enumerate(low):
            if h == cand:
                return idx
    for cand in candidates:
        for idx, h in enumerate(low):
            if cand in h:
                return idx
    return None


def parse_401k_import(raw_text: str, force_kind: str = "auto") -> dict[str, Any]:
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("Paste or upload CSV/JSON 401(k) data first.")

    # JSON support
    if text.startswith("{") or text.startswith("["):
        try:
            obj = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON format: {exc.msg}") from exc
        items = obj if isinstance(obj, list) else (obj.get("holdings") or obj.get("contributions") or obj.get("rows") or [])
        if not isinstance(items, list):
            raise ValueError("JSON must be an array or contain 'holdings'/'contributions'.")
        kind = force_kind
        if kind == "auto":
            sample = items[0] if items and isinstance(items[0], dict) else {}
            if any(k in sample for k in ("employee_pretax", "employee_roth", "employer_match", "pretax")):
                kind = "contributions"
            else:
                kind = "holdings"
        rows_out = []
        for it in items:
            if not isinstance(it, dict):
                continue
            if kind == "holdings":
                tkr = str(it.get("ticker") or it.get("symbol") or "FUND").strip().upper()[:24]
                nm = str(it.get("name") or it.get("description") or tkr).strip()[:96]
                sh = _clean_num(it.get("shares") or it.get("quantity"))
                pr = _clean_num(it.get("price"))
                bal = _clean_num(it.get("balance") or it.get("value") or (sh * pr))
                er = _clean_num(it.get("expense_ratio"))
                if bal <= 0 and sh <= 0:
                    continue
                rows_out.append({
                    "ticker": tkr,
                    "name": nm,
                    "asset_class": str(it.get("asset_class") or _infer_asset_class(nm, tkr)),
                    "shares": round(sh, 4),
                    "price": round(pr or (bal / sh if sh > 0 else 0), 4),
                    "balance": round(bal, 2),
                    "expense_ratio": round(er if er > 0 else 0.05, 4),
                    "target_pct": round(_clean_num(it.get("target_pct")), 2),
                })
            else:
                pt = _clean_num(it.get("employee_pretax") or it.get("pretax"))
                rt = _clean_num(it.get("employee_roth") or it.get("roth"))
                em = _clean_num(it.get("employer_match") or it.get("match"))
                ps = _clean_num(it.get("employer_profit_share") or it.get("profit_share"))
                fe = _clean_num(it.get("fees"))
                if (pt + rt + em + ps) <= 0:
                    continue
                rows_out.append({
                    "date": _clean_date(it.get("date")),
                    "employee_pretax": round(pt, 2),
                    "employee_roth": round(rt, 2),
                    "employer_match": round(em, 2),
                    "employer_profit_share": round(ps, 2),
                    "fees": round(fe, 2),
                    "notes": str(it.get("notes") or "")[:120],
                })
        return {"ok": True, "kind": kind, "headers": [], "rows": rows_out, "count": len(rows_out)}

    # CSV parsing with auto-header detection
    reader = csv.reader(io.StringIO(text))
    all_rows = [r for r in reader if any((c or "").strip() for c in r)]
    if len(all_rows) < 2:
        raise ValueError("Need a header row and at least 1 data row.")
    hdr_idx = _find_header_idx(all_rows)
    headers = [c.strip() for c in all_rows[hdr_idx]]
    data_rows = all_rows[hdr_idx + 1 :]

    c_tkr = _pick_col(headers, ("symbol", "ticker", "fund code"))
    c_name = _pick_col(headers, ("description", "investment name", "fund name", "security name", "investment", "name", "fund"))
    c_sh = _pick_col(headers, ("shares", "quantity", "units"))
    c_pr = _pick_col(headers, ("last price", "price", "nav", "share price"))
    c_bal = _pick_col(headers, ("current value", "market value", "total value", "ending balance", "balance", "value"))
    c_er = _pick_col(headers, ("expense ratio", "net expense", "gross expense", "er"))

    c_date = _pick_col(headers, ("run date", "trade date", "contribution date", "pay date", "date"))
    c_pretax = _pick_col(headers, ("employee pre-tax", "pre-tax", "pretax", "traditional", "employee deferral", "employee contribution"))
    c_roth = _pick_col(headers, ("employee roth", "roth 401k", "roth"))
    c_match = _pick_col(headers, ("employer match", "company match", "match"))
    c_ps = _pick_col(headers, ("profit share", "profit sharing", "nonelective", "employer contribution"))
    c_fee = _pick_col(headers, ("fee", "fees", "admin fee", "recordkeeping"))

    kind = force_kind
    if kind == "auto":
        contrib_score = sum(x is not None for x in (c_pretax, c_roth, c_match, c_ps))
        hold_score = sum(x is not None for x in (c_tkr, c_sh, c_pr, c_er))
        kind = "contributions" if (contrib_score >= 2 or (contrib_score >= 1 and c_date is not None and hold_score < 2)) else "holdings"

    rows_out: list[dict[str, Any]] = []
    if kind == "holdings":
        for r in data_rows:
            def _g(idx): return r[idx].strip() if idx is not None and idx < len(r) else ""
            raw_tkr = _g(c_tkr)
            raw_nm = _g(c_name)
            if not raw_tkr and not raw_nm:
                continue
            low_chk = f"{raw_tkr} {raw_nm}".lower()
            if any(x in low_chk for x in ("total", "pending activity", "account total")):
                continue
            tkr = (raw_tkr or re.sub(r"[^A-Z0-9]", "", raw_nm.upper())[:8] or "FUND")[:24].upper()
            nm = (raw_nm or tkr)[:96]
            sh = _clean_num(_g(c_sh))
            pr = _clean_num(_g(c_pr))
            bal = _clean_num(_g(c_bal))
            if bal <= 0 and sh > 0 and pr > 0:
                bal = sh * pr
            if bal <= 0 and sh <= 0:
                continue
            er_raw = _g(c_er)
            er = _clean_num(er_raw)
            rows_out.append({
                "ticker": tkr,
                "name": nm,
                "asset_class": _infer_asset_class(nm, tkr),
                "shares": round(sh, 4),
                "price": round(pr or (bal / sh if sh > 0 else 0), 4),
                "balance": round(bal, 2),
                "expense_ratio": round(er if er > 0 else 0.05, 4),
                "target_pct": 0.0,
            })
    else:
        for r in data_rows:
            def _g(idx): return r[idx].strip() if idx is not None and idx < len(r) else ""
            pt = _clean_num(_g(c_pretax))
            rt = _clean_num(_g(c_roth))
            em = _clean_num(_g(c_match))
            ps = _clean_num(_g(c_ps))
            fe = _clean_num(_g(c_fee))
            if (pt + rt + em + ps) <= 0:
                continue
            rows_out.append({
                "date": _clean_date(_g(c_date)),
                "employee_pretax": round(pt, 2),
                "employee_roth": round(rt, 2),
                "employer_match": round(em, 2),
                "employer_profit_share": round(ps, 2),
                "fees": round(fe, 2),
                "notes": "Imported 401(k) CSV",
            })

    return {
        "ok": True,
        "kind": kind,
        "header_row_index": hdr_idx,
        "headers": headers,
        "rows": rows_out,
        "count": len(rows_out),
    }
