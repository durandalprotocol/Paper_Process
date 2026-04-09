from __future__ import annotations

from typing import Protocol

from server.domain.models.structured_preprocess import (
    BlockIndexPhysicalSplittingRecord,
    CanonicalImageBundlesPhysicalSplittingRecord,
    CanonicalTableBundlesPhysicalSplittingRecord,
    CanonicalTextNodesPhysicalSplittingRecord,
    CleanImagesImageUnderstandingRecord,
    CleanTablesTableStructuringRecord,
    CleanTextsTextCleaningRecord,
    CrossSourceFlagsCrossSourceValidationRecord,
    FusedChunksChunkFusionRecord,
    RawImagesPhysicalSplittingRecord,
    RawTablesPhysicalSplittingRecord,
    StructuredPreprocessOutputSet,
    TextBlocksPhysicalSplittingRecord,
)


class StructuredPreprocessRepository(Protocol):
    def replace_canonical_text_nodes_physical_splitting(
        self,
        run_id: str,
        paper_id: str,
        rows: list[CanonicalTextNodesPhysicalSplittingRecord],
    ) -> None: ...

    def replace_text_blocks_physical_splitting(
        self, run_id: str, paper_id: str, rows: list[TextBlocksPhysicalSplittingRecord]
    ) -> None: ...

    def replace_canonical_table_bundles_physical_splitting(
        self,
        run_id: str,
        paper_id: str,
        rows: list[CanonicalTableBundlesPhysicalSplittingRecord],
    ) -> None: ...

    def replace_raw_tables_physical_splitting(
        self, run_id: str, paper_id: str, rows: list[RawTablesPhysicalSplittingRecord]
    ) -> None: ...

    def replace_canonical_image_bundles_physical_splitting(
        self,
        run_id: str,
        paper_id: str,
        rows: list[CanonicalImageBundlesPhysicalSplittingRecord],
    ) -> None: ...

    def replace_raw_images_physical_splitting(
        self, run_id: str, paper_id: str, rows: list[RawImagesPhysicalSplittingRecord]
    ) -> None: ...

    def replace_block_index_physical_splitting(
        self, run_id: str, paper_id: str, rows: list[BlockIndexPhysicalSplittingRecord]
    ) -> None: ...

    def replace_clean_texts_text_cleaning(
        self, run_id: str, paper_id: str, rows: list[CleanTextsTextCleaningRecord]
    ) -> None: ...

    def replace_clean_tables_table_structuring(
        self, run_id: str, paper_id: str, rows: list[CleanTablesTableStructuringRecord]
    ) -> None: ...

    def replace_clean_images_image_understanding(
        self,
        run_id: str,
        paper_id: str,
        rows: list[CleanImagesImageUnderstandingRecord],
    ) -> None: ...

    def replace_fused_chunks_chunk_fusion(
        self, run_id: str, paper_id: str, rows: list[FusedChunksChunkFusionRecord]
    ) -> None: ...

    def replace_cross_source_flags_cross_source_validation(
        self,
        run_id: str,
        paper_id: str,
        rows: list[CrossSourceFlagsCrossSourceValidationRecord],
    ) -> None: ...

    def replace_paper_outputs(
        self, run_id: str, paper_id: str, outputs: StructuredPreprocessOutputSet
    ) -> None: ...

    def count_rows_by_table(self, run_id: str) -> dict[str, int]: ...

    def snapshot(self) -> dict[str, list[dict[str, object]]]: ...
