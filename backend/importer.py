"""CSV, TSV, JSON, and OFX/QFX transaction importer with auto-mapping, dedup, and rule-based categorization."""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import re
import sqlite3
from typing import Any

from .db import compute_import_hash

DATE_HEADERS = {"date", "transaction date", "trans date", "posting date", "post date", "posted", "time", "timestamp"}
DESC_HEADERS = {"description", "merchant", "name", "payee", "memo", "details", "narrative", "title"}
AMOUNT_HEADERS = {"amount", "amt", "value", "total", "transaction amount"}
DEBIT_HEADERS = {"debit", "withdrawal", "outflow", "charge", "spent"}
CREDIT_HEADERS = {"credit", "deposit", "inflow", "payment received"}
CAT_HEADERS = {"category", "type", "group", "tag"}
STATUS_HEADERS = {"status", "state", "cleared"}


def _norm_header(h: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", " ", (h or "").lower()).strip()


def parse_date_flex(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return dt.date.today().isoformat()
    # OFX format YYYYMMDD...
    m = re.match(r"^(\d{4})(\d{2})(\d{2})", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%Y/%m/%d", "%d/%m/%Y", "%b %d, %Y", "%B %d, %Y", "%m-%d-%Y"):
        try:
            return dt.datetime.strptime(s[:20].strip(), fmt).date().isoformat()
        except ValueError:
            continue
    return dt.date.today().isoformat()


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
    s = s.replace("$", "").replace(",", "").replace(" ", "")
    try:
        val = float(s)
        return -val if neg and val > 0 else val
    except ValueError:
        return 0.0


def load_rules(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute("SELECT * FROM category_rules ORDER BY priority DESC, id ASC").fetchall()]


def apply_rules(description: str, rules: list[dict[str, Any]], fallback_cat: str = "", default_type: str = "expense") -> tuple[str, str, int]:
    low = (description or "").lower()
    for r in rules:
        pat = (r.get("pattern") or "").lower().strip()
        if pat and pat in low:
            cat = r["category"]
            tp = r.get("tx_type") or default_type
            ded = int(r.get("is_tax_deductible") or 0)
            return cat, tp, ded
    return (fallback_cat or ("Other Income" if default_type == "income" else "Other")), default_type, 0


def parse_ofx(content: str) -> list[dict[str, Any]]:
    """Lightweight OFX/QFX SGML/XML parser for <STMTTRN> blocks."""
    blocks = re.findall(r"<STMTTRN>(.*?)</STMTTRN>", content, flags=re.IGNORECASE | re.DOTALL)
    if not blocks:
        # Handle SGML OFX without closing tags
        parts = re.split(r"<STMTTRN>", content, flags=re.IGNORECASE)[1:]
        blocks = parts

    def _tag(block: str, name: str) -> str:
        m = re.search(rf"<{name}>([^<\r\n]+)", block, flags=re.IGNORECASE)
        return m.group(1).strip() if m else ""

    rows = []
    for b in blocks:
        raw_amt = parse_amount_flex(_tag(b, "TRNAMT"))
        raw_date = _tag(b, "DTPOSTED") or _tag(b, "DTUSER")
        name = _tag(b, "NAME")
        memo = _tag(b, "MEMO")
        desc = " — ".join([x for x in (name, memo) if x]) or _tag(b, "TRNTYPE") or "Imported transaction"
        rows.append(
            {
                "date": parse_date_flex(raw_date),
                "description": desc,
                "merchant": name or desc,
                "signed_amount": raw_amt,
                "raw_category": "",
                "status": "cleared",
            }
        )
    return rows


def detect_csv_mapping(headers: list[str]) -> dict[str, str]:
    mapping = {"date": "", "description": "", "amount": "", "debit": "", "credit": "", "category": "", "status": ""}
    for h in headers:
        nh = _norm_header(h)
        if not mapping["date"] and (nh in DATE_HEADERS or "date" in nh):
            mapping["date"] = h
        elif not mapping["description"] and (nh in DESC_HEADERS or any(x in nh for x in ("desc", "merch", "payee", "memo"))):
            mapping["description"] = h
        elif not mapping["debit"] and (nh in DEBIT_HEADERS or "debit" in nh or "withdraw" in nh):
            mapping["debit"] = h
        elif not mapping["credit"] and (nh in CREDIT_HEADERS or "credit" in nh or "deposit" in nh):
            mapping["credit"] = h
        elif not mapping["amount"] and (nh in AMOUNT_HEADERS or "amount" in nh):
            mapping["amount"] = h
        elif not mapping["category"] and (nh in CAT_HEADERS or "category" in nh):
            mapping["category"] = h
        elif not mapping["status"] and nh in STATUS_HEADERS:
            mapping["status"] = h
    return mapping


def extract_ofx_account_meta(content: str) -> dict[str, str]:
    """Read <ACCTID>, <ORG>, and <BANKID> from OFX/QFX files when present."""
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
    """Score existing accounts against OFX metadata, filename, and institution clues."""
    accs = [dict(r) for r in conn.execute("SELECT id, name, institution, type, mask FROM accounts WHERE is_active = 1").fetchall()]
    if not accs:
        return {"account_id": None, "account_name": "", "reason": "", "confidence": "none"}

    fname_low = (filename or "").lower()
    ofx_meta = extract_ofx_account_meta(content) if fmt == "ofx" else {"acct_id": "", "org": "", "bank_id": "", "acct_type": ""}
    acct_id_digits = re.sub(r"\D+", "", ofx_meta.get("acct_id") or "")
    org_low = (ofx_meta.get("org") or "").lower()
    sample_low = (content or "")[:2000].lower()

    best: tuple[int, dict[str, Any] | None, str] = (0, None, "")
    for a in accs:
        score = 0
        reasons: list[str] = []
        mask = re.sub(r"\D+", "", str(a.get("mask") or ""))
        name_low = (a.get("name") or "").lower().strip()
        inst_low = (a.get("institution") or "").lower().strip()

        # 1. Exact last-4 digits from OFX <ACCTID>
        if mask and len(mask) >= 3 and acct_id_digits and acct_id_digits.endswith(mask):
            score += 100
            reasons.append(f"OFX account ••{mask}")
        # 2. Last-4 digits in filename
        if mask and len(mask) >= 3 and mask in fname_low:
            score += 70
            reasons.append(f"filename ••{mask}")
        # 3. Institution match in OFX <ORG> or filename
        if inst_low and len(inst_low) >= 3:
            inst_tokens = [t for t in re.split(r"[^a-z0-9]+", inst_low) if len(t) >= 3]
            if org_low and (inst_low in org_low or any(t in org_low for t in inst_tokens)):
                score += 60
                reasons.append(f"OFX org '{ofx_meta['org']}'")
            if any(t in fname_low for t in inst_tokens if t not in ("local", "credit", "union", "bank", "auto", "the")):
                score += 45
                reasons.append(f"filename matches '{a['institution']}'")
        # 4. Account name tokens in filename
        if name_low:
            name_tokens = [t for t in re.split(r"[^a-z0-9]+", name_low) if len(t) >= 4]
            matched_tok = [t for t in name_tokens if t in fname_low and t not in ("main", "high", "pending", "other", "account", "card")]
            if matched_tok:
                score += 35
                reasons.append(f"filename matches '{matched_tok[0]}'")
        # 5. Known institution header fingerprint in Discover/Chase/etc. CSV
        if "discover" in inst_low and "trans. date" in sample_low and "post date" in sample_low and "category" in sample_low:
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


def preview_import(
    content: str,
    filename: str,
    conn: sqlite3.Connection,
    custom_mapping: dict[str, str] | None = None,
    invert_sign: bool = False,
) -> dict[str, Any]:
    ext = (filename.rsplit(".", 1)[-1] if "." in filename else "csv").lower()
    rules = load_rules(conn)
    headers: list[str] = []
    mapping: dict[str, str] = {}
    raw_rows: list[dict[str, Any]] = []
    fmt = "csv"

    if ext in ("ofx", "qfx"):
        fmt = "ofx"
        raw_rows = parse_ofx(content)
    elif ext == "json":
        fmt = "json"
        data = json.loads(content)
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
        dialect_delim = "\t" if fmt == "tsv" else ","
        try:
            sample = cleaned[:4096]
            sniff = csv.Sniffer().sniff(sample, delimiters=",\t;")
            dialect_delim = sniff.delimiter
        except Exception:
            pass
        reader = csv.DictReader(io.StringIO(cleaned), delimiter=dialect_delim)
        headers = list(reader.fieldnames or [])
        mapping = custom_mapping or detect_csv_mapping(headers)
        for row in reader:
            d_val = row.get(mapping.get("date", ""), "") if mapping.get("date") else ""
            desc_val = row.get(mapping.get("description", ""), "") if mapping.get("description") else ""
            cat_val = row.get(mapping.get("category", ""), "") if mapping.get("category") else ""
            stat_val = row.get(mapping.get("status", ""), "") if mapping.get("status") else "cleared"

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

            if not desc_val and not signed:
                continue

            raw_rows.append(
                {
                    "date": parse_date_flex(d_val),
                    "description": (desc_val or "Imported transaction").strip(),
                    "merchant": (desc_val or "").strip(),
                    "signed_amount": signed,
                    "raw_category": (cat_val or "").strip(),
                    "status": "pending" if "pend" in (stat_val or "").lower() else "cleared",
                }
            )

    parsed_rows = []
    for r in raw_rows:
        signed = -r["signed_amount"] if invert_sign else r["signed_amount"]
        default_type = "income" if signed >= 0 else "expense"
        cat, tx_type, is_ded = apply_rules(r["description"], rules, r.get("raw_category", ""), default_type)
        # Keep sign-driven direction unless rule explicitly says transfer/payment/investment
        if tx_type not in ("transfer", "payment", "investment"):
            tx_type = default_type
        parsed_rows.append(
            {
                "date": r["date"],
                "description": r["description"],
                "merchant": r.get("merchant") or r["description"],
                "amount": round(abs(signed), 2),
                "signed_amount": round(signed, 2),
                "type": tx_type,
                "category": cat,
                "status": r.get("status", "cleared"),
                "is_tax_deductible": is_ded,
            }
        )

    suggested = suggest_account_for_import(conn, filename, fmt, content)

    return {
        "filename": filename,
        "format": fmt,
        "headers": headers,
        "mapping": mapping,
        "suggested_account": suggested,
        "total_rows": len(parsed_rows),
        "rows": parsed_rows,
    }


def commit_import(
    conn: sqlite3.Connection,
    rows: list[dict[str, Any]],
    account_id: int | None,
    filename: str,
    fmt: str,
    skip_duplicates: bool = True,
) -> dict[str, Any]:
    imported = 0
    skipped = 0
    source_tag = f"{fmt}_import" if fmt in ("csv", "ofx", "json", "tsv") else "csv_import"

    for r in rows:
        date = parse_date_flex(str(r.get("date", "")))
        desc = str(r.get("description") or "Imported transaction").strip()
        merch = str(r.get("merchant") or desc).strip()
        amount = round(abs(parse_amount_flex(r.get("amount", 0))), 2)
        tx_type = str(r.get("type") or "expense")
        category = str(r.get("category") or "Other")
        status = str(r.get("status") or "cleared")
        is_ded = 1 if r.get("is_tax_deductible") else 0

        ihash = compute_import_hash(date, amount, desc, account_id)
        if skip_duplicates:
            exists = conn.execute("SELECT 1 FROM transactions WHERE import_hash = ?", (ihash,)).fetchone()
            if exists:
                skipped += 1
                continue
        else:
            # Make hash unique if user explicitly overrides duplicate skip
            ihash = f"{ihash}_{imported}_{skipped}"

        conn.execute(
            """INSERT INTO transactions (
                date, account_id, description, merchant, category, type, amount,
                source, status, is_tax_deductible, import_hash, is_demo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
            (date, account_id, desc, merch, category, tx_type, amount, source_tag, status, is_ded, ihash),
        )
        imported += 1

    conn.execute(
        "INSERT INTO import_logs (filename, format, imported_count, skipped_duplicates, account_id) VALUES (?, ?, ?, ?, ?)",
        (filename or "upload.csv", fmt or "csv", imported, skipped, account_id),
    )
    conn.commit()
    return {"imported": imported, "skipped_duplicates": skipped}
