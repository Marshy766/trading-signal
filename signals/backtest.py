"""Bar-by-bar backtest of the exact calls the bot publishes.

Rules, chosen to be conservative:
  * A signal on bar t's close is entered at bar t+1's open.
  * Entry is skipped if the open gaps more than max_gap_atr past the signal close
    (the call's "don't chase" price) or opens beyond the stop.
  * Stop and target are the levels printed in the call, fixed at signal time.
  * If a bar touches both stop and target, the stop is assumed to fill first.
  * A gap through the stop fills at the (worse) open price.
  * Exits: stop, target 1, time limit (max_hold bars, at the close), or an
    opposite signal (at the next open).
  * Fees/slippage are charged on both entry and exit.
  * One position per asset, no leverage. With risk_pct set, each position is sized so that
    hitting the stop loses risk_pct of equity (the sizing rule printed in the report);
    otherwise 100% of equity goes into every trade.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field

from .strategy import LONG, SHORT, WARMUP, Analysis, Params, raw_signal, stop_price


@dataclass
class Trade:
    side: str
    signal_date: str
    entry_date: str
    entry: float
    stop: float
    target: float
    exit_date: str = ""
    exit: float = 0.0
    reason: str = ""
    bars: int = 0
    r: float = 0.0
    ret_pct: float = 0.0


@dataclass
class Result:
    symbol: str
    sides: tuple
    trades: list = field(default_factory=list)
    equity: list = field(default_factory=list)
    dates: list = field(default_factory=list)
    buy_hold: list = field(default_factory=list)
    skipped: int = 0


def run(a: Analysis, p: Params, fee: float, sides: Iterable[str] = (LONG, SHORT), risk_pct: float | None = None) -> Result:
    sides = tuple(sides)
    b = a.bars
    n = len(b)
    res = Result(b.symbol, sides)
    if n < WARMUP + 2:
        return res

    signals = [raw_signal(a, t, p)[0] for t in range(n)]

    start = WARMUP + 1
    equity = 1.0
    pos: Trade | None = None
    pos_index = 0
    pos_equity = 0.0  # equity just before entry
    alloc = 1.0  # fraction of equity in the position
    exit_next_open = False

    def close_trade(j: int, price: float, reason: str) -> None:
        nonlocal equity, pos
        assert pos is not None
        direction = 1 if pos.side == LONG else -1
        risk = abs(pos.entry - pos.stop)
        pos.exit_date, pos.exit, pos.reason = b.dates[j], price, reason
        pos.bars = j - pos_index + 1
        pos.ret_pct = 100 * (_value(pos.side, pos.entry, price) * (1 - fee) ** 2 - 1)
        equity = pos_equity * (1 + alloc * pos.ret_pct / 100)
        pos.r = (direction * (price - pos.entry) - fee * (pos.entry + price)) / risk
        res.trades.append(pos)
        pos = None

    for j in range(start, n):
        o, h, l, c = b.open[j], b.high[j], b.low[j], b.close[j]

        # 1) Exit at the open because of an opposite signal on the previous close.
        if pos is not None and exit_next_open:
            close_trade(j, o, "opposite signal")
        exit_next_open = False

        # 2) Enter at the open on yesterday's signal.
        if pos is None and signals[j - 1] in sides:
            t = j - 1
            side = signals[t]
            direction = 1 if side == LONG else -1
            ref = b.close[t]
            stop, _ = stop_price(a, t, side, ref, p)
            risk_ref = abs(ref - stop)
            target = ref + direction * p.target_r * risk_ref
            chase_limit = ref + direction * p.max_gap_atr * a.atr14[t]
            if (o - chase_limit) * direction > 0 or (o - stop) * direction <= 0:
                res.skipped += 1
            else:
                pos = Trade(side, b.dates[t], b.dates[j], o, stop, target)
                pos_index = j
                pos_equity = equity
                alloc = 1.0 if risk_pct is None else min(1.0, (risk_pct / 100) / (abs(o - stop) / o))

        # 3) Manage the open position inside this bar.
        if pos is not None:
            if pos.side == LONG:
                hit_stop, hit_target = l <= pos.stop, h >= pos.target
                stop_fill = min(o, pos.stop) if j > pos_index else pos.stop
                target_fill = max(o, pos.target) if j > pos_index else pos.target
            else:
                hit_stop, hit_target = h >= pos.stop, l <= pos.target
                stop_fill = max(o, pos.stop) if j > pos_index else pos.stop
                target_fill = min(o, pos.target) if j > pos_index else pos.target
            if hit_stop:
                close_trade(j, stop_fill, "stop")
            elif hit_target:
                close_trade(j, target_fill, "target")
            elif j - pos_index + 1 >= p.max_hold:
                close_trade(j, c, "time")
            elif j < n - 1:
                opposite = SHORT if pos.side == LONG else LONG
                if signals[j] == opposite:
                    exit_next_open = True

        if pos is not None:
            mark = pos_equity * (1 + alloc * (_value(pos.side, pos.entry, c) * (1 - fee) - 1))
        else:
            mark = equity
        res.equity.append(mark)
        res.dates.append(b.dates[j])

    first_open = b.open[start]
    res.buy_hold = [x / first_open for x in b.close[start:]]
    return res


def _value(side: str, entry: float, price: float) -> float:
    """Value of 1 unit of equity put into the trade at `entry`, marked at `price`."""
    if side == LONG:
        return price / entry
    return max(0.0, 2.0 - price / entry)


# ---------------------------------------------------------------- statistics


def max_drawdown(curve: list) -> float:
    peak, worst = -math.inf, 0.0
    for x in curve:
        peak = max(peak, x)
        if peak > 0:
            worst = min(worst, x / peak - 1)
    return 100 * worst


def trade_stats(trades: list) -> dict:
    n = len(trades)
    if n == 0:
        return {"trades": 0, "win_rate": None, "avg_r": None, "profit_factor": None, "avg_bars": None}
    wins = [t for t in trades if t.r > 0]
    gross_win = sum(t.r for t in trades if t.r > 0)
    gross_loss = -sum(t.r for t in trades if t.r < 0)
    return {
        "trades": n,
        "win_rate": round(100 * len(wins) / n, 1),
        "avg_r": round(sum(t.r for t in trades) / n, 2),
        "profit_factor": round(gross_win / gross_loss, 2) if gross_loss > 0 else None,
        "avg_bars": round(sum(t.bars for t in trades) / n, 1),
    }


def summary(res: Result, bars_per_year: float) -> dict:
    out = trade_stats(res.trades)
    if not res.equity:
        return out
    years = len(res.equity) / bars_per_year
    total = res.equity[-1] - 1
    bh_total = res.buy_hold[-1] - 1
    in_market = sum(t.bars for t in res.trades)
    out.update(
        {
            "from": res.dates[0],
            "to": res.dates[-1],
            "years": round(years, 1),
            "return_pct": round(100 * total, 1),
            "cagr_pct": round(100 * (_cagr(res.equity[-1], years)), 1),
            "max_dd_pct": round(max_drawdown(res.equity), 1),
            "bh_return_pct": round(100 * bh_total, 1),
            "bh_cagr_pct": round(100 * (_cagr(res.buy_hold[-1], years)), 1),
            "bh_max_dd_pct": round(max_drawdown(res.buy_hold), 1),
            "exposure_pct": round(100 * in_market / len(res.equity), 1),
            "skipped_gaps": res.skipped,
            "by_side": {side: trade_stats([t for t in res.trades if t.side == side]) for side in res.sides},
            "exits": {k: sum(1 for t in res.trades if t.reason == k) for k in ("target", "stop", "time", "opposite signal")},
        }
    )
    return out


def _cagr(growth: float, years: float) -> float:
    if years <= 0 or growth <= 0:
        return -1.0 if growth <= 0 else 0.0
    return growth ** (1 / years) - 1
