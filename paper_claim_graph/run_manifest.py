from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from validators import validate_file, validate_input


PHASE_NAMES = ("phase0", "phase1", "phase2", "phase3")
LEGACY_MANIFEST_ROLE = "debug_projection_only"
TARGET_MANIFEST_ROLE = "db_authoritative_object_projection"


def now_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def new_run_id() -> str:
    return str(uuid4())


def ensure_run_workspace(run_id: str, base_dir: str = "runs") -> Path:
    run_dir = Path(base_dir) / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / ".cache").mkdir(exist_ok=True)
    for phase_dir in [
        "phase0",
        "phase1a",
        "phase1b",
        "phase1c",
        "phase1n",
        "phase1d",
        "phase1f",
        "phase2",
        "phase3",
    ]:
        (run_dir / phase_dir).mkdir(parents=True, exist_ok=True)
    (run_dir / "papers").mkdir(exist_ok=True)
    (run_dir / "graph" / "phase2").mkdir(parents=True, exist_ok=True)
    (run_dir / "reports" / "phase3").mkdir(parents=True, exist_ok=True)
    (run_dir / "logs").mkdir(parents=True, exist_ok=True)
    return run_dir


def _legacy_manifest_path(run_id: str, base_dir: str = "runs") -> Path:
    return Path(base_dir) / run_id / "manifest.json"


def _manifest_path(run_id: str, base_dir: str = "runs") -> Path:
    return Path(base_dir) / run_id / "run_manifest.json"


def save_json(path: Path, payload: Any):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def build_manifest_snapshot_metadata(manifest: dict[str, Any]) -> dict[str, Any]:
    return {
        "run_id": manifest.get("run_id", ""),
        "legacy_role": LEGACY_MANIFEST_ROLE,
        "target_role": TARGET_MANIFEST_ROLE,
        "workspace_root": manifest.get("workspace_root", ""),
        "updated_at": manifest.get("updated_at", ""),
        "run_phases": manifest.get("run_phases", {}),
    }


def _default_phase_stats() -> dict[str, dict[str, Any]]:
    return {
        phase: {
            "duration_sec": 0.0,
            "paper_count": 0,
            "papers_completed": 0,
            "papers_failed_gate": 0,
        }
        for phase in PHASE_NAMES
    }


def _default_concurrency_stats() -> dict[str, Any]:
    return {
        "paper_max": 0,
        "paper_avg": 0.0,
        "chunk_max": 0,
        "chunk_avg": 0.0,
        "llm_peak_inflight": 0,
    }


def _default_llm_stats() -> dict[str, Any]:
    return {
        "attempted": 0,
        "success": 0,
        "failed": 0,
        "retried": 0,
        "p95_latency_ms": 0,
    }


def _default_embedding_stats() -> dict[str, Any]:
    return {
        "attempted": 0,
        "batched_calls": 0,
        "single_calls": 0,
    }


def _default_execution_controls() -> dict[str, dict[str, Any]]:
    return {phase: {} for phase in PHASE_NAMES}


def _default_run_control() -> dict[str, Any]:
    return {
        "authority_mode": "run_manifest_projection_only",
        "authority_source": "run_manifest.json(debug projection)",
        "authority_reason": "run manifest only records debug/resume metadata; authoritative inter-stage transfer must come from database object tables.",
        "db_runtime": {
            "configured": False,
            "source": "none",
            "url_redacted": "",
            "scheme": "",
            "host": "",
            "port": None,
            "database": "",
            "user_present": False,
            "password_present": False,
            "connect_timeout_sec": 5,
            "statement_timeout_ms": 30000,
            "app_name": "paper-claim-graph",
            "sslmode": None,
            "reachable": False,
            "progress_readable": False,
            "progress_writable": False,
            "last_error": "",
        },
        "legacy_role": LEGACY_MANIFEST_ROLE,
        "target_role": TARGET_MANIFEST_ROLE,
    }


def ensure_manifest_telemetry(manifest: dict[str, Any]) -> dict[str, Any]:
    phase_stats = manifest.get("phase_stats")
    if not isinstance(phase_stats, dict):
        manifest["phase_stats"] = _default_phase_stats()
    else:
        defaults = _default_phase_stats()
        for phase, payload in defaults.items():
            current = phase_stats.get(phase)
            if not isinstance(current, dict):
                phase_stats[phase] = payload
                continue
            for key, value in payload.items():
                current.setdefault(key, value)

    concurrency_stats = manifest.get("concurrency_stats")
    if not isinstance(concurrency_stats, dict):
        manifest["concurrency_stats"] = _default_concurrency_stats()
    else:
        for key, value in _default_concurrency_stats().items():
            concurrency_stats.setdefault(key, value)

    llm_stats = manifest.get("llm_stats")
    if not isinstance(llm_stats, dict):
        manifest["llm_stats"] = _default_llm_stats()
    else:
        for key, value in _default_llm_stats().items():
            llm_stats.setdefault(key, value)

    embedding_stats = manifest.get("embedding_stats")
    if not isinstance(embedding_stats, dict):
        manifest["embedding_stats"] = _default_embedding_stats()
    else:
        for key, value in _default_embedding_stats().items():
            embedding_stats.setdefault(key, value)

    execution_controls = manifest.get("execution_controls")
    if not isinstance(execution_controls, dict):
        manifest["execution_controls"] = _default_execution_controls()
    else:
        for phase, payload in _default_execution_controls().items():
            execution_controls.setdefault(phase, payload)

    manifest.setdefault("invalid_run", False)
    manifest.setdefault("blocked_after_phase", None)
    manifest.setdefault("gate_failures", [])
    manifest.setdefault("gate_message", "")
    run_control = manifest.get("run_control")
    if not isinstance(run_control, dict):
        manifest["run_control"] = _default_run_control()
    else:
        defaults = _default_run_control()
        for key, value in defaults.items():
            if key == "db_runtime":
                current = run_control.setdefault("db_runtime", {})
                for child_key, child_value in value.items():
                    current.setdefault(child_key, child_value)
                continue
            run_control.setdefault(key, value)

    return manifest


def merge_manifest_telemetry(
    manifest: dict[str, Any],
    *,
    phase_stats: dict[str, dict[str, Any]] | None = None,
    concurrency_stats: dict[str, Any] | None = None,
    llm_stats: dict[str, Any] | None = None,
    embedding_stats: dict[str, Any] | None = None,
) -> dict[str, Any]:
    ensure_manifest_telemetry(manifest)

    if phase_stats:
        manifest_phase_stats = manifest["phase_stats"]
        for phase, payload in phase_stats.items():
            current = manifest_phase_stats.setdefault(phase, {})
            current.update(payload)

    if concurrency_stats:
        manifest["concurrency_stats"].update(concurrency_stats)

    if llm_stats:
        manifest["llm_stats"].update(llm_stats)

    if embedding_stats:
        manifest["embedding_stats"].update(embedding_stats)

    return manifest


def update_execution_controls(
    manifest: dict[str, Any], phase: str, controls: dict[str, Any]
) -> dict[str, Any]:
    ensure_manifest_telemetry(manifest)
    manifest.setdefault("execution_controls", {}).setdefault(phase, {}).update(controls)
    return manifest


def create_manifest(
    run_id: str,
    input_root: str,
    provider_summary: dict[str, Any],
    paper_manifest_path: str,
    papers: list[dict[str, Any]],
    base_dir: str = "runs",
) -> dict[str, Any]:
    run_dir = ensure_run_workspace(run_id, base_dir=base_dir)
    timestamp = now_iso()
    manifest = {
        "run_id": run_id,
        "created_at": timestamp,
        "updated_at": timestamp,
        "workspace_root": str(run_dir).replace("\\", "/"),
        "input_root": input_root,
        "paper_manifest_path": paper_manifest_path,
        "provider_summary": provider_summary,
        "papers": [
            {
                "paper_id": paper["paper_id"],
                "input_paths": paper["input_paths"],
                "phases": {},
            }
            for paper in papers
        ],
        "run_phases": {},
        "execution_controls": _default_execution_controls(),
        "logs": {
            "flow": str((run_dir / "logs" / run_id / "flow.log").as_posix()),
            "data": str((run_dir / "logs" / run_id / "data.log").as_posix()),
            "index": str((run_dir / "logs" / run_id / "index.json").as_posix()),
        },
    }
    ensure_manifest_telemetry(manifest)
    validate_input(manifest, "run-manifest", strict=True)
    save_json(_manifest_path(run_id, base_dir=base_dir), manifest)
    validate_file(
        _manifest_path(run_id, base_dir=base_dir), "run-manifest", strict=True
    )
    return manifest


def load_manifest(run_id: str, base_dir: str = "runs") -> dict[str, Any]:
    path = _manifest_path(run_id, base_dir=base_dir)
    if not path.exists():
        legacy = _legacy_manifest_path(run_id, base_dir=base_dir)
        path = legacy if legacy.exists() else path
    manifest = json.loads(path.read_text(encoding="utf-8"))
    return ensure_manifest_telemetry(manifest)


def save_manifest(manifest: dict[str, Any], base_dir: str = "runs"):
    manifest["updated_at"] = now_iso()
    ensure_manifest_telemetry(manifest)
    path = _manifest_path(manifest["run_id"], base_dir=base_dir)
    validate_input(manifest, "run-manifest", strict=True)
    save_json(path, manifest)
    validate_file(path, "run-manifest", strict=True)
    legacy_path = _legacy_manifest_path(manifest["run_id"], base_dir=base_dir)
    save_json(legacy_path, manifest)


def update_run_phase(
    manifest: dict[str, Any],
    phase: str,
    status: str,
    artifact_paths: list[str] | None = None,
    degraded: bool = False,
    provider_tier: str | None = None,
    message: str = "",
):
    manifest.setdefault("run_phases", {})[phase] = {
        "status": status,
        "degraded": degraded,
        "provider_tier": provider_tier,
        "message": message,
        "artifact_paths": artifact_paths or [],
    }


def update_paper_phase(
    manifest: dict[str, Any],
    paper_id: str,
    phase: str,
    status: str,
    artifact_paths: list[str] | None = None,
    degraded: bool = False,
    provider_tier: str | None = None,
    message: str = "",
):
    for paper in manifest["papers"]:
        if paper["paper_id"] == paper_id:
            paper.setdefault("phases", {})[phase] = {
                "status": status,
                "degraded": degraded,
                "provider_tier": provider_tier,
                "message": message,
                "artifact_paths": artifact_paths or [],
            }
            return
    raise KeyError(f"unknown paper_id: {paper_id}")
