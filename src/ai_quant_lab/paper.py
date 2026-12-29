"""Deterministic historical-replay paper portfolio; never sends brokerage orders."""
from __future__ import annotations

import pandas as pd

STARTING_CASH = 10_000.0
MAX_POSITIONS = 5
MAX_WEIGHT = 0.20
STOP_LOSS = 0.08
MAX_HOLD_DAYS = 20
FEE_RATE = 0.0006


def simulate_paper_portfolio(close: pd.DataFrame, open_: pd.DataFrame, low: pd.DataFrame, signals: dict) -> dict:
    """Replay completed daily signals with next-session-open simulated fills."""
    if close.empty or len(close.index) < 2:
        return {"starting_cash": STARTING_CASH, "cash": STARTING_CASH, "equity": STARTING_CASH,
                "total_return": 0.0, "positions": [], "trades": [], "status": "insufficient_data"}

    cash = STARTING_CASH
    positions: dict[str, dict] = {}
    trades: list[dict] = []
    entry = signals["momentum"] | signals["mean_reversion"]
    exit_signal = signals["momentum_exit"] | signals["mean_reversion_exit"]

    for i in range(1, len(close.index)):
        date = close.index[i]
        prior = close.index[i - 1]
        # Exit on prior completed-bar signal, stop-loss breach, or maximum holding period.
        exited_today = set()
        for ticker in list(positions):
            pos = positions[ticker]
            if ticker not in open_.columns or pd.isna(open_.at[date, ticker]):
                continue
            op = float(open_.at[date, ticker])
            lo = float(low.at[date, ticker]) if ticker in low.columns and pd.notna(low.at[date, ticker]) else op
            stop = pos["stop_price"]
            reason = None
            fill = None
            if op <= stop:
                reason, fill = "stop_loss_gap", op
            elif lo <= stop:
                reason, fill = "stop_loss", stop
            elif bool(exit_signal.at[prior, ticker]):
                reason, fill = "strategy_exit", op
            elif pos["age"] >= MAX_HOLD_DAYS:
                reason, fill = "max_hold", op
            if reason:
                proceeds = pos["shares"] * fill
                fee = proceeds * FEE_RATE
                cash += proceeds - fee
                trades.append({"date": date.date().isoformat(), "ticker": ticker, "side": "SELL",
                               "shares": round(pos["shares"], 6), "price": round(fill, 4),
                               "fee": round(fee, 2), "reason": reason,
                               "pnl": round((fill - pos["entry_price"]) * pos["shares"] - fee
                                            - pos["entry_fee"], 2)})
                del positions[ticker]
                exited_today.add(ticker)
            else:
                pos["age"] += 1

        # Enter using signals known at prior close; simulated fill is today's open.
        for ticker in close.columns:
            if len(positions) >= MAX_POSITIONS:
                break
            if ticker in positions or ticker in exited_today or ticker not in open_.columns or not bool(entry.at[prior, ticker]):
                continue
            if pd.isna(open_.at[date, ticker]):
                continue
            op = float(open_.at[date, ticker])
            if op <= 0:
                continue
            marked = sum(p["shares"] * float(close.at[prior, t])
                         for t, p in positions.items()
                         if t in close.columns and pd.notna(close.at[prior, t]))
            equity = cash + marked
            budget = min(cash, equity * MAX_WEIGHT)
            fee = budget * FEE_RATE
            shares = (budget - fee) / op
            if shares <= 0:
                continue
            cash -= budget
            positions[ticker] = {"shares": shares, "entry_price": op, "entry_date": date.date().isoformat(),
                                 "stop_price": op * (1 - STOP_LOSS), "age": 0, "entry_fee": fee}
            trades.append({"date": date.date().isoformat(), "ticker": ticker, "side": "BUY",
                           "shares": round(shares, 6), "price": round(op, 4),
                           "fee": round(fee, 2), "reason": "signal_entry", "pnl": None})

    last_date = close.index[-1]
    holdings = []
    market_value = 0.0
    for ticker, pos in positions.items():
        price = float(close.at[last_date, ticker]) if pd.notna(close.at[last_date, ticker]) else pos["entry_price"]
        value = pos["shares"] * price
        market_value += value
        holdings.append({"ticker": ticker, "shares": round(pos["shares"], 6),
                         "entry_price": round(pos["entry_price"], 4), "last_price": round(price, 4),
                         "market_value": round(value, 2), "stop_price": round(pos["stop_price"], 4),
                         "unrealized_pnl": round((price - pos["entry_price"]) * pos["shares"] - pos["entry_fee"], 2),
                         "entry_date": pos["entry_date"], "holding_days": pos["age"]})
    equity = cash + market_value
    return {"status": "simulated", "as_of": last_date.date().isoformat(),
            "starting_cash": STARTING_CASH, "cash": round(cash, 2),
            "market_value": round(market_value, 2), "equity": round(equity, 2),
            "total_return": round(equity / STARTING_CASH - 1, 6),
            "open_positions": len(holdings), "positions": holdings,
            "trades_count": len(trades), "trades": trades[-50:],
            "rules": {"max_positions": MAX_POSITIONS, "max_position_weight": MAX_WEIGHT,
                      "stop_loss": STOP_LOSS, "max_hold_days": MAX_HOLD_DAYS,
                      "fee_rate_per_side": FEE_RATE, "execution": "next session open"}}
