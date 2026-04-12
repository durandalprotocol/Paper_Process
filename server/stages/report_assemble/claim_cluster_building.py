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
    positive_adjacency: dict[str, set[str]] = defaultdict(set)
    contradiction_pairs: set[tuple[str, str]] = set()
    contradiction_topics: dict[tuple[str, str], str] = {}

    for relation in relations:
        left = str(relation.get("claim_a_id") or "")
        right = str(relation.get("claim_b_id") or "")
        if not left or not right:
            continue
        relation_type = str(relation.get("relation") or "")
        topic_key = str(
            (relation.get("dimension_comparison") or {}).get("topic_key") or "topic"
        )
        if relation_type in {"AGREE", "REFINE"}:
            if topic_key == "topic" and claim_by_id[left].get(
                "claim_family_id"
            ) != claim_by_id[right].get("claim_family_id"):
                continue
            positive_adjacency[left].add(right)
            positive_adjacency[right].add(left)
            continue
        if relation_type != "CONTRADICT":
            continue
        pair = tuple(sorted((left, right)))
        contradiction_pairs.add(pair)
        contradiction_topics[pair] = str(
            (relation.get("dimension_comparison") or {}).get("topic_key") or "topic"
        )

    base_components = _collect_base_components(final_claims, positive_adjacency)
    component_index_by_claim: dict[str, int] = {}
    for index, component in enumerate(base_components):
        for claim_id in component:
            component_index_by_claim[claim_id] = index

    contradiction_component_graph: dict[int, set[int]] = defaultdict(set)
    for pair, topic_key in contradiction_topics.items():
        left_component = component_index_by_claim.get(pair[0])
        right_component = component_index_by_claim.get(pair[1])
        if left_component is None or right_component is None:
            continue
        if left_component == right_component:
            contradiction_component_graph[left_component].add(right_component)
            continue
        if topic_key == "topic":
            continue
        contradiction_component_graph[left_component].add(right_component)
        contradiction_component_graph[right_component].add(left_component)

    emitted_component_indices: set[int] = set()
    clusters: list[dict[str, Any]] = []
    members: list[dict[str, Any]] = []
    for component_index, _component_claim_ids in enumerate(base_components):
        if component_index in emitted_component_indices:
            continue
        merged_indices = _collect_component_indices(
            component_index, contradiction_component_graph
        )
        emitted_component_indices.update(merged_indices)
        combined_claim_ids = sorted(
            {
                claim_id
                for merged_index in merged_indices
                for claim_id in base_components[merged_index]
            }
        )
        combined_claims = [claim_by_id[claim_id] for claim_id in combined_claim_ids]
        aggregate_confidence = sum(
            confidence_by_claim.get(claim_id, {}).get("global_confidence", 0.0)
            for claim_id in combined_claim_ids
        ) / max(1, len(combined_claim_ids))
        quality_flags: list[str] = []
        if len(combined_claim_ids) == 1:
            quality_flags.append("cluster_degraded:no_cross_paper_relation")
        if len(combined_claim_ids) >= 10:
            quality_flags.append("cluster_warning:large_topic_group")
        cluster_id = str(uuid4())
        cluster_type = _cluster_type(
            combined_claim_ids, contradiction_pairs, combined_claims
        )
        clusters.append(
            {
                "cluster_id": cluster_id,
                "run_id": run_id,
                "cluster_type": cluster_type,
                "aggregate_confidence": round(aggregate_confidence, 3),
                "claim_count": len(combined_claim_ids),
                "paper_count": len({claim["paper_id"] for claim in combined_claims}),
                "quality_flags": quality_flags,
                "member_claim_ids": combined_claim_ids,
            }
        )
        for claim_id in combined_claim_ids:
            members.append(
                {
                    "cluster_id": cluster_id,
                    "final_claim_id": claim_id,
                    "membership_role": "member",
                    "score": confidence_by_claim.get(claim_id, {}).get(
                        "global_confidence", 0.0
                    ),
                }
            )
    return {
        "claim_clusters_claim_cluster_building": clusters,
        "cluster_members": members,
    }


def _collect_base_components(
    final_claims: list[dict[str, Any]], adjacency: dict[str, set[str]]
) -> list[list[str]]:
    visited: set[str] = set()
    components: list[list[str]] = []
    for claim in final_claims:
        claim_id = claim["final_claim_id"]
        if claim_id in visited:
            continue
        queue: deque[str] = deque([claim_id])
        component: list[str] = []
        while queue:
            current = queue.popleft()
            if current in visited:
                continue
            visited.add(current)
            component.append(current)
            for neighbor in sorted(adjacency.get(current, set())):
                if neighbor not in visited:
                    queue.append(neighbor)
        components.append(sorted(component))
    return components


def _collect_component_indices(
    start_index: int, adjacency: dict[int, set[int]]
) -> list[int]:
    queue: deque[int] = deque([start_index])
    visited: set[int] = set()
    component: list[int] = []
    while queue:
        current = queue.popleft()
        if current in visited:
            continue
        visited.add(current)
        component.append(current)
        for neighbor in sorted(adjacency.get(current, set())):
            if neighbor not in visited:
                queue.append(neighbor)
    return component


def _cluster_type(
    claim_ids: list[str],
    contradiction_pairs: set[tuple[str, str]],
    claims: list[dict[str, Any]],
) -> str:
    for left_index, left_id in enumerate(claim_ids):
        for right_id in claim_ids[left_index + 1 :]:
            if tuple(sorted((left_id, right_id))) in contradiction_pairs:
                return "controversy"
    return (
        "cross_paper_consensus"
        if len({claim["paper_id"] for claim in claims}) > 1
        else "single_paper"
    )
