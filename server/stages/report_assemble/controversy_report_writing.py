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
        if cluster.get("cluster_type") != "controversy":
            continue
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
        side_map = dict(cluster.get("side_map") or {})
        side_a, side_b = _build_side_payloads(
            member_claim_ids=member_claim_ids,
            side_map=side_map,
            claim_by_id=claim_by_id,
            evidences_by_claim=evidences_by_claim,
            contradiction_relations=contradiction_relations,
        )
        detail = detail_by_cluster.get(cluster_id, {})
        relation_ids = [row["relation_id"] for row in contradiction_relations]
        rows.append(
            {
                "controversy_id": str(uuid4()),
                "run_id": run_id,
                "cluster_id": cluster_id,
                "side_a_summary": _side_summary("side_a", side_a),
                "side_b_summary": _side_summary("side_b", side_b),
                "current_resolution": _current_resolution(contradiction_relations),
                "quality_flags": list(cluster.get("quality_flags") or []),
                "relation_ids": relation_ids,
                "final_claim_ids": sorted(side_a["claim_ids"] | side_b["claim_ids"]),
                "paper_ids": sorted(side_a["paper_ids"] | side_b["paper_ids"]),
                "evidence_refs": sorted(
                    side_a["evidence_refs"] | side_b["evidence_refs"]
                ),
                "cluster_summary": detail.get("representative_claim"),
            }
        )
    return {"controversy_reports_controversy_report_writing": rows}


def _build_side_payloads(
    *,
    member_claim_ids: set[str],
    side_map: dict[str, str],
    claim_by_id: dict[str, dict[str, Any]],
    evidences_by_claim: dict[str, list[str]],
    contradiction_relations: list[dict[str, Any]],
) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    payloads = {
        "side_a": {
            "claim_ids": set(),
            "paper_ids": set(),
            "evidence_refs": set(),
            "texts": set(),
        },
        "side_b": {
            "claim_ids": set(),
            "paper_ids": set(),
            "evidence_refs": set(),
            "texts": set(),
        },
    }
    for claim_id in member_claim_ids:
        side = side_map.get(claim_id, "side_a")
        if side not in payloads:
            side = "side_b"
        claim = claim_by_id.get(claim_id)
        if not claim:
            continue
        payloads[side]["claim_ids"].add(claim_id)
        payloads[side]["paper_ids"].add(str(claim.get("paper_id") or ""))
        payloads[side]["texts"].add(str(claim.get("claim_text") or ""))
        for evidence_id in evidences_by_claim.get(claim_id, []):
            payloads[side]["evidence_refs"].add(evidence_id)
    if not payloads["side_b"]["claim_ids"] and contradiction_relations:
        fallback_side_a = {
            str(relation.get("claim_a_id") or "")
            for relation in contradiction_relations
        }
        fallback_side_b = {
            str(relation.get("claim_b_id") or "")
            for relation in contradiction_relations
        }
        payloads["side_a"] = {
            "claim_ids": set(),
            "paper_ids": set(),
            "evidence_refs": set(),
            "texts": set(),
        }
        payloads["side_b"] = {
            "claim_ids": set(),
            "paper_ids": set(),
            "evidence_refs": set(),
            "texts": set(),
        }
        for claim_id in sorted(member_claim_ids):
            if claim_id in fallback_side_b and claim_id not in fallback_side_a:
                side = "side_b"
            else:
                side = "side_a"
            claim = claim_by_id.get(claim_id)
            if not claim:
                continue
            payloads[side]["claim_ids"].add(claim_id)
            payloads[side]["paper_ids"].add(str(claim.get("paper_id") or ""))
            payloads[side]["texts"].add(str(claim.get("claim_text") or ""))
            for evidence_id in evidences_by_claim.get(claim_id, []):
                payloads[side]["evidence_refs"].add(evidence_id)
    return payloads["side_a"], payloads["side_b"]


def _side_summary(label: str, side: dict[str, set[str]]) -> str:
    texts = sorted(side["texts"])
    representative = texts[0] if texts else "no representative claim"
    return (
        f"{label}; papers={', '.join(sorted(side['paper_ids'])) or 'none'}; "
        f"claim_ids={', '.join(sorted(side['claim_ids'])) or 'none'}; "
        f"representative={representative}; "
        f"evidence refs={', '.join(sorted(side['evidence_refs'])[:5]) or 'none'}"
    )


def _current_resolution(contradiction_relations: list[dict[str, Any]]) -> str:
    anchors: list[str] = []
    reasons: list[str] = []
    basis_evidence: list[str] = []
    for relation in contradiction_relations:
        comparison = relation.get("dimension_comparison") or {}
        anchor = str(comparison.get("semantic_anchor") or "")
        if anchor and anchor not in anchors:
            anchors.append(anchor)
        for reason in comparison.get("difference_reasons") or []:
            if reason not in reasons:
                reasons.append(reason)
        for item in comparison.get("basis_evidence") or []:
            if item not in basis_evidence:
                basis_evidence.append(item)
    reason_text = (
        ", ".join(reasons[:4])
        or "no structured difference identified beyond opposing claim text"
    )
    basis_text = ", ".join(basis_evidence[:4]) or "shared authoritative question basis"
    return (
        f"Unresolved contradiction around {', '.join(anchors) or 'shared clinical question'}. "
        f"The competing sides remain inside the same formal question set because they share {basis_text}. "
        f"Most visible conditional differences are: {reason_text}."
    )
