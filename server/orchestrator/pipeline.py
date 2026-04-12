from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from paper_claim_graph.db.connection import load_database_runtime_config
from server.core.settings import load_settings
from server.infrastructure.clients.local_retrieval import LocalPaperAssetRetrievalClient
from server.infrastructure.clients.mineru_client import (
    LocalMineruBundleClient,
    MineruClientRouter,
)
from server.infrastructure.db.models.upstream_authority import table_names
from server.infrastructure.db.repositories.upstream_authority import (
    InMemoryUpstreamAuthorityRepository,
    PostgresUpstreamAuthorityRepository,
)
from server.infrastructure.db.repositories.structured_preprocess import (
    InMemoryStructuredPreprocessRepository,
    PostgresStructuredPreprocessRepository,
)
from server.infrastructure.storage.paper_assets import PaperAssetWorkspace
from server.stages.paper_intake.service import PaperIntakeService
from server.stages.paper_parse.service import PaperParseService
from server.stages.plugin_preprocess.service import PluginPreprocessService
from server.stages.structured_preprocess.consumer import StructuredPreprocessConsumer


@dataclass
class ArchitectAdditionPipeline:
    repository: object
    structured_repository: object
    intake_service: PaperIntakeService
    preprocess_service: PluginPreprocessService
    parse_service: PaperParseService
    structured_consumer: StructuredPreprocessConsumer

    @classmethod
    def build(
        cls,
        *,
        paper_assets_root: Path | None = None,
        repository_mode: str | None = None,
    ) -> "ArchitectAdditionPipeline":
        settings = load_settings()
        resolved_paper_assets_root = paper_assets_root or settings.paper_assets_root
        runtime_root = None
        if resolved_paper_assets_root.resolve() == settings.paper_assets_root.resolve():
            runtime_root = settings.paper_assets_runtime_root
        workspace = PaperAssetWorkspace(
            resolved_paper_assets_root,
            runtime_root=runtime_root,
        )
        database_ready = load_database_runtime_config(strict=False).configured
        resolved_repository_mode = (
            repository_mode or settings.upstream_repository_mode
        ).lower()
        if resolved_repository_mode == "postgres" or (
            resolved_repository_mode == "auto" and database_ready
        ):
            repository: object = PostgresUpstreamAuthorityRepository()
            structured_repository: object = PostgresStructuredPreprocessRepository()
        else:
            repository = InMemoryUpstreamAuthorityRepository()
            structured_repository = InMemoryStructuredPreprocessRepository()
        return cls(
            repository=repository,
            structured_repository=structured_repository,
            intake_service=PaperIntakeService(
                LocalPaperAssetRetrievalClient(workspace)
            ),
            preprocess_service=PluginPreprocessService(workspace),
            parse_service=PaperParseService(
                MineruClientRouter(local_client=LocalMineruBundleClient(workspace)),
                workspace,
            ),
            structured_consumer=StructuredPreprocessConsumer(),
        )

    def seed_upstream_authority(
        self,
        *,
        run_id: str,
        query: str,
        paper_limit: int | None = None,
        prefer_paper_id: str | None = None,
        paper_ids: list[str] | None = None,
    ) -> dict[str, object]:
        resolved_limit = paper_limit or max(1, len(paper_ids or [])) or 1
        papers = self.intake_service.run(
            run_id=run_id,
            query=query,
            repository=self.repository,
            prefer_paper_id=prefer_paper_id,
            paper_ids=paper_ids,
            limit=resolved_limit,
        )
        processed_papers: list[dict[str, object]] = []
        for paper in papers:
            parse_input = self.preprocess_service.run(
                run_id=run_id,
                paper_id=paper.paper_id,
                repository=self.repository,
            )
            parse_result = self.parse_service.run(
                run_id=run_id,
                paper_id=paper.paper_id,
                repository=self.repository,
                parse_reuse_candidate=parse_input.parse_reuse_candidate,
            )
            processed_payload = {
                "paper_id": paper.paper_id,
                "parse_input_manifest_id": parse_input.input_manifest_id,
                "parse_disposition": parse_result.disposition,
                "parse_status": parse_result.parse_status.value,
                "parse_bundle_present": parse_result.has_bundle,
                "structured_preprocess_skipped": not parse_result.has_bundle,
                "structured_preprocess_skip_reason": (
                    parse_result.reason if not parse_result.has_bundle else None
                ),
            }
            if parse_result.bundle:
                from server.stages.structured_preprocess.provider_gateway import (
                    build_structured_preprocess_provider_context,
                )

                structured_outputs = self.structured_consumer.run(
                    run_id=run_id,
                    paper_id=paper.paper_id,
                    upstream_repository=self.repository,
                    repository=self.structured_repository,
                    provider_context=build_structured_preprocess_provider_context(),
                )
                processed_payload["structured_preprocess_preview"] = (
                    self.structured_consumer.preview(
                        paper_id=paper.paper_id,
                        upstream_repository=self.repository,
                    )
                )
                processed_payload["structured_preprocess_row_counts"] = (
                    structured_outputs.count_summary()
                )
            else:
                processed_payload["structured_preprocess_preview"] = None
                processed_payload["structured_preprocess_row_counts"] = {}
            processed_papers.append(processed_payload)
        return {
            "run_id": run_id,
            "matched_papers": len(processed_papers),
            "paper_ids": [item["paper_id"] for item in processed_papers],
            "processed_papers": processed_papers,
            "authority_tables": table_names(),
        }

    def run_demo(
        self, *, run_id: str, query: str, prefer_paper_id: str | None = None
    ) -> dict[str, object]:
        result = self.seed_upstream_authority(
            run_id=run_id,
            query=query,
            prefer_paper_id=prefer_paper_id,
        )
        if not result["matched_papers"]:
            return {
                "run_id": run_id,
                "query": query,
                "matched_papers": 0,
                "authority_tables": table_names(),
            }
        snapshot = self.repository.snapshot()
        return {
            "run_id": run_id,
            "query": query,
            "matched_papers": result["matched_papers"],
            "paper_id": result["paper_ids"][0],
            "authority_tables": table_names(),
            "repository_kind": type(self.repository).__name__,
            "mineru_settings": self.parse_service.mineru_router.summarize_settings(),
            "structured_preprocess_preview": result["processed_papers"][0][
                "structured_preprocess_preview"
            ],
            "structured_preprocess_row_counts": result["processed_papers"][0][
                "structured_preprocess_row_counts"
            ],
            "table_row_counts": {key: len(value) for key, value in snapshot.items()},
            "snapshot": snapshot,
        }
