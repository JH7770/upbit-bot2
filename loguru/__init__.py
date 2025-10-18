"""Minimal loguru compatible stub."""
from __future__ import annotations


class _Logger:
    def __init__(self) -> None:
        self._level = "INFO"

    def add(self, sink, level: str = "INFO", format=None):  # noqa: D401
        self._sink = sink
        self._level = level

    def remove(self):
        pass

    def _log(self, level: str, message: str, **kwargs):
        text = f"[{level}] {message}"
        if kwargs:
            extras = " ".join(f"{k}={v}" for k, v in kwargs.items())
            text += f" {extras}"
        print(text)

    def debug(self, message: str, **kwargs):
        self._log("DEBUG", message, **kwargs)

    def info(self, message: str, **kwargs):
        self._log("INFO", message, **kwargs)

    def warning(self, message: str, **kwargs):
        self._log("WARNING", message, **kwargs)

    def error(self, message: str, **kwargs):
        self._log("ERROR", message, **kwargs)


logger = _Logger()

__all__ = ["logger"]
