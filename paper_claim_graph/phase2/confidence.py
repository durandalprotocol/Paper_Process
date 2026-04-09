from __future__ import annotations

import math
from collections import defaultdict
from typing import Any


def _sigmoid(value: float) -> float:
    return 1.0 / (1.0 + math.exp(-value))


def build_confidence(
    run_id: str,
    generated_at: str,
    claims_by_paper: dict[str, dict[str, Any]],
    graph: dict[str, Any],
    relations: dict[str, Any],
) -> dict[str, Any]:
    claim_lookup = {
        claim["claim_id"]: (paper_id, claim)
        for paper_id, claims in claims_by_paper.items()
        for claim in claims["items"]
    }
    evidence_weights: defaultdict[str, list[float]] = defaultdict(list)
    paper_weights = {
        item["paper_id"]: float(item.get("paper_weight", 1.0) or 1.0)
        for item in graph.get("papers", [])
    }
    paper_abstract_only = {
        item["paper_id"]: bool(item.get("is_abstract_only"))
        for item in graph.get("papers", [])
    }
    for edge in graph.get("edges", []):
        if edge.get("edge_type") in {"SUPPORTS", "CONTRADICTS"}:
            evidence_weights[edge["target"]].append(float(edge.get("weight") or 0.0))
    adjacency: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in relations.get("items", []):
        adjacency[item["source_claim_id"]].append(item)
        adjacency[item["target_claim_id"]].append(item)

    section_bonus = {
        "RESULTS": 0.45,
        "CONCLUSION": 0.35,
        "ABSTRACT": 0.25,
        "DISCUSSION": 0.10,
        "INTRO": -0.10,
        "OTHER": -0.35,
    }
    local_scores: dict[str, float] = {}
    initial_confidences: dict[str, float] = {}
    for claim_id, (paper_id, claim) in claim_lookup.items():
        evidence_avg = sum(evidence_weights.get(claim_id, [])) / max(
            1, len(evidence_weights.get(claim_id, []))
        )
        raw_score = (
            -0.8
            + 2.8 * evidence_avg
            + 0.8 * (float(claim.get("score", 0.5) or 0.5) - 0.5)
            + 0.35 * paper_weights.get(paper_id, 1.0)
            + section_bonus.get(str(claim.get("section_type") or "OTHER"), -0.35)
            - (0.35 if claim.get("degraded") else 0.0)
        )
        local_scores[claim_id] = raw_score
        initial_confidences[claim_id] = _sigmoid(raw_score)

    current = dict(initial_confidences)
    converged = False
    max_delta = 0.0
    iterations = 0
    for iteration in range(1, 31):
        next_confidence: dict[str, float] = {}
        max_delta = 0.0
        for claim_id in claim_lookup:
            relation_signal = 0.0
            relation_weight = 0.0
            for relation in adjacency.get(claim_id, []):
                other_id = (
                    relation["target_claim_id"]
                    if relation["source_claim_id"] == claim_id
                    else relation["source_claim_id"]
                )
                relation_name = str(relation.get("relation") or "INDEPENDENT")
                sign = {
                    "AGREE": 1.0,
                    "CONTRADICT": -1.0,
                    "REFINE": 0.45,
                    "INDEPENDENT": 0.0,
                }.get(relation_name, 0.0)
                weight = float(relation.get("similarity") or 0.0) * float(
                    relation.get("confidence") or 0.0
                )
                relation_signal += sign * current.get(other_id, 0.5) * weight
                relation_weight += abs(weight)
            relation_term = (
                relation_signal / relation_weight if relation_weight else 0.0
            )
            propagated = _sigmoid(local_scores[claim_id] + 1.8 * relation_term)
            new_value = 0.7 * propagated + 0.3 * current[claim_id]
            next_confidence[claim_id] = new_value
            max_delta = max(max_delta, abs(new_value - current[claim_id]))
        current = next_confidence
        iterations = iteration
        if max_delta < 0.001:
            converged = True
            break

    items: list[dict[str, Any]] = []
    feedback_checks: list[dict[str, Any]] = []
    triggered_feedback_count = 0
    for claim_id, (paper_id, claim) in claim_lookup.items():
        relation_entries = adjacency.get(claim_id, [])
        agree_count = sum(
            1
            for item in relation_entries
            if item.get("edge_type") == "EQUIVALENT" or item.get("relation") == "AGREE"
        )
        contradict_count = sum(
            1 for item in relation_entries if item.get("relation") == "CONTRADICT"
        )
        refine_count = sum(
            1 for item in relation_entries if item.get("relation") == "REFINE"
        )
        final_confidence = round(current[claim_id], 3)
        evidence_avg = round(
            sum(evidence_weights.get(claim_id, []))
            / max(1, len(evidence_weights.get(claim_id, []))),
            3,
        )
        quality_flags: list[str] = []
        if final_confidence > 0.8 and agree_count == 0:
            quality_flags.append("isolated_high_confidence")
        if final_confidence < 0.3 and claim.get("sig_flag") == "significant":
            quality_flags.append("suspicious_low_confidence")
        items.append(
            {
                "claim_id": claim_id,
                "paper_id": paper_id,
                "local_score": round(local_scores[claim_id], 3),
                "base_confidence": round(initial_confidences[claim_id], 3),
                "final_confidence": final_confidence,
                "evidence_weight_avg": evidence_avg,
                "paper_weight": round(paper_weights.get(paper_id, 1.0), 3),
                "cross_paper_agree_count": agree_count,
                "cross_paper_contradict_count": contradict_count,
                "cross_paper_refine_count": refine_count,
                "degraded": bool(claim.get("degraded")),
                "quality_flags": quality_flags,
            }
        )
        isolated_trigger = final_confidence > 0.7 and agree_count == 0
        zero_evidence_trigger = len(
            evidence_weights.get(claim_id, [])
        ) == 0 and not paper_abstract_only.get(paper_id, False)
        contradiction_trigger = contradict_count > agree_count and contradict_count > 0
        if isolated_trigger or zero_evidence_trigger or contradiction_trigger:
            triggered_feedback_count += 1
        feedback_checks.append(
            {
                "claim_id": claim_id,
                "checks": {
                    "isolated_high_confidence": {
                        "checked": True,
                        "triggered": isolated_trigger,
                        "feedback_trigger_reason": "isolated_high_confidence"
                        if isolated_trigger
                        else None,
                        "action": "expand cross-paper retrieval"
                        if isolated_trigger
                        else None,
                    },
                    "zero_evidence": {
                        "checked": True,
                        "triggered": zero_evidence_trigger,
                        "feedback_trigger_reason": "zero_evidence"
                        if zero_evidence_trigger
                        else None,
                        "action": "expand evidence retrieval k=12 and include methods chunks"
                        if zero_evidence_trigger
                        else None,
                    },
                    "contradiction_cluster": {
                        "checked": True,
                        "triggered": contradiction_trigger,
                        "feedback_trigger_reason": "contradiction_cluster"
                        if contradiction_trigger
                        else None,
                        "action": "run L3 contradiction analysis"
                        if contradiction_trigger
                        else None,
                    },
                },
            }
        )

    quality_flags = []
    if not converged:
        quality_flags.append("propagation_not_converged")
    return {
        "run_id": run_id,
        "phase": "phase2",
        "generated_at": generated_at,
        "items": items,
        "propagation": {
            "iterations": iterations,
            "converged": converged,
            "max_delta": round(max_delta, 6),
            "quality_flags": quality_flags,
        },
        "feedback_checks": feedback_checks,
        "summary": {
            "claim_count": len(items),
            "high_confidence_count": sum(
                1 for item in items if item["final_confidence"] > 0.8
            ),
            "low_confidence_count": sum(
                1 for item in items if item["final_confidence"] < 0.3
            ),
            "triggered_feedback_count": triggered_feedback_count,
        },
        "quality_flags": quality_flags,
    }
