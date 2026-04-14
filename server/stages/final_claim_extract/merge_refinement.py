from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import uuid4


def build_merge_refinement_outputs(
    *,
    run_id: str,
    raw_claims: list[dict[str, Any]],
    evidence_candidates: list[dict[str, Any]],
    intra_clusters: list[dict[str, Any]],
    intra_cluster_members: list[dict[str, Any]],
    cross_clusters: list[dict[str, Any]],
    cross_cluster_members: list[dict[str, Any]],
    cluster_recalls: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    raw_claim_by_id = {str(row.get("raw_claim_id") or ""): row for row in raw_claims}
    evidence_by_claim: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for evidence in evidence_candidates:
        evidence_by_claim[str(evidence.get("raw_claim_id") or "")].append(evidence)

    cross_clusters_by_raw_claim: dict[str, list[str]] = defaultdict(list)
    for row in cross_cluster_members:
        cross_clusters_by_raw_claim[str(row.get("raw_claim_id") or "")].append(
            str(row.get("cross_cluster_id") or "")
        )
    recall_rows_by_cross_cluster: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in cluster_recalls:
        recall_rows_by_cross_cluster[str(row.get("cross_cluster_id") or "")].append(row)

    members_by_intra_cluster: dict[str, list[str]] = defaultdict(list)
    for row in intra_cluster_members:
        members_by_intra_cluster[str(row.get("intra_cluster_id") or "")].append(
            str(row.get("raw_claim_id") or "")
        )

    merged_claims: list[dict[str, Any]] = []
    merged_sources: list[dict[str, Any]] = []
    for intra_cluster in intra_clusters:
        intra_cluster_id = str(intra_cluster.get("intra_cluster_id") or "")
        member_ids = [
            raw_claim_id
            for raw_claim_id in members_by_intra_cluster.get(intra_cluster_id, [])
            if raw_claim_id in raw_claim_by_id
        ]
        if not member_ids:
            continue
        member_claims = [raw_claim_by_id[raw_claim_id] for raw_claim_id in member_ids]
        anchor_claim = max(
            member_claims,
            key=lambda row: (
                _provider_priority(str(row.get("provider_tier") or "")),
                len(str(row.get("claim_text") or "")),
            ),
        )
        merged_claim_id = str(uuid4())
        related_cross_clusters = sorted(
            {
                cross_cluster_id
                for raw_claim_id in member_ids
                for cross_cluster_id in cross_clusters_by_raw_claim.get(
                    raw_claim_id, []
                )
                if cross_cluster_id
            }
        )
        related_recalls = [
            recall
            for cross_cluster_id in related_cross_clusters
            for recall in recall_rows_by_cross_cluster.get(cross_cluster_id, [])
        ]
        merged_claims.append(
            {
                "merged_claim_id": merged_claim_id,
                "run_id": run_id,
                "paper_id": anchor_claim["paper_id"],
                "merged_claim_text": str(anchor_claim.get("claim_text") or ""),
                "claim_type": anchor_claim.get("claim_type"),
                "direction": anchor_claim.get("direction"),
                "evidence_level": _evidence_level(member_claims),
                "source_signature": "|".join(sorted(member_ids)),
                "source_raw_claim_ids": member_ids,
                "evidence_refs": sorted(
                    {
                        str(evidence.get("evidence_id") or "")
                        for raw_claim_id in member_ids
                        for evidence in evidence_by_claim.get(raw_claim_id, [])
                    }
                ),
                "merge_reason": {
                    "intra_cluster_id": intra_cluster_id,
                    "cross_cluster_ids": related_cross_clusters,
                    "recall_count": len(related_recalls),
                },
                "quality_flags": [],
                "sig_flag": anchor_claim.get("sig_flag"),
                "exact_quote": anchor_claim.get("exact_quote"),
                "provider_tier": anchor_claim.get("provider_tier"),
                "section_type": anchor_claim.get("section_type"),
            }
        )
        for raw_claim_id in member_ids:
            merged_sources.append(
                {
                    "merged_claim_id": merged_claim_id,
                    "source_type": "raw_claim",
                    "source_id": raw_claim_id,
                    "source_role": "merged_member",
                    "note": f"intra_cluster_id={intra_cluster_id}",
                }
            )
        for cross_cluster_id in related_cross_clusters:
            merged_sources.append(
                {
                    "merged_claim_id": merged_claim_id,
                    "source_type": "cross_cluster",
                    "source_id": cross_cluster_id,
                    "source_role": "semantic_peer_context",
                    "note": f"recall_count={len(recall_rows_by_cross_cluster.get(cross_cluster_id, []))}",
                }
            )

    return {
        "merged_claims_merge_refinement": merged_claims,
        "merged_claim_sources_merge_refinement": merged_sources,
    }


def _provider_priority(provider_tier: str) -> int:
    return {"quote_grounded": 2, "rule_based": 1}.get(provider_tier, 0)


def _evidence_level(member_claims: list[dict[str, Any]]) -> str:
    if any(
        str(row.get("provider_tier") or "") == "quote_grounded" for row in member_claims
    ):
        if any(
            str(row.get("section_type") or "").lower()
            in {"results", "discussion", "conclusion", "body"}
            for row in member_claims
        ):
            return "structured_full_text"
        return "quoted_result"
    return "abstract_only"
