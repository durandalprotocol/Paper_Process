from __future__ import annotations

import json
from typing import Any

from server.stages.claim_relation_build.provider_gateway import (
    ClaimRelationBuildProviderContext,
    ProviderCallError,
    sanitized_provider_error,
)


def judge_claim_pair_semantics(
    *,
    provider_context: ClaimRelationBuildProviderContext,
    candidate_payload: dict[str, Any],
) -> dict[str, Any]:
    route_summary = provider_context.l2_route_summary()
    fallback = _fallback_semantic_judgement(candidate_payload)
    if route_summary.get("degraded"):
        return _fallback_with_trace(
            fallback,
            route_summary=route_summary,
            decision_source="structured_fallback_route_degraded",
            reason=route_summary.get("reason")
            or "L2 route degraded before provider call.",
        )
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
            retry_attempts=1,
        )
        return _normalize_provider_payload(
            provider_payload,
            route_summary=provider_meta.get("route") or route_summary,
        )
    except (
        ProviderCallError,
        ValueError,
        TypeError,
        KeyError,
        json.JSONDecodeError,
    ) as exc:
        return _fallback_with_trace(
            fallback,
            route_summary={
                **route_summary,
                "degraded": True,
                "mode": "structured-fallback",
                "reason": sanitized_provider_error(exc),
                "attempted_live_route": route_summary,
            },
            decision_source="structured_fallback_after_provider_error",
            reason=sanitized_provider_error(exc),
        )


def _fallback_semantic_judgement(candidate_payload: dict[str, Any]) -> dict[str, Any]:
    dimension = candidate_payload["dimension_comparison"]
    left_profile = candidate_payload["left_profile"]
    right_profile = candidate_payload["right_profile"]
    formal_boundary = dimension.get("formal_boundary") or {}
    focus = formal_boundary.get("focus") or {}
    intervention = formal_boundary.get("intervention") or {}
    comparator = formal_boundary.get("comparator") or {}
    outcome = formal_boundary.get("outcome") or {}
    population = formal_boundary.get("population") or {}
    study_design = formal_boundary.get("study_design") or {}
    scope = formal_boundary.get("scope") or {}
    reasons: list[str] = []
    uncertainty_flags: list[str] = []

    if not dimension.get("candidate_pair"):
        reasons.append(
            "candidate generation found no stable cross-paper comparison anchor"
        )
        return _independent_result(reasons, uncertainty_flags)

    if scope.get("status") != "compatible":
        reasons.extend(scope.get("notes") or ["scope mismatch"])
        return _independent_result(reasons, uncertainty_flags)

    outcome_comparable = outcome.get("status") in {
        "same_outcome",
        "entity_aligned_without_formal_outcome",
    }
    intervention_comparable = intervention.get("status") in {
        "same_intervention",
        "class_generalization",
        "same_class_different_drug",
        "underspecified_intervention",
    }
    focus_bridge = _focus_bridge_allowed(
        str(left_profile.get("focus") or ""),
        str(right_profile.get("focus") or ""),
    )
    comparator_compatible = comparator.get("status") != "different_comparator"

    if not outcome_comparable:
        reasons.extend(outcome.get("notes") or ["outcome boundary not aligned"])
        return _independent_result(reasons, uncertainty_flags)

    if not intervention_comparable:
        reasons.extend(
            intervention.get("notes") or ["intervention boundary not aligned"]
        )
        return _independent_result(reasons, uncertainty_flags)

    if focus.get("status") != "compatible" and not focus_bridge:
        reasons.extend(focus.get("notes") or ["claim focus differs"])
        return _independent_result(reasons, uncertainty_flags)

    if not comparator_compatible:
        reasons.extend(comparator.get("notes") or ["comparator frame differs"])
        return _independent_result(reasons, uncertainty_flags)

    if outcome.get("status") == "entity_aligned_without_formal_outcome":
        uncertainty_flags.append("outcome_inferred_from_semantic_context")
        reasons.append("semantic judge accepted entity-aligned outcome frame")
    if focus_bridge:
        reasons.append(
            "semantic judge bridged recommendation/result phrasing into one clinical question"
        )
    if intervention.get("status") == "same_class_different_drug":
        reasons.append(
            "semantic judge accepted same therapeutic class with different named drugs as comparable"
        )
    if intervention.get("status") == "class_generalization":
        reasons.append(
            "semantic judge accepted class-level versus member-drug framing inside one question"
        )

    direction_pair = set(dimension.get("direction_pair") or [])
    refinement_axes = list(formal_boundary.get("refinement_axes") or [])
    if focus_bridge:
        refinement_axes.append(
            "evidence statement and recommendation statement describe the same question at different abstraction levels"
        )
    if population.get("status") == "different_population":
        refinement_axes.extend(population.get("notes") or [])
    if study_design.get("status") == "different_study_design":
        refinement_axes.extend(study_design.get("notes") or [])

    if direction_pair == {"supportive", "contradictory"}:
        reasons.append(
            "paired claims point in incompatible directions within the accepted question boundary"
        )
        return {
            "same_question": True,
            "relation": "CONTRADICT",
            "contradiction_type": _contradiction_type(refinement_axes),
            "judgement_reasons": sorted(set(reasons)),
            "uncertainty_flags": sorted(set(uncertainty_flags)),
            "refinement_axes": sorted(set(refinement_axes)),
        }

    if refinement_axes or intervention.get("status") != "same_intervention":
        reasons.append(
            "paired claims stay on one question but differ on conditioning details"
        )
        return {
            "same_question": True,
            "relation": "REFINE",
            "contradiction_type": None,
            "judgement_reasons": sorted(set(reasons)),
            "uncertainty_flags": sorted(set(uncertainty_flags)),
            "refinement_axes": sorted(set(refinement_axes)),
        }

    reasons.append(
        "paired claims stay on the same question with aligned direction and boundary conditions"
    )
    return {
        "same_question": True,
        "relation": "AGREE",
        "contradiction_type": None,
        "judgement_reasons": sorted(set(reasons)),
        "uncertainty_flags": sorted(set(uncertainty_flags)),
        "refinement_axes": sorted(set(refinement_axes)),
    }


def _fallback_with_trace(
    fallback: dict[str, Any],
    *,
    route_summary: dict[str, Any],
    decision_source: str,
    reason: str,
) -> dict[str, Any]:
    result = dict(fallback)
    result["provider_route"] = route_summary
    result["decision_source"] = decision_source
    result["model_role"] = "L2_structured_semantic_relation_judgement"
    result["uncertainty_flags"] = sorted(
        {
            *(result.get("uncertainty_flags") or []),
            "semantic_judgement_degraded",
        }
    )
    result["judgement_reasons"] = sorted(
        {*(result.get("judgement_reasons") or []), f"fallback_reason: {reason}"}
    )
    return result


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


def _independent_result(
    reasons: list[str], uncertainty_flags: list[str]
) -> dict[str, Any]:
    return {
        "same_question": False,
        "relation": "INDEPENDENT",
        "contradiction_type": None,
        "judgement_reasons": sorted(set(reasons)),
        "uncertainty_flags": sorted(set(uncertainty_flags)),
        "refinement_axes": [],
    }


def _focus_bridge_allowed(left_focus: str, right_focus: str) -> bool:
    return {left_focus, right_focus} <= {"recommendation", "result"}


def _contradiction_type(refinement_axes: list[str]) -> str:
    if any("population" in axis for axis in refinement_axes):
        return "population_scope_conflict"
    if any("comparator" in axis or "intervention" in axis for axis in refinement_axes):
        return "intervention_frame_conflict"
    return "outcome_direction_conflict"
