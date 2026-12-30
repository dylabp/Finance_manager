"""Statement reconciliation: a card statement confirms purchases an iPhone Shortcut already logged (no copies).

Run:  cd finance_manager && python3 -m unittest tests.test_statement_reconcile -v

Pure rules (backend/statement_reconcile.py) are run against the JS twin (static/statement_reconcile.js) under node, then the
importer is exercised end to end on a scratch database. All merchants, names and amounts here are made up.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name  # must be set before backend.db is imported
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend import db  # noqa: E402
from backend import statement_reconcile as sr  # noqa: E402
from backend.importer import (  # noqa: E402
    commit_import,
    delete_import_batch,
    preview_delete_import_batch,
    preview_import,
    tap_already_recorded,
)

db.init_db(False)

JS = ROOT / "static" / "statement_reconcile.js"
NODE = shutil.which("node")

APPLE_CSV = (
    "Transaction Date,Clearing Date,Description,Merchant,Category,Type,Amount (USD),Purchased By\n"
    "12/01/2026,12/02/2026,BLUE FERN CAFE 1234 SPRINGFIELD ZZ,Blue Fern Cafe,Restaurants,Purchase,12.50,Test User\n"
    "12/03/2026,12/04/2026,NORTHWIND FUEL 5678 SPRINGFIELD ZZ,Northwind Fuel,Gas,Purchase,41.20,Test User\n"
    "12/05/2026,12/06/2026,ACME HARDWARE 9012 SPRINGFIELD ZZ,Acme Hardware,Shopping,Purchase,30.00,Test User\n"
    "12/07/2026,12/08/2026,ACH DEPOSIT INTERNET TRANSFER,Payment,Payment,Payment,-200.00,Test User\n"
    "12/09/2026,12/10/2026,GLOBEX RETURNS 3456,Globex,Shopping,Credit,-8.00,Test User\n"
)


def tx(i, date, merchant, amount, type_="expense", source="ios_shortcut", description=None):
    return {"id": i, "date": date, "merchant": merchant, "description": description or merchant, "amount": amount, "type": type_, "source": source}


# Each scenario feeds the SAME inputs to the Python and the JS implementation.
SCENARIOS = [
    {   # exact: store number noise in the statement text, 1 day apart
        "rows": [{"date": "2026-12-02", "merchant": "Blue Fern Cafe", "description": "BLUE FERN CAFE 1234 SPRINGFIELD ZZ", "amount": 12.5, "type": "expense"}],
        "cands": [tx(10, "2026-12-01", "Blue Fern Cafe", 12.5)],
    },
    {   # tip = likely; gas hold = likely
        "rows": [
            {"date": "2026-12-02", "merchant": "Blue Fern Cafe", "description": "BLUE FERN CAFE", "amount": 15.0, "type": "expense"},
            {"date": "2026-12-04", "merchant": "Northwind Fuel", "description": "NORTHWIND FUEL 5678", "amount": 41.2, "type": "expense"},
        ],
        "cands": [tx(10, "2026-12-02", "Blue Fern Cafe", 12.5), tx(11, "2026-12-03", "Northwind Fuel", 1.0)],
    },
    {   # too far apart, other shop, other direction, tip too large: nothing pairs
        "rows": [
            {"date": "2026-12-09", "merchant": "Blue Fern Cafe", "description": "BLUE FERN CAFE", "amount": 12.5, "type": "expense"},
            {"date": "2026-12-02", "merchant": "Acme Hardware", "description": "ACME HARDWARE", "amount": 12.5, "type": "expense"},
            {"date": "2026-12-02", "merchant": "Blue Fern Cafe", "description": "BLUE FERN CAFE", "amount": 12.5, "type": "refund"},
            {"date": "2026-12-02", "merchant": "Blue Fern Cafe", "description": "BLUE FERN CAFE", "amount": 20.0, "type": "expense"},
        ],
        "cands": [tx(10, "2026-12-02", "Blue Fern Cafe", 12.5)],
    },
    {   # one to one: two statement lines, one tap -> exactly one pair; two taps, two lines -> two pairs
        "rows": [
            {"date": "2026-12-02", "merchant": "Blue Fern Cafe", "description": "BLUE FERN CAFE", "amount": 4.0, "type": "expense"},
            {"date": "2026-12-02", "merchant": "Blue Fern Cafe", "description": "BLUE FERN CAFE", "amount": 4.0, "type": "expense"},
            {"date": "2026-12-03", "merchant": "Acme Hardware", "description": "ACME HARDWARE", "amount": 9.0, "type": "expense"},
        ],
        "cands": [tx(10, "2026-12-02", "Blue Fern Cafe", 4.0), tx(11, "2026-12-02", "Blue Fern Cafe", 4.0), tx(12, "2026-12-03", "Acme Hardware", 9.0), tx(13, "2026-12-03", "Acme Hardware", 9.0)],
    },
    {   # duplicates and unchecked rows are never matched; best gap wins
        "rows": [
            {"date": "2026-12-02", "merchant": "Blue Fern Cafe", "description": "BLUE FERN CAFE", "amount": 5.0, "type": "expense", "is_duplicate": True},
            {"date": "2026-12-04", "merchant": "Blue Fern Cafe", "description": "BLUE FERN CAFE", "amount": 5.0, "type": "expense"},
        ],
        "cands": [tx(10, "2026-12-02", "Blue Fern Cafe", 5.0), tx(11, "2026-12-04", "Blue Fern Cafe", 5.0)],
    },
]
RECORDED = [
    {   # a statement row exists: the tap is redundant; typed-in rows never swallow a tap; claimed rows are skipped
        "items": [{"date": "2026-12-01", "merchant": "Blue Fern Cafe", "description": "Blue Fern Cafe", "amount": 12.5, "type": "expense"},
                  {"date": "2026-12-05", "merchant": "Acme Hardware", "description": "Acme Hardware", "amount": 30.0, "type": "expense"},
                  {"date": "2026-12-03", "merchant": "Northwind Fuel", "description": "Northwind Fuel", "amount": 41.2, "type": "expense"}],
        "existing": [tx(20, "2026-12-02", "Blue Fern Cafe", 12.5, source="csv_import", description="BLUE FERN CAFE 1234"),
                     tx(21, "2026-12-05", "Acme Hardware", 30.0, source="manual"),
                     tx(22, "2026-12-03", "Northwind Fuel", 41.2, source="plaid")],
        "claimed": [22],
    },
]
HASHES = [
    [7, "2026-12-01T14:05:33-07:00", 12.5, "Blue Fern Cafe #12"],
    [7, "2026-12-01 14:05", 12.5, "BLUE FERN CAFE 9999"],
    [7, "2026-12-01", 12.5, "Blue Fern Cafe"],
    [7, "", 12.5, "Blue Fern Cafe"],
]
PROFILES = [
    ["Transaction Date", "Clearing Date", "Description", "Merchant", "Category", "Type", "Amount (USD)", "Purchased By"],
    ["Date", "Description", "Amount"],
    ["transaction date", " CLEARING  DATE ", "merchant", "amount (usd)"],
]

RUNNER = r"""
const m = require(process.argv[1]);
const d = JSON.parse(require('fs').readFileSync(0, 'utf8'));
console.log(JSON.stringify({
  rec: d.scenarios.map((s) => m.reconcile(s.rows, s.cands)),
  rcd: d.recorded.map((s) => m.alreadyRecorded(s.items, s.existing, s.claimed)),
  hash: d.hashes.map((h) => m.tapHash(h[0], h[1], h[2], h[3])),
  prof: d.profiles.map((h) => m.detectProfile(h)),
  keys: d.keyTexts.map((t) => m.merchantKey(t)),
  hint: d.hints.map((h) => m.appleCardTypeHint(h[0], h[1])),
}));
"""
KEY_TEXTS = ["BLUE FERN CAFE 1234 SPRINGFIELD ZZ", "Acme Hardware #44", "SQ *COFFEE HUT", "Northwind Fuel, Inc.", "", "  "]
HINTS = [["Purchase", 12.5], ["Payment", -200.0], ["Credit", -8.0], ["Installment", 30.0], ["", -3.0], ["", 3.0]]


class PureRules(unittest.TestCase):
    def test_exact_tip_hold_and_none(self):
        a = sr.reconcile(SCENARIOS[0]["rows"], SCENARIOS[0]["cands"])
        self.assertEqual([(p["row_index"], p["tx_id"], p["tier"]) for p in a], [(0, 10, "exact")])
        b = sr.reconcile(SCENARIOS[1]["rows"], SCENARIOS[1]["cands"])
        self.assertEqual([(p["tx_id"], p["tier"], p["note"]) for p in b], [(10, "likely", "tip"), (11, "likely", "gas hold")])
        self.assertEqual(sr.reconcile(SCENARIOS[2]["rows"], SCENARIOS[2]["cands"]), [])

    def test_one_to_one(self):
        p = sr.reconcile(SCENARIOS[3]["rows"], SCENARIOS[3]["cands"])
        # row 0 and 1 are two $4 coffees, two taps: two pairs; the third line takes one of the two hardware taps
        self.assertEqual(sorted(x["tx_id"] for x in p), [10, 11, 12])
        self.assertEqual(len({x["row_index"] for x in p}), 3)

    def test_duplicates_are_not_matched_and_best_gap_wins(self):
        p = sr.reconcile(SCENARIOS[4]["rows"], SCENARIOS[4]["cands"])
        self.assertEqual([(x["row_index"], x["tx_id"]) for x in p], [(1, 11)])

    def test_already_recorded_ignores_typed_rows_and_claimed_rows(self):
        s = RECORDED[0]
        self.assertEqual(sr.already_recorded(s["items"], s["existing"], set(s["claimed"])), [0])

    def test_profile_and_hints(self):
        self.assertEqual([sr.detect_profile(h) for h in PROFILES], ["apple_card", "", "apple_card"])
        self.assertEqual([sr.apple_card_type_hint(t, a) for t, a in HINTS], ["", "", "refund", "", "refund", ""])

    def test_tap_hash_needs_a_time(self):
        self.assertTrue(sr.tap_hash(7, "2026-12-01T14:05:33-07:00", 12.5, "Blue Fern Cafe #12").startswith("ios_tap:7|20261201T1405|1250|"))
        self.assertEqual(sr.tap_hash(7, "2026-12-01", 12.5, "x"), "")
        self.assertEqual(sr.tap_hash(7, "", 12.5, "x"), "")

    @unittest.skipUnless(NODE, "node is not installed")
    def test_js_twin_matches_python(self):
        payload = {"scenarios": SCENARIOS, "recorded": RECORDED, "hashes": HASHES, "profiles": PROFILES, "keyTexts": KEY_TEXTS, "hints": HINTS}
        res = subprocess.run([NODE, "-e", RUNNER, str(JS)], input=json.dumps(payload), capture_output=True, text=True, timeout=30)
        self.assertEqual(res.returncode, 0, res.stderr)
        js = json.loads(res.stdout)
        self.assertEqual(js["rec"], [sr.reconcile(s["rows"], s["cands"]) for s in SCENARIOS])
        self.assertEqual(js["rcd"], [sr.already_recorded(s["items"], s["existing"], set(s["claimed"])) for s in RECORDED])
        self.assertEqual(js["hash"], [sr.tap_hash(*h) for h in HASHES])
        self.assertEqual(js["prof"], [sr.detect_profile(h) for h in PROFILES])
        self.assertEqual(js["keys"], [sr.merchant_key(t) for t in KEY_TEXTS])
        self.assertEqual(js["hint"], [sr.apple_card_type_hint(t, a) for t, a in HINTS])


class ImporterCase(unittest.TestCase):
    def setUp(self):
        self.conn = db.get_conn()
        for t in ("transactions", "transaction_merge_log", "import_logs", "record_locks", "detector_runs"):
            self.conn.execute(f"DELETE FROM {t}")
        self.conn.execute("DELETE FROM accounts")
        self.conn.execute("INSERT INTO accounts (id, name, institution, type, balance) VALUES (1, 'Apple Card', 'Apple', 'credit_card', 0)")
        self.conn.execute("INSERT INTO accounts (id, name, institution, type, balance) VALUES (2, 'Other Card', 'Elsewhere', 'credit_card', 0)")
        self.conn.execute("DELETE FROM settings WHERE key IN ('import_reconcile_shortcuts')")
        self.conn.commit()

    def tearDown(self):
        self.conn.close()

    def tap(self, date, merchant, amount, account_id=1, type_="expense", balance_effect=True):
        cur = self.conn.execute(
            "INSERT INTO transactions (date, account_id, description, merchant, category, type, amount, source, status, is_demo) "
            "VALUES (?, ?, ?, ?, 'Uncategorized', ?, ?, 'ios_shortcut', 'posted', 0)",
            (date, account_id, merchant, merchant, type_, amount),
        )
        if balance_effect:
            self.conn.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amount, account_id))
        self.conn.commit()
        return int(cur.lastrowid)

    def bal(self, account_id=1):
        return round(float(self.conn.execute("SELECT balance FROM accounts WHERE id = ?", (account_id,)).fetchone()[0]), 2)

    def rows(self):
        return [dict(r) for r in self.conn.execute("SELECT * FROM transactions ORDER BY date, id").fetchall()]

    def preview(self, csv_text=APPLE_CSV, account_id=1):
        return preview_import(csv_text, "apple-card-december.csv", self.conn, None, False, {"account_id": account_id})

    def commit(self, prev, account_id=1, update_balance=True):
        return commit_import(self.conn, prev["rows"], account_id, prev["filename"], prev["format"], True, update_balance, protect_imported=False)


class AppleCardImport(ImporterCase):
    def test_signs_types_and_profile(self):
        prev = self.preview()
        self.assertEqual(prev["profile"], "apple_card")
        self.assertEqual(prev["suggested_account"]["account_id"], 1)
        by = {r["merchant"]: r for r in prev["rows"]}
        self.assertEqual((by["Blue Fern Cafe"]["type"], by["Blue Fern Cafe"]["amount"]), ("expense", 12.5))
        self.assertEqual(by["Globex"]["type"], "refund")
        pay = next(r for r in prev["rows"] if r["amount"] == 200.0)
        self.assertEqual(pay["type"], "income")  # card side of a payment; the transfer matcher pairs it with checking
        self.assertFalse(any(r.get("confirm_tx_id") for r in prev["rows"]))
        self.assertEqual(prev["reconcile"]["candidates"], 0)

    def test_statement_confirms_taps_instead_of_copying(self):
        t1 = self.tap("2026-12-01", "Blue Fern Cafe", 12.5)
        t2 = self.tap("2026-12-03", "Northwind Fuel", 1.0)  # gas-pump hold
        self.tap("2026-12-06", "Acme Hardware", 30.0, account_id=2)  # other account: untouched
        start = self.bal()
        self.assertEqual(start, 13.5)
        prev = self.preview()
        self.assertEqual((prev["reconcile"]["exact"], prev["reconcile"]["likely"]), (1, 1))
        fuel = next(r for r in prev["rows"] if r["merchant"] == "Northwind Fuel")
        self.assertEqual((fuel["confirm_tier"], fuel["confirm_note"], fuel["confirm_tap_amount"]), ("likely", "gas hold", 1.0))
        res = self.commit(prev)
        self.assertEqual(res["confirmed_taps"], 2)
        left = self.rows()
        self.assertFalse([r for r in left if r["source"] == "ios_shortcut" and r["account_id"] == 1])
        self.assertEqual(len([r for r in left if r["account_id"] == 1]), 5)  # the five statement lines, no copies
        # balance: only the differences were added on top of what the taps had already moved
        expected = 13.5 + (41.2 - 1.0) + 30.0 - 200.0 - 8.0
        self.assertAlmostEqual(self.bal(), expected, places=2)
        log = self.conn.execute("SELECT run_id, reason, auto FROM transaction_merge_log").fetchall()
        self.assertEqual(len(log), 2)
        self.assertTrue(all(r["reason"] == sr.REASON_CONFIRMS and r["run_id"] == f"import:{res['import_log_id']}" and r["auto"] == 1 for r in log))
        self.assertEqual({t1, t2}, {int(json.loads(r["removed_json"])["id"]) for r in self.conn.execute("SELECT removed_json FROM transaction_merge_log")})

    def test_reimport_adds_nothing_and_taps_stay_gone(self):
        self.tap("2026-12-01", "Blue Fern Cafe", 12.5)
        self.commit(self.preview())
        n = len(self.rows())
        again = self.preview()
        self.assertEqual(again["duplicate_count"], 5)
        res = self.commit(again)
        self.assertEqual((res["imported"], res["confirmed_taps"], len(self.rows())), (0, 0, n))

    def test_unticking_confirm_keeps_the_tap(self):
        self.tap("2026-12-01", "Blue Fern Cafe", 12.5)
        prev = self.preview()
        for r in prev["rows"]:
            if r.get("confirm_tx_id"):
                r["confirm"] = False
        res = self.commit(prev)
        self.assertEqual(res["confirmed_taps"], 0)
        self.assertEqual(len([r for r in self.rows() if r["source"] == "ios_shortcut"]), 1)

    def test_setting_off_means_todays_behaviour(self):
        self.tap("2026-12-01", "Blue Fern Cafe", 12.5)
        self.conn.execute("INSERT INTO settings (key, value) VALUES ('import_reconcile_shortcuts', 'false')")
        self.conn.commit()
        prev = self.preview()
        self.assertFalse(prev["reconcile"]["enabled"])
        self.assertFalse(any(r.get("confirm_tx_id") for r in prev["rows"]))
        self.assertEqual(self.commit(prev)["confirmed_taps"], 0)

    def test_server_rejects_a_stale_or_foreign_confirm(self):
        t = self.tap("2026-12-01", "Blue Fern Cafe", 12.5, account_id=2)  # a tap in ANOTHER account
        prev = self.preview()
        prev["rows"][0]["confirm_tx_id"] = t
        prev["rows"][0]["confirm"] = True
        self.assertEqual(self.commit(prev)["confirmed_taps"], 0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM transactions WHERE id = ?", (t,)).fetchone()[0], 1)

    def test_deleting_the_import_brings_the_taps_back(self):
        t1 = self.tap("2026-12-01", "Blue Fern Cafe", 12.5)
        self.tap("2026-12-02", "Acme Hardware", 30.0)
        before_bal = self.bal()
        res = self.commit(self.preview())
        self.assertEqual(res["confirmed_taps"], 2)
        info = preview_delete_import_batch(self.conn, res["import_log_id"])
        self.assertEqual(info["restores_taps"], 2)
        out = delete_import_batch(self.conn, res["import_log_id"])
        self.assertEqual(out["restored_taps"], 2)
        left = self.rows()
        self.assertEqual(sorted(r["id"] for r in left if r["source"] == "ios_shortcut")[0], t1)
        self.assertEqual(len(left), 2)
        self.assertAlmostEqual(self.bal(), before_bal, places=2)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM transaction_merge_log").fetchone()[0], 0)

    def test_tip_difference_hits_the_balance_once(self):
        self.tap("2026-12-01", "Blue Fern Cafe", 10.0)  # authorised 10.00, statement says 12.50 (a tip)
        self.assertEqual(self.bal(), 10.0)
        prev = self.preview()
        row = next(r for r in prev["rows"] if r["merchant"] == "Blue Fern Cafe")
        self.assertEqual(row["confirm_tier"], "likely")
        self.commit({**prev, "rows": [row]})
        self.assertAlmostEqual(self.bal(), 12.5, places=2)


class TapSide(ImporterCase):
    def test_tap_after_statement_is_skipped_but_typed_rows_never_swallow_it(self):
        self.commit(self.preview())
        item = {"date": "2026-12-01", "account_id": 1, "merchant": "Blue Fern Cafe", "description": "Blue Fern Cafe", "amount": 12.5, "type": "expense"}
        self.assertEqual(tap_already_recorded(self.conn, item), "on_statement")
        self.assertEqual(tap_already_recorded(self.conn, {**item, "account_id": 2}), "")
        self.assertEqual(tap_already_recorded(self.conn, {**item, "amount": 13.0}), "")
        self.conn.execute("UPDATE transactions SET source = 'manual'")
        self.conn.commit()
        self.assertEqual(tap_already_recorded(self.conn, item), "")

    def test_a_statement_row_that_already_confirmed_a_tap_cannot_absorb_another(self):
        self.tap("2026-12-01", "Blue Fern Cafe", 12.5)
        self.commit(self.preview())
        item = {"date": "2026-12-01", "account_id": 1, "merchant": "Blue Fern Cafe", "description": "Blue Fern Cafe", "amount": 12.5, "type": "expense"}
        self.assertEqual(tap_already_recorded(self.conn, item), "")  # keep it: a visible extra row beats a lost purchase

    def test_same_tap_twice_needs_a_time_and_only_then_collapses(self):
        h = sr.tap_hash(1, "2026-12-20T09:15:40-07:00", 4.25, "Corner Bakery")
        self.conn.execute(
            "INSERT INTO transactions (date, account_id, description, merchant, category, type, amount, source, import_hash, is_demo) "
            "VALUES ('2026-12-20', 1, 'Corner Bakery', 'Corner Bakery', 'Other', 'expense', 4.25, 'ios_shortcut', ?, 0)", (h,))
        self.conn.commit()
        item = {"date": "2026-12-20", "account_id": 1, "merchant": "Corner Bakery", "description": "Corner Bakery", "amount": 4.25, "type": "expense", "time": "2026-12-20T09:15:59-07:00"}
        self.assertEqual(tap_already_recorded(self.conn, item), "same_tap")
        self.assertEqual(tap_already_recorded(self.conn, {**item, "time": ""}), "")


if __name__ == "__main__":
    unittest.main()
