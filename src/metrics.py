"""Performance metrics for strategies."""
from __future__ import annotations

import math
from typing import List

import pandas as pd


def max_drawdown(equity: List[float]) -> float:
    peak = equity[0] if equity else 0.0
    max_dd = 0.0
    for value in equity:
        if value > peak:
            peak = value
        drawdown = (value - peak) / peak if peak else 0.0
        if drawdown < max_dd:
            max_dd = drawdown
    return max_dd


def sharpe_ratio(equity: List[float]) -> float:
    if len(equity) < 2:
        return 0.0
    returns = pd.Series(equity).pct_change().dropna()
    if returns.std() == 0:
        return 0.0
    return math.sqrt(1440) * returns.mean() / returns.std()


def win_rate(trades: pd.DataFrame) -> float:
    if trades.empty:
        return 0.0
    if "pnl" not in trades:
        return 0.0
    wins = (trades["pnl"] > 0).sum()
    return wins / len(trades)


def expectancy(trades: pd.DataFrame) -> float:
    if trades.empty or "pnl" not in trades:
        return 0.0
    return trades["pnl"].mean()


def performance_summary(equity: List[float], trades: pd.DataFrame) -> pd.DataFrame:
    if trades is not None and not trades.empty and "side" in trades.columns:
        trades = trades.copy()
        trades["pnl"] = 0.0
        position = None
        sell_indices = []
        pnl_values = []
        for idx, trade in trades.iterrows():
            if trade["side"] == "buy":
                position = trade
            elif trade["side"] == "sell" and position is not None:
                pnl = (trade["price"] - position["price"]) * min(trade["amount"], position["amount"])
                pnl_values.append(pnl)
                sell_indices.append(idx)
                position = None
        for idx, pnl in zip(sell_indices, pnl_values):
            trades.at[idx, "pnl"] = pnl
    else:
        trades = pd.DataFrame(columns=["pnl"])

    summary = pd.DataFrame(
        [
            {
                "metric": "final_equity",
                "value": equity[-1] if equity else 0.0,
            },
            {
                "metric": "return_pct",
                "value": ((equity[-1] / equity[0]) - 1) * 100 if len(equity) > 1 else 0.0,
            },
            {
                "metric": "max_drawdown_pct",
                "value": max_drawdown(equity) * 100,
            },
            {
                "metric": "win_rate",
                "value": win_rate(trades) * 100,
            },
            {
                "metric": "expectancy",
                "value": expectancy(trades),
            },
            {
                "metric": "sharpe",
                "value": sharpe_ratio(equity),
            },
        ]
    )
    return summary


__all__ = [
    "performance_summary",
    "max_drawdown",
    "sharpe_ratio",
    "win_rate",
    "expectancy",
]
