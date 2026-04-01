from __future__ import annotations

from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    CleanImagesImageUnderstandingRecord,
    CleanTablesTableStructuringRecord,
    CleanTextsTextCleaningRecord,
    CrossSourceFlagsCrossSourceValidationRecord,
    FusedChunksChunkFusionRecord,
)
from server.stages.structured_preprocess.numeric_utils import extract_datapoints


def _stable_uuid(*parts: object) -> str:
    return str(uuid5(NAMESPACE_URL, "::".join(str(part) for part in parts)))


def run_cross_source_validation(
    *,
    run_id: str,
    paper_id: str,
    clean_texts: list[CleanTextsTextCleaningRecord],
    clean_tables: list[CleanTablesTableStructuringRecord],
    clean_images: list[CleanImagesImageUnderstandingRecord],
    fused_chunks: list[FusedChunksChunkFusionRecord],
) -> list[CrossSourceFlagsCrossSourceValidationRecord]:
    text_by_block = {item.block_id: item for item in clean_texts}
    table_by_raw = {item.raw_table_id: item for item in clean_tables}
    image_by_raw = {item.raw_image_id: item for item in clean_images}
    rows: list[CrossSourceFlagsCrossSourceValidationRecord] = []
    for chunk in fused_chunks:
        clean_text = text_by_block.get(chunk.block_id)
        if clean_text is None:
            continue
        linked_tables = [
            table_by_raw[raw_id]
            for raw_id in chunk.embedded_tables
            if raw_id in table_by_raw
        ]
        linked_images = [
            image_by_raw[raw_id]
            for raw_id in chunk.embedded_figures
            if raw_id in image_by_raw
        ]
        text_values = extract_datapoints(clean_text.cleaned_text)
        table_values = _flatten_datapoints(
            item.key_datapoints for item in linked_tables
        )
        image_values = _flatten_datapoints(
            item.key_datapoints for item in linked_images
        )
        if ("table" in clean_text.cleaned_text.lower() and not linked_tables) or (
            "figure" in clean_text.cleaned_text.lower() and not linked_images
        ):
            rows.append(
                CrossSourceFlagsCrossSourceValidationRecord(
                    flag_id=_stable_uuid(
                        run_id, paper_id, "flag", chunk.chunk_id, "missing-ref"
                    ),
                    run_id=run_id,
                    paper_id=paper_id,
                    chunk_id=chunk.chunk_id,
                    data_point="missing_cross_source_reference",
                    text_value=None,
                    table_value=None,
                    figure_value=None,
                    status="warning",
                    note="Text references a table/figure but no chunk-linked structured object was linked.",
                    payload={
                        "flag_type": "unresolved_cross_source_reference",
                        "severity": "warning",
                        "text_block_ref": chunk.block_id,
                        "table_refs": chunk.embedded_tables,
                        "image_refs": chunk.embedded_figures,
                        "suggested_action": "review PhysicalSplitting linkage",
                    },
                )
            )
        comparison_pool = set(table_values) | set(image_values)
        if not comparison_pool:
            continue
        for text_value in text_values:
            if text_value in comparison_pool:
                continue
            rows.append(
                CrossSourceFlagsCrossSourceValidationRecord(
                    flag_id=_stable_uuid(
                        run_id, paper_id, "flag", chunk.chunk_id, text_value
                    ),
                    run_id=run_id,
                    paper_id=paper_id,
                    chunk_id=chunk.chunk_id,
                    data_point=text_value,
                    text_value=text_value,
                    table_value=table_values[0] if table_values else None,
                    figure_value=image_values[0] if image_values else None,
                    status="mismatch",
                    note="Chunk-linked numeric datapoint does not match linked table/figure datapoints.",
                    payload={
                        "flag_type": "text_cross_source_mismatch",
                        "severity": "warning",
                        "text_block_ref": chunk.block_id,
                        "table_refs": chunk.embedded_tables,
                        "image_refs": chunk.embedded_figures,
                        "comparison_pool": sorted(comparison_pool),
                    },
                )
            )
    return rows


def _flatten_datapoints(
    groups: list[list[str]] | tuple[list[str], ...] | object,
) -> list[str]:
    values: list[str] = []
    seen: set[str] = set()
    for group in groups:
        for value in group:
            if value not in seen:
                seen.add(value)
                values.append(value)
    return values
