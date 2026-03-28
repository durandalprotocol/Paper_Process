from __future__ import annotations

import re
from typing import Any


SHORT_SECTION_SKIP_HEADINGS = {
    "aim",
    "aims",
    "consent for publication",
    "declarations",
    "objective",
    "objectives",
    "open access",
    "publisher's note",
    "publisher’s note",
    "purpose",
    "purposes",
}

SHORT_SECTION_SKIP_PREFIXES = (
    "research question",
    "research questions",
    "clinical question",
    "clinical questions",
    "consent for publication",
    "copyright",
    "declaration",
    "funding",
    "open access",
    "publisher",
    "what did we do",
    "what did we want to find out",
)


def _looks_title_like_heading(heading_norm: str, text: str) -> bool:
    normalized_heading = str(heading_norm or "").strip().lower()
    normalized_text = str(text or "").strip()
    if not normalized_heading or not normalized_text:
        return False
    if len(normalized_text) >= 200:
        return False
    return (
        len(normalized_heading) >= 80 and normalized_heading in normalized_text.lower()
    )


def _iter_paragraphs(section: dict[str, Any]) -> list[dict[str, Any]]:
    text = str(section.get("text") or "")
    if not text.strip():
        return []
    matches = list(re.finditer(r"\S.*?(?:(?:\n\s*\n)|\Z)", text, re.DOTALL))
    paragraphs: list[dict[str, Any]] = []
    for match in matches:
        paragraph = re.sub(r"\s+", " ", match.group(0)).strip()
        if not paragraph:
            continue
        paragraphs.append(
            {
                "text": paragraph,
                "char_start": match.start(),
                "char_end": match.end(),
            }
        )
    return paragraphs


def _should_skip_paragraph(section: dict[str, Any], paragraph: str) -> bool:
    lower = paragraph.lower()
    if not lower:
        return True
    if lower.startswith("![](") or "<table" in lower:
        return True
    if lower.startswith("table ") and len(paragraph) < 180:
        return True
    if lower.startswith("figure ") and len(paragraph) < 220:
        return True
    if lower.startswith("keywords:") or lower.startswith("abbreviations:"):
        return True
    if section.get("section_type") == "ABSTRACT" and lower.startswith("methods:"):
        return True
    return False


def _section_source_ref(section: dict[str, Any]) -> dict[str, Any]:
    return {
        "section_id": section["section_id"],
        "heading": section["heading"],
        "heading_norm": section.get("heading_norm", ""),
        "section_type": section.get("section_type", "OTHER"),
        "priority": section.get("priority", 0),
    }


def _chunk_payload(
    *,
    paper_id: str,
    items: list[dict[str, Any]],
    section: dict[str, Any],
    text: str,
    char_start: int,
    char_end: int,
) -> dict[str, Any]:
    chunk_text = text.strip()
    return {
        "chunk_id": f"{paper_id}:chunk:{len(items) + 1:04d}",
        "section_id": section["section_id"],
        "source_type": "section",
        "chunk_type": "section",
        "text": chunk_text,
        "char_start": max(0, char_start),
        "char_end": max(char_start, char_end),
        "word_count": len(chunk_text.split()),
        "source_ref": _section_source_ref(section),
    }


def _iter_sentence_spans(text: str) -> list[tuple[int, int]]:
    spans = [
        match.span() for match in re.finditer(r"[^.!?]+(?:[.!?]+|$)", text, re.DOTALL)
    ]
    return [(start, end) for start, end in spans if text[start:end].strip()]


def _iter_word_spans(text: str) -> list[tuple[int, int]]:
    spans = [match.span() for match in re.finditer(r"\S+(?:\s+|$)", text)]
    return [(start, end) for start, end in spans if text[start:end].strip()]


def _split_text_piece(
    text: str,
    *,
    char_start: int,
    max_chars: int,
) -> list[dict[str, Any]]:
    normalized = re.sub(r"\s+", " ", text).strip()
    if not normalized:
        return []
    if len(normalized) <= max_chars:
        return [
            {
                "text": normalized,
                "char_start": char_start,
                "char_end": char_start + len(normalized),
            }
        ]
    spans = _iter_sentence_spans(normalized)
    if len(spans) <= 1:
        spans = _iter_word_spans(normalized)
    if len(spans) <= 1:
        chunks = []
        cursor = 0
        while cursor < len(normalized):
            end = min(len(normalized), cursor + max_chars)
            chunks.append(
                {
                    "text": normalized[cursor:end].strip(),
                    "char_start": char_start + cursor,
                    "char_end": char_start + end,
                }
            )
            cursor = end
        return [chunk for chunk in chunks if chunk["text"]]
    pieces: list[dict[str, Any]] = []
    buffer_start: int | None = None
    buffer_end: int | None = None
    for start, end in spans:
        if buffer_start is None:
            buffer_start = start
            buffer_end = end
            continue
        candidate = normalized[buffer_start:end].strip()
        if len(candidate) > max_chars:
            current_buffer_start = buffer_start
            current_buffer_end = buffer_end if buffer_end is not None else end
            piece_text = normalized[current_buffer_start:current_buffer_end].strip()
            if piece_text:
                pieces.append(
                    {
                        "text": piece_text,
                        "char_start": char_start + current_buffer_start,
                        "char_end": char_start + current_buffer_end,
                    }
                )
            buffer_start = start
            buffer_end = end
            continue
        buffer_end = end
    if buffer_start is not None and buffer_end is not None:
        piece_text = normalized[buffer_start:buffer_end].strip()
        if piece_text:
            pieces.append(
                {
                    "text": piece_text,
                    "char_start": char_start + buffer_start,
                    "char_end": char_start + buffer_end,
                }
            )
    return pieces


def _split_section_chunk(
    *,
    paper_id: str,
    items: list[dict[str, Any]],
    section: dict[str, Any],
    text: str,
    char_start: int,
    char_end: int,
    max_chars: int,
) -> list[dict[str, Any]]:
    pieces = _split_text_piece(text, char_start=char_start, max_chars=max_chars)
    return [
        _chunk_payload(
            paper_id=paper_id,
            items=items,
            section=section,
            text=piece["text"],
            char_start=piece["char_start"],
            char_end=piece["char_end"],
        )
        for piece in pieces
    ]


def _materialize_buffer(buffer: list[dict[str, Any]]) -> tuple[str, int, int]:
    chunk_text = "\n\n".join(item["text"] for item in buffer).strip()
    return chunk_text, buffer[0]["char_start"], buffer[-1]["char_end"]


def _emit_section_chunks(
    section: dict[str, Any],
    paper_id: str,
    *,
    max_chars: int,
    target_chars: int = 1400,
) -> list[dict[str, Any]]:
    paragraphs = [
        paragraph
        for paragraph in _iter_paragraphs(section)
        if not _should_skip_paragraph(section, paragraph["text"])
    ]
    emitted: list[dict[str, Any]] = []
    buffer: list[dict[str, Any]] = []
    for paragraph in paragraphs:
        candidate_text = "\n\n".join(
            item["text"] for item in [*buffer, paragraph]
        ).strip()
        if buffer and len(candidate_text) > max_chars:
            chunk_text, char_start, char_end = _materialize_buffer(buffer)
            emitted.extend(
                _split_section_chunk(
                    paper_id=paper_id,
                    items=emitted,
                    section=section,
                    text=chunk_text,
                    char_start=char_start,
                    char_end=char_end,
                    max_chars=max_chars,
                )
            )
            buffer = [paragraph]
            continue
        buffer.append(paragraph)
        buffered_text = "\n\n".join(item["text"] for item in buffer).strip()
        if len(buffered_text) >= target_chars:
            emitted.extend(
                _split_section_chunk(
                    paper_id=paper_id,
                    items=emitted,
                    section=section,
                    text=buffered_text,
                    char_start=buffer[0]["char_start"],
                    char_end=buffer[-1]["char_end"],
                    max_chars=max_chars,
                )
            )
            buffer = []
    if buffer:
        chunk_text, char_start, char_end = _materialize_buffer(buffer)
        emitted.extend(
            _split_section_chunk(
                paper_id=paper_id,
                items=emitted,
                section=section,
                text=chunk_text,
                char_start=char_start,
                char_end=char_end,
                max_chars=max_chars,
            )
        )
    return emitted


def _can_merge_chunk_pair(
    left: dict[str, Any], right: dict[str, Any], *, max_chars: int
) -> bool:
    if left.get("source_type") != "section" or right.get("source_type") != "section":
        return False
    left_ref = left.get("source_ref") or {}
    right_ref = right.get("source_ref") or {}
    if left_ref.get("priority", 0) != right_ref.get("priority", 0):
        return False
    left_type = str(left_ref.get("section_type") or "OTHER")
    right_type = str(right_ref.get("section_type") or "OTHER")
    if left_type != right_type and "OTHER" not in {left_type, right_type}:
        return False
    return len(f"{left['text']}\n\n{right['text']}") <= max_chars


def _merge_chunk_pair(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    merged_text = f"{left['text']}\n\n{right['text']}".strip()
    merged = {**left}
    merged["text"] = merged_text
    merged["char_end"] = right.get("char_end", left.get("char_end"))
    merged["word_count"] = len(merged_text.split())
    merged_ref = {**(left.get("source_ref") or {})}
    right_ref = right.get("source_ref") or {}
    raw_merged_ids = [
        *(merged_ref.get("merged_section_ids") or [left.get("section_id")]),
        *(right_ref.get("merged_section_ids") or [right.get("section_id")]),
    ]
    merged_ids = list(dict.fromkeys([str(item) for item in raw_merged_ids if item]))
    raw_merged_headings = [
        *(merged_ref.get("merged_headings") or [merged_ref.get("heading")]),
        *(right_ref.get("merged_headings") or [right_ref.get("heading")]),
    ]
    merged_headings = list(
        dict.fromkeys([str(item) for item in raw_merged_headings if item])
    )
    if len(merged_ids) > 1:
        merged_ref["merged_section_ids"] = merged_ids
    if len(merged_headings) > 1:
        merged_ref["merged_headings"] = merged_headings
    merged["source_ref"] = merged_ref
    return merged


def _should_drop_short_section_chunk(chunk: dict[str, Any], *, min_chars: int) -> bool:
    if chunk.get("source_type") != "section":
        return False
    text = str(chunk.get("text") or "").strip()
    if len(text) >= min_chars:
        return False
    source_ref = chunk.get("source_ref") or {}
    heading_norm = str(source_ref.get("heading_norm") or "").strip().lower()
    if heading_norm in SHORT_SECTION_SKIP_HEADINGS:
        return True
    if _looks_title_like_heading(heading_norm, text):
        return True
    return any(
        heading_norm.startswith(prefix) for prefix in SHORT_SECTION_SKIP_PREFIXES
    )


def _assign_chunk_ids(paper_id: str, items: list[dict[str, Any]]) -> None:
    for index, item in enumerate(items, start=1):
        item["chunk_id"] = f"{paper_id}:chunk:{index:04d}"


def build_chunks(
    paper_id: str,
    run_id: str,
    generated_at: str,
    sections: dict[str, Any],
    tables: dict[str, Any],
    figures: dict[str, Any],
    min_chars: int = 200,
    max_chars: int = 2500,
) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    pending_short: dict[str, Any] | None = None

    def build_figure_text(figure: dict[str, Any]) -> str:
        parts = [figure.get("caption") or ""]
        if figure.get("figure_type"):
            parts.append(f"Figure type: {figure['figure_type']}")
        if figure.get("description"):
            parts.append(f"Description: {figure['description']}")
        if figure.get("data_points"):
            parts.append("Data points: " + "; ".join(figure["data_points"]))
        if figure.get("conclusion"):
            parts.append(f"Conclusion: {figure['conclusion']}")
        return " ".join(part.strip() for part in parts if part and part.strip()).strip()

    for section in sections["items"]:
        if section.get("priority", 0) <= 0:
            continue
        section_chunks = _emit_section_chunks(
            section,
            paper_id,
            max_chars=max_chars,
            target_chars=1400,
        )
        for chunk in section_chunks:
            if pending_short is not None:
                if _can_merge_chunk_pair(pending_short, chunk, max_chars=max_chars):
                    chunk = _merge_chunk_pair(pending_short, chunk)
                    pending_short = None
                else:
                    if not _should_drop_short_section_chunk(
                        pending_short, min_chars=min_chars
                    ):
                        items.append(pending_short)
                    pending_short = None
            if len(chunk["text"]) < min_chars:
                if _should_drop_short_section_chunk(chunk, min_chars=min_chars):
                    continue
                if items and _can_merge_chunk_pair(
                    items[-1], chunk, max_chars=max_chars
                ):
                    items[-1] = _merge_chunk_pair(items[-1], chunk)
                else:
                    pending_short = chunk
                continue
            items.append(chunk)
    if pending_short is not None:
        if _should_drop_short_section_chunk(pending_short, min_chars=min_chars):
            pending_short = None
        elif items and _can_merge_chunk_pair(
            items[-1], pending_short, max_chars=max_chars
        ):
            items[-1] = _merge_chunk_pair(items[-1], pending_short)
        else:
            items.append(pending_short)
    for table in tables["items"]:
        summary_text = str(
            table.get("text_summary") or table.get("caption") or ""
        ).strip()
        if not summary_text:
            summary_text = f"Table {table['table_id']} rows={table['row_count']} cols={table['column_count']}"
        items.append(
            {
                "chunk_id": f"{paper_id}:chunk:{len(items) + 1:04d}",
                "section_id": table.get("section_id"),
                "source_type": "table",
                "chunk_type": "table",
                "text": summary_text.strip(),
                "char_start": None,
                "char_end": None,
                "word_count": len(summary_text.split()),
                "source_ref": {
                    "table_id": table["table_id"],
                    "section_id": table.get("section_id"),
                    "section_type": table.get("section_type", "OTHER"),
                },
            }
        )
    for figure in figures["items"]:
        figure_text = build_figure_text(figure)
        items.append(
            {
                "chunk_id": f"{paper_id}:chunk:{len(items) + 1:04d}",
                "section_id": figure.get("section_id"),
                "source_type": "figure",
                "chunk_type": "figure",
                "text": figure_text,
                "char_start": None,
                "char_end": None,
                "word_count": len(figure_text.split()),
                "source_ref": {
                    "figure_id": figure["figure_id"],
                    "figure_type": figure.get("figure_type", ""),
                    "section_id": figure.get("section_id"),
                    "section_type": figure.get("section_type", "OTHER"),
                },
            }
        )
    _assign_chunk_ids(paper_id, items)
    return {
        "run_id": run_id,
        "paper_id": paper_id,
        "phase": "phase0",
        "generated_at": generated_at,
        "items": items,
        "summary": {
            "chunk_count": len(items),
            "by_source_type": {
                "section": sum(1 for item in items if item["source_type"] == "section"),
                "table": sum(1 for item in items if item["source_type"] == "table"),
                "figure": sum(1 for item in items if item["source_type"] == "figure"),
            },
            "priority_section_chunk_count": sum(
                1
                for item in items
                if item["source_type"] == "section"
                and item["source_ref"].get("priority", 0) > 0
            ),
        },
    }
