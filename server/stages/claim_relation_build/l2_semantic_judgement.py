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


_RELATION_ADJUDICATION_VERSION = "v42"


def judge_claim_pair_semantics(
    *,
    provider_context: ClaimRelationBuildProviderContext,
    candidate_payload: dict[str, Any],
) -> dict[str, Any]:
    route_summary = provider_context.l2_route_summary()
    cache_identity = _relation_cache_identity(
        candidate_payload=candidate_payload,
        route_summary=route_summary,
    )
    cached = load_canonical_adjudication(
        namespace="judge_claim_pair_semantics",
        version=_RELATION_ADJUDICATION_VERSION,
        identity=cache_identity,
    )
    if cached is not None:
        return cached
    if not route_summary.get("available"):
        result = _cannot_judge_result(
            route_summary=route_summary,
            reason=route_summary.get("reason")
            or "L2 route unavailable before provider call.",
            decision_source="cannot_judge_provider_unavailable",
        )
        save_canonical_adjudication(
            namespace="judge_claim_pair_semantics",
            version=_RELATION_ADJUDICATION_VERSION,
            identity=cache_identity,
            adjudication=result,
        )
        return result
    try:
        provider_payload, provider_meta = provider_context.call_l2_json(
            system_prompt=_system_prompt(),
            user_content=_user_prompt(candidate_payload),
            expected_json_keys=(
                "same_question",
                "relation",
                "judgement_reasons",
                "uncertainty_flags",
                "refinement_axes",
            ),
            max_tokens=1000,
            retry_attempts=3,
        )
        result = _normalize_provider_payload(
            provider_payload,
            route_summary=provider_meta.get("route") or route_summary,
        )
        save_canonical_adjudication(
            namespace="judge_claim_pair_semantics",
            version=_RELATION_ADJUDICATION_VERSION,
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
        result = _cannot_judge_result(
            route_summary={
                **route_summary,
                "available": False,
                "status": "provider_failed",
                "mode": "provider_failed",
                "reason": sanitized_provider_error(exc),
                "attempted_live_route": route_summary,
            },
            decision_source="cannot_judge_after_provider_error",
            reason=sanitized_provider_error(exc),
        )
        save_canonical_adjudication(
            namespace="judge_claim_pair_semantics",
            version=_RELATION_ADJUDICATION_VERSION,
            identity=cache_identity,
            adjudication=result,
        )
        return result


def _relation_cache_identity(
    *, candidate_payload: dict[str, Any], route_summary: dict[str, Any]
) -> dict[str, Any]:
    left_claim = dict(candidate_payload.get("left_claim") or {})
    right_claim = dict(candidate_payload.get("right_claim") or {})
    left_profile = dict(candidate_payload.get("left_profile") or {})
    right_profile = dict(candidate_payload.get("right_profile") or {})
    dimension = dict(candidate_payload.get("dimension_comparison") or {})
    return {
        "provider": route_summary.get("provider") or "none",
        "model": route_summary.get("model") or "",
        "left_paper_id": left_claim.get("paper_id"),
        "right_paper_id": right_claim.get("paper_id"),
        "left_claim_text": left_claim.get("claim_text"),
        "right_claim_text": right_claim.get("claim_text"),
        "left_claim_role": left_profile.get("claim_role"),
        "right_claim_role": right_profile.get("claim_role"),
        "left_direction": left_profile.get("direction"),
        "right_direction": right_profile.get("direction"),
        "question_signature": dimension.get("question_signature"),
        "direction_pair": dimension.get("direction_pair"),
        "formal_boundary": dimension.get("formal_boundary") or {},
        "difference_reasons": dimension.get("difference_reasons") or [],
    }


def _cannot_judge_result(
    *,
    route_summary: dict[str, Any],
    reason: str,
    decision_source: str,
) -> dict[str, Any]:
    return {
        "judgement_status": "cannot_judge",
        "same_question": False,
        "relation": None,
        "contradiction_type": None,
        "judgement_reasons": [f"cannot_judge: {reason}"],
        "uncertainty_flags": ["cannot_judge", "provider_unavailable"],
        "refinement_axes": [],
        "provider_route": route_summary,
        "decision_source": decision_source,
        "model_role": "L2_structured_semantic_relation_judgement",
        "failure_reason": reason,
    }


def _normalize_provider_payload(
    payload: dict[str, Any], *, route_summary: dict[str, Any]
) -> dict[str, Any]:
    relation = str(payload.get("relation") or "").strip().upper()
    if relation not in {"AGREE", "CONTRADICT", "REFINE", "INDEPENDENT"}:
        raise ValueError(f"unexpected relation label: {relation or '<empty>'}")
    same_question = bool(payload.get("same_question"))
    if relation == "INDEPENDENT":
        same_question = False
    contradiction_type = payload.get("contradiction_type")
    if relation != "CONTRADICT":
        contradiction_type = None
    normalized = {
        "judgement_status": "completed",
        "same_question": same_question,
        "relation": relation,
        "contradiction_type": contradiction_type,
        "judgement_reasons": [
            str(item).strip()
            for item in (payload.get("judgement_reasons") or [])
            if str(item).strip()
        ],
        "uncertainty_flags": [
            str(item).strip()
            for item in (payload.get("uncertainty_flags") or [])
            if str(item).strip()
        ],
        "refinement_axes": [
            str(item).strip()
            for item in (payload.get("refinement_axes") or [])
            if str(item).strip()
        ],
        "provider_route": route_summary,
        "decision_source": "provider_l2_semantic_judgement",
        "model_role": str(route_summary.get("model_role") or "L2"),
        "failure_reason": "",
    }
    if relation == "CONTRADICT" and not normalized["contradiction_type"]:
        normalized["contradiction_type"] = "outcome_direction_conflict"
    if not normalized["judgement_reasons"]:
        raise ValueError("provider L2 returned empty judgement_reasons")
    return normalized


def _system_prompt() -> str:
    return (
        "You are the formal L2 semantic relation judge for cross-paper medical claims. "
        "Return exactly one JSON object and no markdown. "
        "You must decide whether the pair is about the same clinical question and then "
        "label relation as one of AGREE, CONTRADICT, REFINE, INDEPENDENT. "
        "Use INDEPENDENT only when the pair is truly not the same clinical question. "
        "Treat the provided formal_boundary and candidate generation signals as authoritative prior structure, not optional background. "
        "If formal_boundary.status is candidate_same_question, default to same_question=true unless the payload gives a clear intervention/outcome/comparator mismatch. "
        "Recommendation statements and result statements can still be the same question at different abstraction levels; in that case prefer REFINE, not INDEPENDENT. "
        "If same_question=true and directions are incompatible, prefer CONTRADICT. "
        "If same_question=true and the question matches but the claims differ by population, study design, comparator, abstraction level, or other conditioning details, prefer REFINE. "
        "Only use contradiction_type for CONTRADICT. "
        "Required keys: same_question, relation, contradiction_type, judgement_reasons, uncertainty_flags, refinement_axes."
    )


def _user_prompt(candidate_payload: dict[str, Any]) -> str:
    left_claim = dict(candidate_payload.get("left_claim") or {})
    right_claim = dict(candidate_payload.get("right_claim") or {})
    left_profile = dict(candidate_payload.get("left_profile") or {})
    right_profile = dict(candidate_payload.get("right_profile") or {})
    dimension = dict(candidate_payload.get("dimension_comparison") or {})
    prompt_payload = {
        "task": "judge_cross_paper_relation",
        "left_claim": {
            "final_claim_id": left_claim.get("final_claim_id"),
            "paper_id": left_claim.get("paper_id"),
            "claim_text": left_claim.get("claim_text"),
            "claim_role": left_profile.get("claim_role"),
            "direction": left_profile.get("direction"),
            "study_design": left_profile.get("study_design"),
            "evidence_level": left_profile.get("evidence_level"),
            "interventions": left_profile.get("interventions"),
            "outcomes": left_profile.get("outcomes"),
            "populations": left_profile.get("populations"),
        },
        "right_claim": {
            "final_claim_id": right_claim.get("final_claim_id"),
            "paper_id": right_claim.get("paper_id"),
            "claim_text": right_claim.get("claim_text"),
            "claim_role": right_profile.get("claim_role"),
            "direction": right_profile.get("direction"),
            "study_design": right_profile.get("study_design"),
            "evidence_level": right_profile.get("evidence_level"),
            "interventions": right_profile.get("interventions"),
            "outcomes": right_profile.get("outcomes"),
            "populations": right_profile.get("populations"),
        },
        "dimension_comparison": {
            "candidate_pair": dimension.get("candidate_pair"),
            "question_signature": dimension.get("question_signature"),
            "direction_pair": dimension.get("direction_pair"),
            "difference_reasons": dimension.get("difference_reasons"),
            "formal_boundary": dimension.get("formal_boundary"),
        },
        "rules": {
            "if_not_same_question_then_relation": "INDEPENDENT",
            "allowed_relations": ["AGREE", "CONTRADICT", "REFINE", "INDEPENDENT"],
            "authoritative_priors": [
                "Treat formal_boundary.status=candidate_same_question as a strong prior for same_question=true.",
                "Recommendation vs result phrasing can still be the same question when intervention and outcome family align; usually label REFINE instead of INDEPENDENT.",
                "If same_question=true and direction_pair contains supportive plus contradictory, prefer CONTRADICT.",
                "If same_question=true and refinement_axes or boundary notes show conditioning/context differences, prefer REFINE.",
            ],
            "allowed_contradiction_types": [
                "population_scope_conflict",
                "intervention_frame_conflict",
                "outcome_direction_conflict",
                None,
            ],
        },
    }
    return json.dumps(prompt_payload, ensure_ascii=False)
