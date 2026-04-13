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
        configured_pdf_path = str(content_record.get("pdf_object_key") or "") or None
        source_basis = str(content_record.get("source_basis") or "")
        fetch_status = str(content_record.get("fetch_status") or "")
        configured_path = self._resolve_pdf_path(configured_pdf_path)
        fallback_pdf_path = self.workspace.content_pdf_path(paper_id)
        configured_pdf_exists = bool(configured_path and configured_path.exists())
        fallback_pdf_exists = fallback_pdf_path.exists()
        authoritative_pdf_missing = bool(
            source_basis == "full_text"
            and fetch_status == "full_text_ready"
            and (not configured_pdf_path or not configured_pdf_exists)
        )
        source_pdf_path = configured_path if configured_pdf_exists else None
        normalized_pdf_path: str | None = None
        normalized_pdf_sha256: str | None = None
        if source_pdf_path:
            normalized_pdf = self.workspace.copy_pdf_to_normalized_path(
                paper_id, source_pdf_path
            )
            normalized_pdf_path = self._relative_or_absolute(normalized_pdf)
            normalized_pdf_sha256 = self.workspace.file_sha256(normalized_pdf)
        parse_root = self.workspace.parse_root(paper_id)
        historical_parse = repository.get_paper_parses_mineru_structured_extraction(
            paper_id=paper_id
        )
        historical_bundle = repository.get_parse_bundles_mineru_structured_extraction(
            paper_id=paper_id
        )
        existing_parse_manifest = {}
        if (
            parse_root.exists()
            or self.workspace.legacy_parse_manifest_path(paper_id).exists()
        ):
            try:
                existing_parse_manifest = self.workspace.load_parse_manifest(paper_id)
            except FileNotFoundError:
                existing_parse_manifest = {}
        bundle_inspection = (
            self.bundle_client.inspect_bundle(paper_id)
            if historical_parse or historical_bundle or parse_root.exists()
            else None
        )
        abstract_stub_bundle = self._is_abstract_stub_bundle(
            manifest_payload=existing_parse_manifest,
            parse_root=parse_root,
            paper_id=paper_id,
        )
        full_text_authority = bool(
            source_basis == "full_text" and fetch_status == "full_text_ready"
        )
        bundle_complete = bool(
            bundle_inspection
            and bundle_inspection.parse_markdown_ready
            and bundle_inspection.parse_structured_ready
        )
        full_text_parse_eligible = bool(
            full_text_authority
            and not authoritative_pdf_missing
            and normalized_pdf_path
        )
        parse_reuse_candidate = bool(
            full_text_parse_eligible and bundle_complete and not abstract_stub_bundle
        )
        parse_eligible = bool(full_text_parse_eligible or parse_reuse_candidate)
        reuse_decision = (
            "reuse_existing_bundle"
            if parse_reuse_candidate
            else "parse_required"
            if full_text_parse_eligible
            else "blocked_missing_pdf"
            if full_text_authority
            else "blocked_abstract_only"
        )
        inspection_status = (
            "reuse_ready"
            if reuse_decision == "reuse_existing_bundle"
            else "rerun_required"
            if reuse_decision == "parse_required"
            else "blocked"
        )
        degraded_flags: dict[str, bool] = {}
        if authoritative_pdf_missing:
            degraded_flags["pdf_missing"] = True
        if historical_parse and not bundle_complete:
            degraded_flags["parse_bundle_incomplete"] = True
        if historical_bundle and not historical_parse:
            degraded_flags["orphan_parse_bundle_record"] = True
        if bundle_complete and not full_text_authority:
            degraded_flags["bundle_present_but_not_authoritative_full_text"] = True
        if abstract_stub_bundle and full_text_authority:
            degraded_flags["abstract_stub_bundle_not_reusable_for_full_text"] = True
        manifest_payload = {
            "paper_id": paper_id,
            "source_basis": source_basis,
            "fetch_status": fetch_status,
            "pdf_object_key": configured_pdf_path,
            "pdf_object_key_exists": configured_pdf_exists,
            "content_pdf_fallback_path": self._relative_or_absolute(fallback_pdf_path),
            "content_pdf_fallback_exists": fallback_pdf_exists,
            "normalized_pdf_path": normalized_pdf_path,
            "normalized_pdf_sha256": normalized_pdf_sha256,
            "normalized_asset_root": self._relative_or_absolute(
                self.workspace.preprocess_root(paper_id)
            ),
            "target_parse_root": str(parse_root),
            "parse_eligible": parse_eligible,
            "parse_reuse_candidate": parse_reuse_candidate,
            "reuse_decision": reuse_decision,
            "inspection_status": inspection_status,
            "blocking_reason": "pdf_object_key_missing_or_unreadable"
            if authoritative_pdf_missing and not bundle_complete
            else "abstract_only_not_parse_eligible"
            if not full_text_authority
            else None,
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
            "historical_parse_record": historical_parse,
            "historical_parse_bundle_record": historical_bundle,
            "existing_bundle_inspection": (
                {
                    "parse_provider": existing_parse_manifest.get("parse_provider"),
                    "stub_kind": existing_parse_manifest.get("stub_kind"),
                    "parse_markdown_ready": bundle_inspection.parse_markdown_ready,
                    "parse_structured_ready": bundle_inspection.parse_structured_ready,
                    "structured_files": bundle_inspection.structured_files,
                    "files": bundle_inspection.files,
                    "result_zip_path": bundle_inspection.result_zip_path,
                }
                if bundle_inspection
                else None
            ),
        }
        prepared = PluginPreparedAssetsAssetNormalizationRecord(
            id=str(uuid4()),
            run_id=run_id,
            paper_id=paper_id,
            normalized_pdf_path=normalized_pdf_path,
            normalized_asset_root=manifest_payload["normalized_asset_root"],
            pdf_ready=bool(normalized_pdf_path),
            parse_reuse_candidate=bool(manifest_payload["parse_reuse_candidate"]),
            reuse_decision=reuse_decision,
            preprocess_flags={
                "asset_root_exists": self.workspace.preprocess_root(paper_id).exists(),
                "source_basis": source_basis,
                "fetch_status": fetch_status,
                "pdf_object_key_exists": configured_pdf_exists,
                "fallback_pdf_exists": fallback_pdf_exists,
                "historical_parse_record_present": bool(historical_parse),
                "historical_parse_bundle_present": bool(historical_bundle),
                "bundle_present": parse_root.exists(),
                "bundle_complete": bundle_complete,
                "full_text_authority": full_text_authority,
                "abstract_stub_bundle": abstract_stub_bundle,
            },
            degraded_flags=degraded_flags,
            input_manifest=manifest_payload,
        )
        repository.upsert_plugin_prepared_assets_asset_normalization(prepared)
        job = PluginPreprocessJobsAssetNormalizationRecord(
            preprocess_job_id=str(uuid4()),
            run_id=run_id,
            paper_id=paper_id,
            inspection_status=inspection_status,
            reuse_decision=prepared.reuse_decision,
            degraded_flags=prepared.degraded_flags,
            notes=(
                "validated DB-backed pdf_object_key, normalized parser input PDF, "
                "and checked MinerU parse authority completeness before reuse"
            ),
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

    def _resolve_pdf_path(self, configured_pdf_path: str | None) -> Path | None:
        if not configured_pdf_path:
            return None
        configured_path = Path(configured_pdf_path)
        if configured_path.is_absolute():
            return configured_path
        workspace_relative = self.workspace.root / configured_path
        if workspace_relative.exists():
            return workspace_relative
        workspace_parent_relative = self.workspace.root.parent / configured_path
        if workspace_parent_relative.exists():
            return workspace_parent_relative
        return workspace_relative

    def _relative_or_absolute(self, path: Path) -> str:
        if path.is_relative_to(self.workspace.root):
            return str(path.relative_to(self.workspace.root))
        repo_like_root = self.workspace.root.parent
        if path.is_relative_to(repo_like_root):
            return str(path.relative_to(repo_like_root))
        return str(path)

    @staticmethod
    def _is_abstract_stub_bundle(
        *,
        manifest_payload: dict[str, object],
        parse_root: Path,
        paper_id: str,
    ) -> bool:
        parse_provider = (
            str(manifest_payload.get("parse_provider") or "").strip().lower()
        )
        stub_kind = str(manifest_payload.get("stub_kind") or "").strip().lower()
        if parse_provider == "abstract_stub" or stub_kind == "abstract_only":
            return True
        full_markdown_path = parse_root / "full.md"
        if not full_markdown_path.exists():
            return False
        try:
            first_line = full_markdown_path.read_text(encoding="utf-8").splitlines()[0]
        except (UnicodeDecodeError, IndexError):
            return False
        return first_line.strip() == f"# Abstract-only paper {paper_id}"
