from __future__ import annotations

from uuid import uuid4

from server.domain.models.upstream import (
    PaperParsesMineruStructuredExtractionRecord,
    ParseBundlesMineruStructuredExtractionRecord,
)
from server.infrastructure.clients.mineru_client import MineruClientRouter


class PaperParseService:
    def __init__(self, mineru_router: MineruClientRouter) -> None:
        self.mineru_router = mineru_router

    def run(
        self,
        *,
        paper_id: str,
        repository,
        parse_reuse_candidate: bool = True,
    ) -> ParseBundlesMineruStructuredExtractionRecord:
        plan = self.mineru_router.plan(
            paper_id=paper_id, reuse_candidate=parse_reuse_candidate
        )
        if plan.route != "local_reuse":
            raise RuntimeError(plan.reason)
        inspection = self.mineru_router.local_client.inspect_bundle(paper_id)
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
