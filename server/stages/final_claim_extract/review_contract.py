from __future__ import annotations

import re
from typing import Any

from server.stages.final_claim_extract.claim_normalization import (
    assess_claim_text_publishability,
    detect_parallel_claim_bundle,
)
from server.stages.final_claim_extract.claim_semantics import canonical_claim_surface
from server.stages.final_claim_extract.review_application_rules import (
    authoritative_factual_surface,
    background_risk_surface,
    has_blocking_authoritative_quality_flags,
    normalize_signal_codes,
    speculative_surface,
)
from server.stages.final_claim_extract.warning_signal_contract import warning_signal_codes


_CONTEXT_CLAIM_ROLES = {
    "cited_background",
    "guideline_context",
    "method_design",
    "objective",
    "hypothesis",
    "speculative_implication",
    "statistical_plan",
}


def canonical_review_decision(
    *, candidate: dict[str, Any], l2_result: dict[str, Any]
) -> dict[str, Any]:
    normalized = candidate["normalized"]
    claim_text = _canonical_claim_text(str(normalized.get("claim_text") or ""))
    heuristic_claim_role = str(
        candidate.get("heuristic_claim_role") or "cited_background"
    )
    source_scope = str(candidate.get("heuristic_source_scope") or "context_only")
    claim_role = heuristic_claim_role
    if claim_role == "primary_finding" and not authoritative_factual_surface(
        claim_text=claim_text,
        section_type=str(normalized.get("section_type") or ""),
    ):
        claim_role = (
            "speculative_implication"
            if speculative_surface(claim_text.lower())
            else "cited_background"
        )
        source_scope = "context_only"
    if background_risk_surface(claim_text.lower()):
        claim_role = "cited_background"
        source_scope = "context_only"
    publishability = assess_claim_text_publishability(claim_text)
    evidence_present = bool(candidate.get("candidate_evidences"))
    l2_completed = str(l2_result.get("review_status") or "") == "completed"
    requires_split = bool(
        (candidate.get("atomicity") or {}).get("requires_split_lineage")
    )
    has_split = bool((candidate.get("atomicity") or {}).get("has_split_lineage"))
    blocking_quality_flags = [
        str(item).lower()
        for item in [
            *list(candidate.get("upstream_signal_codes") or []),
            *(candidate.get("candidate_flags") or []),
            *(
                ["provider_unavailable"]
                if any(
                    "provider_unavailable" in str(flag)
                    for flag in (l2_result.get("quality_flags") or [])
                )
                else []
            ),
        ]
    ]
    upstream_signal_codes = set(
        warning_signal_codes(candidate.get("upstream_warning_signals") or [])
    )
    adjudication_signal_codes = set(
        normalize_signal_codes(
            flags=blocking_quality_flags,
            notes=[],
            claim_text=claim_text,
        )
    )
    authoritative_signal_codes = upstream_signal_codes | adjudication_signal_codes
    contextual_signal_codes = {
        "ownership_context_blocked",
        "not_current_paper_scope",
        "not_current_paper_finding",
        "not_current_paper_primary_finding",
        "ownership_uncertain",
        "heuristic_context_scope",
        "external_study_summary",
        "possible_external_literature_summary",
        "review_or_contextual_summary",
        "intro_section_background",
        "intro_section_background_context",
    }
    recommendation_signal_codes = {
        "claim_role_blocked:recommendation",
        "guideline_recommendation",
    }
    cited_background_signal_codes = {
        "claim_role_blocked:cited_background",
        "review_article_context",
        "guideline_paper",
    }
    if authoritative_signal_codes & contextual_signal_codes:
        source_scope = "context_only"
    if claim_role in _CONTEXT_CLAIM_ROLES:
        source_scope = "context_only"
    if (
        authoritative_signal_codes & recommendation_signal_codes
        and claim_role != "speculative_implication"
    ):
        claim_role = "recommendation"
    elif (
        authoritative_signal_codes & cited_background_signal_codes
        and claim_role != "speculative_implication"
    ):
        claim_role = "cited_background"
    if claim_role in _CONTEXT_CLAIM_ROLES:
        source_scope = "context_only"
    blocking_authoritative_quality = has_blocking_authoritative_quality_flags(
        flags=blocking_quality_flags,
        claim_text=claim_text,
    )
    obviously_truncated = _looks_truncated_or_bundled(claim_text)
    l2_verdict = str(l2_result.get("verdict") or "pass")
    verdict = "pass"
    if not l2_completed or not evidence_present:
        verdict = "reject"
    elif obviously_truncated or (requires_split and not has_split):
        verdict = "reject"
    elif blocking_authoritative_quality and source_scope == "current_paper":
        verdict = "reject"
    elif not publishability["publishable"] and source_scope == "current_paper":
        verdict = "reject"
    elif any("provider_unavailable" in flag for flag in blocking_quality_flags):
        verdict = "reject"
    elif l2_verdict == "revise":
        verdict = "revise"
    release_status = str(
        l2_result.get("release_status")
        or ("context_only" if source_scope == "context_only" else "blocked_not_ready_for_final")
    )
    if verdict == "reject":
        release_status = "blocked_not_ready_for_final"
    elif source_scope == "context_only":
        release_status = "context_only"
    return {
        "claim_text": claim_text,
        "claim_role": claim_role,
        "source_scope": source_scope,
        "verdict": verdict,
        "release_status": release_status,
        "rewrite_suppressed": bool(
            str(l2_result.get("rewritten_claim_text") or "").strip()
        ),
    }


def _looks_truncated_or_bundled(claim_text: str) -> bool:
    lowered = " ".join(str(claim_text or "").lower().split())
    if detect_parallel_claim_bundle(claim_text):
        return True
    if re.search(r"\b(?:but|however|whereas)\s+there\s+(?:is|are|was|were)\b", lowered):
        return True
    if " and no difference in " in lowered:
        return True
    if lowered.count(" p=") + lowered.count(" p<") + lowered.count(" p <") >= 2:
        return True
    if " including all in the context " in lowered:
        return True
    if re.search(
        r"\b(?:our data support|results (?:show|showed|suggest)|we found)\b",
        lowered,
    ) and re.search(r"\bno significant effect\b", lowered):
        return True
    return False


def _canonical_claim_text(claim_text: str) -> str:
    cleaned = re.sub(
        r"^(?:however|in addition|additionally|furthermore|moreover|therefore),\s+",
        "",
        str(claim_text or "").strip(),
        flags=re.IGNORECASE,
    )
    return canonical_claim_surface(cleaned)
