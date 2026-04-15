from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import uuid4


STABILITY_THRESHOLD = 0.02
MAX_PROPAGATION_ROUNDS = 12


def build_confidence_outputs(
    *,
    run_id: str,
    graph_edges: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
    final_evidences: list[dict[str, Any]],
    relations: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    evidence_by_claim: dict[str, list[dict[str, Any]]] = defaultdict(list)
    support_edge_weight_by_claim: dict[str, float] = defaultdict(float)
    support_edge_count_by_claim: dict[str, int] = defaultdict(int)
    entity_edge_count_by_claim: dict[str, int] = defaultdict(int)
    for evidence in final_evidences:
        evidence_by_claim[str(evidence.get("final_claim_id") or "")].append(evidence)
    for edge in graph_edges:
        properties = edge.get("properties") or {}
        claim_id = str(properties.get("final_claim_id") or "")
        if edge.get("edge_type") == "supports" and claim_id:
            support_edge_weight_by_claim[claim_id] += float(edge.get("weight") or 0.0)
            support_edge_count_by_claim[claim_id] += 1
        if edge.get("edge_type") == "about_entity" and claim_id:
            entity_edge_count_by_claim[claim_id] += 1
    relation_neighbors: dict[str, list[dict[str, Any]]] = defaultdict(list)
    relation_summary: dict[str, dict[str, int]] = defaultdict(
        lambda: {"AGREE": 0, "REFINE": 0, "CONTRADICT": 0}
    )
    for relation in relations:
        relation_type = str(relation.get("relation") or "")
        weight = _relation_weight(relation)
        claim_a_id = str(relation.get("claim_a_id") or "")
        claim_b_id = str(relation.get("claim_b_id") or "")
        if not claim_a_id or not claim_b_id:
            continue
        relation_neighbors[claim_a_id].append(
            {
                "neighbor_id": claim_b_id,
                "relation_id": relation.get("relation_id"),
                "relation": relation_type,
                "weight": weight,
                "question_signature": (relation.get("dimension_comparison") or {}).get(
                    "question_signature"
                ),
                "formal_boundary": (relation.get("dimension_comparison") or {}).get(
                    "formal_boundary"
                )
                or {},
            }
        )
        relation_neighbors[claim_b_id].append(
            {
                "neighbor_id": claim_a_id,
                "relation_id": relation.get("relation_id"),
                "relation": relation_type,
                "weight": weight,
                "question_signature": (relation.get("dimension_comparison") or {}).get(
                    "question_signature"
                ),
                "formal_boundary": (relation.get("dimension_comparison") or {}).get(
                    "formal_boundary"
                )
                or {},
            }
        )
        if relation_type in relation_summary[claim_a_id]:
            relation_summary[claim_a_id][relation_type] += 1
            relation_summary[claim_b_id][relation_type] += 1
    local_scores: dict[str, float] = {}
    for claim in final_claims:
        claim_id = claim["final_claim_id"]
        claim_evidences = evidence_by_claim.get(claim_id, [])
        evidence_weight = sum(_evidence_weight(item) for item in claim_evidences)
        evidence_count = len(claim_evidences)
        graph_support_weight = support_edge_weight_by_claim.get(claim_id, 0.0)
        graph_support_count = support_edge_count_by_claim.get(claim_id, 0)
        entity_links = entity_edge_count_by_claim.get(claim_id, 0)
        quality_penalty = (
            0.16 if claim.get("evidence_level") == "abstract_only" else 0.03
        )
        local_score = max(
            0.05,
            min(
                0.92,
                0.18
                + min(0.36, evidence_weight / max(1.0, evidence_count + 0.5))
                + min(0.22, graph_support_weight * 0.12)
                + min(0.08, entity_links * 0.02)
                - quality_penalty,
            ),
        )
        local_scores[claim_id] = round(local_score, 6)
    scores = dict(local_scores)
    claim_deltas: dict[str, float] = {claim_id: 0.0 for claim_id in local_scores}
    rounds_executed = 0
    converged = False
    while rounds_executed < MAX_PROPAGATION_ROUNDS:
        next_scores: dict[str, float] = {}
        round_deltas: dict[str, float] = {}
        for claim in final_claims:
            claim_id = claim["final_claim_id"]
            positive_flow = 0.0
            negative_flow = 0.0
            for neighbor in relation_neighbors.get(claim_id, []):
                neighbor_score = scores.get(
                    neighbor["neighbor_id"], local_scores[claim_id]
                )
                propagated = float(neighbor["weight"]) * neighbor_score * 0.18
                if neighbor["relation"] in {"AGREE", "REFINE"}:
                    positive_flow += propagated
                elif neighbor["relation"] == "CONTRADICT":
                    negative_flow += propagated
            next_score = max(
                0.05,
                min(
                    0.99,
                    0.72 * local_scores[claim_id]
                    + 0.28 * scores[claim_id]
                    + positive_flow
                    - negative_flow,
                ),
            )
            next_scores[claim_id] = round(next_score, 6)
            round_deltas[claim_id] = abs(next_scores[claim_id] - scores[claim_id])
        scores = next_scores
        claim_deltas = round_deltas
        rounds_executed += 1
        if all(delta < STABILITY_THRESHOLD for delta in round_deltas.values()):
            converged = True
            break
    rows: list[dict[str, Any]] = []
    for claim in final_claims:
        claim_id = claim["final_claim_id"]
        claim_evidences = evidence_by_claim.get(claim_id, [])
        positive_neighbors = [
            item
            for item in relation_neighbors.get(claim_id, [])
            if item["relation"] in {"AGREE", "REFINE"}
        ]
        negative_neighbors = [
            item
            for item in relation_neighbors.get(claim_id, [])
            if item["relation"] == "CONTRADICT"
        ]
        explanation_bits = [
            f"local={round(local_scores[claim_id], 3)} from evidence_count={len(claim_evidences)}",
            f"support_edges={support_edge_count_by_claim.get(claim_id, 0)} total_weight={round(support_edge_weight_by_claim.get(claim_id, 0.0), 3)}",
            f"entity_links={entity_edge_count_by_claim.get(claim_id, 0)}",
            "positive_relation_flow="
            f"{round(sum(float(item['weight']) for item in positive_neighbors), 3)} via "
            f"{[{'relation_id': item['relation_id'], 'weight': item['weight'], 'question_signature': item['question_signature'], 'dimensions': _weight_explanation(item['formal_boundary'])} for item in positive_neighbors[:3]]}",
            "negative_relation_flow="
            f"{round(sum(float(item['weight']) for item in negative_neighbors), 3)} via "
            f"{[{'relation_id': item['relation_id'], 'weight': item['weight'], 'question_signature': item['question_signature'], 'dimensions': _weight_explanation(item['formal_boundary'])} for item in negative_neighbors[:3]]}",
            f"propagation_rounds={rounds_executed}/{MAX_PROPAGATION_ROUNDS}",
            f"stability_delta={round(claim_deltas.get(claim_id, 0.0), 4)}",
            f"propagation_converged={converged}",
        ]
        rows.append(
            {
                "id": str(uuid4()),
                "run_id": run_id,
                "claim_id": claim_id,
                "final_claim_id": claim_id,
                "local_score": round(local_scores[claim_id], 3),
                "global_confidence": round(scores[claim_id], 3),
                "confidence_stable": claim_deltas.get(claim_id, 0.0)
                < STABILITY_THRESHOLD,
                "strength_weight": round(
                    sum(_evidence_weight(item) for item in claim_evidences), 3
                ),
                "evidence_level_coeff": 0.72
                if claim.get("evidence_level") != "abstract_only"
                else 0.3,
                "sig_flag_coeff": 0.7 if claim.get("sig_flag") == "reported" else 0.45,
                "quality_penalty": 0.16
                if claim.get("evidence_level") == "abstract_only"
                else 0.03,
                "supporting": support_edge_count_by_claim.get(claim_id, 0),
                "contradicting": relation_summary[claim_id]["CONTRADICT"],
                "cross_agree": relation_summary[claim_id]["AGREE"],
                "cross_contradict": relation_summary[claim_id]["CONTRADICT"],
                "score_explanation": "; ".join(explanation_bits),
            }
        )
    return {"confidence_scores_confidence_propagation": rows}


def _relation_weight(relation: dict[str, Any]) -> float:
    relation_type = str(relation.get("relation") or "")
    formal_boundary = (relation.get("dimension_comparison") or {}).get(
        "formal_boundary"
    ) or {}
    if formal_boundary.get("status") != "same_question":
        return 0.0
    semantic_weight = 0.35
    semantic_weight += _dimension_bonus(
        (formal_boundary.get("outcome") or {}).get("status"),
        {
            "same_outcome": 0.2,
            "entity_aligned_without_formal_outcome": 0.08,
        },
    )
    semantic_weight += _dimension_bonus(
        (formal_boundary.get("intervention") or {}).get("status"),
        {
            "same_intervention": 0.2,
            "class_generalization": 0.12,
        },
    )
    semantic_weight += _dimension_bonus(
        (formal_boundary.get("comparator") or {}).get("status"),
        {
            "same_comparator": 0.1,
            "comparator_unspecified": 0.04,
        },
    )
    semantic_weight += _dimension_bonus(
        (formal_boundary.get("population") or {}).get("status"),
        {
            "same_population": 0.06,
            "population_unspecified": 0.03,
        },
    )
    semantic_weight += _dimension_bonus(
        (formal_boundary.get("study_design") or {}).get("status"),
        {"same_study_design": 0.05},
    )
    semantic_weight += _dimension_bonus(
        (formal_boundary.get("focus") or {}).get("status"),
        {"compatible": 0.04},
    )
    semantic_weight = min(1.0, semantic_weight)
    if relation_type == "AGREE":
        return round(min(0.95, 0.2 + semantic_weight), 3)
    if relation_type == "REFINE":
        return round(min(0.8, 0.14 + semantic_weight * 0.72), 3)
    if relation_type == "CONTRADICT":
        return round(min(1.0, 0.25 + semantic_weight), 3)
    return 0.0


def _dimension_bonus(status: Any, mapping: dict[str, float]) -> float:
    return float(mapping.get(str(status or ""), 0.0))


def _weight_explanation(formal_boundary: dict[str, Any]) -> dict[str, Any]:
    return {
        "boundary_status": formal_boundary.get("status"),
        "intervention": (formal_boundary.get("intervention") or {}).get("status"),
        "outcome": (formal_boundary.get("outcome") or {}).get("status"),
        "comparator": (formal_boundary.get("comparator") or {}).get("status"),
        "population": (formal_boundary.get("population") or {}).get("status"),
        "study_design": (formal_boundary.get("study_design") or {}).get("status"),
        "refinement_axes": (formal_boundary.get("refinement_axes") or [])[:4],
    }


def _evidence_weight(evidence: dict[str, Any]) -> float:
    strength = str(evidence.get("strength") or "low")
    base = {"high": 0.42, "moderate": 0.31, "low": 0.18}.get(strength, 0.18)
    if str(evidence.get("stance") or "") == "supports":
        base += 0.08
    if evidence.get("exact_quote"):
        base += 0.06
    if evidence.get("provenance_refs"):
        base += 0.06
    return base
