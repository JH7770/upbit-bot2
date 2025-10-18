"""Simple backtesting engine for strategies."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import List

import pandas as pd

from .paperbroker import PaperBroker
from .risk import RiskManager
from .strategy import StrategyEngine
from .utils import Settings, configure_logging, load_config
from . import metrics


@dataclass
class BacktestResult:
    equity_curve: List[float]
    trades: pd.DataFrame
    summary: pd.DataFrame


class Backtester:
    def __init__(self, settings: Settings, strategy: str, data: pd.DataFrame, symbol: str) -> None:
        self.settings = settings
        self.strategy = strategy
        self.data = data
        self.symbol = symbol
        self.broker = PaperBroker(settings)
        self.risk = RiskManager(settings.risk)
        self.engine = StrategyEngine(settings, self.broker, self.risk)

    def run(self) -> BacktestResult:
        equity_curve: List[float] = []
        for idx in range(len(self.data)):
            window = self.data.iloc[: idx + 1]
            price = float(window["close"].iloc[-1])
            self.broker.last_price[self.symbol] = price
            if idx < max(self.settings.scalping.ema_slow, self.settings.momentum.lookback_vol):
                equity_curve.append(self.broker.fetch_balance()["total"])
                continue
            self.engine.step(self.symbol, window, self.strategy)
            balance = self.broker.fetch_balance()
            equity_curve.append(balance["total"])

        trades_df = pd.DataFrame([trade.__dict__ for trade in self.broker.trades]) if self.broker.trades else pd.DataFrame()
        summary = metrics.performance_summary(equity_curve, trades_df)
        return BacktestResult(equity_curve, trades_df, summary)


def load_data(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    required = {"timestamp", "open", "high", "low", "close", "volume"}
    if not required.issubset(df.columns):
        missing = required - set(df.columns)
        raise ValueError(f"Missing columns in data file: {missing}")
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").reset_index(drop=True)
    return df


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run backtest for selected strategy")
    parser.add_argument("--config", required=True, help="Path to settings YAML file")
    parser.add_argument("--data", required=True, help="CSV OHLCV file")
    parser.add_argument("--symbol", default="KRW-BTC", help="Market symbol")
    parser.add_argument("--strategy", choices=["scalping", "momentum"], required=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    configure_logging()
    settings = load_config(args.config)
    data = load_data(Path(args.data))
    backtester = Backtester(settings, args.strategy, data, args.symbol)
    result = backtester.run()
    print("Backtest completed. Summary:")
    print(result.summary.to_markdown(index=False))
    if not result.trades.empty:
        trades_path = Path("data") / f"trades_{args.strategy}.csv"
        trades_path.parent.mkdir(exist_ok=True)
        result.trades.to_csv(trades_path, index=False)
        print(f"Trades saved to {trades_path}")


if __name__ == "__main__":  # pragma: no cover
    main()
