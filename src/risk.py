"""Risk management utilities."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional

from .utils import RiskConfig


@dataclass
class PositionState:
    symbol: str
    entry_price: float
    size: float
    highest_price: float = field(default=0.0)


class RiskManager:
    def __init__(self, config: RiskConfig) -> None:
        self.config = config
        self.trailing: Dict[str, PositionState] = {}

    def max_order_size(self, equity: float, price: float) -> float:
        cash_budget = equity * self.config.per_trade_pct
        return max(0.0, cash_budget / price if price else 0.0)

    def can_add_position(self, symbol: str, equity: float, existing_value: float, additional_value: float) -> bool:
        return (existing_value + additional_value) <= equity * self.config.max_position_pct

    def register_entry(self, symbol: str, price: float, size: float) -> None:
        self.trailing[symbol] = PositionState(symbol, price, size, highest_price=price)

    def update_trailing(self, symbol: str, price: float) -> None:
        if symbol in self.trailing:
            state = self.trailing[symbol]
            if price > state.highest_price:
                state.highest_price = price

    def evaluate_exit(self, symbol: str, price: float) -> Optional[str]:
        state = self.trailing.get(symbol)
        if not state or state.size == 0:
            return None

        change = (price - state.entry_price) / state.entry_price
        if change <= self.config.stop_loss:
            return "stop_loss"
        if change >= self.config.take_profit:
            return "take_profit"

        drawdown = (price - state.highest_price) / state.highest_price if state.highest_price else 0.0
        if drawdown <= -self.config.trailing:
            return "trailing_stop"
        return None

    def close_position(self, symbol: str) -> None:
        if symbol in self.trailing:
            del self.trailing[symbol]


__all__ = ["RiskManager", "PositionState"]
