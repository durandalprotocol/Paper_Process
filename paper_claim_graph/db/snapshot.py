from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping

from validators import validate_input


def _now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def build_run_snapshot_projection(
    run_row: Mapping[str, Any],
    phase_rows: Mapping[str, Mapping[str, Any]] | None = None,
    *,
    snapshot_root: str = "runs",
    generated_at: str | None = None,
) -> dict[str, Any]:
    payload = {
        "run_id": str(run_row.get("run_id") or ""),
        "authority_mode": "snapshot_only",
        "projection_source": "db_projection",
        "snapshot_root": snapshot_root,
        "generated_at": generated_at or _now_iso(),
        "run_status": str(run_row.get("status") or "created"),
        "phases": {
            str(name): {
                "status": str((phase_payload or {}).get("status") or "pending"),
                "artifact_paths": [
                    str(item)
                    for item in ((phase_payload or {}).get("artifact_paths") or [])
                ],
                "note": str((phase_payload or {}).get("note") or ""),
            }
            for name, phase_payload in (phase_rows or {}).items()
        },
    }
    validate_input(payload, "db-snapshot-manifest", strict=True)
    return payload


def build_legacy_manifest_snapshot_metadata(
    manifest: Mapping[str, Any],
) -> dict[str, Any]:
    phase_payload = manifest.get("run_phases") if isinstance(manifest, Mapping) else {}
    payload = {
        "run_id": str(manifest.get("run_id") or ""),
        "authority_mode": "legacy_metadata_only",
        "projection_source": "legacy_manifest_bridge",
        "snapshot_root": str(manifest.get("workspace_root") or "runs"),
        "generated_at": str(
            manifest.get("updated_at") or manifest.get("created_at") or _now_iso()
        ),
        "run_status": "legacy_runtime_pending_cutover",
        "phases": {
            str(name): {
                "status": str((item or {}).get("status") or "unknown"),
                "artifact_paths": [
                    str(path) for path in ((item or {}).get("artifact_paths") or [])
                ],
                "note": "legacy manifest metadata bridge only; not DB authority",
            }
            for name, item in (
                phase_payload.items() if isinstance(phase_payload, Mapping) else []
            )
        },
    }
    validate_input(payload, "db-snapshot-manifest", strict=True)
    return payload


def build_phase0_paper_snapshot_projection(
    *,
    run_id: str,
    paper_id: str,
    generated_at: str,
    artifact_paths: list[str],
    text_payload: Mapping[str, Any],
    visuals_payload: Mapping[str, Any],
    prepared_markdown: str,
    phase0_gate: Mapping[str, Any],
    chunk_summary: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "run_id": run_id,
        "paper_id": paper_id,
        "phase": "phase0",
        "authority_mode": "db_projection",
        "projection_source": "structured_preprocess_tables",
        "generated_at": generated_at or _now_iso(),
        "artifact_paths": [str(item) for item in artifact_paths],
        "text_payload": dict(text_payload),
        "visuals_payload": dict(visuals_payload),
        "prepared_markdown": prepared_markdown,
        "phase0_gate": dict(phase0_gate),
        "chunk_summary": dict(chunk_summary or {}),
        "truth_boundary": [
            "Current phase0 snapshot is projected from StructuredPreprocess formal rows for the current scope.",
            "This does not claim FinalClaimExtract, ClaimRelationBuild, ReportAssemble, pgvector, or later stage cutovers.",
            "runs/ artifacts remain debug copies; formal inter-stage authority is the StructuredPreprocess table layer.",
        ],
    }
