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


## Strategy optimization and walk-forward validation v0.5

The daily research workflow now runs an expanding-window walk-forward evaluation for momentum and mean-reversion strategies. In each fold, a small predefined parameter grid is ranked using only the training window; the selected parameters are then evaluated on the next sequential test block. Test blocks are concatenated for aggregate out-of-sample return, annualized return, volatility, Sharpe, maximum drawdown, and SPY-relative return. The dashboard shows fold dates, selected parameters, and held-out results.

Momentum candidates vary trend length, return lookback, relative-strength confirmation, and a broad-market regime filter. Mean-reversion candidates vary long-term trend, Bollinger width, and RSI threshold. The base strategy backtests remain visible separately from the walk-forward results.

The drawdown calculation now includes initial capital as the starting high-water mark. This prevents first-period losses from being omitted. The walk-forward process is an initial research-grade safeguard, not a complete institutional validation framework: the parameter grid is deliberately small, the history is limited to the downloaded sample, the same historical universe may contain survivorship bias, and daily OHLC stop fills are simplified. Repeated strategy selection can still overfit. Review the complete fold results and require substantially more forward paper observations before considering any live use.


## Strategy discovery engine v0.6

The research workflow now includes a sector and defensive ETF rotation candidate. It ranks equity ETFs using weighted 3-, 6-, and 12-month momentum measured with a one-month skip, requires the broad-market benchmark and candidate ETF to be above their 200-session trends for equity exposure, and rotates to defensive ETFs when the benchmark trend is weak. The strategy is tested using the shared next-open cash-accounting simulator, modeled fees/slippage, stops, and SPY benchmark.

The rotation candidate uses an expanding training window (five years by default), selects among nine predefined rank/weight configurations using training data only, and tests the selected configuration on sequential six-month held-out blocks. The data download window is extended to ten years and the ETF universe includes sector, style, international, and defensive funds.

This remains an experimental candidate, not a discovered or proven SPY-beating strategy. Yahoo Finance history and adjusted OHLC fields require validation; the current universe is not point-in-time and may contain survivorship/selection bias. The rotation signal uses a daily ranking snapshot with next-open fills and a simplified five-position simulator, not a production monthly rebalance engine. The first eligible OOS report must be reviewed before making any performance claim. A long backtest is not a substitute for live forward paper observations.


### v0.6.1 exposure correction

The first ten-year walk-forward result showed the rotation candidate was structurally underinvested: the candidate grid only permitted two to four positions while the shared simulator capped each position at 20% of equity. The candidate grid now includes five positions, allowing up to 100% gross exposure when five qualifying assets exist. The defensive universe was expanded with TLT, TIP, and USMV. Fold reports now include average invested exposure. This is a methodological correction to test, not evidence of improved returns.
