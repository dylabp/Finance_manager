"""Smart Detector duplicate automation: real duplicates vs. legitimate look-alikes, and the safety net around it.

Run:  cd finance_manager && python3 -m unittest discover -s tests -v

Uses a throwaway data dir (never ./data). stdlib only.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name  # must be set before backend.db is imported
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import db  # noqa: E402
from backend.dup_automation import (  # noqa: E402
    AUTO_MAX_MERGES,
    auto_resolve_duplicates,
    classify_duplicate_clusters,
    dismiss_cluster,
    plan_duplicate_actions,
    preview_duplicate_automation,
    run_post_sync_automations,
    undo_run,
)
from backend.bill_alert_automation import (  # noqa: E402
    AUTO_BILL_NOTE,
    auto_alert_reminders,
    auto_track_bills,
    preview_alerts,
    preview_bills,
)
from backend.importer import commit_import  # noqa: E402
from backend.smart_detectors import run_all_detectors  # noqa: E402

db.init_db(False)

TODAY = dt.date(2026, 12, 28)
SYNC_TIME = "2026-12-28 09:00:00"


def _d(days_ago: int, base: dt.date = TODAY) -> str:
    return (base - dt.timedelta(days=days_ago)).isoformat()


def _row(tid: int, *, days_ago: int = 1, amount: float = 2.99, merchant: str = "Google One", source: str = "manual",
         external_id: str = "", created_at: str = SYNC_TIME, status: str = "cleared", import_log_id: int | None = None,
         manual_override: int = 0, account_id: int = 1, tx_type: str = "expense", description: str = "",
         linked: int | None = None, is_transfer: int = 0) -> dict:
    return {
        "id": tid, "date": _d(days_ago), "account_id": account_id, "description": description or merchant, "merchant": merchant,
        "category": "Other", "type": tx_type, "amount": amount, "source": source, "status": status, "external_id": external_id,
        "import_log_id": import_log_id, "created_at": created_at, "manual_override": manual_override,
        "linked_transaction_id": linked, "is_transfer": is_transfer,
    }


def _plaid(tid: int, **kw) -> dict:
    kw.setdefault("source", "plaid")
    kw.setdefault("external_id", f"plaid:tx{tid}")
    return _row(tid, **kw)


def _classify(rows: list[dict], dismissed: set | None = None, protected=None) -> list[dict]:
    return classify_duplicate_clusters(rows, dismissed or set(), TODAY, protected=protected)


class TrueDuplicates(unittest.TestCase):
    """One purchase recorded twice: these are the only things the automation may merge."""

    def test_shortcut_row_and_bank_row_for_the_same_charge(self) -> None:
        cl = _classify([_row(1, source="shortcut", days_ago=2, merchant="Starbucks", amount=6.5), _plaid(2, days_ago=1, merchant="Starbucks", amount=6.5)])
        self.assertEqual(len(cl), 1)
        self.assertEqual(cl[0]["status"], "same")
        self.assertEqual([(m["keep_id"], m["remove_id"]) for m in cl[0]["merges"]], [(2, 1)])  # the bank row always survives

    def test_manual_entry_and_bank_row_same_day(self) -> None:
        cl = _classify([_row(1, source="manual", merchant="Chipotle", amount=12.4), _plaid(2, merchant="Chipotle", amount=12.4)])
        self.assertEqual(cl[0]["status"], "same")
        self.assertEqual(cl[0]["merges"][0]["remove_id"], 1)

    def test_two_rows_with_the_same_bank_id(self) -> None:
        cl = _classify([_plaid(1, external_id="plaid:abc"), _plaid(2, external_id="plaid:abc")])
        self.assertEqual(cl[0]["status"], "same")
        self.assertEqual(cl[0]["merges"][0]["code"], "same_bank_id")


class LegitimateLookAlikes(unittest.TestCase):
    """Real repeat purchases must never be merged (the five Google One charges in one day)."""

    def test_five_google_one_charges_from_the_bank_are_separate(self) -> None:
        cl = _classify([_plaid(i) for i in range(1, 6)])
        self.assertEqual(len(cl), 1)
        self.assertEqual(cl[0]["status"], "separate")
        self.assertEqual(cl[0]["merges"], [])
        self.assertEqual({r["role"] for r in cl[0]["rows"]}, {"real"})

    def test_two_bank_coffees_are_separate(self) -> None:
        cl = _classify([_plaid(1, merchant="Starbucks", amount=5.25), _plaid(2, merchant="Starbucks", amount=5.25)])
        self.assertEqual(cl[0]["status"], "separate")

    def test_same_file_listing_two_identical_lines_is_separate(self) -> None:
        cl = _classify([_row(1, source="csv_import", import_log_id=5), _row(2, source="csv_import", import_log_id=5)])
        self.assertEqual(cl[0]["status"], "separate")
        self.assertEqual(cl[0]["merges"], [])

    def test_same_line_in_two_imports_is_queued_not_merged(self) -> None:
        # Could be one statement imported twice, or a longer overlapping file with another real purchase.
        a = _row(1, source="csv_import", import_log_id=10, merchant="Netflix", amount=15.49)
        b = _row(2, source="csv_import", import_log_id=11, merchant="Netflix", amount=15.49)
        cl = _classify([a, b])
        self.assertEqual(cl[0]["status"], "unsure")
        self.assertEqual(cl[0]["merges"], [])

    def test_five_bank_charges_plus_one_typed_entry_merges_exactly_one(self) -> None:
        rows = [_plaid(i) for i in range(1, 6)] + [_row(6, source="shortcut")]
        cl = _classify(rows)
        self.assertEqual(len(cl), 1)
        c = cl[0]
        self.assertEqual(c["status"], "same")
        self.assertEqual(len(c["merges"]), 1)
        self.assertEqual(c["merges"][0]["remove_id"], 6)
        self.assertIn(c["merges"][0]["keep_id"], range(1, 6))
        roles = sorted(r["role"] for r in c["rows"])
        self.assertEqual(roles, ["keep", "real", "real", "real", "real", "remove"])

    def test_two_typed_entries_for_two_bank_charges_pair_up_one_to_one(self) -> None:
        rows = [_plaid(1, days_ago=1), _plaid(2, days_ago=2), _row(3, source="shortcut", days_ago=1), _row(4, source="shortcut", days_ago=2)]
        c = _classify(rows)[0]
        self.assertEqual(sorted(m["remove_id"] for m in c["merges"]), [3, 4])
        self.assertEqual(sorted(m["keep_id"] for m in c["merges"]), [1, 2])
        self.assertEqual(c["status"], "same")

    def test_different_shops_with_the_same_amount_are_not_grouped(self) -> None:
        self.assertEqual(_classify([_plaid(1, merchant="Starbucks", amount=5.0), _plaid(2, merchant="Chipotle", amount=5.0)]), [])

    def test_different_amount_or_account_is_not_grouped(self) -> None:
        self.assertEqual(_classify([_plaid(1, amount=5.0), _plaid(2, amount=5.01)]), [])
        self.assertEqual(_classify([_plaid(1, account_id=1), _plaid(2, account_id=2)]), [])

    def test_transfers_are_ignored(self) -> None:
        self.assertEqual(_classify([_plaid(1, is_transfer=1), _plaid(2, is_transfer=1)]), [])

    def test_same_source_rows_three_days_apart_are_not_grouped(self) -> None:
        self.assertEqual(_classify([_row(1, days_ago=4), _row(2, days_ago=1)]), [])

    def test_pending_then_posted_is_one_purchase_settling_and_not_flagged(self) -> None:
        self.assertEqual(_classify([_plaid(1, status="pending"), _plaid(2, status="cleared", days_ago=0)]), [])


class CannotTellSoQueued(unittest.TestCase):
    """When the data can't settle it, nothing is merged and a human decides."""

    def test_two_manual_entries_the_same_day(self) -> None:
        cl = _classify([_row(1, merchant="Corner Cafe", amount=5.0), _row(2, merchant="Corner Cafe", amount=5.0)])
        self.assertEqual(cl[0]["status"], "unsure")
        self.assertEqual(cl[0]["merges"], [])

    def test_bank_rows_saved_days_apart_could_be_a_relink(self) -> None:
        a = _plaid(1, created_at="2026-12-01 09:00:00")
        b = _plaid(2, created_at="2026-12-11 09:00:00")
        cl = _classify([a, b])
        self.assertEqual(cl[0]["status"], "unsure")
        self.assertEqual(cl[0]["merges"], [])

    def test_locked_row_is_never_merged(self) -> None:
        rows = [_row(1, source="shortcut"), _plaid(2)]
        cl = _classify(rows, protected=lambda tx: "it is Protected (locked)" if tx["id"] == 1 else "")
        self.assertEqual(cl[0]["status"], "unsure")
        self.assertEqual(cl[0]["merges"], [])
        self.assertIn("Protected", cl[0]["reason"])

    def test_row_edited_by_hand_is_never_merged(self) -> None:
        cl = _classify([_row(1, source="manual", manual_override=1), _plaid(2)])
        self.assertEqual(cl[0]["status"], "unsure")
        self.assertEqual(cl[0]["merges"], [])

    def test_row_linked_to_a_transfer_is_never_merged(self) -> None:
        cl = _classify([_row(1, source="manual", linked=99), _plaid(2)])
        self.assertEqual(cl[0]["merges"], [])
        self.assertEqual(cl[0]["status"], "unsure")

    def test_extra_typed_entry_with_no_bank_charge_left_is_queued(self) -> None:
        rows = [_plaid(1), _row(2, source="manual"), _row(3, source="shortcut")]
        c = _classify(rows)[0]
        self.assertEqual(len(c["merges"]), 1)  # one typed entry pairs with the bank row...
        self.assertEqual(c["status"], "unsure")  # ...the other cannot be placed, so it is left for a person

    def test_user_dismissed_pair_is_respected(self) -> None:
        from backend.smart_detectors import _fp
        rows = [_row(1, source="manual"), _plaid(2)]
        self.assertEqual(_classify(rows, dismissed={("duplicate", _fp("duplicate", 1, 2))}), [])


class JsParity(unittest.TestCase):
    """static/dup_rules.js (used by the mobile PWA) must reach the same verdicts as the Python classifier."""

    SCENARIOS = {
        "shortcut_vs_bank": [_row(1, source="shortcut", days_ago=2, merchant="Starbucks", amount=6.5), _plaid(2, days_ago=1, merchant="Starbucks", amount=6.5)],
        "five_google_one": [_plaid(i) for i in range(1, 6)],
        "five_plus_one_typed": [_plaid(i) for i in range(1, 6)] + [_row(6, source="shortcut")],
        "two_typed_two_bank": [_plaid(1, days_ago=1), _plaid(2, days_ago=2), _row(3, source="shortcut", days_ago=1), _row(4, source="shortcut", days_ago=2)],
        "same_bank_id": [_plaid(1, external_id="plaid:abc"), _plaid(2, external_id="plaid:abc")],
        "same_file": [_row(1, source="csv_import", import_log_id=5), _row(2, source="csv_import", import_log_id=5)],
        "two_imports": [_row(1, source="csv_import", import_log_id=10), _row(2, source="csv_import", import_log_id=11)],
        "two_manual": [_row(1, merchant="Corner Cafe", amount=5.0), _row(2, merchant="Corner Cafe", amount=5.0)],
        "relink": [_plaid(1, created_at="2026-12-01 09:00:00"), _plaid(2, created_at="2026-12-11 09:00:00")],
        "edited_by_hand": [_row(1, source="manual", manual_override=1), _plaid(2)],
        "linked": [_row(1, source="manual", linked=99), _plaid(2)],
        "extra_typed": [_plaid(1), _row(2, source="manual"), _row(3, source="shortcut")],
        "other_shops": [_plaid(1, merchant="Starbucks", amount=5.0), _plaid(2, merchant="Chipotle", amount=5.0)],
        "pending_then_posted": [_plaid(1, status="pending"), _plaid(2, status="cleared", days_ago=0)],
        "too_far_apart": [_row(1, days_ago=4), _row(2, days_ago=1)],
    }

    @staticmethod
    def _summary(clusters: list[dict]) -> list:
        return sorted(
            [c["status"], sorted((m["keep_id"], m["remove_id"], m["code"]) for m in c["merges"]), sorted((r["id"], r["role"]) for r in c["rows"])]
            for c in clusters
        )

    def test_same_verdicts_in_python_and_js(self) -> None:
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        script = (
            "const r=require(process.argv[1]);const sc=JSON.parse(require('fs').readFileSync(0,'utf8'));const out={};"
            "for(const k of Object.keys(sc)){out[k]=r.classify(sc[k],{today:'%s'}).map(c=>[c.status,c.merges.map(m=>[m.keep_id,m.remove_id,m.code]).sort(),c.rows.map(x=>[x.id,x.role]).sort()]);}"
            "process.stdout.write(JSON.stringify(out));" % TODAY.isoformat()
        )
        js_path = str(Path(__file__).resolve().parent.parent / "static" / "dup_rules.js")
        res = subprocess.run([node, "-e", script, js_path], input=json.dumps(self.SCENARIOS), capture_output=True, text=True, timeout=30)
        self.assertEqual(res.returncode, 0, res.stderr)
        js = json.loads(res.stdout)
        for name, rows in self.SCENARIOS.items():
            py = self._summary(_classify(rows))
            self.assertEqual(sorted(js[name]), json.loads(json.dumps(py)), f"scenario {name} differs between Python and JS")


class DbCase(unittest.TestCase):
    """Base: a clean database with one account and detectors switched on."""

    def setUp(self) -> None:
        self.conn = db.get_conn()
        for t in ("transactions", "transaction_merge_log", "detector_runs", "detector_dismissals", "record_locks",
                  "subscription_charges", "import_logs"):
            self.conn.execute(f"DELETE FROM {t}")
        self.conn.execute("DELETE FROM accounts")
        self.conn.execute("INSERT INTO accounts (id, name, type) VALUES (1, 'Checking', 'checking')")
        self._set("exp_smart_detectors_enabled", "true")
        self._set("exp_dup_auto_mode", "auto")
        self.conn.commit()

    def tearDown(self) -> None:
        self.conn.close()

    def _set(self, key: str, value: str) -> None:
        self.conn.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
        self.conn.commit()

    def _tx(self, *, days_ago: int = 1, amount: float = 2.99, merchant: str = "Google One", source: str = "manual", external_id: str | None = None,
            status: str = "cleared", category: str = "Other", created_at: str | None = None, manual_override: int = 0,
            import_log_id: int | None = None, account_id: int = 1) -> int:
        d = (dt.date.today() - dt.timedelta(days=days_ago)).isoformat()
        cur = self.conn.execute(
            """INSERT INTO transactions (date, account_id, description, merchant, category, type, amount, source, status, external_id,
                                         manual_override, import_log_id, created_at)
               VALUES (?, ?, ?, ?, ?, 'expense', ?, ?, ?, ?, ?, ?, COALESCE(?, datetime('now')))""",
            (d, account_id, merchant, merchant, category, amount, source, status, external_id, manual_override, import_log_id, created_at),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def _all(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM transactions ORDER BY id").fetchall()]

    def _count(self, table: str) -> int:
        return int(self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


class AutomationRuns(DbCase):
    def test_google_one_pile_is_never_touched(self) -> None:
        for i in range(5):
            self._tx(source="plaid", external_id=f"plaid:g{i}")
        before = self._all()
        res = auto_resolve_duplicates(self.conn)
        self.assertEqual(res["merged"], 0)
        self.assertEqual(self._all(), before)
        rep = run_all_detectors(self.conn)
        self.assertEqual(rep["duplicate_clusters"], [])
        self.assertEqual(len(rep["separate_clusters"]), 1)

    def test_auto_merges_the_typed_copy_and_keeps_the_bank_row(self) -> None:
        shortcut = self._tx(source="shortcut", merchant="Starbucks", amount=6.5, category="Coffee")
        bank = self._tx(source="plaid", external_id="plaid:s1", merchant="Starbucks", amount=6.5, days_ago=0)
        res = auto_resolve_duplicates(self.conn, "test")
        self.assertEqual(res["merged"], 1)
        ids = [r["id"] for r in self._all()]
        self.assertEqual(ids, [bank])
        self.assertEqual(self._all()[0]["category"], "Coffee")  # the useful category moved over
        log = dict(self.conn.execute("SELECT * FROM transaction_merge_log").fetchone())
        self.assertEqual((log["kept_id"], log["removed_id"], log["auto"]), (bank, shortcut, 1))
        self.assertEqual(log["run_id"], res["run_id"])
        self.assertTrue(log["reason"])

    def test_off_and_review_modes_write_nothing(self) -> None:
        self._tx(source="shortcut", merchant="Starbucks", amount=6.5)
        self._tx(source="plaid", external_id="plaid:s1", merchant="Starbucks", amount=6.5)
        before = self._all()
        for mode in ("off", "review"):
            self._set("exp_dup_auto_mode", mode)
            res = auto_resolve_duplicates(self.conn)
            self.assertTrue(res.get("skipped"))
            self.assertEqual(self._all(), before)
            self.assertEqual(self._count("transaction_merge_log"), 0)
            self.assertEqual(self._count("detector_runs"), 0)

    def test_nothing_runs_while_smart_detectors_are_off(self) -> None:
        self._set("exp_smart_detectors_enabled", "false")
        self._tx(source="shortcut", merchant="Starbucks", amount=6.5)
        self._tx(source="plaid", external_id="plaid:s1", merchant="Starbucks", amount=6.5)
        self.assertTrue(auto_resolve_duplicates(self.conn).get("skipped"))
        self.assertEqual(self._count("transactions"), 2)

    def test_preview_is_a_pure_dry_run(self) -> None:
        self._tx(source="shortcut", merchant="Starbucks", amount=6.5)
        self._tx(source="plaid", external_id="plaid:s1", merchant="Starbucks", amount=6.5)
        for i in range(3):
            self._tx(source="plaid", external_id=f"plaid:g{i}")
        before = self._all()
        pv = preview_duplicate_automation(self.conn)
        self.assertEqual(pv["counts"]["would_merge"], 1)
        self.assertEqual(pv["counts"]["looks_separate"], 1)
        self.assertEqual(self._all(), before)
        self.assertEqual(self._count("transaction_merge_log"), 0)
        self.assertEqual(self._count("detector_runs"), 0)
        self.assertEqual(self._count("detector_dismissals"), 0)

    def test_only_recent_rows_are_merged_automatically(self) -> None:
        self._tx(source="shortcut", merchant="Starbucks", amount=6.5, days_ago=100)
        self._tx(source="plaid", external_id="plaid:old", merchant="Starbucks", amount=6.5, days_ago=100)
        plan = plan_duplicate_actions(self.conn)
        self.assertEqual(plan["counts"]["would_merge"], 0)
        self.assertEqual(plan["counts"]["needs_review"], 1)
        self.assertEqual(auto_resolve_duplicates(self.conn)["merged"], 0)
        self.assertEqual(self._count("transactions"), 2)

    def test_a_run_stops_at_the_cap_and_the_rest_wait(self) -> None:
        for i in range(AUTO_MAX_MERGES + 5):
            amt = 10.0 + i
            self._tx(source="shortcut", merchant="Shop", amount=amt, days_ago=1 + (i % 20))
            self._tx(source="plaid", external_id=f"plaid:c{i}", merchant="Shop", amount=amt, days_ago=1 + (i % 20))
        res = auto_resolve_duplicates(self.conn)
        self.assertEqual(res["merged"], AUTO_MAX_MERGES)
        self.assertEqual(res["deferred"], 5)
        self.assertEqual(self._count("transactions"), 2 * (AUTO_MAX_MERGES + 5) - AUTO_MAX_MERGES)

    def test_second_run_changes_nothing(self) -> None:
        self._tx(source="shortcut", merchant="Starbucks", amount=6.5)
        self._tx(source="plaid", external_id="plaid:s1", merchant="Starbucks", amount=6.5)
        self.assertEqual(auto_resolve_duplicates(self.conn)["merged"], 1)
        after_first = self._all()
        res = auto_resolve_duplicates(self.conn)
        self.assertEqual(res["merged"], 0)
        self.assertEqual(self._all(), after_first)
        self.assertEqual(self._count("detector_runs"), 1)

    def test_undo_run_restores_every_row_exactly_and_is_not_redone(self) -> None:
        for i in range(3):
            self._tx(source="shortcut", merchant=f"Shop{i}", amount=10.0 + i, category="Dining" if i == 0 else "Other")
            self._tx(source="plaid", external_id=f"plaid:u{i}", merchant=f"Shop{i}", amount=10.0 + i)
        before = self._all()
        res = auto_resolve_duplicates(self.conn)
        self.assertEqual(res["merged"], 3)
        self.assertEqual(self._count("transactions"), 3)
        out = undo_run(self.conn, res["run_id"])
        self.assertEqual(out["restored"], 3)
        self.assertEqual(self._all(), before)  # every column of every row, including the patched category
        self.assertEqual(self._count("transaction_merge_log"), 0)
        again = auto_resolve_duplicates(self.conn)  # the next sync must not merge the same pairs again
        self.assertEqual(again["merged"], 0)
        self.assertEqual(self._all(), before)

    def test_undo_run_with_unknown_id_is_an_error(self) -> None:
        with self.assertRaises(ValueError):
            undo_run(self.conn, "dr_nope")

    def test_locked_row_is_left_alone(self) -> None:
        a = self._tx(source="shortcut", merchant="Starbucks", amount=6.5)
        self._tx(source="plaid", external_id="plaid:s1", merchant="Starbucks", amount=6.5)
        self.conn.execute("INSERT INTO record_locks (table_name, record_id, scope, reason) VALUES ('transactions', ?, 'record', 'test')", (a,))
        self.conn.commit()
        self.assertEqual(auto_resolve_duplicates(self.conn)["merged"], 0)
        self.assertEqual(self._count("transactions"), 2)

    def test_row_attached_to_a_bill_payment_is_left_alone(self) -> None:
        a = self._tx(source="shortcut", merchant="Starbucks", amount=6.5)
        self._tx(source="plaid", external_id="plaid:s1", merchant="Starbucks", amount=6.5)
        sid = int(self.conn.execute("INSERT INTO subscriptions (name, amount, frequency, next_due_date) VALUES ('Coffee', 6.5, 'monthly', '2027-01-01')").lastrowid)
        self.conn.execute("INSERT INTO subscription_charges (subscription_id, transaction_id, charge_date, amount) VALUES (?, ?, '2026-12-27', 6.5)", (sid, a))
        self.conn.commit()
        self.assertEqual(auto_resolve_duplicates(self.conn)["merged"], 0)
        self.assertEqual(self._count("transactions"), 2)

    def test_post_sync_runner_reports_merges(self) -> None:
        self._tx(source="shortcut", merchant="Starbucks", amount=6.5)
        self._tx(source="plaid", external_id="plaid:s1", merchant="Starbucks", amount=6.5)
        res = run_post_sync_automations(self.conn, "test")
        self.assertEqual(res["merged"], 1)
        self.assertTrue(res["ok"])

    def test_dismissing_a_cluster_remembers_every_pair(self) -> None:
        a = self._tx(source="manual", merchant="Corner Cafe", amount=5.0)
        b = self._tx(source="manual", merchant="Corner Cafe", amount=5.0)
        self.assertEqual(len(run_all_detectors(self.conn)["duplicate_clusters"]), 1)
        self.assertEqual(dismiss_cluster(self.conn, [a, b]), 1)
        self.assertEqual(run_all_detectors(self.conn)["duplicate_clusters"], [])


class BillAutomation(DbCase):
    def setUp(self) -> None:
        super().setUp()
        for t in ("subscriptions", "reminders"):
            self.conn.execute(f"DELETE FROM {t}")
        self.conn.commit()

    def _monthly(self, merchant: str = "Netflix", amount: float = 15.49, n: int = 4, amounts: list[float] | None = None) -> None:
        for i in range(n):
            self._tx(merchant=merchant, amount=(amounts[i] if amounts else amount), days_ago=5 + 30 * (n - 1 - i), source="plaid", external_id=f"plaid:{merchant}{i}")

    def _subs(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM subscriptions").fetchall()]

    def test_off_by_default_and_preview_writes_nothing(self) -> None:
        self._monthly()
        self._set("exp_auto_track_bills", "false")
        self.assertTrue(auto_track_bills(self.conn).get("skipped"))
        self.assertEqual(self._subs(), [])
        self._set("exp_auto_track_bills", "true")
        pv = preview_bills(self.conn)
        self.assertEqual(pv["counts"]["would_track"], 1)
        self.assertEqual(self._subs(), [])
        self.assertEqual(self._count("detector_runs"), 0)

    def test_certain_recurring_charge_is_tracked_once(self) -> None:
        self._monthly()
        self._set("exp_auto_track_bills", "true")
        res = auto_track_bills(self.conn)
        self.assertEqual(res["count"], 1)
        subs = self._subs()
        self.assertEqual((subs[0]["name"], subs[0]["frequency"], subs[0]["notes"]), ("Netflix", "monthly", AUTO_BILL_NOTE))
        self.assertEqual(auto_track_bills(self.conn)["count"], 0)  # already tracked, nothing more to do
        self.assertEqual(len(self._subs()), 1)

    def test_uncertain_patterns_are_not_tracked(self) -> None:
        self._monthly(merchant="Gas Station", amounts=[30.0, 52.0, 41.0, 66.0])  # amount varies a lot
        self._monthly(merchant="Gym Club", n=2)  # only twice
        self._set("exp_auto_track_bills", "true")
        self.assertEqual(auto_track_bills(self.conn)["count"], 0)
        self.assertEqual(self._subs(), [])

    def test_undo_removes_only_untouched_bills(self) -> None:
        from backend.dup_automation import undo_run
        self._monthly(merchant="Netflix", amount=15.49)
        self._monthly(merchant="Spotify", amount=10.99)
        self._set("exp_auto_track_bills", "true")
        res = auto_track_bills(self.conn)
        self.assertEqual(res["count"], 2)
        spot = next(x for x in self._subs() if x["name"] == "Spotify")
        self.conn.execute("UPDATE subscriptions SET amount = 11.99 WHERE id = ?", (spot["id"],))  # the user edited it
        self.conn.commit()
        out = undo_run(self.conn, res["run_id"])
        self.assertEqual((out["restored"], out["skipped"]), (1, 1))
        self.assertEqual([x["name"] for x in self._subs()], ["Spotify"])
        self.assertEqual(auto_track_bills(self.conn)["count"], 0)  # the undone bill is not re-created next sync

    def test_bill_with_payment_history_is_never_deleted_by_undo(self) -> None:
        from backend.dup_automation import undo_run
        self._monthly()
        self._set("exp_auto_track_bills", "true")
        res = auto_track_bills(self.conn)
        sid = self._subs()[0]["id"]
        self.conn.execute("INSERT INTO subscription_charges (subscription_id, charge_date, amount) VALUES (?, '2026-12-01', 15.49)", (sid,))
        self.conn.commit()
        self.assertEqual(undo_run(self.conn, res["run_id"])["restored"], 0)
        self.assertEqual(len(self._subs()), 1)


class AlertReminderAutomation(DbCase):
    def setUp(self) -> None:
        super().setUp()
        self.conn.execute("DELETE FROM reminders")
        self.conn.commit()
        self._set("exp_auto_alert_reminders", "true")

    def _reminders(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM reminders ORDER BY id").fetchall()]

    def test_high_severity_fee_becomes_one_reminder(self) -> None:
        self._tx(merchant="Overdraft Fee", amount=35.0, days_ago=2, source="plaid", external_id="plaid:fee1")
        res = auto_alert_reminders(self.conn)
        self.assertEqual(res["count"], 1)
        self.assertEqual(len(self._reminders()), 1)
        self.assertIn("fee", self._reminders()[0]["title"].lower())
        self.assertEqual(auto_alert_reminders(self.conn)["count"], 0)  # not repeated on the next sync
        self.assertEqual(len(self._reminders()), 1)

    def test_small_fee_is_only_a_heads_up_and_gets_no_reminder(self) -> None:
        self._tx(merchant="ATM Fee", amount=3.0, days_ago=2, source="plaid", external_id="plaid:fee2")
        self.assertEqual(auto_alert_reminders(self.conn)["count"], 0)
        self.assertEqual(self._reminders(), [])

    def test_off_means_nothing_and_preview_writes_nothing(self) -> None:
        self._tx(merchant="Overdraft Fee", amount=35.0, days_ago=2, source="plaid", external_id="plaid:fee1")
        self._set("exp_auto_alert_reminders", "false")
        self.assertTrue(auto_alert_reminders(self.conn).get("skipped"))
        self._set("exp_auto_alert_reminders", "true")
        self.assertEqual(preview_alerts(self.conn)["counts"]["would_remind"], 1)
        self.assertEqual(self._reminders(), [])
        self.assertEqual(self._count("detector_runs"), 0)

    def test_completed_reminder_is_not_recreated_and_undo_keeps_it(self) -> None:
        from backend.dup_automation import undo_run
        self._tx(merchant="Overdraft Fee", amount=35.0, days_ago=2, source="plaid", external_id="plaid:fee1")
        res = auto_alert_reminders(self.conn)
        self.conn.execute("UPDATE reminders SET is_completed = 1")
        self.conn.commit()
        self.assertEqual(auto_alert_reminders(self.conn)["count"], 0)
        out = undo_run(self.conn, res["run_id"])
        self.assertEqual((out["restored"], out["skipped"]), (0, 1))
        self.assertEqual(len(self._reminders()), 1)

    def test_undo_removes_untouched_reminders(self) -> None:
        from backend.dup_automation import undo_run
        self._tx(merchant="Overdraft Fee", amount=35.0, days_ago=2, source="plaid", external_id="plaid:fee1")
        res = auto_alert_reminders(self.conn)
        self.assertEqual(undo_run(self.conn, res["run_id"])["restored"], 1)
        self.assertEqual(self._reminders(), [])
        self.assertEqual(auto_alert_reminders(self.conn)["count"], 0)  # undone means undone


class ImportKeepsRepeatPurchases(DbCase):
    def _rows(self, n: int) -> list[dict]:
        d = (dt.date.today() - dt.timedelta(days=3)).isoformat()
        return [{"date": d, "description": "GOOGLE ONE", "raw_description": "GOOGLE ONE", "merchant": "Google One",
                 "amount": 2.99, "type": "expense", "category": "Other", "status": "cleared"} for _ in range(n)]

    def test_five_identical_lines_import_as_five_and_a_reimport_adds_nothing(self) -> None:
        first = commit_import(self.conn, self._rows(5), 1, "stmt.csv", "csv", True, False, protect_imported=False)
        self.assertEqual(first["imported"], 5)
        self.assertEqual(self._count("transactions"), 5)
        again = commit_import(self.conn, self._rows(5), 1, "stmt.csv", "csv", True, False, protect_imported=False)
        self.assertEqual(again["imported"], 0)
        self.assertEqual(again["skipped_duplicates"], 5)
        self.assertEqual(self._count("transactions"), 5)

    def test_a_longer_overlapping_file_only_adds_the_new_lines(self) -> None:
        commit_import(self.conn, self._rows(3), 1, "a.csv", "csv", True, False, protect_imported=False)
        res = commit_import(self.conn, self._rows(5), 1, "b.csv", "csv", True, False, protect_imported=False)
        self.assertEqual(res["imported"], 2)
        self.assertEqual(self._count("transactions"), 5)

    def test_repeat_lines_from_one_file_are_not_called_duplicates(self) -> None:
        commit_import(self.conn, self._rows(5), 1, "stmt.csv", "csv", True, False, protect_imported=False)
        rep = run_all_detectors(self.conn)
        self.assertEqual(rep["duplicate_clusters"], [])
        self.assertEqual(len(rep["separate_clusters"]), 1)
        self.assertEqual(rep["separate_clusters"][0]["status"], "separate")
        self.assertEqual(json.loads(json.dumps(rep["separate_clusters"][0]))["count"], 5)


if __name__ == "__main__":
    unittest.main()
