from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from server.domain.enums.upstream import ParseStatus
from server.domain.models.upstream import (
    PaperParsesMineruStructuredExtractionRecord,
    PaperParseResult,
    ParseBundlesMineruStructuredExtractionRecord,
)
from server.infrastructure.clients.mineru_client import MineruClientRouter
from server.infrastructure.storage.paper_assets import PaperAssetWorkspace


class PaperParseService:
    def __init__(
        self,
        mineru_router: MineruClientRouter,
        workspace: PaperAssetWorkspace | None = None,
    ) -> None:
        self.mineru_router = mineru_router
        self.workspace = workspace or PaperAssetWorkspace.from_settings()

    @staticmethod
    def _manifest_payload(inspection) -> dict[str, object]:
        return {
            "parse_provider": "mineru",
            "parse_task_id": inspection.parse_task_id,
            "parse_batch_id": inspection.parse_batch_id,
            "parse_markdown_ready": inspection.parse_markdown_ready,
            "parse_structured_ready": inspection.parse_structured_ready,
            "bundle_root": inspection.bundle_root,
            "result_zip_path": inspection.result_zip_path,
            "workspace_path": inspection.workspace_path,
            "files": inspection.files,
            "structured_files": inspection.structured_files,
            "image_count": inspection.image_count,
            "table_object_count": inspection.table_object_count,
            "block_object_count": inspection.block_object_count,
            "manifest_complete": inspection.manifest_complete,
        }

    def run(
        self,
        *,
        run_id: str,
        paper_id: str,
        repository,
        parse_reuse_candidate: bool = True,
    ) -> PaperParseResult:
        parse_input = repository.get_parse_input_manifests_asset_normalization(
            run_id=run_id,
            paper_id=paper_id,
        )
        if not parse_input:
            raise RuntimeError(f"missing_parse_input_manifest:{paper_id}")
        manifest_payload = parse_input.get("manifest_payload")
        if not isinstance(manifest_payload, dict):
            raise RuntimeError(f"invalid_parse_input_manifest:{paper_id}")
        content_record = repository.get_paper_contents_content_acquisition(
            paper_id=paper_id
        )
        if not isinstance(content_record, dict):
            raise RuntimeError(f"missing_paper_contents:{paper_id}")
        normalized_pdf_path = (
            str(manifest_payload.get("normalized_pdf_path") or "") or None
        )
        source_basis = str(manifest_payload.get("source_basis") or "")
        parse_eligible = bool(manifest_payload.get("parse_eligible"))
        parse_reuse_candidate = bool(parse_input.get("parse_reuse_candidate"))
        if normalized_pdf_path:
            configured_path = Path(normalized_pdf_path)
            if configured_path.is_absolute():
                pdf_path = configured_path
            else:
                workspace_relative = self.workspace.root / configured_path
                workspace_parent_relative = self.workspace.root.parent / configured_path
                pdf_path = (
                    workspace_relative
                    if workspace_relative.exists()
                    else workspace_parent_relative
                )
        else:
            pdf_path = self.workspace.content_pdf_path(paper_id)
        plan = self.mineru_router.plan(
            paper_id=paper_id,
            reuse_candidate=parse_reuse_candidate,
        )
        if plan.route == "local_reuse":
            inspection = self.mineru_router.local_client.inspect_bundle(paper_id)
            self.workspace.write_parse_manifest(
                paper_id, self._manifest_payload(inspection)
            )
            repository.update_run_paper_link_parse_status(
                run_id=run_id,
                paper_id=paper_id,
                parse_status=ParseStatus.REUSED.value
                if inspection.parse_structured_ready
                else ParseStatus.DEGRADED.value,
            )
        elif source_basis == "abstract_only":
            inspection_payload = self.workspace.materialize_abstract_stub_bundle(
                paper_id,
                title=str(
                    content_record.get("title") or f"Abstract-only paper {paper_id}"
                ),
                abstract_text=str(content_record.get("abstract_text") or ""),
                parse_provider="abstract_stub",
            )
            repository.update_run_paper_link_parse_status(
                run_id=run_id,
                paper_id=paper_id,
                parse_status=ParseStatus.READY.value,
            )
            inspection = self.mineru_router.local_client.inspect_bundle(paper_id)
            parse_record = PaperParsesMineruStructuredExtractionRecord(
                id=str(uuid4()),
                paper_id=paper_id,
                parse_provider=str(
                    inspection_payload.get("parse_provider") or "abstract_stub"
                ),
                parse_task_id=str(inspection_payload.get("parse_task_id") or "")
                or None,
                parse_batch_id=str(inspection_payload.get("parse_batch_id") or "")
                or None,
                parse_markdown_ready=True,
                parse_structured_ready=True,
                bundle_root=str(
                    inspection_payload.get("bundle_root") or inspection.bundle_root
                ),
                result_zip_path=str(
                    inspection_payload.get("result_zip_path")
                    or inspection.result_zip_path
                ),
                workspace_path=str(
                    inspection_payload.get("workspace_path")
                    or inspection.workspace_path
                ),
                files=list(inspection_payload.get("files") or inspection.files),
                structured_files=dict(
                    inspection_payload.get("structured_files")
                    or inspection.structured_files
                ),
            )
            repository.upsert_paper_parses_mineru_structured_extraction(parse_record)
            bundle = ParseBundlesMineruStructuredExtractionRecord(
                paper_id=paper_id,
                parse_provider=parse_record.parse_provider,
                parse_task_id=parse_record.parse_task_id,
                parse_batch_id=parse_record.parse_batch_id,
                parse_markdown_ready=True,
                parse_structured_ready=True,
                bundle_root=parse_record.bundle_root,
                result_zip_path=parse_record.result_zip_path,
                workspace_path=parse_record.workspace_path,
                files=parse_record.files,
                structured_files=parse_record.structured_files,
                image_count=int(inspection_payload.get("image_count") or 0),
                table_object_count=int(
                    inspection_payload.get("table_object_count") or 0
                ),
                block_object_count=int(
                    inspection_payload.get("block_object_count") or 0
                ),
            )
            repository.upsert_parse_bundles_mineru_structured_extraction(bundle)
            return PaperParseResult(
                paper_id=paper_id,
                parse_status=ParseStatus.READY,
                disposition="abstract_stub_ready",
                bundle=bundle,
            )
        elif not parse_eligible or source_basis != "full_text" or not pdf_path.exists():
            parse_status = (
                ParseStatus.NOT_APPLICABLE
                if source_basis != "full_text"
                else ParseStatus.MISSING_PDF
            )
            repository.update_run_paper_link_parse_status(
                run_id=run_id,
                paper_id=paper_id,
                parse_status=parse_status.value,
            )
            return PaperParseResult(
                paper_id=paper_id,
                parse_status=parse_status,
                disposition="skipped",
                reason=parse_status.value,
            )
        elif plan.route == "live_precise_upload":
            live_client = self.mineru_router.live_client
            batch = live_client.create_batch(file_name=pdf_path.name, data_id=paper_id)
            live_client.upload(
                upload_url=batch.upload_url, pdf_bytes=pdf_path.read_bytes()
            )
            final_status = live_client.poll(batch.batch_id)
            extract_result = (final_status.get("data") or {}).get(
                "extract_result"
            ) or []
            item = extract_result[0] if extract_result else {}
            zip_url = item.get("full_zip_url")
            if not zip_url:
                repository.update_run_paper_link_parse_status(
                    run_id=run_id,
                    paper_id=paper_id,
                    parse_status=ParseStatus.FAILED.value,
                )
                raise RuntimeError(ParseStatus.FAILED.value)
            zip_bytes = live_client.download(str(zip_url))
            parse_root = self.workspace.reset_parse_root(paper_id)
            self.workspace.write_bytes(parse_root / "result.zip", zip_bytes)
            self.workspace.extract_zip_to_parse_root(paper_id, zip_bytes)
            inspection = self.mineru_router.local_client.inspect_bundle(paper_id)
            inspection = inspection.__class__(
                bundle_root=inspection.bundle_root,
                workspace_path=inspection.workspace_path,
                result_zip_path=inspection.result_zip_path,
                files=inspection.files,
                structured_files=inspection.structured_files,
                image_count=inspection.image_count,
                table_object_count=inspection.table_object_count,
                block_object_count=inspection.block_object_count,
                parse_markdown_ready=inspection.parse_markdown_ready,
                parse_structured_ready=inspection.parse_structured_ready,
                parse_batch_id=inspection.parse_batch_id or batch.batch_id,
                parse_task_id=inspection.parse_task_id
                or str(item.get("task_id") or ""),
                manifest_complete=inspection.manifest_complete,
            )
            self.workspace.write_parse_manifest(
                paper_id, self._manifest_payload(inspection)
            )
            inspection = self.mineru_router.local_client.inspect_bundle(paper_id)
            self.workspace.write_parse_manifest(
                paper_id, self._manifest_payload(inspection)
            )
            repository.update_run_paper_link_parse_status(
                run_id=run_id,
                paper_id=paper_id,
                parse_status=ParseStatus.READY.value
                if inspection.parse_structured_ready
                else ParseStatus.DEGRADED.value,
            )
        else:
            raise RuntimeError(plan.reason)
        parse_record = PaperParsesMineruStructuredExtractionRecord(
            id=str(uuid4()),
            paper_id=paper_id,
            parse_provider="mineru",
            parse_task_id=inspection.parse_task_id,
            parse_batch_id=inspection.parse_batch_id,
            parse_markdown_ready=inspection.parse_markdown_ready,
            parse_structured_ready=inspection.parse_structured_ready,
            bundle_root=inspection.bundle_root,
            result_zip_path=inspection.result_zip_path,
            workspace_path=inspection.workspace_path,
            files=inspection.files,
            structured_files=inspection.structured_files,
        )
        repository.upsert_paper_parses_mineru_structured_extraction(parse_record)
        bundle = ParseBundlesMineruStructuredExtractionRecord(
            paper_id=paper_id,
            parse_provider="mineru",
            parse_task_id=inspection.parse_task_id,
            parse_batch_id=inspection.parse_batch_id,
            parse_markdown_ready=inspection.parse_markdown_ready,
            parse_structured_ready=inspection.parse_structured_ready,
            bundle_root=inspection.bundle_root,
            result_zip_path=inspection.result_zip_path,
            workspace_path=inspection.workspace_path,
            files=inspection.files,
            structured_files=inspection.structured_files,
            image_count=inspection.image_count,
            table_object_count=inspection.table_object_count,
            block_object_count=inspection.block_object_count,
        )
        repository.upsert_parse_bundles_mineru_structured_extraction(bundle)
        return PaperParseResult(
            paper_id=paper_id,
            parse_status=(
                ParseStatus.REUSED
                if plan.route == "local_reuse" and inspection.parse_structured_ready
                else ParseStatus.DEGRADED
                if plan.route == "local_reuse"
                else ParseStatus.READY
                if inspection.parse_structured_ready
                else ParseStatus.DEGRADED
            ),
            disposition="bundle_ready",
            bundle=bundle,
        )
