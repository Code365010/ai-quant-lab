"""Cash-based daily backtester with next-open fills, stops, costs and benchmark."""
from __future__ import annotations

import pandas as pd

from ai_quant_lab.strategies import stats

INITIAL_CASH = 10_000.0
MAX_POSITIONS = 5
MAX_WEIGHT = 0.20
STOP_LOSS = 0.08
MAX_HOLD_DAYS = 20
FEE_RATE = 0.0006
SLIPPAGE_RATE = 0.0005


def run_strategy_backtest(
    close: pd.DataFrame,
    open_: pd.DataFrame,
    low: pd.DataFrame,
    entry_signals: pd.DataFrame,
    exit_signals: pd.DataFrame,
    benchmark: str = "SPY",
    max_hold_days: int = MAX_HOLD_DAYS,
    liquidate_at_end: bool = False,
) -> dict:
    """Replay one strategy with cash accounting and signals known at prior close.

    Signals on session t execute no earlier than session t+1 open. Position
    weights are based on equity and cash is left uninvested when fewer than
    five eligible signals exist. Stop gaps fill at the open; intraday stop
    touches fill at the stop price. Costs are charged on both sides.
    """
    if benchmark not in close.columns:
        raise ValueError(f"Benchmark {benchmark} is missing")
    dates = close.index.intersection(open_.index).intersection(low.index)
    close = close.reindex(dates)
    open_ = open_.reindex(dates)
    low = low.reindex(dates)
    entry_signals = entry_signals.reindex(index=dates, columns=close.columns).fillna(False)
    exit_signals = exit_signals.reindex(index=dates, columns=close.columns).fillna(False)
    cash = INITIAL_CASH
    positions: dict[str, dict] = {}
    equity_rows = []
    trade_count = 0

    for i in range(1, len(dates)):
        day = dates[i]
        prior = dates[i - 1]

        # Exit signals are evaluated using the previous completed close.
        for ticker in list(positions):
            if ticker not in open_.columns or pd.isna(open_.at[day, ticker]):
                continue
            pos = positions[ticker]
            op = float(open_.at[day, ticker])
            lo = float(low.at[day, ticker]) if pd.notna(low.at[day, ticker]) else op
            stop = pos["stop"]
            reason = None
            reference = None
            if op <= stop:
                reason, reference = "stop_gap", op
            elif lo <= stop:
                reason, reference = "stop_loss", stop
            elif bool(exit_signals.at[prior, ticker]):
                reason, reference = "strategy_exit", op
            elif pos["age"] + 1 >= max_hold_days:
                reason, reference = "max_hold", op
            if reason:
                fill = reference * (1 - SLIPPAGE_RATE)
                proceeds = pos["shares"] * fill
                cash += proceeds - proceeds * FEE_RATE
                trade_count += 1
                del positions[ticker]
            else:
                pos["age"] += 1

        # Entry signals are generated at the prior close and filled at today's open.
        for ticker in close.columns:
            if len(positions) >= MAX_POSITIONS:
                break
            if ticker in positions or ticker not in open_.columns:
                continue
            if not bool(entry_signals.at[prior, ticker]):
                continue
            if pd.isna(open_.at[day, ticker]):
                continue
            reference = float(open_.at[day, ticker])
            if reference <= 0:
                continue
            equity_before = cash + sum(
                p["shares"] * (
                    p["entry"] if p.get("entry_day") == day else float(close.at[prior, t])
                )
                for t, p in positions.items()
                if t in close.columns and (p.get("entry_day") == day or pd.notna(close.at[prior, t]))
            )
            budget = min(cash, equity_before * MAX_WEIGHT)
            if budget <= 0:
                continue
            fill = reference * (1 + SLIPPAGE_RATE)
            fee = budget * FEE_RATE
            shares = (budget - fee) / fill
            if shares <= 0:
                continue
            cash -= budget
            trade_count += 1
            positions[ticker] = {
                "shares": shares,
                "entry": fill,
                "stop": fill * (1 - STOP_LOSS),
                "age": 0,
                "entry_day": day,
            }

        # Include same-session stop events for newly opened and existing positions.
        for ticker in list(positions):
            if ticker not in low.columns or pd.isna(low.at[day, ticker]):
                continue
            pos = positions[ticker]
            op = float(open_.at[day, ticker]) if pd.notna(open_.at[day, ticker]) else pos["entry"]
            lo = float(low.at[day, ticker])
            if op <= pos["stop"] or lo <= pos["stop"]:
                reference = op if op <= pos["stop"] else pos["stop"]
                fill = reference * (1 - SLIPPAGE_RATE)
                proceeds = pos["shares"] * fill
                cash += proceeds - proceeds * FEE_RATE
                trade_count += 1
                del positions[ticker]

        market_value = sum(
            p["shares"] * float(close.at[day, ticker])
            for ticker, p in positions.items()
            if ticker in close.columns and pd.notna(close.at[day, ticker])
        )
        equity_rows.append({"date": day, "equity": cash + market_value, "cash": cash,
                            "market_value": market_value, "positions": len(positions)})

    # Walk-forward folds are independent test portfolios; close any residual holdings
    # at the final close so the next fold starts flat and includes exit costs.
    if liquidate_at_end and equity_rows:
        last_day = dates[-1]
        for ticker in list(positions):
            if ticker not in close.columns or pd.isna(close.at[last_day, ticker]):
                continue
            pos = positions.pop(ticker)
            fill = float(close.at[last_day, ticker]) * (1 - SLIPPAGE_RATE)
            proceeds = pos["shares"] * fill
            cash += proceeds - proceeds * FEE_RATE
            trade_count += 1
        remaining_value = sum(
            p["shares"] * float(close.at[last_day, ticker])
            for ticker, p in positions.items()
            if ticker in close.columns and pd.notna(close.at[last_day, ticker])
        )
        equity_rows[-1].update({
            "equity": cash + remaining_value,
            "cash": cash,
            "market_value": remaining_value,
            "positions": len(positions),
        })

    curve = pd.DataFrame(equity_rows).set_index("date") if equity_rows else pd.DataFrame(
        columns=["equity", "cash", "market_value", "positions"]
    )
    if curve.empty:
        strategy_returns = pd.Series(dtype=float)
        benchmark_returns = pd.Series(dtype=float)
    else:
        prior_equity = pd.Series([INITIAL_CASH], index=[dates[0]])
        equity_with_baseline = pd.concat([prior_equity, curve["equity"]])
        strategy_returns = equity_with_baseline.pct_change().dropna()
        benchmark_prices = close.loc[dates[0]:curve.index[-1], benchmark]
        benchmark_returns = benchmark_prices.pct_change().reindex(strategy_returns.index).dropna()

    strategy_stats = stats(strategy_returns)
    benchmark_stats = stats(benchmark_returns)
    strategy_stats["ending_equity"] = float(curve["equity"].iloc[-1]) if not curve.empty else INITIAL_CASH
    strategy_stats["trade_count"] = trade_count
    strategy_stats["round_trips"] = trade_count // 2
    strategy_stats["benchmark_total_return"] = benchmark_stats["total_return"]
    strategy_stats["excess_return"] = strategy_stats["total_return"] - benchmark_stats["total_return"]
    strategy_stats["benchmark_sharpe"] = benchmark_stats["sharpe"]
    strategy_stats["benchmark_max_drawdown"] = benchmark_stats["max_drawdown"]
    strategy_stats["observations"] = int(len(strategy_returns))
    strategy_stats["daily_returns"] = [
        {"date": idx.date().isoformat(), "return": float(value)}
        for idx, value in strategy_returns.items()
    ]
    strategy_stats["benchmark_daily_returns"] = [
        {"date": idx.date().isoformat(), "return": float(value)}
        for idx, value in benchmark_returns.items()
    ]
    strategy_stats["equity_curve"] = [
        {"date": idx.date().isoformat(), "equity": round(float(row.equity), 2),
         "cash": round(float(row.cash), 2), "market_value": round(float(row.market_value), 2),
         "positions": int(row.positions)}
        for idx, row in curve.iterrows()
    ]
    if not curve.empty:
        benchmark_base = float(close.at[dates[0], benchmark])
        strategy_stats["benchmark_curve"] = [
            {"date": idx.date().isoformat(),
             "equity": round(INITIAL_CASH * float(close.at[idx, benchmark]) / benchmark_base, 2)}
            for idx in curve.index if pd.notna(close.at[idx, benchmark])
        ]
    else:
        strategy_stats["benchmark_curve"] = []
    return strategy_stats
