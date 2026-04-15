from __future__ import annotations

from uuid import uuid4

from server.domain.enums.upstream import ParseStatus, SelectionStatus
from server.domain.models.upstream import (
    PaperContentsContentAcquisitionRecord,
    PapersPaperRetrievalRecord,
    RunPaperLinksPaperRetrievalRecord,
)
from server.infrastructure.storage.paper_assets import PaperAssetWorkspace
from server.stages.paper_intake.content_acquisition import ContentAcquisitionService


class PaperIntakeBlockedError(RuntimeError):
    def __init__(self, *, retrieval_source: str, failure_reason: str) -> None:
        super().__init__(failure_reason)
        self.retrieval_source = retrieval_source
        self.failure_reason = failure_reason


class PaperIntakeService:
    def __init__(
        self,
        retrieval_client,
        workspace: PaperAssetWorkspace | None = None,
        content_acquisition_service: ContentAcquisitionService | None = None,
    ) -> None:
        self.retrieval_client = retrieval_client
        self.workspace = workspace or PaperAssetWorkspace.from_settings()
        self.content_acquisition_service = (
            content_acquisition_service or ContentAcquisitionService(self.workspace)
        )

    def run(
        self,
        *,
        run_id: str,
        query: str,
        repository,
        prefer_paper_id: str | None = None,
        paper_ids: list[str] | None = None,
        limit: int = 1,
    ) -> list[PapersPaperRetrievalRecord]:
        try:
            seeds = self.retrieval_client.search(
                query=query,
                limit=limit,
                prefer_paper_id=prefer_paper_id,
                paper_ids=paper_ids,
            )
        except Exception as exc:  # noqa: BLE001
            raise PaperIntakeBlockedError(
                retrieval_source=self.retrieval_source_name(),
                failure_reason=(
                    "paper_retrieval_blocked: "
                    f"retrieval_source={self.retrieval_source_name()} reason={exc}"
                ),
            ) from exc
        records: list[PapersPaperRetrievalRecord] = []
        current_paper_ids: list[str] = []
        for rank, seed in enumerate(seeds, start=1):
            existing_paper = None
            if hasattr(repository, "find_paper_by_canonical_key"):
                existing_paper = repository.find_paper_by_canonical_key(
                    seed.canonical_key
                )
            paper_id = (
                str(existing_paper.get("paper_id") or seed.paper_id)
                if isinstance(existing_paper, dict)
                else seed.paper_id
            )
            paper = PapersPaperRetrievalRecord(
                paper_id=paper_id,
                pmid=seed.pmid,
                pmcid=seed.pmcid,
                doi=seed.doi,
                title=seed.title,
                abstract=seed.abstract,
                journal=seed.journal,
                publication_date=seed.publication_date,
                canonical_key=seed.canonical_key,
                dedup_hash=seed.dedup_hash,
                metadata_status="retrieved",
            )
            existing_content = None
            if hasattr(repository, "get_paper_contents_content_acquisition"):
                existing_content = repository.get_paper_contents_content_acquisition(
                    paper_id=paper.paper_id
                )
            acquisition = self.content_acquisition_service.acquire(
                paper=paper,
                seed=seed,
                existing_content=existing_content,
            )
            paper = acquisition.paper
            repository.upsert_papers_paper_retrieval(paper)
            link = RunPaperLinksPaperRetrievalRecord(
                id=str(uuid4()),
                run_id=run_id,
                paper_id=paper.paper_id,
                source=seed.source,
                source_id=seed.source_id,
                retrieval_rank=rank,
                selection_status=SelectionStatus.INCLUDED,
                source_basis=acquisition.content_record.source_basis,
                content_status=acquisition.content_status,
                parse_status=acquisition.parse_status,
                extraction_status="pending",
                score_snapshot={
                    "query": query,
                    "retrieval_rank": rank,
                    "provider_payload_ref": seed.provider_payload_ref,
                },
                asset_reuse_status=acquisition.asset_reuse_status,
            )
            repository.upsert_run_paper_links_paper_retrieval(link)
            content: PaperContentsContentAcquisitionRecord = acquisition.content_record
            repository.upsert_paper_contents_content_acquisition(content)
            self.workspace.write_content_payload(
                paper.paper_id,
                {
                    "paper_id": paper.paper_id,
                    "source_id": seed.source_id,
                    "source": seed.source,
                    "pmid": seed.pmid,
                    "pmcid": paper.pmcid,
                    "doi": seed.doi,
                    "title": seed.title,
                    "abstract_text": seed.abstract,
                    "journal": seed.journal,
                    "publication_date": seed.publication_date,
                    "source_basis": content.source_basis,
                    "fetch_status": content.fetch_status.value,
                    "oa_url": content.oa_url,
                    "pdf_object_key": content.pdf_object_key,
                    "provider": content.provider,
                    "provider_payload_ref": content.provider_payload_ref,
                },
            )
            records.append(paper)
            current_paper_ids.append(paper.paper_id)
        if hasattr(repository, "prune_run_paper_links_paper_retrieval"):
            repository.prune_run_paper_links_paper_retrieval(
                run_id=run_id,
                paper_ids=current_paper_ids,
            )
        return records

    def retrieval_source_name(self) -> str:
        return str(getattr(self.retrieval_client, "source_name", "pubmed") or "pubmed")
