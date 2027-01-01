"""Pure-stdlib `.xlsx` budget importer matching `Budget - Copy.xlsx` and generic budget sheets.

Zero third-party dependencies (`zipfile` + `xml.etree.ElementTree`).
Supports:
- Exact `Budget - Copy.xlsx` structure (`Settings`, `Budget Planning` 2025-2035 Jan-Dec matrix,
  optional `Budget Tracking` transaction ledger)
- Blank templates (placeholder rows like "Enter Income Category..." are cleanly ignored)
- Generic single-sheet `.xlsx` budgets (`Category`, `Budget`/`Target`/`Monthly`, optional `Type`/`Section` or `Jan`..`Dec`)
- Read-only preview before saving anything to SQLite
"""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import re
import sqlite3
import statistics
import xml.etree.ElementTree as ET
import zipfile
from typing import Any

MAX_XLSX_BYTES = 15 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
MAX_ZIP_ENTRIES = 400

_NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
_MONTH_MAP = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9, "oct": 10,
    "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_PLACEHOLDER_RE = re.compile(r"^enter\s+.*category|^category\s*\d*$|^placeholder", re.IGNORECASE)
_COL_REF_RE = re.compile(r"^([A-Z]+)(\d+)$")


def _col_to_idx(col: str) -> int:
    n = 0
    for ch in col.upper():
        n = n * 26 + (ord(ch) - 64)
    return n


def _excel_serial_to_date(val: Any) -> dt.date | None:
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    if num < 20000 or num > 80000:
        return None
    try:
        return dt.date(1899, 12, 30) + dt.timedelta(days=int(round(num)))
    except OverflowError:
        return None


def _parse_num(val: Any) -> float | None:
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace(",", "").replace("$", "")
    if not s or s == "-":
        return None
    neg = s.startswith("(") and s.endswith(")")
    if neg:
        s = s[1:-1].strip()
    try:
        f = float(s)
        return -abs(f) if neg else f
    except ValueError:
        return None


def _parse_date_any(val: Any) -> str:
    if val is None or val == "":
        return ""
    s = str(val).strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s[:10]):
        return s[:10]
    serial = _excel_serial_to_date(s)
    if serial:
        return serial.isoformat()
    for fmt in ("%m/%d/%Y", "%m/%d/%y", "%d.%m.%Y", "%Y/%m/%d"):
        try:
            return dt.datetime.strptime(s[:10], fmt).date().isoformat()
        except ValueError:
            continue
    return ""


def _read_workbook_sheets(raw_bytes: bytes) -> dict[str, dict[tuple[int, int], Any]]:
    """Parse `.xlsx` bytes into `{sheet_name: {(row_1idx, col_1idx): value}}`."""
    if len(raw_bytes) > MAX_XLSX_BYTES:
        raise ValueError("Excel file is too large (max 15 MB).")
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
    except zipfile.BadZipFile as exc:
        raise ValueError("File is not a valid .xlsx Excel workbook.") from exc

    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_ZIP_ENTRIES:
            raise ValueError("Workbook has too many internal parts.")
        total_uncomp = sum(i.file_size for i in infos)
        if total_uncomp > MAX_UNCOMPRESSED_BYTES:
            raise ValueError("Workbook expands beyond safe size limit.")
        names = set(zf.namelist())
        if "xl/workbook.xml" not in names or "xl/_rels/workbook.xml.rels" not in names:
            raise ValueError("Missing required Excel workbook metadata.")

        shared: list[str] = []
        if "xl/sharedStrings.xml" in names:
            sroot = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sroot.findall("m:si", _NS):
                shared.append("".join(t.text or "" for t in si.findall(".//m:t", _NS)))

        wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
        rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
        rel_map = {el.attrib["Id"]: el.attrib["Target"] for el in rels_root if "Id" in el.attrib and "Target" in el.attrib}

        sheets: dict[str, dict[tuple[int, int], Any]] = {}
        for sh in wb_root.findall(".//m:sheet", _NS):
            sname = sh.attrib.get("name") or ""
            rid = sh.attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id") or ""
            target = rel_map.get(rid, "")
            if not target:
                continue
            path = target.lstrip("/")
            if not path.startswith("xl/"):
                path = f"xl/{path}"
            if path not in names:
                continue
            root = ET.fromstring(zf.read(path))
            grid: dict[tuple[int, int], Any] = {}
            for row in root.findall(".//m:sheetData/m:row", _NS):
                for c in row.findall("m:c", _NS):
                    ref = c.attrib.get("r") or ""
                    m = _COL_REF_RE.match(ref)
                    if not m:
                        continue
                    ci = _col_to_idx(m.group(1))
                    ri = int(m.group(2))
                    ctype = c.attrib.get("t") or ""
                    v_el = c.find("m:v", _NS)
                    is_el = c.find("m:is", _NS)
                    val: Any = None
                    if ctype == "s" and v_el is not None and v_el.text is not None:
                        idx = int(v_el.text)
                        val = shared[idx] if 0 <= idx < len(shared) else ""
                    elif ctype == "inlineStr" and is_el is not None:
                        val = "".join(t.text or "" for t in is_el.findall(".//m:t", _NS))
                    elif ctype == "b" and v_el is not None:
                        val = v_el.text == "1"
                    elif v_el is not None and v_el.text is not None:
                        val = v_el.text
                    if val is not None and str(val).strip() != "":
                        grid[(ri, ci)] = val
            sheets[sname] = grid
        return sheets


def _find_sheet(sheets: dict[str, dict[tuple[int, int], Any]], candidates: tuple[str, ...]) -> tuple[str, dict[tuple[int, int], Any]] | tuple[None, None]:
    lower_map = {k.strip().lower(): k for k in sheets}
    for c in candidates:
        if c in lower_map:
            name = lower_map[c]
            return name, sheets[name]
    for c in candidates:
        for lk, orig in lower_map.items():
            if c in lk:
                return orig, sheets[orig]
    return None, None


def _parse_settings_sheet(grid: dict[tuple[int, int], Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    max_r = max((r for r, _ in grid), default=0)
    for r in range(1, max_r + 1):
        row_items = [(c, str(grid[(r, c)]).strip()) for c in range(1, 10) if (r, c) in grid]
        for idx, (c, txt) in enumerate(row_items):
            tl = txt.lower()
            nxt = row_items[idx + 1][1] if idx + 1 < len(row_items) else ""
            if "starting year" in tl and nxt:
                yr = _parse_num(nxt)
                if yr and 2000 <= int(yr) <= 2100:
                    out["budget_starting_year"] = str(int(yr))
            elif "shift late income" in tl and nxt:
                out["budget_shift_late_income"] = "true" if nxt.lower() in ("active", "yes", "true", "on", "1") else "false"
            elif "starting on day" in tl and nxt:
                d = _parse_num(nxt)
                if d and 1 <= int(d) <= 28:
                    out["budget_shift_late_income_day"] = str(int(d))
            elif "savings rate as %" in tl and nxt:
                out["budget_savings_rate_mode"] = "allocated" if "allocated to savings" in nxt.lower() else "unspent"
    return out


def _map_section_label(label: str) -> str | None:
    ll = label.strip().lower()
    if ll in ("income", "expected income", "incomes"):
        return "income"
    if ll in ("fixed expenses", "fixed", "bills", "bills & fixed"):
        return "fixed_expense"
    if ll in ("variable expenses", "variable", "spending"):
        return "variable_expense"
    if ll in ("expenses", "expense"):
        return "variable_expense"
    if ll in ("debt", "debts", "debt payments", "loans"):
        return "debt"
    if ll in ("savings", "saving", "goals", "savings & goals"):
        return "savings"
    return None


def _parse_planning_sheet(grid: dict[tuple[int, int], Any], fixed_cat_names: set[str], debt_cat_names: set[str]) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse `Budget Planning` multi-year Jan-Dec matrix into `budget_lines` candidates."""
    warnings: list[str] = []
    if not grid:
        return [], warnings

    max_r = max(r for r, _ in grid)
    max_c = max(c for _, c in grid)

    # Locate label column (typically col C = 3) and section header rows
    section_rows: list[tuple[int, int, str]] = []  # (row, label_col, section)
    for r in range(1, max_r + 1):
        for c in range(1, min(6, max_c + 1)):
            v = grid.get((r, c))
            if isinstance(v, str):
                sec = _map_section_label(v)
                if sec:
                    # Prefer rows that also have dates/months/budget columns to the right
                    has_right = any((r, cc) in grid for cc in range(c + 1, min(max_c + 1, c + 15)))
                    if has_right:
                        section_rows.append((r, c, sec))
                        break

    if not section_rows:
        return [], warnings

    label_col = section_rows[0][1]
    # Build column -> YYYY-MM map by inspecting date cells on section header rows + month header rows
    col_ym: dict[int, str] = {}
    hdr_row = section_rows[0][0]
    for c in range(label_col + 1, max_c + 1):
        v = grid.get((hdr_row, c))
        if v is None:
            continue
        dt_val = _excel_serial_to_date(v)
        if dt_val:
            col_ym[c] = f"{dt_val.year:04d}-{dt_val.month:02d}"

    if not col_ym:
        # Fallback: detect Jan..Dec row above first section header + year row above it
        cur_year = dt.date.today().year
        for r in range(max(1, hdr_row - 4), hdr_row + 1):
            for c in range(label_col + 1, max_c + 1):
                sv = str(grid.get((r, c)) or "").strip().lower()
                if sv in _MONTH_MAP:
                    yr_above = _parse_num(grid.get((r - 1, c)))
                    if yr_above and 2000 <= int(yr_above) <= 2100:
                        cur_year = int(yr_above)
                    col_ym[c] = f"{cur_year:04d}-{_MONTH_MAP[sv]:02d}"

    lines: list[dict[str, Any]] = []
    skipped_placeholders = 0
    for idx, (sr, sc, section) in enumerate(section_rows):
        end_r = section_rows[idx + 1][0] - 1 if idx + 1 < len(section_rows) else max_r
        for r in range(sr + 1, end_r + 1):
            raw_label = str(grid.get((r, sc)) or "").strip()
            if not raw_label:
                continue
            if raw_label.lower() in ("total", "totals", "subtotal"):
                break
            if _PLACEHOLDER_RE.match(raw_label):
                skipped_placeholders += 1
                continue
            overrides: dict[str, float] = {}
            for c, ym in col_ym.items():
                nv = _parse_num(grid.get((r, c)))
                if nv is not None and abs(nv) > 0:
                    overrides[ym] = round(abs(nv), 2)
            # Determine default monthly target (median of non-zero entries)
            vals = list(overrides.values())
            default_amt = round(float(statistics.median(vals)), 2) if vals else 0.0
            sparse_overrides = {ym: amt for ym, amt in overrides.items() if abs(amt - default_amt) >= 0.01}
            if default_amt == 0.0 and not sparse_overrides:
                # Skip completely empty rows unless user wrote a real category name
                pass
            eff_section = section
            if section == "variable_expense":
                low = raw_label.lower()
                if low in debt_cat_names:
                    eff_section = "debt"
                elif low in fixed_cat_names:
                    eff_section = "fixed_expense"
            lines.append({
                "name": raw_label[:80],
                "category": raw_label[:80],
                "section": eff_section,
                "monthly_target": default_amt,
                "month_overrides": sparse_overrides,
                "sample_months": len(overrides),
            })

    if skipped_placeholders and not lines:
        warnings.append(
            f"This workbook looks like a blank template ({skipped_placeholders} placeholder rows found, no filled-in categories or amounts yet). Fill in categories/amounts in Excel or add them right inside Budget & Goals."
        )
    elif skipped_placeholders:
        warnings.append(f"Skipped {skipped_placeholders} empty placeholder row(s).")
    return lines, warnings


def _parse_tracking_sheet(grid: dict[tuple[int, int], Any]) -> list[dict[str, Any]]:
    """Parse optional `Budget Tracking` ledger table rows."""
    if not grid:
        return []
    max_r = max(r for r, _ in grid)
    max_c = max(c for _, c in grid)
    hdr_row = None
    cols: dict[str, int] = {}
    for r in range(1, min(30, max_r + 1)):
        found: dict[str, int] = {}
        for c in range(1, min(20, max_c + 1)):
            v = str(grid.get((r, c)) or "").strip().lower()
            if v in ("date", "type", "category", "amount", "details", "description"):
                found[v] = c
        if "date" in found and "amount" in found and ("category" in found or "type" in found):
            hdr_row = r
            cols = found
            break
    if hdr_row is None:
        return []
    txns: list[dict[str, Any]] = []
    for r in range(hdr_row + 1, max_r + 1):
        d_iso = _parse_date_any(grid.get((r, cols["date"])))
        amt = _parse_num(grid.get((r, cols["amount"])))
        if not d_iso or amt is None or amt == 0:
            continue
        raw_type = str(grid.get((r, cols.get("type", 0))) or "").strip().lower()
        cat = str(grid.get((r, cols.get("category", 0))) or "Other").strip()
        det = str(grid.get((r, cols.get("details", cols.get("description", 0)))) or cat).strip()
        if "income" in raw_type:
            tx_type = "income"
        elif "sav" in raw_type:
            tx_type = "transfer"
        else:
            tx_type = "expense"
        txns.append({
            "date": d_iso,
            "type": tx_type,
            "category": cat[:80] or "Other",
            "amount": round(abs(amt), 2),
            "description": det[:160] or cat[:80],
        })
    return txns


def _parse_generic_sheet(grid: dict[tuple[int, int], Any], fixed_cat_names: set[str], debt_cat_names: set[str]) -> list[dict[str, Any]]:
    """Fallback parser for a simple flat Excel budget table (`Category | Monthly | Type`)."""
    if not grid:
        return []
    max_r = max(r for r, _ in grid)
    max_c = max(c for _, c in grid)
    hdr_r = None
    col_cat = col_amt = col_type = None
    month_cols: dict[int, int] = {}
    for r in range(1, min(20, max_r + 1)):
        c_cat = c_amt = c_type = None
        m_cols: dict[int, int] = {}
        for c in range(1, min(20, max_c + 1)):
            v = str(grid.get((r, c)) or "").strip().lower()
            if not v:
                continue
            if v in ("category", "name", "item", "budget item", "description"):
                c_cat = c
            elif v in ("budget", "target", "monthly", "monthly target", "amount", "estimate", "limit", "planned"):
                c_amt = c
            elif v in ("type", "section", "group"):
                c_type = c
            elif v in _MONTH_MAP:
                m_cols[c] = _MONTH_MAP[v]
        if c_cat and (c_amt or m_cols):
            hdr_r, col_cat, col_amt, col_type, month_cols = r, c_cat, c_amt, c_type, m_cols
            break
    if hdr_r is None or col_cat is None:
        return []
    yr = dt.date.today().year
    lines: list[dict[str, Any]] = []
    for r in range(hdr_r + 1, max_r + 1):
        name = str(grid.get((r, col_cat)) or "").strip()
        if not name or name.lower() in ("total", "totals", "subtotal") or _PLACEHOLDER_RE.match(name):
            continue
        raw_t = str(grid.get((r, col_type)) or "").strip() if col_type else ""
        sec = _map_section_label(raw_t) or (
            "debt" if name.lower() in debt_cat_names else ("fixed_expense" if name.lower() in fixed_cat_names else "variable_expense")
        )
        overrides: dict[str, float] = {}
        if month_cols:
            for c, mn in month_cols.items():
                nv = _parse_num(grid.get((r, c)))
                if nv is not None and abs(nv) > 0:
                    overrides[f"{yr:04d}-{mn:02d}"] = round(abs(nv), 2)
        base_amt = _parse_num(grid.get((r, col_amt))) if col_amt else None
        if base_amt is None and overrides:
            base_amt = float(statistics.median(list(overrides.values())))
        amt = round(abs(base_amt or 0.0), 2)
        sparse = {ym: v for ym, v in overrides.items() if abs(v - amt) >= 0.01}
        lines.append({
            "name": name[:80],
            "category": name[:80],
            "section": sec,
            "monthly_target": amt,
            "month_overrides": sparse,
            "sample_months": len(overrides),
        })
    return lines


def preview_xlsx_import(conn: sqlite3.Connection, raw_bytes: bytes, filename: str = "budget.xlsx") -> dict[str, Any]:
    """Parse an `.xlsx` budget file and return a structured preview without modifying the DB."""
    sheets = _read_workbook_sheets(raw_bytes)
    cat_rows = [dict(r) for r in conn.execute("SELECT name, cat_group, is_fixed FROM categories").fetchall()]
    cat_map = {str(r["name"]).strip().lower(): r["name"] for r in cat_rows}
    fixed_names = {str(r["name"]).strip().lower() for r in cat_rows if int(r.get("is_fixed") or 0) == 1 or r.get("cat_group") == "bills"}
    debt_names = {str(r["name"]).strip().lower() for r in cat_rows if r.get("cat_group") == "debt"}

    settings_name, settings_grid = _find_sheet(sheets, ("settings",))
    plan_name, plan_grid = _find_sheet(sheets, ("budget planning", "planning", "budget plan"))
    track_name, track_grid = _find_sheet(sheets, ("budget tracking", "tracking", "transactions"))

    settings_detected = _parse_settings_sheet(settings_grid) if settings_grid else {}
    warnings: list[str] = []
    lines: list[dict[str, Any]] = []
    format_detected = "generic"

    if plan_grid:
        format_detected = "budget_template_v1"
        lines, plan_warnings = _parse_planning_sheet(plan_grid, fixed_names, debt_names)
        warnings.extend(plan_warnings)
    else:
        for sname, sgrid in sheets.items():
            cand = _parse_generic_sheet(sgrid, fixed_names, debt_names)
            if cand:
                plan_name = sname
                lines = cand
                break
        if not lines:
            warnings.append("No budget categories or targets were found in the workbook.")

    txns = _parse_tracking_sheet(track_grid) if track_grid else []

    matched_existing = 0
    new_categories: list[str] = []
    for ln in lines:
        low = ln["category"].strip().lower()
        if low in cat_map:
            ln["category"] = cat_map[low]
            ln["category_exists"] = True
            matched_existing += 1
        else:
            ln["category_exists"] = False
            if ln["category"] not in new_categories:
                new_categories.append(ln["category"])

    return {
        "ok": True,
        "filename": filename,
        "format": format_detected,
        "sheets_found": list(sheets.keys()),
        "settings_sheet": settings_name or "",
        "planning_sheet": plan_name or "",
        "tracking_sheet": track_name or "",
        "settings": settings_detected,
        "lines": lines,
        "transactions": txns[:500],
        "transaction_count": len(txns),
        "matched_categories": matched_existing,
        "new_categories": new_categories,
        "warnings": warnings,
    }


def commit_xlsx_import(conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    """Commit a previewed `.xlsx` budget import into `settings`, `categories`, `budget_lines`, and optional `transactions`."""
    apply_settings = bool(payload.get("apply_settings", True))
    import_txns = bool(payload.get("import_transactions", False))
    lines = payload.get("lines") or []
    settings_in = payload.get("settings") or {}
    txns_in = payload.get("transactions") or []

    allowed_settings = {
        "budget_starting_year",
        "budget_shift_late_income",
        "budget_shift_late_income_day",
        "budget_savings_rate_mode",
    }
    settings_saved = 0
    if apply_settings and isinstance(settings_in, dict):
        for k, v in settings_in.items():
            if k in allowed_settings and v not in (None, ""):
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (k, str(v)),
                )
                settings_saved += 1

    valid_sections = {"income", "fixed_expense", "variable_expense", "debt", "savings"}
    cat_group_for_sec = {
        "income": ("income", 0),
        "fixed_expense": ("bills", 1),
        "variable_expense": ("spending", 0),
        "debt": ("debt", 1),
        "savings": ("savings", 0),
    }

    lines_created = 0
    lines_updated = 0
    for idx, ln in enumerate(lines):
        name = str(ln.get("name") or "").strip()[:80]
        if not name:
            continue
        sec = str(ln.get("section") or "variable_expense").strip().lower()
        if sec not in valid_sections:
            sec = "variable_expense"
        cat = str(ln.get("category") or name).strip()[:80]
        tgt = max(0.0, round(float(ln.get("monthly_target") or 0.0), 2))
        overrides = ln.get("month_overrides") if isinstance(ln.get("month_overrides"), dict) else {}
        clean_ov = {
            str(k)[:7]: max(0.0, round(float(v), 2))
            for k, v in overrides.items()
            if re.fullmatch(r"\d{4}-\d{2}", str(k)[:7]) and _parse_num(v) is not None
        }
        cg, is_fix = cat_group_for_sec[sec]
        conn.execute(
            "INSERT OR IGNORE INTO categories (name, icon, color_hex, cat_group, is_fixed, is_system) VALUES (?, '🏷', '#3b82f6', ?, ?, 0)",
            (cat, cg, is_fix),
        )
        ex = conn.execute(
            "SELECT id, month_overrides_json FROM budget_lines WHERE LOWER(name)=LOWER(?) AND section=?",
            (name, sec),
        ).fetchone()
        if ex:
            merged_ov: dict[str, float] = {}
            try:
                merged_ov = json.loads(ex["month_overrides_json"] or "{}")
            except Exception:
                merged_ov = {}
            merged_ov.update(clean_ov)
            conn.execute(
                "UPDATE budget_lines SET category=?, monthly_target=?, month_overrides_json=?, is_active=1, updated_at=datetime('now') WHERE id=?",
                (cat, tgt, json.dumps(merged_ov, separators=(",", ":")), int(ex["id"])),
            )
            lines_updated += 1
        else:
            conn.execute(
                """INSERT INTO budget_lines (name, section, category, monthly_target, month_overrides_json, is_active, sort_order)
                   VALUES (?, ?, ?, ?, ?, 1, ?)""",
                (name, sec, cat, tgt, json.dumps(clean_ov, separators=(",", ":")), (idx + 1) * 10),
            )
            lines_created += 1

    tx_imported = 0
    if import_txns and isinstance(txns_in, list):
        for t in txns_in:
            d = _parse_date_any(t.get("date"))
            amt = _parse_num(t.get("amount"))
            if not d or not amt:
                continue
            tx_type = str(t.get("type") or "expense").lower()
            if tx_type not in ("income", "expense", "transfer"):
                tx_type = "expense"
            cat = str(t.get("category") or "Other").strip()[:80]
            desc = str(t.get("description") or cat).strip()[:160]
            h = hashlib.sha256(f"xlsx|{d}|{tx_type}|{cat}|{abs(amt):.2f}|{desc}".encode("utf-8")).hexdigest()[:32]
            cur = conn.execute(
                """INSERT OR IGNORE INTO transactions
                   (date, description, merchant, category, type, amount, source, status, is_transfer, import_hash, manual_override)
                   VALUES (?, ?, ?, ?, ?, ?, 'xlsx', 'cleared', ?, ?, 0)""",
                (d, desc, desc[:64], cat, tx_type, round(abs(amt), 2), 1 if tx_type == "transfer" else 0, h),
            )
            tx_imported += int(cur.rowcount or 0)

    conn.commit()
    return {
        "ok": True,
        "settings_saved": settings_saved,
        "lines_created": lines_created,
        "lines_updated": lines_updated,
        "transactions_imported": tx_imported,
    }
