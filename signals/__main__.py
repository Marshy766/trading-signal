"""Daily run: fetch data, backtest the rules on each asset, publish today's calls.

python -m signals                 # live data, writes reports/, sends notifications if configured
python -m signals --demo          # synthetic data, no network (for checking the pipeline)
python -m signals --no-notify     # skip Telegram/Discord

Exit codes: 0 ok, 1 no market data at all, 2 a configured Telegram/Discord send failed.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import backtest, report
from .data import DataError, fetch
from .strategy import LONG, NONE, SHORT, WAIT, Params, analyze, make_call
from .synthetic import make_bars

ROOT = Path(__file__).resolve().parent.parent


def apply_short_policy(call, allow_short: bool) -> None:
    """With shorts off, every bearish call (SHORT, or WAIT for a bounce to short) becomes "avoid buying"."""
    if allow_short or call.action not in (SHORT, WAIT) or call.score is None or call.score >= 0:
        return
    call.reasons.insert(0, f"{report.AVOID_BUYING} (score {call.score:+.0f}); shorts are off for {call.kind}s, so avoid buying")
    call.action = NONE
    call.entry = call.entry_max = call.stop = call.target1 = call.target2 = call.risk_pct = None
    call.stop_note = ""


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(prog="signals", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=str(ROOT / "config.json"))
    ap.add_argument("--out", default=str(ROOT / "reports"))
    ap.add_argument("--demo", action="store_true", help="use synthetic data instead of market data")
    ap.add_argument("--no-notify", action="store_true")
    args = ap.parse_args(argv)

    cfg = json.loads(Path(args.config).read_text())
    params = Params()
    risk_pct = float(cfg.get("risk_per_trade_pct", 1))
    shorts = {  # per asset class; the older single "allow_short" key still works as the default
        "crypto": bool(cfg.get("allow_short_crypto", cfg.get("allow_short", True))),
        "stock": bool(cfg.get("allow_short_stocks", cfg.get("allow_short", True))),
    }
    sides = (LONG, SHORT) if any(shorts.values()) else (LONG,)
    run_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    universe = [(s, "crypto") for s in cfg.get("crypto", [])] + [(s, "stock") for s in cfg.get("stocks", [])]
    if args.demo:
        universe = [(f"DEMO{i + 1}", kind) for i, (_, kind) in enumerate(universe[:6])]

    calls, summaries, errors, all_trades = [], {}, {}, []
    for i, (symbol, kind) in enumerate(universe):
        try:
            bars = make_bars(symbol, seed=i + 7) if args.demo else fetch(symbol, kind, cfg.get("history_years", 6))
        except DataError as exc:
            errors[symbol] = str(exc)
            print(f"[skip] {symbol}: {exc}", file=sys.stderr)
            continue

        a = analyze(bars)
        fee = cfg.get("fee_pct_crypto" if kind == "crypto" else "fee_pct_stock", 0.1) / 100
        per_year = 365 if kind == "crypto" else 252
        res_ls = backtest.run(a, params, fee, (LONG, SHORT), risk_pct)
        res_l = backtest.run(a, params, fee, (LONG,), risk_pct)
        allow_short = shorts[kind]
        active = res_ls if allow_short else res_l
        summaries[symbol] = {
            "kind": kind,
            "shorts": allow_short,
            "active": backtest.summary(active, per_year),
            "long_short": backtest.summary(res_ls, per_year),
            "long_only": backtest.summary(res_l, per_year),
        }
        all_trades += active.trades

        call = make_call(a, kind, params)
        apply_short_policy(call, allow_short)
        if call.action in (LONG, SHORT):
            call.track_record = backtest.trade_stats([t for t in active.trades if t.side == call.action])
        calls.append(call)
        print(f"{symbol:6} {call.action:8} score={call.score}  trades={len(active.trades)}")

    pooled = backtest.trade_stats(all_trades)
    pooled["by_side"] = {s: backtest.trade_stats([t for t in all_trades if t.side == s]) for s in sides}

    settings = {k: cfg.get(k) for k in ("fee_pct_crypto", "fee_pct_stock")}
    settings.update(risk_per_trade_pct=risk_pct, shorts=shorts)
    md = report.markdown(run_date, calls, summaries, pooled, errors, settings)
    if args.demo:
        md = "> **DEMO: synthetic random-walk data, not real prices. Do not trade on this.**\n\n" + md

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    prefix = "demo-" if args.demo else ""
    for name in (f"{prefix}{run_date}.md", f"{prefix}latest.md"):
        (out / name).write_text(md)
    (out / f"{prefix}latest.json").write_text(report.to_json(run_date, calls, summaries, pooled, errors))
    print(f"wrote {out / (prefix + 'latest.md')}")

    sent_ok = True
    if not args.demo and not args.no_notify:
        status, sent_ok = report.notify(report.short_text(run_date, calls, errors))
        for line in status:
            print(line)

    if not calls:
        print("no data for any asset", file=sys.stderr)
        return 1
    if not sent_ok:
        print("notification failed; see the line above", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
