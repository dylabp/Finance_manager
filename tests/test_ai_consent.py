"""AI on/off alias, per-domain sensitive consent, cloud consent. Synthetic settings only."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import ai_integration as ai, db  # noqa: E402


db.init_db(False)
_SNAP: dict = {}


def setUpModule():
    conn = db.get_conn()
    try:
        _SNAP.update({r[0]: r[1] for r in conn.execute("SELECT key, value FROM settings")})
    finally:
        conn.close()


def tearDownModule():
    conn = db.get_conn()
    try:
        conn.execute("DELETE FROM settings")
        conn.executemany("INSERT INTO settings (key, value) VALUES (?, ?)", list(_SNAP.items()))
        conn.commit()
    finally:
        conn.close()


def _s(**kw):
    base = dict(db.DEFAULT_SETTINGS)
    base.update({k: (v if isinstance(v, str) else json.dumps(v)) for k, v in kw.items()})
    return base


class ConsentTests(unittest.TestCase):
    def test_enabled_by_new_key_or_old_alias(self):
        self.assertFalse(ai.ai_enabled(_s()))
        self.assertTrue(ai.ai_enabled(_s(feature_ai_assistant_enabled="true")))
        self.assertTrue(ai.ai_enabled(_s(dev_ai_integration_enabled="true")))

    def test_sensitive_domain_needs_its_own_consent(self):
        keys = ["transactions", "sensitive_cycle", "sensitive_mail"]
        st = _s(ai_context_domains_json=keys)
        self.assertEqual(ai.get_enabled_domains(st), {"transactions"})
        st = _s(ai_context_domains_json=keys, ai_sensitive_consent_json=["sensitive_cycle"])
        self.assertEqual(ai.get_enabled_domains(st), {"transactions", "sensitive_cycle"})

    def test_passwords_can_never_be_consented(self):
        st = _s(ai_context_domains_json=["sensitive_passwords"], ai_sensitive_consent_json=["sensitive_passwords"], dev_ai_allow_sensitive_access="true", ai_sensitive_disclaimer_accepted="true")
        self.assertNotIn("sensitive_passwords", ai.get_enabled_domains(st))
        out = ai.save_ai_config({"ai_sensitive_consent_json": ["sensitive_passwords", "sensitive_cycle", "transactions", "bogus"]})
        self.assertEqual(json.loads(db.get_settings()["ai_sensitive_consent_json"]), ["sensitive_cycle"])
        self.assertTrue(out["ok"])
        ai.save_ai_config({"ai_sensitive_consent_json": []})

    def test_cloud_gets_sensitive_only_when_also_allowed(self):
        st = _s(ai_context_domains_json=["transactions", "sensitive_cycle"], ai_sensitive_consent_json=["sensitive_cycle"])
        self.assertEqual(ai.get_enabled_domains(ai.apply_cloud_filter(st)), {"transactions"})
        st["ai_cloud_sensitive_domains_json"] = json.dumps(["sensitive_cycle"])
        self.assertEqual(ai.get_enabled_domains(ai.apply_cloud_filter(st)), {"transactions", "sensitive_cycle"})

    def test_turning_the_feature_off_clears_the_old_alias_too(self):
        ai.save_ai_config({"feature_ai_assistant_enabled": True})
        st = db.get_settings()
        self.assertEqual((st["feature_ai_assistant_enabled"], st["dev_ai_integration_enabled"]), ("true", "true"))
        ai.save_ai_config({"feature_ai_assistant_enabled": False})
        st = db.get_settings()
        self.assertFalse(ai.ai_enabled(st))

    def test_cloud_chat_refused_until_consent(self):
        db.update_settings({"ai_disclaimer_accepted": "true", "ai_active_provider": "anthropic", "ai_cloud_consent_json": "[]"})
        ai.save_ai_config({})
        ai.update_ai_keys({"anthropic_api_key": "sk-test-not-real"})
        conn = db.get_conn()
        try:
            with self.assertRaises(ValueError) as cm:
                next(ai.run_chat_stream(conn, {"prompt": "hi"}))
            self.assertIn("cloud_consent", str(cm.exception))
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM ai_messages").fetchone()[0], 0)
        finally:
            conn.close()
            ai.update_ai_keys({"anthropic_api_key": ""})
            db.update_settings({"ai_active_provider": "ollama"})


if __name__ == "__main__":
    unittest.main()


class AutomationScheduleTests(unittest.TestCase):
    def setUp(self):
        import datetime as dt
        self.dt = dt
        self.now = dt.datetime(2026, 12, 30, 12, 0, 0)

    def row(self, cadence="daily", enabled=1, last=""):
        return {"cadence": cadence, "enabled": enabled, "last_run_at": last}

    def test_due_rules(self):
        d = self.dt.datetime.strftime
        self.assertFalse(ai.is_automation_due(self.row("manual"), self.now))
        self.assertFalse(ai.is_automation_due(self.row("daily", enabled=0), self.now))
        self.assertTrue(ai.is_automation_due(self.row("daily"), self.now))  # never run
        self.assertFalse(ai.is_automation_due(self.row("daily", last=d(self.now - self.dt.timedelta(hours=5), "%Y-%m-%d %H:%M:%S")), self.now))
        self.assertTrue(ai.is_automation_due(self.row("daily", last=d(self.now - self.dt.timedelta(hours=22), "%Y-%m-%d %H:%M:%S")), self.now))
        self.assertFalse(ai.is_automation_due(self.row("weekly", last=d(self.now - self.dt.timedelta(days=3), "%Y-%m-%d %H:%M:%S")), self.now))
        self.assertTrue(ai.is_automation_due(self.row("monthly", last=d(self.now - self.dt.timedelta(days=28), "%Y-%m-%d %H:%M:%S")), self.now))

    def test_runner_is_a_quiet_noop_when_off_or_unreachable(self):
        conn = db.get_conn()
        try:
            ai.ensure_ai_tables(conn)
            conn.execute("INSERT INTO ai_automations (name, prompt, cadence) VALUES ('t', 'hi', 'daily')")
            conn.commit()
            db.update_settings({"feature_ai_assistant_enabled": "false", "dev_ai_integration_enabled": "false"})
            self.assertEqual(ai.run_due_automations(conn), [])
            db.update_settings({"feature_ai_assistant_enabled": "true", "ai_disclaimer_accepted": "true", "ai_active_provider": "ollama",
                                "ai_ollama_model": "demo", "ai_ollama_url": "http://127.0.0.1:9"})  # nothing listens here
            self.assertEqual(ai.run_due_automations(conn), [])
            row = conn.execute("SELECT last_run_at FROM ai_automations WHERE name='t'").fetchone()
            self.assertEqual(row[0] or "", "")  # not marked as run, so it retries later
        finally:
            conn.execute("DELETE FROM ai_automations WHERE name='t'")
            conn.commit()
            conn.close()

    def test_new_presets_exist_and_mention_real_tools(self):
        from backend.ai_tools import tool_names
        names = set(tool_names({d["key"] for d in ai.DATA_DOMAINS}))
        keys = {p["key"]: p for p in ai.AI_PRESETS}
        for k in ("spending_vs_last_month", "due_this_week", "money_checkup"):
            self.assertIn(k, keys)
        for tool in ("query_transactions", "get_bills", "get_budget_status"):
            self.assertIn(tool, names)
