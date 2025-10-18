"""Strategy orchestration tying together signals and risk management."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

import pandas as pd
from loguru import logger

from .exchange import ExchangeInterface, Order
from .risk import RiskManager
from .signals import Signal, momentum_signal, scalping_signal
from .utils import Settings


@dataclass
class Position:
    symbol: str
    size: float
    entry_price: float


class StrategyEngine:
    def __init__(self, settings: Settings, exchange: ExchangeInterface, risk: RiskManager) -> None:
        self.settings = settings
        self.exchange = exchange
        self.risk = risk
        self.positions: Dict[str, Position] = {}

    def _determine_signal(self, strategy: str, candles: pd.DataFrame) -> Signal:
        if strategy == "scalping":
            return scalping_signal(candles, self.settings.scalping)
        if strategy == "momentum":
            return momentum_signal(candles, self.settings.momentum)
        raise ValueError(f"Unsupported strategy: {strategy}")

    def _equity(self) -> float:
        balance = self.exchange.fetch_balance()
        return float(balance.get("total", balance.get("cash", 0.0)))

    def step(self, symbol: str, candles: pd.DataFrame, strategy: str) -> Optional[Order]:
        signal = self._determine_signal(strategy, candles)
        latest_price = float(candles["close"].iloc[-1])
        self.risk.update_trailing(symbol, latest_price)

        existing = self.positions.get(symbol)
        exit_reason = self.risk.evaluate_exit(symbol, latest_price)
        if exit_reason and existing:
            logger.info("Risk exit triggered", symbol=symbol, reason=exit_reason)
            return self._close_position(symbol, latest_price)

        if signal.action == "sell" and existing:
            logger.info("Signal exit", symbol=symbol, reason=signal.reason)
            return self._close_position(symbol, latest_price)

        if signal.action == "buy" and signal.confidence > 0 and not existing:
            equity = self._equity()
            max_size = self.risk.max_order_size(equity, latest_price)
            if max_size <= 0:
                logger.debug("No buying power available", symbol=symbol)
                return None
            order_value = max_size * latest_price
            if not self.risk.can_add_position(symbol, equity, 0.0, order_value):
                logger.debug("Max position exceeded", symbol=symbol)
                return None
            order_type = "limit" if self.settings.order_type_preference == "maker-first" else "market"
            order = self.exchange.create_order(symbol, order_type, "buy", max_size, price=latest_price)
            self.positions[symbol] = Position(symbol, max_size, order.price)
            self.risk.register_entry(symbol, order.price, max_size)
            logger.info(
                "Entered position",
                symbol=symbol,
                size=max_size,
                price=order.price,
                strategy=strategy,
                reason=signal.reason,
            )
            return order

        return None

    def _close_position(self, symbol: str, price: float) -> Optional[Order]:
        position = self.positions.get(symbol)
        if not position:
            return None
        order_type = "limit" if self.settings.order_type_preference == "maker-first" else "market"
        order = self.exchange.create_order(symbol, order_type, "sell", position.size, price=price)
        logger.info("Closed position", symbol=symbol, size=position.size, price=order.price)
        del self.positions[symbol]
        self.risk.close_position(symbol)
        return order


__all__ = ["StrategyEngine", "Position"]
