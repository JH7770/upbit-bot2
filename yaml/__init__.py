"""Minimal YAML parser for configuration files."""
from __future__ import annotations

import ast
from typing import Any, Dict, List, Tuple


def _parse_value(raw: str) -> Any:
    value = raw.strip()
    if value in {"null", "None"}:
        return None
    if value.lower() in {"true", "false"}:
        return value.lower() == "true"
    try:
        return ast.literal_eval(value)
    except Exception:
        return value


def safe_load(text: str) -> Dict[str, Any]:
    lines = [line.rstrip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]
    root: Dict[str, Any] = {}
    stack: List[Tuple[int, Dict[str, Any]]] = [(-1, root)]
    for line in lines:
        indent = len(line) - len(line.lstrip(" "))
        key, _, rest = line.strip().partition(":")
        value = rest.strip()
        while stack and indent <= stack[-1][0]:
            stack.pop()
        container = stack[-1][1] if stack else root
        if not value:
            new_map: Dict[str, Any] = {}
            container[key] = new_map
            stack.append((indent, new_map))
        else:
            container[key] = _parse_value(value)
    return root


__all__ = ["safe_load"]
