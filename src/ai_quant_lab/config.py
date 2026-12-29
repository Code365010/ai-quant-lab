from dataclasses import dataclass

@dataclass(frozen=True)
class BacktestConfig:
    initial_cash: float = 100_000
    commission_bps: float = 1
    slippage_bps: float = 5
    max_positions: int = 5
    max_position_weight: float = 0.20
    momentum_max_hold: int = 20
    mean_reversion_max_hold: int = 5
    benchmark: str = "SPY"
