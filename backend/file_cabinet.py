"""Virtual File Cabinet backend helpers (drawers, files/scans metadata, blobs, double-encryption verifier).

Sync is strictly DISABLED by default (tables stay out of BACKUP_TABLES unless cabinet_sync_enabled="true").
When double encryption is enabled, blobs are encrypted client-side with WebCrypto AES-256-GCM before reaching SQLite.
Zero external dependencies (Python stdlib only).
"""

from __future__ import annotations

import hashlib
import sqlite3
from typing import Any

STARTER_DRAWERS: dict[str, dict[str, Any]] = {
    "home": {"name": "Home & Lease", "icon": "🏠", "color_hex": "#3b82f6", "description": "Leases, deeds, utilities, HOA & home docs", "is_locked_hint": 0},
    "taxes": {"name": "Taxes & IRS", "icon": "§", "color_hex": "#8b5cf6", "description": "W-2s, 1099s, returns & deductible receipts", "is_locked_hint": 1},
    "medical": {"name": "Medical & Rx", "icon": "🏥", "color_hex": "#ef4444", "description": "Insurance cards, lab results, EOBs & prescriptions", "is_locked_hint": 1},
    "auto": {"name": "Auto & Titles", "icon": "🚗", "color_hex": "#f59e0b", "description": "Titles, registrations, service scans & insurance", "is_locked_hint": 0},
    "receipts": {"name": "Receipts & Warranties", "icon": "🧾", "color_hex": "#10b981", "description": "Purchases, serials, manuals & warranty windows", "is_locked_hint": 0},
    "ids_legal": {"name": "IDs & Legal", "icon": "🪪", "color_hex": "#0f766e", "description": "Passports, birth certs, licenses & legal contracts", "is_locked_hint": 1},
    "school": {"name": "School & Certs", "icon": "🎓", "color_hex": "#06b6d4", "description": "Transcripts, syllabi, diplomas & certifications", "is_locked_hint": 0},
    "work": {"name": "Work & Paystubs", "icon": "💼", "color_hex": "#6366f1", "description": "Offer letters, paystub PDFs, reviews & HR docs", "is_locked_hint": 0},
    "insurance": {"name": "Insurance Policies", "icon": "🛡", "color_hex": "#ec4899", "description": "Auto, renters, health, dental & life policies", "is_locked_hint": 1},
    "misc": {"name": "Scans & Misc", "icon": "🗂", "color_hex": "#64748b", "description": "Quick scans, inbox papers & unsorted files", "is_locked_hint": 0},
}

VALID_DOC_TYPES = {
    "receipt", "warranty", "id_legal", "tax", "medical", "auto",
    "lease_home", "school", "work_paystub", "insurance", "scan", "note_doc", "other",
}

MAX_BLOB_B64_LEN = 12_000_000  # ~9 MB binary per file (safe for SQLite + JSON)


def get_cabinet_bundle(conn: sqlite3.Connection) -> dict[str, Any]:
    drawers = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM file_cabinet_drawers ORDER BY sort_order ASC, name ASC, id ASC"
        ).fetchall()
    ]
    items = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM file_cabinet_items ORDER BY is_starred DESC, COALESCE(NULLIF(doc_date,''), created_at) DESC, id DESC"
        ).fetchall()
    ]
    sec_row = conn.execute("SELECT * FROM file_cabinet_security WHERE id = 1").fetchone()
    security = dict(sec_row) if sec_row else {
        "id": 1, "double_enc_enabled": 0, "pass_salt": "", "pass_iters": 310000,
        "verify_iv": "", "verify_ct": "", "hint": "",
    }
    blob_bytes = 0
    try:
        r = conn.execute("SELECT COALESCE(SUM(LENGTH(data_base64)), 0) AS b FROM file_cabinet_blobs").fetchone()
        blob_bytes = int((r["b"] if r else 0) * 0.75)
    except Exception:
        blob_bytes = 0
    return {
        "drawers": drawers,
        "items": items,
        "security": security,
        "stats": {
            "drawer_count": len(drawers),
            "item_count": len(items),
            "encrypted_count": sum(1 for x in items if x.get("is_double_encrypted")),
            "starred_count": sum(1 for x in items if x.get("is_starred")),
            "blob_bytes": blob_bytes,
        },
        "starter_drawers": [{"key": k, **v} for k, v in STARTER_DRAWERS.items()],
    }


def seed_starter_drawers(conn: sqlite3.Connection, keys: list[str]) -> int:
    existing = {r["name"].strip().lower() for r in conn.execute("SELECT name FROM file_cabinet_drawers").fetchall()}
    added = 0
    for idx, key in enumerate(keys or []):
        tpl = STARTER_DRAWERS.get(str(key))
        if not tpl or tpl["name"].strip().lower() in existing:
            continue
        conn.execute(
            """INSERT INTO file_cabinet_drawers (name, icon, color_hex, description, is_locked_hint, sort_order)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (tpl["name"], tpl["icon"], tpl["color_hex"], tpl["description"], tpl["is_locked_hint"], idx),
        )
        existing.add(tpl["name"].strip().lower())
        added += 1
    conn.commit()
    return added


def upsert_drawer(conn: sqlite3.Connection, body: dict[str, Any]) -> dict[str, Any]:
    did = body.get("id")
    name = str(body.get("name") or "").strip()[:80]
    if not name:
        raise ValueError("Drawer name is required.")
    parent_id = body.get("parent_id")
    parent_id = int(parent_id) if parent_id not in (None, "", 0, "0") else None
    if did and parent_id == int(did):
        parent_id = None
    icon = str(body.get("icon") or "📁").strip()[:8] or "📁"
    color = str(body.get("color_hex") or "#3b82f6").strip()[:16]
    desc = str(body.get("description") or "").strip()[:240]
    locked_hint = 1 if body.get("is_locked_hint") in (1, True, "1", "true", "on") else 0
    sort_order = int(body.get("sort_order") or 0)
    if did:
        conn.execute(
            """UPDATE file_cabinet_drawers SET
                parent_id=?, name=?, icon=?, color_hex=?, description=?, is_locked_hint=?, sort_order=?, updated_at=datetime('now')
               WHERE id=?""",
            (parent_id, name, icon, color, desc, locked_hint, sort_order, int(did)),
        )
        new_id = int(did)
    else:
        cur = conn.execute(
            """INSERT INTO file_cabinet_drawers (parent_id, name, icon, color_hex, description, is_locked_hint, sort_order)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (parent_id, name, icon, color, desc, locked_hint, sort_order),
        )
        new_id = int(cur.lastrowid)
    conn.commit()
    return dict(conn.execute("SELECT * FROM file_cabinet_drawers WHERE id = ?", (new_id,)).fetchone())


def delete_drawer(conn: sqlite3.Connection, drawer_id: int) -> None:
    conn.execute("UPDATE file_cabinet_drawers SET parent_id = NULL WHERE parent_id = ?", (int(drawer_id),))
    conn.execute("UPDATE file_cabinet_items SET drawer_id = NULL WHERE drawer_id = ?", (int(drawer_id),))
    conn.execute("DELETE FROM file_cabinet_drawers WHERE id = ?", (int(drawer_id),))
    conn.commit()


def upsert_item(conn: sqlite3.Connection, body: dict[str, Any]) -> dict[str, Any]:
    iid = body.get("id")
    title = str(body.get("title") or "").strip()[:160]
    if not title:
        raise ValueError("Document title is required.")
    drawer_id = body.get("drawer_id")
    drawer_id = int(drawer_id) if drawer_id not in (None, "", 0, "0") else None
    doc_type = str(body.get("doc_type") or "scan").strip().lower()
    if doc_type not in VALID_DOC_TYPES:
        doc_type = "other"
    w_months = body.get("warranty_months")
    w_months = int(w_months) if w_months not in (None, "") else None
    tax_yr = body.get("tax_year")
    tax_yr = int(tax_yr) if tax_yr not in (None, "") else None
    size_bytes = max(0, int(body.get("size_bytes") or 0))
    is_enc = 1 if body.get("is_double_encrypted") in (1, True, "1", "true", "on") else 0
    blob_data = body.get("data_base64")
    has_new_blob = blob_data is not None and str(blob_data) != ""
    if has_new_blob and len(str(blob_data)) > MAX_BLOB_B64_LEN:
        raise ValueError("File exceeds max local cabinet size (~9 MB per file).")
    blob_sha = ""
    if has_new_blob:
        blob_sha = hashlib.sha256(str(blob_data).encode("utf-8")).hexdigest()[:32]

    if iid:
        prev = conn.execute("SELECT has_blob, blob_sha256, size_bytes FROM file_cabinet_items WHERE id = ?", (int(iid),)).fetchone()
        if not prev:
            raise ValueError("Cabinet item not found.")
        remove_blob = bool(body.get("remove_blob"))
        final_has_blob = 0 if remove_blob else (1 if has_new_blob else int(prev["has_blob"] or 0))
        final_sha = "" if remove_blob else (blob_sha if has_new_blob else str(prev["blob_sha256"] or ""))
        final_size = 0 if remove_blob else (size_bytes if has_new_blob else int(prev["size_bytes"] or 0))
        conn.execute(
            """UPDATE file_cabinet_items SET
                drawer_id=?, title=?, doc_type=?, filename=?, mime_type=?, size_bytes=?,
                is_double_encrypted=?, enc_iv=?, enc_salt=?, enc_iters=?, enc_alg=?,
                doc_date=?, expiry_date=?, issuer=?, reference_num=?, warranty_months=?, tax_year=?,
                tags=?, notes=?, is_starred=?, has_blob=?, blob_sha256=?, updated_at=datetime('now')
               WHERE id=?""",
            (
                drawer_id, title, doc_type,
                str(body.get("filename") or "").strip()[:180],
                str(body.get("mime_type") or "application/octet-stream").strip()[:100],
                final_size,
                is_enc,
                str(body.get("enc_iv") or "").strip()[:80],
                str(body.get("enc_salt") or "").strip()[:80],
                int(body.get("enc_iters") or 0),
                str(body.get("enc_alg") or "").strip()[:40],
                str(body.get("doc_date") or "").strip()[:10],
                str(body.get("expiry_date") or "").strip()[:10],
                str(body.get("issuer") or "").strip()[:120],
                str(body.get("reference_num") or "").strip()[:120],
                w_months, tax_yr,
                str(body.get("tags") or "").strip()[:300],
                str(body.get("notes") or "").strip()[:10000],
                1 if body.get("is_starred") in (1, True, "1", "true", "on") else 0,
                final_has_blob, final_sha,
                int(iid),
            ),
        )
        new_id = int(iid)
        if remove_blob:
            conn.execute("DELETE FROM file_cabinet_blobs WHERE item_id = ?", (new_id,))
    else:
        cur = conn.execute(
            """INSERT INTO file_cabinet_items (
                drawer_id, title, doc_type, filename, mime_type, size_bytes,
                is_double_encrypted, enc_iv, enc_salt, enc_iters, enc_alg,
                doc_date, expiry_date, issuer, reference_num, warranty_months, tax_year,
                tags, notes, is_starred, has_blob, blob_sha256
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                drawer_id, title, doc_type,
                str(body.get("filename") or "").strip()[:180],
                str(body.get("mime_type") or "application/octet-stream").strip()[:100],
                size_bytes if has_new_blob else 0,
                is_enc,
                str(body.get("enc_iv") or "").strip()[:80],
                str(body.get("enc_salt") or "").strip()[:80],
                int(body.get("enc_iters") or 0),
                str(body.get("enc_alg") or "").strip()[:40],
                str(body.get("doc_date") or "").strip()[:10],
                str(body.get("expiry_date") or "").strip()[:10],
                str(body.get("issuer") or "").strip()[:120],
                str(body.get("reference_num") or "").strip()[:120],
                w_months, tax_yr,
                str(body.get("tags") or "").strip()[:300],
                str(body.get("notes") or "").strip()[:10000],
                1 if body.get("is_starred") in (1, True, "1", "true", "on") else 0,
                1 if has_new_blob else 0,
                blob_sha,
            ),
        )
        new_id = int(cur.lastrowid)

    if has_new_blob:
        conn.execute(
            """INSERT INTO file_cabinet_blobs (item_id, data_base64, updated_at)
               VALUES (?, ?, datetime('now'))
               ON CONFLICT(item_id) DO UPDATE SET data_base64=excluded.data_base64, updated_at=datetime('now')""",
            (new_id, str(blob_data)),
        )
    conn.commit()
    return dict(conn.execute("SELECT * FROM file_cabinet_items WHERE id = ?", (new_id,)).fetchone())


def get_item_blob(conn: sqlite3.Connection, item_id: int) -> dict[str, Any]:
    it = conn.execute("SELECT * FROM file_cabinet_items WHERE id = ?", (int(item_id),)).fetchone()
    if not it:
        raise ValueError("Cabinet item not found.")
    bl = conn.execute("SELECT data_base64 FROM file_cabinet_blobs WHERE item_id = ?", (int(item_id),)).fetchone()
    return {"item": dict(it), "data_base64": (bl["data_base64"] if bl else "")}


def save_security_config(conn: sqlite3.Connection, body: dict[str, Any]) -> dict[str, Any]:
    enabled = 1 if body.get("double_enc_enabled") in (1, True, "1", "true", "on") else 0
    if not enabled:
        enc_cnt = int(conn.execute("SELECT COUNT(*) FROM file_cabinet_items WHERE COALESCE(is_double_encrypted, 0) = 1").fetchone()[0] or 0)
        if enc_cnt > 0 and body.get("force") not in (True, 1, "1", "true"):
            raise ValueError(f"Cannot disable double encryption while {enc_cnt} double-encrypted item(s) still exist. Decrypt or remove them first (or confirm force override).")
        conn.execute(
            """INSERT INTO file_cabinet_security (id, double_enc_enabled, pass_salt, pass_iters, verify_iv, verify_ct, hint, updated_at)
               VALUES (1, 0, '', 310000, '', '', '', datetime('now'))
               ON CONFLICT(id) DO UPDATE SET double_enc_enabled=0, pass_salt='', verify_iv='', verify_ct='', hint='', updated_at=datetime('now')"""
        )
    else:
        salt = str(body.get("pass_salt") or "").strip()
        viv = str(body.get("verify_iv") or "").strip()
        vct = str(body.get("verify_ct") or "").strip()
        if not salt or not viv or not vct:
            raise ValueError("Missing client-derived verifier fields for secondary passphrase.")
        iters = max(100000, min(600000, int(body.get("pass_iters") or 310000)))
        hint = str(body.get("hint") or "").strip()[:120]
        conn.execute(
            """INSERT INTO file_cabinet_security (id, double_enc_enabled, pass_salt, pass_iters, verify_iv, verify_ct, hint, updated_at)
               VALUES (1, 1, ?, ?, ?, ?, ?, datetime('now'))
               ON CONFLICT(id) DO UPDATE SET double_enc_enabled=1, pass_salt=excluded.pass_salt, pass_iters=excluded.pass_iters,
                 verify_iv=excluded.verify_iv, verify_ct=excluded.verify_ct, hint=excluded.hint, updated_at=datetime('now')""",
            (salt, iters, viv, vct, hint),
        )
    conn.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES ('cabinet_double_enc_enabled', ?)",
        ("true" if enabled else "false",),
    )
    conn.commit()
    return dict(conn.execute("SELECT * FROM file_cabinet_security WHERE id = 1").fetchone())
