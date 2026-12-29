"""Local-only blind ciphertext relay & config store for LifeLedger E2EE Sync.

Stores ONLY connection metadata and the device session Bearer token in
DATA_DIR/sync_local.json (chmod 0600 on POSIX), NEVER inside SQLite or backups.
Never sees, stores, logs, or transmits plaintext decryption keys or passphrases.
"""

from __future__ import annotations

import json
import os
import re
import socket
import stat
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .auto_backup import run_auto_backup
from .db import DATA_DIR, export_full_backup, restore_full_backup, strip_sample_rows_from_tables

_CFG_LOCK = threading.Lock()
_SYNC_PATH_RE = re.compile(r"^/sync/v1/[a-zA-Z0-9/._?&=%-]{1,220}$")
_ALLOWED_METHODS = {"GET", "POST", "PUT", "DELETE"}
_PUBLIC_PATHS = {
    "/sync/v1/health",
    "/sync/v1/auth/capabilities",
    "/sync/v1/auth/params",
    "/sync/v1/auth/register",
    "/sync/v1/auth/login",
    "/sync/v1/auth/2fa/send-email-otp",
    "/sync/v1/auth/2fa/verify",
    "/sync/v1/auth/password-reset/request",
    "/sync/v1/auth/password-reset/inspect",
    "/sync/v1/auth/password-reset/confirm",
}
_MAX_RELAY_BYTES = 256 * 1024 * 1024
# Only these client-supplied headers are ever forwarded to the sync server.
_FORWARD_HEADERS = {"x-lifeledger-allow-shrink", "x-lifeledger-keystore-create-only"}


def _cfg_path() -> Path:
    return DATA_DIR / "sync_local.json"


def _default_device_name() -> str:
    host = socket.gethostname() or "Computer"
    plat = "Windows" if os.name == "nt" else "Linux"
    return f"{host} ({plat})"[:64]


def _default_config() -> dict[str, Any]:
    return {
        "server_url": "",
        "username": "",
        "user_id": None,
        "user_role": "",
        "user_status": "",
        "device_id": "",
        "device_name": _default_device_name(),
        "session_id": None,
        "expires_at": "",
        "token": "",
        "enabled": False,
        "auto_sync": True,
        "last_rev": 0,
        "last_sync_at": "",
        "last_sync_status": "",
    }


def normalize_server_url(raw: str) -> str:
    val = (raw or "").strip().rstrip("/")
    if not val:
        return ""
    parsed = urlparse(val)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Sync server URL must start with http:// or https:// and include a hostname.")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Sync server URL must not contain embedded credentials, query params, or fragments.")
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}".rstrip("/")


def _read_raw_config() -> dict[str, Any]:
    p = _cfg_path()
    cfg = _default_config()
    if not p.is_file():
        return cfg
    try:
        loaded = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            for k in cfg.keys():
                if k in loaded:
                    cfg[k] = loaded[k]
    except Exception:
        pass
    return cfg


def _write_raw_config(cfg: dict[str, Any]) -> None:
    p = _cfg_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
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


def _public_view(cfg: dict[str, Any]) -> dict[str, Any]:
    out = dict(cfg)
    raw_tok = str(out.pop("token", "") or "")
    out["has_token"] = bool(raw_tok)
    out["config_path"] = str(_cfg_path())
    return out


def get_sync_config() -> dict[str, Any]:
    with _CFG_LOCK:
        return _public_view(_read_raw_config())


def update_sync_config(updates: dict[str, Any]) -> dict[str, Any]:
    with _CFG_LOCK:
        cfg = _read_raw_config()
        if "server_url" in updates:
            new_url = normalize_server_url(str(updates.get("server_url") or ""))
            # Changing server URL invalidates any token bound to the old server
            if new_url != cfg.get("server_url"):
                cfg["token"] = ""
                cfg["session_id"] = None
                cfg["expires_at"] = ""
                cfg["user_id"] = None
                cfg["user_role"] = ""
                cfg["user_status"] = ""
            cfg["server_url"] = new_url
        if "device_name" in updates:
            dn = str(updates.get("device_name") or "").strip()[:64]
            if dn:
                cfg["device_name"] = dn
        if "enabled" in updates:
            cfg["enabled"] = bool(updates.get("enabled"))
        if "auto_sync" in updates:
            cfg["auto_sync"] = bool(updates.get("auto_sync"))
        if "last_rev" in updates:
            try:
                cfg["last_rev"] = max(0, int(updates.get("last_rev") or 0))
            except (TypeError, ValueError):
                pass
        if "last_sync_at" in updates:
            cfg["last_sync_at"] = str(updates.get("last_sync_at") or "")[:40]
        if "last_sync_status" in updates:
            cfg["last_sync_status"] = str(updates.get("last_sync_status") or "")[:160]
        _write_raw_config(cfg)
        return _public_view(cfg)


def clear_local_session() -> dict[str, Any]:
    with _CFG_LOCK:
        cfg = _read_raw_config()
        cfg["token"] = ""
        cfg["session_id"] = None
        cfg["expires_at"] = ""
        cfg["user_role"] = ""
        cfg["user_status"] = ""
        _write_raw_config(cfg)
        return _public_view(cfg)


# ---------------------------------------------------------------------------
# Sync base: row id -> fingerprint from the last revision this device agreed on
# with the server. Lets the merge tell "deleted elsewhere" from "never had it".
# Holds only ids and short hashes (no row data). Lives next to sync_local.json,
# never in SQLite, backups or snapshots.
# ---------------------------------------------------------------------------
_MAX_BASE_BYTES = 32 * 1024 * 1024


def _base_path() -> Path:
    return DATA_DIR / "sync_base.json"


def get_sync_base() -> dict[str, Any]:
    p = _base_path()
    if not p.is_file():
        return {"base": None}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("v") == 2 and isinstance(data.get("tables"), dict):
            return {"base": data}
    except Exception:
        pass
    return {"base": None}


def set_sync_base(base: Any) -> dict[str, Any]:
    """Store (or with None, clear) the sync base. Only a well-formed {v, user_id, rev, tables} is kept."""
    with _CFG_LOCK:
        p = _base_path()
        if base is None:
            try:
                p.unlink()
            except FileNotFoundError:
                pass
            return {"ok": True, "base": None}
        if not isinstance(base, dict) or not isinstance(base.get("tables"), dict):
            raise ValueError("Sync base must be an object with a 'tables' map.")
        clean: dict[str, Any] = {
            "v": 2,
            "user_id": None if base.get("user_id") is None else str(base.get("user_id"))[:64],
            "rev": int(base.get("rev") or 0),
            "tables": {},
        }
        for tn, ent in base["tables"].items():
            if not isinstance(ent, dict) or not isinstance(ent.get("r"), dict) or not isinstance(ent.get("f"), list):
                continue
            clean["tables"][str(tn)[:64]] = {
                "f": [str(x)[:64] for x in ent["f"][:200]],
                "r": {str(k)[:32]: str(v)[:700] for k, v in ent["r"].items()},
            }
        raw = json.dumps(clean, separators=(",", ":"))
        if len(raw.encode("utf-8")) > _MAX_BASE_BYTES:
            raise ValueError("Sync base is too large.")
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".json.tmp")
        tmp.write_text(raw, encoding="utf-8")
        try:
            os.chmod(tmp, stat.S_IRUSR | stat.S_IWUSR)
        except OSError:
            pass
        tmp.replace(p)
        return {"ok": True, "rev": clean["rev"]}


def _validate_sync_path(sync_path: str) -> str:
    p = (sync_path or "").strip()
    if not _SYNC_PATH_RE.match(p) or ".." in p or "//" in p:
        raise ValueError("Invalid sync API path.")
    return p


def relay_request(
    method: str,
    sync_path: str,
    body: dict[str, Any] | None = None,
    server_url_override: str | None = None,
    timeout: int = 25,
    extra_headers: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Blindly proxy a /sync/v1/* request to the user's configured sync server.

    Intercepts login Bearer tokens locally into sync_local.json (0600) so tokens
    stay out of SQLite, backups, and browser storage/DevTools.
    """
    m = (method or "GET").strip().upper()
    if m not in _ALLOWED_METHODS:
        raise ValueError(f"Unsupported HTTP method: {m}")
    path = _validate_sync_path(sync_path)
    base_path = path.split("?", 1)[0]

    with _CFG_LOCK:
        cfg = _read_raw_config()
        cfg_url = str(cfg.get("server_url") or "")
        base_url = normalize_server_url(server_url_override) if server_url_override else cfg_url
        token = str(cfg.get("token") or "")

    if not base_url:
        raise ValueError("No sync server URL configured yet.")

    # Never send the stored sync Bearer token to a different server origin!
    override_differs = bool(server_url_override and cfg_url and base_url.rstrip("/").lower() != cfg_url.rstrip("/").lower())
    if override_differs and base_path not in _PUBLIC_PATHS:
        raise PermissionError("Refusing to forward stored sync Bearer token to a different server origin.")

    headers = {"Accept": "application/json", "User-Agent": "LifeLedger-SyncClient/8.0"}
    data_bytes: bytes | None = None
    if body is not None and m in ("POST", "PUT"):
        if not isinstance(body, dict):
            raise ValueError("Relay body must be a JSON object.")
        # Inject device_name/device_id defaults on login if omitted
        req_body = dict(body)
        if base_path == "/sync/v1/auth/login":
            if not req_body.get("device_name"):
                req_body["device_name"] = cfg.get("device_name") or _default_device_name()
            if not req_body.get("device_id") and cfg.get("device_id"):
                req_body["device_id"] = cfg.get("device_id")
        data_bytes = json.dumps(req_body).encode("utf-8")
        if len(data_bytes) > _MAX_RELAY_BYTES:
            raise ValueError(f"Encrypted payload exceeds {_MAX_RELAY_BYTES // (1024 * 1024)} MB relay limit.")
        headers["Content-Type"] = "application/json; charset=utf-8"

    if isinstance(extra_headers, dict):
        for hk, hv in extra_headers.items():
            if str(hk).lower() in _FORWARD_HEADERS and str(hv) in ("1", "true"):
                headers[str(hk)] = "1"

    if base_path not in _PUBLIC_PATHS and token:
        headers["Authorization"] = f"Bearer {token}"

    full_url = f"{base_url}{path}"
    req = urllib.request.Request(full_url, data=data_bytes, headers=headers, method=m)

    status = 0
    raw_resp = b""
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = int(resp.status)
            raw_resp = resp.read(_MAX_RELAY_BYTES + 1)
    except urllib.error.HTTPError as exc:
        status = int(exc.code)
        raw_resp = exc.read(_MAX_RELAY_BYTES + 1)
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not reach sync server ({base_url}): {exc.reason}")

    try:
        parsed = json.loads(raw_resp.decode("utf-8", errors="replace")) if raw_resp else {}
    except Exception:
        parsed = {"error": raw_resp.decode("utf-8", errors="replace")[:300]}

    if not isinstance(parsed, dict):
        parsed = {"result": parsed}

    # Capture session token strictly on disk (never expose raw token back to browser)
    if base_path in ("/sync/v1/auth/login", "/sync/v1/auth/2fa/verify") and 200 <= status < 300 and parsed.get("token"):
        tok = str(parsed.pop("token"))
        user_info = parsed.get("user") if isinstance(parsed.get("user"), dict) else {}
        with _CFG_LOCK:
            c2 = _read_raw_config()
            c2["server_url"] = base_url
            c2["token"] = tok
            c2["enabled"] = True
            c2["device_id"] = str(parsed.get("device_id") or c2.get("device_id") or "")
            c2["device_name"] = str(parsed.get("device_name") or c2.get("device_name") or _default_device_name())
            c2["session_id"] = parsed.get("session_id")
            c2["expires_at"] = str(parsed.get("expires_at") or "")
            c2["username"] = str(user_info.get("username") or c2.get("username") or "")
            c2["user_id"] = user_info.get("user_id")
            c2["user_role"] = str(user_info.get("role") or "")
            c2["user_status"] = str(user_info.get("status") or "")
            _write_raw_config(c2)
        parsed["has_token"] = True

    elif base_path == "/sync/v1/auth/logout" and status in (200, 204, 401):
        clear_local_session()

    elif base_path == "/sync/v1/me" and 200 <= status < 300:
        with _CFG_LOCK:
            c2 = _read_raw_config()
            c2["user_id"] = parsed.get("user_id")
            c2["username"] = str(parsed.get("username") or c2.get("username") or "")
            c2["user_role"] = str(parsed.get("role") or "")
            c2["user_status"] = str(parsed.get("status") or "")
            c2["device_id"] = str(parsed.get("device_id") or c2.get("device_id") or "")
            c2["session_id"] = parsed.get("session_id")
            _write_raw_config(c2)

    elif base_path.startswith("/sync/v1/devices/") and base_path.endswith("/revoke") and 200 <= status < 300:
        revoked_sid = parsed.get("revoked_session_id")
        with _CFG_LOCK:
            c2 = _read_raw_config()
            if revoked_sid is not None and str(revoked_sid) == str(c2.get("session_id")):
                c2["token"] = ""
                c2["session_id"] = None
                c2["expires_at"] = ""
                c2["auto_sync"] = False
                _write_raw_config(c2)

    elif status == 401 and base_path not in _PUBLIC_PATHS:
        clear_local_session()

    return {"ok": 200 <= status < 300, "status": status, "data": parsed}


def export_sync_snapshot() -> dict[str, Any]:
    """Export current local SQLite database for client-side E2EE encryption.
    Virtual File Cabinet tables are only included when explicitly enabled by the user."""
    try:
        from .db import get_conn, get_settings
        with get_conn() as conn:
            st = get_settings(conn)
        inc_cab = st.get("cabinet_sync_enabled") == "true"
        inc_blobs = inc_cab and st.get("cabinet_blob_sync_enabled") == "true"
    except Exception:
        inc_cab = False
        inc_blobs = False
    snap = export_full_backup(include_cabinet=inc_cab, include_cabinet_blobs=inc_blobs)
    # Sample data is a local preview only: it never leaves this device through sync.
    strip_sample_rows_from_tables(snap.get("tables") or {})
    return snap


def apply_remote_snapshot(payload: dict[str, Any]) -> dict[str, Any]:
    """Create a safety auto-backup first, then apply a decrypted remote snapshot.
    Handles older or newer schema versions gracefully with non-blocking warnings."""
    if not isinstance(payload, dict) or not isinstance(payload.get("tables"), dict):
        raise ValueError("Decrypted snapshot is invalid (missing 'tables' object).")
    try:
        from .db import SCHEMA_VERSION as local_schema
    except Exception:
        local_schema = 26
    remote_schema = 0
    try:
        remote_schema = int(payload.get("schema_version") or 0)
    except (TypeError, ValueError):
        remote_schema = 0
    warnings: list[str] = []
    if remote_schema and remote_schema != local_schema:
        if remote_schema > local_schema:
            warnings.append(
                f"Remote snapshot is from a newer schema (v{remote_schema} vs local v{local_schema}). "
                "Compatible data was applied safely; update this app when convenient to see new fields."
            )
        else:
            warnings.append(
                f"Remote snapshot is from an older schema (v{remote_schema} vs local v{local_schema}). "
                "Your data was applied safely and new settings used their defaults."
            )
    backup_info = run_auto_backup(reason="pre-sync", force=True)
    # Older builds uploaded sample rows; never bring them back from the cloud.
    strip_sample_rows_from_tables(payload["tables"])
    res = restore_full_backup(payload)
    _sk = res.get("skipped") or {}
    if _sk:
        warnings.append(
            "Skipped " + ", ".join(f"{n} bad {t.replace('_', ' ')} row(s)" for t, n in _sk.items())
            + " while applying synced data; everything else was applied."
        )
    res["backup_file"] = backup_info.get("filename") or ""
    res["remote_schema_version"] = remote_schema or None
    res["local_schema_version"] = local_schema
    res["schema_mismatch"] = bool(remote_schema and remote_schema != local_schema)
    res["warnings"] = warnings
    return res
