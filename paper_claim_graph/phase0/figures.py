from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from logs import log_warning

from paper_claim_graph.providers.gemini_native import (
    build_image_parts as build_gemini_image_parts,
)
from paper_claim_graph.providers.gemini_native import (
    call_chat_json as call_gemini_chat_json,
)
from paper_claim_graph.providers.openai_compatible import (
    ProviderCallError,
    build_image_parts as build_openai_image_parts,
)
from paper_claim_graph.providers.openai_compatible import (
    call_chat_json as call_openai_chat_json,
)


FIGURE_RE = re.compile(r"^#?\s*Figure\s+\d+[A-Za-z]?(?:[\.:].*)?$", re.IGNORECASE)
IMAGE_RE = re.compile(r"!\[\]\((images/[^)]+)\)")


def _resolve_section(
    source_line: int, sections: dict[str, Any]
) -> dict[str, Any] | None:
    for section in sections["items"]:
        if section["start_line"] <= source_line <= section["end_line"]:
            return section
    return None


def _infer_figure_type(caption: str, description: str = "") -> str:
    text = f"{caption} {description}".lower()
    if "forest plot" in text:
        return "forest_plot"
    if "flowchart" in text or "flow chart" in text:
        return "flowchart"
    if "sucra" in text or "ranking" in text:
        return "ranking_chart"
    return "other"


def _resolve_image_path(image_ref: str, image_paths: list[str]) -> str | None:
    image_name = Path(image_ref).name
    for candidate in image_paths:
        if Path(candidate).name == image_name:
            return candidate
    return None


def _fallback_figure_items(
    clean_text: str, image_paths: list[str], sections: dict[str, Any], paper_id: str
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    image_idx = 0
    for line_no, raw_line in enumerate(clean_text.splitlines(), start=1):
        line = raw_line.strip()
        if FIGURE_RE.match(line):
            linked_images = image_paths[image_idx : image_idx + 1]
            image_idx += 1 if linked_images else 0
            section = _resolve_section(line_no, sections)
            image_path = linked_images[0] if linked_images else ""
            inferred_type = _infer_figure_type(line)
            items.append(
                {
                    "figure_id": f"{paper_id}:figure:{len(items) + 1:03d}",
                    "image_id": Path(image_path).stem
                    if image_path
                    else f"image-{len(items) + 1:03d}",
                    "file": Path(image_path).name if image_path else "",
                    "label": line.split(":")[0][:80],
                    "caption": line[:400],
                    "section_id": section["section_id"] if section else None,
                    "section_type": section["section_type"] if section else "OTHER",
                    "image_paths": linked_images,
                    "source_line": line_no,
                    "figure_type": inferred_type,
                    "type": inferred_type,
                }
            )
    return items


def _seed_figure_items(
    clean_text: str,
    image_paths: list[str],
    sections: dict[str, Any],
    paper_id: str,
) -> list[dict[str, Any]]:
    lines = clean_text.splitlines()
    items: list[dict[str, Any]] = []
    for line_no, raw_line in enumerate(lines, start=1):
        image_match = IMAGE_RE.search(raw_line)
        if not image_match:
            continue
        caption_lines: list[str] = []
        probe = line_no
        while probe < len(lines):
            candidate = lines[probe].strip()
            if not candidate:
                if caption_lines:
                    break
                probe += 1
                continue
            if (
                IMAGE_RE.search(candidate)
                or candidate.startswith("#")
                or candidate.startswith("<table")
            ):
                break
            caption_lines.append(candidate)
            if len(caption_lines) >= 3 or len(" ".join(caption_lines)) >= 600:
                break
            probe += 1
        caption = " ".join(caption_lines).strip()
        resolved_path = _resolve_image_path(image_match.group(1), image_paths)
        label = caption.split(":")[0][:80] if caption else f"Figure {len(items) + 1}"
        section = _resolve_section(line_no, sections)
        inferred_type = _infer_figure_type(caption)
        items.append(
            {
                "figure_id": f"{paper_id}:figure:{len(items) + 1:03d}",
                "image_id": Path(resolved_path).stem
                if resolved_path
                else Path(image_match.group(1)).stem,
                "file": Path(resolved_path).name
                if resolved_path
                else Path(image_match.group(1)).name,
                "label": label,
                "caption": caption[:600]
                if caption
                else f"Figure extracted from {Path(image_match.group(1)).name}",
                "section_id": section["section_id"] if section else None,
                "section_type": section["section_type"] if section else "OTHER",
                "image_paths": [resolved_path] if resolved_path else [],
                "source_line": line_no,
                "figure_type": inferred_type,
                "type": inferred_type,
            }
        )
    return items or _fallback_figure_items(clean_text, image_paths, sections, paper_id)


def _normalize_figure_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ProviderCallError("Figure response is not a JSON object.")
    data_points = payload.get("data_points")
    normalized_data_points = []
    if isinstance(data_points, list):
        normalized_data_points = [
            str(item).strip()[:240] for item in data_points if str(item).strip()
        ][:8]
    return {
        "figure_type": str(payload.get("figure_type") or "other")[:120],
        "description": str(payload.get("description") or "")[:700],
        "data_points": normalized_data_points,
        "conclusion": str(payload.get("conclusion") or "")[:400],
    }


def _build_route_result(
    route: dict[str, Any],
    *,
    attempted_live_calls: int,
    successful_live_calls: int,
    failed_live_calls: int,
    figure_count: int,
) -> dict[str, Any]:
    route_result = {
        **route,
        "attempted_live_calls": attempted_live_calls,
        "successful_live_calls": successful_live_calls,
        "failed_live_calls": failed_live_calls,
    }
    if route["mode"] != "live-vision":
        return route_result
    if successful_live_calls > 0:
        route_result["degraded"] = failed_live_calls > 0
        route_result["mode"] = "live-vision"
        route_result["reason"] = (
            f"Live OCR enriched {successful_live_calls}/{figure_count} figure(s) via {route.get('sdk_family', 'unknown')}."
        )
        return route_result
    route_result["degraded"] = True
    route_result["mode"] = "layout-only"
    route_result["reason"] = (
        f"{route.get('sdk_family', 'Configured live')} OCR was configured but no figure enrichment succeeded; layout-only fallback applied."
    )
    return route_result


def _live_figure_prompt(caption: str) -> str:
    caption_hint = caption or "No caption text was extracted."
    return (
        "Analyze this scientific paper figure. Return JSON only with keys "
        "figure_type, description, data_points, conclusion. "
        "Use short, factual text. If a value is unavailable, return an empty string or empty list. "
        f"Caption context: {caption_hint}"
    )


def _build_live_user_content(
    route: dict[str, Any], caption: str, image_path: str
) -> Any:
    prompt = _live_figure_prompt(caption)
    if route.get("sdk_family") == "gemini-native":
        return build_gemini_image_parts(prompt, image_path)
    return build_openai_image_parts(prompt, image_path)


def _call_live_figure_json(
    route: dict[str, Any],
    ocr_group: dict[str, Any],
    caption: str,
    image_path: str,
    *,
    timeout_sec: int | None = None,
) -> tuple[Any, dict[str, Any]]:
    user_content = _build_live_user_content(route, caption, image_path)
    if route.get("sdk_family") == "gemini-native":
        return call_gemini_chat_json(
            ocr_group,
            system_prompt=(
                "You are a scientific figure extraction assistant. "
                "Always return valid JSON only."
            ),
            user_content=user_content,
            json_mode=True,
            temperature=0.0,
            max_tokens=500,
            timeout=max(1, int(timeout_sec)) if timeout_sec is not None else 90,
        )
    return call_openai_chat_json(
        ocr_group,
        system_prompt=(
            "You are a scientific figure extraction assistant. "
            "Always return valid JSON only."
        ),
        user_content=user_content,
        json_mode=True,
        temperature=0.0,
        max_tokens=500,
        timeout=max(1, int(timeout_sec)) if timeout_sec is not None else 90,
    )


def extract_figures(
    clean_text: str,
    image_paths: list[str],
    sections: dict[str, Any],
    paper_id: str,
    run_id: str,
    generated_at: str,
    route: dict[str, Any],
    ocr_group: dict[str, Any] | None = None,
    visual_timeout_sec: int | None = None,
) -> dict[str, Any]:
    items = _seed_figure_items(clean_text, image_paths, sections, paper_id)
    attempted_live_calls = 0
    successful_live_calls = 0
    failed_live_calls = 0

    for item in items:
        item.setdefault("figure_type", _infer_figure_type(item.get("caption", "")))
        item.setdefault("type", item["figure_type"])
        item.setdefault("description", "")
        item.setdefault("data_points", [])
        item.setdefault("conclusion", "")
        item["extraction_method"] = "layout-only"
        item["provider_tier"] = route["provider_tier"]
        item["degraded"] = True
        if route["mode"] != "live-vision" or not item["image_paths"] or not ocr_group:
            continue
        attempted_live_calls += 1
        try:
            payload, _meta = _call_live_figure_json(
                route,
                ocr_group,
                item.get("caption", ""),
                item["image_paths"][0],
                timeout_sec=visual_timeout_sec,
            )
            item.update(_normalize_figure_payload(payload))
            item["figure_type"] = _infer_figure_type(
                item.get("caption", ""), item.get("description", "")
            )
            item["type"] = item["figure_type"]
            item["extraction_method"] = "live-vision"
            item["degraded"] = False
            successful_live_calls += 1
        except Exception as exc:  # pragma: no cover - network dependent
            failed_live_calls += 1
            log_warning(
                "phase0:live_ocr_failed",
                paper_id=paper_id,
                figure_id=item["figure_id"],
                provider_tier=route["provider_tier"],
                degraded=True,
                error_code="live_ocr_failed",
                detail=str(exc)[:160],
            )

    route_result = _build_route_result(
        route,
        attempted_live_calls=attempted_live_calls,
        successful_live_calls=successful_live_calls,
        failed_live_calls=failed_live_calls,
        figure_count=len(items),
    )
    return {
        "run_id": run_id,
        "paper_id": paper_id,
        "phase": "phase0",
        "generated_at": generated_at,
        "route": route_result,
        "items": items,
        "summary": {
            "figure_count": len(items),
            "image_count": len(image_paths),
            "matched_image_count": sum(1 for item in items if item["image_paths"]),
            "unmatched_image_count": max(
                0, len(image_paths) - sum(len(item["image_paths"]) for item in items)
            ),
            "live_figure_count": sum(1 for item in items if not item["degraded"]),
            "fallback_figure_count": sum(1 for item in items if item["degraded"]),
        },
    }
