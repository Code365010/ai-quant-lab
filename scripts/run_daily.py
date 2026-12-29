import json
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yfinance as yf

from ai_quant_lab.strategies import build_signals
from ai_quant_lab.backtest import run_strategy_backtest
from ai_quant_lab.walk_forward import run_walk_forward
from ai_quant_lab.rotation import build_rotation_signals, run_rotation_walk_forward
from ai_quant_lab.paper import load_state, process_latest_session, save_state

ROOT = Path(__file__).resolve().parents[1]


def download_market_data(tickers, attempts=3):
    """Download symbols separately to avoid yfinance multi-ticker/thread lock failures."""
    closes, opens, lows, failures = {}, {}, {}, {}
    for ticker in tickers:
        last_error = None
        for attempt in range(attempts):
            try:
                frame = yf.download(
                    ticker, period="10y", interval="1d", auto_adjust=True,
                    progress=False, threads=False, group_by="column",
                )
                if frame.empty or "Close" not in frame or "Open" not in frame:
                    raise ValueError("empty data or missing Open/Close columns")
                close = frame["Close"]
                op = frame["Open"]
                low = frame["Low"]
                if isinstance(close, pd.DataFrame):
                    close = close.iloc[:, 0]
                    op = op.iloc[:, 0]
                    low = low.iloc[:, 0]
                close = close.dropna()
                op = op.reindex(close.index)
                if len(close) < 200:
                    raise ValueError(f"only {len(close)} usable daily rows; need at least 200")
                closes[ticker] = close.rename(ticker)
                opens[ticker] = op.rename(ticker)
                lows[ticker] = low.reindex(close.index).rename(ticker)
                last_error = None
                break
            except Exception as exc:
                last_error = str(exc)
                if attempt < attempts - 1:
                    time.sleep(2 ** attempt)
        if last_error:
            failures[ticker] = last_error
            print(f"WARNING: {ticker} unavailable after {attempts} attempts: {last_error}")

    if "SPY" not in closes:
        raise RuntimeError(f"Required SPY benchmark unavailable: {failures.get('SPY', 'no usable data')}")
    close_df = pd.concat(closes.values(), axis=1).sort_index().dropna(how="all")
    open_df = pd.concat(opens.values(), axis=1).reindex(close_df.index)
    low_df = pd.concat(lows.values(), axis=1).reindex(close_df.index)
    return close_df, open_df, low_df, failures


def main():
    tickers = [x.strip() for x in (ROOT / "config/universe.txt").read_text().splitlines() if x.strip()]
    close, op, low, failures = download_market_data(tickers)
    signals = build_signals(close)
    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "research_only",
        "benchmark": "SPY",
        "data_status": "partial" if failures else "complete",
        "data_failures": failures,
        "strategies": {},
        "latest_signals": {},
    }

    for name, exit_name, max_hold_days in [
        ("momentum", "momentum_exit", 20),
        ("mean_reversion", "mean_reversion_exit", 5),
    ]:
        result = run_strategy_backtest(
            close=close,
            open_=op,
            low=low,
            entry_signals=signals[name],
            exit_signals=signals[exit_name],
            benchmark="SPY",
            max_hold_days=max_hold_days,
        )
        output["strategies"][name] = result
        output["latest_signals"][name] = [
            ticker for ticker in close.columns if bool(signals[name].iloc[-1][ticker])
        ]

    print("Running rolling walk-forward optimization...")
    output["walk_forward"] = run_walk_forward(close, op, low, benchmark="SPY")

    print("Running sector and defensive ETF rotation discovery...")
    rotation_signals = build_rotation_signals(close, benchmark="SPY")
    output["rotation"] = {
        "latest_equity_signals": [
            ticker for ticker in close.columns
            if ticker != "SPY" and bool(rotation_signals["entry"].iloc[-1][ticker])
        ],
        "walk_forward": run_rotation_walk_forward(close, op, low, benchmark="SPY"),
    }

    state_path = ROOT / "reports/paper_state.json"
    paper_state = load_state(state_path)
    paper_state = process_latest_session(paper_state, close, op, low, signals)
    save_state(state_path, paper_state)
    output["paper_portfolio"] = paper_state.get("snapshot", {
        "status": "initialized", "starting_cash": 10000.0, "cash": paper_state["cash"],
        "equity": paper_state["cash"], "total_return": 0.0, "open_positions": 0,
        "positions": [], "trades": paper_state.get("trades", [])[-50:], "trades_count": len(paper_state.get("trades", []))
    })
    output["paper_portfolio"]["last_processed_date"] = paper_state.get("last_processed_date")
    output["paper_portfolio"]["equity_history"] = paper_state.get("equity_history", [])
    output["tickers_downloaded"] = list(close.columns)
    output["observations"] = int(len(close))
    report_path = ROOT / "reports/latest.json"
    report_path.parent.mkdir(exist_ok=True)
    report_path.write_text(json.dumps(output, indent=2))
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
