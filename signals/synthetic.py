"""Synthetic daily bars for tests and the offline demo. Not market data."""

from __future__ import annotations

import math
import random
from datetime import date, timedelta

from .data import Bars


def make_bars(symbol: str, n: int = 1500, seed: int = 1, start_price: float = 100.0, vol: float = 0.02) -> Bars:
    """Random walk with regime-switching drift, so there are trends to find and chop to avoid."""
    rng = random.Random(seed)
    bars = Bars(symbol, "synthetic")
    price = start_price
    drift = 0.0
    day = date(2019, 1, 1)
    for _ in range(n):
        if rng.random() < 0.01:
            drift = rng.choice([-0.002, 0.0, 0.0015, 0.003])
        o = price * math.exp(rng.gauss(0, vol * 0.25))
        c = o * math.exp(drift + rng.gauss(0, vol))
        h = max(o, c) * math.exp(abs(rng.gauss(0, vol * 0.5)))
        l = min(o, c) * math.exp(-abs(rng.gauss(0, vol * 0.5)))
        v = 1_000_000 * math.exp(rng.gauss(0, 0.3)) * (1 + 5 * abs(c / o - 1))
        bars.append(day.isoformat(), o, h, l, c, v)
        price = c
        day += timedelta(days=1)
    return bars
