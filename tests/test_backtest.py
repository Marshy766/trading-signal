"""Fill logic, with signals and stops injected so each rule is tested in isolation."""

import pytest

from signals import backtest
from signals.data import Bars
from signals.strategy import LONG, NONE, SHORT, WARMUP, Params, analyze

S = WARMUP  # signal bar index
P = Params(max_hold=30, target_r=2.0, max_gap_atr=0.5)


def flat_bars(n=S + 40, price=100.0):
    b = Bars("T", "test")
    for i in range(n):
        b.append(f"d{i:04d}", price, price + 1, price - 1, price, 1000.0)
    return b


def set_bar(b, i, o, h, l, c):
    b.open[i], b.high[i], b.low[i], b.close[i] = o, h, l, c


@pytest.fixture
def inject(monkeypatch):
    """inject(bars, {index: side}, stop) -> Result. ATR is 2.0 on these bars."""

    def _run(bars, signals, stop, sides=(LONG, SHORT), fee=0.0):
        a = analyze(bars)
        a.atr14 = [2.0] * len(bars)
        monkeypatch.setattr(backtest, "raw_signal", lambda _a, t, _p: (signals.get(t, NONE), None, []))
        monkeypatch.setattr(backtest, "stop_price", lambda _a, t, side, entry, _p: (stop, ""))
        return backtest.run(a, P, fee, sides)

    return _run


def test_target_hit(inject):
    b = flat_bars()
    set_bar(b, S + 3, 100, 112, 99.5, 111)  # target = 100 + 2 * 5 = 110
    res = inject(b, {S: LONG}, stop=95.0)
    (t,) = res.trades
    assert (t.entry, t.exit, t.reason) == (100, 110, "target")
    assert t.r == pytest.approx(2.0)
    assert res.equity[-1] == pytest.approx(1.10)


def test_stop_hit_and_same_bar_ambiguity_takes_stop(inject):
    b = flat_bars()
    set_bar(b, S + 2, 100, 111, 94, 100)  # touches both stop 95 and target 110
    (t,) = inject(b, {S: LONG}, stop=95.0).trades
    assert (t.exit, t.reason) == (95.0, "stop")
    assert t.r == pytest.approx(-1.0)


def test_gap_through_stop_fills_at_open(inject):
    b = flat_bars()
    set_bar(b, S + 2, 90, 91, 89, 90)
    (t,) = inject(b, {S: LONG}, stop=95.0).trades
    assert t.exit == 90 and t.r == pytest.approx(-2.0)


def test_gap_past_chase_limit_skips_entry(inject):
    b = flat_bars()
    set_bar(b, S + 1, 101.5, 102, 101, 101.5)  # limit = 100 + 0.5 * ATR(2) = 101
    res = inject(b, {S: LONG}, stop=95.0)
    assert res.trades == [] and res.skipped == 1


def test_time_exit(inject):
    b = flat_bars()
    (t,) = inject(b, {S: LONG}, stop=95.0).trades
    assert t.reason == "time" and t.bars == P.max_hold


def test_opposite_signal_exits_next_open(inject):
    b = flat_bars()
    set_bar(b, S + 6, 103, 104, 102, 103)
    (t,) = inject(b, {S: LONG, S + 5: SHORT}, stop=95.0, sides=(LONG,)).trades
    assert t.reason == "opposite signal" and t.exit == 103 and t.exit_date == b.dates[S + 6]


def test_short_target_and_fees(inject):
    b = flat_bars()
    set_bar(b, S + 3, 100, 100.5, 89, 90)  # short target = 100 - 2 * 5 = 90
    res = inject(b, {S: SHORT}, stop=105.0, fee=0.001)
    (t,) = res.trades
    assert (t.exit, t.reason) == (90, "target")
    assert t.r == pytest.approx((10 - 0.001 * 190) / 5)
    assert res.equity[-1] == pytest.approx(0.999 * 1.10 * 0.999)


def test_long_only_ignores_shorts(inject):
    b = flat_bars()
    assert inject(b, {S: SHORT}, stop=105.0, sides=(LONG,)).trades == []


def test_drawdown():
    assert backtest.max_drawdown([1, 2, 1, 3, 1.5]) == pytest.approx(-50.0)


def test_no_edge_on_pure_random_walk():
    """With no trend in the data, a correct backtest cannot find profit. A clear edge here means look-ahead bias."""
    import math
    import random
    import statistics

    rs = []
    for seed in range(40):
        rng, b, p = random.Random(seed), Bars("RW", "rw"), 100.0
        for i in range(1200):
            o = p * math.exp(rng.gauss(0, 0.005))
            c = o * math.exp(rng.gauss(0, 0.02))
            h, l = max(o, c) * math.exp(abs(rng.gauss(0, 0.01))), min(o, c) * math.exp(-abs(rng.gauss(0, 0.01)))
            b.append(f"{i:05d}", o, h, l, c, 1e6)
            p = c
        rs += [t.r for t in backtest.run(analyze(b), Params(), 0.0).trades]
    se = statistics.stdev(rs) / math.sqrt(len(rs))
    assert len(rs) > 1000
    assert abs(statistics.mean(rs)) < 3 * se


def test_risk_sizing_caps_loss_at_risk_pct(inject, monkeypatch):
    b = flat_bars()
    set_bar(b, S + 2, 100, 100.5, 94, 95)  # stop 95 is 5% away -> 20% of equity in the trade
    a = analyze(b)
    a.atr14 = [2.0] * len(b)
    monkeypatch.setattr(backtest, "raw_signal", lambda _a, t, _p: ((LONG if t == S else NONE), None, []))
    monkeypatch.setattr(backtest, "stop_price", lambda _a, t, side, entry, _p: (95.0, ""))
    res = backtest.run(a, P, 0.0, (LONG,), risk_pct=1.0)
    assert res.trades[0].reason == "stop"
    assert res.equity[-1] == pytest.approx(0.99)  # lost exactly 1% of the account


def test_risk_sizing_target(monkeypatch):
    b = flat_bars()
    set_bar(b, S + 3, 100, 112, 99.5, 111)
    a = analyze(b)
    a.atr14 = [2.0] * len(b)
    monkeypatch.setattr(backtest, "raw_signal", lambda _a, t, _p: ((LONG if t == S else NONE), None, []))
    monkeypatch.setattr(backtest, "stop_price", lambda _a, t, side, entry, _p: (95.0, ""))
    res = backtest.run(a, P, 0.0, (LONG,), risk_pct=1.0)
    assert res.equity[-1] == pytest.approx(1.02)  # +2R at 1% risk = +2%
