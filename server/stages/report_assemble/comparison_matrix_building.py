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
        side_map = dict(cluster.get("side_map") or {})
        for paper in papers:
            paper_claim_ids = [
                claim_id
                for claim_id in member_claim_ids
                if claim_by_id.get(claim_id, {}).get("paper_id") == paper["paper_id"]
            ]
            stance, quality_flags, relation_ids = _paper_cluster_stance(
                paper_claim_ids=paper_claim_ids,
                anchor_claim_id=anchor_claim_id,
                side_map=side_map,
                relation_by_pair=relation_by_pair,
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
                    "relation_ids": relation_ids,
                    "anchor_claim_id": anchor_claim_id,
                }
            )
    return {"comparison_matrix_comparison_matrix_building": rows}


def _paper_cluster_stance(
    *,
    paper_claim_ids: list[str],
    anchor_claim_id: str,
    side_map: dict[str, str],
    relation_by_pair: dict[tuple[str, str], dict[str, Any]],
) -> tuple[str, list[str], list[str]]:
    if not paper_claim_ids:
        return "not_addressed", [], []
    claim_stances: list[str] = []
    relation_ids: list[str] = []
    quality_flags: list[str] = []
    for claim_id in paper_claim_ids:
        if claim_id == anchor_claim_id:
            claim_stances.append("support")
            continue
        pair = tuple(sorted((claim_id, anchor_claim_id)))
        relation = relation_by_pair.get(pair)
        if relation:
            relation_ids.append(str(relation.get("relation_id") or ""))
            relation_type = str(relation.get("relation") or "")
            if relation_type == "CONTRADICT":
                claim_stances.append("contradict")
            elif relation_type == "REFINE":
                claim_stances.append("refine")
            else:
                claim_stances.append("support")
            continue
        side = side_map.get(claim_id)
        anchor_side = side_map.get(anchor_claim_id)
        if side == "ambiguous":
            claim_stances.append("mixed")
            quality_flags.append("matrix_degraded:ambiguous_cluster_side")
        elif side and anchor_side and side != anchor_side:
            claim_stances.append("contradict")
        else:
            claim_stances.append("support")
    unique_stances = set(claim_stances)
    if "contradict" in unique_stances and (
        "support" in unique_stances or "refine" in unique_stances
    ):
        return "mixed", sorted(set(quality_flags)), sorted(set(relation_ids))
    if unique_stances == {"contradict"}:
        return "contradict", sorted(set(quality_flags)), sorted(set(relation_ids))
    if unique_stances == {"refine"}:
        return "refine", sorted(set(quality_flags)), sorted(set(relation_ids))
    return "support", sorted(set(quality_flags)), sorted(set(relation_ids))
