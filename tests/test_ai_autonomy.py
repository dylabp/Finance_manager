"""Tests for AI autonomy scale, risk tiers, hard safety boundary, and Undo (R3)."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name

from backend import ai_integration as ai, ai_safety, db  # noqa: E402


class RiskTierTests(unittest.TestCase):
    def test_every_action_spec_has_valid_tier(self):
        for name, spec in ai.ACTION_SPECS.items():
            self.assertIn("tier", spec, f"ACTION_SPECS[{name}] missing tier")
            self.assertIn(spec["tier"], ai_safety.WRITE_TIERS, f"Invalid tier for {name}: {spec['tier']}")
        # Key guarantees from spec
        for money_act in ("add_transaction", "update_transaction", "delete_transaction", "add_account", "update_account", "add_subscription", "update_subscription", "delete_subscription"):
            self.assertEqual(ai.ACTION_SPECS[money_act]["tier"], "high_write")
        for med_act in ("add_medication", "update_medication"):
            self.assertEqual(ai.ACTION_SPECS[med_act]["tier"], "high_write")
        for name, spec in ai.ACTION_SPECS.items():
            if spec["op"] == "delete":
                self.assertEqual(spec["tier"], "high_write", f"Delete action {name} must be high_write")
        for low_act in ("add_reminder", "add_appointment", "add_planner_block", "add_note", "add_shopping_item", "add_diet_entry", "add_workout", "add_daily_wellness", "add_running_entry", "add_assignment"):
            self.assertEqual(ai.ACTION_SPECS[low_act]["tier"], "low_write")


class DecisionMatrixTests(unittest.TestCase):
    def test_level_by_tier_matrix(self):
        expected = {
            "strict": {"read": "ask", "low_write": "ask", "medium_write": "ask", "high_write": "ask"},
            "auto_read": {"read": "run", "low_write": "ask", "medium_write": "ask", "high_write": "ask"},
            "smart": {"read": "run", "low_write": "run", "medium_write": "ask", "high_write": "ask"},
            "full": {"read": "run", "low_write": "run", "medium_write": "run", "high_write": "ask"},
        }
        for lv, row in expected.items():
            for tier, want in row.items():
                got = ai_safety.decide(tier, {"ai_autonomy_level": lv})
                self.assertEqual(got, want, f"level={lv}, tier={tier} -> {got} != {want}")

    def test_blocked_and_sensitive_and_overrides(self):
        self.assertEqual(ai_safety.decide("low_write", {"ai_autonomy_level": "full"}, is_blocked=True), "block")
        self.assertEqual(ai_safety.decide("low_write", {"ai_autonomy_level": "full"}, is_sensitive=True), "ask")
        self.assertEqual(ai_safety.decide("low_write", {"ai_autonomy_level": "smart"}, disclaimer_accepted=False), "ask")
        # Domain override ask forces ask; auto cannot override high_write
        s_ask = {"ai_autonomy_level": "full", "ai_autonomy_overrides_json": json.dumps({"notes": "ask"})}
        self.assertEqual(ai_safety.decide("medium_write", s_ask, domain="notes"), "ask")
        s_auto = {"ai_autonomy_level": "auto_read", "ai_autonomy_overrides_json": json.dumps({"notes": "auto", "transactions": "auto"})}
        self.assertEqual(ai_safety.decide("medium_write", s_auto, domain="notes"), "run")
        self.assertEqual(ai_safety.decide("high_write", s_auto, domain="transactions"), "ask")

    def test_legacy_mapping_and_default_smart(self):
        self.assertEqual(ai_safety.map_legacy_mode("review_all"), "auto_read")
        self.assertEqual(ai_safety.map_legacy_mode("auto_low_risk"), "smart")
        self.assertEqual(ai_safety.map_legacy_mode("auto_all_non_sensitive"), "full")
        self.assertEqual(ai_safety.effective_autonomy_level({}), "smart")
        self.assertEqual(ai_safety.effective_autonomy_level({"dev_ai_auto_commit_mode": "review_all"}), "smart")
        self.assertEqual(ai_safety.effective_autonomy_level({"dev_ai_auto_commit_mode": "auto_all_non_sensitive"}), "full")


class HardBoundaryTests(unittest.TestCase):
    def test_secret_keys_and_safe_substring(self):
        for bad in ("openai_api_key", "sync_token", "app_pin", "pin_hash", "plaid_secret", "teller_token", "lockdown_enabled", "vault_passphrase", "smtp_password", "auto_backup_dir"):
            self.assertTrue(ai_safety.is_secret_setting_key(bad), f"Expected blocked: {bad}")
        for ok in ("theme", "currency", "shopping_sort", "notif_reminders", "layout_mode"):
            self.assertFalse(ai_safety.is_secret_setting_key(ok), f"Expected allowed: {ok}")

    def test_hard_boundary_checks(self):
        self.assertIsNotNone(ai_safety.check_hard_boundary("update_setting", "settings", {"key": "plaid_secret", "value": "x"}))
        self.assertIsNotNone(ai_safety.check_hard_boundary("add_note", "vault_files", {"title": "x"}))
        self.assertIsNotNone(ai_safety.check_hard_boundary("add_note", "passwords", {"title": "x"}))
        self.assertIsNotNone(ai_safety.check_hard_boundary("add_note", "file_cabinet_blobs", {"title": "x"}))
        self.assertIsNotNone(ai_safety.check_hard_boundary("wipe_database", "transactions", {}))
        self.assertIsNotNone(ai_safety.check_hard_boundary("delete_backup", "backups", {}))
        self.assertIsNone(ai_safety.check_hard_boundary("add_reminder", "reminders", {"title": "Test"}))

    def test_batch_delete_limit(self):
        three = [{"action_type": "delete_note", "op": "delete"} for _ in range(3)]
        four = [{"action_type": "delete_note", "op": "delete"} for _ in range(4)]
        self.assertIsNone(ai_safety.check_batch_delete_limit(three))
        self.assertIsNotNone(ai_safety.check_batch_delete_limit(four))


class QueueCommitUndoTests(unittest.TestCase):
    def setUp(self):
        db.init_db()
        self.conn = db.get_conn()
        ai.ensure_ai_tables(self.conn)
        self._snap = {}
        for tbl in ("ai_action_log", "ai_pending_actions", "reminders", "notes"):
            self._snap[tbl] = [dict(r) for r in self.conn.execute(f"SELECT * FROM {tbl}").fetchall()]
            self.conn.execute(f"DELETE FROM {tbl}")
        self.conn.commit()
        self.base_settings = {
            "ai_disclaimer_accepted": "true",
            "ai_autonomy_level": "smart",
            "ai_autonomy_overrides_json": "{}",
            "auto_backup_enabled": "true",
        }

    def tearDown(self):
        for tbl in ("ai_action_log", "ai_pending_actions", "reminders", "notes"):
            self.conn.execute(f"DELETE FROM {tbl}")
            rows = self._snap.get(tbl) or []
            if rows:
                cols = list(rows[0].keys())
                ph = ", ".join(["?"] * len(cols))
                self.conn.executemany(
                    f"INSERT INTO {tbl} ({', '.join(cols)}) VALUES ({ph})",
                    [[r[c] for c in cols] for r in rows],
                )
        self.conn.commit()
        self.conn.close()

    def _block(self, items):
        return f"```lifeledger_actions\n{json.dumps(items)}\n```"

    def test_smart_auto_commits_low_write_with_undo_and_throttles_backup(self):
        first = ai.parse_and_queue_actions(
            self.conn, self.base_settings,
            self._block([{"action_type": "add_reminder", "summary": "Call dentist", "payload": {"title": "Call dentist", "due_date": "2027-01-03"}}]),
            None, None,
        )
        self.assertEqual(first[0]["status"], "committed")
        self.assertTrue(first[0].get("log_id"))
        bkp1 = self.conn.execute("SELECT backup_filename FROM ai_action_log WHERE id = ?", (first[0]["log_id"],)).fetchone()[0]
        self.assertTrue(bkp1.startswith("lifeledger-backup-pre-ai"))

        second = ai.parse_and_queue_actions(
            self.conn, self.base_settings,
            self._block([{"action_type": "add_reminder", "summary": "Buy milk", "payload": {"title": "Buy milk"}}]),
            None, None,
        )
        self.assertEqual(second[0]["status"], "committed")
        bkp2 = self.conn.execute("SELECT backup_filename FROM ai_action_log WHERE id = ?", (second[0]["log_id"],)).fetchone()[0]
        self.assertEqual(bkp1, bkp2)  # reused backup within 10 minutes

        # Undo reverts the created reminder
        res = ai.undo_logged_action(self.conn, first[0]["log_id"])
        self.assertTrue(res["ok"])
        titles = [r[0] for r in self.conn.execute("SELECT title FROM reminders").fetchall()]
        self.assertNotIn("Call dentist", titles)
        self.assertIn("Buy milk", titles)

    def test_smart_asks_for_medium_and_full_asks_for_high(self):
        q_med = ai.parse_and_queue_actions(
            self.conn, self.base_settings,
            self._block([{"action_type": "set_budget", "summary": "Groceries budget", "payload": {"category": "Groceries", "weekly_limit": 120}}]),
            None, None,
        )
        self.assertEqual(q_med[0]["status"], "pending")

        full_s = {**self.base_settings, "ai_autonomy_level": "full"}
        q_high = ai.parse_and_queue_actions(
            self.conn, full_s,
            self._block([{"action_type": "add_transaction", "summary": "Coffee", "payload": {"amount": 5.5, "type": "expense", "description": "Coffee"}}]),
            None, None,
        )
        self.assertEqual(q_high[0]["status"], "pending")

    def test_blocked_at_queue_and_commit_time_and_bulk_deletes(self):
        full_s = {**self.base_settings, "ai_autonomy_level": "full"}
        # Queue-time block: secret setting + 4 deletes
        q = ai.parse_and_queue_actions(
            self.conn, full_s,
            self._block([
                {"action_type": "update_setting", "summary": "Leak token", "payload": {"key": "sync_token", "value": "bad"}},
                {"action_type": "delete_note", "summary": "d1", "target_id": 1},
                {"action_type": "delete_note", "summary": "d2", "target_id": 2},
                {"action_type": "delete_note", "summary": "d3", "target_id": 3},
                {"action_type": "delete_note", "summary": "d4", "target_id": 4},
            ]),
            None, None,
        )
        self.assertEqual(q, [])
        blocked_cnt = self.conn.execute("SELECT COUNT(*) FROM ai_action_log WHERE status = 'blocked'").fetchone()[0]
        self.assertGreaterEqual(blocked_cnt, 2)

        # Commit-time re-check: tamper a pending row directly in DB to simulate bypass attempt
        cur = self.conn.execute(
            "INSERT INTO ai_pending_actions (action_type, target_table, summary, payload_json, status) VALUES ('update_setting', 'settings', 'Tampered', ?, 'pending')",
            (json.dumps({"key": "openai_api_key", "value": "sk-evil"}),),
        )
        aid = int(cur.lastrowid)
        self.conn.commit()
        res = ai.commit_actions_batch(self.conn, [aid], committed_by="user_approved")
        self.assertFalse(res["ok"])
        self.assertTrue(res["failed"][0].get("blocked"))
        st = self.conn.execute("SELECT status FROM ai_pending_actions WHERE id = ?", (aid,)).fetchone()[0]
        self.assertEqual(st, "blocked")

    def test_tool_approval_event(self):
        ai_safety.register_tool_approval("c1")
        t = threading.Timer(0.05, lambda: ai_safety.resolve_tool_approval("c1", True))
        t.start()
        self.assertTrue(ai_safety.wait_tool_approval("c1", timeout=2.0))
        ai_safety.register_tool_approval("c2")
        self.assertFalse(ai_safety.wait_tool_approval("c2", timeout=0.1))


if __name__ == "__main__":
    unittest.main()
