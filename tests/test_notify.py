import io
import json
import urllib.error
import urllib.parse

import pytest

from signals import report
from signals.strategy import LONG, Call


class FakeResponse:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def sent(monkeypatch):
    """Capture outgoing requests instead of hitting the network."""
    requests = []

    def fake_urlopen(req, timeout):
        requests.append(req)
        return FakeResponse()

    monkeypatch.setattr(report.urllib.request, "urlopen", fake_urlopen)
    for var in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "DISCORD_WEBHOOK_URL"):
        monkeypatch.delenv(var, raising=False)
    return requests


def test_telegram_request(sent, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    status, ok = report.notify("hello")
    assert ok and status == ["telegram: sent (200)"]
    (req,) = sent
    assert req.full_url == "https://api.telegram.org/bot123:abc/sendMessage"
    assert urllib.parse.parse_qs(req.data.decode()) == {
        "chat_id": ["42"],
        "text": ["hello"],
        "disable_web_page_preview": ["true"],
    }


def test_nothing_configured_is_not_a_failure(sent):
    status, ok = report.notify("hello")
    assert ok and sent == [] and "nothing sent" in status[0]


def test_telegram_error_is_explained_without_leaking_token(monkeypatch):
    body = json.dumps({"ok": False, "description": "Bad Request: chat not found"}).encode()

    def fail(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 400, "Bad Request", {}, io.BytesIO(body))

    monkeypatch.setattr(report.urllib.request, "urlopen", fail)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:secret")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    status, ok = report.notify("hello")
    assert not ok
    assert status == ["telegram: failed (HTTP 400 Bad Request: chat not found)"]
    assert "secret" not in status[0]


def test_short_text_has_call_errors_and_link(monkeypatch):
    monkeypatch.setenv("GITHUB_SERVER_URL", "https://github.com")
    monkeypatch.setenv("GITHUB_REPOSITORY", "me/bot")
    monkeypatch.setenv("GITHUB_REF_NAME", "main")
    call = Call(
        symbol="BTC",
        kind="crypto",
        date="2025-01-01",
        action=LONG,
        close=100.0,
        score=72.0,
        components=None,
        rsi=60.0,
        adx=25.0,
        atr_pct=3.0,
        entry=100.0,
        entry_max=101.0,
        stop=95.0,
        target1=110.0,
        target2=115.0,
        track_record={"trades": 25, "win_rate": 48.0, "avg_r": 0.3},
    )
    text = report.short_text("2025-01-02", [call], {"SOL": "timeout"})
    assert "🟢 BTC LONG @ 100.00 (max 101.00) | SL 95.00 | TP1 110.00 | TP2 115.00 | score +72" in text
    assert "⚠️ No data for: SOL" in text
    assert text.endswith("https://github.com/me/bot/blob/main/reports/latest.md")


def test_split_message_keeps_lines_whole():
    lines = [f"line {i:03d} " + "x" * 40 for i in range(200)]
    text = "\n".join(lines)
    parts = report.split_message(text, 4000)
    assert len(parts) > 1
    assert all(len(p) <= 4000 for p in parts)
    assert "\n".join(parts) == text


def test_split_message_hard_cuts_overlong_line():
    parts = report.split_message("a" * 25, 10)
    assert parts == ["a" * 10, "a" * 10, "a" * 5]


def test_long_message_is_sent_in_parts(sent, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    text = "\n".join("y" * 90 for _ in range(100))  # about 9,100 characters
    status, ok = report.notify(text)
    assert ok and status == ["telegram: sent (200) x3 parts"]
    texts = [urllib.parse.parse_qs(r.data.decode())["text"][0] for r in sent]
    assert "\n".join(texts) == text


def test_short_text_lists_no_trade_assets():
    def idle(sym, score):
        return Call(
            symbol=sym,
            kind="stock",
            date="2026-12-22",
            action="NO TRADE",
            close=1.0,
            score=score,
            components=None,
            rsi=50.0,
            adx=20.0,
            atr_pct=1.0,
        )

    from signals.__main__ import apply_short_policy

    crm = idle("CRM", -93.0)
    crm.action, crm.reasons = "WAIT", ["bearish but RSI 23 is oversold"]
    apply_short_policy(crm, allow_short=False)
    text = report.short_text("2026-12-23", [idle("AAPL", 15.0), crm, idle("NVDA", -14.4), idle("NEW", None)])
    assert "No trades today." in text
    assert "⛔ Avoid buying (bearish, stock shorts are off): CRM -93" in text
    assert "⚪ No trade today (needs score ±50 and a clear trend): AAPL +15, NVDA -14, NEW" in text
    assert "Watching" not in text
