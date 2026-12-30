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
from .plaid_rules import find_adoptable, is_product_unavailable, norm_inst, tx_content_key
from .plaid_sync import collapse_twin_plaid_rows, heal_plaid_links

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
    """Same real account listed by more than one connection: keep the best row, drop the copies.

    Uses the same rule the sync runs on its own (plaid_sync.collapse_twin_plaid_rows), but here twins that are linked
    to two different local accounts are folded too: the next step merges those accounts, so no history is lost.
    """
    res = collapse_twin_plaid_rows(conn, allow_linked_twins=True)
    return res["collapsed"], res["skipped"]


def _reset_consent_errors(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """An Item stuck in "error" only because it never had transactions consent (investments-only banks such as a
    brokerage) is healthy: clear the error and remember Plaid said no, so sync stops asking."""
    out: list[dict[str, Any]] = []
    for e in conn.execute("SELECT id, institution_name, last_error FROM plaid_enrollments WHERE status = 'error'").fetchall():
        if is_product_unavailable("", str(e["last_error"] or "")):
            conn.execute("UPDATE plaid_enrollments SET status = 'active', last_error = '', tx_supported = COALESCE(tx_supported, 0) WHERE id = ?", (int(e["id"]),))
            out.append({"id": int(e["id"]), "institution_name": e["institution_name"]})
    return out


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


_INV_TYPES = ("brokerage", "roth_ira", "traditional_ira", "401k", "crypto")
# "Cash dividend of $0.09 from ABC - DIVIDEND" and "... from ABC": the ticker follows "from", an optional " - NOTE" may trail
_SYMBOL_IN_TEXT = re.compile(r"\bfrom\s+([A-Za-z0-9.]{1,10})\b(?:\s+-\s+.*)?$")


def _orphan_symbol(row: Any) -> str:
    """The security a brokerage orphan is about: its merchant when that is a ticker, else "... from ABC" in the text."""
    m = str(row["merchant"] or "").strip().upper()
    if m and m != "BROKERAGE" and re.fullmatch(r"[A-Z0-9.\-]{1,10}", m):
        return m
    t = _SYMBOL_IN_TEXT.search(str(row["description"] or ""))
    return t.group(1).upper() if t else ""


def _rehome_orphans(conn: sqlite3.Connection, backup_dirs: list[Path]) -> dict[str, Any]:
    """Plaid rows whose account was deleted (account_id NULL). In order, for each one:
    1. its Plaid id is already on a live account -> it is a copy, drop it;
    2. an identical row (date, amount, type, text) sits on exactly one live account under another Plaid id -> a copy
       from an older connection, drop it (each live row cancels at most one orphan);
    3. an auto-backup shows which account owned it -> move it back;
    4. a brokerage row about a security that exactly one live investment account holds -> move it there;
    5. otherwise leave it and count it as unresolved. Nothing unknown is ever deleted.
    """
    out = {"found": 0, "duplicates_removed": 0, "content_duplicates_removed": 0, "rehomed": 0, "rehomed_by_holding": 0, "unresolved": 0,
           "ira_found": 0, "ira_duplicates_removed": 0, "ira_rehomed": 0, "by_account": {}}
    orphans = conn.execute(
        "SELECT id, external_id, source, date, amount, type, description, merchant FROM transactions WHERE account_id IS NULL AND source IN ('plaid', 'plaid_inv') AND COALESCE(external_id, '') != ''"
    ).fetchall()
    ira = [
        r for r in conn.execute("SELECT id, notes, date, amount FROM ira_contributions WHERE account_id IS NULL AND notes LIKE '%[plaid_inv:%'").fetchall()
        if _IRA_MARKER.search(str(r["notes"] or ""))
    ]
    out["found"], out["ira_found"] = len(orphans), len(ira)
    if not orphans and not ira:
        return out

    live_tx: dict[str, int] = {}
    buckets: dict[tuple, list[dict[str, Any]]] = {}
    for r in conn.execute("SELECT id, external_id, account_id, date, amount, type, description FROM transactions WHERE account_id IS NOT NULL AND external_id LIKE 'plaid%'").fetchall():
        live_tx.setdefault(str(r["external_id"]), int(r["account_id"]))
        buckets.setdefault(tx_content_key(dict(r)), []).append(dict(r))
    claimed: set[int] = set()

    ira_ext = {_IRA_MARKER.search(str(r["notes"])).group(1) for r in ira}  # type: ignore[union-attr]
    need = {str(o["external_id"]) for o in orphans if str(o["external_id"]) not in live_tx} | {e for e in ira_ext if e not in live_tx}
    idx = _index_backups(_backup_files(backup_dirs), need) if need else {}
    live = _live_accounts(conn)
    ext_target: dict[str, int] = dict(live_tx)
    seen: set[tuple[int, str]] = set()

    sym_accounts: dict[str, set[int]] = {}
    for r in conn.execute(
        f"""SELECT UPPER(h.symbol) AS s, h.account_id AS a FROM holdings h JOIN accounts x ON x.id = h.account_id
            WHERE COALESCE(x.is_active, 1) = 1 AND COALESCE(x.is_demo, 0) = 0 AND x.type IN ({','.join('?' * len(_INV_TYPES))})""",
        _INV_TYPES,
    ).fetchall():
        sym_accounts.setdefault(str(r["s"]), set()).add(int(r["a"]))

    def _target(ext: str) -> int | None:
        if ext in ext_target:
            return ext_target[ext]
        b = idx.get(ext)
        return _find_live(live, b["inst"], b["mask"], b["type"], b["name"]) if b else None

    def _copy_of_live(o: Any) -> int | None:
        """id of the live row this orphan duplicates, or None (also None when two different accounts both match: don't guess)."""
        bucket = [r for r in buckets.get(tx_content_key(dict(o)), []) if int(r["id"]) not in claimed and str(r["external_id"]) != str(o["external_id"])]
        if len({int(r["account_id"]) for r in bucket}) != 1:
            return None
        return find_adoptable(dict(o), bucket, claimed)

    names = {int(a["id"]): a["name"] for a in live}

    def _count(tgt: int) -> None:
        label = f"{names.get(tgt, tgt)} (#{tgt})"
        out["by_account"][label] = out["by_account"].get(label, 0) + 1

    for o in orphans:
        ext = str(o["external_id"])
        if ext in live_tx:
            conn.execute("DELETE FROM transactions WHERE id = ?", (o["id"],))
            out["duplicates_removed"] += 1
            continue
        twin = _copy_of_live(o)
        if twin is not None:
            claimed.add(int(twin))
            conn.execute("DELETE FROM transactions WHERE id = ?", (o["id"],))
            out["content_duplicates_removed"] += 1
            continue
        tgt = _target(ext)
        by_holding = False
        if tgt is None and str(o["source"]) == "plaid_inv":
            owners = sym_accounts.get(_orphan_symbol(o), set())
            if len(owners) == 1:
                tgt, by_holding = next(iter(owners)), True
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
        out["rehomed_by_holding"] += 1 if by_holding else 0
        _count(tgt)

    ira_live: list[dict[str, Any]] = []
    for lr in conn.execute("SELECT id, notes, date, amount, account_id FROM ira_contributions WHERE account_id IS NOT NULL AND notes LIKE '%[plaid_inv:%'").fetchall():
        mk = _IRA_MARKER.search(str(lr["notes"] or ""))
        if mk:
            ira_live.append({"id": lr["id"], "external_id": mk.group(1), "date": lr["date"], "amount": lr["amount"], "type": "", "description": "", "account_id": lr["account_id"]})
    ira_claimed: set[int] = set()
    for r in ira:
        marker = _IRA_MARKER.search(str(r["notes"])).group(1)  # type: ignore[union-attr]
        if conn.execute("SELECT 1 FROM ira_contributions WHERE account_id IS NOT NULL AND notes LIKE ? LIMIT 1", (f"%[{marker}]%",)).fetchone():
            conn.execute("DELETE FROM ira_contributions WHERE id = ?", (r["id"],))
            out["ira_duplicates_removed"] += 1
            continue
        cand = [x for x in ira_live if x["id"] not in ira_claimed]
        twin = find_adoptable({"external_id": marker, "date": r["date"], "amount": r["amount"], "type": "", "description": ""}, cand, ira_claimed)
        if twin is not None and len({x["account_id"] for x in cand if tx_content_key(x) == tx_content_key({"date": r["date"], "amount": r["amount"]})}) == 1:
            ira_claimed.add(twin)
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
        collapsed, skipped_rows = _collapse_duplicate_plaid_rows(conn)
        before_null = {int(r["id"]): r["name"] for r in conn.execute("SELECT id, name FROM plaid_accounts WHERE local_account_id IS NULL").fetchall()}
        healed = heal_plaid_links(conn)
        relinked = []
        for pid, nm in before_null.items():
            r = conn.execute(
                "SELECT pa.local_account_id, a.name AS local_name FROM plaid_accounts pa LEFT JOIN accounts a ON a.id = pa.local_account_id WHERE pa.id = ?", (pid,)
            ).fetchone()
            if r and r["local_account_id"] is not None:
                relinked.append({"plaid_account": nm, "local_account_id": int(r["local_account_id"]), "local_name": r["local_name"]})
        merged, skipped = _merge_duplicate_accounts(conn)
        skipped = skipped_rows + skipped
        statuses = _reset_consent_errors(conn)
        orphans = _rehome_orphans(conn, dirs)
        removable = _removable_enrollments(conn)
        result = {
            "ok": True,
            "dry_run": dry_run,
            "relinked": relinked,
            "dangling_cleared": healed["dangling_cleared"],
            "masks_filled": healed.get("masks") or [],
            "collapsed_connections": collapsed,
            "merged_accounts": merged,
            "skipped": skipped,
            "connections_reset": statuses,
            "orphans": orphans,
            "removable_enrollments": removable,
            "backup_file": backup_file,
        }
        result["nothing_to_do"] = not (
            relinked or healed["dangling_cleared"] or result["masks_filled"] or collapsed or merged or statuses
            or orphans["found"] or orphans["ira_found"] or removable
        )
        if dry_run:
            conn.rollback()
        else:
            conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise
