from __future__ import annotations

from collections import defaultdict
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
    claim_by_id = {row["final_claim_id"]: row for row in final_claims}
    confidence_by_claim = {row["final_claim_id"]: row for row in confidence_scores}
    relation_by_pair = {
        tuple(sorted((row["claim_a_id"], row["claim_b_id"]))): row for row in relations
    }
    members_by_cluster: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for member in cluster_members:
        members_by_cluster[str(member.get("cluster_id") or "")].append(member)
    rows: list[dict[str, Any]] = []
    for cluster in clusters:
        cluster_id = cluster["cluster_id"]
        member_claim_ids = [
            item["final_claim_id"] for item in members_by_cluster.get(cluster_id, [])
        ]
        if not member_claim_ids:
            continue
        anchor_claim_id = max(
            member_claim_ids,
            key=lambda claim_id: confidence_by_claim.get(claim_id, {}).get(
                "global_confidence", 0.0
            ),
        )
        for paper in papers:
            paper_claim_ids = [
                claim_id
                for claim_id in member_claim_ids
                if claim_by_id[claim_id]["paper_id"] == paper["paper_id"]
            ]
            stance, quality_flags = _paper_cluster_stance(
                anchor_claim_id, paper_claim_ids, relation_by_pair
            )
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
                    "quality_flags": quality_flags,
                    "final_claim_ids": paper_claim_ids,
                    "anchor_claim_id": anchor_claim_id,
                }
            )
    return {"comparison_matrix_comparison_matrix_building": rows}


def _paper_cluster_stance(
    anchor_claim_id: str,
    paper_claim_ids: list[str],
    relation_by_pair: dict[tuple[str, str], dict[str, Any]],
) -> tuple[str, list[str]]:
    if not paper_claim_ids:
        return "not_addressed", []
    if anchor_claim_id in paper_claim_ids:
        return "support", []
    seen_relations = {
        str(
            relation_by_pair[tuple(sorted((anchor_claim_id, claim_id)))].get("relation")
            or ""
        )
        for claim_id in paper_claim_ids
        if tuple(sorted((anchor_claim_id, claim_id))) in relation_by_pair
    }
    if "CONTRADICT" in seen_relations:
        return "contradict", []
    if "REFINE" in seen_relations:
        return "refine", []
    if "AGREE" in seen_relations:
        return "support", []
    return "unknown", ["matrix_degraded:no_relation_path"]
