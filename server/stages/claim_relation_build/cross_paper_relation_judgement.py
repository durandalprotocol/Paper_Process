from __future__ import annotations

from itertools import combinations
from typing import Any
from uuid import uuid4

from server.stages.claim_relation_build.boundary_comparison import dimension_comparison
from server.stages.claim_relation_build.candidate_semantics import (
    apply_semantic_judgement,
)
from server.stages.claim_relation_build.candidate_triage import (
    claim_profile,
    entity_refs_from_graph,
    evidence_by_claim,
)
from server.stages.claim_relation_build.explanation import build_relation_explanation
from server.stages.claim_relation_build.l2_semantic_judgement import (
    judge_claim_pair_semantics,
)
from server.stages.claim_relation_build.provider_gateway import (
    ClaimRelationBuildProviderContext,
)


def build_cross_paper_relations(
    *,
    run_id: str,
    graph_nodes: list[dict[str, Any]],
    graph_edges: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
    final_evidences: list[dict[str, Any]],
    claim_vectors: list[dict[str, Any]],
    provider_context: ClaimRelationBuildProviderContext,
) -> dict[str, list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    entity_refs_by_claim = entity_refs_from_graph(graph_nodes, graph_edges)
    evidence_rows_by_claim = evidence_by_claim(final_evidences)
    vector_by_raw_claim = {
        str(row.get("raw_claim_id") or ""): row.get("embedding") or []
        for row in claim_vectors
    }
    sorted_claims = sorted(final_claims, key=lambda item: item["final_claim_id"])
    for left, right in combinations(sorted_claims, 2):
        if left["paper_id"] == right["paper_id"]:
            continue
        left_profile = claim_profile(left, entity_refs_by_claim, evidence_rows_by_claim)
        right_profile = claim_profile(
            right, entity_refs_by_claim, evidence_rows_by_claim
        )
        if not _candidate_pair_passes_vector_gate(
            left,
            right,
            vector_by_raw_claim,
            left_profile=left_profile,
            right_profile=right_profile,
        ):
            continue
        dimension = dimension_comparison(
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
        if semantic_judgement.get("judgement_status") != "completed":
            failures.append(
                {
                    "failure_id": str(uuid4()),
                    "run_id": run_id,
                    "claim_a_id": left["final_claim_id"],
                    "claim_b_id": right["final_claim_id"],
                    "failure_status": "cannot_judge",
                    "failure_reason": semantic_judgement.get("failure_reason")
                    or "cannot_judge",
                    "provider_route": semantic_judgement.get("provider_route") or {},
                    "dimension_comparison": dimension,
                    "model_role": semantic_judgement.get("model_role")
                    or "L2_structured_semantic_relation_judgement",
                }
            )
            continue
        relation = str(semantic_judgement.get("relation") or "")
        if not relation:
            failures.append(
                {
                    "failure_id": str(uuid4()),
                    "run_id": run_id,
                    "claim_a_id": left["final_claim_id"],
                    "claim_b_id": right["final_claim_id"],
                    "failure_status": "cannot_judge",
                    "failure_reason": "empty_relation_after_semantic_judgement",
                    "provider_route": semantic_judgement.get("provider_route") or {},
                    "dimension_comparison": dimension,
                    "model_role": semantic_judgement.get("model_role") or "L2",
                }
            )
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
                "contradiction_type": semantic_judgement["contradiction_type"],
                "explanation": build_relation_explanation(
                    left, right, relation, dimension
                ),
                "dimension_comparison": dimension,
                "model_role": semantic_judgement["model_role"],
            }
        )
    return {
        "cross_paper_relations_cross_paper_relation_judgement": rows,
        "cross_paper_relation_judgement_failures": failures,
    }


def _candidate_pair_passes_vector_gate(
    left: dict[str, Any],
    right: dict[str, Any],
    vector_by_raw_claim: dict[str, list[float]],
    *,
    left_profile: dict[str, Any],
    right_profile: dict[str, Any],
) -> bool:
    shared_topic_tags = set(left_profile.get("topic_tags") or []) & set(
        right_profile.get("topic_tags") or []
    )
    if shared_topic_tags:
        return True
    left_vectors = [
        vector_by_raw_claim[raw_claim_id]
        for raw_claim_id in (left.get("raw_claim_ids") or [])
        if raw_claim_id in vector_by_raw_claim
    ]
    right_vectors = [
        vector_by_raw_claim[raw_claim_id]
        for raw_claim_id in (right.get("raw_claim_ids") or [])
        if raw_claim_id in vector_by_raw_claim
    ]
    if not left_vectors or not right_vectors:
        return True
    return _max_cosine_similarity(left_vectors, right_vectors) >= 0.55


def _max_cosine_similarity(
    left_vectors: list[list[float]], right_vectors: list[list[float]]
) -> float:
    best = -1.0
    for left in left_vectors:
        for right in right_vectors:
            numerator = sum(l * r for l, r in zip(left, right, strict=False))
            left_norm = sum(value * value for value in left) ** 0.5
            right_norm = sum(value * value for value in right) ** 0.5
            if not left_norm or not right_norm:
                continue
            best = max(best, numerator / (left_norm * right_norm))
    return best
