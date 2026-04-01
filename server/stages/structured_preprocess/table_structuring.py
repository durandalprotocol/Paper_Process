from __future__ import annotations

import re
from html import unescape
from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    CleanTablesTableStructuringRecord,
    RawTablesPhysicalSplittingRecord,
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
            parsed_rows.append([_clean_html(cell) for cell in CELL_RE.findall(raw_row)])
        headers = parsed_rows[0] if parsed_rows else []
        body = parsed_rows[1:] if len(parsed_rows) > 1 else []
        summary = " | ".join(" ".join(row).strip() for row in body[:3]).strip()[:1000]
        quality_flags = [] if parsed_rows else ["table_parse_partial"]
        key_datapoints = re.findall(r"\b\d+(?:\.\d+)?%?\b", raw_table.raw_html)[:12]
        rows.append(
            CleanTablesTableStructuringRecord(
                clean_table_id=_stable_uuid(
                    run_id, paper_id, "clean-table", raw_table.raw_table_id
                ),
                run_id=run_id,
                paper_id=paper_id,
                raw_table_id=raw_table.raw_table_id,
                table_type="html_table",
                caption=raw_table.caption,
                summary=summary or (raw_table.caption or "table summary unavailable"),
                payload={
                    "headers": headers,
                    "rows": body,
                    "source_block_id": raw_table.block_id,
                    "key_datapoints": key_datapoints,
                    "text_rendering": summary,
                    "quality_flags": quality_flags,
                },
            )
        )
    return rows


def _clean_html(value: str) -> str:
    text = re.sub(r"<[^>]+>", " ", unescape(value))
    return re.sub(r"\s+", " ", text).strip()
