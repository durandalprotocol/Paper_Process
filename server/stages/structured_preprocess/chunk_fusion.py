from __future__ import annotations

import re
from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    BlockIndexPhysicalSplittingRecord,
    CleanImagesImageUnderstandingRecord,
    CleanTablesTableStructuringRecord,
    CleanTextsTextCleaningRecord,
    FusedChunksChunkFusionRecord,
    TextBlocksPhysicalSplittingRecord,
)


def _stable_uuid(*parts: object) -> str:
    return str(uuid5(NAMESPACE_URL, "::".join(str(part) for part in parts)))


def run_chunk_fusion(
    *,
    run_id: str,
    paper_id: str,
    text_blocks: list[TextBlocksPhysicalSplittingRecord],
    block_index: list[BlockIndexPhysicalSplittingRecord],
    clean_texts: list[CleanTextsTextCleaningRecord],
    clean_tables: list[CleanTablesTableStructuringRecord],
    clean_images: list[CleanImagesImageUnderstandingRecord],
) -> list[FusedChunksChunkFusionRecord]:
    text_by_block = {item.block_id: item for item in clean_texts}
    raw_text_by_block = {item.block_id: item for item in text_blocks}
    table_by_raw = {item.raw_table_id: item for item in clean_tables}
    image_by_raw = {item.raw_image_id: item for item in clean_images}
    ordered = sorted(
        block_index, key=lambda item: (item.position, item.ref_type, item.ref_id)
    )
    refs_by_block: dict[str, dict[str, list[str]]] = {}
    for row in ordered:
        if not row.block_id or row.ref_type == "text_block":
            continue
        refs_by_block.setdefault(row.block_id, {"table": [], "image": []})[
            row.ref_type
        ].append(row.ref_id)

    rows: list[FusedChunksChunkFusionRecord] = []
    chunk_order = 0
    for index_row in ordered:
        if index_row.ref_type != "text_block":
            continue
        clean_text = text_by_block.get(index_row.ref_id)
        raw_text = raw_text_by_block.get(index_row.ref_id)
        if clean_text is None or raw_text is None:
            continue
        chunk_order += 1
        linked_refs = refs_by_block.get(index_row.ref_id, {"table": [], "image": []})
        table_refs = linked_refs["table"]
        image_refs = linked_refs["image"]
        table_summaries = [
            table_by_raw[item].text_rendering
            for item in table_refs
            if item in table_by_raw
        ]
        image_summaries = [
            image_by_raw[item].text_rendering
            for item in image_refs
            if item in image_by_raw
        ]
        fused_text_parts = [clean_text.cleaned_text]
        if table_summaries:
            fused_text_parts.append("[TABLES] " + " | ".join(table_summaries))
        if image_summaries:
            fused_text_parts.append("[FIGURES] " + " | ".join(image_summaries))
        fused_text = "\n\n".join(part for part in fused_text_parts if part).strip()
        chunk_type = "mixed" if table_refs and image_refs else "text"
        rows.append(
            FusedChunksChunkFusionRecord(
                chunk_id=_stable_uuid(run_id, paper_id, "chunk", index_row.ref_id),
                run_id=run_id,
                paper_id=paper_id,
                block_id=index_row.ref_id,
                chunk_order=chunk_order,
                chunk_type=chunk_type,
                raw_text=raw_text.raw_text,
                fused_text=fused_text,
                section_type=clean_text.section_type,
                priority=clean_text.priority,
                analytical_value=clean_text.analytical_value,
                content_nature=clean_text.content_nature,
                embedded_tables=table_refs,
                embedded_figures=image_refs,
                char_start=raw_text.char_start,
                char_end=raw_text.char_end,
                has_stats=bool(re.search(r"\b\d+(?:\.\d+)?%?\b", fused_text)),
                payload={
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
