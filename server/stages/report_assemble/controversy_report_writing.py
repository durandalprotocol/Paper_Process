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
        relation_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for relation in contradiction_relations:
            relation_groups[_group_signature(relation)].append(relation)
        detail = detail_by_cluster.get(cluster_id, {})
        for grouped_relations in relation_groups.values():
            side_a, side_b = _build_sides(
                grouped_relations, claim_by_id, evidences_by_claim
            )
            rows.append(
                {
                    "controversy_id": str(uuid4()),
                    "run_id": run_id,
                    "cluster_id": cluster_id,
                    "side_a_summary": _side_summary(side_a),
                    "side_b_summary": _side_summary(side_b),
                    "current_resolution": _current_resolution(grouped_relations),
                    "quality_flags": [],
                    "relation_ids": [row["relation_id"] for row in grouped_relations],
                    "final_claim_ids": sorted(
                        side_a["claim_ids"] | side_b["claim_ids"]
                    ),
                    "paper_ids": sorted(side_a["paper_ids"] | side_b["paper_ids"]),
                    "cluster_summary": detail.get("representative_claim"),
                }
            )
    return {"controversy_reports_controversy_report_writing": rows}


def _group_signature(relation: dict[str, Any]) -> str:
    comparison = relation.get("dimension_comparison") or {}
    contradiction_type = str(
        relation.get("contradiction_type") or "general_contradiction"
    )
    focus = str(
        comparison.get("left_focus") or comparison.get("left_family") or "unknown"
    )
    population = ",".join(comparison.get("shared_populations") or []) or "all"
    return f"{contradiction_type}::{focus}::{population}"


def _build_sides(
    grouped_relations: list[dict[str, Any]],
    claim_by_id: dict[str, dict[str, Any]],
    evidences_by_claim: dict[str, list[str]],
) -> tuple[dict[str, set[str] | str], dict[str, set[str] | str]]:
    buckets: dict[str, dict[str, set[str] | str]] = {}
    for relation in grouped_relations:
        comparison = relation.get("dimension_comparison") or {}
        for side, claim_id_key, mode_key, polarity_key in (
            ("a", "claim_a_id", "left_mode", "left_polarity"),
            ("b", "claim_b_id", "right_mode", "right_polarity"),
        ):
            claim_id = str(relation.get(claim_id_key) or "")
            claim = claim_by_id.get(claim_id)
            if not claim:
                continue
            bucket_key = f"{comparison.get(mode_key) or 'mode'}::{comparison.get(polarity_key) or 'polarity'}"
            bucket = buckets.setdefault(
                bucket_key,
                {
                    "label": bucket_key,
                    "claim_ids": set(),
                    "paper_ids": set(),
                    "evidence_refs": set(),
                    "texts": set(),
                },
            )
            bucket["claim_ids"].add(claim_id)
            bucket["paper_ids"].add(str(claim.get("paper_id") or ""))
            bucket["texts"].add(str(claim.get("claim_text") or ""))
            for evidence_id in evidences_by_claim.get(claim_id, []):
                bucket["evidence_refs"].add(evidence_id)
    ranked_buckets = sorted(
        buckets.values(),
        key=lambda item: (len(item["paper_ids"]), len(item["claim_ids"])),
        reverse=True,
    )
    if len(ranked_buckets) == 1:
        ranked_buckets.append(
            {
                "label": "opposing_side::conditional",
                "claim_ids": set(),
                "paper_ids": set(),
                "evidence_refs": set(),
                "texts": set(),
            }
        )
    return ranked_buckets[0], ranked_buckets[1]


def _side_summary(side: dict[str, set[str] | str]) -> str:
    texts = sorted(side["texts"])
    evidence_refs = sorted(side["evidence_refs"])
    papers = sorted(side["paper_ids"])
    label = str(side["label"])
    claim_text = texts[0] if texts else "no representative claim"
    refs_text = ", ".join(evidence_refs[:5]) or "none"
    return f"{label}; papers={', '.join(papers) or 'none'}; representative={claim_text}; evidence refs={refs_text}"


def _current_resolution(grouped_relations: list[dict[str, Any]]) -> str:
    comparison = grouped_relations[0].get("dimension_comparison") or {}
    focus = (
        comparison.get("left_focus") or comparison.get("left_family") or "same focus"
    )
    contradiction_type = (
        grouped_relations[0].get("contradiction_type") or "contradiction"
    )
    explanations = [str(row.get("explanation") or "") for row in grouped_relations[:2]]
    return (
        f"Unresolved {contradiction_type} around {focus}. "
        f"Core relation evidence: {' | '.join(explanations)}"
    )
