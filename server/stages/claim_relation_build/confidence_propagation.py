from __future__ import annotations

from collections import defaultdict
from math import comb
from typing import Any
from uuid import uuid4


STABILITY_THRESHOLD = 0.02
MAX_PROPAGATION_ROUNDS = 12
MAX_GLOBAL_CONFIDENCE = 0.97
POSITIVE_PROPAGATION_CAP = 0.18
NEGATIVE_PROPAGATION_CAP = 0.24
ROBUSTNESS_PERTURBATION_PCT = 0.05


def build_confidence_outputs(
    *,
    run_id: str,
    graph_nodes: list[dict[str, Any]],
    graph_edges: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
    final_evidences: list[dict[str, Any]],
    relations: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    node_by_id = {str(node.get("node_id") or ""): node for node in graph_nodes}
    claim_node_by_claim_id = {
        str(node.get("ref_id") or ""): node
        for node in graph_nodes
        if str(node.get("node_type") or "") == "final_claim"
    }
    paper_node_ids = {
        str(node.get("ref_id") or "")
        for node in graph_nodes
        if str(node.get("node_type") or "") == "paper"
    }
    evidence_by_claim: dict[str, list[dict[str, Any]]] = defaultdict(list)
    evidence_weight_by_claim: dict[str, float] = defaultdict(float)
    support_edge_weight_by_claim: dict[str, float] = defaultdict(float)
    support_edge_count_by_claim: dict[str, int] = defaultdict(int)
    entity_edge_count_by_claim: dict[str, int] = defaultdict(int)
    for evidence in final_evidences:
        claim_id = str(evidence.get("final_claim_id") or "")
        evidence_by_claim[claim_id].append(evidence)
        evidence_weight_by_claim[claim_id] += _evidence_weight(evidence)
    for edge in graph_edges:
        source_node = node_by_id.get(str(edge.get("source_id") or ""), {})
        target_node = node_by_id.get(str(edge.get("target_id") or ""), {})
        properties = edge.get("properties") or {}
        claim_id = str(properties.get("final_claim_id") or "")
        if (
            edge.get("edge_type") == "supports"
            and claim_id
            and str(source_node.get("node_type") or "") == "final_evidence"
            and str(target_node.get("node_type") or "") == "final_claim"
        ):
            support_edge_weight_by_claim[claim_id] += float(edge.get("weight") or 0.0)
            support_edge_count_by_claim[claim_id] += 1
        if (
            edge.get("edge_type") == "about_entity"
            and claim_id
            and str(source_node.get("node_type") or "") == "final_claim"
            and str(target_node.get("node_type") or "") == "entity"
        ):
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
    evidence_factor_by_claim: dict[str, float] = {}
    evidence_count_by_claim: dict[str, int] = {}
    claim_ids = list(dict.fromkeys(claim["final_claim_id"] for claim in final_claims))
    for claim in final_claims:
        claim_id = claim["final_claim_id"]
        claim_evidences = evidence_by_claim.get(claim_id, [])
        evidence_weight = evidence_weight_by_claim.get(claim_id, 0.0)
        evidence_count = len(claim_evidences)
        evidence_count_by_claim[claim_id] = evidence_count
        evidence_factor_by_claim[claim_id] = _relation_evidence_factor(
            evidence_count=evidence_count,
            evidence_weight=evidence_weight,
        )
        claim_node = claim_node_by_claim_id.get(claim_id, {})
        claim_node_properties = claim_node.get("properties") or {}
        paper_id = str(
            claim.get("paper_id") or claim_node_properties.get("paper_id") or ""
        )
        graph_contract_ready = bool(claim_node) and paper_id in paper_node_ids
        graph_contract_bonus = 0.03 if graph_contract_ready else -0.04
        graph_support_weight = support_edge_weight_by_claim.get(claim_id, 0.0)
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
                + graph_contract_bonus
                - quality_penalty,
            ),
        )
        local_scores[claim_id] = round(local_score, 6)

    scores = dict(local_scores)
    claim_deltas: dict[str, float] = {claim_id: 0.0 for claim_id in local_scores}
    iteration_rankings: list[list[str]] = [_rank_claim_ids(scores, claim_ids)]
    robustness_rows: list[dict[str, Any]] = []
    rounds_executed = 0
    converged = False
    while rounds_executed < MAX_PROPAGATION_ROUNDS:
        next_scores: dict[str, float] = {}
        round_deltas: dict[str, float] = {}
        for claim in final_claims:
            claim_id = claim["final_claim_id"]
            positive_neighbors = [
                neighbor
                for neighbor in relation_neighbors.get(claim_id, [])
                if neighbor["relation"] in {"AGREE", "REFINE"}
            ]
            negative_neighbors = [
                neighbor
                for neighbor in relation_neighbors.get(claim_id, [])
                if neighbor["relation"] == "CONTRADICT"
            ]
            positive_signal, _ = _neighbor_signal(
                neighbors=positive_neighbors,
                scores=scores,
                fallback_score=local_scores[claim_id],
            )
            negative_signal, _ = _neighbor_signal(
                neighbors=negative_neighbors,
                scores=scores,
                fallback_score=local_scores[claim_id],
            )
            next_score = _bounded_propagated_score(
                claim_id=claim_id,
                local_score=local_scores[claim_id],
                current_score=scores[claim_id],
                evidence_count=evidence_count_by_claim.get(claim_id, 0),
                evidence_weight=evidence_weight_by_claim.get(claim_id, 0.0),
                evidence_factor=evidence_factor_by_claim.get(claim_id, 0.35),
                positive_neighbors=positive_neighbors,
                negative_neighbors=negative_neighbors,
                positive_signal=positive_signal,
                negative_signal=negative_signal,
            )
            next_scores[claim_id] = round(next_score, 6)
            round_deltas[claim_id] = abs(next_scores[claim_id] - scores[claim_id])
        scores = next_scores
        claim_deltas = round_deltas
        rounds_executed += 1
        current_ranking = _rank_claim_ids(scores, claim_ids)
        previous_ranking = iteration_rankings[-1]
        round_is_stable = all(
            delta < STABILITY_THRESHOLD for delta in round_deltas.values()
        )
        robustness_rows.append(
            {
                "id": str(uuid4()),
                "run_id": run_id,
                "iteration": rounds_executed,
                "perturbation_pct": 0.0,
                "kendall_tau": round(
                    _kendall_tau(previous_ranking, current_ranking),
                    6,
                ),
                "is_stable": round_is_stable,
                "rank_changes": _rank_changes(previous_ranking, current_ranking),
            }
        )
        iteration_rankings.append(current_ranking)
        if round_is_stable:
            converged = True
            break

    perturbed_scores = _compute_perturbed_scores(
        claim_ids=claim_ids,
        local_scores=local_scores,
        final_scores=scores,
        relation_neighbors=relation_neighbors,
        evidence_count_by_claim=evidence_count_by_claim,
        evidence_weight_by_claim=evidence_weight_by_claim,
        evidence_factor_by_claim=evidence_factor_by_claim,
    )
    final_ranking = iteration_rankings[-1]
    perturbed_ranking = _rank_claim_ids(perturbed_scores, claim_ids)
    robustness_rows.append(
        {
            "id": str(uuid4()),
            "run_id": run_id,
            "iteration": rounds_executed,
            "perturbation_pct": ROBUSTNESS_PERTURBATION_PCT,
            "kendall_tau": round(_kendall_tau(final_ranking, perturbed_ranking), 6),
            "is_stable": _max_score_delta(scores, perturbed_scores)
            < STABILITY_THRESHOLD,
            "rank_changes": _rank_changes(final_ranking, perturbed_ranking),
        }
    )

    rows: list[dict[str, Any]] = []
    for claim in final_claims:
        claim_id = claim["final_claim_id"]
        claim_evidences = evidence_by_claim.get(claim_id, [])
        evidence_weight = evidence_weight_by_claim.get(claim_id, 0.0)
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
        positive_signal, positive_weight_sum = _neighbor_signal(
            neighbors=positive_neighbors,
            scores=scores,
            fallback_score=local_scores[claim_id],
        )
        negative_signal, negative_weight_sum = _neighbor_signal(
            neighbors=negative_neighbors,
            scores=scores,
            fallback_score=local_scores[claim_id],
        )
        evidence_factor = evidence_factor_by_claim.get(claim_id, 0.35)
        claim_node = claim_node_by_claim_id.get(claim_id, {})
        claim_node_properties = claim_node.get("properties") or {}
        graph_contract_ready = (
            bool(claim_node)
            and str(
                claim_node_properties.get("paper_id") or claim.get("paper_id") or ""
            )
            in paper_node_ids
        )
        relation_reach = _relation_reach(
            positive_count=len(positive_neighbors),
            negative_count=len(negative_neighbors),
        )
        evidence_cap = _evidence_aware_confidence_cap(
            evidence_count=len(claim_evidences),
            evidence_weight=evidence_weight,
            positive_neighbor_count=len(positive_neighbors),
            negative_neighbor_count=len(negative_neighbors),
        )
        positive_gain = _positive_gain(
            local_score=local_scores[claim_id],
            positive_signal=positive_signal,
            positive_neighbors=positive_neighbors,
            evidence_factor=evidence_factor,
        )
        contradiction_penalty = _contradiction_penalty(
            negative_signal=negative_signal,
            negative_neighbors=negative_neighbors,
            local_score=local_scores[claim_id],
            evidence_factor=evidence_factor,
        )
        explanation_bits = [
            f"local={round(local_scores[claim_id], 3)} from evidence_count={len(claim_evidences)} evidence_weight={round(evidence_weight, 3)} relation_evidence_factor={round(evidence_factor, 3)}",
            f"support_edges={support_edge_count_by_claim.get(claim_id, 0)} total_weight={round(support_edge_weight_by_claim.get(claim_id, 0.0), 3)}",
            f"entity_links={entity_edge_count_by_claim.get(claim_id, 0)}",
            "graph_nodes="
            f"claim_node_present={bool(claim_node)} paper_node_present={graph_contract_ready} "
            f"claim_role={claim_node_properties.get('claim_role')} study_design={claim_node_properties.get('study_design')}",
            "positive_relation_flow="
            f"raw_weight={round(sum(float(item['weight']) for item in positive_neighbors), 3)} normalized_signal={round(positive_signal, 3)} normalized_weight={round(positive_weight_sum, 3)} via "
            f"{[{'relation_id': item['relation_id'], 'weight': item['weight'], 'question_signature': item['question_signature'], 'dimensions': _weight_explanation(item['formal_boundary'])} for item in positive_neighbors[:3]]}",
            "negative_relation_flow="
            f"raw_weight={round(sum(float(item['weight']) for item in negative_neighbors), 3)} normalized_signal={round(negative_signal, 3)} normalized_weight={round(negative_weight_sum, 3)} via "
            f"{[{'relation_id': item['relation_id'], 'weight': item['weight'], 'question_signature': item['question_signature'], 'dimensions': _weight_explanation(item['formal_boundary'])} for item in negative_neighbors[:3]]}",
            f"relation_reach={round(relation_reach, 3)} max_positive_cap={round(POSITIVE_PROPAGATION_CAP * evidence_factor, 3)} contradiction_penalty_cap={NEGATIVE_PROPAGATION_CAP} evidence_cap={round(evidence_cap, 3)}",
            f"positive_gain={round(positive_gain, 4)} contradiction_penalty={round(contradiction_penalty, 4)}",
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
                "strength_weight": round(evidence_weight, 3),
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
    return {
        "confidence_scores_confidence_propagation": rows,
        "robustness_checks": robustness_rows,
    }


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


def _relation_evidence_factor(*, evidence_count: int, evidence_weight: float) -> float:
    count_factor = min(1.0, evidence_count / 3.0)
    weight_factor = min(1.0, evidence_weight / 0.9)
    return max(0.35, min(1.0, 0.25 + 0.45 * count_factor + 0.3 * weight_factor))


def _bounded_propagated_score(
    *,
    claim_id: str,
    local_score: float,
    current_score: float,
    evidence_count: int,
    evidence_weight: float,
    evidence_factor: float,
    positive_neighbors: list[dict[str, Any]],
    negative_neighbors: list[dict[str, Any]],
    positive_signal: float,
    negative_signal: float,
) -> float:
    del claim_id
    evidence_cap = _evidence_aware_confidence_cap(
        evidence_count=evidence_count,
        evidence_weight=evidence_weight,
        positive_neighbor_count=len(positive_neighbors),
        negative_neighbor_count=len(negative_neighbors),
    )
    positive_gain = _positive_gain(
        local_score=local_score,
        positive_signal=positive_signal,
        positive_neighbors=positive_neighbors,
        evidence_factor=evidence_factor,
    )
    contradiction_penalty = _contradiction_penalty(
        negative_signal=negative_signal,
        negative_neighbors=negative_neighbors,
        local_score=local_score,
        evidence_factor=evidence_factor,
    )
    propagated_score = (
        0.82 * local_score
        + 0.18 * current_score
        + positive_gain
        - contradiction_penalty
    )
    return max(0.05, min(evidence_cap, propagated_score))


def _evidence_aware_confidence_cap(
    *,
    evidence_count: int,
    evidence_weight: float,
    positive_neighbor_count: int,
    negative_neighbor_count: int,
) -> float:
    count_term = min(0.18, evidence_count * 0.06)
    weight_term = min(0.08, evidence_weight * 0.08)
    positive_term = min(0.04, positive_neighbor_count * 0.01)
    contradiction_term = min(0.18, negative_neighbor_count * 0.05)
    return max(
        0.62,
        min(
            MAX_GLOBAL_CONFIDENCE,
            0.68 + count_term + weight_term + positive_term - contradiction_term,
        ),
    )


def _positive_gain(
    *,
    local_score: float,
    positive_signal: float,
    positive_neighbors: list[dict[str, Any]],
    evidence_factor: float,
) -> float:
    if not positive_neighbors:
        return 0.0
    positive_weight_density = min(
        1.0,
        sum(float(neighbor["weight"]) for neighbor in positive_neighbors)
        / max(1, len(positive_neighbors)),
    )
    relation_reach = _relation_reach(
        positive_count=len(positive_neighbors),
        negative_count=0,
    )
    return min(
        POSITIVE_PROPAGATION_CAP * evidence_factor,
        max(0.0, positive_signal - local_score)
        * (0.12 + 0.08 * evidence_factor)
        * positive_weight_density
        * max(0.35, relation_reach),
    )


def _neighbor_signal(
    *,
    neighbors: list[dict[str, Any]],
    scores: dict[str, float],
    fallback_score: float,
    relation_scale: float = 1.0,
) -> tuple[float, float]:
    if not neighbors:
        return 0.0, 0.0
    weighted_score_sum = 0.0
    weight_sum = 0.0
    for neighbor in neighbors:
        scaled_weight = float(neighbor["weight"]) * relation_scale
        weight_sum += scaled_weight
        weighted_score_sum += scaled_weight * scores.get(
            neighbor["neighbor_id"], fallback_score
        )
    if weight_sum <= 0.0:
        return 0.0, 0.0
    return weighted_score_sum / weight_sum, weight_sum / max(1, len(neighbors))


def _relation_reach(*, positive_count: int, negative_count: int) -> float:
    return min(1.0, (positive_count + negative_count) / 4.0)


def _contradiction_penalty(
    *,
    negative_signal: float,
    negative_neighbors: list[dict[str, Any]],
    local_score: float,
    evidence_factor: float,
) -> float:
    negative_neighbor_count = len(negative_neighbors)
    if negative_neighbor_count <= 0:
        return 0.0
    contradiction_factor = min(1.0, negative_neighbor_count / 3.0)
    contradiction_weight_density = min(
        1.0,
        sum(float(neighbor["weight"]) for neighbor in negative_neighbors)
        / max(1, negative_neighbor_count),
    )
    return min(
        NEGATIVE_PROPAGATION_CAP,
        (
            negative_signal * (0.12 + 0.12 * contradiction_factor)
            + local_score * (0.06 + 0.04 * contradiction_factor)
        )
        * contradiction_weight_density
        * max(0.7, 1.15 - 0.25 * evidence_factor),
    )


def _rank_claim_ids(scores: dict[str, float], claim_ids: list[str]) -> list[str]:
    return sorted(
        claim_ids, key=lambda claim_id: (-scores.get(claim_id, 0.0), claim_id)
    )


def _rank_changes(previous: list[str], current: list[str]) -> list[dict[str, Any]]:
    previous_index = {claim_id: index for index, claim_id in enumerate(previous)}
    current_index = {claim_id: index for index, claim_id in enumerate(current)}
    deltas = sorted(
        (
            {
                "final_claim_id": claim_id,
                "previous_rank": previous_index[claim_id] + 1,
                "current_rank": current_index[claim_id] + 1,
                "delta": previous_index[claim_id] - current_index[claim_id],
            }
            for claim_id in previous_index.keys() & current_index.keys()
            if previous_index[claim_id] != current_index[claim_id]
        ),
        key=lambda row: (-abs(row["delta"]), row["final_claim_id"]),
    )
    return deltas[:10]


def _kendall_tau(previous: list[str], current: list[str]) -> float:
    if len(previous) <= 1:
        return 1.0
    previous_index = {claim_id: index for index, claim_id in enumerate(previous)}
    current_index = {claim_id: index for index, claim_id in enumerate(current)}
    common = [claim_id for claim_id in previous if claim_id in current_index]
    pair_count = comb(len(common), 2)
    if pair_count == 0:
        return 1.0
    discordant = 0
    for left_index, left_id in enumerate(common):
        for right_id in common[left_index + 1 :]:
            previous_order = previous_index[left_id] - previous_index[right_id]
            current_order = current_index[left_id] - current_index[right_id]
            if previous_order * current_order < 0:
                discordant += 1
    return 1.0 - (2.0 * discordant / pair_count)


def _compute_perturbed_scores(
    *,
    claim_ids: list[str],
    local_scores: dict[str, float],
    final_scores: dict[str, float],
    relation_neighbors: dict[str, list[dict[str, Any]]],
    evidence_count_by_claim: dict[str, int],
    evidence_weight_by_claim: dict[str, float],
    evidence_factor_by_claim: dict[str, float],
) -> dict[str, float]:
    perturbed_scores: dict[str, float] = {}
    for claim_id in claim_ids:
        positive_neighbors = [
            neighbor
            for neighbor in relation_neighbors.get(claim_id, [])
            if neighbor["relation"] in {"AGREE", "REFINE"}
        ]
        negative_neighbors = [
            neighbor
            for neighbor in relation_neighbors.get(claim_id, [])
            if neighbor["relation"] == "CONTRADICT"
        ]
        positive_signal, _ = _neighbor_signal(
            neighbors=positive_neighbors,
            scores=final_scores,
            fallback_score=local_scores[claim_id],
            relation_scale=1.0 + ROBUSTNESS_PERTURBATION_PCT,
        )
        negative_signal, _ = _neighbor_signal(
            neighbors=negative_neighbors,
            scores=final_scores,
            fallback_score=local_scores[claim_id],
            relation_scale=1.0 + ROBUSTNESS_PERTURBATION_PCT,
        )
        perturbed_scores[claim_id] = round(
            _bounded_propagated_score(
                claim_id=claim_id,
                local_score=local_scores[claim_id],
                current_score=final_scores[claim_id],
                evidence_count=evidence_count_by_claim.get(claim_id, 0),
                evidence_weight=evidence_weight_by_claim.get(claim_id, 0.0),
                evidence_factor=evidence_factor_by_claim.get(claim_id, 0.35),
                positive_neighbors=positive_neighbors,
                negative_neighbors=negative_neighbors,
                positive_signal=positive_signal,
                negative_signal=negative_signal,
            ),
            6,
        )
    return perturbed_scores


def _max_score_delta(left: dict[str, float], right: dict[str, float]) -> float:
    claim_ids = set(left) | set(right)
    if not claim_ids:
        return 0.0
    return max(
        abs(left.get(claim_id, 0.0) - right.get(claim_id, 0.0))
        for claim_id in claim_ids
    )
