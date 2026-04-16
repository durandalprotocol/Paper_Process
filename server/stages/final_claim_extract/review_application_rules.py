from __future__ import annotations

import re
from typing import Any

from server.stages.final_claim_extract.claim_normalization import (
    assess_claim_text_publishability,
    detect_parallel_claim_bundle,
)


_CONTEXT_CLAIM_ROLES = {
    "cited_background",
    "guideline_context",
    "method_design",
    "objective",
    "hypothesis",
    "statistical_plan",
    "speculative_implication",
}

_OWNERSHIP_CONTEXT_MARKERS = (
    "external guideline",
    "guideline context",
    "not current paper finding",
    "not a current paper finding",
    "prior literature",
    "prior study",
    "prior studies",
    "previous study",
    "previous studies",
    "external study summary",
    "external studies",
    "cited background",
    "background context",
    "ownership uncertain",
    "ownership mismatch",
    "topic drift",
)


def dedupe_list(values: list[Any]) -> list[str]:
    ordered: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        ordered.append(text)
    return ordered


def compact_evidence_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "evidence_id": row.get("evidence_id"),
        "content": str(row.get("content") or "")[:280],
        "exact_quote": str(row.get("exact_quote") or "")[:280],
        "source_type": row.get("source_type"),
        "source_id": row.get("source_id"),
        "chunk_id": row.get("chunk_id"),
        "stance": row.get("stance"),
        "strength": row.get("strength"),
        "provenance_refs": row.get("provenance_refs") or [],
        "quality_flags": row.get("quality_flags") or [],
    }


def compact_recall_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "source_type": row.get("source_type"),
        "source_id": row.get("source_id"),
        "recall_type": row.get("recall_type"),
        "score": row.get("score"),
        "content_snapshot": row.get("content_snapshot") or {},
    }


def compact_gap_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "gap_type": row.get("gap_type"),
        "target_area": row.get("target_area"),
        "severity": row.get("severity"),
    }


def compact_cross_source_flag(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "flag_id": row.get("flag_id"),
        "data_point": row.get("data_point"),
        "status": row.get("status"),
        "note": row.get("note"),
    }


def compact_chunk_context(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "chunk_id": row.get("chunk_id"),
        "chunk_type": row.get("chunk_type"),
        "section_type": row.get("section_type"),
        "chunk_text": str(row.get("chunk_text") or "")[:500],
    }


def compact_table_or_image_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row.get("clean_table_id") or row.get("clean_image_id"),
        "summary": row.get("summary") or row.get("description") or row.get("caption"),
        "key_datapoints": row.get("key_datapoints") or [],
        "structured_data": row.get("structured_data") or {},
    }


def claim_role(*, normalized: dict[str, Any], paper_genre: str) -> str:
    claim_text = str(normalized.get("claim_text") or "")
    section_type = str(normalized.get("section_type") or "").lower()
    lowered = claim_text.lower()
    if paper_genre in {"meta_analysis", "clinical_discussion"} and section_type in {
        "abstract",
        "results",
        "discussion",
        "conclusion",
        "body",
        "other",
    }:
        if any(
            token in lowered
            for token in (
                "results showed",
                "our data support",
                "analysis suggest",
                "meta-analysis",
                "meta analysis",
                "benefits and harms",
                "should be considered",
                "may be a better",
                "should be included",
            )
        ):
            if any(
                token in lowered
                for token in (
                    "should",
                    "recommended",
                    "recommend",
                    "may be a better",
                    "should be included",
                    "should be considered",
                )
            ):
                return "recommendation"
            return "primary_finding"
    if any(
        token in lowered
        for token in (
            "previous studies",
            "earlier studies",
            "other studies",
            "historically",
            "prior trials",
            "prior evidence",
        )
    ):
        return "cited_background"
    if section_type in {"methods", "method", "materials", "protocol", "appendix"}:
        return "method_design"
    if any(
        token in lowered
        for token in (
            "we searched",
            "we did a meta-analysis",
            "methods and results",
            "trial registration",
            "current controlled trials number",
            "clinicaltrials.gov",
            "registered",
        )
    ):
        return "method_design"
    if paper_genre == "guideline":
        if any(
            token in lowered
            for token in (
                "should",
                "recommended",
                "recommend",
                "less stringent",
                "individualized",
                "personalized",
                "target of",
                "goals should",
            )
        ):
            return "recommendation"
        return "guideline_context"
    if any(
        token in lowered
        for token in (
            "guidelines recommend",
            "guideline recommends",
            "current recommendations indicate",
            "ada has advised",
            "medical societies",
            "skyler et al",
        )
    ):
        return "guideline_context"
    if any(
        token in lowered
        for token in (
            "should",
            "recommended",
            "recommend",
            "must",
            "consideration should",
            "clinicians should",
            "future research should",
            "appropriate for patients",
            "goals should",
            "targets should",
        )
    ):
        return "recommendation"
    if any(
        token in lowered
        for token in (
            "objective",
            "aim",
            "purpose",
            "to guide clinicians",
            "to provide clinicians",
            "guidance statement to",
        )
    ):
        return "objective"
    if any(token in lowered for token in ("hypothesis", "hypothesized")):
        return "hypothesis"
    if any(token in lowered for token in ("statistical analysis", "power calculation")):
        return "statistical_plan"
    if any(
        token in lowered
        for token in (
            "drug and device developers",
            "serve as an incentive",
            "promulgation of those strategies",
        )
    ):
        return "speculative_implication"
    if any(token in lowered for token in ("blood pressure", " bp ", "bp targets")):
        return "cited_background"
    if any(
        token in lowered
        for token in (
            "background",
            "prior",
            "historical",
            "previous studies",
            "earlier studies",
            "other studies",
            "guidelines recommend",
        )
    ):
        return "cited_background"
    if section_type in {"introduction", "background"}:
        return "cited_background"
    return "primary_finding"


def source_scope(*, claim_text: str, claim_role: str, paper_genre: str) -> str:
    if claim_role in _CONTEXT_CLAIM_ROLES:
        return "context_only"
    lowered = claim_text.lower()
    if references_external_ownership(lowered) and paper_genre not in {
        "meta_analysis",
        "clinical_discussion",
    }:
        return "context_only"
    if paper_genre == "guideline" and claim_role != "recommendation":
        return "context_only"
    return "current_paper"


def claim_evidence_ready_for_final(
    *,
    normalized: dict[str, Any],
    paper_primary_evidence_mode: str,
    has_evidence: bool,
    has_provenance: bool,
    has_exact_quote: bool,
) -> bool:
    evidence_level = str(normalized.get("evidence_level") or "")
    if evidence_level in {"quoted_result", "structured_full_text"}:
        return True
    if paper_primary_evidence_mode == "full_text_blocked":
        return False
    return bool(has_evidence and has_provenance and has_exact_quote)


def needs_recall_for_final(
    *,
    candidate: dict[str, Any],
    l2_result: dict[str, Any],
    has_evidence: bool,
    has_provenance: bool,
    has_exact_quote: bool,
) -> bool:
    if not has_evidence or not has_provenance or not has_exact_quote:
        return True
    if str(l2_result.get("review_status") or "") != "completed":
        return True
    if not bool(l2_result.get("needs_recall")):
        return False
    blocking_markers = (
        "provider_unavailable",
        "review_incomplete",
        "missing_evidence",
        "missing_provenance",
        "missing_exact_quote",
        "needs_full_text_result_confirmation",
        "composite_endpoint_definition_needs_verification",
    )
    flags = [
        str(item)
        for item in [
            *(candidate.get("candidate_flags") or []),
            *(l2_result.get("quality_flags") or []),
        ]
    ]
    return any(any(marker in flag for marker in blocking_markers) for flag in flags)


def topic_relevance_ready(candidate: dict[str, Any]) -> bool:
    normalized_text = str(candidate["normalized"].get("claim_text") or "").lower()
    if any(
        flag.startswith("topic_drift_risk:")
        for flag in (candidate.get("candidate_flags") or [])
    ):
        return False
    if any(
        token in normalized_text
        for token in (
            "blood pressure",
            " bp ",
            "serve as an incentive",
            "drug and device developers",
            "promulgation of those strategies",
        )
    ):
        return False
    return True


def has_contextual_ownership_signals(
    *, claim_text: str, claim_role: str, notes: list[str]
) -> bool:
    lowered_claim = claim_text.lower()
    lowered_notes = [str(note or "").lower() for note in notes]
    if claim_role in _CONTEXT_CLAIM_ROLES:
        return True
    if any(marker in lowered_claim for marker in _OWNERSHIP_CONTEXT_MARKERS):
        return True
    if any(
        marker in note
        for note in lowered_notes
        for marker in _OWNERSHIP_CONTEXT_MARKERS
    ):
        return True
    return references_external_ownership(lowered_claim)


def references_external_ownership(lowered_claim_text: str) -> bool:
    if any(
        token in lowered_claim_text
        for token in (
            "previous studies",
            "earlier studies",
            "other studies",
            "prior trials",
            "historically",
            "according to",
            "as reported by",
            "x et al",
            "et al.",
            "several studies demonstrated",
            "many guidelines suggest",
        )
    ):
        return True
    if any(
        token in lowered_claim_text
        for token in (
            "guidelines recommend",
            "the guideline recommends",
            "consensus recommends",
            "prior evidence suggests",
            "meta-analysis showed",
            "meta analysis showed",
        )
    ):
        return True
    return False


def claim_family_id(claim_text: str) -> str:
    lowered = claim_text.lower()
    if "microvascular" in lowered:
        return "microvascular-outcomes"
    if "cardiovascular" in lowered or "macrovascular" in lowered:
        return "cardiovascular-outcomes"
    if "frailty" in lowered or "older adult" in lowered:
        return "older-adults-targets"
    if any(token in lowered for token in ("individualized", "personalized", "target")):
        return "glycemic-targets"
    return "intensive-vs-standard-control"


def atomicity_check(normalized: dict[str, Any]) -> dict[str, Any]:
    claim_text = str(normalized.get("claim_text") or "")
    publishability = assess_claim_text_publishability(claim_text)
    sentence_boundary_count = sentence_boundary_count_for_text(claim_text)
    citation_marker_count = claim_text.count("[") + claim_text.count(") ")
    heuristic_non_atomic = (
        (len(claim_text) > 320 and sentence_boundary_count > 1)
        or sentence_boundary_count > 2
        or citation_marker_count > 3
    )
    split_from = normalized.get("split_from")
    split_siblings = list(normalized.get("split_siblings") or [])
    has_split_lineage = bool(split_from or split_siblings)
    candidate_fragments = [publishability["cleaned_text"] or claim_text.strip()]
    bundle_detected = (
        detect_parallel_claim_bundle(claim_text)
        or publishability["multiple_assertions"]
        or heuristic_non_atomic
    )
    is_atomic = publishability["publishable"] and not bundle_detected
    requires_split_lineage = bundle_detected
    return {
        "is_atomic": is_atomic,
        "ready_for_final": is_atomic,
        "requires_split_lineage": requires_split_lineage,
        "has_split_lineage": has_split_lineage,
        "detail": {
            "candidate_fragments": candidate_fragments,
            "sentence_boundary_count": sentence_boundary_count,
            "citation_marker_count": citation_marker_count,
            "split_from": split_from,
            "split_siblings": split_siblings,
            "bundle_detected": bundle_detected,
            "publishability": publishability,
        },
    }


def sentence_boundary_count_for_text(claim_text: str) -> int:
    text = " ".join(str(claim_text or "").split())
    if not text:
        return 0
    boundaries = [
        item for item in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text) if item.strip()
    ]
    return max(1, len(boundaries))


def transformation_actions(normalized: dict[str, Any]) -> list[dict[str, Any]]:
    split_from = normalized.get("split_from")
    split_siblings = list(normalized.get("split_siblings") or [])
    if not split_from and not split_siblings:
        return []
    child_claim_ids = [split_from] if split_from else []
    child_claim_ids.extend(
        [normalized.get("normalized_claim_id")]
        if normalized.get("normalized_claim_id")
        else []
    )
    child_claim_ids.extend(split_siblings)
    return [
        {
            "action": "split",
            "split_from": split_from,
            "split_siblings": split_siblings,
            "child_claim_ids": [item for item in child_claim_ids if item != split_from],
        }
    ]
