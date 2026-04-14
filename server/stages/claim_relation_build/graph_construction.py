from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import uuid4


def build_graph_outputs(
    *,
    run_id: str,
    papers: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
    final_evidences: list[dict[str, Any]],
    entity_registry: list[dict[str, Any]],
    entity_links: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    if not final_claims and not final_evidences and not entity_registry:
        return {
            "graph_nodes_graph_construction": [],
            "graph_edges_graph_construction": [],
        }
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    paper_nodes: dict[str, str] = {}
    claim_nodes: dict[str, str] = {}
    entity_nodes: dict[str, str] = {}
    links_by_claim: dict[str, list[str]] = defaultdict(list)
    for link in entity_links:
        links_by_claim[str(link.get("normalized_claim_id") or "")].append(
            str(link.get("registry_id") or "")
        )
    reviewed_to_final = {row["reviewed_claim_id"]: row for row in final_claims}
    for paper in papers:
        paper_id = str(paper.get("paper_id") or "")
        node_id = str(uuid4())
        paper_nodes[paper_id] = node_id
        nodes.append(
            {
                "node_id": node_id,
                "run_id": run_id,
                "node_type": "paper",
                "ref_id": paper_id,
                "label": paper.get("title"),
                "properties": {"paper_id": paper_id},
            }
        )
    for claim in final_claims:
        node_id = str(uuid4())
        claim_nodes[claim["final_claim_id"]] = node_id
        nodes.append(
            {
                "node_id": node_id,
                "run_id": run_id,
                "node_type": "final_claim",
                "ref_id": claim["final_claim_id"],
                "label": claim["claim_text"],
                "properties": {
                    "paper_id": claim["paper_id"],
                    "claim_family_id": claim["claim_family_id"],
                    "claim_role": claim.get("claim_role"),
                    "direction": claim.get("direction"),
                    "study_design": claim.get("study_design"),
                    "evidence_level": claim.get("evidence_level"),
                },
            }
        )
        edges.append(
            {
                "edge_id": str(uuid4()),
                "run_id": run_id,
                "source_id": paper_nodes[claim["paper_id"]],
                "target_id": node_id,
                "edge_type": "contains",
                "weight": 1.0,
                "properties": {
                    "paper_id": claim["paper_id"],
                    "final_claim_id": claim["final_claim_id"],
                },
            }
        )
    for registry in entity_registry:
        node_id = str(uuid4())
        entity_nodes[registry["registry_id"]] = node_id
        nodes.append(
            {
                "node_id": node_id,
                "run_id": run_id,
                "node_type": "entity",
                "ref_id": registry["registry_id"],
                "label": registry["canonical_name"],
                "properties": {"entity_type": registry["entity_type"]},
            }
        )
    for evidence in final_evidences:
        evidence_node_id = str(uuid4())
        nodes.append(
            {
                "node_id": evidence_node_id,
                "run_id": run_id,
                "node_type": "final_evidence",
                "ref_id": evidence["final_evidence_id"],
                "label": evidence["content"],
                "properties": {"paper_id": evidence["paper_id"]},
            }
        )
        claim_node_id = claim_nodes[evidence["final_claim_id"]]
        edges.append(
            {
                "edge_id": str(uuid4()),
                "run_id": run_id,
                "source_id": evidence_node_id,
                "target_id": claim_node_id,
                "edge_type": "supports",
                "weight": _evidence_edge_weight(evidence),
                "properties": {
                    "stance": evidence["stance"],
                    "paper_id": evidence["paper_id"],
                    "location": evidence.get("location"),
                    "final_claim_id": evidence["final_claim_id"],
                    "exact_quote_present": bool(evidence.get("exact_quote")),
                    "provenance_available": bool(evidence.get("provenance_refs")),
                },
            }
        )
    for claim in final_claims:
        registry_ids = set(links_by_claim.get(claim["normalized_claim_id"], [])) | set(
            claim.get("entity_refs") or []
        )
        for registry_id in registry_ids:
            entity_node_id = entity_nodes.get(registry_id)
            claim_node_id = claim_nodes.get(claim["final_claim_id"])
            if entity_node_id and claim_node_id:
                edges.append(
                    {
                        "edge_id": str(uuid4()),
                        "run_id": run_id,
                        "source_id": claim_node_id,
                        "target_id": entity_node_id,
                        "edge_type": "about_entity",
                        "weight": 0.7,
                        "properties": {
                            "paper_id": claim["paper_id"],
                            "final_claim_id": claim["final_claim_id"],
                            "registry_id": registry_id,
                        },
                    }
                )
    return {
        "graph_nodes_graph_construction": nodes,
        "graph_edges_graph_construction": edges,
    }


def _evidence_edge_weight(evidence: dict[str, Any]) -> float:
    strength = str(evidence.get("strength") or "low")
    weight = {"high": 1.0, "moderate": 0.8, "low": 0.6}.get(strength, 0.6)
    if evidence.get("exact_quote"):
        weight += 0.1
    if evidence.get("provenance_refs"):
        weight += 0.1
    return round(min(weight, 1.2), 3)
