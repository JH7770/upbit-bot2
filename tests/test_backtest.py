import pandas as pd

from src.backtest import Backtester
from src.utils import load_config


def generate_data():
    timestamps = pd.date_range("2024-01-01", periods=80, freq="T")
    prices = []
    for i in range(80):
        if i < 40:
            price = 100 + i * 0.2
        elif i < 60:
            price = 108 - (i - 40) * 0.1
        else:
            price = 106 - (i - 60) * 0.4
        prices.append(price)
    highs = [p * 1.01 for p in prices]
    lows = [p * 0.99 for p in prices]
    volumes = [1000 + i * 10 for i in range(80)]
    return pd.DataFrame(
        {
            "timestamp": timestamps,
            "open": prices,
            "high": highs,
            "low": lows,
            "close": prices,
            "volume": volumes,
        }
    )


def test_backtester_runs(tmp_path):
    config_path = "config/settings.yaml"
    settings = load_config(config_path)
    data = generate_data()
    backtester = Backtester(settings, "scalping", data, "KRW-BTC")
    result = backtester.run()
    assert len(result.equity_curve) == len(data)
    if not result.trades.empty:
        assert {"order_id", "symbol", "side", "price", "amount", "fee"}.issubset(result.trades.columns)
    assert not result.summary.empty
    assert "metric" in result.summary.columns
