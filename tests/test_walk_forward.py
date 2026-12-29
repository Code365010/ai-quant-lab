import numpy as np
import pandas as pd

from ai_quant_lab.strategies import stats
from ai_quant_lab.walk_forward import run_walk_forward


def test_stats_counts_first_day_loss_in_max_drawdown():
    result = stats(pd.Series([-0.10, 0.05]))
    assert abs(result["max_drawdown"] + 0.10) < 1e-12


def test_walk_forward_selects_on_training_and_reports_held_out_block():
    idx = pd.date_range("2025-01-02", periods=300, freq="B")
    t = np.arange(len(idx), dtype=float)
    close = pd.DataFrame(
        {
            "SPY": 100 + 0.12 * t,
            "XYZ": 50 + 0.09 * t + 1.5 * np.sin(t / 8),
        },
        index=idx,
    )
    open_ = close * 0.999
    low = close * 0.995

    result = run_walk_forward(
        close, open_, low, initial_train=260, test_window=40
    )

    assert result["status"] == "complete"
    assert result["initial_training_observations"] == 260
    assert result["strategies"]["momentum"]["fold_count"] == 1
    assert result["strategies"]["mean_reversion"]["fold_count"] == 1
    assert result["strategies"]["momentum"]["out_of_sample"]["observations"] == 40
    fold = result["strategies"]["momentum"]["folds"][0]
    assert fold["train_end"] < fold["test_start"]
    assert fold["selected_parameters"]
