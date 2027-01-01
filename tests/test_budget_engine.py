"""Unit tests for unified Budget & Goals computation engine (backend/budget_engine.py)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory(prefix="ll_bud_test_")
os.environ.setdefault("LIFELEDGER_DATA_DIR", _TMP.name)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import db as _db
from backend.budget_engine import (
    compute_budget_dashboard,
    effective_ym,
    set_month_override,
    sync_sources_into_budget,
    upsert_budget_line,
)


class BudgetEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        _db.init_db(seed_demo_if_new=False)

    def setUp(self) -> None:
        self.conn = _db.get_conn()
        self._tables = ("budget_lines", "budgets", "goals", "subscriptions", "transactions", "accounts", "category_rules")
        self._snaps = {t: [dict(r) for r in self.conn.execute(f"SELECT * FROM {t}").fetchall()] for t in self._tables}
        for t in self._tables:
            self.conn.execute(f"DELETE FROM {t}")
        self.conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('budget_shift_late_income', 'true')")
        self.conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('budget_shift_late_income_day', '21')")
        self.conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('budget_savings_rate_mode', 'allocated')")
        self.conn.commit()

    def tearDown(self) -> None:
        for t in self._tables:
            self.conn.execute(f"DELETE FROM {t}")
        for t in self._tables:
            rows = self._snaps[t]
            if rows:
                cols = list(rows[0].keys())
                q = f"INSERT INTO {t} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})"
                for r in rows:
                    self.conn.execute(q, [r[c] for c in cols])
        self.conn.commit()
        self.conn.close()

    def test_late_income_shift_rollover(self) -> None:
        self.assertEqual(effective_ym("2026-12-25", "income", True, 21), "2027-01")
        self.assertEqual(effective_ym("2026-12-15", "income", True, 21), "2026-12")
        # Expenses are never shifted
        self.assertEqual(effective_ym("2026-12-25", "expense", True, 21), "2026-12")
        self.assertEqual(effective_ym("2026-12-25", "income", False, 21), "2026-12")

    def test_dashboard_actuals_late_income_and_overrides(self) -> None:
        upsert_budget_line(self.conn, {"name": "Salary", "section": "income", "category": "Paycheck", "monthly_target": 4000})
        groc = upsert_budget_line(self.conn, {"name": "Groceries", "section": "variable_expense", "category": "Groceries", "monthly_target": 500})
        set_month_override(self.conn, groc["id"], "2027-01", 650)
        upsert_budget_line(self.conn, {"name": "Emergency", "section": "savings", "category": "Savings", "monthly_target": 800})
        # Legacy weekly budget (distinct category) should surface virtually without duplicating
        self.conn.execute("INSERT INTO budgets (category, weekly_limit) VALUES ('Gas & Fuel', 43.33)")

        # Late Dec paycheck shifts into Jan 2027!
        self.conn.execute("INSERT INTO transactions (date, description, merchant, category, type, amount) VALUES ('2026-12-28', 'Employer Payroll', 'Employer', 'Paycheck', 'income', 4000)")
        self.conn.execute("INSERT INTO transactions (date, description, merchant, category, type, amount) VALUES ('2027-01-05', 'Local Grocer', 'Local Grocer', 'Groceries', 'expense', 200)")
        self.conn.execute("INSERT INTO transactions (date, description, merchant, category, type, amount) VALUES ('2027-01-06', 'Savings Deposit', 'Bank', 'Savings', 'expense', 800)")
        self.conn.commit()

        d = compute_budget_dashboard(self.conn, year=2027, month=1)
        self.assertEqual(d["summary"]["actual_income"], 4000.0)
        self.assertEqual(d["summary"]["planned_variable"], 650.0 + round(43.33 * (52.0 / 12.0), 2))
        self.assertEqual(d["summary"]["actual_savings"], 800.0)
        self.assertEqual(d["summary"]["savings_rate"], 20.0)  # 800 / 4000
        # Gas virtual row surfaced cleanly
        gas_rows = [r for r in d["sections"]["variable_expense"] if r["category"] == "Gas & Fuel"]
        self.assertEqual(len(gas_rows), 1)
        self.assertTrue(gas_rows[0]["is_virtual_legacy"])

    def test_sync_sources_idempotent(self) -> None:
        self.conn.execute(
            "INSERT INTO accounts (name, type, balance, monthly_payment, is_active) VALUES ('Sample Card', 'credit_card', 900, 150, 1)"
        )
        self.conn.execute(
            "INSERT INTO subscriptions (name, category, amount, frequency, next_due_date, status) VALUES ('Sample Stream', 'Phone & Subscriptions', 120, 'annual', '2027-02-01', 'active')"
        )
        self.conn.execute(
            "INSERT INTO goals (name, target_amount, current_amount, target_date) VALUES ('Rainy Day', 1200, 200, '2027-12-31')"
        )
        self.conn.commit()

        r1 = sync_sources_into_budget(self.conn, "all")
        self.assertEqual(r1["added"], 3)
        r2 = sync_sources_into_budget(self.conn, "all")
        self.assertEqual(r2["added"], 0)
        sub_line = self.conn.execute("SELECT monthly_target FROM budget_lines WHERE name='Sample Stream'").fetchone()
        self.assertAlmostEqual(float(sub_line["monthly_target"]), 10.0, places=2)


if __name__ == "__main__":
    unittest.main()
