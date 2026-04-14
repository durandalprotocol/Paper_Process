from __future__ import annotations

from collections import defaultdict, deque
from typing import Any
from uuid import uuid4


def build_comparison_matrix(
    *,
    run_id: str,
    papers: list[dict[str, Any]],
    clusters: list[dict[str, Any]],
    cluster_members: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
    relations: list[dict[str, Any]],
    confidence_scores: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    if not clusters:
        return {
            "comparison_matrix_comparison_matrix_building": [],
            "comparison_matrix_build_blockers": [
                {
                    "blocker_id": str(uuid4()),
                    "run_id": run_id,
                    "blocker_status": "matrix_build_blocked",
                    "failure_reason": "claim_clusters_missing",
                }
            ],
        }
    claim_by_id = {row["final_claim_id"]: row for row in final_claims}
    confidence_by_claim = {row["final_claim_id"]: row for row in confidence_scores}
    relation_by_pair = {
        tuple(
            sorted((str(row.get("claim_a_id") or ""), str(row.get("claim_b_id") or "")))
        ): row
        for row in relations
    }
    members_by_cluster: dict[str, list[str]] = defaultdict(list)
    for member in cluster_members:
        members_by_cluster[str(member.get("cluster_id") or "")].append(
            str(member.get("final_claim_id") or "")
        )
    rows: list[dict[str, Any]] = []
    for cluster in clusters:
        cluster_id = cluster["cluster_id"]
        member_claim_ids = members_by_cluster.get(cluster_id, [])
        anchor_claim_id = str(cluster.get("anchor_claim_id") or "")
        for paper in papers:
            paper_claim_ids = [
                claim_id
                for claim_id in member_claim_ids
                if claim_by_id.get(claim_id, {}).get("paper_id") == paper["paper_id"]
            ]
            stance, quality_flags, relation_ids, stance_basis = _paper_cluster_stance(
                paper_claim_ids=paper_claim_ids,
                anchor_claim_id=anchor_claim_id,
                cluster_claim_ids=member_claim_ids,
                relation_by_pair=relation_by_pair,
            )
            if quality_flags:
                return {
                    "comparison_matrix_comparison_matrix_building": [],
                    "comparison_matrix_build_blockers": [
                        {
                            "blocker_id": str(uuid4()),
                            "run_id": run_id,
                            "blocker_status": "matrix_build_blocked",
                            "failure_reason": quality_flags[0],
                            "cluster_id": cluster_id,
                            "paper_id": paper["paper_id"],
                        }
                    ],
                }
            local_confidence = max(
                (
                    confidence_by_claim[item]["global_confidence"]
                    for item in paper_claim_ids
                    if item in confidence_by_claim
                ),
                default=0.0,
            )
            rows.append(
                {
                    "row_id": str(uuid4()),
                    "run_id": run_id,
                    "cluster_id": cluster_id,
                    "paper_id": paper["paper_id"],
                    "local_confidence": round(local_confidence, 3),
                    "stance": stance,
                    "quality_flags": [],
                    "final_claim_ids": paper_claim_ids,
                    "relation_ids": relation_ids,
                    "anchor_claim_id": anchor_claim_id,
                    "stance_basis": stance_basis,
                }
            )
    return {
        "comparison_matrix_comparison_matrix_building": rows,
        "comparison_matrix_build_blockers": [],
    }


def _paper_cluster_stance(
    *,
    paper_claim_ids: list[str],
    anchor_claim_id: str,
    cluster_claim_ids: list[str],
    relation_by_pair: dict[tuple[str, str], dict[str, Any]],
) -> tuple[str, list[str], list[str], dict[str, Any]]:
    if not paper_claim_ids:
        return (
            "not_addressed",
            [],
            [],
            {
                "basis_type": "no_member_claim_for_paper",
                "anchor_claim_id": anchor_claim_id,
                "final_claim_ids": [],
                "relation_ids": [],
            },
        )
    claim_paths = [
        _claim_to_anchor_basis(
            claim_id=claim_id,
            anchor_claim_id=anchor_claim_id,
            cluster_claim_ids=cluster_claim_ids,
            relation_by_pair=relation_by_pair,
        )
        for claim_id in paper_claim_ids
    ]
    quality_flags = sorted(
        {flag for basis in claim_paths for flag in basis.get("quality_flags", [])}
    )
    relation_ids = sorted(
        {
            relation_id
            for basis in claim_paths
            for relation_id in basis.get("relation_ids", [])
        }
    )
    stances = {basis["stance"] for basis in claim_paths}
    if "mixed" in stances or ("support" in stances and "contradict" in stances):
        stance = "mixed"
    elif stances == {"contradict"}:
        stance = "contradict"
    elif stances == {"refine"}:
        stance = "refine"
    else:
        stance = "support"
    stance_basis = {
        "basis_type": "relation_path",
        "anchor_claim_id": anchor_claim_id,
        "claim_paths": claim_paths,
        "final_claim_ids": paper_claim_ids,
        "relation_ids": relation_ids,
    }
    return stance, quality_flags, relation_ids, stance_basis


def _claim_to_anchor_basis(
    *,
    claim_id: str,
    anchor_claim_id: str,
    cluster_claim_ids: list[str],
    relation_by_pair: dict[tuple[str, str], dict[str, Any]],
) -> dict[str, Any]:
    if claim_id == anchor_claim_id:
        return {
            "claim_id": claim_id,
            "stance": "support",
            "basis_type": "anchor_claim",
            "path_claim_ids": [claim_id],
            "relation_ids": [],
            "quality_flags": [],
        }
    cluster_set = set(cluster_claim_ids)
    adjacency: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
    for pair, relation in relation_by_pair.items():
        left_id, right_id = pair
        if left_id in cluster_set and right_id in cluster_set:
            adjacency[left_id].append((right_id, relation))
            adjacency[right_id].append((left_id, relation))
    queue: deque[tuple[str, list[str], list[dict[str, Any]]]] = deque(
        [(claim_id, [claim_id], [])]
    )
    visited = {claim_id}
    best_path: tuple[list[str], list[dict[str, Any]]] | None = None
    while queue:
        current, path_claim_ids, path_relations = queue.popleft()
        if current == anchor_claim_id:
            best_path = (path_claim_ids, path_relations)
            break
        for neighbor_id, relation in adjacency.get(current, []):
            if neighbor_id in visited:
                continue
            visited.add(neighbor_id)
            queue.append(
                (
                    neighbor_id,
                    [*path_claim_ids, neighbor_id],
                    [*path_relations, relation],
                )
            )
    if best_path is None:
        return {
            "claim_id": claim_id,
            "stance": "blocked",
            "basis_type": "unresolved_cluster_member",
            "path_claim_ids": [claim_id],
            "relation_ids": [],
            "quality_flags": ["matrix_build_blocked:no_relation_path_to_anchor"],
        }
    path_claim_ids, path_relations = best_path
    contradiction_count = sum(
        1 for relation in path_relations if relation.get("relation") == "CONTRADICT"
    )
    refine_seen = any(
        relation.get("relation") == "REFINE" for relation in path_relations
    )
    stance = "contradict" if contradiction_count % 2 == 1 else "support"
    if stance == "support" and refine_seen:
        stance = "refine"
    return {
        "claim_id": claim_id,
        "stance": stance,
        "basis_type": "relation_path",
        "path_claim_ids": path_claim_ids,
        "relation_ids": [
            str(relation.get("relation_id") or "") for relation in path_relations
        ],
        "quality_flags": [],
    }
