from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from server.domain.enums.upstream import (
    ContentFetchStatus,
    ParseStatus,
    SelectionStatus,
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class PapersPaperRetrievalRecord:
    paper_id: str
    pmid: str | None
    pmcid: str | None
    doi: str | None
    title: str
    abstract: str | None
    journal: str | None
    publication_date: str | None
    canonical_key: str
    dedup_hash: str | None
    metadata_status: str
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class RunPaperLinksPaperRetrievalRecord:
    id: str
    run_id: str
    paper_id: str
    source: str
    source_id: str | None
    retrieval_rank: int
    selection_status: SelectionStatus
    source_basis: str
    content_status: str
    parse_status: ParseStatus
    extraction_status: str
    score_snapshot: dict[str, Any]
    asset_reuse_status: str
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["selection_status"] = self.selection_status.value
        payload["parse_status"] = self.parse_status.value
        return payload


@dataclass(slots=True)
class PaperContentsContentAcquisitionRecord:
    id: str
    paper_id: str
    source_basis: str
    abstract_text: str | None
    oa_url: str | None
    pdf_object_key: str | None
    xml_object_key: str | None
    fetch_status: ContentFetchStatus
    provider: str | None
    provider_payload_ref: dict[str, Any]
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["fetch_status"] = self.fetch_status.value
        return payload


@dataclass(slots=True)
class PluginPreparedAssetsAssetNormalizationRecord:
    id: str
    run_id: str
    paper_id: str
    normalized_pdf_path: str | None
    normalized_asset_root: str | None
    pdf_ready: bool
    parse_reuse_candidate: bool
    reuse_decision: str
    preprocess_flags: dict[str, Any]
    degraded_flags: dict[str, Any]
    input_manifest: dict[str, Any]
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PluginPreprocessJobsAssetNormalizationRecord:
    preprocess_job_id: str
    run_id: str
    paper_id: str
    inspection_status: str
    reuse_decision: str
    degraded_flags: dict[str, Any]
    notes: str | None
    completed_at: str

    @property
    def business_key(self) -> tuple[str, str]:
        return (self.run_id, self.paper_id)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ParseInputManifestsAssetNormalizationRecord:
    input_manifest_id: str
    run_id: str
    paper_id: str
    normalized_pdf_path: str | None
    normalized_asset_root: str | None
    parse_reuse_candidate: bool
    manifest_payload: dict[str, Any]
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PaperParsesMineruStructuredExtractionRecord:
    id: str
    paper_id: str
    parse_provider: str
    parse_task_id: str | None
    parse_batch_id: str | None
    parse_markdown_ready: bool
    parse_structured_ready: bool
    bundle_root: str
    result_zip_path: str | None
    workspace_path: str
    files: list[str]
    structured_files: dict[str, Any]
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ParseBundlesMineruStructuredExtractionRecord:
    paper_id: str
    parse_provider: str
    parse_task_id: str | None
    parse_batch_id: str | None
    parse_markdown_ready: bool
    parse_structured_ready: bool
    bundle_root: str
    result_zip_path: str | None
    workspace_path: str
    files: list[str]
    structured_files: dict[str, Any]
    image_count: int
    table_object_count: int
    block_object_count: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PaperParseResult:
    paper_id: str
    parse_status: ParseStatus
    disposition: str
    bundle: ParseBundlesMineruStructuredExtractionRecord | None = None
    reason: str | None = None

    @property
    def has_bundle(self) -> bool:
        return self.bundle is not None

    def to_dict(self) -> dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "parse_status": self.parse_status.value,
            "disposition": self.disposition,
            "bundle": self.bundle.to_dict() if self.bundle else None,
            "reason": self.reason,
        }


@dataclass(slots=True)
class StructuredPreprocessAuthoritySource:
    paper_id: str
    parse_provider: str
    parse_task_id: str | None
    parse_batch_id: str | None
    parse_markdown_ready: bool
    parse_structured_ready: bool
    bundle_root: str
    result_zip_path: str | None
    workspace_path: str
    files: list[str]
    structured_files: dict[str, Any]
    image_count: int
    table_object_count: int
    block_object_count: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
