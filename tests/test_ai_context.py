"""AI assistant context: domain keys, digest coverage, window budgeting, streaming chat turn.

Throwaway data dir, synthetic rows only, and a fake Ollama server (no real model needed).
Run: cd finance_manager && python3 -m unittest tests.test_ai_context -v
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

from backend import ai_integration as ai, db  # noqa: E402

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
    finally:
        conn.close()


def _ins(conn, table, **cols):
    conn.execute(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})", tuple(cols.values()))


class _FakeOllama(BaseHTTPRequestHandler):
    last_chat: dict = {}

    def log_message(self, *a):
        pass

    def do_GET(self):
        raw = json.dumps({"models": [{"name": "demo:1b", "size": 1}]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/api/show":
            raw = json.dumps({"model_info": {"x.context_length": 4096}}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return
        _FakeOllama.last_chat = body
        self.send_response(200)
        self.end_headers()
        for ln in (
            {"message": {"content": "You have "}},
            {"message": {"content": "two accounts."}},
            {"done": True, "done_reason": "stop", "prompt_eval_count": 50, "eval_count": 5, "eval_duration": 1_000_000_000},
        ):
            self.wfile.write(json.dumps(ln).encode() + b"\n")
            self.wfile.flush()


class ContextTests(unittest.TestCase):
    def test_every_action_and_digest_domain_exists(self):
        keys = {d["key"] for d in ai.DATA_DOMAINS}
        for name, spec in ai.ACTION_SPECS.items():
            self.assertIn(spec["domain"], keys, f"{name} points at unknown domain {spec['domain']}")

    def test_digest_covers_gig_running_and_disc_golf(self):
        conn = db.get_conn()
        try:
            _ins(conn, "spark_entries", week_start="2026-01-05", week_end="2026-01-05", base_pay=40, tips=10, incentives=0, mileage=20, hours_worked=2)
            _ins(conn, "runs", title="Test run", date="2026-01-06", distance_mi=3.0, duration_sec=1800)
            _ins(conn, "disc_golf_rounds", course_name="Test Course", date="2026-01-07")
            conn.commit()
            text = ai._build_data_glossary_and_digest(conn, {d["key"] for d in ai.DATA_DOMAINS if not d["sensitive"]})
        finally:
            conn.close()
        self.assertIn("Spark/Gig YTD", text)
        self.assertIn("Running:", text)
        self.assertIn("Disc Golf:", text)

    def test_depth_preset_wins_over_default_budget_setting(self):
        conn = db.get_conn()
        try:
            st = {"ai_context_depth": "deep", "ai_context_budget_chars": "14000"}
            _, m = ai.build_context(conn, st, "hello")
            self.assertEqual(m["budget_chars"], ai.CONTEXT_DEPTH_PRESETS["deep"]["chars"])
            st["ai_context_depth"] = "custom"
            _, m = ai.build_context(conn, st, "hello")
            self.assertEqual(m["budget_chars"], 14000)
        finally:
            conn.close()

    def test_window_budget_only_lowers_the_budget(self):
        conn = db.get_conn()
        try:
            _, m = ai.build_context(conn, {"ai_context_depth": "balanced"}, "hello", budget_chars=5000)
            self.assertEqual(m["budget_chars"], 5000)
            _, m = ai.build_context(conn, {"ai_context_depth": "compact"}, "hello", budget_chars=999999)
            self.assertEqual(m["budget_chars"], ai.CONTEXT_DEPTH_PRESETS["compact"]["chars"])
        finally:
            conn.close()

    def test_secret_settings_never_reach_the_context(self):
        conn = db.get_conn()
        try:
            _ins(conn, "settings", key="ai_fake_api_key_for_test", value="SUPERSECRETVALUE")
            conn.commit()
            text, _ = ai.build_context(conn, {"ai_context_depth": "full"}, "settings")
        finally:
            conn.close()
        self.assertNotIn("SUPERSECRETVALUE", text)

    def test_history_is_trimmed_oldest_first_and_starts_with_user(self):
        hist = [{"role": "user", "content": "a" * 700}, {"role": "assistant", "content": "b" * 700},
                {"role": "user", "content": "c" * 700}, {"role": "assistant", "content": "d" * 700},
                {"role": "user", "content": "latest question"}]
        kept = ai._fit_history(hist, 450)
        self.assertEqual(kept[-1]["content"], "latest question")
        self.assertEqual(kept[0]["role"], "user")
        self.assertLess(len(kept), len(hist))


class StreamTurnTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), _FakeOllama)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        db.update_settings({
            "ai_disclaimer_accepted": "true", "ai_active_provider": "ollama", "ai_ollama_url": cls.url,
            "ai_ollama_model": "demo:1b", "ai_num_ctx": "auto", "ai_context_depth": "full",
        })

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def _events(self, body):
        conn = db.get_conn()
        try:
            return list(ai.run_chat_stream(conn, body))
        finally:
            conn.close()

    def test_stream_turn_saves_reply_and_fits_window(self):
        conn = db.get_conn()
        try:
            _ins(conn, "accounts", name="Test Checking", type="checking", balance=100.0, is_active=1)
            _ins(conn, "accounts", name="Test Savings", type="savings", balance=900.0, is_active=1)
            conn.commit()
        finally:
            conn.close()
        evs = self._events({"prompt": "how many accounts do I have?"})
        types = [e["type"] for e in evs]
        self.assertEqual(types[0], "start")
        self.assertIn("context", types)
        self.assertEqual(types[-1], "done")
        self.assertEqual("".join(e["text"] for e in evs if e["type"] == "token"), "You have two accounts.")
        ctx = [e for e in evs if e["type"] == "context"][0]
        self.assertEqual(ctx["window"], 4096)  # read from the model, never silently larger
        sent = _FakeOllama.last_chat
        self.assertEqual(sent["options"]["num_ctx"], 4096)
        total_chars = sum(len(m["content"]) for m in sent["messages"])
        self.assertLess(total_chars / 3.5, 4096 - 512, "prompt must leave room for the reply")
        self.assertIn("Test Checking", sent["messages"][0]["content"])
        final = evs[-1]
        conn = db.get_conn()
        try:
            row = conn.execute("SELECT content, status FROM ai_messages WHERE id = ?", (final["message"]["id"],)).fetchone()
        finally:
            conn.close()
        self.assertEqual((row["content"], row["status"]), ("You have two accounts.", "ok"))

    def test_closing_the_stream_saves_a_stopped_partial(self):
        conn = db.get_conn()
        try:
            gen = ai.run_chat_stream(conn, {"prompt": "partial please"})
            seen = []
            for ev in gen:
                seen.append(ev)
                if ev["type"] == "token":
                    break
            gen.close()  # what the HTTP layer does when the browser hangs up
            row = conn.execute("SELECT content, status FROM ai_messages WHERE role = 'assistant' ORDER BY id DESC LIMIT 1").fetchone()
        finally:
            conn.close()
        self.assertEqual(row["status"], "stopped")
        self.assertTrue(row["content"].startswith("You have"))

    def test_validation_errors_raise_before_any_event(self):
        conn = db.get_conn()
        try:
            with self.assertRaises(ValueError):
                next(ai.run_chat_stream(conn, {"prompt": "   "}))
        finally:
            conn.close()

    def test_unreachable_model_server_yields_error_event_not_exception(self):
        db.update_settings({"ai_ollama_url": "http://127.0.0.1:9"})
        try:
            evs = self._events({"prompt": "hello?"})
        finally:
            db.update_settings({"ai_ollama_url": self.url})
        self.assertEqual(evs[-1]["type"], "error")
        self.assertEqual(evs[-1]["code"], "unreachable")
        self.assertIn("running", evs[-1]["message"])


if __name__ == "__main__":
    unittest.main()
