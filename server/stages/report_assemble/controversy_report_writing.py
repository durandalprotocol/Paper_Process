from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import uuid4


def build_controversy_reports(
    *,
    run_id: str,
    clusters: list[dict[str, Any]],
    cluster_details: list[dict[str, Any]],
    relations: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    claim_by_id = {row["final_claim_id"]: row for row in final_claims}
    detail_by_cluster = {row["cluster_id"]: row for row in cluster_details}
    contradiction_pairs = {
        (row["claim_a_id"], row["claim_b_id"]): row
        for row in relations
        if row.get("relation") == "CONTRADICT"
    }
    cluster_claim_ids: dict[str, list[str]] = defaultdict(list)
    for claim in final_claims:
        cluster_claim_ids[claim["claim_family_id"]].append(claim["final_claim_id"])
    rows: list[dict[str, Any]] = []
    for cluster in clusters:
        if cluster["cluster_type"] != "controversy":
            continue
        detail = detail_by_cluster.get(cluster["cluster_id"], {})
        supporting = detail.get("supporting_papers", [])
        contradicting = detail.get("contradicting_papers", [])
        resolution = (
            "evidence remains mixed and supports individualized target selection"
        )
        rows.append(
            {
                "controversy_id": str(uuid4()),
                "run_id": run_id,
                "cluster_id": cluster["cluster_id"],
                "side_a_summary": f"supporting papers: {', '.join(supporting) if supporting else 'none'}",
                "side_b_summary": f"contradicting papers: {', '.join(contradicting) if contradicting else 'none'}",
                "current_resolution": resolution,
                "quality_flags": [
                    "abstract_only_source",
                    "heuristic_controversy_summary",
                ],
            }
        )
    return {"controversy_reports_controversy_report_writing": rows}
