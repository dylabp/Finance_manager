"""AI data tools + the tool-calling chat loop.

Synthetic rows only, throwaway data dir, and a fake Ollama server that asks for tools on cue.
Run: cd finance_manager && python3 -m unittest tests.test_ai_tools -v
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

_TMP = tempfile.TemporaryDirectory()
os.environ["LIFELEDGER_DATA_DIR"] = _TMP.name  # before backend.db is imported
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import ai_integration as ai, ai_tools as T, db  # noqa: E402

db.init_db(False)


def _snap(conn):
    """Row high-water marks + settings, so this module can leave the shared test DB exactly as it found it."""
    names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    snap = {n: conn.execute(f"SELECT COALESCE(MAX(rowid), 0) FROM {n}").fetchone()[0] for n in names}
    snap["__settings__"] = {r[0]: r[1] for r in conn.execute("SELECT key, value FROM settings")}
    return snap


def _restore(conn, snap):
    for n, mx in snap.items():
        if n != "__settings__":
            try:
                conn.execute(f"DELETE FROM {n} WHERE rowid > ?", (mx,))
            except sqlite3.Error:
                pass
    conn.execute("DELETE FROM settings")
    conn.executemany("INSERT INTO settings (key, value) VALUES (?, ?)", list(snap["__settings__"].items()))
    conn.commit()


_SNAPSHOT: dict = {}


def tearDownModule():
    conn = db.get_conn()
    try:
        _restore(conn, _SNAPSHOT)
    finally:
        conn.close()


def setUpModule():
    conn = db.get_conn()
    try:
        _SNAPSHOT.update(_snap(conn))
        _seed(conn)
    finally:
        conn.close()


ALL = {d["key"] for d in ai.DATA_DOMAINS if not d["sensitive"]}


def _ins(conn, table, **cols):
    return conn.execute(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})", tuple(cols.values())).lastrowid


def _seed(conn):
    chk = _ins(conn, "accounts", name="Test Checking", type="checking", balance=500.0, is_active=1)
    _ins(conn, "accounts", name="Test Savings", type="savings", balance=1500.0, is_active=1)
    rows = [
        ("2026-03-02", "Test Grocer", "Groceries", "expense", 100.0, 0),
        ("2026-03-09", "Test Grocer", "Groceries", "expense", 50.0, 0),
        ("2026-03-10", "Test Diner", "Dining", "expense", 30.0, 0),
        ("2026-03-15", "Test Employer", "Paycheck", "income", 1000.0, 0),
        ("2026-03-16", "Card Payment", "Transfer", "payment", 200.0, 1),  # transfer: never spending
        ("2026-04-02", "Test Grocer", "Groceries", "expense", 70.0, 0),
    ]
    for d, m, c, t, a, tr in rows:
        _ins(conn, "transactions", date=d, merchant=m, description=m, category=c, type=t, amount=a, account_id=chk, is_transfer=tr, source="manual")
    _ins(conn, "notes", title="Test note about tires", content="rotate tires in May")
    _ins(conn, "settings", key="some_api_key_for_test", value="SUPERSECRETVALUE")
    conn.commit()


class ToolTests(unittest.TestCase):
    def setUp(self):
        self.conn = db.get_conn()
        self.st = db.get_settings(self.conn)

    def tearDown(self):
        self.conn.close()

    def run_tool(self, name, args, enabled=None):
        return T.run_tool(self.conn, self.st, ALL if enabled is None else enabled, name, args)

    def test_spending_total_excludes_transfers_and_matches_app_rules(self):
        r = self.run_tool("query_transactions", {"start": "2026-03-01", "end": "2026-03-31", "kind": "spending"})
        self.assertTrue(r["ok"])
        self.assertIn("SPENDING total: $180.00 over 3 transactions", r["text"])
        self.assertIn("transfer: $200.00", r["text"])  # reported separately, not as spending

    def test_group_by_category_and_month(self):
        r = self.run_tool("query_transactions", {"start": "2026-03-01", "end": "2026-04-30", "group_by": "category", "limit": 0})
        self.assertIn("Groceries: $220.00 (3 tx)", r["text"])
        r = self.run_tool("query_transactions", {"start": "2026-03-01", "end": "2026-04-30", "group_by": "month", "limit": 0})
        self.assertIn("2026-03: $180.00", r["text"])
        self.assertIn("2026-04: $70.00", r["text"])

    def test_merchant_filter_and_income(self):
        r = self.run_tool("query_transactions", {"merchant": "grocer", "kind": "spending"})
        self.assertIn("SPENDING total: $220.00", r["text"])
        r = self.run_tool("query_transactions", {"kind": "income"})
        self.assertIn("INCOME total: $1,000.00", r["text"])

    def test_bad_dates_and_unknown_tools_are_graceful(self):
        self.assertFalse(self.run_tool("query_transactions", {"start": "March"})["ok"])
        r = self.run_tool("drop_everything", {})
        self.assertFalse(r["ok"])
        self.assertIn("isn't available", r["text"])

    def test_tools_follow_enabled_domains(self):
        names = T.tool_names(ALL - {"transactions"})
        self.assertNotIn("query_transactions", names)
        self.assertIn("search", names)
        self.assertFalse(self.run_tool("query_transactions", {}, enabled=ALL - {"transactions"})["ok"])
        self.assertFalse(self.run_tool("get_module", {"name": "wellness"}, enabled={"accounts"})["ok"])

    def test_get_records_blocks_unknown_disabled_and_hard_blocked_tables(self):
        self.assertFalse(self.run_tool("get_records", {"table": "vault_items"})["ok"])
        self.assertFalse(self.run_tool("get_records", {"table": "email_accounts"})["ok"])
        self.assertFalse(self.run_tool("get_records", {"table": "sqlite_master"})["ok"])
        self.assertFalse(self.run_tool("get_records", {"table": "notes"}, enabled=ALL - {"notes"})["ok"])
        self.assertTrue(self.run_tool("get_records", {"table": "notes"})["ok"])

    def test_get_records_rejects_sql_in_column_names(self):
        r = self.run_tool("get_records", {"table": "notes", "filters": [{"column": "id; DROP TABLE notes", "op": "="}]})
        self.assertFalse(r["ok"])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0], 1)

    def test_secrets_never_come_back_from_any_tool(self):
        for name, args in (("get_records", {"table": "settings", "limit": 50}), ("get_records", {"table": "settings", "contains": "api"}),
                           ("search", {"query": "some_api_key_for_test"}), ("describe_data", {})):
            self.assertNotIn("SUPERSECRETVALUE", self.run_tool(name, args)["text"], name)

    def test_search_respects_ai_domain_switches(self):
        self.assertIn("Test note about tires", self.run_tool("search", {"query": "tires"})["text"])
        self.assertIn("Nothing found", self.run_tool("search", {"query": "tires"}, enabled=ALL - {"notes"})["text"])

    def test_search_ignores_hidden_app_sections_but_not_ai_domain_switches(self):
        conn = db.get_conn()
        try:
            vid = _ins(conn, "vehicles", name="Test Hatchback")
            _ins(conn, "vehicle_maintenance", vehicle_id=vid, name="Test Oil Change", interval_miles=5000)
            conn.commit()
            st = db.get_settings(conn)
            st["disabled_sections"] = "vehicles"  # user hid the Vehicles app
            hit = T.run_tool(conn, st, ALL, "search", {"query": "hatchback"})
            self.assertIn("Test Hatchback", hit["text"])
            miss = T.run_tool(conn, st, ALL - {"vehicles"}, "search", {"query": "hatchback"})
            self.assertIn("Nothing found", miss["text"])
        finally:
            conn.close()

    def test_get_module_overview_then_section(self):
        r = self.run_tool("get_module", {"name": "goals"})
        self.assertTrue(r["ok"])
        self.assertIn("More detail", r["text"])
        r2 = self.run_tool("get_module", {"name": "subscriptions", "section": "nope"})
        self.assertFalse(r2["ok"])
        self.assertIn("Sections:", r2["text"])

    def test_results_are_capped(self):
        r = T.run_tool(self.conn, self.st, ALL, "get_module", {"name": "dashboard", "section": "weekly_history", "limit": 60}, 900)
        self.assertLessEqual(len(r["text"]), 1100)

    def test_propose_actions_validates_type(self):
        r = self.run_tool("propose_actions", {"actions": [{"action_type": "add_note", "payload": {"title": "x"}}, {"action_type": "format_disk", "payload": {}}]})
        self.assertTrue(r["ok"])
        self.assertEqual(len(r["actions"]), 1)
        self.assertFalse(self.run_tool("propose_actions", {"actions": [{"action_type": "format_disk"}]})["ok"])

    def test_period_argument_matches_explicit_dates(self):
        by_period = self.run_tool("query_transactions", {"period": "2026-03", "limit": 0})
        by_dates = self.run_tool("query_transactions", {"start": "2026-03-01", "end": "2026-03-31", "limit": 0})
        self.assertIn("SPENDING total: $180.00", by_period["text"])
        self.assertEqual(by_period["text"].split("\n", 1)[1], by_dates["text"].split("\n", 1)[1])
        bad = self.run_tool("query_transactions", {"period": "fortnight"})
        self.assertFalse(bad["ok"])
        self.assertIn("this_month", bad["text"])

    def test_resolve_period_never_picks_the_wrong_month(self):
        d = __import__("datetime").date
        self.assertEqual(T.resolve_period("this_month", d(2026, 12, 30)), ("2026-12-01", "2026-12-30"))
        self.assertEqual(T.resolve_period("last_month", d(2026, 12, 30)), ("2026-11-01", "2026-11-30"))
        self.assertEqual(T.resolve_period("last_month", d(2026, 1, 5)), ("2025-12-01", "2025-12-31"))
        self.assertEqual(T.resolve_period("last_month", d(2026, 3, 31)), ("2026-02-01", "2026-02-28"))
        self.assertEqual(T.resolve_period("this_week", d(2026, 12, 30)), ("2026-12-28", "2026-12-30"))  # Mon-Wed
        self.assertEqual(T.resolve_period("last_week", d(2026, 12, 30)), ("2026-12-21", "2026-12-27"))
        self.assertEqual(T.resolve_period("last_30d", d(2026, 12, 30)), ("2026-12-01", "2026-12-30"))
        self.assertEqual(T.resolve_period("ytd", d(2026, 12, 30)), ("2026-01-01", "2026-12-30"))
        self.assertEqual(T.resolve_period("last_year", d(2026, 12, 30)), ("2025-01-01", "2025-12-31"))
        self.assertEqual(T.resolve_period("2024-02"), ("2024-02-01", "2024-02-29"))
        self.assertEqual(T.resolve_period("2025"), ("2025-01-01", "2025-12-31"))
        self.assertIsNone(T.resolve_period("2026-13"))
        self.assertIsNone(T.resolve_period("someday"))

    def test_compare_spending_does_the_maths(self):
        r = self.run_tool("compare_spending", {"period_a": "2026-04", "period_b": "2026-03"})
        self.assertTrue(r["ok"])
        txt = r["text"]
        self.assertIn("FROM 2026-03 (2026-03-01 to 2026-03-31): $180.00 over 3 transactions", txt)
        self.assertIn("TO 2026-04 (2026-04-01 to 2026-04-30): $70.00 over 1 transactions", txt)
        self.assertIn("Overall: DOWN $110.00, -61.1%", txt)
        self.assertIn("Groceries: $150.00 -> $70.00 (DOWN $80.00, -53.3%)", txt)
        self.assertIn("Dining: $30.00 -> $0.00 (DOWN $30.00, -100.0%)", txt)
        self.assertLess(txt.index("Groceries:"), txt.index("Dining:"))  # biggest change first
        self.assertNotIn("Card Payment", txt)  # transfers are not spending
        self.assertFalse(self.run_tool("compare_spending", {"period_a": "never"})["ok"])
        self.assertFalse(self.run_tool("compare_spending", {}, enabled=ALL - {"transactions"})["ok"])

    def test_compare_spending_reads_forward_whatever_order_the_periods_are_named_in(self):
        a = self.run_tool("compare_spending", {"period_a": "2026-04", "period_b": "2026-03"})["text"]
        b = self.run_tool("compare_spending", {"period_a": "2026-03", "period_b": "2026-04"})["text"]
        self.assertEqual(a, b)  # a model that gets the order backwards still gets the right direction
        up = self.run_tool("compare_spending", {"period_a": "2026-03", "period_b": "2026-04", "kind": "income"})["text"]
        self.assertIn("Overall: DOWN $1,000.00, -100.0%", up)  # March had the paycheck, April none
        self.assertIn("Paycheck: $1,000.00 -> $0.00 (DOWN $1,000.00, -100.0%)", up)
        new = self.run_tool("compare_spending", {"period_a": "2026-02", "period_b": "2026-03", "limit": 3})["text"]
        self.assertIn("Dining: $0.00 -> $30.00 (UP $30.00, new)", new)

    def test_compare_spending_defaults_to_this_vs_last_month_with_pace(self):
        r = self.run_tool("compare_spending", {})
        self.assertTrue(r["ok"])
        self.assertIn("going from last_month to this_month", r["text"])
        self.assertIn("Pace (first", r["text"])
        import datetime as _dt
        t = _dt.date.today()
        last_day = (_dt.date(t.year + (t.month == 12), t.month % 12 + 1, 1) - _dt.timedelta(days=1)).day
        self.assertEqual("At this rate this month ends near" in r["text"], t.day < last_day)

    def test_headlines_follow_domains(self):
        lines = T.headline_lines(self.conn, self.st, ALL)
        self.assertTrue(any(l.startswith("- Goals:") for l in lines))
        self.assertEqual(T.headline_lines(self.conn, self.st, {"accounts"}), [])

    def test_describe_data_lists_enabled_areas_only(self):
        txt = self.run_tool("describe_data", {}, enabled={"notes"})["text"]
        self.assertIn("[notes]", txt)
        self.assertNotIn("[transactions]", txt)


class _FakeOllama(BaseHTTPRequestHandler):
    requests: list = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        raw = json.dumps({"models": []}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/api/show":
            raw = json.dumps({"model_info": {"x.context_length": 16384}}).encode()
            self.send_response(200); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)
            return
        _FakeOllama.requests.append(body)
        msgs = body["messages"]
        first_user = next(m["content"] for m in msgs if m["role"] == "user")
        if "NOTOOLS" in first_user and body.get("tools"):
            raw = json.dumps({"error": "registry.ollama.ai/library/demo does not support tools"}).encode()
            self.send_response(400); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)
            return
        self.send_response(200); self.end_headers()

        def emit(*lines):
            for ln in lines:
                self.wfile.write(json.dumps(ln).encode() + b"\n"); self.wfile.flush()
        done = {"done": True, "done_reason": "stop", "prompt_eval_count": 300, "eval_count": 9, "eval_duration": 1_000_000_000}
        if "LOOP" in first_user and body.get("tools"):
            emit({"message": {"content": "", "tool_calls": [{"function": {"name": "get_accounts", "arguments": {}}}]}}, done)
        elif msgs[-1]["role"] == "tool":
            emit({"message": {"content": "Per the lookup: " + msgs[-1]["content"][:60]}}, done)
        elif "SPEND" in first_user and body.get("tools"):
            emit({"message": {"content": "", "tool_calls": [{"function": {"name": "query_transactions", "arguments": {"start": "2026-03-01", "end": "2026-03-31"}}}]}}, done)
        elif "TEXTCALL" in first_user and body.get("tools"):
            # Like qwen2.5-coder: the call arrives as TEXT in message.content, in pieces, inside a json fence.
            emit({"message": {"content": "```json\n{\"name\": \"query_transactions\", \"arg"}},
                 {"message": {"content": "uments\": {\"period\": \"2026-03\"}}\n```"}}, done)
        elif "TEXTBARE" in first_user and body.get("tools"):
            emit({"message": {"content": "{\"name\": \"compare_spending\", \"parameters\": {\"period_a\": \"2026-04\", \"period_b\": \"2026-03\"}}\n"
                                         "{\"name\": \"get_accounts\", \"arguments\": {}}"}}, done)
        elif "LEADIN" in first_user and body.get("tools"):
            emit({"message": {"content": "Sure, let me check your accounts. "}},
                 {"message": {"content": "{\"name\": \"get_accounts\", \"arguments\": {}}"}}, done)
        elif "ALIASCALL" in first_user and body.get("tools"):
            emit({"message": {"content": "{\"name\": \"add_note\", \"arguments\": {\"title\": \"From alias\", \"content\": \"hi\"}}"}}, done)
        elif "GARBLED" in first_user and body.get("tools"):
            if "JSON was not valid" in msgs[-1]["content"]:
                emit({"message": {"content": "{\"name\": \"get_accounts\", \"arguments\": {}}"}}, done)
            else:
                emit({"message": {"content": "{\"name\": \"get_accounts\", \"arguments\": {\"x\": "}}, done)
        elif "ALWAYSBAD" in first_user and body.get("tools"):
            emit({"message": {"content": "{\"name\": \"get_accounts\", \"arguments\": {\"x\": "}}, done)
        elif "TEXTNOTCALL" in first_user and body.get("tools"):
            emit({"message": {"content": "{\"hello\": \"world\"} is not a tool call"}}, done)
        elif "PROPOSE" in first_user and body.get("tools"):
            emit({"message": {"content": "", "tool_calls": [{"function": {"name": "propose_actions", "arguments": {"actions": [{"action_type": "add_note", "summary": "Test note", "reason": "asked", "payload": {"title": "From AI", "content": "hello"}}]}}}]}}, done)
        else:
            emit({"message": {"content": "Plain answer."}}, done)


class ToolLoopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), _FakeOllama)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        db.update_settings({
            "ai_disclaimer_accepted": "true", "ai_active_provider": "ollama",
            "ai_ollama_url": f"http://127.0.0.1:{cls.srv.server_address[1]}", "ai_ollama_model": "demo:1b",
            "ai_num_ctx": "auto", "ai_tools_enabled": "true", "ai_tool_rounds": "2",
            "ai_autonomy_level": "auto_read",
        })

    @classmethod
    def tearDownClass(cls):
        db.update_settings({"ai_autonomy_level": "smart"})
        cls.srv.shutdown()

    def run_turn(self, prompt, **extra):
        conn = db.get_conn()
        try:
            _FakeOllama.requests.clear()
            return list(ai.run_chat_stream(conn, {"prompt": prompt, **extra}))
        finally:
            conn.close()

    def test_model_calls_a_tool_and_answers_from_its_result(self):
        evs = self.run_turn("SPEND how much in March?")
        types = [e["type"] for e in evs]
        self.assertIn("tool_call", types)
        self.assertIn("tool_result", types)
        self.assertEqual(types[-1], "done")
        final = evs[-1]
        self.assertIn("Per the lookup", final["message"]["content"])
        self.assertEqual(final["message"]["tool_trace"][0]["name"], "query_transactions")
        self.assertTrue(final["message"]["tool_trace"][0]["ok"])
        second = _FakeOllama.requests[1]  # the tool result was sent back as a tool message
        self.assertEqual(second["messages"][-1]["role"], "tool")
        self.assertIn("SPENDING total: $180.00", second["messages"][-1]["content"])
        self.assertTrue(second.get("tools"))

    def test_tool_call_written_as_text_is_run_not_shown(self):
        evs = self.run_turn("TEXTCALL how much in March?")
        shown = "".join(e["text"] for e in evs if e["type"] == "token")
        self.assertNotIn("{", shown)
        self.assertNotIn("query_transactions", shown)
        self.assertEqual([e["name"] for e in evs if e["type"] == "tool_call"], ["query_transactions"])
        final = evs[-1]
        self.assertEqual(final["type"], "done")
        self.assertIn("Per the lookup", final["message"]["content"])
        self.assertEqual(final["message"]["tool_trace"][0]["name"], "query_transactions")
        self.assertTrue(final["message"]["tool_trace"][0]["ok"])
        self.assertEqual(final["message"]["telemetry"]["text_tool_calls"], 1)
        self.assertIn("notice", [e["type"] for e in evs])
        second = _FakeOllama.requests[1]
        self.assertEqual(second["messages"][-2]["role"], "assistant")
        self.assertEqual(second["messages"][-2]["tool_calls"][0]["function"]["name"], "query_transactions")
        self.assertEqual(second["messages"][-2]["content"], "")
        self.assertIn("SPENDING total: $180.00", second["messages"][-1]["content"])  # period 2026-03 was resolved by the app

    def test_several_bare_text_calls_all_run(self):
        evs = self.run_turn("TEXTBARE compare")
        self.assertEqual([e["name"] for e in evs if e["type"] == "tool_call"], ["compare_spending", "get_accounts"])
        shown = "".join(e["text"] for e in evs if e["type"] == "token")
        self.assertNotIn("compare_spending", shown)
        self.assertEqual(evs[-1]["type"], "done")

    def test_sentence_before_the_call_is_taken_back_out_of_the_bubble(self):
        evs = self.run_turn("LEADIN what accounts?")
        self.assertIn("retract", [e["type"] for e in evs])
        self.assertEqual([e["name"] for e in evs if e["type"] == "tool_call"], ["get_accounts"])
        self.assertNotIn("\"arguments\"", evs[-1]["message"]["content"])

    def test_change_type_used_as_a_tool_name_reaches_the_review_queue(self):
        evs = self.run_turn("ALIASCALL add a note")
        self.assertEqual([e["name"] for e in evs if e["type"] == "tool_call"], ["propose_actions"])
        self.assertNotIn("\"arguments\"", evs[-1]["message"]["content"])

    def test_garbled_call_gets_one_silent_retry_and_never_shows_json(self):
        evs = self.run_turn("GARBLED what accounts?")
        shown = "".join(e["text"] for e in evs if e["type"] == "token")
        self.assertNotIn('"arguments"', shown)
        self.assertEqual([e["name"] for e in evs if e["type"] == "tool_call"], ["get_accounts"])
        self.assertEqual(evs[-1]["type"], "done")

    def test_call_that_stays_garbled_ends_in_plain_words(self):
        evs = self.run_turn("ALWAYSBAD what accounts?")
        shown = "".join(e["text"] for e in evs if e["type"] == "token")
        self.assertNotIn("{", shown)
        self.assertIn("try asking again", shown)
        self.assertEqual(evs[-1]["type"], "done")

    def test_json_that_is_not_a_tool_call_is_still_shown(self):
        evs = self.run_turn("TEXTNOTCALL please")
        self.assertEqual(evs[-1]["message"]["content"], "{\"hello\": \"world\"} is not a tool call")
        self.assertEqual([e for e in evs if e["type"] == "tool_call"], [])

    def test_old_leaked_tool_call_replies_are_not_replayed_to_the_model(self):
        conn = db.get_conn()
        try:
            cid = conn.execute("INSERT INTO ai_conversations (title, provider, model) VALUES ('t', 'ollama', 'demo:1b')").lastrowid
            conn.execute("INSERT INTO ai_messages (conversation_id, role, content) VALUES (?, 'user', 'PLAIN old question')", (cid,))
            conn.execute("INSERT INTO ai_messages (conversation_id, role, content) VALUES (?, 'assistant', ?)",
                         (cid, '{\n  "name": "query_transactions",\n  "arguments": {"period": "last_month"}\n}'))
            conn.commit()
        finally:
            conn.close()
        self.run_turn("PLAIN new question", conversation_id=cid)
        sent = _FakeOllama.requests[0]["messages"]
        self.assertFalse([m for m in sent if m["role"] == "assistant" and "query_transactions" in m["content"]])

    def test_tool_mode_manifest_counts_reachable_areas_not_zero_domains(self):
        evs = self.run_turn("SPEND how much?")
        man = evs[-1]["message"]["context_manifest"]
        self.assertTrue(man["tool_mode"])
        self.assertGreater(man["reachable_domains"], 5)
        self.assertEqual(man["lookups"], 1)
        self.assertEqual(evs[-1]["message"]["telemetry"]["context_domains"], man["reachable_domains"])

    def test_tool_trace_is_saved_with_the_message(self):
        evs = self.run_turn("SPEND again")
        mid = evs[-1]["message"]["id"]
        conn = db.get_conn()
        try:
            row = conn.execute("SELECT tool_trace_json FROM ai_messages WHERE id = ?", (mid,)).fetchone()
        finally:
            conn.close()
        self.assertEqual(json.loads(row["tool_trace_json"])[0]["name"], "query_transactions")

    def test_tool_round_limit_forces_a_final_answer(self):
        evs = self.run_turn("LOOP forever")
        self.assertEqual(evs[-1]["type"], "done")
        self.assertEqual(len([e for e in evs if e["type"] == "tool_call"]), 2)  # ai_tool_rounds = 2
        last = _FakeOllama.requests[-1]
        self.assertNotIn("tools", last)  # final round runs without tools
        self.assertIn("no more lookups", last["messages"][-1]["content"])

    def test_model_without_tool_support_falls_back_to_a_bigger_briefing(self):
        evs = self.run_turn("NOTOOLS what did I spend?")
        types = [e["type"] for e in evs]
        self.assertIn("notice", types)
        self.assertEqual(types[-1], "done")
        self.assertEqual(evs[-1]["message"]["content"], "Plain answer.")
        retry = _FakeOllama.requests[-1]
        self.assertNotIn("tools", retry)
        self.assertIn("LOOKUPS ALREADY DONE", retry["messages"][0]["content"])
        # remembered: the next turn does not send tools to this model at all
        self.run_turn("hello again")
        self.assertNotIn("tools", _FakeOllama.requests[0])
        ai._NO_TOOLS.clear()

    def test_propose_actions_tool_lands_in_the_review_queue(self):
        conn = db.get_conn()
        try:
            before = conn.execute("SELECT COUNT(*) FROM ai_pending_actions WHERE status = 'pending'").fetchone()[0]
        finally:
            conn.close()
        evs = self.run_turn("PROPOSE a note")
        self.assertEqual(len(evs[-1]["proposed_actions"]), 1)
        conn = db.get_conn()
        try:
            after = conn.execute("SELECT COUNT(*) FROM ai_pending_actions WHERE status = 'pending'").fetchone()[0]
            notes = conn.execute("SELECT COUNT(*) FROM notes WHERE title = 'From AI'").fetchone()[0]
        finally:
            conn.close()
        self.assertEqual(after, before + 1)
        self.assertEqual(notes, 0, "nothing is written until the user approves")

    def test_tools_setting_off_sends_no_tools(self):
        db.update_settings({"ai_tools_enabled": "false"})
        try:
            self.run_turn("SPEND please")
            self.assertNotIn("tools", _FakeOllama.requests[0])
        finally:
            db.update_settings({"ai_tools_enabled": "true"})


if __name__ == "__main__":
    unittest.main()
