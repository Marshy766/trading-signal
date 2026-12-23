"""Daily OHLCV data from free public endpoints, using only the standard library.

Stocks and ETFs: Yahoo Finance chart API.
Crypto: Binance public market data (no API key), with Yahoo (e.g. BTC-USD) as fallback,
because Binance blocks some regions such as the US (where GitHub Actions runs).

Only fully closed daily candles are returned. Signals are computed on closed bars.

Yahoo answers HTTP 429 to plain Python clients from cloud servers such as GitHub Actions,
but serves requests whose TLS handshake looks like a browser. If the optional curl_cffi
package is installed (see requirements.txt), Yahoo requests go through it.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

try:
    from curl_cffi import requests as _browser_http
except ImportError:  # optional: the standard library is used instead
    _browser_http = None

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
YAHOO_HOSTS = ("https://query1.finance.yahoo.com", "https://query2.finance.yahoo.com")
BINANCE_HOSTS = ("https://data-api.binance.vision", "https://api.binance.com")
DAY_MS = 86_400_000


class DataError(Exception):
    pass


@dataclass
class Bars:
    symbol: str
    source: str
    dates: list[str] = field(default_factory=list)  # YYYY-MM-DD
    open: list[float] = field(default_factory=list)
    high: list[float] = field(default_factory=list)
    low: list[float] = field(default_factory=list)
    close: list[float] = field(default_factory=list)
    volume: list[float] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.close)

    def append(self, date: str, o: float, h: float, l: float, c: float, v: float) -> None:
        if self.dates and date == self.dates[-1]:  # duplicate day: keep the latest row
            self.open[-1], self.high[-1], self.low[-1], self.close[-1], self.volume[-1] = o, h, l, c, v
            return
        self.dates.append(date)
        self.open.append(o)
        self.high.append(h)
        self.low.append(l)
        self.close.append(c)
        self.volume.append(v)

    def slice(self, end: int) -> Bars:
        """Bars [0, end). Used to prove the strategy never looks ahead."""
        return Bars(
            self.symbol,
            self.source,
            self.dates[:end],
            self.open[:end],
            self.high[:end],
            self.low[:end],
            self.close[:end],
            self.volume[:end],
        )


def _get_json(url: str, retries: int = 3, timeout: float = 20.0) -> Any:
    last: Exception | None = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (400, 403, 404, 451):  # not retryable (bad symbol, geo-blocked)
                break
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last = exc
        time.sleep(1.5 * (attempt + 1))
    raise DataError(f"{url.split('?')[0]}: {last}")


_browser_session = None


def _get_json_browser(url: str, retries: int = 3, timeout: float = 20.0) -> Any:
    """Like _get_json, but with a Chrome-like TLS fingerprint (curl_cffi)."""
    global _browser_session
    if _browser_http is None:
        return _get_json(url, retries, timeout)
    if _browser_session is None:
        _browser_session = _browser_http.Session(impersonate="chrome")
    last = ""
    for attempt in range(retries):
        try:
            resp = _browser_session.get(url, timeout=timeout)
            if resp.status_code == 200:
                return resp.json()
            last = f"HTTP {resp.status_code}"
            if resp.status_code in (400, 403, 404, 451):
                break
        except Exception as exc:  # noqa: BLE001  curl_cffi's exception classes differ between versions
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(1.5 * (attempt + 1))
    raise DataError(f"{url.split('?')[0]}: {last}")


# ---------------------------------------------------------------- Yahoo


def parse_yahoo(symbol: str, payload: dict, now_ts: float) -> Bars:
    chart = payload.get("chart") or {}
    if chart.get("error"):
        raise DataError(f"Yahoo error for {symbol}: {chart['error']}")
    results = chart.get("result") or []
    if not results:
        raise DataError(f"Yahoo returned no data for {symbol}")
    res = results[0]
    meta = res.get("meta") or {}
    offset = int(meta.get("gmtoffset") or 0)
    stamps = res.get("timestamp") or []
    quote = ((res.get("indicators") or {}).get("quote") or [{}])[0]
    o, h, l, c, v = (quote.get(k) or [] for k in ("open", "high", "low", "close", "volume"))

    bars = Bars(symbol, "yahoo")
    for i, ts in enumerate(stamps):
        try:
            row = (o[i], h[i], l[i], c[i])
        except IndexError:
            break
        if any(x is None for x in row):
            continue
        vol = v[i] if i < len(v) and v[i] is not None else 0.0
        date = datetime.fromtimestamp(ts + offset, tz=timezone.utc).strftime("%Y-%m-%d")
        bars.append(date, float(row[0]), float(row[1]), float(row[2]), float(row[3]), float(vol))

    # Drop today's candle if the session has not closed yet.
    regular = (meta.get("currentTradingPeriod") or {}).get("regular") or {}
    start, end = regular.get("start"), regular.get("end")
    if bars.dates and start is not None and end is not None and now_ts < end:
        session_date = datetime.fromtimestamp(start + offset, tz=timezone.utc).strftime("%Y-%m-%d")
        if bars.dates[-1] >= session_date:
            _drop_last(bars)
    return bars


def fetch_yahoo(symbol: str, years: float) -> Bars:
    now = time.time()
    params = urllib.parse.urlencode(
        {
            "period1": int(now - years * 365.25 * 86400),
            "period2": int(now),
            "interval": "1d",
            "includePrePost": "false",
            "events": "div,split",
        }
    )
    errors = []
    for host in YAHOO_HOSTS:
        try:
            payload = _get_json_browser(f"{host}/v8/finance/chart/{urllib.parse.quote(symbol)}?{params}")
            return parse_yahoo(symbol, payload, time.time())
        except DataError as exc:
            errors.append(str(exc))
    raise DataError("; ".join(errors))


# ---------------------------------------------------------------- Binance


def parse_binance(symbol: str, rows: list, now_ms: float) -> Bars:
    bars = Bars(symbol, "binance")
    for row in rows:
        open_time, o, h, l, c, v, close_time = row[:7]
        if close_time >= now_ms:  # candle still forming
            continue
        date = datetime.fromtimestamp(open_time / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
        bars.append(date, float(o), float(h), float(l), float(c), float(v))
    return bars


def fetch_binance(pair: str, years: float) -> Bars:
    errors = []
    for host in BINANCE_HOSTS:
        try:
            rows: list = []
            start = int((time.time() - years * 365.25 * 86400) * 1000)
            while True:
                query = urllib.parse.urlencode({"symbol": pair, "interval": "1d", "startTime": start, "limit": 1000})
                chunk = _get_json(f"{host}/api/v3/klines?{query}")
                rows.extend(chunk)
                if len(chunk) < 1000:
                    break
                start = int(chunk[-1][0]) + DAY_MS
            return parse_binance(pair, rows, time.time() * 1000)
        except DataError as exc:
            errors.append(str(exc))
    raise DataError("; ".join(errors))


# ---------------------------------------------------------------- entry point


def fetch(symbol: str, kind: str, years: float) -> Bars:
    """kind is 'crypto' (symbol like BTC) or 'stock' (Yahoo ticker like SPY)."""
    if kind == "crypto":
        base = symbol.upper()
        try:
            bars = fetch_binance(f"{base}USDT", years)
        except DataError as binance_err:
            try:
                bars = fetch_yahoo(f"{base}-USD", years)
            except DataError as yahoo_err:
                raise DataError(f"Binance: {binance_err} | Yahoo: {yahoo_err}") from None
        bars.symbol = base
    else:
        bars = fetch_yahoo(symbol.upper(), years)
    if len(bars) == 0:
        raise DataError(f"{symbol}: no closed daily bars")
    # Short histories (new listings) are allowed: the strategy reports them as "not enough history".
    return bars


def _drop_last(bars: Bars) -> None:
    for series in (bars.dates, bars.open, bars.high, bars.low, bars.close, bars.volume):
        series.pop()
