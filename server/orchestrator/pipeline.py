from __future__ import annotations

from dataclasses import dataclass

from server.infrastructure.clients.local_retrieval import LocalPaperAssetRetrievalClient
from server.infrastructure.clients.mineru_client import LocalMineruBundleClient
from server.infrastructure.db.models.upstream_authority import table_names
from server.infrastructure.db.repositories.upstream_authority import (
    InMemoryUpstreamAuthorityRepository,
)
from server.stages.paper_intake.service import PaperIntakeService
from server.stages.paper_parse.service import PaperParseService
from server.stages.plugin_preprocess.service import PluginPreprocessService
from server.stages.structured_preprocess.consumer import StructuredPreprocessConsumer


@dataclass
class ArchitectAdditionPipeline:
    repository: InMemoryUpstreamAuthorityRepository
    intake_service: PaperIntakeService
    preprocess_service: PluginPreprocessService
    parse_service: PaperParseService
    structured_consumer: StructuredPreprocessConsumer

    @classmethod
    def build(cls) -> "ArchitectAdditionPipeline":
        repository = InMemoryUpstreamAuthorityRepository()
        return cls(
            repository=repository,
            intake_service=PaperIntakeService(LocalPaperAssetRetrievalClient()),
            preprocess_service=PluginPreprocessService(),
            parse_service=PaperParseService(LocalMineruBundleClient()),
            structured_consumer=StructuredPreprocessConsumer(),
        )

    def run_demo(
        self, *, run_id: str, query: str, prefer_paper_id: str | None = None
    ) -> dict[str, object]:
        papers = self.intake_service.run(
            run_id=run_id,
            query=query,
            repository=self.repository,
            prefer_paper_id=prefer_paper_id,
        )
        if not papers:
            return {
                "run_id": run_id,
                "query": query,
                "matched_papers": 0,
                "authority_tables": table_names(),
            }
        paper_id = papers[0].paper_id
        parse_input = self.preprocess_service.run(
            run_id=run_id,
            paper_id=paper_id,
            repository=self.repository,
        )
        bundle = self.parse_service.run(paper_id=paper_id, repository=self.repository)
        structured_preview = self.structured_consumer.preview(bundle)
        snapshot = self.repository.snapshot()
        return {
            "run_id": run_id,
            "query": query,
            "matched_papers": len(papers),
            "paper_id": paper_id,
            "authority_tables": table_names(),
            "parse_input_manifest_id": parse_input.input_manifest_id,
            "structured_preprocess_preview": structured_preview,
            "table_row_counts": {key: len(value) for key, value in snapshot.items()},
            "snapshot": snapshot,
        }
