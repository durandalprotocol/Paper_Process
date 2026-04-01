from __future__ import annotations

from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    CleanImagesImageUnderstandingRecord,
    RawImagesPhysicalSplittingRecord,
)
from server.stages.structured_preprocess.numeric_utils import extract_datapoints
from server.stages.structured_preprocess.text_normalization import (
    normalize_text_surface,
)


def _stable_uuid(*parts: object) -> str:
    return str(uuid5(NAMESPACE_URL, "::".join(str(part) for part in parts)))


def run_image_understanding(
    *, run_id: str, paper_id: str, raw_images: list[RawImagesPhysicalSplittingRecord]
) -> list[CleanImagesImageUnderstandingRecord]:
    rows: list[CleanImagesImageUnderstandingRecord] = []
    for raw_image in raw_images:
        path = Path(raw_image.file_path)
        caption = normalize_text_surface(raw_image.caption or "")
        footnote = normalize_text_surface(
            str(raw_image.payload.get("image_footnote") or "")
        )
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
        has_data = bool(key_datapoints)
        description = caption or f"Image asset {path.name}"
        rows.append(
            CleanImagesImageUnderstandingRecord(
                clean_image_id=_stable_uuid(
                    run_id, paper_id, "clean-image", raw_image.raw_image_id
                ),
                run_id=run_id,
                paper_id=paper_id,
                raw_image_id=raw_image.raw_image_id,
                figure_type=figure_type,
                has_data=has_data,
                description=description,
                structured_data={
                    "caption": caption,
                    "footnote": footnote,
                    "image_path": raw_image.file_path,
                    "relative_path": raw_image.payload.get("relative_path"),
                },
                key_datapoints=key_datapoints,
                text_rendering=text_rendering,
                extraction_confidence=0.95 if path.exists() and caption else 0.5,
                payload={
                    "source_block_id": raw_image.block_id,
                    "page_index": raw_image.payload.get("page_index"),
                    "bbox": raw_image.payload.get("bbox"),
                    "quality_flags": quality_flags,
                },
            )
        )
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
