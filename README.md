# Stock, ETF & Mutual Fund Portfolio Forecaster

Build a portfolio of stocks, ETFs and/or mutual funds with a % weight per ticker, choose a duration, and either:

* **Backtest** a real historical window (e.g. 10 years from Jan 2000, 5 years from Jan 2020), or
* **Forecast** forward from today with a Monte Carlo simulation (bootstrapped historical returns; shows P10 / median / P90).

If an ETF didn't exist yet at your chosen start, an older fund or index tracking the
same market is spliced in (e.g. VOO -> SPY/VFINX, QQQ -> ^NDX, BND -> VBMFX) and you're
told about it. Price-only indexes (^...) exclude dividends, so returns are understated.
If no proxy exists you get the ETF's start date so you can adjust the start/duration.

## Setup

```
pip install -r requirements.txt        # run only
pip install -r requirements-dev.txt    # run + tests
```

## Share it / use on a phone

Streamlit's UI is responsive, so the deployed app works in a phone browser.
1. Push this folder to a GitHub repo.
2. Go to https://share.streamlit.io, sign in with GitHub, click **Create app**, pick the repo, branch `main`, main file `app.py`, and deploy.
3. Share the `https://<name>.streamlit.app` link; on a phone use the browser's "Add to Home Screen" for an app-like icon.

For a quick link from your own PC instead: `cloudflared tunnel --url http://localhost:8501`.

## Web UI (local only)

```
python -m streamlit run app.py
```

Opens at http://localhost:8501. Edit the ticker/weight table (weights must total 100%),
type a duration (`10 years`, `18 months`, `5 years 6 months`, `2y6m`), optionally pick a
historical start year/month or a quick scenario (dot-com, GFC, COVID, 2022), and click Run.

UI features: Backtest/Forecast switch, starter portfolios, "Scale to 100%", quick
duration picks, results tabs (Overview, Holdings, Data notes), CSV downloads, and
shareable URLs (the address bar updates after each run, so copying it reproduces the scenario).

Forecast has two methods: **Sample history** (Monte Carlo from past returns) and
**My own return** (a steady annual return range you choose, e.g. 6% to 10%, giving
low, mid and high cases; tickers are not used).

Turn on **Compare portfolios** to test 2 or 3 portfolios side by side (same duration,
money and dates), with a summary table, an overlaid chart and a shareable URL.

**Historical windows** mode needs no start date: it replays every possible period of your
chosen length across all available history and reports the worst, median, average and best
windows (with their dates), the share of windows that lost money, and charts by start date,
best/worst paths and a distribution.

**Invest extra when the portfolio dips** (optional, Backtest and Forecast from history):
when your portfolio falls a chosen % below its previous peak (measured on growth, so your
own deposits don't mask a dip), it adds a fixed amount or a % of the portfolio's value that
tops up on every deposit while it stays that far down (every 2 weeks if your regular
investment is biweekly); untick that to top up once per dip and re-arm at a new peak.
Results show the top-ups and a with-vs-without comparison (invested, final value, total and
annual return, plus a "Without dip buying" line on the chart).

## Command line

```
python forecaster.py VOO:60 QQQ:30 BND:10 --duration "10y" --start 2000-01
python forecaster.py VOO:60 BND:40 --duration "5 years 6 months" --monthly 500
python forecaster.py VOO:60 BND:40 --duration 10y --start 2000-01 --monthly 500 --dip-drop 10 --dip-amount 1000
```

Options: `--amount`, `--monthly`, `--biweekly`, `--rebalance monthly|annual|none`, `--history-years`, `--sims`, `--seed`,
`--dip-drop` (% below peak), `--dip-amount`, `--dip-pct` (amount is % of portfolio), `--dip-once`.
Omit `--start` to forecast from today.

## Other countries and currencies

Data comes from Yahoo Finance, so any market it covers works. Use its exchange suffix:
`ONGC.NS` (India NSE), `.BO` (BSE), `.L` (London), `.TO` (Toronto), `.DE` (Germany), `.T` (Tokyo),
`.AX` (Australia), `.HK` (Hong Kong). In the UI pick a default market and type bare tickers, or type
full symbols to mix markets. CLI: `--market .NS`.

Returns are in each holding's own currency. A portfolio mixing currencies needs a base
currency (UI "Currency" box, CLI `--currency USD`); holdings are converted with Yahoo exchange rates,
so currency moves are included in the returns. The ETF-to-index proxy fallback (e.g. VOO -> SPY) is US only.

## Assumptions

Initial amount invested at the start of the window; recurring contributions begin the
following month. A biweekly contribution (26/year) is converted to its monthly
equivalent (x 26/12) and added to any monthly contribution. Contributions are split by target weights,
rebalanced per your setting. Dividends are
reinvested (adjusted prices). No taxes, fees or slippage. Not financial advice.

Tests: `pytest`
