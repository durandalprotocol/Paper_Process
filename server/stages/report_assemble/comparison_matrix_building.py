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
    confidence_scores: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    claim_by_id = {row["final_claim_id"]: row for row in final_claims}
    confidence_by_claim = {row["final_claim_id"]: row for row in confidence_scores}
    members_by_cluster: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for member in cluster_members:
        members_by_cluster[str(member.get("cluster_id") or "")].append(member)
    rows: list[dict[str, Any]] = []
    for cluster in clusters:
        cluster_id = cluster["cluster_id"]
        member_claims = [
            claim_by_id[item["final_claim_id"]]
            for item in members_by_cluster.get(cluster_id, [])
        ]
        for paper in papers:
            paper_claims = [
                item for item in member_claims if item["paper_id"] == paper["paper_id"]
            ]
            if not paper_claims:
                stance = "not_addressed"
                local_confidence = 0.0
            elif any(item["direction"] == "contradictory" for item in paper_claims):
                stance = "contradict"
                local_confidence = max(
                    confidence_by_claim[item["final_claim_id"]]["global_confidence"]
                    for item in paper_claims
                )
            elif any(item["claim_role"] == "recommendation" for item in paper_claims):
                stance = "refine"
                local_confidence = max(
                    confidence_by_claim[item["final_claim_id"]]["global_confidence"]
                    for item in paper_claims
                )
            else:
                stance = "support"
                local_confidence = max(
                    confidence_by_claim[item["final_claim_id"]]["global_confidence"]
                    for item in paper_claims
                )
            rows.append(
                {
                    "row_id": str(uuid4()),
                    "run_id": run_id,
                    "cluster_id": cluster_id,
                    "paper_id": paper["paper_id"],
                    "local_confidence": round(local_confidence, 3),
                    "stance": stance,
                    "quality_flags": ["abstract_only_source"]
                    if local_confidence
                    else [],
                }
            )
    return {"comparison_matrix_comparison_matrix_building": rows}
