from __future__ import annotations

from collections import defaultdict
from typing import Any

from paper_claim_graph.controlled_enums import normalize_entity_type
from paper_claim_graph.relation_contract import build_claim_record


def _normalize_entity_payload(entity: dict[str, Any]) -> dict[str, Any]:
    projected = dict(entity)
    entity_type = normalize_entity_type(projected.get("entity_type"))
    if not entity_type:
        raise ValueError(
            f"Illegal entity_type in final output: {projected.get('entity_type')} for {projected.get('canonical_name') or projected.get('entity_id')}"
        )
    projected["entity_type"] = entity_type
    return projected


def _audit_section_contract(
    cluster: dict[str, Any], paper_ids: set[str]
) -> dict[str, Any]:
    section_contract = cluster.get("section_contract") or {}
    support = [
        str(item.get("paper_id") or "")
        for item in section_contract.get("supporting_papers", [])
    ]
    oppose = [
        str(item.get("paper_id") or "")
        for item in section_contract.get("opposing_papers", [])
    ]
    absent = [
        str(item.get("paper_id") or "")
        for item in section_contract.get("unrelated_or_absent_papers", [])
    ]
    assigned = [paper_id for paper_id in [*support, *oppose, *absent] if paper_id]
    duplicate_paper_ids = sorted(
        paper_id for paper_id in set(assigned) if assigned.count(paper_id) > 1
    )
    missing_paper_ids = sorted(paper_ids - set(assigned))
    unknown_paper_ids = sorted(
        paper_id for paper_id in set(assigned) if paper_id not in paper_ids
    )
    return {
        "cluster_id": int(cluster.get("cluster_id") or 0),
        "supporting_paper_count": len(support),
        "opposing_paper_count": len(oppose),
        "absent_paper_count": len(absent),
        "duplicate_paper_ids": duplicate_paper_ids,
        "missing_paper_ids": missing_paper_ids,
        "unknown_paper_ids": unknown_paper_ids,
        "coverage_passed": not any(
            [duplicate_paper_ids, missing_paper_ids, unknown_paper_ids]
        ),
    }


def build_final_output(
    run_id: str,
    generated_at: str,
    manifest: dict[str, Any],
    claims_by_paper: dict[str, dict[str, Any]],
    evidences_by_paper: dict[str, dict[str, Any]],
    entities_by_paper: dict[str, dict[str, Any]],
    relations: dict[str, Any],
    confidence: dict[str, Any],
    clusters: dict[str, Any],
    matrix: dict[str, Any],
    report: dict[str, Any],
    review_report: dict[str, Any],
) -> dict[str, Any]:
    claim_confidence = {
        str(item.get("claim_id") or ""): float(item.get("final_confidence") or 0.0)
        for item in confidence.get("items", [])
    }
    authoritative_claim_ids: set[str] = set()
    for paper in manifest["papers"]:
        paper_id = paper["paper_id"]
        for item in claims_by_paper[paper_id].get("items", []):
            record = build_claim_record(paper_id, item)
            if str(item.get("claim_text") or "").strip() and record.get(
                "relation_authority_included"
            ):
                authoritative_claim_ids.add(str(item.get("claim_id") or ""))
    evidence_ids_by_claim: defaultdict[str, list[str]] = defaultdict(list)
    entity_ids_by_claim: defaultdict[str, list[str]] = defaultdict(list)
    cluster_ids_by_claim: defaultdict[str, list[int]] = defaultdict(list)

    claims: list[dict[str, Any]] = []
    evidences: list[dict[str, Any]] = []
    entities: list[dict[str, Any]] = []

    for paper in manifest["papers"]:
        paper_id = paper["paper_id"]
        for item in evidences_by_paper[paper_id].get("items", []):
            claim_id = str(item.get("claim_id") or "")
            if claim_id not in authoritative_claim_ids:
                continue
            evidence = {**item, "paper_id": paper_id}
            evidences.append(evidence)
            if claim_id:
                evidence_ids_by_claim[claim_id].append(
                    str(item.get("evidence_id") or "")
                )
        for item in entities_by_paper[paper_id].get("items", []):
            filtered_claim_ids = [
                str(claim_id or "")
                for claim_id in item.get("linked_claim_ids", []) or []
                if str(claim_id or "") in authoritative_claim_ids
            ]
            if not filtered_claim_ids:
                continue
            entity = _normalize_entity_payload({**item, "paper_id": paper_id})
            entity["linked_claim_ids"] = filtered_claim_ids
            entities.append(entity)
            for claim_id_text in filtered_claim_ids:
                entity_ids_by_claim[claim_id_text].append(
                    str(item.get("entity_id") or "")
                )
        for item in claims_by_paper[paper_id].get("items", []):
            claim_id = str(item.get("claim_id") or "")
            if claim_id not in authoritative_claim_ids:
                continue
            claims.append(
                {
                    **item,
                    "paper_id": paper_id,
                    "final_confidence": round(claim_confidence.get(claim_id, 0.0), 3),
                    "evidence_ids": [
                        evidence_id
                        for evidence_id in evidence_ids_by_claim.get(claim_id, [])
                        if evidence_id
                    ],
                    "entity_ids": [
                        entity_id
                        for entity_id in entity_ids_by_claim.get(claim_id, [])
                        if entity_id
                    ],
                }
            )

    for cluster in clusters.get("clusters", []):
        cluster_id = int(cluster.get("cluster_id") or 0)
        for claim_id in cluster.get("claim_ids", []) or []:
            claim_id_text = str(claim_id or "")
            if claim_id_text and cluster_id > 0:
                cluster_ids_by_claim[claim_id_text].append(cluster_id)
    for claim in claims:
        claim["cluster_ids"] = cluster_ids_by_claim.get(claim["claim_id"], [])
    claims_without_cluster = [
        str(item.get("claim_id") or "")
        for item in claims
        if not item.get("cluster_ids")
    ]

    claim_ids = {
        str(item.get("claim_id") or "") for item in claims if item.get("claim_id")
    }
    filtered_relations = [
        item
        for item in relations.get("items", [])
        if str(item.get("source_claim_id") or "") in claim_ids
        and str(item.get("target_claim_id") or "") in claim_ids
    ]
    paper_ids = {paper["paper_id"] for paper in manifest["papers"]}
    cluster_id_set = {
        int(item.get("cluster_id") or 0)
        for item in clusters.get("clusters", [])
        if int(item.get("cluster_id") or 0) > 0
    }
    dangling_evidence_ids = [
        str(item.get("evidence_id") or "")
        for item in evidences
        if str(item.get("claim_id") or "") not in claim_ids
    ]
    dangling_entity_links = sorted(
        {
            str(claim_id)
            for item in entities
            for claim_id in item.get("linked_claim_ids", []) or []
            if str(claim_id or "") and str(claim_id or "") not in claim_ids
        }
    )
    dangling_relation_ids = [
        str(item.get("relation_id") or "")
        for item in filtered_relations
        if str(item.get("source_claim_id") or "") not in claim_ids
        or str(item.get("target_claim_id") or "") not in claim_ids
    ]
    dangling_cluster_claim_ids = sorted(
        {
            str(claim_id)
            for item in clusters.get("clusters", [])
            for claim_id in item.get("claim_ids", []) or []
            if str(claim_id or "") and str(claim_id or "") not in claim_ids
        }
    )
    dangling_cluster_paper_ids = sorted(
        {
            str(paper_id)
            for item in clusters.get("clusters", [])
            for paper_id in item.get("paper_ids", []) or []
            if str(paper_id or "") and str(paper_id or "") not in paper_ids
        }
    )
    dangling_matrix_cluster_ids = sorted(
        {
            int(item.get("cluster_id") or 0)
            for item in matrix.get("rows", [])
            if int(item.get("cluster_id") or 0) not in cluster_id_set
        }
    )
    section_contract_audits = [
        _audit_section_contract(cluster, paper_ids)
        for cluster in clusters.get("clusters", [])
    ]
    broken_section_contract_clusters = [
        audit["cluster_id"]
        for audit in section_contract_audits
        if not audit["coverage_passed"]
    ]
    closed_loop_passed = not any(
        [
            dangling_evidence_ids,
            dangling_entity_links,
            dangling_relation_ids,
            dangling_cluster_claim_ids,
            dangling_cluster_paper_ids,
            dangling_matrix_cluster_ids,
            broken_section_contract_clusters,
        ]
    )

    return {
        "run_id": run_id,
        "phase": "phase3",
        "generated_at": generated_at,
        "claims": claims,
        "evidences": evidences,
        "entities": entities,
        "cross_paper_relations": filtered_relations,
        "claim_clusters": clusters.get("clusters", []),
        "comparison_matrix": matrix,
        "controversy_report": report,
        "review_report": review_report,
        "authoritative_surface": clusters.get("authoritative_surface", {}),
        "cross_paper_contract": clusters.get("cross_paper_contract", {}),
        "section_contract_audits": section_contract_audits,
        "summary": {
            "paper_count": len(manifest["papers"]),
            "claim_count": len(claims),
            "evidence_count": len(evidences),
            "entity_count": len(entities),
            "relation_count": len(filtered_relations),
            "cluster_count": len(clusters.get("clusters", [])),
            "claims_without_cluster_count": len(claims_without_cluster),
            "closed_loop_passed": closed_loop_passed,
            "dangling_evidence_count": len(dangling_evidence_ids),
            "dangling_entity_link_count": len(dangling_entity_links),
            "dangling_relation_count": len(dangling_relation_ids),
            "dangling_cluster_claim_count": len(dangling_cluster_claim_ids),
            "dangling_cluster_paper_count": len(dangling_cluster_paper_ids),
            "dangling_matrix_cluster_count": len(dangling_matrix_cluster_ids),
            "section_contract_integrity_passed": not broken_section_contract_clusters,
            "broken_section_contract_cluster_count": len(
                broken_section_contract_clusters
            ),
            "authoritative_included_count": clusters.get("summary", {}).get(
                "authoritative_included_count", 0
            ),
            "authoritative_excluded_count": clusters.get("summary", {}).get(
                "authoritative_excluded_count", 0
            ),
            "cross_paper_contract_status": str(
                clusters.get("cross_paper_contract", {}).get("status") or ""
            ),
        },
        "reference_gaps": {
            "dangling_evidence_ids": dangling_evidence_ids,
            "dangling_entity_links": dangling_entity_links,
            "dangling_relation_ids": dangling_relation_ids,
            "dangling_cluster_claim_ids": dangling_cluster_claim_ids,
            "dangling_cluster_paper_ids": dangling_cluster_paper_ids,
            "dangling_matrix_cluster_ids": dangling_matrix_cluster_ids,
            "broken_section_contract_clusters": broken_section_contract_clusters,
            "claims_without_cluster": claims_without_cluster,
        },
        "notes": [
            "final_output aggregates the current-scope claims/evidences/entities with Phase2/Phase3 cross-paper outputs.",
            "It enforces closed-loop reference accounting on the PRD-v4 controlled enum surface.",
            "It also audits section-contract support/opposition/absence coverage for every cluster.",
            "It now carries authoritative-surface and no-synthesis contract metadata so absence can be audited as an explicit state rather than an unexplained matrix gap.",
        ],
    }
