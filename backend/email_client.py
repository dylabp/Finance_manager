"""Local-first Live IMAP/SMTP Email Client for LifeLedger (optional SQLite cache).

Pure Python stdlib (imaplib, smtplib, email, ssl). ZERO external dependencies.

Privacy & Security Guarantee:
- NO emails, headers, bodies, folders, or attachments are EVER written to SQLite,
  backups, logs, or disk.
- Decrypted account passwords and short-TTL header/folder caches live strictly
  in volatile process RAM and are wiped on Lock, account deletion, or exit.
- Encrypted password envelopes in `email_accounts` are encrypted client-side
  with Web Crypto AES-256-GCM before reaching the backend.
"""

from __future__ import annotations

import base64
import datetime as dt
import email
import email.policy
import email.utils
import imaplib
import io
import mimetypes
import re
import smtplib
import ssl
import threading
import time
import zipfile
from email.header import decode_header, make_header
from email.message import EmailMessage
from typing import Any

# Provider presets (users can override host/port/TLS for custom servers)
PROVIDER_PRESETS: dict[str, dict[str, Any]] = {
    "gmail": {
        "label": "Gmail / Google Workspace",
        "imap_host": "imap.gmail.com", "imap_port": 993, "imap_tls": "ssl",
        "smtp_host": "smtp.gmail.com", "smtp_port": 465, "smtp_tls": "ssl",
        "note": "Requires a 16-character Google App Password (myaccount.google.com/apppasswords with 2-Step Verification enabled).",
    },
    "icloud": {
        "label": "iCloud Mail",
        "imap_host": "imap.mail.me.com", "imap_port": 993, "imap_tls": "ssl",
        "smtp_host": "smtp.mail.me.com", "smtp_port": 587, "smtp_tls": "starttls",
        "note": "Requires an Apple App-Specific Password (account.apple.com → Sign-In and Security).",
    },
    "outlook": {
        "label": "Outlook / Hotmail / Microsoft 365",
        "imap_host": "outlook.office365.com", "imap_port": 993, "imap_tls": "ssl",
        "smtp_host": "smtp.office365.com", "smtp_port": 587, "smtp_tls": "starttls",
        "note": "Some personal Outlook accounts disable basic password IMAP/SMTP in favor of OAuth2. Use an App Password if available.",
    },
    "yahoo": {
        "label": "Yahoo Mail",
        "imap_host": "imap.mail.yahoo.com", "imap_port": 993, "imap_tls": "ssl",
        "smtp_host": "smtp.mail.yahoo.com", "smtp_port": 465, "smtp_tls": "ssl",
        "note": "Requires a Yahoo App Password (Account Security → Generate app password).",
    },
    "fastmail": {
        "label": "Fastmail",
        "imap_host": "imap.fastmail.com", "imap_port": 993, "imap_tls": "ssl",
        "smtp_host": "smtp.fastmail.com", "smtp_port": 465, "smtp_tls": "ssl",
        "note": "Create an App Password in Fastmail Settings → Privacy & Security → Integrations.",
    },
    "zoho": {
        "label": "Zoho Mail",
        "imap_host": "imap.zoho.com", "imap_port": 993, "imap_tls": "ssl",
        "smtp_host": "smtp.zoho.com", "smtp_port": 465, "smtp_tls": "ssl",
        "note": "Enable IMAP access in Zoho Mail settings and use an App-Specific Password if MFA is enabled.",
    },
    "gmx": {
        "label": "GMX Mail",
        "imap_host": "imap.gmx.com", "imap_port": 993, "imap_tls": "ssl",
        "smtp_host": "mail.gmx.com", "smtp_port": 465, "smtp_tls": "ssl",
        "note": "Enable POP3/IMAP access in GMX Mail settings.",
    },
    "proton_bridge": {
        "label": "Proton Mail (via Local Bridge)",
        "imap_host": "127.0.0.1", "imap_port": 1143, "imap_tls": "starttls",
        "smtp_host": "127.0.0.1", "smtp_port": 1025, "smtp_tls": "starttls",
        "note": "Requires Proton Mail Bridge running locally. Copy the Bridge IMAP/SMTP password into LifeLedger.",
    },
    "custom": {
        "label": "Custom IMAP / SMTP Server",
        "imap_host": "", "imap_port": 993, "imap_tls": "ssl",
        "smtp_host": "", "smtp_port": 465, "smtp_tls": "ssl",
        "note": "Enter any standard IMAP + SMTP server details.",
    },
}

_LOCK = threading.RLock()
_SESSION_CREDS: dict[int, str] = {}            # account_id -> decrypted password (RAM ONLY)
_CACHE: dict[tuple[Any, ...], tuple[float, Any]] = {}  # bounded short-TTL cache (RAM ONLY)
_UNREAD_STATE: dict[int, dict[str, Any]] = {}  # account_id -> { unread, total, latency_ms, checked_at, error }
_CACHE_TTL_SEC = 90.0
_MAX_CACHE_ENTRIES = 80
_CONN_TIMEOUT = 20

_LIST_RE = re.compile(r'^\((?P<flags>[^)]*)\)\s+(?P<delim>"(?:\\.|[^"])*"|NIL)\s+(?P<name>.+)$')
_UID_RE = re.compile(rb'UID\s+(\d+)')
_FLAGS_RE = re.compile(rb'FLAGS\s+\(([^)]*)\)')
_SIZE_RE = re.compile(rb'RFC822\.SIZE\s+(\d+)')
_AMOUNT_RE = re.compile(r'\$\s*([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{2})|[0-9]+(?:\.[0-9]{2}))')
_SCRIPT_BAD_RE = re.compile(r'<(script|iframe|object|embed|form|link|meta|noscript|applet)[^>]*>.*?</\1>', re.I | re.S)
_STYLE_TAG_RE = re.compile(r'(<style[^>]*>)(.*?)(</style>)', re.I | re.S)
_VOID_BAD_RE = re.compile(r'<(script|iframe|object|embed|link|meta|base|applet)[^>]*/?>', re.I)
_EVENT_ATTR_RE = re.compile(r'\s+on[a-z0-9_-]+\s*=\s*(?:"[^"]*"|\'[^\']*\'|[^\s>]+)', re.I)
_JS_URL_RE = re.compile(r'(href|src|action|background)\s*=\s*(["\']?)\s*(?:javascript|vbscript|data\s*:\s*text/html):[^"\'>\s]*\2', re.I)
_CSS_DANGER_RE = re.compile(r'(@import[^;]*;|expression\s*\([^)]*\)|url\s*\(\s*["\']?\s*(?:javascript|vbscript):[^)]*\))', re.I)
_CID_SRC_RE = re.compile(r'(src\s*=\s*["\'])cid:([^"\'>\s]+)(["\'])', re.I)
_LINK_TAG_RE = re.compile(r'<a\b([^>]*)>', re.I)


# -------------------- Session RAM Credentials & Cache --------------------

def set_session_password(account_id: int, password: str) -> None:
    with _LOCK:
        _SESSION_CREDS[int(account_id)] = str(password or "")
        _clear_cache_locked(int(account_id))


def get_session_password(account_id: int) -> str | None:
    with _LOCK:
        return _SESSION_CREDS.get(int(account_id))


def clear_session_password(account_id: int | None = None) -> None:
    with _LOCK:
        if account_id is None:
            _SESSION_CREDS.clear()
            _CACHE.clear()
            _UNREAD_STATE.clear()
        else:
            aid = int(account_id)
            _SESSION_CREDS.pop(aid, None)
            _UNREAD_STATE.pop(aid, None)
            _clear_cache_locked(aid)


def get_unlocked_account_ids() -> list[int]:
    with _LOCK:
        return sorted(_SESSION_CREDS.keys())


def _clear_cache_locked(account_id: int | None = None) -> None:
    if account_id is None:
        _CACHE.clear()
        return
    drop = [k for k in _CACHE.keys() if k and k[0] == account_id]
    for k in drop:
        _CACHE.pop(k, None)


def clear_ram_cache(account_id: int | None = None) -> dict[str, Any]:
    with _LOCK:
        before = len(_CACHE)
        _clear_cache_locked(account_id)
        return {"ok": True, "cleared_entries": before - len(_CACHE), "remaining_entries": len(_CACHE)}


def _cache_get(key: tuple[Any, ...]) -> Any:
    with _LOCK:
        item = _CACHE.get(key)
        if not item:
            return None
        ts, val = item
        if time.monotonic() - ts > _CACHE_TTL_SEC:
            _CACHE.pop(key, None)
            return None
        return val


def _cache_set(key: tuple[Any, ...], val: Any) -> None:
    with _LOCK:
        if len(_CACHE) >= _MAX_CACHE_ENTRIES:
            oldest = min(_CACHE.items(), key=lambda kv: kv[1][0])[0]
            _CACHE.pop(oldest, None)
        _CACHE[key] = (time.monotonic(), val)


def get_ram_telemetry() -> dict[str, Any]:
    with _LOCK:
        return {
            "unlocked_count": len(_SESSION_CREDS),
            "unlocked_account_ids": sorted(_SESSION_CREDS.keys()),
            "ram_cache_entries": len(_CACHE),
            "cache_ttl_sec": int(_CACHE_TTL_SEC),
            "disk_email_storage": False,
            "unread_by_account": dict(_UNREAD_STATE),
            "total_unread": sum(int(v.get("unread") or 0) for v in _UNREAD_STATE.values()),
        }


# -------------------- Low-level Helpers --------------------

def _decode_str(val: str | bytes | None) -> str:
    if val is None:
        return ""
    if isinstance(val, bytes):
        val = val.decode("utf-8", errors="replace")
    try:
        return str(make_header(decode_header(val)))
    except Exception:
        return str(val)


def _quote_mailbox(name: str) -> str:
    s = str(name or "INBOX").replace("\\", "\\\\").replace('"', '\\"')
    return f'"{s}"'


def _ssl_context(host: str) -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    # Local Proton Bridge uses a self-signed loopback certificate
    if host in ("127.0.0.1", "localhost"):
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return ctx


def _connect_imap(acc: dict[str, Any], password: str) -> imaplib.IMAP4:
    host = str(acc.get("imap_host") or "").strip()
    port = int(acc.get("imap_port") or 993)
    tls = str(acc.get("imap_tls") or "ssl").lower()
    user = str(acc.get("username") or acc.get("email_address") or "").strip()
    if not host or not user:
        raise ValueError("IMAP host and username are required.")
    ctx = _ssl_context(host)
    if tls == "ssl":
        imap = imaplib.IMAP4_SSL(host, port, ssl_context=ctx, timeout=_CONN_TIMEOUT)
    else:
        imap = imaplib.IMAP4(host, port, timeout=_CONN_TIMEOUT)
        if tls == "starttls":
            imap.starttls(ssl_context=ctx)
    imap.login(user, password)
    return imap


def _connect_smtp(acc: dict[str, Any], password: str) -> smtplib.SMTP:
    host = str(acc.get("smtp_host") or "").strip()
    port = int(acc.get("smtp_port") or 465)
    tls = str(acc.get("smtp_tls") or "ssl").lower()
    user = str(acc.get("username") or acc.get("email_address") or "").strip()
    if not host or not user:
        raise ValueError("SMTP host and username are required.")
    ctx = _ssl_context(host)
    if tls == "ssl":
        smtp = smtplib.SMTP_SSL(host, port, context=ctx, timeout=_CONN_TIMEOUT)
        smtp.ehlo()
    else:
        smtp = smtplib.SMTP(host, port, timeout=_CONN_TIMEOUT)
        smtp.ehlo()
        if tls == "starttls":
            smtp.starttls(context=ctx)
            smtp.ehlo()
    smtp.login(user, password)
    return smtp


def _classify_folder(name: str, flags_low: str) -> str:
    n_low = name.lower().strip()
    if n_low == "inbox":
        return "inbox"
    if "\\sent" in flags_low or n_low in ("sent", "sent mail", "sent items", "sent messages", "[gmail]/sent mail"):
        return "sent"
    if "\\drafts" in flags_low or n_low in ("drafts", "draft", "[gmail]/drafts"):
        return "drafts"
    if "\\trash" in flags_low or n_low in ("trash", "bin", "deleted", "deleted items", "deleted messages", "[gmail]/trash", "[gmail]/bin"):
        return "trash"
    if "\\junk" in flags_low or n_low in ("junk", "spam", "junk e-mail", "junk email", "[gmail]/spam"):
        return "spam"
    if "\\archive" in flags_low or n_low in ("archive", "archived", "all mail", "[gmail]/all mail"):
        return "archive"
    if "\\flagged" in flags_low or n_low in ("[gmail]/starred", "starred", "flagged"):
        return "starred"
    return "custom"


def _parse_list_line(raw: bytes | str) -> dict[str, Any] | None:
    line = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else str(raw)
    m = _LIST_RE.match(line.strip())
    if not m:
        return None
    flags = m.group("flags") or ""
    raw_name = m.group("name").strip()
    if raw_name.startswith('"') and raw_name.endswith('"'):
        name = raw_name[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    else:
        name = raw_name
    if "\\noselect" in flags.lower():
        return None
    return {
        "name": name,
        "flags": flags,
        "role": _classify_folder(name, flags.lower()),
    }


def _find_folder_by_role(imap: imaplib.IMAP4, role: str) -> str | None:
    typ, data = imap.list()
    if typ != "OK" or not data:
        return None
    for row in data:
        if isinstance(row, tuple):
            row = row[0]
        parsed = _parse_list_line(row)
        if parsed and parsed["role"] == role:
            return parsed["name"]
    return None


def _parse_date_iso(raw_date: str) -> tuple[str, float]:
    if not raw_date:
        return "", 0.0
    try:
        dt_obj = email.utils.parsedate_to_datetime(raw_date)
        if dt_obj.tzinfo is None:
            dt_obj = dt_obj.replace(tzinfo=dt.timezone.utc)
        ts = dt_obj.timestamp()
        return dt_obj.astimezone(dt.timezone.utc).isoformat(timespec="seconds"), ts
    except Exception:
        return raw_date[:32], 0.0


def _decode_payload(payload: bytes, charset: str | None) -> str:
    cs = (charset or "utf-8").strip().lower()
    if cs in ("unknown-8bit", "x-unknown", "default", "ascii"):
        cs = "utf-8"
    for cand in (cs, "utf-8", "cp1252", "latin-1"):
        try:
            return payload.decode(cand, errors="strict" if cand == cs else "replace")
        except (LookupError, UnicodeDecodeError):
            continue
    return payload.decode("utf-8", errors="replace")


def _clean_style_block(match: re.Match[str]) -> str:
    return match.group(1) + _CSS_DANGER_RE.sub("", match.group(2)) + match.group(3)


def _add_safe_link_attrs(match: re.Match[str]) -> str:
    attrs = match.group(1) or ""
    if "target=" not in attrs.lower():
        attrs += ' target="_blank"'
    if "rel=" not in attrs.lower():
        attrs += ' rel="noopener noreferrer"'
    return f"<a{attrs}>"


from html import escape as _ll_html_esc
from html.parser import HTMLParser as _LLHTMLParser

_LL_ALLOWED_TAGS = {
    "a", "abbr", "b", "blockquote", "br", "caption", "code", "col", "colgroup",
    "div", "em", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "i", "img", "li",
    "ol", "p", "pre", "s", "small", "span", "strong", "sub", "sup", "table",
    "tbody", "td", "tfoot", "th", "thead", "tr", "u", "ul",
}
_LL_VOID_TAGS = {"br", "hr", "img", "col"}
_LL_DROP_TAGS = {"script", "style", "iframe", "object", "embed", "applet", "svg", "math", "template", "noscript", "head", "title"}
_LL_ALLOWED_ATTRS = {
    "a": {"href", "title"},
    "img": {"src", "alt", "title", "width", "height"},
    "td": {"colspan", "rowspan", "align"},
    "th": {"colspan", "rowspan", "align"},
    "col": {"span", "width"},
    "*": {"style", "align", "valign", "dir"},
}


def _ll_safe_url(val: str, allow_data_img: bool = False) -> bool:
    u = re.sub(r"[\x00-\x20]+", "", str(val or "")).lower()
    if u.startswith(("https://", "http://", "mailto:", "#", "/")):
        return True
    if allow_data_img and u.startswith("data:image/") and not u.startswith("data:image/svg"):
        return True
    return False


class _StrictEmailHTMLSanitizer(_LLHTMLParser):
    def __init__(self, cid_map: dict[str, str] | None = None) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self._drop_depth = 0
        self._cid_map = cid_map or {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in _LL_DROP_TAGS:
            self._drop_depth += 1
            return
        if self._drop_depth > 0 or t not in _LL_ALLOWED_TAGS:
            return
        allowed = _LL_ALLOWED_ATTRS.get(t, set()) | _LL_ALLOWED_ATTRS["*"]
        parts: list[str] = []
        for k, v in attrs:
            ak = (k or "").lower()
            if not ak or ak.startswith("on") or ak not in allowed:
                continue
            val = "" if v is None else str(v)
            if ak == "src" and val.lower().startswith("cid:") and self._cid_map:
                cid_key = val[4:].strip("<>").strip().lower()
                if cid_key in self._cid_map:
                    val = self._cid_map[cid_key]
            if ak == "href" and not _ll_safe_url(val, allow_data_img=False):
                continue
            if ak == "src" and not _ll_safe_url(val, allow_data_img=True):
                continue
            if ak == "style":
                vl = val.lower()
                if any(bad in vl for bad in ("url(", "expression", "javascript:", "vbscript:", "@import", "behavior:")):
                    continue
            parts.append(f' {ak}="{_ll_html_esc(val, quote=True)}"')
        if t == "a":
            parts.append(' target="_blank" rel="noopener noreferrer"')
        self.out.append(f"<{t}{''.join(parts)}>")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in _LL_DROP_TAGS:
            if self._drop_depth > 0:
                self._drop_depth -= 1
            return
        if self._drop_depth > 0 or t not in _LL_ALLOWED_TAGS or t in _LL_VOID_TAGS:
            return
        self.out.append(f"</{t}>")

    def handle_data(self, data: str) -> None:
        if self._drop_depth == 0:
            self.out.append(_ll_html_esc(data, quote=False))


def _sanitize_html(html_str: str, cid_map: dict[str, str] | None = None) -> str:
    if not html_str:
        return ""
    p = _StrictEmailHTMLSanitizer(cid_map=cid_map)
    try:
        p.feed(str(html_str)[:400_000])
        p.close()
    except Exception:
        return _ll_html_esc(str(html_str)[:60_000], quote=False)
    return "".join(p.out)


def _html_to_text(html_str: str) -> str:
    s = _SCRIPT_BAD_RE.sub("", html_str or "")
    s = _STYLE_TAG_RE.sub("", s)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</(p|div|tr|li|h[1-6])>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def _parse_list_unsubscribe(raw_hdr: str | None) -> dict[str, str]:
    if not raw_hdr:
        return {}
    out: dict[str, str] = {}
    for tok in re.findall(r"<([^>]+)>", str(raw_hdr)):
        t = tok.strip()
        if t.lower().startswith(("https://", "http://")) and "url" not in out:
            out["url"] = t
        elif t.lower().startswith("mailto:") and "mailto" not in out:
            out["mailto"] = t
    return out


def extract_hub_hints(subject: str, body_text: str, from_addr: str) -> dict[str, Any]:
    """Extract optional quick-fill hints in RAM for Reminder / Tx / Sub / Assignment modals."""
    combined = f"{subject}\n{(body_text or '')[:1500]}"
    low = combined.lower()
    m_amt = _AMOUNT_RE.search(combined)
    amount = float(m_amt.group(1).replace(",", "")) if m_amt else None
    vendor = re.sub(r"<[^>]+>", "", str(from_addr or "")).replace('"', "").strip()
    if "@" in vendor and " " not in vendor:
        vendor = vendor.split("@", 1)[1].split(".", 1)[0].title()
    return {
        "amount": amount,
        "vendor": vendor[:64],
        "is_bill_like": any(k in low for k in ("invoice", "receipt", "payment", "statement", "due", "total", "charged", "renew", "subscription")),
        "is_sub_like": any(k in low for k in ("subscription", "auto-renew", "renewal", "membership", "billed monthly", "billed annually")),
        "is_assignment_like": any(k in low for k in ("assignment", "homework", "canvas", "blackboard", "pearson", "exam", "quiz", "syllabus", "submission")),
    }


def _extract_email_parts(msg: email.message.EmailMessage) -> dict[str, Any]:
    plain_parts: list[str] = []
    html_parts: list[str] = []
    attachments: list[dict[str, Any]] = []
    cid_map: dict[str, str] = {}
    part_idx = 0

    for part in msg.walk():
        if part.is_multipart():
            continue
        disp = (part.get_content_disposition() or "").lower()
        fname = _decode_str(part.get_filename())
        ctype = (part.get_content_type() or "application/octet-stream").lower()
        cid_raw = str(part.get("Content-ID") or "").strip("<>").strip().lower()
        is_inline_img = bool(cid_raw) and ctype.startswith("image/") and disp != "attachment"
        is_att = (disp == "attachment" or (bool(fname) and ctype not in ("text/plain", "text/html"))) and not is_inline_img
        payload = part.get_payload(decode=True) or b""
        if is_inline_img and len(payload) <= 3 * 1024 * 1024:
            cid_map[cid_raw] = f"data:{ctype};base64,{base64.b64encode(payload).decode('ascii')}"
        elif is_att:
            attachments.append({
                "index": part_idx,
                "filename": fname or f"attachment-{part_idx}",
                "content_type": ctype,
                "size_bytes": len(payload),
            })
        elif ctype == "text/plain":
            plain_parts.append(_decode_payload(payload, part.get_content_charset()))
        elif ctype == "text/html":
            html_parts.append(_decode_payload(payload, part.get_content_charset()))
        part_idx += 1

    body_text = "\n\n".join(plain_parts).strip()
    body_html = _sanitize_html("\n".join(html_parts).strip(), cid_map=cid_map)
    if not body_text and body_html:
        body_text = _html_to_text(body_html)
    return {
        "body_text": body_text,
        "body_html": body_html,
        "attachments": attachments,
        "inline_images_count": len(cid_map),
    }


def _get_password_or_raise(acc: dict[str, Any]) -> str:
    pw = get_session_password(int(acc["id"]))
    if pw is None or pw == "":
        raise PermissionError(f"Mail account '{acc.get('label') or acc.get('email_address')}' is locked. Unlock Mail first.")
    return pw


# -------------------- Public Operations --------------------

def test_connection(acc: dict[str, Any], password: str) -> dict[str, Any]:
    t0 = time.perf_counter()
    imap = _connect_imap(acc, password)
    try:
        imap.noop()
        imap_ms = round((time.perf_counter() - t0) * 1000, 1)
        folders = []
        typ, data = imap.list()
        if typ == "OK" and data:
            for row in data:
                if isinstance(row, tuple):
                    row = row[0]
                p = _parse_list_line(row)
                if p:
                    folders.append(p["name"])
    finally:
        try:
            imap.logout()
        except Exception:
            pass

    t1 = time.perf_counter()
    smtp = _connect_smtp(acc, password)
    try:
        smtp.noop()
        smtp_ms = round((time.perf_counter() - t1) * 1000, 1)
    finally:
        try:
            smtp.quit()
        except Exception:
            pass

    return {
        "ok": True,
        "imap_latency_ms": imap_ms,
        "smtp_latency_ms": smtp_ms,
        "folder_count": len(folders),
        "message": f"Connected! IMAP {imap_ms} ms ({len(folders)} folders) • SMTP {smtp_ms} ms.",
    }


def list_folders(acc: dict[str, Any], force: bool = False) -> dict[str, Any]:
    aid = int(acc["id"])
    ck = (aid, "folders")
    if not force:
        cached = _cache_get(ck)
        if cached is not None:
            return cached
    pw = _get_password_or_raise(acc)
    t0 = time.perf_counter()
    imap = _connect_imap(acc, pw)
    try:
        typ, data = imap.list()
        folders: list[dict[str, Any]] = []
        if typ == "OK" and data:
            for row in data:
                if isinstance(row, tuple):
                    row = row[0]
                p = _parse_list_line(row)
                if not p:
                    continue
                unread = 0
                total = 0
                if p["role"] in ("inbox", "drafts", "spam"):
                    try:
                        st_typ, st_data = imap.status(_quote_mailbox(p["name"]), "(MESSAGES UNSEEN)")
                        if st_typ == "OK" and st_data and st_data[0]:
                            raw_st = st_data[0].decode("utf-8", errors="replace")
                            m1 = re.search(r"MESSAGES\s+(\d+)", raw_st)
                            m2 = re.search(r"UNSEEN\s+(\d+)", raw_st)
                            total = int(m1.group(1)) if m1 else 0
                            unread = int(m2.group(1)) if m2 else 0
                    except Exception:
                        pass
                p["unread"] = unread
                p["total"] = total
                folders.append(p)

        order_map = {"inbox": 0, "starred": 1, "sent": 2, "drafts": 3, "archive": 4, "spam": 5, "trash": 6, "custom": 7}
        folders.sort(key=lambda f: (order_map.get(f["role"], 9), f["name"].lower()))
        latency = round((time.perf_counter() - t0) * 1000, 1)
        inbox_f = next((f for f in folders if f["role"] == "inbox"), None)
        with _LOCK:
            _UNREAD_STATE[aid] = {
                "unread": inbox_f["unread"] if inbox_f else 0,
                "total": inbox_f["total"] if inbox_f else 0,
                "latency_ms": latency,
                "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                "error": "",
            }
        res = {"ok": True, "account_id": aid, "folders": folders, "latency_ms": latency}
        _cache_set(ck, res)
        return res
    finally:
        try:
            imap.logout()
        except Exception:
            pass


def create_folder(acc: dict[str, Any], folder_name: str) -> dict[str, Any]:
    name = str(folder_name or "").strip()
    if not name or len(name) > 80:
        raise ValueError("Folder name must be 1–80 characters.")
    pw = _get_password_or_raise(acc)
    imap = _connect_imap(acc, pw)
    try:
        typ, data = imap.create(_quote_mailbox(name))
        if typ != "OK":
            raise RuntimeError(f"Could not create folder: {data}")
        with _LOCK:
            _clear_cache_locked(int(acc["id"]))
        return {"ok": True, "folder": name}
    finally:
        try:
            imap.logout()
        except Exception:
            pass


def fetch_messages(
    acc: dict[str, Any],
    folder: str = "INBOX",
    search: str = "",
    filter_mode: str = "all",
    limit: int = 40,
    offset: int = 0,
    force: bool = False,
) -> dict[str, Any]:
    aid = int(acc["id"])
    f_name = str(folder or "INBOX").strip()
    q = str(search or "").strip()
    fmode = str(filter_mode or "all").lower()
    lim = max(1, min(100, int(limit or 40)))
    off = max(0, int(offset or 0))
    ck = (aid, "msgs", f_name, q, fmode, lim, off)
    if not force:
        cached = _cache_get(ck)
        if cached is not None:
            return cached

    pw = _get_password_or_raise(acc)
    t0 = time.perf_counter()
    imap = _connect_imap(acc, pw)
    try:
        sel_typ, _ = imap.select(_quote_mailbox(f_name), readonly=True)
        if sel_typ != "OK":
            raise RuntimeError(f"Could not open folder '{f_name}'.")

        criteria: list[str] = []
        if fmode == "unread":
            criteria.append("UNSEEN")
        elif fmode == "starred":
            criteria.append("FLAGGED")
        if q:
            safe_q = q.replace('"', "").replace("\\", "")[:80]
            criteria.append(f'OR OR SUBJECT "{safe_q}" FROM "{safe_q}" TEXT "{safe_q}"')
        if not criteria:
            criteria.append("ALL")

        sr_typ, sr_data = imap.uid("search", None, *criteria)
        if sr_typ != "OK" or not sr_data:
            uids: list[bytes] = []
        else:
            uids = sr_data[0].split()

        total_matched = len(uids)
        uids_rev = list(reversed(uids))
        page_uids = uids_rev[off : off + lim]

        messages: list[dict[str, Any]] = []
        if page_uids:
            uid_set = b",".join(page_uids).decode("ascii")
            f_typ, f_data = imap.uid(
                "fetch",
                uid_set,
                "(UID FLAGS RFC822.SIZE BODY.PEEK[HEADER.FIELDS (FROM TO CC SUBJECT DATE MESSAGE-ID CONTENT-TYPE)])",
            )
            if f_typ == "OK" and f_data:
                for item in f_data:
                    if not isinstance(item, tuple) or len(item) < 2:
                        continue
                    meta_line, hdr_bytes = item[0], item[1]
                    m_uid = _UID_RE.search(meta_line)
                    m_flg = _FLAGS_RE.search(meta_line)
                    m_sz = _SIZE_RE.search(meta_line)
                    uid_s = m_uid.group(1).decode("ascii") if m_uid else ""
                    flags_s = m_flg.group(1).decode("ascii", errors="ignore") if m_flg else ""
                    size_b = int(m_sz.group(1)) if m_sz else 0
                    parsed_hdr = email.message_from_bytes(hdr_bytes, policy=email.policy.default)
                    dt_iso, dt_ts = _parse_date_iso(str(parsed_hdr.get("Date") or ""))
                    ct_hdr = str(parsed_hdr.get("Content-Type") or "").lower()
                    has_att = "multipart/mixed" in ct_hdr
                    messages.append({
                        "account_id": aid,
                        "account_label": acc.get("label") or acc.get("email_address"),
                        "account_color": acc.get("color_hex") or "#3b82f6",
                        "account_email": acc.get("email_address"),
                        "folder": f_name,
                        "uid": uid_s,
                        "subject": _decode_str(parsed_hdr.get("Subject")) or "(No subject)",
                        "from": _decode_str(parsed_hdr.get("From")),
                        "to": _decode_str(parsed_hdr.get("To")),
                        "cc": _decode_str(parsed_hdr.get("Cc")),
                        "date": dt_iso,
                        "date_ts": dt_ts,
                        "message_id": str(parsed_hdr.get("Message-ID") or ""),
                        "seen": "\\Seen" in flags_s,
                        "flagged": "\\Flagged" in flags_s,
                        "answered": "\\Answered" in flags_s,
                        "has_attachments": has_att,
                        "size_bytes": size_b,
                    })
                messages.sort(key=lambda m: m["date_ts"], reverse=True)

        latency = round((time.perf_counter() - t0) * 1000, 1)
        res = {
            "ok": True,
            "account_id": aid,
            "folder": f_name,
            "total": total_matched,
            "offset": off,
            "limit": lim,
            "messages": messages,
            "latency_ms": latency,
        }
        _cache_set(ck, res)
        return res
    finally:
        try:
            imap.logout()
        except Exception:
            pass


def fetch_message_detail(acc: dict[str, Any], folder: str, uid: str, mark_read: bool = True) -> dict[str, Any]:
    aid = int(acc["id"])
    f_name = str(folder or "INBOX").strip()
    u_str = re.sub(r"[^0-9]", "", str(uid or ""))
    if not u_str:
        raise ValueError("Invalid message UID.")
    pw = _get_password_or_raise(acc)
    t0 = time.perf_counter()
    imap = _connect_imap(acc, pw)
    try:
        sel_typ, _ = imap.select(_quote_mailbox(f_name), readonly=not mark_read)
        if sel_typ != "OK":
            raise RuntimeError(f"Could not open folder '{f_name}'.")
        fetch_spec = "(UID FLAGS BODY[])" if mark_read else "(UID FLAGS BODY.PEEK[])"
        typ, data = imap.uid("fetch", u_str, fetch_spec)
        if typ != "OK" or not data or not isinstance(data[0], tuple):
            raise FileNotFoundError("Message not found on server.")
        meta_line, raw_bytes = data[0][0], data[0][1]
        m_flg = _FLAGS_RE.search(meta_line)
        flags_s = m_flg.group(1).decode("ascii", errors="ignore") if m_flg else ""
        msg = email.message_from_bytes(raw_bytes, policy=email.policy.default)
        parts = _extract_email_parts(msg)
        dt_iso, dt_ts = _parse_date_iso(str(msg.get("Date") or ""))
        subj = _decode_str(msg.get("Subject")) or "(No subject)"
        frm = _decode_str(msg.get("From"))

        if mark_read and "\\Seen" not in flags_s:
            with _LOCK:
                _clear_cache_locked(aid)

        headers_list = [{"name": k, "value": _decode_str(v)[:300]} for k, v in list(msg.items())[:30]]
        return {
            "ok": True,
            "account_id": aid,
            "account_label": acc.get("label") or acc.get("email_address"),
            "account_email": acc.get("email_address"),
            "folder": f_name,
            "uid": u_str,
            "subject": subj,
            "from": frm,
            "to": _decode_str(msg.get("To")),
            "cc": _decode_str(msg.get("Cc")),
            "reply_to": _decode_str(msg.get("Reply-To")),
            "date": dt_iso,
            "date_ts": dt_ts,
            "message_id": str(msg.get("Message-ID") or ""),
            "references": str(msg.get("References") or ""),
            "seen": True if mark_read else ("\\Seen" in flags_s),
            "flagged": "\\Flagged" in flags_s,
            "answered": "\\Answered" in flags_s,
            "body_text": parts["body_text"],
            "body_html": parts["body_html"],
            "attachments": parts["attachments"],
            "inline_images_count": parts.get("inline_images_count", 0),
            "unsubscribe": _parse_list_unsubscribe(msg.get("List-Unsubscribe")),
            "headers": headers_list,
            "hints": extract_hub_hints(subj, parts["body_text"], frm),
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }
    finally:
        try:
            imap.logout()
        except Exception:
            pass


def fetch_raw_eml(acc: dict[str, Any], folder: str, uid: str) -> tuple[str, bytes]:
    u_str = re.sub(r"[^0-9]", "", str(uid or ""))
    if not u_str:
        raise ValueError("Invalid message UID.")
    pw = _get_password_or_raise(acc)
    imap = _connect_imap(acc, pw)
    try:
        imap.select(_quote_mailbox(folder or "INBOX"), readonly=True)
        typ, data = imap.uid("fetch", u_str, "(BODY.PEEK[])")
        if typ != "OK" or not data or not isinstance(data[0], tuple):
            raise FileNotFoundError("Message not found.")
        raw_bytes = data[0][1]
        msg = email.message_from_bytes(raw_bytes, policy=email.policy.default)
        subj = re.sub(r'[^A-Za-z0-9._ -]+', '_', _decode_str(msg.get("Subject")) or f"message-{u_str}").strip()[:60]
        return f"{subj or 'message'}.eml", raw_bytes
    finally:
        try:
            imap.logout()
        except Exception:
            pass


def empty_folder(acc: dict[str, Any], folder: str) -> dict[str, Any]:
    f_name = str(folder or "").strip()
    if not f_name:
        raise ValueError("Folder name is required.")
    role = _classify_folder(f_name, "")
    if role not in ("trash", "spam"):
        raise ValueError("Empty Folder is restricted to Trash or Spam folders for safety.")
    pw = _get_password_or_raise(acc)
    imap = _connect_imap(acc, pw)
    try:
        sel_typ, _ = imap.select(_quote_mailbox(f_name), readonly=False)
        if sel_typ != "OK":
            raise RuntimeError(f"Could not open folder '{f_name}'.")
        sr_typ, sr_data = imap.uid("search", None, "ALL")
        uids = sr_data[0].split() if (sr_typ == "OK" and sr_data and sr_data[0]) else []
        if uids:
            imap.uid("store", b",".join(uids).decode("ascii"), "+FLAGS", "(\\Deleted)")
            imap.expunge()
        with _LOCK:
            _clear_cache_locked(int(acc["id"]))
        return {"ok": True, "folder": f_name, "deleted_count": len(uids)}
    finally:
        try:
            imap.logout()
        except Exception:
            pass


def fetch_attachment_bytes(acc: dict[str, Any], folder: str, uid: str, part_index: int) -> tuple[str, str, bytes]:
    u_str = re.sub(r"[^0-9]", "", str(uid or ""))
    if not u_str:
        raise ValueError("Invalid message UID.")
    pw = _get_password_or_raise(acc)
    imap = _connect_imap(acc, pw)
    try:
        imap.select(_quote_mailbox(folder or "INBOX"), readonly=True)
        typ, data = imap.uid("fetch", u_str, "(BODY.PEEK[])")
        if typ != "OK" or not data or not isinstance(data[0], tuple):
            raise FileNotFoundError("Message not found.")
        msg = email.message_from_bytes(data[0][1], policy=email.policy.default)
        idx = 0
        for part in msg.walk():
            if part.is_multipart():
                continue
            if idx == int(part_index):
                fname = _decode_str(part.get_filename()) or f"attachment-{idx}"
                ctype = part.get_content_type() or "application/octet-stream"
                payload = part.get_payload(decode=True) or b""
                return fname, ctype, payload
            idx += 1
        raise FileNotFoundError("Attachment part not found.")
    finally:
        try:
            imap.logout()
        except Exception:
            pass


def mutate_messages(
    acc: dict[str, Any],
    folder: str,
    uids: list[str],
    action: str,
    target_folder: str = "",
) -> dict[str, Any]:
    clean_uids = [re.sub(r"[^0-9]", "", str(u)) for u in uids if re.sub(r"[^0-9]", "", str(u))]
    if not clean_uids:
        raise ValueError("No valid message UIDs selected.")
    act = str(action or "").lower().strip()
    uid_set = ",".join(clean_uids)
    pw = _get_password_or_raise(acc)
    imap = _connect_imap(acc, pw)
    try:
        sel_typ, _ = imap.select(_quote_mailbox(folder or "INBOX"), readonly=False)
        if sel_typ != "OK":
            raise RuntimeError(f"Could not open folder '{folder}'.")

        if act == "mark_read":
            imap.uid("store", uid_set, "+FLAGS", "(\\Seen)")
        elif act == "mark_unread":
            imap.uid("store", uid_set, "-FLAGS", "(\\Seen)")
        elif act == "star":
            imap.uid("store", uid_set, "+FLAGS", "(\\Flagged)")
        elif act == "unstar":
            imap.uid("store", uid_set, "-FLAGS", "(\\Flagged)")
        elif act in ("archive", "trash", "move"):
            dest = target_folder.strip()
            if act == "archive" and not dest:
                dest = _find_folder_by_role(imap, "archive") or "Archive"
            elif act == "trash" and not dest:
                dest = _find_folder_by_role(imap, "trash") or "Trash"
            if act == "trash" and folder.lower() == dest.lower():
                # Already in Trash -> permanently delete
                imap.uid("store", uid_set, "+FLAGS", "(\\Deleted)")
                imap.expunge()
            else:
                cp_typ, _ = imap.uid("copy", uid_set, _quote_mailbox(dest))
                if cp_typ != "OK":
                    raise RuntimeError(f"Failed moving message(s) to '{dest}'.")
                imap.uid("store", uid_set, "+FLAGS", "(\\Deleted)")
                imap.expunge()
        elif act == "delete_permanent":
            imap.uid("store", uid_set, "+FLAGS", "(\\Deleted)")
            imap.expunge()
        else:
            raise ValueError(f"Unsupported action: {act}")

        with _LOCK:
            _clear_cache_locked(int(acc["id"]))
        return {"ok": True, "action": act, "count": len(clean_uids)}
    finally:
        try:
            imap.logout()
        except Exception:
            pass


def _build_mime(acc: dict[str, Any], payload: dict[str, Any]) -> EmailMessage:
    msg = EmailMessage()
    sender_email = str(acc.get("email_address") or acc.get("username") or "").strip()
    display_name = str(acc.get("display_name") or acc.get("label") or "").strip()
    msg["From"] = email.utils.formataddr((display_name, sender_email)) if display_name else sender_email
    to_addr = str(payload.get("to") or "").strip()
    if to_addr:
        msg["To"] = to_addr
    cc_addr = str(payload.get("cc") or "").strip()
    if cc_addr:
        msg["Cc"] = cc_addr
    msg["Subject"] = str(payload.get("subject") or "(No subject)").strip()
    msg["Date"] = email.utils.formatdate(localtime=True)
    msg["Message-ID"] = email.utils.make_msgid(domain=sender_email.split("@")[-1] if "@" in sender_email else "lifeledger.local")
    in_reply_to = str(payload.get("in_reply_to") or "").strip()
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
        refs = str(payload.get("references") or "").strip()
        msg["References"] = (refs + " " + in_reply_to).strip() if refs else in_reply_to

    body = str(payload.get("body") or "")
    sig = str(acc.get("signature") or "").strip()
    if payload.get("include_signature", True) and sig:
        body = f"{body.rstrip()}\n\n--\n{sig}"
    msg.set_content(body)

    for att in (payload.get("attachments") or []):
        if not isinstance(att, dict):
            continue
        fname = str(att.get("filename") or "attachment").strip()[:120]
        raw_b64 = str(att.get("data_base64") or "").strip()
        if "," in raw_b64 and raw_b64.startswith("data:"):
            raw_b64 = raw_b64.split(",", 1)[1]
        if not raw_b64:
            continue
        data = base64.b64decode(raw_b64)
        ctype = str(att.get("content_type") or mimetypes.guess_type(fname)[0] or "application/octet-stream")
        maintype, subtype = ctype.split("/", 1) if "/" in ctype else ("application", "octet-stream")
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=fname)

    return msg


def send_email(acc: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    to_raw = str(payload.get("to") or "").strip()
    cc_raw = str(payload.get("cc") or "").strip()
    bcc_raw = str(payload.get("bcc") or "").strip()
    if not to_raw and not cc_raw and not bcc_raw:
        raise ValueError("Add at least one recipient (To, Cc, or Bcc).")
    pw = _get_password_or_raise(acc)
    msg = _build_mime(acc, payload)
    all_rcpts = [addr for _, addr in email.utils.getaddresses([to_raw, cc_raw, bcc_raw]) if addr]
    if not all_rcpts:
        raise ValueError("No valid recipient email addresses found.")

    t0 = time.perf_counter()
    smtp = _connect_smtp(acc, pw)
    try:
        smtp.send_message(msg, from_addr=str(acc.get("email_address") or acc.get("username")), to_addrs=all_rcpts)
        smtp_ms = round((time.perf_counter() - t0) * 1000, 1)
    finally:
        try:
            smtp.quit()
        except Exception:
            pass

    # Append to Sent folder if not Gmail (Gmail auto-records Sent messages)
    if str(acc.get("provider") or "").lower() != "gmail":
        try:
            imap = _connect_imap(acc, pw)
            try:
                sent_box = _find_folder_by_role(imap, "sent") or "Sent"
                imap.append(_quote_mailbox(sent_box), "(\\Seen)", imaplib.Time2Internaldate(time.time()), msg.as_bytes())
            finally:
                imap.logout()
        except Exception:
            pass

    with _LOCK:
        _clear_cache_locked(int(acc["id"]))
    return {"ok": True, "message_id": str(msg["Message-ID"]), "smtp_latency_ms": smtp_ms, "message": "Email sent!"}


def save_draft(acc: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    pw = _get_password_or_raise(acc)
    msg = _build_mime(acc, payload)
    imap = _connect_imap(acc, pw)
    try:
        drafts = _find_folder_by_role(imap, "drafts") or "Drafts"
        typ, _ = imap.append(_quote_mailbox(drafts), "(\\Draft \\Seen)", imaplib.Time2Internaldate(time.time()), msg.as_bytes())
        if typ != "OK":
            raise RuntimeError(f"Could not save draft to '{drafts}'.")
        with _LOCK:
            _clear_cache_locked(int(acc["id"]))
        return {"ok": True, "folder": drafts, "message": f"Draft saved to {drafts}."}
    finally:
        try:
            imap.logout()
        except Exception:
            pass


def _safe_export_name(raw: str, fallback: str = "item", max_len: int = 60) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._ -]+", "_", str(raw or "")).strip(" ._")
    return (cleaned[:max_len].strip(" ._")) or fallback


def _to_mbox_entry(raw_bytes: bytes, fallback_sender: str = "MAILER-DAEMON") -> bytes:
    """Format a raw RFC822 message into a valid RFC 4155 mbox entry."""
    msg = email.message_from_bytes(raw_bytes, policy=email.policy.default)
    from_hdr = str(msg.get("From") or "")
    _, sender_addr = email.utils.parseaddr(from_hdr)
    sender = sender_addr if sender_addr and "@" in sender_addr else fallback_sender
    date_hdr = str(msg.get("Date") or "")
    try:
        dt_obj = email.utils.parsedate_to_datetime(date_hdr)
        if dt_obj.tzinfo is not None:
            dt_obj = dt_obj.astimezone(dt.timezone.utc)
        asctime_str = dt_obj.strftime("%a %b %e %H:%M:%S %Y")
    except Exception:
        asctime_str = dt.datetime.now(dt.timezone.utc).strftime("%a %b %e %H:%M:%S %Y")
    body = raw_bytes.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    body = re.sub(rb"(?m)^>*From ", rb">\g<0>", body)
    if not body.endswith(b"\n"):
        body += b"\n"
    sep = f"From {sender} {asctime_str}\n".encode("utf-8", errors="replace")
    return sep + body + b"\n"


def export_messages_archive(
    acc: dict[str, Any],
    folder: str = "INBOX",
    fmt: str = "mbox",
    limit: int = 200,
    uids: list[str] | None = None,
    include_trash_spam: bool = False,
) -> tuple[str, str, bytes, int]:
    """Export one folder, selected UIDs, or all folders ('__ALL__') offline.

    Strictly read-only (uses BODY.PEEK[]) so server read/unread flags never change.
    Writes ZERO emails to SQLite or disk — streams bytes straight to browser download.
    Returns (filename, content_type, data_bytes, exported_count).
    """
    import json as _json

    fmt_clean = str(fmt or "mbox").strip().lower()
    if fmt_clean not in ("mbox", "zip"):
        fmt_clean = "mbox"
    export_all = str(folder or "").strip() == "__ALL__"
    if export_all:
        fmt_clean = "zip"

    acc_slug = _safe_export_name(acc.get("label") or acc.get("email_address") or "mail", "mail", 32)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    cap = 2000
    lim = cap if int(limit or 0) <= 0 else max(1, min(cap, int(limit)))

    pw = _get_password_or_raise(acc)
    imap = _connect_imap(acc, pw)
    try:
        target_folders: list[str] = []
        if export_all:
            typ, data = imap.list()
            if typ == "OK" and data:
                for row in data:
                    if isinstance(row, tuple):
                        row = row[0]
                    p = _parse_list_line(row)
                    if not p:
                        continue
                    if not include_trash_spam and p["role"] in ("trash", "spam"):
                        continue
                    target_folders.append(p["name"])
            if not target_folders:
                target_folders = ["INBOX"]
        else:
            target_folders = [str(folder or "INBOX").strip()]

        clean_uids = [re.sub(r"[^0-9]", "", str(u)) for u in (uids or []) if re.sub(r"[^0-9]", "", str(u))]
        exported_count = 0

        if fmt_clean == "mbox":
            f_name = target_folders[0]
            sel_typ, _ = imap.select(_quote_mailbox(f_name), readonly=True)
            if sel_typ != "OK":
                raise RuntimeError(f"Could not open folder '{f_name}'.")
            if clean_uids:
                uid_list = [u.encode("ascii") for u in clean_uids[:cap]]
            else:
                sr_typ, sr_data = imap.uid("search", None, "ALL")
                all_uids = sr_data[0].split() if (sr_typ == "OK" and sr_data and sr_data[0]) else []
                uid_list = list(reversed(all_uids))[:lim]

            chunks: list[bytes] = []
            batch_size = 20
            for i in range(0, len(uid_list), batch_size):
                batch = uid_list[i : i + batch_size]
                uid_set = b",".join(batch).decode("ascii")
                f_typ, f_data = imap.uid("fetch", uid_set, "(UID BODY.PEEK[])")
                if f_typ != "OK" or not f_data:
                    continue
                for item in f_data:
                    if not isinstance(item, tuple) or len(item) < 2:
                        continue
                    chunks.append(_to_mbox_entry(item[1]))
                    exported_count += 1

            folder_slug = _safe_export_name(f_name, "folder", 32)
            fname = f"lifeledger-mail-{acc_slug}-{folder_slug}-{stamp}.mbox"
            return fname, "application/mbox", b"".join(chunks), exported_count

        # ZIP archive of individual .eml files + manifest.json
        buf = io.BytesIO()
        manifest_items: list[dict[str, Any]] = []
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for f_name in target_folders:
                sel_typ, _ = imap.select(_quote_mailbox(f_name), readonly=True)
                if sel_typ != "OK":
                    continue
                if clean_uids and not export_all:
                    uid_list = [u.encode("ascii") for u in clean_uids[:cap]]
                else:
                    sr_typ, sr_data = imap.uid("search", None, "ALL")
                    all_uids = sr_data[0].split() if (sr_typ == "OK" and sr_data and sr_data[0]) else []
                    uid_list = list(reversed(all_uids))[:lim]

                folder_dir = _safe_export_name(f_name, "folder", 40)
                batch_size = 20
                for i in range(0, len(uid_list), batch_size):
                    batch = uid_list[i : i + batch_size]
                    uid_set = b",".join(batch).decode("ascii")
                    f_typ, f_data = imap.uid("fetch", uid_set, "(UID BODY.PEEK[])")
                    if f_typ != "OK" or not f_data:
                        continue
                    for item in f_data:
                        if not isinstance(item, tuple) or len(item) < 2:
                            continue
                        meta_line, raw_bytes = item[0], item[1]
                        m_uid = _UID_RE.search(meta_line)
                        uid_s = m_uid.group(1).decode("ascii") if m_uid else str(exported_count + 1)
                        msg = email.message_from_bytes(raw_bytes, policy=email.policy.default)
                        subj = _decode_str(msg.get("Subject")) or "(No subject)"
                        frm = _decode_str(msg.get("From"))
                        to_v = _decode_str(msg.get("To"))
                        dt_iso, _ = _parse_date_iso(str(msg.get("Date") or ""))
                        subj_slug = _safe_export_name(subj, "message", 48)
                        arc_name = f"{folder_dir}/{uid_s}-{subj_slug}.eml"
                        zf.writestr(arc_name, raw_bytes)
                        manifest_items.append({
                            "folder": f_name,
                            "uid": uid_s,
                            "subject": subj,
                            "from": frm,
                            "to": to_v,
                            "date": dt_iso,
                            "size_bytes": len(raw_bytes),
                            "file": arc_name,
                        })
                        exported_count += 1

            manifest = {
                "app": "LifeLedger",
                "exported_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                "account_label": acc.get("label") or "",
                "email_address": acc.get("email_address") or "",
                "scope": "all_folders" if export_all else target_folders[0],
                "message_count": exported_count,
                "messages": manifest_items,
            }
            zf.writestr("manifest.json", _json.dumps(manifest, indent=2).encode("utf-8"))

        scope_slug = "all-folders" if export_all else _safe_export_name(target_folders[0], "folder", 32)
        fname = f"lifeledger-mail-{acc_slug}-{scope_slug}-{stamp}.zip"
        return fname, "application/zip", buf.getvalue(), exported_count
    finally:
        try:
            imap.logout()
        except Exception:
            pass
