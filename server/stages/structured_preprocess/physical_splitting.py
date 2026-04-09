from __future__ import annotations

from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    BlockIndexPhysicalSplittingRecord,
    CanonicalImageBundlesPhysicalSplittingRecord,
    CanonicalTableBundlesPhysicalSplittingRecord,
    CanonicalTextNodesPhysicalSplittingRecord,
)
from server.stages.structured_preprocess.parse_authority import (
    ParseAuthorityBundle,
    ParseAuthorityItem,
    _load_parse_authority,
    extract_caption,
    extract_text,
)


TEXT_TYPES = {"title", "paragraph", "list"}
TABLE_TYPES = {"table"}
IMAGE_TYPES = {"image"}
SKIP_TYPES = {"page_header", "page_footer", "page_number"}


def _stable_uuid(*parts: object) -> str:
    return str(uuid5(NAMESPACE_URL, "::".join(str(part) for part in parts)))


def inspect_parse_root(parse_root: Path) -> dict[str, object]:
    required = [
        "full_markdown",
        "content_list_v2",
        "flat_content_lists",
        "layout",
        "model_jsons",
        "images_dir",
    ]
    available: list[str] = []
    if parse_root.joinpath("full.md").exists():
        available.append("full_markdown")
    if parse_root.joinpath("content_list_v2.json").exists():
        available.append("content_list_v2")
    if sorted(parse_root.glob("*_content_list.json")):
        available.append("flat_content_lists")
    if parse_root.joinpath("layout.json").exists():
        available.append("layout")
    if sorted(parse_root.glob("*_model.json")):
        available.append("model_jsons")
    if parse_root.joinpath("images").exists():
        available.append("images_dir")
    model_files = sorted(parse_root.glob("*_model.json"))
    flat_content_lists = sorted(parse_root.glob("*_content_list.json"))
    return {
        "workspace_path": parse_root.as_posix(),
        "required_structured_keys": required,
        "available_structured_keys": available,
        "ready_for_structured_preprocess": all(key in available for key in required),
        "full_md_exists": parse_root.joinpath("full.md").exists(),
        "content_list_exists": parse_root.joinpath("content_list_v2.json").exists(),
        "layout_exists": parse_root.joinpath("layout.json").exists(),
        "flat_content_list_count": len(flat_content_lists),
        "model_file_count": len(model_files),
        "images_dir_exists": parse_root.joinpath("images").exists(),
    }


def run_physical_splitting(
    *, run_id: str, paper_id: str, authority: ParseAuthorityBundle
) -> tuple[
    list[CanonicalTextNodesPhysicalSplittingRecord],
    list[CanonicalTableBundlesPhysicalSplittingRecord],
    list[CanonicalImageBundlesPhysicalSplittingRecord],
    list[BlockIndexPhysicalSplittingRecord],
]:
    page_bounds = _page_bbox_bounds(authority)
    canonical_text_nodes: list[CanonicalTextNodesPhysicalSplittingRecord] = []
    canonical_table_bundles: list[CanonicalTableBundlesPhysicalSplittingRecord] = []
    canonical_image_bundles: list[CanonicalImageBundlesPhysicalSplittingRecord] = []
    block_index: list[BlockIndexPhysicalSplittingRecord] = []
    text_nodes_by_page: dict[int, list[tuple[int, str]]] = {}
    text_nodes_by_id: dict[str, CanonicalTextNodesPhysicalSplittingRecord] = {}
    pending_tables: list[tuple[ParseAuthorityItem, str, int]] = []
    pending_images: list[tuple[ParseAuthorityItem, str, str | None, int]] = []
    markdown_cursor = 0
    text_order_by_page: dict[int, int] = {}
    table_order_by_page: dict[int, int] = {}
    image_order_by_page: dict[int, int] = {}

    for item in authority.items:
        item_type = item.item_type.lower()
        if item_type in SKIP_TYPES:
            continue
        if item_type in TEXT_TYPES:
            raw_text = extract_text(item)
            if not raw_text.strip():
                continue
            node_order = text_order_by_page.get(item.page_index, 0) + 1
            text_order_by_page[item.page_index] = node_order
            canonical_text_node_id = _stable_uuid(
                run_id,
                paper_id,
                "canonical-text",
                item.page_index,
                node_order,
                item_type,
            )
            char_start, char_end, markdown_cursor = _locate_offsets(
                authority.full_markdown, raw_text, markdown_cursor
            )
            record = CanonicalTextNodesPhysicalSplittingRecord(
                canonical_text_node_id=canonical_text_node_id,
                run_id=run_id,
                paper_id=paper_id,
                page_index=item.page_index,
                node_order=node_order,
                node_type=item_type,
                raw_text=raw_text,
                bbox_norm=_normalize_bbox(item.bbox, page_bounds.get(item.page_index)),
                line_spans=_line_spans(item),
                source_refs=_source_refs(
                    authority=authority,
                    item=item,
                    char_start=char_start,
                    char_end=char_end,
                ),
                linked_table_bundle_ids=[],
                linked_image_bundle_ids=[],
                payload={
                    "page_item_index": item.item_index,
                    "authority_type": item.item_type,
                    "layout_hint": item.layout_hint or {},
                    "flat_hint": item.flat_hint or {},
                },
                char_start=char_start,
                char_end=char_end,
            )
            canonical_text_nodes.append(record)
            text_nodes_by_id[canonical_text_node_id] = record
            text_nodes_by_page.setdefault(item.page_index, []).append(
                (item.item_index, canonical_text_node_id)
            )
            block_index.append(
                BlockIndexPhysicalSplittingRecord(
                    id=_stable_uuid(
                        run_id, paper_id, "block-index", "text", canonical_text_node_id
                    ),
                    run_id=run_id,
                    paper_id=paper_id,
                    ref_type="canonical_text_node",
                    ref_id=canonical_text_node_id,
                    position=item.global_index,
                    page_index=item.page_index,
                    bbox_norm=_normalize_bbox(
                        item.bbox, page_bounds.get(item.page_index)
                    ),
                    source_refs=_source_refs(
                        authority=authority,
                        item=item,
                        char_start=char_start,
                        char_end=char_end,
                    ),
                    payload={
                        "item_index": item.item_index,
                        "source_text_node_id": canonical_text_node_id,
                    },
                )
            )
            continue

        if item_type in TABLE_TYPES:
            order = table_order_by_page.get(item.page_index, 0) + 1
            table_order_by_page[item.page_index] = order
            pending_tables.append(
                (
                    item,
                    _stable_uuid(
                        run_id, paper_id, "canonical-table", item.page_index, order
                    ),
                    order,
                )
            )
            continue

        if item_type in IMAGE_TYPES:
            order = image_order_by_page.get(item.page_index, 0) + 1
            image_order_by_page[item.page_index] = order
            rel_path = (
                str(((item.content.get("image_source") or {}).get("path") or ""))
                or None
            )
            pending_images.append(
                (
                    item,
                    _stable_uuid(
                        run_id, paper_id, "canonical-image", item.page_index, order
                    ),
                    rel_path,
                    order,
                )
            )

    for item, canonical_table_bundle_id, table_order in pending_tables:
        source_text_node_id, linkage_status = _resolve_source_text_node_id(
            page_index=item.page_index,
            item_index=item.item_index,
            text_nodes_by_page=text_nodes_by_page,
        )
        content = item.content
        record = CanonicalTableBundlesPhysicalSplittingRecord(
            canonical_table_bundle_id=canonical_table_bundle_id,
            run_id=run_id,
            paper_id=paper_id,
            page_index=item.page_index,
            table_order=table_order,
            raw_html=str(content.get("html") or ""),
            caption_text=extract_caption(content.get("table_caption")),
            footnote_text=extract_caption(content.get("table_footnote")),
            image_path=str(((content.get("image_source") or {}).get("path") or ""))
            or None,
            bbox_norm=_normalize_bbox(item.bbox, page_bounds.get(item.page_index)),
            source_refs=_source_refs(
                authority=authority, item=item, char_start=None, char_end=None
            ),
            linkage_status=linkage_status,
            payload={
                "source_text_node_id": source_text_node_id,
                "table_type": str(content.get("table_type") or "unknown"),
                "table_nest_level": content.get("table_nest_level"),
            },
        )
        canonical_table_bundles.append(record)
        if source_text_node_id and source_text_node_id in text_nodes_by_id:
            text_nodes_by_id[source_text_node_id].linked_table_bundle_ids.append(
                canonical_table_bundle_id
            )
        block_index.append(
            BlockIndexPhysicalSplittingRecord(
                id=_stable_uuid(
                    run_id, paper_id, "block-index", "table", canonical_table_bundle_id
                ),
                run_id=run_id,
                paper_id=paper_id,
                ref_type="canonical_table_bundle",
                ref_id=canonical_table_bundle_id,
                position=item.global_index,
                page_index=item.page_index,
                bbox_norm=_normalize_bbox(item.bbox, page_bounds.get(item.page_index)),
                source_refs=record.source_refs,
                payload={
                    "item_index": item.item_index,
                    "source_text_node_id": source_text_node_id,
                    "linkage_status": linkage_status,
                },
            )
        )

    for item, canonical_image_bundle_id, rel_path, image_order in pending_images:
        source_text_node_id, linkage_status = _resolve_source_text_node_id(
            page_index=item.page_index,
            item_index=item.item_index,
            text_nodes_by_page=text_nodes_by_page,
        )
        image_path = (authority.parse_root / rel_path).as_posix() if rel_path else None
        record = CanonicalImageBundlesPhysicalSplittingRecord(
            canonical_image_bundle_id=canonical_image_bundle_id,
            run_id=run_id,
            paper_id=paper_id,
            page_index=item.page_index,
            image_order=image_order,
            image_path=image_path,
            caption_text=extract_caption(item.content.get("image_caption")),
            footnote_text=extract_caption(item.content.get("image_footnote")),
            bbox_norm=_normalize_bbox(item.bbox, page_bounds.get(item.page_index)),
            nearby_text_refs=[
                value for _, value in text_nodes_by_page.get(item.page_index, [])
            ],
            source_refs=_source_refs(
                authority=authority, item=item, char_start=None, char_end=None
            ),
            linkage_status=linkage_status,
            payload={
                "source_text_node_id": source_text_node_id,
                "relative_path": rel_path,
                "exists": bool(rel_path and rel_path in authority.image_inventory),
            },
        )
        canonical_image_bundles.append(record)
        if source_text_node_id and source_text_node_id in text_nodes_by_id:
            text_nodes_by_id[source_text_node_id].linked_image_bundle_ids.append(
                canonical_image_bundle_id
            )
        block_index.append(
            BlockIndexPhysicalSplittingRecord(
                id=_stable_uuid(
                    run_id, paper_id, "block-index", "image", canonical_image_bundle_id
                ),
                run_id=run_id,
                paper_id=paper_id,
                ref_type="canonical_image_bundle",
                ref_id=canonical_image_bundle_id,
                position=item.global_index,
                page_index=item.page_index,
                bbox_norm=_normalize_bbox(item.bbox, page_bounds.get(item.page_index)),
                source_refs=record.source_refs,
                payload={
                    "item_index": item.item_index,
                    "source_text_node_id": source_text_node_id,
                    "linkage_status": linkage_status,
                },
            )
        )
    return (
        canonical_text_nodes,
        canonical_table_bundles,
        canonical_image_bundles,
        block_index,
    )


def run_physical_splitting_from_parse_root(
    *, run_id: str, paper_id: str, parse_root: Path
) -> tuple[
    list[CanonicalTextNodesPhysicalSplittingRecord],
    list[CanonicalTableBundlesPhysicalSplittingRecord],
    list[CanonicalImageBundlesPhysicalSplittingRecord],
    list[BlockIndexPhysicalSplittingRecord],
]:
    authority = _load_parse_authority(parse_root)
    return run_physical_splitting(run_id=run_id, paper_id=paper_id, authority=authority)


def _resolve_source_text_node_id(
    *,
    page_index: int,
    item_index: int,
    text_nodes_by_page: dict[int, list[tuple[int, str]]],
) -> tuple[str | None, str]:
    candidates = sorted(
        text_nodes_by_page.get(page_index) or [], key=lambda item: item[0]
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
    if not markdown_text or not normalized:
        return None, None, cursor
    search_space = " ".join(markdown_text[cursor:].split())
    index = search_space.find(normalized)
    if index < 0:
        return None, None, cursor
    start = cursor + index
    end = start + len(normalized)
    return start, end, end


def _page_bbox_bounds(
    authority: ParseAuthorityBundle,
) -> dict[int, tuple[float, float]]:
    bounds: dict[int, tuple[float, float]] = {}
    page_max: dict[int, list[float]] = {}
    for item in authority.items:
        if len(item.bbox) != 4:
            continue
        bucket = page_max.setdefault(item.page_index, [0.0, 0.0])
        bucket[0] = max(bucket[0], float(item.bbox[2]))
        bucket[1] = max(bucket[1], float(item.bbox[3]))
    for page_index, values in page_max.items():
        bounds[page_index] = (values[0] or 1.0, values[1] or 1.0)
    return bounds


def _normalize_bbox(
    bbox: list[float], bounds: tuple[float, float] | None
) -> dict[str, object]:
    if len(bbox) != 4:
        return {"raw": bbox, "norm": []}
    width, height = bounds or (1.0, 1.0)
    normalized = [
        round(float(bbox[0]) / width, 6),
        round(float(bbox[1]) / height, 6),
        round(float(bbox[2]) / width, 6),
        round(float(bbox[3]) / height, 6),
    ]
    return {"raw": [float(value) for value in bbox], "norm": normalized}


def _line_spans(item: ParseAuthorityItem) -> list[dict[str, object]]:
    layout_hint = item.layout_hint or {}
    lines = layout_hint.get("lines") or []
    rows: list[dict[str, object]] = []
    for index, line in enumerate(lines, start=1):
        if not isinstance(line, dict):
            continue
        spans = []
        for span in line.get("spans") or []:
            if not isinstance(span, dict):
                continue
            spans.append(
                {
                    "text": str(span.get("content") or ""),
                    "bbox": span.get("bbox") or [],
                    "type": str(span.get("type") or "text"),
                }
            )
        rows.append(
            {
                "line_index": index,
                "bbox": line.get("bbox") or [],
                "text": " ".join(
                    str(span.get("text") or "") for span in spans if span.get("text")
                ).strip(),
                "spans": spans,
            }
        )
    return rows


def _source_refs(
    *,
    authority: ParseAuthorityBundle,
    item: ParseAuthorityItem,
    char_start: int | None,
    char_end: int | None,
) -> list[dict[str, object]]:
    refs: list[dict[str, object]] = [
        {
            "source_type": "content_list_v2",
            "path": "content_list_v2.json",
            "page_index": item.page_index,
            "item_index": item.item_index,
            "item_type": item.item_type,
            "bbox": item.bbox,
        }
    ]
    if item.flat_hint:
        refs.append(
            {
                "source_type": "flat_content_list",
                "path": str(
                    item.flat_hint.get("_source_path") or "*_content_list.json"
                ),
                "page_index": int(item.flat_hint.get("page_idx") or item.page_index - 1)
                + 1,
                "bbox": item.flat_hint.get("bbox") or [],
                "flat_type": str(item.flat_hint.get("type") or ""),
            }
        )
    if item.layout_hint:
        refs.append(
            {
                "source_type": "layout",
                "path": "layout.json",
                "page_index": item.page_index,
                "bbox": item.layout_hint.get("bbox") or [],
                "layout_type": str(item.layout_hint.get("type") or ""),
                "line_count": len(item.layout_hint.get("lines") or []),
            }
        )
    for index, model_hint in enumerate(item.model_hints, start=1):
        refs.append(
            {
                "source_type": "model_json",
                "path": str(model_hint.get("_source_path") or "*_model.json"),
                "page_index": item.page_index,
                "rank": index,
                "model_type": str(model_hint.get("type") or ""),
                "bbox": model_hint.get("bbox") or model_hint.get("poly") or [],
            }
        )
    if char_start is not None and char_end is not None:
        refs.append(
            {
                "source_type": "full_markdown",
                "path": "full.md",
                "char_start": char_start,
                "char_end": char_end,
            }
        )
    return refs
