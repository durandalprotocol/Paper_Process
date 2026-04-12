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
    members_by_cluster: dict[str, list[str]] = defaultdict(list)
    for member in cluster_members:
        members_by_cluster[str(member.get("cluster_id") or "")].append(
            str(member.get("final_claim_id") or "")
        )
    rows: list[dict[str, Any]] = []
    for cluster in clusters:
        cluster_id = cluster["cluster_id"]
        member_claim_ids = members_by_cluster.get(cluster_id, [])
        if not member_claim_ids:
            continue
        for paper in papers:
            paper_claim_ids = [
                claim_id
                for claim_id in member_claim_ids
                if claim_by_id.get(claim_id, {}).get("paper_id") == paper["paper_id"]
            ]
            stance, quality_flags = _paper_cluster_stance(paper_claim_ids, claim_by_id)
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
                    "paper_topic_stances": sorted(
                        {
                            _topic_stance(claim_by_id[claim_id])
                            for claim_id in paper_claim_ids
                        }
                    ),
                }
            )
    return {"comparison_matrix_comparison_matrix_building": rows}


def _paper_cluster_stance(
    paper_claim_ids: list[str], claim_by_id: dict[str, dict[str, Any]]
) -> tuple[str, list[str]]:
    if not paper_claim_ids:
        return "not_addressed", []
    stances = {_topic_stance(claim_by_id[claim_id]) for claim_id in paper_claim_ids}
    stances.discard("unclear")
    if not stances:
        return "mentioned_without_clear_position", [
            "matrix_degraded:unclear_topic_stance"
        ]
    if len(stances) > 1:
        return "mixed", []
    return next(iter(stances)), []


def _topic_stance(claim: dict[str, Any]) -> str:
    text = str(claim.get("claim_text") or "").lower()
    direction = str(claim.get("direction") or "")
    if any(
        token in text
        for token in (
            "individualized",
            "personalized",
            "less stringent",
            "avoid intensive",
            "deintensification",
            "frail",
            "older adults",
        )
    ):
        return "individualized_favoring"
    if any(
        token in text
        for token in (
            "intensive control reduced",
            "intensive treatment reduced",
            "intensive glycemic",
            "lower hba1c",
            "strict target",
            "tight control",
        )
    ):
        return "intensive_favoring"
    if any(
        token in text for token in ("no significant difference", "trade-off", "balance")
    ):
        return "balanced_or_mixed"
    if direction == "supportive":
        return "intensive_favoring"
    if direction == "contradictory":
        return "individualized_favoring"
    return "unclear"
