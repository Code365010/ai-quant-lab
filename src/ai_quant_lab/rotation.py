"""Sector and defensive ETF rotation research candidate."""
from __future__ import annotations

import itertools
import pandas as pd

from ai_quant_lab.backtest import run_strategy_backtest
from ai_quant_lab.strategies import stats


DEFAULT_EQUITY_ETFS = (
    "QQQ", "IWM", "DIA", "XLK", "XLF", "XLV", "XLI", "XLE",
    "XLP", "XLY", "XLU", "XLB", "XLRE", "SMH", "IGV", "IHI",
    "KRE", "XBI", "EFA", "EEM", "VNQ",
)
DEFAULT_DEFENSIVE_ETFS = ("IEF", "GLD", "SHY", "BIL", "TLT", "TIP", "USMV")


def build_rotation_signals(
    close: pd.DataFrame,
    benchmark: str = "SPY",
    equity_universe: tuple[str, ...] = DEFAULT_EQUITY_ETFS,
    defensive_universe: tuple[str, ...] = DEFAULT_DEFENSIVE_ETFS,
    top_k: int = 3,
    weights: tuple[float, float, float] = (0.2, 0.3, 0.5),
    skip_recent: int = 21,
    trend_window: int = 200,
) -> dict[str, pd.DataFrame]:
    """Generate daily close-known ranks; the shared simulator fills next open.

    Momentum uses 3/6/12-month returns ending skip_recent sessions ago.
    Equity exposure requires a positive score and price above its long trend.
    In a weak SPY regime, rank defensive ETFs; BIL is the cash-like fallback.
    """
    if benchmark not in close:
        raise ValueError(f"Benchmark {benchmark} is missing")
    if top_k < 1:
        raise ValueError("top_k must be positive")
    if len(weights) != 3 or sum(weights) <= 0:
        raise ValueError("weights must contain three positive values")
    normalized = tuple(float(w) / sum(weights) for w in weights)
    available_equity = [t for t in equity_universe if t in close.columns and t != benchmark]
    available_defensive = [t for t in defensive_universe if t in close.columns]
    tradable = list(dict.fromkeys(available_equity + available_defensive))
    entries = pd.DataFrame(False, index=close.index, columns=close.columns)
    exits = pd.DataFrame(False, index=close.index, columns=close.columns)
    if not tradable:
        return {"entry": entries, "exit": exits}

    returns = {
        window: close.pct_change(window).shift(skip_recent)
        for window in (63, 126, 252)
    }
    score = (
        normalized[0] * returns[63]
        + normalized[1] * returns[126]
        + normalized[2] * returns[252]
    )
    trend = close.rolling(trend_window, min_periods=trend_window).mean()
    benchmark_risk_on = close[benchmark] > close[benchmark].rolling(
        trend_window, min_periods=trend_window
    ).mean()

    for i, date in enumerate(close.index):
        selected: list[str] = []
        risk_on = bool(benchmark_risk_on.iloc[i]) if pd.notna(benchmark_risk_on.iloc[i]) else False
        if risk_on:
            eligible = [
                t for t in available_equity
                if pd.notna(score.at[date, t])
                and pd.notna(trend.at[date, t])
                and close.at[date, t] > trend.at[date, t]
                and score.at[date, t] > 0
            ]
            selected = sorted(eligible, key=lambda t: score.at[date, t], reverse=True)[:top_k]
        else:
            eligible = [
                t for t in available_defensive
                if pd.notna(score.at[date, t]) and score.at[date, t] > 0
            ]
            selected = sorted(eligible, key=lambda t: score.at[date, t], reverse=True)[:top_k]
            if not selected and "BIL" in available_defensive:
                selected = ["BIL"]

        for ticker in selected:
            entries.at[date, ticker] = True
        for ticker in tradable:
            exits.at[date, ticker] = ticker not in selected

    return {"entry": entries, "exit": exits}


def _candidate_grid() -> list[dict]:
    return [
        {"top_k": k, "weights": weights}
        for k, weights in itertools.product(
            (3, 4, 5),
            ((0.2, 0.3, 0.5), (1 / 3, 1 / 3, 1 / 3), (0.1, 0.2, 0.7)),
        )
    ]


def _score(result: dict) -> float:
    # Training-only selection; modestly penalize drawdown and low activity.
    activity_penalty = 0.25 if result.get("round_trips", 0) < 4 else 0.0
    return (
        result.get("annualized_return", 0.0)
        + 0.05 * result.get("sharpe", 0.0)
        - 0.50 * abs(result.get("max_drawdown", 0.0))
        - activity_penalty
    )


def run_rotation_walk_forward(
    close: pd.DataFrame,
    open_: pd.DataFrame,
    low: pd.DataFrame,
    benchmark: str = "SPY",
    initial_train: int = 1260,
    test_window: int = 126,
) -> dict:
    """Five-year initial training and sequential six-month OOS blocks by default."""
    n = len(close)
    if n < initial_train + 126:
        return {
            "status": "insufficient_history",
            "message": f"Rotation research needs at least {initial_train + 126} aligned sessions; found {n}.",
            "strategies": {},
        }

    candidates = _candidate_grid()
    folds, all_oos, all_spy = [], [], []
    start = initial_train
    while start < n:
        end = min(start + test_window, n)
        train_idx = close.index[:start]
        test_idx = close.index[start:end]
        best = None

        for params in candidates:
            sig = build_rotation_signals(close.loc[train_idx], benchmark=benchmark, **params)
            result = run_strategy_backtest(
                close.loc[train_idx], open_.reindex(train_idx), low.reindex(train_idx),
                sig["entry"], sig["exit"], benchmark=benchmark,
                max_hold_days=126, liquidate_at_end=True,
            )
            score = _score(result)
            if best is None or score > best["score"]:
                best = {"params": params, "score": score, "train": result}

        execution_idx = close.index[start - 1:end]
        # Compute rolling indicators on the full historical series, then slice the
        # held-out dates. All indicators are backward-looking, so this preserves
        # warm-up history without exposing future prices to a test-date signal.
        sig = build_rotation_signals(close, benchmark=benchmark, **best["params"])
        tested = run_strategy_backtest(
            close.loc[execution_idx], open_.reindex(execution_idx), low.reindex(execution_idx),
            sig["entry"], sig["exit"], benchmark=benchmark,
            max_hold_days=126, liquidate_at_end=True,
        )
        all_oos.extend(tested.get("daily_returns", []))
        all_spy.extend(tested.get("benchmark_daily_returns", []))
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
            "average_exposure": round(sum(
                row["market_value"] / row["equity"] if row["equity"] else 0.0
                for row in tested.get("equity_curve", [])
            ) / max(1, len(tested.get("equity_curve", []))), 4),
        })
        start = end

    oos = pd.Series(
        [x["return"] for x in all_oos],
        index=pd.to_datetime([x["date"] for x in all_oos]), dtype=float,
    )
    spy = pd.Series(
        [x["return"] for x in all_spy],
        index=pd.to_datetime([x["date"] for x in all_spy]), dtype=float,
    )
    oos_stats, spy_stats = stats(oos), stats(spy)
    return {
        "status": "complete",
        "method": "expanding five-year initial training; sequential six-month held-out blocks; up to five 20%-weight positions",
        "initial_training_observations": initial_train,
        "test_window_observations": test_window,
        "candidate_count": len(candidates),
        "fold_count": len(folds),
        "folds": folds,
        "out_of_sample": {
            **oos_stats,
            "spy_total_return": spy_stats["total_return"],
            "excess_vs_spy": oos_stats["total_return"] - spy_stats["total_return"],
            "observations": int(len(oos)),
        },
    }
