from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from itertools import combinations
from typing import Any
from uuid import uuid4

from server.core.stable_ids import stable_uuid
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
from server.stages.claim_relation_build.relation_contract import (
    has_stable_semantic_anchor,
    stable_relation_decision,
)


_L2_PAIR_CONCURRENCY = 64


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
    entity_refs_by_claim = entity_refs_from_graph(graph_nodes, graph_edges)
    evidence_rows_by_claim = evidence_by_claim(final_evidences)
    vector_by_raw_claim = {
        str(row.get("raw_claim_id") or ""): row.get("embedding") or []
        for row in claim_vectors
    }
    sorted_claims = sorted(final_claims, key=lambda item: item["final_claim_id"])
    candidate_payloads: list[dict[str, Any]] = []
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
        candidate_payloads.append(
            {
                "left": left,
                "right": right,
                "left_profile": left_profile,
                "right_profile": right_profile,
                "dimension": dimension,
            }
        )
    rows: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    if not candidate_payloads:
        return {
            "cross_paper_relations_cross_paper_relation_judgement": rows,
            "cross_paper_relation_judgement_failures": failures,
        }
    max_workers = min(_L2_PAIR_CONCURRENCY, len(candidate_payloads))
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_map = {
            executor.submit(
                _judge_candidate_pair,
                provider_context=provider_context,
                payload=payload,
            ): payload
            for payload in candidate_payloads
        }
        for future in as_completed(future_map):
            result = future.result()
            row = result.get("row")
            if row is not None:
                rows.append(row)
                continue
            failure = result.get("failure")
            if failure is not None:
                failures.append(failure)
    rows.sort(key=lambda item: (item["claim_a_id"], item["claim_b_id"]))
    failures.sort(key=lambda item: (item["claim_a_id"], item["claim_b_id"]))
    return {
        "cross_paper_relations_cross_paper_relation_judgement": rows,
        "cross_paper_relation_judgement_failures": failures,
    }


def _judge_candidate_pair(
    *,
    provider_context: ClaimRelationBuildProviderContext,
    payload: dict[str, Any],
) -> dict[str, dict[str, Any] | None]:
    left = payload["left"]
    right = payload["right"]
    dimension = payload["dimension"]
    semantic_judgement = judge_claim_pair_semantics(
        provider_context=provider_context,
        candidate_payload={
            "left_claim": left,
            "right_claim": right,
            "left_profile": payload["left_profile"],
            "right_profile": payload["right_profile"],
            "dimension_comparison": dimension,
        },
    )
    apply_semantic_judgement(dimension, semantic_judgement)
    if semantic_judgement.get("judgement_status") != "completed":
        return {
            "row": None,
            "failure": {
                "failure_id": str(uuid4()),
                "run_id": left["run_id"],
                "claim_a_id": left["final_claim_id"],
                "claim_b_id": right["final_claim_id"],
                "failure_status": "cannot_judge",
                "failure_reason": semantic_judgement.get("failure_reason")
                or "cannot_judge",
                "provider_route": semantic_judgement.get("provider_route") or {},
                "dimension_comparison": dimension,
                "model_role": semantic_judgement.get("model_role")
                or "L2_structured_semantic_relation_judgement",
            },
        }
    contract = stable_relation_decision(
        left=left,
        right=right,
        dimension=dimension,
        semantic_judgement=semantic_judgement,
    )
    relation = str(contract.get("relation") or "")
    if not relation:
        return {
            "row": None,
            "failure": {
                "failure_id": str(uuid4()),
                "run_id": left["run_id"],
                "claim_a_id": left["final_claim_id"],
                "claim_b_id": right["final_claim_id"],
                "failure_status": "cannot_judge",
                "failure_reason": "empty_relation_after_semantic_judgement",
                "provider_route": semantic_judgement.get("provider_route") or {},
                "dimension_comparison": dimension,
                "model_role": semantic_judgement.get("model_role") or "L2",
            },
        }
    claim_a_id, claim_b_id = sorted([left["final_claim_id"], right["final_claim_id"]])
    return {
        "row": {
            "relation_id": stable_uuid(
                "relation",
                claim_a_id,
                claim_b_id,
                relation,
                (dimension.get("question_signature") or "question"),
            ),
            "run_id": left["run_id"],
            "claim_a_id": claim_a_id,
            "claim_b_id": claim_b_id,
            "relation": relation,
            "contradiction_type": contract.get("contradiction_type"),
            "explanation": build_relation_explanation(left, right, relation, dimension),
            "dimension_comparison": dimension,
            "model_role": f"{semantic_judgement['model_role']}|{contract.get('decision_source')}",
        },
        "failure": None,
    }


def _candidate_pair_passes_vector_gate(
    left: dict[str, Any],
    right: dict[str, Any],
    vector_by_raw_claim: dict[str, list[float]],
    *,
    left_profile: dict[str, Any],
    right_profile: dict[str, Any],
) -> bool:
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
    if has_stable_semantic_anchor(left_profile, right_profile):
        return True
    return _max_cosine_similarity(left_vectors, right_vectors) >= 0.45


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
