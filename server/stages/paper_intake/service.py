from __future__ import annotations

from uuid import uuid4

from server.domain.enums.upstream import (
    ContentFetchStatus,
    ParseStatus,
    SelectionStatus,
)
from server.domain.models.upstream import (
    PaperContentsContentAcquisitionRecord,
    PapersPaperRetrievalRecord,
    RunPaperLinksPaperRetrievalRecord,
)
from server.infrastructure.storage.paper_assets import PaperAssetWorkspace


class PaperIntakeService:
    def __init__(
        self,
        retrieval_client,
        workspace: PaperAssetWorkspace | None = None,
    ) -> None:
        self.retrieval_client = retrieval_client
        self.workspace = workspace or PaperAssetWorkspace.from_settings()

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
        seeds = self.retrieval_client.search(
            query=query,
            limit=limit,
            prefer_paper_id=prefer_paper_id,
            paper_ids=paper_ids,
        )
        records: list[PapersPaperRetrievalRecord] = []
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
            repository.upsert_papers_paper_retrieval(paper)
            link = RunPaperLinksPaperRetrievalRecord(
                id=str(uuid4()),
                run_id=run_id,
                paper_id=paper.paper_id,
                source=seed.source,
                source_id=seed.source_id,
                retrieval_rank=rank,
                selection_status=SelectionStatus.INCLUDED,
                source_basis=seed.source_basis,
                content_status=(
                    ContentFetchStatus.FULL_TEXT_READY.value
                    if seed.pdf_path
                    else ContentFetchStatus.ABSTRACT_ONLY_READY.value
                ),
                parse_status=(
                    ParseStatus.PENDING if seed.pdf_path else ParseStatus.NOT_APPLICABLE
                ),
                extraction_status="pending",
                score_snapshot={
                    "query": query,
                    "retrieval_rank": rank,
                    "provider_payload_ref": seed.provider_payload_ref,
                },
                asset_reuse_status=(
                    "reused_existing_asset"
                    if seed.source == "local_paper_assets"
                    else "newly_retrieved_metadata"
                ),
            )
            repository.upsert_run_paper_links_paper_retrieval(link)
            content = PaperContentsContentAcquisitionRecord(
                id=str(uuid4()),
                paper_id=paper.paper_id,
                source_basis=seed.source_basis,
                abstract_text=seed.abstract,
                oa_url=seed.oa_url,
                pdf_object_key=seed.pdf_path,
                xml_object_key=None,
                fetch_status=(
                    ContentFetchStatus.FULL_TEXT_READY
                    if seed.pdf_path
                    else ContentFetchStatus.ABSTRACT_ONLY_READY
                ),
                provider=seed.source,
                provider_payload_ref=seed.provider_payload_ref,
            )
            repository.upsert_paper_contents_content_acquisition(content)
            self.workspace.write_content_payload(
                paper.paper_id,
                {
                    "paper_id": paper.paper_id,
                    "source_id": seed.source_id,
                    "source": seed.source,
                    "pmid": seed.pmid,
                    "pmcid": seed.pmcid,
                    "doi": seed.doi,
                    "title": seed.title,
                    "abstract_text": seed.abstract,
                    "journal": seed.journal,
                    "publication_date": seed.publication_date,
                    "source_basis": seed.source_basis,
                    "oa_url": seed.oa_url,
                    "pdf_object_key": seed.pdf_path,
                    "provider_payload_ref": seed.provider_payload_ref,
                },
            )
            records.append(paper)
        return records
