from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ParseAuthorityItem:
    page_index: int
    item_index: int
    global_index: int
    item_type: str
    bbox: list[float]
    content: dict[str, Any]
    flat_hint: dict[str, Any] | None
    layout_hint: dict[str, Any] | None
    model_hints: list[dict[str, Any]]


@dataclass(frozen=True)
class ParseAuthorityBundle:
    parse_root: Path
    full_markdown: str
    content_list: list[list[dict[str, Any]]]
    flat_content_lists: dict[str, list[dict[str, Any]]]
    layout: dict[str, Any]
    model_files: dict[str, Any]
    image_inventory: list[str]
    items: list[ParseAuthorityItem]
    type_counts: dict[str, int]


def _load_parse_authority(parse_root: Path) -> ParseAuthorityBundle:
    full_markdown_path = parse_root.joinpath("full.md")
    full_markdown = (
        full_markdown_path.read_text(encoding="utf-8")
        if full_markdown_path.exists()
        else ""
    )
    content_list = json.loads(
        parse_root.joinpath("content_list_v2.json").read_text(encoding="utf-8")
    )
    layout = json.loads(parse_root.joinpath("layout.json").read_text(encoding="utf-8"))
    flat_content_lists = {
        path.name: json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(parse_root.glob("*_content_list.json"))
    }
    model_files = {
        path.name: json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(parse_root.glob("*_model.json"))
    }
    image_inventory = sorted(
        str(path.relative_to(parse_root)).replace("\\", "/")
        for path in parse_root.joinpath("images").rglob("*")
        if path.is_file()
    )
    items: list[ParseAuthorityItem] = []
    type_counts: dict[str, int] = {}
    global_index = 0
    for page_index, page_items in enumerate(_normalize_pages(content_list), start=1):
        page_layout = _layout_blocks_for_page(layout, page_index)
        page_model_hints = _model_blocks_for_page(model_files, page_index)
        page_flat_items = _flat_items_for_page(flat_content_lists, page_index)
        for item_index, raw_item in enumerate(page_items, start=1):
            global_index += 1
            item_type = str(raw_item.get("type") or "unknown")
            type_counts[item_type] = type_counts.get(item_type, 0) + 1
            bbox = [float(value) for value in (raw_item.get("bbox") or [])]
            items.append(
                ParseAuthorityItem(
                    page_index=page_index,
                    item_index=item_index,
                    global_index=global_index,
                    item_type=item_type,
                    bbox=bbox,
                    content=dict(raw_item.get("content") or {}),
                    flat_hint=_match_flat_hint(page_flat_items, item_type, bbox),
                    layout_hint=_match_layout_hint(page_layout, item_type, bbox),
                    model_hints=_match_model_hints(page_model_hints, bbox),
                )
            )
    return ParseAuthorityBundle(
        parse_root=parse_root,
        full_markdown=full_markdown,
        content_list=_normalize_pages(content_list),
        flat_content_lists=flat_content_lists,
        layout=layout,
        model_files=model_files,
        image_inventory=image_inventory,
        items=items,
        type_counts=type_counts,
    )


def extract_text(item: ParseAuthorityItem) -> str:
    item_type = item.item_type.lower()
    if item_type == "title":
        return _content_nodes_to_text(item.content.get("title_content") or [])
    if item_type == "paragraph":
        return _content_nodes_to_text(item.content.get("paragraph_content") or [])
    if item_type == "list":
        pieces: list[str] = []
        for entry in item.content.get("list_items") or []:
            if not isinstance(entry, dict):
                continue
            pieces.append(_content_nodes_to_text(entry.get("item_content") or []))
        return "\n".join(piece for piece in pieces if piece).strip()
    if item_type in {"page_header", "page_footer", "page_number"}:
        return ""
    for key in item.content:
        value = item.content.get(key)
        if isinstance(value, list):
            text = _content_nodes_to_text(value)
            if text:
                return text
    return ""


def extract_caption(nodes: list[dict[str, Any]] | None) -> str | None:
    text = _content_nodes_to_text(nodes or [])
    return text or None


def _normalize_pages(content_list: Any) -> list[list[dict[str, Any]]]:
    pages: list[list[dict[str, Any]]] = []
    if not isinstance(content_list, list):
        return pages
    for page in content_list:
        if isinstance(page, list):
            pages.append([dict(item) for item in page if isinstance(item, dict)])
        elif isinstance(page, dict):
            pages.append([dict(page)])
    return pages


def _content_nodes_to_text(nodes: list[Any]) -> str:
    pieces: list[str] = []
    for node in nodes:
        if not isinstance(node, dict):
            continue
        content = node.get("content")
        if isinstance(content, str):
            pieces.append(content)
        elif isinstance(content, list):
            pieces.append(_content_nodes_to_text(content))
    return " ".join(piece.strip() for piece in pieces if str(piece).strip()).strip()


def _flat_items_for_page(
    flat_content_lists: dict[str, list[dict[str, Any]]], page_index: int
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    zero_based = page_index - 1
    for source_path, payload in flat_content_lists.items():
        if not isinstance(payload, list):
            continue
        for item in payload:
            if not isinstance(item, dict):
                continue
            if int(item.get("page_idx") or -1) != zero_based:
                continue
            rows.append({**dict(item), "_source_path": source_path})
    return rows


def _layout_blocks_for_page(
    layout: dict[str, Any], page_index: int
) -> list[dict[str, Any]]:
    pdf_info = layout.get("pdf_info") if isinstance(layout, dict) else []
    if not isinstance(pdf_info, list) or page_index - 1 >= len(pdf_info):
        return []
    page = pdf_info[page_index - 1]
    if not isinstance(page, dict):
        return []
    return [
        dict(block)
        for block in page.get("para_blocks") or []
        if isinstance(block, dict)
    ]


def _model_blocks_for_page(
    model_files: dict[str, Any], page_index: int
) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    for source_path, payload in model_files.items():
        if not isinstance(payload, list) or page_index - 1 >= len(payload):
            continue
        page = payload[page_index - 1]
        if isinstance(page, list):
            blocks.extend(
                {**dict(item), "_source_path": source_path}
                for item in page
                if isinstance(item, dict)
            )
    return blocks


def _match_layout_hint(
    layout_blocks: list[dict[str, Any]], item_type: str, bbox: list[float]
) -> dict[str, Any] | None:
    if not bbox:
        return None
    matched: dict[str, Any] | None = None
    best_distance: float | None = None
    for block in layout_blocks:
        candidate_bbox = block.get("bbox") or []
        if len(candidate_bbox) != 4:
            continue
        distance = _bbox_distance(bbox, [float(value) for value in candidate_bbox])
        if best_distance is None or distance < best_distance:
            best_distance = distance
            matched = block
    return matched


def _match_flat_hint(
    flat_items: list[dict[str, Any]], item_type: str, bbox: list[float]
) -> dict[str, Any] | None:
    if not bbox:
        return None
    matched: dict[str, Any] | None = None
    best_distance: float | None = None
    normalized_type = item_type.lower()
    for item in flat_items:
        flat_type = str(item.get("type") or "").lower()
        if normalized_type in {"title", "paragraph", "list"} and flat_type not in {
            "text",
            "list",
        }:
            continue
        candidate_bbox = item.get("bbox") or []
        if len(candidate_bbox) != 4:
            continue
        distance = _bbox_distance(bbox, [float(value) for value in candidate_bbox])
        if best_distance is None or distance < best_distance:
            best_distance = distance
            matched = item
    return matched


def _match_model_hints(
    model_blocks: list[dict[str, Any]], bbox: list[float]
) -> list[dict[str, Any]]:
    if not bbox:
        return []
    matches: list[tuple[float, dict[str, Any]]] = []
    for block in model_blocks:
        candidate_bbox = block.get("poly") or block.get("bbox") or []
        normalized_bbox = _normalize_model_bbox(candidate_bbox)
        if len(normalized_bbox) != 4:
            continue
        matches.append((_bbox_distance(bbox, normalized_bbox), block))
    matches.sort(key=lambda item: item[0])
    return [block for _, block in matches[:3]]


def _normalize_model_bbox(values: list[Any]) -> list[float]:
    if len(values) == 4:
        return [float(value) for value in values]
    if len(values) == 8:
        xs = [float(values[index]) for index in range(0, 8, 2)]
        ys = [float(values[index]) for index in range(1, 8, 2)]
        return [min(xs), min(ys), max(xs), max(ys)]
    return []


def _bbox_distance(left: list[float], right: list[float]) -> float:
    left_center = ((left[0] + left[2]) / 2.0, (left[1] + left[3]) / 2.0)
    right_center = ((right[0] + right[2]) / 2.0, (right[1] + right[3]) / 2.0)
    return abs(left_center[0] - right_center[0]) + abs(left_center[1] - right_center[1])
