import json
from datetime import datetime, timezone

from signals.__main__ import main
from signals.data import parse_binance, parse_yahoo

DAY = 86400


def ts(d):
    return int(datetime.fromisoformat(d).replace(tzinfo=timezone.utc).timestamp())


def yahoo_payload(stamps, closes, start, end):
    return {
        "chart": {
            "error": None,
            "result": [
                {
                    "meta": {"gmtoffset": -18000, "currentTradingPeriod": {"regular": {"start": start, "end": end}}},
                    "timestamp": stamps,
                    "indicators": {
                        "quote": [{"open": closes, "high": closes, "low": closes, "close": closes, "volume": [100] * len(closes)}]
                    },
                }
            ],
        }
    }


def test_yahoo_skips_nulls_and_drops_open_session():
    # Three US sessions at 09:30 New York (14:30 UTC); the last one is still trading.
    stamps = [ts("2024-03-04T14:30:00"), ts("2024-03-05T14:30:00"), ts("2024-03-06T14:30:00")]
    payload = yahoo_payload(stamps, [10.0, None, 12.0], start=stamps[2], end=stamps[2] + 6.5 * 3600)
    during = parse_yahoo("SPY", payload, now_ts=stamps[2] + 3600)
    assert during.dates == ["2024-03-04"]
    after = parse_yahoo("SPY", payload, now_ts=stamps[2] + 7 * 3600)
    assert after.dates == ["2024-03-04", "2024-03-06"] and after.close == [10.0, 12.0]


def test_binance_drops_forming_candle():
    day_ms = DAY * 1000
    t0 = ts("2024-03-04T00:00:00") * 1000
    rows = [[t0 + i * day_ms, "1", "2", "0.5", "1.5", "10", t0 + (i + 1) * day_ms - 1] for i in range(3)]
    bars = parse_binance("BTCUSDT", rows, now_ms=t0 + 2 * day_ms + 5)
    assert bars.dates == ["2024-03-04", "2024-03-05"] and bars.close == [1.5, 1.5]


def test_demo_run_writes_reports(tmp_path):
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"crypto": ["BTC", "ETH"], "stocks": ["SPY"], "allow_short": False}))
    assert main(["--demo", "--config", str(cfg), "--out", str(tmp_path / "r")]) == 0
    md = (tmp_path / "r" / "demo-latest.md").read_text()
    assert md.startswith("> **DEMO") and "## Backtest" in md
    data = json.loads((tmp_path / "r" / "demo-latest.json").read_text())
    assert len(data["calls"]) == 3
    assert all(c["action"] != "SHORT" for c in data["calls"])


def test_shorts_can_be_off_for_stocks_only(tmp_path):
    cfg = tmp_path / "config.json"
    cfg.write_text(
        json.dumps(
            {"crypto": ["A", "B", "C"], "stocks": ["D", "E", "F"], "allow_short_crypto": True, "allow_short_stocks": False}
        )
    )
    assert main(["--demo", "--config", str(cfg), "--out", str(tmp_path / "r")]) == 0
    data = json.loads((tmp_path / "r" / "demo-latest.json").read_text())
    kinds = {sym: s["kind"] for sym, s in data["backtest"].items()}
    for s in data["backtest"].values():
        assert s["shorts"] == (s["kind"] == "crypto")
        assert s["active"] == (s["long_short"] if s["shorts"] else s["long_only"])
    assert all(c["action"] != "SHORT" for c in data["calls"] if kinds[c["symbol"]] == "stock")


class _FakeResp:
    def __init__(self, status, payload=None):
        self.status_code, self._payload = status, payload

    def json(self):
        return self._payload


def test_yahoo_uses_browser_client_and_retries(monkeypatch):
    from signals import data

    calls = []

    class FakeSession:
        def __init__(self, impersonate):
            assert impersonate == "chrome"

        def get(self, url, timeout):
            calls.append(url)
            return _FakeResp(429) if len(calls) == 1 else _FakeResp(200, {"ok": 1})

    class FakeModule:
        Session = FakeSession

    monkeypatch.setattr(data, "_browser_http", FakeModule)
    monkeypatch.setattr(data, "_browser_session", None)
    monkeypatch.setattr(data.time, "sleep", lambda s: None)
    assert data._get_json_browser("https://example/x?a=1") == {"ok": 1}
    assert len(calls) == 2


def test_yahoo_browser_client_gives_up_on_404(monkeypatch):
    from signals import data

    class FakeSession:
        def __init__(self, impersonate):
            pass

        def get(self, url, timeout):
            return _FakeResp(404)

    class FakeModule:
        Session = FakeSession

    monkeypatch.setattr(data, "_browser_http", FakeModule)
    monkeypatch.setattr(data, "_browser_session", None)
    monkeypatch.setattr(data.time, "sleep", lambda s: None)
    try:
        data._get_json_browser("https://example/BAD?a=1")
    except data.DataError as exc:
        assert "HTTP 404" in str(exc)
    else:
        raise AssertionError("expected DataError")


def test_yahoo_falls_back_to_stdlib_without_curl_cffi(monkeypatch):
    from signals import data

    monkeypatch.setattr(data, "_browser_http", None)
    monkeypatch.setattr(data, "_get_json", lambda url, retries, timeout: {"via": "urllib"})
    assert data._get_json_browser("https://example/x") == {"via": "urllib"}


def _call(action, score):
    from signals.strategy import Call

    return Call(
        symbol="CRM",
        kind="stock",
        date="2026-12-22",
        action=action,
        close=100.0,
        score=score,
        components=None,
        rsi=23.0,
        adx=30.0,
        atr_pct=2.0,
        entry=100.0,
        stop=105.0,
        target1=90.0,
        reasons=["bearish but RSI 23 is oversold"],
    )


def test_bearish_wait_and_short_become_no_trade_when_shorts_off():
    from signals.__main__ import apply_short_policy

    for action in ("SHORT", "WAIT"):
        c = _call(action, -93.0)
        apply_short_policy(c, allow_short=False)
        assert c.action == "NO TRADE" and c.entry is None and c.stop is None and c.target1 is None
        assert c.reasons[0].startswith("bearish setup (score -93); shorts are off for stocks")


def test_short_policy_leaves_other_calls_alone():
    from signals.__main__ import apply_short_policy

    cases = [("WAIT", 80.0, False), ("LONG", 70.0, False), ("SHORT", -70.0, True), ("WAIT", -93.0, True)]
    for action, score, allow in cases:
        c = _call(action, score)
        apply_short_policy(c, allow_short=allow)
        assert c.action == action


def test_new_listing_is_too_new_not_a_data_error(tmp_path, monkeypatch):
    """An asset with 22 days of history (like a fresh IPO) gets a 'too new' line instead of an error."""
    import signals.__main__ as cli
    from signals import report
    from signals.strategy import Call
    from signals.synthetic import make_bars

    monkeypatch.setattr(cli, "fetch", lambda sym, kind, years: make_bars(sym, n=22 if sym == "NEWCO" else 1500, seed=3))
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"crypto": [], "stocks": ["OLDCO", "NEWCO"], "allow_short_stocks": False}))
    assert cli.main(["--no-notify", "--config", str(cfg), "--out", str(tmp_path / "r")]) == 0

    data = json.loads((tmp_path / "r" / "latest.json").read_text())
    assert data["errors"] == {}
    new = next(c for c in data["calls"] if c["symbol"] == "NEWCO")
    assert new["action"] == "NO TRADE" and new["score"] is None and new["history_days"] == 22
    assert new["reasons"][0] == "not enough history yet: 22 of 221 trading days"
    assert data["backtest"]["NEWCO"]["active"]["trades"] == 0

    md = (tmp_path / "r" / "latest.md").read_text()
    assert "| NEWCO |" in md and "not enough history yet: 22 of 221 trading days" in md
    assert "| NEWCO | too new | 0 |" in md

    text = report.short_text(data["date"], [Call(**c) for c in data["calls"]], data["errors"])
    assert "⏳ Too new to score (needs 221 trading days): NEWCO 22 days" in text
    assert "No data for" not in text
