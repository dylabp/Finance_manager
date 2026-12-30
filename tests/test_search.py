"""Global Search: catalog-driven query, ranking, gating, settings and Python/JS scorer parity.

Run:  cd finance_manager && python3 -m unittest tests.test_search -v   (or discover -s tests)

Uses a throwaway data dir (never ./data). stdlib only; the parity test needs `node` and skips without it.
All fixtures are made up.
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

from backend import db, search, search_rank as rank  # noqa: E402

db.init_db(False)
TODAY = "2026-06-15"


def _ins(conn, table, **cols):
    keys = ", ".join(cols)
    conn.execute(f"INSERT INTO {table} ({keys}) VALUES ({', '.join('?' for _ in cols)})", tuple(cols.values()))


def _seed(conn):
    _ins(conn, "disc_golf_discs", name="Starfire", brand="Acme", plastic="Pro", category="Driver", status="in_bag")
    _ins(conn, "disc_golf_discs", name="Starfire Old", brand="Acme", plastic="Base", category="Driver", status="retired")
    _ins(conn, "disc_golf_discs", name="Putter One", brand="Acme", plastic="Soft", category="Putter", status="in_bag", notes="my starfire backup")
    _ins(conn, "transactions", date="2026-06-10", merchant="Acme Grocery", description="card purchase", category="Groceries", type="expense", amount=12.5)
    _ins(conn, "transactions", date="2025-01-10", merchant="Other Shop", description="acme refund", category="Shopping", type="expense", amount=3)
    _ins(conn, "assignments", title="Acme essay", course_label="ENG 101", due_date="2026-06-20", status="todo")
    _ins(conn, "assignments", title="Acme lab report", course_label="CHEM 100", due_date="2026-05-01", status="done")
    _ins(conn, "notes", title="Trip plan", content="pack the starfire discs", tags="")
    _ins(conn, "cycle_logs", date="2026-06-01", notes="acme note")
    _ins(conn, "vehicles", name="", year=2015, make="Acme", model="Roadster", odometer=1234)
    vid = conn.execute("SELECT id FROM vehicles ORDER BY id DESC LIMIT 1").fetchone()[0]
    _ins(conn, "vehicle_maintenance", vehicle_id=vid, name="Acme oil change", category="Oil")
    conn.commit()


class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = db.get_conn()
        _seed(cls.conn)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def q(self, text, settings=None, **kw):
        s = dict(db.DEFAULT_SETTINGS)
        s["disabled_sections"] = ""  # every app on unless a test says otherwise
        s.update(settings or {})
        return search.search_everything(self.conn, text, settings=s, today=TODAY, **kw)

    def titles(self, res, cat=None):
        return [r["title"] for r in res["results"] if cat is None or r["cat"] == cat]

    def test_word_order_and_cross_field(self):
        a = self.q("starfire acme")
        b = self.q("acme starfire")
        self.assertIn("Starfire", self.titles(a, "discs"))  # brand and name are different columns
        self.assertEqual(self.titles(a, "discs"), self.titles(b, "discs"))

    def test_title_beats_notes_and_in_bag_beats_retired(self):
        discs = self.q("starfire", cat="discs")["results"]
        self.assertEqual([d["title"] for d in discs], ["Starfire", "Starfire Old", "Putter One"])
        self.assertEqual(discs[0]["status"], "in_bag")
        self.assertTrue(discs[1]["done"])

    def test_tabs_summary_and_sections(self):
        res = self.q("acme")
        cats = {c["key"]: c["count"] for c in res["categories"]}
        self.assertEqual(cats["discs"], 3)
        self.assertEqual(cats["transactions"], 2)
        self.assertEqual(cats["assignments"], 2)
        self.assertEqual(len(res["top"]), 6)
        scores = [r["score"] for r in res["results"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        for sec in res["sections"]:
            self.assertLessEqual(len(sec["rows"]), 3)
        best = [c["best"] for c in res["categories"]]
        self.assertEqual(best, sorted(best, reverse=True))

    def test_recent_transaction_ranks_higher(self):
        tx = self.q("acme", cat="transactions")["results"]
        self.assertEqual(tx[0]["title"], "Acme Grocery")

    def test_assignment_open_beats_done(self):
        rows = self.q("acme", cat="assignments")["results"]
        self.assertEqual(rows[0]["title"], "Acme essay")
        self.assertTrue(rows[1]["done"])

    def test_include_done_off_hides_done(self):
        off = json.dumps({"include_done": False})
        titles = self.titles(self.q("acme", settings={"global_search_json": off}, cat="assignments"))
        self.assertEqual(titles, ["Acme essay"])

    def test_disabled_section_returns_nothing(self):
        res = self.q("acme", settings={"disabled_sections": "disc_golf,assignments"})
        keys = {c["key"] for c in res["categories"]}
        self.assertNotIn("discs", keys)
        self.assertNotIn("assignments", keys)
        self.assertIn("transactions", keys)

    def test_cycle_off_by_default_and_feature_gated(self):
        self.assertNotIn("cycle", {c["key"] for c in self.q("acme", settings={"feature_cycle_tracker_enabled": "true"})["categories"]})
        on = json.dumps({"cats": {"cycle": True}})
        self.assertIn("cycle", {c["key"] for c in self.q("acme", settings={"feature_cycle_tracker_enabled": "true", "global_search_json": on})["categories"]})
        # user opted in, but the Cycle app itself is off: still hidden
        self.assertNotIn("cycle", {c["key"] for c in self.q("acme", settings={"global_search_json": on})["categories"]})

    def test_category_off_in_search_settings(self):
        off = json.dumps({"cats": {"transactions": False}})
        res = self.q("acme", settings={"global_search_json": off})
        self.assertNotIn("transactions", {c["key"] for c in res["categories"]})
        # nothing is deleted
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0], 2)

    def test_category_paging(self):
        a = self.q("acme", cat="discs", limit=2, offset=0)
        b = self.q("acme", cat="discs", limit=2, offset=2)
        self.assertEqual((len(a["results"]), a["has_more"], a["count"]), (2, True, 3))
        self.assertEqual((len(b["results"]), b["has_more"]), (1, False))
        self.assertFalse({r["id"] for r in a["results"]} & {r["id"] for r in b["results"]})

    def test_multi_source_category_and_joined_title(self):
        rows = self.q("acme", cat="vehicles")["results"]
        self.assertEqual({r["subtab"] for r in rows}, {"garage", "maintenance"})
        self.assertIn("2015 Acme Roadster", [r["title"] for r in rows])

    def test_sensitive_tables_never_indexed(self):
        tables = {s["table"] for c in search.load_catalog()["categories"] for s in c["sources"]}
        for banned in ("vault_items", "vault_config", "vault_files", "mail_cache", "email_accounts", "ai_messages", "ai_conversations",
                       "plaid_accounts", "plaid_enrollments", "teller_accounts", "teller_enrollments", "sync_local"):
            self.assertNotIn(banned, tables)

    def test_catalog_sections_exist(self):
        valid = set(db.NON_ESSENTIAL_SECTION_TABLES) | {"financial_plans"}
        for c in search.load_catalog()["categories"]:
            for gate in [c.get("gate")] + [s.get("gate") for s in c["sources"]]:
                for sec in (gate or {}).get("sec", []):
                    self.assertIn(sec, valid, f"{c['key']}: unknown section {sec}")
                if (gate or {}).get("feat"):
                    self.assertIn(gate["feat"], db.DEFAULT_SETTINGS)
        keys = [c["key"] for c in search.load_catalog()["categories"]]
        self.assertEqual(len(keys), len(set(keys)))

    def test_catalog_columns_exist_in_schema(self):
        for c in search.load_catalog()["categories"]:
            for s in c["sources"]:
                have = {r[1] for r in self.conn.execute(f"PRAGMA table_info({s['table']})").fetchall()}
                self.assertTrue(have, f"missing table {s['table']}")
                for col in search._source_columns(s):
                    self.assertIn(col, have, f"{s['table']}.{col}")

    def test_phone_blocks_point_at_real_tabs(self):
        """Every source says where it lands on the phone, and the tab keys exist in mobile/app.js."""
        import re
        app = (ROOT / "mobile" / "app.js").read_text(encoding="utf-8")
        tabs = set(re.findall(r'^\s*\["([a-z_]+)", "[^"]*", "[^"]*"\],?$', app[app.index("const ALL_MOBILE_TABS"):app.index("const MOBILE_CORE_TABS")], re.M))
        tabs |= {"plans", "workouts", "more"}
        for c in search.load_catalog()["categories"]:
            for s in c["sources"]:
                m = s.get("m")
                self.assertTrue(m, f"{c['key']}/{s['table']} has no phone block")
                if m.get("skip"):
                    continue
                self.assertIn(m["nav"]["tab"], tabs, f"{s['table']} nav tab")
                if m.get("tab"):
                    self.assertIn(m["tab"], tabs, f"{s['table']} gate tab")

    def test_empty_and_injection_like_queries(self):
        self.assertEqual(self.q("")["results"], [])
        self.assertEqual(self.q("'; DROP TABLE notes; --")["results"], [])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0], 1)
        self.assertEqual(self.q("%%")["results"], [])  # LIKE wildcards are not tokens

    def test_settings_defaults_and_clamp(self):
        self.assertEqual(search.parse_cfg({"global_search_json": "not json"})["per_section"], 3)
        self.assertEqual(search.parse_cfg({"global_search_json": '{"per_section": 99}'})["per_section"], 10)
        self.assertIn("global_search_json", db.DEFAULT_SETTINGS)


PARITY_CASES = [
    ("starfire", "Starfire", [["Acme", 3], ["Pro", 2]], None, TODAY, 6),
    ("acme starfire", "Starfire", [["Acme", 3]], None, TODAY, 0),
    ("star fire", "Starfire", [], None, TODAY, 0),
    ("destroyer", "Star Destroyer", [], "2026-06-10", TODAY, 0),
    ("star destroyer", "Star Destroyer", [], "2026-06-30", TODAY, -6),
    ("destroyr", "Destroyer", [["notes here", 1]], "2026-03-20", TODAY, 0),
    ("grocery", "Acme Grocery Store", [["Groceries", 3], ["card purchase", 2]], "2026-06-15", TODAY, 0),
    ("refund", "Other", [["acme refund", 2]], "2025-01-10", TODAY, 0),
    ("a+", "A+ Plan", [], "bad-date", TODAY, 0),
    ("zzz", "Nothing", [["here", 1]], None, TODAY, 0),
    ("ünï", "Ünï Café", [["café", 2]], None, TODAY, 0),
    ("oil change", "Acme oil change", [["Oil", 2]], "2026-02-30", TODAY, 0),
]


class ParityTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_python_and_js_scores_agree(self):
        script = (
            "const R=require(process.argv[1]);const cases=JSON.parse(require('fs').readFileSync(0,'utf8'));"
            "console.log(JSON.stringify(cases.map(c=>R.score(c[0],c[1],c[2],c[3],c[4],c[5]))));"
        )
        proc = subprocess.run(["node", "-e", script, str(ROOT / "static" / "search_rank.js")], input=json.dumps(PARITY_CASES),
                              capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        js = json.loads(proc.stdout)
        py = [rank.score(c[0], c[1], c[2], c[3], c[4], c[5]) for c in PARITY_CASES]
        self.assertEqual(py, js)
        self.assertIsNone(py[9])  # no match
        self.assertGreater(py[0], py[2])  # exact beats split word

    def test_catalog_js_is_generated_from_json(self):
        js = (ROOT / "static" / "search_catalog.js").read_text(encoding="utf-8")
        data = json.loads((ROOT / "static" / "search_catalog.json").read_text(encoding="utf-8"))
        data.pop("_doc", None)
        body = js.split("window.LL_SEARCHCAT = ", 1)[1].rstrip().rstrip(";")
        self.assertEqual(json.loads(body), data, "run: python3 package_pwa.py")


if __name__ == "__main__":
    unittest.main()
