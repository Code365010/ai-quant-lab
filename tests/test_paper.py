import pandas as pd
from ai_quant_lab.paper import simulate_paper_portfolio


def test_paper_portfolio_starts_with_virtual_cash():
    idx = pd.date_range("2025-01-01", periods=3, freq="B")
    close = pd.DataFrame({"SPY": [100, 101, 102]}, index=idx, dtype=float)
    op = close.copy()
    low = close.copy()
    signals = {
        "momentum": close.astype(bool) & False,
        "mean_reversion": close.astype(bool) & False,
        "momentum_exit": close.astype(bool) & False,
        "mean_reversion_exit": close.astype(bool) & False,
    }
    result = simulate_paper_portfolio(close, op, low, signals)
    assert result["starting_cash"] == 10_000
    assert result["equity"] == 10_000
    assert result["trades_count"] == 0


def test_paper_portfolio_buys_on_next_session_open():
    idx = pd.date_range("2025-01-01", periods=3, freq="B")
    close = pd.DataFrame({"SPY": [100, 100, 100], "XYZ": [50, 50, 50]}, index=idx, dtype=float)
    op = close.copy()
    low = close.copy()
    false = pd.DataFrame(False, index=idx, columns=close.columns)
    entry = false.copy()
    entry.loc[idx[0], "XYZ"] = True
    signals = {"momentum": entry, "mean_reversion": false,
               "momentum_exit": false, "mean_reversion_exit": false}
    result = simulate_paper_portfolio(close, op, low, signals)
    buys = [trade for trade in result["trades"] if trade["side"] == "BUY"]
    assert len(buys) == 1
    assert buys[0]["ticker"] == "XYZ"
    assert buys[0]["date"] == idx[1].date().isoformat()
    assert result["open_positions"] == 1
