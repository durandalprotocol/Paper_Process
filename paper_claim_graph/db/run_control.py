from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from validators import validate_input

from paper_claim_graph.db.connection import (
    connect_database,
    load_database_runtime_config,
    summarize_database_runtime_config,
)
from paper_claim_graph.db.meta_repo import MetaRepository
from paper_claim_graph.db.snapshot import build_legacy_manifest_snapshot_metadata
from paper_claim_graph.run_manifest import load_manifest

PHASE_SEQUENCE = ("phase0", "phase1", "phase2", "phase3")


def _manifest_path(run_id: str, base_dir: str = "runs") -> Path:
    return Path(base_dir) / run_id / "run_manifest.json"


def _json_ready(value: Any, fallback: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str) and value.strip():
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return fallback
    return fallback


def _completed_phases(run_phases: dict[str, Any]) -> list[str]:
    return [
        phase
        for phase in PHASE_SEQUENCE
        if str((run_phases.get(phase) or {}).get("status") or "") == "completed"
    ]


def _pending_phases(run_phases: dict[str, Any]) -> list[str]:
    return [
        phase for phase in PHASE_SEQUENCE if phase not in _completed_phases(run_phases)
    ]


def _next_phase(run_phases: dict[str, Any]) -> str | None:
    for phase in PHASE_SEQUENCE:
        if str((run_phases.get(phase) or {}).get("status") or "") != "completed":
            return phase
    return None


def _paper_progress_from_manifest(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    run_completed = _completed_phases(manifest.get("run_phases", {}))
    result: list[dict[str, Any]] = []
    for paper in manifest.get("papers", []):
        phases = paper.get("phases", {}) if isinstance(paper, dict) else {}
        completed = _completed_phases(phases)
        if completed:
            if "phase2" in run_completed and "phase2" not in completed:
                completed.append("phase2")
            if (
                "phase3" in run_completed
                and "phase2" in completed
                and "phase3" not in completed
            ):
                completed.append("phase3")
        artifact_paths = [
            str(path)
            for phase in PHASE_SEQUENCE
            for path in ((phases.get(phase) or {}).get("artifact_paths") or [])
        ]
        for phase in ("phase2", "phase3"):
            if phase in completed:
                artifact_paths.extend(
                    str(path)
                    for path in (
                        (manifest.get("run_phases", {}).get(phase) or {}).get(
                            "artifact_paths"
                        )
                        or []
                    )
                )
        last_completed_phase = completed[-1] if completed else None
        if last_completed_phase in {"phase2", "phase3"}:
            status = str(
                (manifest.get("run_phases", {}).get(last_completed_phase) or {}).get(
                    "status"
                )
                or "pending"
            )
        else:
            status = (
                str((phases.get(last_completed_phase) or {}).get("status") or "pending")
                if last_completed_phase
                else "pending"
            )
        result.append(
            {
                "paper_id": str(paper.get("paper_id") or ""),
                "status": status,
                "last_completed_phase": last_completed_phase,
                "completed_phases": completed,
                "artifact_paths": artifact_paths,
            }
        )
    return result


def _db_progress_matches_manifest(
    manifest: dict[str, Any] | None, db_papers: list[dict[str, Any]]
) -> bool:
    if manifest is None:
        return True
    manifest_progress = {
        item["paper_id"]: item for item in _paper_progress_from_manifest(manifest)
    }
    db_progress = {
        str(item.get("paper_id") or ""): item
        for item in db_papers
        if str(item.get("paper_id") or "")
    }
    if set(manifest_progress) != set(db_progress):
        return False
    for paper_id, expected in manifest_progress.items():
        observed = db_progress.get(paper_id, {})
        if str(observed.get("status") or "pending") != str(
            expected.get("status") or "pending"
        ):
            return False
        if (observed.get("last_completed_phase") or None) != (
            expected.get("last_completed_phase") or None
        ):
            return False
    return True


def _resume_command(
    run_id: str, input_root: str, next_phase: str | None, controls: dict[str, Any]
) -> str:
    if not next_phase:
        return ""
    command = [
        ".venv\\Scripts\\python.exe",
        "-m",
        "paper_claim_graph.cli",
        next_phase,
        "--run-id",
        run_id,
    ]
    if next_phase == "phase0":
        command.extend(["--input-root", input_root or "paper-assets"])
        if controls.get("paper_concurrency_limit") is not None:
            command.extend(
                ["--paper-concurrency-limit", str(controls["paper_concurrency_limit"])]
            )
        if controls.get("l1_timeout_sec") is not None:
            command.extend(["--l1-timeout-sec", str(controls["l1_timeout_sec"])])
        if controls.get("visual_timeout_sec") is not None:
            command.extend(
                ["--visual-timeout-sec", str(controls["visual_timeout_sec"])]
            )
        if controls.get("network_worker_limit") is not None:
            command.extend(
                ["--network-worker-limit", str(controls["network_worker_limit"])]
            )
    elif next_phase == "phase1":
        if controls.get("phase1_timeout_sec") is not None:
            command.extend(
                ["--phase1-timeout-sec", str(controls["phase1_timeout_sec"])]
            )
        if controls.get("timeout_per_call_sec") is not None:
            command.extend(
                ["--timeout-per-call-sec", str(controls["timeout_per_call_sec"])]
            )
    elif next_phase == "phase2":
        if controls.get("relation_timeout_sec") is not None:
            command.extend(
                ["--relation-timeout-sec", str(controls["relation_timeout_sec"])]
            )
        if controls.get("feedback_timeout_sec") is not None:
            command.extend(
                ["--feedback-timeout-sec", str(controls["feedback_timeout_sec"])]
            )
        if controls.get("l2_concurrency_limit") is not None:
            command.extend(
                ["--l2-concurrency-limit", str(controls["l2_concurrency_limit"])]
            )
    elif next_phase == "phase3" and controls.get("report_timeout_sec") is not None:
        command.extend(["--report-timeout-sec", str(controls["report_timeout_sec"])])
    return " ".join(command)


def _build_status_payload(
    *,
    run_id: str,
    authority_mode: str,
    authority_source: str,
    authority_reason: str,
    db_runtime: dict[str, Any],
    manifest: dict[str, Any] | None,
    manifest_path: Path,
    run_phases: dict[str, Any],
    invalid_run: bool,
    blocked_after_phase: str | None,
    gate_failures: list[str],
    paper_progress: list[dict[str, Any]],
    input_root: str,
    workspace_root: str,
    updated_at: str,
    run_status: str,
) -> dict[str, Any]:
    next_phase = _next_phase(run_phases)
    pending = _pending_phases(run_phases)
    blocked_reason = (
        f"Run blocked after {blocked_after_phase}: {', '.join(gate_failures)}"
        if invalid_run and blocked_after_phase
        else ""
    )
    payload = {
        "group": "G2 runner-and-resume-cutover",
        "run_id": run_id,
        "authority_mode": authority_mode,
        "authority_source": authority_source,
        "authority_reason": authority_reason,
        "db_runtime": db_runtime,
        "manifest_runtime": {
            "present": manifest is not None,
            "path": manifest_path.as_posix(),
            "updated_at": str((manifest or {}).get("updated_at") or ""),
            "legacy_role": str(
                (manifest or {}).get("run_control", {}).get("legacy_role")
                or "legacy_runtime_authority_pending_db_runner_cutover"
            ),
            "target_role": str(
                (manifest or {}).get("run_control", {}).get("target_role")
                or "snapshot_metadata_projection_only"
            ),
        },
        "run": {
            "status": run_status,
            "invalid_run": invalid_run,
            "blocked_after_phase": blocked_after_phase,
            "gate_failures": gate_failures,
            "completed_phases": _completed_phases(run_phases),
            "pending_phases": pending,
            "next_phase": next_phase,
            "can_resume": bool(next_phase) and not invalid_run,
            "resume_blocked_reason": blocked_reason,
            "input_root": input_root,
            "workspace_root": workspace_root,
            "paper_count": len(paper_progress),
            "updated_at": updated_at,
        },
        "paper_progress": paper_progress,
        "resume_command": _resume_command(
            run_id,
            input_root,
            next_phase,
            ((manifest or {}).get("execution_controls") or {}).get(
                next_phase or "", {}
            ),
        ),
    }
    validate_input(payload, "run-control-status", strict=True)
    return payload


def _fetch_db_status(
    run_id: str,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]], str]:
    try:
        with connect_database() as connection:
            with connection.cursor() as cursor:
                cursor.execute(MetaRepository.load_run_sql(), {"run_id": run_id})
                row = cursor.fetchone()
                if row is None:
                    return None, [], ""
                columns = [item.name for item in cursor.description]
                run_row = dict(zip(columns, row, strict=False))
                cursor.execute(MetaRepository.load_run_papers_sql(), {"run_id": run_id})
                paper_columns = [item.name for item in cursor.description]
                paper_rows = [
                    dict(zip(paper_columns, payload, strict=False))
                    for payload in cursor.fetchall()
                ]
                return run_row, paper_rows, ""
    except Exception as exc:  # pragma: no cover - depends on local DB/runtime
        return None, [], str(exc)


def sync_manifest_run_control(manifest: dict[str, Any]) -> dict[str, Any]:
    db_runtime = {
        **summarize_database_runtime_config(),
        "reachable": False,
        "progress_readable": False,
        "progress_writable": False,
        "last_error": "",
    }
    authority_mode = "run_manifest_projection_only"
    authority_source = "run_manifest.json(debug projection)"
    authority_reason = "run manifest carries debug/resume metadata only; authoritative phase objects must come from DB tables."
    config = load_database_runtime_config(strict=False)
    if config.configured:
        try:
            with connect_database(config) as connection:
                with connection.cursor() as cursor:
                    runtime_summary = {
                        "run_id": manifest.get("run_id"),
                        "workspace_root": manifest.get("workspace_root"),
                        "input_root": manifest.get("input_root"),
                        "paper_manifest_path": manifest.get("paper_manifest_path"),
                        "provider_summary": manifest.get("provider_summary", {}),
                        "run_phases": manifest.get("run_phases", {}),
                        "execution_controls": manifest.get("execution_controls", {}),
                        "invalid_run": bool(manifest.get("invalid_run")),
                        "blocked_after_phase": manifest.get("blocked_after_phase"),
                        "gate_failures": list(manifest.get("gate_failures", [])),
                        "gate_message": str(manifest.get("gate_message") or ""),
                    }
                    cursor.execute(
                        MetaRepository.upsert_run_sql(),
                        {
                            "run_id": manifest["run_id"],
                            "status": "blocked"
                            if manifest.get("invalid_run")
                            else (
                                "completed"
                                if _next_phase(manifest.get("run_phases", {})) is None
                                else "running"
                            ),
                            "input_root": manifest.get("input_root", ""),
                            "source_of_truth": "postgresql",
                            "snapshot_status": "projected_from_run_manifest_debug_metadata",
                            "config_summary": json.dumps(
                                summarize_database_runtime_config(config),
                                ensure_ascii=False,
                            ),
                            "runtime_summary": json.dumps(
                                runtime_summary, ensure_ascii=False
                            ),
                        },
                    )
                    manifest_paper_ids = [
                        str(paper.get("paper_id") or "")
                        for paper in manifest.get("papers", [])
                        if str(paper.get("paper_id") or "")
                    ]
                    if manifest_paper_ids:
                        cursor.execute(
                            MetaRepository.delete_stale_run_papers_sql(),
                            {
                                "run_id": manifest["run_id"],
                                "paper_ids": manifest_paper_ids,
                            },
                        )
                    else:
                        cursor.execute(
                            MetaRepository.delete_run_papers_sql(),
                            {"run_id": manifest["run_id"]},
                        )
                    run_completed = _completed_phases(manifest.get("run_phases", {}))
                    for paper in manifest.get("papers", []):
                        paper_id = str(paper.get("paper_id") or "")
                        cursor.execute(
                            MetaRepository.upsert_paper_sql(),
                            {
                                "paper_id": paper_id,
                                "source_path": str(
                                    (paper.get("input_paths") or {}).get("content_path")
                                    or (paper.get("input_paths") or {}).get(
                                        "markdown_path"
                                    )
                                    or ""
                                ),
                                "content_manifest": json.dumps(
                                    paper.get("input_paths", {}), ensure_ascii=False
                                ),
                            },
                        )
                        completed = _completed_phases(paper.get("phases", {}))
                        if completed:
                            if "phase2" in run_completed and "phase2" not in completed:
                                completed.append("phase2")
                            if (
                                "phase3" in run_completed
                                and "phase2" in completed
                                and "phase3" not in completed
                            ):
                                completed.append("phase3")
                        last_completed_phase = completed[-1] if completed else None
                        if last_completed_phase in {"phase2", "phase3"}:
                            status = str(
                                (
                                    manifest.get("run_phases", {}).get(
                                        last_completed_phase
                                    )
                                    or {}
                                ).get("status")
                                or "pending"
                            )
                        else:
                            status = (
                                str(
                                    (
                                        (paper.get("phases") or {}).get(
                                            last_completed_phase, {}
                                        )
                                    ).get("status")
                                    or "pending"
                                )
                                if last_completed_phase
                                else "pending"
                            )
                        cursor.execute(
                            MetaRepository.upsert_run_paper_sql(),
                            {
                                "run_id": manifest["run_id"],
                                "paper_id": paper_id,
                                "status": status,
                                "last_completed_phase": last_completed_phase,
                                "snapshot_state": "run_manifest_debug_projection_only",
                            },
                        )
                    cursor.execute(
                        MetaRepository.record_snapshot_sql(),
                        {
                            "run_id": manifest["run_id"],
                            "snapshot_name": "run-manifest-control",
                            "snapshot_root": str(
                                manifest.get("workspace_root") or "runs"
                            ),
                            "authority_mode": "run_manifest_projection_only",
                            "projection_source": "run_manifest_bridge",
                            "payload": json.dumps(
                                build_legacy_manifest_snapshot_metadata(manifest),
                                ensure_ascii=False,
                            ),
                        },
                    )
                connection.commit()
            db_runtime.update(
                {
                    "reachable": True,
                    "progress_readable": True,
                    "progress_writable": True,
                }
            )
            authority_mode = "db_progress_projection"
            authority_source = "meta.runs"
            authority_reason = "DB progress metadata is available in meta.runs/meta.run_papers; authoritative phase objects remain in PRD-named phase tables."
        except Exception as exc:  # pragma: no cover - depends on local DB/runtime
            db_runtime["last_error"] = str(exc)
            authority_reason = "DATABASE_URL is configured, but DB progress metadata write failed; run manifest stays debug-only and the failure is recorded explicitly."
    manifest["run_control"] = {
        "authority_mode": authority_mode,
        "authority_source": authority_source,
        "authority_reason": authority_reason,
        "db_runtime": db_runtime,
        "legacy_role": "legacy_surface_compatibility_only",
        "target_role": "prd_phase_layout_authoritative",
    }
    return manifest["run_control"]


def get_run_control_status(run_id: str, *, base_dir: str = "runs") -> dict[str, Any]:
    manifest_path = _manifest_path(run_id, base_dir=base_dir)
    manifest = (
        load_manifest(run_id, base_dir=base_dir) if manifest_path.exists() else None
    )
    db_runtime = {
        **summarize_database_runtime_config(),
        "reachable": False,
        "progress_readable": False,
        "progress_writable": False,
        "last_error": "",
    }
    db_row: dict[str, Any] | None = None
    db_papers: list[dict[str, Any]] = []
    if db_runtime["configured"]:
        db_row, db_papers, db_error = _fetch_db_status(run_id)
        db_runtime["last_error"] = db_error
        db_runtime["reachable"] = not bool(db_error)
        db_runtime["progress_readable"] = db_row is not None
        db_runtime["progress_writable"] = not bool(db_error)
    if db_row is not None and _db_progress_matches_manifest(manifest, db_papers):
        runtime_summary = _json_ready(db_row.get("runtime_summary"), {})
        run_phases = _json_ready(runtime_summary.get("run_phases"), {})
        return _build_status_payload(
            run_id=run_id,
            authority_mode="db_progress_projection",
            authority_source="meta.runs",
            authority_reason="DB progress metadata is available and readable; authoritative phase objects must still be read from phase tables.",
            db_runtime=db_runtime,
            manifest=manifest,
            manifest_path=manifest_path,
            run_phases=run_phases,
            invalid_run=bool(runtime_summary.get("invalid_run")),
            blocked_after_phase=runtime_summary.get("blocked_after_phase"),
            gate_failures=[
                str(item) for item in runtime_summary.get("gate_failures", [])
            ],
            paper_progress=[
                {
                    "paper_id": str(item.get("paper_id") or ""),
                    "status": str(item.get("status") or "pending"),
                    "last_completed_phase": item.get("last_completed_phase"),
                    "completed_phases": [str(item.get("last_completed_phase"))]
                    if item.get("last_completed_phase")
                    else [],
                    "artifact_paths": [],
                }
                for item in db_papers
            ],
            input_root=str(
                db_row.get("input_root") or runtime_summary.get("input_root") or ""
            ),
            workspace_root=str(runtime_summary.get("workspace_root") or ""),
            updated_at=str(db_row.get("updated_at") or ""),
            run_status=str(db_row.get("status") or "created"),
        )
    if manifest is None:
        raise FileNotFoundError(f"Run control evidence not found for run_id={run_id}")
    return _build_status_payload(
        run_id=run_id,
        authority_mode="run_manifest_projection_only",
        authority_source="run_manifest.json(debug projection)",
        authority_reason=(
            "DATABASE_URL is not configured; resume/status falls back to run manifest debug metadata only."
            if not db_runtime["configured"]
            else "DB progress is unavailable or inconsistent with run_manifest.json; resume/status falls back to run manifest debug projection only."
        ),
        db_runtime=db_runtime,
        manifest=manifest,
        manifest_path=manifest_path,
        run_phases=manifest.get("run_phases", {}),
        invalid_run=bool(manifest.get("invalid_run")),
        blocked_after_phase=manifest.get("blocked_after_phase"),
        gate_failures=[str(item) for item in manifest.get("gate_failures", [])],
        paper_progress=_paper_progress_from_manifest(manifest),
        input_root=str(manifest.get("input_root") or ""),
        workspace_root=str(manifest.get("workspace_root") or ""),
        updated_at=str(manifest.get("updated_at") or ""),
        run_status=(
            str(
                (manifest.get("run_phases", {}) or {})
                .get(_completed_phases(manifest.get("run_phases", {}))[-1], {})
                .get("status")
            )
            if _completed_phases(manifest.get("run_phases", {}))
            else "created"
        ),
    )


def get_run_resume_plan(run_id: str, *, base_dir: str = "runs") -> dict[str, Any]:
    status_payload = get_run_control_status(run_id, base_dir=base_dir)
    payload = {
        "group": "G2 runner-and-resume-cutover",
        "run_id": run_id,
        "authority_mode": status_payload["authority_mode"],
        "authority_source": status_payload["authority_source"],
        "authority_reason": status_payload["authority_reason"],
        "db_runtime": status_payload["db_runtime"],
        "manifest_runtime": status_payload["manifest_runtime"],
        "completed_phases": status_payload["run"]["completed_phases"],
        "pending_phases": status_payload["run"]["pending_phases"],
        "next_phase": status_payload["run"]["next_phase"],
        "resume_supported": status_payload["run"]["can_resume"],
        "blocked": bool(status_payload["run"]["resume_blocked_reason"]),
        "blocked_reason": status_payload["run"]["resume_blocked_reason"],
        "resume_command": status_payload["resume_command"],
    }
    validate_input(payload, "run-resume-plan", strict=True)
    return payload
