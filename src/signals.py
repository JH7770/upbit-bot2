"""Trading signal generation for scalping and momentum strategies."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import pandas as pd

from .utils import MomentumConfig, ScalpingConfig


@dataclass
class Signal:
    action: str  # "buy", "sell", or "hold"
    reason: str
    confidence: float
    target: Optional[float] = None


def _ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def scalping_signal(data: pd.DataFrame, config: ScalpingConfig) -> Signal:
    if len(data) < config.ema_slow + 1:
        return Signal("hold", "insufficient_data", 0.0, None)

    closes = data["close"]
    ema_fast = _ema(closes, config.ema_fast)
    ema_slow = _ema(closes, config.ema_slow)

    fast_now, fast_prev = ema_fast.iloc[-1], ema_fast.iloc[-2]
    slow_now, slow_prev = ema_slow.iloc[-1], ema_slow.iloc[-2]

    price = closes.iloc[-1]
    recent_high = data["high"].tail(config.ema_fast).max()
    potential = (recent_high - price) / price if price else 0.0

    if fast_now > slow_now and potential >= config.target:
        confidence = min(1.0, float((fast_now - slow_now) / price * 100))
        return Signal("buy", "ema_bull_cross", confidence, target=price * (1 + config.target))

    if fast_now < slow_now and fast_prev >= slow_prev:
        confidence = min(1.0, float((slow_now - fast_now) / price * 100))
        return Signal("sell", "ema_bear_cross", confidence, target=None)

    return Signal("hold", "no_setup", 0.0, None)


def momentum_signal(data: pd.DataFrame, config: MomentumConfig) -> Signal:
    if len(data) < max(config.lookback_vol, config.breakout_window) + 1:
        return Signal("hold", "insufficient_data", 0.0, None)

    volume = data["volume"]
    close = data["close"]
    high = data["high"]

    avg_volume_series = volume.rolling(window=config.lookback_vol).mean()
    avg_volume = avg_volume_series.iloc[-2] if avg_volume_series.iloc[-2] is not None else volume.tail(config.lookback_vol).mean()
    current_volume = volume.iloc[-1]
    prior_window = close.tail(config.breakout_window + 1)[:-1]
    breakout_level = prior_window.max()
    price = close.iloc[-1]

    if avg_volume and current_volume >= avg_volume * 1.5 and price >= breakout_level:
        momentum_strength = (price - breakout_level) / breakout_level if breakout_level else 0.0
        confidence = float(min(1.0, momentum_strength * 5))
        target = price * (1 + config.tp)
        return Signal("buy", "volume_breakout", confidence, target=target)

    recent_low = data["low"].tail(config.breakout_window).min()
    if price < recent_low:
        drop_strength = (recent_low - price) / recent_low if recent_low else 0.0
        confidence = float(min(1.0, abs(drop_strength) * 5))
        return Signal("sell", "breakdown", confidence, target=None)

    return Signal("hold", "no_setup", 0.0, None)


__all__ = ["Signal", "scalping_signal", "momentum_signal"]
