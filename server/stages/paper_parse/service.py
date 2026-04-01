from __future__ import annotations

from uuid import uuid4

from server.domain.models.upstream import (
    PaperParsesMineruStructuredExtractionRecord,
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
    ) -> ParseBundlesMineruStructuredExtractionRecord:
        plan = self.mineru_router.plan(
            paper_id=paper_id, reuse_candidate=parse_reuse_candidate
        )
        if plan.route == "local_reuse":
            inspection = self.mineru_router.local_client.inspect_bundle(paper_id)
        elif plan.route == "live_precise_upload":
            pdf_path = self.workspace.content_pdf_path(paper_id)
            if not pdf_path.exists():
                repository.update_run_paper_link_parse_status(
                    run_id=run_id, paper_id=paper_id, parse_status="missing_pdf"
                )
                raise RuntimeError("missing_pdf")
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
                    run_id=run_id, paper_id=paper_id, parse_status="failed"
                )
                raise RuntimeError("failed")
            zip_bytes = live_client.download(str(zip_url))
            result_zip_path = self.workspace.write_bytes(
                self.workspace.parse_root(paper_id) / "result.zip", zip_bytes
            )
            files = live_client.extract(
                zip_bytes=zip_bytes, destination=self.workspace.parse_root(paper_id)
            )
            manifest = {
                "parse_provider": "mineru",
                "parse_task_id": item.get("task_id"),
                "parse_batch_id": batch.batch_id,
                "parse_markdown_ready": "full.md" in files,
                "parse_structured_ready": any(
                    name.endswith("_model.json")
                    or name in {"content_list_v2.json", "layout.json"}
                    for name in files
                ),
                "result_zip_path": str(result_zip_path),
                "workspace_path": str(self.workspace.parse_root(paper_id)),
                "files": files,
            }
            self.workspace.write_parse_manifest(paper_id, manifest)
            inspection = self.mineru_router.local_client.inspect_bundle(paper_id)
            repository.update_run_paper_link_parse_status(
                run_id=run_id,
                paper_id=paper_id,
                parse_status="ready"
                if inspection.parse_structured_ready
                else "degraded",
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
        return bundle
