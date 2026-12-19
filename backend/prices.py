"""Free daily stock/ETF/crypto price fetcher (Yahoo Finance public chart endpoint, zero deps)
plus manual/weekly snapshot helpers."""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .db import get_settings

CRYPTO_MAP = {
    "BTC": "BTC-USD",
    "ETH": "ETH-USD",
    "SOL": "SOL-USD",
    "DOGE": "DOGE-USD",
    "ADA": "ADA-USD",
    "XRP": "XRP-USD",
    "LTC": "LTC-USD",
    "MATIC": "MATIC-USD",
    "AVAX": "AVAX-USD",
    "LINK": "LINK-USD",
}


def resolve_yahoo_symbol(symbol: str, asset_type: str = "") -> str:
    sym = (symbol or "").upper().strip()
    if not sym:
        return ""
    if "-" in sym:
        return sym
    if (asset_type or "").lower() == "crypto" or sym in CRYPTO_MAP:
        return CRYPTO_MAP.get(sym, f"{sym}-USD")
    return sym


def parse_yahoo_chart_json(payload: dict[str, Any]) -> tuple[float | None, float | None, str]:
    """Extract (latest_price, prev_close, iso_date) from Yahoo v8 chart JSON."""
    chart = (payload or {}).get("chart") or {}
    results = chart.get("result") or []
    if not results:
        return None, None, dt.date.today().isoformat()
    res = results[0]
    meta = res.get("meta") or {}
    price = meta.get("regularMarketPrice")
    prev = meta.get("chartPreviousClose") or meta.get("previousClose")

    # Fallback to last non-null close from quote series
    closes = ((res.get("indicators") or {}).get("quote") or [{}])[0].get("close") or []
    valid_closes = [c for c in closes if c is not None]
    if price is None and valid_closes:
        price = valid_closes[-1]
    if prev is None and len(valid_closes) >= 2:
        prev = valid_closes[-2]
    elif len(valid_closes) >= 2 and meta.get("previousClose") is None:
        # Use second-to-last daily bar close for true 1-day delta
        prev = valid_closes[-2]

    ts = meta.get("regularMarketTime")
    date_str = dt.date.today().isoformat()
    if ts:
        try:
            date_str = dt.date.fromtimestamp(int(ts)).isoformat()
        except Exception:
            pass

    return (
        round(float(price), 4) if price is not None else None,
        round(float(prev), 4) if prev is not None else None,
        date_str,
    )


def fetch_yahoo_quote(yahoo_symbol: str, timeout: float = 6.0) -> tuple[float | None, float | None, str]:
    qsym = urllib.parse.quote(yahoo_symbol)
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{qsym}?range=5d&interval=1d"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    return parse_yahoo_chart_json(data)


def record_price_snapshot(
    conn: sqlite3.Connection,
    symbol: str,
    price: float,
    date_str: str | None = None,
    prev_close: float | None = None,
    source: str = "manual",
) -> None:
    sym = (symbol or "").upper().strip()
    if not sym or price is None or price <= 0:
        return
    d = (date_str or dt.date.today().isoformat())[:10]
    if prev_close is None:
        prev_row = conn.execute(
            "SELECT price FROM holding_price_history WHERE symbol = ? AND date < ? ORDER BY date DESC LIMIT 1",
            (sym, d),
        ).fetchone()
        if prev_row:
            prev_close = float(prev_row["price"])
    conn.execute(
        """INSERT INTO holding_price_history (symbol, date, price, prev_close, source)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(symbol, date) DO UPDATE SET
            price=excluded.price,
            prev_close=COALESCE(excluded.prev_close, holding_price_history.prev_close),
            source=excluded.source""",
        (sym, d, round(float(price), 4), round(float(prev_close), 4) if prev_close is not None else None, source),
    )
    conn.execute(
        "UPDATE holdings SET current_price=?, updated_at=datetime('now') WHERE UPPER(symbol)=?",
        (round(float(price), 4), sym),
    )


def sync_investment_account_balances(conn: sqlite3.Connection) -> None:
    """Keep investment account balances aligned with itemized holdings when a price snapshot updates."""
    rows = conn.execute(
        "SELECT account_id, SUM(shares * current_price) AS mv FROM holdings GROUP BY account_id"
    ).fetchall()
    for r in rows:
        if r["mv"] is not None:
            conn.execute("UPDATE accounts SET balance=? WHERE id=?", (round(float(r["mv"]), 2), r["account_id"]))


def refresh_daily_prices(conn: sqlite3.Connection, force: bool = False) -> dict[str, Any]:
    """Pull latest prices once per day for all holdings (or always when force=True)."""
    settings = get_settings(conn)
    if not force and settings.get("auto_fetch_stock_prices", "true") != "true":
        return {"skipped": True, "reason": "auto_fetch_disabled", "updated": [], "failed": []}

    today = dt.date.today().isoformat()
    h_rows = conn.execute(
        "SELECT DISTINCT UPPER(symbol) AS symbol, asset_type FROM holdings WHERE UPPER(symbol) != ''"
    ).fetchall()
    if not h_rows:
        return {"skipped": True, "reason": "no_holdings", "updated": [], "failed": []}

    updated = []
    failed = []
    already = []

    for r in h_rows:
        sym = r["symbol"]
        if not force:
            exists = conn.execute(
                "SELECT 1 FROM holding_price_history WHERE symbol = ? AND date = ? AND source = 'yahoo'",
                (sym, today),
            ).fetchone()
            if exists:
                already.append(sym)
                continue

        ysym = resolve_yahoo_symbol(sym, r["asset_type"])
        try:
            price, prev_close, qdate = fetch_yahoo_quote(ysym)
            if price is not None and price > 0:
                record_price_snapshot(conn, sym, price, today, prev_close, source="yahoo")
                updated.append({"symbol": sym, "price": price, "prev_close": prev_close, "market_date": qdate})
            else:
                failed.append({"symbol": sym, "error": "No price returned"})
        except Exception as exc:
            failed.append({"symbol": sym, "error": str(exc)[:120]})

    if updated:
        sync_investment_account_balances(conn)
    conn.commit()
    return {
        "date": today,
        "updated": updated,
        "already_fresh": already,
        "failed": failed,
        "updated_count": len(updated),
    }
