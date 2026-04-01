from __future__ import annotations

import re
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    BlockIndexPhysicalSplittingRecord,
    RawImagesPhysicalSplittingRecord,
    RawTablesPhysicalSplittingRecord,
    TextBlocksPhysicalSplittingRecord,
)


IMAGE_RE = re.compile(r"!\[]\((images/[^)]+)\)")
TABLE_RE = re.compile(r"<table>.*?</table>", re.DOTALL | re.IGNORECASE)


def _stable_uuid(*parts: object) -> str:
    return str(uuid5(NAMESPACE_URL, "::".join(str(part) for part in parts)))


def run_physical_splitting(
    *, run_id: str, paper_id: str, parse_root: Path, markdown_text: str
) -> tuple[
    list[TextBlocksPhysicalSplittingRecord],
    list[RawTablesPhysicalSplittingRecord],
    list[RawImagesPhysicalSplittingRecord],
    list[BlockIndexPhysicalSplittingRecord],
]:
    normalized = markdown_text.replace("\r\n", "\n")
    pieces = [item.strip() for item in re.split(r"\n\s*\n", normalized) if item.strip()]
    text_blocks: list[TextBlocksPhysicalSplittingRecord] = []
    raw_tables: list[RawTablesPhysicalSplittingRecord] = []
    raw_images: list[RawImagesPhysicalSplittingRecord] = []
    block_index: list[BlockIndexPhysicalSplittingRecord] = []
    cursor = 0
    table_index = 0
    image_index = 0
    for position, piece in enumerate(pieces, start=1):
        start = normalized.find(piece, cursor)
        if start < 0:
            start = cursor
        end = start + len(piece)
        cursor = end
        block_id = _stable_uuid(run_id, paper_id, "block", position)
        text_blocks.append(
            TextBlocksPhysicalSplittingRecord(
                block_id=block_id,
                run_id=run_id,
                paper_id=paper_id,
                block_index=position,
                raw_text=piece,
                char_start=start,
                char_end=end,
                payload={
                    "raw_heading": piece.splitlines()[0].lstrip("# ")
                    if piece.startswith("#")
                    else "",
                    "raw_section_hint": piece.splitlines()[0].lstrip("# ")
                    if piece.startswith("#")
                    else "",
                    "parse_root": parse_root.as_posix(),
                },
            )
        )
        block_index.append(
            BlockIndexPhysicalSplittingRecord(
                id=_stable_uuid(run_id, paper_id, "block-index", "text", position),
                run_id=run_id,
                paper_id=paper_id,
                block_id=block_id,
                ref_type="text_block",
                ref_id=block_id,
                position=position,
                payload={"source_offset_start": start, "source_offset_end": end},
            )
        )
        for table_match in TABLE_RE.finditer(piece):
            table_index += 1
            raw_table_id = _stable_uuid(run_id, paper_id, "table", table_index)
            raw_tables.append(
                RawTablesPhysicalSplittingRecord(
                    raw_table_id=raw_table_id,
                    run_id=run_id,
                    paper_id=paper_id,
                    block_id=block_id,
                    table_index=table_index,
                    raw_html=table_match.group(0),
                    caption=_extract_caption(piece),
                    payload={"source_block_id": block_id, "block_index": position},
                )
            )
            block_index.append(
                BlockIndexPhysicalSplittingRecord(
                    id=_stable_uuid(
                        run_id, paper_id, "block-index", "table", table_index
                    ),
                    run_id=run_id,
                    paper_id=paper_id,
                    block_id=block_id,
                    ref_type="table",
                    ref_id=raw_table_id,
                    position=position,
                    payload={"source_offset_start": start, "source_offset_end": end},
                )
            )
        for image_match in IMAGE_RE.finditer(piece):
            image_index += 1
            rel_path = image_match.group(1)
            raw_image_id = _stable_uuid(run_id, paper_id, "image", image_index)
            raw_images.append(
                RawImagesPhysicalSplittingRecord(
                    raw_image_id=raw_image_id,
                    run_id=run_id,
                    paper_id=paper_id,
                    block_id=block_id,
                    image_index=image_index,
                    file_path=(parse_root / rel_path).as_posix(),
                    caption=_extract_caption(piece),
                    payload={
                        "source_block_id": block_id,
                        "relative_path": rel_path,
                        "exists": (parse_root / rel_path).exists(),
                    },
                )
            )
            block_index.append(
                BlockIndexPhysicalSplittingRecord(
                    id=_stable_uuid(
                        run_id, paper_id, "block-index", "image", image_index
                    ),
                    run_id=run_id,
                    paper_id=paper_id,
                    block_id=block_id,
                    ref_type="image",
                    ref_id=raw_image_id,
                    position=position,
                    payload={"source_offset_start": start, "source_offset_end": end},
                )
            )
    return text_blocks, raw_tables, raw_images, block_index


def _extract_caption(block_text: str) -> str | None:
    lines = [line.strip() for line in block_text.splitlines() if line.strip()]
    if not lines:
        return None
    for line in lines:
        upper = line.upper().replace(" ", "")
        if (
            upper.startswith("FIGURE")
            or upper.startswith("TABLE")
            or upper.startswith("FIG")
        ):
            return line
    if len(lines) > 1:
        return lines[-1][:500]
    return None
