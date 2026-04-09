from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    CanonicalImageBundlesPhysicalSplittingRecord,
    CleanImagesImageUnderstandingRecord,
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


def run_image_understanding(
    *,
    run_id: str,
    paper_id: str,
    canonical_image_bundles: list[CanonicalImageBundlesPhysicalSplittingRecord],
    provider_context: StructuredPreprocessProviderContext | None = None,
) -> list[CleanImagesImageUnderstandingRecord]:
    modeled: dict[str, dict[str, Any]] = {}
    if canonical_image_bundles:
        max_workers = min(len(canonical_image_bundles), 6)
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_map = {
                executor.submit(
                    _understand_single_image,
                    canonical_image_bundle=canonical_image_bundle,
                    provider_context=provider_context,
                ): canonical_image_bundle.canonical_image_bundle_id
                for canonical_image_bundle in canonical_image_bundles
            }
            for future, canonical_image_bundle_id in future_map.items():
                modeled[canonical_image_bundle_id] = future.result()

    rows: list[CleanImagesImageUnderstandingRecord] = []
    for canonical_image_bundle in canonical_image_bundles:
        modeled_image = modeled.get(
            canonical_image_bundle.canonical_image_bundle_id
        ) or _fallback_image_payload(canonical_image_bundle)
        rows.append(
            CleanImagesImageUnderstandingRecord(
                clean_image_id=_stable_uuid(
                    run_id,
                    paper_id,
                    "clean-image",
                    canonical_image_bundle.canonical_image_bundle_id,
                ),
                run_id=run_id,
                paper_id=paper_id,
                canonical_image_bundle_id=canonical_image_bundle.canonical_image_bundle_id,
                figure_type=str(modeled_image.get("figure_type") or "general"),
                has_data=bool(modeled_image.get("has_data")),
                description=str(modeled_image.get("description") or ""),
                structured_data=dict(modeled_image.get("structured_data") or {}),
                key_datapoints=list(modeled_image.get("key_datapoints") or []),
                text_rendering=str(modeled_image.get("text_rendering") or ""),
                extraction_confidence=float(
                    modeled_image.get("extraction_confidence") or 0.5
                ),
                payload={
                    "source_text_node_id": canonical_image_bundle.source_text_node_id,
                    "page_index": canonical_image_bundle.page_index,
                    "bbox": canonical_image_bundle.bbox_norm,
                    "quality_flags": list(modeled_image.get("quality_flags") or []),
                    "provider_route": dict(modeled_image.get("provider_route") or {}),
                    "ocr_route": dict(modeled_image.get("ocr_route") or {}),
                    "provider_tier": modeled_image.get("provider_tier", "OCR+L1"),
                    "extraction_method": modeled_image.get(
                        "extraction_method", "caption-only-fallback"
                    ),
                    "model_backed": bool(modeled_image.get("model_backed")),
                    "fallback_reason": modeled_image.get("fallback_reason", ""),
                },
            )
        )
    return rows


def _understand_single_image(
    *,
    canonical_image_bundle: CanonicalImageBundlesPhysicalSplittingRecord,
    provider_context: StructuredPreprocessProviderContext | None,
) -> dict[str, Any]:
    fallback = _fallback_image_payload(canonical_image_bundle)
    path = Path(str(canonical_image_bundle.image_path or ""))
    if provider_context is None:
        fallback["fallback_reason"] = "no_provider_context"
        return fallback

    ocr_text = ""
    ocr_flags: list[str] = []
    ocr_hint = fallback["figure_type"]
    if path.exists():
        try:
            ocr_payload, _meta = provider_context.call_ocr_json(
                system_prompt=(
                    "You are the StructuredPreprocess OCR module for scientific figures. "
                    "Return JSON only with visible text and rough figure hints."
                ),
                prompt=_ocr_prompt(canonical_image_bundle),
                image_path=path,
                expected_json_keys=("extracted_text",),
                max_tokens=700,
                retry_attempts=1,
            )
            if isinstance(ocr_payload, dict):
                ocr_text = normalize_text_surface(
                    str(ocr_payload.get("extracted_text") or "")
                )
                ocr_hint = str(ocr_payload.get("figure_type_hint") or ocr_hint)
                ocr_flags = _normalize_string_list(ocr_payload.get("quality_flags"))
        except Exception as exc:  # pragma: no cover - network dependent
            ocr_flags.append("ocr_live_call_failed")
            fallback["fallback_reason"] = sanitized_provider_error(exc)
    else:
        ocr_flags.append("image_missing")

    try:
        payload, _meta = provider_context.call_l1_json(
            system_prompt=(
                "You are the StructuredPreprocess ImageUnderstanding module. "
                "Return JSON only using caption context plus OCR text from a scientific figure."
            ),
            user_content=_image_understanding_prompt(
                canonical_image_bundle, ocr_text, ocr_hint
            ),
            expected_json_keys=("figure_type", "description", "conclusion"),
            max_tokens=900,
            retry_attempts=1,
        )
        normalized = _normalize_image_model_payload(
            payload, canonical_image_bundle, fallback, ocr_text, ocr_hint
        )
        normalized["quality_flags"] = list(
            dict.fromkeys([*normalized["quality_flags"], *ocr_flags])
        )
        normalized["provider_route"] = provider_context.l1_route_summary()
        normalized["ocr_route"] = provider_context.ocr_route_summary()
        normalized["provider_tier"] = "OCR+L1"
        normalized["extraction_method"] = "ocr-plus-l1-image-understanding"
        normalized["model_backed"] = True
        return normalized
    except Exception as exc:  # pragma: no cover - network dependent
        fallback["quality_flags"] = [
            *fallback.get("quality_flags", []),
            *ocr_flags,
            "l1_image_understanding_failed",
        ]
        fallback["structured_data"]["ocr_text"] = ocr_text
        fallback["structured_data"]["ocr_hint"] = ocr_hint
        if not fallback.get("fallback_reason"):
            fallback["fallback_reason"] = sanitized_provider_error(exc)
        return fallback


def _fallback_image_payload(
    canonical_image_bundle: CanonicalImageBundlesPhysicalSplittingRecord,
) -> dict[str, Any]:
    path = Path(str(canonical_image_bundle.image_path or ""))
    caption = normalize_text_surface(canonical_image_bundle.caption_text or "")
    footnote = normalize_text_surface(str(canonical_image_bundle.footnote_text or ""))
    figure_type = _infer_figure_type(caption)
    quality_flags = []
    if not path.exists():
        quality_flags.append("image_missing")
    if not caption:
        quality_flags.append("caption_missing")
    text_rendering = normalize_text_surface(
        "\n".join(
            line for line in [caption, footnote, f"image_path={path.name}"] if line
        ).strip()
    )
    key_datapoints = extract_datapoints(text_rendering)
    return {
        "figure_type": figure_type,
        "has_data": bool(key_datapoints),
        "description": caption or f"Image asset {path.name}",
        "structured_data": {
            "caption": caption,
            "footnote": footnote,
            "image_path": str(canonical_image_bundle.image_path or ""),
            "relative_path": canonical_image_bundle.payload.get("relative_path"),
        },
        "key_datapoints": key_datapoints,
        "text_rendering": text_rendering,
        "extraction_confidence": 0.95 if path.exists() and caption else 0.5,
        "quality_flags": quality_flags,
        "provider_route": {
            "provider_tier": "L1",
            "mode": "heuristic-fallback",
            "degraded": True,
        },
        "ocr_route": {"provider_tier": "OCR", "mode": "layout-only", "degraded": True},
        "provider_tier": "OCR+L1",
        "extraction_method": "caption-only-fallback",
        "model_backed": False,
        "fallback_reason": "",
    }


def _ocr_prompt(
    canonical_image_bundle: CanonicalImageBundlesPhysicalSplittingRecord,
) -> str:
    caption = normalize_text_surface(canonical_image_bundle.caption_text or "")
    return (
        "Analyze one scientific figure image. Return JSON with keys: extracted_text, figure_type_hint, data_points, quality_flags. "
        f"Caption context: {caption or 'none'}"
    )


def _image_understanding_prompt(
    canonical_image_bundle: CanonicalImageBundlesPhysicalSplittingRecord,
    ocr_text: str,
    ocr_hint: str,
) -> str:
    caption = normalize_text_surface(canonical_image_bundle.caption_text or "")
    footnote = normalize_text_surface(canonical_image_bundle.footnote_text or "")
    return (
        "Analyze one scientific figure for StructuredPreprocess.ImageUnderstanding.\n"
        "Return a JSON object with keys: figure_type, description, conclusion, data_points, has_data, quality_flags.\n"
        f"caption: {caption}\n"
        f"footnote: {footnote}\n"
        f"ocr_hint: {ocr_hint}\n"
        f"ocr_text: {ocr_text[:4000]}"
    )


def _normalize_image_model_payload(
    payload: Any,
    canonical_image_bundle: CanonicalImageBundlesPhysicalSplittingRecord,
    fallback: dict[str, Any],
    ocr_text: str,
    ocr_hint: str,
) -> dict[str, Any]:
    data = payload if isinstance(payload, dict) else {}
    structured_data = dict(fallback.get("structured_data") or {})
    caption = structured_data.get("caption") or ""
    footnote = structured_data.get("footnote") or ""
    figure_type = str(
        data.get("figure_type") or ocr_hint or fallback.get("figure_type") or "general"
    )
    description = normalize_text_surface(
        str(
            data.get("description")
            or data.get("conclusion")
            or fallback.get("description")
            or ""
        )
    )
    conclusion = normalize_text_surface(str(data.get("conclusion") or description))
    data_points = _normalize_string_list(data.get("data_points")) or extract_datapoints(
        "\n".join([caption, footnote, ocr_text, description, conclusion])
    )
    has_data = bool(data_points) or bool(data.get("has_data"))
    text_rendering = normalize_text_surface(
        "\n".join(
            item
            for item in [caption, footnote, ocr_text, description, conclusion]
            if str(item).strip()
        )
    )
    return {
        "figure_type": figure_type,
        "has_data": has_data,
        "description": description
        or conclusion
        or str(fallback.get("description") or ""),
        "structured_data": {
            **structured_data,
            "ocr_text": ocr_text,
            "ocr_hint": ocr_hint,
            "conclusion": conclusion,
        },
        "key_datapoints": data_points,
        "text_rendering": text_rendering,
        "extraction_confidence": 0.95 if ocr_text else 0.75,
        "quality_flags": _normalize_string_list(data.get("quality_flags"))
        or list(fallback.get("quality_flags") or []),
    }


def _normalize_string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    rows: list[str] = []
    for item in value:
        text = normalize_text_surface(str(item or ""))
        if text and text not in rows:
            rows.append(text[:400])
    return rows


def _infer_figure_type(caption: str) -> str:
    lowered = caption.lower()
    if "survival" in lowered:
        return "survival_curve"
    if "flow" in lowered or "trial design" in lowered:
        return "flowchart"
    if "forest" in lowered:
        return "forest_plot"
    if any(token in lowered for token in ["bar", "histogram"]):
        return "bar_chart"
    if any(token in lowered for token in ["line", "trend"]):
        return "line_chart"
    return "general"
