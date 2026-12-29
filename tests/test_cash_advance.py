"""Cash advance detection: card advances, their fees, advance apps, the transfer-matcher fix and the undo safety net.

Run:  cd finance_manager && python3 -m unittest discover -s tests -v

Uses a throwaway data dir (never ./data). stdlib only. All fixtures are made up; nothing here comes from real data.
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
from backend.cash_advance import (  # noqa: E402
    CASH_CAT,
    FEE_CAT,
    apply_findings,
    auto_classify_cash_advances,
    detect_cash_advances,
    detect_for_conn,
    mark_transaction,
    parse_keywords,
    repair_misclassified_advances,
)
from backend.dup_automation import undo_run  # noqa: E402
from backend.transfer_matcher import match_transfers  # noqa: E402

db.init_db(False)

TODAY = dt.date(2026, 12, 30)
ACCOUNTS = [
    {"id": 1, "name": "Everyday Checking", "type": "checking"},
    {"id": 2, "name": "Blue Card", "type": "credit_card"},
    {"id": 3, "name": "Green Card", "type": "credit_card"},
    {"id": 4, "name": "Rainy Day Savings", "type": "savings"},
]


def _d(days_ago: int) -> str:
    return (TODAY - dt.timedelta(days=days_ago)).isoformat()


def T(tid: int, days_ago: int, aid: int | None, ttype: str, amount: float, desc: str, *, cat: str = "Other", tr: int = 0,
      link: int | None = None, mo: int = 0, to: int | None = None) -> dict:
    return {"id": tid, "date": _d(days_ago), "account_id": aid, "to_account_id": to, "description": desc, "merchant": desc, "category": cat,
            "type": ttype, "amount": amount, "is_transfer": tr, "linked_transaction_id": link, "manual_override": mo}


def detect(rows: list[dict], **kw):
    return detect_cash_advances(rows, ACCOUNTS, today=TODAY, **kw)


def by_sub(findings: list[dict], sub: str) -> list[dict]:
    return [f for f in findings if f["subtype"] == sub]


# A card advance moved into checking, as a bank that never says "cash advance" reports it (both legs matched as a transfer).
def pair(card_id: int = 10, cash_id: int = 11, days_ago: int = 3, amount: float = 80.0, *, buggy: bool = False, card_aid: int = 2) -> list[dict]:
    return [
        T(card_id, days_ago, card_aid, "expense", amount, "Online Transfer To Share / 0001", tr=1, link=cash_id),
        T(cash_id, days_ago, 1, "payment" if buggy else "income", amount, "From Loan 0002", tr=1, link=card_id, to=card_aid if buggy else None),
    ]


class TextRules(unittest.TestCase):
    def test_cash_advance_text_on_a_card_is_high_and_auto_ok(self) -> None:
        f = detect([T(1, 2, 2, "expense", 200.0, "CASH ADVANCE ATM #1234")])
        self.assertEqual([(x["subtype"], x["confidence"], x["auto_ok"]) for x in f], [("card_text", "high", True)])
        self.assertEqual(f[0]["changes"][1], {"category": CASH_CAT})

    def test_convenience_check_and_user_keywords(self) -> None:
        self.assertEqual(by_sub(detect([T(1, 2, 2, "expense", 300.0, "CONVENIENCE CHECK 1042")]), "card_text")[0]["confidence"], "high")
        self.assertEqual(detect([T(1, 2, 2, "expense", 50.0, "ACME BANK CASHPLUS")]), [])
        self.assertEqual(len(by_sub(detect([T(1, 2, 2, "expense", 50.0, "ACME BANK CASHPLUS")], keywords=["cashplus"]), "card_text")), 1)

    def test_false_friends_are_ignored(self) -> None:
        rows = [
            T(1, 2, 2, "expense", 64.0, "ADVANCE AUTO PARTS #123"),
            T(2, 2, 2, "expense", 500.0, "BALANCE TRANSFER"),
            T(3, 2, 2, "expense", 12.0, "CASH BACK REWARD"),
            T(4, 2, 1, "income", 40.0, "Zelle payment from Dave Smith"),
            T(5, 2, 1, "income", 15.0, "CASH APP"),
        ]
        self.assertEqual(detect(rows), [])

    def test_atm_cash_is_medium_on_a_card_and_nothing_on_checking(self) -> None:
        f = detect([T(1, 2, 2, "expense", 100.0, "ATM WITHDRAWAL MAIN ST"), T(2, 2, 1, "expense", 60.0, "ATM WITHDRAWAL MAIN ST")])
        self.assertEqual([(x["subtype"], x["confidence"], x["auto_ok"], x["transaction_ids"]) for x in f], [("card_cash", "medium", False, [1])])
        self.assertEqual(detect([T(1, 2, 2, "expense", 3.0, "ATM FEE SURCHARGE")]), [])

    def test_only_generic_categories_are_auto_applied(self) -> None:
        f = detect([T(1, 2, 2, "expense", 200.0, "CASH ADVANCE", cat="Groceries")])
        self.assertEqual((f[0]["confidence"], f[0]["auto_ok"]), ("high", False))

    def test_protected_dismissed_and_finished_rows_are_left_alone(self) -> None:
        row = T(1, 2, 2, "expense", 200.0, "CASH ADVANCE")
        self.assertEqual(detect([dict(row, manual_override=1)]), [])
        self.assertEqual(detect([row], is_locked=lambda tid, d: tid == 1), [])
        self.assertEqual(detect([row], dismissed=["ca:card_text:1"]), [])
        self.assertEqual(detect([dict(row, category=CASH_CAT)]), [])

    def test_old_rows_are_outside_the_lookback(self) -> None:
        self.assertEqual(detect([T(1, 400, 2, "expense", 200.0, "CASH ADVANCE")]), [])

    def test_parse_keywords(self) -> None:
        self.assertEqual(parse_keywords("Cash Plus, ; xx,  quick  cash \n cash plus"), ["cash plus", "quick cash"])


class FeesAndPairs(unittest.TestCase):
    def test_pair_without_any_advance_wording_is_found_from_its_structure(self) -> None:
        f = detect(pair())
        self.assertEqual([(x["subtype"], x["confidence"], x["transaction_ids"], x["auto_ok"]) for x in f], [("card_pair", "high", [10, 11], True)])

    def test_mislabelled_deposit_is_restored_by_the_finding(self) -> None:
        f = detect(pair(buggy=True))[0]
        self.assertEqual(f["changes"][11], {"category": CASH_CAT, "type": "income", "to_account_id": None})
        self.assertEqual(f["changes"][10], {"category": CASH_CAT})

    def test_pair_with_plain_wording_needs_review(self) -> None:
        rows = [T(10, 3, 2, "expense", 75.0, "Purchase", tr=1, link=11), T(11, 3, 1, "income", 75.0, "Deposit", tr=1, link=10)]
        f = detect(rows)
        self.assertEqual((f[0]["subtype"], f[0]["confidence"], f[0]["auto_ok"]), ("card_pair", "medium", False))

    def test_a_real_card_payment_is_not_an_advance(self) -> None:
        rows = [T(10, 3, 2, "payment", 50.0, "Payment Thank You", tr=1, link=11), T(11, 3, 1, "payment", 50.0, "Online Pmt", tr=1, link=10, to=2)]
        self.assertEqual(detect(rows), [])

    def test_fee_links_to_the_advance_on_the_same_card_only(self) -> None:
        rows = pair() + [T(12, 3, 2, "expense", 10.0, "CASH ADVANCE FEE"), T(13, 3, 3, "expense", 10.0, "CASH ADV FEE"), T(14, 13, 2, "expense", 10.0, "CASH ADVANCE FEE")]
        f = detect(rows)
        adv = by_sub(f, "card_pair")[0]
        self.assertEqual(adv["fee_ids"], [12])
        self.assertEqual(adv["changes"][12], {"category": FEE_CAT})
        self.assertEqual(sorted(x["transaction_ids"][0] for x in by_sub(f, "fee")), [13, 14])  # another card / ten days later: separate fee findings

    def test_fee_is_also_linked_to_an_advance_already_marked(self) -> None:
        rows = [T(10, 3, 2, "expense", 80.0, "Transfer", cat=CASH_CAT, tr=1, link=11), T(11, 3, 1, "income", 80.0, "From Loan", cat=CASH_CAT, tr=1, link=10),
                T(12, 3, 2, "expense", 10.0, "CASH ADVANCE FEE")]
        f = detect(rows)
        self.assertEqual([(x["subtype"], x["transaction_ids"]) for x in f], [("fee", [12])])

    def test_interest_and_reversal(self) -> None:
        f = detect([T(1, 2, 2, "expense", 4.2, "CASH ADVANCE INTEREST CHARGE"), T(2, 1, 2, "payment", 10.0, "CASH ADVANCE FEE REVERSAL")])
        self.assertEqual(sorted((x["subtype"], x["changes"][x["transaction_ids"][0]].get("type")) for x in f), [("fee", None), ("fee_reversal", "refund")])

    def test_fee_text_is_never_read_as_an_advance(self) -> None:
        f = detect([T(1, 2, 2, "expense", 10.0, "CASH ADVANCE FEE")])
        self.assertEqual([x["subtype"] for x in f], ["fee"])

    def test_orphan_fee_flags_the_biggest_charge_as_cash_like(self) -> None:
        rows = [T(1, 2, 2, "expense", 150.0, "WESTERN UNION"), T(2, 2, 2, "expense", 30.0, "Grocery Store"), T(3, 2, 2, "expense", 10.0, "CASH ADVANCE FEE")]
        f = detect(rows)
        self.assertEqual([(x["subtype"], x["confidence"], x["auto_ok"], x["transaction_ids"]) for x in f], [("cash_like", "medium", False, [1, 3])])
        tie = detect([T(1, 2, 2, "expense", 150.0, "A"), T(2, 2, 2, "expense", 150.0, "B"), T(3, 2, 2, "expense", 10.0, "CASH ADVANCE FEE")])
        self.assertEqual([x["subtype"] for x in tie], ["fee"])


class AdvanceApps(unittest.TestCase):
    def test_app_deposit_is_review_only_and_keeps_out_of_income(self) -> None:
        f = detect([T(1, 5, 1, "income", 100.0, "EARNIN PAYMENT")])
        self.assertEqual([(x["subtype"], x["confidence"], x["auto_ok"]) for x in f], [("app_advance", "medium", False)])
        self.assertEqual(f[0]["changes"][1], {"category": CASH_CAT, "is_transfer": 1})

    def test_repayment_is_linked_and_the_tip_becomes_a_fee_row(self) -> None:
        f = detect([T(1, 20, 1, "income", 100.0, "EARNIN DEPOSIT"), T(2, 5, 1, "expense", 105.0, "EARNIN PAYBACK")])
        self.assertEqual(len(f), 1)
        self.assertEqual((f[0]["repayment_id"], f[0]["transaction_ids"]), (2, [1, 2]))
        self.assertEqual(f[0]["changes"][2], {"category": CASH_CAT, "is_transfer": 1})
        self.assertEqual([(c["amount"], c["category"], c["account_id"], c["for"]) for c in f[0]["create"]], [(5.0, FEE_CAT, None, 2)])

    def test_late_or_short_repayment_is_not_linked(self) -> None:
        late = detect([T(1, 70, 1, "income", 100.0, "EARNIN DEPOSIT"), T(2, 5, 1, "expense", 100.0, "EARNIN PAYBACK")])
        self.assertIsNone(late[0]["repayment_id"])
        short = detect([T(1, 20, 1, "income", 100.0, "EARNIN DEPOSIT"), T(2, 5, 1, "expense", 60.0, "EARNIN PAYBACK")])
        self.assertIsNone(short[0]["repayment_id"])

    def test_repayment_of_an_advance_marked_earlier(self) -> None:
        f = detect([T(1, 20, 1, "income", 100.0, "EARNIN DEPOSIT", cat=CASH_CAT, tr=1), T(2, 5, 1, "expense", 100.0, "EARNIN PAYBACK")])
        self.assertEqual([(x["subtype"], x["repayment_id"], x["create"]) for x in f], [("app_repayment", 2, [])])


class DbCase(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = db.get_conn()
        for t in ("transactions", "detector_runs", "detector_dismissals", "record_locks", "import_logs"):
            self.conn.execute(f"DELETE FROM {t}")
        self.conn.execute("DELETE FROM accounts")
        self.conn.execute("INSERT INTO accounts (id, name, type, credit_limit) VALUES (1, 'Everyday Checking', 'checking', NULL)")
        self.conn.execute("INSERT INTO accounts (id, name, type, credit_limit) VALUES (2, 'Blue Card', 'credit_card', 1000)")
        self._set("exp_smart_detectors_enabled", "true")
        self._set("exp_cash_advance_mode", "review")
        self._set("cash_advance_keywords", "")
        self.conn.commit()

    def tearDown(self) -> None:
        self.conn.close()

    def _set(self, key: str, value: str) -> None:
        self.conn.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
        self.conn.commit()

    def _add(self, row: dict) -> int:
        self.conn.execute(
            """INSERT INTO transactions (id, date, account_id, to_account_id, description, merchant, category, type, amount, source,
                                         is_transfer, linked_transaction_id, manual_override)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'plaid', ?, ?, ?)""",
            (row["id"], row["date"], row["account_id"], row["to_account_id"], row["description"], row["merchant"], row["category"], row["type"],
             row["amount"], row["is_transfer"], row["linked_transaction_id"], row["manual_override"]))
        self.conn.commit()
        return row["id"]

    def _row(self, tid: int) -> dict:
        return dict(self.conn.execute("SELECT * FROM transactions WHERE id = ?", (tid,)).fetchone())

    def _unmatched_pair(self, *, buggy: bool = False) -> None:
        rows = pair(buggy=buggy)
        for r in rows:
            r.update(is_transfer=0 if not buggy else 1, linked_transaction_id=None if not buggy else r["linked_transaction_id"])
            self._add(r)

    def _totals(self) -> tuple[float, float]:
        inc = self.conn.execute("SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE COALESCE(is_transfer, 0) = 0 AND type IN ('income','deposit','refund')").fetchone()[0]
        spd = self.conn.execute("SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE COALESCE(is_transfer, 0) = 0 AND type IN ('expense','payment')").fetchone()[0]
        return round(inc, 2), round(spd, 2)


class TransferMatcher(DbCase):
    def test_a_cash_advance_is_not_turned_into_a_card_payment(self) -> None:
        self._unmatched_pair()
        self.assertEqual(match_transfers(self.conn)["matched_pairs"], 1)
        cash = self._row(11)
        self.assertEqual((cash["type"], cash["to_account_id"], cash["is_transfer"]), ("income", None, 1))
        self.assertEqual(self._row(10)["type"], "expense")
        self.assertEqual(self._totals(), (0.0, 0.0))  # a matched advance is neither income nor spending

    def test_a_real_card_payment_is_still_upgraded(self) -> None:
        self._add(T(20, 2, 2, "payment", 50.0, "Payment Thank You") | {"is_transfer": 0})
        self._add(T(21, 2, 1, "expense", 50.0, "Online Pmt Card") | {"is_transfer": 0})
        match_transfers(self.conn)
        r = self._row(21)
        self.assertEqual((r["type"], r["to_account_id"]), ("payment", 2))

    def test_old_mislabelled_pair_is_repaired_and_the_repair_can_be_undone(self) -> None:
        self._unmatched_pair(buggy=True)
        match_transfers(self.conn)
        self.assertEqual((self._row(11)["type"], self._row(11)["to_account_id"]), ("income", None))
        run = self.conn.execute("SELECT * FROM detector_runs WHERE kind = 'cash_advance'").fetchone()
        self.assertEqual(run["trigger"], "repair")
        self.assertEqual(undo_run(self.conn, run["run_id"])["restored"], 1)
        self.assertEqual(self._row(11)["type"], "payment")
        match_transfers(self.conn)  # an undone repair is remembered, not redone
        self.assertEqual(self._row(11)["type"], "payment")

    def test_repair_skips_hand_edited_rows_and_real_payments(self) -> None:
        self._unmatched_pair(buggy=True)
        self.conn.execute("UPDATE transactions SET manual_override = 1 WHERE id = 11")
        self.conn.commit()
        self.assertEqual(repair_misclassified_advances(self.conn), 0)
        self.conn.execute("DELETE FROM transactions")
        self._add(T(20, 2, 2, "payment", 50.0, "Payment Thank You", tr=1, link=21))
        self._add(T(21, 2, 1, "payment", 50.0, "Online Pmt", tr=1, link=20, to=2))
        self.assertEqual(repair_misclassified_advances(self.conn), 0)
        self.assertEqual(self._row(21)["type"], "payment")


class ApplyAndAutomation(DbCase):
    def _scenario(self) -> None:
        self._unmatched_pair()
        match_transfers(self.conn)
        self._add(T(12, 3, 2, "expense", 10.0, "CASH ADVANCE FEE") | {"is_transfer": 0})
        self._add(T(13, 2, 2, "expense", 100.0, "ATM WITHDRAWAL MAIN ST") | {"is_transfer": 0})
        self._add(T(14, 6, 1, "income", 50.0, "EARNIN DEPOSIT") | {"is_transfer": 0})

    def test_apply_marks_the_rows_and_totals_stay_honest(self) -> None:
        self._scenario()
        before = self._totals()
        self.assertEqual(before, (50.0, 110.0))  # the app deposit counts as income and the fee + ATM as spending until marked
        findings = detect_for_conn(self.conn, today=TODAY)
        self.assertEqual(sorted(f["subtype"] for f in findings), ["app_advance", "card_cash", "card_pair"])
        res = apply_findings(self.conn, findings)
        self.assertEqual(res["count"], 3)
        self.assertEqual((self._row(10)["category"], self._row(11)["category"], self._row(12)["category"], self._row(13)["category"]),
                         (CASH_CAT, CASH_CAT, FEE_CAT, CASH_CAT))
        self.assertEqual(self._totals(), (0.0, 110.0))  # the app advance is no longer income; fee and ATM cash are real spending
        self.assertEqual(detect_for_conn(self.conn, today=TODAY), [])  # idempotent
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM categories WHERE name IN (?, ?)", (CASH_CAT, FEE_CAT)).fetchone()[0], 2)

    def test_undo_restores_exactly_and_leaves_hand_edits_alone(self) -> None:
        self._scenario()
        snap = {i: self._row(i) for i in (10, 11, 12, 13, 14)}
        run_id = apply_findings(self.conn, detect_for_conn(self.conn, today=TODAY))["run_id"]
        self.conn.execute("UPDATE transactions SET category = 'Groceries' WHERE id = 13")  # the user re-categorised this one afterwards
        self.conn.commit()
        res = undo_run(self.conn, run_id)
        self.assertEqual(res["skipped"], 1)
        for i in (10, 11, 12, 14):
            self.assertEqual(self._row(i), snap[i], f"row {i} was not restored")
        self.assertEqual(self._row(13)["category"], "Groceries")

    def test_repayment_tip_row_is_created_and_removed_on_undo(self) -> None:
        self._add(T(1, 20, 1, "income", 100.0, "EARNIN DEPOSIT") | {"is_transfer": 0})
        self._add(T(2, 5, 1, "expense", 105.0, "EARNIN PAYBACK") | {"is_transfer": 0})
        run_id = apply_findings(self.conn, detect_for_conn(self.conn, today=TODAY))["run_id"]
        tip = self.conn.execute("SELECT * FROM transactions WHERE source = 'cash_advance'").fetchone()
        self.assertEqual((tip["amount"], tip["category"], tip["account_id"]), (5.0, FEE_CAT, None))
        self.assertEqual(self._totals(), (0.0, 5.0))
        undo_run(self.conn, run_id)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM transactions WHERE source = 'cash_advance'").fetchone()[0], 0)
        self.assertEqual(self._totals(), (100.0, 105.0))

    def test_protected_rows_are_skipped(self) -> None:
        self._add(T(1, 2, 2, "expense", 200.0, "CASH ADVANCE", mo=1) | {"is_transfer": 0})
        self._add(T(2, 2, 2, "expense", 150.0, "CASH ADVANCE") | {"is_transfer": 0})
        self.conn.execute("INSERT INTO record_locks (table_name, record_id, scope, reason) VALUES ('transactions', 2, 'record', 'test')")
        self.conn.commit()
        self.assertEqual(detect_for_conn(self.conn, today=TODAY), [])

    def test_mode_gate_and_auto_only_applies_high_confidence_card_findings(self) -> None:
        self._scenario()
        for mode in ("off", "review"):
            self._set("exp_cash_advance_mode", mode)
            self.assertEqual(auto_classify_cash_advances(self.conn).get("count"), 0)
            self.assertEqual(self._row(10)["category"], "Other")
        self._set("exp_cash_advance_mode", "auto")
        self._set("exp_smart_detectors_enabled", "false")
        self.assertEqual(auto_classify_cash_advances(self.conn).get("count"), 0)
        self._set("exp_smart_detectors_enabled", "true")
        res = auto_classify_cash_advances(self.conn)
        self.assertEqual(res["count"], 1)  # the card pair, with its fee folded in
        self.assertEqual((self._row(10)["category"], self._row(11)["category"], self._row(12)["category"]), (CASH_CAT, CASH_CAT, FEE_CAT))
        self.assertEqual((self._row(13)["category"], self._row(14)["category"]), ("Other", "Other"))  # ATM cash + the app deposit wait for review
        self.assertEqual(self._row(14)["is_transfer"], 0)

    def test_off_hides_findings_from_smart_detectors(self) -> None:
        from backend.smart_detectors import run_all_detectors
        self._scenario()
        self.assertEqual(run_all_detectors(self.conn)["summary"]["cash_advances"], 3)
        self._set("exp_cash_advance_mode", "off")
        out = run_all_detectors(self.conn)
        self.assertEqual((out["summary"]["cash_advances"], out["cash_advances"]), (0, []))

    def test_editor_mark_and_unmark(self) -> None:
        self._add(T(1, 2, 2, "expense", 90.0, "Mystery Cash Thing") | {"is_transfer": 0})
        self._add(T(2, 2, 1, "income", 40.0, "Some Deposit") | {"is_transfer": 0})
        mark_transaction(self.conn, 1, True)
        mark_transaction(self.conn, 2, True)
        self.assertEqual((self._row(1)["category"], self._row(1)["is_transfer"]), (CASH_CAT, 0))   # card charge: counts as spending
        self.assertEqual((self._row(2)["category"], self._row(2)["is_transfer"]), (CASH_CAT, 1))   # unmatched deposit: not income
        mark_transaction(self.conn, 2, False)
        self.assertEqual((self._row(2)["category"], self._row(2)["is_transfer"]), ("Other", 0))
        self.conn.execute("INSERT INTO record_locks (table_name, record_id, scope, reason) VALUES ('transactions', 1, 'record', 'test')")
        self.conn.commit()
        with self.assertRaises(ValueError):
            mark_transaction(self.conn, 1, False)

    def test_card_summary_shows_advances_and_costs(self) -> None:
        from backend.analytics import fetch_accounts_summary
        self._add(T(1, 2, 2, "expense", 200.0, "Cash", cat=CASH_CAT) | {"is_transfer": 0, "date": dt.date.today().isoformat()})
        self._add(T(2, 2, 2, "expense", 10.0, "Fee", cat=FEE_CAT) | {"is_transfer": 0, "date": dt.date.today().isoformat()})
        card = next(a for a in fetch_accounts_summary(self.conn)["accounts"] if a["id"] == 2)
        self.assertEqual((card["cash_advance_90d"], card["cash_advance_fees_90d"]), (200.0, 10.0))


class PaymentChecks(DbCase):
    """Things that used to read a card advance as a payment toward the card."""

    CARD = {"id": 2, "name": "Blue Card", "institution": "", "monthly_payment": 80.0}

    def _paid(self):
        from backend.subscriptions import find_account_payment_in_cycle
        return find_account_payment_in_cycle(self.conn, self.CARD, dt.date.today() + dt.timedelta(days=1))

    def test_a_cash_advance_does_not_mark_the_card_bill_as_paid(self) -> None:
        self._unmatched_pair()
        match_transfers(self.conn)
        self.conn.execute("UPDATE transactions SET date = ?", (dt.date.today().isoformat(),))
        self.conn.commit()
        self.assertIsNone(self._paid())

    def test_a_real_payment_still_marks_it_paid(self) -> None:
        self._add(T(20, 2, 2, "payment", 80.0, "Payment Thank You") | {"is_transfer": 0, "date": dt.date.today().isoformat()})
        self._add(T(21, 2, 1, "expense", 80.0, "Online Pmt Card") | {"is_transfer": 0, "date": dt.date.today().isoformat()})
        match_transfers(self.conn)
        self.assertIsNotNone(self._paid())

    def test_marking_the_card_leg_also_repairs_the_deposit_leg(self) -> None:
        self._unmatched_pair(buggy=True)
        mark_transaction(self.conn, 10, True)
        cash = self._row(11)
        self.assertEqual((cash["type"], cash["to_account_id"], cash["category"]), ("income", None, CASH_CAT))
        self.assertEqual(self._row(10)["category"], CASH_CAT)


# ---------------------------------------------------------------------------------------------- JS parity
SCENARIOS: dict[str, list[dict]] = {
    "card_text": [T(1, 2, 2, "expense", 200.0, "CASH ADVANCE ATM #1234")],
    "pair_plain": pair(),
    "pair_buggy_with_fees": pair(buggy=True) + [T(12, 3, 2, "expense", 10.0, "CASH ADVANCE FEE"), T(13, 3, 3, "expense", 10.0, "CASH ADV FEE"), T(14, 13, 2, "expense", 10.0, "CASH ADVANCE FEE")],
    "pair_unhinted": [T(10, 3, 2, "expense", 75.0, "Purchase", tr=1, link=11), T(11, 3, 1, "income", 75.0, "Deposit", tr=1, link=10)],
    "real_payment": [T(10, 3, 2, "payment", 50.0, "Payment Thank You", tr=1, link=11), T(11, 3, 1, "payment", 50.0, "Online Pmt", tr=1, link=10, to=2)],
    "already_marked_then_fee": [T(10, 3, 2, "expense", 80.0, "Transfer", cat=CASH_CAT, tr=1, link=11), T(11, 3, 1, "income", 80.0, "From Loan", cat=CASH_CAT, tr=1, link=10), T(12, 3, 2, "expense", 10.0, "CASH ADVANCE FEE")],
    "false_friends": [T(1, 2, 2, "expense", 64.0, "ADVANCE AUTO PARTS #123"), T(2, 2, 2, "expense", 500.0, "BALANCE TRANSFER"), T(3, 2, 2, "expense", 12.0, "CASH BACK REWARD"),
                      T(4, 2, 1, "income", 40.0, "Zelle payment from Dave Smith"), T(5, 2, 1, "income", 15.0, "CASH APP")],
    "atm": [T(1, 2, 2, "expense", 100.0, "ATM WITHDRAWAL MAIN ST"), T(2, 2, 1, "expense", 60.0, "ATM WITHDRAWAL MAIN ST"), T(3, 2, 2, "expense", 3.0, "ATM FEE SURCHARGE")],
    "interest_and_reversal": [T(1, 2, 2, "expense", 4.2, "CASH ADVANCE INTEREST CHARGE"), T(2, 1, 2, "payment", 10.0, "CASH ADVANCE FEE REVERSAL")],
    "orphan_fee": [T(1, 2, 2, "expense", 150.0, "WESTERN UNION"), T(2, 2, 2, "expense", 30.0, "Grocery Store"), T(3, 2, 2, "expense", 10.0, "CASH ADVANCE FEE")],
    "orphan_tie": [T(1, 2, 2, "expense", 150.0, "A"), T(2, 2, 2, "expense", 150.0, "B"), T(3, 2, 2, "expense", 10.0, "CASH ADVANCE FEE")],
    "app_repaid_with_tip": [T(1, 20, 1, "income", 100.0, "EARNIN DEPOSIT"), T(2, 5, 1, "expense", 105.0, "EARNIN PAYBACK")],
    "app_repaid_late": [T(1, 70, 1, "income", 100.0, "EARNIN DEPOSIT"), T(2, 5, 1, "expense", 100.0, "EARNIN PAYBACK")],
    "app_known_then_repaid": [T(1, 20, 1, "income", 100.0, "EARNIN DEPOSIT", cat=CASH_CAT, tr=1), T(2, 5, 1, "expense", 100.0, "EARNIN PAYBACK")],
    "protected": [T(1, 2, 2, "expense", 200.0, "CASH ADVANCE", mo=1), T(2, 3, 2, "expense", 90.0, "CONVENIENCE CHECK 7")],
    "non_generic_category": [T(1, 2, 2, "expense", 200.0, "CASH ADVANCE", cat="Groceries")],
    "two_apps_and_a_card": [T(1, 9, 1, "income", 25.0, "Brigit Inc"), T(2, 8, 1, "income", 60.0, "MoneyLion Instacash"), T(3, 4, 1, "expense", 25.0, "BRIGIT PAYMENT"),
                            T(4, 3, 3, "expense", 20.0, "Cash Disbursement Branch")],
}
PARITY_KEYWORDS = ["cashplus"]
SCENARIOS["custom_keyword"] = [T(1, 2, 2, "expense", 50.0, "ACME BANK CASHPLUS")]


def _shape(findings: list[dict]) -> list:
    return json.loads(json.dumps([
        {k: f[k] for k in ("subtype", "confidence", "transaction_ids", "fee_ids", "repayment_id", "auto_ok", "changes", "create", "fingerprint", "date", "amount")}
        for f in findings
    ]))


class JsParity(unittest.TestCase):
    """static/cash_advance_rules.js (used by the mobile PWA) must reach the same findings as the Python detector."""

    def test_same_findings_in_python_and_js(self) -> None:
        import shutil
        import subprocess
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        today_day = (TODAY - dt.date(1970, 1, 1)).days
        script = (
            "const r=require(process.argv[1]);const inp=JSON.parse(require('fs').readFileSync(0,'utf8'));const out={};"
            "for(const k of Object.keys(inp.sc)){out[k]=r.detect(inp.sc[k],inp.acc,{today:%d,keywords:inp.kw});}"
            "process.stdout.write(JSON.stringify(out));" % today_day
        )
        js_path = str(Path(__file__).resolve().parent.parent / "static" / "cash_advance_rules.js")
        res = subprocess.run([node, "-e", script, js_path], input=json.dumps({"sc": SCENARIOS, "acc": ACCOUNTS, "kw": PARITY_KEYWORDS}),
                             capture_output=True, text=True, timeout=30)
        self.assertEqual(res.returncode, 0, res.stderr)
        js = json.loads(res.stdout)
        for name, rows in SCENARIOS.items():
            py = _shape(detect_cash_advances(rows, ACCOUNTS, keywords=PARITY_KEYWORDS, today=TODAY))
            self.assertEqual(_shape(js[name]), py, f"scenario {name} differs between Python and JS")
        self.assertTrue(any(js[n] for n in js), "the parity scenarios found nothing at all")


if __name__ == "__main__":
    unittest.main()
