"""Plaid Free-Tier Automatic Bank Sync Engine for LifeLedger (Replaces Deprecated Teller.io).

Plaid Trial Plan provides $0/mo, no credit card, up to 10 live US/Canada bank connections
using OAuth (NO mTLS certificate .pem files required!).

Supports TWO user-configurable connection modes stored strictly locally in
DATA_DIR/plaid_local.json (chmod 0600 on POSIX, NEVER synced or backed up):

- Mode A — Strict E2EE / Direct (Default, Zero-Knowledge):
  User supplies their own free PLAID_CLIENT_ID + PLAID_SECRET (production/sandbox).
  Desktop calls https://production.plaid.com (or sandbox.plaid.com) directly.

- Mode B — Easy Setup / Stateless Proxy (Optional, Zero-Storage on Server):
  Desktop sends requests to {server_url}/api/plaid-proxy/* using its sync Bearer token
  and X-Plaid-Access-Token header. Host's PLAID_SECRET stays on server; user tokens and
  transaction JSON are NEVER stored or logged on the server.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sqlite3
import ssl
import stat
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .db import DATA_DIR, get_conn
from .importer import apply_rules, load_rules, parse_date_flex
from .locks import get_lock_info
from .plaid_rules import (
    clean_ts,
    enrollment_healthy,
    find_adoptable,
    has_product,
    is_product_unavailable,
    local_type_for,
    match_local_account,
    match_plaid_row,
    may_take_over,
    norm_inst,
    pick_keeper,
    same_institution,
    same_real_account,
)
from .sync_local import _read_raw_config as get_local_sync_config
from .transfer_matcher import LIABILITY_ACCOUNT_TYPES, match_loan_payments, match_transfers

PLAID_HOSTS: dict[str, str] = {
    "sandbox": "sandbox.plaid.com",
    "development": "development.plaid.com",
    "production": "production.plaid.com",
}
VALID_REFRESH_HOURS = (0, 1, 4, 6, 12, 24)
_CFG_LOCK = threading.Lock()
_UA = "LifeLedger-Desktop/11.10.0"


class PlaidError(RuntimeError):
    def __init__(self, message: str, status: int = 0, code: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.needs_relink = code in ("ITEM_LOGIN_REQUIRED", "INVALID_ACCESS_TOKEN", "ITEM_NOT_FOUND")


def _cfg_path() -> Path:
    return DATA_DIR / "plaid_local.json"


def _default_config() -> dict[str, Any]:
    return {
        "mode": "direct",  # "direct" | "proxy"
        "direct_client_id": "",
        "direct_secret": "",
        "direct_env": "production",
        "secondary_enabled": False,  # Experimental 2nd Plaid dev account (up to 20 live items total)
        "secondary_label": "Plaid Dev Account 2",
        "secondary_client_id": "",
        "secondary_secret": "",
        "secondary_env": "production",
        "default_slot": "primary",  # "primary" | "secondary"
        "proxy_server_url": "",
        "refresh_hours": 6,
        "sync_on_launch": True,
        "sync_balances": True,
        "ui_mode": "basic",
        "last_sync_at": "",
        "last_sync_status": "",
        "last_sync_error": "",
        "last_sync_summary": {},
        "pending_e2ee_push": False,
    }


def _normalize_slot(slot: str | None) -> str:
    s = str(slot or "").strip().lower()
    return "secondary" if s in ("secondary", "2", "slot2", "app2", "b") else "primary"


def _slot_config(cfg: dict[str, Any], slot: str | None = "primary") -> dict[str, Any]:
    sl = _normalize_slot(slot)
    if sl != "secondary":
        return cfg
    sec_env = str(cfg.get("secondary_env") or "production").lower()
    if sec_env not in PLAID_HOSTS:
        sec_env = "production"
    return {
        **cfg,
        "direct_client_id": str(cfg.get("secondary_client_id") or "").strip(),
        "direct_secret": str(cfg.get("secondary_secret") or "").strip(),
        "direct_env": sec_env,
    }


def _write_raw_config(cfg: dict[str, Any]) -> None:
    p = _cfg_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    if os.name == "posix":
        try:
            os.chmod(tmp, stat.S_IRUSR | stat.S_IWUSR)
        except Exception:
            pass
    tmp.replace(p)


def get_plaid_config() -> dict[str, Any]:
    with _CFG_LOCK:
        cfg = _default_config()
        p = _cfg_path()
        if p.is_file():
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    cfg.update(raw)
            except Exception:
                pass
        if cfg.get("mode") not in ("direct", "proxy"):
            cfg["mode"] = "direct"
        if cfg.get("direct_env") not in PLAID_HOSTS:
            cfg["direct_env"] = "production"
        if cfg.get("secondary_env") not in PLAID_HOSTS:
            cfg["secondary_env"] = "production"
        cfg["default_slot"] = _normalize_slot(cfg.get("default_slot"))
        if not str(cfg.get("secondary_label") or "").strip():
            cfg["secondary_label"] = "Plaid Dev Account 2"
        return cfg


def update_plaid_config(patch: dict[str, Any]) -> dict[str, Any]:
    with _CFG_LOCK:
        cfg = _default_config()
        p = _cfg_path()
        if p.is_file():
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    cfg.update(raw)
            except Exception:
                pass
        if "mode" in patch and patch["mode"] in ("direct", "proxy"):
            cfg["mode"] = str(patch["mode"])
        for k in ("direct_client_id", "proxy_server_url", "secondary_client_id"):
            if k in patch:
                cfg[k] = str(patch[k] or "").strip()
        if "secondary_label" in patch:
            cfg["secondary_label"] = str(patch["secondary_label"] or "").strip()[:60] or "Plaid Dev Account 2"
        if "direct_secret" in patch:
            sv = str(patch["direct_secret"] or "").strip()
            if sv:
                cfg["direct_secret"] = sv
        if patch.get("clear_direct_secret"):
            cfg["direct_secret"] = ""
        if "secondary_secret" in patch:
            sv2 = str(patch["secondary_secret"] or "").strip()
            if sv2:
                cfg["secondary_secret"] = sv2
        if patch.get("clear_secondary_secret"):
            cfg["secondary_secret"] = ""
        if "direct_env" in patch and str(patch["direct_env"]).lower() in PLAID_HOSTS:
            cfg["direct_env"] = str(patch["direct_env"]).lower()
        if "secondary_env" in patch and str(patch["secondary_env"]).lower() in PLAID_HOSTS:
            cfg["secondary_env"] = str(patch["secondary_env"]).lower()
        if "default_slot" in patch:
            cfg["default_slot"] = _normalize_slot(patch.get("default_slot"))
        if "refresh_hours" in patch:
            try:
                rh = int(patch["refresh_hours"])
                cfg["refresh_hours"] = rh if rh in VALID_REFRESH_HOURS else 6
            except (TypeError, ValueError):
                pass
        for bk in ("sync_on_launch", "sync_balances", "pending_e2ee_push", "secondary_enabled"):
            if bk in patch:
                cfg[bk] = bool(patch[bk])
        if "ui_mode" in patch and patch["ui_mode"] in ("basic", "advanced"):
            cfg["ui_mode"] = str(patch["ui_mode"])
        _write_raw_config(cfg)
    return cfg


def _resolve_proxy_url(cfg: dict[str, Any]) -> str:
    raw = (cfg.get("proxy_server_url") or "").strip().rstrip("/")
    if not raw:
        sc = get_local_sync_config()
        raw = (sc.get("server_url") or "").strip().rstrip("/")
    if raw.lower().endswith("/m"):
        raw = raw[:-2].rstrip("/")
    return raw


def get_public_plaid_status(conn: sqlite3.Connection) -> dict[str, Any]:
    cfg = get_plaid_config()
    proxy_url = _resolve_proxy_url(cfg)
    has_sec = bool(cfg.get("direct_secret"))
    has_sec2 = bool(cfg.get("secondary_secret"))
    sec_on = bool(cfg.get("secondary_enabled"))
    sec_ready = bool(cfg.get("secondary_client_id") and has_sec2)
    enr_cnt = int(conn.execute("SELECT COUNT(*) FROM plaid_enrollments").fetchone()[0])
    pri_cnt = int(conn.execute("SELECT COUNT(*) FROM plaid_enrollments WHERE COALESCE(app_slot, 'primary') != 'secondary'").fetchone()[0])
    sec_cnt = int(conn.execute("SELECT COUNT(*) FROM plaid_enrollments WHERE app_slot = 'secondary'").fetchone()[0])
    acc_cnt = int(conn.execute("SELECT COUNT(*) FROM plaid_accounts WHERE sync_enabled = 1 AND local_account_id IS NOT NULL").fetchone()[0])
    safe = {k: v for k, v in cfg.items() if k not in ("direct_secret", "secondary_secret")}
    return {
        **safe,
        "direct_secret_set": has_sec,
        "direct_ready": bool(cfg.get("direct_client_id") and has_sec),
        "secondary_secret_set": has_sec2,
        "secondary_ready": sec_ready,
        "resolved_proxy_url": proxy_url,
        "proxy_ready": bool(proxy_url),
        "enrollment_count": enr_cnt,
        "primary_enrollment_count": pri_cnt,
        "secondary_enrollment_count": sec_cnt,
        "max_items_total": 20 if (sec_on and sec_ready) else 10,
        "enabled_account_count": acc_cnt,
    }


def _record_sync_meta(status: str, error: str = "", summary: dict[str, Any] | None = None, dirty_push: bool = False) -> None:
    patch: dict[str, Any] = {}
    with _CFG_LOCK:
        cfg = _default_config()
        p = _cfg_path()
        if p.is_file():
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    cfg.update(raw)
            except Exception:
                pass
        cfg["last_sync_at"] = dt.datetime.now().isoformat(timespec="seconds")
        cfg["last_sync_status"] = status
        cfg["last_sync_error"] = error
        if summary is not None:
            cfg["last_sync_summary"] = summary
        if dirty_push:
            cfg["pending_e2ee_push"] = True
        _write_raw_config(cfg)
    return None


class PlaidClient:
    def __init__(self, cfg: dict[str, Any] | None = None, *, slot: str = "primary") -> None:
        base_cfg = cfg if cfg is not None else get_plaid_config()
        self.slot = _normalize_slot(slot)
        self.cfg = _slot_config(base_cfg, self.slot)

    def _parse(self, status: int, raw: bytes) -> dict[str, Any]:
        text = raw.decode("utf-8", errors="replace") if raw else ""
        data: Any = {}
        if text:
            try:
                data = json.loads(text)
            except Exception:
                data = {"error": text[:200]}
        if 200 <= status < 300:
            return data if isinstance(data, dict) else {}
        if isinstance(data, dict):
            code = str(data.get("error_code") or "")
            msg = str(data.get("error_message") or data.get("display_message") or data.get("error") or f"Plaid HTTP {status}")
        else:
            code, msg = "", f"Plaid HTTP {status}"
        raise PlaidError(msg, status=status, code=code)

    def fetch_proxy_config(self) -> dict[str, Any]:
        base = _resolve_proxy_url(self.cfg)
        if not base:
            return {"enabled": False, "error": "No Sync Server URL configured yet. Save it in Settings → Online Account first."}
        url = f"{base}/api/plaid-proxy/config"
        headers = {"Accept": "application/json", "User-Agent": _UA}
        sc = get_local_sync_config()
        if sc.get("token"):
            headers["Authorization"] = f"Bearer {sc['token']}"
        req = urllib.request.Request(url, method="GET", headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            raw = err.read().decode("utf-8", errors="replace") if hasattr(err, "read") else ""
            detail = ""
            try:
                detail = str(json.loads(raw).get("error") or "")
            except Exception:
                detail = raw.strip()[:140]
            if err.code == 404:
                return {"enabled": False, "error": f"Server at {base} needs updating to v4.0.0+ to enable Plaid Free Tier Bank Sync."}
            return {"enabled": False, "error": f"HTTP {err.code} from {url}{f' — {detail}' if detail else ''}"}
        except Exception as exc:
            return {"enabled": False, "error": f"Could not reach Plaid proxy at {base}: {exc}"}

    def post(self, path: str, payload: dict[str, Any], access_token: str = "") -> dict[str, Any]:
        if self.cfg.get("mode") == "proxy":
            base = _resolve_proxy_url(self.cfg)
            if not base:
                raise PlaidError("Sync Server URL is not configured (Settings → Online Account).", 400, "config_missing")
            headers = {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": _UA}
            if access_token:
                headers["X-Plaid-Access-Token"] = access_token
            # Always prefer sending user's own free Plaid keys when saved locally (0 host quota used!)
            own_cid = str(self.cfg.get("direct_client_id") or "").strip()
            own_sec = str(self.cfg.get("direct_secret") or "").strip()
            if self.slot == "secondary" and not (own_cid and own_sec):
                raise PlaidError("Enter & save your Second Plaid Dev Account keys before using Slot 2.", 400, "secondary_not_ready")
            if own_cid and own_sec:
                headers["X-Plaid-Client-Id"] = own_cid
                headers["X-Plaid-Secret"] = own_sec
                headers["X-Plaid-Env"] = str(self.cfg.get("direct_env") or "production")
            sc = get_local_sync_config()
            from urllib.parse import urlparse as _up
            sc_orig = _up(str(sc.get("server_url") or "")).netloc.lower()
            px_p = _up(base)
            px_orig = px_p.netloc.lower()
            if px_p.scheme.lower() != "https" and (px_p.hostname or "").lower() not in ("127.0.0.1", "localhost", "::1"):
                raise PlaidError("Plaid proxy URL must use HTTPS (except localhost).", 400, "insecure_proxy")
            if sc.get("token") and sc_orig and px_orig == sc_orig:
                headers["Authorization"] = f"Bearer {sc['token']}"
            elif sc.get("token") and sc_orig and px_orig != sc_orig:
                raise PlaidError("Refusing to send sync credentials or bank keys to a different proxy origin.", 403, "origin_mismatch")
            req = urllib.request.Request(f"{base}/api/plaid-proxy{path}", data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        else:
            cid = str(self.cfg.get("direct_client_id") or "").strip()
            sec = str(self.cfg.get("direct_secret") or "").strip()
            if not cid or not sec:
                raise PlaidError("Enter & save your free PLAID_CLIENT_ID and PLAID_SECRET first (dashboard.plaid.com/signup).", 400, "config_missing")
            host = PLAID_HOSTS.get(str(self.cfg.get("direct_env") or "production"), "production.plaid.com")
            body = {**payload, "client_id": cid, "secret": sec}
            if access_token:
                body["access_token"] = access_token
            headers = {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": _UA}
            req = urllib.request.Request(f"https://{host}{path}", data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
        ctx = ssl.create_default_context()
        try:
            with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
                return self._parse(resp.status, resp.read())
        except urllib.error.HTTPError as err:
            raw = err.read() if hasattr(err, "read") else b""
            if err.code == 401 and self.cfg.get("mode") == "proxy":
                raise PlaidError("Sign in to your Online Account (Settings → Online Account) before using Easy Proxy Bank Sync.", 401, "auth_required") from err
            return self._parse(err.code, raw)
        except OSError as exc:
            raise PlaidError(f"Could not reach Plaid API: {exc}", 504, "unreachable") from exc


def test_plaid_connection(slot: str = "primary") -> dict[str, Any]:
    sl = _normalize_slot(slot)
    cfg = get_plaid_config()
    if sl == "secondary" and not cfg.get("secondary_enabled"):
        return {"ok": False, "slot": sl, "error": "Enable the experimental Second Plaid Dev Account toggle first."}
    scfg = _slot_config(cfg, sl)
    label = str(cfg.get("secondary_label") or "Plaid Dev Account 2") if sl == "secondary" else "Primary Plaid Account"
    client = PlaidClient(cfg, slot=sl)
    if cfg["mode"] == "proxy":
        has_own = bool(scfg.get("direct_client_id") and scfg.get("direct_secret"))
        info = client.fetch_proxy_config()
        if has_own and info.get("allow_user_keys", True):
            return {"ok": True, "slot": sl, "mode": "proxy", "env": scfg.get("direct_env"), "message": f"{label}: Server relay ready — using YOUR OWN free Plaid keys ({scfg.get('direct_env')}, 0 host quota used)!"}
        if sl == "primary" and (info.get("can_use_shared") or (info.get("enabled") and info.get("share_host_globally"))):
            return {"ok": True, "slot": sl, "mode": "proxy", "env": info.get("env"), "message": f"Server shared Plaid key approved & ready ({info.get('env')})!"}
        if sl == "secondary":
            return {"ok": False, "slot": sl, "mode": "proxy", "error": f"Enter {label}'s own PLAID_CLIENT_ID and PLAID_SECRET first (proxy relay does not reuse the host key for Slot 2)."}
        return {"ok": False, "slot": sl, "mode": "proxy", "error": info.get("error") or info.get("reason") or "Each person needs their own free Plaid keys (10 free banks at dashboard.plaid.com/signup). Paste them in Mode A (or ask admin for Shared Plaid Key permission)."}
    if not scfg.get("direct_client_id") or not scfg.get("direct_secret"):
        return {"ok": False, "slot": sl, "mode": "direct", "error": f"Enter {label}'s free PLAID_CLIENT_ID and PLAID_SECRET (from dashboard.plaid.com/signup)."}
    try:
        lt = client.post("/link/token/create", {
            "client_name": "LifeLedger",
            "language": "en",
            "country_codes": ["US"],
            "user": {"client_user_id": "ll_test_check_2" if sl == "secondary" else "ll_test_check"},
            "products": ["transactions"],
        })
        if lt.get("link_token"):
            return {"ok": True, "slot": sl, "mode": "direct", "env": scfg.get("direct_env"), "message": f"{label} credentials verified ({scfg.get('direct_env')})!"}
        return {"ok": False, "slot": sl, "mode": "direct", "error": f"{label}: Plaid did not return a link_token."}
    except PlaidError as exc:
        return {"ok": False, "slot": sl, "mode": "direct", "error": str(exc)}


LINK_PRODUCTS = ("transactions", "investments", "auth", "liabilities")


def create_link_token(
    access_token: str = "",
    products: list[str] | None = None,
    mode: str = "bank",
    slot: str = "primary",
    additional_consented_products: list[str] | None = None,
) -> dict[str, Any]:
    """Link token for a NEW bank, or (with access_token) Plaid Update Mode for an existing Item.

    Update Mode never sends `products`; to ask the user for extra consent (e.g. transactions on an
    Item that was linked for investments only) pass additional_consented_products.
    """
    sl = _normalize_slot(slot)
    cfg = get_plaid_config()
    if sl == "secondary" and not (cfg.get("secondary_enabled") and cfg.get("secondary_client_id") and cfg.get("secondary_secret")):
        raise PlaidError("Configure and enable your Second Plaid Dev Account before linking through Slot 2.", 400, "secondary_not_ready")
    payload: dict[str, Any] = {
        "client_name": "LifeLedger",
        "language": "en",
        "country_codes": ["US"],
        "user": {"client_user_id": "ll_desktop_local_2" if sl == "secondary" else "ll_desktop_local"},
    }
    extra = [str(p).strip().lower() for p in (additional_consented_products or []) if str(p).strip().lower() in LINK_PRODUCTS]
    if access_token:
        payload["access_token"] = access_token
        if extra:
            payload["additional_consented_products"] = list(dict.fromkeys(extra))
    else:
        if products and isinstance(products, list):
            clean = [str(p).strip().lower() for p in products if str(p).strip().lower() in LINK_PRODUCTS]
            payload["products"] = clean or ["transactions"]
        elif str(mode or "").strip().lower() in ("investments", "investment", "brokerage", "ira"):
            payload["products"] = ["investments"]
        elif str(mode or "").strip().lower() in ("both", "all"):
            payload["products"] = ["transactions", "investments"]
        else:
            payload["products"] = ["transactions"]
        extra = [p for p in extra if p not in payload["products"]]
        if extra:
            payload["additional_consented_products"] = list(dict.fromkeys(extra))
    res = PlaidClient(cfg, slot=sl).post("/link/token/create", payload)
    return {
        "ok": True,
        "link_token": res.get("link_token", ""),
        "expiration": res.get("expiration", ""),
        "products": payload.get("products", []),
        "additional_consented_products": payload.get("additional_consented_products", []),
        "update_mode": bool(access_token),
        "slot": sl,
    }


def _map_plaid_local_type(p_type: str, p_subtype: str) -> str:
    return local_type_for(p_type, p_subtype)


def _map_plaid_asset_type(sec_type: str, is_cash: bool = False) -> str:
    if is_cash:
        return "cash"
    st = str(sec_type or "").lower()
    if "etf" in st:
        return "etf"
    if "mutual" in st:
        return "mutual_fund"
    if "fixed income" in st or "bond" in st:
        return "bond"
    if "crypto" in st:
        return "crypto"
    if "cash" in st:
        return "cash"
    if "derivative" in st or "option" in st:
        return "option"
    if "equity" in st:
        return "stock"
    return "other"


def _rk(row: Any, key: str, default: Any = None) -> Any:
    """Safe column read from a sqlite3.Row / dict (older rows may lack new columns)."""
    try:
        v = row[key]
    except (KeyError, IndexError, TypeError):
        return default
    return default if v is None else v


def _json_list(raw: Any) -> list[str]:
    if isinstance(raw, list):
        return [str(x) for x in raw]
    try:
        v = json.loads(raw or "[]")
        return [str(x) for x in v] if isinstance(v, list) else []
    except Exception:
        return []


def enrollment_allows(enr: Any, product: str) -> bool:
    """May we call `product` endpoints on this enrollment's Item? (unknown = yes, try once and learn)"""
    return has_product(
        product,
        _json_list(_rk(enr, "products_json", "")),
        _json_list(_rk(enr, "consented_products_json", "")),
        _rk(enr, "tx_supported", None),
    )


def store_item_info(conn: sqlite3.Connection, eid: int, item: dict[str, Any] | None, institution_id: str = "") -> None:
    """Remember the Item's product lists from a /accounts/get (or balance) response. Does not commit."""
    sets: list[str] = []
    args: list[Any] = []
    item = item if isinstance(item, dict) else {}

    def _low(key: str) -> list[str]:
        return sorted({str(x).strip().lower() for x in (item.get(key) or []) if str(x).strip()})

    prods = sorted(set(_low("products")) | set(_low("billed_products")))
    cons = _low("consented_products")
    avail = _low("available_products")
    if "products" in item or "billed_products" in item:
        sets.append("products_json = ?")
        args.append(json.dumps(prods))
    if "consented_products" in item:
        sets.append("consented_products_json = ?")
        args.append(json.dumps(cons))
    if "available_products" in item:
        sets.append("available_products_json = ?")
        args.append(json.dumps(avail))
    if "transactions" in set(prods) | set(cons):
        sets.append("tx_supported = CASE WHEN tx_supported = 0 THEN NULL ELSE tx_supported END")
    if institution_id:
        sets.append("institution_id = ?")
        args.append(str(institution_id).strip()[:80])
    elif item.get("institution_id"):
        sets.append("institution_id = CASE WHEN COALESCE(institution_id, '') = '' THEN ? ELSE institution_id END")
        args.append(str(item.get("institution_id")).strip()[:80])
    if sets:
        conn.execute(f"UPDATE plaid_enrollments SET {', '.join(sets)} WHERE id = ?", (*args, eid))


def _plaid_row_candidates(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for r in conn.execute(
        """SELECT pa.id, pa.enrollment_id, pa.plaid_account_id, COALESCE(pa.persistent_account_id, '') AS persistent_account_id,
                  pa.name, pa.type, pa.subtype, pa.last_four, e.institution_name, COALESCE(e.institution_id, '') AS institution_id
           FROM plaid_accounts pa JOIN plaid_enrollments e ON e.id = pa.enrollment_id"""
    ).fetchall():
        out.append({
            "key": int(r["id"]), "enrollment_id": int(r["enrollment_id"]), "account_id": r["plaid_account_id"],
            "persistent_account_id": r["persistent_account_id"], "name": r["name"], "type": r["type"],
            "subtype": r["subtype"], "mask": r["last_four"], "inst_name": r["institution_name"], "inst_id": r["institution_id"],
        })
    return out


_IRA_MARKER = re.compile(r"\[(plaid_inv:[^\]]+)\]")


def _now_ts() -> str:
    """UTC, always this exact shape on every device, so plain string order is time order (see plaid_rules.clean_ts)."""
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _linked_within(ts: Any, days: int) -> bool:
    """Was this Item linked in the last `days` days? Unknown (old rows) = no."""
    t = clean_ts(ts)
    if not t:
        return False
    try:
        then = dt.datetime.strptime(t, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return False
    return dt.datetime.now(dt.timezone.utc) - then <= dt.timedelta(days=days)


def _enrollment_meta(conn: sqlite3.Connection, eid: int) -> dict[str, str]:
    r = conn.execute("SELECT status, COALESCE(linked_at, '') AS linked_at FROM plaid_enrollments WHERE id = ?", (eid,)).fetchone()
    return {"status": str(r["status"] or ""), "linked_at": str(r["linked_at"] or "")} if r else {"status": "", "linked_at": ""}


def _local_link_plausible(conn: sqlite3.Connection, local_id: Any, acc: dict[str, Any], inst: str) -> bool:
    """A local_account_id that arrived in a bundle is another device's id. Use it only if that account exists here
    and looks like this one (same bank, same last four or same type); otherwise let the normal matcher decide."""
    try:
        r = conn.execute("SELECT institution, type, mask FROM accounts WHERE id = ?", (int(local_id),)).fetchone()
    except (TypeError, ValueError):
        return False
    if not r:
        return False
    if same_institution(inst, "", r["institution"], ""):
        return True
    mask = str(acc.get("mask") or "").strip()
    if mask and str(r["mask"] or "").strip() == mask:
        return True
    return str(r["type"] or "").lower() == local_type_for(acc.get("type"), acc.get("subtype"))


def _place_plaid_accounts(
    conn: sqlite3.Connection, eid: int, inst: str, inst_id: str, plaid_accs: list[dict[str, Any]], via: str = "link",
) -> dict[str, Any]:
    """Put each Plaid account on `eid`: take over the row it really is (re-link) or insert a new one.

    A re-link gives every account a new account_id; matching by account_id alone made a second set
    of rows and then a second set of local accounts. via="link" is a fresh Link on this device (it always wins);
    via="bundle" is another device's view, which may only take a row from a different Item when it is provably
    newer (plaid_rules.may_take_over) and otherwise leaves the account where it is. Does not commit.
    """
    rows = _plaid_row_candidates(conn)
    placed: list[dict[str, Any]] = []
    relinked = 0
    touched_old: set[int] = set()
    incoming_meta = _enrollment_meta(conn, eid)
    owner_meta: dict[int, dict[str, str]] = {}
    for a in plaid_accs:
        aid = str(a.get("account_id") or "")
        if not aid:
            continue
        acc = {
            "account_id": aid,
            "persistent_account_id": str(a.get("persistent_account_id") or ""),
            "name": str(a.get("name") or a.get("official_name") or "Account"),
            "type": str(a.get("type") or ""),
            "subtype": str(a.get("subtype") or ""),
            "mask": str(a.get("mask") or ""),
        }
        want_local = a.get("_local_account_id")
        if want_local and not _local_link_plausible(conn, want_local, acc, inst):
            want_local = None
        want_sync = 0 if a.get("_sync_enabled") is False else 1
        key = match_plaid_row(acc, inst, inst_id, rows)
        if key is not None:
            old = next((r for r in rows if r["key"] == key), None)
            if old is not None and old["enrollment_id"] != eid:
                oid = int(old["enrollment_id"])
                if oid not in owner_meta:
                    owner_meta[oid] = _enrollment_meta(conn, oid)
                if not may_take_over(owner_meta[oid], incoming_meta, via):
                    # Same real account, held by an Item this device has no reason to demote. Leave it; never add a twin.
                    rows = [r for r in rows if r["key"] != key]
                    continue
            conn.execute(
                """UPDATE plaid_accounts SET enrollment_id = ?, plaid_account_id = ?, persistent_account_id = ?,
                          name = ?, type = ?, subtype = ?, last_four = ? WHERE id = ?""",
                (eid, acc["account_id"], acc["persistent_account_id"], acc["name"], acc["type"], acc["subtype"], acc["mask"], key),
            )
            if want_local and conn.execute("SELECT 1 FROM plaid_accounts WHERE id = ? AND local_account_id IS NULL", (key,)).fetchone() \
                    and want_local not in _taken_local_ids(conn, key):
                conn.execute("UPDATE plaid_accounts SET local_account_id = ? WHERE id = ?", (want_local, key))
            if old is not None:
                if old["enrollment_id"] != eid:
                    relinked += 1
                    touched_old.add(old["enrollment_id"])
                rows = [r for r in rows if r["key"] != key]
        else:
            lid = want_local if (want_local and want_local not in _taken_local_ids(conn)) else None
            conn.execute(
                """INSERT INTO plaid_accounts (enrollment_id, plaid_account_id, persistent_account_id, name, type, subtype, last_four, sync_enabled, local_account_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (eid, acc["account_id"], acc["persistent_account_id"], acc["name"], acc["type"], acc["subtype"], acc["mask"], want_sync, lid),
            )
        placed.append({"plaid_account_id": aid, "name": acc["name"], "type": acc["type"], "subtype": acc["subtype"], "last_four": acc["mask"]})
    replaced: list[int] = []
    for old_eid in sorted(touched_old):
        left = int(conn.execute("SELECT COUNT(*) FROM plaid_accounts WHERE enrollment_id = ?", (old_eid,)).fetchone()[0])
        if left == 0:
            conn.execute(
                "UPDATE plaid_enrollments SET status = 'replaced', last_error = ? WHERE id = ?",
                ("Replaced by a newer connection to the same bank. Disconnect it to free the Plaid slot.", old_eid),
            )
            replaced.append(old_eid)
    return {"accounts": placed, "relinked": relinked, "replaced_enrollments": replaced}


def exchange_and_create_enrollment(
    conn: sqlite3.Connection, public_token: str = "", access_token: str = "", institution_name: str = "",
    slot: str = "primary", institution_id: str = "",
) -> dict[str, Any]:
    sl = _normalize_slot(slot)
    cfg = get_plaid_config()
    if sl == "secondary" and not (cfg.get("secondary_enabled") and cfg.get("secondary_client_id") and cfg.get("secondary_secret")):
        raise PlaidError("Configure and enable your Second Plaid Dev Account before linking through Slot 2.", 400, "secondary_not_ready")
    client = PlaidClient(cfg, slot=sl)
    tok = (access_token or "").strip()
    item_id = ""
    if public_token and not tok:
        ex = client.post("/item/public_token/exchange", {"public_token": public_token.strip()})
        tok = str(ex.get("access_token") or "").strip()
        item_id = str(ex.get("item_id") or "")
    if not tok:
        raise PlaidError("No Plaid public_token or access_token provided.", 400, "missing_token")

    acc_resp = client.post("/accounts/get", {}, access_token=tok)
    plaid_accs = acc_resp.get("accounts") or []
    item_info = acc_resp.get("item") or {}
    item_id = item_id or str(item_info.get("item_id") or "")
    inst = (institution_name or "").strip() or "Connected Bank"
    inst_id = (institution_id or str(item_info.get("institution_id") or "")).strip()

    # Same Item again (pasted token, retry after a timeout): update it, never add a second enrollment.
    same = None
    if item_id:
        same = conn.execute("SELECT id FROM plaid_enrollments WHERE item_id = ?", (item_id,)).fetchone()
    if not same:
        same = conn.execute("SELECT id FROM plaid_enrollments WHERE access_token = ?", (tok,)).fetchone()
    if same:
        enr_id = int(same["id"])
        conn.execute(
            "UPDATE plaid_enrollments SET access_token = ?, item_id = ?, status = 'active', last_error = '', app_slot = ? WHERE id = ?",
            (tok, item_id, sl, enr_id),
        )
        if institution_name.strip():
            conn.execute("UPDATE plaid_enrollments SET institution_name = ? WHERE id = ?", (inst, enr_id))
    else:
        cur = conn.execute(
            "INSERT INTO plaid_enrollments (institution_name, access_token, item_id, sync_cursor, status, app_slot, institution_id, linked_at) VALUES (?, ?, ?, '', 'active', ?, ?, ?)",
            (inst, tok, item_id, sl, inst_id, _now_ts()),
        )
        enr_id = int(cur.lastrowid)
    store_item_info(conn, enr_id, item_info, inst_id)
    placed = _place_plaid_accounts(conn, enr_id, inst, inst_id, plaid_accs, via="link")
    conn.commit()
    return {"ok": True, "id": enr_id, "institution_name": inst, "app_slot": sl, **placed}


def refresh_plaid_enrollment(conn: sqlite3.Connection, enrollment_id: int) -> dict[str, Any]:
    """After Update Mode (Reconnect / extra consent): re-read the Item, keep the same enrollment and accounts."""
    enr = conn.execute("SELECT * FROM plaid_enrollments WHERE id = ?", (enrollment_id,)).fetchone()
    if not enr:
        return {"ok": False, "error": "Enrollment not found."}
    client = PlaidClient(slot=str(_rk(enr, "app_slot", "primary") or "primary"))
    resp = client.post("/accounts/get", {}, access_token=str(enr["access_token"] or ""))
    item = resp.get("item") or {}
    store_item_info(conn, enrollment_id, item)
    conn.execute("UPDATE plaid_enrollments SET status = 'active', last_error = '', tx_supported = NULL WHERE id = ?", (enrollment_id,))
    placed = _place_plaid_accounts(
        conn, enrollment_id, str(enr["institution_name"] or "Connected Bank"), str(_rk(enr, "institution_id", "") or ""),
        resp.get("accounts") or [], via="link",
    )
    conn.commit()
    return {"ok": True, "id": enrollment_id, **placed}


def list_plaid_enrollments(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """SELECT id, institution_name, item_id, status, last_error, created_at, COALESCE(app_slot, 'primary') AS app_slot,
                  COALESCE(institution_id, '') AS institution_id, COALESCE(products_json, '') AS products_json,
                  COALESCE(consented_products_json, '') AS consented_products_json,
                  COALESCE(available_products_json, '') AS available_products_json, tx_supported
           FROM plaid_enrollments ORDER BY id DESC"""
    ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        accs = conn.execute(
            """SELECT pa.id, pa.enrollment_id, pa.plaid_account_id, pa.local_account_id,
                      pa.name, pa.type, pa.subtype, pa.last_four, pa.sync_enabled, pa.last_synced_at,
                      a.name AS local_account_name, a.type AS local_account_type
               FROM plaid_accounts pa
               LEFT JOIN accounts a ON pa.local_account_id = a.id
               WHERE pa.enrollment_id = ?
               ORDER BY pa.id ASC""",
            (r["id"],),
        ).fetchall()
        d = dict(r)
        prods, cons, avail = _json_list(d["products_json"]), _json_list(d["consented_products_json"]), _json_list(d["available_products_json"])
        has_tx = enrollment_allows(r, "transactions")
        d.update({
            "products": prods,
            "consented_products": cons,
            "available_products": avail,
            "can_sync_transactions": has_tx,
            "can_sync_investments": enrollment_allows(r, "investments"),
            # Only offered when Plaid says the bank supports transactions but the user never consented to them.
            "can_add_transactions": bool((prods or cons) and not has_tx and "transactions" in avail),
            "holdings_only": bool((prods or cons) and not has_tx and "investments" in (set(prods) | set(cons))),
        })
        for k in ("products_json", "consented_products_json", "available_products_json"):
            d.pop(k, None)
        out.append({**d, "accounts": [dict(a) for a in accs]})
    return out


def _local_account_candidates(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [
        dict(r) for r in conn.execute(
            "SELECT id, name, institution, type, mask, is_active FROM accounts WHERE COALESCE(is_demo, 0) = 0"
        ).fetchall()
    ]


def _taken_local_ids(conn: sqlite3.Connection, exclude_pa: int | None = None) -> set[int]:
    taken = {
        int(r[0]) for r in conn.execute(
            "SELECT local_account_id FROM plaid_accounts WHERE local_account_id IS NOT NULL AND id != ?", (exclude_pa or -1,)
        ).fetchall()
    }
    try:
        taken |= {int(r[0]) for r in conn.execute("SELECT local_account_id FROM teller_accounts WHERE local_account_id IS NOT NULL").fetchall()}
    except sqlite3.Error:
        pass
    return taken


def _find_local_for_plaid(conn: sqlite3.Connection, pa: Any, inst_name: str) -> int | None:
    lid = match_local_account(
        {"name": pa["name"], "type": pa["type"], "subtype": pa["subtype"], "mask": pa["last_four"]},
        inst_name, _local_account_candidates(conn), _taken_local_ids(conn, int(pa["id"])),
    )
    return int(lid) if lid is not None else None


def _create_local_for_plaid(conn: sqlite3.Connection, pa: Any, inst_name: str) -> int:
    ltype = _map_plaid_local_type(pa["type"], pa["subtype"])
    suffix = f" (••{pa['last_four']})" if pa["last_four"] else ""
    cur = conn.execute(
        "INSERT INTO accounts (name, institution, type, balance, mask, is_active, is_demo) VALUES (?, ?, ?, 0, ?, 1, 0)",
        (f"{pa['name']}{suffix}", inst_name, ltype, pa["last_four"] or ""),
    )
    return int(cur.lastrowid)


def collapse_twin_plaid_rows(conn: sqlite3.Connection, *, allow_linked_twins: bool = False) -> dict[str, Any]:
    """Two Plaid rows for the same real bank account (every extra Item for a bank makes one): keep one, drop the rest.

    Only the mapping rows go. Local accounts, transactions and holdings are never touched, and an Item left with
    no accounts is marked "replaced" (the user disconnects it at Plaid). Twins that are linked to two different
    local accounts are left alone unless allow_linked_twins (the Repair tool, which merges those accounts after).
    Which row stays: plaid_rules.pick_keeper. Does not commit.
    Returns {collapsed: [...], skipped: [...], merged_into: {removed_row_id: kept_row_id}, replaced_enrollments: [...]}.
    """
    rows = conn.execute(
        """SELECT pa.id, pa.enrollment_id, pa.name, pa.type, pa.subtype, pa.last_four, COALESCE(pa.persistent_account_id, '') AS pid,
                  pa.local_account_id, COALESCE(pa.last_synced_at, '') AS synced,
                  e.institution_name, COALESCE(e.institution_id, '') AS inst_id, e.status, COALESCE(e.last_error, '') AS last_error,
                  COALESCE(e.linked_at, '') AS linked_at,
                  (SELECT COUNT(*) FROM accounts a WHERE a.id = pa.local_account_id) AS local_exists
           FROM plaid_accounts pa JOIN plaid_enrollments e ON e.id = pa.enrollment_id ORDER BY pa.id"""
    ).fetchall()

    def _desc(r: Any) -> dict[str, Any]:
        return {"persistent_account_id": r["pid"], "name": r["name"], "type": r["type"], "subtype": r["subtype"],
                "mask": r["last_four"], "inst_name": r["institution_name"], "inst_id": r["inst_id"]}

    groups: list[list[Any]] = []
    for r in rows:
        for g in groups:
            # Two accounts inside ONE Item are different accounts (Plaid gives each its own id), however alike they look:
            # only rows from different Items can be copies of each other.
            if same_real_account(_desc(g[0]), _desc(r)) and all(int(m["enrollment_id"]) != int(r["enrollment_id"]) for m in g):
                g.append(r)
                break
        else:
            groups.append([r])

    def _weight(lid: Any) -> int:
        if lid is None:
            return 0
        n = int(conn.execute("SELECT COUNT(*) FROM transactions WHERE account_id = ?", (lid,)).fetchone()[0])
        n += int(conn.execute("SELECT COUNT(*) FROM holdings WHERE account_id = ?", (lid,)).fetchone()[0])
        return n

    out: dict[str, Any] = {"collapsed": [], "skipped": [], "merged_into": {}, "replaced_enrollments": []}
    touched: set[int] = set()
    for g in groups:
        if len(g) < 2:
            continue
        linked_ids = {int(r["local_account_id"]) for r in g if r["local_account_id"] is not None and int(r["local_exists"])}
        if len(linked_ids) > 1 and not allow_linked_twins:
            out["skipped"].append({"reason": "the same bank account is linked to two of your accounts; run Repair to merge them",
                                   "ids": [int(r["id"]) for r in g], "name": g[0]["name"]})
            continue
        keeper_key = pick_keeper([
            {"key": int(r["id"]), "linked": bool(r["local_account_id"] is not None and int(r["local_exists"])),
             "healthy": enrollment_healthy(r["status"], r["last_error"]), "weight": _weight(r["local_account_id"]),
             "synced": bool(r["synced"]), "linked_at": r["linked_at"]}
            for r in g
        ])
        keeper = next(r for r in g if int(r["id"]) == keeper_key)
        gone = [r for r in g if int(r["id"]) != int(keeper["id"])]
        for r in gone:
            conn.execute("DELETE FROM plaid_accounts WHERE id = ?", (int(r["id"]),))
            out["merged_into"][int(r["id"])] = int(keeper["id"])
            touched.add(int(r["enrollment_id"]))
        out["collapsed"].append({
            "name": keeper["name"], "mask": keeper["last_four"], "institution": keeper["institution_name"],
            "kept_row": int(keeper["id"]), "kept_enrollment": int(keeper["enrollment_id"]), "rows_removed": len(gone),
        })
    for eid in sorted(touched):
        if int(conn.execute("SELECT COUNT(*) FROM plaid_accounts WHERE enrollment_id = ?", (eid,)).fetchone()[0]) == 0:
            conn.execute(
                "UPDATE plaid_enrollments SET status = 'replaced', last_error = ? WHERE id = ?",
                ("Duplicate of another connection to the same bank. Disconnect it to free the Plaid slot.", eid),
            )
            out["replaced_enrollments"].append(eid)
    return out


def backfill_account_masks(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """A local account made by hand has no last four, so a re-link could never recognise it. Once a Plaid row is linked
    to it, give it that row's last four (only when empty, never on a locked account). Does not commit.

    A last four that several different accounts at one bank all report (a credit union's single member number) does
    not tell accounts apart, so it is never copied: it would make unrelated accounts look like duplicates."""
    filled: list[dict[str, Any]] = []
    seen: dict[tuple[str, str], int] = {}
    for sr in conn.execute("SELECT pa.last_four AS m, e.institution_name AS i FROM plaid_accounts pa JOIN plaid_enrollments e ON e.id = pa.enrollment_id").fetchall():
        k = (norm_inst(sr["i"]), str(sr["m"] or "").strip())
        seen[k] = seen.get(k, 0) + 1
    for r in conn.execute(
        """SELECT a.id, a.name, pa.last_four, e.institution_name AS inst FROM plaid_accounts pa JOIN accounts a ON a.id = pa.local_account_id
           JOIN plaid_enrollments e ON e.id = pa.enrollment_id
           WHERE TRIM(COALESCE(pa.last_four, '')) != '' AND TRIM(COALESCE(a.mask, '')) = '' AND COALESCE(a.is_demo, 0) = 0
           ORDER BY pa.id"""
    ).fetchall():
        if seen.get((norm_inst(r["inst"]), str(r["last_four"]).strip()), 0) > 1:
            continue
        if get_lock_info(conn, "accounts", int(r["id"])):
            continue
        if conn.execute("UPDATE accounts SET mask = ? WHERE id = ? AND TRIM(COALESCE(mask, '')) = ''", (str(r["last_four"]).strip(), int(r["id"]))).rowcount:
            filled.append({"account_id": int(r["id"]), "name": r["name"], "mask": str(r["last_four"]).strip()})
    return filled


def heal_plaid_links(conn: sqlite3.Connection) -> dict[str, Any]:
    """Repair Plaid -> local account links that were lost (account deleted/restored, FK SET NULL). Never creates.

    Also folds twin rows (the same real account held by several Items) into one, so a stale copy can never
    claim or create a second local account, and fills a linked account's missing last four.
    Only rows that have synced before are re-matched, so an account the user left Unmapped on purpose
    (update_plaid_account clears last_synced_at) or a brand-new link waiting for "+ Add Missing" is untouched.
    Does not commit.
    """
    dangling = conn.execute(
        "UPDATE plaid_accounts SET local_account_id = NULL WHERE local_account_id IS NOT NULL AND local_account_id NOT IN (SELECT id FROM accounts)"
    ).rowcount
    twins = collapse_twin_plaid_rows(conn)
    relinked = 0
    for pa in conn.execute(
        """SELECT pa.*, e.institution_name AS inst FROM plaid_accounts pa JOIN plaid_enrollments e ON e.id = pa.enrollment_id
           WHERE pa.local_account_id IS NULL AND pa.sync_enabled = 1 AND COALESCE(pa.last_synced_at, '') != ''
             AND e.status != 'replaced'"""
    ).fetchall():
        lid = _find_local_for_plaid(conn, pa, str(pa["inst"] or ""))
        if lid is not None:
            conn.execute("UPDATE plaid_accounts SET local_account_id = ? WHERE id = ?", (lid, int(pa["id"])))
            relinked += 1
    masks = backfill_account_masks(conn)
    return {
        "dangling_cleared": int(dangling or 0), "relinked": relinked,
        "twins_collapsed": sum(int(c["rows_removed"]) for c in twins["collapsed"]), "twins_skipped": len(twins["skipped"]),
        "masks_filled": len(masks), "masks": masks,
    }


def create_missing_plaid_local_accounts(conn: sqlite3.Connection, enrollment_id: int) -> dict[str, Any]:
    enr = conn.execute("SELECT institution_name FROM plaid_enrollments WHERE id = ?", (enrollment_id,)).fetchone()
    if not enr:
        return {"ok": False, "error": "Enrollment not found."}
    # A stale connection to a bank we already have must fold into its twin first: its rows would otherwise find
    # the twin's local account "taken" and make a brand-new one (the repeated Robinhood brokerage accounts).
    collapse_twin_plaid_rows(conn)
    unmapped = conn.execute(
        "SELECT * FROM plaid_accounts WHERE enrollment_id = ? AND local_account_id IS NULL",
        (enrollment_id,),
    ).fetchall()
    created = linked = 0
    for pa in unmapped:
        # Re-link / second Link of the same bank: attach to the account we already have, create only as a last resort.
        lid = _find_local_for_plaid(conn, pa, enr["institution_name"])
        if lid is not None:
            linked += 1
        else:
            lid = _create_local_for_plaid(conn, pa, enr["institution_name"])
            created += 1
        conn.execute("UPDATE plaid_accounts SET local_account_id = ?, sync_enabled = 1 WHERE id = ?", (lid, pa["id"]))
    conn.commit()
    return {"ok": True, "created_count": created, "linked_count": linked}


def update_plaid_account(conn: sqlite3.Connection, pa_id: int, patch: dict[str, Any]) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM plaid_accounts WHERE id = ?", (pa_id,)).fetchone()
    if not row:
        return {"ok": False, "error": "Account not found."}
    sync_on = int(bool(patch["sync_enabled"])) if "sync_enabled" in patch else int(row["sync_enabled"])
    local_id = row["local_account_id"]
    clear_synced = False
    if patch.get("create_local"):
        kept = collapse_twin_plaid_rows(conn)["merged_into"].get(int(pa_id))
        if kept is not None:  # this row was a stale copy of an account we already have: nothing to create
            conn.commit()
            kr = conn.execute("SELECT local_account_id FROM plaid_accounts WHERE id = ?", (kept,)).fetchone()
            return {"ok": True, "id": kept, "merged_into": kept, "sync_enabled": True, "local_account_id": kr["local_account_id"] if kr else None}
        enr = conn.execute("SELECT institution_name FROM plaid_enrollments WHERE id = ?", (row["enrollment_id"],)).fetchone()
        inst_name = enr["institution_name"] if enr else ""
        local_id = _find_local_for_plaid(conn, row, inst_name) or _create_local_for_plaid(conn, row, inst_name)
    elif "local_account_id" in patch:
        local_id = int(patch["local_account_id"]) if patch["local_account_id"] else None
        # Deliberately unmapped: stop heal_plaid_links from quietly re-attaching it.
        clear_synced = local_id is None
    conn.execute("UPDATE plaid_accounts SET sync_enabled = ?, local_account_id = ? WHERE id = ?", (sync_on, local_id, pa_id))
    if clear_synced:
        conn.execute("UPDATE plaid_accounts SET last_synced_at = '' WHERE id = ?", (pa_id,))
    conn.commit()
    return {"ok": True, "id": pa_id, "sync_enabled": bool(sync_on), "local_account_id": local_id}


def delete_plaid_enrollment(conn: sqlite3.Connection, enrollment_id: int) -> dict[str, Any]:
    row = conn.execute("SELECT access_token, COALESCE(app_slot, 'primary') AS app_slot FROM plaid_enrollments WHERE id = ?", (enrollment_id,)).fetchone()
    if row and row["access_token"]:
        try:
            PlaidClient(slot=str(row["app_slot"] or "primary")).post("/item/remove", {}, access_token=row["access_token"])
        except Exception:
            pass
    conn.execute("DELETE FROM plaid_accounts WHERE enrollment_id = ?", (enrollment_id,))
    conn.execute("DELETE FROM plaid_enrollments WHERE id = ?", (enrollment_id,))
    conn.commit()
    return {"ok": True}


def _plaid_clean_enabled(conn: sqlite3.Connection | None) -> bool:
    if conn is None:
        return True
    try:
        r = conn.execute("SELECT value FROM settings WHERE key = 'plaid_clean_descriptions'").fetchone()
        if r is None:
            return True
        return str(r[0] or "").strip().lower() not in ("false", "0", "no", "off")
    except Exception:
        return True


def normalize_plaid_transaction(
    raw_tx: dict[str, Any],
    account_type: str,
    rules: list[dict[str, Any]],
    *,
    clean_descriptions: bool = False,
) -> dict[str, Any] | None:
    ext_id = str(raw_tx.get("transaction_id") or "").strip()
    if not ext_id:
        return None
    try:
        raw_amt = float(raw_tx.get("amount") or 0.0)
    except (TypeError, ValueError):
        return None
    if abs(raw_amt) < 0.005:
        return None
    tx_date = parse_date_flex(raw_tx.get("date") or raw_tx.get("authorized_date")) or dt.date.today().isoformat()
    raw_desc = str(raw_tx.get("name") or raw_tx.get("merchant_name") or "Transaction").strip()
    raw_merch = str(raw_tx.get("merchant_name") or "").strip()
    desc = raw_desc
    merchant = (raw_merch or raw_desc)[:120]
    raw_note = ""
    if clean_descriptions:
        from .plaid_clean import clean_plaid_description
        parsed = clean_plaid_description(raw_desc, raw_merch)
        desc = parsed["description"]
        merchant = parsed["merchant"]
        if parsed["changed"]:
            meta_bits = [f"Raw: {parsed['raw_text']}"]
            if parsed.get("card_last4"):
                meta_bits.append(f"Card #{parsed['card_last4']}")
            raw_note = " • ".join(meta_bits)
    status = "pending" if raw_tx.get("pending") else "posted"
    is_liab = str(account_type or "").lower() in LIABILITY_ACCOUNT_TYPES
    # Plaid sign convention: positive = outflow/charge, negative = inflow/payment/refund
    if raw_amt > 0:
        tx_type = "expense"
    else:
        tx_type = "payment" if is_liab else "income"
    amt = round(abs(raw_amt), 2)
    fallback_cat = "Income" if tx_type == "income" else ("Credit Card Payment" if tx_type == "payment" else "Other")
    cat, _, _ = apply_rules(
        f"{desc} {merchant} {raw_desc}",
        rules,
        fallback_cat=fallback_cat,
        default_type=tx_type,
        merchant=merchant,
        amount=amt,
    )
    return {
        "external_id": f"plaid:{ext_id}",
        "date": tx_date,
        "description": desc,
        "merchant": merchant,
        "notes": raw_note,
        "type": tx_type,
        "amount": amt,
        "category": cat,
        "status": status,
    }


def clean_existing_plaid_transactions(conn: sqlite3.Connection, *, dry_run: bool = False) -> dict[str, Any]:
    """Retroactively apply clean_plaid_description() to ALL noisy bank/Plaid/OFX transactions & subscriptions."""
    from .plaid_clean import clean_plaid_description
    import re as _re_cl
    _noisy_re = _re_cl.compile(
        r"(\d{10,16}\[|\*[-+]?\d+(?:\.\d+)?\*|/\s*[A-Z]{2,}|\bDate\s+\d{1,4}[/-]\d{1,2}|\bCard\s+\d{1,4}\s*#|^\s*(?:withdrawal|deposit|ext\.?\s*withdrawal|electronic\s+(?:withdrawal|deposit)|ach\s+(?:debit|credit|withdrawal|deposit)|pos\s+(?:debit|purchase)|purchase\s+visa|recurring\s+(?:withdrawal|payment))\b)",
        _re_cl.IGNORECASE,
    )
    rows = conn.execute(
        "SELECT id, source, description, merchant, notes, COALESCE(manual_override, 0) AS manual_override FROM transactions"
    ).fetchall()
    updated = 0
    sub_updated = 0
    previews: list[dict[str, Any]] = []
    for r in rows:
        if int(r["manual_override"] or 0) == 1:
            continue
        raw_desc = str(r["description"] or "")
        raw_merch = str(r["merchant"] or "")
        # Always clean Plaid rows; for CSV/OFX/other sources, only touch rows that clearly carry bank/OFX noise
        if str(r["source"] or "").lower() != "plaid" and not (_noisy_re.search(raw_desc) or _noisy_re.search(raw_merch)):
            continue
        parsed = clean_plaid_description(raw_desc, raw_merch)
        if not parsed["changed"]:
            continue
        if len(previews) < 12:
            previews.append({
                "id": int(r["id"]),
                "before": raw_desc,
                "after_desc": parsed["description"],
                "after_merchant": parsed["merchant"],
            })
        if not dry_run:
            old_notes = str(r["notes"] or "").strip()
            raw_line = f"Raw: {parsed['raw_text']}"
            new_notes = old_notes if "Raw:" in old_notes else (f"{old_notes}\n{raw_line}" if old_notes else raw_line)
            if parsed.get("card_last4") and f"#{parsed['card_last4']}" not in new_notes:
                new_notes = f"{new_notes} • Card #{parsed['card_last4']}"
            conn.execute(
                "UPDATE transactions SET description=?, merchant=?, notes=? WHERE id=?",
                (parsed["description"], parsed["merchant"], new_notes[:1000], int(r["id"])),
            )
        updated += 1
    # Also clean verbose OFX/bank-prefixed subscription & auto-bill names (e.g. "20261117000000[-7:MST]*-272.33*15**Withdrawal FIFTH THIRD BANK")
    try:
        sub_rows = conn.execute("SELECT id, name, notes FROM subscriptions").fetchall()
        for sr in sub_rows:
            raw_nm = str(sr["name"] or "")
            if not _noisy_re.search(raw_nm):
                continue
            parsed = clean_plaid_description(raw_nm, "")
            if not parsed["changed"] or not parsed["merchant"]:
                continue
            if len(previews) < 16:
                previews.append({"id": f"sub:{sr['id']}", "before": raw_nm, "after_desc": parsed["merchant"], "after_merchant": parsed["merchant"]})
            if not dry_run:
                old_sn = str(sr["notes"] or "").strip()
                raw_line = f"Raw: {raw_nm}"
                new_sn = old_sn if "Raw:" in old_sn else (f"{old_sn}\n{raw_line}" if old_sn else raw_line)
                conn.execute("UPDATE subscriptions SET name=?, notes=? WHERE id=?", (parsed["merchant"][:120], new_sn[:1000], int(sr["id"])))
            sub_updated += 1
    except Exception:
        pass
    if not dry_run and (updated > 0 or sub_updated > 0):
        conn.commit()
    return {"ok": True, "scanned": len(rows), "updated": updated, "subscriptions_updated": sub_updated, "dry_run": dry_run, "previews": previews}


def _dev_allow_overwrite_manual(conn: sqlite3.Connection) -> bool:
    try:
        r = conn.execute("SELECT value FROM settings WHERE key = 'dev_sync_allow_overwrite_manual'").fetchone()
        return bool(r and str(r[0] or "").strip().lower() in ("true", "1", "yes", "on"))
    except Exception:
        return False


def _apply_delta(conn: sqlite3.Connection, local_id: int, tx_type: str, amount: float, sign: int = 1, *, allow_overwrite: bool = False, is_new_tx: bool = False) -> bool:
    acc = conn.execute("SELECT type, COALESCE(balance_locked, 0) AS balance_locked FROM accounts WHERE id = ?", (local_id,)).fetchone()
    if not acc:
        return False
    # Password-locked accounts (Lock Vault) stay strictly frozen unless dev override is ON.
    if not allow_overwrite and get_lock_info(conn, "accounts", local_id):
        return False
    # Manually calibrated balance (`balance_locked = 1` after first import) is protected from
    # historical/modified/removed overwrites, BUT still adjusts when a brand-new transaction arrives!
    if not allow_overwrite and int(acc["balance_locked"] or 0) == 1 and not is_new_tx:
        return False
    is_liab = str(acc["type"] or "").lower() in LIABILITY_ACCOUNT_TYPES
    if is_liab:
        delta = amount if tx_type == "expense" else -amount
    else:
        delta = amount if tx_type in ("income", "deposit", "refund") else -amount
    conn.execute("UPDATE accounts SET balance = ROUND(balance + ?, 2) WHERE id = ?", (sign * delta, local_id))
    return True


def _auto_safe_repairs(conn: sqlite3.Connection, source: str) -> None:
    """Let small problems fix themselves after a sync (backup first, logged). Never raises."""
    try:
        from .auto_repair import run_safe_repairs
        run_safe_repairs(conn, source=source)
    except Exception:
        pass


def sync_all_plaid(conn: sqlite3.Connection | None = None, *, enrollment_id: int | None = None) -> dict[str, Any]:
    own = conn is None
    c = get_conn().__enter__() if own else conn
    cfg = get_plaid_config()
    imported = updated = removed_cnt = skipped_protected = matched = adopted = 0
    balances_updated = 0
    balance_locked_skipped = 0
    bal_locked_seen: set[int] = set()
    errors: list[dict[str, Any]] = []
    try:
        allow_overwrite = _dev_allow_overwrite_manual(c)
        clean_desc_on = _plaid_clean_enabled(c)
        rules = load_rules(c)
        heal_plaid_links(c)
        c.commit()
        q = "SELECT * FROM plaid_enrollments" + (" WHERE id = ?" if enrollment_id else "")
        enrs = c.execute(q, (enrollment_id,) if enrollment_id else ()).fetchall()
        for enr in enrs:
            eid = int(enr["id"])
            if str(enr["status"] or "") == "replaced":
                continue  # superseded by a newer link to the same bank; waiting to be disconnected
            enr_slot = _normalize_slot(enr["app_slot"] if "app_slot" in enr.keys() else "primary")
            client = PlaidClient(cfg, slot=enr_slot)
            tok = str(enr["access_token"] or "")
            mapped = {
                str(r["plaid_account_id"]): dict(r)
                for r in c.execute(
                    "SELECT pa.*, a.type AS local_type FROM plaid_accounts pa LEFT JOIN accounts a ON pa.local_account_id = a.id WHERE pa.enrollment_id = ? AND pa.sync_enabled = 1 AND pa.local_account_id IS NOT NULL",
                    (eid,),
                ).fetchall()
            }
            if not mapped:
                continue
            cursor = str(enr["sync_cursor"] or "")
            # A brand-new Item re-issues every transaction id. Its first sync may adopt an older row that is the same
            # transaction under a different id (re-link) instead of adding a copy; later syncs never do.
            fresh_item = not cursor
            adopt_pool: dict[int, list[dict[str, Any]]] = {}
            adopted_ids: set[int] = set()
            try:
                # Items linked before we tracked products: learn them once so an investments-only
                # Item (e.g. Robinhood) is never asked for /transactions/sync.
                if not _rk(enr, "products_json", "") and not _rk(enr, "consented_products_json", ""):
                    try:
                        store_item_info(c, eid, (client.post("/accounts/get", {}, access_token=tok) or {}).get("item"))
                        enr = c.execute("SELECT * FROM plaid_enrollments WHERE id = ?", (eid,)).fetchone()
                    except PlaidError as ipe:
                        if ipe.needs_relink:
                            raise
                tx_supported = enrollment_allows(enr, "transactions")
                has_more = tx_supported
                pages = 0
                while has_more and pages < 20:
                    pages += 1
                    payload: dict[str, Any] = {"count": 250}
                    if cursor:
                        payload["cursor"] = cursor
                    try:
                        res = client.post("/transactions/sync", payload, access_token=tok)
                    except PlaidError as tpe:
                        if is_product_unavailable(tpe.code, str(tpe)):
                            # Not a broken connection: this Item has no transactions consent (investments-only).
                            tx_supported = False
                            c.execute("UPDATE plaid_enrollments SET tx_supported = 0 WHERE id = ?", (eid,))
                            break
                        raise
                    for raw_tx in (res.get("added") or []) + (res.get("modified") or []):
                        paid = str(raw_tx.get("account_id") or "")
                        ma = mapped.get(paid)
                        if not ma:
                            continue
                        norm = normalize_plaid_transaction(
                            raw_tx,
                            ma.get("local_type") or ma.get("type") or "",
                            rules,
                            clean_descriptions=clean_desc_on,
                        )
                        if not norm:
                            continue
                        local_id = int(ma["local_account_id"])
                        ex = c.execute(
                            "SELECT id, date, type, amount, status, COALESCE(manual_override, 0) AS manual_override FROM transactions WHERE account_id = ? AND external_id = ?",
                            (local_id, norm["external_id"]),
                        ).fetchone()
                        if ex:
                            if not allow_overwrite and (int(ex["manual_override"] or 0) == 1 or get_lock_info(c, "transactions", int(ex["id"]), lock_date=str(ex["date"] or ""))):
                                skipped_protected += 1
                                continue
                            _apply_delta(c, local_id, ex["type"], float(ex["amount"]), -1, allow_overwrite=allow_overwrite)
                            c.execute(
                                "UPDATE transactions SET date=?, description=?, merchant=?, type=?, amount=?, status=? WHERE id=?",
                                (norm["date"], norm["description"], norm["merchant"], norm["type"], norm["amount"], norm["status"], ex["id"]),
                            )
                            if not _apply_delta(c, local_id, norm["type"], norm["amount"], +1, allow_overwrite=allow_overwrite):
                                bal_locked_seen.add(local_id)
                            updated += 1
                        else:
                            if fresh_item:
                                if local_id not in adopt_pool:
                                    adopt_pool[local_id] = [dict(r) for r in c.execute(
                                        "SELECT id, external_id, date, amount, type, description FROM transactions WHERE account_id = ? AND source = 'plaid' AND COALESCE(external_id, '') != '' ORDER BY id",
                                        (local_id,),
                                    ).fetchall()]
                                old_id = find_adoptable(norm, adopt_pool[local_id], adopted_ids)
                                if old_id is not None:
                                    c.execute("UPDATE transactions SET external_id = ?, status = ? WHERE id = ?", (norm["external_id"], norm["status"], int(old_id)))
                                    adopted_ids.add(int(old_id))
                                    adopted += 1
                                    continue
                            c.execute(
                                """INSERT INTO transactions (date, account_id, description, merchant, category, type, amount, source, external_id, status, notes, manual_override, is_demo)
                                   VALUES (?, ?, ?, ?, ?, ?, ?, 'plaid', ?, ?, ?, 0, 0)""",
                                (norm["date"], local_id, norm["description"], norm["merchant"], norm["category"], norm["type"], norm["amount"], norm["external_id"], norm["status"], norm.get("notes") or ""),
                            )
                            if not _apply_delta(c, local_id, norm["type"], norm["amount"], +1, allow_overwrite=allow_overwrite, is_new_tx=True):
                                bal_locked_seen.add(local_id)
                            imported += 1
                    for rem in res.get("removed") or []:
                        rid = f"plaid:{rem.get('transaction_id') or ''}"
                        ex = c.execute("SELECT id, date, account_id, type, amount, COALESCE(manual_override, 0) AS manual_override FROM transactions WHERE external_id = ?", (rid,)).fetchone()
                        if ex:
                            if not allow_overwrite and (int(ex["manual_override"] or 0) == 1 or get_lock_info(c, "transactions", int(ex["id"]), lock_date=str(ex["date"] or ""))):
                                skipped_protected += 1
                                continue
                            _apply_delta(c, int(ex["account_id"]), ex["type"], float(ex["amount"]), -1, allow_overwrite=allow_overwrite)
                            c.execute("DELETE FROM transactions WHERE id = ?", (ex["id"],))
                            removed_cnt += 1
                    cursor = str(res.get("next_cursor") or cursor)
                    has_more = bool(res.get("has_more"))
                c.execute("UPDATE plaid_enrollments SET sync_cursor = ?, status = 'active', last_error = '' WHERE id = ?", (cursor, eid))
                c.execute("UPDATE plaid_accounts SET last_synced_at = datetime('now') WHERE enrollment_id = ? AND sync_enabled = 1", (eid,))
                # Pull LIVE account balances from Plaid (/accounts/balance/get -> fallback /accounts/get)
                if cfg.get("sync_balances", True):
                    try:
                        try:
                            b_res = client.post("/accounts/balance/get", {}, access_token=tok)
                        except PlaidError:
                            b_res = client.post("/accounts/get", {}, access_token=tok)
                        store_item_info(c, eid, b_res.get("item"))
                        for p_acc in (b_res.get("accounts") or []):
                            paid = str(p_acc.get("account_id") or "")
                            ma = mapped.get(paid)
                            if not ma:
                                continue
                            cur_bal = (p_acc.get("balances") or {}).get("current")
                            if cur_bal is None:
                                continue
                            try:
                                bal_val = round(float(cur_bal), 2)
                            except (TypeError, ValueError):
                                continue
                            local_id = int(ma["local_account_id"])
                            arow = c.execute(
                                "SELECT balance, COALESCE(balance_locked, 0) AS balance_locked FROM accounts WHERE id = ?",
                                (local_id,),
                            ).fetchone()
                            if not arow:
                                continue
                            if not allow_overwrite and (int(arow["balance_locked"] or 0) == 1 or get_lock_info(c, "accounts", local_id)):
                                bal_locked_seen.add(local_id)
                                continue
                            if abs(float(arow["balance"] or 0.0) - bal_val) >= 0.005:
                                c.execute("UPDATE accounts SET balance = ? WHERE id = ?", (bal_val, local_id))
                                balances_updated += 1
                    except PlaidError:
                        # Non-fatal: transactions already synced cleanly
                        pass
                c.commit()
            except PlaidError as pe:
                new_st = "needs_relink" if pe.needs_relink else "error"
                c.execute("UPDATE plaid_enrollments SET status = ?, last_error = ? WHERE id = ?", (new_st, str(pe), eid))
                c.commit()
                errors.append({"enrollment_id": eid, "error": str(pe), "needs_relink": pe.needs_relink})
        # Also pull investment holdings, prices & IRA contributions for any brokerage/IRA/401(k) enrollments
        inv_res = sync_plaid_investments(c, enrollment_id=enrollment_id, days=90)
        matched_loan_payments = 0
        auto_categorized = 0
        auto_merged_duplicates = 0
        if imported or updated:
            mres = match_transfers(c)
            matched = int(mres.get("matched_pairs") or 0)
            lres = match_loan_payments(c, require_enabled=True)
            matched_loan_payments = int(lres.get("matched_payments") or 0)
            try:
                from .dup_automation import run_post_sync_automations
                cres = run_post_sync_automations(c, "plaid_sync")
                auto_categorized = int(cres.get("updated") or 0)
                auto_merged_duplicates = int(cres.get("merged") or 0)
            except Exception:
                auto_categorized = 0
                auto_merged_duplicates = 0
            c.commit()
        balance_locked_skipped = len(bal_locked_seen)
        summary = {
            "imported": imported,
            "updated": updated,
            "adopted": adopted + int(inv_res.get("adopted") or 0),
            "removed": removed_cnt,
            "balances_updated": balances_updated + int(inv_res.get("balances_updated") or 0),
            "holdings_synced": int(inv_res.get("holdings_synced") or 0),
            "inv_transactions_imported": int(inv_res.get("inv_transactions_imported") or 0),
            "ira_contributions_added": int(inv_res.get("ira_contributions_added") or 0),
            "skipped_protected": skipped_protected,
            "balance_locked_skipped": balance_locked_skipped,
            "matched_transfers": matched,
            "matched_loan_payments": matched_loan_payments,
            "auto_categorized": auto_categorized,
            "auto_merged_duplicates": auto_merged_duplicates,
            "errors": len(errors),
        }
        changed = bool(
            imported or updated or adopted or removed_cnt or balances_updated or auto_merged_duplicates
            or inv_res.get("adopted") or inv_res.get("holdings_synced") or inv_res.get("inv_transactions_imported") or inv_res.get("ira_contributions_added")
        )
        early_matched = 0
        gig_logged = 0
        if imported or updated:
            try:
                from .subscriptions import reconcile_early_payments
                early_matched = int((reconcile_early_payments(c) or {}).get("matched_count") or 0)
            except Exception:
                pass
            try:
                from .gig_platforms import reconcile_gig_deposits
                gig_logged = int((reconcile_gig_deposits(c) or {}).get("logged_count") or 0)
            except Exception:
                pass
        summary["early_payments_matched"] = early_matched
        summary["gig_deposits_logged"] = gig_logged
        _record_sync_meta("error" if errors and not changed else "ok", errors[0]["error"] if errors else "", summary, dirty_push=changed)
        _auto_safe_repairs(c, "sync")
        return {"ok": True, **summary, "sync_needed": changed, "errors": errors}
    finally:
        if own:
            c.close()


def sync_plaid_investments(
    conn: sqlite3.Connection | None = None,
    *,
    enrollment_id: int | None = None,
    days: int = 90,
) -> dict[str, Any]:
    """Sync live brokerage / IRA / 401(k) holdings, prices, transactions & IRA contributions from Plaid."""
    own = conn is None
    c = get_conn().__enter__() if own else conn
    cfg = get_plaid_config()
    holdings_synced = 0
    k401_synced = 0
    inv_tx_imported = 0
    ira_contrib_added = 0
    inv_adopted = 0
    balances_updated = 0
    skipped_items = 0
    errors: list[dict[str, Any]] = []
    today_iso = dt.date.today().isoformat()
    start_iso = (dt.date.today() - dt.timedelta(days=max(7, min(730, int(days or 90))))).isoformat()
    try:
        allow_overwrite = _dev_allow_overwrite_manual(c)
        q = "SELECT * FROM plaid_enrollments" + (" WHERE id = ?" if enrollment_id else "")
        enrs = c.execute(q, (enrollment_id,) if enrollment_id else ()).fetchall()
        for enr in enrs:
            eid = int(enr["id"])
            if str(enr["status"] or "") == "replaced":
                continue
            if not enrollment_allows(enr, "investments"):
                skipped_items += 1  # Item has no investments consent: never ask Plaid for holdings
                continue
            enr_slot = _normalize_slot(enr["app_slot"] if "app_slot" in enr.keys() else "primary")
            client = PlaidClient(cfg, slot=enr_slot)
            tok = str(enr["access_token"] or "")
            mapped_rows = c.execute(
                """SELECT pa.*, a.type AS local_type, COALESCE(a.balance_locked, 0) AS balance_locked, a.balance AS local_balance
                   FROM plaid_accounts pa
                   LEFT JOIN accounts a ON pa.local_account_id = a.id
                   WHERE pa.enrollment_id = ? AND pa.sync_enabled = 1 AND pa.local_account_id IS NOT NULL""",
                (eid,),
            ).fetchall()
            inv_mapped = {
                str(r["plaid_account_id"]): dict(r)
                for r in mapped_rows
                if str(r["type"] or "").lower() == "investment"
                or str(r["local_type"] or "").lower() in ("brokerage", "roth_ira", "traditional_ira", "401k", "crypto")
            }
            if not inv_mapped:
                skipped_items += 1
                continue

            # 1) Pull live holdings + securities + balances
            try:
                h_res = client.post("/investments/holdings/get", {}, access_token=tok)
            except PlaidError as pe:
                if is_product_unavailable(pe.code, str(pe)):
                    skipped_items += 1
                    continue
                errors.append({"enrollment_id": eid, "error": str(pe), "needs_relink": pe.needs_relink})
                continue

            sec_map = {
                str(s.get("security_id") or ""): s
                for s in (h_res.get("securities") or [])
                if s.get("security_id")
            }
            for p_acc in (h_res.get("accounts") or []):
                paid = str(p_acc.get("account_id") or "")
                ma = inv_mapped.get(paid)
                if not ma:
                    continue
                cur_bal = (p_acc.get("balances") or {}).get("current")
                if cur_bal is None:
                    continue
                try:
                    bal_val = round(float(cur_bal), 2)
                except (TypeError, ValueError):
                    continue
                local_id = int(ma["local_account_id"])
                if not allow_overwrite and (int(ma.get("balance_locked") or 0) == 1 or get_lock_info(c, "accounts", local_id)):
                    continue
                if abs(float(ma.get("local_balance") or 0.0) - bal_val) >= 0.005:
                    c.execute("UPDATE accounts SET balance = ? WHERE id = ?", (bal_val, local_id))
                    balances_updated += 1
                # Snapshot daily balance for portfolio/account history chart
                c.execute(
                    """INSERT INTO balance_snapshots (account_id, date, balance)
                       VALUES (?, ?, ?)
                       ON CONFLICT(date, account_id) DO UPDATE SET balance = excluded.balance""",
                    (local_id, today_iso, bal_val),
                )

            for h in (h_res.get("holdings") or []):
                paid = str(h.get("account_id") or "")
                ma = inv_mapped.get(paid)
                if not ma:
                    continue
                local_id = int(ma["local_account_id"])
                ltype = str(ma.get("local_type") or "brokerage").lower()
                sec = sec_map.get(str(h.get("security_id") or "")) or {}
                symbol = str(sec.get("ticker_symbol") or sec.get("name") or h.get("security_id") or "HOLDING").strip().upper()[:24]
                name = str(sec.get("name") or symbol).strip()[:120]
                is_cash = bool(sec.get("is_cash_equivalent"))
                asset_type = _map_plaid_asset_type(str(sec.get("type") or ""), is_cash=is_cash)
                qty = float(h.get("quantity") or 0.0)
                price = float(h.get("institution_price") or sec.get("close_price") or 0.0)
                inst_val = float(h.get("institution_value") or (qty * price) or 0.0)
                cost_basis = h.get("cost_basis")
                avg_cost = round(float(cost_basis) / qty, 4) if (cost_basis is not None and qty > 0) else 0.0
                if price <= 0 and qty > 0 and inst_val > 0:
                    price = round(inst_val / qty, 4)
                price = round(price, 4)
                qty = round(qty, 6)

                ex_h = c.execute(
                    "SELECT id FROM holdings WHERE account_id = ? AND UPPER(symbol) = ?",
                    (local_id, symbol),
                ).fetchone()
                if ex_h:
                    c.execute(
                        """UPDATE holdings SET name=?, asset_type=?, shares=?, avg_cost=?, current_price=?, updated_at=datetime('now')
                           WHERE id=?""",
                        (name, asset_type, qty, avg_cost if avg_cost > 0 else 0.0, price, ex_h["id"]),
                    )
                else:
                    c.execute(
                        """INSERT INTO holdings (account_id, symbol, name, asset_type, shares, avg_cost, current_price, notes, is_demo)
                           VALUES (?, ?, ?, ?, ?, ?, ?, 'Synced via Plaid', 0)""",
                        (local_id, symbol, name, asset_type, qty, avg_cost, price),
                    )
                holdings_synced += 1

                # Mirror 401(k) positions into four01k_holdings for the 401(k) view
                if ltype == "401k":
                    ex_4 = c.execute("SELECT id FROM four01k_holdings WHERE UPPER(ticker) = ?", (symbol,)).fetchone()
                    bal_4 = round(inst_val if inst_val > 0 else (qty * price), 2)
                    if ex_4:
                        c.execute(
                            "UPDATE four01k_holdings SET name=?, shares=?, price=?, balance=?, updated_at=datetime('now') WHERE id=?",
                            (name, qty, price, bal_4, ex_4["id"]),
                        )
                    else:
                        c.execute(
                            "INSERT INTO four01k_holdings (ticker, name, asset_class, shares, price, balance, notes, is_demo) VALUES (?, ?, ?, ?, ?, ?, 'Synced via Plaid', 0)",
                            (symbol, name, "Cash" if is_cash else "US Equity", qty, price, bal_4),
                        )
                    k401_synced += 1

            # 2) Pull investment transactions (buys, sells, dividends, fees, IRA contributions)
            try:
                tx_res = client.post(
                    "/investments/transactions/get",
                    {"start_date": start_iso, "end_date": today_iso, "options": {"count": 250, "offset": 0}},
                    access_token=tok,
                )
                tx_secs = {str(s.get("security_id") or ""): s for s in (tx_res.get("securities") or []) if s.get("security_id")}
                # A new Item re-issues every investment transaction id. A row we already hold whose id this response no
                # longer returns, and that is otherwise identical, is the same trade under its old id: adopt it, don't copy it.
                returned_ids = {f"plaid_inv:{str(i.get('investment_transaction_id') or '').strip()}" for i in (tx_res.get("investment_transactions") or [])}
                tx_pool: dict[int, list[dict[str, Any]]] = {}
                ira_pool: dict[int, list[dict[str, Any]]] = {}
                tx_claimed: set[int] = set()
                ira_claimed: set[int] = set()
                adopt_ok = _linked_within(_rk(enr, "linked_at", ""), 14)  # ids are only re-issued by a new Link
                for itx in (tx_res.get("investment_transactions") or []):
                    paid = str(itx.get("account_id") or "")
                    ma = inv_mapped.get(paid)
                    if not ma:
                        continue
                    itx_id = str(itx.get("investment_transaction_id") or "").strip()
                    if not itx_id:
                        continue
                    ext_id = f"plaid_inv:{itx_id}"
                    local_id = int(ma["local_account_id"])
                    ltype = str(ma.get("local_type") or "brokerage").lower()
                    t_date = str(itx.get("date") or today_iso)[:10]
                    raw_amt = float(itx.get("amount") or 0.0)
                    amt = round(abs(raw_amt), 2)
                    it_type = str(itx.get("type") or "").lower()
                    it_sub = str(itx.get("subtype") or "").lower()
                    sec = tx_secs.get(str(itx.get("security_id") or "")) or {}
                    sym = str(sec.get("ticker_symbol") or "").strip().upper()
                    it_name = str(itx.get("name") or f"{it_type} {sym}").strip()[:140]
                    if amt <= 0 and it_type not in ("buy", "sell"):
                        continue

                    if it_sub in ("dividend", "interest") or "dividend" in it_name.lower():
                        tx_type, cat = "income", "Other Income"
                    elif it_type == "fee" or "fee" in it_sub:
                        tx_type, cat = "expense", "Taxes & Fees"
                    elif it_sub in ("contribution", "deposit") or (it_type == "cash" and raw_amt < 0):
                        tx_type, cat = "income", "Investment"
                    elif it_type in ("buy", "sell"):
                        tx_type, cat = ("expense" if it_type == "buy" else "income"), "Investment"
                    else:
                        tx_type, cat = ("income" if raw_amt < 0 else "expense"), "Investment"

                    ex_tx = c.execute(
                        "SELECT id FROM transactions WHERE account_id = ? AND external_id = ?",
                        (local_id, ext_id),
                    ).fetchone()
                    if not ex_tx and amt > 0:
                        if local_id not in tx_pool:
                            tx_pool[local_id] = [dict(r) for r in c.execute(
                                "SELECT id, external_id, date, amount, type, description FROM transactions WHERE account_id = ? AND source = 'plaid_inv' AND COALESCE(external_id, '') != '' ORDER BY id",
                                (local_id,),
                            ).fetchall()]
                        old_id = find_adoptable(
                            {"external_id": ext_id, "date": t_date, "amount": amt, "type": tx_type, "description": it_name},
                            tx_pool[local_id], tx_claimed, returned_ids,
                        ) if adopt_ok else None
                        if old_id is not None:
                            c.execute("UPDATE transactions SET external_id = ? WHERE id = ?", (ext_id, int(old_id)))
                            tx_claimed.add(int(old_id))
                            inv_adopted += 1
                        else:
                            c.execute(
                                """INSERT INTO transactions (date, account_id, description, merchant, category, type, amount, source, external_id, status, notes, manual_override, is_demo)
                                   VALUES (?, ?, ?, ?, ?, ?, ?, 'plaid_inv', ?, 'posted', ?, 0, 0)""",
                                (t_date, local_id, it_name, sym or "Brokerage", cat, tx_type, amt, ext_id, f"Plaid {it_type}/{it_sub}"),
                            )
                            inv_tx_imported += 1

                    # Auto-record IRA contributions toward annual Roth/Traditional IRA cap!
                    if ltype in ("roth_ira", "traditional_ira") and amt > 0:
                        is_contrib = (
                            "contribution" in it_sub
                            or "contribution" in it_name.lower()
                            or (it_type == "cash" and raw_amt < 0 and "dividend" not in it_sub and "interest" not in it_sub)
                        )
                        if is_contrib:
                            marker = f"[{ext_id}]"
                            ex_c = c.execute(
                                "SELECT id FROM ira_contributions WHERE notes LIKE ?",
                                (f"%{marker}%",),
                            ).fetchone()
                            if not ex_c and adopt_ok:
                                # Same contribution under the old Item's id: re-point its marker instead of counting it twice toward the cap.
                                if local_id not in ira_pool:
                                    ira_pool[local_id] = []
                                    for ir in c.execute(
                                        "SELECT id, notes, date, amount FROM ira_contributions WHERE account_id = ? AND notes LIKE '%[plaid_inv:%' ORDER BY id",
                                        (local_id,),
                                    ).fetchall():
                                        mk = _IRA_MARKER.search(str(ir["notes"] or ""))
                                        if mk:
                                            ira_pool[local_id].append({"id": ir["id"], "external_id": mk.group(1), "date": ir["date"], "amount": ir["amount"], "type": "", "description": "", "notes": ir["notes"]})
                                old_ira = find_adoptable({"external_id": ext_id, "date": t_date, "amount": amt, "type": "", "description": ""}, ira_pool[local_id], ira_claimed, returned_ids)
                                if old_ira is not None:
                                    prev = next(r for r in ira_pool[local_id] if r["id"] == old_ira)
                                    c.execute("UPDATE ira_contributions SET notes = ? WHERE id = ?", (str(prev["notes"]).replace(f"[{prev['external_id']}]", marker), int(old_ira)))
                                    ira_claimed.add(int(old_ira))
                                    inv_adopted += 1
                                    ex_c = {"id": old_ira}
                            if not ex_c:
                                try:
                                    tyear = int(t_date[:4])
                                except Exception:
                                    tyear = dt.date.today().year
                                ctype = "roth" if ltype == "roth_ira" else "traditional"
                                c.execute(
                                    """INSERT INTO ira_contributions (account_id, tax_year, date, amount, contribution_type, notes, is_demo)
                                       VALUES (?, ?, ?, ?, ?, ?, 0)""",
                                    (local_id, tyear, t_date, amt, ctype, f"Auto-synced from Plaid {marker}"),
                                )
                                ira_contrib_added += 1
            except PlaidError as ipe:
                if not is_product_unavailable(ipe.code, str(ipe)):
                    errors.append({"enrollment_id": eid, "error": f"Investment transactions: {ipe}"})

            c.execute("UPDATE plaid_accounts SET last_synced_at = datetime('now') WHERE enrollment_id = ? AND sync_enabled = 1", (eid,))
            c.commit()

        _auto_safe_repairs(c, "investments")
        return {
            "ok": True,
            "holdings_synced": holdings_synced,
            "k401_holdings_synced": k401_synced,
            "inv_transactions_imported": inv_tx_imported,
            "ira_contributions_added": ira_contrib_added,
            "adopted": inv_adopted,
            "balances_updated": balances_updated,
            "skipped_items": skipped_items,
            "errors": errors,
        }
    finally:
        if own:
            c.close()


def export_plaid_bundle(conn: sqlite3.Connection) -> dict[str, Any]:
    """Export Plaid keys & bank enrollments strictly for client-side E2EE snapshot sync."""
    cfg = get_plaid_config()
    enrs_out: list[dict[str, Any]] = []
    for er in conn.execute(
        "SELECT id, institution_name, access_token, item_id, status, COALESCE(app_slot, 'primary') AS app_slot, COALESCE(institution_id, '') AS institution_id, COALESCE(products_json, '') AS products_json, COALESCE(consented_products_json, '') AS consented_products_json, COALESCE(linked_at, '') AS linked_at FROM plaid_enrollments ORDER BY id ASC"
    ).fetchall():
        accs_out = []
        for ar in conn.execute(
            "SELECT plaid_account_id, COALESCE(persistent_account_id, '') AS persistent_account_id, local_account_id, name, type, subtype, last_four, sync_enabled FROM plaid_accounts WHERE enrollment_id = ? ORDER BY id ASC",
            (int(er["id"]),),
        ).fetchall():
            accs_out.append({
                "id": str(ar["plaid_account_id"] or ""),
                "account_id": str(ar["plaid_account_id"] or ""),  # the phone calls it account_id; write both
                "persistent_account_id": str(ar["persistent_account_id"] or ""),
                "local_account_id": str(ar["local_account_id"]) if ar["local_account_id"] is not None else "",
                "name": str(ar["name"] or ""),
                "type": str(ar["type"] or ""),
                "subtype": str(ar["subtype"] or ""),
                "last_four": str(ar["last_four"] or ""),
                "sync_enabled": bool(ar["sync_enabled"]),
            })
        enrs_out.append({
            "item_id": str(er["item_id"] or ""),
            "institution_name": str(er["institution_name"] or "Connected Bank"),
            "access_token": str(er["access_token"] or ""),
            "status": str(er["status"] or "active"),
            "app_slot": _normalize_slot(er["app_slot"]),
            "institution_id": str(er["institution_id"] or ""),
            "linked_at": clean_ts(er["linked_at"]),
            "products": _json_list(er["products_json"]),
            "consented_products": _json_list(er["consented_products_json"]),
            "accounts": accs_out,
        })
    return {
        "v": 2,
        "updated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "client_id": str(cfg.get("direct_client_id") or ""),
        "secret": str(cfg.get("direct_secret") or ""),
        "env": str(cfg.get("direct_env") or "production"),
        "secondary_enabled": bool(cfg.get("secondary_enabled")),
        "secondary_label": str(cfg.get("secondary_label") or "Plaid Dev Account 2"),
        "secondary_client_id": str(cfg.get("secondary_client_id") or ""),
        "secondary_secret": str(cfg.get("secondary_secret") or ""),
        "secondary_env": str(cfg.get("secondary_env") or "production"),
        "enrollments": enrs_out,
    }


def import_plaid_bundle(conn: sqlite3.Connection, bundle: dict[str, Any]) -> dict[str, Any]:
    """Merge decrypted E2EE Plaid keys & bank enrollments into local SQLite & plaid_local.json."""
    if not isinstance(bundle, dict):
        return {"ok": False, "imported_enrollments": 0, "updated_keys": False}
    updated_keys = False
    cid = str(bundle.get("client_id") or "").strip()
    sec = str(bundle.get("secret") or "").strip()
    env = str(bundle.get("env") or "production").strip()
    scid = str(bundle.get("secondary_client_id") or "").strip()
    ssec = str(bundle.get("secondary_secret") or "").strip()
    senv = str(bundle.get("secondary_env") or "production").strip()
    slbl = str(bundle.get("secondary_label") or "").strip()
    sen = bundle.get("secondary_enabled")
    cur_cfg = get_plaid_config()
    patch: dict[str, Any] = {}
    if cid and not cur_cfg.get("direct_client_id"):
        patch["direct_client_id"] = cid
    if sec and not cur_cfg.get("direct_secret"):
        patch["direct_secret"] = sec
    if env in PLAID_HOSTS and not cur_cfg.get("direct_client_id"):
        patch["direct_env"] = env
    if scid and not cur_cfg.get("secondary_client_id"):
        patch["secondary_client_id"] = scid
    if ssec and not cur_cfg.get("secondary_secret"):
        patch["secondary_secret"] = ssec
    if senv in PLAID_HOSTS and not cur_cfg.get("secondary_client_id"):
        patch["secondary_env"] = senv
    if slbl and (not cur_cfg.get("secondary_client_id") or cur_cfg.get("secondary_label") in ("", "Plaid Dev Account 2")):
        patch["secondary_label"] = slbl
    if sen is True and (scid or cur_cfg.get("secondary_client_id")):
        patch["secondary_enabled"] = True
    if patch:
        update_plaid_config(patch)
        updated_keys = True
    imported_enrs = 0
    imported_accs = 0
    enrs = bundle.get("enrollments") or []
    remote_replaced: list[int] = []
    for e in enrs:
        if not isinstance(e, dict):
            continue
        tok = str(e.get("access_token") or "").strip()
        if not tok:
            continue
        item_id = str(e.get("item_id") or "").strip()
        inst = str(e.get("institution_name") or "Connected Bank").strip()[:120]
        app_slot = _normalize_slot(e.get("app_slot"))
        inst_id = str(e.get("institution_id") or "").strip()
        linked_at = clean_ts(e.get("linked_at"))
        row = conn.execute(
            "SELECT id, status, COALESCE(app_slot, 'primary') AS app_slot, COALESCE(linked_at, '') AS linked_at FROM plaid_enrollments WHERE access_token = ? OR (item_id != '' AND item_id = ?) LIMIT 1",
            (tok, item_id),
        ).fetchone()
        if row and str(row["status"] or "") == "replaced":
            continue  # a stale bundle still lists an Item this device already replaced: don't pull accounts back
        if row:
            eid = int(row["id"])
            if app_slot == "secondary" and str(row["app_slot"] or "primary") != "secondary":
                conn.execute("UPDATE plaid_enrollments SET app_slot = 'secondary' WHERE id = ?", (eid,))
            if linked_at and not clean_ts(row["linked_at"]):
                conn.execute("UPDATE plaid_enrollments SET linked_at = ? WHERE id = ?", (linked_at, eid))
            if str(e.get("status") or "") == "replaced":
                remote_replaced.append(eid)  # applied below, once we know whether it still holds accounts here
        else:
            cur = conn.execute(
                "INSERT INTO plaid_enrollments (institution_name, access_token, item_id, status, app_slot, institution_id, linked_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (inst, tok, item_id, str(e.get("status") or "active"), app_slot, inst_id, linked_at),
            )
            eid = int(cur.lastrowid)
            imported_enrs += 1
            if str(e.get("status") or "") == "replaced":
                continue  # kept so it can be disconnected at Plaid, but it never takes accounts from a live Item
        store_item_info(conn, eid, {
            "products": e.get("products") or [], "consented_products": e.get("consented_products") or [],
        } if (e.get("products") or e.get("consented_products")) else {}, inst_id)
        remote_accs: list[dict[str, Any]] = []
        for a in e.get("accounts") or []:
            if not isinstance(a, dict):
                continue
            # desktop writes `id`, the phone writes `account_id`: accept every spelling
            pid = str(a.get("id") or a.get("account_id") or a.get("plaid_account_id") or "").strip()
            if not pid:
                continue
            lid_raw = a.get("local_account_id")
            lid = int(lid_raw) if str(lid_raw or "").isdigit() else None
            if lid is not None and not conn.execute("SELECT 1 FROM accounts WHERE id = ?", (lid,)).fetchone():
                lid = None
            remote_accs.append({
                "account_id": pid,
                "persistent_account_id": str(a.get("persistent_account_id") or "")[:120],
                "name": str(a.get("name") or "Account")[:120],
                "type": str(a.get("type") or "")[:40],
                "subtype": str(a.get("subtype") or "")[:40],
                "mask": str(a.get("last_four") or a.get("mask") or "")[:8],
                "_local_account_id": lid,
                "_sync_enabled": bool(a.get("sync_enabled", True)),
            })
        before = int(conn.execute("SELECT COUNT(*) FROM plaid_accounts").fetchone()[0])
        _place_plaid_accounts(conn, eid, inst, inst_id, remote_accs, via="bundle")
        imported_accs += max(0, int(conn.execute("SELECT COUNT(*) FROM plaid_accounts").fetchone()[0]) - before)
    # The other device already replaced these Items. Do the same here, but only once no account is left on them.
    for eid in remote_replaced:
        if int(conn.execute("SELECT COUNT(*) FROM plaid_accounts WHERE enrollment_id = ?", (eid,)).fetchone()[0]) == 0:
            conn.execute(
                "UPDATE plaid_enrollments SET status = 'replaced', last_error = ? WHERE id = ? AND status != 'replaced'",
                ("Replaced by a newer connection to the same bank. Disconnect it to free the Plaid slot.", eid),
            )
    conn.commit()
    return {"ok": True, "updated_keys": updated_keys, "imported_enrollments": imported_enrs, "imported_accounts": imported_accs}

