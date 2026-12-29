"""[Deprecated] Legacy Teller.io Bank Sync Engine for LifeLedger (use backend/plaid_sync.py).

Supports TWO user-configurable connection modes stored strictly locally in
DATA_DIR/teller_local.json (chmod 0600 on POSIX, NEVER synced or backed up):

- Mode A — Strict E2EE / Direct (Default, Zero-Knowledge):
  User supplies TELLER_APP_ID, TELLER_ENV, cert.pem path, and key.pem path.
  Desktop calls https://api.teller.io directly over mutual TLS (mTLS) + HTTP Basic Auth.
  life_ledger_server never sees tokens, certs, or plaintext transactions.

- Mode B — Easy Setup / Stateless Proxy (Optional, Zero-Storage on Server):
  Desktop sends user's Teller access_token via X-Teller-Access-Token header to
  {server_url}/api/teller-proxy/*. Server forwards over host mTLS without storing/logging.

Design note:
`TellerClient` is cleanly decoupled from SQLite so Phase 2 (Mobile PWA optional
proxy mode) can reuse the exact same API contract and normalization helpers.
"""

from __future__ import annotations

import base64
import datetime as dt
import http.client
import json
import os
import re
import sqlite3
import ssl
import stat
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from .db import DATA_DIR, get_conn
from .importer import apply_rules, parse_date_flex
from .locks import get_lock_info
from .sync_local import _read_raw_config as get_local_sync_config
from .transfer_matcher import LIABILITY_ACCOUNT_TYPES, match_transfers

TELLER_API_HOST = "api.teller.io"
TELLER_API_PORT = 443
VALID_REFRESH_HOURS = (0, 1, 4, 6, 12, 24)
_CFG_LOCK = threading.Lock()
_RESCHEDULE_EVENT = threading.Event()


def _cfg_path() -> Path:
    return DATA_DIR / "teller_local.json"


def _default_config() -> dict[str, Any]:
    return {
        "mode": "direct",  # "direct" (Mode A) | "proxy" (Mode B)
        "direct_app_id": "",
        "direct_env": "development",  # "development" | "production" | "sandbox"
        "direct_cert_path": "",
        "direct_key_path": "",
        "proxy_server_url": "",
        "refresh_hours": 6,  # 0 = Manual Only
        "sync_on_launch": True,
        "sync_balances": False,  # Opt-in live balance overwrite from Teller /balances
        "dedup_csv_overlap": True,  # Soft-skip probable CSV/manual duplicates on first bank sync
        "ui_mode": "basic",  # "basic" (simple guided list) | "advanced" (technical setup)
        "last_sync_at": "",
        "last_sync_status": "",
        "last_sync_error": "",
        "last_sync_summary": {},
        "sync_history": [],
        "pending_e2ee_push": False,
    }


def _write_raw_config(cfg: dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    p = _cfg_path()
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    try:
        os.chmod(tmp, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass
    tmp.replace(p)
    try:
        os.chmod(p, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def get_teller_config() -> dict[str, Any]:
    """Read local-only Teller settings (never synced to server)."""
    with _CFG_LOCK:
        p = _cfg_path()
        base = _default_config()
        if p.is_file():
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    base.update(raw)
            except Exception:
                pass
        # Always enforce safe defaults
        if base.get("mode") not in ("direct", "proxy"):
            base["mode"] = "direct"
        if base.get("direct_env") not in ("sandbox", "development", "production"):
            base["direct_env"] = "development"
        try:
            rh = int(base.get("refresh_hours", 6))
            base["refresh_hours"] = rh if rh in VALID_REFRESH_HOURS else 6
        except (TypeError, ValueError):
            base["refresh_hours"] = 6
        base["sync_on_launch"] = bool(base.get("sync_on_launch", True))
        base["sync_balances"] = bool(base.get("sync_balances", False))
        base["dedup_csv_overlap"] = bool(base.get("dedup_csv_overlap", True))
        if not isinstance(base.get("sync_history"), list):
            base["sync_history"] = []
        if base.get("ui_mode") not in ("basic", "advanced"):
            base["ui_mode"] = "basic"
        return base


def update_teller_config(patch: dict[str, Any]) -> dict[str, Any]:
    """Save local-only Teller settings and wake scheduler to pick up new interval."""
    with _CFG_LOCK:
        cur = _default_config()
        p = _cfg_path()
        if p.is_file():
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    cur.update(raw)
            except Exception:
                pass
        if "mode" in patch and patch["mode"] in ("direct", "proxy"):
            cur["mode"] = str(patch["mode"])
        for k in ("direct_app_id", "direct_cert_path", "direct_key_path", "proxy_server_url"):
            if k in patch:
                cur[k] = str(patch[k] or "").strip()
        if "direct_env" in patch and str(patch["direct_env"]).lower() in ("sandbox", "development", "production"):
            cur["direct_env"] = str(patch["direct_env"]).lower()
        if "refresh_hours" in patch:
            try:
                rh = int(patch["refresh_hours"])
                cur["refresh_hours"] = rh if rh in VALID_REFRESH_HOURS else 6
            except (TypeError, ValueError):
                pass
        if "sync_on_launch" in patch:
            cur["sync_on_launch"] = bool(patch["sync_on_launch"])
        if "sync_balances" in patch:
            cur["sync_balances"] = bool(patch["sync_balances"])
        if "dedup_csv_overlap" in patch:
            cur["dedup_csv_overlap"] = bool(patch["dedup_csv_overlap"])
        if "ui_mode" in patch and patch["ui_mode"] in ("basic", "advanced"):
            cur["ui_mode"] = str(patch["ui_mode"])
        if "pending_e2ee_push" in patch:
            cur["pending_e2ee_push"] = bool(patch["pending_e2ee_push"])
        _write_raw_config(cur)
    _RESCHEDULE_EVENT.set()
    return cur


def _record_sync_meta(status: str, error: str = "", summary: dict[str, Any] | None = None, dirty_push: bool = False) -> None:
    with _CFG_LOCK:
        cur = _default_config()
        p = _cfg_path()
        if p.is_file():
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    cur.update(raw)
            except Exception:
                pass
        cur["last_sync_at"] = dt.datetime.now().isoformat(timespec="seconds")
        cur["last_sync_status"] = status
        cur["last_sync_error"] = error
        if summary is not None:
            cur["last_sync_summary"] = summary
            hist = cur.get("sync_history")
            if not isinstance(hist, list):
                hist = []
            hist.insert(0, {
                "at": cur["last_sync_at"],
                "mode": cur.get("mode", "direct"),
                "status": status,
                "imported": int(summary.get("imported") or 0),
                "updated": int(summary.get("updated") or 0),
                "skipped": int(summary.get("skipped") or 0),
                "skipped_csv_overlaps": int(summary.get("skipped_csv_overlaps") or 0),
                "matched_transfers": int(summary.get("matched_transfers") or 0),
                "errors": int(summary.get("errors") or 0),
            })
            cur["sync_history"] = hist[:30]
        if dirty_push:
            cur["pending_e2ee_push"] = True
        _write_raw_config(cur)


def get_reschedule_event() -> threading.Event:
    return _RESCHEDULE_EVENT


def _resolve_proxy_base_url(cfg: dict[str, Any]) -> str:
    explicit = (cfg.get("proxy_server_url") or "").strip().rstrip("/")
    raw = explicit
    if not raw:
        sc = get_local_sync_config()
        raw = (sc.get("server_url") or "").strip().rstrip("/")
    # Guard against accidentally pasting the mobile PWA URL (e.g. https://sync.example.com/m/)
    low = raw.lower()
    if low.endswith("/m"):
        raw = raw[:-2].rstrip("/")
    return raw


def get_public_teller_status(conn: sqlite3.Connection) -> dict[str, Any]:
    """Return Teller configuration + enrollment summary safe for UI (zero tokens leaked)."""
    cfg = get_teller_config()
    cert_ok = bool(cfg["direct_cert_path"] and Path(cfg["direct_cert_path"]).is_file())
    key_ok = bool(cfg["direct_key_path"] and Path(cfg["direct_key_path"]).is_file())
    proxy_base = _resolve_proxy_base_url(cfg)
    enr_cnt = int(conn.execute("SELECT COUNT(*) FROM teller_enrollments").fetchone()[0])
    acc_cnt = int(conn.execute("SELECT COUNT(*) FROM teller_accounts WHERE sync_enabled = 1 AND local_account_id IS NOT NULL").fetchone()[0])
    return {
        **cfg,
        "direct_cert_exists": cert_ok,
        "direct_key_exists": key_ok,
        "direct_ready": bool(cfg["direct_app_id"] and cert_ok and key_ok),
        "resolved_proxy_url": proxy_base,
        "proxy_ready": bool(proxy_base),
        "enrollment_count": enr_cnt,
        "enabled_account_count": acc_cnt,
    }


class TellerError(Exception):
    """Structured Teller API error distinguishing auth/relink from network errors."""

    def __init__(self, message: str, status: int = 0, code: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.needs_relink = status in (401, 403) or code in (
            "enrollment.disconnected",
            "enrollment.disconnected.user_action.mfa_required",
            "enrollment.disconnected.user_action.credentials_updated",
            "enrollment.disconnected.user_action.account_locked",
        ) or "disconnected" in code.lower() or "mfa" in code.lower()


class TellerClient:
    """Clean, reusable Teller.io REST client supporting Mode A (Direct mTLS) & Mode B (Proxy)."""

    def __init__(
        self,
        cfg: dict[str, Any] | None = None,
        *,
        _override_host: str | None = None,
        _override_port: int | None = None,
        _ssl_ctx: ssl.SSLContext | None = None,
    ) -> None:
        self.cfg = cfg if cfg is not None else get_teller_config()
        self.mode = self.cfg.get("mode", "direct")
        self._override_host = _override_host
        self._override_port = _override_port
        self._ssl_ctx = _ssl_ctx

    def _request(self, method: str, path: str, access_token: str, params: dict[str, Any] | None = None) -> Any:
        qs = urllib.parse.urlencode({k: v for k, v in (params or {}).items() if v is not None and v != ""})
        full_path = f"{path}?{qs}" if qs else path

        if self.mode == "proxy":
            return self._request_proxy(method, full_path, access_token)
        return self._request_direct(method, full_path, access_token)

    def _request_direct(self, method: str, full_path: str, access_token: str) -> Any:
        cert_path = str(self.cfg.get("direct_cert_path") or "").strip()
        key_path = str(self.cfg.get("direct_key_path") or "").strip()
        if self._ssl_ctx is None:
            if not cert_path or not Path(cert_path).is_file():
                raise TellerError("cert.pem path is missing or file not found (Mode A Direct).", 400, "config_missing")
            if not key_path or not Path(key_path).is_file():
                raise TellerError("key.pem path is missing or file not found (Mode A Direct).", 400, "config_missing")
            ctx = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            try:
                ctx.load_cert_chain(certfile=cert_path, keyfile=key_path)
            except Exception as exc:
                raise TellerError(f"Could not load mTLS certificate/key: {exc}", 400, "cert_invalid") from exc
        else:
            ctx = self._ssl_ctx

        auth_hdr = "Basic " + base64.b64encode(f"{access_token}:".encode("utf-8")).decode("ascii")
        host = self._override_host or TELLER_API_HOST
        port = self._override_port or TELLER_API_PORT
        conn = http.client.HTTPSConnection(host, port, timeout=25, context=ctx)
        try:
            conn.request(
                method.upper(),
                full_path,
                headers={
                    "Authorization": auth_hdr,
                    "Accept": "application/json",
                    "User-Agent": "LifeLedger-Desktop/5.0",
                },
            )
            resp = conn.getresponse()
            raw = resp.read()
            return self._parse_response(resp.status, raw)
        except TellerError:
            raise
        except ssl.SSLError as exc:
            raise TellerError(f"mTLS handshake failed with Teller.io: {exc}", 502, "tls_error") from exc
        except OSError as exc:
            raise TellerError(f"Network error reaching Teller.io: {exc}", 504, "network_error") from exc
        finally:
            try:
                conn.close()
            except Exception:
                pass

    def _request_proxy(self, method: str, full_path: str, access_token: str) -> Any:
        base_url = _resolve_proxy_base_url(self.cfg)
        if not base_url:
            raise TellerError("Proxy Server URL is not configured (set it in Mode B or connect Sync Server).", 400, "config_missing")
        url = f"{base_url}/api/teller-proxy{full_path}"
        headers = {
            "Accept": "application/json",
            "X-Teller-Access-Token": access_token,
            "User-Agent": "LifeLedger-Desktop/8.0",
        }
        sc = get_local_sync_config()
        from urllib.parse import urlparse as _up
        sc_orig = _up(str(sc.get("server_url") or "")).netloc.lower()
        px_p = _up(base_url)
        px_orig = px_p.netloc.lower()
        if px_p.scheme.lower() != "https" and (px_p.hostname or "").lower() not in ("127.0.0.1", "localhost", "::1"):
            raise TellerError("Proxy Server URL must use HTTPS (except localhost).", 400, "insecure_proxy")
        if sc.get("token") and sc_orig and px_orig == sc_orig:
            headers["Authorization"] = f"Bearer {sc['token']}"
        elif sc.get("token") and sc_orig and px_orig != sc_orig:
            raise TellerError("Refusing to forward credentials to a different proxy origin.", 403, "origin_mismatch")
        req = urllib.request.Request(url, method=method.upper(), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return self._parse_response(resp.status, resp.read())
        except urllib.error.HTTPError as err:
            raw = err.read() if hasattr(err, "read") else b""
            if err.code == 401 and not sc.get("token"):
                raise TellerError("Sign in to your Online Account (Settings → Online Account) before using Easy Proxy Bank Sync.", 401, "auth_required") from err
            return self._parse_response(err.code, raw)
        except OSError as exc:
            raise TellerError(f"Could not reach Stateless Proxy at {base_url}: {exc}", 504, "proxy_unreachable") from exc

    @staticmethod
    def _parse_response(status: int, raw: bytes) -> Any:
        text = raw.decode("utf-8", errors="replace") if raw else ""
        data: Any = None
        if text:
            try:
                data = json.loads(text)
            except Exception:
                data = {"raw": text[:200]}
        if 200 <= status < 300:
            return data if data is not None else {}
        err_obj = (data or {}).get("error") if isinstance(data, dict) else None
        if isinstance(err_obj, dict):
            code = str(err_obj.get("code") or "")
            msg = str(err_obj.get("message") or f"Teller API HTTP {status}")
        elif isinstance(err_obj, str):
            code = ""
            msg = err_obj
        else:
            code = ""
            msg = f"Teller API HTTP {status}"
        raise TellerError(msg, status=status, code=code)

    def fetch_proxy_config(self) -> dict[str, Any]:
        base_url = _resolve_proxy_base_url(self.cfg)
        if not base_url:
            return {"enabled": False, "error": "No Sync Server URL configured yet. Save your server URL in Settings → Online Account (or Advanced Setup → Mode B)."}
        url = f"{base_url}/api/teller-proxy/config"
        headers = {
            "Accept": "application/json",
            "User-Agent": "LifeLedger-Desktop/5.8.1",
        }
        sc = get_local_sync_config()
        if sc.get("token"):
            headers["Authorization"] = f"Bearer {sc['token']}"
        req = urllib.request.Request(url, method="GET", headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            raw = ""
            try:
                raw = err.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            detail = ""
            if raw:
                try:
                    j = json.loads(raw)
                    detail = str(j.get("error") or "")
                except Exception:
                    detail = raw.strip()[:140]
            if err.code == 404:
                return {"enabled": False, "status": 404, "error": f"Server at {base_url} returned HTTP 404 (update LifeLedger Sync Server to v3.0+ to enable Teller proxy)."}
            if err.code == 403:
                return {"enabled": False, "status": 403, "error": f"HTTP 403 blocked reaching {url}{f' — {detail}' if detail else ' (check Cloudflare Bot Fight Mode / WAF or server access)'}."}
            return {"enabled": False, "status": err.code, "error": f"HTTP {err.code} from {base_url}/api/teller-proxy/config{f': {detail}' if detail else ''}"}
        except Exception as exc:
            return {"enabled": False, "error": f"Could not reach proxy config at {base_url}: {exc}"}

    def list_accounts(self, access_token: str) -> list[dict[str, Any]]:
        res = self._request("GET", "/accounts", access_token)
        return res if isinstance(res, list) else []

    def fetch_transactions(self, access_token: str, account_id: str, count: int = 250) -> list[dict[str, Any]]:
        res = self._request("GET", f"/accounts/{account_id}/transactions", access_token, {"count": count})
        return res if isinstance(res, list) else []

    def fetch_balances(self, access_token: str, account_id: str) -> dict[str, Any]:
        res = self._request("GET", f"/accounts/{account_id}/balances", access_token)
        return res if isinstance(res, dict) else {}


def test_connection() -> dict[str, Any]:
    cfg = get_teller_config()
    client = TellerClient(cfg)
    if cfg["mode"] == "proxy":
        info = client.fetch_proxy_config()
        if not info.get("enabled"):
            return {"ok": False, "mode": "proxy", "error": info.get("error") or info.get("reason") or "Stateless Teller proxy is not enabled on this server (missing TELLER_APP_ID / TELLER_CERT_PATH / TELLER_KEY_PATH in server .env).", "info": info}
        return {"ok": True, "mode": "proxy", "app_id": info.get("app_id"), "env": info.get("env"), "require_auth": info.get("require_auth"), "message": "Stateless proxy is reachable and ready!"}

    app_id = cfg.get("direct_app_id") or ""
    cp = cfg.get("direct_cert_path") or ""
    kp = cfg.get("direct_key_path") or ""
    if not app_id:
        return {"ok": False, "mode": "direct", "error": "TELLER_APP_ID is required."}
    if not cp or not Path(cp).is_file():
        return {"ok": False, "mode": "direct", "error": f"Certificate file not found: {cp or '(empty)'}"}
    if not kp or not Path(kp).is_file():
        return {"ok": False, "mode": "direct", "error": f"Private key file not found: {kp or '(empty)'}"}
    try:
        ctx = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
        ctx.load_cert_chain(certfile=cp, keyfile=kp)
    except Exception as exc:
        return {"ok": False, "mode": "direct", "error": f"Invalid cert.pem / key.pem pair: {exc}"}
    return {"ok": True, "mode": "direct", "app_id": app_id, "env": cfg.get("direct_env"), "message": "mTLS certificate & private key loaded cleanly!"}


def _map_teller_local_type(t_type: str, t_subtype: str) -> str:
    tt = (t_type or "").lower()
    st = (t_subtype or "").lower()
    if tt == "credit":
        return "credit_card"
    if "saving" in st or "money_market" in st:
        return "savings"
    return "checking"


def create_enrollment(
    conn: sqlite3.Connection,
    access_token: str,
    institution_name: str = "",
    teller_enrollment_id: str = "",
    *,
    client: TellerClient | None = None,
) -> dict[str, Any]:
    """Save a new Teller enrollment locally, fetch /accounts, and store discovered accounts."""
    tok = (access_token or "").strip()
    if not tok:
        raise TellerError("Teller access_token is required.", 400, "missing_token")

    cl = client or TellerClient()
    accounts = cl.list_accounts(tok)

    inst = (institution_name or "").strip()
    if not inst and accounts:
        inst = str(((accounts[0].get("institution") or {}).get("name")) or "Connected Bank")
    if not inst:
        inst = "Connected Bank"

    cur = conn.execute(
        """INSERT INTO teller_enrollments (institution_name, access_token, enrollment_id, status, last_error)
           VALUES (?, ?, ?, 'active', '')""",
        (inst, tok, (teller_enrollment_id or "").strip()),
    )
    enr_id = int(cur.lastrowid)

    created_accounts: list[dict[str, Any]] = []
    for acc in accounts:
        tid = str(acc.get("id") or "").strip()
        if not tid:
            continue
        name = str(acc.get("name") or "Account").strip()
        atype = str(acc.get("type") or "").strip().lower()
        subtype = str(acc.get("subtype") or "").strip().lower()
        last_four = str(acc.get("last_four") or "").strip()[-4:]
        conn.execute(
            """INSERT INTO teller_accounts (enrollment_id, teller_account_id, name, type, subtype, last_four, sync_enabled)
               VALUES (?, ?, ?, ?, ?, ?, 1)
               ON CONFLICT(teller_account_id) DO UPDATE SET
                 enrollment_id = excluded.enrollment_id,
                 name = excluded.name,
                 type = excluded.type,
                 subtype = excluded.subtype,
                 last_four = excluded.last_four""",
            (enr_id, tid, name, atype, subtype, last_four),
        )
        row = conn.execute("SELECT * FROM teller_accounts WHERE teller_account_id = ?", (tid,)).fetchone()
        if row:
            created_accounts.append(dict(row))

    conn.commit()
    return {
        "ok": True,
        "enrollment_id": enr_id,
        "institution_name": inst,
        "accounts": created_accounts,
    }


def list_enrollments(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """List enrollments and nested accounts (NEVER returns raw access_token to UI)."""
    enrs = conn.execute(
        "SELECT id, institution_name, enrollment_id, status, last_error, created_at FROM teller_enrollments ORDER BY id DESC"
    ).fetchall()
    out: list[dict[str, Any]] = []
    for e in enrs:
        d = dict(e)
        d["has_token"] = True
        accs = conn.execute(
            """SELECT ta.*, a.name AS local_account_name, a.type AS local_account_type, a.balance AS local_balance
               FROM teller_accounts ta
               LEFT JOIN accounts a ON ta.local_account_id = a.id
               WHERE ta.enrollment_id = ?
               ORDER BY ta.id ASC""",
            (d["id"],),
        ).fetchall()
        d["accounts"] = [dict(a) for a in accs]
        out.append(d)
    return out


def update_teller_account(conn: sqlite3.Connection, ta_id: int, patch: dict[str, Any]) -> dict[str, Any]:
    row = conn.execute(
        """SELECT ta.*, te.institution_name
           FROM teller_accounts ta
           JOIN teller_enrollments te ON ta.enrollment_id = te.id
           WHERE ta.id = ?""",
        (int(ta_id),),
    ).fetchone()
    if not row:
        return {"ok": False, "error": "Teller account not found."}

    local_id = row["local_account_id"]
    if patch.get("create_local"):
        ltype = _map_teller_local_type(row["type"], row["subtype"])
        display_name = row["name"]
        if row["last_four"]:
            display_name = f"{row['name']} ({row['last_four']})"
        cur = conn.execute(
            """INSERT INTO accounts (name, institution, type, balance, mask, notes, is_active, is_demo)
               VALUES (?, ?, ?, 0, ?, 'Auto-created for Teller bank sync', 1, 0)""",
            (display_name, row["institution_name"], ltype, row["last_four"]),
        )
        local_id = int(cur.lastrowid)
    elif "local_account_id" in patch:
        raw_lid = patch.get("local_account_id")
        local_id = int(raw_lid) if raw_lid not in (None, "", 0, "0") else None

    sync_en = int(row["sync_enabled"])
    if "sync_enabled" in patch:
        sync_en = 1 if patch["sync_enabled"] else 0

    conn.execute(
        "UPDATE teller_accounts SET local_account_id = ?, sync_enabled = ? WHERE id = ?",
        (local_id, sync_en, int(ta_id)),
    )
    conn.commit()
    updated = conn.execute(
        """SELECT ta.*, a.name AS local_account_name, a.type AS local_account_type
           FROM teller_accounts ta
           LEFT JOIN accounts a ON ta.local_account_id = a.id
           WHERE ta.id = ?""",
        (int(ta_id),),
    ).fetchone()
    return {"ok": True, "account": dict(updated) if updated else None}


def update_enrollment(
    conn: sqlite3.Connection,
    enrollment_id: int,
    patch: dict[str, Any],
    *,
    client: TellerClient | None = None,
) -> dict[str, Any]:
    """Edit bank display name and/or replace access_token (relink) while preserving mappings & history."""
    eid = int(enrollment_id)
    row = conn.execute("SELECT * FROM teller_enrollments WHERE id = ?", (eid,)).fetchone()
    if not row:
        return {"ok": False, "error": "Enrollment not found."}

    new_name = str(patch.get("institution_name") if "institution_name" in patch else row["institution_name"]).strip() or row["institution_name"]
    new_tok = str(patch.get("access_token") or "").strip()
    refreshed_accounts = 0

    if new_tok:
        cl = client or TellerClient()
        accounts = cl.list_accounts(new_tok)
        conn.execute(
            "UPDATE teller_enrollments SET institution_name = ?, access_token = ?, status = 'active', last_error = '' WHERE id = ?",
            (new_name, new_tok, eid),
        )
        for acc in accounts:
            tid = str(acc.get("id") or "").strip()
            if not tid:
                continue
            name = str(acc.get("name") or "Account").strip()
            atype = str(acc.get("type") or "").strip().lower()
            subtype = str(acc.get("subtype") or "").strip().lower()
            last_four = str(acc.get("last_four") or "").strip()[-4:]
            conn.execute(
                """INSERT INTO teller_accounts (enrollment_id, teller_account_id, name, type, subtype, last_four, sync_enabled)
                   VALUES (?, ?, ?, ?, ?, ?, 1)
                   ON CONFLICT(teller_account_id) DO UPDATE SET
                     enrollment_id = excluded.enrollment_id,
                     name = excluded.name,
                     type = excluded.type,
                     subtype = excluded.subtype,
                     last_four = excluded.last_four""",
                (eid, tid, name, atype, subtype, last_four),
            )
            refreshed_accounts += 1
    else:
        conn.execute("UPDATE teller_enrollments SET institution_name = ? WHERE id = ?", (new_name, eid))

    conn.commit()
    return {
        "ok": True,
        "enrollment_id": eid,
        "institution_name": new_name,
        "relinked": bool(new_tok),
        "refreshed_accounts": refreshed_accounts,
    }


def create_missing_local_accounts(conn: sqlite3.Connection, enrollment_id: int) -> dict[str, Any]:
    """One-click helper: auto-create matching local LifeLedger accounts for all unmapped Teller accounts."""
    eid = int(enrollment_id)
    enr = conn.execute("SELECT id, institution_name FROM teller_enrollments WHERE id = ?", (eid,)).fetchone()
    if not enr:
        return {"ok": False, "error": "Enrollment not found."}
    unmapped = conn.execute(
        "SELECT * FROM teller_accounts WHERE enrollment_id = ? AND local_account_id IS NULL ORDER BY id ASC",
        (eid,),
    ).fetchall()
    created: list[dict[str, Any]] = []
    for row in unmapped:
        ltype = _map_teller_local_type(row["type"], row["subtype"])
        display_name = row["name"]
        if row["last_four"]:
            display_name = f"{row['name']} ({row['last_four']})"
        cur = conn.execute(
            """INSERT INTO accounts (name, institution, type, balance, mask, notes, is_active, is_demo)
               VALUES (?, ?, ?, 0, ?, 'Auto-created for Teller bank sync', 1, 0)""",
            (display_name, enr["institution_name"], ltype, row["last_four"]),
        )
        lid = int(cur.lastrowid)
        conn.execute("UPDATE teller_accounts SET local_account_id = ?, sync_enabled = 1 WHERE id = ?", (lid, int(row["id"])))
        created.append({"teller_account_id": int(row["id"]), "local_account_id": lid, "name": display_name, "type": ltype})
    conn.commit()
    return {"ok": True, "created_count": len(created), "created": created}


def delete_enrollment(conn: sqlite3.Connection, enrollment_id: int) -> dict[str, Any]:
    """Remove enrollment & linked account mappings (historical transactions remain intact)."""
    row = conn.execute("SELECT id, institution_name FROM teller_enrollments WHERE id = ?", (int(enrollment_id),)).fetchone()
    if not row:
        return {"ok": False, "error": "Enrollment not found."}
    conn.execute("DELETE FROM teller_accounts WHERE enrollment_id = ?", (int(enrollment_id),))
    conn.execute("DELETE FROM teller_enrollments WHERE id = ?", (int(enrollment_id),))
    conn.commit()
    return {"ok": True, "deleted_id": int(enrollment_id), "institution_name": row["institution_name"]}


def normalize_teller_transaction(raw_tx: dict[str, Any], teller_acc_type: str, rules: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Convert one Teller transaction JSON object into LifeLedger schema fields."""
    ext_id = str(raw_tx.get("id") or "").strip()
    if not ext_id:
        return None
    date = parse_date_flex(str(raw_tx.get("date") or ""))
    if not date:
        date = dt.date.today().isoformat()
    try:
        signed_raw = float(raw_tx.get("amount") or 0.0)
    except (TypeError, ValueError):
        return None
    amount = round(abs(signed_raw), 2)
    raw_status = str(raw_tx.get("status") or "posted").strip().lower()
    status = "pending" if raw_status == "pending" else "posted"

    desc = str(raw_tx.get("description") or "Bank transaction").strip()
    details = raw_tx.get("details") if isinstance(raw_tx.get("details"), dict) else {}
    counterparty = details.get("counterparty") if isinstance(details.get("counterparty"), dict) else {}
    merchant = str(counterparty.get("name") or desc).strip()
    fallback_cat = str(details.get("category") or "").strip().replace("_", " ").title()
    t_type_hint = str(raw_tx.get("type") or "").lower()

    is_credit = str(teller_acc_type or "").lower() == "credit"
    if is_credit:
        # Teller credit cards: positive = charge (expense), negative = payment/credit
        if signed_raw < 0:
            default_type = "payment" if "pay" in desc.lower() or "pay" in t_type_hint else "refund"
        else:
            default_type = "expense"
    else:
        # Teller depository (checking/savings): negative = outflow, positive = inflow
        default_type = "income" if signed_raw > 0 else "expense"

    cat, tx_type, is_ded = apply_rules(f"{merchant} {desc}", rules, fallback_cat or "Other", default_type)
    # Preserve credit-card payment classification so transfer matcher catches it cleanly
    if is_credit and signed_raw < 0 and ("pay" in desc.lower() or "autopay" in desc.lower() or "thank you" in desc.lower()):
        tx_type = "payment"

    return {
        "external_id": ext_id,
        "date": date,
        "description": desc,
        "merchant": merchant,
        "category": cat or "Other",
        "type": tx_type,
        "amount": amount,
        "status": status,
        "is_tax_deductible": 1 if is_ded else 0,
    }


def _dev_allow_overwrite_manual_teller(conn: sqlite3.Connection) -> bool:
    try:
        r = conn.execute("SELECT value FROM settings WHERE key = 'dev_sync_allow_overwrite_manual'").fetchone()
        return bool(r and str(r[0] or "").strip().lower() in ("true", "1", "yes", "on"))
    except Exception:
        return False


def _apply_local_tx_delta(conn: sqlite3.Connection, local_account_id: int, tx_type: str, amount: float, sign: int = 1, *, allow_overwrite: bool = False) -> bool:
    acc = conn.execute("SELECT type, balance, COALESCE(balance_locked, 0) AS balance_locked FROM accounts WHERE id = ?", (local_account_id,)).fetchone()
    if not acc:
        return False
    if not allow_overwrite and (int(acc["balance_locked"] or 0) == 1 or get_lock_info(conn, "accounts", local_account_id)):
        return False
    is_debt = str(acc["type"] or "").lower() in LIABILITY_ACCOUNT_TYPES
    bal = float(acc["balance"] or 0.0)
    if tx_type in ("income", "deposit", "refund"):
        delta = -amount if is_debt else amount
    elif tx_type == "payment":
        delta = -amount if is_debt else -amount
    else:  # expense
        delta = amount if is_debt else -amount
    conn.execute("UPDATE accounts SET balance = ? WHERE id = ?", (round(bal + sign * delta, 2), local_account_id))
    return True


def _desc_tokens(text: str) -> set[str]:
    stop = {"the", "and", "for", "pos", "debit", "credit", "card", "purchase", "payment", "ach", "online", "inc", "llc", "com", "www"}
    return {t for t in re.findall(r"[a-z0-9]{3,}", (text or "").lower()) if t not in stop}


def _has_probable_csv_dup(conn: sqlite3.Connection, local_id: int, norm: dict[str, Any]) -> bool:
    """Detect probable overlapping manual/CSV transaction when transitioning to Teller sync."""
    try:
        d_new = dt.date.fromisoformat(str(norm["date"])[:10])
    except Exception:
        return False
    d_lo = (d_new - dt.timedelta(days=2)).isoformat()
    d_hi = (d_new + dt.timedelta(days=2)).isoformat()
    rows = conn.execute(
        """SELECT date, description, merchant, type, amount
           FROM transactions
           WHERE account_id = ?
             AND COALESCE(source, '') != 'teller'
             AND (external_id IS NULL OR external_id = '')
             AND type = ?
             AND ABS(ABS(amount) - ?) < 0.005
             AND date BETWEEN ? AND ?""",
        (local_id, norm["type"], float(norm["amount"]), d_lo, d_hi),
    ).fetchall()
    if not rows:
        return False
    toks_new = _desc_tokens(f"{norm.get('description') or ''} {norm.get('merchant') or ''}")
    for r in rows:
        if r["date"] == norm["date"]:
            return True  # Exact same account + date + type + cent amount
        toks_old = _desc_tokens(f"{r['description'] or ''} {r['merchant'] or ''}")
        if toks_new and toks_old and (toks_new & toks_old):
            return True  # Within ±2 days with matching merchant/description keyword
    return False


def sync_all_enabled(
    conn: sqlite3.Connection,
    *,
    force: bool = False,
    enrollment_id: int | None = None,
    teller_account_row_id: int | None = None,
    refresh_balances: bool | None = None,
    client: TellerClient | None = None,
    count: int = 250,
) -> dict[str, Any]:
    """Pull transactions for all enabled mapped Teller accounts, dedup, update pending->posted, and match transfers."""
    cfg = get_teller_config()
    if not force:
        rh = int(cfg.get("refresh_hours", 6))
        if rh == 0:
            return {"ok": True, "skipped": True, "reason": "manual_only"}

    where = ["ta.sync_enabled = 1", "ta.local_account_id IS NOT NULL"]
    params: list[Any] = []
    if enrollment_id is not None:
        where.append("ta.enrollment_id = ?")
        params.append(int(enrollment_id))
    if teller_account_row_id is not None:
        where.append("ta.id = ?")
        params.append(int(teller_account_row_id))

    targets = conn.execute(
        f"""SELECT ta.*, te.access_token, te.institution_name
            FROM teller_accounts ta
            JOIN teller_enrollments te ON ta.enrollment_id = te.id
            WHERE {' AND '.join(where)}
            ORDER BY ta.id ASC""",
        tuple(params),
    ).fetchall()

    if not targets:
        return {"ok": True, "skipped": not force, "imported": 0, "updated": 0, "matched_transfers": 0, "message": "No enabled mapped Teller accounts."}

    cl = client or TellerClient(cfg)
    rules = [dict(r) for r in conn.execute("SELECT * FROM category_rules ORDER BY priority DESC, id ASC").fetchall()]

    total_imported = 0
    total_updated = 0
    total_skipped = 0
    total_csv_overlaps = 0
    total_protected_skipped = 0
    total_bal_locked_skipped = 0
    allow_overwrite = _dev_allow_overwrite_manual_teller(conn)
    touched_ids: list[int] = []
    account_results: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    now_iso = dt.datetime.now().isoformat(timespec="seconds")

    for t in targets:
        ta_id = int(t["id"])
        enr_id = int(t["enrollment_id"])
        local_id = int(t["local_account_id"])
        tok = str(t["access_token"])
        t_acc_id = str(t["teller_account_id"])
        acc_imported = 0
        acc_updated = 0
        acc_skipped = 0
        acc_csv_overlaps = 0
        check_csv = bool(cfg.get("dedup_csv_overlap", True))

        try:
            raw_txs = cl.fetch_transactions(tok, t_acc_id, count=count)
            for raw_tx in raw_txs:
                norm = normalize_teller_transaction(raw_tx, t["type"], rules)
                if not norm:
                    continue
                existing = conn.execute(
                    """SELECT id, date, amount, status, description, merchant, type, COALESCE(manual_override, 0) AS manual_override
                       FROM transactions
                       WHERE account_id = ? AND external_id = ?""",
                    (local_id, norm["external_id"]),
                ).fetchone()
                if existing:
                    if not allow_overwrite and (int(existing["manual_override"] or 0) == 1 or get_lock_info(conn, "transactions", int(existing["id"]), lock_date=str(existing["date"] or ""))):
                        total_protected_skipped += 1
                        acc_skipped += 1
                        continue
                    ex_status = str(existing["status"] or "").lower()
                    changed = (
                        (ex_status == "pending" and norm["status"] == "posted")
                        or existing["date"] != norm["date"]
                        or abs(float(existing["amount"] or 0) - norm["amount"]) >= 0.005
                        or existing["description"] != norm["description"]
                    )
                    if changed and ex_status == "pending":
                        # Update pending -> posted (or pending amount/date refresh) in place
                        _apply_local_tx_delta(conn, local_id, existing["type"], float(existing["amount"] or 0), sign=-1, allow_overwrite=allow_overwrite)
                        conn.execute(
                            """UPDATE transactions
                               SET date = ?, description = ?, merchant = ?, category = ?,
                                   type = ?, amount = ?, status = ?
                               WHERE id = ?""",
                            (
                                norm["date"],
                                norm["description"],
                                norm["merchant"],
                                norm["category"],
                                norm["type"],
                                norm["amount"],
                                norm["status"],
                                int(existing["id"]),
                            ),
                        )
                        _apply_local_tx_delta(conn, local_id, norm["type"], norm["amount"], sign=+1, allow_overwrite=allow_overwrite)
                        touched_ids.append(int(existing["id"]))
                        acc_updated += 1
                    else:
                        acc_skipped += 1
                elif check_csv and _has_probable_csv_dup(conn, local_id, norm):
                    acc_csv_overlaps += 1
                    acc_skipped += 1
                else:
                    cur = conn.execute(
                        """INSERT INTO transactions (
                               date, account_id, description, merchant, category, type,
                               amount, source, status, is_tax_deductible, external_id,
                               is_transfer, is_demo
                           ) VALUES (?, ?, ?, ?, ?, ?, ?, 'teller', ?, ?, ?, 0, 0)""",
                        (
                            norm["date"],
                            local_id,
                            norm["description"],
                            norm["merchant"],
                            norm["category"],
                            norm["type"],
                            norm["amount"],
                            norm["status"],
                            norm["is_tax_deductible"],
                            norm["external_id"],
                        ),
                    )
                    if cur.lastrowid:
                        touched_ids.append(int(cur.lastrowid))
                    _apply_local_tx_delta(conn, local_id, norm["type"], norm["amount"], sign=+1, allow_overwrite=allow_overwrite)
                    acc_imported += 1

            conn.execute("UPDATE teller_accounts SET last_synced_at = ? WHERE id = ?", (now_iso, ta_id))
            conn.execute("UPDATE teller_enrollments SET status = 'active', last_error = '' WHERE id = ?", (enr_id,))
            do_bal = bool(cfg.get("sync_balances", False)) if refresh_balances is None else bool(refresh_balances)
            bal_updated = False
            if do_bal:
                try:
                    acc_lock_row = conn.execute("SELECT COALESCE(balance_locked, 0) AS balance_locked FROM accounts WHERE id = ?", (local_id,)).fetchone()
                    is_bal_locked = bool(acc_lock_row and (int(acc_lock_row["balance_locked"] or 0) == 1 or get_lock_info(conn, "accounts", local_id)))
                    if is_bal_locked and not allow_overwrite:
                        total_bal_locked_skipped += 1
                    else:
                        bdata = cl.fetch_balances(tok, t_acc_id)
                        raw_bal = bdata.get("ledger") if bdata.get("ledger") is not None else bdata.get("available")
                        if raw_bal is not None and str(raw_bal).strip() != "":
                            bval = round(float(raw_bal), 2)
                            # Credit cards store debt as positive balance in LifeLedger
                            if str(t["type"] or "").lower() == "credit":
                                bval = abs(bval)
                            conn.execute("UPDATE accounts SET balance = ? WHERE id = ?", (bval, local_id))
                            bal_updated = True
                except Exception:
                    pass
            conn.commit()
            total_imported += acc_imported
            total_updated += acc_updated
            total_skipped += acc_skipped
            total_csv_overlaps += acc_csv_overlaps
            account_results.append({
                "teller_account_id": ta_id,
                "name": t["name"],
                "local_account_id": local_id,
                "imported": acc_imported,
                "updated": acc_updated,
                "skipped": acc_skipped,
                "skipped_csv_overlaps": acc_csv_overlaps,
                "balance_updated": bal_updated,
                "ok": True,
            })
        except TellerError as err:
            status_val = "needs_relink" if err.needs_relink else "error"
            conn.execute(
                "UPDATE teller_enrollments SET status = ?, last_error = ? WHERE id = ?",
                (status_val, str(err)[:240], enr_id),
            )
            conn.commit()
            errors.append({
                "enrollment_id": enr_id,
                "institution_name": t["institution_name"],
                "account": t["name"],
                "error": str(err),
                "needs_relink": err.needs_relink,
            })
            account_results.append({
                "teller_account_id": ta_id,
                "name": t["name"],
                "ok": False,
                "error": str(err),
                "needs_relink": err.needs_relink,
            })

    match_res = match_transfers(conn, focus_ids=touched_ids if touched_ids else None)
    matched_pairs = int(match_res.get("matched_pairs") or 0)
    auto_categorized = 0
    auto_merged_duplicates = 0
    if total_imported or total_updated:
        try:
            from .dup_automation import run_post_sync_automations
            cres = run_post_sync_automations(conn, "teller_sync")
            auto_categorized = int(cres.get("updated") or 0)
            auto_merged_duplicates = int(cres.get("merged") or 0)
        except Exception:
            auto_categorized = 0
            auto_merged_duplicates = 0
    sync_needed = bool(total_imported or total_updated or matched_pairs or auto_categorized or auto_merged_duplicates)

    summary = {
        "imported": total_imported,
        "updated": total_updated,
        "skipped": total_skipped,
        "skipped_csv_overlaps": total_csv_overlaps,
        "skipped_protected": total_protected_skipped,
        "balance_locked_skipped": total_bal_locked_skipped,
        "matched_transfers": matched_pairs,
        "auto_categorized": auto_categorized,
        "auto_merged_duplicates": auto_merged_duplicates,
        "errors": len(errors),
    }
    _record_sync_meta(
        status="error" if (errors and not sync_needed) else ("partial" if errors else "ok"),
        error=errors[0]["error"] if errors else "",
        summary=summary,
        dirty_push=sync_needed,
    )
    return {
        "ok": len(errors) == 0 or sync_needed,
        "imported": total_imported,
        "updated": total_updated,
        "skipped": total_skipped,
        "skipped_csv_overlaps": total_csv_overlaps,
        "skipped_protected": total_protected_skipped,
        "balance_locked_skipped": total_bal_locked_skipped,
        "matched_transfers": matched_pairs,
        "sync_needed": sync_needed,
        "last_sync_at": now_iso,
        "account_results": account_results,
        "errors": errors,
    }
