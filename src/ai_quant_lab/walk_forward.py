"""Rolling walk-forward parameter selection and out-of-sample evaluation."""
from __future__ import annotations

import pandas as pd

from ai_quant_lab.backtest import run_strategy_backtest
from ai_quant_lab.strategies import build_signals, stats


def _candidates(strategy: str) -> list[dict]:
    if strategy == "momentum":
        return [
            {
                "momentum_trend": trend,
                "momentum_lookback": lookback,
                "momentum_relative": relative,
                "momentum_regime_filter": regime,
            }
            for trend in (50, 100)
            for lookback in (20, 60)
            for relative in (True, False)
            for regime in (False, True)
        ]
    return [
        {
            "mean_reversion_trend": trend,
            "bollinger_std": band,
            "rsi_threshold": threshold,
        }
        for trend in (150, 200)
        for band in (1.8, 2.2)
        for threshold in (5.0, 10.0)
    ]


def _signals(close: pd.DataFrame, strategy: str, params: dict) -> dict:
    return build_signals(close, **params)


def _score(result: dict) -> float:
    # Avoid selecting configurations with almost no completed training trades.
    activity_penalty = 0.50 if int(result.get("round_trips", 0)) < 2 else 0.0
    # Reward return and risk-adjusted quality; penalize deep drawdowns.
    return (
        float(result.get("annualized_return", 0.0))
        + 0.05 * float(result.get("sharpe", 0.0))
        - 0.50 * abs(float(result.get("max_drawdown", 0.0)))
        - activity_penalty
    )


def run_walk_forward(
    close: pd.DataFrame,
    open_: pd.DataFrame,
    low: pd.DataFrame,
    benchmark: str = "SPY",
    initial_train: int | None = None,
    test_window: int = 63,
) -> dict:
    """Expanding-window walk-forward: select parameters on past data, test next block."""
    n = len(close.index)
    if n < 260:
        return {
            "status": "insufficient_history",
            "message": "At least 260 aligned daily observations are required.",
            "strategies": {},
        }

    initial_train = initial_train or max(220, int(n * 0.50))
    if initial_train >= n:
        return {
            "status": "insufficient_history",
            "message": "Not enough observations remain after the initial training window.",
            "strategies": {},
        }

    results = {}
    for strategy, exit_name, max_hold in (
        ("momentum", "momentum_exit", 20),
        ("mean_reversion", "mean_reversion_exit", 5),
    ):
        folds = []
        all_oos = []
        all_benchmark = []
        start = initial_train
        while start < n:
            end = min(start + test_window, n)
            train_idx = close.index[:start]
            test_idx = close.index[start:end]
            best = None

            for params in _candidates(strategy):
                signals = _signals(close, strategy, params)
                train = run_strategy_backtest(
                    close.loc[train_idx],
                    open_.reindex(train_idx),
                    low.reindex(train_idx),
                    signals[strategy].reindex(train_idx),
                    signals[exit_name].reindex(train_idx),
                    benchmark=benchmark,
                    max_hold_days=max_hold,
                    liquidate_at_end=True,
                )
                score = _score(train)
                if best is None or score > best["score"]:
                    best = {"params": params, "score": score, "train": train}

            signals = _signals(close, strategy, best["params"])
            # Include the final training close so its signal can execute at the first test open.
            test_execution_idx = close.index[start - 1:end]
            tested = run_strategy_backtest(
                close.loc[test_execution_idx],
                open_.reindex(test_execution_idx),
                low.reindex(test_execution_idx),
                signals[strategy].reindex(test_execution_idx),
                signals[exit_name].reindex(test_execution_idx),
                benchmark=benchmark,
                max_hold_days=max_hold,
                liquidate_at_end=True,
            )
            all_oos.extend(tested.get("daily_returns", []))
            all_benchmark.extend(tested.get("benchmark_daily_returns", []))
            folds.append({
                "train_start": train_idx[0].date().isoformat(),
                "train_end": train_idx[-1].date().isoformat(),
                "test_start": test_idx[0].date().isoformat(),
                "test_end": test_idx[-1].date().isoformat(),
                "selected_parameters": best["params"],
                "training_score": round(float(best["score"]), 5),
                "training_round_trips": best["train"].get("round_trips", 0),
                "oos_round_trips": tested.get("round_trips", 0),
                "oos_return": tested["total_return"],
                "oos_annualized_return": tested["annualized_return"],
                "oos_sharpe": tested["sharpe"],
                "oos_max_drawdown": tested["max_drawdown"],
                "spy_return": tested["benchmark_total_return"],
                "excess_vs_spy": tested["excess_return"],
                "observations": tested["observations"],
            })
            start = end

        oos_returns = pd.Series(
            [x["return"] for x in all_oos],
            index=pd.to_datetime([x["date"] for x in all_oos]),
            dtype=float,
        )
        spy_returns = pd.Series(
            [x["return"] for x in all_benchmark],
            index=pd.to_datetime([x["date"] for x in all_benchmark]),
            dtype=float,
        )
        oos_stats = stats(oos_returns)
        spy_stats = stats(spy_returns)
        results[strategy] = {
            "folds": folds,
            "fold_count": len(folds),
            "candidate_count": len(_candidates(strategy)),
            "out_of_sample": {
                **oos_stats,
                "spy_total_return": spy_stats["total_return"],
                "excess_vs_spy": oos_stats["total_return"] - spy_stats["total_return"],
                "observations": int(len(oos_returns)),
            },
        }

    return {
        "status": "complete",
        "method": "expanding training window with sequential untouched test blocks",
        "initial_training_observations": initial_train,
        "test_window_observations": test_window,
        "strategies": results,
    }
