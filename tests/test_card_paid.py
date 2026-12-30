"""Credit card / loan "paid" status: checking -> card payments, and the Mark paid bypass.

Covers: (1) an auto-matched (Plaid-style) checking -> card payment marks the card paid, (2) a manual Transfer row
to the card does, (3) a manual link does AND becomes a recognised payment like an auto match, (4) a card -> checking
move (cash advance) never counts as a payment, (5) "Mark paid" for a card the app can't see a payment for: records no
transaction and changes no balance, moves the due date forward, clears the matching reminder, can be undone and does
not skip a second month on a double tap.

Run:  cd finance_manager && python3 -m unittest discover -s tests -v
Throwaway data dir, stdlib only. Every name and number is made up.
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name  # must be set before backend.db is imported
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import db  # noqa: E402
from backend.subscriptions import (  # noqa: E402
    _add_months,
    account_due_override,
    apply_due_override,
    find_account_payment_in_cycle,
    mark_account_paid,
)
from backend.transfer_matcher import link_transactions, match_transfers  # noqa: E402

db.init_db(False)

TODAY = dt.date.today()
YESTERDAY = (TODAY - dt.timedelta(days=1)).isoformat()
LONG_AGO = (TODAY - dt.timedelta(days=9)).isoformat()  # outside the matcher's +/-4 day window, still inside the bill cycle
DUE = TODAY + dt.timedelta(days=3)


class CardPaidTests(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = db.get_conn()
        self.conn.execute("DELETE FROM transactions")
        self.conn.execute("DELETE FROM reminders")
        self.conn.execute("DELETE FROM accounts")
        self.conn.execute("DELETE FROM settings WHERE key = 'due_date_overrides_json'")
        self.ck = self.conn.execute(
            "INSERT INTO accounts (name, institution, type, balance) VALUES ('Test Checking', 'Test Bank', 'checking', 1000)"
        ).lastrowid
        self.cc = self.conn.execute(
            "INSERT INTO accounts (name, institution, type, balance, due_day, mask) VALUES ('Test Rewards Card', 'Other Bank', 'credit_card', 500, ?, '')",
            (TODAY.day,),
        ).lastrowid
        self.conn.commit()

    def tearDown(self) -> None:
        self.conn.close()

    # -- helpers ------------------------------------------------------------------------------------------------
    def tx(self, acct: int, typ: str, amt: float, desc: str, date: str = YESTERDAY, to: int | None = None,
           source: str = "plaid", cat: str = "Other") -> int:
        return self.conn.execute(
            """INSERT INTO transactions (date, account_id, to_account_id, description, merchant, category, type, amount, source, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'cleared')""",
            (date, acct, to, desc, desc, cat, typ, amt, source, ),
        ).lastrowid

    def card(self) -> dict:
        return dict(self.conn.execute("SELECT * FROM accounts WHERE id = ?", (self.cc,)).fetchone())

    def paid(self) -> bool:
        return find_account_payment_in_cycle(self.conn, self.card(), DUE, window_days=25) is not None

    def row(self, tid: int) -> dict:
        return dict(self.conn.execute("SELECT * FROM transactions WHERE id = ?", (tid,)).fetchone())

    # -- checking -> card payments ------------------------------------------------------------------------------
    def test_synced_checking_to_card_payment_marks_card_paid(self) -> None:
        out = self.tx(self.ck, "expense", 200.0, "ONLINE PMT AUTOPAY")
        inn = self.tx(self.cc, "payment", 200.0, "PAYMENT THANK YOU", cat="Credit Card Payment")
        res = match_transfers(self.conn)
        self.assertEqual(res["matched_pairs"], 1)
        funding = self.row(out)
        self.assertEqual((funding["type"], funding["to_account_id"], funding["is_transfer"]), ("payment", self.cc, 1))
        self.assertEqual(self.row(inn)["linked_transaction_id"], out)
        self.assertTrue(self.paid())

    def test_checking_leg_alone_marks_card_paid_when_card_never_shows_it(self) -> None:
        # a payment code on the card account ("Loan 0220" style) lets a lone checking row count
        self.conn.execute("UPDATE accounts SET payment_match_code = 'Loan 0220' WHERE id = ?", (self.cc,))
        self.conn.commit()
        self.assertFalse(self.paid())
        self.tx(self.ck, "expense", 75.0, "Loan 0220")
        self.assertTrue(self.paid())

    def test_manual_transfer_row_to_card_marks_card_paid(self) -> None:
        # what POST /api/transfers stores
        self.assertFalse(self.paid())
        self.tx(self.ck, "transfer", 120.0, "Transfer: Test Checking -> Test Rewards Card", to=self.cc, source="transfer", cat="Transfer")
        self.assertTrue(self.paid())

    def test_manual_link_becomes_a_recognised_payment(self) -> None:
        out = self.tx(self.ck, "expense", 130.0, "card", date=LONG_AGO, source="manual")
        inn = self.tx(self.cc, "payment", 130.0, "card", date=YESTERDAY, source="manual")
        self.assertEqual(match_transfers(self.conn)["matched_pairs"], 0)  # too far apart for the auto matcher
        res = link_transactions(self.conn, out, inn)
        self.assertTrue(res["ok"])
        self.assertTrue(res["upgraded_to_payment"])
        funding = self.row(out)
        self.assertEqual((funding["type"], funding["to_account_id"]), ("payment", self.cc))
        self.assertTrue(self.paid())

    def test_card_to_checking_move_is_a_cash_advance_not_a_payment(self) -> None:
        adv = self.tx(self.cc, "expense", 80.0, "Transfer To Share")
        dep = self.tx(self.ck, "income", 80.0, "From Loan")
        match_transfers(self.conn)
        link_transactions(self.conn, adv, dep)
        self.assertEqual(self.row(dep)["type"], "income")  # never turned into a card payment
        self.assertIsNone(self.row(dep)["to_account_id"])
        self.assertFalse(self.paid())

    # -- the bypass ---------------------------------------------------------------------------------------------
    def test_mark_paid_records_nothing_and_moves_the_due_date(self) -> None:
        before_tx = self.conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        before_bal = self.card()["balance"]
        res = mark_account_paid(self.conn, self.cc, TODAY)
        self.conn.commit()
        self.assertTrue(res["ok"] and res["changed"])
        expect = _add_months(TODAY.replace(day=1), 1, TODAY.day).isoformat()
        self.assertEqual(res["next_due"], expect)
        self.assertEqual(account_due_override(self.conn, self.card()).isoformat(), expect)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0], before_tx)
        self.assertEqual(self.card()["balance"], before_bal)

    def test_mark_paid_takes_the_bill_off_my_day_and_undo_brings_it_back(self) -> None:
        from backend.analytics import compute_my_day  # noqa: PLC0415

        def listed() -> bool:
            md = compute_my_day(self.conn)
            return any(b.get("kind") == "account" and int(b["id"]) == self.cc for b in md.get("bills_due") or [])

        self.assertTrue(listed(), "a card due today with no visible payment is an open bill")
        mark_account_paid(self.conn, self.cc, TODAY)
        self.conn.commit()
        self.assertFalse(listed())
        apply_due_override(self.conn, f"acc:{self.cc}", None)  # the "x" next to "Next due ... (set by you)"
        self.conn.commit()
        self.assertTrue(listed())

    def test_mark_paid_twice_does_not_skip_another_month(self) -> None:
        first = mark_account_paid(self.conn, self.cc, TODAY)
        self.conn.commit()
        second = mark_account_paid(self.conn, self.cc, TODAY)
        self.assertTrue(second["ok"])
        self.assertFalse(second["changed"])
        self.assertEqual(second["next_due"], first["next_due"])

    def test_mark_paid_clears_the_matching_reminder_only(self) -> None:
        mine = self.conn.execute(
            "INSERT INTO reminders (title, notes, due_date) VALUES ('Pay Test Rewards Card bill', '', ?)", (TODAY.isoformat(),)
        ).lastrowid
        other = self.conn.execute(
            "INSERT INTO reminders (title, notes, due_date) VALUES ('Pay electric bill', '', ?)", (TODAY.isoformat(),)
        ).lastrowid
        self.conn.commit()
        res = mark_account_paid(self.conn, self.cc, TODAY)
        self.conn.commit()
        self.assertEqual(res["reminders_cleared"], 1)
        done = lambda i: self.conn.execute("SELECT is_completed FROM reminders WHERE id = ?", (i,)).fetchone()[0]  # noqa: E731
        self.assertEqual(done(mine), 1)
        self.assertEqual(done(other), 0)

    def test_mark_paid_needs_a_due_day_and_a_card_or_loan(self) -> None:
        self.conn.execute("UPDATE accounts SET due_day = NULL WHERE id = ?", (self.cc,))
        self.conn.commit()
        self.assertFalse(mark_account_paid(self.conn, self.cc, TODAY)["ok"])
        self.assertFalse(mark_account_paid(self.conn, self.ck, TODAY)["ok"])
        self.assertFalse(mark_account_paid(self.conn, 999999, TODAY)["ok"])


if __name__ == "__main__":
    unittest.main()
