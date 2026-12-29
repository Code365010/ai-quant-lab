"""Persistent, incremental virtual paper portfolio. No broker execution."""
from __future__ import annotations
import json
from pathlib import Path
import pandas as pd

STARTING_CASH = 10_000.0
MAX_POSITIONS = 5
MAX_WEIGHT = 0.20
STOP_LOSS = 0.08
MAX_HOLD_DAYS = 20
FEE_RATE = 0.0006

def load_state(path: Path) -> dict:
    if path.exists():
        state = json.loads(path.read_text())
        if state.get("starting_cash") != STARTING_CASH:
            raise ValueError("Paper account starting balance mismatch; refusing to overwrite state")
        return state
    return {"version": 1, "starting_cash": STARTING_CASH, "cash": STARTING_CASH,
            "last_processed_date": None, "positions": {}, "trades": [], "equity_history": []}

def process_latest_session(state: dict, close: pd.DataFrame, open_: pd.DataFrame, low: pd.DataFrame, signals: dict) -> dict:
    """Process only latest completed bar, using prior-close signals and current-session OHLC."""
    if len(close.index) < 2:
        return state
    date = close.index[-1]
    prior = close.index[-2]
    date_s = date.date().isoformat()
    if state.get("last_processed_date") == date_s:
        return state
    cash = float(state["cash"])
    positions = state.setdefault("positions", {})
    trades = state.setdefault("trades", [])
    entry = signals["momentum"] | signals["mean_reversion"]
    exit_signal = signals["momentum_exit"] | signals["mean_reversion_exit"]
    exited = set()
    for ticker in list(positions):
        if ticker not in open_.columns or pd.isna(open_.at[date, ticker]):
            continue
        pos = positions[ticker]
        op = float(open_.at[date, ticker])
        lo = float(low.at[date, ticker]) if ticker in low.columns and pd.notna(low.at[date, ticker]) else op
        stop = float(pos["stop_price"])
        reason, fill = None, None
        if op <= stop: reason, fill = "stop_loss_gap", op
        elif lo <= stop: reason, fill = "stop_loss", stop
        elif bool(exit_signal.at[prior, ticker]): reason, fill = "strategy_exit", op
        elif int(pos["age"]) >= MAX_HOLD_DAYS: reason, fill = "max_hold", op
        if reason:
            proceeds = float(pos["shares"]) * fill
            fee = proceeds * FEE_RATE
            cash += proceeds - fee
            trades.append({"date": date_s, "ticker": ticker, "side": "SELL", "shares": round(float(pos["shares"]), 6),
                           "price": round(fill, 4), "fee": round(fee, 2), "reason": reason,
                           "pnl": round((fill - float(pos["entry_price"])) * float(pos["shares"]) - fee - float(pos["entry_fee"]), 2)})
            del positions[ticker]
            exited.add(ticker)
        else:
            pos["age"] = int(pos["age"]) + 1
    for ticker in close.columns:
        if len(positions) >= MAX_POSITIONS: break
        if ticker in positions or ticker in exited or ticker not in open_.columns: continue
        if not bool(entry.at[prior, ticker]) or pd.isna(open_.at[date, ticker]): continue
        price = float(open_.at[date, ticker])
        if price <= 0: continue
        marked = sum(float(p["shares"]) * (float(close.at[prior, t]) if pd.notna(close.at[prior, t]) else float(p["entry_price"]))
                     for t, p in positions.items() if t in close.columns)
        equity_before = cash + marked
        budget = min(cash, equity_before * MAX_WEIGHT)
        fee = budget * FEE_RATE
        shares = (budget - fee) / price
        if shares <= 0: continue
        cash -= budget
        positions[ticker] = {"shares": shares, "entry_price": price, "entry_date": date_s,
                             "stop_price": price * (1 - STOP_LOSS), "age": 0, "entry_fee": fee}
        trades.append({"date": date_s, "ticker": ticker, "side": "BUY", "shares": round(shares, 6),
                       "price": round(price, 4), "fee": round(fee, 2), "reason": "signal_entry", "pnl": None})
    market_value = 0.0
    holdings = []
    for ticker, pos in positions.items():
        price = float(close.at[date, ticker]) if ticker in close.columns and pd.notna(close.at[date, ticker]) else float(pos["entry_price"])
        value = float(pos["shares"]) * price
        market_value += value
        holdings.append({"ticker": ticker, "shares": round(float(pos["shares"]), 6), "entry_price": round(float(pos["entry_price"]), 4),
                         "last_price": round(price, 4), "market_value": round(value, 2), "stop_price": round(float(pos["stop_price"]), 4),
                         "unrealized_pnl": round((price - float(pos["entry_price"])) * float(pos["shares"]) - float(pos["entry_fee"]), 2),
                         "entry_date": pos["entry_date"], "holding_days": int(pos["age"])})
    equity = cash + market_value
    state["cash"] = round(cash, 2)
    state["last_processed_date"] = date_s
    state["equity_history"].append({"date": date_s, "equity": round(equity, 2), "cash": round(cash, 2), "market_value": round(market_value, 2)})
    state["equity_history"] = state["equity_history"][-500:]
    state["trades"] = trades[-500:]
    state["snapshot"] = {"as_of": date_s, "cash": round(cash, 2), "market_value": round(market_value, 2),
                         "equity": round(equity, 2), "total_return": round(equity / STARTING_CASH - 1, 6),
                         "open_positions": len(holdings), "positions": holdings, "trades_count": len(trades),
                         "trades": trades[-50:], "status": "persistent_simulation", "starting_cash": STARTING_CASH,
                         "rules": {"max_positions": MAX_POSITIONS, "max_position_weight": MAX_WEIGHT, "stop_loss": STOP_LOSS,
                                   "max_hold_days": MAX_HOLD_DAYS, "fee_rate_per_side": FEE_RATE, "execution": "next session open"}}
    return state

def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2))

def simulate_paper_portfolio(close: pd.DataFrame, open_: pd.DataFrame, low: pd.DataFrame, signals: dict) -> dict:
    """Compatibility helper: replay into a fresh temporary in-memory account."""
    state = load_state(Path("/nonexistent/ai_quant_lab_paper_state.json"))
    for end in range(2, len(close.index) + 1):
        state = process_latest_session(state, close.iloc[:end], open_.reindex(close.index[:end]), low.reindex(close.index[:end]),
                                       {k: v.reindex(close.index[:end]) for k, v in signals.items()})
    return state.get("snapshot", {"status": "insufficient_data", "starting_cash": STARTING_CASH, "cash": STARTING_CASH,
                                  "equity": STARTING_CASH, "total_return": 0.0, "positions": [], "trades": [], "trades_count": 0})