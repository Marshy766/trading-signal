import math
import random

import pytest

from signals import indicators as ta


def close_enough(a, b, tol=1e-9):
    if a is None or b is None:
        return a is b
    return math.isclose(a, b, rel_tol=tol, abs_tol=tol)


@pytest.fixture
def prices():
    rng = random.Random(3)
    out, p = [], 100.0
    for _ in range(300):
        p *= math.exp(rng.gauss(0, 0.02))
        out.append(p)
    return out


def test_sma_matches_window_mean(prices):
    got = ta.sma(prices, 10)
    assert got[:9] == [None] * 9
    for i in range(9, len(prices)):
        assert close_enough(got[i], sum(prices[i - 9 : i + 1]) / 10)


def test_ema_reference(prices):
    n, alpha = 12, 2 / 13
    ref = [None] * len(prices)
    ref[n - 1] = sum(prices[:n]) / n
    for i in range(n, len(prices)):
        ref[i] = alpha * prices[i] + (1 - alpha) * ref[i - 1]
    assert all(close_enough(a, b) for a, b in zip(ta.ema(prices, n), ref, strict=True))


def test_rsi_extremes_and_reference(prices):
    rising = [float(i) for i in range(1, 60)]
    assert ta.rsi(rising)[-1] == 100.0
    falling = rising[::-1]
    assert close_enough(ta.rsi(falling)[-1], 0.0)

    # Independent Wilder RSI.
    n = 14
    changes = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
    gains = [max(c, 0) for c in changes]
    losses = [max(-c, 0) for c in changes]
    ag, al = sum(gains[:n]) / n, sum(losses[:n]) / n
    ref = {n: 100 - 100 / (1 + ag / al)}
    for i in range(n, len(changes)):
        ag = (ag * (n - 1) + gains[i]) / n
        al = (al * (n - 1) + losses[i]) / n
        ref[i + 1] = 100 - 100 / (1 + ag / al)
    got = ta.rsi(prices)
    assert got[n - 1] is None
    for i, v in ref.items():
        assert close_enough(got[i], v)


def test_atr_constant_range():
    high = [11.0] * 40
    low = [9.0] * 40
    close = [10.0] * 40
    assert close_enough(ta.atr(high, low, close)[-1], 2.0)


def test_macd_histogram_is_line_minus_signal(prices):
    line, sig, hist = ta.macd(prices)
    for m, s, h in zip(line, sig, hist, strict=True):
        if h is not None:
            assert close_enough(h, m - s)
    assert line[24] is None and line[25] is not None  # slow EMA warm-up
    assert sig[33] is not None and sig[32] is None  # + signal warm-up


def test_bollinger_contains_mean(prices):
    mid, up, lo = ta.bollinger(prices)
    for m, u, l in zip(mid, up, lo, strict=True):
        if m is not None:
            assert l <= m <= u


def test_adx_strong_trend_high():
    high = [float(i) + 1 for i in range(100)]
    low = [float(i) for i in range(100)]
    close = [float(i) + 0.8 for i in range(100)]
    adx, pdi, mdi = ta.adx(high, low, close)
    assert adx[-1] > 90 and pdi[-1] > mdi[-1]


def test_prior_high_excludes_current_bar():
    vals = [1.0, 2.0, 3.0, 10.0]
    assert ta.prior_high(vals, 3) == [None, None, None, 3.0]
    assert ta.prior_low(vals, 3) == [None, None, None, 1.0]


def test_pivots_need_confirmation():
    high = [1, 2, 3, 9, 3, 2, 1, 1]
    low = [0] * 8
    # Swing high at index 3 needs bars 4..6 to close: not known at t=5, known at t=6.
    assert 9 not in ta.pivot_levels(high, low, 5)[0]
    assert 9 in ta.pivot_levels(high, low, 6)[0]
