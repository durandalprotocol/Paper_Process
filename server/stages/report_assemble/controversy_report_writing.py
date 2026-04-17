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
    rows_by_signature: dict[str, dict[str, Any]] = {}
    blockers: list[dict[str, Any]] = []
    for cluster in clusters:
        if cluster.get("cluster_type") != "controversy":
            continue
        cluster_id = cluster["cluster_id"]
        member_claim_ids = set(members_by_cluster.get(cluster_id, []))
        controversy_relations = [
            row
            for row in relations
            if _is_auditable_controversy_relation(row, claim_by_id)
            and str(row.get("claim_a_id") or "") in member_claim_ids
            and str(row.get("claim_b_id") or "") in member_claim_ids
        ]
        if not controversy_relations:
            continue
        side_basis = dict(cluster.get("side_basis") or {})
        side_a, side_b = _build_side_payloads(
            member_claim_ids=member_claim_ids,
            side_basis=side_basis,
            claim_by_id=claim_by_id,
            evidences_by_claim=evidences_by_claim,
        )
        blocker_reason = _controversy_blocker_reason(side_a=side_a, side_b=side_b)
        if blocker_reason is not None:
            blockers.append(
                {
                    "blocker_id": str(uuid4()),
                    "run_id": run_id,
                    "cluster_id": cluster_id,
                    "blocker_status": "controversy_not_auditable",
                    "failure_reason": blocker_reason,
                    "side_a_claim_ids": sorted(side_a["claim_ids"]),
                    "side_b_claim_ids": sorted(side_b["claim_ids"]),
                    "side_a_paper_ids": sorted(side_a["paper_ids"]),
                    "side_b_paper_ids": sorted(side_b["paper_ids"]),
                    "side_a_evidence_refs": sorted(side_a["evidence_refs"]),
                    "side_b_evidence_refs": sorted(side_b["evidence_refs"]),
                    "relation_ids": [
                        row["relation_id"] for row in controversy_relations
                    ],
                    "stable_controversy_signature": str(
                        cluster.get("stable_controversy_signature")
                        or _member_signature(member_claim_ids, claim_by_id)
                    ),
                }
            )
            continue
        detail = detail_by_cluster.get(cluster_id, {})
        relation_ids = [row["relation_id"] for row in controversy_relations]
        stable_signature = str(
            cluster.get("stable_controversy_signature")
            or _member_signature(member_claim_ids, claim_by_id)
        )
        existing = rows_by_signature.get(stable_signature)
        if existing is not None:
            existing["relation_ids"] = sorted(
                set(existing["relation_ids"]) | set(relation_ids)
            )
            existing["source_cluster_ids"] = sorted(
                set(existing["source_cluster_ids"]) | {cluster_id}
            )
            existing["quality_flags"] = sorted(
                set(existing["quality_flags"])
                | {"deduped_repeated_controversy_cluster"}
            )
            continue
        rows_by_signature[stable_signature] = {
            "controversy_id": str(uuid4()),
            "run_id": run_id,
            "cluster_id": cluster_id,
            "side_a_summary": _side_summary("side_a", side_a),
            "side_b_summary": _side_summary("side_b", side_b),
            "current_resolution": _current_resolution(controversy_relations),
            "quality_flags": list(cluster.get("quality_flags") or []),
            "relation_ids": relation_ids,
            "final_claim_ids": sorted(side_a["claim_ids"] | side_b["claim_ids"]),
            "paper_ids": sorted(side_a["paper_ids"] | side_b["paper_ids"]),
            "evidence_refs": sorted(side_a["evidence_refs"] | side_b["evidence_refs"]),
            "side_basis": side_basis,
            "cluster_summary": detail.get("representative_claim"),
            "stable_controversy_signature": stable_signature,
            "source_cluster_ids": [cluster_id],
            "member_signature": _member_signature(member_claim_ids, claim_by_id),
        }
    return {
        "controversy_reports_controversy_report_writing": list(
            rows_by_signature.values()
        ),
        "controversy_report_blockers": blockers,
    }


def _build_side_payloads(
    *,
    member_claim_ids: set[str],
    side_basis: dict[str, dict[str, Any]],
    claim_by_id: dict[str, dict[str, Any]],
    evidences_by_claim: dict[str, list[str]],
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
    side_lookup = {
        claim_id: "side_a"
        for claim_id in ((side_basis.get("side_a") or {}).get("claim_ids") or [])
    }
    side_lookup.update(
        {
            claim_id: "side_b"
            for claim_id in ((side_basis.get("side_b") or {}).get("claim_ids") or [])
        }
    )
    for claim_id in member_claim_ids:
        side = side_lookup.get(claim_id, "side_a")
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
    return payloads["side_a"], payloads["side_b"]


def _side_summary(label: str, side: dict[str, set[str]]) -> str:
    texts = sorted(side["texts"])
    representative = texts[0] if texts else "no representative claim"
    additional = "; ".join(texts[1:3])
    return (
        f"{label} is supported by {len(side['claim_ids'])} claims from "
        f"{len(side['paper_ids'])} papers ({', '.join(sorted(side['paper_ids'])) or 'none'}). "
        f"Representative position: {representative}. "
        f"Additional bounded support: {additional or 'no secondary representative available'}. "
        f"Evidence refs: {', '.join(sorted(side['evidence_refs'])[:5]) or 'none'}."
    )


def _current_resolution(controversy_relations: list[dict[str, Any]]) -> str:
    anchors: list[str] = []
    reasons: list[str] = []
    refinement_axes: list[str] = []
    relation_types: list[str] = []
    for relation in controversy_relations:
        comparison = relation.get("dimension_comparison") or {}
        formal_boundary = comparison.get("formal_boundary") or {}
        anchor = str(comparison.get("question_signature") or "")
        if anchor and anchor not in anchors:
            anchors.append(anchor)
        relation_type = str(relation.get("relation") or "")
        if relation_type and relation_type not in relation_types:
            relation_types.append(relation_type)
        for reason in comparison.get("difference_reasons") or []:
            if reason not in reasons:
                reasons.append(reason)
        for item in formal_boundary.get("refinement_axes") or []:
            if item not in refinement_axes:
                refinement_axes.append(item)
    reason_text = (
        ", ".join(reasons[:4])
        or "no structured difference identified beyond opposing claim text"
    )
    refinement_text = (
        ", ".join(refinement_axes[:4]) or "no extra refinement axis recorded"
    )
    return (
        f"Unresolved controversy around {', '.join(anchors) or 'shared clinical question'}. "
        f"The competing sides remain inside the same formal question set after relation-layer boundary review across relations {', '.join(relation_types) or 'unknown'}. "
        f"Most visible conditional differences are: {reason_text}. Additional refinement axes: {refinement_text}."
    )


def _controversy_blocker_reason(
    *, side_a: dict[str, set[str]], side_b: dict[str, set[str]]
) -> str | None:
    for label, side in (("side_a", side_a), ("side_b", side_b)):
        if not side["claim_ids"]:
            return f"{label}_missing_claim_basis"
        if not side["paper_ids"]:
            return f"{label}_missing_paper_basis"
        if not side["evidence_refs"]:
            return f"{label}_missing_evidence_basis"
    return None


def _is_auditable_contradiction(relation: dict[str, Any]) -> bool:
    explanation = " ".join(str(relation.get("explanation") or "").lower().split())
    if not explanation:
        return True
    return not any(
        marker in explanation
        for marker in (
            "not directionally incompatible",
            "directionally compatible",
            "better captured as refine",
            "better captured as agree",
        )
    )


def _is_auditable_controversy_relation(
    relation: dict[str, Any], claim_by_id: dict[str, dict[str, Any]]
) -> bool:
    relation_type = str(relation.get("relation") or "")
    if relation_type == "CONTRADICT":
        return _is_auditable_contradiction(relation)
    if relation_type != "REFINE":
        return False
    left_claim = claim_by_id.get(str(relation.get("claim_a_id") or "")) or {}
    right_claim = claim_by_id.get(str(relation.get("claim_b_id") or "")) or {}
    directions = {
        str(left_claim.get("direction") or ""),
        str(right_claim.get("direction") or ""),
    }
    return directions == {"supportive", "contradictory"}


def _member_signature(
    member_claim_ids: set[str], claim_by_id: dict[str, dict[str, Any]]
) -> str:
    entries: list[str] = []
    for claim_id in sorted(member_claim_ids):
        claim = claim_by_id.get(claim_id) or {}
        entries.append(
            "|".join(
                [
                    str(claim.get("paper_id") or ""),
                    str(claim.get("claim_role") or ""),
                    str(claim.get("source_scope") or ""),
                    str(claim.get("direction") or ""),
                    str(claim.get("claim_text") or "").strip().lower(),
                ]
            )
        )
    return "||".join(entries)
