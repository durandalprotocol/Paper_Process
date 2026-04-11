from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from server.domain.models.upstream import (
    ParseInputManifestsAssetNormalizationRecord,
    PluginPreparedAssetsAssetNormalizationRecord,
    PluginPreprocessJobsAssetNormalizationRecord,
)
from server.infrastructure.clients.mineru_client import LocalMineruBundleClient
from server.infrastructure.storage.paper_assets import PaperAssetWorkspace


class PluginPreprocessService:
    def __init__(
        self,
        workspace: PaperAssetWorkspace | None = None,
        bundle_client: LocalMineruBundleClient | None = None,
    ) -> None:
        self.workspace = workspace or PaperAssetWorkspace.from_settings()
        self.bundle_client = bundle_client or LocalMineruBundleClient(self.workspace)

    def run(
        self, *, run_id: str, paper_id: str, repository
    ) -> ParseInputManifestsAssetNormalizationRecord:
        content_record = repository.get_paper_contents_content_acquisition(
            paper_id=paper_id
        )
        if not content_record:
            raise RuntimeError(f"missing_paper_contents:{paper_id}")
        pdf_path = self.workspace.content_pdf_path(paper_id)
        configured_pdf_path = str(content_record.get("pdf_object_key") or "") or None
        if configured_pdf_path:
            configured_path = Path(configured_pdf_path)
            pdf_path = (
                configured_path
                if configured_path.is_absolute()
                else self.workspace.root / configured_path
            )
        parse_root = self.workspace.parse_root(paper_id)
        bundle_inspection = (
            self.bundle_client.inspect_bundle(paper_id) if parse_root.exists() else None
        )
        bundle_complete = bool(
            bundle_inspection
            and bundle_inspection.parse_markdown_ready
            and bundle_inspection.parse_structured_ready
        )
        pdf_ready = pdf_path.exists()
        parse_eligible = bool(
            pdf_ready
            and str(content_record.get("source_basis") or "") == "full_text"
            and str(content_record.get("fetch_status") or "") == "full_text_ready"
        )
        reuse_decision = (
            "reuse_existing_bundle"
            if parse_eligible and bundle_complete
            else "parse_required"
            if parse_eligible
            else "blocked_missing_pdf"
        )
        degraded_flags = (
            {"parse_bundle_incomplete": True}
            if parse_eligible and parse_root.exists() and not bundle_complete
            else {}
        )
        manifest_payload = {
            "paper_id": paper_id,
            "source_basis": content_record.get("source_basis"),
            "fetch_status": content_record.get("fetch_status"),
            "normalized_pdf_path": (
                str(pdf_path.relative_to(self.workspace.root))
                if pdf_ready and pdf_path.is_relative_to(self.workspace.root)
                else str(pdf_path)
                if pdf_ready
                else None
            ),
            "normalized_asset_root": str(parse_root.parent),
            "target_parse_root": str(parse_root),
            "parse_eligible": parse_eligible,
            "parse_reuse_candidate": parse_eligible and bundle_complete,
            "parse_authority_required_files": [
                "full.md",
                "content_list_v2.json",
                "layout.json",
            ],
            "parse_authority_required_patterns": {
                "flat_content_lists": "*_content_list.json",
                "model_jsons": "*_model.json",
            },
            "parse_authority_required_directories": ["images"],
            "existing_bundle_inspection": (
                {
                    "parse_markdown_ready": bundle_inspection.parse_markdown_ready,
                    "parse_structured_ready": bundle_inspection.parse_structured_ready,
                    "structured_files": bundle_inspection.structured_files,
                    "files": bundle_inspection.files,
                }
                if bundle_inspection
                else None
            ),
        }
        prepared = PluginPreparedAssetsAssetNormalizationRecord(
            id=str(uuid4()),
            run_id=run_id,
            paper_id=paper_id,
            normalized_pdf_path=manifest_payload["normalized_pdf_path"],
            normalized_asset_root=manifest_payload["normalized_asset_root"],
            pdf_ready=pdf_ready,
            parse_reuse_candidate=bool(manifest_payload["parse_reuse_candidate"]),
            reuse_decision=reuse_decision,
            preprocess_flags={
                "asset_root_exists": parse_root.parent.exists(),
                "source_basis": content_record.get("source_basis"),
                "fetch_status": content_record.get("fetch_status"),
                "bundle_present": parse_root.exists(),
                "bundle_complete": bundle_complete,
            },
            degraded_flags=degraded_flags,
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
            notes="normalized parse input against DB-backed content and authority checks",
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
