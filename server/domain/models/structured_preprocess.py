from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(slots=True)
class TextBlocksPhysicalSplittingRecord:
    block_id: str
    run_id: str
    paper_id: str
    block_index: int
    raw_text: str
    char_start: int | None
    char_end: int | None
    payload: dict[str, Any]
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class RawTablesPhysicalSplittingRecord:
    raw_table_id: str
    run_id: str
    paper_id: str
    block_id: str | None
    table_index: int
    raw_html: str
    caption: str | None
    payload: dict[str, Any]
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class RawImagesPhysicalSplittingRecord:
    raw_image_id: str
    run_id: str
    paper_id: str
    block_id: str | None
    image_index: int
    file_path: str
    caption: str | None
    payload: dict[str, Any]
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class BlockIndexPhysicalSplittingRecord:
    id: str
    run_id: str
    paper_id: str
    block_id: str | None
    ref_type: str
    ref_id: str
    position: int
    payload: dict[str, Any]
    created_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CleanTextsTextCleaningRecord:
    clean_text_id: str
    run_id: str
    paper_id: str
    block_id: str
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

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CleanTablesTableStructuringRecord:
    clean_table_id: str
    run_id: str
    paper_id: str
    raw_table_id: str
    table_type: str
    caption: str | None
    summary: str
    structured_data: dict[str, Any]
    key_datapoints: list[str]
    text_rendering: str
    payload: dict[str, Any]
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CleanImagesImageUnderstandingRecord:
    clean_image_id: str
    run_id: str
    paper_id: str
    raw_image_id: str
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

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class FusedChunksChunkFusionRecord:
    chunk_id: str
    run_id: str
    paper_id: str
    block_id: str
    chunk_order: int
    chunk_type: str
    raw_text: str
    fused_text: str
    section_type: str
    priority: int
    analytical_value: str
    content_nature: str
    embedded_tables: list[str]
    embedded_figures: list[str]
    char_start: int | None
    char_end: int | None
    has_stats: bool
    payload: dict[str, Any]
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CrossSourceFlagsCrossSourceValidationRecord:
    flag_id: str
    run_id: str
    paper_id: str
    chunk_id: str
    data_point: str
    text_value: str | None
    table_value: str | None
    figure_value: str | None
    status: str
    note: str
    payload: dict[str, Any]
    created_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class StructuredPreprocessOutputSet:
    text_blocks: list[TextBlocksPhysicalSplittingRecord]
    raw_tables: list[RawTablesPhysicalSplittingRecord]
    raw_images: list[RawImagesPhysicalSplittingRecord]
    block_index: list[BlockIndexPhysicalSplittingRecord]
    clean_texts: list[CleanTextsTextCleaningRecord]
    clean_tables: list[CleanTablesTableStructuringRecord]
    clean_images: list[CleanImagesImageUnderstandingRecord]
    fused_chunks: list[FusedChunksChunkFusionRecord]
    cross_source_flags: list[CrossSourceFlagsCrossSourceValidationRecord]

    def count_summary(self) -> dict[str, int]:
        return {
            "text_blocks_physical_splitting": len(self.text_blocks),
            "raw_tables_physical_splitting": len(self.raw_tables),
            "raw_images_physical_splitting": len(self.raw_images),
            "block_index_physical_splitting": len(self.block_index),
            "clean_texts_text_cleaning": len(self.clean_texts),
            "clean_tables_table_structuring": len(self.clean_tables),
            "clean_images_image_understanding": len(self.clean_images),
            "fused_chunks_chunk_fusion": len(self.fused_chunks),
            "cross_source_flags_cross_source_validation": len(self.cross_source_flags),
        }
