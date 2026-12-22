"""Technical indicators on plain Python lists.

Every function is causal: the value at index i uses only inputs at indices <= i.
Values that are not available yet (warm-up period) are None.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

Series = list[float | None]


def sma(values: Sequence[float], n: int) -> Series:
    """Simple moving average."""
    out: Series = [None] * len(values)
    total = 0.0
    for i, v in enumerate(values):
        total += v
        if i >= n:
            total -= values[i - n]
        if i >= n - 1:
            out[i] = total / n
    return out


def _exp_smooth(values: Sequence[float | None], n: int, alpha: float) -> Series:
    """Exponential smoothing seeded with the simple average of the first n values.

    Leading None values are skipped, so indicators can be chained (e.g. MACD signal).
    """
    out: Series = [None] * len(values)
    seed: list[float] = []
    prev: float | None = None
    for i, v in enumerate(values):
        if v is None:
            if prev is not None or seed:
                raise ValueError("None inside a series; only leading None values are allowed")
            continue
        if prev is None:
            seed.append(v)
            if len(seed) == n:
                prev = sum(seed) / n
                out[i] = prev
        else:
            prev = prev + alpha * (v - prev)
            out[i] = prev
    return out


def ema(values: Sequence[float | None], n: int) -> Series:
    """Exponential moving average (alpha = 2 / (n + 1))."""
    return _exp_smooth(values, n, 2.0 / (n + 1))


def rma(values: Sequence[float | None], n: int) -> Series:
    """Wilder's moving average (alpha = 1 / n), used by RSI, ATR and ADX."""
    return _exp_smooth(values, n, 1.0 / n)


def rsi(close: Sequence[float], n: int = 14) -> Series:
    """Wilder's Relative Strength Index."""
    gains: list[float | None] = [None]
    losses: list[float | None] = [None]
    for i in range(1, len(close)):
        change = close[i] - close[i - 1]
        gains.append(max(change, 0.0))
        losses.append(max(-change, 0.0))
    avg_gain, avg_loss = rma(gains, n), rma(losses, n)
    out: Series = [None] * len(close)
    for i, (g, l) in enumerate(zip(avg_gain, avg_loss, strict=True)):
        if g is None or l is None:
            continue
        if l == 0:
            out[i] = 100.0 if g > 0 else 50.0
        else:
            out[i] = 100.0 - 100.0 / (1.0 + g / l)
    return out


def macd(close: Sequence[float], fast: int = 12, slow: int = 26, signal: int = 9) -> tuple[Series, Series, Series]:
    """MACD line, signal line and histogram."""
    ema_fast, ema_slow = ema(close, fast), ema(close, slow)
    line: Series = [f - s if f is not None and s is not None else None for f, s in zip(ema_fast, ema_slow, strict=True)]
    sig = ema(line, signal)
    hist: Series = [m - s if m is not None and s is not None else None for m, s in zip(line, sig, strict=True)]
    return line, sig, hist


def true_range(high: Sequence[float], low: Sequence[float], close: Sequence[float]) -> list[float]:
    tr = [high[0] - low[0]]
    for i in range(1, len(close)):
        prev = close[i - 1]
        tr.append(max(high[i] - low[i], abs(high[i] - prev), abs(low[i] - prev)))
    return tr


def atr(high: Sequence[float], low: Sequence[float], close: Sequence[float], n: int = 14) -> Series:
    """Average True Range (Wilder)."""
    return rma(true_range(high, low, close), n)


def bollinger(close: Sequence[float], n: int = 20, k: float = 2.0) -> tuple[Series, Series, Series]:
    """Bollinger Bands: middle (SMA), upper and lower band (population std dev)."""
    mid = sma(close, n)
    upper: Series = [None] * len(close)
    lower: Series = [None] * len(close)
    for i in range(n - 1, len(close)):
        m = mid[i]
        assert m is not None
        window = close[i - n + 1 : i + 1]
        sd = math.sqrt(sum((x - m) ** 2 for x in window) / n)
        upper[i] = m + k * sd
        lower[i] = m - k * sd
    return mid, upper, lower


def adx(high: Sequence[float], low: Sequence[float], close: Sequence[float], n: int = 14) -> tuple[Series, Series, Series]:
    """Average Directional Index with +DI and -DI (Wilder)."""
    size = len(close)
    tr: list[float | None] = [None]
    plus_dm: list[float | None] = [None]
    minus_dm: list[float | None] = [None]
    for i in range(1, size):
        up = high[i] - high[i - 1]
        down = low[i - 1] - low[i]
        plus_dm.append(up if up > down and up > 0 else 0.0)
        minus_dm.append(down if down > up and down > 0 else 0.0)
        tr.append(max(high[i] - low[i], abs(high[i] - close[i - 1]), abs(low[i] - close[i - 1])))
    atr_s, plus_s, minus_s = rma(tr, n), rma(plus_dm, n), rma(minus_dm, n)

    plus_di: Series = [None] * size
    minus_di: Series = [None] * size
    dx: list[float | None] = [None] * size
    for i in range(size):
        a, p, m = atr_s[i], plus_s[i], minus_s[i]
        if a is None or p is None or m is None:
            continue
        pdi = 100.0 * p / a if a > 0 else 0.0
        mdi = 100.0 * m / a if a > 0 else 0.0
        plus_di[i], minus_di[i] = pdi, mdi
        dx[i] = 100.0 * abs(pdi - mdi) / (pdi + mdi) if pdi + mdi > 0 else 0.0
    return rma(dx, n), plus_di, minus_di


def prior_high(values: Sequence[float], n: int) -> Series:
    """Highest value over the n bars before bar i (bar i itself excluded)."""
    out: Series = [None] * len(values)
    for i in range(n, len(values)):
        out[i] = max(values[i - n : i])
    return out


def prior_low(values: Sequence[float], n: int) -> Series:
    """Lowest value over the n bars before bar i (bar i itself excluded)."""
    out: Series = [None] * len(values)
    for i in range(n, len(values)):
        out[i] = min(values[i - n : i])
    return out


def pivot_levels(
    high: Sequence[float], low: Sequence[float], t: int, k: int = 3, lookback: int = 120
) -> tuple[list[float], list[float]]:
    """Swing highs and swing lows that are confirmed as of bar t.

    A swing high at bar i is the highest high from i-k to i+k, so it is only
    known once bar i+k has closed. Returns (swing_highs, swing_lows).
    """
    highs: list[float] = []
    lows: list[float] = []
    for i in range(max(k, t - lookback), t - k + 1):
        if high[i] == max(high[i - k : i + k + 1]):
            highs.append(high[i])
        if low[i] == min(low[i - k : i + k + 1]):
            lows.append(low[i])
    return highs, lows
