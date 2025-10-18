"""Utility helpers for configuration, logging, and common operations."""
from __future__ import annotations

import dataclasses
import functools
import json
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, TypeVar

import yaml
from loguru import logger

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover - Python <3.9 fallback
    from backports.zoneinfo import ZoneInfo  # type: ignore


KST = ZoneInfo("Asia/Seoul")
T = TypeVar("T")


def kst_now() -> datetime:
    """Return current time in Asia/Seoul timezone."""
    return datetime.now(tz=KST)


@dataclass
class Fees:
    maker: float
    taker: float

    def __post_init__(self) -> None:
        if self.maker < 0 or self.taker < 0:
            raise ValueError("Fee values must be non-negative")


@dataclass
class PaperConfig:
    initial_cash: float
    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        self.start = ensure_timezone(_parse_datetime(self.start))
        self.end = ensure_timezone(_parse_datetime(self.end))
        if self.end <= self.start:
            raise ValueError("paper.end must be after start")


@dataclass
class RiskConfig:
    max_position_pct: float
    per_trade_pct: float
    stop_loss: float
    take_profit: float
    trailing: float

    def __post_init__(self) -> None:
        if not (0 < self.max_position_pct <= 1):
            raise ValueError("max_position_pct must be between 0 and 1")
        if not (0 < self.per_trade_pct <= 1):
            raise ValueError("per_trade_pct must be between 0 and 1")


@dataclass
class ScalpingConfig:
    ema_fast: int
    ema_slow: int
    target: float

    def __post_init__(self) -> None:
        if self.ema_fast <= 0 or self.ema_slow <= 0:
            raise ValueError("EMA periods must be positive")
        if self.ema_slow <= self.ema_fast:
            raise ValueError("ema_slow must be greater than ema_fast")
        if self.target <= 0:
            raise ValueError("target must be positive")


@dataclass
class MomentumConfig:
    lookback_vol: int
    breakout_window: int
    tp: float
    sl: float

    def __post_init__(self) -> None:
        if self.lookback_vol <= 1 or self.breakout_window <= 1:
            raise ValueError("Momentum windows must be greater than 1")
        if self.tp <= 0 or self.sl <= 0:
            raise ValueError("Momentum tp/sl must be positive")


@dataclass
class Settings:
    markets: List[str]
    timeframe: str
    fees: Fees
    slippage: float
    paper: PaperConfig
    risk: RiskConfig
    scalping: ScalpingConfig
    momentum: MomentumConfig
    mode: str = "paper"
    order_type_preference: str = "maker-first"

    def __post_init__(self) -> None:
        if not self.markets:
            raise ValueError("At least one market must be configured")
        if self.mode not in {"paper", "live"}:
            raise ValueError("mode must be 'paper' or 'live'")
        if self.slippage < 0:
            raise ValueError("slippage must be non-negative")

    def copy(self, update: Dict[str, Any] | None = None) -> "Settings":
        data = {field.name: getattr(self, field.name) for field in dataclasses.fields(Settings)}
        if update:
            data.update(update)
        return Settings(**data)


@dataclass
class Candle:
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


def _parse_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


def load_config(path: str | Path) -> Settings:
    """Load YAML configuration file into a :class:`Settings` model."""
    with Path(path).expanduser().open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh.read())

    return Settings(
        markets=list(data.get("markets", [])),
        timeframe=data.get("timeframe", "1m"),
        fees=Fees(**data.get("fees", {})),
        slippage=float(data.get("slippage", 0.0)),
        paper=PaperConfig(**data.get("paper", {})),
        risk=RiskConfig(**data.get("risk", {})),
        scalping=ScalpingConfig(**data.get("scalping", {})),
        momentum=MomentumConfig(**data.get("momentum", {})),
        mode=data.get("mode", "paper"),
        order_type_preference=data.get("order_type_preference", "maker-first"),
    )


def configure_logging(log_level: str = "INFO") -> None:
    """Configure loguru logger with JSON-formatted lines in KST."""
    logger.remove()

    def _serialize(record: Dict[str, Any]) -> str:
        payload = {
            "time": record["time"].astimezone(KST).isoformat(),
            "level": record["level"].name,
            "message": record["message"],
            "module": record["name"],
            "function": record["function"],
        }
        if record["extra"]:
            payload.update(record["extra"])
        return json.dumps(payload, ensure_ascii=False)

    logger.add(lambda msg: print(msg, flush=True), level=log_level.upper(), format=_serialize)


def retry(
    exceptions: tuple[type[Exception], ...],
    tries: int = 3,
    delay: float = 1.0,
    backoff: float = 2.0,
    jitter: float = 0.0,
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """Simple retry decorator with exponential backoff."""

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            _tries = tries
            _delay = delay
            while _tries > 1:
                try:
                    return func(*args, **kwargs)
                except exceptions as exc:  # pragma: no cover - hit in runtime errors
                    logger.warning("Retryable error: {exc}", exc=str(exc))
                    time.sleep(_delay + jitter)
                    _delay *= backoff
                    _tries -= 1
            return func(*args, **kwargs)

        return wrapper

    return decorator


def chunk(iterable: Iterable[T], size: int) -> Iterable[list[T]]:
    """Yield successive chunks from an iterable."""
    bucket: list[T] = []
    for item in iterable:
        bucket.append(item)
        if len(bucket) == size:
            yield bucket
            bucket = []
    if bucket:
        yield bucket


def ensure_timezone(dt: datetime) -> datetime:
    """Ensure a datetime has the Asia/Seoul timezone."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=KST)
    return dt.astimezone(KST)


__all__ = [
    "Candle",
    "Settings",
    "Fees",
    "PaperConfig",
    "RiskConfig",
    "ScalpingConfig",
    "MomentumConfig",
    "configure_logging",
    "load_config",
    "retry",
    "chunk",
    "ensure_timezone",
    "kst_now",
]
