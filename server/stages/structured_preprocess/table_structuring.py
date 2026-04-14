from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import re
from html import unescape
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    CanonicalTableBundlesPhysicalSplittingRecord,
    CleanTablesTableStructuringRecord,
)
from server.stages.structured_preprocess.numeric_utils import extract_datapoints
from server.stages.structured_preprocess.text_normalization import (
    normalize_text_surface,
)
from server.stages.structured_preprocess.provider_gateway import (
    StructuredPreprocessProviderContext,
    sanitized_provider_error,
)


def _stable_uuid(*parts: object) -> str:
    return str(uuid5(NAMESPACE_URL, "::".join(str(part) for part in parts)))


CELL_RE = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.IGNORECASE | re.DOTALL)
ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.IGNORECASE | re.DOTALL)
DEFAULT_TABLE_WORKERS = 8


def run_table_structuring(
    *,
    run_id: str,
    paper_id: str,
    canonical_table_bundles: list[CanonicalTableBundlesPhysicalSplittingRecord],
    provider_context: StructuredPreprocessProviderContext | None = None,
) -> list[CleanTablesTableStructuringRecord]:
    modeled: dict[str, dict[str, Any]] = {}
    if canonical_table_bundles:
        max_workers = min(len(canonical_table_bundles), DEFAULT_TABLE_WORKERS)
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_map = {
                executor.submit(
                    _structure_single_table,
                    canonical_table_bundle=canonical_table_bundle,
                    provider_context=provider_context,
                ): canonical_table_bundle.canonical_table_bundle_id
                for canonical_table_bundle in canonical_table_bundles
            }
            for future, canonical_table_bundle_id in future_map.items():
                modeled[canonical_table_bundle_id] = future.result()

    rows: list[CleanTablesTableStructuringRecord] = []
    for canonical_table_bundle in canonical_table_bundles:
        modeled_table = modeled.get(
            canonical_table_bundle.canonical_table_bundle_id
        ) or _base_table_payload(canonical_table_bundle)
        rows.append(
            CleanTablesTableStructuringRecord(
                clean_table_id=_stable_uuid(
                    run_id,
                    paper_id,
                    "clean-table",
                    canonical_table_bundle.canonical_table_bundle_id,
                ),
                run_id=run_id,
                paper_id=paper_id,
                canonical_table_bundle_id=canonical_table_bundle.canonical_table_bundle_id,
                table_type=str(modeled_table.get("table_type") or "html_table"),
                caption=str(modeled_table.get("caption") or ""),
                summary=str(
                    modeled_table.get("summary") or "table summary unavailable"
                ),
                structured_data=dict(modeled_table.get("structured_data") or {}),
                key_datapoints=list(modeled_table.get("key_datapoints") or []),
                text_rendering=str(modeled_table.get("text_rendering") or ""),
                payload={
                    "source_text_node_id": canonical_table_bundle.source_text_node_id,
                    "page_index": canonical_table_bundle.page_index,
                    "bbox": canonical_table_bundle.bbox_norm,
                    "quality_flags": list(modeled_table.get("quality_flags") or []),
                    "provider_route": dict(modeled_table.get("provider_route") or {}),
                    "provider_tier": modeled_table.get("provider_tier", "L1"),
                    "processing_status": modeled_table.get(
                        "processing_status", "failed"
                    ),
                    "extraction_method": modeled_table.get(
                        "extraction_method", "table_structuring_failed"
                    ),
                    "model_backed": bool(modeled_table.get("model_backed")),
                    "failure_reason": modeled_table.get("failure_reason", ""),
                },
            )
        )
    return rows


def _structure_single_table(
    *,
    canonical_table_bundle: CanonicalTableBundlesPhysicalSplittingRecord,
    provider_context: StructuredPreprocessProviderContext | None,
) -> dict[str, Any]:
    base_payload = _base_table_payload(canonical_table_bundle)
    if provider_context is None:
        return _failed_table_payload(
            canonical_table_bundle,
            reason="provider_context_missing",
            quality_flags=["table_structuring_failed"],
        )
    try:
        payload, _meta = provider_context.call_l1_json(
            system_prompt=(
                "You are the StructuredPreprocess TableStructuring module. "
                "Return JSON only. Preserve table numbers exactly and produce concise scientific summaries."
            ),
            user_content=_table_prompt(canonical_table_bundle, base_payload),
            expected_json_keys=("headers", "rows", "summary"),
            max_tokens=1100,
            retry_attempts=1,
        )
        normalized = _normalize_table_model_payload(
            payload, canonical_table_bundle, base_payload
        )
        normalized["provider_route"] = provider_context.l1_route_summary()
        normalized["provider_tier"] = provider_context.l1_route_summary().get(
            "provider_tier", "L1"
        )
        normalized["processing_status"] = "completed"
        normalized["extraction_method"] = "l1-table-structuring"
        normalized["model_backed"] = True
        normalized["failure_reason"] = ""
        return normalized
    except Exception as exc:  # pragma: no cover - network dependent
        return _failed_table_payload(
            canonical_table_bundle,
            reason=sanitized_provider_error(exc),
            quality_flags=["table_structuring_failed"],
            provider_route=provider_context.l1_route_summary(),
        )


def _base_table_payload(
    canonical_table_bundle: CanonicalTableBundlesPhysicalSplittingRecord,
) -> dict[str, Any]:
    parsed_rows = []
    for raw_row in ROW_RE.findall(canonical_table_bundle.raw_html):
        parsed_rows.append(
            [
                normalize_text_surface(_clean_html(cell))
                for cell in CELL_RE.findall(raw_row)
            ]
        )
    headers = parsed_rows[0] if parsed_rows else []
    body = parsed_rows[1:] if len(parsed_rows) > 1 else []
    caption = normalize_text_surface(canonical_table_bundle.caption_text or "")
    footnote = normalize_text_surface(str(canonical_table_bundle.footnote_text or ""))
    text_rendering = _build_text_rendering(caption, headers, body, footnote)
    summary = normalize_text_surface(
        text_rendering[:1000] or (caption or "table summary unavailable")
    )
    quality_flags = [] if parsed_rows else ["table_parse_partial"]
    return {
        "table_type": str(
            canonical_table_bundle.payload.get("table_type") or "html_table"
        ),
        "caption": caption,
        "summary": summary,
        "structured_data": {
            "headers": headers,
            "rows": body,
            "footnote": footnote,
            "image_source_path": canonical_table_bundle.image_path,
        },
        "key_datapoints": extract_datapoints(text_rendering),
        "text_rendering": text_rendering,
        "quality_flags": quality_flags,
        "provider_route": {},
        "provider_tier": "L1",
        "processing_status": "completed",
        "extraction_method": "l1-table-structuring",
        "model_backed": False,
        "failure_reason": "",
    }


def _failed_table_payload(
    canonical_table_bundle: CanonicalTableBundlesPhysicalSplittingRecord,
    *,
    reason: str,
    quality_flags: list[str],
    provider_route: dict[str, Any] | None = None,
) -> dict[str, Any]:
    base = _base_table_payload(canonical_table_bundle)
    base.update(
        {
            "summary": "",
            "structured_data": {
                **dict(base.get("structured_data") or {}),
                "failed_preview": {
                    "headers": list(
                        (base.get("structured_data") or {}).get("headers") or []
                    ),
                    "rows": list((base.get("structured_data") or {}).get("rows") or []),
                },
            },
            "key_datapoints": [],
            "text_rendering": "",
            "quality_flags": list(
                dict.fromkeys([*quality_flags, "table_structuring_failed"])
            ),
            "provider_route": dict(provider_route or {}),
            "processing_status": "failed",
            "extraction_method": "table_structuring_failed",
            "failure_reason": reason,
        }
    )
    return base


def _table_prompt(
    canonical_table_bundle: CanonicalTableBundlesPhysicalSplittingRecord,
    fallback: dict[str, Any],
) -> str:
    structured_data = fallback.get("structured_data") or {}
    return (
        "Analyze one scientific table for StructuredPreprocess.TableStructuring.\n"
        "Return a JSON object with keys: table_type, caption, headers, rows, summary, key_datapoints, quality_flags.\n"
        "headers must be a flat string array. rows must be an array of row arrays. summary must be concise and factual.\n"
        f"caption: {fallback.get('caption', '')}\n"
        f"footnote: {structured_data.get('footnote', '')}\n"
        f"local_headers: {structured_data.get('headers', [])}\n"
        f"local_rows: {(structured_data.get('rows', []) or [])[:12]}\n"
        f"raw_html:\n{str(canonical_table_bundle.raw_html or '')[:5000]}"
    )


def _normalize_table_model_payload(
    payload: Any,
    canonical_table_bundle: CanonicalTableBundlesPhysicalSplittingRecord,
    fallback: dict[str, Any],
) -> dict[str, Any]:
    data = payload if isinstance(payload, dict) else {}
    structured_fallback = dict(fallback.get("structured_data") or {})
    headers = _normalize_string_list(data.get("headers")) or list(
        structured_fallback.get("headers") or []
    )
    rows = _normalize_row_list(data.get("rows")) or list(
        structured_fallback.get("rows") or []
    )
    caption = normalize_text_surface(
        str(data.get("caption") or fallback.get("caption") or "")
    )
    footnote = structured_fallback.get("footnote")
    text_rendering = _build_text_rendering(caption, headers, rows, str(footnote or ""))
    summary = normalize_text_surface(
        str(data.get("summary") or fallback.get("summary") or text_rendering[:1000])
    )
    key_datapoints = _normalize_string_list(
        data.get("key_datapoints")
    ) or extract_datapoints("\n".join([summary, text_rendering]))
    quality_flags = _normalize_string_list(data.get("quality_flags")) or list(
        fallback.get("quality_flags") or []
    )
    return {
        "table_type": str(
            data.get("table_type")
            or canonical_table_bundle.payload.get("table_type")
            or "html_table"
        ),
        "caption": caption,
        "summary": summary,
        "structured_data": {
            **structured_fallback,
            "headers": headers,
            "rows": rows,
            "model_summary": summary,
        },
        "key_datapoints": key_datapoints,
        "text_rendering": text_rendering,
        "quality_flags": quality_flags,
    }


def _normalize_string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    rows: list[str] = []
    for item in value:
        text = normalize_text_surface(str(item or ""))
        if text:
            rows.append(text[:500])
    return rows


def _normalize_row_list(value: Any) -> list[list[str]]:
    if not isinstance(value, list):
        return []
    rows: list[list[str]] = []
    for item in value:
        if not isinstance(item, list):
            continue
        normalized = _normalize_string_list(item)
        if normalized:
            rows.append(normalized)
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
