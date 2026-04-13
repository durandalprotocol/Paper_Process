from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from server.domain.enums.upstream import ContentFetchStatus, ParseStatus
from server.domain.models.upstream import (
    PaperContentsContentAcquisitionRecord,
    PapersPaperRetrievalRecord,
)
from server.infrastructure.clients.local_retrieval import RetrievedPaperSeed
from server.infrastructure.clients.open_access_pdf_client import OpenAccessPdfClient
from server.infrastructure.clients.pmc_client import PmcContentClient
from server.infrastructure.storage.paper_assets import PaperAssetWorkspace


@dataclass(slots=True)
class ContentAcquisitionOutcome:
    paper: PapersPaperRetrievalRecord
    content_record: PaperContentsContentAcquisitionRecord
    content_status: str
    parse_status: ParseStatus
    asset_reuse_status: str


class ContentAcquisitionService:
    def __init__(
        self,
        workspace: PaperAssetWorkspace | None = None,
        pmc_client: PmcContentClient | None = None,
        open_access_pdf_client: OpenAccessPdfClient | None = None,
    ) -> None:
        self.workspace = workspace or PaperAssetWorkspace.from_settings()
        self.pmc_client = pmc_client or PmcContentClient()
        self.open_access_pdf_client = open_access_pdf_client or OpenAccessPdfClient()

    def acquire(
        self,
        *,
        paper: PapersPaperRetrievalRecord,
        seed: RetrievedPaperSeed,
        existing_content: dict[str, object] | None = None,
    ) -> ContentAcquisitionOutcome:
        reused_record = self._resolve_existing_full_text_record(
            paper_id=paper.paper_id,
            existing_content=existing_content,
        )
        if reused_record is not None:
            reused_pmcid = str(reused_record.get("pmcid") or "") or None
            if reused_pmcid and reused_pmcid != paper.pmcid:
                paper = self._replace_pmcid(paper, reused_pmcid)
            content_record = PaperContentsContentAcquisitionRecord(
                id=str(reused_record.get("id") or paper.paper_id),
                paper_id=paper.paper_id,
                source_basis="full_text",
                abstract_text=paper.abstract,
                oa_url=str(reused_record.get("oa_url") or "") or None,
                pdf_object_key=str(reused_record.get("pdf_object_key") or "") or None,
                xml_object_key=str(reused_record.get("xml_object_key") or "") or None,
                fetch_status=ContentFetchStatus.FULL_TEXT_READY,
                provider=str(reused_record.get("provider") or "paper_assets") or None,
                provider_payload_ref={
                    **self._provider_payload(seed),
                    "content_acquisition": {
                        "mode": "reuse_existing_full_text_asset",
                        "reused_pdf_object_key": reused_record.get("pdf_object_key"),
                    },
                },
            )
            return ContentAcquisitionOutcome(
                paper=paper,
                content_record=content_record,
                content_status=ContentFetchStatus.FULL_TEXT_READY.value,
                parse_status=ParseStatus.PENDING,
                asset_reuse_status="reused_existing_asset",
            )

        record, acquisition_meta = self._fetch_from_pmc(paper=paper, seed=seed)
        resolved_pmcid = str(acquisition_meta.get("pmcid") or "") or None
        if resolved_pmcid and resolved_pmcid != paper.pmcid:
            paper = self._replace_pmcid(paper, resolved_pmcid)
        content_record = PaperContentsContentAcquisitionRecord(
            id=paper.paper_id,
            paper_id=paper.paper_id,
            source_basis=str(record["source_basis"]),
            abstract_text=paper.abstract,
            oa_url=record["oa_url"],
            pdf_object_key=record["pdf_object_key"],
            xml_object_key=None,
            fetch_status=record["fetch_status"],
            provider=record["provider"],
            provider_payload_ref={
                **self._provider_payload(seed),
                "content_acquisition": acquisition_meta,
            },
        )
        is_full_text = content_record.fetch_status == ContentFetchStatus.FULL_TEXT_READY
        return ContentAcquisitionOutcome(
            paper=paper,
            content_record=content_record,
            content_status=content_record.fetch_status.value,
            parse_status=ParseStatus.PENDING
            if is_full_text
            else ParseStatus.NOT_APPLICABLE,
            asset_reuse_status=(
                "newly_fetched_full_text"
                if is_full_text
                else "metadata_only_content_acquisition"
            ),
        )

    def _resolve_existing_full_text_record(
        self,
        *,
        paper_id: str,
        existing_content: dict[str, object] | None,
    ) -> dict[str, object] | None:
        candidates: list[dict[str, object]] = []
        if isinstance(existing_content, dict):
            candidates.append(existing_content)
        content_path = self.workspace.content_json_path(paper_id)
        if content_path.exists():
            payload = self.workspace.load_content_payload(paper_id)
            if isinstance(payload, dict):
                candidates.append(payload)
        for payload in candidates:
            if str(payload.get("source_basis") or "") != "full_text":
                continue
            if (
                str(payload.get("fetch_status") or "")
                != ContentFetchStatus.FULL_TEXT_READY.value
            ):
                continue
            resolved_pdf_path = self._resolve_pdf_path(
                str(payload.get("pdf_object_key") or "") or None
            )
            if resolved_pdf_path and resolved_pdf_path.exists():
                resolved = dict(payload)
                resolved["pdf_object_key"] = self._relative_or_absolute(
                    resolved_pdf_path
                )
                return resolved
        return None

    def _fetch_from_pmc(
        self,
        *,
        paper: PapersPaperRetrievalRecord,
        seed: RetrievedPaperSeed,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        attempted_ids = {
            "pmid": paper.pmid,
            "pmcid": paper.pmcid,
            "doi": paper.doi,
        }
        mapping_payload: dict[str, Any] = {}
        fallback_reason = "pmc_mapping_missing"
        try:
            mapping_payload = self.pmc_client.resolve_record(
                pmid=paper.pmid,
                pmcid=paper.pmcid,
                doi=paper.doi,
            )
        except Exception as exc:  # noqa: BLE001
            fallback_reason = f"pmc_mapping_failed:{type(exc).__name__}"
            mapping_payload = {"error": str(exc)}
        resolved_pmcid = (
            str(mapping_payload.get("pmcid") or paper.pmcid or seed.pmcid or "").strip()
            or None
        )
        if resolved_pmcid:
            try:
                pdf_bytes = self.pmc_client.fetch_pdf(resolved_pmcid)
                pdf_path = self.workspace.write_bytes(
                    self.workspace.content_pdf_path(paper.paper_id), pdf_bytes
                )
                return (
                    {
                        "source_basis": "full_text",
                        "oa_url": f"https://pmc.ncbi.nlm.nih.gov/articles/{resolved_pmcid}/",
                        "pdf_object_key": self._relative_or_absolute(pdf_path),
                        "fetch_status": ContentFetchStatus.FULL_TEXT_READY,
                        "provider": "pmc",
                    },
                    {
                        "mode": "pmc_full_text_fetch",
                        "pmcid": resolved_pmcid,
                        "attempted_ids": attempted_ids,
                        "mapping": mapping_payload,
                    },
                )
            except Exception as exc:  # noqa: BLE001
                fallback_reason = f"pmc_pdf_fetch_failed:{type(exc).__name__}"
                mapping_payload = {
                    "mapping": mapping_payload,
                    "pdf_fetch_error": str(exc),
                }
        try:
            pdf_bytes, oa_meta = self.open_access_pdf_client.fetch_pdf(
                doi=paper.doi,
                oa_url=seed.oa_url,
            )
            pdf_path = self.workspace.write_bytes(
                self.workspace.content_pdf_path(paper.paper_id), pdf_bytes
            )
            return (
                {
                    "source_basis": "full_text",
                    "oa_url": str(oa_meta.get("landing_url") or seed.oa_url or "")
                    or None,
                    "pdf_object_key": self._relative_or_absolute(pdf_path),
                    "fetch_status": ContentFetchStatus.FULL_TEXT_READY,
                    "provider": "open_access_pdf",
                },
                {
                    "mode": "open_access_pdf_fetch",
                    "pmcid": resolved_pmcid,
                    "attempted_ids": attempted_ids,
                    "fallback_reason": fallback_reason,
                    "mapping": mapping_payload,
                    "open_access": oa_meta,
                },
            )
        except Exception as exc:  # noqa: BLE001
            return (
                {
                    "source_basis": "abstract_only",
                    "oa_url": None,
                    "pdf_object_key": None,
                    "fetch_status": ContentFetchStatus.ABSTRACT_ONLY_READY,
                    "provider": "pubmed",
                },
                {
                    "mode": "abstract_only_fallback",
                    "pmcid": resolved_pmcid,
                    "attempted_ids": attempted_ids,
                    "fallback_reason": fallback_reason,
                    "mapping": mapping_payload,
                    "open_access_error": f"{type(exc).__name__}:{exc}",
                },
            )

    @staticmethod
    def _replace_pmcid(
        paper: PapersPaperRetrievalRecord, pmcid: str
    ) -> PapersPaperRetrievalRecord:
        return PapersPaperRetrievalRecord(
            paper_id=paper.paper_id,
            pmid=paper.pmid,
            pmcid=pmcid,
            doi=paper.doi,
            title=paper.title,
            abstract=paper.abstract,
            journal=paper.journal,
            publication_date=paper.publication_date,
            canonical_key=paper.canonical_key,
            dedup_hash=paper.dedup_hash,
            metadata_status=paper.metadata_status,
            created_at=paper.created_at,
            updated_at=paper.updated_at,
        )

    @staticmethod
    def _provider_payload(seed: RetrievedPaperSeed) -> dict[str, object]:
        payload = seed.provider_payload_ref
        return dict(payload) if isinstance(payload, dict) else {}

    def _resolve_pdf_path(self, configured_pdf_path: str | None) -> Path | None:
        if not configured_pdf_path:
            return None
        configured_path = Path(configured_pdf_path)
        if configured_path.is_absolute():
            return configured_path
        workspace_relative = self.workspace.root / configured_path
        if workspace_relative.exists():
            return workspace_relative
        workspace_parent_relative = self.workspace.root.parent / configured_path
        if workspace_parent_relative.exists():
            return workspace_parent_relative
        return workspace_relative

    def _relative_or_absolute(self, path: Path) -> str:
        if path.is_relative_to(self.workspace.root):
            return str(path.relative_to(self.workspace.root))
        repo_like_root = self.workspace.root.parent
        if path.is_relative_to(repo_like_root):
            return str(path.relative_to(repo_like_root))
        return str(path)
