# trading-signal

Daily buy/sell calls for crypto and stocks from technical analysis on daily candles. Each call includes an
entry, a stop, two targets, and the backtested record of the same rules on that asset. No API keys are needed.
The only dependency is `curl_cffi` (see below), and the bot still runs without it.

The bot only produces signals. It never places trades. Not financial advice.

## What a call is based on

Each asset gets a score from −100 (strongly bearish) to +100 (strongly bullish):

| Part | Weight | Inputs |
|---|---|---|
| Trend | 40% | Price vs 200-day SMA, 50-day EMA vs 200-day SMA, 20 vs 50 EMA, slope of the 200-day SMA |
| Momentum | 30% | MACD histogram (sign and direction), RSI(14), 20-day rate of change |
| Breakout | 20% | Close relative to the prior 20-day high/low channel |
| Volume | 10% | On-Balance Volume vs its 20-day EMA |

Rules:

- **LONG** if score ≥ +50, **SHORT** if score ≤ −50, and only when ADX(14) ≥ 18 (a trending market).
- **WAIT** if the score qualifies but RSI is beyond 75 or 25, which means the move is already stretched.
- **Stop**: just past the nearest swing low or swing high that is 1 to 3 ATR away, otherwise 2 ATR.
- **Target 1** = 2× the risk and **Target 2** = 3× the risk. The report warns when support or resistance sits before target 1.
- **Don't chase past**: if price opens more than 0.5 ATR beyond the entry, skip the trade.

## Backtest

Every run replays these exact rules over about 6 years of each asset's history: entry at the next open, stop
and target fixed at signal time, the stop assumed to fill first when a bar touches both, gaps through the stop
filled at the worse open price, and 0.10% (crypto) or 0.05% (stocks) cost per side. Each trade is sized to
risk 1% of the account, the same sizing the report tells you to use. The report shows win rate, average R,
profit factor, return and max drawdown next to buy & hold.

The test suite checks that the calls cannot see the future in two ways. The call for a past day must be
identical whether or not later data exists, and the strategy must show no edge on pure random-walk prices.

## Run it

```bash
python3 -m signals            # live data -> reports/latest.md, reports/latest.json, reports/YYYY-MM-DD.md
python3 -m signals --demo     # synthetic prices, no network, to check the pipeline
python3 -m pytest -q          # tests (pip install pytest)
```

Data: Binance public API for crypto, with Yahoo Finance as a fallback because Binance blocks US servers.
Yahoo Finance supplies stocks. Only fully closed daily candles are used. Yahoo answers "429 Too Many Requests"
to plain Python requests from GitHub's servers, so the workflow installs `curl_cffi`
(`pip install -r requirements.txt`), which makes the requests look like they come from Chrome.

## Daily automatic run with Telegram alerts

1. Push this folder to a GitHub repo. `.github/workflows/daily-signals.yml` runs every day at 00:30 UTC
   and commits the report to `reports/`. You can also start it by hand from the Actions tab.
2. Telegram: message `@BotFather`, send `/newbot`, and copy the token. Send any message to your new bot,
   then open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy `chat.id`.
3. In the repo, go to Settings → Secrets and variables → Actions and add `TELEGRAM_BOT_TOKEN` and
   `TELEGRAM_CHAT_ID`. For Discord, add `DISCORD_WEBHOOK_URL` instead or as well.

## Config (`config.json`)

| Key | Meaning |
|---|---|
| `crypto` | Coin symbols (BTC, ETH, ...), priced against USDT/USD |
| `stocks` | Yahoo tickers (SPY, AAPL, ...) |
| `history_years` | Years of history for indicators and the backtest |
| `fee_pct_crypto`, `fee_pct_stock` | Cost per side in percent, used by the backtest |
| `risk_per_trade_pct` | Used in the position-size formula in the report |
| `allow_short_crypto`, `allow_short_stocks` | `false` turns short calls into "avoid buying" and runs that class's backtest long-only. Stocks default to `false`: in the first live backtest (2021–2026, 10 stocks), short calls lost an average of 0.1R. |

Strategy thresholds are in `Params` in `signals/strategy.py`. If you change them, compare the backtest
before and after. Tuning them until the past looks great overfits the rules, and they then fail on new data.

## Limits

- Daily candles only, so this suits swing trades that last days to weeks, not intraday trading.
- New listings need 221 trading days of history (mainly for the 200-day average) before they get a call. Until
  then they show as "too new to score". After that, their own backtest record stays small for a long time,
  so their calls rely on how the rules did on the other assets.
- Technical analysis has no information about news, earnings, or listings and delistings.
- A good backtest does not guarantee future results. Under about 30 trades, win rates are mostly noise.
- Yahoo's endpoint is unofficial and sometimes rate-limits. Failed assets are listed in the report.
