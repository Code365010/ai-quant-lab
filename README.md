# AI Quant Lab Mobile v0.2

Cloud-first research prototype for daily US stock/ETF swing strategies. Designed to be operated from an iPhone using GitHub Actions and Streamlit Community Cloud.

**Research and paper simulation only. No brokerage connection, no live orders, and no investment recommendation.**

## Cloud architecture

- GitHub Actions downloads daily bars and runs the prototype backtests on a scheduled weekday workflow.
- The workflow commits only generated dashboard reports.
- Streamlit Community Cloud serves the mobile-friendly dashboard from this repository.
- Raw market data is generated inside the temporary Actions runner and is not committed.

## Setup

1. In GitHub, open **Settings → Actions → General** and allow GitHub Actions. Under **Workflow permissions**, enable read and write permissions so the workflow can commit reports.
2. Open **Actions → Daily paper research → Run workflow** to run the first research cycle. The scheduled workflow runs weekdays at 23:30 UTC; it is not exchange-holiday aware.
3. Deploy the dashboard at https://share.streamlit.io using this repository, branch `main`, and app file `app/dashboard.py`. Select Python 3.11 and authorize access to the repository.
4. Restrict dashboard access to intended viewers. Keep strategy details private.

## Prototype strategies

- **Momentum:** close above SMA50, positive 20-session return, and stronger than SPY over the same period.
- **Mean reversion:** close below the lower 20-session Bollinger band, RSI(2) below 10, and close above SMA200.
- Signals use completed daily bars; simulated execution is at the next session open.
- Long-only; up to five positions; maximum 20% position weight; simplified commissions and slippage.

## Important limitations

This is not production trading software. It has no broker integration, live execution, robust portfolio-accounting validation, survivorship-bias-free historical universe, partial fills, market impact, taxes, halt handling, or formal walk-forward validation. Yahoo Finance is a prototype data source; verify data quality, corporate-action treatment, and permitted use before relying on results or commercializing. Backtests are hypothetical, are not paper-broker fills, and do not prove an edge.

## Cost and privacy

The setup may fit within provider free-tier allowances, but quotas and limits can change. Review current limits before enabling billing. Never put API keys, passwords, account numbers, or brokerage credentials in source files.

## Optional local development

```bash
pip install -e .
python scripts/download_data.py
python scripts/run_backtest.py
streamlit run app/dashboard.py
```


## Virtual paper portfolio v0.3

The daily report now includes a deterministic historical-replay portfolio initialized with $10,000 of virtual cash. It combines the existing momentum and mean-reversion entry/exit signals, simulates next-session-open entries, applies an 8% stop-loss, limits the book to five positions at 20% maximum initial equity weight per position, and records simulated fees and recent trades. This is a research aid only: it is not a broker paper account, does not persist live positions between independent report runs, and does not model all execution risks.


## Quant validation engine v0.4

The research report runs momentum and mean-reversion as separate portfolios with cash-based position sizing, next-session-open entries, prior-close exit signals, 8% stop-loss handling (including gap-through stops), 20% maximum position weights, modeled fees and slippage, and a normalized SPY comparison. The momentum holding limit is 20 sessions; mean reversion uses a 5-session limit. The dashboard displays strategy equity curves alongside SPY.

These are still simplified historical simulations. They do not model intraday price paths beyond daily OHLC stop assumptions, partial fills, market impact, taxes, delisted securities, point-in-time universe membership, or all corporate actions. Results require independent review and out-of-sample validation before any capital allocation. Historical results are not forecasts.
