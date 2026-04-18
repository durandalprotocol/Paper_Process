from __future__ import annotations

from collections import defaultdict
from typing import Any

from server.core.stable_ids import stable_uuid
from server.stages.final_claim_extract.claim_normalization import (
    assess_claim_text_publishability,
    detect_parallel_claim_bundle,
)
from server.stages.final_claim_extract.claim_semantics import generic_focus_signature
from server.stages.final_claim_extract.claim_semantics import canonical_claim_surface
from server.stages.final_claim_extract.warning_signal_contract import (
    merge_warning_signals,
    normalize_warning_signals,
)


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
        member_ids = sorted(
            [
            raw_claim_id
            for raw_claim_id in members_by_intra_cluster.get(intra_cluster_id, [])
            if raw_claim_id in raw_claim_by_id
            ]
        )
        if not member_ids:
            continue
        member_claims = [raw_claim_by_id[raw_claim_id] for raw_claim_id in member_ids]
        publishable_claims = [
            row
            for row in member_claims
            if assess_claim_text_publishability(str(row.get("claim_text") or ""))[
                "publishable"
            ]
            and not detect_parallel_claim_bundle(str(row.get("claim_text") or ""))
        ]
        anchor_pool = publishable_claims or member_claims
        anchor_claim = max(anchor_pool, key=_anchor_priority)
        merged_claim_id = stable_uuid(
            "merged_claim",
            anchor_claim.get("paper_id"),
            sorted(member_ids),
        )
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
        quality_flags = []
        focus_signatures = {
            _merge_focus_signature(str(row.get("claim_text") or ""))
            for row in member_claims
        }
        if len({item for item in focus_signatures if item}) > 1:
            quality_flags.append("merge_unresolved:heterogeneous_focus")
        if not publishable_claims:
            quality_flags.append("merge_unresolved:no_publishable_anchor")
        upstream_warning_signals = merge_warning_signals(
            *[
                normalize_warning_signals(
                    member_claim.get("warning_signals") or [],
                    source_module="WideRecall",
                    source_object_type="raw_claims_wide_recall",
                    source_object_id=member_claim.get("raw_claim_id"),
                    evidence_refs=[member_claim.get("raw_claim_id")],
                )
                for member_claim in member_claims
            ]
        )
        merge_warning_signals_structured = normalize_warning_signals(
            quality_flags,
            source_module="MergeRefinement",
            source_object_type="merged_claims_merge_refinement",
            source_object_id=merged_claim_id,
            evidence_refs=member_ids,
        )
        merged_claims.append(
            {
                "merged_claim_id": merged_claim_id,
                "run_id": run_id,
                "paper_id": anchor_claim["paper_id"],
                "merged_claim_text": canonical_claim_surface(
                    anchor_claim.get("claim_text") or ""
                ),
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
                "warning_signals": merge_warning_signals(
                    upstream_warning_signals,
                    merge_warning_signals_structured,
                ),
                "quality_flags": quality_flags,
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


def _section_priority(section_type: str) -> int:
    normalized = section_type.strip().lower()
    return {
        "conclusion": 5,
        "results": 4,
        "discussion": 3,
        "body": 3,
        "other": 2,
        "abstract": 2,
        "intro": 1,
        "introduction": 1,
    }.get(normalized, 0)


def _anchor_priority(row: dict[str, Any]) -> tuple[int, int, int, int]:
    claim_text = str(row.get("claim_text") or "")
    publishability = assess_claim_text_publishability(claim_text)
    bundle_penalty = 0 if not detect_parallel_claim_bundle(claim_text) else -1
    cleaned_length = len(publishability["cleaned_text"] or claim_text)
    return (
        1 if publishability["publishable"] else 0,
        bundle_penalty,
        _section_priority(str(row.get("section_type") or "")),
        _provider_priority(str(row.get("provider_tier") or "")) * 1000 + cleaned_length,
    )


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


def _merge_focus_signature(claim_text: str) -> str:
    return generic_focus_signature(claim_text)
