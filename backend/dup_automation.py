"""Smart Detector duplicate automation.

Groups look-alike transactions into *clusters* and decides, row by row, which rows are the same purchase
recorded twice ("same"), which are genuinely separate purchases ("separate"), and which it cannot tell
("unsure"). Only "same" is ever acted on, and only when the user turned the automation on
(`exp_dup_auto_mode = auto`). Every automatic merge goes through `merge_transactions`, so the removed row is
stored whole in `transaction_merge_log` (tagged with the run id) and can be restored.

`classify_duplicate_clusters` is a pure function (no DB access) so it can be unit-tested and mirrored in
`static/dup_rules.js` for the mobile PWA. Keep both in step.

Key signal: every bank-synced row (Plaid/Teller) carries its own bank id (`external_id`). Two bank rows with
different ids that arrived in the same sync are charges the bank itself listed separately (e.g. five Google One
purchases in one day), so they are never merged.
"""

from __future__ import annotations

import datetime as dt
import json
import secrets
import sqlite3
from collections import defaultdict
from typing import Any, Callable

from .locks import get_lock_info
from .smart_detectors import (
    _fp,
    _load_dismissals,
    _norm_merchant,
    _parse_iso_date,
    auto_categorize_after_sync,
    merge_transactions,
    undo_merge,
)

BANK_SOURCES = {"plaid", "teller"}
CLUSTER_LOOKBACK_DAYS = 150     # how far back clusters are looked for
AUTO_WINDOW_DAYS = 60           # automatic merges only touch rows newer than this
AUTO_MAX_MERGES = 25            # per run; the rest stay queued
MAX_DAYS_BANK_PAIR = 2          # two bank rows further apart than this are not related
MAX_DAYS_MIXED_PAIR = 3         # a typed/imported row vs a bank row (bank dates often lag)
MAX_DAYS_RECORDED_PAIR = 2      # two non-bank rows (1 when they share a source)
SAME_SYNC_HOURS = 24            # bank rows saved within this gap came from the same sync
DUP_MODES = ("off", "review", "auto")

# Verdict priority when matching "same" edges one-to-one (lower goes first).
_PRIO_EXT, _PRIO_BANK = 0, 1


def _is_bank(tx: dict[str, Any]) -> bool:
    return str(tx.get("source") or "").lower() in BANK_SOURCES and bool(str(tx.get("external_id") or "").strip())


def _pending(tx: dict[str, Any]) -> bool:
    return str(tx.get("status") or "").lower() == "pending"


def _norm_desc(tx: dict[str, Any]) -> str:
    return " ".join(str(tx.get("description") or "").lower().split())


def _parse_ts(raw: Any) -> dt.datetime | None:
    s = str(raw or "").strip().replace("T", " ")[:19]
    try:
        return dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None


def _tid(tx: dict[str, Any]) -> int:
    return int(tx.get("id") or 0)


def _edge(a: dict[str, Any], b: dict[str, Any], verdict: str, code: str, reason: str, days: int,
          keep: dict[str, Any] | None = None, remove: dict[str, Any] | None = None, prio: int = 9) -> dict[str, Any]:
    return {
        "a": _tid(a), "b": _tid(b), "verdict": verdict, "code": code, "reason": reason, "days": days,
        "keep": _tid(keep) if keep else None, "remove": _tid(remove) if remove else None, "prio": prio,
    }


def _relate(a: dict[str, Any], b: dict[str, Any], ka: str, kb: str, da: dt.date, db: dt.date) -> dict[str, Any] | None:
    """Verdict for one pair of candidate rows (same account, type and amount), or None if they are unrelated."""
    days = abs((da - db).days)
    if ka and kb and ka != kb and ka not in kb and kb not in ka:
        return None  # clearly different shops
    ea, eb = str(a.get("external_id") or "").strip(), str(b.get("external_id") or "").strip()
    older, newer = (a, b) if _tid(a) <= _tid(b) else (b, a)
    if ea and ea == eb:
        return _edge(a, b, "same", "same_bank_id", "Both rows carry the same bank id, so this is one charge saved twice.",
                     days, keep=older, remove=newer, prio=_PRIO_EXT)
    pa, pb = _pending(a), _pending(b)
    if pa != pb:
        return None  # a pending charge that later posts is one purchase settling, not a double charge
    ba, bb = _is_bank(a), _is_bank(b)
    if ba and bb:
        if days > MAX_DAYS_BANK_PAIR:
            return None
        if pa and pb:
            return _edge(a, b, "unsure", "both_pending", "Both are still pending, so it is too early to tell.", days)
        ta, tb = _parse_ts(a.get("created_at")), _parse_ts(b.get("created_at"))
        if ta and tb and abs(ta - tb) <= dt.timedelta(hours=SAME_SYNC_HOURS):
            return _edge(a, b, "separate", "bank_separate",
                         "Your bank listed these as separate charges (each has its own bank id), so they are real repeat purchases.", days)
        return _edge(a, b, "unsure", "bank_resync",
                     "Both came from your bank but were saved at different times. That can happen when an account is re-linked.", days)
    if ba != bb:
        if days > MAX_DAYS_MIXED_PAIR:
            return None
        bank, other = (a, b) if ba else (b, a)
        if pa and pb:
            return _edge(a, b, "unsure", "both_pending", "Both are still pending, so it is too early to tell.", days)
        return _edge(a, b, "same", "recorded_vs_bank",
                     "One was typed in or imported and the other came from your bank, with the same amount and shop. It is the same purchase recorded twice.",
                     days, keep=bank, remove=other, prio=_PRIO_BANK)
    # Neither row came from the bank.
    same_src = str(a.get("source") or "manual") == str(b.get("source") or "manual")
    if days > (1 if same_src else MAX_DAYS_RECORDED_PAIR):
        return None
    ia, ib = a.get("import_log_id"), b.get("import_log_id")
    if ia and ib:
        if ia == ib:
            return _edge(a, b, "separate", "same_file",
                         "The same file lists both lines, so they are two real purchases.", days)
        if days == 0 and _norm_desc(a) == _norm_desc(b):
            # Not auto-merged: the importer already skips a re-imported line, so a repeat from a later file is just as
            # likely a real extra purchase (a longer, overlapping statement) as an accidental double import.
            return _edge(a, b, "unsure", "import_twice",
                         "The same line appears in two different imports. It could be the same statement imported twice, or another real purchase.",
                         days)
    return _edge(a, b, "unsure", "recorded_pair",
                 "Same shop and amount, but nothing shows whether it is one purchase or two (two coffees is possible). Check a receipt.", days)


def classify_duplicate_clusters(
    txns: list[dict[str, Any]],
    dismissed: set[tuple[str, str]],
    today: dt.date,
    *,
    protected: Callable[[dict[str, Any]], str] | None = None,
    lookback_days: int = CLUSTER_LOOKBACK_DAYS,
) -> list[dict[str, Any]]:
    """Return clusters of look-alike rows with a verdict per cluster. Pure: never touches the database.

    `protected(tx)` returns a short reason when a row must never be merged automatically (locked, linked, attached
    to a paystub...), or "" when it is free to merge.
    """
    cutoff = today - dt.timedelta(days=lookback_days)
    buckets: dict[tuple[Any, str, int], list[tuple[dt.date, dict[str, Any], str]]] = defaultdict(list)
    for tx in txns:
        if tx.get("is_transfer"):
            continue
        d = _parse_iso_date(tx.get("date"))
        if not d or d < cutoff:
            continue
        cents = int(round(abs(float(tx.get("amount") or 0)) * 100))
        if cents <= 0:
            continue
        key, _ = _norm_merchant(tx)
        buckets[(tx.get("account_id"), str(tx.get("type") or "expense").lower(), cents)].append((d, tx, key))

    by_id: dict[int, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []
    for entries in buckets.values():
        if len(entries) < 2:
            continue
        entries.sort(key=lambda e: (e[0], _tid(e[1])))
        for i in range(len(entries)):
            d1, t1, k1 = entries[i]
            for j in range(i + 1, len(entries)):
                d2, t2, k2 = entries[j]
                if (d2 - d1).days > MAX_DAYS_MIXED_PAIR:
                    break
                if _tid(t1) == _tid(t2):
                    continue
                lo, hi = sorted((_tid(t1), _tid(t2)))
                if ("duplicate", _fp("duplicate", lo, hi)) in dismissed:
                    continue  # the user already said "these are different" (or undid an automatic merge)
                e = _relate(t1, t2, k1, k2, d1, d2)
                if e:
                    edges.append(e)
                    by_id[_tid(t1)] = t1
                    by_id[_tid(t2)] = t2

    # Connected components = clusters.
    parent: dict[int, int] = {}

    def find(x: int) -> int:
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for e in edges:
        parent[find(e["a"])] = find(e["b"])
    comp_edges: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for e in edges:
        comp_edges[find(e["a"])].append(e)

    out: list[dict[str, Any]] = []
    for ces in comp_edges.values():
        ids = sorted({x for e in ces for x in (e["a"], e["b"])})
        fp = _fp("dupcluster", ",".join(str(i) for i in ids))
        if ("duplicate_cluster", fp) in dismissed:
            continue

        # One-to-one matching of the "same" edges: every row joins at most one merge.
        taken: set[int] = set()
        merges: list[dict[str, Any]] = []
        blocked: dict[tuple[int, int], str] = {}
        sames = sorted((e for e in ces if e["verdict"] == "same"), key=lambda e: (e["prio"], e["days"], e["remove"], e["keep"]))
        for e in sames:
            k, r = e["keep"], e["remove"]
            if k in taken or r in taken:
                continue
            taken.add(k)
            taken.add(r)
            why = ""
            if int(by_id[r].get("manual_override") or 0) == 1:
                why = "you edited the copy by hand"
            elif by_id[k].get("linked_transaction_id") or by_id[r].get("linked_transaction_id"):
                why = "one of them is linked to a transfer"
            elif protected:
                why = protected(by_id[r]) or protected(by_id[k])
            if why:
                blocked[(e["a"], e["b"])] = why
                continue
            merges.append(e)
        merged_removed = {m["remove"] for m in merges}

        # What is left between the surviving rows?
        residual: list[dict[str, Any]] = []
        unsure_reasons: list[str] = []
        for e in ces:
            if e["a"] in merged_removed or e["b"] in merged_removed:
                continue
            if e in merges:
                continue
            if e["verdict"] == "same":
                why = blocked.get((e["a"], e["b"]))
                reason = f"Needs a look: {why}." if why else "There are more entries than bank charges, so it is not clear which one is the extra."
                residual.append({**e, "verdict": "unsure", "reason": reason})
            else:
                residual.append(e)
        for e in residual:
            if e["verdict"] == "unsure" and e["reason"] not in unsure_reasons:
                unsure_reasons.append(e["reason"])
        sep_reasons = [e["reason"] for e in residual if e["verdict"] == "separate"]

        if unsure_reasons:
            status, reason = "unsure", unsure_reasons[0]
        elif merges:
            status, reason = "same", merges[0]["reason"]
        else:
            status, reason = "separate", (sep_reasons[0] if sep_reasons else "")

        involved_unsure = {x for e in residual if e["verdict"] == "unsure" for x in (e["a"], e["b"])}
        keep_ids = {m["keep"] for m in merges}
        rows = []
        for i in ids:
            t = by_id[i]
            role = "remove" if i in merged_removed else ("keep" if i in keep_ids else ("check" if i in involved_unsure else "real"))
            rows.append({
                "id": i,
                "date": str(t.get("date") or "")[:10],
                "description": str(t.get("description") or ""),
                "merchant": str(t.get("merchant") or ""),
                "category": str(t.get("category") or ""),
                "source": str(t.get("source") or "manual"),
                "status": str(t.get("status") or ""),
                "role": role,
            })
        dates = sorted(r["date"] for r in rows)
        first = by_id[ids[0]]
        _, disp = _norm_merchant(first)
        out.append({
            "kind": "duplicate_cluster",
            "fingerprint": fp,
            "status": status,
            "reason": reason,
            "amount": round(abs(float(first.get("amount") or 0)), 2),
            "type": str(first.get("type") or "expense"),
            "account_id": first.get("account_id"),
            "merchant": disp,
            "first_date": dates[0],
            "last_date": dates[-1],
            "count": len(ids),
            "rows": rows,
            "merges": [{"keep_id": m["keep"], "remove_id": m["remove"], "code": m["code"], "reason": m["reason"], "days_apart": m["days"]} for m in merges],
            "separate_count": sum(1 for r in rows if r["role"] == "real"),
        })
    out.sort(key=lambda c: (c["last_date"], c["fingerprint"]), reverse=True)
    return out


# --------------------------------------------------------------------------- database side

def _setting(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    try:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    except sqlite3.Error:
        return default
    return str(row["value"]).strip() if row and row["value"] is not None else default


def get_dup_mode(conn: sqlite3.Connection) -> str:
    mode = _setting(conn, "exp_dup_auto_mode", "off").lower()
    return mode if mode in DUP_MODES else "off"


def _build_protected(conn: sqlite3.Connection) -> Callable[[dict[str, Any]], str]:
    """Rows that must never be merged automatically: transfers, rows other records point at, and locked rows."""
    linked: set[int] = set()
    try:
        for r in conn.execute("SELECT id, linked_transaction_id FROM transactions WHERE linked_transaction_id IS NOT NULL"):
            linked.add(int(r["id"]))
            linked.add(int(r["linked_transaction_id"]))
    except sqlite3.Error:
        pass
    refs: dict[int, str] = {}
    for table, col, label in (
        ("subscription_charges", "transaction_id", "a bill payment"),
        ("spark_entries", "synced_transaction_id", "a gig entry"),
        ("paystubs", "synced_transaction_id", "a paystub"),
    ):
        try:
            for r in conn.execute(f"SELECT DISTINCT {col} AS tid FROM {table} WHERE {col} IS NOT NULL"):
                refs[int(r["tid"])] = label
        except sqlite3.Error:
            continue

    def protected(tx: dict[str, Any]) -> str:
        tid = _tid(tx)
        if tid in linked:
            return "it is linked to a transfer"
        if tid in refs:
            return f"it is attached to {refs[tid]}"
        try:
            if get_lock_info(conn, "transactions", tid, lock_date=str(tx.get("date") or "")):
                return "it is Protected (locked)"
        except sqlite3.Error:
            pass
        return ""

    return protected


def scan_clusters(conn: sqlite3.Connection, today: dt.date | None = None, *, include_dismissed: bool = False) -> list[dict[str, Any]]:
    today = today or dt.date.today()
    cutoff = (today - dt.timedelta(days=CLUSTER_LOOKBACK_DAYS)).isoformat()
    txns = [dict(r) for r in conn.execute("SELECT * FROM transactions WHERE date >= ? ORDER BY date DESC, id DESC", (cutoff,)).fetchall()]
    dismissed = set() if include_dismissed else _load_dismissals(conn)
    return classify_duplicate_clusters(txns, dismissed, today, protected=_build_protected(conn))


def plan_duplicate_actions(conn: sqlite3.Connection, today: dt.date | None = None) -> dict[str, Any]:
    """What the automation would do right now. Read-only: this is the dry run behind the preview."""
    today = today or dt.date.today()
    window_start = (today - dt.timedelta(days=AUTO_WINDOW_DAYS)).isoformat()
    clusters = scan_clusters(conn, today)
    row_by_id = {r["id"]: r for c in clusters for r in c["rows"]}
    would_merge: list[dict[str, Any]] = []
    needs_review: list[dict[str, Any]] = []
    looks_separate: list[dict[str, Any]] = []
    for c in clusters:
        recent = c["first_date"] >= window_start
        for m in c["merges"]:
            if recent:
                would_merge.append({
                    **m,
                    "amount": c["amount"], "merchant": c["merchant"], "cluster": c["fingerprint"],
                    "keep": row_by_id[m["keep_id"]], "remove": row_by_id[m["remove_id"]],
                })
        if c["status"] == "separate":
            looks_separate.append(c)
        elif c["status"] == "unsure" or not recent:
            needs_review.append(c)
    would_merge.sort(key=lambda m: (m["remove"]["date"], m["remove_id"]), reverse=True)
    return {
        "mode": get_dup_mode(conn),
        "window_days": AUTO_WINDOW_DAYS,
        "max_per_run": AUTO_MAX_MERGES,
        "would_merge": would_merge,
        "looks_separate": looks_separate,
        "needs_review": needs_review,
        "counts": {
            "would_merge": len(would_merge),
            "looks_separate": len(looks_separate),
            "needs_review": len(needs_review),
            "over_cap": max(0, len(would_merge) - AUTO_MAX_MERGES),
        },
    }


def preview_duplicate_automation(conn: sqlite3.Connection) -> dict[str, Any]:
    p = plan_duplicate_actions(conn)
    p["would_merge"] = p["would_merge"][:200]
    p["looks_separate"] = p["looks_separate"][:100]
    p["needs_review"] = p["needs_review"][:100]
    return p


def _new_run_id() -> str:
    return f"dr_{dt.datetime.now().strftime('%Y%m%d%H%M%S')}_{secrets.token_hex(3)}"


def auto_resolve_duplicates(conn: sqlite3.Connection, trigger: str = "sync") -> dict[str, Any]:
    """Merge the duplicates that are certain. A no-op unless smart detectors are on and the mode is `auto`."""
    try:
        if _setting(conn, "exp_smart_detectors_enabled", "false").lower() != "true":
            return {"ok": True, "skipped": True, "reason": "detectors_off", "merged": 0}
        if get_dup_mode(conn) != "auto":
            return {"ok": True, "skipped": True, "reason": "mode_not_auto", "merged": 0}
        plan = plan_duplicate_actions(conn)
        todo = plan["would_merge"]
        run_id = _new_run_id()
        merged: list[dict[str, Any]] = []
        failed = 0
        for item in todo[:AUTO_MAX_MERGES]:
            try:
                merge_transactions(conn, int(item["keep_id"]), int(item["remove_id"]), auto=True, run_id=run_id, reason=str(item["reason"])[:200])
                merged.append({"keep_id": item["keep_id"], "remove_id": item["remove_id"], "date": item["remove"]["date"],
                               "merchant": item["merchant"], "amount": item["amount"]})
            except ValueError:
                failed += 1
        summary = {
            "count": len(merged),
            "merged": len(merged),
            "failed": failed,
            "deferred": max(0, len(todo) - AUTO_MAX_MERGES),
            "cleared_separate": plan["counts"]["looks_separate"],
            "needs_review": plan["counts"]["needs_review"],
            "items": merged[:50],
        }
        if merged:
            conn.execute(
                "INSERT INTO detector_runs (run_id, kind, trigger, summary_json) VALUES (?, 'duplicates', ?, ?)",
                (run_id, str(trigger)[:40], json.dumps(summary)),
            )
            conn.commit()
        return {"ok": True, "run_id": run_id if merged else "", **summary}
    except Exception as exc:  # an automation must never break a bank sync
        return {"ok": False, "error": str(exc)[:160], "merged": 0}


def run_post_sync_automations(conn: sqlite3.Connection, trigger: str = "sync", *, categorize: bool = True) -> dict[str, Any]:
    """Everything Smart Detectors may do on its own after new transactions arrive. Order matters: merging first
    lets a merged row hand its category to the row we keep before auto-categorize looks at it."""
    from .bill_alert_automation import auto_alert_reminders, auto_track_bills

    dup = auto_resolve_duplicates(conn, trigger)
    cat = auto_categorize_after_sync(conn) if categorize else {"ok": True, "skipped": True, "updated": 0}
    bills = auto_track_bills(conn, trigger)
    alerts = auto_alert_reminders(conn, trigger)
    from .cash_advance import auto_classify_cash_advances
    cash = auto_classify_cash_advances(conn, trigger)
    return {
        "ok": all(bool(x.get("ok", True)) for x in (dup, cat, bills, alerts, cash)),
        "updated": int(cat.get("updated") or 0),
        "cash_advances": int(cash.get("count") or 0),
        "merged": int(dup.get("merged") or 0),
        "bills_tracked": int(bills.get("count") or 0),
        "reminders_created": int(alerts.get("count") or 0),
        "duplicates": dup,
        "categories": cat,
        "bills": bills,
        "alerts": alerts,
        "cash": cash,
    }


def list_runs(conn: sqlite3.Connection, limit: int = 20) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    try:
        rows = conn.execute("SELECT * FROM detector_runs ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()
    except sqlite3.OperationalError:
        return out
    for r in rows:
        try:
            summ = json.loads(r["summary_json"] or "{}")
        except ValueError:
            summ = {}
        out.append({"run_id": r["run_id"], "kind": r["kind"], "trigger": r["trigger"], "started_at": r["started_at"],
                    "count": int(summ.get("count") or summ.get("merged") or 0), "merged": int(summ.get("merged") or 0),
                    "undone": bool(summ.get("undone_at")), "summary": summ})
    return out


def undo_run(conn: sqlite3.Connection, run_id: str) -> dict[str, Any]:
    """Restore every row an automatic run merged. The restored pairs are remembered as "different" so the
    automation does not simply merge them again on the next sync."""
    rid = str(run_id or "").strip()[:64]
    run = conn.execute("SELECT * FROM detector_runs WHERE run_id = ?", (rid,)).fetchone() if rid else None
    if not run:
        raise ValueError("That automatic run is no longer in the history.")
    try:
        summ0 = json.loads(run["summary_json"] or "{}")
    except ValueError:
        summ0 = {}
    if run["kind"] == "cash_advance":
        from .cash_advance import undo_run as _undo_cash
        res = _undo_cash(conn, rid, summ0)
        summ0["undone_at"] = dt.datetime.now().isoformat(timespec="seconds")
        summ0.update(res)
        conn.execute("UPDATE detector_runs SET summary_json = ? WHERE run_id = ?", (json.dumps(summ0), rid))
        conn.commit()
        return {"ok": True, "restored": res["restored"], "skipped": res["kept"], "kind": "cash_advance"}
    if run["kind"] in ("bills", "alerts"):
        from .bill_alert_automation import undo_alerts_run, undo_bills_run
        res = undo_bills_run(conn, rid, summ0) if run["kind"] == "bills" else undo_alerts_run(conn, summ0)
        summ0["undone_at"] = dt.datetime.now().isoformat(timespec="seconds")
        summ0.update(res)
        conn.execute("UPDATE detector_runs SET summary_json = ? WHERE run_id = ?", (json.dumps(summ0), rid))
        conn.commit()
        return {"ok": True, "restored": res["restored"], "skipped": res["kept"], "kind": run["kind"]}
    logs = conn.execute("SELECT id, kept_id, removed_id FROM transaction_merge_log WHERE run_id = ? ORDER BY id DESC", (rid,)).fetchall()
    restored = 0
    skipped = 0
    for lg in logs:
        pair = sorted((int(lg["kept_id"]), int(lg["removed_id"])))
        try:
            undo_merge(conn, int(lg["id"]))
            restored += 1
        except ValueError:
            skipped += 1
            continue
        conn.execute(
            "INSERT OR IGNORE INTO detector_dismissals (kind, fingerprint, note) VALUES ('duplicate', ?, ?)",
            (_fp("duplicate", pair[0], pair[1]), f"undone:{rid}"),
        )
    try:
        summ = json.loads(run["summary_json"] or "{}")
    except ValueError:
        summ = {}
    summ["undone_at"] = dt.datetime.now().isoformat(timespec="seconds")
    summ["restored"] = restored
    conn.execute("UPDATE detector_runs SET summary_json = ? WHERE run_id = ?", (json.dumps(summ), rid))
    conn.commit()
    return {"ok": True, "restored": restored, "skipped": skipped}


def dismiss_cluster(conn: sqlite3.Connection, ids: list[int], note: str = "") -> int:
    """"They're different, keep them all": remembers every pair, so a new look-alike later only re-flags its own pairs."""
    clean = sorted({int(i) for i in ids if str(i).lstrip("-").isdigit()})
    if len(clean) < 2:
        raise ValueError("Pick at least two transactions.")
    n = 0
    for x in range(len(clean)):
        for y in range(x + 1, len(clean)):
            cur = conn.execute(
                "INSERT OR IGNORE INTO detector_dismissals (kind, fingerprint, note) VALUES ('duplicate', ?, ?)",
                (_fp("duplicate", clean[x], clean[y]), str(note or "different")[:200]),
            )
            n += int(cur.rowcount or 0)
    conn.commit()
    return n
