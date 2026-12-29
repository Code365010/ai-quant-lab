import numpy as np
import pandas as pd

from ai_quant_lab.rotation import build_rotation_signals, run_rotation_walk_forward


def test_rotation_signals_only_select_available_assets_and_exits_unselected():
    idx = pd.date_range("2020-01-01", periods=400, freq="B")
    t = np.arange(len(idx), dtype=float)
    close = pd.DataFrame({
        "SPY": 100 + 0.2 * t,
        "QQQ": 50 + 0.18 * t,
        "IEF": 100 + 0.01 * t,
        "BIL": 100 + 0.001 * t,
    }, index=idx)
    signals = build_rotation_signals(
        close, equity_universe=("QQQ",), defensive_universe=("IEF", "BIL"),
        top_k=1, trend_window=100,
    )
    assert signals["entry"].columns.equals(close.columns)
    assert signals["exit"].columns.equals(close.columns)
    assert signals["entry"].any().any()
    assert not (signals["entry"] & signals["exit"]).any().any()


def test_rotation_walk_forward_requires_long_history():
    idx = pd.date_range("2020-01-01", periods=500, freq="B")
    close = pd.DataFrame({"SPY": np.linspace(100, 150, 500), "QQQ": np.linspace(50, 90, 500)}, index=idx)
    result = run_rotation_walk_forward(close, close, close)
    assert result["status"] == "insufficient_history"

 
def test_candidate_grid_includes_fully_invested_five_asset_portfolio():
    from ai_quant_lab.rotation import _candidate_grid
    candidates = _candidate_grid()
    assert any(candidate["top_k"] == 5 for candidate in candidates)
    assert all(1 <= candidate["top_k"] <= 5 for candidate in candidates)
