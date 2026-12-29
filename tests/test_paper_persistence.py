import pandas as pd
from pathlib import Path
from ai_quant_lab.paper import load_state, process_latest_session

def test_persistent_state_processes_each_session_once(tmp_path):
    idx = pd.date_range("2025-02-03", periods=3, freq="B")
    close = pd.DataFrame({"SPY": [100.0, 101.0, 102.0], "XYZ": [50.0, 51.0, 52.0]}, index=idx)
    op = close.copy()
    low = close.copy()
    false = pd.DataFrame(False, index=idx, columns=close.columns)
    entry = false.copy()
    entry.loc[idx[0], "XYZ"] = True
    signals = {"momentum": entry, "mean_reversion": false, "momentum_exit": false, "mean_reversion_exit": false}
    path = tmp_path / "paper_state.json"
    state = load_state(path)
    state = process_latest_session(state, close.iloc[:2], op.iloc[:2], low.iloc[:2], {k: v.iloc[:2] for k, v in signals.items()})
    assert state["last_processed_date"] == idx[1].date().isoformat()
    assert len(state["trades"]) == 1
    same = process_latest_session(state, close.iloc[:2], op.iloc[:2], low.iloc[:2], {k: v.iloc[:2] for k, v in signals.items()})
    assert len(same["trades"]) == 1
    next_state = process_latest_session(same, close, op, low, signals)
    assert next_state["last_processed_date"] == idx[2].date().isoformat()
    assert len(next_state["trades"]) == 1
    assert next_state["snapshot"]["open_positions"] == 1

def test_saved_state_round_trip_prevents_duplicate_session(tmp_path):
    from ai_quant_lab.paper import save_state

    idx = pd.date_range("2025-03-03", periods=2, freq="B")
    close = pd.DataFrame({"SPY": [100.0, 101.0], "XYZ": [50.0, 51.0]}, index=idx)
    false = pd.DataFrame(False, index=idx, columns=close.columns)
    entry = false.copy()
    entry.loc[idx[0], "XYZ"] = True
    signals = {"momentum": entry, "mean_reversion": false,
               "momentum_exit": false, "mean_reversion_exit": false}
    path = tmp_path / "paper_state.json"
    state = load_state(path)
    state = process_latest_session(state, close, close, close, signals)
    save_state(path, state)

    restored = load_state(path)
    before = len(restored["trades"])
    repeated = process_latest_session(restored, close, close, close, signals)
    assert len(repeated["trades"]) == before
    assert repeated["last_processed_date"] == idx[-1].date().isoformat()


def test_risk_sizing_slippage_and_benchmark_metrics():
    idx = pd.date_range("2025-04-01", periods=2, freq="B")
    close = pd.DataFrame({"SPY": [100.0, 101.0], "XYZ": [50.0, 52.0]}, index=idx)
    op = pd.DataFrame({"SPY": [100.0, 101.0], "XYZ": [50.0, 50.0]}, index=idx)
    low = op.copy()
    false = pd.DataFrame(False, index=idx, columns=close.columns)
    entry = false.copy()
    entry.loc[idx[0], "XYZ"] = True
    signals = {"momentum": entry, "mean_reversion": false,
               "momentum_exit": false, "mean_reversion_exit": false}

    state = load_state(Path("/nonexistent/ai_quant_lab_test_state.json"))
    result = process_latest_session(state, close, op, low, signals)
    buy = result["trades"][0]
    assert buy["price"] > buy["reference_price"]  # buy-side slippage
    assert buy["risk_budget"] == 50.0  # 0.5% of $10,000
    assert result["snapshot"]["risk_metrics"]["risk_per_trade"] == 0.005
    assert result["snapshot"]["benchmark_return"] == 0.0
    assert result["snapshot"]["risk_metrics"]["gross_exposure_pct"] < 0.20
