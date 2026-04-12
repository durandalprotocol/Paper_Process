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
        relation = _relation(left, right, dimension)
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
                "model_role": "relation_driven_rule_based_cross_paper_relation_judgement",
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
    return {
        "left_family": left.get("claim_family_id"),
        "right_family": right.get("claim_family_id"),
        "left_direction": left.get("direction"),
        "right_direction": right.get("direction"),
        "left_claim_role": left.get("claim_role"),
        "right_claim_role": right.get("claim_role"),
        "shared_entities": shared_entities,
        "shared_outcomes": shared_outcomes,
        "shared_drugs": shared_drugs,
        "shared_populations": shared_populations,
        "same_family": left.get("claim_family_id") == right.get("claim_family_id"),
        "same_outcome_focus": bool(shared_outcomes or shared_drugs or shared_entities),
        "population_overlap": bool(shared_populations),
    }


def _is_candidate_pair(dimension: dict[str, Any]) -> bool:
    return bool(dimension["same_family"] or dimension["same_outcome_focus"])


def _relation(
    left: dict[str, Any], right: dict[str, Any], dimension: dict[str, Any]
) -> str:
    if left.get("direction") != right.get("direction"):
        return "CONTRADICT"
    if dimension["population_overlap"] and dimension["same_outcome_focus"]:
        return "AGREE"
    if dimension["same_family"] or dimension["same_outcome_focus"]:
        return "REFINE"
    return "INDEPENDENT"


def _contradiction_type(relation: str, dimension: dict[str, Any]) -> str | None:
    if relation != "CONTRADICT":
        return None
    if dimension["population_overlap"]:
        return "outcome_direction_conflict"
    return "population_or_scope_conflict"


def _explanation(
    left: dict[str, Any],
    right: dict[str, Any],
    relation: str,
    dimension: dict[str, Any],
) -> str:
    shared_focus_bits = []
    if dimension["shared_outcomes"]:
        shared_focus_bits.append(
            f"shared outcomes={', '.join(dimension['shared_outcomes'])}"
        )
    if dimension["shared_drugs"]:
        shared_focus_bits.append(f"shared drugs={', '.join(dimension['shared_drugs'])}")
    if dimension["shared_populations"]:
        shared_focus_bits.append(
            f"shared populations={', '.join(dimension['shared_populations'])}"
        )
    shared_focus = "; ".join(shared_focus_bits) or "shared family/topic evidence"
    if relation == "CONTRADICT":
        return (
            f"Both claims discuss {shared_focus}; however {left['paper_id']} is {left['direction']} "
            f"while {right['paper_id']} is {right['direction']}, so the pair is treated as contradiction."
        )
    if relation == "AGREE":
        return (
            f"Claims share {shared_focus} and keep the same direction ({left['direction']}), "
            "so they form an agree edge in the formal relation layer."
        )
    return (
        f"Claims remain on the same topic via {shared_focus}, but differ in role/population/detail; "
        "the pair is kept as refine rather than collapsed or treated as independent."
    )
