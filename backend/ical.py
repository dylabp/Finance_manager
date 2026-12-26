"""Zero-dependency RFC 5545 iCalendar (.ics) parser & feed fetcher.

Supports iCloud Calendar, Google Calendar, Outlook, Canvas LMS, Fastmail, and
any standard .ics file or private/public webcal:// / https:// subscription URL.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
import urllib.request
from typing import Any


def normalize_feed_url(url: str) -> str:
    u = (url or "").strip()
    if u.lower().startswith("webcal://"):
        u = "https://" + u[9:]
    elif u.lower().startswith("webcals://"):
        u = "https://" + u[10:]
    return u


def _assert_public_ics_url(url: str) -> None:
    import ipaddress, socket
    from urllib.parse import urlparse
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ("http", "https"):
        raise ValueError("Calendar URL must use http://, https://, or webcal://.")
    host = (parsed.hostname or "").strip().lower()
    if not host or host in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("Calendar URL cannot point to localhost.")
    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_reserved or ip_obj.is_unspecified:
            raise ValueError("Calendar URL cannot point to a private/internal IP address.")
        return
    except ValueError as exc:
        if "Calendar URL" in str(exc):
            raise
    infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme.lower() == "https" else 80), proto=socket.IPPROTO_TCP)
    for info in infos:
        ip_obj = ipaddress.ip_address(info[4][0])
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_multicast or ip_obj.is_reserved or ip_obj.is_unspecified:
            raise ValueError("Calendar URL resolved to a restricted private/internal IP address.")


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _assert_public_ics_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch_ics_url(url: str, timeout: int = 18) -> str:
    norm = normalize_feed_url(url)
    if not (norm.lower().startswith("https://") or norm.lower().startswith("http://")):
        raise ValueError("Calendar URL must start with https://, http://, or webcal://")
    _assert_public_ics_url(norm)
    opener = urllib.request.build_opener(_SafeRedirectHandler())
    req = urllib.request.Request(
        norm,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; LifeLedger/8.0)",
            "Accept": "text/calendar, text/plain, */*",
        },
    )
    MAX_ICS_BYTES = 10 * 1024 * 1024
    with opener.open(req, timeout=timeout) as resp:
        raw = resp.read(MAX_ICS_BYTES + 1)
    if len(raw) > MAX_ICS_BYTES:
        raise ValueError("Calendar feed exceeds 10 MB safety limit.")
    return raw.decode("utf-8", errors="replace")


def _unfold_lines(text: str) -> list[str]:
    text = (text or "").lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    raw_lines = text.split("\n")
    out: list[str] = []
    for line in raw_lines:
        if (line.startswith(" ") or line.startswith("\t")) and out:
            out[-1] += line[1:]
        else:
            out.append(line)
    return out


def _unescape_ical(val: str) -> str:
    return (
        val.replace("\\n", "\n")
        .replace("\\N", "\n")
        .replace("\\,", ",")
        .replace("\\;", ";")
        .replace("\\\\", "\\")
        .strip()
    )


def _parse_dt_prop(val: str, params: str) -> tuple[dt.date | None, str, bool]:
    """Return (date, HH:MM or '', is_all_day)."""
    s = (val or "").strip()
    if not s:
        return None, "", False
    # Date-only (all-day)
    if "VALUE=DATE" in params.upper() or re.fullmatch(r"\d{8}", s):
        m = re.match(r"(\d{4})(\d{2})(\d{2})", s)
        if not m:
            return None, "", False
        return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))), "", True

    m = re.match(r"(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})?(Z)?", s)
    if not m:
        return None, "", False
    yr, mo, dy, hh, mm = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5))
    ss = int(m.group(6) or 0)
    is_utc = bool(m.group(7))
    parsed = dt.datetime(yr, mo, dy, hh, mm, ss)
    if is_utc:
        try:
            local_dt = parsed.replace(tzinfo=dt.timezone.utc).astimezone()
            return local_dt.date(), local_dt.strftime("%H:%M"), False
        except Exception:
            pass
    return parsed.date(), parsed.strftime("%H:%M"), False


def _parse_rrule(raw: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for part in (raw or "").split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip().upper()] = v.strip().upper()
    return out


def _add_months_safe(d: dt.date, months: int) -> dt.date:
    y = d.year + (d.month - 1 + months) // 12
    m = (d.month - 1 + months) % 12 + 1
    last = 28
    for cand in (31, 30, 29, 28):
        try:
            dt.date(y, m, cand)
            last = cand
            break
        except ValueError:
            continue
    return dt.date(y, m, min(d.day, last))


def parse_ics_events(
    content: str,
    window_past_days: int = 90,
    window_future_days: int = 365,
    max_events: int = 1200,
) -> dict[str, Any]:
    """Parse VEVENT items from .ics text, expanding simple RRULEs into window."""
    today = dt.date.today()
    win_start = today - dt.timedelta(days=window_past_days)
    win_end = today + dt.timedelta(days=window_future_days)

    lines = _unfold_lines(content)
    cal_name = ""
    raw_events: list[dict[str, str]] = []
    cur: dict[str, str] | None = None

    for line in lines:
        up = line.strip().upper()
        if up == "BEGIN:VEVENT":
            cur = {}
            continue
        if up == "END:VEVENT":
            if cur is not None:
                raw_events.append(cur)
                cur = None
            continue
        if ":" not in line:
            continue
        left, val = line.split(":", 1)
        if ";" in left:
            prop, params = left.split(";", 1)
        else:
            prop, params = left, ""
        prop_u = prop.strip().upper()
        if cur is None:
            if prop_u in ("X-WR-CALNAME", "NAME") and not cal_name:
                cal_name = _unescape_ical(val)
            continue
        if prop_u == "DTSTART":
            cur["dtstart"] = val.strip()
            cur["dtstart_params"] = params
        elif prop_u == "DTEND":
            cur["dtend"] = val.strip()
            cur["dtend_params"] = params
        elif prop_u == "UID":
            cur["uid"] = val.strip()
        elif prop_u == "SUMMARY":
            cur["summary"] = _unescape_ical(val)
        elif prop_u == "DESCRIPTION":
            cur["description"] = _unescape_ical(val)[:500]
        elif prop_u == "LOCATION":
            cur["location"] = _unescape_ical(val)[:200]
        elif prop_u == "RRULE":
            cur["rrule"] = val.strip()
        elif prop_u == "STATUS":
            cur["status"] = val.strip().upper()

    events: list[dict[str, Any]] = []
    for ev in raw_events:
        if ev.get("status") == "CANCELLED":
            continue
        title = ev.get("summary") or "(Untitled event)"
        s_date, s_time, is_all_day = _parse_dt_prop(ev.get("dtstart", ""), ev.get("dtstart_params", ""))
        if not s_date:
            continue
        e_date, e_time, _ = _parse_dt_prop(ev.get("dtend", ""), ev.get("dtend_params", ""))
        span_days = 0
        if e_date and e_date > s_date:
            span_days = (e_date - s_date).days
            if is_all_day and span_days > 0:
                span_days -= 1  # iCal all-day DTEND is exclusive
        uid = ev.get("uid") or hashlib.sha1(f"{title}|{s_date.isoformat()}|{s_time}".encode()).hexdigest()[:20]

        def _push(occ_start: dt.date) -> None:
            if occ_start < win_start or occ_start > win_end or len(events) >= max_events:
                return
            occ_end = occ_start + dt.timedelta(days=span_days)
            events.append(
                {
                    "uid": uid,
                    "title": title,
                    "start_date": occ_start.isoformat(),
                    "end_date": occ_end.isoformat(),
                    "start_time": s_time,
                    "end_time": e_time,
                    "is_all_day": 1 if is_all_day else 0,
                    "location": ev.get("location", ""),
                    "description": ev.get("description", ""),
                }
            )

        rrule_raw = ev.get("rrule", "")
        if not rrule_raw:
            _push(s_date)
            continue

        rr = _parse_rrule(rrule_raw)
        freq = rr.get("FREQ", "")
        try:
            interval = max(1, int(rr.get("INTERVAL", "1")))
        except ValueError:
            interval = 1
        until_d: dt.date | None = None
        if "UNTIL" in rr:
            until_d, _, _ = _parse_dt_prop(rr["UNTIL"], "")
        try:
            max_cnt = int(rr["COUNT"]) if "COUNT" in rr else 400
        except ValueError:
            max_cnt = 400

        limit_d = min(win_end, until_d) if until_d else win_end
        cursor = s_date
        occ_i = 0
        while cursor <= limit_d and occ_i < max_cnt and len(events) < max_events:
            if cursor >= win_start:
                _push(cursor)
            occ_i += 1
            if freq == "DAILY":
                cursor += dt.timedelta(days=interval)
            elif freq == "WEEKLY":
                cursor += dt.timedelta(weeks=interval)
            elif freq == "MONTHLY":
                cursor = _add_months_safe(cursor, interval)
            elif freq == "YEARLY":
                cursor = _add_months_safe(cursor, interval * 12)
            else:
                break

    events.sort(key=lambda x: (x["start_date"], x["start_time"] or "", x["title"]))
    return {"calendar_name": cal_name, "events": events, "event_count": len(events)}
