"""Scoring model and trade-call construction.

The score runs from -100 (strongly bearish) to +100 (strongly bullish) and blends:
  trend      40%  price vs 200-day SMA, 50/200 and 20/50 crossovers, 200-day slope
  momentum   30%  MACD histogram, RSI, 20-day rate of change
  breakout   20%  position in the prior 20-day high/low channel
  volume     10%  On-Balance Volume vs its 20-day average

A call needs |score| >= min_score and ADX >= min_adx (a trending market).
If the score qualifies but RSI is stretched, the call is WAIT (do not chase).
Stops sit just beyond the nearest swing low/high 1-3 ATR away, else 2 ATR.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from . import indicators as ta
from .data import Bars

LONG, SHORT, WAIT, NONE = "LONG", "SHORT", "WAIT", "NO TRADE"
WARMUP = 220  # bars needed before the 200-day SMA slope and ADX are reliable
MIN_HISTORY = WARMUP + 1  # trading days of history an asset needs before it can get a call


@dataclass(frozen=True)
class Params:
    min_score: float = 50.0
    min_adx: float = 18.0
    rsi_overbought: float = 75.0
    rsi_oversold: float = 25.0
    stop_atr: float = 2.0  # fallback stop distance in ATR
    stop_min_atr: float = 1.0  # a swing level must be at least this far away to be used
    stop_max_atr: float = 3.0  # ...and at most this far
    stop_buffer_atr: float = 0.2  # placed this far beyond the swing level
    target_r: float = 2.0  # take-profit 1, in multiples of the risk
    target2_r: float = 3.0  # take-profit 2 (shown in calls; backtest exits at target_r)
    max_hold: int = 30  # bars before a time exit
    max_gap_atr: float = 0.5  # skip the entry if price opens this far past the signal close


@dataclass
class Analysis:
    """All indicator series for one asset. Each value at bar t uses data up to t only."""

    bars: Bars
    sma200: list
    ema50: list
    ema20: list
    rsi14: list
    macd_hist: list
    atr14: list
    adx14: list
    plus_di: list
    minus_di: list
    bb_upper: list
    bb_lower: list
    high20: list
    low20: list
    obv: list
    obv_ema20: list


def analyze(bars: Bars) -> Analysis:
    c, h, l, v = bars.close, bars.high, bars.low, bars.volume
    _, _, hist = ta.macd(c)
    adx, pdi, mdi = ta.adx(h, l, c)
    _, bb_up, bb_lo = ta.bollinger(c)
    obv = [0.0]
    for i in range(1, len(c)):
        step = v[i] if c[i] > c[i - 1] else -v[i] if c[i] < c[i - 1] else 0.0
        obv.append(obv[-1] + step)
    return Analysis(
        bars=bars,
        sma200=ta.sma(c, 200),
        ema50=ta.ema(c, 50),
        ema20=ta.ema(c, 20),
        rsi14=ta.rsi(c),
        macd_hist=hist,
        atr14=ta.atr(h, l, c),
        adx14=adx,
        plus_di=pdi,
        minus_di=mdi,
        bb_upper=bb_up,
        bb_lower=bb_lo,
        high20=ta.prior_high(h, 20),
        low20=ta.prior_low(l, 20),
        obv=obv,
        obv_ema20=ta.ema(obv, 20),
    )


def _sign(x: float) -> float:
    return 1.0 if x > 0 else -1.0 if x < 0 else 0.0


def _clip(x: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


@dataclass
class Score:
    total: float
    trend: float
    momentum: float
    breakout: float
    volume: float


def score_at(a: Analysis, t: int) -> Score | None:
    if t < WARMUP:
        return None
    c = a.bars.close
    needed = (
        a.sma200[t],
        a.sma200[t - 20],
        a.ema50[t],
        a.ema20[t],
        a.rsi14[t],
        a.macd_hist[t],
        a.macd_hist[t - 1],
        a.high20[t],
        a.low20[t],
        a.obv_ema20[t],
        a.adx14[t],
        a.atr14[t],
    )
    if any(x is None for x in needed):
        return None

    trend = (
        _sign(c[t] - a.sma200[t])
        + _sign(a.ema50[t] - a.sma200[t])
        + _sign(a.ema20[t] - a.ema50[t])
        + _sign(a.sma200[t] - a.sma200[t - 20])
    ) / 4

    hist, prev = a.macd_hist[t], a.macd_hist[t - 1]
    if hist > 0:
        macd_part = 1.0 if hist >= prev else 0.5
    elif hist < 0:
        macd_part = -1.0 if hist <= prev else -0.5
    else:
        macd_part = 0.0
    rsi_part = _clip((a.rsi14[t] - 50) / 20)
    roc_part = _sign(c[t] - c[t - 20])
    momentum = (macd_part + rsi_part + roc_part) / 3

    hi, lo = a.high20[t], a.low20[t]
    breakout = _clip(2 * (c[t] - lo) / (hi - lo) - 1) if hi > lo else 0.0

    volume = _sign(a.obv[t] - a.obv_ema20[t])

    total = 100 * (0.40 * trend + 0.30 * momentum + 0.20 * breakout + 0.10 * volume)
    return Score(round(total, 1), round(trend, 2), round(momentum, 2), round(breakout, 2), volume)


def raw_signal(a: Analysis, t: int, p: Params) -> tuple[str, Score | None, list[str]]:
    """Return (action, score, reasons) for bar t."""
    s = score_at(a, t)
    if s is None:
        if t < WARMUP:
            return NONE, None, [f"not enough history yet: {t + 1} of {MIN_HISTORY} trading days"]
        return NONE, None, ["indicator data missing"]
    adx, rsi = a.adx14[t], a.rsi14[t]
    reasons: list[str] = []
    if abs(s.total) < p.min_score:
        return NONE, s, [f"score {s.total:+.0f} is inside the ±{p.min_score:.0f} no-trade zone"]
    if adx < p.min_adx:
        return NONE, s, [f"ADX {adx:.1f} < {p.min_adx:g}: no clear trend, signals are unreliable"]
    if s.total > 0:
        if rsi >= p.rsi_overbought:
            return WAIT, s, [f"bullish but RSI {rsi:.0f} is overbought; wait for a pullback"]
        return LONG, s, reasons
    if rsi <= p.rsi_oversold:
        return WAIT, s, [f"bearish but RSI {rsi:.0f} is oversold; wait for a bounce"]
    return SHORT, s, reasons


def stop_price(a: Analysis, t: int, side: str, entry: float, p: Params) -> tuple[float, str]:
    atr = a.atr14[t]
    highs, lows = ta.pivot_levels(a.bars.high, a.bars.low, t)
    if side == LONG:
        candidates = [x for x in lows if p.stop_min_atr * atr <= entry - x <= p.stop_max_atr * atr]
        if candidates:
            level = max(candidates)
            return level - p.stop_buffer_atr * atr, f"below swing low {fmt(level)}"
        return entry - p.stop_atr * atr, f"{p.stop_atr:g} ATR below entry"
    candidates = [x for x in highs if p.stop_min_atr * atr <= x - entry <= p.stop_max_atr * atr]
    if candidates:
        level = min(candidates)
        return level + p.stop_buffer_atr * atr, f"above swing high {fmt(level)}"
    return entry + p.stop_atr * atr, f"{p.stop_atr:g} ATR above entry"


def support_resistance(a: Analysis, t: int, n: int = 2) -> tuple[list[float], list[float]]:
    """Nearest swing levels below (support) and above (resistance) the close at bar t."""
    highs, lows = ta.pivot_levels(a.bars.high, a.bars.low, t, lookback=250)
    price = a.bars.close[t]
    levels = sorted(set(highs + lows))
    support = sorted((x for x in levels if x < price), reverse=True)[:n]
    resistance = sorted(x for x in levels if x > price)[:n]
    return support, resistance


@dataclass
class Call:
    symbol: str
    kind: str
    date: str
    action: str
    close: float
    score: float | None
    components: dict | None
    rsi: float | None
    adx: float | None
    atr_pct: float | None
    entry: float | None = None
    entry_max: float | None = None  # don't chase past this price
    stop: float | None = None
    stop_note: str = ""
    target1: float | None = None
    target2: float | None = None
    risk_pct: float | None = None
    support: list | None = None
    resistance: list | None = None
    reasons: list | None = None
    track_record: dict | None = None  # filled in from the backtest
    history_days: int | None = None  # trading days of data up to this call


def make_call(a: Analysis, kind: str, p: Params, t: int | None = None) -> Call:
    t = len(a.bars) - 1 if t is None else t
    action, s, reasons = raw_signal(a, t, p)
    close = a.bars.close[t]
    atr = a.atr14[t]
    call = Call(
        symbol=a.bars.symbol,
        kind=kind,
        date=a.bars.dates[t],
        history_days=t + 1,
        action=action,
        close=close,
        score=s.total if s else None,
        components={k: v for k, v in asdict(s).items() if k != "total"} if s else None,
        rsi=_r(a.rsi14[t]),
        adx=_r(a.adx14[t]),
        atr_pct=_r(100 * atr / close) if atr else None,
        reasons=reasons + (describe(a, t, s) if s else []),
    )
    if s:
        call.support, call.resistance = support_resistance(a, t)
    if action in (LONG, SHORT):
        stop, note = stop_price(a, t, action, close, p)
        risk = abs(close - stop)
        direction = 1 if action == LONG else -1
        call.entry = close
        call.entry_max = close + direction * p.max_gap_atr * atr
        call.stop, call.stop_note = stop, note
        call.target1 = close + direction * p.target_r * risk
        call.target2 = close + direction * p.target2_r * risk
        call.risk_pct = round(100 * risk / close, 2)
        blockers = (call.resistance or []) if action == LONG else (call.support or [])
        in_way = [x for x in blockers if (x - close) * direction < (call.target1 - close) * direction]
        if in_way:
            label = "resistance" if action == LONG else "support"
            call.reasons.append(f"{label} at {fmt(in_way[0])} sits before target 1")
    return call


def describe(a: Analysis, t: int, s: Score) -> list[str]:
    c = a.bars.close[t]
    out = []
    above = c > a.sma200[t]
    out.append(f"price {'above' if above else 'below'} the 200-day SMA ({fmt(a.sma200[t])})")
    if a.ema50[t] > a.sma200[t]:
        out.append("50-day EMA above 200-day SMA (golden-cross regime)")
    else:
        out.append("50-day EMA below 200-day SMA (death-cross regime)")
    hist, prev = a.macd_hist[t], a.macd_hist[t - 1]
    out.append(f"MACD histogram {'positive' if hist > 0 else 'negative'} and {'rising' if hist > prev else 'falling'}")
    if c > a.high20[t]:
        out.append("closed above the prior 20-day high (breakout)")
    elif c < a.low20[t]:
        out.append("closed below the prior 20-day low (breakdown)")
    if a.bb_upper[t] is not None and c > a.bb_upper[t]:
        out.append("closed above the upper Bollinger Band (stretched)")
    elif a.bb_lower[t] is not None and c < a.bb_lower[t]:
        out.append("closed below the lower Bollinger Band (stretched)")
    if s.volume > 0:
        out.append("OBV above its 20-day average (volume favours buyers)")
    else:
        out.append("OBV below its 20-day average (volume favours sellers)")
    return out


def fmt(x: float | None) -> str:
    if x is None:
        return "-"
    ax = abs(x)
    if ax >= 1000:
        return f"{x:,.0f}"
    if ax >= 1:
        return f"{x:,.2f}"
    if ax >= 0.01:
        return f"{x:.4f}"
    return f"{x:.8f}"


def _r(x: float | None, nd: int = 1) -> float | None:
    return round(x, nd) if x is not None else None
