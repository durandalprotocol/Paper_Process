from __future__ import annotations

import re
from uuid import NAMESPACE_URL, uuid5

from server.domain.models.structured_preprocess import (
    BlockIndexPhysicalSplittingRecord,
    CleanTextsTextCleaningRecord,
    TextBlocksPhysicalSplittingRecord,
)
from server.stages.structured_preprocess.text_normalization import (
    normalize_heading_token,
    normalize_text_surface,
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


def run_text_cleaning(
    *,
    run_id: str,
    paper_id: str,
    text_blocks: list[TextBlocksPhysicalSplittingRecord],
    block_index: list[BlockIndexPhysicalSplittingRecord],
) -> list[CleanTextsTextCleaningRecord]:
    refs_by_block: dict[str, dict[str, list[str]]] = {}
    for index_row in block_index:
        if not index_row.block_id or index_row.ref_type == "text_block":
            continue
        refs_by_block.setdefault(index_row.block_id, {"table": [], "image": []})[
            index_row.ref_type
        ].append(index_row.ref_id)

    rows: list[CleanTextsTextCleaningRecord] = []
    current_section_family: str | None = None
    pending_metadata_heading: str | None = None
    for block in sorted(text_blocks, key=lambda item: item.block_index):
        cleaned = _normalize_text(block.raw_text)
        authority_type = str(block.payload.get("authority_type") or "").lower()
        is_heading_like = _is_heading_like(cleaned, authority_type=authority_type)
        section_type = _section_type(cleaned)
        if _looks_like_metadata_block(
            cleaned,
            block_index=block.block_index,
            previous_metadata_heading=pending_metadata_heading,
        ):
            section_type = "METADATA"
        elif section_type == "OTHER":
            if (
                _is_numbered_subsection_heading(cleaned, authority_type=authority_type)
                and current_section_family in SEMANTIC_SECTION_TYPES
            ):
                section_type = current_section_family
            elif (
                current_section_family in SEMANTIC_SECTION_TYPES
                and current_section_family != "REFERENCES"
                and block.block_index > 0
                and _should_inherit_section_from_context(
                    cleaned,
                    authority_type=authority_type,
                    is_heading_like=is_heading_like,
                )
            ):
                section_type = current_section_family
            elif block.block_index == 0 or (
                authority_type == "title"
                and is_heading_like
                and current_section_family is None
                and block.block_index <= 12
            ):
                section_type = "TITLE"
        priority = _priority_for(section_type)
        analytical_value = _analytical_value(cleaned, section_type, priority)
        content_nature = _content_nature(cleaned, section_type, priority)
        linked_refs = refs_by_block.get(block.block_id, {"table": [], "image": []})
        table_slots = _slots(cleaned, "table", linked_refs["table"])
        figure_slots = _slots(cleaned, "figure", linked_refs["image"])
        quality_flags = [] if cleaned else ["cleaning_failed"]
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
                table_slots=table_slots,
                figure_slots=figure_slots,
                payload={
                    "quality_flags": quality_flags,
                    "char_start": block.char_start,
                    "char_end": block.char_end,
                    "page_index": block.payload.get("page_index"),
                    "authority_type": authority_type,
                    "raw_heading": _raw_heading(cleaned, authority_type=authority_type),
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
