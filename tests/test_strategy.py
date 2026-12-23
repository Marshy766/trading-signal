from dataclasses import asdict

from signals.strategy import LONG, SHORT, WARMUP, Params, analyze, make_call
from signals.synthetic import make_bars


def test_no_lookahead():
    """A call made with the full history must equal the call made when the future did not exist yet."""
    bars = make_bars("X", n=700, seed=11)
    full = analyze(bars)
    p = Params()
    checked = 0
    for t in range(WARMUP, len(bars) - 1, 7):
        past_only = analyze(bars.slice(t + 1))
        assert asdict(make_call(full, "crypto", p, t)) == asdict(make_call(past_only, "crypto", p)), bars.dates[t]
        checked += 1
    assert checked > 50


def test_call_levels_are_consistent():
    p = Params()
    seen = set()
    for seed in range(1, 25):
        bars = make_bars("X", n=600, seed=seed)
        a = analyze(bars)
        for t in range(WARMUP, len(bars)):
            c = make_call(a, "stock", p, t)
            if c.action not in (LONG, SHORT):
                assert c.stop is None and c.target1 is None
                continue
            seen.add(c.action)
            d = 1 if c.action == LONG else -1
            risk = (c.entry - c.stop) * d
            assert risk > 0
            assert (c.entry_max - c.entry) * d > 0
            assert abs((c.target1 - c.entry) * d - p.target_r * risk) < 1e-6
            assert (c.target2 - c.target1) * d > 0
            assert c.score * d >= p.min_score
            assert c.adx >= p.min_adx
    assert seen == {LONG, SHORT}


def test_short_history_gives_no_trade():
    bars = make_bars("X", n=WARMUP - 10, seed=2)
    call = make_call(analyze(bars), "stock", Params())
    assert call.action == "NO TRADE" and call.score is None
    assert call.reasons[0] == f"not enough history yet: {WARMUP - 10} of {WARMUP + 1} trading days"
