"""Spark / OnePay: withdrawals must never be counted as pay, and nothing may be counted twice.

Run:  cd finance_manager && python3 -m unittest discover -s tests -v

Uses a throwaway data dir (never ./data). stdlib only.
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name  # must be set before backend.db is imported
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import db  # noqa: E402
from backend.gig_platforms import find_duplicate_gig_entries, reconcile_gig_deposits  # noqa: E402
from backend.importer import preview_import  # noqa: E402
from backend.plaid_sync import normalize_plaid_transaction  # noqa: E402

db.init_db(False)


def _plaid(amount: float, name: str, tid: str = "t1", merchant: str = "") -> dict:
    return {"transaction_id": tid, "amount": amount, "name": name, "merchant_name": merchant, "date": "2026-12-14", "pending": False}


class PlaidSignTests(unittest.TestCase):
    """Plaid sign convention: positive = money OUT, negative = money IN."""

    def test_spark_deposit_is_income(self) -> None:
        tx = normalize_plaid_transaction(_plaid(-25.00, "Spark Driver Payment"), "checking", [])
        self.assertEqual((tx["type"], tx["amount"]), ("income", 25.00))

    def test_withdrawal_is_an_expense_not_income(self) -> None:
        tx = normalize_plaid_transaction(_plaid(150.00, "Jordan Sample Xxxx0000"), "checking", [])
        self.assertEqual((tx["type"], tx["amount"]), ("expense", 150.00))

    def test_bank_side_of_that_withdrawal_is_a_deposit_there(self) -> None:
        # The same money arriving in the bank is income on that account; it is a transfer, which is why Spark must skip it.
        tx = normalize_plaid_transaction(_plaid(-150.00, "Type: ACH Trans Co: One Finance, Inc Name: Jordan Sample"), "checking", [])
        self.assertEqual(tx["type"], "income")


class GigDepositTests(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = db.get_conn()
        self.addCleanup(self.conn.close)
        for t in ("spark_entries", "transactions", "accounts"):
            self.conn.execute(f"DELETE FROM {t}")
        self.conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('disabled_sections', '')")
        self.conn.commit()
        self.onepay = self._acct("Onepay (Spark)", "OnePay")
        self.bank = self._acct("Main Checking", "Example Credit Union")

    # ---- helpers ----
    def _acct(self, name: str, institution: str) -> int:
        cur = self.conn.execute("INSERT INTO accounts (name, institution, type) VALUES (?, ?, 'checking')", (name, institution))
        self.conn.commit()
        return int(cur.lastrowid)

    def _tx(self, acc: int, date: str, typ: str, amount: float, merchant: str, *, transfer: int = 0, source: str = "plaid") -> int:
        cur = self.conn.execute(
            "INSERT INTO transactions (date, description, merchant, type, amount, account_id, is_transfer, source, category)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Other')",
            (date, merchant, merchant, typ, amount, acc, transfer, source))
        self.conn.commit()
        return int(cur.lastrowid)

    def _entry(self, ws: str, we: str, base: float, tips: float = 0.0) -> int:
        cur = self.conn.execute(
            "INSERT INTO spark_entries (platform, week_start, week_end, base_pay, tips, notes) VALUES ('spark', ?, ?, ?, ?, '')",
            (ws, we, base, tips))
        self.conn.commit()
        return int(cur.lastrowid)

    def _total(self) -> float:
        return round(float(self.conn.execute("SELECT COALESCE(SUM(base_pay + tips + incentives), 0) FROM spark_entries").fetchone()[0]), 2)

    # ---- reconcile ----
    def test_deposit_is_logged_but_the_withdrawal_is_not(self) -> None:
        self._tx(self.onepay, "2026-12-14", "income", 25.00, "Spark Driver Payment")
        self._tx(self.onepay, "2026-12-15", "income", 100.00, "Spark Driver Payment")
        self._tx(self.onepay, "2026-12-18", "expense", 90.00, "Jordan Sample Xxxx0000")  # withdrawal out of OnePay
        res = reconcile_gig_deposits(self.conn)
        self.assertEqual(res["logged_count"], 2)
        self.assertEqual(self._total(), 125.00)

    def test_transfer_leg_in_the_bank_is_not_logged_as_pay(self) -> None:
        self._tx(self.onepay, "2026-12-15", "income", 150.00, "Spark Driver Payment")
        self._tx(self.bank, "2026-12-21", "income", 150.00, "Type: ACH Trans Co: One Finance, Inc Name: Jordan Sample", transfer=1)
        res = reconcile_gig_deposits(self.conn)
        self.assertEqual(res["logged_count"], 1)
        self.assertEqual(self._total(), 150.00)
        self.assertEqual(reconcile_gig_deposits(self.conn)["logged_count"], 0, "a second run must not log anything new")

    # ---- clean-up of rows that were already logged ----
    def test_leg_logged_before_it_was_flagged_a_transfer_is_found_and_removed(self) -> None:
        self._tx(self.onepay, "2026-12-15", "income", 100.00, "Spark Driver Payment")
        leg = self._tx(self.bank, "2026-12-21", "income", 150.00, "Type: ACH Trans Co: One Finance, Inc Name: Jordan Sample")
        reconcile_gig_deposits(self.conn)  # the OnePay side has not synced yet, so the leg is not flagged: it gets logged
        self.assertEqual(self._total(), 250.00)
        self.conn.execute("UPDATE transactions SET is_transfer = 1 WHERE id = ?", (leg,))  # the transfer matcher pairs it later
        self.conn.commit()
        pre = find_duplicate_gig_entries(self.conn)
        self.assertEqual((pre["count"], pre["transfer_count"], pre["transfer_amount"]), (1, 1, 150.00))
        self.assertEqual(pre["items"][0]["reason"], "transfer")
        self.assertEqual(self._total(), 250.00, "a preview must not change anything")
        find_duplicate_gig_entries(self.conn, remove=True)
        self.assertEqual(self._total(), 100.00, "only the real deposit is left")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0], 2, "bank transactions are never touched")
        self.assertEqual(reconcile_gig_deposits(self.conn)["logged_count"], 0, "and it is not logged again")

    def test_merged_weekly_row_only_loses_the_transfer_share(self) -> None:
        self._tx(self.onepay, "2026-12-15", "income", 50.00, "Spark Driver Payment")
        leg = self._tx(self.onepay, "2026-12-16", "income", 200.00, "Spark Driver Payment")
        self.conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('spark_deposit_mode', 'weekly')")
        self.conn.commit()
        reconcile_gig_deposits(self.conn)
        self.assertEqual(self._total(), 250.00)
        self.conn.execute("UPDATE transactions SET is_transfer = 1 WHERE id = ?", (leg,))
        self.conn.commit()
        find_duplicate_gig_entries(self.conn, remove=True)
        self.assertEqual(self._total(), 50.00)
        notes = self.conn.execute("SELECT notes FROM spark_entries").fetchone()[0]
        self.assertNotIn(f"tx#{leg}", notes)

    def test_auto_rows_inside_a_hand_logged_week_are_removed_and_the_hand_logged_week_stays(self) -> None:
        manual = self._entry("2026-12-14", "2026-12-20", 200.00, 50.00)  # logged by hand, $250.00 with tips
        # Rows created before the overlap guard existed (the guard would now refuse to create them).
        for i, amt in enumerate((80.00, 170.00)):
            tid = self._tx(self.onepay, f"2026-12-1{4 + i}", "income", amt, "Spark Driver Payment")
            self.conn.execute(
                "INSERT INTO spark_entries (platform, week_start, week_end, base_pay, notes, synced_transaction_id) VALUES ('spark', ?, ?, ?, ?, ?)",
                (f"2026-12-1{4 + i}", f"2026-12-1{4 + i}", amt, f"Auto-recognized Walmart Spark deposit (tx#{tid}): x", tid))
        self.conn.commit()
        self.assertEqual(self._total(), 500.00)
        pre = find_duplicate_gig_entries(self.conn)
        self.assertEqual((pre["count"], pre["overlap_count"], pre["transfer_count"]), (2, 2, 0))
        find_duplicate_gig_entries(self.conn, remove=True)
        self.assertEqual(self._total(), 250.00)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM spark_entries WHERE id = ?", (manual,)).fetchone()[0], 1)
        self.assertEqual(reconcile_gig_deposits(self.conn)["logged_count"], 0, "the overlap guard keeps them out")

    def test_nothing_to_fix_on_clean_data(self) -> None:
        self._tx(self.onepay, "2026-12-23", "income", 20.00, "Spark Driver Payment")
        reconcile_gig_deposits(self.conn)
        self.assertEqual(find_duplicate_gig_entries(self.conn)["count"], 0)


class UnsignedCsvTests(unittest.TestCase):
    """A file that lists every amount as positive and says the direction in a Type column."""

    def _preview(self, csv_text: str) -> list[dict]:
        conn = db.get_conn()
        try:
            res = preview_import(csv_text, "onepay.csv", conn)
        finally:
            conn.close()
        return res["rows"]

    def test_positive_amounts_with_a_type_column(self) -> None:
        rows = self._preview(
            "Date,Description,Amount,Type\n"
            "2026-12-14,Spark Driver Payment,25.00,Deposit\n"
            "2026-12-18,Transfer to bank,150.00,Withdrawal\n"
        )
        by = {r["description"]: r for r in rows}
        self.assertEqual(by["Spark Driver Payment"]["type"], "income")
        self.assertEqual(by["Transfer to bank"]["type"], "expense")
        self.assertEqual(by["Transfer to bank"]["amount"], 150.00)

    def test_signed_amounts_are_left_alone(self) -> None:
        rows = self._preview(
            "Date,Description,Amount,Type\n"
            "2026-12-14,Spark Driver Payment,25.00,Deposit\n"
            "2026-12-18,Transfer to bank,-150.00,Withdrawal\n"
        )
        by = {r["description"]: r for r in rows}
        self.assertEqual(by["Spark Driver Payment"]["type"], "income")
        self.assertEqual(by["Transfer to bank"]["type"], "expense")

    def test_file_without_a_type_column_is_unchanged(self) -> None:
        rows = self._preview("Date,Description,Amount\n2026-12-14,Something,10.00\n")
        self.assertEqual(rows[0]["type"], "income")


if __name__ == "__main__":
    unittest.main()
