"""Paper trading broker implementing the exchange interface."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from loguru import logger

from .exchange import ExchangeInterface, Order
from .utils import Settings


@dataclass
class Position:
    symbol: str
    amount: float = 0.0
    avg_price: float = 0.0


@dataclass
class Trade:
    order_id: str
    symbol: str
    side: str
    price: float
    amount: float
    fee: float


class PaperBroker(ExchangeInterface):
    """In-memory simulation of fills for paper trading."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.cash = float(settings.paper.initial_cash)
        self.positions: Dict[str, Position] = {market: Position(market) for market in settings.markets}
        self.trades: List[Trade] = []
        self._order_seq = 0
        self.last_price: Dict[str, float] = {market: 0.0 for market in settings.markets}

    def _next_order_id(self) -> str:
        self._order_seq += 1
        return f"paper-{self._order_seq}"

    def fetch_ohlcv(self, symbol: str, timeframe: str, limit: int = 200) -> List[List[Any]]:  # pragma: no cover - delegated to tests
        raise NotImplementedError("PaperBroker does not provide market data; supply externally")

    def fetch_ticker(self, symbol: str) -> Dict[str, Any]:
        return {
            "symbol": symbol,
            "last": self.last_price.get(symbol, 0.0),
        }

    def fetch_balance(self) -> Dict[str, Any]:
        total_positions_value = sum(pos.amount * pos.avg_price for pos in self.positions.values())
        return {
            "total": self.cash + total_positions_value,
            "cash": self.cash,
            "positions": {symbol: pos.__dict__ for symbol, pos in self.positions.items()},
        }

    def _apply_fee(self, price: float, amount: float) -> float:
        return price * amount * self.settings.fees.taker

    def create_order(
        self,
        symbol: str,
        type: str,
        side: str,
        amount: float,
        price: Optional[float] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Order:
        if type not in {"limit", "market"}:
            raise ValueError("Unsupported order type for PaperBroker")
        if price is None and type == "limit":
            raise ValueError("Limit orders require a price")

        base_price = price if price is not None else self.last_price.get(symbol, 0.0)
        if base_price == 0:
            raise ValueError("Price reference required for paper order execution")
        fill_price = float(base_price)
        if type == "market":
            slippage = self.settings.slippage
            if side == "buy":
                fill_price *= (1 + slippage)
            else:
                fill_price *= (1 - slippage)

        cost = fill_price * amount
        fee = self._apply_fee(fill_price, amount)
        order_id = self._next_order_id()

        position = self.positions.setdefault(symbol, Position(symbol))
        if side == "buy":
            if cost + fee > self.cash + 1e-8:
                raise ValueError("Insufficient cash for paper trade")
            new_amount = position.amount + amount
            position.avg_price = (
                (position.avg_price * position.amount + fill_price * amount) / new_amount if new_amount else fill_price
            )
            position.amount = new_amount
            self.cash -= cost + fee
        else:
            if amount > position.amount + 1e-8:
                raise ValueError("Cannot sell more than current position")
            position.amount -= amount
            realized = (fill_price * amount) - fee
            self.cash += realized
            if position.amount == 0:
                position.avg_price = 0.0

        self.last_price[symbol] = fill_price
        self.trades.append(Trade(order_id, symbol, side, fill_price, amount, fee))

        logger.info(
            "Paper trade executed",
            order_id=order_id,
            symbol=symbol,
            side=side,
            price=fill_price,
            amount=amount,
            fee=fee,
        )

        return Order(order_id, symbol, side, type, fill_price, amount, "closed")

    def cancel_order(self, order_id: str, symbol: str) -> None:
        logger.warning("No pending orders to cancel in PaperBroker", order_id=order_id, symbol=symbol)


__all__ = ["PaperBroker", "Position", "Trade"]
