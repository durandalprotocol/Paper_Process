from __future__ import annotations

from collections import defaultdict, deque
from typing import Any
from uuid import uuid4


def build_topic_tension_groups(
    *,
    run_id: str,
    clusters: list[dict[str, Any]],
    cluster_members: list[dict[str, Any]],
    cluster_details: list[dict[str, Any]],
    relations: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    claim_by_id = {row["final_claim_id"]: row for row in final_claims}
    detail_by_cluster = {row["cluster_id"]: row for row in cluster_details}
    cluster_by_id = {row["cluster_id"]: row for row in clusters}
    claim_to_cluster: dict[str, str] = {}
    claims_by_cluster: dict[str, list[str]] = defaultdict(list)
    for member in cluster_members:
        cluster_id = str(member.get("cluster_id") or "")
        claim_id = str(member.get("final_claim_id") or "")
        if not cluster_id or not claim_id:
            continue
        claim_to_cluster[claim_id] = cluster_id
        claims_by_cluster[cluster_id].append(claim_id)

    seeded_clusters = {
        row["cluster_id"]
        for row in clusters
        if row.get("cluster_type") == "controversy"
    }
    adjacency: dict[str, set[str]] = defaultdict(set)
    relation_ids_by_cluster_pair: dict[tuple[str, str], set[str]] = defaultdict(set)
    topic_signatures_by_cluster_pair: dict[tuple[str, str], set[str]] = defaultdict(set)
    topic_reasons_by_cluster_pair: dict[tuple[str, str], set[str]] = defaultdict(set)

    for relation in relations:
        comparison = relation.get("dimension_comparison") or {}
        if not comparison.get("topic_tension"):
            continue
        claim_a_id = str(relation.get("claim_a_id") or "")
        claim_b_id = str(relation.get("claim_b_id") or "")
        cluster_a_id = claim_to_cluster.get(claim_a_id)
        cluster_b_id = claim_to_cluster.get(claim_b_id)
        if not cluster_a_id or not cluster_b_id:
            continue
        seeded_clusters.update({cluster_a_id, cluster_b_id})
        pair = tuple(sorted((cluster_a_id, cluster_b_id)))
        relation_id = str(relation.get("relation_id") or "")
        if relation_id:
            relation_ids_by_cluster_pair[pair].add(relation_id)
        topic_signature = str(comparison.get("topic_signature") or "")
        if topic_signature:
            topic_signatures_by_cluster_pair[pair].add(topic_signature)
        for reason in comparison.get("topic_reasons") or []:
            reason_text = str(reason or "").strip()
            if reason_text:
                topic_reasons_by_cluster_pair[pair].add(reason_text)
        if cluster_a_id != cluster_b_id:
            adjacency[cluster_a_id].add(cluster_b_id)
            adjacency[cluster_b_id].add(cluster_a_id)

    groups: list[dict[str, Any]] = []
    seen: set[str] = set()
    for cluster_id in sorted(seeded_clusters):
        if cluster_id in seen:
            continue
        component = _collect_component(cluster_id, adjacency)
        seen.update(component)
        component_cluster_ids = sorted(component)
        cluster_pair_relation_ids = sorted(
            {
                relation_id
                for left_index, left_cluster_id in enumerate(component_cluster_ids)
                for right_cluster_id in component_cluster_ids[left_index:]
                for relation_id in relation_ids_by_cluster_pair.get(
                    tuple(sorted((left_cluster_id, right_cluster_id))), set()
                )
            }
        )
        component_claim_ids = sorted(
            {
                claim_id
                for component_cluster_id in component_cluster_ids
                for claim_id in claims_by_cluster.get(component_cluster_id, [])
            }
        )
        component_paper_ids = sorted(
            {
                str(claim_by_id.get(claim_id, {}).get("paper_id") or "")
                for claim_id in component_claim_ids
                if claim_by_id.get(claim_id)
            }
            - {""}
        )
        topic_signatures = sorted(
            {
                signature
                for left_index, left_cluster_id in enumerate(component_cluster_ids)
                for right_cluster_id in component_cluster_ids[left_index:]
                for signature in topic_signatures_by_cluster_pair.get(
                    tuple(sorted((left_cluster_id, right_cluster_id))), set()
                )
            }
            | {
                signature
                for component_cluster_id in component_cluster_ids
                for signature in cluster_by_id.get(component_cluster_id, {}).get(
                    "question_signatures", []
                )
            }
        )
        topic_reasons = sorted(
            {
                reason
                for left_index, left_cluster_id in enumerate(component_cluster_ids)
                for right_cluster_id in component_cluster_ids[left_index:]
                for reason in topic_reasons_by_cluster_pair.get(
                    tuple(sorted((left_cluster_id, right_cluster_id))), set()
                )
            }
        )
        cluster_summaries = [
            {
                "cluster_id": component_cluster_id,
                "cluster_type": str(
                    cluster_by_id.get(component_cluster_id, {}).get("cluster_type")
                    or "unknown"
                ),
                "representative_claim": str(
                    detail_by_cluster.get(component_cluster_id, {}).get(
                        "representative_claim"
                    )
                    or "n/a"
                ),
                "claim_ids": sorted(claims_by_cluster.get(component_cluster_id, [])),
            }
            for component_cluster_id in component_cluster_ids
        ]
        groups.append(
            {
                "topic_group_id": str(uuid4()),
                "run_id": run_id,
                "cluster_ids": component_cluster_ids,
                "relation_ids": cluster_pair_relation_ids,
                "final_claim_ids": component_claim_ids,
                "paper_ids": component_paper_ids,
                "topic_signatures": topic_signatures,
                "topic_reasons": topic_reasons,
                "cluster_summaries": cluster_summaries,
            }
        )
    return groups


def _collect_component(
    start_cluster_id: str, adjacency: dict[str, set[str]]
) -> list[str]:
    queue: deque[str] = deque([start_cluster_id])
    visited: set[str] = set()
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
    return component
