from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class CanonicalTextNodesPhysicalSplittingRecord:
    canonical_text_node_id: str
    run_id: str
    paper_id: str
    page_index: int
    node_order: int
    node_type: str
    raw_text: str
    bbox_norm: dict[str, Any]
    line_spans: list[dict[str, Any]]
    source_refs: list[dict[str, Any]]
    linked_table_bundle_ids: list[str]
    linked_image_bundle_ids: list[str]
    payload: dict[str, Any]
    char_start: int | None = None
    char_end: int | None = None
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    @property
    def block_id(self) -> str:
        return self.canonical_text_node_id

    @property
    def block_index(self) -> int:
        return self.node_order

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CanonicalTableBundlesPhysicalSplittingRecord:
    canonical_table_bundle_id: str
    run_id: str
    paper_id: str
    page_index: int
    table_order: int
    raw_html: str
    caption_text: str | None
    footnote_text: str | None
    image_path: str | None
    bbox_norm: dict[str, Any]
    source_refs: list[dict[str, Any]]
    linkage_status: str
    payload: dict[str, Any]
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    @property
    def raw_table_id(self) -> str:
        return self.canonical_table_bundle_id

    @property
    def caption(self) -> str | None:
        return self.caption_text

    @property
    def block_id(self) -> str | None:
        return self.payload.get("source_text_node_id")

    @property
    def table_index(self) -> int:
        return self.table_order

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CanonicalImageBundlesPhysicalSplittingRecord:
    canonical_image_bundle_id: str
    run_id: str
    paper_id: str
    page_index: int
    image_order: int
    image_path: str | None
    caption_text: str | None
    footnote_text: str | None
    bbox_norm: dict[str, Any]
    nearby_text_refs: list[str]
    source_refs: list[dict[str, Any]]
    linkage_status: str
    payload: dict[str, Any]
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    @property
    def raw_image_id(self) -> str:
        return self.canonical_image_bundle_id

    @property
    def file_path(self) -> str:
        return str(self.image_path or "")

    @property
    def caption(self) -> str | None:
        return self.caption_text

    @property
    def block_id(self) -> str | None:
        return self.payload.get("source_text_node_id")

    @property
    def image_index(self) -> int:
        return self.image_order

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class BlockIndexPhysicalSplittingRecord:
    id: str
    run_id: str
    paper_id: str
    ref_type: str
    ref_id: str
    position: int
    page_index: int
    bbox_norm: dict[str, Any]
    source_refs: list[dict[str, Any]]
    payload: dict[str, Any]
    created_at: str = field(default_factory=utc_now)

    @property
    def block_id(self) -> str | None:
        return self.payload.get("source_text_node_id")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CleanTextsTextCleaningRecord:
    clean_text_id: str
    run_id: str
    paper_id: str
    canonical_text_node_id: str
    cleaned_text: str
    section_type: str
    priority: int
    analytical_value: str
    content_nature: str
    table_slots: list[dict[str, Any]]
    figure_slots: list[dict[str, Any]]
    payload: dict[str, Any]
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    @property
    def block_id(self) -> str:
        return self.canonical_text_node_id

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CleanTablesTableStructuringRecord:
    clean_table_id: str
    run_id: str
    paper_id: str
    canonical_table_bundle_id: str
    table_type: str
    caption: str | None
    summary: str
    structured_data: dict[str, Any]
    key_datapoints: list[str]
    text_rendering: str
    payload: dict[str, Any]
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    @property
    def raw_table_id(self) -> str:
        return self.canonical_table_bundle_id

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CleanImagesImageUnderstandingRecord:
    clean_image_id: str
    run_id: str
    paper_id: str
    canonical_image_bundle_id: str
    figure_type: str
    has_data: bool
    description: str
    structured_data: dict[str, Any]
    key_datapoints: list[str]
    text_rendering: str
    extraction_confidence: float
    payload: dict[str, Any]
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    @property
    def raw_image_id(self) -> str:
        return self.canonical_image_bundle_id

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class FusedChunksChunkFusionRecord:
    chunk_id: str
    run_id: str
    paper_id: str
    chunk_order: int
    chunk_type: str
    chunk_text: str
    section_type: str
    priority: int
    has_stats: bool
    source_text_node_ids: list[str]
    source_table_bundle_ids: list[str]
    source_image_bundle_ids: list[str]
    provenance_refs: list[dict[str, Any]]
    payload: dict[str, Any]
    raw_text: str = ""
    analytical_value: str = "medium"
    content_nature: str = "narrative"
    char_start: int | None = None
    char_end: int | None = None
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    @property
    def block_id(self) -> str:
        if self.source_text_node_ids:
            return self.source_text_node_ids[0]
        return str(self.payload.get("primary_text_node_id") or "")

    @property
    def fused_text(self) -> str:
        return self.chunk_text

    @property
    def embedded_tables(self) -> list[str]:
        return self.source_table_bundle_ids

    @property
    def embedded_figures(self) -> list[str]:
        return self.source_image_bundle_ids

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CrossSourceFlagsCrossSourceValidationRecord:
    flag_id: str
    run_id: str
    paper_id: str
    chunk_ref: str
    text_node_refs: list[str]
    table_bundle_refs: list[str]
    image_bundle_refs: list[str]
    data_point: str
    text_value: str | None
    table_value: str | None
    figure_value: str | None
    status: str
    note: str
    payload: dict[str, Any]
    created_at: str = field(default_factory=utc_now)

    @property
    def chunk_id(self) -> str:
        return self.chunk_ref

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class StructuredPreprocessOutputSet:
    canonical_text_nodes: list[CanonicalTextNodesPhysicalSplittingRecord]
    canonical_table_bundles: list[CanonicalTableBundlesPhysicalSplittingRecord]
    canonical_image_bundles: list[CanonicalImageBundlesPhysicalSplittingRecord]
    block_index: list[BlockIndexPhysicalSplittingRecord]
    clean_texts: list[CleanTextsTextCleaningRecord]
    clean_tables: list[CleanTablesTableStructuringRecord]
    clean_images: list[CleanImagesImageUnderstandingRecord]
    fused_chunks: list[FusedChunksChunkFusionRecord]
    cross_source_flags: list[CrossSourceFlagsCrossSourceValidationRecord]

    @property
    def text_blocks(self) -> list[CanonicalTextNodesPhysicalSplittingRecord]:
        return self.canonical_text_nodes

    @property
    def raw_tables(self) -> list[CanonicalTableBundlesPhysicalSplittingRecord]:
        return self.canonical_table_bundles

    @property
    def raw_images(self) -> list[CanonicalImageBundlesPhysicalSplittingRecord]:
        return self.canonical_image_bundles

    def count_summary(self) -> dict[str, int]:
        return {
            "canonical_text_nodes_physical_splitting": len(self.canonical_text_nodes),
            "canonical_table_bundles_physical_splitting": len(
                self.canonical_table_bundles
            ),
            "canonical_image_bundles_physical_splitting": len(
                self.canonical_image_bundles
            ),
            "block_index_physical_splitting": len(self.block_index),
            "clean_texts_text_cleaning": len(self.clean_texts),
            "clean_tables_table_structuring": len(self.clean_tables),
            "clean_images_image_understanding": len(self.clean_images),
            "fused_chunks_chunk_fusion": len(self.fused_chunks),
            "cross_source_flags_cross_source_validation": len(self.cross_source_flags),
        }


TextBlocksPhysicalSplittingRecord = CanonicalTextNodesPhysicalSplittingRecord
RawTablesPhysicalSplittingRecord = CanonicalTableBundlesPhysicalSplittingRecord
RawImagesPhysicalSplittingRecord = CanonicalImageBundlesPhysicalSplittingRecord
