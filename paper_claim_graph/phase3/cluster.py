from __future__ import annotations

from collections import Counter, defaultdict
from statistics import mean
from typing import Any

from paper_claim_graph.phase2.relation_resolution import build_claim_record

REJECT_LABELS = {
    "research",
    "study",
    "analysis",
    "results",
    "methods",
    "funding information",
    "star★methods",
    "highlights",
    "open access",
    "primary outcomes",
    "secondary outcomes",
    "introduction",
    "recommendation",
}
TYPE_PRIORITY = [
    "efficacy",
    "comparison",
    "safety",
    "ranking",
    "limitation",
    "mechanism",
]
THEME_TO_CLUSTER = {
    "agent_superiority": "agent_superiority",
    "weight_loss_vs_placebo": "weight_loss_efficacy",
    "weight_loss_effect": "weight_loss_efficacy",
    "glycemic_control": "glycemic_control",
    "safety_signal": "safety_signal",
    "limitation_signal": "limitation_signal",
    "mechanism": "mechanism",
}


def _include_in_phase3(record: dict[str, Any], confidence_value: float) -> bool:
    claim = record["claim"]
    if confidence_value < 0.45:
        return False
    if str(claim.get("section_type") or "OTHER").upper() not in {
        "ABSTRACT",
        "RESULTS",
        "DISCUSSION",
        "CONCLUSION",
    }:
        return False
    if claim.get("claim_type") not in TYPE_PRIORITY:
        return False
    if not record["normalized_drugs"] and record["theme_bucket"] not in {
        "weight_loss_vs_placebo",
        "weight_loss_effect",
        "glycemic_control",
        "safety_signal",
    }:
        return False
    return True


def _cluster_key(record: dict[str, Any]) -> str:
    return THEME_TO_CLUSTER.get(record["theme_bucket"], record["theme_bucket"])


def _representative_claim(
    claims: list[dict[str, Any]], confidence_lookup: dict[str, float]
) -> dict[str, Any]:
    ordered = sorted(
        claims,
        key=lambda item: (
            confidence_lookup.get(item["claim_id"], 0.0),
            len(str(item.get("claim_text") or "")),
        ),
        reverse=True,
    )
    for claim in ordered:
        label = str(claim.get("claim_text") or "").strip()
        if len(label) >= 30 and label.lower() not in REJECT_LABELS:
            return claim
    return ordered[0]


def build_clusters(
    run_id: str,
    generated_at: str,
    manifest: dict[str, Any],
    claims_by_paper: dict[str, dict[str, Any]],
    evidences_by_paper: dict[str, dict[str, Any]],
    relations: dict[str, Any],
    confidence: dict[str, Any],
) -> dict[str, Any]:
    paper_ids = [paper["paper_id"] for paper in manifest["papers"]]
    confidence_lookup = {
        item["claim_id"]: float(item.get("final_confidence") or 0.0)
        for item in confidence.get("items", [])
    }
    evidence_lookup: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for evidences in evidences_by_paper.values():
        for evidence in evidences["items"]:
            evidence_lookup[evidence["claim_id"]].append(evidence)
    relation_lookup: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in relations.get("items", []):
        relation_lookup[item["source_claim_id"]].append(item)
        relation_lookup[item["target_claim_id"]].append(item)

    grouped_claims: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    eligible_count = 0
    for paper_id, claims in claims_by_paper.items():
        for claim in claims["items"]:
            record = build_claim_record(paper_id, claim)
            if not _include_in_phase3(
                record, confidence_lookup.get(claim["claim_id"], 0.0)
            ):
                continue
            eligible_count += 1
            grouped_claims[_cluster_key(record)].append({**claim, "paper_id": paper_id})

    ordered_groups = sorted(
        grouped_claims.items(),
        key=lambda item: (
            len({claim["paper_id"] for claim in item[1]}),
            mean(confidence_lookup.get(claim["claim_id"], 0.0) for claim in item[1]),
        ),
        reverse=True,
    )
    filtered_singleton_count = 0
    clusters: list[dict[str, Any]] = []
    for cluster_index, (_group_key, claims) in enumerate(ordered_groups, start=1):
        paper_set = sorted({claim["paper_id"] for claim in claims})
        if len(paper_set) == 1 and len(ordered_groups) > 2:
            filtered_singleton_count += 1
            continue
        representative_claim = _representative_claim(claims, confidence_lookup)
        by_paper = []
        evidence_types = []
        evidence_strengths = []
        paper_stances: dict[str, str] = {}
        for paper_id in paper_ids:
            paper_claims = [claim for claim in claims if claim["paper_id"] == paper_id]
            if not paper_claims:
                continue
            best_claim = _representative_claim(paper_claims, confidence_lookup)
            linked_relations = relation_lookup.get(best_claim["claim_id"], [])
            stance = "AGREE"
            if any(item.get("relation") == "CONTRADICT" for item in linked_relations):
                stance = "CONTRADICT"
            elif any(item.get("relation") == "REFINE" for item in linked_relations):
                stance = "REFINE"
            paper_stances[paper_id] = stance
            claim_evidences = evidence_lookup.get(best_claim["claim_id"], [])
            evidence_types.extend(
                item.get("type") for item in claim_evidences if item.get("type")
            )
            evidence_strengths.extend(
                int(item.get("strength") or 0) for item in claim_evidences
            )
            by_paper.append(
                {
                    "paper_id": paper_id,
                    "is_full_text": True,
                    "claim_text": best_claim.get("claim_text"),
                    "exact_quote": best_claim.get("exact_quote"),
                    "location": {
                        "char_start": int(best_claim.get("char_start") or 0),
                        "char_end": int(best_claim.get("char_end") or 0),
                    },
                    "local_confidence": round(
                        confidence_lookup.get(best_claim["claim_id"], 0.0), 3
                    ),
                    "stance": stance,
                    "evidences": [
                        {
                            "text": evidence.get("text_span"),
                            "type": evidence.get("type"),
                            "strength": int(evidence.get("strength") or 0),
                            "quote": evidence.get("exact_quote"),
                            "location": {
                                "char_start": int(evidence.get("char_start") or 0),
                                "char_end": int(evidence.get("char_end") or 0),
                            },
                        }
                        for evidence in claim_evidences[:3]
                    ],
                }
            )
        papers_agree = sum(1 for stance in paper_stances.values() if stance == "AGREE")
        papers_contradict = sum(
            1 for stance in paper_stances.values() if stance == "CONTRADICT"
        )
        papers_refine = sum(
            1 for stance in paper_stances.values() if stance == "REFINE"
        )
        mentioned = len(paper_stances)
        agreement_denominator = max(1, papers_agree + papers_contradict + papers_refine)
        dominant_type_counter = Counter(
            claim["claim_type"]
            for claim in claims
            if claim.get("claim_type") in TYPE_PRIORITY
        )
        dominant_type = next(
            (
                claim_type
                for claim_type in TYPE_PRIORITY
                if dominant_type_counter.get(claim_type)
            ),
            "efficacy",
        )
        direction_counter = Counter(claim.get("direction") for claim in claims)
        clusters.append(
            {
                "cluster_id": cluster_index,
                "representative": representative_claim.get("claim_text"),
                "global_confidence": round(
                    mean(
                        confidence_lookup.get(claim["claim_id"], 0.0)
                        for claim in claims
                    ),
                    3,
                ),
                "type": dominant_type,
                "direction": direction_counter.most_common(1)[0][0]
                if direction_counter
                else "neutral",
                "claim_ids": sorted(claim["claim_id"] for claim in claims),
                "paper_ids": paper_set,
                "by_paper": by_paper,
                "cross_paper_stats": {
                    "papers_agree": papers_agree,
                    "papers_contradict": papers_contradict,
                    "papers_refine": papers_refine,
                    "papers_not_mentioned": max(0, len(paper_ids) - mentioned),
                    "agreement_ratio": round(papers_agree / agreement_denominator, 3),
                    "is_controversial": bool(
                        papers_contradict >= 2
                        or (
                            papers_agree > 0
                            and papers_contradict / max(1, papers_agree) > 0.3
                        )
                    ),
                    "avg_evidence_strength": round(
                        mean(evidence_strengths) if evidence_strengths else 0.0, 3
                    ),
                    "dominant_evidence_type": Counter(evidence_types).most_common(1)[0][
                        0
                    ]
                    if evidence_types
                    else "empirical",
                },
            }
        )

    if len(clusters) >= len(paper_ids) and len(paper_ids) > 1:
        clusters = clusters[: max(1, len(paper_ids) - 1)]
    multi_paper_clusters = sum(
        1 for cluster in clusters if len(cluster["paper_ids"]) >= 2
    )
    return {
        "run_id": run_id,
        "phase": "phase3",
        "generated_at": generated_at,
        "route": {
            "mode": "heuristic-selection",
            "provider_tier": "heuristic",
            "degraded": False,
        },
        "clusters": clusters,
        "summary": {
            "cluster_count": len(clusters),
            "eligible_claim_count": eligible_count,
            "filtered_singleton_count": filtered_singleton_count,
            "multi_paper_cluster_ratio": round(
                multi_paper_clusters / max(1, len(clusters)), 3
            ),
        },
    }
