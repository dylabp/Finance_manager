"""Tool calls that a local model writes as plain text (instead of the tool channel).

Run: cd finance_manager && python3 -m unittest tests.test_ai_toolparse -v
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name  # before backend modules are imported
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import ai_providers as P  # noqa: E402

KNOWN = {"query_transactions", "get_module", "search", "compare_spending"}


def parse(text):
    return P.parse_text_tool_calls(text, KNOWN)


class ParseTests(unittest.TestCase):
    def test_two_bare_objects_as_a_local_model_prints_them(self):
        # The shape that reached the chat bubble: pretty-printed objects separated by a blank line.
        text = ('{\n  "name": "query_transactions",\n  "arguments": {\n    "start": "2026-11-01",\n    "end": "2026-11-30",\n    "group_by": "category"\n  }\n}\n\n'
                '{\n  "name": "query_transactions",\n  "arguments": {\n    "start": "2026-12-01",\n    "end": "2026-12-30",\n    "group_by": "category"\n  }\n}')
        calls = parse(text)
        self.assertEqual([c["name"] for c in calls], ["query_transactions", "query_transactions"])
        self.assertEqual(calls[0]["arguments"], {"start": "2026-11-01", "end": "2026-11-30", "group_by": "category"})
        self.assertEqual(calls[1]["arguments"]["start"], "2026-12-01")
        self.assertEqual(len({c["id"] for c in calls}), 2)  # ids stay unique

    def test_single_call(self):
        self.assertEqual(parse('{"name": "get_module", "arguments": {"name": "dashboard"}}')[0]["arguments"], {"name": "dashboard"})

    def test_tool_call_tags(self):
        calls = parse('<tool_call>\n{"name": "search", "arguments": {"query": "tires"}}\n</tool_call>')
        self.assertEqual(calls[0]["name"], "search")
        self.assertEqual(calls[0]["arguments"], {"query": "tires"})

    def test_unclosed_tag_and_two_tagged_calls(self):
        self.assertEqual(parse('<tool_call>{"name": "search", "arguments": {"query": "a"}}')[0]["name"], "search")
        two = parse('<tool_call>{"name": "search", "arguments": {"query": "a"}}</tool_call>\n<tool_call>{"name": "get_module", "arguments": {"name": "goals"}}</tool_call>')
        self.assertEqual([c["name"] for c in two], ["search", "get_module"])

    def test_json_fences(self):
        self.assertEqual(parse('```json\n{"name": "search", "arguments": {"query": "x"}}\n```')[0]["name"], "search")
        self.assertEqual(parse('```\n{"name": "search", "arguments": {"query": "x"}}\n```')[0]["name"], "search")

    def test_array_and_openai_and_alias_shapes(self):
        arr = parse('[{"name": "search", "arguments": {"query": "a"}}, {"name": "get_module", "parameters": {"name": "goals"}}]')
        self.assertEqual([c["name"] for c in arr], ["search", "get_module"])
        self.assertEqual(arr[1]["arguments"], {"name": "goals"})  # `parameters` is accepted for `arguments`
        fn = parse('{"type": "function", "function": {"name": "search", "arguments": "{\\"query\\": \\"b\\"}"}}')
        self.assertEqual(fn[0]["arguments"], {"query": "b"})  # stringified arguments
        wrapped = parse('{"tool_calls": [{"function": {"name": "search", "arguments": {"query": "c"}}}]}')
        self.assertEqual(wrapped[0]["arguments"], {"query": "c"})

    def test_missing_arguments_become_empty(self):
        self.assertEqual(parse('{"name": "get_module"}')[0]["arguments"], {})

    def test_trailing_prose_after_the_calls_is_dropped(self):
        self.assertEqual(parse('{"name": "search", "arguments": {"query": "a"}}\nLet me look that up.')[0]["name"], "search")

    def test_ordinary_answers_stay_text(self):
        for text in (
            "You spent $412 on groceries.",
            "",
            "   ",
            'Here is the call I would make: {"name": "search", "arguments": {"query": "a"}}',  # prose first = an answer
            '{"hello": "world"}',
            '{"name": "format_disk", "arguments": {}}',  # not a known tool
            '[1, 2, 3]',
            '{"name": "search", "arguments": {"query": "a"}} {"name": "format_disk"}',  # one unknown call spoils the lot
            '{"name": "search", "arguments": ',  # cut off before it parsed
            "{not json at all",
        ):
            self.assertIsNone(parse(text), text)

    def test_no_known_names_means_no_calls(self):
        self.assertIsNone(P.parse_text_tool_calls('{"name": "search", "arguments": {}}', set()))
        self.assertIsNone(P.parse_text_tool_calls('{"name": "search", "arguments": {}}', None))

    def test_call_limit(self):
        many = "\n".join('{"name": "search", "arguments": {"query": "q%d"}}' % i for i in range(20))
        self.assertEqual(len(parse(many)), 8)


class StartStateTests(unittest.TestCase):
    def test_states(self):
        self.assertEqual(P.tool_start_state(""), "maybe")
        self.assertEqual(P.tool_start_state("  \n"), "maybe")
        for yes in ("{", '{"name"', "[{", "```json", "`", "<tool_call>", "<tool_call", "  \n{"):
            self.assertEqual(P.tool_start_state(yes), "yes", yes)
        for no in ("You", "Your spending", "- **Groceries**", "<b>x</b>", "1. First"):
            self.assertEqual(P.tool_start_state(no), "no", no)
        for maybe in ("<", "<t", "<tool"):
            self.assertEqual(P.tool_start_state(maybe), "maybe", maybe)


if __name__ == "__main__":
    unittest.main()
