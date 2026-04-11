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
        normalized_pdf_path = (
            str(manifest_payload.get("normalized_pdf_path") or "") or None
        )
        source_basis = str(manifest_payload.get("source_basis") or "")
        parse_eligible = bool(manifest_payload.get("parse_eligible"))
        if normalized_pdf_path:
            configured_path = Path(normalized_pdf_path)
            pdf_path = (
                configured_path
                if configured_path.is_absolute()
                else self.workspace.root / configured_path
            )
        else:
            pdf_path = self.workspace.content_pdf_path(paper_id)
        if not parse_eligible or source_basis != "full_text" or not pdf_path.exists():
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
        plan = self.mineru_router.plan(
            paper_id=paper_id,
            reuse_candidate=parse_reuse_candidate
            and bool(parse_input.get("parse_reuse_candidate")),
        )
        if plan.route == "local_reuse":
            inspection = self.mineru_router.local_client.inspect_bundle(paper_id)
            self.workspace.write_parse_manifest(
                paper_id,
                {
                    "parse_provider": "mineru",
                    "parse_task_id": inspection.parse_task_id,
                    "parse_batch_id": inspection.parse_batch_id,
                    "parse_markdown_ready": inspection.parse_markdown_ready,
                    "parse_structured_ready": inspection.parse_structured_ready,
                    "result_zip_path": inspection.result_zip_path,
                    "workspace_path": inspection.workspace_path,
                    "files": inspection.files,
                    "structured_files": inspection.structured_files,
                    "image_count": inspection.image_count,
                    "table_object_count": inspection.table_object_count,
                    "block_object_count": inspection.block_object_count,
                },
            )
            repository.update_run_paper_link_parse_status(
                run_id=run_id,
                paper_id=paper_id,
                parse_status=ParseStatus.REUSED.value
                if inspection.parse_structured_ready
                else ParseStatus.DEGRADED.value,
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
            result_zip_path = self.workspace.write_bytes(
                self.workspace.parse_root(paper_id) / "result.zip", zip_bytes
            )
            files = live_client.extract(
                zip_bytes=zip_bytes, destination=self.workspace.parse_root(paper_id)
            )
            inspection = self.mineru_router.local_client.inspect_bundle(paper_id)
            self.workspace.write_parse_manifest(
                paper_id,
                {
                    "parse_provider": "mineru",
                    "parse_task_id": inspection.parse_task_id or item.get("task_id"),
                    "parse_batch_id": inspection.parse_batch_id or batch.batch_id,
                    "parse_markdown_ready": inspection.parse_markdown_ready,
                    "parse_structured_ready": inspection.parse_structured_ready,
                    "result_zip_path": str(result_zip_path),
                    "workspace_path": inspection.workspace_path,
                    "files": files,
                    "structured_files": inspection.structured_files,
                    "image_count": inspection.image_count,
                    "table_object_count": inspection.table_object_count,
                    "block_object_count": inspection.block_object_count,
                },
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
            workspace_ref=inspection.workspace_path,
        )
        repository.upsert_paper_parses_mineru_structured_extraction(parse_record)
        bundle = ParseBundlesMineruStructuredExtractionRecord(
            paper_id=paper_id,
            parse_provider="mineru",
            parse_task_id=inspection.parse_task_id,
            parse_batch_id=inspection.parse_batch_id,
            parse_markdown_ready=inspection.parse_markdown_ready,
            parse_structured_ready=inspection.parse_structured_ready,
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
