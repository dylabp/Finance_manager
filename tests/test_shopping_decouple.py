"""Shopping List is decoupled from accounts, balances and transactions.

Every shopping route is exercised over HTTP while the transactions table and every account balance are watched:
none of them may change. The old checkout route is gone, and the overview no longer ships account data.
Past transactions that an older version wrote (source shopping_list / mobile_shopping) are ordinary rows and must
survive untouched.

Run:  cd finance_manager && python3 -m unittest discover -s tests -v

Uses a throwaway data dir (never ./data). stdlib only. All fixtures are made up.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name  # must be set before backend.db is imported
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import db  # noqa: E402
from backend.server import PulseHandler  # noqa: E402

db.init_db(False)


def _money_state(conn) -> tuple:
    """Everything a shopping action must never move: all transactions and all account balances."""
    tx = conn.execute("SELECT id, date, account_id, description, amount, type, source FROM transactions ORDER BY id").fetchall()
    acc = conn.execute("SELECT id, balance FROM accounts ORDER BY id").fetchall()
    return ([tuple(r) for r in tx], [tuple(r) for r in acc])


class ShoppingDecoupled(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), PulseHandler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self) -> None:
        with db.get_conn() as conn:
            for t in ("shopping_items", "shopping_lists", "transactions", "accounts"):
                conn.execute(f"DELETE FROM {t}")
            self.acct = conn.execute(
                "INSERT INTO accounts (name, type, balance) VALUES ('Test Checking', 'checking', 1000.00)"
            ).lastrowid
            self.card = conn.execute(
                "INSERT INTO accounts (name, type, balance) VALUES ('Test Card', 'credit_card', 250.00)"
            ).lastrowid
            # Rows an OLD version's checkout would have written: plain history that must stay exactly as it is.
            for src, desc in (("shopping_list", "Shopping Trip: Test Mart"), ("mobile_shopping", "Shopping Trip: Test Store")):
                conn.execute(
                    "INSERT INTO transactions (date, account_id, description, merchant, category, type, amount, source, is_demo) "
                    "VALUES ('2026-01-05', ?, ?, 'Test Mart', 'Groceries', 'expense', 42.50, ?, 0)",
                    (self.acct, desc, src),
                )
            conn.commit()
            self.before = _money_state(conn)

    def call(self, method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(
            self.base + path, method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read() or b"{}")

    def status(self, method: str, path: str, body: dict | None = None) -> int:
        try:
            self.call(method, path, body if body is not None else {})
            return 200
        except urllib.error.HTTPError as e:
            return e.code

    def assert_money_untouched(self) -> None:
        with db.get_conn() as conn:
            self.assertEqual(_money_state(conn), self.before)

    def test_checkout_route_is_gone(self) -> None:
        lid = self.call("POST", "/api/shopping/lists", {"name": "Groceries", "store": "Test Mart"})["id"]
        iid = self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "Milk", "est_price": 3.5})["id"]
        self.call("POST", f"/api/shopping/items/{iid}/toggle", {})
        code = self.status("POST", f"/api/shopping/lists/{lid}/checkout",
                           {"amount": 10, "account_id": self.acct, "clear_checked": True})
        self.assertEqual(code, 404)
        self.assert_money_untouched()
        # the checked item is still there: the dead route did not run any part of the old flow
        items = self.call("GET", f"/api/shopping?list_id={lid}")["items"]
        self.assertEqual([i["name"] for i in items], ["Milk"])

    def test_every_shopping_action_leaves_money_alone(self) -> None:
        lid = self.call("POST", "/api/shopping/lists", {"name": "Hardware", "store": "Test Store", "budget_est": 80})["id"]
        a = self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "2 pk Batteries", "est_price": 6.25})["id"]
        b = self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "Tape", "est_price": 2})["id"]
        c = self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "Glue"})["id"]
        self.call("POST", f"/api/shopping/items/{a}/toggle", {})                    # check
        self.call("POST", f"/api/shopping/items/{a}/toggle", {})                    # uncheck
        self.call("POST", f"/api/shopping/items/{a}/toggle", {})                    # check again
        self.call("PUT", f"/api/shopping/items/{b}", {"name": "Duct tape", "est_price": 3.1, "is_checked": True})
        self.call("PUT", f"/api/shopping/lists/{lid}", {"name": "Hardware run", "budget_est": 90})
        self.call("POST", f"/api/shopping/items/{c}/to-reminder", {})
        self.call("POST", f"/api/shopping/items/{c}/to-note", {})
        res = self.call("POST", f"/api/shopping/lists/{lid}/clear-checked", {})
        self.assertEqual(res["deleted"], 2)
        self.call("DELETE", f"/api/shopping/items/{c}")
        self.call("DELETE", f"/api/shopping/lists/{lid}")
        self.assert_money_untouched()

    def test_old_checkout_history_survives(self) -> None:
        self.call("POST", "/api/shopping/lists", {"name": "Groceries"})
        with db.get_conn() as conn:
            rows = conn.execute(
                "SELECT source, amount FROM transactions WHERE source IN ('shopping_list','mobile_shopping') ORDER BY source"
            ).fetchall()
        self.assertEqual([(r["source"], r["amount"]) for r in rows], [("mobile_shopping", 42.5), ("shopping_list", 42.5)])
        self.assert_money_untouched()

    def test_overview_ships_no_account_data(self) -> None:
        lid = self.call("POST", "/api/shopping/lists", {"name": "Groceries"})["id"]
        data = self.call("GET", f"/api/shopping?list_id={lid}")
        self.assertNotIn("accounts", data)
        self.assertNotIn("Test Checking", json.dumps(data))
        for key in ("lists", "items", "summary", "aisles"):
            self.assertIn(key, data)  # the rest of the payload the UI needs is intact


if __name__ == "__main__":
    unittest.main()
