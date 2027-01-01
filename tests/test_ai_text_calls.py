"""Tool calls a model writes as text: prose lead-in, change types used as tools, garbled JSON, schema checks."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest

os.environ.setdefault("LIFELEDGER_DATA_DIR", tempfile.mkdtemp(prefix="ll-test-"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import ai_providers as P  # noqa: E402
from backend import ai_tools as T  # noqa: E402

KNOWN = {"search", "propose_actions", "query_transactions"}
ALIASES = {"add_reminder", "update_setting"}


class TextCallTests(unittest.TestCase):
    def test_prose_lead_in_is_split_off(self):
        calls, lead = P.split_text_tool_calls('Sure, let me look. {"name": "search", "arguments": {"query": "gym"}}', KNOWN)
        self.assertEqual(calls[0]["name"], "search")
        self.assertEqual(calls[0]["arguments"], {"query": "gym"})
        self.assertEqual(lead, "Sure, let me look.")

    def test_plain_answer_with_braces_stays_text(self):
        self.assertIsNone(P.parse_text_tool_calls('Use a dict like {"a": 1} for that.', KNOWN))
        self.assertIsNone(P.parse_text_tool_calls('{"name": "someone", "arguments": {}}', KNOWN))

    def test_change_type_used_as_tool_becomes_a_proposal(self):
        calls = P.parse_text_tool_calls('{"name": "update_setting", "arguments": {"key": "theme", "value": "dark"}}', KNOWN, ALIASES)
        self.assertEqual(calls[0]["name"], "propose_actions")
        act = calls[0]["arguments"]["actions"][0]
        self.assertEqual(act["action_type"], "update_setting")
        self.assertEqual(act["payload"], {"key": "theme", "value": "dark"})

    def test_aliases_ignored_without_propose_actions(self):
        self.assertIsNone(P.parse_text_tool_calls('{"name": "add_reminder", "arguments": {"title": "x"}}', {"search"}, ALIASES))

    def test_tool_call_tags_and_fences(self):
        self.assertEqual(P.parse_text_tool_calls('<tool_call>{"name":"search","arguments":{"query":"a"}}</tool_call>', KNOWN)[0]["name"], "search")
        self.assertEqual(P.parse_text_tool_calls('```json\n{"name":"search","parameters":{"query":"a"}}\n```', KNOWN)[0]["arguments"], {"query": "a"})

    def test_garbled_call_is_detected(self):
        bad = '{"name": "search", "arguments": {"query": "gym"'
        self.assertIsNone(P.parse_text_tool_calls(bad, KNOWN))
        self.assertTrue(P.looks_like_tool_call(bad, KNOWN))
        self.assertFalse(P.looks_like_tool_call('{"total": 4}', KNOWN))


class ValidateArgsTests(unittest.TestCase):
    def test_coerces_strings(self):
        args, err = T.validate_args("search", {"query": "x", "limit": "5"})
        self.assertEqual(err, "")
        self.assertEqual(args["limit"], 5)

    def test_missing_required_and_bad_enum(self):
        self.assertIn("required", T.validate_args("search", {})[1])
        self.assertIn("one of", T.validate_args("query_transactions", {"kind": "bogus"})[1])

    def test_array_from_json_text(self):
        args, err = T.validate_args("get_records", {"table": "notes", "columns": '["title"]'})
        self.assertEqual((err, args["columns"]), ("", ["title"]))



class DeleteModelTests(unittest.TestCase):
    def test_delete_validates_tag_and_refuses_remote_hosts(self):
        from backend import ai_integration as ai
        with self.assertRaises(ValueError):
            ai.delete_ollama_model("bad tag; rm -rf")
        r = ai.delete_ollama_model("qwen2.5:3b", "https://example.com")
        self.assertFalse(r["ok"])


if __name__ == "__main__":
    unittest.main()
