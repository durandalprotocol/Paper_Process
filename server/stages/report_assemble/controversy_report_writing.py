from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import uuid4


def build_controversy_reports(
    *,
    run_id: str,
    clusters: list[dict[str, Any]],
    cluster_details: list[dict[str, Any]],
    cluster_members: list[dict[str, Any]],
    relations: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
    final_evidences: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    claim_by_id = {row["final_claim_id"]: row for row in final_claims}
    detail_by_cluster = {row["cluster_id"]: row for row in cluster_details}
    members_by_cluster: dict[str, list[str]] = defaultdict(list)
    for member in cluster_members:
        members_by_cluster[str(member.get("cluster_id") or "")].append(
            str(member.get("final_claim_id") or "")
        )
    evidences_by_claim: dict[str, list[str]] = defaultdict(list)
    for evidence in final_evidences:
        evidences_by_claim[str(evidence.get("final_claim_id") or "")].append(
            str(evidence.get("final_evidence_id") or "")
        )
    rows: list[dict[str, Any]] = []
    for cluster in clusters:
        cluster_id = cluster["cluster_id"]
        member_claim_ids = set(members_by_cluster.get(cluster_id, []))
        contradiction_relations = [
            row
            for row in relations
            if row.get("relation") == "CONTRADICT"
            and str(row.get("claim_a_id") or "") in member_claim_ids
            and str(row.get("claim_b_id") or "") in member_claim_ids
        ]
        if not contradiction_relations:
            continue
        detail = detail_by_cluster.get(cluster_id, {})
        focus_relation = contradiction_relations[0]
        left_claim = claim_by_id[focus_relation["claim_a_id"]]
        right_claim = claim_by_id[focus_relation["claim_b_id"]]
        side_a_papers = sorted({left_claim["paper_id"]})
        side_b_papers = sorted({right_claim["paper_id"]})
        rows.append(
            {
                "controversy_id": str(uuid4()),
                "run_id": run_id,
                "cluster_id": cluster_id,
                "side_a_summary": (
                    f"{left_claim['paper_id']}: {left_claim['claim_text']} "
                    f"(evidence refs: {', '.join(evidences_by_claim.get(left_claim['final_claim_id'], [])) or 'none'})"
                ),
                "side_b_summary": (
                    f"{right_claim['paper_id']}: {right_claim['claim_text']} "
                    f"(evidence refs: {', '.join(evidences_by_claim.get(right_claim['final_claim_id'], [])) or 'none'})"
                ),
                "current_resolution": (
                    f"Current contradiction remains unresolved. Relation explanation: {focus_relation['explanation']}"
                ),
                "quality_flags": [],
                "relation_ids": [row["relation_id"] for row in contradiction_relations],
                "final_claim_ids": [
                    row["claim_a_id"] for row in contradiction_relations
                ]
                + [row["claim_b_id"] for row in contradiction_relations],
                "paper_ids": sorted(set(side_a_papers + side_b_papers)),
                "cluster_summary": detail.get("representative_claim"),
            }
        )
    return {"controversy_reports_controversy_report_writing": rows}
