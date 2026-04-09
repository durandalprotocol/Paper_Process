from __future__ import annotations

import html
import re
from typing import Any


TABLE_RE = re.compile(r"<table>.*?</table>", re.IGNORECASE | re.DOTALL)
ROW_RE = re.compile(r"<tr.*?</tr>", re.IGNORECASE | re.DOTALL)
CELL_RE = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.IGNORECASE | re.DOTALL)


def _normalize_cell(cell_html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", cell_html)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _resolve_section(
    source_line: int, sections: dict[str, Any]
) -> dict[str, Any] | None:
    for section in sections["items"]:
        if section["start_line"] <= source_line <= section["end_line"]:
            return section
    return None


def _looks_like_table_markup(text: str) -> bool:
    lower = text.lower()
    return any(
        token in lower for token in ["<table", "<tr", "<td", "</table", "</tr", "</td"]
    )


def _resolve_caption(
    *, start_line: int, lines: list[str], section: dict[str, Any] | None
) -> str:
    candidates: list[str] = []
    for probe in range(start_line - 2, -1, -1):
        candidate = lines[probe].strip()
        if not candidate:
            if candidates:
                break
            continue
        if candidate.startswith("#"):
            break
        if _looks_like_table_markup(candidate):
            continue
        normalized = candidate[:240]
        candidates.append(normalized)
        if normalized.lower().startswith(("table ", "summary of findings")):
            return normalized
        if len(candidates) >= 2:
            break
    if candidates:
        return candidates[0]
    if section and section.get("heading"):
        return str(section["heading"])[:240]
    return ""


def _build_text_summary(caption: str, headers: list[str], rows: list[list[str]]) -> str:
    preview_rows = [row for row in rows[:3] if any(cell for cell in row)]
    parts = []
    if caption:
        parts.append(caption)
    if headers:
        parts.append("Columns: " + ", ".join(headers))
    for row in preview_rows:
        rendered = "; ".join(
            f"{headers[idx]}={value}" if idx < len(headers) and headers[idx] else value
            for idx, value in enumerate(row)
            if value
        )
        if rendered:
            parts.append(rendered)
    return " ".join(part for part in parts if part).strip()


def extract_tables(
    clean_text: str,
    sections: dict[str, Any],
    paper_id: str,
    run_id: str,
    generated_at: str,
) -> dict[str, Any]:
    lines = clean_text.splitlines()
    items: list[dict[str, Any]] = []
    for idx, match in enumerate(TABLE_RE.finditer(clean_text), start=1):
        start_line = clean_text[: match.start()].count("\n") + 1
        end_line = clean_text[: match.end()].count("\n") + 1
        html_blob = match.group(0)
        raw_rows = [
            [_normalize_cell(cell) for cell in CELL_RE.findall(row)]
            for row in ROW_RE.findall(html_blob)
        ]
        raw_rows = [row for row in raw_rows if row]
        headers = raw_rows[0] if raw_rows else []
        rows = raw_rows[1:] if len(raw_rows) > 1 else []
        section = _resolve_section(start_line, sections)
        caption = _resolve_caption(start_line=start_line, lines=lines, section=section)
        items.append(
            {
                "table_id": f"{paper_id}:table:{idx:03d}",
                "section_id": section["section_id"] if section else None,
                "section_type": section["section_type"] if section else "OTHER",
                "caption": caption,
                "html": html_blob,
                "headers": headers,
                "rows": rows,
                "text_summary": _build_text_summary(caption, headers, rows),
                "row_count": len(rows),
                "column_count": max((len(row) for row in raw_rows), default=0),
                "source_lines": list(range(start_line, end_line + 1)),
            }
        )
    return {
        "run_id": run_id,
        "paper_id": paper_id,
        "phase": "phase0",
        "generated_at": generated_at,
        "items": items,
        "summary": {
            "table_count": len(items),
            "rows_total": sum(item["row_count"] for item in items),
        },
    }
