from __future__ import annotations

from collections import Counter, defaultdict
from statistics import mean
from typing import Any

from paper_claim_graph.phase2.relation_resolution import (
    explain_relation_viability,
    relation_supports_cluster_link,
)
from paper_claim_graph.relation_contract import build_claim_record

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
    "prognostic",
    "epidemiological",
    "limitation",
    "gap",
    "methodological",
    "mechanism",
]
ALLOWED_SINGLETON_TYPES = set(TYPE_PRIORITY)
THEME_TO_CLUSTER = {
    "agent_superiority": "agent_superiority",
    "weight_loss_vs_placebo": "weight_loss_efficacy",
    "weight_loss_effect": "weight_loss_efficacy",
    "glycemic_control": "glycemic_control",
    "safety_signal": "safety_signal",
    "limitation_signal": "limitation_signal",
    "mechanism": "mechanism",
}


def _format_precise_location(
    section_id: str, chunk_id: str, char_start: int, char_end: int
) -> str:
    parts = []
    if section_id:
        parts.append(f"section={section_id}")
    if chunk_id:
        parts.append(f"chunk={chunk_id}")
    parts.append(f"chars={char_start}-{char_end}")
    return ", ".join(parts)


def _build_provenance_payload(item: dict[str, Any]) -> dict[str, Any]:
    section_id = str(item.get("section_id") or "")
    chunk_id = str(item.get("chunk_id") or "")
    char_start = int(item.get("char_start") or 0)
    char_end = int(item.get("char_end") or 0)
    return {
        "source_type": "text",
        "source_id": section_id or chunk_id or str(item.get("evidence_id") or ""),
        "section_id": section_id,
        "chunk_id": chunk_id,
        "location_hint": str(item.get("location_hint") or section_id or chunk_id),
        "precise_location": _format_precise_location(
            section_id, chunk_id, char_start, char_end
        ),
        "char_start": char_start,
        "char_end": char_end,
    }


def _build_evidence_entry(
    evidence: dict[str, Any], datapoints: list[str]
) -> dict[str, Any]:
    return {
        "text": evidence.get("text_span"),
        "type": evidence.get("type"),
        "strength": int(evidence.get("strength") or 0),
        "quote": evidence.get("exact_quote"),
        "datapoints": datapoints,
        "provenance": _build_provenance_payload(evidence),
    }


def _build_paper_entry(
    *,
    claim: dict[str, Any],
    stance: str,
    confidence_lookup: dict[str, float],
    evidence_lookup: dict[str, list[dict[str, Any]]],
    relation_diagnostics: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    claim_evidences = evidence_lookup.get(claim["claim_id"], [])
    claim_datapoints = [
        str(item) for item in claim.get("stats", []) if str(item).strip()
    ]
    return {
        "paper_id": str(claim["paper_id"]),
        "is_full_text": True,
        "claim_id": claim["claim_id"],
        "claim_text": claim.get("claim_text"),
        "exact_quote": claim.get("exact_quote"),
        "datapoints": claim_datapoints,
        "provenance": _build_provenance_payload(claim),
        "local_confidence": round(confidence_lookup.get(claim["claim_id"], 0.0), 3),
        "stance": stance,
        "evidences": [
            _build_evidence_entry(evidence, claim_datapoints)
            for evidence in claim_evidences[:3]
        ],
        "relation_diagnostics": relation_diagnostics or [],
    }


def _truncate_text(value: Any, limit: int = 180) -> str:
    text = " ".join(str(value or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _authority_mapping_entry(record: dict[str, Any]) -> dict[str, Any]:
    claim = record["claim"]
    return {
        "paper_id": str(record.get("paper_id") or claim.get("paper_id") or ""),
        "claim_id": str(claim.get("claim_id") or ""),
        "claim_type": str(claim.get("claim_type") or ""),
        "section_type": str(claim.get("section_type") or ""),
        "extraction_method": str(claim.get("extraction_method") or ""),
        "lane": str(record.get("relation_authority_lane") or ""),
        "category": str(record.get("relation_authority_category") or ""),
        "reason": str(record.get("relation_authority_reason") or ""),
        "explanation": str(record.get("relation_authority_explanation") or ""),
        "drugs": list(record.get("normalized_drugs") or []),
        "outcome_anchors": list(record.get("outcome_anchors") or []),
        "topic_terms": list(record.get("topic_terms") or []),
        "theme_bucket": str(record.get("theme_bucket") or ""),
        "claim_text": _truncate_text(claim.get("claim_text")),
    }


def _shared_surface_score(
    source: dict[str, Any], candidate: dict[str, Any]
) -> tuple[int, int, int, int]:
    shared_anchors = len(
        set(source.get("outcome_anchors", []))
        & set(candidate.get("outcome_anchors", []))
    )
    shared_drugs = len(
        set(source.get("normalized_drugs", []))
        & set(candidate.get("normalized_drugs", []))
    )
    shared_topics = len(
        set(source.get("topic_terms", [])) & set(candidate.get("topic_terms", []))
    )
    same_theme = int(source.get("theme_bucket") == candidate.get("theme_bucket"))
    return (shared_anchors, shared_drugs, shared_topics, same_theme)


def _related_excluded_records(
    source_record: dict[str, Any], records: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    related: list[dict[str, Any]] = []
    for record in records:
        score = _shared_surface_score(source_record, record)
        if score > (0, 0, 0, 0):
            related.append(record)
    return sorted(
        related,
        key=lambda item: (
            _shared_surface_score(source_record, item),
            float(item["claim"].get("score") or 0.0),
        ),
        reverse=True,
    )


def _best_overlap_record(
    source_record: dict[str, Any], records: list[dict[str, Any]]
) -> dict[str, Any] | None:
    ranked = sorted(
        records,
        key=lambda item: (
            _shared_surface_score(source_record, item),
            float(item["claim"].get("score") or 0.0),
        ),
        reverse=True,
    )
    for item in ranked:
        if _shared_surface_score(source_record, item) > (0, 0, 0, 0):
            return item
    return None


def _build_absent_paper_entry(
    *,
    source_record: dict[str, Any],
    absent_paper_id: str,
    claim_records_by_paper: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    paper_records = claim_records_by_paper.get(absent_paper_id, [])
    included_records = [
        item for item in paper_records if item.get("relation_authority_included")
    ]
    excluded_records = [
        item for item in paper_records if not item.get("relation_authority_included")
    ]
    best_included = _best_overlap_record(source_record, included_records)
    if best_included is not None:
        viability_passed, viability = explain_relation_viability(
            source_record, best_included
        )
        if not viability_passed:
            blocked_reason = str(
                viability.get("blocked_reason") or "no_authoritative_link"
            )
            return {
                "paper_id": absent_paper_id,
                "stance": "ABSENT",
                "reason_code": blocked_reason,
                "reason": (
                    "This paper has authoritative claims on a nearby surface, but the current authoritative pair stays outside synthesis because the viability check blocked it at "
                    + blocked_reason
                    + "."
                ),
                "authoritative_example": _authority_mapping_entry(best_included),
                "viability": viability,
            }
    related_excluded = _related_excluded_records(source_record, excluded_records)
    if related_excluded:
        category_counts = Counter(
            str(item.get("relation_authority_category") or "")
            for item in related_excluded
        )
        return {
            "paper_id": absent_paper_id,
            "stance": "ABSENT",
            "reason_code": "excluded_claims_outside_authoritative_surface",
            "reason": (
                "This paper has no authoritative claim in the current cluster. Nearby FinalClaims exist, but they were intentionally kept outside the authoritative relation surface and must be explained as contract-governed absence rather than missing synthesis."
            ),
            "excluded_category_counts": dict(sorted(category_counts.items())),
            "excluded_claims": [
                _authority_mapping_entry(item) for item in related_excluded[:3]
            ],
        }
    excluded_category_counts = Counter(
        str(item.get("relation_authority_category") or "") for item in excluded_records
    )
    return {
        "paper_id": absent_paper_id,
        "stance": "ABSENT",
        "reason_code": "no_comparable_cross_paper_surface",
        "reason": (
            "This paper has no authoritative support/refine membership or contradiction link for the current cluster, and no excluded FinalClaim shares a comparable cross-paper surface with it."
        ),
        "excluded_category_counts": dict(sorted(excluded_category_counts.items())),
    }


def _build_authoritative_surface_summary(
    claim_records: dict[str, dict[str, Any]], paper_ids: list[str]
) -> dict[str, Any]:
    records = list(claim_records.values())
    excluded = [item for item in records if not item.get("relation_authority_included")]
    excluded_by_category = Counter(
        str(item.get("relation_authority_category") or "unknown") for item in excluded
    )
    excluded_by_lane = Counter(
        str(item.get("relation_authority_lane") or "unknown") for item in excluded
    )
    by_paper: dict[str, dict[str, Any]] = {}
    for paper_id in paper_ids:
        paper_records = [
            item for item in excluded if str(item.get("paper_id") or "") == paper_id
        ]
        by_paper[paper_id] = {
            "excluded_claim_count": len(paper_records),
            "excluded_by_lane": dict(
                sorted(
                    Counter(
                        str(item.get("relation_authority_lane") or "unknown")
                        for item in paper_records
                    ).items()
                )
            ),
            "excluded_by_category": dict(
                sorted(
                    Counter(
                        str(item.get("relation_authority_category") or "unknown")
                        for item in paper_records
                    ).items()
                )
            ),
            "excluded_claims": [
                _authority_mapping_entry(item) for item in paper_records
            ],
        }
    return {
        "full_final_claim_count": len(records),
        "authoritative_included_count": sum(
            1 for item in records if item.get("relation_authority_included")
        ),
        "authoritative_excluded_count": len(excluded),
        "excluded_by_lane": dict(sorted(excluded_by_lane.items())),
        "excluded_by_category": dict(sorted(excluded_by_category.items())),
        "paper_mapping": by_paper,
    }


def _build_gate_summary(
    *,
    claim_records: dict[str, dict[str, Any]],
    linked_claim_ids: set[str],
    multi_paper_cluster_count: int,
    report_cluster_count: int,
    report_multi_paper_cluster_ratio: float,
) -> dict[str, Any]:
    authoritative_included_claim_ids = {
        str(claim_id)
        for claim_id, record in claim_records.items()
        if record.get("relation_authority_included")
    }
    authoritative_linked_claim_ids = sorted(
        authoritative_included_claim_ids
        & {str(claim_id) for claim_id in linked_claim_ids}
    )
    authoritative_included_count = len(authoritative_included_claim_ids)
    authoritative_linked_claim_count = len(authoritative_linked_claim_ids)
    authoritative_unlinked_claim_count = max(
        0, authoritative_included_count - authoritative_linked_claim_count
    )
    authoritative_synthesis_coverage_ratio = round(
        authoritative_linked_claim_count / max(1, authoritative_included_count), 3
    )
    return {
        "metric_version": "authoritative-coverage-v1",
        "authoritative_included_claim_count": authoritative_included_count,
        "authoritative_linked_claim_count": authoritative_linked_claim_count,
        "authoritative_unlinked_claim_count": authoritative_unlinked_claim_count,
        "authoritative_multi_paper_cluster_count": multi_paper_cluster_count,
        "authoritative_synthesis_coverage_ratio": authoritative_synthesis_coverage_ratio,
        "report_cluster_count": report_cluster_count,
        "report_multi_paper_cluster_ratio": report_multi_paper_cluster_ratio,
        "authoritative_linked_claim_ids": authoritative_linked_claim_ids,
    }


def _include_in_phase3(record: dict[str, Any], confidence_value: float) -> bool:
    claim = record["claim"]
    if not str(claim.get("claim_text") or "").strip():
        return False
    if confidence_value < 0.0:
        return False
    if not record.get("relation_authority_included"):
        return False
    return True


def _phase3_claim_type(claim: dict[str, Any]) -> str:
    claim_type = str(claim.get("claim_type") or "epidemiological")
    return claim_type if claim_type in ALLOWED_SINGLETON_TYPES else "epidemiological"


def _cluster_key(record: dict[str, Any]) -> str:
    theme_bucket = str(record.get("theme_bucket") or "epidemiological")
    if theme_bucket in THEME_TO_CLUSTER:
        return THEME_TO_CLUSTER[theme_bucket]
    return theme_bucket


def _relation_is_cluster_link(item: dict[str, Any]) -> bool:
    return item.get("edge_type") == "EQUIVALENT" or item.get("relation") in {
        "AGREE",
        "REFINE",
    }


def _singleton_cluster(
    *,
    cluster_index: int,
    claim: dict[str, Any],
    confidence_lookup: dict[str, float],
    evidence_lookup: dict[str, list[dict[str, Any]]],
    eligible_claims: dict[str, dict[str, Any]],
    claim_records: dict[str, dict[str, Any]],
    claim_records_by_paper: dict[str, list[dict[str, Any]]],
    relation_lookup: dict[str, list[dict[str, Any]]],
    paper_ids: list[str],
) -> dict[str, Any]:
    claim_evidences = evidence_lookup.get(claim["claim_id"], [])
    evidence_types = [item.get("type") for item in claim_evidences if item.get("type")]
    evidence_strengths = [
        int(item.get("strength") or 0)
        for item in claim_evidences
        if item.get("strength")
    ]
    paper_id = str(claim["paper_id"])
    supporting_paper = _build_paper_entry(
        claim=claim,
        stance="AGREE",
        confidence_lookup=confidence_lookup,
        evidence_lookup=evidence_lookup,
    )
    opposing_papers = _collect_opposing_papers(
        cluster_claim_ids={str(claim["claim_id"])},
        supporting_paper_ids={paper_id},
        eligible_claims=eligible_claims,
        relation_lookup=relation_lookup,
        confidence_lookup=confidence_lookup,
        evidence_lookup=evidence_lookup,
    )
    source_record = claim_records[str(claim["claim_id"])]
    unrelated_or_absent_papers = [
        _build_absent_paper_entry(
            source_record=source_record,
            absent_paper_id=other_paper_id,
            claim_records_by_paper=claim_records_by_paper,
        )
        for other_paper_id in paper_ids
        if other_paper_id
        not in {paper_id, *(item["paper_id"] for item in opposing_papers)}
    ]
    return {
        "cluster_id": cluster_index,
        "representative": claim.get("claim_text"),
        "global_confidence": round(confidence_lookup.get(claim["claim_id"], 0.0), 3),
        "type": _phase3_claim_type(claim),
        "direction": claim.get("direction", "neutral"),
        "claim_ids": [claim["claim_id"]],
        "paper_ids": sorted(
            {paper_id, *(item["paper_id"] for item in opposing_papers)}
        ),
        "singleton": True,
        "by_paper": [supporting_paper, *opposing_papers],
        "section_contract": {
            "core_claim": claim.get("claim_text"),
            "supporting_papers": [supporting_paper],
            "opposing_papers": opposing_papers,
            "unrelated_or_absent_papers": unrelated_or_absent_papers,
        },
        "cross_paper_stats": {
            "papers_agree": 1,
            "papers_contradict": len(opposing_papers),
            "papers_refine": 0,
            "papers_not_mentioned": len(unrelated_or_absent_papers),
            "agreement_ratio": round(1.0 / max(1, 1 + len(opposing_papers)), 3),
            "is_controversial": bool(opposing_papers),
            "avg_evidence_strength": round(
                mean(evidence_strengths) if evidence_strengths else 0.0, 3
            ),
            "dominant_evidence_type": Counter(evidence_types).most_common(1)[0][0]
            if evidence_types
            else "empirical",
        },
    }


def _relation_counterparty_claim_id(claim_id: str, relation: dict[str, Any]) -> str:
    source_claim_id = str(relation.get("source_claim_id") or "")
    target_claim_id = str(relation.get("target_claim_id") or "")
    if source_claim_id == claim_id:
        return target_claim_id
    return source_claim_id


def _infer_support_stance(
    *,
    paper_claims: list[dict[str, Any]],
    cluster_claim_ids: set[str],
    relation_lookup: dict[str, list[dict[str, Any]]],
) -> str:
    relation_labels: list[str] = []
    for paper_claim in paper_claims:
        for relation in relation_lookup.get(str(paper_claim["claim_id"]), []):
            other_claim_id = _relation_counterparty_claim_id(
                str(paper_claim["claim_id"]), relation
            )
            if other_claim_id not in cluster_claim_ids:
                continue
            relation_name = str(relation.get("relation") or "")
            if relation_name in {"AGREE", "REFINE"}:
                relation_labels.append(relation_name)
    if "REFINE" in relation_labels:
        return "REFINE"
    if "AGREE" in relation_labels:
        return "AGREE"
    return "AGREE"


def _collect_opposing_papers(
    *,
    cluster_claim_ids: set[str],
    supporting_paper_ids: set[str],
    eligible_claims: dict[str, dict[str, Any]],
    relation_lookup: dict[str, list[dict[str, Any]]],
    confidence_lookup: dict[str, float],
    evidence_lookup: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    candidates_by_paper: dict[str, dict[str, Any]] = {}
    for cluster_claim_id in sorted(cluster_claim_ids):
        for relation in relation_lookup.get(cluster_claim_id, []):
            if str(relation.get("relation") or "") != "CONTRADICT":
                continue
            opposing_claim_id = _relation_counterparty_claim_id(
                cluster_claim_id, relation
            )
            if (
                opposing_claim_id in cluster_claim_ids
                or opposing_claim_id not in eligible_claims
            ):
                continue
            opposing_claim = eligible_claims[opposing_claim_id]
            paper_id = str(opposing_claim["paper_id"])
            if paper_id in supporting_paper_ids:
                continue
            relation_diagnostic = {
                "relation_id": relation.get("relation_id"),
                "relation": relation.get("relation"),
                "source_claim_id": relation.get("source_claim_id"),
                "target_claim_id": relation.get("target_claim_id"),
                "explanation": relation.get("explanation"),
                "classification_basis": relation.get("classification_basis") or {},
            }
            current = candidates_by_paper.get(paper_id)
            candidate_confidence = confidence_lookup.get(opposing_claim_id, 0.0)
            if current is None or candidate_confidence > current["confidence"]:
                candidates_by_paper[paper_id] = {
                    "claim": opposing_claim,
                    "confidence": candidate_confidence,
                    "relation_diagnostics": [relation_diagnostic],
                }
            else:
                current["relation_diagnostics"].append(relation_diagnostic)
    opposing_papers = []
    for paper_id in sorted(candidates_by_paper):
        payload = candidates_by_paper[paper_id]
        opposing_papers.append(
            _build_paper_entry(
                claim=payload["claim"],
                stance="CONTRADICT",
                confidence_lookup=confidence_lookup,
                evidence_lookup=evidence_lookup,
                relation_diagnostics=payload["relation_diagnostics"],
            )
        )
    return opposing_papers


def _representative_claim(
    claims: list[dict[str, Any]], confidence_lookup: dict[str, float]
) -> dict[str, Any]:
    authoritative_claims = [
        claim for claim in claims if claim.get("relation_authority_included")
    ]
    render_candidates = authoritative_claims or claims
    ordered = sorted(
        render_candidates,
        key=lambda item: (
            int(bool(item.get("relation_authority_included"))),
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


def _cluster_link_surface_guard(
    source_record: dict[str, Any], target_record: dict[str, Any]
) -> bool:
    source_role = str(source_record.get("surface_role") or "outcome")
    target_role = str(target_record.get("surface_role") or "outcome")
    if source_role == target_role:
        return True
    blocked_roles = {source_role, target_role}
    return "method" not in blocked_roles and "recommendation" not in blocked_roles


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
    relation_claim_ids: set[str] = set()
    for item in relations.get("items", []):
        relation_lookup[item["source_claim_id"]].append(item)
        relation_lookup[item["target_claim_id"]].append(item)
        relation_claim_ids.add(str(item["source_claim_id"]))
        relation_claim_ids.add(str(item["target_claim_id"]))

    eligible_claims: dict[str, dict[str, Any]] = {}
    claim_records: dict[str, dict[str, Any]] = {}
    claim_records_by_paper: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    eligible_count = 0
    for paper_id, claims in claims_by_paper.items():
        for claim in claims["items"]:
            record = build_claim_record(paper_id, claim)
            claim_records[claim["claim_id"]] = record
            claim_records_by_paper[paper_id].append(record)
            if not _include_in_phase3(
                record, confidence_lookup.get(claim["claim_id"], 0.0)
            ):
                continue
            eligible_count += 1
            eligible_claims[claim["claim_id"]] = {
                **claim,
                "paper_id": paper_id,
                "theme_bucket": record["theme_bucket"],
                "cluster_key": _cluster_key(record),
                "phase3_type": _phase3_claim_type(claim),
                "relation_authority_included": bool(
                    record.get("relation_authority_included")
                ),
            }

    adjacency: defaultdict[str, set[str]] = defaultdict(set)
    linked_claim_ids: set[str] = set()
    linked_relation_count = 0
    independent_relation_count = 0
    relation_count = 0
    for item in relations.get("items", []):
        source_claim_id = item.get("source_claim_id")
        target_claim_id = item.get("target_claim_id")
        if (
            source_claim_id not in eligible_claims
            or target_claim_id not in eligible_claims
        ):
            continue
        relation_count += 1
        if item.get("relation") == "INDEPENDENT":
            independent_relation_count += 1
        if not _relation_is_cluster_link(item):
            continue
        source_record = claim_records.get(str(source_claim_id))
        target_record = claim_records.get(str(target_claim_id))
        if (
            source_record is None
            or target_record is None
            or not _cluster_link_surface_guard(source_record, target_record)
            or not relation_supports_cluster_link(
                source_record,
                target_record,
                str(item.get("relation") or ""),
            )
        ):
            continue
        adjacency[source_claim_id].add(target_claim_id)
        adjacency[target_claim_id].add(source_claim_id)
        linked_claim_ids.add(source_claim_id)
        linked_claim_ids.add(target_claim_id)
        linked_relation_count += 1

    ordered_groups: list[list[dict[str, Any]]] = []
    visited: set[str] = set()
    for claim_id in sorted(linked_claim_ids):
        if claim_id in visited:
            continue
        stack = [claim_id]
        component_ids: list[str] = []
        visited.add(claim_id)
        while stack:
            current = stack.pop()
            component_ids.append(current)
            for neighbor in sorted(adjacency.get(current, set())):
                if neighbor in visited:
                    continue
                visited.add(neighbor)
                stack.append(neighbor)
        component_claims = [eligible_claims[item] for item in component_ids]
        if len({claim["paper_id"] for claim in component_claims}) < 2:
            continue
        ordered_groups.append(component_claims)

    ordered_groups.sort(
        key=lambda claims: (
            len({claim["paper_id"] for claim in claims}),
            mean(confidence_lookup.get(claim["claim_id"], 0.0) for claim in claims),
        ),
        reverse=True,
    )
    filtered_singleton_count = eligible_count - sum(
        len(group) for group in ordered_groups
    )
    clusters: list[dict[str, Any]] = []
    for cluster_index, claims in enumerate(ordered_groups, start=1):
        paper_set = sorted({claim["paper_id"] for claim in claims})
        cluster_claim_ids = {str(claim["claim_id"]) for claim in claims}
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
            stance = _infer_support_stance(
                paper_claims=paper_claims,
                cluster_claim_ids=cluster_claim_ids,
                relation_lookup=relation_lookup,
            )
            paper_stances[paper_id] = stance
            claim_evidences = evidence_lookup.get(best_claim["claim_id"], [])
            evidence_types.extend(
                item.get("type") for item in claim_evidences if item.get("type")
            )
            evidence_strengths.extend(
                int(item.get("strength") or 0) for item in claim_evidences
            )
            by_paper.append(
                _build_paper_entry(
                    claim=best_claim,
                    stance=stance,
                    confidence_lookup=confidence_lookup,
                    evidence_lookup=evidence_lookup,
                )
            )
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
        supporting_papers = [
            {
                "paper_id": item["paper_id"],
                "stance": item["stance"],
                "claim_text": item.get("claim_text"),
                "exact_quote": item.get("exact_quote"),
                "datapoints": item.get("datapoints", []),
                "provenance": item.get("provenance", {}),
                "evidences": item.get("evidences", []),
            }
            for item in by_paper
            if item.get("stance") in {"AGREE", "REFINE"}
        ]
        opposing_papers = _collect_opposing_papers(
            cluster_claim_ids=cluster_claim_ids,
            supporting_paper_ids={item["paper_id"] for item in supporting_papers},
            eligible_claims=eligible_claims,
            relation_lookup=relation_lookup,
            confidence_lookup=confidence_lookup,
            evidence_lookup=evidence_lookup,
        )
        for item in opposing_papers:
            paper_stances[item["paper_id"]] = item["stance"]
        by_paper.extend(opposing_papers)
        papers_agree = sum(1 for stance in paper_stances.values() if stance == "AGREE")
        papers_contradict = sum(
            1 for stance in paper_stances.values() if stance == "CONTRADICT"
        )
        papers_refine = sum(
            1 for stance in paper_stances.values() if stance == "REFINE"
        )
        mentioned = len(paper_stances)
        agreement_denominator = max(1, papers_agree + papers_contradict + papers_refine)
        representative_record = claim_records[str(representative_claim["claim_id"])]
        absent_papers = [
            _build_absent_paper_entry(
                source_record=representative_record,
                absent_paper_id=paper_id,
                claim_records_by_paper=claim_records_by_paper,
            )
            for paper_id in paper_ids
            if paper_id not in paper_stances
        ]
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
                "paper_ids": sorted(
                    {*paper_set, *(item["paper_id"] for item in opposing_papers)}
                ),
                "by_paper": by_paper,
                "section_contract": {
                    "core_claim": representative_claim.get("claim_text"),
                    "supporting_papers": supporting_papers,
                    "opposing_papers": opposing_papers,
                    "unrelated_or_absent_papers": absent_papers,
                },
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
    clustered_claim_ids = {
        claim_id for cluster in clusters for claim_id in cluster.get("claim_ids", [])
    }
    singleton_candidates = [
        eligible_claims[claim_id]
        for claim_id in sorted(eligible_claims)
        if claim_id not in clustered_claim_ids
    ]
    for claim in singleton_candidates:
        clusters.append(
            _singleton_cluster(
                cluster_index=len(clusters) + 1,
                claim=claim,
                confidence_lookup=confidence_lookup,
                evidence_lookup=evidence_lookup,
                eligible_claims=eligible_claims,
                claim_records=claim_records,
                claim_records_by_paper=claim_records_by_paper,
                relation_lookup=relation_lookup,
                paper_ids=paper_ids,
            )
        )
    multi_paper_clusters = sum(
        1 for cluster in clusters if len(cluster["paper_ids"]) >= 2
    )
    report_multi_paper_cluster_ratio = round(
        multi_paper_clusters / max(1, len(clusters)), 3
    )
    clustered_claim_ids = {
        claim_id for cluster in clusters for claim_id in cluster.get("claim_ids", [])
    }
    claims_without_cluster_count = max(0, eligible_count - len(clustered_claim_ids))
    authoritative_surface = _build_authoritative_surface_summary(
        claim_records, paper_ids
    )
    gate_summary = _build_gate_summary(
        claim_records=claim_records,
        linked_claim_ids=linked_claim_ids,
        multi_paper_cluster_count=multi_paper_clusters,
        report_cluster_count=len(clusters),
        report_multi_paper_cluster_ratio=report_multi_paper_cluster_ratio,
    )
    no_relation_surface = relation_count == 0 and multi_paper_clusters == 0
    independent_only = bool(
        relation_count > 0
        and linked_relation_count == 0
        and independent_relation_count == relation_count
    )
    cross_paper_contract = {
        "status": (
            "no_comparable_cross_paper_synthesis_in_authoritative_corpus"
            if no_relation_surface or (independent_only and multi_paper_clusters == 0)
            else "linked_cross_paper_synthesis_present"
        ),
        "rationale": (
            "The authoritative relation payload contains no reviewable cross-paper pairs after authoritative inclusion and candidate seeding, so Phase3 must surface this as source-level no-comparable truth rather than imply a missing synthesis."
            if no_relation_surface
            else (
                "The authoritative relation payload is honest-sparse: the current authoritative corpus produced only independent pairs and no relation-qualified multi-paper cluster, so Phase3 must surface absence rationale rather than imply a missing synthesis."
                if independent_only and multi_paper_clusters == 0
                else "The current authoritative corpus produced at least one linked multi-paper synthesis cluster."
            )
        ),
        "linked_relation_count": linked_relation_count,
        "independent_relation_count": independent_relation_count,
        "candidate_pair_count": int(
            relations.get("summary", {}).get("candidate_pair_count", 0)
        ),
        "authoritative_included_count": authoritative_surface[
            "authoritative_included_count"
        ],
        "authoritative_excluded_count": authoritative_surface[
            "authoritative_excluded_count"
        ],
    }
    return {
        "run_id": run_id,
        "phase": "phase3",
        "generated_at": generated_at,
        "route": {
            "mode": "relation-connected-components",
            "provider_tier": "heuristic",
            "degraded": False,
        },
        "clusters": clusters,
        "authoritative_surface": authoritative_surface,
        "gate_summary": gate_summary,
        "cross_paper_contract": cross_paper_contract,
        "summary": {
            "cluster_count": len(clusters),
            "eligible_claim_count": eligible_count,
            "final_claim_count": len(claim_records),
            "filtered_singleton_count": filtered_singleton_count,
            "relation_count": relation_count,
            "linked_relation_count": linked_relation_count,
            "independent_relation_count": independent_relation_count,
            "claims_without_cluster_count": claims_without_cluster_count,
            "independent_only": independent_only,
            "multi_paper_cluster_ratio": report_multi_paper_cluster_ratio,
            "authoritative_included_count": authoritative_surface[
                "authoritative_included_count"
            ],
            "authoritative_excluded_count": authoritative_surface[
                "authoritative_excluded_count"
            ],
        },
    }
