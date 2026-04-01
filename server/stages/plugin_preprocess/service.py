from __future__ import annotations

from uuid import uuid4

from server.domain.models.upstream import (
    ParseInputManifestsAssetNormalizationRecord,
    PluginPreparedAssetsAssetNormalizationRecord,
    PluginPreprocessJobsAssetNormalizationRecord,
)
from server.infrastructure.storage.paper_assets import PaperAssetWorkspace


class PluginPreprocessService:
    def __init__(self, workspace: PaperAssetWorkspace | None = None) -> None:
        self.workspace = workspace or PaperAssetWorkspace.from_settings()

    def run(
        self, *, run_id: str, paper_id: str, repository
    ) -> ParseInputManifestsAssetNormalizationRecord:
        pdf_path = self.workspace.content_pdf_path(paper_id)
        parse_root = self.workspace.parse_root(paper_id)
        manifest_payload = {
            "paper_id": paper_id,
            "normalized_pdf_path": str(pdf_path) if pdf_path.exists() else None,
            "normalized_asset_root": str(parse_root.parent),
            "target_parse_root": str(parse_root),
            "parse_authority_required_files": [
                "full.md",
                "content_list_v2.json",
                "layout.json",
            ],
        }
        prepared = PluginPreparedAssetsAssetNormalizationRecord(
            id=str(uuid4()),
            run_id=run_id,
            paper_id=paper_id,
            normalized_pdf_path=manifest_payload["normalized_pdf_path"],
            normalized_asset_root=manifest_payload["normalized_asset_root"],
            pdf_ready=pdf_path.exists(),
            parse_reuse_candidate=parse_root.exists(),
            reuse_decision="reuse_existing_bundle"
            if parse_root.exists()
            else "parse_required",
            preprocess_flags={"asset_root_exists": parse_root.parent.exists()},
            degraded_flags={},
            input_manifest=manifest_payload,
        )
        repository.upsert_plugin_prepared_assets_asset_normalization(prepared)
        job = PluginPreprocessJobsAssetNormalizationRecord(
            preprocess_job_id=str(uuid4()),
            run_id=run_id,
            paper_id=paper_id,
            inspection_status="completed",
            reuse_decision=prepared.reuse_decision,
            degraded_flags=prepared.degraded_flags,
            notes="normalized existing paper-assets layout for parse authority",
            completed_at=prepared.updated_at,
        )
        repository.upsert_plugin_preprocess_jobs_asset_normalization(job)
        input_manifest = ParseInputManifestsAssetNormalizationRecord(
            input_manifest_id=str(uuid4()),
            run_id=run_id,
            paper_id=paper_id,
            normalized_pdf_path=prepared.normalized_pdf_path,
            normalized_asset_root=prepared.normalized_asset_root,
            parse_reuse_candidate=prepared.parse_reuse_candidate,
            manifest_payload=manifest_payload,
        )
        repository.upsert_parse_input_manifests_asset_normalization(input_manifest)
        return input_manifest
