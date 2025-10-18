"""Exchange abstraction wrapping ccxt Upbit client."""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

try:  # pragma: no cover - import guard
    import ccxt  # type: ignore
except Exception:  # pragma: no cover - runtime environment without ccxt
    ccxt = None  # type: ignore

from loguru import logger

from .utils import Settings, ensure_timezone


@dataclass
class Order:
    id: str
    symbol: str
    side: str
    type: str
    price: float
    amount: float
    status: str


class ExchangeInterface:
    """Base interface for exchange-like objects."""

    def fetch_ohlcv(self, symbol: str, timeframe: str, limit: int = 200) -> List[List[Any]]:
        raise NotImplementedError

    def fetch_ticker(self, symbol: str) -> Dict[str, Any]:
        raise NotImplementedError

    def fetch_balance(self) -> Dict[str, Any]:
        raise NotImplementedError

    def create_order(
        self,
        symbol: str,
        type: str,
        side: str,
        amount: float,
        price: Optional[float] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Order:
        raise NotImplementedError

    def cancel_order(self, order_id: str, symbol: str) -> None:
        raise NotImplementedError


class UpbitExchange(ExchangeInterface):
    """Thin wrapper above ccxt to standardise behaviour."""

    def __init__(self, settings: Settings) -> None:
        if ccxt is None:
            raise RuntimeError("ccxt is required for UpbitExchange")

        self.settings = settings
        self.mode = settings.mode
        self._client = ccxt.upbit({
            "apiKey": os.getenv("UPBIT_API_KEY", ""),
            "secret": os.getenv("UPBIT_SECRET", ""),
        })
        self._client.options["createMarketBuyOrderRequiresPrice"] = True

    def fetch_ohlcv(self, symbol: str, timeframe: str, limit: int = 200) -> List[List[Any]]:
        logger.debug("Fetching OHLCV", symbol=symbol, timeframe=timeframe, limit=limit)
        candles = self._client.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
        for candle in candles:
            candle_dt = datetime.fromtimestamp(candle[0] / 1000, tz=timezone.utc)
            candle[0] = ensure_timezone(candle_dt)
        return candles

    def fetch_ticker(self, symbol: str) -> Dict[str, Any]:
        ticker = self._client.fetch_ticker(symbol)
        if ticker.get("timestamp"):
            candle_dt = datetime.fromtimestamp(ticker["timestamp"] / 1000, tz=timezone.utc)
            ticker["datetime"] = ensure_timezone(candle_dt)
        return ticker

    def fetch_balance(self) -> Dict[str, Any]:
        return self._client.fetch_balance()

    def create_order(
        self,
        symbol: str,
        type: str,
        side: str,
        amount: float,
        price: Optional[float] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Order:
        if self.mode != "live":
            raise RuntimeError("Live trading disabled; use PaperBroker for paper trades")
        order = self._client.create_order(symbol, type, side, amount, price, params)
        return Order(
            id=str(order.get("id")),
            symbol=symbol,
            side=side,
            type=type,
            price=float(order.get("price") or price or 0.0),
            amount=float(order.get("amount") or amount),
            status=order.get("status", "open"),
        )

    def cancel_order(self, order_id: str, symbol: str) -> None:
        if self.mode != "live":
            logger.warning("Ignoring cancel_order in non-live mode", order_id=order_id)
            return
        self._client.cancel_order(order_id, symbol)


class ExchangeFactory:
    """Factory that returns paper or live exchange based on configuration."""

    def __init__(self, settings: Settings, paper_broker: ExchangeInterface) -> None:
        self.settings = settings
        self.paper_broker = paper_broker

    def get(self) -> ExchangeInterface:
        if self.settings.mode == "live":
            return UpbitExchange(self.settings)
        return self.paper_broker


__all__ = ["ExchangeInterface", "ExchangeFactory", "UpbitExchange", "Order"]
