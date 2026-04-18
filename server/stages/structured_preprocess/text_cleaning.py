from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import re
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    BlockIndexPhysicalSplittingRecord,
    CanonicalTextNodesPhysicalSplittingRecord,
    CleanTextsTextCleaningRecord,
)
from server.core.canonical_adjudication_cache import (
    load_canonical_adjudication,
    save_canonical_adjudication,
)
from server.stages.structured_preprocess.text_normalization import (
    normalize_heading_token,
    normalize_text_surface,
)
from server.stages.structured_preprocess.provider_gateway import (
    StructuredPreprocessProviderContext,
    sanitized_provider_error,
)


def _stable_uuid(*parts: object) -> str:
    return str(uuid5(NAMESPACE_URL, "::".join(str(part) for part in parts)))


SECTION_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^ABSTRACT(?:\b|:)"), "ABSTRACT"),
    (re.compile(r"^(?:INTRODUCTION|BACKGROUND)(?:\b|:)"), "INTRO"),
    (
        re.compile(
            r"^(?:MATERIALS?\s+AND\s+METHODS?|PATIENTS?\s+AND\s+METHODS?|METHODS?)(?:\b|:)"
        ),
        "METHODS",
    ),
    (re.compile(r"^RESULTS?(?:\b|:)"), "RESULTS"),
    (re.compile(r"^DISCUSSION(?:\b|:)"), "DISCUSSION"),
    (re.compile(r"^CONCLUSIONS?(?:\b|:)"), "CONCLUSION"),
    (re.compile(r"^REFERENCES?(?:\b|:)"), "REFERENCES"),
    (
        re.compile(
            r"^(?:CORRESPONDENCE|FUNDING(?:\s+INFORMATION)?|KEYWORDS?|ACKNOWLEDG(?:E)?MENTS?|AUTHOR\s+CONTRIBUTIONS?|CONFLICTS?\s+OF\s+INTEREST|DISCLOSURES?|SUPPORTING\s+INFORMATION|DATA\s+AVAILABILITY\s+STATEMENT|DATA\s+SHARING|PEER\s+REVIEW|ORCID)(?:\b|:)"
        ),
        "METADATA",
    ),
)

METADATA_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(?:correspondence|email|e-mail|funding|grant/?award|keywords?|acknowledg(?:e)?ments?|author contributions?|supporting information|conflicts? of interest|disclosure|data availability statement|data sharing|peer review|orcid)\b",
        re.IGNORECASE,
    ),
    re.compile(r"@"),
    re.compile(
        r"\b(?:department|faculty|university|hospital|institute|centre|center|school of|college of)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:md|phd|msc|mph|rd|rn|bsc|scd)\b", re.IGNORECASE),
)
HEADING_ONLY_RE = re.compile(r"^[A-Z0-9][A-Za-z0-9\s\-|:]{0,80}$")
NUMBERED_HEADING_RE = re.compile(r"^\s*\d+(?:\.\d+)*\s*[|.)-]*\s*\S")
METADATA_NOTE_RE = re.compile(
    r"\b(?:co-first authors?|cofirst authors?|equal contribution|equally contributed|author note|authors? note|shared first authorship)\b",
    re.IGNORECASE,
)
KEYWORD_LIST_RE = re.compile(
    r"^[A-Za-z0-9\-+/() ]+(?:\s*,\s*[A-Za-z0-9\-+/() ]+){2,}\.?$"
)
CAPTION_HEADING_RE = re.compile(r"^(?:FIGURE|TABLE)\s+\d+", re.IGNORECASE)
SEMANTIC_SECTION_TYPES = {
    "ABSTRACT",
    "INTRO",
    "METHODS",
    "RESULTS",
    "DISCUSSION",
    "CONCLUSION",
    "REFERENCES",
}
ALLOWED_SECTION_TYPES = SEMANTIC_SECTION_TYPES | {"TITLE", "METADATA", "OTHER"}
ALLOWED_ANALYTICAL_VALUES = {"high", "medium", "low", "none"}
ALLOWED_CONTENT_NATURES = {
    "narrative",
    "statistical",
    "metadata",
    "methods",
    "caption_reference",
    "mixed",
}
DEFAULT_TEXT_CLEANING_WORKERS = 16
ABSTRACT_STUB_RETRY_ATTEMPTS = 3
ABSTRACT_STUB_PAPER_RECOVERY_ROUNDS = 2
_TEXT_CLEANING_ADJUDICATION_VERSION = "v43"


def _processing_state(payload: dict[str, Any]) -> str:
    return str(payload.get("processing_status") or "failed")


def run_text_cleaning(
    *,
    run_id: str,
    paper_id: str,
    canonical_text_nodes: list[CanonicalTextNodesPhysicalSplittingRecord],
    block_index: list[BlockIndexPhysicalSplittingRecord],
    provider_context: StructuredPreprocessProviderContext | None = None,
    parse_provider: str = "",
    block_object_count: int = 0,
) -> list[CleanTextsTextCleaningRecord]:
    refs_by_block: dict[str, dict[str, list[str]]] = {}
    for index_row in block_index:
        if (
            not index_row.source_text_node_id
            or index_row.ref_type == "canonical_text_node"
        ):
            continue
        ref_bucket = (
            "table"
            if index_row.ref_type == "canonical_table_bundle"
            else "image"
            if index_row.ref_type == "canonical_image_bundle"
            else None
        )
        if ref_bucket is None:
            continue
        refs_by_block.setdefault(
            index_row.source_text_node_id, {"table": [], "image": []}
        )[ref_bucket].append(index_row.ref_id)

    ordered_blocks = sorted(canonical_text_nodes, key=lambda item: item.node_order)
    abstract_stub_paper = _is_abstract_stub_paper(
        parse_provider=parse_provider,
        block_object_count=block_object_count,
    )
    live_outputs: dict[str, dict[str, Any]] = {}
    if ordered_blocks:
        max_workers = min(len(ordered_blocks), DEFAULT_TEXT_CLEANING_WORKERS)
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_map = {
                executor.submit(
                    _prepare_block_semantics,
                    block=block,
                    linked_refs=refs_by_block.get(
                        block.canonical_text_node_id, {"table": [], "image": []}
                    ),
                    provider_context=provider_context,
                    retry_attempts=_retry_attempts_for_block(
                        block, abstract_stub_paper=abstract_stub_paper
                    ),
                ): block.canonical_text_node_id
                for block in ordered_blocks
            }
            for future, block_id in future_map.items():
                live_outputs[block_id] = future.result()

    if abstract_stub_paper and not _has_chunkable_success(ordered_blocks, live_outputs):
        for recovery_round in range(1, ABSTRACT_STUB_PAPER_RECOVERY_ROUNDS + 1):
            failed_chunkable_blocks = [
                block
                for block in ordered_blocks
                if _is_chunkable_block(block)
                and _processing_state(
                    live_outputs.get(block.canonical_text_node_id) or {}
                )
                != "completed"
            ]
            if not failed_chunkable_blocks:
                break
            for block in failed_chunkable_blocks:
                live_outputs[block.canonical_text_node_id] = _prepare_block_semantics(
                    block=block,
                    linked_refs=refs_by_block.get(
                        block.canonical_text_node_id, {"table": [], "image": []}
                    ),
                    provider_context=provider_context,
                    retry_attempts=ABSTRACT_STUB_RETRY_ATTEMPTS,
                )
            if _has_chunkable_success(ordered_blocks, live_outputs):
                break
            if recovery_round == ABSTRACT_STUB_PAPER_RECOVERY_ROUNDS:
                _mark_paper_local_recovery_exhausted(
                    ordered_blocks=ordered_blocks,
                    live_outputs=live_outputs,
                    retry_attempts=ABSTRACT_STUB_RETRY_ATTEMPTS,
                    recovery_rounds=ABSTRACT_STUB_PAPER_RECOVERY_ROUNDS,
                )

    rows: list[CleanTextsTextCleaningRecord] = []
    current_section_family: str | None = None
    pending_metadata_heading: str | None = None
    for block in ordered_blocks:
        live_output = live_outputs.get(block.canonical_text_node_id) or {}
        processing_status = _processing_state(live_output)
        cleaned = (
            _normalize_text(str(live_output.get("cleaned_text") or ""))
            if processing_status == "completed"
            else ""
        )
        authority_type = str(block.payload.get("authority_type") or "").lower()
        is_heading_like = _is_heading_like(cleaned, authority_type=authority_type)
        if processing_status == "completed":
            section_type = _deterministic_section_type(
                cleaned,
                authority_type=authority_type,
                block_index=block.node_order,
                current_section_family=current_section_family,
                pending_metadata_heading=pending_metadata_heading,
                is_heading_like=is_heading_like,
            )
            priority = _deterministic_priority(cleaned, section_type)
            if _is_heading_only(cleaned):
                priority = 0
            analytical_value = _normalized_analytical_value(
                live_output.get("analytical_value"), cleaned, section_type, priority
            )
            content_nature = _normalized_content_nature(
                live_output.get("content_nature"), cleaned, section_type, priority
            )
        else:
            section_type = "OTHER"
            priority = 0
            analytical_value = "none"
            content_nature = "metadata"
        linked_refs = refs_by_block.get(
            block.canonical_text_node_id, {"table": [], "image": []}
        )
        table_slots = (
            _normalized_slots(
                live_output.get("table_slots"), cleaned, "table", linked_refs["table"]
            )
            if processing_status == "completed"
            else []
        )
        figure_slots = (
            _normalized_slots(
                live_output.get("figure_slots"), cleaned, "figure", linked_refs["image"]
            )
            if processing_status == "completed"
            else []
        )
        quality_flags = _normalized_quality_flags(live_output.get("quality_flags"))
        if processing_status != "completed":
            quality_flags.append("cleaning_failed")
        route_summary = (
            provider_context.l1_route_summary()
            if provider_context
            else _missing_provider_route()
        )
        failure_reason = str(live_output.get("failure_reason") or "")
        rows.append(
            CleanTextsTextCleaningRecord(
                clean_text_id=_stable_uuid(
                    run_id, paper_id, "clean-text", block.canonical_text_node_id
                ),
                run_id=run_id,
                paper_id=paper_id,
                canonical_text_node_id=block.canonical_text_node_id,
                cleaned_text=cleaned,
                section_type=section_type,
                priority=priority,
                analytical_value=analytical_value,
                content_nature=content_nature,
                table_slots=table_slots,
                figure_slots=figure_slots,
                payload={
                    "quality_flags": quality_flags,
                    "char_start": block.char_start,
                    "char_end": block.char_end,
                    "page_index": block.payload.get("page_index"),
                    "authority_type": authority_type,
                    "raw_heading": _raw_heading(cleaned, authority_type=authority_type),
                    "provider_route": route_summary,
                    "provider_tier": route_summary.get("provider_tier", "L1"),
                    "processing_status": processing_status,
                    "extraction_method": live_output.get(
                        "extraction_method",
                        "l1-text-cleaning"
                        if processing_status == "completed"
                        else "text_cleaning_failed",
                    ),
                    "model_backed": bool(live_output.get("model_backed")),
                    "model_cleaned_text": str(live_output.get("cleaned_text") or "")[
                        :4500
                    ],
                    "failure_reason": failure_reason,
                },
            )
        )
        if section_type in SEMANTIC_SECTION_TYPES:
            current_section_family = section_type
        pending_metadata_heading = (
            _normalized_heading(cleaned)
            if section_type == "METADATA" and is_heading_like
            else None
        )
    return rows


def _prepare_block_semantics(
    *,
    block: CanonicalTextNodesPhysicalSplittingRecord,
    linked_refs: dict[str, list[str]],
    provider_context: StructuredPreprocessProviderContext | None,
    retry_attempts: int,
) -> dict[str, Any]:
    cleaned = _normalize_text(block.raw_text)
    if provider_context is None:
        return _failed_text_output(
            reason="provider_context_missing",
            route_summary=_missing_provider_route(),
        )
    route_summary = provider_context.l1_route_summary()
    cache_identity = _text_cleaning_cache_identity(
        block=block,
        cleaned_text=cleaned,
        linked_refs=linked_refs,
        route_summary=route_summary,
    )
    cached = load_canonical_adjudication(
        namespace="structured_preprocess_text_cleaning",
        version=_TEXT_CLEANING_ADJUDICATION_VERSION,
        identity=cache_identity,
    )
    if isinstance(cached, dict) and str(cached.get("processing_status") or "") == "completed":
        return cached
    try:
        payload, _meta = provider_context.call_l1_json(
            system_prompt=(
                "You are the StructuredPreprocess TextCleaning module. "
                "Return JSON only. Clean OCR noise, fix broken words if obvious, classify the block, "
                "and preserve scientific numbers exactly."
            ),
            user_content=_text_cleaning_prompt(block, cleaned, linked_refs),
            expected_json_keys=(
                "cleaned_text",
                "section_type",
                "priority",
                "analytical_value",
                "content_nature",
            ),
            max_tokens=700,
            retry_attempts=retry_attempts,
        )
        normalized = _normalize_text_model_payload(payload, cleaned, linked_refs)
        normalized["processing_status"] = "completed"
        normalized["extraction_method"] = "l1-text-cleaning"
        normalized["model_backed"] = True
        normalized["failure_reason"] = ""
        save_canonical_adjudication(
            namespace="structured_preprocess_text_cleaning",
            version=_TEXT_CLEANING_ADJUDICATION_VERSION,
            identity=cache_identity,
            adjudication=normalized,
        )
        return normalized
    except Exception as exc:  # pragma: no cover - network dependent
        failure_reason = sanitized_provider_error(exc)
        return _failed_text_output(
            reason=(
                f"retry_budget_exhausted(retry_attempts={retry_attempts}): "
                f"{failure_reason}"
            ),
            route_summary=route_summary,
            extra_flags=["l1_cleaning_failed"],
        )


def _text_cleaning_cache_identity(
    *,
    block: CanonicalTextNodesPhysicalSplittingRecord,
    cleaned_text: str,
    linked_refs: dict[str, list[str]],
    route_summary: dict[str, Any],
) -> dict[str, Any]:
    return {
        "provider": route_summary.get("provider") or "none",
        "model": route_summary.get("model") or "",
        "paper_id": block.paper_id,
        "page_index": block.page_index,
        "node_order": block.node_order,
        "authority_type": str(block.payload.get("authority_type") or "").lower(),
        "raw_text": cleaned_text,
        "table_ref_count": len(linked_refs.get("table") or []),
        "image_ref_count": len(linked_refs.get("image") or []),
    }


def _failed_text_output(
    *,
    reason: str,
    route_summary: dict[str, Any],
    extra_flags: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "processing_status": "failed",
        "cleaned_text": "",
        "section_type": "OTHER",
        "priority": 0,
        "analytical_value": "none",
        "content_nature": "metadata",
        "table_slots": [],
        "figure_slots": [],
        "quality_flags": [*(extra_flags or []), "cleaning_failed"],
        "provider_route": route_summary,
        "extraction_method": "text_cleaning_failed",
        "model_backed": False,
        "failure_reason": reason,
    }


def _is_abstract_stub_paper(*, parse_provider: str, block_object_count: int) -> bool:
    return (
        str(parse_provider or "").strip().lower() == "abstract_stub"
        and int(block_object_count or 0) <= 2
    )


def _retry_attempts_for_block(
    block: CanonicalTextNodesPhysicalSplittingRecord, *, abstract_stub_paper: bool
) -> int:
    if not abstract_stub_paper:
        return 1
    if _is_chunkable_block(block):
        return ABSTRACT_STUB_RETRY_ATTEMPTS
    return 2


def _is_chunkable_block(block: CanonicalTextNodesPhysicalSplittingRecord) -> bool:
    authority_type = str(block.payload.get("authority_type") or "").strip().lower()
    return authority_type in {"paragraph", "text", ""} and bool(
        _normalize_text(block.raw_text)
    )


def _has_chunkable_success(
    ordered_blocks: list[CanonicalTextNodesPhysicalSplittingRecord],
    live_outputs: dict[str, dict[str, Any]],
) -> bool:
    for block in ordered_blocks:
        if not _is_chunkable_block(block):
            continue
        payload = live_outputs.get(block.canonical_text_node_id) or {}
        if _processing_state(payload) != "completed":
            continue
        if _normalize_text(str(payload.get("cleaned_text") or "")):
            return True
    return False


def _mark_paper_local_recovery_exhausted(
    *,
    ordered_blocks: list[CanonicalTextNodesPhysicalSplittingRecord],
    live_outputs: dict[str, dict[str, Any]],
    retry_attempts: int,
    recovery_rounds: int,
) -> None:
    prefix = (
        "paper_local_recovery_exhausted"
        f"(retry_attempts={retry_attempts}, recovery_rounds={recovery_rounds})"
    )
    for block in ordered_blocks:
        if not _is_chunkable_block(block):
            continue
        payload = live_outputs.get(block.canonical_text_node_id) or {}
        if _processing_state(payload) == "completed":
            continue
        failure_reason = str(payload.get("failure_reason") or "").strip()
        if prefix in failure_reason:
            continue
        payload["failure_reason"] = (
            f"{prefix}: {failure_reason}" if failure_reason else prefix
        )


def _text_cleaning_prompt(
    block: CanonicalTextNodesPhysicalSplittingRecord,
    cleaned_text: str,
    linked_refs: dict[str, list[str]],
) -> str:
    prompt_refs = _prompt_ref_surface(cleaned_text, linked_refs)
    return (
        "Analyze one paper text block for StructuredPreprocess.TextCleaning.\n"
        "Return a JSON object with keys: cleaned_text, section_type, priority, analytical_value, "
        "content_nature, table_slots, figure_slots, quality_flags.\n"
        "Allowed section_type: TITLE, ABSTRACT, INTRO, METHODS, RESULTS, DISCUSSION, CONCLUSION, REFERENCES, METADATA, OTHER.\n"
        "Allowed priority: 0, 1, 2.\n"
        "Allowed analytical_value: high, medium, low, none.\n"
        "Allowed content_nature: narrative, statistical, metadata, methods, caption_reference, mixed.\n"
        "table_slots and figure_slots must be arrays of objects with keys position and hint when references are visible.\n"
        f"authority_type: {block.payload.get('authority_type') or ''}\n"
        f"linked_table_count: {len(linked_refs.get('table') or [])}\n"
        f"linked_figure_count: {len(linked_refs.get('image') or [])}\n"
        f"visible_reference_labels: {prompt_refs}\n"
        f"raw_text:\n{cleaned_text[:4500]}"
    )


def _normalize_text_model_payload(
    payload: Any,
    cleaned_text: str,
    linked_refs: dict[str, list[str]],
) -> dict[str, Any]:
    data = payload if isinstance(payload, dict) else {}
    normalized_text = _normalize_text(str(data.get("cleaned_text") or cleaned_text))
    section_type = _normalized_section_type(
        data.get("section_type") or _section_type(normalized_text)
    )
    priority = _normalized_priority(data.get("priority"), section_type)
    return {
        "cleaned_text": normalized_text,
        "section_type": section_type,
        "priority": priority,
        "analytical_value": _normalized_analytical_value(
            data.get("analytical_value"), normalized_text, section_type, priority
        ),
        "content_nature": _normalized_content_nature(
            data.get("content_nature"), normalized_text, section_type, priority
        ),
        "table_slots": _normalized_slots(
            data.get("table_slots"),
            normalized_text,
            "table",
            linked_refs.get("table") or [],
        ),
        "figure_slots": _normalized_slots(
            data.get("figure_slots"),
            normalized_text,
            "figure",
            linked_refs.get("image") or [],
        ),
        "quality_flags": _normalized_quality_flags(data.get("quality_flags")),
    }


def _normalized_section_type(value: object) -> str:
    section_type = str(value or "OTHER").strip().upper()
    return section_type if section_type in ALLOWED_SECTION_TYPES else "OTHER"


def _normalized_priority(value: object, section_type: str) -> int:
    if section_type in {"TITLE", "METADATA", "REFERENCES"}:
        return 0
    try:
        priority = int(value)
    except (TypeError, ValueError):
        priority = _priority_for(section_type)
    return min(2, max(0, priority))


def _normalized_analytical_value(
    value: object, cleaned_text: str, section_type: str, priority: int
) -> str:
    normalized = str(value or "").strip().lower()
    if normalized in ALLOWED_ANALYTICAL_VALUES:
        return normalized
    return _analytical_value(cleaned_text, section_type, priority)


def _normalized_content_nature(
    value: object, cleaned_text: str, section_type: str, priority: int
) -> str:
    normalized = str(value or "").strip().lower()
    if normalized in ALLOWED_CONTENT_NATURES:
        return normalized
    return _content_nature(cleaned_text, section_type, priority)


def _normalized_slots(
    value: object, cleaned_text: str, token: str, linked_refs: list[str]
) -> list[dict[str, object]]:
    if isinstance(value, list):
        rows: list[dict[str, object]] = []
        for index, item in enumerate(value, start=1):
            if not isinstance(item, dict):
                continue
            rows.append(
                {
                    "position": item.get("position"),
                    "hint": str(item.get("hint") or f"{token}:{index}"),
                    "ref_id": item.get("ref_id")
                    or (
                        linked_refs[min(index - 1, len(linked_refs) - 1)]
                        if linked_refs
                        else None
                    ),
                }
            )
        if rows:
            return rows
    return _slots(cleaned_text, token, linked_refs)


def _normalized_quality_flags(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    flags: list[str] = []
    for item in value:
        text = str(item or "").strip()
        if text and text not in flags:
            flags.append(text[:120])
    return flags


def _prompt_ref_surface(
    cleaned_text: str, linked_refs: dict[str, list[str]]
) -> dict[str, list[str] | int]:
    table_labels = _extract_reference_labels(cleaned_text, token="table")
    figure_labels = _extract_reference_labels(cleaned_text, token="figure")
    return {
        "table_labels": table_labels,
        "figure_labels": figure_labels,
        "table_ref_count": len(linked_refs.get("table") or []),
        "figure_ref_count": len(linked_refs.get("image") or []),
    }


def _extract_reference_labels(text: str, *, token: str) -> list[str]:
    normalized = _normalize_text(text)
    if not normalized:
        return []
    pattern = re.compile(rf"\b{re.escape(token)}\s+(\d+)\b", re.IGNORECASE)
    return list(dict.fromkeys(match.group(1) for match in pattern.finditer(normalized)))


def _deterministic_section_type(
    cleaned_text: str,
    *,
    authority_type: str,
    block_index: int,
    current_section_family: str | None,
    pending_metadata_heading: str | None,
    is_heading_like: bool,
) -> str:
    if _looks_like_abstract_narrative(
        cleaned_text,
        authority_type=authority_type,
        block_index=block_index,
        current_section_family=current_section_family,
    ):
        return "ABSTRACT"
    section_type = _normalized_section_type(_section_type(cleaned_text))
    if _looks_like_metadata_block(
        cleaned_text,
        block_index=block_index,
        previous_metadata_heading=pending_metadata_heading,
    ):
        return "METADATA"
    if section_type != "OTHER":
        return section_type
    if (
        _is_numbered_subsection_heading(cleaned_text, authority_type=authority_type)
        and current_section_family in SEMANTIC_SECTION_TYPES
    ):
        return current_section_family
    if (
        current_section_family in SEMANTIC_SECTION_TYPES
        and current_section_family != "REFERENCES"
        and block_index > 0
        and _should_inherit_section_from_context(
            cleaned_text,
            authority_type=authority_type,
            is_heading_like=is_heading_like,
        )
    ):
        return current_section_family
    if block_index == 0 or (
        authority_type == "title"
        and is_heading_like
        and current_section_family is None
        and block_index <= 12
    ):
        return "TITLE"
    return "OTHER"


def _deterministic_priority(cleaned_text: str, section_type: str) -> int:
    if _is_heading_only(cleaned_text):
        return 0
    return _priority_for(section_type)


def _missing_provider_route() -> dict[str, Any]:
    return {
        "provider_tier": "L1",
        "mode": "provider_unavailable",
        "available": False,
        "status": "provider_unavailable",
        "sdk_family": "none",
        "request_mode": "none",
        "request_path": "",
        "config_source": "none",
        "reason": "No StructuredPreprocess provider context supplied.",
    }


def _normalize_text(raw_text: str) -> str:
    return normalize_text_surface(str(raw_text or "").replace("#", " "))


def _section_type(cleaned_text: str) -> str:
    heading = _normalized_heading(cleaned_text)
    for pattern, value in SECTION_PATTERNS:
        if pattern.search(heading):
            return value
    if heading.startswith(("AIMS", "OBJECTIVE", "OBJECTIVES")):
        return "ABSTRACT"
    return "OTHER"


def _normalized_heading(text: str) -> str:
    return normalize_heading_token(str(text or "")[:120])


def _looks_like_metadata_block(
    cleaned_text: str,
    *,
    block_index: int,
    previous_metadata_heading: str | None = None,
) -> bool:
    lowered = cleaned_text.lower()
    if not lowered:
        return True
    if _looks_like_abstract_narrative(
        cleaned_text,
        authority_type="paragraph",
        block_index=block_index,
        current_section_family=None,
    ):
        return False
    if METADATA_NOTE_RE.search(cleaned_text):
        return True
    if any(pattern.search(cleaned_text) for pattern in METADATA_PATTERNS[:2]):
        return True
    if _normalized_heading(cleaned_text).startswith(
        (
            "KEYWORDS",
            "CORRESPONDENCE",
            "FUNDING",
            "ACKNOWLEDGMENTS",
            "ACKNOWLEDGEMENTS",
            "DATA AVAILABILITY STATEMENT",
            "DATA SHARING",
            "PEER REVIEW",
            "ORCID",
        )
    ):
        return True
    if _inherits_metadata_heading(cleaned_text, previous_metadata_heading):
        return True
    if block_index <= 12:
        score = sum(1 for pattern in METADATA_PATTERNS if pattern.search(cleaned_text))
        if score >= 2:
            return True
        if "|" in cleaned_text and re.search(
            r"\b(?:md|phd|msc|bsc)\b", cleaned_text, re.IGNORECASE
        ):
            return True
        if cleaned_text.count(",") >= 5 and re.search(
            r"\b(?:canada|usa|uk|spain|ontario)\b", lowered
        ):
            return True
    if re.search(r"\bgrant/?award\b", lowered):
        return True
    if "orcid.org" in lowered or "peer review history" in lowered:
        return True
    if "webofscience.com" in lowered:
        return True
    if block_index >= 100 and re.search(r"(?:^|\s)\d+\.\s+[A-Z]", cleaned_text):
        if re.search(r"\bdoi:|\bet al\.|\bjournal\b|\bdiabetes\b", lowered):
            return True
    if re.search(r"\b20\d{2}\s*;\s*\d+(?:\(\d+\))?\s*:\s*\d+\b", cleaned_text):
        return True
    if re.search(r"\bdoi\b", lowered):
        return True
    return False


def _looks_like_abstract_narrative(
    cleaned_text: str,
    *,
    authority_type: str,
    block_index: int,
    current_section_family: str | None,
) -> bool:
    if authority_type not in {"paragraph", "text", ""}:
        return False
    if block_index > 3:
        return False
    normalized = str(cleaned_text or "").strip()
    if len(normalized) < 300:
        return False
    sentence_count = len(re.findall(r"[.!?](?:\s|$)", normalized))
    if sentence_count < 4:
        return False
    if current_section_family not in {None, "TITLE", "ABSTRACT"}:
        return False
    lowered = normalized.lower()
    semantic_signals = (
        "we ",
        "patients",
        "participants",
        "study",
        "follow-up",
        "target",
        "outcome",
        "random",
        "intensive glycemic control",
        "type 2 diabetes",
        "hba1c",
    )
    return sum(token in lowered for token in semantic_signals) >= 3


def _inherits_metadata_heading(
    cleaned_text: str, previous_metadata_heading: str | None
) -> bool:
    if previous_metadata_heading not in {
        "KEYWORDS",
        "KEYWORD",
        "CORRESPONDENCE",
        "FUNDING",
        "FUNDING INFORMATION",
        "ACKNOWLEDGMENTS",
        "ACKNOWLEDGEMENTS",
        "AUTHOR CONTRIBUTIONS",
        "SUPPORTING INFORMATION",
    }:
        return False
    normalized = cleaned_text.strip().strip(".;")
    if not normalized or len(normalized) > 240:
        return False
    if KEYWORD_LIST_RE.match(normalized):
        return True
    return bool(
        re.search(r"(?:^|[,;])\s*[A-Za-z][A-Za-z\- ]{2,}(?:[,;]|$)", normalized)
        and normalized.count(",") + normalized.count(";") >= 2
    )


def _is_numbered_subsection_heading(cleaned_text: str, *, authority_type: str) -> bool:
    if authority_type != "title":
        return False
    return bool(NUMBERED_HEADING_RE.match(cleaned_text.strip()))


def _is_heading_like(cleaned_text: str, *, authority_type: str) -> bool:
    if authority_type == "title":
        return True
    return _is_heading_only(cleaned_text)


def _should_inherit_section_from_context(
    cleaned_text: str, *, authority_type: str, is_heading_like: bool
) -> bool:
    if not is_heading_like:
        return True
    normalized = cleaned_text.strip()
    if authority_type != "title":
        return False
    if CAPTION_HEADING_RE.match(normalized):
        return True
    if _is_numbered_subsection_heading(normalized, authority_type=authority_type):
        return True
    return False


def _is_heading_only(text: str) -> bool:
    normalized = str(text or "").strip()
    if not normalized:
        return True
    if len(normalized) <= 120 and HEADING_ONLY_RE.match(normalized):
        return not bool(re.search(r"[.!?]", normalized))
    return False


def _priority_for(section_type: str) -> int:
    if section_type in {"TITLE", "REFERENCES", "METADATA"}:
        return 0
    if section_type in {"ABSTRACT", "RESULTS", "CONCLUSION", "DISCUSSION"}:
        return 2
    return 1


def _analytical_value(cleaned_text: str, section_type: str, priority: int) -> str:
    if priority <= 0:
        return "none"
    if bool(re.search(r"\d", cleaned_text)) or section_type in {
        "ABSTRACT",
        "RESULTS",
        "CONCLUSION",
        "DISCUSSION",
    }:
        return "high"
    if section_type == "METHODS":
        return "medium"
    return "medium"


def _content_nature(cleaned_text: str, section_type: str, priority: int) -> str:
    lowered = cleaned_text.lower()
    if priority <= 0:
        return "metadata"
    if section_type == "METHODS":
        return "methods"
    if "figure" in lowered or "table" in lowered:
        return "caption_reference"
    if re.search(r"\d", cleaned_text):
        return "statistical"
    return "narrative"


def _raw_heading(cleaned_text: str, authority_type: object) -> str:
    text = str(cleaned_text or "")
    if str(authority_type or "").lower() == "title":
        return text[:120]
    if HEADING_ONLY_RE.match(text) and len(text) <= 120:
        return text
    return text[:80]


def _slots(text: str, token: str, linked_refs: list[str]) -> list[dict[str, object]]:
    matches = []
    for index, match in enumerate(re.finditer(token, text, re.IGNORECASE), start=1):
        linked_ref = (
            linked_refs[min(index - 1, len(linked_refs) - 1)] if linked_refs else None
        )
        matches.append(
            {
                "position": match.start(),
                "hint": f"{token}:{index}",
                "ref_id": linked_ref,
            }
        )
    if matches:
        return matches
    return [
        {"position": None, "hint": f"{token}:linked:{index}", "ref_id": ref_id}
        for index, ref_id in enumerate(linked_refs, start=1)
    ]
