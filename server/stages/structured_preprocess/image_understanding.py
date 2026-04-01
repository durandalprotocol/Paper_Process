from __future__ import annotations

from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    CleanImagesImageUnderstandingRecord,
    RawImagesPhysicalSplittingRecord,
)


def _stable_uuid(*parts: object) -> str:
    return str(uuid5(NAMESPACE_URL, "::".join(str(part) for part in parts)))


def run_image_understanding(
    *, run_id: str, paper_id: str, raw_images: list[RawImagesPhysicalSplittingRecord]
) -> list[CleanImagesImageUnderstandingRecord]:
    rows: list[CleanImagesImageUnderstandingRecord] = []
    for raw_image in raw_images:
        path = Path(raw_image.file_path)
        caption = raw_image.caption or ""
        figure_type = _infer_figure_type(caption)
        quality_flags = []
        if not path.exists():
            quality_flags.append("image_missing")
        has_data = any(
            token in caption.lower() for token in ("%", "trial", "week", "group")
        )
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
                text_rendering=description,
                extraction_confidence=0.9 if path.exists() else 0.2,
                payload={
                    "image_path": raw_image.file_path,
                    "caption": caption,
                    "source_block_id": raw_image.block_id,
                    "key_datapoints": [],
                    "quality_flags": quality_flags,
                },
            )
        )
    return rows


def _infer_figure_type(caption: str) -> str:
    lowered = caption.lower()
    if "survival" in lowered:
        return "survival_curve"
    if "flow" in lowered:
        return "flowchart"
    if "forest" in lowered:
        return "forest_plot"
    if "trial design" in lowered:
        return "flowchart"
    return "general"
