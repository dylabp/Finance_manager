"""Provider adapters for the LifeLedger AI assistant (stdlib only, no pip deps).

One streaming interface over every supported backend:

    stream_chat(cfg, messages, tools=None, cancel=None) -> iterator of events
        {"type": "token",     "text": str}
        {"type": "thinking",  "text": str}
        {"type": "tool_call", "id": str, "name": str, "arguments": dict}
        {"type": "done",      "usage": {...}, "finish_reason": str, "ttft_ms": int}

    list_models(cfg)         -> {"ok": bool, "models": [{id, label, size, loaded, context}], "error": str}
    model_context_len(cfg)   -> int | None   (the window the server actually runs the model with)
    detect_local()           -> [{id, label, provider, url, running, models}]

Canonical message format (adapters convert it to each wire format):
    {"role": "system" | "user", "content": str}
    {"role": "assistant", "content": str, "tool_calls": [{"id", "name", "arguments": dict}]}
    {"role": "tool", "tool_call_id": str, "name": str, "content": str}
Canonical tool format: {"name", "description", "parameters": <JSON schema>}.

`cfg` is a plain dict built by `ai_integration.resolve_cfg` (provider, base, model,
api_key, sampling options and the three timeouts). API keys are only ever sent to
the provider they belong to; nothing here logs or stores them.
"""

from __future__ import annotations

import ipaddress
import json
import re
import socket
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Iterator
from urllib.parse import urlparse

USER_AGENT = "LifeLedger-AI/2.0"
_CGNAT = ipaddress.ip_network("100.64.0.0/10")  # Tailscale and other CGNAT overlays

ANTHROPIC_BASE = "https://api.anthropic.com"
GEMINI_BASE = "https://generativelanguage.googleapis.com"

# Where local servers usually live. Used by detect_local() and the Setup presets.
LOCAL_PRESETS: list[dict[str, str]] = [
    {"id": "ollama", "label": "Ollama", "provider": "ollama", "url": "http://127.0.0.1:11434"},
    {"id": "lmstudio", "label": "LM Studio", "provider": "openai_compat", "url": "http://127.0.0.1:1234/v1"},
    {"id": "llamacpp", "label": "llama.cpp server", "provider": "openai_compat", "url": "http://127.0.0.1:8080/v1"},
    {"id": "jan", "label": "Jan", "provider": "openai_compat", "url": "http://127.0.0.1:1337/v1"},
]
CLOUD_PRESETS: list[dict[str, str]] = [
    {"id": "openai", "label": "OpenAI", "provider": "openai_compat", "url": "https://api.openai.com/v1"},
    {"id": "openrouter", "label": "OpenRouter", "provider": "openai_compat", "url": "https://openrouter.ai/api/v1"},
    {"id": "groq", "label": "Groq", "provider": "openai_compat", "url": "https://api.groq.com/openai/v1"},
    {"id": "anthropic", "label": "Anthropic (Claude)", "provider": "anthropic", "url": ANTHROPIC_BASE},
    {"id": "gemini", "label": "Google Gemini", "provider": "gemini", "url": GEMINI_BASE},
]


class AIError(RuntimeError):
    """A provider failure with a plain-language message. `code` is machine readable:
    unreachable | timeout | auth | model_missing | no_tools | context | cancelled | http | error"""

    def __init__(self, message: str, code: str = "error") -> None:
        super().__init__(message)
        self.code = code


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def is_local_url(url: str) -> bool:
    """True for loopback, private LAN, link-local, Tailscale/CGNAT and *.local hosts."""
    try:
        host = (urlparse(url).hostname or "").lower()
    except Exception:
        return False
    if not host:
        return False
    if host == "localhost" or host.endswith((".local", ".lan", ".localdomain", ".home.arpa")):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return bool(ip.is_loopback or ip.is_private or ip.is_link_local or ip in _CGNAT)


DEFAULT_CHARS_PER_TOKEN = 2.7  # measured on JSON-heavy prompts; prose is closer to 4


def estimate_tokens(text: str, chars_per_token: float = DEFAULT_CHARS_PER_TOKEN) -> int:
    """Conservative token estimate. Callers pass a per-model ratio learned from real replies."""
    return int(len(text or "") / max(1.5, chars_per_token)) + 1


_NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _opener_for(url: str):
    # Local servers must never be sent through an HTTP(S)_PROXY from the environment.
    return _NO_PROXY_OPENER if is_local_url(url) else urllib.request.build_opener()


def _friendly_http_error(status: int, raw: str, provider: str, model: str = "") -> AIError:
    msg = ""
    try:
        data = json.loads(raw)
        err = data.get("error") if isinstance(data, dict) else None
        if isinstance(err, dict):
            msg = str(err.get("message") or err.get("type") or "")
        elif err:
            msg = str(err)
        elif isinstance(data, dict) and data.get("message"):
            msg = str(data["message"])
    except Exception:
        msg = (raw or "").strip()
    msg = (msg or f"HTTP {status}")[:300]
    low = msg.lower()
    if "does not support tools" in low or "tool use is not supported" in low or "tools are not supported" in low:
        return AIError(f"This model can't use tools ({msg}).", "no_tools")
    if status in (401, 403):
        return AIError(f"{provider}: the API key was rejected ({msg}).", "auth")
    if status == 404 or ("model" in low and ("not found" in low or "does not exist" in low or "not loaded" in low)):
        who = f" '{model}'" if model else ""
        return AIError(f"{provider}: model{who} wasn't found. Pick another model or download it first ({msg}).", "model_missing")
    if status == 413 or "context length" in low or "context_length" in low or "too many tokens" in low or "maximum context" in low:
        return AIError(f"{provider}: the request is bigger than the model's context window ({msg}). Lower the context depth or raise the window.", "context")
    if status == 429:
        return AIError(f"{provider}: rate limited or out of quota ({msg}).", "http")
    return AIError(f"{provider} HTTP {status}: {msg}", "http")


def _open(
    method: str,
    url: str,
    payload: dict[str, Any] | None,
    headers: dict[str, str] | None,
    timeout: float,
    provider: str,
    model: str = "",
    accept: str = "application/json",
):
    """Open an HTTP request and return the response object (caller closes it)."""
    p = urlparse(url)
    if is_local_url(url) and p.hostname:
        port = p.port or (443 if p.scheme == "https" else 80)
        try:
            socket.create_connection((p.hostname, port), timeout=5.0).close()
        except OSError as exc:
            raise AIError(
                f"Can't reach {provider} at {p.netloc} ({getattr(exc, 'strerror', None) or exc}). Is it running?",
                "unreachable",
            )
    hdrs = {"Accept": accept, "User-Agent": USER_AGENT}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        hdrs["Content-Type"] = "application/json; charset=utf-8"
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method.upper())
    try:
        return _opener_for(url).open(req, timeout=timeout)
    except urllib.error.HTTPError as exc:
        try:
            raw = exc.read(65536).decode("utf-8", errors="replace")
        except Exception:
            raw = ""
        finally:
            exc.close()
        raise _friendly_http_error(int(exc.code), raw, provider, model)
    except (socket.timeout, TimeoutError):
        raise AIError(f"{provider} didn't answer within {int(timeout)} s. A big model can take a while to load; raise the first-reply timeout in AI settings.", "timeout")
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, (socket.timeout, TimeoutError)) or "timed out" in str(exc.reason):
            raise AIError(f"{provider} didn't answer within {int(timeout)} s. A big model can take a while to load; raise the first-reply timeout in AI settings.", "timeout")
        raise AIError(f"Network error contacting {p.netloc}: {exc.reason}", "unreachable")


def _json_request(method: str, url: str, payload: dict[str, Any] | None, headers: dict[str, str] | None, timeout: float, provider: str) -> Any:
    resp = _open(method, url, payload, headers, timeout, provider)
    try:
        raw = resp.read(8 * 1024 * 1024)
    finally:
        resp.close()
    return json.loads(raw.decode("utf-8", errors="replace")) if raw else {}


class _Reader:
    """Line reader with a phase-aware socket timeout: the long first-reply timeout
    applies until the first token arrives, then the short idle-gap timeout."""

    def __init__(self, resp: Any, cfg: dict[str, Any], cancel: Callable[[], bool] | None) -> None:
        self.resp = resp
        self.cancel = cancel
        self.idle = float(cfg.get("idle_sec") or 60)
        self.first = float(cfg.get("first_token_sec") or 180)
        self.deadline = time.monotonic() + float(cfg.get("total_sec") or 600)
        self.started = time.monotonic()
        self.got_first = False
        self._set_timeout(self.first)

    def _set_timeout(self, sec: float) -> None:
        try:
            self.resp.fp.raw._sock.settimeout(sec)
        except Exception:
            pass

    def mark_first(self) -> None:
        if not self.got_first:
            self.got_first = True
            self._set_timeout(self.idle)

    def ttft_ms(self) -> int:
        return int((time.monotonic() - self.started) * 1000)

    def lines(self) -> Iterator[bytes]:
        while True:
            if self.cancel and self.cancel():
                raise AIError("Stopped.", "cancelled")
            if time.monotonic() > self.deadline:
                raise AIError("The reply took longer than the total time limit and was stopped.", "timeout")
            try:
                line = self.resp.readline()
            except (socket.timeout, TimeoutError):
                if self.got_first:
                    raise AIError(f"The model stopped sending data for {int(self.idle)} s.", "timeout")
                raise AIError(f"No reply within {int(self.first)} s. A big model can take a while to load; raise the first-reply timeout in AI settings.", "timeout")
            if not line:
                return
            yield line


class ThinkSplitter:
    """Splits inline <think>...</think> blocks out of a token stream (tags may arrive in pieces)."""

    _OPEN = re.compile(r"<(think|thought|reasoning)>", re.IGNORECASE)
    _OPEN_TAGS = ("<think>", "<thought>", "<reasoning>")

    def __init__(self) -> None:
        self.buf = ""
        self.inside = False
        self.close_tag = ""

    @staticmethod
    def _hold(buf: str, tags: tuple[str, ...]) -> int:
        """Index from which `buf` ends in a possible partial tag (else len(buf))."""
        idx = buf.rfind("<")
        if idx >= 0:
            tail = buf[idx:].lower()
            if any(t.startswith(tail) for t in tags) and len(tail) < 14:
                return idx
        return len(buf)

    def feed(self, text: str) -> list[tuple[str, str]]:
        self.buf += text
        out: list[tuple[str, str]] = []
        while True:
            if not self.inside:
                m = self._OPEN.search(self.buf)
                if m:
                    if m.start() > 0:
                        out.append(("token", self.buf[: m.start()]))
                    self.close_tag = f"</{m.group(1).lower()}>"
                    self.buf = self.buf[m.end():]
                    self.inside = True
                    continue
                cut = self._hold(self.buf, self._OPEN_TAGS)
                if cut > 0:
                    out.append(("token", self.buf[:cut]))
                self.buf = self.buf[cut:]
                return out
            low = self.buf.lower()
            i = low.find(self.close_tag)
            if i >= 0:
                if i > 0:
                    out.append(("thinking", self.buf[:i]))
                self.buf = self.buf[i + len(self.close_tag):].lstrip("\n")
                self.inside = False
                continue
            cut = self._hold(self.buf, (self.close_tag,))
            if cut > 0:
                out.append(("thinking", self.buf[:cut]))
            self.buf = self.buf[cut:]
            return out

    def flush(self) -> list[tuple[str, str]]:
        rest, self.buf = self.buf, ""
        if not rest:
            return []
        return [("thinking" if self.inside else "token", rest)]


def _emit_text(splitter: ThinkSplitter, text: str) -> Iterator[dict[str, Any]]:
    for kind, piece in splitter.feed(text):
        if piece:
            yield {"type": kind, "text": piece}


def _tool_args(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            v = json.loads(raw)
            return v if isinstance(v, dict) else {}
        except Exception:
            return {}
    return {}


# ---------------------------------------------------------------------------
# Tool calls written as plain text
#
# Some local models (qwen2.5-coder, small Llama/Mistral builds, ...) answer a tool-enabled request with
# the call as TEXT in message.content instead of message.tool_calls: bare JSON, a ```json fence or
# <tool_call> tags. The server can't parse that, so without this the user would see raw JSON as the answer.
# ---------------------------------------------------------------------------

_TOOL_TAG = "<tool_call>"
_WRAPPER_RE = re.compile(r"</?tool_call>|</?tool_calls>|```(?:json|tool_call|tool_code|tool)?", re.IGNORECASE)
_NAME_KEYS = ("name", "tool", "tool_name", "function_name")
_ARG_KEYS = ("arguments", "parameters", "args", "input")


def tool_start_state(text: str) -> str:
    """Does this reply start like a text tool call? "yes", "no", or "maybe" (too little text yet to tell)."""
    s = text.lstrip()
    if not s:
        return "maybe"
    if s[0] in "{[`":
        return "yes"
    if s[0] == "<":
        low = s.lower()
        if low.startswith(_TOOL_TAG[:-1]):  # "<tool_call" (a tool_calls wrapper too)
            return "yes"
        return "maybe" if _TOOL_TAG.startswith(low) else "no"
    return "no"


def _as_call(obj: Any, known: set[str], aliases: frozenset[str] = frozenset()) -> list[dict[str, Any]] | None:
    """One decoded JSON value -> list of {name, arguments}, or None when it isn't (only) known tool calls."""
    if isinstance(obj, list):
        out: list[dict[str, Any]] = []
        for it in obj:
            sub = _as_call(it, known, aliases)
            if not sub:
                return None
            out += sub
        return out or None
    if not isinstance(obj, dict):
        return None
    if isinstance(obj.get("tool_calls"), list):
        return _as_call(obj["tool_calls"], known, aliases)
    fn = obj.get("function") if isinstance(obj.get("function"), dict) else None
    src = fn or obj
    name = next((src[k] for k in _NAME_KEYS if isinstance(src.get(k), str)), None)
    if not name or (name not in known and name not in aliases):
        return None
    raw = next((src[k] for k in _ARG_KEYS if k in src), None)
    if raw is None and fn is not None:
        raw = next((obj[k] for k in _ARG_KEYS if k in obj), None)
    args = _tool_args(raw)
    if name in known:
        return [{"name": name, "arguments": args}]
    # A model used a change type (add_reminder, update_setting, ...) as if it were a tool: wrap it as a proposal.
    payload = args.get("payload") if isinstance(args.get("payload"), dict) else {k: v for k, v in args.items() if k not in ("summary", "reason", "target_id")}
    act: dict[str, Any] = {"action_type": name, "payload": payload}
    for k in ("summary", "reason", "target_id"):
        if k in args:
            act[k] = args[k]
    return [{"name": "propose_actions", "arguments": {"actions": [act]}}]


_LEAD_RE = re.compile(r"<tool_call>|\[?\s*\{\s*\"(?:name|tool|tool_name|function_name|function)\"", re.IGNORECASE)
_MAX_LEAD = 600
_EXPLAINING_RE = re.compile(r"\b(would|could|example|e\.g\.|for instance|format|syntax|like this|looks like|should be)\b", re.IGNORECASE)


def split_text_tool_calls(text: str, known_names: Any, aliases: Any = ()) -> tuple[list[dict[str, Any]] | None, str]:
    """(calls, lead-in prose). Calls is None when the text is an ordinary answer.

    Accepts bare JSON objects (one or several, or an array), ```json fences, <tool_call> tags, the OpenAI
    `{"function": {...}}` shape, `parameters`/`args` instead of `arguments`, and a short prose sentence before
    the call. Only names in `known_names` count (plus `aliases` = change types such as add_reminder, which are
    wrapped into propose_actions), so an answer that merely contains braces stays text.
    """
    known = set(known_names or ())
    alias = frozenset(aliases or ()) if "propose_actions" in known else frozenset()
    if not text or not known:
        return None, ""
    body = _WRAPPER_RE.sub(" ", text).strip()
    lead = ""
    if body and body[0] not in "{[":
        m = _LEAD_RE.search(body)
        if not m or m.start() > _MAX_LEAD or _EXPLAINING_RE.search(body[:m.start()]):
            return None, ""  # no call, too much prose, or a sentence that is describing a call rather than making one
        lead, body = body[:m.start()].strip(), body[m.start():].lstrip()
    if not body or body[0] not in "{[":
        return None, ""
    dec = json.JSONDecoder()
    calls: list[dict[str, Any]] = []
    i, n = 0, len(body)
    while i < n:
        while i < n and body[i] in " \t\r\n,;":
            i += 1
        if i >= n:
            break
        if body[i] not in "{[":
            break  # trailing prose after the calls
        try:
            obj, j = dec.raw_decode(body, i)
        except ValueError:
            break  # cut off or not JSON: keep what parsed so far
        got = _as_call(obj, known, alias)
        if not got:
            return None, ""  # JSON that isn't a known tool call is just an answer
        calls += got
        i = j
    if not calls:
        return None, ""
    return [{"id": f"call_t{k + 1}", "name": c["name"], "arguments": c["arguments"]} for k, c in enumerate(calls[:8])], lead


def parse_text_tool_calls(text: str, known_names: Any, aliases: Any = ()) -> list[dict[str, Any]] | None:
    """Tool calls a model wrote as text, or None when the text is an ordinary answer."""
    return split_text_tool_calls(text, known_names, aliases)[0]


def looks_like_tool_call(text: str, names: Any) -> bool:
    """True when text is an attempt at a tool call (it names one of `names`) even if the JSON is broken."""
    alts = "|".join(re.escape(n) for n in sorted(set(names or ()), key=len, reverse=True))
    if not text or not alts:
        return False
    if "<tool_call" in text.lower():
        return True
    return bool(re.search(r'"(?:name|tool|tool_name|function_name)"\s*:\s*"(?:' + alts + ')"', text))


# ---------------------------------------------------------------------------
# Ollama  (/api/chat, NDJSON)
# ---------------------------------------------------------------------------


def _ollama_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in messages:
        role = m.get("role")
        if role == "assistant" and m.get("tool_calls"):
            out.append({
                "role": "assistant",
                "content": m.get("content") or "",
                "tool_calls": [{"function": {"name": tc["name"], "arguments": tc.get("arguments") or {}}} for tc in m["tool_calls"]],
            })
        elif role == "tool":
            out.append({"role": "tool", "tool_name": m.get("name") or "", "content": str(m.get("content") or "")})
        elif role in ("system", "user", "assistant"):
            out.append({"role": role, "content": str(m.get("content") or "")})
    return out


def _ollama_stream(cfg: dict[str, Any], messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None, cancel) -> Iterator[dict[str, Any]]:
    base = cfg["base"]
    keep = str(cfg.get("keep_alive") or "5m")
    payload: dict[str, Any] = {
        "model": cfg["model"],
        "messages": _ollama_messages(messages),
        "stream": True,
        "keep_alive": 0 if keep == "0" else keep,
        "options": {
            "temperature": cfg["temperature"],
            "top_p": cfg["top_p"],
            "num_predict": cfg["max_tokens"],
            "num_ctx": cfg["num_ctx"],
            "repeat_penalty": cfg["repeat_penalty"],
        },
    }
    if tools:
        payload["tools"] = [{"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["parameters"]}} for t in tools]
    hdrs = {"Authorization": f"Bearer {cfg['api_key']}"} if cfg.get("api_key") else {}
    resp = _open("POST", f"{base}/api/chat", payload, hdrs, float(cfg["first_token_sec"]), "Ollama", cfg["model"], "application/x-ndjson")
    reader = _Reader(resp, cfg, cancel)
    splitter = ThinkSplitter()
    n_calls = 0
    try:
        for raw in reader.lines():
            line = raw.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get("error"):
                raise _friendly_http_error(500, json.dumps({"error": d["error"]}), "Ollama", cfg["model"])
            msg = d.get("message") or {}
            th = msg.get("thinking")
            if th:
                reader.mark_first()
                yield {"type": "thinking", "text": str(th)}
            txt = msg.get("content")
            if txt:
                reader.mark_first()
                yield from _emit_text(splitter, str(txt))
            for tc in msg.get("tool_calls") or []:
                fn = (tc or {}).get("function") or {}
                if fn.get("name"):
                    reader.mark_first()
                    n_calls += 1
                    yield {"type": "tool_call", "id": f"call_{n_calls}", "name": str(fn["name"]), "arguments": _tool_args(fn.get("arguments"))}
            if d.get("done"):
                for kind, piece in splitter.flush():
                    yield {"type": kind, "text": piece}
                ev = float(d.get("eval_duration") or 0)
                ec = int(d.get("eval_count") or 0)
                yield {
                    "type": "done",
                    "finish_reason": str(d.get("done_reason") or "stop"),
                    "ttft_ms": reader.ttft_ms(),
                    "usage": {
                        "prompt_tokens": int(d.get("prompt_eval_count") or 0),
                        "completion_tokens": ec,
                        "tokens_per_sec": round(ec / (ev / 1e9), 1) if ec and ev > 0 else 0.0,
                        "load_duration_ms": round(float(d.get("load_duration") or 0) / 1e6, 1),
                        "prompt_eval_duration_ms": round(float(d.get("prompt_eval_duration") or 0) / 1e6, 1),
                        "eval_duration_ms": round(ev / 1e6, 1),
                    },
                }
                return
        raise AIError("Ollama closed the connection before the reply finished.", "error")
    finally:
        resp.close()


# ---------------------------------------------------------------------------
# OpenAI-compatible  (/chat/completions, SSE) - LM Studio, llama.cpp, Jan, OpenRouter, Groq, OpenAI
# ---------------------------------------------------------------------------


def _openai_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for m in messages:
        role = m.get("role")
        if role == "assistant" and m.get("tool_calls"):
            out.append({
                "role": "assistant",
                "content": m.get("content") or "",
                "tool_calls": [
                    {"id": tc["id"], "type": "function", "function": {"name": tc["name"], "arguments": json.dumps(tc.get("arguments") or {})}}
                    for tc in m["tool_calls"]
                ],
            })
        elif role == "tool":
            out.append({"role": "tool", "tool_call_id": m.get("tool_call_id") or "", "content": str(m.get("content") or "")})
        elif role in ("system", "user", "assistant"):
            out.append({"role": role, "content": str(m.get("content") or "")})
    return out


def _sse_data(raw: bytes) -> str | None:
    line = raw.decode("utf-8", errors="replace").strip()
    if not line.startswith("data:"):
        return None
    return line[5:].strip()


def _openai_stream(cfg: dict[str, Any], messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None, cancel) -> Iterator[dict[str, Any]]:
    base = cfg["base"]
    payload: dict[str, Any] = {
        "model": cfg["model"],
        "messages": _openai_messages(messages),
        "stream": True,
        "stream_options": {"include_usage": True},
        "temperature": cfg["temperature"],
        "top_p": cfg["top_p"],
        "max_tokens": cfg["max_tokens"],
    }
    if tools:
        payload["tools"] = [{"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["parameters"]}} for t in tools]
    hdrs = {"Authorization": f"Bearer {cfg['api_key']}"} if cfg.get("api_key") else {}
    label = cfg.get("label") or "The model server"
    try:
        resp = _open("POST", f"{base}/chat/completions", payload, hdrs, float(cfg["first_token_sec"]), label, cfg["model"], "text/event-stream")
    except AIError as exc:
        if exc.code == "http" and "stream_options" in str(exc):
            payload.pop("stream_options", None)
            resp = _open("POST", f"{base}/chat/completions", payload, hdrs, float(cfg["first_token_sec"]), label, cfg["model"], "text/event-stream")
        else:
            raise
    reader = _Reader(resp, cfg, cancel)
    splitter = ThinkSplitter()
    calls: dict[int, dict[str, Any]] = {}
    finish = ""
    usage: dict[str, Any] = {}
    try:
        for raw in reader.lines():
            data = _sse_data(raw)
            if data is None:
                continue
            if data == "[DONE]":
                break
            try:
                d = json.loads(data)
            except Exception:
                continue
            if isinstance(d.get("error"), (dict, str)):
                err = d["error"]
                raise AIError(f"{label}: {(err.get('message') if isinstance(err, dict) else err) or 'request failed'}"[:300], "http")
            if d.get("usage"):
                usage = d["usage"]
            for ch in d.get("choices") or []:
                delta = ch.get("delta") or {}
                rs = delta.get("reasoning_content") or delta.get("reasoning")
                if rs:
                    reader.mark_first()
                    yield {"type": "thinking", "text": str(rs)}
                if delta.get("content"):
                    reader.mark_first()
                    yield from _emit_text(splitter, str(delta["content"]))
                for tc in delta.get("tool_calls") or []:
                    reader.mark_first()
                    slot = calls.setdefault(int(tc.get("index") or 0), {"id": "", "name": "", "args": ""})
                    if tc.get("id"):
                        slot["id"] = tc["id"]
                    fn = tc.get("function") or {}
                    if fn.get("name"):
                        slot["name"] += fn["name"]
                    if fn.get("arguments"):
                        slot["args"] += fn["arguments"]
                if ch.get("finish_reason"):
                    finish = str(ch["finish_reason"])
        for kind, piece in splitter.flush():
            yield {"type": kind, "text": piece}
        for i, idx in enumerate(sorted(calls)):
            c = calls[idx]
            if c["name"]:
                yield {"type": "tool_call", "id": c["id"] or f"call_{i + 1}", "name": c["name"], "arguments": _tool_args(c["args"])}
        elapsed = max(0.001, time.monotonic() - reader.started)
        ct = int(usage.get("completion_tokens") or 0)
        yield {
            "type": "done",
            "finish_reason": finish or "stop",
            "ttft_ms": reader.ttft_ms(),
            "usage": {
                "prompt_tokens": int(usage.get("prompt_tokens") or 0),
                "completion_tokens": ct,
                "tokens_per_sec": round(ct / elapsed, 1) if ct else 0.0,
            },
        }
    finally:
        resp.close()


# ---------------------------------------------------------------------------
# Anthropic  (/v1/messages, SSE)
# ---------------------------------------------------------------------------


def _anthropic_messages(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    system_parts: list[str] = []
    out: list[dict[str, Any]] = []

    def push(role: str, blocks: list[dict[str, Any]]) -> None:
        if out and out[-1]["role"] == role:
            out[-1]["content"].extend(blocks)
        else:
            out.append({"role": role, "content": blocks})

    for m in messages:
        role = m.get("role")
        if role == "system":
            system_parts.append(str(m.get("content") or ""))
        elif role == "user":
            push("user", [{"type": "text", "text": str(m.get("content") or "")}])
        elif role == "assistant":
            blocks: list[dict[str, Any]] = []
            if m.get("content"):
                blocks.append({"type": "text", "text": str(m["content"])})
            for tc in m.get("tool_calls") or []:
                blocks.append({"type": "tool_use", "id": tc["id"], "name": tc["name"], "input": tc.get("arguments") or {}})
            if blocks:
                push("assistant", blocks)
        elif role == "tool":
            push("user", [{"type": "tool_result", "tool_use_id": m.get("tool_call_id") or "", "content": str(m.get("content") or "")}])
    return "\n\n".join(p for p in system_parts if p), out


def _anthropic_stream(cfg: dict[str, Any], messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None, cancel) -> Iterator[dict[str, Any]]:
    system, msgs = _anthropic_messages(messages)
    payload: dict[str, Any] = {
        "model": cfg["model"],
        "max_tokens": cfg["max_tokens"],
        "stream": True,
        "messages": msgs,
        "temperature": min(1.0, float(cfg["temperature"])),
    }
    if system:
        payload["system"] = system
    if tools:
        payload["tools"] = [{"name": t["name"], "description": t["description"], "input_schema": t["parameters"]} for t in tools]
    hdrs = {"x-api-key": cfg.get("api_key") or "", "anthropic-version": "2023-06-01"}
    url = f"{(cfg.get('base') or ANTHROPIC_BASE).rstrip('/')}/v1/messages"
    resp = None
    for _ in range(2):
        try:
            resp = _open("POST", url, payload, hdrs, float(cfg["first_token_sec"]), "Anthropic", cfg["model"], "text/event-stream")
            break
        except AIError as exc:
            # Some newer models reject explicit sampling parameters: retry once without them.
            if exc.code == "http" and "temperature" in str(exc).lower() and "temperature" in payload:
                payload.pop("temperature", None)
                continue
            raise
    if resp is None:
        raise AIError("Anthropic request could not be sent.", "error")
    reader = _Reader(resp, cfg, cancel)
    splitter = ThinkSplitter()
    blocks: dict[int, dict[str, Any]] = {}
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    finish = ""
    try:
        for raw in reader.lines():
            data = _sse_data(raw)
            if not data:
                continue
            try:
                d = json.loads(data)
            except Exception:
                continue
            t = d.get("type")
            if t == "error":
                e = d.get("error") or {}
                raise AIError(f"Anthropic: {e.get('message') or 'request failed'}"[:300], "http")
            if t == "message_start":
                u = (d.get("message") or {}).get("usage") or {}
                usage["prompt_tokens"] = int(u.get("input_tokens") or 0) + int(u.get("cache_read_input_tokens") or 0)
            elif t == "content_block_start":
                cb = d.get("content_block") or {}
                blocks[int(d.get("index") or 0)] = {"type": cb.get("type"), "id": cb.get("id") or "", "name": cb.get("name") or "", "json": ""}
            elif t == "content_block_delta":
                delta = d.get("delta") or {}
                dt_ = delta.get("type")
                if dt_ == "text_delta" and delta.get("text"):
                    reader.mark_first()
                    yield from _emit_text(splitter, delta["text"])
                elif dt_ == "thinking_delta" and delta.get("thinking"):
                    reader.mark_first()
                    yield {"type": "thinking", "text": delta["thinking"]}
                elif dt_ == "input_json_delta":
                    reader.mark_first()
                    b = blocks.setdefault(int(d.get("index") or 0), {"type": "tool_use", "id": "", "name": "", "json": ""})
                    b["json"] += delta.get("partial_json") or ""
            elif t == "content_block_stop":
                b = blocks.get(int(d.get("index") or 0))
                if b and b.get("type") == "tool_use" and b.get("name"):
                    yield {"type": "tool_call", "id": b["id"], "name": b["name"], "arguments": _tool_args(b["json"])}
            elif t == "message_delta":
                u = d.get("usage") or {}
                usage["completion_tokens"] = int(u.get("output_tokens") or usage["completion_tokens"])
                finish = str((d.get("delta") or {}).get("stop_reason") or finish)
            elif t == "message_stop":
                break
        for kind, piece in splitter.flush():
            yield {"type": kind, "text": piece}
        elapsed = max(0.001, time.monotonic() - reader.started)
        ct = usage["completion_tokens"]
        yield {
            "type": "done",
            "finish_reason": finish or "end_turn",
            "ttft_ms": reader.ttft_ms(),
            "usage": {**usage, "tokens_per_sec": round(ct / elapsed, 1) if ct else 0.0},
        }
    finally:
        resp.close()


# ---------------------------------------------------------------------------
# Google Gemini  (streamGenerateContent?alt=sse)
# ---------------------------------------------------------------------------


def _gemini_contents(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    system_parts: list[str] = []
    out: list[dict[str, Any]] = []

    def push(role: str, parts: list[dict[str, Any]]) -> None:
        if out and out[-1]["role"] == role:
            out[-1]["parts"].extend(parts)
        else:
            out.append({"role": role, "parts": parts})

    for m in messages:
        role = m.get("role")
        if role == "system":
            system_parts.append(str(m.get("content") or ""))
        elif role == "user":
            push("user", [{"text": str(m.get("content") or "")}])
        elif role == "assistant":
            parts: list[dict[str, Any]] = []
            if m.get("content"):
                parts.append({"text": str(m["content"])})
            for tc in m.get("tool_calls") or []:
                parts.append({"functionCall": {"name": tc["name"], "args": tc.get("arguments") or {}}})
            if parts:
                push("model", parts)
        elif role == "tool":
            push("user", [{"functionResponse": {"name": m.get("name") or "tool", "response": {"result": str(m.get("content") or "")}}}])
    return "\n\n".join(p for p in system_parts if p), out


def _gemini_stream(cfg: dict[str, Any], messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None, cancel) -> Iterator[dict[str, Any]]:
    model = cfg["model"]
    if not re.fullmatch(r"[a-zA-Z0-9._-]{1,80}", model):
        raise AIError("Invalid Gemini model identifier.", "model_missing")
    system, contents = _gemini_contents(messages)
    payload: dict[str, Any] = {
        "contents": contents,
        "generationConfig": {"temperature": cfg["temperature"], "topP": cfg["top_p"], "maxOutputTokens": cfg["max_tokens"]},
    }
    if system:
        payload["system_instruction"] = {"parts": [{"text": system}]}
    if tools:
        payload["tools"] = [{"functionDeclarations": [{"name": t["name"], "description": t["description"], "parameters": t["parameters"]} for t in tools]}]
    base = (cfg.get("base") or GEMINI_BASE).rstrip("/")
    resp = _open(
        "POST", f"{base}/v1beta/models/{model}:streamGenerateContent?alt=sse", payload,
        {"x-goog-api-key": cfg.get("api_key") or ""}, float(cfg["first_token_sec"]), "Gemini", model, "text/event-stream",
    )
    reader = _Reader(resp, cfg, cancel)
    splitter = ThinkSplitter()
    finish = ""
    usage: dict[str, Any] = {}
    n_calls = 0
    try:
        for raw in reader.lines():
            data = _sse_data(raw)
            if not data:
                continue
            try:
                d = json.loads(data)
            except Exception:
                continue
            if isinstance(d.get("error"), dict):
                raise AIError(f"Gemini: {d['error'].get('message') or 'request failed'}"[:300], "http")
            if d.get("usageMetadata"):
                usage = d["usageMetadata"]
            for cand in d.get("candidates") or []:
                if cand.get("finishReason"):
                    finish = str(cand["finishReason"])
                for part in (cand.get("content") or {}).get("parts") or []:
                    if part.get("functionCall"):
                        reader.mark_first()
                        n_calls += 1
                        fc = part["functionCall"]
                        yield {"type": "tool_call", "id": f"call_{n_calls}", "name": str(fc.get("name") or ""), "arguments": _tool_args(fc.get("args"))}
                    elif part.get("text"):
                        reader.mark_first()
                        if part.get("thought"):
                            yield {"type": "thinking", "text": part["text"]}
                        else:
                            yield from _emit_text(splitter, part["text"])
        for kind, piece in splitter.flush():
            yield {"type": kind, "text": piece}
        elapsed = max(0.001, time.monotonic() - reader.started)
        ct = int(usage.get("candidatesTokenCount") or 0)
        yield {
            "type": "done",
            "finish_reason": finish or "STOP",
            "ttft_ms": reader.ttft_ms(),
            "usage": {
                "prompt_tokens": int(usage.get("promptTokenCount") or 0),
                "completion_tokens": ct,
                "tokens_per_sec": round(ct / elapsed, 1) if ct else 0.0,
            },
        }
    finally:
        resp.close()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

_STREAMERS = {
    "ollama": _ollama_stream,
    "openai_compat": _openai_stream,
    "anthropic": _anthropic_stream,
    "gemini": _gemini_stream,
}


def stream_chat(
    cfg: dict[str, Any],
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None = None,
    cancel: Callable[[], bool] | None = None,
) -> Iterator[dict[str, Any]]:
    fn = _STREAMERS.get(str(cfg.get("provider")))
    if not fn:
        raise AIError(f"Unsupported AI provider: {cfg.get('provider')}", "error")
    return fn(cfg, messages, tools, cancel)


def _model_entry(mid: str, **kw: Any) -> dict[str, Any]:
    e = {"id": mid, "label": kw.pop("label", mid), "size": 0, "loaded": False, "context": 0}
    e.update(kw)
    return e


def list_models(cfg: dict[str, Any]) -> dict[str, Any]:
    prov = cfg.get("provider")
    base = (cfg.get("base") or "").rstrip("/")
    t = 6.0
    try:
        if prov == "ollama":
            hdrs = {"Authorization": f"Bearer {cfg['api_key']}"} if cfg.get("api_key") else {}
            d = _json_request("GET", f"{base}/api/tags", None, hdrs, t, "Ollama")
            models = [_model_entry(m["name"], size=int(m.get("size") or 0)) for m in d.get("models") or [] if m.get("name")]
            try:
                ps = _json_request("GET", f"{base}/api/ps", None, hdrs, t, "Ollama")
                loaded = {m.get("name"): int(m.get("context_length") or 0) for m in ps.get("models") or []}
                for m in models:
                    if m["id"] in loaded:
                        m["loaded"] = True
                        m["context"] = loaded[m["id"]]
            except AIError:
                pass
            return {"ok": True, "models": models}
        if prov == "openai_compat":
            hdrs = {"Authorization": f"Bearer {cfg['api_key']}"} if cfg.get("api_key") else {}
            if is_local_url(base):
                root = re.sub(r"/v1$", "", base)
                try:  # LM Studio's richer listing: loaded state + context lengths
                    d = _json_request("GET", f"{root}/api/v0/models", None, hdrs, t, "LM Studio")
                    rows = [m for m in d.get("data") or [] if m.get("type") in (None, "llm", "vlm")]
                    if rows:
                        return {"ok": True, "models": [
                            _model_entry(
                                m["id"], loaded=m.get("state") == "loaded",
                                context=int(m.get("loaded_context_length") or m.get("max_context_length") or 0),
                            ) for m in rows
                        ]}
                except AIError:
                    pass
            d = _json_request("GET", f"{base}/models", None, hdrs, t, cfg.get("label") or "The model server")
            return {"ok": True, "models": [_model_entry(m["id"]) for m in d.get("data") or [] if m.get("id")]}
        if prov == "anthropic":
            d = _json_request("GET", f"{(base or ANTHROPIC_BASE)}/v1/models?limit=100", None,
                              {"x-api-key": cfg.get("api_key") or "", "anthropic-version": "2023-06-01"}, t, "Anthropic")
            return {"ok": True, "models": [_model_entry(m["id"], label=m.get("display_name") or m["id"]) for m in d.get("data") or [] if m.get("id")]}
        if prov == "gemini":
            d = _json_request("GET", f"{(base or GEMINI_BASE)}/v1beta/models?pageSize=200", None,
                              {"x-goog-api-key": cfg.get("api_key") or ""}, t, "Gemini")
            out = []
            for m in d.get("models") or []:
                if "generateContent" in (m.get("supportedGenerationMethods") or []):
                    mid = str(m.get("name") or "").removeprefix("models/")
                    if mid:
                        out.append(_model_entry(mid, label=m.get("displayName") or mid, context=int(m.get("inputTokenLimit") or 0)))
            return {"ok": True, "models": out}
    except AIError as exc:
        return {"ok": False, "models": [], "error": str(exc), "code": exc.code}
    except Exception as exc:
        return {"ok": False, "models": [], "error": str(exc)[:300], "code": "error"}
    return {"ok": False, "models": [], "error": f"Unsupported provider: {prov}", "code": "error"}


def model_meta(cfg: dict[str, Any]) -> dict[str, Any]:
    """Model metadata from the server: {'context_length': int | None, 'parameter_size': str}."""
    prov = cfg.get("provider")
    model = cfg.get("model") or ""
    base = (cfg.get("base") or "").rstrip("/")
    out: dict[str, Any] = {"context_length": None, "parameter_size": ""}
    if not model:
        return out
    try:
        if prov == "ollama":
            d = _json_request("POST", f"{base}/api/show", {"model": model}, None, 6.0, "Ollama")
            det = d.get("details") or {}
            if det.get("parameter_size"):
                out["parameter_size"] = str(det["parameter_size"])
            info = d.get("model_info") or {}
            for k, v in info.items():
                if str(k).endswith(".context_length") and isinstance(v, (int, float)):
                    out["context_length"] = int(v)
                    break
            return out
        if prov == "openai_compat" and is_local_url(base):
            res = list_models(cfg)
            for m in res.get("models") or []:
                if m["id"] == model and m.get("context"):
                    out["context_length"] = int(m["context"])
                    break
            return out
        if prov == "gemini":
            res = list_models(cfg)
            for m in res.get("models") or []:
                if m["id"] == model and m.get("context"):
                    out["context_length"] = int(m["context"])
                    break
    except Exception:
        return out
    return out


def model_context_len(cfg: dict[str, Any]) -> int | None:
    """The context window the server will really use for this model, or None if unknown."""
    return model_meta(cfg).get("context_length")


def detect_local(timeout: float = 0.5) -> list[dict[str, Any]]:
    """Probe the usual local ports in parallel and report what is running."""

    def probe(p: dict[str, str]) -> dict[str, Any]:
        url = p["url"]
        entry = {**p, "running": False, "models": [], "loaded": []}
        try:
            if p["provider"] == "ollama":
                d = _json_request("GET", f"{url}/api/tags", None, None, timeout, p["label"])
                entry["models"] = [m["name"] for m in d.get("models") or [] if m.get("name")]
            else:
                d = _json_request("GET", f"{url}/models", None, None, timeout, p["label"])
                entry["models"] = [m["id"] for m in d.get("data") or [] if m.get("id")]
            entry["running"] = True
            if p["id"] == "lmstudio":
                try:
                    root = re.sub(r"/v1$", "", url)
                    rows = _json_request("GET", f"{root}/api/v0/models", None, None, timeout, p["label"]).get("data") or []
                    entry["loaded"] = [m["id"] for m in rows if m.get("state") == "loaded"]
                except Exception:
                    pass
        except Exception:
            pass
        return entry

    with ThreadPoolExecutor(max_workers=len(LOCAL_PRESETS)) as ex:
        return list(ex.map(probe, LOCAL_PRESETS))
