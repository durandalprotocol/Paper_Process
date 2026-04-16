from __future__ import annotations

from typing import Any

from server.stages.claim_relation_build.candidate_semantics import (
    generalized_intervention_overlap,
)
from server.stages.claim_relation_build.candidate_triage import (
    ALLOWED_RELATION_ROLES,
    excerpt,
    overlap,
)


def dimension_comparison(
    left: dict[str, Any],
    right: dict[str, Any],
    *,
    left_profile: dict[str, Any],
    right_profile: dict[str, Any],
) -> dict[str, Any]:
    triage_hints = candidate_triage(left_profile, right_profile)
    scope = scope_comparison(left_profile, right_profile)
    focus = focus_comparison(left_profile, right_profile)
    intervention = intervention_comparison(left_profile, right_profile)
    comparator = comparator_comparison(left_profile, right_profile)
    outcome = outcome_comparison(left_profile, right_profile)
    population = population_comparison(left_profile, right_profile)
    study_design = study_design_comparison(left_profile, right_profile)
    evidence_level = evidence_level_comparison(left_profile, right_profile)
    candidate_same_question, boundary_reasons, hard_stops = same_question_judgement(
        triage_hints=triage_hints,
        scope=scope,
        focus=focus,
        intervention=intervention,
        comparator=comparator,
        outcome=outcome,
    )
    refinement_axis_list = refinement_axes(
        intervention=intervention,
        comparator=comparator,
        population=population,
        study_design=study_design,
        evidence_level=evidence_level,
    )
    question_signature = build_question_signature(
        intervention=intervention,
        outcome=outcome,
        comparator=comparator,
    )
    difference_reasons = sorted(
        {
            *hard_stops,
            *refinement_axis_list,
            *study_design.get("notes", []),
            *population.get("notes", []),
        }
    )
    return {
        "candidate_pair": triage_hints["candidate_pair"],
        "same_question": candidate_same_question,
        "question_signature": question_signature,
        "difference_reasons": difference_reasons,
        "left_direction": left_profile["direction"],
        "right_direction": right_profile["direction"],
        "direction_pair": sorted(
            {left_profile["direction"], right_profile["direction"]}
        ),
        "left_claim_role": left_profile["claim_role"],
        "right_claim_role": right_profile["claim_role"],
        "left_study_design": left_profile["study_design"],
        "right_study_design": right_profile["study_design"],
        "left_evidence_level": left_profile["evidence_level"],
        "right_evidence_level": right_profile["evidence_level"],
        "left_claim_excerpt": excerpt(left),
        "right_claim_excerpt": excerpt(right),
        "left_support_refs": left_profile["support_refs"],
        "right_support_refs": right_profile["support_refs"],
        "triage_hints": triage_hints,
        "formal_boundary": {
            "status": "candidate_same_question"
            if candidate_same_question
            else "candidate_boundary_mismatch",
            "reasons": boundary_reasons,
            "hard_stops": hard_stops,
            "scope": scope,
            "focus": focus,
            "intervention": intervention,
            "comparator": comparator,
            "outcome": outcome,
            "population": population,
            "study_design": study_design,
            "evidence_level": evidence_level,
            "refinement_axes": refinement_axis_list,
        },
        "semantic_judgement": {
            "question_status": "pending",
            "relation": "pending",
            "judgement_reasons": [],
            "uncertainty_flags": [],
            "provider_route": {},
            "decision_source": "pending",
            "failure_reason": "",
        },
    }


def candidate_triage(
    left_profile: dict[str, Any], right_profile: dict[str, Any]
) -> dict[str, Any]:
    shared_outcomes, _, _ = overlap(left_profile["outcomes"], right_profile["outcomes"])
    shared_interventions, _, _ = overlap(
        left_profile["interventions"], right_profile["interventions"]
    )
    shared_classes, _, _ = overlap(
        left_profile["therapy_classes"], right_profile["therapy_classes"]
    )
    shared_entities, _, _ = overlap(
        left_profile["entity_refs"], right_profile["entity_refs"]
    )
    token_overlap = sorted((left_profile["terms"] & right_profile["terms"]))[:12]
    candidate_pair = bool(
        shared_outcomes
        or shared_interventions
        or (shared_classes and token_overlap)
        or shared_entities
        or (shared_outcomes and token_overlap)
        or (shared_interventions and token_overlap)
        or len(token_overlap) >= 4
    )
    return {
        "candidate_pair": candidate_pair,
        "shared_outcomes": shared_outcomes,
        "shared_interventions": shared_interventions,
        "shared_therapy_classes": shared_classes,
        "shared_entities": shared_entities,
        "token_overlap": token_overlap,
        "lexical_anchor": len(token_overlap) >= 4,
    }


def scope_comparison(
    left_profile: dict[str, Any], right_profile: dict[str, Any]
) -> dict[str, Any]:
    source_scope_match = left_profile["source_scope"] == right_profile["source_scope"]
    role_match = left_profile["claim_role"] == right_profile["claim_role"]
    both_allowed = (
        left_profile["source_scope"] == "current_paper"
        and right_profile["source_scope"] == "current_paper"
        and left_profile["claim_role"] in ALLOWED_RELATION_ROLES
        and right_profile["claim_role"] in ALLOWED_RELATION_ROLES
    )
    status = (
        "compatible"
        if source_scope_match and role_match and both_allowed
        else "mismatch"
    )
    notes: list[str] = []
    if not source_scope_match:
        notes.append("source scope differs")
    if not role_match:
        notes.append("claim role differs")
    if not both_allowed:
        notes.append(
            "claim role/source scope not eligible for authoritative relation set"
        )
    return {
        "status": status,
        "left": {
            "claim_role": left_profile["claim_role"],
            "source_scope": left_profile["source_scope"],
            "paper_genre": left_profile["paper_genre"],
        },
        "right": {
            "claim_role": right_profile["claim_role"],
            "source_scope": right_profile["source_scope"],
            "paper_genre": right_profile["paper_genre"],
        },
        "notes": notes,
    }


def focus_comparison(
    left_profile: dict[str, Any], right_profile: dict[str, Any]
) -> dict[str, Any]:
    status = (
        "compatible" if left_profile["focus"] == right_profile["focus"] else "mismatch"
    )
    notes = []
    if status != "compatible":
        notes.append("claim focus differs")
    return {
        "status": status,
        "left_focus": left_profile["focus"],
        "right_focus": right_profile["focus"],
        "notes": notes,
    }


def intervention_comparison(
    left_profile: dict[str, Any], right_profile: dict[str, Any]
) -> dict[str, Any]:
    shared_interventions, left_only_interventions, right_only_interventions = overlap(
        left_profile["interventions"], right_profile["interventions"]
    )
    shared_classes, left_only_classes, right_only_classes = overlap(
        left_profile["therapy_classes"], right_profile["therapy_classes"]
    )
    if shared_interventions:
        status = "same_intervention"
    elif shared_classes and (
        not left_profile["interventions"] or not right_profile["interventions"]
    ):
        status = "class_generalization"
    elif shared_classes:
        status = "same_class_different_drug"
    elif generalized_intervention_overlap(
        left_profile["interventions"], right_profile["interventions"]
    ):
        status = "class_generalization"
    elif not left_profile["interventions"] and not right_profile["interventions"]:
        status = "underspecified_intervention"
    elif not left_profile["interventions"] or not right_profile["interventions"]:
        status = "one_side_underspecified"
    else:
        status = "different_intervention"
    notes: list[str] = []
    if status == "same_class_different_drug":
        notes.append("shared therapy class without shared intervention")
    if status == "one_side_underspecified":
        notes.append("one claim lacks explicit intervention")
    if status == "different_intervention":
        notes.append("intervention frame differs")
    return {
        "status": status,
        "shared_interventions": shared_interventions,
        "left_only_interventions": left_only_interventions,
        "right_only_interventions": right_only_interventions,
        "shared_therapy_classes": shared_classes,
        "left_only_therapy_classes": left_only_classes,
        "right_only_therapy_classes": right_only_classes,
        "notes": notes,
    }


def comparator_comparison(
    left_profile: dict[str, Any], right_profile: dict[str, Any]
) -> dict[str, Any]:
    shared_comparators, left_only, right_only = overlap(
        left_profile["comparators"], right_profile["comparators"]
    )
    if shared_comparators:
        status = "same_comparator"
    elif left_profile["comparators"] and right_profile["comparators"]:
        status = "different_comparator"
    else:
        status = "comparator_unspecified"
    notes: list[str] = []
    if status == "different_comparator":
        notes.append("comparator frame differs")
    return {
        "status": status,
        "shared_comparators": shared_comparators,
        "left_only_comparators": left_only,
        "right_only_comparators": right_only,
        "notes": notes,
    }


def outcome_comparison(
    left_profile: dict[str, Any], right_profile: dict[str, Any]
) -> dict[str, Any]:
    shared_outcomes, left_only, right_only = overlap(
        left_profile["outcomes"], right_profile["outcomes"]
    )
    shared_entities, _, _ = overlap(
        left_profile["entity_refs"], right_profile["entity_refs"]
    )
    if shared_outcomes:
        status = "same_outcome"
    elif shared_entities:
        status = "entity_aligned_without_formal_outcome"
    else:
        status = "different_outcome"
    notes: list[str] = []
    if status == "different_outcome":
        notes.append("outcome differs")
    return {
        "status": status,
        "shared_outcomes": shared_outcomes,
        "left_only_outcomes": left_only,
        "right_only_outcomes": right_only,
        "shared_entities": shared_entities,
        "notes": notes,
    }


def population_comparison(
    left_profile: dict[str, Any], right_profile: dict[str, Any]
) -> dict[str, Any]:
    shared, left_only, right_only = overlap(
        left_profile["populations"], right_profile["populations"]
    )
    if shared:
        status = "same_population"
    elif left_profile["populations"] and right_profile["populations"]:
        status = "different_population"
    else:
        status = "population_unspecified"
    notes: list[str] = []
    if status == "different_population":
        notes.append("population scope differs")
    return {
        "status": status,
        "shared_populations": shared,
        "left_only_populations": left_only,
        "right_only_populations": right_only,
        "notes": notes,
    }


def study_design_comparison(
    left_profile: dict[str, Any], right_profile: dict[str, Any]
) -> dict[str, Any]:
    status = (
        "same_study_design"
        if left_profile["study_design"] == right_profile["study_design"]
        else "different_study_design"
    )
    notes: list[str] = []
    if status == "different_study_design":
        notes.append("study design differs")
    return {
        "status": status,
        "left_study_design": left_profile["study_design"],
        "right_study_design": right_profile["study_design"],
        "notes": notes,
    }


def evidence_level_comparison(
    left_profile: dict[str, Any], right_profile: dict[str, Any]
) -> dict[str, Any]:
    status = (
        "same_evidence_level"
        if left_profile["evidence_level"] == right_profile["evidence_level"]
        else "different_evidence_level"
    )
    notes: list[str] = []
    if status == "different_evidence_level":
        notes.append("evidence level differs")
    return {
        "status": status,
        "left_evidence_level": left_profile["evidence_level"],
        "right_evidence_level": right_profile["evidence_level"],
        "notes": notes,
    }


def same_question_judgement(
    *,
    triage_hints: dict[str, Any],
    scope: dict[str, Any],
    focus: dict[str, Any],
    intervention: dict[str, Any],
    comparator: dict[str, Any],
    outcome: dict[str, Any],
) -> tuple[bool, list[str], list[str]]:
    boundary_reasons: list[str] = []
    hard_stops: list[str] = []
    lexical_anchor = bool(triage_hints.get("lexical_anchor"))
    if not triage_hints["candidate_pair"]:
        hard_stops.append("candidate pair triage found no formal comparison anchor")
    if scope["status"] != "compatible":
        hard_stops.extend(scope["notes"])
    if focus["status"] != "compatible":
        hard_stops.extend(focus["notes"])
    if outcome["status"] != "same_outcome" and not lexical_anchor:
        hard_stops.extend(outcome["notes"] or ["outcome not formally aligned"])
    elif outcome["status"] != "same_outcome":
        boundary_reasons.append(
            "shared lexical anchor keeps the pair inside one comparison question despite sparse formal outcome slots"
        )
    if intervention["status"] in {
        "different_intervention",
        "same_class_different_drug",
    }:
        hard_stops.extend(intervention["notes"] or ["intervention boundary differs"])
    elif intervention["status"] == "one_side_underspecified":
        boundary_reasons.extend(
            intervention["notes"] or ["one side leaves intervention partially implicit"]
        )
    if comparator["status"] == "different_comparator":
        boundary_reasons.extend(comparator["notes"])
    if not hard_stops:
        boundary_reasons.append(
            "claim pair stays inside the same formal question boundary"
        )
        if intervention["status"] == "class_generalization":
            boundary_reasons.append(
                "one side is class-level while the other is a member claim inside the same outcome frame"
            )
        if comparator["status"] == "same_comparator":
            boundary_reasons.append("claims share the same comparator frame")
        elif comparator["status"] == "comparator_unspecified":
            boundary_reasons.append(
                "comparator is not explicit enough to narrow the question further"
            )
        return True, boundary_reasons, []
    return False, boundary_reasons, sorted(set(hard_stops))


def refinement_axes(
    *,
    intervention: dict[str, Any],
    comparator: dict[str, Any],
    population: dict[str, Any],
    study_design: dict[str, Any],
    evidence_level: dict[str, Any],
) -> list[str]:
    axes: list[str] = []
    if intervention["status"] == "class_generalization":
        axes.append("one claim is class-level while the other is intervention-specific")
    if comparator["status"] in {"different_comparator", "comparator_unspecified"}:
        axes.extend(comparator["notes"] or ["comparator frame is partially specified"])
    axes.extend(population["notes"])
    axes.extend(study_design["notes"])
    axes.extend(evidence_level["notes"])
    return sorted(set(axes))


def build_question_signature(
    *,
    intervention: dict[str, Any],
    outcome: dict[str, Any],
    comparator: dict[str, Any],
) -> str:
    outcome_anchor = (outcome.get("shared_outcomes") or ["unspecified_outcome"])[0]
    if intervention.get("shared_interventions"):
        intervention_anchor = intervention["shared_interventions"][0]
    elif (
        intervention.get("shared_therapy_classes")
        and intervention.get("status") == "class_generalization"
    ):
        intervention_anchor = intervention["shared_therapy_classes"][0]
    else:
        intervention_anchor = "different_intervention_boundary"
    comparator_anchor = (
        comparator.get("shared_comparators") or ["unspecified_comparator"]
    )[0]
    return f"outcome:{outcome_anchor}|intervention:{intervention_anchor}|comparator:{comparator_anchor}"
