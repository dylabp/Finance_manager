"""AI provider adapters: streaming, think-tag splitting, tool calls, timeouts, local-URL rules.

A throwaway HTTP server on 127.0.0.1 plays Ollama (NDJSON) and an OpenAI-compatible
server (SSE), so no real model is needed. Synthetic data only.
"""

import json
import os
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

os.environ["LIFELEDGER_DATA_DIR"] = tempfile.mkdtemp(prefix="ll_ai_prov_")

from backend import ai_providers as P  # noqa: E402


def _cfg(provider, base, **kw):
    c = {
        "provider": provider, "base": base, "model": "demo", "api_key": "", "label": "Fake",
        "local": True, "temperature": 0.2, "top_p": 0.9, "max_tokens": 256, "repeat_penalty": 1.1,
        "keep_alive": "5m", "num_ctx": 4096, "first_token_sec": 5, "idle_sec": 2, "total_sec": 20,
    }
    c.update(kw)
    return c


class _Fake(BaseHTTPRequestHandler):
    seen: list = []

    def log_message(self, *a):  # silence
        pass

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def _send(self, code, obj):
        raw = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/api/tags":
            self._send(200, {"models": [{"name": "demo:1b", "size": 123}]})
        elif self.path == "/api/ps":
            self._send(200, {"models": [{"name": "demo:1b", "context_length": 8192}]})
        elif self.path == "/v1/models":
            self._send(200, {"data": [{"id": "demo-model"}]})
        else:
            self._send(404, {"error": "nope"})

    def do_POST(self):
        body = self._body()
        _Fake.seen.append((self.path, body))
        if self.path == "/api/show":
            self._send(200, {"model_info": {"general.architecture": "x", "x.context_length": 32768}})
        elif self.path == "/api/chat":
            self._ollama(body)
        elif self.path == "/v1/chat/completions":
            self._openai(body)
        else:
            self._send(404, {"error": "nope"})

    def _ndjson(self, lines, delay=0.0):
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        for ln in lines:
            self.wfile.write(json.dumps(ln).encode() + b"\n")
            self.wfile.flush()
            if delay:
                time.sleep(delay)

    def _ollama(self, body):
        user = (body["messages"][-1].get("content") or "")
        if user == "no-tools":
            self._send(400, {"error": "registry.ollama.ai/library/demo does not support tools"})
            return
        if user == "hang":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"message": {"content": "hi"}}).encode() + b"\n")
            self.wfile.flush()
            time.sleep(6)  # longer than idle_sec
            return
        if user == "tool":
            self._ndjson([
                {"message": {"content": "", "tool_calls": [{"function": {"name": "get_accounts", "arguments": {"n": 2}}}]}},
                {"done": True, "done_reason": "stop", "prompt_eval_count": 5, "eval_count": 3, "eval_duration": 1_000_000_000},
            ])
            return
        self._ndjson([
            {"message": {"content": "<thi"}},
            {"message": {"content": "nk>plan it</th"}},
            {"message": {"content": "ink>Hello "}},
            {"message": {"content": "world", "thinking": ""}},
            {"done": True, "done_reason": "stop", "prompt_eval_count": 11, "eval_count": 4,
             "eval_duration": 2_000_000_000, "load_duration": 5_000_000},
        ])

    def _openai(self, body):
        user = (body["messages"][-1].get("content") or "")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

        def sse(obj):
            self.wfile.write(b"data: " + (obj if isinstance(obj, bytes) else json.dumps(obj).encode()) + b"\n\n")
            self.wfile.flush()

        if user == "tool":
            sse({"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "c1", "function": {"name": "search", "arguments": "{\"q\":"}}]}}]})
            sse({"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": "\"rent\"}"}}]}, "finish_reason": "tool_calls"}]})
        else:
            sse({"choices": [{"delta": {"reasoning_content": "hmm"}}]})
            sse({"choices": [{"delta": {"content": "Hi "}}]})
            sse({"choices": [{"delta": {"content": "there"}, "finish_reason": "stop"}]})
        sse({"choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": 2}})
        sse(b"[DONE]")


class ProviderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), _Fake)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        _Fake.seen.clear()

    @staticmethod
    def _collect(gen):
        text, think, calls, done = "", "", [], None
        for ev in gen:
            if ev["type"] == "token":
                text += ev["text"]
            elif ev["type"] == "thinking":
                think += ev["text"]
            elif ev["type"] == "tool_call":
                calls.append(ev)
            elif ev["type"] == "done":
                done = ev
        return text, think, calls, done

    # --- Ollama ---------------------------------------------------------
    def test_ollama_stream_splits_think_tags_across_chunks(self):
        text, think, _, done = self._collect(P.stream_chat(_cfg("ollama", self.base), [{"role": "user", "content": "hi"}]))
        self.assertEqual(text, "Hello world")
        self.assertEqual(think, "plan it")
        self.assertEqual(done["usage"]["prompt_tokens"], 11)
        self.assertEqual(done["usage"]["completion_tokens"], 4)
        self.assertEqual(done["usage"]["tokens_per_sec"], 2.0)

    def test_ollama_sends_num_ctx_and_stream_flag(self):
        self._collect(P.stream_chat(_cfg("ollama", self.base, num_ctx=12345), [{"role": "user", "content": "hi"}]))
        body = [b for p, b in _Fake.seen if p == "/api/chat"][0]
        self.assertTrue(body["stream"])
        self.assertEqual(body["options"]["num_ctx"], 12345)

    def test_ollama_tool_call(self):
        tools = [{"name": "get_accounts", "description": "d", "parameters": {"type": "object", "properties": {}}}]
        _, _, calls, done = self._collect(P.stream_chat(_cfg("ollama", self.base), [{"role": "user", "content": "tool"}], tools))
        self.assertEqual(calls[0]["name"], "get_accounts")
        self.assertEqual(calls[0]["arguments"], {"n": 2})
        self.assertIsNotNone(done)
        body = [b for p, b in _Fake.seen if p == "/api/chat"][0]
        self.assertEqual(body["tools"][0]["function"]["name"], "get_accounts")

    def test_ollama_no_tools_error_code(self):
        with self.assertRaises(P.AIError) as cm:
            list(P.stream_chat(_cfg("ollama", self.base), [{"role": "user", "content": "no-tools"}]))
        self.assertEqual(cm.exception.code, "no_tools")

    def test_idle_timeout(self):
        t0 = time.monotonic()
        with self.assertRaises(P.AIError) as cm:
            list(P.stream_chat(_cfg("ollama", self.base, idle_sec=1), [{"role": "user", "content": "hang"}]))
        self.assertEqual(cm.exception.code, "timeout")
        self.assertLess(time.monotonic() - t0, 5)

    def test_cancel_callback_stops_stream(self):
        n = {"i": 0}

        def cancel():
            n["i"] += 1
            return n["i"] > 2

        with self.assertRaises(P.AIError) as cm:
            list(P.stream_chat(_cfg("ollama", self.base), [{"role": "user", "content": "hi"}], None, cancel))
        self.assertEqual(cm.exception.code, "cancelled")

    def test_unreachable_server_is_plain_language(self):
        with self.assertRaises(P.AIError) as cm:
            list(P.stream_chat(_cfg("ollama", "http://127.0.0.1:9"), [{"role": "user", "content": "hi"}]))
        self.assertEqual(cm.exception.code, "unreachable")
        self.assertIn("running", str(cm.exception))

    def test_models_and_context_len(self):
        res = P.list_models(_cfg("ollama", self.base))
        self.assertTrue(res["ok"])
        self.assertEqual(res["models"][0]["id"], "demo:1b")
        self.assertTrue(res["models"][0]["loaded"])
        self.assertEqual(P.model_context_len(_cfg("ollama", self.base)), 32768)

    # --- OpenAI-compatible ---------------------------------------------
    def test_openai_stream_reasoning_and_usage(self):
        cfg = _cfg("openai_compat", self.base + "/v1")
        text, think, _, done = self._collect(P.stream_chat(cfg, [{"role": "user", "content": "hi"}]))
        self.assertEqual(text, "Hi there")
        self.assertEqual(think, "hmm")
        self.assertEqual(done["usage"]["prompt_tokens"], 7)
        self.assertEqual(done["finish_reason"], "stop")

    def test_openai_tool_call_arguments_are_assembled(self):
        cfg = _cfg("openai_compat", self.base + "/v1")
        tools = [{"name": "search", "description": "d", "parameters": {"type": "object", "properties": {}}}]
        _, _, calls, _ = self._collect(P.stream_chat(cfg, [{"role": "user", "content": "tool"}], tools))
        self.assertEqual(calls, [{"type": "tool_call", "id": "c1", "name": "search", "arguments": {"q": "rent"}}])

    def test_openai_models_listing(self):
        res = P.list_models(_cfg("openai_compat", self.base + "/v1"))
        self.assertEqual([m["id"] for m in res["models"]], ["demo-model"])


class UnitTests(unittest.TestCase):
    def test_is_local_url(self):
        for u in ("http://127.0.0.1:1234/v1", "http://localhost:11434", "http://192.168.1.5:8080",
                  "http://10.0.0.2", "http://172.20.1.1", "http://100.101.102.103:11434",
                  "http://my-pc.local:11434", "http://[::1]:11434"):
            self.assertTrue(P.is_local_url(u), u)
        for u in ("https://api.openai.com/v1", "https://openrouter.ai/api/v1", "http://172.32.0.1",
                  "http://8.8.8.8", "https://example.com"):
            self.assertFalse(P.is_local_url(u), u)

    def test_think_splitter_partial_tags_and_plain_text(self):
        sp = P.ThinkSplitter()
        out = []
        for chunk in ("a < b and ", "<reas", "oning>deep</reasoning>done"):
            out += sp.feed(chunk)
        out += sp.flush()
        self.assertEqual("".join(t for k, t in out if k == "token"), "a < b and done")
        self.assertEqual("".join(t for k, t in out if k == "thinking"), "deep")

    def test_think_splitter_unclosed_block_flushes_as_thinking(self):
        sp = P.ThinkSplitter()
        out = sp.feed("<think>never closed") + sp.flush()
        self.assertEqual("".join(t for k, t in out if k == "thinking"), "never closed")

    def test_message_conversion_roundtrips_tool_calls(self):
        msgs = [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "q"},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "name": "t", "arguments": {"a": 1}}]},
            {"role": "tool", "tool_call_id": "c1", "name": "t", "content": "res"},
        ]
        oa = P._openai_messages(msgs)
        self.assertEqual(json.loads(oa[2]["tool_calls"][0]["function"]["arguments"]), {"a": 1})
        self.assertEqual(oa[3]["tool_call_id"], "c1")
        system, an = P._anthropic_messages(msgs)
        self.assertEqual(system, "sys")
        self.assertEqual(an[1]["content"][0]["type"], "tool_use")
        self.assertEqual(an[2]["content"][0]["type"], "tool_result")
        system, gm = P._gemini_contents(msgs)
        self.assertEqual(gm[1]["parts"][0]["functionCall"]["name"], "t")
        self.assertIn("functionResponse", gm[2]["parts"][0])


if __name__ == "__main__":
    unittest.main()
