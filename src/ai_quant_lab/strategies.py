import numpy as np
import pandas as pd


def rsi(close: pd.Series, period: int = 2) -> pd.Series:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
    down = (-d.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
    rs = up / down.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def build_signals(
    close: pd.DataFrame,
    benchmark: str = "SPY",
    momentum_trend: int = 50,
    momentum_lookback: int = 20,
    momentum_relative: bool = True,
    momentum_regime_filter: bool = False,
    mean_reversion_trend: int = 200,
    bollinger_window: int = 20,
    bollinger_std: float = 2.0,
    rsi_period: int = 2,
    rsi_threshold: float = 10.0,
    mean_reversion_exit_window: int = 5,
):
    """Build close-of-day signals; the simulator fills them no earlier than next open."""
    returns = close.pct_change(momentum_lookback)
    benchmark_return = returns[benchmark] if benchmark in returns else returns.mean(axis=1)
    trend = close.rolling(momentum_trend).mean()
    momentum = close.gt(trend) & returns.gt(0)
    if momentum_relative:
        momentum &= returns.gt(benchmark_return, axis=0)
    if momentum_regime_filter and benchmark in close:
        regime = close[benchmark].gt(close[benchmark].rolling(200).mean())
        momentum = momentum.mul(regime, axis=0).fillna(False)

    mr_mid = close.rolling(bollinger_window).mean()
    mr_lower = mr_mid - bollinger_std * close.rolling(bollinger_window).std()
    rsi_values = close.apply(rsi, period=rsi_period)
    mean_reversion = (
        close.lt(mr_lower)
        & rsi_values.lt(rsi_threshold)
        & close.gt(close.rolling(mean_reversion_trend).mean())
    )
    return {
        "momentum": momentum.fillna(False),
        "mean_reversion": mean_reversion.fillna(False),
        "momentum_exit": close.lt(trend).fillna(False),
        "mean_reversion_exit": close.gt(close.rolling(mean_reversion_exit_window).mean()).fillna(False),
    }


def stats(returns: pd.Series):
    r = returns.dropna()
    if r.empty:
        return {
            "total_return": 0.0, "annualized_return": 0.0,
            "volatility": 0.0, "sharpe": 0.0, "max_drawdown": 0.0,
        }
    equity = (1 + r).cumprod()
    years = len(r) / 252
    volatility = float(r.std() * np.sqrt(252)) if len(r) > 1 else 0.0
    # Include starting capital in the high-water mark, so a first-day loss counts.
    equity_with_start = pd.concat([pd.Series([1.0]), equity.reset_index(drop=True)], ignore_index=True)
    drawdown = equity_with_start / equity_with_start.cummax() - 1
    return {
        "total_return": float(equity.iloc[-1] - 1),
        "annualized_return": float(equity.iloc[-1] ** (1 / years) - 1) if equity.iloc[-1] > 0 else -1.0,
        "volatility": volatility,
        "sharpe": float(r.mean() / r.std() * np.sqrt(252)) if len(r) > 1 and r.std() > 0 else 0.0,
        "max_drawdown": float(drawdown.min()),
    }
