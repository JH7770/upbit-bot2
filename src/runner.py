"""Real-time execution runner."""
from __future__ import annotations

import argparse
import sys
import time

import pandas as pd
from loguru import logger

from .exchange import ExchangeFactory, UpbitExchange
from .paperbroker import PaperBroker
from .risk import RiskManager
from .strategy import StrategyEngine
from .utils import configure_logging, load_config


POLL_INTERVALS = {
    "1m": 5,
    "3m": 5,
    "5m": 5,
    "15m": 10,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run strategy loop")
    parser.add_argument("--config", required=True, help="Path to configuration YAML")
    parser.add_argument("--strategy", choices=["scalping", "momentum"], required=True)
    parser.add_argument("--mode", choices=["paper", "live"], default="paper")
    parser.add_argument("--iterations", type=int, default=0, help="Number of polling iterations (0 for infinite)")
    return parser.parse_args()


def ensure_live_confirmation() -> None:
    response = input("Live mode requested. Type 'confirm' to proceed: ").strip().lower()
    if response != "confirm":
        print("Live trading aborted.")
        sys.exit(1)


def fetch_candles(exchange, symbol: str, timeframe: str, limit: int = 200) -> pd.DataFrame:
    candles = exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
    df = pd.DataFrame(candles, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df


def main() -> None:
    args = parse_args()
    configure_logging()
    settings = load_config(args.config)
    if args.mode:
        settings = settings.copy(update={"mode": args.mode})

    if settings.mode == "live":
        ensure_live_confirmation()

    paper_broker = PaperBroker(settings)
    factory = ExchangeFactory(settings, paper_broker)
    exchange = factory.get()
    data_source = exchange
    if isinstance(exchange, PaperBroker):
        try:
            data_source = UpbitExchange(settings)
        except Exception as exc:  # pragma: no cover - runtime environment without ccxt
            logger.warning("Falling back to paper broker for data", error=str(exc))
            data_source = exchange

    risk = RiskManager(settings.risk)
    engine = StrategyEngine(settings, exchange, risk)

    iterations = args.iterations
    interval = POLL_INTERVALS.get(settings.timeframe, 5)
    count = 0
    try:
        while True:
            for symbol in settings.markets:
                candles = fetch_candles(data_source, symbol, settings.timeframe)
                if isinstance(exchange, PaperBroker):
                    exchange.last_price[symbol] = float(candles["close"].iloc[-1])
                engine.step(symbol, candles, args.strategy)
            count += 1
            if iterations and count >= iterations:
                break
            time.sleep(interval)
    except KeyboardInterrupt:  # pragma: no cover
        logger.info("Runner stopped by user")


if __name__ == "__main__":  # pragma: no cover
    main()
