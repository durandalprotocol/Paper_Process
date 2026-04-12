from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import uuid4


def build_confidence_outputs(
    *,
    run_id: str,
    final_claims: list[dict[str, Any]],
    final_evidences: list[dict[str, Any]],
    relations: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    evidence_counts: dict[str, int] = defaultdict(int)
    for evidence in final_evidences:
        evidence_counts[str(evidence.get("final_claim_id") or "")] += 1
    relation_tally: dict[str, dict[str, int]] = defaultdict(
        lambda: {"agree": 0, "contradict": 0}
    )
    for relation in relations:
        relation_type = str(relation.get("relation") or "")
        for key in ("claim_a_id", "claim_b_id"):
            claim_id = str(relation.get(key) or "")
            if relation_type == "AGREE":
                relation_tally[claim_id]["agree"] += 1
            elif relation_type == "CONTRADICT":
                relation_tally[claim_id]["contradict"] += 1
    rows: list[dict[str, Any]] = []
    for claim in final_claims:
        claim_id = claim["final_claim_id"]
        local_score = min(1.0, 0.35 + 0.15 * evidence_counts[claim_id])
        global_confidence = max(
            0.05,
            min(
                0.99,
                local_score
                + 0.1 * relation_tally[claim_id]["agree"]
                - 0.12 * relation_tally[claim_id]["contradict"],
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
                "strength_weight": 0.6,
                "evidence_level_coeff": 0.5,
                "sig_flag_coeff": 0.6 if claim["sig_flag"] == "reported" else 0.4,
                "quality_penalty": 0.1,
                "supporting": evidence_counts[claim_id],
                "contradicting": relation_tally[claim_id]["contradict"],
                "cross_agree": relation_tally[claim_id]["agree"],
                "cross_contradict": relation_tally[claim_id]["contradict"],
                "score_explanation": "evidence count plus cross-paper agreement/contradiction heuristic",
            }
        )
    return {"confidence_scores_confidence_propagation": rows}
