"""Markdown/JSON reports and Telegram/Discord delivery."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict

from .strategy import LONG, MIN_HISTORY, SHORT, WAIT, Call, fmt

SIDE_EMOJI = {LONG: "🟢", SHORT: "🔴", WAIT: "🟡"}


def _pct(x: float | None, signed: bool = False) -> str:
    if x is None:
        return "-"
    return f"{x:+.1f}%" if signed else f"{x:.1f}%"


def _num(x: float | None, nd: int = 2) -> str:
    return "-" if x is None else f"{x:.{nd}f}"


def _record(call: Call) -> str:
    rec = call.track_record or {}
    if not rec.get("trades"):
        return "no past trades"
    text = f"{rec['win_rate']:.0f}% win, {rec['avg_r']:+.2f}R avg, {rec['trades']} trades"
    return text + " (small sample)" if rec["trades"] < 20 else text


def markdown(run_date: str, calls: list, summaries: dict, pooled: dict, errors: dict, settings: dict) -> str:
    actionable = [c for c in calls if c.action in (LONG, SHORT)]
    waiting = [c for c in calls if c.action == WAIT]
    idle = [c for c in calls if c.action not in (LONG, SHORT, WAIT)]
    lines = [
        f"# Daily signals for {run_date}",
        "",
        (
            "Signals from daily-candle technical analysis. They are probabilities, not certainties, and this is "
            "not financial advice. Check the backtest section before trusting any call. Risk a fixed small amount "
            f"per trade: position size = account × {settings['risk_per_trade_pct']:g}% ÷ (entry − stop)."
        ),
        "",
        "## Calls",
        "",
    ]
    if actionable:
        lines += [
            (
                "| Asset | Call | Score | Entry | Don't chase past | Stop | Target 1 | Target 2 | Risk "
                "| Past record of this call on this asset |"
            ),
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
        for c in sorted(actionable, key=lambda x: -abs(x.score or 0)):
            lines.append(
                f"| **{c.symbol}** | {SIDE_EMOJI[c.action]} {c.action} | {c.score:+.0f} | {fmt(c.entry)} | {fmt(c.entry_max)} | "
                f"{fmt(c.stop)} | {fmt(c.target1)} | {fmt(c.target2)} | {c.risk_pct:.1f}% | {_record(c)} |"
            )
    else:
        lines.append("No asset passes the filters today. Sitting out is a valid position.")
    lines.append("")

    if waiting:
        lines += ["## Watch list (setup is there, but price is stretched)", ""]
        for c in waiting:
            lines.append(f"- **{c.symbol}** (score {c.score:+.0f}): {c.reasons[0]}")
        lines.append("")

    if actionable or waiting:
        lines += ["## Why", ""]
        for c in actionable + waiting:
            lines.append(
                f"**{c.symbol}** closed at {fmt(c.close)} on {c.date}. RSI {_num(c.rsi, 0)}, "
                f"ADX {_num(c.adx, 0)}, daily range (ATR) {_pct(c.atr_pct)}."
            )
            for r in c.reasons:
                lines.append(f"- {r}")
            if c.stop_note:
                lines.append(f"- stop placed {c.stop_note}")
            lines.append(
                f"- support: {', '.join(fmt(x) for x in c.support or []) or '-'}; "
                f"resistance: {', '.join(fmt(x) for x in c.resistance or []) or '-'}"
            )
            lines.append("")

    lines += ["## No trade", "", "| Asset | Close | Score | RSI | ADX | Reason |", "|---|---|---|---|---|---|"]
    for c in idle:
        score = f"{c.score:+.0f}" if c.score is not None else "-"
        lines.append(f"| {c.symbol} | {fmt(c.close)} | {score} | {_num(c.rsi, 0)} | {_num(c.adx, 0)} | {c.reasons[0]} |")
    if errors:
        for sym, err in errors.items():
            lines.append(f"| {sym} | - | - | - | - | data error: {err[:120]} |")
    lines.append("")

    lines += [
        "## Backtest: how these exact rules did in the past",
        "",
        (
            "Entry at the next open, stop/target fixed at signal time, stop assumed hit first when both are touched, "
            f"{settings['fee_pct_crypto']}% (crypto) / {settings['fee_pct_stock']}% (stocks) cost per side. "
            f"Crypto: {_sides_text(settings['shorts']['crypto'])}. Stocks: {_sides_text(settings['shorts']['stock'])}. "
            f"Returns assume each trade risks {settings['risk_per_trade_pct']:g}% of the account, as above."
        ),
        "",
        (
            "| Asset | Period | Trades | Win rate | Avg R | Profit factor | Strategy return | Strategy max DD "
            "| Buy & hold return | B&H max DD | Time in market |"
        ),
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for sym, s in summaries.items():
        both = s["active"]
        if not both.get("trades"):
            period = f"{both['from'][:7]}→{both['to'][:7]}" if both.get("from") else "too new"
            lines.append(f"| {sym} | {period} | 0 | - | - | - | - | - | - | - | - |")
            continue
        lines.append(
            f"| {sym} | {both['from'][:7]}→{both['to'][:7]} | {both['trades']} | {_pct(both['win_rate'])} | "
            f"{both['avg_r']:+.2f} | {_num(both['profit_factor'])} | {_pct(both['return_pct'], True)} | "
            f"{_pct(both['max_dd_pct'])} | {_pct(both['bh_return_pct'], True)} | {_pct(both['bh_max_dd_pct'])} | "
            f"{_pct(both['exposure_pct'])} |"
        )
    lines.append("")
    if pooled.get("trades"):
        lines += [
            (
                f"All assets pooled: {pooled['trades']} trades, {pooled['win_rate']:.0f}% win rate, "
                f"{pooled['avg_r']:+.2f}R average per trade, profit factor {_num(pooled['profit_factor'])}. "
                f"Longs: {_side(pooled, LONG)}."
                + (f" Shorts: {_side(pooled, SHORT)}." if any(settings["shorts"].values()) else "")
            ),
            "",
            (
                "Reading this: R is profit or loss divided by the amount risked (entry to stop), after costs. "
                "Average R above zero means the calls made money. With the 2R target, the break-even win rate is "
                "about 33% if every trade ends at the stop or target 1. Buy & hold keeps 100% of the money in all "
                "the time. The strategy risks a small slice per trade and often sits out, so it usually makes less "
                "in strong bull markets and loses much less in crashes. Under about 30 trades, win rates are mostly "
                "noise."
            ),
            "",
        ]
    return "\n".join(lines)


def _sides_text(shorts: bool) -> str:
    return "long and short trades" if shorts else "long trades only (shorts are off in config.json)"


def _side(pooled: dict, side: str) -> str:
    s = pooled.get("by_side", {}).get(side) or {}
    if not s.get("trades"):
        return "none"
    return f"{s['trades']} trades, {s['win_rate']:.0f}% win, {s['avg_r']:+.2f}R"


def report_url() -> str:
    """Link to the committed report when running in GitHub Actions, else the local path."""
    server, repo = os.environ.get("GITHUB_SERVER_URL"), os.environ.get("GITHUB_REPOSITORY")
    branch = os.environ.get("GITHUB_REF_NAME") or "main"
    if server and repo:
        return f"{server}/{repo}/blob/{branch}/reports/latest.md"
    return "reports/latest.md"


AVOID_BUYING = "bearish setup"  # first reason of calls turned into "avoid buying" because shorts are off


def _scored(c: Call) -> str:
    return f"{c.symbol} {c.score:+.0f}" if c.score is not None else c.symbol


def short_text(run_date: str, calls: list, errors: dict | None = None) -> str:
    """Compact message for Telegram / Discord."""
    lines = [f"Daily signals {run_date}"]
    actionable = sorted((c for c in calls if c.action in (LONG, SHORT)), key=lambda x: -abs(x.score or 0))
    if not actionable:
        lines.append("No trades today.")
    for c in actionable:
        lines.append(
            f"{SIDE_EMOJI[c.action]} {c.symbol} {c.action} @ {fmt(c.entry)} (max {fmt(c.entry_max)}) | "
            f"SL {fmt(c.stop)} | TP1 {fmt(c.target1)} | TP2 {fmt(c.target2)} | score {c.score:+.0f} | {_record(c)}"
        )
    waiting = [c.symbol for c in calls if c.action == WAIT]
    if waiting:
        lines.append("🟡 Watching: " + ", ".join(waiting))
    idle = [c for c in calls if c.action not in (LONG, SHORT, WAIT)]
    avoid = [c for c in idle if c.reasons and c.reasons[0].startswith(AVOID_BUYING)]
    if avoid:
        lines.append("⛔ Avoid buying (bearish, stock shorts are off): " + ", ".join(_scored(c) for c in avoid))
    too_new = [c for c in idle if c.score is None and c.history_days is not None and c.history_days < MIN_HISTORY]
    rest = [c for c in idle if c not in avoid and c not in too_new]
    if rest:
        lines.append("⚪ No trade today (needs score ±50 and a clear trend): " + ", ".join(_scored(c) for c in rest))
    if too_new:
        lines.append(
            f"⏳ Too new to score (needs {MIN_HISTORY} trading days): "
            + ", ".join(f"{c.symbol} {c.history_days} days" for c in too_new)
        )
    if errors:
        lines.append("⚠️ No data for: " + ", ".join(errors))
    lines.append(f"Not financial advice. Full report and backtest: {report_url()}")
    return "\n".join(lines)


def to_json(run_date: str, calls: list, summaries: dict, pooled: dict, errors: dict) -> str:
    return json.dumps(
        {
            "date": run_date,
            "calls": [asdict(c) for c in calls],
            "backtest": summaries,
            "pooled": pooled,
            "errors": errors,
        },
        indent=2,
        default=str,
    )


def notify(text: str) -> tuple[list, bool]:
    """Send to Telegram and/or Discord if their environment variables are set.

    Returns (status lines, all_ok). all_ok is False if any configured channel failed.
    """
    status = []
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if token and chat:
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        bodies = [
            urllib.parse.urlencode({"chat_id": chat, "text": part, "disable_web_page_preview": "true"}).encode()
            for part in split_message(text, 4000)
        ]
        status.append("telegram: " + _post_all(url, bodies, "application/x-www-form-urlencoded"))
    hook = os.environ.get("DISCORD_WEBHOOK_URL")
    if hook:
        bodies = [json.dumps({"content": part}).encode() for part in split_message(text, 1990)]
        status.append("discord: " + _post_all(hook, bodies, "application/json"))
    if not status:
        status.append("no TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID or DISCORD_WEBHOOK_URL set: nothing sent")
    return status, all(" sent " in f" {line} " for line in status if line.startswith(("telegram", "discord")))


def split_message(text: str, limit: int) -> list:
    """Split text into parts of at most `limit` characters, breaking between lines where possible."""
    parts, current = [], ""
    for line in text.split("\n"):
        while len(line) > limit:  # a single overlong line: hard-cut it
            if current:
                parts.append(current)
                current = ""
            parts.append(line[:limit])
            line = line[limit:]
        candidate = f"{current}\n{line}" if current else line
        if len(candidate) > limit:
            parts.append(current)
            current = line
        else:
            current = candidate
    if current:
        parts.append(current)
    return parts


def _post_all(url: str, bodies: list, content_type: str) -> str:
    """Send the parts in order and stop at the first failure."""
    for i, body in enumerate(bodies):
        result = _post(url, body, content_type)
        if not result.startswith("sent"):
            return result if len(bodies) == 1 else f"{result} on part {i + 1} of {len(bodies)}"
    return result if len(bodies) == 1 else f"{result} x{len(bodies)} parts"


def _post(url: str, body: bytes, content_type: str) -> str:
    req = urllib.request.Request(url, data=body, headers={"Content-Type": content_type, "User-Agent": "trading-signals"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return f"sent ({resp.status})"
    except urllib.error.HTTPError as exc:
        # Telegram explains the problem in the body, e.g. "Unauthorized" or "Bad Request: chat not found".
        try:
            detail = json.loads(exc.read().decode("utf-8", "replace")).get("description", "")
        except ValueError:
            detail = ""
        return f"failed (HTTP {exc.code} {detail})".strip()
    except (urllib.error.URLError, OSError, ValueError) as exc:  # never crash the run over a notification
        return f"failed ({type(exc).__name__})"
