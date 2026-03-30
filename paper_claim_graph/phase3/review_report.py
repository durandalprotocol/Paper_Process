from __future__ import annotations

from typing import Any


def build_review_report(
    run_id: str,
    generated_at: str,
    manifest: dict[str, Any],
    claims_by_paper: dict[str, dict[str, Any]],
    evidences_by_paper: dict[str, dict[str, Any]],
    entities_by_paper: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    papers = []
    degraded_paper_count = 0
    rejected_claim_count = 0
    claims_without_evidence_count = 0
    entities_without_links_count = 0

    for paper in manifest["papers"]:
        paper_id = paper["paper_id"]
        claims_payload = claims_by_paper[paper_id]
        evidences_payload = evidences_by_paper[paper_id]
        entities_payload = entities_by_paper[paper_id]
        route = claims_payload.get("route", {})
        rejected_claims = claims_payload.get("rejected_claims", [])
        evidence_claim_ids = {
            str(item.get("claim_id") or "")
            for item in evidences_payload.get("items", [])
            if str(item.get("claim_id") or "")
        }
        claim_ids = {
            str(item.get("claim_id") or "")
            for item in claims_payload.get("items", [])
            if str(item.get("claim_id") or "")
        }
        claims_without_evidence = sorted(claim_ids - evidence_claim_ids)
        entities_without_links = [
            str(item.get("entity_id") or "")
            for item in entities_payload.get("items", [])
            if not (item.get("linked_claim_ids") or [])
        ]
        if route.get("degraded"):
            degraded_paper_count += 1
        rejected_claim_count += len(rejected_claims)
        claims_without_evidence_count += len(claims_without_evidence)
        entities_without_links_count += len(entities_without_links)
        papers.append(
            {
                "paper_id": paper_id,
                "route_degraded": bool(route.get("degraded")),
                "quality_flags": [
                    str(item)
                    for item in route.get("quality_flags", [])
                    if str(item).strip()
                ],
                "claim_count": len(claims_payload.get("items", [])),
                "evidence_count": len(evidences_payload.get("items", [])),
                "entity_count": len(entities_payload.get("items", [])),
                "claims_without_evidence": claims_without_evidence,
                "entities_without_links": entities_without_links,
                "rejected_claims": rejected_claims,
            }
        )

    notes = [
        "review_report is a current-scope audit bundle over extracted claims/evidences/entities.",
        "It exposes degraded routes, rejected claims, and reference gaps without claiming Phase1D human-equivalent review completeness.",
    ]
    if degraded_paper_count:
        notes.append("At least one paper remained on a degraded extraction route.")
    if rejected_claim_count:
        notes.append("Rejected claims were preserved for auditability.")

    return {
        "run_id": run_id,
        "phase": "phase3",
        "generated_at": generated_at,
        "papers": papers,
        "notes": notes,
        "summary": {
            "paper_count": len(papers),
            "degraded_paper_count": degraded_paper_count,
            "rejected_claim_count": rejected_claim_count,
            "claims_without_evidence_count": claims_without_evidence_count,
            "entities_without_links_count": entities_without_links_count,
        },
    }
