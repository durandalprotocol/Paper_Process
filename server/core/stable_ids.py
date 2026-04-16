from __future__ import annotations

from typing import Any
from uuid import NAMESPACE_URL, uuid5


def stable_uuid(namespace: str, *parts: Any) -> str:
    normalized = "::".join(_normalize_part(part) for part in parts)
    return str(uuid5(NAMESPACE_URL, f"{namespace}::{normalized}"))


def _normalize_part(part: Any) -> str:
    if isinstance(part, dict):
        return (
            "{"
            + ",".join(
                f"{_normalize_part(key)}:{_normalize_part(value)}"
                for key, value in sorted(part.items(), key=lambda item: str(item[0]))
            )
            + "}"
        )
    if isinstance(part, (list, tuple, set)):
        return "[" + ",".join(_normalize_part(item) for item in part) + "]"
    return str(part or "")
