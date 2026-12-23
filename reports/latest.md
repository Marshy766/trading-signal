# Daily signals for 2026-12-23

Signals from daily-candle technical analysis. They are probabilities, not certainties, and this is not financial advice. Check the backtest section before trusting any call. Risk a fixed small amount per trade: position size = account × 1% ÷ (entry − stop).

## Calls

| Asset | Call | Score | Entry | Don't chase past | Stop | Target 1 | Target 2 | Risk | Past record of this call on this asset |
|---|---|---|---|---|---|---|---|---|---|
| **META** | 🟢 LONG | +78 | 722.49 | 735.21 | 671.61 | 824.25 | 875.12 | 7.0% | 37% win, +0.05R avg, 27 trades |
| **BNB** | 🔴 SHORT | -59 | 461.20 | 448.99 | 510.06 | 363.48 | 314.62 | 10.6% | 34% win, +0.01R avg, 38 trades |
| **BTC** | 🔴 SHORT | -59 | 48,034 | 46,538 | 51,699 | 40,704 | 37,039 | 7.6% | 41% win, +0.08R avg, 39 trades |
| **SOL** | 🔴 SHORT | -57 | 60.41 | 58.35 | 68.65 | 43.92 | 35.68 | 13.7% | 46% win, +0.17R avg, 35 trades |

## Why

**BTC** closed at 48,034 on 2026-12-22. RSI 43, ADX 42, daily range (ATR) 6.2%.
- price below the 200-day SMA (68,708)
- 50-day EMA below 200-day SMA (death-cross regime)
- MACD histogram positive and rising
- OBV below its 20-day average (volume favours sellers)
- support at 42,507 sits before target 1
- stop placed above swing high 51,100
- support: 42,507, 40,833; resistance: 51,100, 55,130

**SOL** closed at 60.41 on 2026-12-22. RSI 46, ADX 33, daily range (ATR) 6.8%.
- price below the 200-day SMA (85.09)
- 50-day EMA below 200-day SMA (death-cross regime)
- MACD histogram positive and rising
- OBV below its 20-day average (volume favours sellers)
- support at 60.13 sits before target 1
- stop placed 2 ATR above entry
- support: 60.13, 52.97; resistance: 63.27, 64.04

**BNB** closed at 461.20 on 2026-12-22. RSI 43, ADX 45, daily range (ATR) 5.3%.
- price below the 200-day SMA (631.01)
- 50-day EMA below 200-day SMA (death-cross regime)
- MACD histogram positive and rising
- OBV below its 20-day average (volume favours sellers)
- support at 460.00 sits before target 1
- stop placed 2 ATR above entry
- support: 460.00, 416.11; resistance: 503.75, 526.72

**META** closed at 722.49 on 2026-12-21. RSI 66, ADX 20, daily range (ATR) 3.5%.
- price above the 200-day SMA (628.45)
- 50-day EMA above 200-day SMA (golden-cross regime)
- MACD histogram positive and rising
- closed above the prior 20-day high (breakout)
- closed above the upper Bollinger Band (stretched)
- OBV above its 20-day average (volume favours buyers)
- resistance at 744.00 sits before target 1
- stop placed 2 ATR below entry
- support: 713.19, 711.68; resistance: 744.00, 747.60

## No trade

| Asset | Close | Score | RSI | ADX | Reason |
|---|---|---|---|---|---|
| ETH | 1,547 | -44 | 50 | 33 | score -44 is inside the ±50 no-trade zone |
| XRP | 0.7795 | -37 | 42 | 33 | score -37 is inside the ±50 no-trade zone |
| DOGE | 0.0512 | -49 | 51 | 32 | score -49 is inside the ±50 no-trade zone |
| SPY | 731.48 | +24 | 53 | 30 | score +24 is inside the ±50 no-trade zone |
| QQQ | 677.99 | +33 | 56 | 22 | score +33 is inside the ±50 no-trade zone |
| AAPL | 342.01 | +15 | 49 | 19 | score +15 is inside the ±50 no-trade zone |
| MSFT | 458.76 | +26 | 46 | 28 | score +26 is inside the ±50 no-trade zone |
| NVDA | 141.44 | -14 | 46 | 39 | score -14 is inside the ±50 no-trade zone |
| TSLA | 391.54 | +14 | 55 | 14 | score +14 is inside the ±50 no-trade zone |
| AMZN | 269.62 | +95 | 61 | 9 | ADX 9.3 < 18: no clear trend, signals are unreliable |
| GOOGL | 290.16 | +1 | 54 | 17 | score +1 is inside the ±50 no-trade zone |
| AMD | 504.94 | +70 | 56 | 18 | ADX 17.6 < 18: no clear trend, signals are unreliable |

## Backtest: how these exact rules did in the past

Entry at the next open, stop/target fixed at signal time, stop assumed hit first when both are touched, 0.1% (crypto) / 0.05% (stocks) cost per side. Crypto: long and short trades. Stocks: long trades only (shorts are off in config.json). Returns assume each trade risks 1% of the account, as above.

| Asset | Period | Trades | Win rate | Avg R | Profit factor | Strategy return | Strategy max DD | Buy & hold return | B&H max DD | Time in market |
|---|---|---|---|---|---|---|---|---|---|---|
| BTC | 2021-08→2026-12 | 83 | 43.4% | +0.16 | 1.30 | +13.0% | -10.2% | +15.9% | -76.6% | 60.7% |
| ETH | 2021-08→2026-12 | 76 | 50.0% | +0.23 | 1.51 | +18.4% | -6.2% | -38.9% | -79.3% | 62.9% |
| SOL | 2021-08→2026-12 | 77 | 45.5% | +0.22 | 1.45 | +17.9% | -7.9% | +64.4% | -96.3% | 58.1% |
| BNB | 2021-08→2026-12 | 87 | 37.9% | +0.05 | 1.09 | +3.9% | -12.3% | +38.8% | -69.9% | 59.0% |
| XRP | 2021-08→2026-12 | 76 | 35.5% | -0.06 | 0.89 | -5.3% | -18.3% | +4.5% | -79.3% | 56.2% |
| DOGE | 2021-08→2026-12 | 78 | 43.6% | +0.10 | 1.21 | +7.7% | -9.5% | -75.3% | -90.6% | 64.8% |
| SPY | 2021-11→2026-12 | 43 | 37.2% | +0.18 | 1.28 | +5.1% | -9.2% | +55.7% | -25.4% | 49.2% |
| QQQ | 2021-11→2026-12 | 38 | 50.0% | +0.41 | 1.82 | +16.1% | -5.4% | +70.1% | -35.6% | 42.7% |
| AAPL | 2021-11→2026-12 | 40 | 40.0% | +0.30 | 1.51 | +9.5% | -5.0% | +125.9% | -33.4% | 47.6% |
| MSFT | 2021-11→2026-12 | 34 | 41.2% | +0.14 | 1.23 | +4.4% | -6.0% | +36.0% | -37.6% | 37.7% |
| NVDA | 2021-11→2026-12 | 38 | 50.0% | +0.39 | 1.79 | +15.4% | -6.3% | +369.1% | -66.4% | 40.6% |
| TSLA | 2021-11→2026-12 | 26 | 38.5% | -0.14 | 0.80 | -3.7% | -6.6% | +2.2% | -73.0% | 27.0% |
| AMZN | 2021-11→2026-12 | 32 | 40.6% | +0.03 | 1.05 | +1.2% | -7.2% | +53.1% | -55.7% | 37.2% |
| META | 2021-11→2026-12 | 27 | 37.0% | +0.05 | 1.08 | +2.1% | -8.3% | +109.8% | -74.4% | 30.4% |
| GOOGL | 2021-11→2026-12 | 41 | 41.5% | +0.13 | 1.22 | +5.1% | -9.8% | +93.7% | -44.3% | 42.6% |
| AMD | 2021-11→2026-12 | 34 | 35.3% | +0.03 | 1.04 | +0.6% | -7.2% | +266.7% | -65.4% | 28.6% |

All assets pooled: 830 trades, 42% win rate, +0.14R average per trade, profit factor 1.25. Longs: 593 trades, 40% win, +0.13R. Shorts: 237 trades, 46% win, +0.16R.

Reading this: R is profit or loss divided by the amount risked (entry to stop), after costs. Average R above zero means the calls made money. With the 2R target, the break-even win rate is about 33% if every trade ends at the stop or target 1. Buy & hold keeps 100% of the money in all the time. The strategy risks a small slice per trade and often sits out, so it usually makes less in strong bull markets and loses much less in crashes. Under about 30 trades, win rates are mostly noise.
