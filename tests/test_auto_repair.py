"""Automatic safe repairs (backend/auto_repair.py): small problems fix themselves, nothing real is ever removed.

Run:  cd finance_manager && python3 -m unittest tests.test_auto_repair -v
Throwaway data dir, stdlib only. Every name, id and number is made up.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_TMP = tempfile.TemporaryDirectory()
os.environ.setdefault("LIFELEDGER_DATA_DIR", _TMP.name)  # must be set before backend.db is imported
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend import auto_repair as AR  # noqa: E402
from backend import db  # noqa: E402

db.init_db(False)

CONSENT_MSG = "client does not have user consent to access the PRODUCT_TRANSACTIONS product."


def wipe(conn) -> None:
    for t in ("transactions", "holdings", "ira_contributions", "balance_snapshots", "plaid_accounts", "plaid_enrollments", "accounts"):
        conn.execute(f"DELETE FROM {t}")
    for k in (AR.ENABLED_KEY, AR.LOG_KEY, AR.BACKUP_DAY_KEY):
        conn.execute("DELETE FROM settings WHERE key = ?", (k,))
    conn.commit()


class AutoRepairTests(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = db.get_conn()
        wipe(self.conn)
        self.addCleanup(self.conn.close)
        self.addCleanup(lambda: wipe(self.conn))
        p = mock.patch("backend.auto_backup.run_auto_backup", return_value={"filename": "backup-test.json"})
        self.backup = p.start()
        self.addCleanup(p.stop)
        c = self.conn
        self.acc = c.execute("INSERT INTO accounts (name, institution, type, balance, mask, is_active, is_demo) VALUES ('Taxable (••2222)', 'Test Brokerage', 'brokerage', 10, '2222', 1, 0)").lastrowid
        self.other = c.execute("INSERT INTO accounts (name, institution, type, balance, mask, is_active, is_demo) VALUES ('Roth (••1111)', 'Test Brokerage', 'roth_ira', 10, '1111', 1, 0)").lastrowid
        self.eid = c.execute("INSERT INTO plaid_enrollments (institution_name, access_token, item_id, status, last_error) VALUES ('Test Brokerage', 'tokA12345', 'itemA', 'error', ?)", (CONSENT_MSG,)).lastrowid
        c.execute("INSERT INTO plaid_accounts (enrollment_id, plaid_account_id, name, type, subtype, last_four, local_account_id, sync_enabled, last_synced_at) VALUES (?, 'a1', 'Taxable', 'investment', 'brokerage', '2222', ?, 1, '2026-12-01 00:00:00')", (self.eid, self.acc))
        c.execute("INSERT INTO transactions (date, account_id, description, merchant, type, amount, source, external_id) VALUES ('2026-12-02', ?, 'Buy TEST', 'Brokerage', 'expense', 7, 'plaid_inv', 'plaid_inv:live1')", (self.acc,))
        c.execute("INSERT INTO transactions (date, account_id, description, merchant, type, amount, source, external_id) VALUES ('2026-12-02', NULL, 'Buy TEST', 'Brokerage', 'expense', 7, 'plaid_inv', 'plaid_inv:old1')")
        c.commit()

    def n(self, sql: str, *a) -> int:
        return int(self.conn.execute(sql, a).fetchone()[0])

    def test_fixes_small_problems_and_logs_them(self):
        res = AR.run_safe_repairs(self.conn)
        self.assertTrue(res["changed"])
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions WHERE account_id IS NULL"), 0)  # the copy is gone
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions"), 1)                            # the real row stays
        self.assertEqual(self.conn.execute("SELECT status FROM plaid_enrollments").fetchone()[0], "active")
        log = AR.read_log(self.conn)
        self.assertEqual(len(log), 1)
        self.assertTrue(log[0]["changes"])
        self.backup.assert_called_once()

    def test_second_run_is_a_noop_and_takes_no_backup(self):
        AR.run_safe_repairs(self.conn)
        self.backup.reset_mock()
        res = AR.run_safe_repairs(self.conn)
        self.assertFalse(res["changed"])
        self.backup.assert_not_called()
        self.assertEqual(len(AR.read_log(self.conn)), 1)

    def test_switch_off_means_nothing_runs(self):
        self.conn.execute("INSERT INTO settings (key, value) VALUES (?, 'false') ON CONFLICT(key) DO UPDATE SET value = 'false'", (AR.ENABLED_KEY,))
        self.conn.commit()
        before = self.n("SELECT COUNT(*) FROM transactions")
        res = AR.run_safe_repairs(self.conn)
        self.assertFalse(res["ran"])
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions"), before)
        self.backup.assert_not_called()

    def test_failed_backup_changes_nothing(self):
        self.backup.return_value = {}
        before = self.n("SELECT COUNT(*) FROM transactions")
        res = AR.run_safe_repairs(self.conn)
        self.assertFalse(res["changed"])
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions"), before)
        self.assertEqual(self.conn.execute("SELECT status FROM plaid_enrollments").fetchone()[0], "error")

    def test_backup_at_most_once_a_day(self):
        AR.run_safe_repairs(self.conn)
        self.conn.execute("INSERT INTO transactions (date, account_id, description, merchant, type, amount, source, external_id) VALUES ('2026-12-02', NULL, 'Buy TEST', 'Brokerage', 'expense', 7, 'plaid_inv', 'plaid_inv:old2')")
        self.conn.commit()
        self.backup.reset_mock()
        res = AR.run_safe_repairs(self.conn)
        self.assertTrue(res["changed"])
        self.backup.assert_not_called()  # one safety backup per day is enough

    def test_never_merges_accounts_or_deletes_unknown_rows(self):
        c = self.conn
        # two alike local accounts and an orphan nobody can claim: both must survive untouched
        c.execute("INSERT INTO accounts (name, institution, type, balance, mask, is_active, is_demo) VALUES ('Taxable (••2222)', 'Test Brokerage', 'brokerage', 5, '2222', 1, 0)")
        c.execute("INSERT INTO transactions (date, account_id, description, merchant, type, amount, source, external_id) VALUES ('2026-01-05', NULL, 'Cash dividend from ZZZ', 'Brokerage', 'income', 1, 'plaid_inv', 'plaid_inv:lonely')")
        c.commit()
        accounts = self.n("SELECT COUNT(*) FROM accounts")
        AR.run_safe_repairs(self.conn)
        self.assertEqual(self.n("SELECT COUNT(*) FROM accounts"), accounts)
        self.assertEqual(self.n("SELECT COUNT(*) FROM transactions WHERE external_id = 'plaid_inv:lonely'"), 1)

    def test_log_keeps_the_last_twenty(self):
        self.conn.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (AR.LOG_KEY, json.dumps([{"at": str(i)} for i in range(30)])))
        self.conn.commit()
        AR.run_safe_repairs(self.conn)
        self.assertEqual(len(AR.read_log(self.conn)), AR.MAX_LOG)


class ConnectionVerdictTests(unittest.TestCase):
    """Bank Sync tells you which connection to keep and which is safe to disconnect (static/plaid_rules.js, shared with the phone)."""

    def run_js(self, enrs):
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        code = 'const R=require(process.argv[1]);console.log(JSON.stringify(R.describeConnections(JSON.parse(process.argv[2]))))'
        out = subprocess.run([node, "-e", code, str(ROOT / "static" / "plaid_rules.js"), json.dumps(enrs)], capture_output=True, text=True, check=True).stdout
        return json.loads(out)

    @staticmethod
    def acc(link, mask):
        return {"local_account_id": link, "sync_enabled": True, "last_four": mask, "type": "investment", "subtype": "roth", "last_synced_at": "x"}

    def test_keeps_the_linked_connection_and_flags_the_copies(self):
        v = self.run_js([
            {"institution_name": "Test Brokerage", "status": "active", "accounts": [self.acc(5, "1111"), self.acc(6, "2222")]},
            {"institution_name": "Test Brokerage", "status": "active", "accounts": [self.acc(None, "1111"), self.acc(None, "2222")]},
            {"institution_name": "Test Brokerage", "status": "replaced", "accounts": []},
            {"institution_name": "Other Bank", "status": "active", "accounts": []},
            {"institution_name": "Third Bank", "status": "needs_relink", "accounts": [self.acc(1, "9")]},
        ])
        self.assertEqual([x["verdict"] for x in v], ["working", "extra", "extra", "extra", "reconnect"])
        self.assertTrue(v[0]["keep"])
        self.assertIn("keep", v[0]["label"].lower())

    def test_a_lone_working_connection_is_never_called_extra(self):
        v = self.run_js([{"institution_name": "Solo Bank", "status": "active", "accounts": [self.acc(None, "1111")]}])
        self.assertEqual(v[0]["verdict"], "working")  # unlinked but it is the only one: Add Missing can still use it

    def test_flags_two_alike_accounts_on_one_connection(self):
        v = self.run_js([{"institution_name": "Test Brokerage", "status": "active", "accounts": [self.acc(5, "1111"), self.acc(6, "1111"), self.acc(7, "2222")]}])
        self.assertEqual(v[0]["dupAccounts"], 1)


if __name__ == "__main__":
    unittest.main()
