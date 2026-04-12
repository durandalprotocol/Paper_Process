from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import uuid4


def build_confidence_outputs(
    *,
    run_id: str,
    graph_edges: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
    final_evidences: list[dict[str, Any]],
    relations: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    evidence_by_claim: dict[str, list[dict[str, Any]]] = defaultdict(list)
    relation_tally: dict[str, dict[str, int]] = defaultdict(
        lambda: {"AGREE": 0, "CONTRADICT": 0, "REFINE": 0}
    )
    graph_support_edges: dict[str, int] = defaultdict(int)
    for edge in graph_edges:
        if edge.get("edge_type") != "supports":
            continue
        graph_support_edges[str(edge.get("target_id") or "")] += 1
    for evidence in final_evidences:
        evidence_by_claim[str(evidence.get("final_claim_id") or "")].append(evidence)
    for relation in relations:
        relation_type = str(relation.get("relation") or "")
        for key in ("claim_a_id", "claim_b_id"):
            claim_id = str(relation.get(key) or "")
            if relation_type in relation_tally[claim_id]:
                relation_tally[claim_id][relation_type] += 1
    rows: list[dict[str, Any]] = []
    for claim in final_claims:
        claim_id = claim["final_claim_id"]
        claim_evidences = evidence_by_claim.get(claim_id, [])
        evidence_weight = sum(_evidence_weight(item) for item in claim_evidences)
        evidence_count = len(claim_evidences)
        local_score = min(0.95, 0.3 + evidence_weight / max(1.0, evidence_count))
        relation_bonus = 0.08 * relation_tally[claim_id]["AGREE"]
        relation_bonus += 0.04 * relation_tally[claim_id]["REFINE"]
        contradiction_penalty = 0.1 * relation_tally[claim_id]["CONTRADICT"]
        quality_penalty = (
            0.12 if claim.get("evidence_level") == "abstract_only" else 0.02
        )
        global_confidence = max(
            0.05,
            min(
                0.99,
                local_score + relation_bonus - contradiction_penalty - quality_penalty,
            ),
        )
        rows.append(
            {
                "id": str(uuid4()),
                "run_id": run_id,
                "claim_id": claim_id,
                "final_claim_id": claim_id,
                "local_score": round(local_score, 3),
                "global_confidence": round(global_confidence, 3),
                "confidence_stable": True,
                "strength_weight": round(evidence_weight, 3),
                "evidence_level_coeff": 0.55
                if claim.get("evidence_level") != "abstract_only"
                else 0.25,
                "sig_flag_coeff": 0.65 if claim.get("sig_flag") == "reported" else 0.4,
                "quality_penalty": round(quality_penalty, 3),
                "supporting": evidence_count,
                "contradicting": relation_tally[claim_id]["CONTRADICT"],
                "cross_agree": relation_tally[claim_id]["AGREE"],
                "cross_contradict": relation_tally[claim_id]["CONTRADICT"],
                "score_explanation": (
                    f"local evidence_weight={round(evidence_weight, 3)} from {evidence_count} evidences; "
                    f"relations agree={relation_tally[claim_id]['AGREE']} refine={relation_tally[claim_id]['REFINE']} "
                    f"contradict={relation_tally[claim_id]['CONTRADICT']}; "
                    f"quality_penalty={round(quality_penalty, 3)}."
                ),
            }
        )
    return {"confidence_scores_confidence_propagation": rows}


def _evidence_weight(evidence: dict[str, Any]) -> float:
    strength = str(evidence.get("strength") or "low")
    base = {"high": 0.4, "moderate": 0.3, "low": 0.18}.get(strength, 0.18)
    if str(evidence.get("stance") or "") == "supports":
        base += 0.08
    if evidence.get("exact_quote"):
        base += 0.05
    if evidence.get("provenance_refs"):
        base += 0.05
    return base
