from __future__ import annotations

import json
from typing import Any

from server.core.canonical_adjudication_cache import (
    load_canonical_adjudication,
    save_canonical_adjudication,
)
from server.stages.claim_relation_build.provider_gateway import (
    ClaimRelationBuildProviderContext,
    ProviderCallError,
    sanitized_provider_error,
)
from server.stages.final_claim_extract.claim_semantics import canonical_claim_surface


_ALLOWED_VERDICTS = {"pass", "revise", "reject"}
_ALLOWED_CLAIM_ROLES = {
    "primary_finding",
    "recommendation",
    "method_design",
    "objective",
    "hypothesis",
    "statistical_plan",
    "cited_background",
    "guideline_context",
    "speculative_implication",
}
_ALLOWED_SOURCE_SCOPES = {"current_paper", "context_only"}
_ALLOWED_RELEASE_STATUS = {
    "ready_for_final",
    "context_only",
    "blocked_not_ready_for_final",
}
_REVIEW_ADJUDICATION_VERSION = "v47"


def review_claim_with_l2(
    *,
    provider_context: ClaimRelationBuildProviderContext,
    review_payload: dict[str, Any],
) -> dict[str, Any]:
    route_summary = provider_context.l2_route_summary()
    cache_identity = _review_cache_identity(
        review_payload=review_payload, route_summary=route_summary
    )
    cached = load_canonical_adjudication(
        namespace="review_claim_with_l2",
        version=_REVIEW_ADJUDICATION_VERSION,
        identity=cache_identity,
    )
    if cached is not None:
        return cached
    if not route_summary.get("available"):
        result = _provider_failure_result(
            route_summary=route_summary,
            reason=route_summary.get("reason")
            or "L2 route unavailable before review call.",
        )
        save_canonical_adjudication(
            namespace="review_claim_with_l2",
            version=_REVIEW_ADJUDICATION_VERSION,
            identity=cache_identity,
            adjudication=result,
        )
        return result
    try:
        provider_payload, provider_meta = provider_context.call_l2_json(
            system_prompt=_system_prompt(),
            user_content=_user_prompt(review_payload),
            expected_json_keys=(
                "verdict",
                "claim_role",
                "source_scope",
                "release_status",
                "needs_recall",
                "judgement_reasons",
                "quality_flags",
            ),
            max_tokens=900,
            retry_attempts=3,
        )
        result = _normalize_provider_payload(
            provider_payload,
            route_summary=provider_meta.get("route") or route_summary,
        )
        save_canonical_adjudication(
            namespace="review_claim_with_l2",
            version=_REVIEW_ADJUDICATION_VERSION,
            identity=cache_identity,
            adjudication=result,
        )
        return result
    except (
        ProviderCallError,
        ValueError,
        TypeError,
        KeyError,
        json.JSONDecodeError,
    ) as exc:
        result = _provider_failure_result(
            route_summary={
                **route_summary,
                "available": False,
                "status": "provider_failed",
                "mode": "provider_failed",
                "reason": sanitized_provider_error(exc),
            },
            reason=sanitized_provider_error(exc),
        )
        save_canonical_adjudication(
            namespace="review_claim_with_l2",
            version=_REVIEW_ADJUDICATION_VERSION,
            identity=cache_identity,
            adjudication=result,
        )
        return result


def _review_cache_identity(
    *, review_payload: dict[str, Any], route_summary: dict[str, Any]
) -> dict[str, Any]:
    normalized_claim = dict(review_payload.get("normalized_claim") or {})
    paper_profile = dict(review_payload.get("paper_profile") or {})
    evidence_summary = [
        {
            "source_type": item.get("source_type"),
            "exact_quote": canonical_claim_surface(item.get("exact_quote")),
            "quality_flags": sorted(
                str(flag) for flag in (item.get("quality_flags") or []) if str(flag)
            ),
        }
        for item in (review_payload.get("evidence_summary") or [])
    ]
    return {
        "provider": route_summary.get("provider") or "none",
        "model": route_summary.get("model") or "",
        "paper_id": review_payload.get("paper", {}).get("paper_id"),
        "claim_text": canonical_claim_surface(normalized_claim.get("claim_text")),
        "claim_type": normalized_claim.get("claim_type"),
        "direction": normalized_claim.get("direction"),
        "evidence_level": normalized_claim.get("evidence_level"),
        "study_design": normalized_claim.get("study_design"),
        "exact_quote": canonical_claim_surface(normalized_claim.get("exact_quote")),
        "heuristic_claim_role": normalized_claim.get("heuristic_claim_role"),
        "heuristic_source_scope": normalized_claim.get("heuristic_source_scope"),
        "warning_signal_codes": list(
            review_payload.get("canonical_warning_signal_codes") or []
        ),
        "paper_genre": paper_profile.get("paper_genre"),
        "paper_primary_evidence_mode": paper_profile.get("paper_primary_evidence_mode"),
        "allowed_final_claim_roles": paper_profile.get("allowed_final_claim_roles")
        or [],
        "evidence_summary": evidence_summary,
        "canonical_evidence_signatures": list(
            review_payload.get("canonical_evidence_signatures") or []
        ),
        "canonical_recall_signatures": list(
            review_payload.get("canonical_recall_signatures") or []
        ),
        "canonical_cross_source_signatures": list(
            review_payload.get("canonical_cross_source_signatures") or []
        ),
        "canonical_fused_chunk_signatures": list(
            review_payload.get("canonical_fused_chunk_signatures") or []
        ),
    }


def _provider_failure_result(
    *, route_summary: dict[str, Any], reason: str
) -> dict[str, Any]:
    return {
        "review_status": "provider_failed",
        "verdict": "reject",
        "claim_role": "cited_background",
        "source_scope": "context_only",
        "release_status": "blocked_not_ready_for_final",
        "needs_recall": True,
        "rewritten_claim_text": "",
        "judgement_reasons": [f"provider_failed: {reason}"],
        "quality_flags": ["provider_unavailable", "review_incomplete"],
        "transformation_actions": [],
        "provider_route": route_summary,
        "model_role": str(route_summary.get("model_role") or "L2"),
        "failure_reason": reason,
    }


def _normalize_provider_payload(
    payload: dict[str, Any], *, route_summary: dict[str, Any]
) -> dict[str, Any]:
    verdict = _normalize_verdict(str(payload.get("verdict") or "").strip().lower())
    claim_role = _normalize_claim_role(str(payload.get("claim_role") or "").strip())
    source_scope = _normalize_source_scope(
        str(payload.get("source_scope") or "").strip()
    )
    release_status = _normalize_release_status(
        str(payload.get("release_status") or "").strip()
    )
    if verdict not in _ALLOWED_VERDICTS:
        raise ValueError(f"unexpected verdict: {verdict or '<empty>'}")
    if claim_role not in _ALLOWED_CLAIM_ROLES:
        raise ValueError(f"unexpected claim_role: {claim_role or '<empty>'}")
    if source_scope not in _ALLOWED_SOURCE_SCOPES:
        raise ValueError(f"unexpected source_scope: {source_scope or '<empty>'}")
    if release_status not in _ALLOWED_RELEASE_STATUS:
        raise ValueError(f"unexpected release_status: {release_status or '<empty>'}")
    reasons = [
        str(item).strip()
        for item in (payload.get("judgement_reasons") or [])
        if str(item).strip()
    ]
    if not reasons:
        raise ValueError("review provider returned empty judgement_reasons")
    return {
        "review_status": "completed",
        "verdict": verdict,
        "claim_role": claim_role,
        "source_scope": source_scope,
        "release_status": release_status,
        "needs_recall": bool(payload.get("needs_recall")),
        "rewritten_claim_text": str(payload.get("rewritten_claim_text") or "").strip(),
        "judgement_reasons": reasons,
        "quality_flags": [
            str(item).strip()
            for item in (payload.get("quality_flags") or [])
            if str(item).strip()
        ],
        "transformation_actions": [
            item for item in (payload.get("transformation_actions") or []) if item
        ],
        "provider_route": route_summary,
        "model_role": str(route_summary.get("model_role") or "L2"),
        "failure_reason": "",
    }


def _system_prompt() -> str:
    return (
        "You are an L2 review judge for authoritative medical claim release. "
        "Return exactly one JSON object and no markdown. "
        "Use exact output values. verdict must be pass revise or reject. "
        "claim_role must be one of primary_finding recommendation method_design objective hypothesis statistical_plan cited_background guideline_context speculative_implication. "
        "source_scope must be current_paper or context_only. "
        "release_status must be ready_for_final context_only or blocked_not_ready_for_final. "
        "Only current-paper authoritative factual findings with direct result semantics should be ready_for_final. "
        "Recommendations, speculative language, background risk summaries, guideline context, methods, objectives, hypotheses, statistical plans, external study summaries, and ownership-uncertain claims must not be ready_for_final. "
        "If risk_flags mention external guideline, prior literature, cited background, not current paper finding, or topic drift, you must return source_scope=context_only or release_status=blocked_not_ready_for_final; do not let exact quotes or provenance override ownership. "
        "If evidence or provenance is weak, set needs_recall=true. "
        "If the statement is recommendation-like, speculative, or only contextual/background, send it to context_only or blocked_not_ready_for_final even when evidence exists. "
        "Abstract-only or weakly evidenced statements must not be ready_for_final. "
        "Required keys: verdict, claim_role, source_scope, release_status, needs_recall, judgement_reasons, quality_flags."
    )


def _user_prompt(review_payload: dict[str, Any]) -> str:
    return json.dumps(
        {
            "task": "review_authoritative_claim_release",
            "paper_id": review_payload.get("paper", {}).get("paper_id"),
            "paper_title": review_payload.get("paper", {}).get("title"),
            "paper_genre": review_payload.get("paper_profile", {}).get("paper_genre"),
            "source_basis": review_payload.get("paper", {}).get("source_basis"),
            "paper_primary_evidence_mode": review_payload.get("paper_profile", {}).get(
                "paper_primary_evidence_mode"
            ),
            "allowed_final_claim_roles": review_payload.get("paper_profile", {}).get(
                "allowed_final_claim_roles"
            ),
            "claim_text": review_payload.get("normalized_claim", {}).get("claim_text"),
            "claim_type": review_payload.get("normalized_claim", {}).get("claim_type"),
            "direction": review_payload.get("normalized_claim", {}).get("direction"),
            "evidence_level": review_payload.get("normalized_claim", {}).get(
                "evidence_level"
            ),
            "study_design": review_payload.get("normalized_claim", {}).get(
                "study_design"
            ),
            "section_type": review_payload.get("normalized_claim", {}).get(
                "section_type"
            ),
            "provider_tier": review_payload.get("normalized_claim", {}).get(
                "provider_tier"
            ),
            "drugs": review_payload.get("normalized_claim", {}).get("drugs"),
            "outcomes": review_payload.get("normalized_claim", {}).get("outcomes"),
            "populations": review_payload.get("normalized_claim", {}).get(
                "populations"
            ),
            "heuristic_claim_role": review_payload.get("normalized_claim", {}).get(
                "heuristic_claim_role"
            ),
            "heuristic_source_scope": review_payload.get("normalized_claim", {}).get(
                "heuristic_source_scope"
            ),
            "atomic": bool(
                (review_payload.get("normalized_claim", {}).get("atomicity") or {}).get(
                    "is_atomic"
                )
            ),
            "evidence_present": bool(review_payload.get("evidence_summary")),
            "provenance_present": all(
                item.get("provenance_refs")
                for item in (review_payload.get("evidence_summary") or [])
            ),
            "exact_quote_present": all(
                str(item.get("exact_quote") or "").strip()
                for item in (review_payload.get("evidence_summary") or [])
            ),
            "cluster_recall_count": len(
                review_payload.get("cluster_recall_summary") or []
            ),
            "coverage_gap_count": len(review_payload.get("coverage_gap_summary") or []),
            "cross_source_flag_count": len(
                review_payload.get("cross_source_summary") or []
            ),
            "fused_chunk_excerpt": [
                item.get("chunk_text")
                for item in (review_payload.get("fused_chunk_context") or [])[:1]
            ],
            "table_context_count": len(review_payload.get("table_context") or []),
            "image_context_count": len(review_payload.get("image_context") or []),
            "risk_flags": [
                *(
                    review_payload.get("normalized_claim", {}).get("conflict_notes")
                    or []
                ),
                *(
                    review_payload.get("normalized_claim", {}).get("validation_notes")
                    or []
                ),
            ][:8],
        },
        ensure_ascii=False,
    )


def _normalize_verdict(value: str) -> str:
    mapping = {
        "pass": "pass",
        "supported": "pass",
        "approve": "pass",
        "approved": "pass",
        "revise": "revise",
        "revision": "revise",
        "needs_revision": "revise",
        "reject": "reject",
        "rejected": "reject",
        "block": "reject",
        "blocked": "reject",
    }
    return mapping.get(value, value)


def _normalize_claim_role(value: str) -> str:
    lowered = value.lower()
    mapping = {
        "main_outcome_claim": "primary_finding",
        "finding": "primary_finding",
        "result": "primary_finding",
        "current_paper_finding": "primary_finding",
        "recommendation": "recommendation",
        "guideline_recommendation": "recommendation",
        "methods": "method_design",
        "method": "method_design",
        "method_design": "method_design",
        "objective": "objective",
        "hypothesis": "hypothesis",
        "statistical_plan": "statistical_plan",
        "background": "cited_background",
        "cited_background": "cited_background",
        "guideline_context": "guideline_context",
        "speculative_implication": "speculative_implication",
    }
    return mapping.get(lowered, value)


def _normalize_source_scope(value: str) -> str:
    lowered = value.lower()
    mapping = {
        "current_paper": "current_paper",
        "current study": "current_paper",
        "paper_owned": "current_paper",
        "context_only": "context_only",
        "context": "context_only",
        "background": "context_only",
        "external": "context_only",
        "clinical_research": "current_paper",
    }
    return mapping.get(lowered, value)


def _normalize_release_status(value: str) -> str:
    lowered = value.lower()
    mapping = {
        "ready_for_final": "ready_for_final",
        "final": "ready_for_final",
        "acceptable": "ready_for_final",
        "context_only": "context_only",
        "context": "context_only",
        "blocked_not_ready_for_final": "blocked_not_ready_for_final",
        "blocked": "blocked_not_ready_for_final",
        "not_final": "blocked_not_ready_for_final",
    }
    return mapping.get(lowered, value)
