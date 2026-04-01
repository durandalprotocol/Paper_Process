from __future__ import annotations

import re
from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    CleanTextsTextCleaningRecord,
    TextBlocksPhysicalSplittingRecord,
)


def _stable_uuid(*parts: object) -> str:
    return str(uuid5(NAMESPACE_URL, "::".join(str(part) for part in parts)))


def run_text_cleaning(
    *, run_id: str, paper_id: str, text_blocks: list[TextBlocksPhysicalSplittingRecord]
) -> list[CleanTextsTextCleaningRecord]:
    rows: list[CleanTextsTextCleaningRecord] = []
    for block in text_blocks:
        cleaned = re.sub(r"\s+", " ", block.raw_text.replace("#", " ")).strip()
        upper = cleaned.upper()
        section_type = _section_type(upper)
        priority = (
            0
            if section_type in {"REFERENCES", "METADATA"}
            else (
                2
                if section_type in {"ABSTRACT", "RESULTS", "CONCLUSION", "DISCUSSION"}
                else 1
            )
        )
        analytical_value = (
            "high"
            if bool(re.search(r"\d", cleaned))
            or section_type in {"ABSTRACT", "RESULTS", "CONCLUSION"}
            else "medium"
        )
        content_nature = (
            "caption_reference"
            if "figure" in cleaned.lower() or "table" in cleaned.lower()
            else ("statistical" if re.search(r"\d", cleaned) else "narrative")
        )
        rows.append(
            CleanTextsTextCleaningRecord(
                clean_text_id=_stable_uuid(
                    run_id, paper_id, "clean-text", block.block_id
                ),
                run_id=run_id,
                paper_id=paper_id,
                block_id=block.block_id,
                cleaned_text=cleaned,
                section_type=section_type,
                priority=priority,
                analytical_value=analytical_value,
                content_nature=content_nature,
                payload={
                    "table_slots": _slots(cleaned, "table"),
                    "figure_slots": _slots(cleaned, "figure"),
                    "quality_flags": ["cleaning_failed"] if not cleaned else [],
                    "char_start": block.char_start,
                    "char_end": block.char_end,
                },
            )
        )
    return rows


def _section_type(upper: str) -> str:
    mapping = {
        "ABSTRACT": "ABSTRACT",
        "INTRODUCTION": "INTRO",
        "MATERIALS AND METHODS": "METHODS",
        "METHODS": "METHODS",
        "RESULTS": "RESULTS",
        "DISCUSSION": "DISCUSSION",
        "CONCLUSION": "CONCLUSION",
        "CONCLUSIONS": "CONCLUSION",
        "REFERENCES": "REFERENCES",
        "FUNDING": "METADATA",
        "CORRESPONDENCE": "METADATA",
    }
    for token, value in mapping.items():
        if upper.startswith(token):
            return value
    return "OTHER"


def _slots(text: str, token: str) -> list[dict[str, object]]:
    matches = []
    for index, match in enumerate(re.finditer(token, text, re.IGNORECASE), start=1):
        matches.append({"position": match.start(), "hint": f"{token}:{index}"})
    return matches
