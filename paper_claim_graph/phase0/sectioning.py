from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any


SECTION_RULES = [
    ("ABSTRACT", 1, ("abstract", "summary", "key takeaway clinical messages")),
    (
        "INTRO",
        0,
        (
            "intro",
            "background",
            "study importance",
            "why it is important to do this review",
            "description of the condition",
            "description of the intervention",
            "how the intervention might work",
        ),
    ),
    (
        "METHODS",
        0,
        (
            "method",
            "material",
            "protocol",
            "reporting guideline",
            "selection criteria",
            "inclusion and exclusion criteria",
            "literature selection",
            "search strategy",
            "study design",
            "study selection",
            "self-reported measures",
            "organization, panel composition, planning, and coordination",
            "formulating clinical questions",
            "clinical questions and outcomes of interest",
            "evidence review",
            "development of recommendations",
            "interpretation of strong and conditional recommendations",
            "data collection",
            "data extraction",
            "outcome analysis",
            "outcomes and measurements",
            "implementation outcomes",
            "adherence outcomes",
            "exploratory outcomes",
            "sample size",
            "randomisation",
            "allocation concealment",
            "blinding",
            "enrolment",
            "recruitment",
            "run-in period",
            "standard of care",
            "study physician review",
            "physical activity intervention",
            "behavioural support intervention",
            "publication bias",
            "statistical analysis",
            "risk of bias",
            "bias assessment",
            "reporting bias",
            "unit of analysis",
            "subgroup analysis",
            "missing data",
            "measures of treatment effect",
            "criteria for considering",
            "types of studies",
            "types of participants",
            "types of interventions",
            "types of outcome measures",
            "outcome measures",
            "electronic searches",
            "searching other resources",
            "funnel plot",
            "prisma",
            "flow diagram",
            "method details",
            "experimental model",
            "study participant",
            "materials availability",
            "quantification",
            "key resources table",
        ),
    ),
    (
        "RESULTS",
        1,
        (
            "result",
            "literature selection",
            "medication adherence",
            "validated survey measures",
            "objective measures",
            "fatal cardiovascular events",
            "non-fatal cardiovascular events",
            "combined cardiovascular disease",
            "combined cvd event",
            "combined cvd events",
            "combined cardiovascular event",
            "combined cardiovascular events",
            "weight reduction",
            "glycemic control",
            "hba1c reduction",
            "low-density lipoprotein",
            "ldl cholesterol",
            "systolic blood pressure",
            "diastolic blood pressure",
            "blood pressure",
            "heart rate",
            "safety outcome",
            "efficacy outcome",
            "publication bias",
            "funnel plot",
            "sensitivity analysis",
            "renal-related",
            "mash-related",
            "adverse reaction",
        ),
    ),
    (
        "DISCUSSION",
        2,
        (
            "discussion",
            "limitation",
            "quality of the evidence",
            "overall completeness and applicability of evidence",
            "completeness and applicability of evidence",
        ),
    ),
    ("CONCLUSION", 1, ("conclusion",)),
    ("REFERENCES", 0, ("reference",)),
    (
        "METADATA",
        0,
        (
            "author",
            "acknowledg",
            "abbreviat",
            "correspondence",
            "conflict of interest",
            "competing interest",
            "data sharing statement",
            "data availability statement",
            "data and code availability",
            "declarations",
            "declaration of interests",
            "declaration of artificial intelligence",
            "disclosure",
            "ethic",
            "funding",
            "highlights",
            "in brief",
            "included studies",
            "key words",
            "plain language summary",
            "table of contents",
            "peer review",
            "priorities for policy",
            "priorities for research",
            "supporting information",
            "supplementary data",
            "lead contact",
            "orcid",
            "open access",
            "publisher's note",
            "publisher’s note",
            "publish your work",
            "resource availability",
            "star★methods",
            "supplemental",
            "appendix",
            "keyword",
            "article",
        ),
    ),
    (
        "REFERENCES",
        0,
        (
            "references",
            "references to studies",
            "additional references",
            "bibliography",
            "works cited",
        ),
    ),
]


def _compact_text(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _normalize_heading(heading: str) -> str:
    normalized = heading.strip().strip("[]")
    if re.fullmatch(r"(?:[A-Za-z]\s+){2,}[A-Za-z]", normalized):
        normalized = normalized.replace(" ", "")
    normalized = re.sub(r"^[•·\-*]+\s*", "", normalized)
    normalized = re.sub(
        r"^(?:\d+(?:\.\d+)*|[IVXLCDM]+)\s*(?:[|.)]\s*|\|\s*)",
        "",
        normalized,
        flags=re.IGNORECASE,
    )
    normalized = re.sub(r"\s+", " ", normalized.lower()).strip()
    return normalized


def _matches_keyword(heading_norm: str, keyword: str) -> bool:
    keyword_norm = re.sub(r"\s+", " ", keyword.lower()).strip()
    return keyword_norm in heading_norm or _compact_text(keyword_norm) in _compact_text(
        heading_norm
    )


REFERENCE_HEADING_RE = re.compile(
    r"^[A-Z][A-Za-z'’&.-]+(?:\s+[A-Z][A-Za-z'’&.-]+){0,5}\s+\d{4}[a-z]?(?:\b.*)?$"
)
REFERENCE_ID_RE = re.compile(
    r"^(?:NCT|ACTRN|ISRCTN|ChiCTR|IRCT)[A-Za-z0-9-]+(?:\b.*)?$", re.IGNORECASE
)
RAW_TABLE_RE = re.compile(r"<table>.*?</table>", re.IGNORECASE | re.DOTALL)
IMAGE_LINE_RE = re.compile(r"^\s*!\[\]\(images/[^)]+\)\s*$", re.MULTILINE)
OBJECTIVE_HEADING_RE = re.compile(
    r"^(?:objective|objectives|aim|aims|purpose|purposes)$", re.IGNORECASE
)
OUTCOME_HEADING_RE = re.compile(
    r"^(?:outcome|outcomes|primary outcome|primary outcomes|secondary outcome|secondary outcomes)$",
    re.IGNORECASE,
)
SUMMARY_FINDINGS_METHOD_RE = re.compile(
    r"summary of findings and assessment of the certainty of the evidence",
    re.IGNORECASE,
)
SUMMARY_FINDINGS_RE = re.compile(r"\bsummary of findings\b", re.IGNORECASE)
STUDY_CHARACTERISTICS_RE = re.compile(
    r"(?:results of the search|included studies|excluded studies|ongoing studies|"
    r"studies awaiting classification|risk of bias in included studies|"
    r"characteristics of included studies)",
    re.IGNORECASE,
)
SUMMARY_MAIN_RESULTS_RE = re.compile(r"summary of main results", re.IGNORECASE)
METHOD_DETAIL_HEADING_RE = re.compile(
    r"^(?:participants?|interventions?|settings?|selection of studies|description of studies|"
    r"measures of treatment effect|assessment of heterogeneity|data synthesis)$",
    re.IGNORECASE,
)
SUPPORTING_INFO_START_RE = re.compile(
    r"(?:characteristics of studies|characteristics of included studies|ongoing studies|"
    r"studies awaiting classification)",
    re.IGNORECASE,
)
SUPPORTING_INFO_HEADING_RE = re.compile(
    r"^(?:notes|allocation|incomplete outcome data|selective reporting|"
    r"other potential sources of bias|control group:|study start and end dates:)",
    re.IGNORECASE,
)
PLAIN_LANGUAGE_START_RE = re.compile(r"^plainlanguagesummary$", re.IGNORECASE)
PLAIN_LANGUAGE_END_RE = re.compile(
    r"(?:summary of findings|background)",
    re.IGNORECASE,
)
EMPTY_CONTAINER_HEADINGS = {
    "intervention review",
    "abstract",
    "results",
    "secondary outcomes",
    "blood pressure for antihypertensive drugs",
    "discussion",
}
LOW_SIGNAL_DISCUSSION_HEADINGS = {
    "summary of main results",
}


def _looks_like_reference_heading(heading: str, heading_norm: str) -> bool:
    stripped = heading.strip().strip("[]")
    stripped = re.sub(
        r"^(?:\d+(?:\.\d+)*|[IVXLCDM]+)\s*(?:[|.)]\s*|\|\s*)",
        "",
        stripped,
        flags=re.IGNORECASE,
    )
    if "published data only" in heading_norm:
        return True
    if REFERENCE_ID_RE.match(stripped):
        return True
    return bool(REFERENCE_HEADING_RE.match(stripped))


def _is_plain_language_heading(heading_norm: str) -> bool:
    return any(
        _matches_keyword(heading_norm, keyword)
        for keyword in [
            "plain language summary",
            "key messages",
            "why is this review important",
            "what did we want to find out",
            "what did we do",
            "what did we find",
            "how up-to-date is this evidence",
        ]
    )


def _clean_section_text(text: str) -> str:
    cleaned = RAW_TABLE_RE.sub("", text)
    cleaned = IMAGE_LINE_RE.sub("", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _classify_section(heading: str, *, start_line: int) -> tuple[str, int, str | None]:
    heading_norm = _normalize_heading(heading)
    if start_line == 1:
        return "TITLE", 0, "title-and-author-metadata"
    if start_line <= 5 and len(heading_norm) >= 80:
        return "TITLE", 0, "title-like heading near document start"
    if _looks_like_reference_heading(heading, heading_norm):
        return "REFERENCES", 0, "reference-like heading"
    if _is_plain_language_heading(heading_norm):
        return "METADATA", 0, "plain-language or reader-summary heading"
    if OBJECTIVE_HEADING_RE.fullmatch(heading_norm):
        return "METHODS", 0, "objective heading"
    if METHOD_DETAIL_HEADING_RE.fullmatch(heading_norm):
        return "METHODS", 0, "method detail heading"
    if SUMMARY_FINDINGS_METHOD_RE.search(heading_norm):
        return "METHODS", 0, "summary-findings method heading"
    if SUMMARY_FINDINGS_RE.search(heading_norm):
        return "METADATA", 0, "summary-findings heading"
    if STUDY_CHARACTERISTICS_RE.search(heading_norm):
        return "METADATA", 0, "study-characteristics heading"
    if SUPPORTING_INFO_START_RE.search(heading_norm):
        return "METADATA", 0, "supporting-info heading"
    if SUPPORTING_INFO_HEADING_RE.search(heading_norm):
        return "METADATA", 0, "supporting-info detail heading"
    if "computer program" in heading_norm:
        return "REFERENCES", 0, "reference-like software heading"
    if SUMMARY_MAIN_RESULTS_RE.search(heading_norm):
        return "DISCUSSION", 2, None
    for section_type, priority, keywords in SECTION_RULES:
        if any(_matches_keyword(heading_norm, keyword) for keyword in keywords):
            return (
                section_type,
                priority,
                f"heading matched {section_type.lower()} rule"
                if priority == 0
                else None,
            )
    return "OTHER", 2, None


def _normalized_similarity(left: str, right: str) -> float:
    left_norm = re.sub(r"[^a-z0-9]+", " ", left.lower()).strip()
    right_norm = re.sub(r"[^a-z0-9]+", " ", right.lower()).strip()
    if not left_norm or not right_norm:
        return 0.0
    return SequenceMatcher(None, left_norm, right_norm).ratio()


def _relabel_title_like_sections(sections: list[dict[str, Any]]):
    title = next((item for item in sections if item["section_type"] == "TITLE"), None)
    if not title:
        return
    title_heading = title.get("heading", "")
    for section in sections:
        if section["section_id"] == title["section_id"]:
            continue
        if _normalized_similarity(section.get("heading", ""), title_heading) >= 0.92:
            section["section_type"] = "METADATA"
            section["priority"] = 0
            section["skip_reason"] = "title-like heading"


def _previous_content_section_type(
    sections: list[dict[str, Any]], current_index: int
) -> str | None:
    for section in reversed(sections[:current_index]):
        section_type = str(section.get("section_type") or "OTHER")
        if section_type not in {"TITLE", "METADATA", "REFERENCES"}:
            return section_type
    return None


def _contextualize_sections(sections: list[dict[str, Any]]):
    supporting_info_mode = False
    plain_language_mode = False
    for index, section in enumerate(sections):
        heading_norm = str(section.get("heading_norm") or "")
        section_text = str(section.get("text") or "").strip()
        if PLAIN_LANGUAGE_END_RE.search(heading_norm):
            plain_language_mode = False
        if PLAIN_LANGUAGE_START_RE.fullmatch(heading_norm):
            plain_language_mode = True
        elif _is_plain_language_heading(heading_norm):
            plain_language_mode = True
        if (
            plain_language_mode
            and section.get("section_type") != "METADATA"
            and not PLAIN_LANGUAGE_END_RE.search(heading_norm)
        ):
            section["section_type"] = "METADATA"
            section["priority"] = 0
            section["skip_reason"] = "plain-language duplicate section"
            continue
        if not section_text and heading_norm in EMPTY_CONTAINER_HEADINGS:
            section["section_type"] = "METADATA"
            section["priority"] = 0
            section["skip_reason"] = "empty container heading"
            continue
        if heading_norm in LOW_SIGNAL_DISCUSSION_HEADINGS:
            section["section_type"] = "METADATA"
            section["priority"] = 0
            section["skip_reason"] = "duplicate discussion summary"
            continue
        if SUPPORTING_INFO_START_RE.search(heading_norm):
            supporting_info_mode = True
        if OUTCOME_HEADING_RE.fullmatch(heading_norm):
            previous_type = _previous_content_section_type(sections, index)
            if previous_type in {"RESULTS", "DISCUSSION", "CONCLUSION"}:
                section["section_type"] = "RESULTS"
                section["priority"] = 1
                section["skip_reason"] = None
            else:
                section["section_type"] = "METHODS"
                section["priority"] = 0
                section["skip_reason"] = "method outcome heading"
            continue
        if (
            supporting_info_mode
            and section.get("section_type") == "OTHER"
            and "effects of interventions" not in heading_norm
        ):
            section["section_type"] = "METADATA"
            section["priority"] = 0
            section["skip_reason"] = "supporting-info appendix section"


def extract_sections(
    clean_text: str, paper_id: str, run_id: str, generated_at: str
) -> dict[str, Any]:
    lines = clean_text.splitlines()
    sections: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    def flush(end_line: int):
        if current is None:
            return
        text = _clean_section_text("\n".join(current["text_lines"]).strip())
        section_type, priority, skip_reason = _classify_section(
            current["heading"], start_line=current["start_line"]
        )
        sections.append(
            {
                "section_id": current["section_id"],
                "level": current["level"],
                "heading": current["heading"],
                "heading_norm": _normalize_heading(current["heading"]),
                "section_type": section_type,
                "priority": priority,
                "skip_reason": skip_reason,
                "text": text,
                "start_line": current["start_line"],
                "end_line": max(current["start_line"], end_line),
            }
        )

    section_idx = 0
    for idx, line in enumerate(lines, start=1):
        if line.startswith("#"):
            if current is not None:
                flush(idx - 1)
            hashes = len(line) - len(line.lstrip("#"))
            section_idx += 1
            current = {
                "section_id": f"{paper_id}:section:{section_idx:03d}",
                "level": hashes,
                "heading": line.lstrip("#").strip() or f"section-{section_idx}",
                "start_line": idx,
                "text_lines": [],
            }
        elif current is None:
            section_idx += 1
            current = {
                "section_id": f"{paper_id}:section:{section_idx:03d}",
                "level": 1,
                "heading": "Document Start",
                "start_line": idx,
                "text_lines": [line],
            }
        else:
            current["text_lines"].append(line)

    if current is not None:
        flush(len(lines))

    _relabel_title_like_sections(sections)
    _contextualize_sections(sections)

    section_types = sorted({item["section_type"] for item in sections})
    return {
        "run_id": run_id,
        "paper_id": paper_id,
        "phase": "phase0",
        "generated_at": generated_at,
        "items": sections,
        "summary": {
            "section_count": len(sections),
            "non_empty_sections": sum(1 for item in sections if item["text"]),
            "priority_counts": {
                str(priority): sum(
                    1 for item in sections if item["priority"] == priority
                )
                for priority in [0, 1, 2]
            },
            "by_type": {
                section_type: sum(
                    1 for item in sections if item["section_type"] == section_type
                )
                for section_type in section_types
            },
        },
    }
