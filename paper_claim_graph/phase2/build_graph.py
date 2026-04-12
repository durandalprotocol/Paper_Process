from __future__ import annotations

from collections import Counter
from typing import Any

from paper_claim_graph.relation_contract import build_claim_record, normalize_drug_name

EVIDENCE_TYPE_WEIGHTS = {
    "statistical": 1.0,
    "tabular": 0.95,
    "empirical": 0.85,
    "figure": 0.80,
    "citation": 0.55,
    "logical": 0.35,
}
SECTION_WEIGHTS = {
    "RESULTS": 1.0,
    "CONCLUSION": 0.95,
    "ABSTRACT": 0.85,
    "DISCUSSION": 0.65,
    "INTRO": 0.40,
}


def _paper_is_abstract_only(claims: dict[str, Any]) -> bool:
    section_types = {
        str(item.get("section_type") or "OTHER").upper() for item in claims["items"]
    }
    if not section_types:
        return True
    return section_types <= {"ABSTRACT", "CONCLUSION"}


def _paper_weight(claims: dict[str, Any]) -> float:
    return 0.6 if _paper_is_abstract_only(claims) else 1.0


def _sig_modifier(claim: dict[str, Any]) -> float:
    stats = " ".join(str(item) for item in claim.get("stats", []))
    stats_lower = stats.lower()
    if (
        "p < .0001" in stats_lower
        or "p<.0001" in stats_lower
        or "p < 0.001" in stats_lower
    ):
        return 1.0
    if "p < 0.01" in stats_lower or "p<0.01" in stats_lower:
        return 0.95
    if claim.get("sig_flag") == "significant":
        return 0.85
    if claim.get("sig_flag") == "not_significant":
        return 0.30
    return 0.70


def _edge_weight(
    evidence: dict[str, Any], claim: dict[str, Any]
) -> tuple[float, dict[str, float]]:
    strength = float(evidence.get("strength") or 1)
    type_w = EVIDENCE_TYPE_WEIGHTS.get(str(evidence.get("type") or "logical"), 0.35)
    section_w = SECTION_WEIGHTS.get(str(claim.get("section_type") or "OTHER"), 0.40)
    sig_modifier = _sig_modifier(claim)
    weight = max(0.01, min(1.0, (strength / 5.0) * type_w * section_w * sig_modifier))
    return round(weight, 3), {
        "strength": round(strength / 5.0, 3),
        "type_w": round(type_w, 3),
        "section_w": round(section_w, 3),
        "sig_modifier": round(sig_modifier, 3),
    }


def build_graph(
    run_id: str,
    generated_at: str,
    claims_by_paper: dict[str, dict[str, Any]],
    evidences_by_paper: dict[str, dict[str, Any]],
    entities_by_paper: dict[str, dict[str, Any]],
    relations: dict[str, Any],
) -> dict[str, Any]:
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    drug_nodes: dict[str, dict[str, Any]] = {}
    paper_summaries: list[dict[str, Any]] = []
    relation_lookup = {
        tuple(sorted((item["source_claim_id"], item["target_claim_id"]))): item
        for item in relations.get("items", [])
    }

    for paper_id, claims in claims_by_paper.items():
        paper_weight = _paper_weight(claims)
        abstract_only = paper_weight < 1.0
        nodes.append(
            {
                "node_id": paper_id,
                "node_type": "paper",
                "label": paper_id,
                "paper_id": paper_id,
                "paper_weight": round(paper_weight, 3),
                "is_abstract_only": abstract_only,
            }
        )
        evidence_lookup = {
            item["claim_id"]: item for item in evidences_by_paper[paper_id]["items"]
        }
        topic_counts = Counter()
        for claim in claims["items"]:
            record = build_claim_record(paper_id, claim)
            topic_counts[record["theme_bucket"]] += 1
            nodes.append(
                {
                    "node_id": claim["claim_id"],
                    "node_type": "claim",
                    "label": claim["claim_text"][:180],
                    "paper_id": paper_id,
                    "claim_type": claim.get("claim_type"),
                    "direction": claim.get("direction"),
                    "section_type": claim.get("section_type"),
                    "theme_bucket": record["theme_bucket"],
                    "degraded": bool(claim.get("degraded")),
                }
            )
            edges.append(
                {
                    "edge_id": f"{paper_id}->{claim['claim_id']}",
                    "source": paper_id,
                    "target": claim["claim_id"],
                    "edge_type": "CONTAINS",
                    "relation": None,
                    "paper_id": paper_id,
                    "weight": round(paper_weight, 3),
                    "weight_modifier": round(paper_weight, 3),
                }
            )
            evidence = evidence_lookup.get(claim["claim_id"])
            if evidence:
                nodes.append(
                    {
                        "node_id": evidence["evidence_id"],
                        "node_type": "evidence",
                        "label": evidence["text_span"][:180],
                        "paper_id": paper_id,
                        "stance": evidence.get("stance"),
                        "evidence_type": evidence.get("type"),
                        "section_id": evidence.get("section_id"),
                    }
                )
                weight, weight_components = _edge_weight(evidence, claim)
                edges.append(
                    {
                        "edge_id": f"{evidence['evidence_id']}->{claim['claim_id']}",
                        "source": evidence["evidence_id"],
                        "target": claim["claim_id"],
                        "edge_type": "SUPPORTS"
                        if evidence.get("stance") != "contradict"
                        else "CONTRADICTS",
                        "relation": evidence.get("stance"),
                        "paper_id": paper_id,
                        "weight": weight,
                        "weight_components": weight_components,
                    }
                )
            for drug_name in claim.get("drugs", []):
                canonical_drug = normalize_drug_name(drug_name)
                if not canonical_drug:
                    continue
                drug_id = f"drug:{canonical_drug.lower().replace(' ', '_')}"
                if drug_id not in drug_nodes:
                    drug_nodes[drug_id] = {
                        "node_id": drug_id,
                        "node_type": "drug",
                        "label": canonical_drug,
                        "drug_name": canonical_drug,
                    }
                edges.append(
                    {
                        "edge_id": f"{claim['claim_id']}->{drug_id}",
                        "source": claim["claim_id"],
                        "target": drug_id,
                        "edge_type": "ABOUT_DRUG",
                        "relation": None,
                        "paper_id": paper_id,
                        "weight": round(
                            max(0.2, 1.0 / max(1, len(claim.get("drugs", [])))), 3
                        ),
                    }
                )
        paper_summaries.append(
            {
                "paper_id": paper_id,
                "paper_weight": round(paper_weight, 3),
                "is_abstract_only": abstract_only,
                "claim_count": len(claims["items"]),
                "evidence_count": len(evidences_by_paper[paper_id]["items"]),
                "entity_count": len(entities_by_paper[paper_id]["items"]),
                "dominant_topics": [
                    topic for topic, _count in topic_counts.most_common(3)
                ],
            }
        )

    nodes.extend(drug_nodes.values())
    for item in relations.get("items", []):
        edge_key = tuple(sorted((item["source_claim_id"], item["target_claim_id"])))
        relation_item = relation_lookup[edge_key]
        edges.append(
            {
                "edge_id": relation_item["relation_id"],
                "source": relation_item["source_claim_id"],
                "target": relation_item["target_claim_id"],
                "edge_type": relation_item["edge_type"],
                "relation": relation_item["relation"],
                "paper_id": None,
                "weight": round(
                    max(
                        0.01,
                        min(
                            1.0,
                            0.5 * float(relation_item.get("similarity", 0.0))
                            + 0.5 * float(relation_item.get("confidence", 0.0)),
                        ),
                    ),
                    3,
                ),
                "similarity": relation_item.get("similarity"),
                "confidence": relation_item.get("confidence"),
                "explanation": relation_item.get("explanation"),
                "quality_flags": relation_item.get("quality_flags", []),
            }
        )
    relation_counts = Counter(edge["edge_type"] for edge in edges)
    return {
        "run_id": run_id,
        "phase": "phase2",
        "generated_at": generated_at,
        "papers": paper_summaries,
        "nodes": nodes,
        "edges": edges,
        "summary": {
            "node_count": len(nodes),
            "edge_count": len(edges),
            "paper_count": len(claims_by_paper),
            "claim_count": sum(
                len(claims["items"]) for claims in claims_by_paper.values()
            ),
            "evidence_count": sum(
                len(evidences["items"]) for evidences in evidences_by_paper.values()
            ),
            "drug_count": len(drug_nodes),
            "relation_counts": dict(relation_counts),
            "cross_paper_edge_count": sum(
                1 for edge in edges if edge["edge_type"] in {"EQUIVALENT", "SIMILAR"}
            ),
        },
    }
