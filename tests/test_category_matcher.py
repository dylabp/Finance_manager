"""Unit tests for the unified auto-categorization engine (backend/category_matcher.py)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory(prefix="ll_cat_test_")
os.environ.setdefault("LIFELEDGER_DATA_DIR", _TMP.name)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import db as _db
from backend.category_matcher import (
    apply_rules_safe,
    assign_transaction_and_learn,
    build_merchant_profiles,
    match_rules_for_tx,
    normalize_merchant_key,
    suggest_for_tx,
    upsert_rule,
    validate_regex_pattern,
)


class CategoryMatcherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        _db.init_db(seed_demo_if_new=False)

    def setUp(self) -> None:
        self.conn = _db.get_conn()
        self._snap_tx = [dict(r) for r in self.conn.execute("SELECT * FROM transactions").fetchall()]
        self._snap_rules = [dict(r) for r in self.conn.execute("SELECT * FROM category_rules").fetchall()]
        self._snap_locks = [dict(r) for r in self.conn.execute("SELECT * FROM record_locks").fetchall()]
        self.conn.execute("DELETE FROM transactions")
        self.conn.execute("DELETE FROM category_rules")
        self.conn.execute("DELETE FROM record_locks")
        self.conn.commit()

    def tearDown(self) -> None:
        self.conn.execute("DELETE FROM transactions")
        self.conn.execute("DELETE FROM category_rules")
        self.conn.execute("DELETE FROM record_locks")
        for tbl, rows in (("transactions", self._snap_tx), ("category_rules", self._snap_rules), ("record_locks", self._snap_locks)):
            if rows:
                cols = list(rows[0].keys())
                q = f"INSERT INTO {tbl} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})"
                for r in rows:
                    self.conn.execute(q, [r[c] for c in cols])
        self.conn.commit()
        self.conn.close()

    def test_normalize_strips_bank_noise(self) -> None:
        key, _ = normalize_merchant_key("", "POS DEBIT SQ *CORNER BAKERY #4122 TX")
        self.assertIn("corner bakery", key)
        self.assertNotIn("4122", key)

    def test_match_modes_and_scopes(self) -> None:
        r_word = upsert_rule(self.conn, {"pattern": "gas", "match_type": "word", "category": "Gas & Fuel", "priority": 50})
        self.assertIsNone(match_rules_for_tx(description="Vegas Resort", rules=[r_word]))
        hit = match_rules_for_tx(description="City Gas Station", rules=[r_word])
        self.assertIsNotNone(hit)
        self.assertEqual(hit["category"], "Gas & Fuel")

        r_scoped = upsert_rule(self.conn, {
            "pattern": "acme",
            "match_type": "contains",
            "category": "Big Purchase",
            "min_amount": 100,
            "max_amount": 500,
            "account_id": 7,
            "priority": 60,
        })
        self.assertIsNone(match_rules_for_tx(description="Acme Co", rules=[r_scoped], amount=40, account_id=7))
        self.assertIsNone(match_rules_for_tx(description="Acme Co", rules=[r_scoped], amount=200, account_id=9))
        hit2 = match_rules_for_tx(description="Acme Co", rules=[r_scoped], amount=200, account_id=7)
        self.assertIsNotNone(hit2)
        self.assertEqual(hit2["category"], "Big Purchase")

    def test_source_precedence_manual_over_learned_over_system(self) -> None:
        rules = [
            {"id": 1, "pattern": "alpha", "category": "System Cat", "source": "system", "priority": 100, "enabled": 1},
            {"id": 2, "pattern": "alpha", "category": "Learned Cat", "source": "learned", "priority": 50, "enabled": 1},
            {"id": 3, "pattern": "alpha", "category": "Manual Cat", "source": "manual", "priority": 10, "enabled": 1},
        ]
        hit = match_rules_for_tx(description="Alpha Shop", rules=rules)
        self.assertEqual(hit["category"], "Manual Cat")

    def test_regex_validation_rejects_nested_quantifiers(self) -> None:
        self.assertIsNotNone(validate_regex_pattern("(a+)+$"))
        self.assertIsNotNone(validate_regex_pattern("[unclosed"))
        self.assertIsNone(validate_regex_pattern(r"^netflix\b"))

    def test_apply_rules_safe_respects_manual_override(self) -> None:
        upsert_rule(self.conn, {"pattern": "market", "category": "Groceries", "priority": 80})
        self.conn.execute(
            "INSERT INTO transactions (date, description, merchant, category, type, amount, manual_override) VALUES ('2026-06-01', 'Fresh Market', 'Fresh Market', 'Other', 'expense', 42.0, 0)"
        )
        self.conn.execute(
            "INSERT INTO transactions (date, description, merchant, category, type, amount, manual_override) VALUES ('2026-06-02', 'Fresh Market', 'Fresh Market', 'Dining', 'expense', 15.0, 1)"
        )
        self.conn.commit()
        res = apply_rules_safe(self.conn, respect_manual=True)
        self.assertEqual(res["updated_count"], 1)
        self.assertEqual(res["skipped_manual"], 1)
        cats = [r["category"] for r in self.conn.execute("SELECT category FROM transactions ORDER BY date").fetchall()]
        self.assertEqual(cats, ["Groceries", "Dining"])

    def test_history_learning_and_assign_transaction_and_learn(self) -> None:
        for d in ("2026-05-01", "2026-05-08", "2026-05-15"):
            self.conn.execute(
                "INSERT INTO transactions (date, description, merchant, category, type, amount, manual_override) VALUES (?, 'Sunrise Cafe', 'Sunrise Cafe', 'Coffee', 'expense', 6.50, 0)",
                (d,),
            )
        cur = self.conn.execute(
            "INSERT INTO transactions (date, description, merchant, category, type, amount, manual_override) VALUES ('2026-05-22', 'Sunrise Cafe', 'Sunrise Cafe', 'Other', 'expense', 6.75, 0)"
        )
        tid = int(cur.lastrowid)
        self.conn.commit()
        txns = [dict(r) for r in self.conn.execute("SELECT * FROM transactions").fetchall()]
        profiles = build_merchant_profiles(txns)
        target = next(t for t in txns if t["id"] == tid)
        sug = suggest_for_tx(target, [], profiles)
        self.assertIsNotNone(sug)
        self.assertEqual(sug["suggested_category"], "Coffee")
        self.assertEqual(sug["confidence"], "high")

        # Assign + learn rule
        out = assign_transaction_and_learn(self.conn, tid, category="Coffee & Drinks", remember_rule=True, pattern="sunrise cafe", apply_similar=False)
        self.assertTrue(out["ok"])
        self.assertIsNotNone(out["rule"])
        row = self.conn.execute("SELECT category, manual_override FROM transactions WHERE id=?", (tid,)).fetchone()
        self.assertEqual(row["category"], "Coffee & Drinks")
        self.assertEqual(row["manual_override"], 1)


if __name__ == "__main__":
    unittest.main()
