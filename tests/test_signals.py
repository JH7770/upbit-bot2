import pandas as pd

from src.signals import momentum_signal, scalping_signal
from src.utils import MomentumConfig, ScalpingConfig


def make_df(prices, highs=None, lows=None, volumes=None):
    size = len(prices)
    highs = highs or [p * 1.01 for p in prices]
    lows = lows or [p * 0.99 for p in prices]
    volumes = volumes or [100] * size
    timestamps = pd.date_range("2024-01-01", periods=size, freq="T")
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


def test_scalping_buy_signal():
    prices = [100 + i * 0.1 for i in range(40)]
    df = make_df(prices)
    config = ScalpingConfig(ema_fast=5, ema_slow=10, target=0.003)
    signal = scalping_signal(df, config)
    assert signal.action == "buy"
    assert signal.reason == "ema_bull_cross"
    assert signal.target is not None


def test_scalping_sell_signal():
    prices = [105 - i * 0.2 for i in range(40)]
    df = make_df(prices)
    config = ScalpingConfig(ema_fast=5, ema_slow=10, target=0.003)
    signal = scalping_signal(df, config)
    assert signal.action in {"sell", "hold"}


def test_momentum_buy_signal():
    prices = [100] * 25 + [101, 102, 103]
    highs = [p * 1.01 for p in prices]
    volumes = [100] * 25 + [500, 600, 700]
    df = make_df(prices, highs=highs, volumes=volumes)
    config = MomentumConfig(lookback_vol=20, breakout_window=5, tp=0.01, sl=0.003)
    signal = momentum_signal(df, config)
    assert signal.action == "buy"
    assert signal.reason == "volume_breakout"
    assert signal.target is not None
