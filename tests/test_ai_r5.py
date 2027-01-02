"""Tests for R5: cross-module get_summary, suggest_automations, DATA_DOMAINS, and new actions."""

from __future__ import annotations

import datetime as dt
import json
import os
import tempfile
import unittest

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name

from backend import ai_integration as ai, ai_tools, db  # noqa: E402


class CrossModuleAndDomainTests(unittest.TestCase):
    def setUp(self):
        db.init_db()
        self.conn = db.get_conn()
        ai.ensure_ai_tables(self.conn)
        self._snap = {}
        for t in ("mail_cache", "transactions", "category_rules", "subscriptions", "reminders", "ai_automations", "ai_pending_actions", "ai_action_log"):
            self._snap[t] = [dict(r) for r in self.conn.execute(f"SELECT * FROM {t}").fetchall()]
            self.conn.execute(f"DELETE FROM {t}")
        self._orig_settings = db.get_settings(self.conn)
        self.conn.commit()

    def tearDown(self):
        for t, rows in self._snap.items():
            self.conn.execute(f"DELETE FROM {t}")
            if rows:
                cols = list(rows[0].keys())
                ph = ", ".join(["?"] * len(cols))
                self.conn.executemany(f"INSERT INTO {t} ({', '.join(cols)}) VALUES ({ph})", [[r[c] for c in cols] for r in rows])
        self.conn.commit()
        self.conn.close()

    def test_missing_tables_added_to_data_domains(self):
        by_key = {d["key"]: set(d["tables"]) for d in ai.DATA_DOMAINS}
        self.assertIn("holding_price_history", by_key["investments"])
        self.assertIn("supplements", by_key["medications"])
        self.assertIn("supplement_logs", by_key["medications"])
        self.assertIn("medication_dose_changes", by_key["medications"])

    def test_get_summary_fits_lite_cap_and_gates_mail(self):
        self.conn.execute(
            "INSERT INTO mail_cache (account_id, uid, subject, from_addr, date_iso, snippet, body_text) VALUES (1, 'u1', 'Receipt', 'shop@example.com', '2027-01-01', 'Total $10', 'SECRET BODY TEXT')"
        )
        self.conn.commit()
        enabled_no_mail = {d["key"] for d in ai.DATA_DOMAINS if not d["sensitive"]}
        res = ai_tools.run_tool(
            self.conn, self._orig_settings, enabled_no_mail, "get_summary",
            {"modules": ["money", "health", "running", "disc_golf", "school", "vehicles", "reminders", "email"], "period": "last_30d", "depth": "summary"},
            max_chars=2000,
        )
        self.assertTrue(res["ok"])
        self.assertLessEqual(len(res["text"]), 2000)
        self.assertNotIn("SECRET BODY TEXT", res["text"])
        self.assertNotIn("Receipt", res["text"])

        res_mail = ai_tools.run_tool(
            self.conn, self._orig_settings, enabled_no_mail | {"sensitive_mail"}, "get_summary",
            {"modules": ["email"], "depth": "summary"},
            max_chars=2000,
        )
        self.assertIn("Receipt", res_mail["text"])
        self.assertNotIn("SECRET BODY TEXT", res_mail["text"])

        lite = ai_tools.tool_specs(enabled_no_mail, tier="lite")
        self.assertLessEqual(len(lite), 8)
        self.assertIn("get_summary", {t["name"] for t in lite})

    def test_suggest_automations_on_fixture_rows(self):
        today = dt.date.today()
        d1 = (today - dt.timedelta(days=5)).isoformat()
        d2 = (today - dt.timedelta(days=35)).isoformat()
        d3 = (today - dt.timedelta(days=65)).isoformat()
        for d in (d1, d2, d3):
            self.conn.execute(
                "INSERT INTO transactions (date, description, merchant, category, type, amount, source) VALUES (?, 'COFFEE SHOP', 'Corner Brew', 'Coffee', 'expense', 6.25, 'manual')",
                (d,),
            )
        # Untracked monthly charge
        self.conn.execute(
            "INSERT INTO transactions (date, description, merchant, category, type, amount, source) VALUES (?, 'CLOUD STORAGE', 'Acme Cloud', 'Software', 'expense', 12.99, 'manual')",
            ((today - dt.timedelta(days=2)).isoformat(),),
        )
        self.conn.execute(
            "INSERT INTO transactions (date, description, merchant, category, type, amount, source) VALUES (?, 'CLOUD STORAGE', 'Acme Cloud', 'Software', 'expense', 12.99, 'manual')",
            ((today - dt.timedelta(days=32)).isoformat(),),
        )
        # Overdue reminders
        past = (today - dt.timedelta(days=3)).isoformat()
        self.conn.execute("INSERT INTO reminders (title, due_date, is_completed) VALUES ('Call lab', ?, 0)", (past,))
        self.conn.execute("INSERT INTO reminders (title, due_date, is_completed) VALUES ('Mail form', ?, 0)", (past,))
        self.conn.commit()

        enabled = {d["key"] for d in ai.DATA_DOMAINS if not d["sensitive"]}
        s_clean = {**self._orig_settings, "disabled_sections": ""}
        res = ai_tools.run_tool(self.conn, s_clean, enabled, "suggest_automations", {"focus": "all"}, max_chars=4000)
        self.assertTrue(res["ok"])
        parsed = json.loads(res["text"])
        kinds = {s["kind"] for s in parsed["suggestions"]}
        self.assertIn("category_rule", kinds)
        self.assertIn("untracked_bill", kinds)
        self.assertIn("unused_modules", kinds)
        self.assertIn("overdue_reminders", kinds)

    def test_add_category_rule_and_ai_automation_actions(self):
        self.assertEqual(ai.ACTION_SPECS["add_category_rule"]["tier"], "medium_write")
        self.assertEqual(ai.ACTION_SPECS["add_ai_automation"]["tier"], "medium_write")
        s = {**self._orig_settings, "ai_disclaimer_accepted": "true", "ai_autonomy_level": "full"}
        block = json.dumps([
            {"action_type": "add_category_rule", "summary": "Rule for Corner Brew", "payload": {"pattern": "corner brew", "category": "Coffee"}},
            {"action_type": "add_ai_automation", "summary": "Weekly digest", "payload": {"name": "Weekly Digest", "cadence": "weekly", "prompt": "Summarize week."}},
        ])
        res = ai.parse_and_queue_actions(self.conn, s, f"```lifeledger_actions\n{block}\n```", None, None)
        self.assertEqual(len(res), 2)
        self.assertTrue(all(a["status"] == "committed" for a in res))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM category_rules WHERE pattern='corner brew'").fetchone()[0], 1)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM ai_automations WHERE name='Weekly Digest'").fetchone()[0], 1)

        ai.undo_logged_action(self.conn, res[0]["log_id"])
        ai.undo_logged_action(self.conn, res[1]["log_id"])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM category_rules WHERE pattern='corner brew'").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM ai_automations WHERE name='Weekly Digest'").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
