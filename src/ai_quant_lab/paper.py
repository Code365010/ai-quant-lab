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
SLIPPAGE_RATE = 0.0005
RISK_PER_TRADE = 0.005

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
        # Refresh marks and dashboard metrics without processing duplicate orders.
        cash = float(state["cash"])
        holdings = []
        market_value = 0.0
        for ticker, pos in state.setdefault("positions", {}).items():
            price = float(close.at[date, ticker]) if ticker in close.columns and pd.notna(close.at[date, ticker]) else float(pos["entry_price"])
            value = float(pos["shares"]) * price
            market_value += value
            holdings.append({"ticker": ticker, "shares": round(float(pos["shares"]), 6),
                             "entry_price": round(float(pos["entry_price"]), 4), "last_price": round(price, 4),
                             "market_value": round(value, 2), "stop_price": round(float(pos["stop_price"]), 4),
                             "unrealized_pnl": round((price - float(pos["entry_price"])) * float(pos["shares"]) - float(pos["entry_fee"]), 2),
                             "entry_date": pos["entry_date"], "holding_days": int(pos["age"])})
        equity = cash + market_value
        benchmark_price = float(close.at[date, "SPY"]) if "SPY" in close.columns and pd.notna(close.at[date, "SPY"]) else None
        if benchmark_price is not None and state.get("benchmark_start_price") is None:
            state["benchmark_start_price"] = benchmark_price
            state["benchmark_start_date"] = date_s
        history = state.setdefault("equity_history", [])
        previous = [x for x in history if x.get("date") != date_s]
        prior_peak = max([float(x.get("equity", STARTING_CASH)) for x in previous] + [STARTING_CASH])
        drawdown = equity / max(prior_peak, equity) - 1 if max(prior_peak, equity) else 0.0
        refreshed = {"date": date_s, "equity": round(equity, 2), "cash": round(cash, 2),
                     "market_value": round(market_value, 2), "benchmark_price": benchmark_price,
                     "drawdown": round(drawdown, 6)}
        if history and history[-1].get("date") == date_s:
            history[-1] = refreshed
        else:
            history.append(refreshed)
        state["snapshot"] = {"as_of": date_s, "cash": round(cash, 2), "market_value": round(market_value, 2),
                             "equity": round(equity, 2), "total_return": round(equity / STARTING_CASH - 1, 6),
                             "open_positions": len(holdings), "positions": holdings,
                             "trades_count": len(state.get("trades", [])), "trades": state.get("trades", [])[-50:],
                             "status": "persistent_simulation", "starting_cash": STARTING_CASH,
                             "benchmark_return": round(benchmark_price / state["benchmark_start_price"] - 1, 6)
                                 if benchmark_price is not None and state.get("benchmark_start_price") else None,
                             "risk_metrics": {"current_drawdown": round(drawdown, 6),
                                              "max_drawdown": round(min([float(x.get("drawdown", 0)) for x in history]), 6),
                                              "cash_pct": round(cash / equity, 6) if equity else 0.0,
                                              "gross_exposure_pct": round(market_value / equity, 6) if equity else 0.0,
                                              "risk_per_trade": RISK_PER_TRADE},
                             "rules": {"max_positions": MAX_POSITIONS, "max_position_weight": MAX_WEIGHT,
                                       "risk_per_trade": RISK_PER_TRADE, "stop_loss": STOP_LOSS,
                                       "max_hold_days": MAX_HOLD_DAYS, "fee_rate_per_side": FEE_RATE,
                                       "slippage_rate_per_side": SLIPPAGE_RATE,
                                       "execution": "next session open with modeled slippage"}}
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
        if op <= stop: reason, reference_fill = "stop_loss_gap", op
        elif lo <= stop: reason, reference_fill = "stop_loss", stop
        elif bool(exit_signal.at[prior, ticker]): reason, reference_fill = "strategy_exit", op
        elif int(pos["age"]) + 1 >= MAX_HOLD_DAYS: reason, reference_fill = "max_hold", op
        if reason:
            fill = reference_fill * (1 - SLIPPAGE_RATE)
            proceeds = float(pos["shares"]) * fill
            fee = proceeds * FEE_RATE
            cash += proceeds - fee
            trades.append({"date": date_s, "ticker": ticker, "side": "SELL", "shares": round(float(pos["shares"]), 6),
                           "reference_price": round(reference_fill, 4), "price": round(fill, 4), "slippage_rate": SLIPPAGE_RATE,
                           "fee": round(fee, 2), "reason": reason,
                           "pnl": round((fill - float(pos["entry_price"])) * float(pos["shares"]) - fee - float(pos["entry_fee"]), 2)})
            del positions[ticker]
            exited.add(ticker)
        else:
            pos["age"] = int(pos["age"]) + 1
    for ticker in close.columns:
        if len(positions) >= MAX_POSITIONS: break
        if ticker in positions or ticker in exited or ticker not in open_.columns: continue
        if not bool(entry.at[prior, ticker]) or pd.isna(open_.at[date, ticker]): continue
        reference_price = float(open_.at[date, ticker])
        if reference_price <= 0: continue
        price = reference_price * (1 + SLIPPAGE_RATE)
        marked = sum(float(p["shares"]) * (float(close.at[prior, t]) if pd.notna(close.at[prior, t]) else float(p["entry_price"]))
                     for t, p in positions.items() if t in close.columns)
        equity_before = cash + marked
        risk_budget = equity_before * RISK_PER_TRADE
        risk_sized_budget = risk_budget / STOP_LOSS
        budget = min(cash, equity_before * MAX_WEIGHT, risk_sized_budget)
        fee = budget * FEE_RATE
        shares = (budget - fee) / price
        if shares <= 0: continue
        cash -= budget
        positions[ticker] = {"shares": shares, "entry_price": price, "entry_date": date_s,
                             "stop_price": price * (1 - STOP_LOSS), "age": 0, "entry_fee": fee}
        trades.append({"date": date_s, "ticker": ticker, "side": "BUY", "shares": round(shares, 6),
                       "reference_price": round(reference_price, 4), "price": round(price, 4), "slippage_rate": SLIPPAGE_RATE,
                       "fee": round(fee, 2), "risk_budget": round(risk_budget, 2), "reason": "signal_entry", "pnl": None})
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
    benchmark_price = float(close.at[date, "SPY"]) if "SPY" in close.columns and pd.notna(close.at[date, "SPY"]) else None
    if benchmark_price is not None and state.get("benchmark_start_price") is None:
        state["benchmark_start_price"] = benchmark_price
    history = state.setdefault("equity_history", [])
    prior_peak = max([float(x.get("equity", STARTING_CASH)) for x in history] + [STARTING_CASH])
    peak_equity = max(prior_peak, equity)
    drawdown = equity / peak_equity - 1 if peak_equity else 0.0
    state["equity_history"].append({"date": date_s, "equity": round(equity, 2), "cash": round(cash, 2),
                                    "market_value": round(market_value, 2), "benchmark_price": benchmark_price,
                                    "drawdown": round(drawdown, 6)})
    state["equity_history"] = state["equity_history"][-500:]
    state["trades"] = trades[-500:]
    state["snapshot"] = {"as_of": date_s, "cash": round(cash, 2), "market_value": round(market_value, 2),
                         "equity": round(equity, 2), "total_return": round(equity / STARTING_CASH - 1, 6),
                         "open_positions": len(holdings), "positions": holdings, "trades_count": len(trades),
                         "trades": trades[-50:], "status": "persistent_simulation", "starting_cash": STARTING_CASH,
                         "benchmark_return": round(benchmark_price / state["benchmark_start_price"] - 1, 6)
                             if benchmark_price is not None and state.get("benchmark_start_price") else None,
                         "risk_metrics": {"current_drawdown": round(drawdown, 6),
                                          "max_drawdown": round(min([float(x.get("drawdown", 0)) for x in state["equity_history"]]), 6),
                                          "cash_pct": round(cash / equity, 6) if equity else 0.0,
                                          "gross_exposure_pct": round(market_value / equity, 6) if equity else 0.0,
                                          "risk_per_trade": RISK_PER_TRADE},
                         "rules": {"max_positions": MAX_POSITIONS, "max_position_weight": MAX_WEIGHT,
                                   "risk_per_trade": RISK_PER_TRADE, "stop_loss": STOP_LOSS,
                                   "max_hold_days": MAX_HOLD_DAYS, "fee_rate_per_side": FEE_RATE,
                                   "slippage_rate_per_side": SLIPPAGE_RATE, "execution": "next session open with modeled slippage"}}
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