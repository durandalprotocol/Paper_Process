from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ServerSettings:
    repo_root: Path
    paper_assets_root: Path
    runs_root: Path


def load_settings() -> ServerSettings:
    repo_root = Path(__file__).resolve().parents[2]
    return ServerSettings(
        repo_root=repo_root,
        paper_assets_root=Path(
            os.environ.get("ARCHITECT_ADDITION_PAPER_ASSETS_ROOT")
            or repo_root / "paper-assets"
        ),
        runs_root=Path(
            os.environ.get("ARCHITECT_ADDITION_RUNS_ROOT") or repo_root / "runs"
        ),
    )
