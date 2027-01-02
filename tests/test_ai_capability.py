"""Tests for AI capability tiers (R2): backend/ai_capability.py and tiered tool sets."""

from __future__ import annotations

import os
import tempfile
import unittest

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name

from backend import ai_capability, ai_integration, ai_tools, db  # noqa: E402


class TierResolutionTests(unittest.TestCase):
    def test_cloud_models(self):
        self.assertEqual(ai_capability.resolve_tier({"local": False, "model": "claude-haiku-4-5"}, 200000, {}), ("standard", "auto"))
        self.assertEqual(ai_capability.resolve_tier({"local": False, "model": "gpt-4o-mini"}, 128000, {}), ("standard", "auto"))
        self.assertEqual(ai_capability.resolve_tier({"local": False, "model": "gemini-2.5-flash"}, 1000000, {}), ("standard", "auto"))
        self.assertEqual(ai_capability.resolve_tier({"local": False, "model": "gpt-5-nano"}, 128000, {}), ("standard", "auto"))
        self.assertEqual(ai_capability.resolve_tier({"local": False, "model": "claude-opus-4-5"}, 200000, {}), ("max", "auto"))
        self.assertEqual(ai_capability.resolve_tier({"local": False, "model": "claude-sonnet-4-5"}, 200000, {}), ("max", "auto"))

    def test_local_models_and_window_rules(self):
        self.assertEqual(ai_capability.resolve_tier({"local": True, "model": "qwen2.5:7b-instruct"}, 16384, {}), ("lite", "auto"))
        self.assertEqual(ai_capability.resolve_tier({"local": True, "model": "llama3.2:8b"}, 16384, {}), ("lite", "auto"))
        self.assertEqual(ai_capability.resolve_tier({"local": True, "model": "custom-model"}, 16384, {}, param_size="7.5B"), ("lite", "auto"))
        self.assertEqual(ai_capability.resolve_tier({"local": True, "model": "qwen3:32b"}, 8192, {}), ("lite", "auto"))
        self.assertEqual(ai_capability.resolve_tier({"local": True, "model": "qwen3.8:27b"}, 16384, {}), ("standard", "auto"))
        self.assertEqual(ai_capability.resolve_tier({"local": True, "model": "mixtral:8x7b"}, 32768, {}), ("standard", "auto"))
        self.assertEqual(ai_capability.resolve_tier({"local": True, "model": "llama3.3:70b"}, 65536, {}), ("max", "auto"))

    def test_manual_override(self):
        self.assertEqual(ai_capability.resolve_tier({"local": False, "model": "claude-opus-4-5"}, 200000, {"ai_capability_tier": "lite"}), ("lite", "manual"))
        self.assertEqual(ai_capability.resolve_tier({"local": True, "model": "qwen2.5:3b"}, 4096, {"ai_capability_tier": "max"}), ("max", "manual"))
        self.assertEqual(ai_capability.resolve_tier({"local": True, "model": "qwen2.5:3b"}, 4096, {"ai_capability_tier": "bogus"}), ("lite", "auto"))


class ToolSetTests(unittest.TestCase):
    def setUp(self):
        self.enabled = ai_integration.get_enabled_domains({})

    def test_all_tool_set_entries_exist(self):
        for group_name, names in ai_tools.TOOL_SETS.items():
            for n in names:
                self.assertIn(n, ai_tools._TOOLS, f"{group_name} references missing tool {n}")

    def test_lite_has_at_most_8_tools_and_includes_router(self):
        lite = ai_tools.tool_specs(self.enabled, tier="lite")
        self.assertLessEqual(len(lite), 8)
        names = {t["name"] for t in lite}
        self.assertIn("money", names)
        self.assertIn("search", names)
        self.assertIn("propose_actions", names)

    def test_standard_caps_at_10_and_ranks_by_prompt(self):
        std_bills = ai_tools.tool_specs(self.enabled, tier="standard", prompt="what bills are due soon?")
        self.assertLessEqual(len(std_bills), 10)
        self.assertIn("get_bills", [t["name"] for t in std_bills])

    def test_max_has_full_set_without_lite_router(self):
        mx = ai_tools.tool_specs(self.enabled, tier="max")
        names = {t["name"] for t in mx}
        self.assertIn("query_transactions", names)
        self.assertIn("get_accounts", names)
        self.assertNotIn("money", names)

    def test_compact_prompt_shorter_and_max_has_parallel_hint(self):
        lite_p = ai_integration.build_system_prompt("Brief", {}, tools=True, profile=ai_capability.get_profile("lite"))
        std_p = ai_integration.build_system_prompt("Brief", {}, tools=True, profile=ai_capability.get_profile("standard"))
        max_p = ai_integration.build_system_prompt("Brief", {}, tools=True, profile=ai_capability.get_profile("max"))
        self.assertLess(len(lite_p), len(std_p))
        self.assertIn("parallel", max_p.lower())
        self.assertNotIn("parallel", lite_p.lower())


class MoneyRouterAndHiddenToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()

    def test_money_router_and_hidden_tool_execution(self):
        with db.get_conn() as conn:
            enabled = {"transactions", "accounts", "subscriptions", "budgets_goals"}
            r_acct = ai_tools.run_tool(conn, {}, enabled, "money", {"op": "accounts"})
            self.assertTrue(r_acct["ok"])
            r_bill = ai_tools.run_tool(conn, {}, enabled, "money", {"op": "bills"})
            self.assertTrue(r_bill["ok"])
            r_q = ai_tools.run_tool(conn, {}, enabled, "money", {"op": "query", "period": "this_month"})
            self.assertTrue(r_q["ok"])
            # Domain-gated sub-op returns ok=False when domain disabled
            r_off = ai_tools.run_tool(conn, {}, {"accounts"}, "money", {"op": "query"})
            self.assertFalse(r_off["ok"])
            # Hidden tool (not in Lite schema) still executes when its domain is on
            r_hid = ai_tools.run_tool(conn, {}, enabled, "get_accounts", {})
            self.assertTrue(r_hid["ok"])


if __name__ == "__main__":
    unittest.main()
