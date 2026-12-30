"""One-click repair for Plaid damage that already happened (duplicate / unlinked / orphaned accounts).

Settings -> Bank Sync -> "Repair duplicates & unlinked accounts" runs this: a dry run first (the whole repair
is executed inside a transaction and rolled back, so the preview is exactly what Apply will do), then Apply
after an automatic backup. Nothing is deleted unless an identical copy is kept: transactions and IRA
contributions are matched by their Plaid id, holdings by symbol, snapshots by date.

Steps:
1. Re-link Plaid accounts that lost their local account (heal_plaid_links), then collapse redundant Plaid rows:
   the same real account listed by several connections (each re-link made another one). The row that owns the
   local account stays; empty unlinked copies go, and a connection left with no accounts is marked "replaced".
2. Merge duplicate local accounts (same bank + last four + type, one of them Plaid-linked): move every row
   that points at the duplicate onto the kept account, then remove the empty duplicate.
3. Re-home Plaid transactions / IRA contributions whose account was deleted (account_id NULL): drop the ones
   already stored on a live account, move the rest to the account they belonged to (looked up in the auto-backups).
4. List Plaid connections that are empty or replaced (removing one calls Plaid, so the user confirms that).
"""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from .db import DATA_DIR
from .locks import get_lock_info
from .plaid_rules import norm_inst
from .plaid_sync import heal_plaid_links

# Columns that point at accounts without a declared FOREIGN KEY.
_EXTRA_REFS = (
    ("four01k_contributions", "account_id"),
    ("import_logs", "account_id"),
    ("financial_plan_items", "linked_account_id"),
)
_IRA_MARKER = re.compile(r"\[(plaid_inv:[^\]]+)\]")


def _tables(conn: sqlite3.Connection) -> set[str]:
    return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}


def _cols(conn: sqlite3.Connection, table: str) -> set[str]:
    return {r[1] for r in conn.execute(f'PRAGMA table_info("{table}")').fetchall()}


def account_refs(conn: sqlite3.Connection) -> list[tuple[str, str]]:
    """Every (table, column) that holds an accounts.id, found from the schema so new tables are covered."""
    refs: list[tuple[str, str]] = []
    names = _tables(conn)
    for t in sorted(names):
        for fk in conn.execute(f'PRAGMA foreign_key_list("{t}")').fetchall():
            if fk["table"] == "accounts":
                refs.append((t, fk["from"]))
    for t, c in _EXTRA_REFS:
        if t in names and c in _cols(conn, t) and (t, c) not in refs:
            refs.append((t, c))
    return refs


def _live_accounts(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        dict(r) for r in conn.execute(
            "SELECT id, name, institution, type, mask, is_active FROM accounts WHERE COALESCE(is_demo, 0) = 0"
        ).fetchall()
    ]


def _find_live(live: list[dict[str, Any]], inst: Any, mask: Any, typ: Any, name: Any = "") -> int | None:
    """Unique active account with the same bank + last four + type (name breaks a tie)."""
    m = str(mask or "").strip()
    if not m:
        return None
    c = [
        a for a in live
        if int(a.get("is_active") if a.get("is_active") is not None else 1) == 1
        and norm_inst(a["institution"]) == norm_inst(inst) and norm_inst(inst)
        and str(a.get("mask") or "").strip() == m and str(a.get("type") or "") == str(typ or "")
    ]
    if len(c) > 1 and name:
        c = [a for a in c if str(a["name"]).strip().lower() == str(name).strip().lower()] or c
    return int(c[0]["id"]) if len(c) == 1 else None


# --------------------------------------------------------------------------- step 1b

def _collapse_duplicate_plaid_rows(conn: sqlite3.Connection) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Same real account listed by more than one connection: keep the linked row, drop the empty copies."""
    rows = conn.execute(
        """SELECT pa.id, pa.enrollment_id, pa.name, pa.type, pa.subtype, pa.last_four, pa.local_account_id,
                  e.institution_name, COALESCE(e.institution_id, '') AS inst_id
           FROM plaid_accounts pa JOIN plaid_enrollments e ON e.id = pa.enrollment_id
           WHERE e.status != 'replaced' ORDER BY pa.id"""
    ).fetchall()
    groups: dict[tuple[str, str, str, str, str], list[Any]] = {}
    for r in rows:
        if not str(r["last_four"] or "").strip():
            continue
        key = (norm_inst(r["institution_name"]), str(r["last_four"]).strip(), str(r["type"] or "").lower(), str(r["subtype"] or "").lower(), str(r["name"] or "").strip().lower())
        groups.setdefault(key, []).append(r)
    collapsed: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    touched: set[int] = set()
    for g in groups.values():
        if len(g) < 2:
            continue
        linked = [r for r in g if r["local_account_id"] is not None]
        if len(linked) > 1:
            skipped.append({"reason": "the same bank account is linked to two of your accounts; fix by hand", "ids": [int(r["id"]) for r in g], "name": g[0]["name"]})
            continue
        keeper = linked[0] if linked else g[-1]  # no link anywhere: keep the newest connection's row
        gone = [r for r in g if int(r["id"]) != int(keeper["id"])]
        for r in gone:
            conn.execute("DELETE FROM plaid_accounts WHERE id = ?", (int(r["id"]),))
            touched.add(int(r["enrollment_id"]))
        collapsed.append({"name": keeper["name"], "mask": keeper["last_four"], "institution": keeper["institution_name"],
                          "kept_enrollment": int(keeper["enrollment_id"]), "rows_removed": len(gone)})
    for eid in sorted(touched):
        if int(conn.execute("SELECT COUNT(*) FROM plaid_accounts WHERE enrollment_id = ?", (eid,)).fetchone()[0]) == 0:
            conn.execute(
                "UPDATE plaid_enrollments SET status = 'replaced', last_error = ? WHERE id = ?",
                ("Duplicate of another connection to the same bank. Disconnect it to free the Plaid slot.", eid),
            )
    return collapsed, skipped


# --------------------------------------------------------------------------- step 2

def _move_account_rows(conn: sqlite3.Connection, keep: int, dup: int, refs: list[tuple[str, str]]) -> dict[str, int]:
    moved: dict[str, int] = {}
    dropped = 0
    for table, col in refs:
        n_drop = 0
        if (table, col) == ("transactions", "account_id"):
            n_drop = conn.execute(
                """DELETE FROM transactions WHERE account_id = ? AND COALESCE(external_id, '') != ''
                   AND external_id IN (SELECT external_id FROM transactions WHERE account_id = ?)""",
                (dup, keep),
            ).rowcount
        elif table == "holdings":
            n_drop = conn.execute(
                """DELETE FROM holdings WHERE account_id = ? AND UPPER(symbol) IN
                   (SELECT UPPER(symbol) FROM holdings WHERE account_id = ?)""",
                (dup, keep),
            ).rowcount
        elif table == "balance_snapshots":
            n_drop = conn.execute(
                "DELETE FROM balance_snapshots WHERE account_id = ? AND date IN (SELECT date FROM balance_snapshots WHERE account_id = ?)",
                (dup, keep),
            ).rowcount
        elif table in ("plaid_accounts", "teller_accounts"):
            pass
        n = conn.execute(f'UPDATE "{table}" SET "{col}" = ? WHERE "{col}" = ?', (keep, dup)).rowcount
        if n:
            moved[f"{table}.{col}"] = n
        dropped += int(n_drop or 0)
    moved["_duplicates_dropped"] = dropped
    return moved


def _merge_duplicate_accounts(conn: sqlite3.Connection) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    linked = {int(r[0]) for r in conn.execute("SELECT local_account_id FROM plaid_accounts WHERE local_account_id IS NOT NULL").fetchall()}
    groups: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for a in _live_accounts(conn):
        if int(a["is_active"] if a["is_active"] is not None else 1) != 1 or not str(a.get("mask") or "").strip():
            continue
        groups.setdefault((norm_inst(a["institution"]), str(a["mask"]).strip(), str(a["type"] or "")), []).append(a)
    merged: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    refs = account_refs(conn)
    for (inst, mask, typ), accs in groups.items():
        if len(accs) < 2 or not inst:
            continue
        linked_accs = [a for a in accs if int(a["id"]) in linked]
        if not linked_accs:
            continue  # two manual accounts: not our business
        if len(linked_accs) > 1:
            skipped.append({"reason": "more than one of these is linked to Plaid; merge by hand", "ids": [int(a["id"]) for a in accs], "name": accs[0]["name"]})
            continue
        keep = linked_accs[0]
        for dup in accs:
            if int(dup["id"]) == int(keep["id"]):
                continue
            if get_lock_info(conn, "accounts", int(dup["id"])) or get_lock_info(conn, "accounts", int(keep["id"])):
                skipped.append({"reason": "locked account", "ids": [int(keep["id"]), int(dup["id"])], "name": dup["name"]})
                continue
            moved = _move_account_rows(conn, int(keep["id"]), int(dup["id"]), refs)
            conn.execute("DELETE FROM accounts WHERE id = ?", (int(dup["id"]),))
            merged.append({"kept_id": int(keep["id"]), "removed_id": int(dup["id"]), "name": dup["name"], "moved": moved})
    return merged, skipped


# --------------------------------------------------------------------------- step 3

def _backup_files(dirs: list[Path]) -> list[Path]:
    files: list[Path] = []
    for d in dirs:
        try:
            if d.is_dir():
                files += [p for p in d.glob("*.json") if p.is_file()]
        except OSError:
            continue
    return sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)


def _index_backups(files: list[Path], wanted: set[str]) -> dict[str, dict[str, Any]]:
    """ext_id -> {inst, mask, type, name} of the account that owned it, newest backup first."""
    found: dict[str, dict[str, Any]] = {}
    for f in files:
        if len(found) >= len(wanted):
            break
        try:
            tables = (json.loads(f.read_text(encoding="utf-8")) or {}).get("tables") or {}
        except Exception:
            continue
        accs = {a.get("id"): a for a in (tables.get("accounts") or []) if isinstance(a, dict)}
        for t in tables.get("transactions") or []:
            ext = str((t or {}).get("external_id") or "")
            if ext in wanted and ext not in found and t.get("account_id") in accs:
                a = accs[t["account_id"]]
                found[ext] = {"inst": a.get("institution"), "mask": a.get("mask"), "type": a.get("type"), "name": a.get("name")}
    return found


def _rehome_orphans(conn: sqlite3.Connection, backup_dirs: list[Path]) -> dict[str, Any]:
    out = {"found": 0, "duplicates_removed": 0, "rehomed": 0, "unresolved": 0, "ira_found": 0, "ira_duplicates_removed": 0, "ira_rehomed": 0, "by_account": {}}
    orphans = conn.execute(
        "SELECT id, external_id FROM transactions WHERE account_id IS NULL AND source IN ('plaid', 'plaid_inv') AND COALESCE(external_id, '') != ''"
    ).fetchall()
    ira = [
        r for r in conn.execute("SELECT id, notes FROM ira_contributions WHERE account_id IS NULL AND notes LIKE '%[plaid_inv:%'").fetchall()
        if _IRA_MARKER.search(str(r["notes"] or ""))
    ]
    out["found"], out["ira_found"] = len(orphans), len(ira)
    if not orphans and not ira:
        return out

    live_tx: dict[str, int] = {}
    for r in conn.execute("SELECT external_id, account_id FROM transactions WHERE account_id IS NOT NULL AND external_id LIKE 'plaid%'").fetchall():
        live_tx.setdefault(str(r["external_id"]), int(r["account_id"]))

    ira_ext = {_IRA_MARKER.search(str(r["notes"])).group(1) for r in ira}  # type: ignore[union-attr]
    need = {str(o["external_id"]) for o in orphans if str(o["external_id"]) not in live_tx} | {e for e in ira_ext if e not in live_tx}
    idx = _index_backups(_backup_files(backup_dirs), need) if need else {}
    live = _live_accounts(conn)
    ext_target: dict[str, int] = dict(live_tx)
    seen: set[tuple[int, str]] = set()

    def _target(ext: str) -> int | None:
        if ext in ext_target:
            return ext_target[ext]
        b = idx.get(ext)
        return _find_live(live, b["inst"], b["mask"], b["type"], b["name"]) if b else None

    names = {int(a["id"]): a["name"] for a in live}
    for o in orphans:
        ext = str(o["external_id"])
        if ext in live_tx:
            conn.execute("DELETE FROM transactions WHERE id = ?", (o["id"],))
            out["duplicates_removed"] += 1
            continue
        tgt = _target(ext)
        if tgt is None:
            out["unresolved"] += 1
            continue
        if (tgt, ext) in seen:
            conn.execute("DELETE FROM transactions WHERE id = ?", (o["id"],))
            out["duplicates_removed"] += 1
            continue
        seen.add((tgt, ext))
        ext_target[ext] = tgt
        conn.execute("UPDATE transactions SET account_id = ? WHERE id = ?", (tgt, o["id"]))
        out["rehomed"] += 1
        label = f"{names.get(tgt, tgt)} (#{tgt})"
        out["by_account"][label] = out["by_account"].get(label, 0) + 1

    for r in ira:
        marker = _IRA_MARKER.search(str(r["notes"])).group(1)  # type: ignore[union-attr]
        if conn.execute("SELECT 1 FROM ira_contributions WHERE account_id IS NOT NULL AND notes LIKE ? LIMIT 1", (f"%[{marker}]%",)).fetchone():
            conn.execute("DELETE FROM ira_contributions WHERE id = ?", (r["id"],))
            out["ira_duplicates_removed"] += 1
            continue
        tgt = _target(marker)
        if tgt is None:
            continue
        conn.execute("UPDATE ira_contributions SET account_id = ? WHERE id = ?", (tgt, r["id"]))
        out["ira_rehomed"] += 1
    return out


# --------------------------------------------------------------------------- step 4

def _removable_enrollments(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    out = []
    for e in conn.execute(
        """SELECT e.id, e.institution_name, e.status,
                  (SELECT COUNT(*) FROM plaid_accounts pa WHERE pa.enrollment_id = e.id) AS n
           FROM plaid_enrollments e ORDER BY e.id"""
    ).fetchall():
        if str(e["status"]) == "replaced":
            out.append({"id": int(e["id"]), "institution_name": e["institution_name"], "reason": "Replaced by a newer connection to the same bank."})
        elif int(e["n"]) == 0:
            out.append({"id": int(e["id"]), "institution_name": e["institution_name"], "reason": "Has no accounts (a leftover duplicate connection)."})
    return out


# --------------------------------------------------------------------------- entry point

def run_repair(conn: sqlite3.Connection, *, dry_run: bool = True, extra_backup_dir: str = "") -> dict[str, Any]:
    """Run the repair. dry_run=True changes nothing (executed then rolled back)."""
    dirs = [DATA_DIR / "backups"]
    if extra_backup_dir:
        dirs.append(Path(extra_backup_dir).expanduser())
    backup_file = ""
    if not dry_run:
        try:
            from .auto_backup import run_auto_backup
            backup_file = (run_auto_backup(reason="pre-plaid-repair", force=True) or {}).get("filename") or ""
        except Exception:
            backup_file = ""
    conn.rollback()  # start from a clean transaction so a dry run can roll back exactly our changes
    try:
        before_null = {int(r["id"]): r["name"] for r in conn.execute("SELECT id, name FROM plaid_accounts WHERE local_account_id IS NULL").fetchall()}
        healed = heal_plaid_links(conn)
        relinked = []
        for pid, nm in before_null.items():
            r = conn.execute(
                "SELECT pa.local_account_id, a.name AS local_name FROM plaid_accounts pa LEFT JOIN accounts a ON a.id = pa.local_account_id WHERE pa.id = ?", (pid,)
            ).fetchone()
            if r and r["local_account_id"] is not None:
                relinked.append({"plaid_account": nm, "local_account_id": int(r["local_account_id"]), "local_name": r["local_name"]})
        collapsed, skipped_rows = _collapse_duplicate_plaid_rows(conn)
        merged, skipped = _merge_duplicate_accounts(conn)
        skipped = skipped_rows + skipped
        orphans = _rehome_orphans(conn, dirs)
        removable = _removable_enrollments(conn)
        result = {
            "ok": True,
            "dry_run": dry_run,
            "relinked": relinked,
            "dangling_cleared": healed["dangling_cleared"],
            "collapsed_connections": collapsed,
            "merged_accounts": merged,
            "skipped": skipped,
            "orphans": orphans,
            "removable_enrollments": removable,
            "backup_file": backup_file,
        }
        result["nothing_to_do"] = not (
            relinked or healed["dangling_cleared"] or collapsed or merged or orphans["found"] or orphans["ira_found"] or removable
        )
        if dry_run:
            conn.rollback()
        else:
            conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise
