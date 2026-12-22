# Daily signals for 2026-12-22

Signals from daily-candle technical analysis. They are probabilities, not certainties, and this is not financial advice. Check the backtest section before trusting any call. Risk a fixed small amount per trade: position size = account × 1% ÷ (entry − stop).

## Calls

| Asset | Call | Score | Entry | Don't chase past | Stop | Target 1 | Target 2 | Risk | Past record of this call on this asset |
|---|---|---|---|---|---|---|---|---|---|
| **BTC** | 🔴 SHORT | -75 | 45,048 | 43,627 | 51,669 | 31,805 | 25,184 | 14.7% | 41% win, +0.08R avg, 39 trades |
| **BNB** | 🔴 SHORT | -73 | 441.40 | 429.63 | 488.46 | 347.27 | 300.21 | 10.7% | 34% win, +0.01R avg, 38 trades |
| **DOGE** | 🔴 SHORT | -66 | 0.0478 | 0.0462 | 0.0517 | 0.0399 | 0.0359 | 8.3% | 59% win, +0.38R avg, 44 trades |
| **SOL** | 🔴 SHORT | -64 | 58.03 | 56.04 | 64.07 | 45.96 | 39.92 | 10.4% | 46% win, +0.17R avg, 35 trades |
| **ETH** | 🔴 SHORT | -58 | 1,487 | 1,437 | 1,746 | 970.27 | 711.68 | 17.4% | 54% win, +0.28R avg, 39 trades |

## Why

**BTC** closed at 45,048 on 2026-12-21. RSI 34, ADX 44, daily range (ATR) 6.3%.
- price below the 200-day SMA (68,774)
- 50-day EMA below 200-day SMA (death-cross regime)
- MACD histogram positive and falling
- OBV below its 20-day average (volume favours sellers)
- support at 42,507 sits before target 1
- stop placed above swing high 51,100
- support: 42,507, 40,833; resistance: 51,100, 55,130

**ETH** closed at 1,487 on 2026-12-21. RSI 44, ADX 35, daily range (ATR) 6.7%.
- price below the 200-day SMA (2,038)
- 50-day EMA below 200-day SMA (death-cross regime)
- MACD histogram positive and falling
- OBV below its 20-day average (volume favours sellers)
- support at 1,305 sits before target 1
- stop placed above swing high 1,726
- support: 1,305, 1,243; resistance: 1,506, 1,512

**SOL** closed at 58.03 on 2026-12-21. RSI 40, ADX 35, daily range (ATR) 6.9%.
- price below the 200-day SMA (85.11)
- 50-day EMA below 200-day SMA (death-cross regime)
- MACD histogram positive and rising
- OBV below its 20-day average (volume favours sellers)
- support at 52.97 sits before target 1
- stop placed above swing high 63.27
- support: 52.97, 52.00; resistance: 60.13, 63.27

**BNB** closed at 441.40 on 2026-12-21. RSI 35, ADX 47, daily range (ATR) 5.3%.
- price below the 200-day SMA (631.57)
- 50-day EMA below 200-day SMA (death-cross regime)
- MACD histogram positive and falling
- OBV below its 20-day average (volume favours sellers)
- support at 416.11 sits before target 1
- stop placed 2 ATR above entry
- support: 416.11, 398.65; resistance: 460.00, 503.75

**DOGE** closed at 0.0478 on 2026-12-21. RSI 42, ADX 34, daily range (ATR) 6.7%.
- price below the 200-day SMA (0.0747)
- 50-day EMA below 200-day SMA (death-cross regime)
- MACD histogram positive and falling
- OBV below its 20-day average (volume favours sellers)
- support at 0.0426 sits before target 1
- stop placed above swing high 0.0511
- support: 0.0426, 0.0416; resistance: 0.0508, 0.0511

## No trade

| Asset | Close | Score | RSI | ADX | Reason |
|---|---|---|---|---|---|
| XRP | 0.7544 | -48 | 36 | 35 | score -48 is inside the ±50 no-trade zone |
| SPY | - | - | - | - | data error: https://query1.finance.yahoo.com/v8/finance/chart/SPY: HTTP Error 429: Too Many Requests; https://query2.finance.yahoo.c |
| QQQ | - | - | - | - | data error: https://query1.finance.yahoo.com/v8/finance/chart/QQQ: HTTP Error 429: Too Many Requests; https://query2.finance.yahoo.c |
| AAPL | - | - | - | - | data error: https://query1.finance.yahoo.com/v8/finance/chart/AAPL: HTTP Error 429: Too Many Requests; https://query2.finance.yahoo. |
| MSFT | - | - | - | - | data error: https://query1.finance.yahoo.com/v8/finance/chart/MSFT: HTTP Error 429: Too Many Requests; https://query2.finance.yahoo. |
| NVDA | - | - | - | - | data error: https://query1.finance.yahoo.com/v8/finance/chart/NVDA: HTTP Error 429: Too Many Requests; https://query2.finance.yahoo. |
| TSLA | - | - | - | - | data error: https://query1.finance.yahoo.com/v8/finance/chart/TSLA: HTTP Error 429: Too Many Requests; https://query2.finance.yahoo. |
| AMZN | - | - | - | - | data error: https://query1.finance.yahoo.com/v8/finance/chart/AMZN: HTTP Error 429: Too Many Requests; https://query2.finance.yahoo. |
| META | - | - | - | - | data error: https://query1.finance.yahoo.com/v8/finance/chart/META: HTTP Error 429: Too Many Requests; https://query2.finance.yahoo. |
| GOOGL | - | - | - | - | data error: https://query1.finance.yahoo.com/v8/finance/chart/GOOGL: HTTP Error 429: Too Many Requests; https://query2.finance.yahoo |
| AMD | - | - | - | - | data error: https://query1.finance.yahoo.com/v8/finance/chart/AMD: HTTP Error 429: Too Many Requests; https://query2.finance.yahoo.c |

## Backtest: how these exact rules did in the past

Entry at the next open, stop/target fixed at signal time, stop assumed hit first when both are touched, 0.1% (crypto) / 0.05% (stocks) cost per side. Long and short trades. Long-only results are in latest.json.

| Asset | Period | Trades | Win rate | Avg R | Profit factor | Strategy return | Strategy max DD | Buy & hold return | B&H max DD | Time in market |
|---|---|---|---|---|---|---|---|---|---|---|
| BTC | 2021-08→2026-12 | 83 | 43.4% | +0.16 | 1.30 | +45.5% | -65.7% | +8.6% | -76.6% | 60.7% |
| ETH | 2021-08→2026-12 | 76 | 50.0% | +0.23 | 1.51 | +246.0% | -54.8% | -41.2% | -79.3% | 63.0% |
| SOL | 2021-08→2026-12 | 77 | 45.5% | +0.22 | 1.45 | +324.9% | -77.0% | +57.9% | -96.3% | 58.2% |
| BNB | 2021-08→2026-12 | 87 | 37.9% | +0.05 | 1.09 | -41.6% | -80.5% | +32.8% | -69.9% | 59.0% |
| XRP | 2021-08→2026-12 | 76 | 35.5% | -0.06 | 0.89 | -81.3% | -95.5% | +1.1% | -79.3% | 56.3% |
| DOGE | 2021-08→2026-12 | 77 | 44.2% | +0.12 | 1.24 | +22.2% | -78.1% | -77.0% | -90.6% | 64.5% |

All assets pooled: 476 trades, 43% win rate, +0.12R average per trade, profit factor 1.23. Longs: 240 trades, 39% win, +0.07R. Shorts: 236 trades, 47% win, +0.17R.

Reading this: R is profit or loss divided by the amount risked (entry to stop), after costs. Average R above zero means the calls made money. With the 2R target, the break-even win rate is about 33% if every trade ends at the stop or target 1. If the strategy return trails buy & hold, the calls mainly help by cutting drawdowns, not by making more money. Under about 30 trades, win rates are mostly noise.
