from __future__ import annotations

from typing import Any

from server.stages.claim_relation_build.provider_gateway import (
    ClaimRelationBuildProviderContext,
)


def judge_claim_pair_semantics(
    *,
    provider_context: ClaimRelationBuildProviderContext,
    candidate_payload: dict[str, Any],
) -> dict[str, Any]:
    route_summary = provider_context.l2_route_summary()
    fallback = _fallback_semantic_judgement(candidate_payload)
    fallback["provider_route"] = route_summary
    fallback["decision_source"] = (
        "structured_fallback"
        if route_summary.get("degraded")
        else "provider_l2_not_implemented"
    )
    fallback["model_role"] = (
        "L2_structured_semantic_relation_judgement"
        if route_summary.get("degraded")
        else str(route_summary.get("model_role") or "L2")
    )
    return fallback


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
