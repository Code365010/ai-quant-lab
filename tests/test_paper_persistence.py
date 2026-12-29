import pandas as pd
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