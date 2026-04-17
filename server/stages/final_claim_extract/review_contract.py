from __future__ import annotations

import re
from typing import Any

from server.stages.final_claim_extract.claim_normalization import (
    assess_claim_text_publishability,
    detect_parallel_claim_bundle,
)
from server.stages.final_claim_extract.review_application_rules import (
    has_blocking_authoritative_quality_flags,
)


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
        candidate.get("heuristic_claim_role") or "primary_finding"
    )
    source_scope = str(candidate.get("heuristic_source_scope") or "current_paper")
    if heuristic_claim_role in _CONTEXT_CLAIM_ROLES:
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
            *(candidate.get("candidate_flags") or []),
            *(l2_result.get("quality_flags") or []),
        ]
    ]
    blocking_authoritative_quality = has_blocking_authoritative_quality_flags(
        flags=blocking_quality_flags,
        claim_text=claim_text,
    )
    obviously_truncated = _looks_truncated_or_bundled(claim_text)
    verdict = "pass"
    if not l2_completed or not evidence_present:
        verdict = "reject"
    elif obviously_truncated or (requires_split and not has_split):
        verdict = "reject"
    elif blocking_authoritative_quality:
        verdict = "reject"
    elif not publishability["publishable"] and source_scope == "current_paper":
        verdict = "reject"
    elif any("provider_unavailable" in flag for flag in blocking_quality_flags):
        verdict = "reject"
    return {
        "claim_text": claim_text,
        "claim_role": heuristic_claim_role,
        "source_scope": source_scope,
        "verdict": verdict,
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
    return re.sub(r"\s+", " ", cleaned).strip()
