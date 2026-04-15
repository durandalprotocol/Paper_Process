from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha1

from server.infrastructure.storage.paper_assets import PaperAssetWorkspace


@dataclass(frozen=True)
class RetrievedPaperSeed:
    paper_id: str
    source: str
    title: str
    abstract: str | None
    source_id: str | None
    journal: str | None
    publication_date: str | None
    source_basis: str
    provider_payload_ref: dict[str, object]
    pdf_path: str | None
    oa_url: str | None
    pmid: str | None = None
    pmcid: str | None = None
    doi: str | None = None

    @property
    def canonical_key(self) -> str:
        if self.pmid:
            return f"pmid:{self.pmid}"
        if self.pmcid:
            return f"pmcid:{self.pmcid}"
        if self.doi:
            return f"doi:{self.doi.lower()}"
        return f"title:{sha1(self.title.lower().encode('utf-8')).hexdigest()}"

    @property
    def dedup_hash(self) -> str:
        return sha1(
            "|".join(
                [
                    self.paper_id,
                    self.title,
                    self.abstract or "",
                    self.pmid or "",
                    self.pmcid or "",
                    self.doi or "",
                ]
            ).encode("utf-8")
        ).hexdigest()


class LocalPaperAssetRetrievalClient:
    source_name = "local_paper_assets"

    def __init__(self, workspace: PaperAssetWorkspace | None = None) -> None:
        self.workspace = workspace or PaperAssetWorkspace.from_settings()

    def search(
        self,
        *,
        query: str,
        limit: int = 1,
        prefer_paper_id: str | None = None,
        paper_ids: list[str] | None = None,
    ) -> list[RetrievedPaperSeed]:
        candidates: list[RetrievedPaperSeed] = []
        candidate_paper_ids: list[str]
        if prefer_paper_id:
            candidate_paper_ids = [prefer_paper_id]
        elif paper_ids is not None:
            candidate_paper_ids = [item for item in paper_ids if item]
        else:
            candidate_paper_ids = [
                path.name for path in self.workspace.root.iterdir() if path.is_dir()
            ]
        lowered = query.lower()
        explicit_paper_selection = prefer_paper_id is not None or paper_ids is not None
        for paper_id in candidate_paper_ids:
            content_path = self.workspace.content_json_path(paper_id)
            if not content_path.exists():
                continue
            payload = self.workspace.load_content_payload(paper_id)
            abstract = str(payload.get("abstract_text") or "") or None
            if (
                not explicit_paper_selection
                and lowered
                and abstract
                and lowered not in abstract.lower()
            ):
                continue
            title = str(payload.get("title") or f"Local paper asset {paper_id}")
            provider_payload_ref = payload.get("provider_payload_ref")
            candidates.append(
                RetrievedPaperSeed(
                    paper_id=paper_id,
                    source="local_paper_assets",
                    title=title,
                    abstract=abstract,
                    source_id=str(payload.get("source_id") or payload.get("pmid") or "")
                    or None,
                    journal=str(payload.get("journal") or "") or None,
                    publication_date=str(payload.get("publication_date") or "") or None,
                    source_basis=str(payload.get("source_basis") or "abstract_only"),
                    provider_payload_ref=provider_payload_ref
                    if isinstance(provider_payload_ref, dict)
                    else {},
                    pdf_path=str(payload.get("pdf_object_key") or "") or None,
                    oa_url=str(payload.get("oa_url") or "") or None,
                    pmid=str(payload.get("pmid") or "") or None,
                    pmcid=str(payload.get("pmcid") or "") or None,
                    doi=str(payload.get("doi") or "") or None,
                )
            )
            if len(candidates) >= limit:
                break
        return candidates
