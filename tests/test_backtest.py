import pandas as pd

from ai_quant_lab.backtest import run_strategy_backtest


def _fixture(low_values=None):
    idx = pd.date_range("2025-01-06", periods=4, freq="B")
    close = pd.DataFrame({"SPY": [100, 101, 102, 103], "XYZ": [50, 51, 52, 53]}, index=idx, dtype=float)
    open_ = close.copy()
    low = close.copy()
    if low_values is not None:
        low.loc[idx[1], "XYZ"] = low_values
    entry = pd.DataFrame(False, index=idx, columns=close.columns)
    exit_ = entry.copy()
    entry.loc[idx[0], "XYZ"] = True
    return close, open_, low, entry, exit_


def test_backtest_uses_cash_weighting_and_benchmark():
    close, open_, low, entry, exit_ = _fixture()
    result = run_strategy_backtest(close, open_, low, entry, exit_)

    first = result["equity_curve"][0]
    assert first["positions"] == 1
    assert 7_900 < first["cash"] < 8_100
    assert first["market_value"] < 2_100
    assert result["observations"] == 3
    assert result["benchmark_total_return"] > 0
    assert "excess_return" in result


def test_backtest_executes_intraday_stop_loss():
    close, open_, low, entry, exit_ = _fixture(low_values=45.0)
    result = run_strategy_backtest(close, open_, low, entry, exit_)

    first = result["equity_curve"][0]
    assert first["positions"] == 0
    assert first["cash"] < 10_000
    assert result["total_return"] < 0


def test_backtest_respects_strategy_specific_exit_signal():
    close, open_, low, entry, exit_ = _fixture()
    exit_.loc[close.index[1], "XYZ"] = True
    result = run_strategy_backtest(close, open_, low, entry, exit_)

    assert result["equity_curve"][1]["positions"] == 0

def test_backtest_can_liquidate_at_end_of_validation_window():
    close, open_, low, entry, exit_ = _fixture()
    result = run_strategy_backtest(
        close, open_, low, entry, exit_, liquidate_at_end=True
    )
    final = result["equity_curve"][-1]
    assert final["positions"] == 0
    assert final["market_value"] == 0
    assert final["cash"] == final["equity"]
