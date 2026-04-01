from __future__ import annotations

import re
from html import unescape
from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    CleanTablesTableStructuringRecord,
    RawTablesPhysicalSplittingRecord,
)
from server.stages.structured_preprocess.numeric_utils import extract_datapoints
from server.stages.structured_preprocess.text_normalization import (
    normalize_text_surface,
)


def _stable_uuid(*parts: object) -> str:
    return str(uuid5(NAMESPACE_URL, "::".join(str(part) for part in parts)))


CELL_RE = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.IGNORECASE | re.DOTALL)
ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.IGNORECASE | re.DOTALL)


def run_table_structuring(
    *, run_id: str, paper_id: str, raw_tables: list[RawTablesPhysicalSplittingRecord]
) -> list[CleanTablesTableStructuringRecord]:
    rows: list[CleanTablesTableStructuringRecord] = []
    for raw_table in raw_tables:
        parsed_rows = []
        for raw_row in ROW_RE.findall(raw_table.raw_html):
            parsed_rows.append(
                [
                    normalize_text_surface(_clean_html(cell))
                    for cell in CELL_RE.findall(raw_row)
                ]
            )
        headers = parsed_rows[0] if parsed_rows else []
        body = parsed_rows[1:] if len(parsed_rows) > 1 else []
        caption = normalize_text_surface(raw_table.caption or "")
        footnote = normalize_text_surface(
            str(raw_table.payload.get("table_footnote") or "")
        )
        text_rendering = _build_text_rendering(caption, headers, body, footnote)
        summary = normalize_text_surface(
            text_rendering[:1000] or (caption or "table summary unavailable")
        )
        quality_flags = [] if parsed_rows else ["table_parse_partial"]
        key_datapoints = extract_datapoints(text_rendering)
        structured_data = {
            "headers": headers,
            "rows": body,
            "footnote": footnote,
            "image_source_path": raw_table.payload.get("image_source_path"),
        }
        rows.append(
            CleanTablesTableStructuringRecord(
                clean_table_id=_stable_uuid(
                    run_id, paper_id, "clean-table", raw_table.raw_table_id
                ),
                run_id=run_id,
                paper_id=paper_id,
                raw_table_id=raw_table.raw_table_id,
                table_type=str(raw_table.payload.get("table_type") or "html_table"),
                caption=caption,
                summary=summary,
                structured_data=structured_data,
                key_datapoints=key_datapoints,
                text_rendering=text_rendering,
                payload={
                    "source_block_id": raw_table.block_id,
                    "page_index": raw_table.payload.get("page_index"),
                    "bbox": raw_table.payload.get("bbox"),
                    "quality_flags": quality_flags,
                },
            )
        )
    return rows


def _clean_html(value: str) -> str:
    text = re.sub(r"<[^>]+>", " ", unescape(value))
    return normalize_text_surface(re.sub(r"\s+", " ", text).strip())


def _build_text_rendering(
    caption: str, headers: list[str], body: list[list[str]], footnote: str
) -> str:
    lines: list[str] = []
    if caption:
        lines.append(caption)
    if headers:
        lines.append("Headers: " + " | ".join(headers))
    for row in body[:8]:
        lines.append("Row: " + " | ".join(row))
    if footnote:
        lines.append("Footnote: " + footnote)
    return "\n".join(line for line in lines if line).strip()
