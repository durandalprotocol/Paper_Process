from __future__ import annotations

from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    BlockIndexPhysicalSplittingRecord,
    RawImagesPhysicalSplittingRecord,
    RawTablesPhysicalSplittingRecord,
    TextBlocksPhysicalSplittingRecord,
)
from server.stages.structured_preprocess.parse_authority import (
    ParseAuthorityBundle,
    ParseAuthorityItem,
    extract_caption,
    extract_text,
)


TEXT_TYPES = {"title", "paragraph", "list"}
TABLE_TYPES = {"table"}
IMAGE_TYPES = {"image"}
SKIP_TYPES = {"page_header", "page_footer", "page_number"}


def _stable_uuid(*parts: object) -> str:
    return str(uuid5(NAMESPACE_URL, "::".join(str(part) for part in parts)))


def run_physical_splitting(
    *, run_id: str, paper_id: str, authority: ParseAuthorityBundle
) -> tuple[
    list[TextBlocksPhysicalSplittingRecord],
    list[RawTablesPhysicalSplittingRecord],
    list[RawImagesPhysicalSplittingRecord],
    list[BlockIndexPhysicalSplittingRecord],
]:
    text_blocks: list[TextBlocksPhysicalSplittingRecord] = []
    raw_tables: list[RawTablesPhysicalSplittingRecord] = []
    raw_images: list[RawImagesPhysicalSplittingRecord] = []
    block_index: list[BlockIndexPhysicalSplittingRecord] = []
    text_blocks_by_page: dict[int, list[tuple[int, str]]] = {}
    pending_tables: list[tuple[ParseAuthorityItem, str, int]] = []
    pending_images: list[tuple[ParseAuthorityItem, str, str, str, int]] = []
    markdown_cursor = 0
    text_block_counter = 0
    table_counter = 0
    image_counter = 0

    for item in authority.items:
        item_type = item.item_type.lower()
        if item_type in SKIP_TYPES:
            continue
        if item_type in TEXT_TYPES:
            raw_text = extract_text(item)
            if not raw_text.strip():
                continue
            text_block_counter += 1
            block_id = _stable_uuid(run_id, paper_id, "block", text_block_counter)
            char_start, char_end, markdown_cursor = _locate_offsets(
                authority.full_markdown, raw_text, markdown_cursor
            )
            text_blocks.append(
                TextBlocksPhysicalSplittingRecord(
                    block_id=block_id,
                    run_id=run_id,
                    paper_id=paper_id,
                    block_index=text_block_counter,
                    raw_text=raw_text,
                    char_start=char_start,
                    char_end=char_end,
                    payload={
                        "raw_heading": raw_text if item_type == "title" else "",
                        "raw_section_hint": raw_text if item_type == "title" else "",
                        "parse_root": authority.parse_root.as_posix(),
                        "page_index": item.page_index,
                        "item_index": item.item_index,
                        "authority_type": item.item_type,
                        "bbox": item.bbox,
                        "layout_hint": item.layout_hint or {},
                        "model_hint_count": len(item.model_hints),
                    },
                )
            )
            text_blocks_by_page.setdefault(item.page_index, []).append(
                (item.item_index, block_id)
            )
            block_index.append(
                BlockIndexPhysicalSplittingRecord(
                    id=_stable_uuid(run_id, paper_id, "block-index", "text", block_id),
                    run_id=run_id,
                    paper_id=paper_id,
                    block_id=block_id,
                    ref_type="text_block",
                    ref_id=block_id,
                    position=item.global_index,
                    payload={
                        "page_index": item.page_index,
                        "item_index": item.item_index,
                        "bbox": item.bbox,
                        "source_offset_start": char_start,
                        "source_offset_end": char_end,
                    },
                )
            )
            continue

        if item_type in TABLE_TYPES:
            table_counter += 1
            pending_tables.append(
                (
                    item,
                    _stable_uuid(run_id, paper_id, "table", table_counter),
                    table_counter,
                )
            )
            continue

        if item_type in IMAGE_TYPES:
            image_counter += 1
            raw_image_id = _stable_uuid(run_id, paper_id, "image", image_counter)
            rel_path = str(((item.content.get("image_source") or {}).get("path") or ""))
            file_path = (
                (authority.parse_root / rel_path).as_posix()
                if rel_path
                else authority.parse_root.as_posix()
            )
            pending_images.append(
                (item, raw_image_id, rel_path, file_path, image_counter)
            )

    for item, raw_table_id, table_index in pending_tables:
        source_block_id, linkage_status = _resolve_source_block_id(
            page_index=item.page_index,
            item_index=item.item_index,
            text_blocks_by_page=text_blocks_by_page,
        )
        content = item.content
        raw_tables.append(
            RawTablesPhysicalSplittingRecord(
                raw_table_id=raw_table_id,
                run_id=run_id,
                paper_id=paper_id,
                block_id=source_block_id,
                table_index=table_index,
                raw_html=str(content.get("html") or ""),
                caption=extract_caption(content.get("table_caption")),
                payload={
                    "page_index": item.page_index,
                    "item_index": item.item_index,
                    "bbox": item.bbox,
                    "table_footnote": extract_caption(content.get("table_footnote")),
                    "image_source_path": str(
                        ((content.get("image_source") or {}).get("path") or "")
                    ),
                    "table_type": str(content.get("table_type") or "unknown"),
                    "table_nest_level": content.get("table_nest_level"),
                    "linkage_status": linkage_status,
                },
            )
        )
        block_index.append(
            BlockIndexPhysicalSplittingRecord(
                id=_stable_uuid(run_id, paper_id, "block-index", "table", raw_table_id),
                run_id=run_id,
                paper_id=paper_id,
                block_id=source_block_id,
                ref_type="table",
                ref_id=raw_table_id,
                position=item.global_index,
                payload={
                    "page_index": item.page_index,
                    "item_index": item.item_index,
                    "bbox": item.bbox,
                    "linkage_status": linkage_status,
                },
            )
        )

    for item, raw_image_id, rel_path, file_path, image_index in pending_images:
        source_block_id, linkage_status = _resolve_source_block_id(
            page_index=item.page_index,
            item_index=item.item_index,
            text_blocks_by_page=text_blocks_by_page,
        )
        raw_images.append(
            RawImagesPhysicalSplittingRecord(
                raw_image_id=raw_image_id,
                run_id=run_id,
                paper_id=paper_id,
                block_id=source_block_id,
                image_index=image_index,
                file_path=file_path,
                caption=extract_caption(item.content.get("image_caption")),
                payload={
                    "page_index": item.page_index,
                    "item_index": item.item_index,
                    "bbox": item.bbox,
                    "image_footnote": extract_caption(
                        item.content.get("image_footnote")
                    ),
                    "relative_path": rel_path,
                    "exists": rel_path in authority.image_inventory,
                    "linkage_status": linkage_status,
                },
            )
        )
        block_index.append(
            BlockIndexPhysicalSplittingRecord(
                id=_stable_uuid(run_id, paper_id, "block-index", "image", raw_image_id),
                run_id=run_id,
                paper_id=paper_id,
                block_id=source_block_id,
                ref_type="image",
                ref_id=raw_image_id,
                position=item.global_index,
                payload={
                    "page_index": item.page_index,
                    "item_index": item.item_index,
                    "bbox": item.bbox,
                    "linkage_status": linkage_status,
                },
            )
        )
    return text_blocks, raw_tables, raw_images, block_index


def _resolve_source_block_id(
    *,
    page_index: int,
    item_index: int,
    text_blocks_by_page: dict[int, list[tuple[int, str]]],
) -> tuple[str | None, str]:
    candidates = sorted(
        text_blocks_by_page.get(page_index) or [], key=lambda item: item[0]
    )
    if not candidates:
        return None, "missing_page_text"
    later = [candidate for candidate in candidates if candidate[0] > item_index]
    if later:
        return later[0][1], "same_page_lookahead"
    before = [candidate for candidate in candidates if candidate[0] < item_index]
    if before:
        return before[-1][1], "same_page_backfill"
    return candidates[0][1], "same_page_only_candidate"


def _locate_offsets(
    markdown_text: str, snippet: str, cursor: int
) -> tuple[int | None, int | None, int]:
    normalized = " ".join(str(snippet).split())
    if not normalized:
        return None, None, cursor
    search_space = markdown_text[cursor:]
    index = search_space.find(normalized)
    if index < 0:
        return None, None, cursor
    start = cursor + index
    end = start + len(normalized)
    return start, end, end
