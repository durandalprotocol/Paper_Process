from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import uuid4


def build_cluster_details(
    *,
    run_id: str,
    clusters: list[dict[str, Any]],
    cluster_members: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
    final_evidences: list[dict[str, Any]],
    confidence_scores: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    claim_by_id = {row["final_claim_id"]: row for row in final_claims}
    confidence_by_claim = {row["final_claim_id"]: row for row in confidence_scores}
    evidence_by_claim: dict[str, list[dict[str, Any]]] = defaultdict(list)
    members_by_cluster: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for evidence in final_evidences:
        evidence_by_claim[str(evidence.get("final_claim_id") or "")].append(evidence)
    for member in cluster_members:
        members_by_cluster[str(member.get("cluster_id") or "")].append(member)
    details: list[dict[str, Any]] = []
    paper_details: list[dict[str, Any]] = []
    for cluster in clusters:
        cluster_id = cluster["cluster_id"]
        members = members_by_cluster.get(cluster_id, [])
        ranked_claims = sorted(
            (claim_by_id[item["final_claim_id"]] for item in members),
            key=lambda row: confidence_by_claim[row["final_claim_id"]][
                "global_confidence"
            ],
            reverse=True,
        )
        if not ranked_claims:
            continue
        anchor_claim_id = str(
            cluster.get("anchor_claim_id") or ranked_claims[0]["final_claim_id"]
        )
        representative = next(
            (row for row in ranked_claims if row["final_claim_id"] == anchor_claim_id),
            ranked_claims[0],
        )
        side_map = dict(cluster.get("side_map") or {})
        supporting_papers = sorted(
            {
                row["paper_id"]
                for row in ranked_claims
                if side_map.get(row["final_claim_id"], "side_a") == "side_a"
            }
        )
        contradicting_papers = sorted(
            {
                row["paper_id"]
                for row in ranked_claims
                if side_map.get(row["final_claim_id"], "side_a") == "side_b"
            }
        )
        details.append(
            {
                "cluster_id": cluster_id,
                "run_id": run_id,
                "representative_claim": representative["claim_text"],
                "summary_type": cluster["cluster_type"],
                "direction": representative["direction"],
                "aggregate_confidence": cluster["aggregate_confidence"],
                "supporting_papers": supporting_papers,
                "contradicting_papers": contradicting_papers,
                "representative_evidence_refs": [
                    row["final_evidence_id"]
                    for row in evidence_by_claim.get(
                        representative["final_claim_id"], []
                    )
                ],
                "key_entities": representative["outcomes"]
                + representative["drugs"]
                + representative["populations"],
                "quality_flags": list(cluster.get("quality_flags") or []),
            }
        )
        best_claim_by_paper: dict[str, dict[str, Any]] = {}
        for claim in ranked_claims:
            paper_id = claim["paper_id"]
            current_best = best_claim_by_paper.get(paper_id)
            if (
                current_best is None
                or confidence_by_claim[claim["final_claim_id"]]["global_confidence"]
                > confidence_by_claim[current_best["final_claim_id"]][
                    "global_confidence"
                ]
            ):
                best_claim_by_paper[paper_id] = claim
        for claim in best_claim_by_paper.values():
            paper_details.append(
                {
                    "id": str(uuid4()),
                    "run_id": run_id,
                    "cluster_id": cluster_id,
                    "paper_id": claim["paper_id"],
                    "claim_text": claim["claim_text"],
                    "exact_quote": claim["exact_quote"],
                    "study_design": claim["study_design"],
                    "evidence_level": claim["evidence_level"],
                    "final_claim_id": claim["final_claim_id"],
                }
            )
    return {
        "cluster_details_representative_claim_writing": details,
        "cluster_paper_details_representative_claim_writing": paper_details,
    }
