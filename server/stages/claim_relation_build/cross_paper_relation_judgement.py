from __future__ import annotations

import re
from collections import defaultdict
from itertools import combinations
from typing import Any
from uuid import uuid4

from server.stages.claim_relation_build.candidate_semantics import (
    apply_semantic_judgement,
    generalized_intervention_overlap,
    infer_outcomes,
)
from server.stages.claim_relation_build.l2_semantic_judgement import (
    judge_claim_pair_semantics,
)
from server.stages.claim_relation_build.provider_gateway import (
    ClaimRelationBuildProviderContext,
)


_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "in",
    "into",
    "is",
    "of",
    "on",
    "or",
    "that",
    "the",
    "their",
    "this",
    "to",
    "vs",
    "was",
    "were",
    "with",
}
_COMPARATOR_TERMS = {
    "placebo",
    "control",
    "usual care",
    "standard care",
    "glt",
    "glts",
    "oad",
    "oads",
}
_ALLOWED_RELATION_ROLES = {
    "primary_finding",
    "recommendation",
    "objective",
    "hypothesis",
}


def build_cross_paper_relations(
    *,
    run_id: str,
    graph_nodes: list[dict[str, Any]],
    graph_edges: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
    final_evidences: list[dict[str, Any]],
    provider_context: ClaimRelationBuildProviderContext,
) -> dict[str, list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    entity_refs_by_claim = _entity_refs_from_graph(graph_nodes, graph_edges)
    evidence_by_claim = _evidence_by_claim(final_evidences)
    sorted_claims = sorted(final_claims, key=lambda item: item["final_claim_id"])
    for left, right in combinations(sorted_claims, 2):
        if left["paper_id"] == right["paper_id"]:
            continue
        left_profile = _claim_profile(left, entity_refs_by_claim, evidence_by_claim)
        right_profile = _claim_profile(right, entity_refs_by_claim, evidence_by_claim)
        dimension = _dimension_comparison(
            left,
            right,
            left_profile=left_profile,
            right_profile=right_profile,
        )
        if not dimension["candidate_pair"]:
            continue
        semantic_judgement = judge_claim_pair_semantics(
            provider_context=provider_context,
            candidate_payload={
                "left_claim": left,
                "right_claim": right,
                "left_profile": left_profile,
                "right_profile": right_profile,
                "dimension_comparison": dimension,
            },
        )
        apply_semantic_judgement(dimension, semantic_judgement)
        relation = semantic_judgement["relation"]
        _apply_topic_overlay(dimension, relation)
        claim_a_id, claim_b_id = sorted(
            [left["final_claim_id"], right["final_claim_id"]]
        )
        rows.append(
            {
                "relation_id": str(uuid4()),
                "run_id": run_id,
                "claim_a_id": claim_a_id,
                "claim_b_id": claim_b_id,
                "relation": relation,
                "contradiction_type": semantic_judgement["contradiction_type"],
                "explanation": _explanation(left, right, relation, dimension),
                "dimension_comparison": dimension,
                "model_role": semantic_judgement["model_role"],
            }
        )
    return {"cross_paper_relations_cross_paper_relation_judgement": rows}


def _evidence_by_claim(
    final_evidences: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    evidence_by_claim: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for evidence in final_evidences:
        claim_id = str(evidence.get("final_claim_id") or "")
        if claim_id:
            evidence_by_claim[claim_id].append(evidence)
    return evidence_by_claim


def _entity_refs_from_graph(
    graph_nodes: list[dict[str, Any]], graph_edges: list[dict[str, Any]]
) -> dict[str, set[str]]:
    claim_node_to_ref: dict[str, str] = {}
    entity_node_to_ref: dict[str, str] = {}
    for node in graph_nodes:
        node_type = str(node.get("node_type") or "")
        if node_type == "final_claim":
            claim_node_to_ref[str(node.get("node_id") or "")] = str(
                node.get("ref_id") or ""
            )
        elif node_type == "entity":
            entity_node_to_ref[str(node.get("node_id") or "")] = str(
                node.get("ref_id") or ""
            )
    refs: dict[str, set[str]] = {}
    for edge in graph_edges:
        if edge.get("edge_type") != "about_entity":
            continue
        claim_id = claim_node_to_ref.get(str(edge.get("source_id") or ""))
        entity_id = entity_node_to_ref.get(str(edge.get("target_id") or ""))
        if claim_id and entity_id:
            refs.setdefault(claim_id, set()).add(entity_id)
    return refs


def _dimension_comparison(
    left: dict[str, Any],
    right: dict[str, Any],
    *,
    left_profile: dict[str, Any],
    right_profile: dict[str, Any],
) -> dict[str, Any]:
    triage_hints = _candidate_triage(left_profile, right_profile)
    scope = _scope_comparison(left_profile, right_profile)
    focus = _focus_comparison(left_profile, right_profile)
    intervention = _intervention_comparison(left_profile, right_profile)
    comparator = _comparator_comparison(left_profile, right_profile)
    outcome = _outcome_comparison(left_profile, right_profile)
    population = _population_comparison(left_profile, right_profile)
    study_design = _study_design_comparison(left_profile, right_profile)
    evidence_level = _evidence_level_comparison(left_profile, right_profile)
    candidate_same_question, boundary_reasons, hard_stops = _same_question_judgement(
        triage_hints=triage_hints,
        scope=scope,
        focus=focus,
        intervention=intervention,
        comparator=comparator,
        outcome=outcome,
    )
    refinement_axes = _refinement_axes(
        intervention=intervention,
        comparator=comparator,
        population=population,
        study_design=study_design,
        evidence_level=evidence_level,
    )
    question_signature = _question_signature(
        intervention=intervention,
        outcome=outcome,
        comparator=comparator,
    )
    difference_reasons = sorted(
        {
            *hard_stops,
            *refinement_axes,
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
        "left_claim_excerpt": _excerpt(left),
        "right_claim_excerpt": _excerpt(right),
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
            "refinement_axes": refinement_axes,
        },
        "semantic_judgement": {
            "question_status": "pending",
            "relation": "pending",
            "judgement_reasons": [],
            "uncertainty_flags": [],
            "provider_route": {},
            "decision_source": "pending",
        },
    }


def _claim_profile(
    claim: dict[str, Any],
    entity_refs_by_claim: dict[str, set[str]],
    evidence_by_claim: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    claim_id = str(claim.get("final_claim_id") or "")
    claim_text = str(claim.get("claim_text") or "")
    evidence_rows = evidence_by_claim.get(claim_id, [])
    exact_quotes = [
        str(row.get("exact_quote") or "").strip()
        for row in evidence_rows
        if row.get("exact_quote")
    ]
    combined_text = " ".join([claim_text, *exact_quotes]).strip()
    drugs = _normalize_terms(claim.get("drugs") or [])
    therapy_classes = _normalize_terms(claim.get("therapy_classes") or [])
    comparators = sorted(
        set(_extract_comparator_terms(combined_text))
        | {item for item in drugs if item in _COMPARATOR_TERMS}
    )
    interventions = sorted({item for item in drugs if item not in _COMPARATOR_TERMS})
    outcomes = sorted(
        {
            *_normalize_terms(claim.get("outcomes") or []),
            *infer_outcomes(combined_text),
        }
    )
    populations = _normalize_terms(claim.get("populations") or [])
    return {
        "claim_id": claim_id,
        "paper_id": str(claim.get("paper_id") or ""),
        "claim_text": claim_text,
        "claim_role": str(claim.get("claim_role") or "unknown"),
        "source_scope": str(claim.get("source_scope") or "unknown"),
        "paper_genre": str(claim.get("paper_genre") or "unknown"),
        "study_design": str(
            claim.get("study_design") or claim.get("paper_genre") or "unknown"
        ),
        "evidence_level": str(claim.get("evidence_level") or "unknown"),
        "direction": _direction_bucket(claim.get("direction")),
        "entity_refs": entity_refs_by_claim.get(claim_id, set()),
        "interventions": interventions,
        "therapy_classes": therapy_classes,
        "comparators": comparators,
        "outcomes": outcomes,
        "populations": populations,
        "terms": _claim_terms(combined_text),
        "focus": _claim_focus(claim, combined_text, outcomes),
        "support_refs": [
            {
                "final_evidence_id": str(row.get("final_evidence_id") or ""),
                "source_type": str(row.get("source_type") or ""),
                "source_id": str(row.get("source_id") or ""),
                "exact_quote": str(row.get("exact_quote") or "")[:240],
                "provenance_refs": row.get("provenance_refs") or [],
            }
            for row in evidence_rows[:2]
        ],
    }


def _candidate_triage(
    left_profile: dict[str, Any], right_profile: dict[str, Any]
) -> dict[str, Any]:
    shared_outcomes, _, _ = _overlap(
        left_profile["outcomes"], right_profile["outcomes"]
    )
    shared_interventions, _, _ = _overlap(
        left_profile["interventions"], right_profile["interventions"]
    )
    shared_classes, _, _ = _overlap(
        left_profile["therapy_classes"], right_profile["therapy_classes"]
    )
    shared_entities, _, _ = _overlap(
        left_profile["entity_refs"], right_profile["entity_refs"]
    )
    token_overlap = sorted((left_profile["terms"] & right_profile["terms"]))[:12]
    candidate_pair = bool(
        shared_outcomes
        or shared_interventions
        or (shared_classes and token_overlap)
        or shared_entities
    )
    return {
        "candidate_pair": candidate_pair,
        "shared_outcomes": shared_outcomes,
        "shared_interventions": shared_interventions,
        "shared_therapy_classes": shared_classes,
        "shared_entities": shared_entities,
        "token_overlap": token_overlap,
    }


def _scope_comparison(
    left_profile: dict[str, Any], right_profile: dict[str, Any]
) -> dict[str, Any]:
    source_scope_match = left_profile["source_scope"] == right_profile["source_scope"]
    role_match = left_profile["claim_role"] == right_profile["claim_role"]
    both_allowed = (
        left_profile["source_scope"] == "current_paper"
        and right_profile["source_scope"] == "current_paper"
        and left_profile["claim_role"] in _ALLOWED_RELATION_ROLES
        and right_profile["claim_role"] in _ALLOWED_RELATION_ROLES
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


def _focus_comparison(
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


def _intervention_comparison(
    left_profile: dict[str, Any], right_profile: dict[str, Any]
) -> dict[str, Any]:
    shared_interventions, left_only_interventions, right_only_interventions = _overlap(
        left_profile["interventions"], right_profile["interventions"]
    )
    shared_classes, left_only_classes, right_only_classes = _overlap(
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


def _comparator_comparison(
    left_profile: dict[str, Any], right_profile: dict[str, Any]
) -> dict[str, Any]:
    shared_comparators, left_only, right_only = _overlap(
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


def _outcome_comparison(
    left_profile: dict[str, Any], right_profile: dict[str, Any]
) -> dict[str, Any]:
    shared_outcomes, left_only, right_only = _overlap(
        left_profile["outcomes"], right_profile["outcomes"]
    )
    shared_entities, _, _ = _overlap(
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


def _population_comparison(
    left_profile: dict[str, Any], right_profile: dict[str, Any]
) -> dict[str, Any]:
    shared, left_only, right_only = _overlap(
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


def _study_design_comparison(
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


def _evidence_level_comparison(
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


def _same_question_judgement(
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
    if not triage_hints["candidate_pair"]:
        hard_stops.append("candidate pair triage found no formal comparison anchor")
    if scope["status"] != "compatible":
        hard_stops.extend(scope["notes"])
    if focus["status"] != "compatible":
        hard_stops.extend(focus["notes"])
    if outcome["status"] != "same_outcome":
        hard_stops.extend(outcome["notes"] or ["outcome not formally aligned"])
    if intervention["status"] in {
        "different_intervention",
        "same_class_different_drug",
        "one_side_underspecified",
    }:
        hard_stops.extend(intervention["notes"] or ["intervention boundary differs"])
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


def _refinement_axes(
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


def _direction_bucket(value: Any) -> str:
    lowered = str(value or "").lower()
    if lowered in {"positive", "supportive", "support", "supports"}:
        return "supportive"
    if lowered in {"negative", "contradictory", "contradict", "harm"}:
        return "contradictory"
    return "mixed"


def _claim_focus(claim: dict[str, Any], combined_text: str, outcomes: list[str]) -> str:
    lowered = combined_text.lower()
    if str(claim.get("claim_role") or "") == "recommendation":
        return "recommendation"
    if "adverse" in lowered or "nausea" in lowered or "vomiting" in lowered:
        return "safety"
    if "trial" in lowered and "endpoint" in lowered:
        return "design"
    if "bias" in lowered or "search strategy" in lowered or "omission" in lowered:
        return "limitation"
    if outcomes:
        return "result"
    return "general_statement"


def _question_signature(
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


def _apply_topic_overlay(dimension: dict[str, Any], relation: str) -> None:
    formal_boundary = dimension.get("formal_boundary") or {}
    intervention = formal_boundary.get("intervention") or {}
    outcome = formal_boundary.get("outcome") or {}
    comparator = formal_boundary.get("comparator") or {}
    focus_left = str((formal_boundary.get("focus") or {}).get("left_focus") or "")
    focus_right = str((formal_boundary.get("focus") or {}).get("right_focus") or "")
    focus_anchor = (
        focus_left if focus_left == focus_right and focus_left else "mixed_focus"
    )
    shared_outcome_anchor = (outcome.get("shared_outcomes") or [None])[0]
    shared_entity_anchor = (outcome.get("shared_entities") or [None])[0]
    outcome_anchor = (
        shared_outcome_anchor
        or (f"entity:{shared_entity_anchor}" if shared_entity_anchor else None)
        or "unspecified_outcome_topic"
    )
    intervention_anchor = (
        (intervention.get("shared_interventions") or [None])[0]
        or (intervention.get("shared_therapy_classes") or [None])[0]
        or "mixed_intervention_topic"
    )
    comparator_anchor = (comparator.get("shared_comparators") or [None])[
        0
    ] or "mixed_comparator_topic"
    topic_same_topic = bool(
        dimension.get("candidate_pair")
        and focus_anchor != "mixed_focus"
        and (
            outcome_anchor != "unspecified_outcome_topic"
            or intervention_anchor != "mixed_intervention_topic"
        )
    )
    topic_reasons: list[str] = []
    if topic_same_topic:
        topic_reasons.append(f"shared focus={focus_anchor}")
        if outcome_anchor != "unspecified_outcome_topic":
            topic_reasons.append(f"shared topic outcome anchor={outcome_anchor}")
        if intervention_anchor != "mixed_intervention_topic":
            topic_reasons.append(
                f"shared topic intervention anchor={intervention_anchor}"
            )
        if not dimension.get("same_question"):
            topic_reasons.append(
                "formal same-question boundary stayed closed while broader topic remained aligned"
            )
        if relation == "CONTRADICT":
            topic_reasons.append("formal contradiction inside the broader shared topic")
    topic_tension = bool(
        topic_same_topic
        and (relation == "CONTRADICT" or not dimension.get("same_question"))
    )
    dimension["topic_same_topic"] = topic_same_topic
    dimension["topic_signature"] = (
        f"focus:{focus_anchor}|outcome:{outcome_anchor}|intervention:{intervention_anchor}|comparator:{comparator_anchor}"
        if topic_same_topic
        else None
    )
    dimension["topic_reasons"] = topic_reasons
    dimension["topic_tension"] = topic_tension


def _relation(dimension: dict[str, Any]) -> str:
    if not dimension["same_question"]:
        return "INDEPENDENT"
    if _is_contradiction(dimension):
        return "CONTRADICT"
    if _is_refinement(dimension):
        return "REFINE"
    return "AGREE"


def _is_contradiction(dimension: dict[str, Any]) -> bool:
    return set(dimension["direction_pair"]) == {"contradictory", "supportive"}


def _is_refinement(dimension: dict[str, Any]) -> bool:
    return bool((dimension.get("formal_boundary") or {}).get("refinement_axes"))


def _contradiction_type(relation: str, dimension: dict[str, Any]) -> str | None:
    if relation != "CONTRADICT":
        return None
    differences = set(dimension.get("difference_reasons") or [])
    if "population scope differs" in differences:
        return "population_scope_conflict"
    if (
        "comparator frame differs" in differences
        or "intervention frame differs" in differences
    ):
        return "intervention_frame_conflict"
    return "outcome_direction_conflict"


def _explanation(
    left: dict[str, Any],
    right: dict[str, Any],
    relation: str,
    dimension: dict[str, Any],
) -> str:
    formal_boundary = dimension.get("formal_boundary") or {}
    semantic_judgement = dimension.get("semantic_judgement") or {}
    reasons = ", ".join(formal_boundary.get("reasons") or []) or "same formal question"
    semantic_reasons = (
        ", ".join(semantic_judgement.get("judgement_reasons") or [])
        or "no additional semantic reasoning"
    )
    refinement_axes = ", ".join(formal_boundary.get("refinement_axes") or []) or "none"
    if relation == "CONTRADICT":
        judgement = "make incompatible directional claims inside the same formal question boundary"
    elif relation == "REFINE":
        judgement = "stay on the same formal question but differ on important conditioning dimensions"
    else:
        judgement = "stay aligned on the same formal question with no material boundary difference"
    return (
        f"Relation {relation} because the pair followed candidate pair generation into L2 semantic relation judgment. "
        f"Question signature={dimension['question_signature']}. Boundary decision: {reasons}. "
        f"Semantic judgement: {semantic_reasons}. "
        f"Claim A ({left.get('paper_id')}, {left.get('study_design')}, direction={dimension['left_direction']}): '{dimension['left_claim_excerpt']}'. "
        f"Claim B ({right.get('paper_id')}, {right.get('study_design')}, direction={dimension['right_direction']}): '{dimension['right_claim_excerpt']}'. "
        f"They {judgement}. Refinement axes: {refinement_axes}."
    )


def _normalize_terms(values: list[Any]) -> list[str]:
    return sorted({str(item).strip().lower() for item in values if str(item).strip()})


def _extract_comparator_terms(text: str) -> list[str]:
    lowered = text.lower()
    found = [term for term in _COMPARATOR_TERMS if term in lowered]
    return sorted(set(found))


def _overlap(
    left_values: list[str] | set[str], right_values: list[str] | set[str]
) -> tuple[list[str], list[str], list[str]]:
    left = {str(item) for item in left_values if str(item).strip()}
    right = {str(item) for item in right_values if str(item).strip()}
    return sorted(left & right), sorted(left - right), sorted(right - left)


def _claim_terms(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", text.lower())
        if len(token) > 2 and token not in _STOPWORDS
    }


def _excerpt(claim: dict[str, Any], limit: int = 160) -> str:
    text = " ".join(str(claim.get("claim_text") or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."
