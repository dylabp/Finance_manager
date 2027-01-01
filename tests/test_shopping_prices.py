"""Shopping List trip estimates + price history (opt-in "Smart pricing").

* The pricing rules in backend/shopping.py and static/shopping_price_rules.js (mobile) give identical results.
* Smart pricing is OFF by default: a new list behaves like a plain checklist (no auto-fill, nothing remembered).
* With it on: prices auto-fill from history, "Finish trip" logs the trip and remembers what was paid, store comparison works.
* Finishing a trip never touches transactions or account balances.

Run:  cd finance_manager && python3 -m unittest discover -s tests -v
Throwaway data dir, stdlib only, all fixtures made up.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name  # must be set before backend.db is imported
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import db  # noqa: E402
from backend import shopping as sh  # noqa: E402
from backend.server import PulseHandler  # noqa: E402

db.init_db(False)

ITEM_SETS = {
    "empty": [],
    "plain": [{"name": "Milk", "est_price": 3.49, "quantity": 1}, {"name": "Eggs", "est_price": 2.99, "quantity": 2}],
    "fractional_qty": [{"name": "Deli ham", "est_price": 8.99, "quantity": 0.5}, {"name": "Cheese", "est_price": 4.25, "quantity": 0.75}],
    "mixed_tax": [
        {"name": "Soda", "est_price": 1.99, "quantity": 3, "taxable": 1},
        {"name": "Apples", "est_price": 2.49, "quantity": 2, "taxable": 0},
        {"name": "Soap", "est_price": 3.33, "quantity": 1, "taxable": "false"},
        {"name": "Batteries", "est_price": 7.77, "quantity": 1, "taxable": None},
        {"name": "Mystery item", "est_price": 0, "quantity": 1},
    ],
    "bad_values": [
        {"name": "A", "est_price": "4.10", "quantity": "2"},
        {"name": "B", "est_price": None, "quantity": None},
        {"name": "C", "est_price": -3, "quantity": 0},
        {"name": "D", "est_price": "abc", "quantity": "x"},
    ],
    "rounding_edges": [{"name": "Gum", "est_price": 0.335, "quantity": 3}, {"name": "Mints", "est_price": 1.005, "quantity": 1}],
}
RATES = [(0, 0), (8.25, 0), (6.5, 5), (100, 100), (-4, 250), ("7", "2.5")]

HISTORY = [
    {"id": 1, "item_key": "milk", "name": "Milk", "store": "Aldi", "unit_price": 3.10, "observed_date": "2026-11-01"},
    {"id": 2, "item_key": "milk", "name": "Milk", "store": "Test Mart", "unit_price": 3.79, "observed_date": "2026-11-20"},
    {"id": 3, "item_key": "milk", "name": "Milk", "store": "aldi ", "unit_price": 3.25, "observed_date": "2026-12-05"},
    {"id": 4, "item_key": "egg", "name": "Eggs", "store": "Aldi", "unit_price": 2.50, "observed_date": "2026-12-05"},
    {"id": 5, "item_key": "egg", "name": "Eggs", "store": "Test Mart", "unit_price": 3.10, "observed_date": "2026-12-06"},
    {"id": 6, "item_key": "egg", "name": "Eggs", "store": "Test Mart", "unit_price": 0, "observed_date": "2026-12-07"},
    {"id": 7, "item_key": "bread", "name": "Bread", "store": "Corner", "unit_price": 2.00, "observed_date": "2026-10-01"},
    {"id": 8, "item_key": "bread", "name": "Bread", "store": "Corner", "unit_price": 2.40, "observed_date": "2026-10-02"},
    {"id": 9, "item_key": "bread", "name": "Bread", "store": "Other", "unit_price": 2.90, "observed_date": "2026-10-03"},
    {"id": 10, "item_key": "bread", "name": "Bread", "store": "Other", "unit_price": 3.10, "observed_date": "2026-10-04"},
    {"id": 11, "item_key": "bread", "name": "Bread", "store": "Other", "unit_price": 2.60, "observed_date": "2026-10-05"},
    {"id": 12, "item_key": "bread", "name": "Bread", "store": "Third", "unit_price": 2.20, "observed_date": "2026-10-06"},
]
SUGGEST_CASES = [("Milk", "Aldi"), ("milk", "TEST MART"), ("Milk", ""), ("Milk", "Nowhere"), ("Eggs", "Test Mart"), ("Bread", ""),
                 ("Bread", "Corner"), ("Cheese", "Aldi"), ("", "Aldi"), ("Organic Eggs!", "")]
COMPARE_ITEMS = [{"name": "Milk", "quantity": 2}, {"name": "Eggs", "quantity": 1}, {"name": "Bread", "quantity": 1}, {"name": "Lamp", "quantity": 1}]
KEY_NAMES = ["Organic Apples!", "apple", "  GRASS  ", "Peas", "Tuna (5 oz)", "Café au lait", "", "***", "Bus", "glass"]
TRIPS = [
    {"est_total": 50, "actual_total": 55},
    {"est_total": 40.5, "actual_total": 39.2},
    {"est_total": 20, "actual_total": None},
    {"est_total": 0, "actual_total": 10},
]


def _py_results() -> dict:
    out = {"estimate": {}, "suggest": [], "compare": sh.compare_stores(COMPARE_ITEMS, HISTORY), "keys": [sh.item_key(n) for n in KEY_NAMES],
           "stats": sh.trip_stats(TRIPS)}
    for name, items in ITEM_SETS.items():
        out["estimate"][name] = [sh.estimate_trip(items, r, b) for r, b in RATES]
    for nm, st in SUGGEST_CASES:
        out["suggest"].append(sh.suggest_price(HISTORY, nm, st))
    return json.loads(json.dumps(out))


class JsParity(unittest.TestCase):
    """static/shopping_price_rules.js (mobile PWA) must give the same numbers as backend/shopping.py."""

    def test_same_results_in_python_and_js(self) -> None:
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        script = (
            "const r=require(process.argv[1]);const f=JSON.parse(require('fs').readFileSync(0,'utf8'));const o={estimate:{},suggest:[]};"
            "for(const k of Object.keys(f.items)){o.estimate[k]=f.rates.map(x=>r.estimateTrip(f.items[k],x[0],x[1]));}"
            "o.suggest=f.cases.map(c=>r.suggestPrice(f.hist,c[0],c[1]));"
            "o.compare=r.compareStores(f.cmp,f.hist);o.keys=f.keys.map(r.itemKey);o.stats=r.tripStats(f.trips);"
            "process.stdout.write(JSON.stringify(o));"
        )
        js_path = str(Path(__file__).resolve().parent.parent / "static" / "shopping_price_rules.js")
        res = subprocess.run(
            [node, "-e", script, js_path],
            input=json.dumps({"items": ITEM_SETS, "rates": RATES, "hist": HISTORY, "cases": SUGGEST_CASES, "cmp": COMPARE_ITEMS,
                              "keys": KEY_NAMES, "trips": TRIPS}),
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        js, py = json.loads(res.stdout), _py_results()
        self.assertEqual(js["keys"], py["keys"])
        self.assertEqual(js["suggest"], py["suggest"])
        self.assertEqual(js["compare"], py["compare"])
        self.assertEqual(js["stats"], py["stats"])
        for name in ITEM_SETS:
            for i, (a, b) in enumerate(zip(js["estimate"][name], py["estimate"][name])):
                self.assertEqual(a, b, f"estimate {name} @ rate/buffer {RATES[i]} differs")


class Rules(unittest.TestCase):
    def test_fractional_quantity_is_not_rounded_up(self) -> None:
        # the old maths charged a full unit for 0.5 lb; the real line is half the price
        est = sh.estimate_trip([{"name": "Ham", "est_price": 10, "quantity": 0.5}])
        self.assertEqual(est["subtotal"], 5.0)

    def test_tax_only_on_taxable_lines_and_unpriced_not_guessed(self) -> None:
        items = [{"name": "Soda", "est_price": 10, "quantity": 1, "taxable": 1},
                 {"name": "Apples", "est_price": 10, "quantity": 1, "taxable": 0},
                 {"name": "Mystery", "est_price": 0, "quantity": 1}]
        est = sh.estimate_trip(items, 10, 0)
        self.assertEqual((est["subtotal"], est["tax"], est["total"]), (20.0, 1.0, 21.0))
        self.assertEqual((est["priced"], est["unpriced"]), (2, 1))

    def test_zero_rate_means_no_tax(self) -> None:
        est = sh.estimate_trip([{"name": "A", "est_price": 4, "quantity": 2}], 0, 0)
        self.assertEqual((est["tax"], est["buffer"], est["total"]), (0.0, 0.0, 8.0))

    def test_store_price_beats_median_and_median_is_of_last_five(self) -> None:
        self.assertEqual(sh.suggest_price(HISTORY, "Milk", "Aldi")["price"], 3.25)       # latest at that store
        self.assertEqual(sh.suggest_price(HISTORY, "Milk", "Aldi")["basis"], "store")
        self.assertEqual(sh.suggest_price(HISTORY, "Bread", "")["basis"], "median")      # 2.40 2.90 3.10 2.60 2.20 -> 2.60
        self.assertEqual(sh.suggest_price(HISTORY, "Bread", "")["price"], 2.6)
        self.assertIsNone(sh.suggest_price(HISTORY, "Lamp", "Aldi"))

    def test_store_compare_is_honest_about_coverage(self) -> None:
        rows = sh.compare_stores(COMPARE_ITEMS, HISTORY)
        by = {r["store"].lower(): r for r in rows}
        self.assertEqual(by["aldi"]["priced"], 2)            # milk + eggs, no bread/lamp
        self.assertEqual(by["aldi"]["total"], 3.25 * 2 + 2.50)
        self.assertEqual(by["aldi"]["coverage_pct"], 50)
        self.assertEqual(rows[0]["priced"], max(r["priced"] for r in rows))  # most complete first


class _Http(unittest.TestCase):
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
            for t in ("shopping_items", "shopping_lists", "shopping_prices", "shopping_trips", "transactions", "accounts"):
                conn.execute(f"DELETE FROM {t}")
            acct = conn.execute("INSERT INTO accounts (name, type, balance) VALUES ('Test Checking', 'checking', 500.00)").lastrowid
            conn.execute("INSERT INTO transactions (date, account_id, description, type, amount, source, is_demo) VALUES ('2026-01-02', ?, 'x', 'expense', 9.99, 'import', 0)", (acct,))
            for k, v in (("feature_shopping_price_history_enabled", "false"), ("shopping_tax_rate", "0"), ("shopping_tax_buffer_pct", "0")):
                conn.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, v))
            conn.commit()

    def call(self, method: str, path: str, body: dict | None = None):
        req = urllib.request.Request(self.base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read() or b"{}")

    def smart(self, on: bool, **extra) -> None:
        self.call("PUT", "/api/settings", {"feature_shopping_price_history_enabled": on, **extra})

    def money(self):
        with db.get_conn() as conn:
            return ([tuple(r) for r in conn.execute("SELECT id, amount, source FROM transactions ORDER BY id")],
                    [tuple(r) for r in conn.execute("SELECT id, balance FROM accounts ORDER BY id")])


class OptInByDefault(_Http):
    def test_default_is_a_plain_list(self) -> None:
        with db.get_conn() as conn:
            self.assertEqual(db.DEFAULT_SETTINGS["feature_shopping_price_history_enabled"], "false")
            self.assertEqual(db.DEFAULT_SETTINGS["feature_shopping_live_prices_enabled"], "false")
            self.assertEqual(db.DEFAULT_SETTINGS["shopping_openprices_enabled"], "false")
            self.assertEqual(db.DEFAULT_SETTINGS["shopping_tax_rate"], "0")
        lid = self.call("POST", "/api/shopping/lists", {"name": "Groceries", "store": "Aldi"})["id"]
        # finish a trip with smart pricing OFF: trip is logged, but nothing is remembered
        a = self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "Milk", "est_price": 3.5})["id"]
        self.call("POST", f"/api/shopping/items/{a}/toggle", {})
        self.call("POST", f"/api/shopping/lists/{lid}/finish-trip", {"clear_checked": True})
        with db.get_conn() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM shopping_prices").fetchone()[0], 0)
        # ... so the next "Milk" is NOT auto-priced
        r = self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "Milk"})
        self.assertEqual((r["est_price"], r["price_source"]), (0.0, ""))
        data = self.call("GET", f"/api/shopping?list_id={lid}")
        self.assertFalse(data["config"]["history_enabled"])
        self.assertEqual((data["suggestions"], data["store_compare"], data["trips"]), ({}, [], []))


class SmartPricingOn(_Http):
    def test_trip_remembers_prices_then_autofills_and_never_touches_money(self) -> None:
        before = self.money()
        self.smart(True, shopping_tax_rate="8")
        lid = self.call("POST", "/api/shopping/lists", {"name": "Groceries", "store": "Aldi", "budget_est": 40})["id"]
        milk = self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "Milk", "quantity": 2})["id"]
        soda = self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "Apples", "est_price": 2.0, "taxable": False})["id"]
        for iid in (milk, soda):
            self.call("POST", f"/api/shopping/items/{iid}/toggle", {})
        res = self.call("POST", f"/api/shopping/lists/{lid}/finish-trip",
                        {"prices": {str(milk): 3.25}, "actual_total": 9.1, "clear_checked": True})
        self.assertTrue(res["ok"])
        self.assertEqual((res["prices_saved"], res["cleared"], res["actual_total"]), (2, 2, 9.1))
        self.assertEqual(res["est_total"], 9.02)                # 2 x 3.25 + 2.00 = 8.50, plus 8% tax on the taxable milk line only (0.52)
        self.assertEqual(self.money(), before)                   # no transaction, no balance change

        r = self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "milk"})
        self.assertEqual((r["est_price"], r["price_source"]), (3.25, "history"))   # auto-filled, store = list store
        data = self.call("GET", f"/api/shopping?list_id={lid}")
        self.assertEqual(data["trips"][0]["actual_total"], 9.1)
        self.assertEqual(data["trip_stats"]["with_receipt"], 1)
        self.assertEqual(data["trip"]["tax_rate"], 8.0)
        self.assertEqual(self.money(), before)

    def test_manual_price_wins_and_price_history_can_be_deleted(self) -> None:
        self.smart(True)
        lid = self.call("POST", "/api/shopping/lists", {"name": "Groceries"})["id"]
        a = self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "Bread", "est_price": 2.5})["id"]
        self.call("POST", f"/api/shopping/items/{a}/toggle", {})
        self.call("POST", f"/api/shopping/lists/{lid}/finish-trip", {})
        r = self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "Bread", "est_price": 9})
        self.assertEqual((r["est_price"], r["price_source"]), (9.0, "manual"))
        hist = self.call("GET", "/api/shopping/prices?name=Breads")["prices"]     # plural matches too
        self.assertEqual(len(hist), 1)
        self.call("DELETE", f"/api/shopping/prices/{hist[0]['id']}")
        self.assertEqual(self.call("GET", "/api/shopping/prices?name=Bread")["prices"], [])

    def test_finish_trip_needs_checked_items(self) -> None:
        lid = self.call("POST", "/api/shopping/lists", {"name": "Groceries"})["id"]
        self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "Milk"})
        with self.assertRaises(urllib.error.HTTPError) as cm:
            self.call("POST", f"/api/shopping/lists/{lid}/finish-trip", {})
        self.assertEqual(cm.exception.code, 400)

    def test_product_link_only_accepts_http(self) -> None:
        lid = self.call("POST", "/api/shopping/lists", {"name": "Groceries"})["id"]
        bad = self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "A", "product_url": "javascript:alert(1)", "upc": "0 12-34ab5"})["id"]
        good = self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "B", "product_url": "https://example.com/p/1"})["id"]
        items = {i["id"]: i for i in self.call("GET", f"/api/shopping?list_id={lid}")["items"]}
        self.assertEqual((items[bad]["product_url"], items[bad]["upc"]), ("", "012345"))
        self.assertEqual(items[good]["product_url"], "https://example.com/p/1")


class LiveLookupRecording(_Http):
    """A price the user picked from a live lookup (Kroger / Open Prices) is remembered only with Smart pricing on."""

    def _hist(self, name: str) -> list:
        return self.call("GET", f"/api/shopping/prices?name={urllib.parse.quote(name)}")["prices"]

    def test_not_remembered_while_smart_pricing_is_off(self) -> None:
        lid = self.call("POST", "/api/shopping/lists", {"name": "Groceries"})["id"]
        self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "Cracker cuts", "est_price": 7.49, "price_source": "openprices", "upc": "0725439803595"})
        self.assertEqual(self._hist("Cracker cuts"), [])

    def test_remembered_with_store_source_and_barcode_when_on(self) -> None:
        self.smart(True)
        lid = self.call("POST", "/api/shopping/lists", {"name": "Groceries"})["id"]
        iid = self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "Milk", "store": "Test Kroger", "upc": "0001111041700"})["id"]
        for _ in range(2):   # the same price twice is stored once (only a CHANGED price is a new observation)
            self.call("PUT", f"/api/shopping/items/{iid}", {"est_price": 2.99, "price_source": "kroger"})
        rows = self._hist("milk")
        self.assertEqual([(r["store"], r["unit_price"], r["source"], r["upc"]) for r in rows], [("Test Kroger", 2.99, "kroger", "0001111041700")])
        self.call("PUT", f"/api/shopping/items/{iid}", {"est_price": 3.19, "price_source": "kroger"})
        self.assertEqual(len(self._hist("milk")), 2)

    def test_unknown_price_source_from_a_client_is_sanitised(self) -> None:
        self.smart(True)
        lid = self.call("POST", "/api/shopping/lists", {"name": "Groceries"})["id"]
        r = self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "Tea", "est_price": 4, "price_source": "<script>x"})
        self.assertEqual(r["price_source"], "manual")
        iid = r["id"]
        self.call("PUT", f"/api/shopping/items/{iid}", {"est_price": 5, "price_source": "<script>x"})
        item = next(i for i in self.call("GET", f"/api/shopping?list_id={lid}")["items"] if i["id"] == iid)
        self.assertEqual(item["price_source"], "manual")
        self.assertEqual(self._hist("tea"), [])


class BackupRoundTrip(_Http):
    """The same export/restore path the sync snapshot uses must carry the new tables and item columns."""

    def test_new_tables_and_columns_survive_backup_restore(self) -> None:
        self.smart(True, shopping_tax_rate="7")
        lid = self.call("POST", "/api/shopping/lists", {"name": "Groceries", "store": "Aldi"})["id"]
        a = self.call("POST", "/api/shopping/items", {"list_id": lid, "name": "Tea", "est_price": 4.2, "taxable": False,
                                                       "upc": "012345", "product_url": "https://example.com/tea"})["id"]
        self.call("POST", f"/api/shopping/items/{a}/toggle", {})
        self.call("POST", f"/api/shopping/lists/{lid}/finish-trip", {"actual_total": 4.5, "clear_checked": False})
        payload = db.export_full_backup()
        for t in ("shopping_prices", "shopping_trips"):
            self.assertIn(t, payload["tables"])
        self.assertGreaterEqual(payload["schema_version"], 37)
        self.assertIn("budget_lines", payload["tables"])
        item = payload["tables"]["shopping_items"][0]
        self.assertEqual((item["taxable"], item["upc"], item["product_url"]), (0, "012345", "https://example.com/tea"))
        with db.get_conn() as conn:
            for t in ("shopping_items", "shopping_prices", "shopping_trips"):
                conn.execute(f"DELETE FROM {t}")
            conn.commit()
        db.restore_full_backup(payload)
        with db.get_conn() as conn:
            row = dict(conn.execute("SELECT * FROM shopping_items").fetchone())
            self.assertEqual((row["taxable"], row["upc"], row["price_source"]), (0, "012345", "manual"))
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM shopping_prices").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT actual_total FROM shopping_trips").fetchone()[0], 4.5)

    def test_old_snapshot_without_new_columns_still_restores(self) -> None:
        old = {"tables": {"shopping_lists": [{"id": 1, "name": "Old list"}],
                          "shopping_items": [{"id": 1, "list_id": 1, "name": "Bread", "quantity": 1, "est_price": 2.5, "is_checked": 0}]}}
        db.restore_full_backup(old)
        with db.get_conn() as conn:
            row = dict(conn.execute("SELECT * FROM shopping_items").fetchone())
        self.assertEqual((row["name"], row["taxable"], row["upc"], row["price_source"]), ("Bread", 1, "", ""))


if __name__ == "__main__":
    unittest.main()
