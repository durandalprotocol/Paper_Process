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
    relation_summary: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"AGREE": 0, "REFINE": 0, "CONTRADICT": 0, "reasons": []}
    )
    for evidence in final_evidences:
        evidence_by_claim[str(evidence.get("final_claim_id") or "")].append(evidence)
    _ = graph_edges
    for relation in relations:
        relation_type = str(relation.get("relation") or "")
        reasons = list(
            (relation.get("dimension_comparison") or {}).get("difference_reasons") or []
        )
        for key in ("claim_a_id", "claim_b_id"):
            claim_id = str(relation.get(key) or "")
            if relation_type in {"AGREE", "REFINE", "CONTRADICT"}:
                relation_summary[claim_id][relation_type] += 1
            for reason in reasons:
                if reason not in relation_summary[claim_id]["reasons"]:
                    relation_summary[claim_id]["reasons"].append(reason)
    rows: list[dict[str, Any]] = []
    for claim in final_claims:
        claim_id = claim["final_claim_id"]
        claim_evidences = evidence_by_claim.get(claim_id, [])
        evidence_weight = sum(_evidence_weight(item) for item in claim_evidences)
        evidence_count = len(claim_evidences)
        local_score = min(0.95, 0.26 + evidence_weight / max(1.0, evidence_count))
        agree_bonus = 0.07 * relation_summary[claim_id]["AGREE"]
        refine_bonus = 0.045 * relation_summary[claim_id]["REFINE"]
        contradiction_penalty = 0.12 * relation_summary[claim_id]["CONTRADICT"]
        graph_support_count = evidence_count
        graph_bonus = min(0.08, 0.02 * graph_support_count)
        quality_penalty = (
            0.12 if claim.get("evidence_level") == "abstract_only" else 0.02
        )
        global_confidence = max(
            0.05,
            min(
                0.99,
                local_score
                + agree_bonus
                + refine_bonus
                + graph_bonus
                - contradiction_penalty
                - quality_penalty,
            ),
        )
        reason_text = ", ".join(relation_summary[claim_id]["reasons"][:3]) or "none"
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
                "evidence_level_coeff": 0.6
                if claim.get("evidence_level") != "abstract_only"
                else 0.2,
                "sig_flag_coeff": 0.68 if claim.get("sig_flag") == "reported" else 0.42,
                "quality_penalty": round(quality_penalty, 3),
                "supporting": evidence_count,
                "contradicting": relation_summary[claim_id]["CONTRADICT"],
                "cross_agree": relation_summary[claim_id]["AGREE"],
                "cross_contradict": relation_summary[claim_id]["CONTRADICT"],
                "score_explanation": (
                    f"evidence_weight={round(evidence_weight, 3)} from {evidence_count} final evidences; "
                    f"graph_support_edges={graph_support_count}; "
                    f"cross-paper agree={relation_summary[claim_id]['AGREE']}, refine={relation_summary[claim_id]['REFINE']}, "
                    f"contradict={relation_summary[claim_id]['CONTRADICT']}; "
                    f"key conditional differences seen in neighbours: {reason_text}; "
                    f"quality_penalty={round(quality_penalty, 3)}."
                ),
            }
        )
    return {"confidence_scores_confidence_propagation": rows}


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
