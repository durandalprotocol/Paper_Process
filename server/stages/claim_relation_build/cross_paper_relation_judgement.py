from __future__ import annotations

from itertools import combinations
from typing import Any
from uuid import uuid4


def build_cross_paper_relations(
    *,
    run_id: str,
    graph_nodes: list[dict[str, Any]],
    graph_edges: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    entity_refs_by_claim = _entity_refs_from_graph(graph_nodes, graph_edges)
    sorted_claims = sorted(final_claims, key=lambda item: item["final_claim_id"])
    for left, right in combinations(sorted_claims, 2):
        if left["paper_id"] == right["paper_id"]:
            continue
        dimension = _dimension_comparison(left, right, entity_refs_by_claim)
        if not _is_candidate_pair(dimension):
            continue
        relation = _relation(dimension)
        if relation == "INDEPENDENT":
            continue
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
                "contradiction_type": _contradiction_type(relation, dimension),
                "explanation": _explanation(left, right, relation, dimension),
                "dimension_comparison": dimension,
                "model_role": "semantic_rule_based_cross_paper_relation_judgement",
            }
        )
    return {"cross_paper_relations_cross_paper_relation_judgement": rows}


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
    entity_refs_by_claim: dict[str, set[str]],
) -> dict[str, Any]:
    left_entities = entity_refs_by_claim.get(left["final_claim_id"], set())
    right_entities = entity_refs_by_claim.get(right["final_claim_id"], set())
    shared_entities = sorted(left_entities & right_entities)
    shared_outcomes = sorted(
        set(left.get("outcomes") or []) & set(right.get("outcomes") or [])
    )
    shared_drugs = sorted(set(left.get("drugs") or []) & set(right.get("drugs") or []))
    shared_populations = sorted(
        set(left.get("populations") or []) & set(right.get("populations") or [])
    )
    left_focus = _focus_signature(left)
    right_focus = _focus_signature(right)
    left_mode = _claim_mode(left)
    right_mode = _claim_mode(right)
    left_polarity = _claim_polarity(left)
    right_polarity = _claim_polarity(right)
    same_family = left.get("claim_family_id") == right.get("claim_family_id")
    same_outcome_focus = bool(
        shared_outcomes or shared_drugs or shared_entities or same_family
    )
    population_overlap = bool(shared_populations)
    role_comparable = {
        str(left.get("claim_role") or ""),
        str(right.get("claim_role") or ""),
    } <= {"primary_finding", "recommendation"}
    design_same = str(left.get("study_design") or "") == str(
        right.get("study_design") or ""
    )
    evidence_gap = str(left.get("evidence_level") or "") != str(
        right.get("evidence_level") or ""
    )
    difference_reasons: list[str] = []
    if (
        bool((left.get("populations") or []) and (right.get("populations") or []))
        and not shared_populations
    ):
        difference_reasons.append("population scope differs")
    if evidence_gap:
        difference_reasons.append("evidence level differs")
    if not design_same:
        difference_reasons.append("study design differs")
    if left_mode != right_mode:
        difference_reasons.append("claim mode differs")
    if left_polarity != right_polarity:
        difference_reasons.append("claim polarity differs")
    return {
        "left_family": left.get("claim_family_id"),
        "right_family": right.get("claim_family_id"),
        "left_claim_role": left.get("claim_role"),
        "right_claim_role": right.get("claim_role"),
        "left_focus": left_focus,
        "right_focus": right_focus,
        "left_mode": left_mode,
        "right_mode": right_mode,
        "left_polarity": left_polarity,
        "right_polarity": right_polarity,
        "shared_entities": shared_entities,
        "shared_outcomes": shared_outcomes,
        "shared_drugs": shared_drugs,
        "shared_populations": shared_populations,
        "same_family": same_family,
        "same_outcome_focus": same_outcome_focus,
        "population_overlap": population_overlap,
        "role_comparable": role_comparable,
        "design_same": design_same,
        "evidence_gap": evidence_gap,
        "topic_key": f"{left.get('claim_family_id') or 'unknown'}::{left_focus}::{shared_populations[0] if shared_populations else 'all'}",
        "difference_reasons": difference_reasons,
        "population_scope_gap": bool(
            (left.get("populations") or [])
            and (right.get("populations") or [])
            and not shared_populations
        ),
    }


def _focus_signature(claim: dict[str, Any]) -> str:
    outcomes = sorted(claim.get("outcomes") or [])
    drugs = sorted(claim.get("drugs") or [])
    if outcomes:
        return outcomes[0]
    if drugs:
        return drugs[0]
    return str(claim.get("claim_family_id") or "unknown")


def _claim_mode(claim: dict[str, Any]) -> str:
    lowered = str(claim.get("claim_text") or "").lower()
    if any(
        token in lowered
        for token in (
            "less stringent",
            "individualized",
            "personalized",
            "frail",
            "older adult",
        )
    ):
        return "individualized_target"
    if any(
        token in lowered
        for token in ("intensive", "strict", "lower hba1c", "tight control")
    ):
        return "intensive_target"
    if str(claim.get("claim_role") or "") == "recommendation":
        return "recommendation_general"
    return "finding_general"


def _claim_polarity(claim: dict[str, Any]) -> str:
    direction = str(claim.get("direction") or "mixed")
    lowered = str(claim.get("claim_text") or "").lower()
    if (
        "less stringent" in lowered
        or "individualized" in lowered
        or "personalized" in lowered
    ):
        return "adaptive"
    if any(
        token in lowered
        for token in ("no benefit", "did not reduce", "higher mortality", "harm")
    ):
        return "negative"
    if direction == "supportive":
        return "positive"
    if direction == "contradictory":
        return "negative"
    return "conditional"


def _is_candidate_pair(dimension: dict[str, Any]) -> bool:
    return bool(dimension["role_comparable"] and dimension["same_outcome_focus"])


def _relation(dimension: dict[str, Any]) -> str:
    if not dimension["role_comparable"] or not dimension["same_outcome_focus"]:
        return "INDEPENDENT"
    if _is_contradiction(dimension):
        return "CONTRADICT"
    if _is_agreement(dimension):
        return "AGREE"
    return "REFINE"


def _is_contradiction(dimension: dict[str, Any]) -> bool:
    left_mode = dimension["left_mode"]
    right_mode = dimension["right_mode"]
    left_polarity = dimension["left_polarity"]
    right_polarity = dimension["right_polarity"]
    if dimension["population_scope_gap"] and not dimension["population_overlap"]:
        return False
    if {left_mode, right_mode} == {
        "individualized_target",
        "intensive_target",
    } and dimension["same_outcome_focus"]:
        return True
    if (
        {
            left_polarity,
            right_polarity,
        }
        == {"positive", "negative"}
        and dimension["same_outcome_focus"]
        and (dimension["population_overlap"] or not dimension["shared_populations"])
    ):
        return True
    return False


def _is_agreement(dimension: dict[str, Any]) -> bool:
    return bool(
        dimension["same_outcome_focus"]
        and dimension["left_mode"] == dimension["right_mode"]
        and dimension["left_polarity"] == dimension["right_polarity"]
        and not dimension["population_scope_gap"]
    )


def _contradiction_type(relation: str, dimension: dict[str, Any]) -> str | None:
    if relation != "CONTRADICT":
        return None
    if {dimension["left_mode"], dimension["right_mode"]} == {
        "individualized_target",
        "intensive_target",
    }:
        return "target_strategy_conflict"
    if dimension["population_scope_gap"]:
        return "population_scope_conflict"
    return "outcome_direction_conflict"


def _explanation(
    left: dict[str, Any],
    right: dict[str, Any],
    relation: str,
    dimension: dict[str, Any],
) -> str:
    focus_bits = []
    if dimension["shared_outcomes"]:
        focus_bits.append(f"outcome={', '.join(dimension['shared_outcomes'])}")
    if dimension["shared_drugs"]:
        focus_bits.append(f"strategy={', '.join(dimension['shared_drugs'])}")
    if dimension["shared_populations"]:
        focus_bits.append(f"population={', '.join(dimension['shared_populations'])}")
    if not focus_bits:
        focus_bits.append(f"family={dimension['left_family']}")
    focus_text = "; ".join(focus_bits)
    left_desc = f"{left['paper_id']}[{left['claim_role']}]={dimension['left_mode']}/{dimension['left_polarity']}"
    right_desc = f"{right['paper_id']}[{right['claim_role']}]={dimension['right_mode']}/{dimension['right_polarity']}"
    if relation == "CONTRADICT":
        return (
            f"Compared on {focus_text}. {left_desc} conflicts with {right_desc}; "
            f"the pair makes incompatible statements about the same comparison focus."
        )
    if relation == "AGREE":
        return (
            f"Compared on {focus_text}. {left_desc} and {right_desc} keep the same semantic mode "
            "and polarity, so the papers agree on this question."
        )
    refinement_reasons = []
    if dimension["population_scope_gap"]:
        refinement_reasons.append("population scope differs")
    if dimension["evidence_gap"]:
        refinement_reasons.append("evidence level differs")
    if not dimension["design_same"]:
        refinement_reasons.append("study design differs")
    reason_text = (
        ", ".join(refinement_reasons)
        or "the claims address the same focus with different detail or framing"
    )
    return (
        f"Compared on {focus_text}. {left_desc} versus {right_desc}; {reason_text}, "
        "so the pair is treated as refine rather than contradiction."
    )
