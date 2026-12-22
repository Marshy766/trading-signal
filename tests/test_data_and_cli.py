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
