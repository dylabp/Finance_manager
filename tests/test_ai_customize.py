"""Tests for AI customization registry, theme/module parity, and Full-Control tasks (R4)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name

from backend import ai_customize, ai_integration as ai, ai_safety, ai_tools, db  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


class RegistryParityTests(unittest.TestCase):
    def test_every_setting_exists_in_default_settings_and_is_not_secret(self):
        for k in ai_customize.SETTINGS_CATALOG:
            self.assertIn(k, db.DEFAULT_SETTINGS, f"Catalog key missing from DEFAULT_SETTINGS: {k}")
            self.assertFalse(ai_safety.is_secret_setting_key(k), f"Secret key leaked into catalog: {k}")
        self.assertEqual(ai.SAFE_AI_MUTABLE_SETTINGS, ai_customize.SAFE_AI_MUTABLE_SETTINGS)

    def test_theme_preset_ids_match_views_js(self):
        views = (ROOT / "static" / "views.js").read_text(encoding="utf-8")
        m = re.search(r"const THEME_PRESETS = \[([\s\S]*?)\n  \];", views)
        self.assertIsNotNone(m)
        js_ids = re.findall(r'^\s{6}id:\s*"([^"]+)"', m.group(1), re.M)
        self.assertEqual(list(ai_customize.THEME_PRESET_IDS), js_ids)

    def test_module_catalog_matches_module_catalog_js(self):
        mod_js = str(ROOT / "static" / "module_catalog.js")
        out = subprocess.check_output(
            ["node", "-e", f"const m = require({json.dumps(mod_js)}); console.log(JSON.stringify(m.APPS.map(a => ({{key:a.key, locked:!!(a.master&&a.master.locked), subs:a.subs.map(s=>s.key)}}))));"],
            text=True,
        )
        apps = json.loads(out)
        self.assertEqual(set(ai_customize.MODULE_CATALOG.keys()), {a["key"] for a in apps})
        for a in apps:
            py = ai_customize.MODULE_CATALOG[a["key"]]
            self.assertEqual(py["locked"], a["locked"], f"locked mismatch for {a['key']}")
            self.assertEqual(list(py["subs"]), a["subs"], f"subs mismatch for {a['key']}")


class ValidationTests(unittest.TestCase):
    def test_setting_validation_and_suggestions(self):
        ok, norm, _ = ai_customize.validate_setting("theme_mode", "dark")
        self.assertTrue(ok)
        self.assertEqual(norm, "dark")
        ok, _, err = ai_customize.validate_setting("theme_mode", "neon")
        self.assertFalse(ok)
        self.assertIn("Allowed", err)
        ok, _, _ = ai_customize.validate_setting("ui_font_scale", 250)
        self.assertFalse(ok)
        ok, _, _ = ai_customize.validate_setting("theme_custom_accent", "not-hex")
        self.assertFalse(ok)
        ok, _, err = ai_customize.validate_setting("them_mod", "dark")
        self.assertFalse(ok)
        self.assertIn("Did you mean", err)
        ok, _, _ = ai_customize.validate_setting("openai_api_key", "sk-bad")
        self.assertFalse(ok)

    def test_theme_contrast_and_module_guards(self):
        ok, upd, _ = ai_customize.validate_theme_payload({"preset": "nord", "mode": "dark"})
        self.assertTrue(ok)
        self.assertEqual(upd["theme"], "nord")
        ok, _, err = ai_customize.validate_theme_payload({"colors": {"bg": "#111111", "text": "#1a1a1a"}})
        self.assertFalse(ok)
        self.assertIn("Low contrast", err)

        ok, cleaned, _ = ai_customize.validate_modules_payload({"off": ["school"], "on": ["disc_golf.bag"]})
        self.assertTrue(ok)
        self.assertEqual(cleaned["off"], ["school"])
        ok, _, _ = ai_customize.validate_modules_payload({"off": ["accounts"]})
        self.assertFalse(ok)
        ok, _, _ = ai_customize.validate_modules_payload({"off": ["passwords"]})
        self.assertFalse(ok)
        ok, _, _ = ai_customize.validate_modules_payload({"off": ["school.nonexistent"]})
        self.assertFalse(ok)

    def test_tasks_and_lite_tools(self):
        self.assertEqual(ai_customize.TASKS["run_backup"]["tier"], "low_write")
        self.assertEqual(ai_customize.TASKS["open_view"]["tier"], "low_write")
        self.assertEqual(ai_customize.TASKS["refresh_prices"]["tier"], "low_write")
        self.assertEqual(ai_customize.TASKS["bank_sync"]["tier"], "medium_write")
        self.assertEqual(ai_customize.TASKS["server_sync"]["tier"], "medium_write")
        self.assertEqual(ai_customize.TASKS["detector_scan"]["tier"], "medium_write")
        self.assertIsNotNone(ai_safety.check_hard_boundary("run_task", "tasks", {"task": "reset_database"}))
        self.assertIsNotNone(ai_safety.check_hard_boundary("run_task", "tasks", {"task": "delete_backups"}))
        lite = ai_tools.tool_specs(ai.get_enabled_domains({}), tier="lite")
        self.assertLessEqual(len(lite), 8)
        self.assertIn("get_preferences", {t["name"] for t in lite})
        self.assertFalse(ai_safety.is_secret_setting_key("dg_basket_pin_check"))
        self.assertTrue(ai_safety.is_secret_setting_key("app_pin"))
        from backend import ai_capability
        self.assertEqual(ai_capability.PROFILES["lite"]["max_batch_actions"], 5)
        self.assertEqual(ai_capability.PROFILES["standard"]["max_batch_actions"], 10)
        self.assertEqual(ai_capability.PROFILES["max"]["max_batch_actions"], 20)


class CustomizeQueueAndUndoTests(unittest.TestCase):
    def setUp(self):
        db.init_db()
        self.conn = db.get_conn()
        ai.ensure_ai_tables(self.conn)
        self._orig_settings = db.get_settings(self.conn)
        self._snap = {
            t: [dict(r) for r in self.conn.execute(f"SELECT * FROM {t}").fetchall()]
            for t in ("ai_action_log", "ai_pending_actions")
        }
        self.conn.execute("DELETE FROM ai_action_log")
        self.conn.execute("DELETE FROM ai_pending_actions")
        self.conn.commit()

    def tearDown(self):
        for k, v in self._orig_settings.items():
            if k in ("theme", "theme_mode", "layout_mode", "default_start_view"):
                self.conn.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (k, v),
                )
        for t, rows in self._snap.items():
            self.conn.execute(f"DELETE FROM {t}")
            if rows:
                cols = list(rows[0].keys())
                ph = ", ".join(["?"] * len(cols))
                self.conn.executemany(f"INSERT INTO {t} ({', '.join(cols)}) VALUES ({ph})", [[r[c] for c in cols] for r in rows])
        self.conn.commit()
        self.conn.close()

    def test_batch_settings_and_undo_and_module_client_effect(self):
        s = {**self._orig_settings, "ai_disclaimer_accepted": "true", "ai_autonomy_level": "full", "theme": "dark", "layout_mode": "sidebar"}
        block = json.dumps([
            {"action_type": "update_settings", "summary": "Home redesign", "payload": {"updates": {"theme": "nord", "layout_mode": "topbar"}}},
            {"action_type": "set_modules", "summary": "Hide school", "payload": {"off": ["school"]}},
            {"action_type": "run_task", "summary": "Open settings", "payload": {"task": "open_view", "view": "settings"}},
        ])
        res = ai.parse_and_queue_actions(self.conn, s, f"```lifeledger_actions\n{block}\n```", None, None, client_online=True)
        self.assertEqual(len(res), 3)
        self.assertTrue(all(a["status"] == "committed" for a in res))
        cur = db.get_settings(self.conn)
        self.assertEqual(cur["theme"], "nord")
        self.assertEqual(cur["layout_mode"], "topbar")

        # Undo batch restores both settings
        ai.undo_logged_action(self.conn, res[0]["log_id"])
        cur2 = db.get_settings(self.conn)
        self.assertEqual(cur2["theme"], "dark")
        self.assertEqual(cur2["layout_mode"], "sidebar")

        # Undo set_modules returns reversed client_effect
        u_mod = ai.undo_logged_action(self.conn, res[1]["log_id"])
        self.assertEqual(u_mod["client_effects"][0]["on"], ["school"])

    def test_client_only_module_action_waits_when_offline(self):
        s = {**self._orig_settings, "ai_disclaimer_accepted": "true", "ai_autonomy_level": "full"}
        block = json.dumps([{"action_type": "set_modules", "summary": "Hide school", "payload": {"off": ["school"]}}])
        res = ai.parse_and_queue_actions(self.conn, s, f"```lifeledger_actions\n{block}\n```", None, None, client_online=False)
        self.assertEqual(res[0]["status"], "pending")


if __name__ == "__main__":
    unittest.main()
