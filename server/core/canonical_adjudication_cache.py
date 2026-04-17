from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


_CACHE_ROOT = (
    Path(__file__).resolve().parents[2]
    / ".cache"
    / "architect-addition"
    / "canonical-adjudication"
)


def load_canonical_adjudication(
    *, namespace: str, version: str, identity: dict[str, Any]
) -> dict[str, Any] | None:
    cache_path = _cache_path(namespace=namespace, version=version, identity=identity)
    if not cache_path.exists():
        return None
    payload = json.loads(cache_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        return None
    adjudication = payload.get("adjudication")
    return adjudication if isinstance(adjudication, dict) else None


def save_canonical_adjudication(
    *,
    namespace: str,
    version: str,
    identity: dict[str, Any],
    adjudication: dict[str, Any],
) -> None:
    cache_path = _cache_path(namespace=namespace, version=version, identity=identity)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps(
            {
                "namespace": namespace,
                "version": version,
                "identity": identity,
                "adjudication": adjudication,
            },
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
        ),
        encoding="utf-8",
    )


def _cache_path(*, namespace: str, version: str, identity: dict[str, Any]) -> Path:
    identity_blob = json.dumps(identity, ensure_ascii=False, sort_keys=True)
    digest = hashlib.sha256(identity_blob.encode("utf-8")).hexdigest()
    return _CACHE_ROOT / namespace / version / f"{digest}.json"
