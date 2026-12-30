"""Spending Breakdown: transfers and brokerage activity must not count as spending, real contributions are "invested".

Regression for "Investment is far bigger than what I actually spent": Plaid brokerage buys/sells/contributions
were stored as expense/income rows (category "Investment") and the bank-side deposit to a brokerage lost its
"investment" rule type, so all of it landed in spending and income.

Run:  cd finance_manager && python3 -m unittest discover -s tests -v

Uses a throwaway data dir (never ./data). stdlib only. All fixtures are made up.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sqlite3
import subprocess
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name  # must be set before backend.db is imported
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend import db  # noqa: E402
from backend.analytics import (  # noqa: E402
    NOT_INVESTMENT_FLOW_SQL,
    cashflow_bucket,
    compute_dashboard,
    compute_metrics,
)

db.init_db(False)

DAY = (dt.date.today() - dt.timedelta(days=2)).isoformat()

# (label, type, amount, category, source, is_transfer, manual_override, expected bucket)
ROWS = [
    ("groceries", "expense", 100.0, "Groceries", "manual", 0, 0, "spending"),
    ("paycheck", "income", 2000.0, "Income", "plaid", 0, 0, "income"),
    # matched account-to-account transfer (both legs flagged) is in no total
    ("xfer out", "expense", 750.0, "Transfer", "plaid", 1, 0, "transfer"),
    ("xfer in", "income", 750.0, "Transfer", "plaid", 1, 0, "transfer"),
    # a REAL contribution: money put into investments counts as invested, never as spending
    ("manual 401k contribution", "investment", 500.0, "401(k) & Retirement", "manual", 0, 0, "invested"),
    # bank-side deposit to a brokerage: Plaid dropped the rule's "investment" type
    ("plaid deposit to brokerage", "expense", 300.0, "Investment", "plaid", 0, 0, "invested"),
    # brokerage-internal activity (same money changing form inside the brokerage)
    ("plaid buy", "expense", 4000.0, "Investment", "plaid_inv", 0, 0, "internal"),
    ("plaid sell (rebalance)", "income", 4000.0, "Investment", "plaid_inv", 0, 0, "internal"),
    ("plaid cash contribution leg", "income", 300.0, "Investment", "plaid_inv", 0, 0, "internal"),
    # dividends and fees on a brokerage are real income / real expense
    ("plaid dividend", "income", 20.0, "Other Income", "plaid_inv", 0, 0, "income"),
    ("plaid brokerage fee", "expense", 5.0, "Taxes & Fees", "plaid_inv", 0, 0, "spending"),
    # the user's own choices are respected
    ("hand-edited plaid row", "expense", 40.0, "Investment", "plaid", 0, 1, "spending"),
    ("manual expense filed as Investment", "expense", 25.0, "Investment", "manual", 0, 0, "spending"),
]
SPENDING = 100.0 + 5.0 + 40.0 + 25.0
INCOME = 2000.0 + 20.0
INVESTED = 500.0 + 300.0


def _row(r):
    label, tp, amt, cat, src, tr, mo, _ = r
    return {"description": label, "merchant": label, "type": tp, "amount": amt, "category": cat,
            "source": src, "is_transfer": tr, "manual_override": mo}


class TestBucket(unittest.TestCase):
    def test_every_fixture_row(self):
        for r in ROWS:
            with self.subTest(r[0]):
                self.assertEqual(cashflow_bucket(_row(r)), r[7])

    def test_missing_fields_are_safe(self):
        self.assertEqual(cashflow_bucket({"type": "expense", "amount": 5}), "spending")
        self.assertEqual(cashflow_bucket({"type": "income", "is_transfer": None, "source": None}), "income")
        self.assertEqual(cashflow_bucket({"type": "transfer"}), "transfer")


class TestSpendingBreakdown(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with db.get_conn() as c:
            c.execute("DELETE FROM transactions")
            for r in ROWS:
                d = _row(r)
                c.execute(
                    """INSERT INTO transactions (date, description, merchant, category, type, amount, source, is_transfer, manual_override, is_demo)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                    (DAY, d["description"], d["merchant"], d["category"], d["type"], d["amount"], d["source"], d["is_transfer"], d["manual_override"]),
                )
            c.commit()
            cls.m = compute_metrics(c, "3M")
            cls.dash = compute_dashboard(c, "3M")

    def test_total_spending_excludes_transfers_and_brokerage_activity(self):
        self.assertEqual(self.m["kpis"]["total_spending"], SPENDING)

    def test_income_excludes_sells_and_contribution_legs(self):
        self.assertEqual(self.m["kpis"]["total_income"], INCOME)

    def test_real_contributions_are_invested_not_spent(self):
        self.assertEqual(self.m["kpis"]["total_invested"], INVESTED)

    def test_category_breakdown_only_holds_real_spending(self):
        cats = {c["category"]: c["amount"] for c in self.m["spending_by_category"]}
        # only what the user typed in or edited by hand is "Investment" spending (40 + 25), not 4000 of buys
        self.assertEqual(cats, {"Groceries": 100.0, "Taxes & Fees": 5.0, "Investment": 65.0})
        self.assertAlmostEqual(sum(c["pct"] for c in self.m["spending_by_category"]), 100.0, delta=0.2)

    def test_savings_rate_not_inflated_by_rebalances(self):
        self.assertEqual(self.m["kpis"]["net_cash_flow"], INCOME - SPENDING)

    def test_weekly_dashboard_matches(self):
        weeks = self.dash["weekly_history"]
        self.assertEqual(round(sum(w["spending"] for w in weeks), 2), SPENDING)
        self.assertEqual(round(sum(w["income"] for w in weeks), 2), INCOME)

    def test_sql_twin_agrees_with_python_classifier(self):
        """NOT_INVESTMENT_FLOW_SQL (used by dashboard / budgets / AI digest / KDE widget) matches cashflow_bucket."""
        with db.get_conn() as c:
            rows = c.execute(
                "SELECT description, type, source, category, manual_override, is_transfer, "
                f"({NOT_INVESTMENT_FLOW_SQL}) AS keep FROM transactions"
            ).fetchall()
        self.assertEqual(len(rows), len(ROWS))
        for r in rows:
            if r["is_transfer"] or r["type"] not in ("income", "expense", "payment", "deposit", "refund"):
                continue  # is_transfer is filtered by its own clause in each query
            kind = cashflow_bucket(dict(r))
            with self.subTest(r["description"]):
                self.assertEqual(bool(r["keep"]), kind in ("income", "spending"))
        with db.get_conn() as c:
            spend_sql = c.execute(
                "SELECT COALESCE(SUM(amount),0) FROM transactions WHERE COALESCE(is_transfer,0)=0 AND type IN ('expense','payment') AND "
                + NOT_INVESTMENT_FLOW_SQL
            ).fetchone()[0]
        self.assertEqual(spend_sql, SPENDING)


class TestMobileParity(unittest.TestCase):
    def test_mobile_bucket_matches_python(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        src = (ROOT / "mobile" / "app.js").read_text(encoding="utf-8")
        m = re.search(r"(const INVESTMENT_CATEGORIES = .*?)\n\s*function computeFinanceStats30d", src, re.S)
        self.assertIsNotNone(m, "cashflowBucket not found in mobile/app.js")
        script = (
            m.group(1)
            + "\nconst rows = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
            + "\nprocess.stdout.write(JSON.stringify(rows.map(cashflowBucket)));"
        )
        res = subprocess.run([node, "-e", script], input=json.dumps([_row(r) for r in ROWS]), capture_output=True, text=True, timeout=30)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout), [cashflow_bucket(_row(r)) for r in ROWS])


if __name__ == "__main__":
    unittest.main()
