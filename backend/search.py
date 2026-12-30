"""Global search across LifeLedger SQLite tables, driven by static/search_catalog.json.

Each catalog category (a tab in the results) lists its source tables, weighted fields, display columns and
where a click lands. Every query token must match (any order), candidates are fetched with parameterised
LIKE, scored by backend/search_rank.py and returned ranked, with per-category counts for the tabs.

Respects Settings: turned-off apps (disabled_sections / feature flags) and the user's `global_search_json`
(which categories are searched, include done items, section size). Intentionally never indexes passwords,
vault secrets, API keys, mail or AI tables. Turning a category off only hides it from search.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import date as _date
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import search_rank as rank

CATALOG_PATH = Path(__file__).resolve().parent.parent / "static" / "search_catalog.json"
_IDENT = re.compile(r"^[a-z_][a-z0-9_]*$")
CANDIDATES_PER_SOURCE = 150
TOP_HITS = 6
LEGACY_RESULTS = 45
DEFAULT_CFG: dict[str, Any] = {"cats": {}, "tabs": True, "include_done": True, "per_section": 3, "remember_tab": False, "scope_prefix": True}


@lru_cache(maxsize=1)
def load_catalog() -> dict[str, Any]:
    try:
        return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"groups": [], "categories": []}


def parse_cfg(settings: dict[str, str] | None) -> dict[str, Any]:
    """The user's search settings (setting `global_search_json`), with defaults filled in and values clamped."""
    cfg = dict(DEFAULT_CFG)
    try:
        raw = json.loads((settings or {}).get("global_search_json") or "{}")
    except ValueError:
        raw = {}
    if isinstance(raw, dict):
        if isinstance(raw.get("cats"), dict):
            cfg["cats"] = {str(k): bool(v) for k, v in raw["cats"].items()}
        for k in ("tabs", "include_done", "remember_tab", "scope_prefix"):
            if k in raw:
                cfg[k] = bool(raw[k])
        try:
            cfg["per_section"] = max(1, min(10, int(raw.get("per_section", 3))))
        except (TypeError, ValueError):
            cfg["per_section"] = 3
    return cfg


def _disabled_sections(settings: dict[str, str] | None) -> set[str]:
    return {x.strip() for x in str((settings or {}).get("disabled_sections") or "").split(",") if x.strip()}


def gate_open(gate: dict[str, Any] | None, settings: dict[str, str] | None, disabled: set[str]) -> bool:
    """A gate is open when any listed section is on (`sec`) and the feature flag is true (`feat`)."""
    if not gate:
        return True
    secs = gate.get("sec")
    if secs and all(s in disabled for s in secs):
        return False
    feat = gate.get("feat")
    if feat and str((settings or {}).get(feat, "false")).lower() != "true":
        return False
    return True


def category_on(cat: dict[str, Any], cfg: dict[str, Any], settings: dict[str, str] | None, disabled: set[str]) -> bool:
    if not cfg["cats"].get(cat["key"], bool(cat.get("default_on", True))):
        return False
    if not gate_open(cat.get("gate"), settings, disabled):
        return False
    return any(gate_open(s.get("gate"), settings, disabled) for s in cat.get("sources", []))


def _clip(text: Any, limit: int = 72) -> str:
    s = " ".join(str(text or "").split())
    if len(s) <= limit:
        return s
    return s[: limit - 1].rstrip() + "…"


def _num(v: Any) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _fmt_part(spec: Any, row: sqlite3.Row, cols: set[str]) -> str:
    def g(c: str) -> Any:
        return row[c] if c in cols else None

    if isinstance(spec, str):
        v = g(spec)
        return "" if v is None else str(v).strip()
    c, fmt = spec.get("c"), spec.get("fmt", "")
    names = c if isinstance(c, list) else [c]
    vals = [g(n) for n in names]
    if fmt == "money":
        out = f"${_num(vals[0]):,.2f}" if vals[0] not in (None, "") else ""
    elif fmt == "progress":
        out = f"${_num(vals[0]):,.0f} / ${_num(vals[1]):,.0f}"
    elif fmt == "flight":
        out = "/".join("—" if v is None else f"{v:g}" if isinstance(v, (int, float)) else str(v) for v in vals) if any(v is not None for v in vals) else ""
    elif fmt == "dose":
        out = f"{vals[0] or ''} {vals[1] or ''}".strip()
    elif fmt == "range":
        a, b = str(vals[0] or "").strip(), str(vals[1] or "").strip()
        out = f"{a}–{b}" if a or b else ""
    elif fmt == "odo":
        out = f"{int(_num(vals[0])):,} mi" if vals[0] not in (None, "") else ""
    elif fmt == "miles":
        out = f"{_num(vals[0]):.2f} mi" if vals[0] not in (None, "") else ""
    elif fmt == "join":
        out = " ".join(str(v).strip() for v in vals if v not in (None, "")).strip()
    else:
        out = "" if vals[0] is None else str(vals[0]).strip()
    if not out:
        return ""
    return f"{spec.get('pre', '')}{out}{spec.get('suf', '')}"


def _title_of(src: dict[str, Any], row: sqlite3.Row, cols: set[str]) -> str:
    parts: list[str] = []
    for spec in src.get("title", []):
        if isinstance(spec, dict):
            v = " ".join(str(row[c]).strip() for c in spec.get("join", []) if c in cols and row[c] not in (None, "")).strip()
        else:
            v = str(row[spec]).strip() if spec in cols and row[spec] not in (None, "") else ""
        if not v:
            continue
        if src.get("title_sep"):
            parts.append(v)
        else:
            return v
    return src["title_sep"].join(parts) if parts and src.get("title_sep") else ""


def _source_columns(src: dict[str, Any]) -> list[str]:
    cols = ["id"] + [c for c in src.get("title", []) if isinstance(c, str)]
    for spec in src.get("title", []):
        if isinstance(spec, dict):
            cols += spec.get("join", [])
    cols += list(src.get("fields", {}))
    for s in src.get("sub", []):
        cols += s["c"] if isinstance(s, dict) and isinstance(s["c"], list) else [s["c"] if isinstance(s, dict) else s]
    for k in ("badge", "date"):
        if src.get(k):
            cols.append(src[k])
    if src.get("state"):
        cols.append(src["state"]["col"])
    seen: dict[str, None] = {}
    for c in cols:
        if _IDENT.match(str(c)):
            seen[c] = None
    return list(seen)


def _query_source(conn: sqlite3.Connection, cat: dict[str, Any], src: dict[str, Any], toks: list[str], q: str, today: str, include_done: bool) -> list[dict[str, Any]]:
    table = src.get("table", "")
    if not _IDENT.match(table):
        return []
    try:
        have = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    except sqlite3.Error:
        return []
    if not have or "id" not in have:
        return []
    cols = [c for c in _source_columns(src) if c in have]
    colset = set(cols)
    match_cols = [c for c in dict.fromkeys(
        [c for c in src.get("title", []) if isinstance(c, str)]
        + [c for spec in src.get("title", []) if isinstance(spec, dict) for c in spec.get("join", [])]
        + list(src.get("fields", {}))
    ) if c in colset]
    if not match_cols:
        return []
    clause = " AND ".join("(" + " OR ".join(f"COALESCE({c}, '') LIKE ?" for c in match_cols) + ")" for _ in toks)
    params: list[Any] = [f"%{t}%" for t in toks for _ in match_cols]
    order = src.get("order") or "id DESC"
    # The order comes from the trusted catalog; fall back if it names a column an older schema lacks.
    if any(c not in have and c not in ("asc", "desc") for c in re.findall(r"[a-z_][a-z0-9_]*", order.lower())):
        order = "id DESC"
    sql = f"SELECT {', '.join(cols)} FROM {table} WHERE {clause} ORDER BY {order} LIMIT {CANDIDATES_PER_SOURCE}"
    try:
        rows = conn.execute(sql, params).fetchall()
    except sqlite3.Error:
        return []
    fields_w = src.get("fields", {})
    state = src.get("state")
    out: list[dict[str, Any]] = []
    for r in rows:
        title = _title_of(src, r, colset)
        delta = 0
        st_val = None
        if state and state["col"] in colset:
            st_val = r[state["col"]]
            delta = int(state.get("map", {}).get(str(st_val).strip().lower() if st_val is not None else "", 0))
        if delta < 0 and not include_done:
            continue
        fields = [(r[c], w) for c, w in fields_w.items() if c in colset]
        sc = rank.score(q, title, fields, r[src["date"]] if src.get("date") in colset else None, today, delta)
        if sc is None:
            continue
        sub = " • ".join(p for p in (_fmt_part(s, r, colset) for s in src.get("sub", [])) if p)
        nav = src.get("nav", {})
        out.append({
            "cat": cat["key"],
            "group": cat["label"],
            "icon": cat["icon"],
            "title": _clip(title or cat["label"], 68),
            "subtitle": _clip(sub, 84),
            "view": nav.get("view", ""),
            "subtab": nav.get("subtab", ""),
            "badge": _clip(str(r[src["badge"]]).replace("_", " "), 18) if src.get("badge") in colset and r[src["badge"]] not in (None, "") else "",
            "id": r["id"],
            "status": "" if st_val is None else str(st_val),
            "done": delta < 0,
            "score": sc,
        })
    return out


def _sort_key(row: dict[str, Any]) -> tuple[int, str, Any]:
    return (-row["score"], str(row["title"]).lower(), row["id"] if isinstance(row["id"], int) else 0)


def search_everything(
    conn: sqlite3.Connection,
    query: str,
    settings: dict[str, str] | None = None,
    cat: str = "",
    limit: int = 50,
    offset: int = 0,
    today: str | None = None,
) -> dict[str, Any]:
    q = " ".join(str(query or "").split()).strip()
    toks = rank.tokens(q)
    if not toks:
        return {"query": "", "total": 0, "results": [], "top": [], "sections": [], "categories": []}
    cfg = parse_cfg(settings)
    disabled = _disabled_sections(settings)
    today = today or _date.today().isoformat()
    cats = [c for c in sorted(load_catalog().get("categories", []), key=lambda x: x.get("order", 0)) if category_on(c, cfg, settings, disabled)]
    if cat:
        cats = [c for c in cats if c["key"] == cat]

    by_cat: dict[str, list[dict[str, Any]]] = {}
    for c in cats:
        if not gate_open(c.get("gate"), settings, disabled):
            continue
        rows: list[dict[str, Any]] = []
        for src in c.get("sources", []):
            if gate_open(src.get("gate"), settings, disabled):
                rows += _query_source(conn, c, src, toks, q, today, bool(cfg["include_done"]))
        if rows:
            rows.sort(key=_sort_key)
            by_cat[c["key"]] = rows

    meta = {c["key"]: c for c in cats}
    summary = [{"key": k, "label": meta[k]["label"], "icon": meta[k]["icon"], "count": len(v), "best": v[0]["score"]} for k, v in by_cat.items()]
    summary.sort(key=lambda s: (-s["best"], meta[s["key"]].get("order", 0)))

    if cat:
        rows = by_cat.get(cat, [])
        lim = max(1, min(100, int(limit)))
        off = max(0, int(offset))
        page = rows[off: off + lim]
        return {"query": q, "cat": cat, "count": len(rows), "total": len(rows), "results": page, "has_more": off + lim < len(rows),
                "top": [], "sections": [], "categories": summary}

    flat = sorted((r for rows in by_cat.values() for r in rows), key=_sort_key)
    per = cfg["per_section"]
    sections = [{**s, "rows": by_cat[s["key"]][:per]} for s in summary]
    return {"query": q, "total": len(flat), "results": flat[:LEGACY_RESULTS], "top": flat[:TOP_HITS], "sections": sections, "categories": summary}
