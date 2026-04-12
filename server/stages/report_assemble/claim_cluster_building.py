from __future__ import annotations

from collections import defaultdict, deque
from typing import Any
from uuid import uuid4


def build_claim_clusters(
    *,
    run_id: str,
    final_claims: list[dict[str, Any]],
    relations: list[dict[str, Any]],
    confidence_scores: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    confidence_by_claim = {row["final_claim_id"]: row for row in confidence_scores}
    claim_by_id = {row["final_claim_id"]: row for row in final_claims}
    adjacency: dict[str, set[str]] = defaultdict(set)
    contradiction_pairs: set[tuple[str, str]] = set()
    for relation in relations:
        left = str(relation.get("claim_a_id") or "")
        right = str(relation.get("claim_b_id") or "")
        if not left or not right:
            continue
        if relation.get("relation") in {"AGREE", "REFINE", "CONTRADICT"}:
            adjacency[left].add(right)
            adjacency[right].add(left)
        if relation.get("relation") == "CONTRADICT":
            contradiction_pairs.add(tuple(sorted((left, right))))
    clusters: list[dict[str, Any]] = []
    members: list[dict[str, Any]] = []
    visited: set[str] = set()
    for claim in final_claims:
        claim_id = claim["final_claim_id"]
        if claim_id in visited:
            continue
        component = _collect_component(claim_id, adjacency, visited)
        component_claims = [
            claim_by_id[item] for item in component if item in claim_by_id
        ]
        cluster_id = str(uuid4())
        aggregate_confidence = sum(
            confidence_by_claim[item["final_claim_id"]]["global_confidence"]
            for item in component_claims
        ) / max(1, len(component_claims))
        quality_flags: list[str] = []
        if len(component_claims) == 1:
            quality_flags.append("cluster_degraded:no_cross_paper_relation")
        cluster_type = _cluster_type(component_claims, contradiction_pairs)
        clusters.append(
            {
                "cluster_id": cluster_id,
                "run_id": run_id,
                "cluster_type": cluster_type,
                "aggregate_confidence": round(aggregate_confidence, 3),
                "claim_count": len(component_claims),
                "paper_count": len({item["paper_id"] for item in component_claims}),
                "quality_flags": quality_flags,
                "member_claim_ids": component,
            }
        )
        for claim_row in component_claims:
            members.append(
                {
                    "cluster_id": cluster_id,
                    "final_claim_id": claim_row["final_claim_id"],
                    "membership_role": "member",
                    "score": confidence_by_claim[claim_row["final_claim_id"]][
                        "global_confidence"
                    ],
                }
            )
    return {
        "claim_clusters_claim_cluster_building": clusters,
        "cluster_members": members,
    }


def _collect_component(
    start_claim_id: str, adjacency: dict[str, set[str]], visited: set[str]
) -> list[str]:
    queue: deque[str] = deque([start_claim_id])
    component: list[str] = []
    while queue:
        claim_id = queue.popleft()
        if claim_id in visited:
            continue
        visited.add(claim_id)
        component.append(claim_id)
        for neighbor in sorted(adjacency.get(claim_id, set())):
            if neighbor not in visited:
                queue.append(neighbor)
    return component


def _cluster_type(
    claims: list[dict[str, Any]], contradiction_pairs: set[tuple[str, str]]
) -> str:
    claim_ids = [item["final_claim_id"] for item in claims]
    for left_index, left_id in enumerate(claim_ids):
        for right_id in claim_ids[left_index + 1 :]:
            if tuple(sorted((left_id, right_id))) in contradiction_pairs:
                return "controversy"
    paper_count = len({item["paper_id"] for item in claims})
    return "cross_paper_consensus" if paper_count > 1 else "single_paper"
