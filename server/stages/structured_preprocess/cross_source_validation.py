from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    CleanImagesImageUnderstandingRecord,
    CleanTablesTableStructuringRecord,
    CleanTextsTextCleaningRecord,
    CrossSourceFlagsCrossSourceValidationRecord,
    FusedChunksChunkFusionRecord,
)
from server.stages.structured_preprocess.numeric_utils import extract_datapoints
from server.stages.structured_preprocess.provider_gateway import (
    StructuredPreprocessProviderContext,
    sanitized_provider_error,
)


def _stable_uuid(*parts: object) -> str:
    return str(uuid5(NAMESPACE_URL, "::".join(str(part) for part in parts)))


def run_cross_source_validation(
    *,
    run_id: str,
    paper_id: str,
    clean_texts: list[CleanTextsTextCleaningRecord],
    clean_tables: list[CleanTablesTableStructuringRecord],
    clean_images: list[CleanImagesImageUnderstandingRecord],
    fused_chunks: list[FusedChunksChunkFusionRecord],
    provider_context: StructuredPreprocessProviderContext | None = None,
) -> list[CrossSourceFlagsCrossSourceValidationRecord]:
    text_by_node = {item.canonical_text_node_id: item for item in clean_texts}
    table_by_bundle = {item.canonical_table_bundle_id: item for item in clean_tables}
    image_by_bundle = {item.canonical_image_bundle_id: item for item in clean_images}
    modeled_flags: dict[str, list[dict[str, Any]]] = {}
    if fused_chunks:
        max_workers = min(len(fused_chunks), 8)
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_map = {
                executor.submit(
                    _validate_single_chunk,
                    chunk=chunk,
                    clean_text=text_by_node.get(chunk.primary_text_node_id),
                    linked_tables=[
                        table_by_bundle[bundle_id]
                        for bundle_id in chunk.source_table_bundle_ids
                        if bundle_id in table_by_bundle
                    ],
                    linked_images=[
                        image_by_bundle[bundle_id]
                        for bundle_id in chunk.source_image_bundle_ids
                        if bundle_id in image_by_bundle
                    ],
                    provider_context=provider_context,
                ): chunk.chunk_id
                for chunk in fused_chunks
            }
            for future, chunk_id in future_map.items():
                modeled_flags[chunk_id] = future.result()

    rows: list[CrossSourceFlagsCrossSourceValidationRecord] = []
    for chunk in fused_chunks:
        for index, item in enumerate(modeled_flags.get(chunk.chunk_id) or [], start=1):
            rows.append(
                CrossSourceFlagsCrossSourceValidationRecord(
                    flag_id=_stable_uuid(
                        run_id,
                        paper_id,
                        "flag",
                        chunk.chunk_id,
                        item.get("flag_type") or item.get("data_point") or index,
                        index,
                    ),
                    run_id=run_id,
                    paper_id=paper_id,
                    chunk_ref=chunk.chunk_id,
                    text_node_refs=list(chunk.source_text_node_ids),
                    table_bundle_refs=list(chunk.source_table_bundle_ids),
                    image_bundle_refs=list(chunk.source_image_bundle_ids),
                    data_point=str(item.get("data_point") or "cross_source_validation"),
                    text_value=item.get("text_value"),
                    table_value=item.get("table_value"),
                    figure_value=item.get("figure_value"),
                    status=str(item.get("status") or "warning"),
                    note=str(item.get("note") or "cross-source issue detected"),
                    payload=dict(item.get("payload") or {}),
                )
            )
    return rows


def _validate_single_chunk(
    *,
    chunk: FusedChunksChunkFusionRecord,
    clean_text: CleanTextsTextCleaningRecord | None,
    linked_tables: list[CleanTablesTableStructuringRecord],
    linked_images: list[CleanImagesImageUnderstandingRecord],
    provider_context: StructuredPreprocessProviderContext | None,
) -> list[dict[str, Any]]:
    fallback = _heuristic_chunk_flags(chunk, clean_text, linked_tables, linked_images)
    if clean_text is None:
        return fallback
    if provider_context is None:
        return fallback
    if (
        not linked_tables
        and not linked_images
        and not _text_mentions_cross_source(clean_text.cleaned_text)
    ):
        return []
    try:
        payload, _meta = provider_context.call_l1_json(
            system_prompt=(
                "You are the StructuredPreprocess CrossSourceValidation module. "
                "Return JSON only. Surface cross-source conflicts or uncertainty explicitly."
            ),
            user_content=_cross_source_prompt(
                chunk, clean_text, linked_tables, linked_images
            ),
            expected_json_keys=("flags",),
            max_tokens=1100,
            retry_attempts=1,
        )
        normalized = _normalize_flag_payload(
            payload, chunk, clean_text, linked_tables, linked_images
        )
        return normalized or fallback
    except Exception as exc:  # pragma: no cover - network dependent
        if fallback:
            for item in fallback:
                item["payload"]["fallback_reason"] = sanitized_provider_error(exc)
                item["payload"]["model_backed"] = False
        return fallback


def _cross_source_prompt(
    chunk: FusedChunksChunkFusionRecord,
    clean_text: CleanTextsTextCleaningRecord,
    linked_tables: list[CleanTablesTableStructuringRecord],
    linked_images: list[CleanImagesImageUnderstandingRecord],
) -> str:
    return (
        "Validate one chunk against linked tables and figures.\n"
        "Return JSON object with key flags. flags must be an array of objects with keys: "
        "flag_type, severity, status, data_point, text_value, table_value, figure_value, explanation, suggested_action.\n"
        "severity must be one of info, warning, high, unknown. status must be one of aligned, warning, mismatch, unknown.\n"
        f"chunk_text:\n{clean_text.cleaned_text[:3500]}\n"
        f"linked_tables: {[{'summary': row.summary, 'datapoints': row.key_datapoints[:8]} for row in linked_tables[:4]]}\n"
        f"linked_figures: {[{'description': row.description, 'datapoints': row.key_datapoints[:8]} for row in linked_images[:4]]}"
    )


def _normalize_flag_payload(
    payload: Any,
    chunk: FusedChunksChunkFusionRecord,
    clean_text: CleanTextsTextCleaningRecord,
    linked_tables: list[CleanTablesTableStructuringRecord],
    linked_images: list[CleanImagesImageUnderstandingRecord],
) -> list[dict[str, Any]]:
    items = payload.get("flags") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        return []
    rows: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        explanation = str(item.get("explanation") or "").strip()
        flag_type = str(item.get("flag_type") or "cross_source_issue").strip()[:120]
        status = str(item.get("status") or "warning").strip().lower()
        severity = str(item.get("severity") or "warning").strip().lower()
        rows.append(
            {
                "data_point": str(item.get("data_point") or flag_type)[:240],
                "text_value": _normalize_optional_text(item.get("text_value")),
                "table_value": _normalize_optional_text(item.get("table_value")),
                "figure_value": _normalize_optional_text(item.get("figure_value")),
                "status": status
                if status in {"aligned", "warning", "mismatch", "unknown"}
                else "unknown",
                "note": explanation[:500] or "cross-source issue detected",
                "payload": {
                    "flag_type": flag_type,
                    "severity": severity
                    if severity in {"info", "warning", "high", "unknown"}
                    else "unknown",
                    "primary_text_node_id": chunk.primary_text_node_id,
                    "text_node_refs": chunk.source_text_node_ids,
                    "table_refs": chunk.source_table_bundle_ids,
                    "image_refs": chunk.source_image_bundle_ids,
                    "suggested_action": str(
                        item.get("suggested_action") or "review source alignment"
                    )[:240],
                    "provider_tier": "L1",
                    "model_backed": True,
                },
            }
        )
    if rows:
        return rows
    return _heuristic_chunk_flags(chunk, clean_text, linked_tables, linked_images)


def _heuristic_chunk_flags(
    chunk: FusedChunksChunkFusionRecord,
    clean_text: CleanTextsTextCleaningRecord | None,
    linked_tables: list[CleanTablesTableStructuringRecord],
    linked_images: list[CleanImagesImageUnderstandingRecord],
) -> list[dict[str, Any]]:
    if clean_text is None:
        return []
    text_values = extract_datapoints(clean_text.cleaned_text)
    table_values = _flatten_datapoints(item.key_datapoints for item in linked_tables)
    image_values = _flatten_datapoints(item.key_datapoints for item in linked_images)
    rows: list[dict[str, Any]] = []
    if ("table" in clean_text.cleaned_text.lower() and not linked_tables) or (
        "figure" in clean_text.cleaned_text.lower() and not linked_images
    ):
        rows.append(
            {
                "data_point": "missing_cross_source_reference",
                "text_value": None,
                "table_value": None,
                "figure_value": None,
                "status": "warning",
                "note": "Text references a table/figure but no chunk-linked structured object was linked.",
                "payload": {
                    "flag_type": "unresolved_cross_source_reference",
                    "severity": "warning",
                    "primary_text_node_id": chunk.primary_text_node_id,
                    "text_node_refs": chunk.source_text_node_ids,
                    "table_refs": chunk.source_table_bundle_ids,
                    "image_refs": chunk.source_image_bundle_ids,
                    "suggested_action": "review PhysicalSplitting linkage",
                    "provider_tier": "heuristic",
                    "model_backed": False,
                },
            }
        )
    comparison_pool = set(table_values) | set(image_values)
    if not comparison_pool:
        return rows
    for text_value in text_values:
        if text_value in comparison_pool:
            continue
        rows.append(
            {
                "data_point": text_value,
                "text_value": text_value,
                "table_value": table_values[0] if table_values else None,
                "figure_value": image_values[0] if image_values else None,
                "status": "mismatch",
                "note": "Chunk-linked numeric datapoint does not match linked table/figure datapoints.",
                "payload": {
                    "flag_type": "text_cross_source_mismatch",
                    "severity": "warning",
                    "primary_text_node_id": chunk.primary_text_node_id,
                    "text_node_refs": chunk.source_text_node_ids,
                    "table_refs": chunk.source_table_bundle_ids,
                    "image_refs": chunk.source_image_bundle_ids,
                    "comparison_pool": sorted(comparison_pool),
                    "provider_tier": "heuristic",
                    "model_backed": False,
                },
            }
        )
    return rows


def _text_mentions_cross_source(text: str) -> bool:
    lowered = text.lower()
    return "table" in lowered or "figure" in lowered or bool(extract_datapoints(text))


def _normalize_optional_text(value: object) -> str | None:
    text = str(value or "").strip()
    return text[:240] if text else None


def _flatten_datapoints(
    groups: list[list[str]] | tuple[list[str], ...] | object,
) -> list[str]:
    values: list[str] = []
    seen: set[str] = set()
    for group in groups:
        for value in group:
            if value not in seen:
                seen.add(value)
                values.append(value)
    return values
