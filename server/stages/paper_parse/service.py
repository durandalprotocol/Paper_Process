from __future__ import annotations

from uuid import uuid4

from server.domain.models.upstream import PaperParseRecord, ParseBundleRecord
from server.infrastructure.clients.mineru_client import LocalMineruBundleClient


class PaperParseService:
    def __init__(self, mineru_client: LocalMineruBundleClient) -> None:
        self.mineru_client = mineru_client

    def run(self, *, paper_id: str, repository) -> ParseBundleRecord:
        inspection = self.mineru_client.inspect_bundle(paper_id)
        parse_record = PaperParseRecord(
            id=str(uuid4()),
            paper_id=paper_id,
            parse_provider="mineru",
            parse_task_id=inspection.parse_task_id,
            parse_batch_id=inspection.parse_batch_id,
            parse_markdown_ready=inspection.parse_markdown_ready,
            parse_structured_ready=inspection.parse_structured_ready,
            workspace_ref=inspection.workspace_path,
        )
        repository.upsert_paper_parse(parse_record)
        bundle = ParseBundleRecord(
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
        repository.upsert_parse_bundle(bundle)
        return bundle
