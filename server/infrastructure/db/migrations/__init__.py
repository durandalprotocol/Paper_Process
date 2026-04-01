from __future__ import annotations

from pathlib import Path


def versions_root() -> Path:
    return Path(__file__).resolve().parent / "versions"
