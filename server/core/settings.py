from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _load_repo_credentials_payload(repo_root: Path) -> dict[str, object]:
    credentials_path = repo_root / "credentials" / "credentials.json"
    if not credentials_path.exists():
        return {}
    payload = json.loads(credentials_path.read_text(encoding="utf-8"))
    return payload if isinstance(payload, dict) else {}


def _read_case_insensitive_group(
    payload: dict[str, object], group_name: str
) -> dict[str, str]:
    lowered = group_name.lower()
    for key, value in payload.items():
        if str(key).lower() == lowered and isinstance(value, dict):
            return {
                str(inner_key).lower(): str(inner_value).strip()
                for inner_key, inner_value in value.items()
                if inner_value is not None
            }
    return {}


@dataclass(frozen=True)
class MineruSettings:
    provider: str
    base_url: str
    model: str
    api_key: str
    mode: str
    poll_interval_sec: int
    request_timeout_sec: int

    @property
    def api_key_present(self) -> bool:
        return bool(self.api_key)

    @property
    def precise_mode_enabled(self) -> bool:
        return self.mode.lower() == "precise"

    def summary(self) -> dict[str, object]:
        return {
            "provider": self.provider,
            "base_url_present": bool(self.base_url),
            "model_present": bool(self.model),
            "api_key_present": self.api_key_present,
            "mode": self.mode,
            "precise_mode_enabled": self.precise_mode_enabled,
            "poll_interval_sec": self.poll_interval_sec,
            "request_timeout_sec": self.request_timeout_sec,
        }


@dataclass(frozen=True)
class ServerSettings:
    repo_root: Path
    paper_assets_root: Path
    paper_assets_runtime_root: Path
    runs_root: Path
    upstream_repository_mode: str
    mineru: MineruSettings


def load_settings() -> ServerSettings:
    repo_root = _repo_root()
    credentials_payload = _load_repo_credentials_payload(repo_root)
    mineru_payload = _read_case_insensitive_group(credentials_payload, "mineru")
    return ServerSettings(
        repo_root=repo_root,
        paper_assets_root=Path(
            os.environ.get("ARCHITECT_ADDITION_PAPER_ASSETS_ROOT")
            or repo_root / "paper-assets"
        ),
        paper_assets_runtime_root=Path(
            os.environ.get("ARCHITECT_ADDITION_PAPER_ASSETS_RUNTIME_ROOT")
            or repo_root / ".cache" / "architect-addition" / "paper-assets-runtime"
        ),
        runs_root=Path(
            os.environ.get("ARCHITECT_ADDITION_RUNS_ROOT") or repo_root / "runs"
        ),
        upstream_repository_mode=str(
            os.environ.get("ARCHITECT_ADDITION_UPSTREAM_REPOSITORY_MODE") or "auto"
        ).strip()
        or "auto",
        mineru=MineruSettings(
            provider=str(
                os.environ.get("ARCHITECT_ADDITION_MINERU_PROVIDER")
                or mineru_payload.get("provider")
                or "mineru"
            ).strip(),
            base_url=str(
                os.environ.get("ARCHITECT_ADDITION_MINERU_BASE_URL")
                or mineru_payload.get("base_url")
                or "https://mineru.net/api/v4"
            ).strip(),
            model=str(
                os.environ.get("ARCHITECT_ADDITION_MINERU_MODEL")
                or mineru_payload.get("model")
                or "vlm"
            ).strip(),
            api_key=str(
                os.environ.get("ARCHITECT_ADDITION_MINERU_API_KEY")
                or mineru_payload.get("api_key")
                or ""
            ).strip(),
            mode=str(
                os.environ.get("ARCHITECT_ADDITION_MINERU_MODE") or "precise"
            ).strip()
            or "precise",
            poll_interval_sec=int(
                str(
                    os.environ.get("ARCHITECT_ADDITION_MINERU_POLL_INTERVAL_SEC") or "3"
                )
            ),
            request_timeout_sec=int(
                str(
                    os.environ.get("ARCHITECT_ADDITION_MINERU_REQUEST_TIMEOUT_SEC")
                    or "120"
                )
            ),
        ),
    )
