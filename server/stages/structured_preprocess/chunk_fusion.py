from __future__ import annotations

import re
from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    BlockIndexPhysicalSplittingRecord,
    CleanImagesImageUnderstandingRecord,
    CleanTablesTableStructuringRecord,
    CleanTextsTextCleaningRecord,
    FusedChunksChunkFusionRecord,
)


def _stable_uuid(*parts: object) -> str:
    return str(uuid5(NAMESPACE_URL, "::".join(str(part) for part in parts)))


def run_chunk_fusion(
    *,
    run_id: str,
    paper_id: str,
    block_index: list[BlockIndexPhysicalSplittingRecord],
    clean_texts: list[CleanTextsTextCleaningRecord],
    clean_tables: list[CleanTablesTableStructuringRecord],
    clean_images: list[CleanImagesImageUnderstandingRecord],
) -> list[FusedChunksChunkFusionRecord]:
    text_by_block = {item.block_id: item for item in clean_texts}
    table_by_raw = {item.raw_table_id: item for item in clean_tables}
    image_by_raw = {item.raw_image_id: item for item in clean_images}
    rows: list[FusedChunksChunkFusionRecord] = []
    ordered = sorted(
        block_index, key=lambda item: (item.position, item.ref_type, item.ref_id)
    )
    chunk_order = 0
    seen_blocks: set[str] = set()
    for index_row in ordered:
        if index_row.ref_type != "text_block" or index_row.ref_id in seen_blocks:
            continue
        seen_blocks.add(index_row.ref_id)
        clean_text = text_by_block.get(index_row.ref_id)
        if clean_text is None:
            continue
        chunk_order += 1
        table_refs = [
            row.ref_id
            for row in ordered
            if row.block_id == index_row.ref_id and row.ref_type == "table"
        ]
        image_refs = [
            row.ref_id
            for row in ordered
            if row.block_id == index_row.ref_id and row.ref_type == "image"
        ]
        table_summaries = [
            table_by_raw[item].summary for item in table_refs if item in table_by_raw
        ]
        image_summaries = [
            image_by_raw[item].description
            for item in image_refs
            if item in image_by_raw
        ]
        fused_text = clean_text.cleaned_text
        if table_summaries:
            fused_text += "\n\n[TABLES] " + " | ".join(table_summaries)
        if image_summaries:
            fused_text += "\n\n[FIGURES] " + " | ".join(image_summaries)
        rows.append(
            FusedChunksChunkFusionRecord(
                chunk_id=_stable_uuid(run_id, paper_id, "chunk", index_row.ref_id),
                run_id=run_id,
                paper_id=paper_id,
                block_id=index_row.ref_id,
                chunk_order=chunk_order,
                chunk_type=(
                    "mixed"
                    if table_refs and image_refs
                    else "table"
                    if table_refs and not clean_text.cleaned_text
                    else "figure"
                    if image_refs and not clean_text.cleaned_text
                    else "text"
                ),
                fused_text=fused_text,
                section_type=clean_text.section_type,
                priority=clean_text.priority,
                has_stats=bool(re.search(r"\b\d+(?:\.\d+)?%?\b", fused_text)),
                payload={
                    "raw_text": clean_text.cleaned_text,
                    "analytical_value": clean_text.analytical_value,
                    "content_nature": clean_text.content_nature,
                    "embedded_tables": table_refs,
                    "embedded_figures": image_refs,
                    "source_block_ids": [index_row.ref_id],
                    "source_table_ids": table_refs,
                    "source_image_ids": image_refs,
                    "quality_flags": list(
                        clean_text.payload.get("quality_flags") or []
                    ),
                },
            )
        )
    return rows
