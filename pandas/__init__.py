"""Lightweight pandas compatibility layer for testing."""
from __future__ import annotations

import csv
import math
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, Iterator, List, Sequence


class _Series:
    def __init__(self, data: Iterable[Any]):
        self.data = list(data)

    def __len__(self) -> int:
        return len(self.data)

    def __iter__(self):
        return iter(self.data)

    def __getitem__(self, item):
        if isinstance(item, slice):
            return _Series(self.data[item])
        return self.data[item]

    @property
    def iloc(self):
        return _SeriesIndexer(self)

    def ewm(self, span: int, adjust: bool = False):
        return _EWM(self, span)

    def rolling(self, window: int):
        return _Rolling(self, window)

    def tail(self, n: int):
        if n <= 0:
            return _Series([])
        return _Series(self.data[-n:])

    def max(self):
        valid = [x for x in self.data if x is not None]
        return max(valid) if valid else None

    def min(self):
        valid = [x for x in self.data if x is not None]
        return min(valid) if valid else None

    def mean(self) -> float:
        valid = [x for x in self.data if x is not None]
        return sum(valid) / len(valid) if valid else 0.0

    def std(self) -> float:
        valid = [x for x in self.data if x is not None]
        if len(valid) < 2:
            return 0.0
        mu = sum(valid) / len(valid)
        variance = sum((x - mu) ** 2 for x in valid) / len(valid)
        return math.sqrt(variance)

    def dropna(self):
        return _Series([x for x in self.data if x is not None])

    def pct_change(self):
        result = [None]
        for prev, current in zip(self.data[:-1], self.data[1:]):
            if prev in (None, 0):
                result.append(None)
            else:
                result.append((current - prev) / prev)
        return _Series(result)

    def sum(self) -> float:
        valid = [x for x in self.data if x is not None]
        return sum(valid)

    def __gt__(self, other: Any) -> "_Series":
        return _Series([(x > other) if x is not None else None for x in self.data])


class _SeriesIndexer:
    def __init__(self, series: _Series) -> None:
        self.series = series

    def __getitem__(self, item):
        if isinstance(item, slice):
            return _Series(self.series.data[item])
        return self.series.data[item]


class _Rolling:
    def __init__(self, series: _Series, window: int) -> None:
        self.series = series
        self.window = window

    def mean(self) -> _Series:
        return self._aggregate(sum, divisor=True)

    def max(self) -> _Series:
        return self._aggregate(max)

    def min(self) -> _Series:
        return self._aggregate(min)

    def _aggregate(self, func, divisor: bool = False) -> _Series:
        values: List[Any] = []
        for idx in range(len(self.series.data)):
            window_data = self.series.data[max(0, idx + 1 - self.window) : idx + 1]
            if len(window_data) < self.window:
                values.append(None)
                continue
            if divisor:
                values.append(func(window_data) / self.window)
            else:
                values.append(func(window_data))
        return _Series(values)


class _EWM:
    def __init__(self, series: _Series, span: int) -> None:
        self.series = series
        self.span = span

    def mean(self) -> _Series:
        alpha = 2 / (self.span + 1)
        values: List[float] = []
        prev = None
        for value in self.series.data:
            if value is None:
                values.append(prev)
                continue
            prev = value if prev is None else (alpha * value + (1 - alpha) * prev)
            values.append(prev)
        return _Series(values)


class _DataFrame:
    def __init__(self, data: Any = None, columns: Sequence[str] | None = None):
        if data is None:
            self._data: Dict[str, List[Any]] = {col: [] for col in columns or []}
        elif isinstance(data, dict):
            self._data = {k: list(v) for k, v in data.items()}
        elif isinstance(data, list):
            if data and isinstance(data[0], dict):
                cols = columns or list({key for row in data for key in row.keys()})
                self._data = {col: [row.get(col) for row in data] for col in cols}
            else:
                raise TypeError("Unsupported data for DataFrame")
        else:
            raise TypeError("Unsupported data for DataFrame")

    def __len__(self) -> int:
        if not self._data:
            return 0
        first_key = next(iter(self._data))
        return len(self._data[first_key])

    def __getitem__(self, item: str) -> _Series:
        return _Series(self._data[item])

    def __contains__(self, item: str) -> bool:
        return item in self._data

    def __iter__(self):
        return iter(self._data)

    def __setitem__(self, key: str, value: Any) -> None:
        if isinstance(value, (list, tuple, _Series)):
            self._data[key] = list(value)
        else:
            length = len(self)
            self._data[key] = [value] * length

    @property
    def columns(self) -> List[str]:
        return list(self._data.keys())

    def tail(self, n: int) -> "_DataFrame":
        new_data = {col: values[-n:] for col, values in self._data.items()}
        return _DataFrame(new_data)

    @property
    def iloc(self):
        return _FrameIndexer(self)

    @property
    def at(self):
        return _AtIndexer(self)

    def copy(self) -> "_DataFrame":
        return _DataFrame({col: list(values) for col, values in self._data.items()})

    def iterrows(self) -> Iterator[tuple[int, Dict[str, Any]]]:
        for idx in range(len(self)):
            yield idx, {col: values[idx] for col, values in self._data.items()}

    @property
    def empty(self) -> bool:
        return len(self) == 0

    def to_csv(self, path, index: bool = False) -> None:
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(self.columns)
            for row in zip(*self._data.values()):
                writer.writerow(row)

    def sort_values(self, column: str) -> "_DataFrame":
        paired = list(zip(*([self._data[column]] + [self._data[col] for col in self._data if col != column])))
        paired.sort(key=lambda row: row[0])
        sorted_data: Dict[str, List[Any]] = {column: [row[0] for row in paired]}
        other_cols = [col for col in self._data if col != column]
        for idx, col in enumerate(other_cols, start=1):
            sorted_data[col] = [row[idx] for row in paired]
        return _DataFrame(sorted_data)

    def reset_index(self, drop: bool = False) -> "_DataFrame":
        return self.copy()

    def to_markdown(self, index: bool = False) -> str:
        headers = " | ".join(self.columns)
        rows = [" | ".join(str(value) for value in row) for row in zip(*self._data.values())]
        return "\n".join([headers] + rows)


class _FrameIndexer:
    def __init__(self, frame: _DataFrame) -> None:
        self.frame = frame

    def __getitem__(self, item):
        if isinstance(item, slice):
            new_data = {col: values[item] for col, values in self.frame._data.items()}
            return _DataFrame(new_data)
        if isinstance(item, int):
            return {col: values[item] for col, values in self.frame._data.items()}
        raise TypeError("Unsupported indexer")


class _AtIndexer:
    def __init__(self, frame: _DataFrame) -> None:
        self.frame = frame

    def __getitem__(self, key):
        idx, column = key
        return self.frame._data[column][idx]

    def __setitem__(self, key, value):
        idx, column = key
        if column not in self.frame._data:
            self.frame._data[column] = [None] * len(self.frame)
        self.frame._data[column][idx] = value


def DataFrame(data=None, columns=None):
    return _DataFrame(data, columns)


def Series(data=None):
    return _Series([] if data is None else data)


def read_csv(path):
    with open(path, "r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        data = [row for row in reader]
    return _DataFrame(data)


def to_datetime(values):
    if isinstance(values, _Series):
        values = values.data
    return [datetime.fromisoformat(str(v)) for v in values]


def date_range(start: str, periods: int, freq: str):
    if freq in {"T", "1T"}:
        delta = timedelta(minutes=1)
    elif freq == "H":
        delta = timedelta(hours=1)
    else:
        delta = timedelta(minutes=1)
    start_dt = datetime.fromisoformat(start)
    return [start_dt + i * delta for i in range(periods)]


__all__ = ["DataFrame", "Series", "read_csv", "to_datetime", "date_range"]
