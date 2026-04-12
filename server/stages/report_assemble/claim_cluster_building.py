from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import uuid4


def build_claim_clusters(
    *,
    run_id: str,
    final_claims: list[dict[str, Any]],
    confidence_scores: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    confidence_by_claim = {row["final_claim_id"]: row for row in confidence_scores}
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for claim in final_claims:
        grouped[str(claim.get("claim_family_id") or "misc")].append(claim)
    clusters: list[dict[str, Any]] = []
    members: list[dict[str, Any]] = []
    for family_id, claims in grouped.items():
        cluster_id = str(uuid4())
        aggregate_confidence = sum(
            confidence_by_claim[item["final_claim_id"]]["global_confidence"]
            for item in claims
        ) / max(1, len(claims))
        cluster_type = "controversy" if _has_conflict(claims) else "consensus"
        clusters.append(
            {
                "cluster_id": cluster_id,
                "run_id": run_id,
                "cluster_type": cluster_type,
                "aggregate_confidence": round(aggregate_confidence, 3),
                "claim_count": len(claims),
                "paper_count": len({item["paper_id"] for item in claims}),
                "quality_flags": ["abstract_only_source"],
                "claim_family_id": family_id,
            }
        )
        for claim in claims:
            members.append(
                {
                    "cluster_id": cluster_id,
                    "final_claim_id": claim["final_claim_id"],
                    "membership_role": "member",
                    "score": confidence_by_claim[claim["final_claim_id"]][
                        "global_confidence"
                    ],
                }
            )
    return {
        "claim_clusters_claim_cluster_building": clusters,
        "cluster_members": members,
    }


def _has_conflict(claims: list[dict[str, Any]]) -> bool:
    directions = {str(item.get("direction") or "") for item in claims}
    return "supportive" in directions and "contradictory" in directions
