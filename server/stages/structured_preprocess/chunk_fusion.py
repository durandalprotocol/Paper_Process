from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    BlockIndexPhysicalSplittingRecord,
    CanonicalTextNodesPhysicalSplittingRecord,
    CleanImagesImageUnderstandingRecord,
    CleanTablesTableStructuringRecord,
    CleanTextsTextCleaningRecord,
    FusedChunksChunkFusionRecord,
)
from server.stages.structured_preprocess.text_normalization import (
    normalize_text_surface,
)


def _stable_uuid(*parts: object) -> str:
    return str(uuid5(NAMESPACE_URL, "::".join(str(part) for part in parts)))


def _text_sha256(text: str | None) -> str:
    normalized = normalize_text_surface(text)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


MIN_CHUNK_CHARS = 200
TARGET_CHUNK_CHARS = 1200
MAX_CHUNK_CHARS = 2200
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")
HEADING_ONLY_RE = re.compile(r"^[A-Z0-9][A-Za-z0-9\s.\-|:]{0,80}$")
METADATA_LIKE_RE = re.compile(
    r"\b(?:co-first authors?|cofirst authors?|equal contribution|author note|keywords?|correspondence|funding|acknowledg(?:e)?ments?|conflicts? of interest|disclosure|data availability statement|data sharing|peer review|orcid)\b",
    re.IGNORECASE,
)


@dataclass(slots=True)
class _Unit:
    block_id: str
    raw_text: str
    base_text: str
    fused_text: str
    section_type: str
    priority: int
    analytical_value: str
    content_nature: str
    table_refs: list[str]
    image_refs: list[str]
    char_start: int | None
    char_end: int | None
    quality_flags: list[str]
    heading: str
    is_heading_only: bool


@dataclass(slots=True)
class _Buffer:
    units: list[_Unit] = field(default_factory=list)

    def append(self, unit: _Unit) -> None:
        self.units.append(unit)

    @property
    def text(self) -> str:
        return "\n\n".join(
            unit.base_text for unit in self.units if unit.base_text
        ).strip()

    @property
    def length(self) -> int:
        return len(self.text)

    @property
    def section_type(self) -> str:
        return self.units[0].section_type if self.units else "OTHER"

    def pop_last(self) -> _Unit:
        return self.units.pop()


def run_chunk_fusion(
    *,
    run_id: str,
    paper_id: str,
    canonical_text_nodes: list[CanonicalTextNodesPhysicalSplittingRecord],
    block_index: list[BlockIndexPhysicalSplittingRecord],
    clean_texts: list[CleanTextsTextCleaningRecord],
    clean_tables: list[CleanTablesTableStructuringRecord],
    clean_images: list[CleanImagesImageUnderstandingRecord],
) -> list[FusedChunksChunkFusionRecord]:
    rows, _ = _run_chunk_fusion_internal(
        run_id=run_id,
        paper_id=paper_id,
        canonical_text_nodes=canonical_text_nodes,
        block_index=block_index,
        clean_texts=clean_texts,
        clean_tables=clean_tables,
        clean_images=clean_images,
    )
    return rows


def build_chunk_fusion_debug_artifact(
    *,
    run_id: str,
    paper_id: str,
    canonical_text_nodes: list[CanonicalTextNodesPhysicalSplittingRecord],
    block_index: list[BlockIndexPhysicalSplittingRecord],
    clean_texts: list[CleanTextsTextCleaningRecord],
    clean_tables: list[CleanTablesTableStructuringRecord],
    clean_images: list[CleanImagesImageUnderstandingRecord],
) -> dict[str, object]:
    _, debug_payload = _run_chunk_fusion_internal(
        run_id=run_id,
        paper_id=paper_id,
        canonical_text_nodes=canonical_text_nodes,
        block_index=block_index,
        clean_texts=clean_texts,
        clean_tables=clean_tables,
        clean_images=clean_images,
    )
    return debug_payload


def _run_chunk_fusion_internal(
    *,
    run_id: str,
    paper_id: str,
    canonical_text_nodes: list[CanonicalTextNodesPhysicalSplittingRecord],
    block_index: list[BlockIndexPhysicalSplittingRecord],
    clean_texts: list[CleanTextsTextCleaningRecord],
    clean_tables: list[CleanTablesTableStructuringRecord],
    clean_images: list[CleanImagesImageUnderstandingRecord],
) -> tuple[list[FusedChunksChunkFusionRecord], dict[str, object]]:
    text_by_node = {
        item.canonical_text_node_id: item
        for item in clean_texts
        if _is_completed_row(item)
    }
    raw_text_by_node = {
        item.canonical_text_node_id: item for item in canonical_text_nodes
    }
    table_by_bundle = {
        item.canonical_table_bundle_id: item
        for item in clean_tables
        if _is_completed_row(item)
    }
    image_by_bundle = {
        item.canonical_image_bundle_id: item
        for item in clean_images
        if _is_completed_row(item)
    }
    table_refs_by_label = _build_label_lookup(
        {
            bundle_id: item.caption or item.summary
            for bundle_id, item in table_by_bundle.items()
        },
        token="table",
    )
    image_refs_by_label = _build_label_lookup(
        {
            bundle_id: item.description or item.text_rendering
            for bundle_id, item in image_by_bundle.items()
        },
        token="figure",
    )
    ordered_block_index = sorted(block_index, key=_block_index_sort_key)
    refs_by_block: dict[str, dict[str, list[str]]] = {}
    for row in ordered_block_index:
        if not row.source_text_node_id or row.ref_type == "canonical_text_node":
            continue
        ref_bucket = (
            "table"
            if row.ref_type == "canonical_table_bundle"
            else "image"
            if row.ref_type == "canonical_image_bundle"
            else None
        )
        if ref_bucket is None:
            continue
        refs_by_block.setdefault(row.source_text_node_id, {"table": [], "image": []})[
            ref_bucket
        ].append(row.ref_id)

    units: list[_Unit] = []
    ordered_text_blocks = sorted(canonical_text_nodes, key=lambda item: item.node_order)
    for raw_text in ordered_text_blocks:
        clean_text = text_by_node.get(raw_text.canonical_text_node_id)
        if clean_text is None or clean_text.priority <= 0:
            continue
        text = clean_text.cleaned_text.strip()
        linked_refs = refs_by_block.get(
            raw_text.canonical_text_node_id, {"table": [], "image": []}
        )
        slot_table_refs = _resolve_slot_refs(
            text=text,
            slots=clean_text.table_slots,
            token="table",
            label_lookup=table_refs_by_label,
        )
        slot_image_refs = _resolve_slot_refs(
            text=text,
            slots=clean_text.figure_slots,
            token="figure",
            label_lookup=image_refs_by_label,
        )
        table_refs = _merge_ref_ids(
            slot_table_refs
            or (
                linked_refs["table"]
                if _looks_like_visual_caption(text, token="table")
                else []
            ),
            valid_refs=set(table_by_bundle),
        )
        image_refs = _merge_ref_ids(
            slot_image_refs
            or (
                linked_refs["image"]
                if _looks_like_visual_caption(text, token="figure")
                else []
            ),
            valid_refs=set(image_by_bundle),
        )
        gap_flags = [
            *[
                f"missing_table_structuring:{ref_id}"
                for ref_id in linked_refs["table"]
                if ref_id not in table_by_bundle
            ],
            *[
                f"missing_image_understanding:{ref_id}"
                for ref_id in linked_refs["image"]
                if ref_id not in image_by_bundle
            ],
        ]
        appended_parts: list[str] = []
        table_summaries = [
            _stable_table_support_note(table_by_bundle[item]) for item in table_refs
        ]
        image_summaries = [
            _stable_image_support_note(image_by_bundle[item]) for item in image_refs
        ]
        if table_summaries and ("table" in text.lower() or len(text) < 500):
            appended_parts.append(
                "Table evidence: "
                + " | ".join(item for item in table_summaries if item)
            )
        if image_summaries and ("figure" in text.lower() or len(text) < 500):
            appended_parts.append(
                "Figure evidence: "
                + " | ".join(item for item in image_summaries if item)
            )
        fused_text = "\n\n".join(
            [part for part in [text, *appended_parts] if part]
        ).strip()
        if not fused_text:
            continue
        heading = str(clean_text.payload.get("raw_heading") or text[:80]).strip()
        units.append(
            _Unit(
                block_id=raw_text.canonical_text_node_id,
                raw_text=raw_text.raw_text,
                base_text=text,
                fused_text=fused_text,
                section_type=clean_text.section_type,
                priority=clean_text.priority,
                analytical_value=clean_text.analytical_value,
                content_nature=clean_text.content_nature,
                table_refs=table_refs,
                image_refs=image_refs,
                char_start=raw_text.char_start,
                char_end=raw_text.char_end,
                quality_flags=[
                    *(clean_text.payload.get("quality_flags") or []),
                    *gap_flags,
                ],
                heading=heading,
                is_heading_only=_is_heading_only(text),
            )
        )

    rows: list[FusedChunksChunkFusionRecord] = []
    chunk_order = 0
    buffer = _Buffer()
    debug_units: list[dict[str, object]] = []
    skipped_units: list[dict[str, object]] = []
    pre_merge_rows: list[dict[str, object]] = []

    for unit_order, unit in enumerate(units, start=1):
        skip_metadata_like = _should_skip_metadata_like_unit(unit)
        unit_payload = _debug_unit_payload(
            unit_order=unit_order,
            unit=unit,
            skip_metadata_like=skip_metadata_like,
            raw_text_by_block=raw_text_by_node,
        )
        debug_units.append(unit_payload)
        if skip_metadata_like:
            skipped_units.append(unit_payload)

    def flush_buffer() -> None:
        nonlocal chunk_order, buffer
        if not buffer.units:
            return
        for chunk_text in _materialize_chunk_texts(buffer.text):
            chunk_order += 1
            row = _build_chunk_record(
                run_id=run_id,
                paper_id=paper_id,
                chunk_order=chunk_order,
                units=buffer.units,
                chunk_text=chunk_text,
            )
            rows.append(row)
            pre_merge_rows.append(
                _debug_chunk_payload(
                    row=row,
                    step="pre_merge",
                    source_headings=[
                        unit.heading for unit in buffer.units if unit.heading
                    ],
                )
            )
        buffer = _Buffer()

    for unit in units:
        if _should_skip_metadata_like_unit(unit):
            flush_buffer()
            continue
        if not buffer.units:
            buffer.append(unit)
            continue
        section_changed = unit.section_type != buffer.section_type
        if unit.is_heading_only:
            flush_buffer()
        elif (
            section_changed
            and buffer.length >= MIN_CHUNK_CHARS
            and not buffer.units[-1].is_heading_only
        ):
            flush_buffer()

        buffer.append(unit)

        if buffer.length > MAX_CHUNK_CHARS:
            if (
                len(buffer.units) > 1
                and len(buffer.units[-1].fused_text) < TARGET_CHUNK_CHARS
            ):
                trailing = buffer.pop_last()
                flush_buffer()
                buffer.append(trailing)
            else:
                flush_buffer()
        elif buffer.length >= TARGET_CHUNK_CHARS and not unit.is_heading_only:
            flush_buffer()

    flush_buffer()
    merged_rows = _merge_short_chunks(run_id=run_id, paper_id=paper_id, rows=rows)
    debug_payload = {
        "run_id": run_id,
        "paper_id": paper_id,
        "ordered_units": debug_units,
        "skipped_units": skipped_units,
        "pre_merge_rows": pre_merge_rows,
        "post_merge_rows": [
            _debug_chunk_payload(row=row, step="post_merge") for row in merged_rows
        ],
    }
    return merged_rows, debug_payload


def _materialize_chunk_texts(text: str) -> list[str]:
    normalized = normalize_text_surface(text)
    if not normalized:
        return []
    if len(normalized) <= MAX_CHUNK_CHARS:
        return [normalized]
    sentences = [
        item.strip() for item in SENTENCE_SPLIT_RE.split(normalized) if item.strip()
    ]
    if len(sentences) <= 1:
        return [
            normalized[i : i + TARGET_CHUNK_CHARS].strip()
            for i in range(0, len(normalized), TARGET_CHUNK_CHARS)
            if normalized[i : i + TARGET_CHUNK_CHARS].strip()
        ]
    chunks: list[str] = []
    current_parts: list[str] = []
    for sentence in sentences:
        candidate = " ".join([*current_parts, sentence]).strip()
        if current_parts and len(candidate) > MAX_CHUNK_CHARS:
            chunks.append(" ".join(current_parts).strip())
            current_parts = [sentence]
        else:
            current_parts.append(sentence)
    if current_parts:
        chunks.append(" ".join(current_parts).strip())
    if len(chunks) >= 2 and len(chunks[-1]) < MIN_CHUNK_CHARS:
        chunks[-2] = (chunks[-2].rstrip() + " " + chunks[-1].lstrip()).strip()
        chunks.pop()
    return chunks


def _build_chunk_record(
    *,
    run_id: str,
    paper_id: str,
    chunk_order: int,
    units: list[_Unit],
    chunk_text: str,
) -> FusedChunksChunkFusionRecord:
    primary = units[0]
    source_block_ids = list(dict.fromkeys(unit.block_id for unit in units))
    source_table_ids = list(
        dict.fromkeys(ref for unit in units for ref in unit.table_refs)
    )
    source_image_ids = list(
        dict.fromkeys(ref for unit in units for ref in unit.image_refs)
    )
    quality_flags = list(
        dict.fromkeys(flag for unit in units for flag in unit.quality_flags)
    )
    raw_text = "\n\n".join(unit.raw_text for unit in units if unit.raw_text).strip()
    content_natures = {unit.content_nature for unit in units}
    analytical_value = (
        "high"
        if any(unit.analytical_value == "high" for unit in units)
        else primary.analytical_value
    )
    return FusedChunksChunkFusionRecord(
        chunk_id=_stable_uuid(
            run_id, paper_id, "chunk", chunk_order, *source_block_ids
        ),
        run_id=run_id,
        paper_id=paper_id,
        chunk_order=chunk_order,
        chunk_type=("mixed" if source_table_ids or source_image_ids else "text"),
        chunk_text=normalize_text_surface(chunk_text),
        section_type=primary.section_type,
        priority=max(unit.priority for unit in units),
        has_stats=bool(re.search(r"\b\d+(?:\.\d+)?%?\b", chunk_text)),
        source_text_node_ids=source_block_ids,
        source_table_bundle_ids=source_table_ids,
        source_image_bundle_ids=source_image_ids,
        provenance_refs=_build_provenance_refs(units),
        payload={
            "primary_text_node_id": primary.block_id,
            "source_block_ids": source_block_ids,
            "source_table_ids": source_table_ids,
            "source_image_ids": source_image_ids,
            "quality_flags": quality_flags,
        },
        raw_text=raw_text,
        analytical_value=analytical_value,
        content_nature=(
            "mixed" if len(content_natures) > 1 else primary.content_nature
        ),
        char_start=min(
            (unit.char_start for unit in units if unit.char_start is not None),
            default=None,
        ),
        char_end=max(
            (unit.char_end for unit in units if unit.char_end is not None), default=None
        ),
    )


def _merge_short_chunks(
    *, run_id: str, paper_id: str, rows: list[FusedChunksChunkFusionRecord]
) -> list[FusedChunksChunkFusionRecord]:
    if not rows:
        return rows
    merged: list[FusedChunksChunkFusionRecord] = []
    index = 0
    while index < len(rows):
        current = rows[index]
        current_len = len(current.chunk_text or "")
        next_row = rows[index + 1] if index + 1 < len(rows) else None
        if (
            current_len < MIN_CHUNK_CHARS
            and merged
            and _can_merge_chunks(merged[-1], current)
        ):
            merged[-1] = _combine_chunk_records(
                run_id=run_id,
                paper_id=paper_id,
                chunk_order=merged[-1].chunk_order,
                left=merged[-1],
                right=current,
            )
            index += 1
            continue
        if (
            current_len < MIN_CHUNK_CHARS
            and next_row is not None
            and _can_merge_chunks(current, next_row)
        ):
            merged_row = _combine_chunk_records(
                run_id=run_id,
                paper_id=paper_id,
                chunk_order=(merged[-1].chunk_order + 1) if merged else 1,
                left=current,
                right=next_row,
            )
            merged.append(merged_row)
            index += 2
            continue
        merged.append(current)
        index += 1

    renumbered: list[FusedChunksChunkFusionRecord] = []
    for order, row in enumerate(merged, start=1):
        source_block_ids = list(
            row.payload.get("source_block_ids") or [row.primary_text_node_id]
        )
        renumbered.append(
            FusedChunksChunkFusionRecord(
                **{
                    **row.to_dict(),
                    "chunk_id": _stable_uuid(
                        run_id, paper_id, "chunk", order, *source_block_ids
                    ),
                    "chunk_order": order,
                }
            )
        )
    return renumbered


def _can_merge_chunks(
    left: FusedChunksChunkFusionRecord, right: FusedChunksChunkFusionRecord
) -> bool:
    if left.section_type != right.section_type:
        return False
    return (left.chunk_type in {"text", "mixed"}) and (
        right.chunk_type in {"text", "mixed"}
    )


def _combine_chunk_records(
    *,
    run_id: str,
    paper_id: str,
    chunk_order: int,
    left: FusedChunksChunkFusionRecord,
    right: FusedChunksChunkFusionRecord,
) -> FusedChunksChunkFusionRecord:
    source_block_ids = list(
        dict.fromkeys(
            [
                *(left.payload.get("source_block_ids") or [left.primary_text_node_id]),
                *(
                    right.payload.get("source_block_ids")
                    or [right.primary_text_node_id]
                ),
            ]
        )
    )
    source_table_ids = list(
        dict.fromkeys(
            [
                *(left.payload.get("source_table_ids") or left.source_table_bundle_ids),
                *(
                    right.payload.get("source_table_ids")
                    or right.source_table_bundle_ids
                ),
            ]
        )
    )
    source_image_ids = list(
        dict.fromkeys(
            [
                *(left.payload.get("source_image_ids") or left.source_image_bundle_ids),
                *(
                    right.payload.get("source_image_ids")
                    or right.source_image_bundle_ids
                ),
            ]
        )
    )
    quality_flags = list(
        dict.fromkeys(
            [
                *(left.payload.get("quality_flags") or []),
                *(right.payload.get("quality_flags") or []),
                "merged_short_chunk",
            ]
        )
    )
    chunk_text = "\n\n".join(
        part for part in [left.chunk_text.strip(), right.chunk_text.strip()] if part
    ).strip()
    raw_text = "\n\n".join(
        part for part in [left.raw_text.strip(), right.raw_text.strip()] if part
    ).strip()
    return FusedChunksChunkFusionRecord(
        chunk_id=_stable_uuid(
            run_id, paper_id, "chunk", chunk_order, *source_block_ids
        ),
        run_id=run_id,
        paper_id=paper_id,
        chunk_order=chunk_order,
        chunk_type=("mixed" if source_table_ids or source_image_ids else "text"),
        chunk_text=normalize_text_surface(chunk_text),
        section_type=left.section_type,
        priority=max(left.priority, right.priority),
        has_stats=left.has_stats or right.has_stats,
        source_text_node_ids=source_block_ids,
        source_table_bundle_ids=source_table_ids,
        source_image_bundle_ids=source_image_ids,
        provenance_refs=_merge_provenance_refs(
            left.provenance_refs, right.provenance_refs
        ),
        payload={
            "primary_text_node_id": left.primary_text_node_id,
            "source_block_ids": source_block_ids,
            "source_table_ids": source_table_ids,
            "source_image_ids": source_image_ids,
            "quality_flags": quality_flags,
        },
        raw_text=raw_text,
        analytical_value="high"
        if "high" in {left.analytical_value, right.analytical_value}
        else left.analytical_value,
        content_nature=(
            left.content_nature
            if left.content_nature == right.content_nature
            else "mixed"
        ),
        char_start=min(
            value for value in [left.char_start, right.char_start] if value is not None
        )
        if any(value is not None for value in [left.char_start, right.char_start])
        else None,
        char_end=max(
            value for value in [left.char_end, right.char_end] if value is not None
        )
        if any(value is not None for value in [left.char_end, right.char_end])
        else None,
    )


def _is_heading_only(text: str) -> bool:
    normalized = str(text or "").strip()
    if not normalized:
        return True
    if len(normalized) <= 120 and HEADING_ONLY_RE.match(normalized):
        return not bool(re.search(r"[.!?]", normalized))
    return False


def _should_skip_metadata_like_unit(unit: _Unit) -> bool:
    if unit.section_type == "METADATA":
        return True
    text = unit.fused_text.strip()
    if not text or len(text) > 320:
        return False
    if not METADATA_LIKE_RE.search(text):
        return False
    if unit.is_heading_only:
        return True
    lowered = text.lower()
    if lowered.startswith(
        (
            "keywords",
            "keyword",
            "correspondence",
            "funding",
            "data availability statement",
            "data sharing",
            "peer review",
            "orcid",
        )
    ):
        return True
    return text.count(",") + text.count(";") >= 2


def _debug_unit_payload(
    *,
    unit_order: int,
    unit: _Unit,
    skip_metadata_like: bool,
    raw_text_by_block: dict[str, CanonicalTextNodesPhysicalSplittingRecord],
) -> dict[str, object]:
    raw_text = raw_text_by_block.get(unit.block_id)
    return {
        "unit_order": unit_order,
        "block_id": unit.block_id,
        "block_index": int(raw_text.node_order) if raw_text is not None else None,
        "section_type": unit.section_type,
        "priority": unit.priority,
        "analytical_value": unit.analytical_value,
        "content_nature": unit.content_nature,
        "heading": unit.heading,
        "is_heading_only": unit.is_heading_only,
        "skip_metadata_like": skip_metadata_like,
        "table_refs": list(unit.table_refs),
        "image_refs": list(unit.image_refs),
        "base_text_sha256": _text_sha256(unit.base_text),
        "fused_text_sha256": _text_sha256(unit.fused_text),
        "text_preview": unit.base_text[:160],
    }


def _debug_chunk_payload(
    *,
    row: FusedChunksChunkFusionRecord,
    step: str,
    source_headings: list[str] | None = None,
) -> dict[str, object]:
    source_block_ids = list(
        row.payload.get("source_block_ids") or [row.primary_text_node_id]
    )
    return {
        "step": step,
        "chunk_order": row.chunk_order,
        "chunk_type": row.chunk_type,
        "section_type": row.section_type,
        "primary_text_node_id": row.primary_text_node_id,
        "source_block_ids": source_block_ids,
        "source_heading": (source_headings or [])[0] if source_headings else "",
        "source_headings": list(source_headings or []),
        "quality_flags": list(row.payload.get("quality_flags") or []),
        "text_sha256": _text_sha256(row.chunk_text),
        "text_preview": (row.chunk_text or "")[:200],
    }


def _build_provenance_refs(units: list[_Unit]) -> list[dict[str, object]]:
    refs: list[dict[str, object]] = []
    seen: set[str] = set()
    for unit in units:
        signature = f"text:{unit.block_id}"
        if signature not in seen:
            seen.add(signature)
            refs.append({"source_type": "canonical_text_node", "ref_id": unit.block_id})
        for table_id in unit.table_refs:
            signature = f"table:{table_id}"
            if signature not in seen:
                seen.add(signature)
                refs.append(
                    {"source_type": "canonical_table_bundle", "ref_id": table_id}
                )
        for image_id in unit.image_refs:
            signature = f"image:{image_id}"
            if signature not in seen:
                seen.add(signature)
                refs.append(
                    {"source_type": "canonical_image_bundle", "ref_id": image_id}
                )
    return refs


def _is_completed_row(item: object) -> bool:
    payload = getattr(item, "payload", {}) or {}
    return str(payload.get("processing_status") or "completed") == "completed"


def _merge_provenance_refs(
    left: list[dict[str, object]], right: list[dict[str, object]]
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    seen: set[str] = set()
    for item in [*left, *right]:
        signature = f"{item.get('source_type')}::{item.get('ref_id')}"
        if signature in seen:
            continue
        seen.add(signature)
        rows.append(dict(item))
    return rows


def _compact_support_note(text: str | None) -> str:
    normalized = normalize_text_surface(text)
    if not normalized:
        return ""
    sentence = SENTENCE_SPLIT_RE.split(normalized, maxsplit=1)[0].strip()
    if sentence and len(sentence) <= 180:
        return sentence
    return normalized[:177].rstrip() + "..."


def _stable_table_support_note(item: CleanTablesTableStructuringRecord) -> str:
    caption = normalize_text_surface(item.caption or "")
    if caption:
        return _compact_support_note(caption)
    structured = item.structured_data or {}
    headers = structured.get("headers") or []
    rows = structured.get("rows") or []
    fallback = _compact_support_note(
        "\n".join(
            part
            for part in [
                "Headers: " + " | ".join(str(cell) for cell in headers[:6])
                if headers
                else "",
                "Row: " + " | ".join(str(cell) for cell in rows[0][:6])
                if rows and isinstance(rows[0], list)
                else "",
            ]
            if part
        )
    )
    return fallback or _compact_support_note(item.text_rendering)


def _stable_image_support_note(item: CleanImagesImageUnderstandingRecord) -> str:
    structured = item.structured_data or {}
    caption = normalize_text_surface(structured.get("caption") or "")
    if caption:
        return _compact_support_note(caption)
    footnote = normalize_text_surface(structured.get("footnote") or "")
    if footnote:
        return _compact_support_note(footnote)
    figure_type = normalize_text_surface(item.figure_type or "general")
    return _compact_support_note(f"Figure type: {figure_type}")


def _merge_ref_ids(*groups: list[str], valid_refs: set[str]) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for group in groups:
        for ref_id in group:
            if ref_id in valid_refs and ref_id not in seen:
                seen.add(ref_id)
                merged.append(ref_id)
    return merged


def _build_label_lookup(
    text_by_ref: dict[str, str], *, token: str
) -> dict[str, list[str]]:
    lookup: dict[str, list[str]] = {}
    for ref_id, text in text_by_ref.items():
        for label in _extract_reference_numbers(text, token=token):
            lookup.setdefault(label, []).append(ref_id)
    return lookup


def _resolve_slot_refs(
    *,
    text: str,
    slots: list[dict[str, object]],
    token: str,
    label_lookup: dict[str, list[str]],
) -> list[str]:
    resolved: list[str] = []
    seen: set[str] = set()
    labels = _extract_reference_numbers(text, token=token)
    for slot in slots:
        ref_id = str(slot.get("ref_id") or "").strip()
        if ref_id and ref_id not in seen:
            seen.add(ref_id)
            resolved.append(ref_id)
    for label in labels:
        for ref_id in label_lookup.get(label, []):
            if ref_id not in seen:
                seen.add(ref_id)
                resolved.append(ref_id)
    return resolved


def _extract_reference_numbers(text: str | None, *, token: str) -> list[str]:
    normalized = normalize_text_surface(text)
    if not normalized:
        return []
    pattern = re.compile(rf"\b{re.escape(token)}\s+(\d+)\b", re.IGNORECASE)
    return list(dict.fromkeys(match.group(1) for match in pattern.finditer(normalized)))


def _looks_like_visual_caption(text: str | None, *, token: str) -> bool:
    normalized = normalize_text_surface(text)
    if not normalized:
        return False
    return bool(re.match(rf"^{re.escape(token)}\s+\d+\b", normalized, re.IGNORECASE))


def _block_index_sort_key(
    item: BlockIndexPhysicalSplittingRecord,
) -> tuple[int, int, int, str]:
    ref_type_rank = {
        "canonical_text_node": 0,
        "canonical_table_bundle": 1,
        "canonical_image_bundle": 2,
    }
    payload = item.payload or {}
    return (
        int(item.position or 0),
        ref_type_rank.get(item.ref_type, 9),
        int(payload.get("item_index") or 0),
        str(item.ref_type or ""),
    )
