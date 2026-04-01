from __future__ import annotations

import re
from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    CleanImagesImageUnderstandingRecord,
    CleanTablesTableStructuringRecord,
    CleanTextsTextCleaningRecord,
    CrossSourceFlagsCrossSourceValidationRecord,
    FusedChunksChunkFusionRecord,
)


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
    table_values = [
        value
        for table in clean_tables
        for value in table.payload.get("key_datapoints", [])
    ]
    image_values = [
        value
        for image in clean_images
        for value in image.payload.get("key_datapoints", [])
    ]
    rows: list[CrossSourceFlagsCrossSourceValidationRecord] = []
    for chunk in fused_chunks:
        clean_text = text_by_block.get(chunk.block_id)
        if clean_text is None:
            continue
        text_values = re.findall(r"\b\d+(?:\.\d+)?%?\b", clean_text.cleaned_text)
        table_refs = list(chunk.payload.get("source_table_ids") or [])
        image_refs = list(chunk.payload.get("source_image_ids") or [])
        if ("table" in clean_text.cleaned_text.lower() and not table_refs) or (
            "figure" in clean_text.cleaned_text.lower() and not image_refs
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
                    status="warning",
                    note="Text references a table/figure but no matching structured object was linked.",
                    payload={
                        "flag_type": "unresolved_cross_source_reference",
                        "severity": "warning",
                        "text_block_ref": chunk.block_id,
                        "table_ref": table_refs[0] if table_refs else None,
                        "image_ref": image_refs[0] if image_refs else None,
                        "text_value": None,
                        "table_value": None,
                        "figure_value": None,
                        "suggested_action": "review PhysicalSplitting linkage",
                    },
                )
            )
        if text_values and table_values and text_values[0] not in table_values:
            rows.append(
                CrossSourceFlagsCrossSourceValidationRecord(
                    flag_id=_stable_uuid(
                        run_id, paper_id, "flag", chunk.chunk_id, text_values[0]
                    ),
                    run_id=run_id,
                    paper_id=paper_id,
                    chunk_id=chunk.chunk_id,
                    data_point=text_values[0],
                    status="mismatch",
                    note="Text numeric datapoint does not appear in linked table datapoints.",
                    payload={
                        "flag_type": "text_table_mismatch",
                        "severity": "warning",
                        "text_block_ref": chunk.block_id,
                        "table_ref": table_refs[0] if table_refs else None,
                        "image_ref": image_refs[0] if image_refs else None,
                        "text_value": text_values[0],
                        "table_value": table_values[0] if table_values else None,
                        "figure_value": image_values[0] if image_values else None,
                        "suggested_action": "review numeric lineage before extraction",
                    },
                )
            )
    return rows
