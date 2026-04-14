from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from server.stages.claim_relation_build.candidate_semantics import infer_outcomes

_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "in",
    "into",
    "is",
    "of",
    "on",
    "or",
    "that",
    "the",
    "their",
    "this",
    "to",
    "vs",
    "was",
    "were",
    "with",
}
_COMPARATOR_TERMS = {
    "placebo",
    "control",
    "usual care",
    "standard care",
    "glt",
    "glts",
    "oad",
    "oads",
}
_TOPIC_TAG_PATTERNS = {
    "glycemic_target_policy": (
        "hba1c",
        "glycemic target",
        "glycemic targets",
        "glycemic control",
        "blood-glucose-control",
        "blood glucose control",
        "glucose control",
        "treatment goals",
        "recommended goals",
    ),
    "individualized_target_policy": (
        "individualized",
        "individualised",
        "individualized medicine",
        "individual treatment goals",
    ),
    "blood_pressure_target_policy": (
        "blood pressure",
        "bp control",
        "bp targets",
    ),
}
ALLOWED_RELATION_ROLES = {
    "primary_finding",
    "recommendation",
    "objective",
    "hypothesis",
}


def evidence_by_claim(
    final_evidences: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for evidence in final_evidences:
        claim_id = str(evidence.get("final_claim_id") or "")
        if claim_id:
            rows[claim_id].append(evidence)
    return rows


def entity_refs_from_graph(
    graph_nodes: list[dict[str, Any]], graph_edges: list[dict[str, Any]]
) -> dict[str, set[str]]:
    claim_node_to_ref: dict[str, str] = {}
    entity_node_to_ref: dict[str, str] = {}
    for node in graph_nodes:
        node_type = str(node.get("node_type") or "")
        if node_type == "final_claim":
            claim_node_to_ref[str(node.get("node_id") or "")] = str(
                node.get("ref_id") or ""
            )
        elif node_type == "entity":
            entity_node_to_ref[str(node.get("node_id") or "")] = str(
                node.get("ref_id") or ""
            )
    refs: dict[str, set[str]] = {}
    for edge in graph_edges:
        if edge.get("edge_type") != "about_entity":
            continue
        claim_id = claim_node_to_ref.get(str(edge.get("source_id") or ""))
        entity_id = entity_node_to_ref.get(str(edge.get("target_id") or ""))
        if claim_id and entity_id:
            refs.setdefault(claim_id, set()).add(entity_id)
    return refs


def claim_profile(
    claim: dict[str, Any],
    entity_refs_by_claim: dict[str, set[str]],
    evidence_rows_by_claim: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    claim_id = str(claim.get("final_claim_id") or "")
    claim_text = str(claim.get("claim_text") or "")
    evidence_rows = evidence_rows_by_claim.get(claim_id, [])
    exact_quotes = [
        str(row.get("exact_quote") or "").strip()
        for row in evidence_rows
        if row.get("exact_quote")
    ]
    combined_text = " ".join([claim_text, *exact_quotes]).strip()
    drugs = normalize_terms(claim.get("drugs") or [])
    therapy_classes = normalize_terms(claim.get("therapy_classes") or [])
    comparators = sorted(
        set(extract_comparator_terms(combined_text))
        | {item for item in drugs if item in _COMPARATOR_TERMS}
    )
    interventions = sorted({item for item in drugs if item not in _COMPARATOR_TERMS})
    outcomes = sorted(
        {
            *normalize_terms(claim.get("outcomes") or []),
            *infer_outcomes(combined_text),
        }
    )
    populations = normalize_terms(claim.get("populations") or [])
    topic_tags = infer_topic_tags(combined_text)
    return {
        "claim_id": claim_id,
        "paper_id": str(claim.get("paper_id") or ""),
        "claim_text": claim_text,
        "claim_role": str(claim.get("claim_role") or "unknown"),
        "source_scope": str(claim.get("source_scope") or "unknown"),
        "paper_genre": str(claim.get("paper_genre") or "unknown"),
        "study_design": str(
            claim.get("study_design") or claim.get("paper_genre") or "unknown"
        ),
        "evidence_level": str(claim.get("evidence_level") or "unknown"),
        "direction": direction_bucket(claim.get("direction")),
        "entity_refs": entity_refs_by_claim.get(claim_id, set()),
        "interventions": interventions,
        "therapy_classes": therapy_classes,
        "comparators": comparators,
        "outcomes": outcomes,
        "populations": populations,
        "terms": claim_terms(combined_text),
        "focus": claim_focus(claim, combined_text, outcomes),
        "topic_tags": topic_tags,
        "policy_position": infer_policy_position(combined_text, topic_tags),
        "support_refs": [
            {
                "final_evidence_id": str(row.get("final_evidence_id") or ""),
                "source_type": str(row.get("source_type") or ""),
                "source_id": str(row.get("source_id") or ""),
                "exact_quote": str(row.get("exact_quote") or "")[:240],
                "provenance_refs": row.get("provenance_refs") or [],
            }
            for row in evidence_rows[:2]
        ],
    }


def direction_bucket(value: Any) -> str:
    lowered = str(value or "").lower()
    if lowered in {"positive", "supportive", "support", "supports"}:
        return "supportive"
    if lowered in {"negative", "contradictory", "contradict", "harm"}:
        return "contradictory"
    return "mixed"


def claim_focus(claim: dict[str, Any], combined_text: str, outcomes: list[str]) -> str:
    lowered = combined_text.lower()
    if str(claim.get("claim_role") or "") == "recommendation":
        return "recommendation"
    if "adverse" in lowered or "nausea" in lowered or "vomiting" in lowered:
        return "safety"
    if "trial" in lowered and "endpoint" in lowered:
        return "design"
    if "bias" in lowered or "search strategy" in lowered or "omission" in lowered:
        return "limitation"
    if outcomes:
        return "result"
    return "general_statement"


def infer_topic_tags(text: str) -> list[str]:
    lowered = text.lower()
    tags: set[str] = set()
    for tag, patterns in _TOPIC_TAG_PATTERNS.items():
        if any(pattern in lowered for pattern in patterns):
            tags.add(tag)
    management_action_present = any(
        token in lowered
        for token in {
            "target",
            "targets",
            "goal",
            "goals",
            "recommend",
            "recommended",
            "optimize",
            "optimizing",
            "intensive",
            "aggressive",
        }
    )
    diabetes_control_context = any(
        token in lowered
        for token in {
            "glycemic",
            "glucose",
            "hba1c",
            "diabetes",
        }
    )
    if management_action_present and diabetes_control_context:
        tags.add("glycemic_target_policy")
    return sorted(tags)


def infer_policy_position(text: str, topic_tags: list[str]) -> str:
    lowered = text.lower()
    if "glycemic_target_policy" not in topic_tags:
        return "neutral"
    if any(
        token in lowered
        for token in {
            "rather than changing",
            "current glycemic target",
            "current goals",
            "individualized",
            "individualised",
            "best interests",
            "consult with their healthcare team",
        }
    ):
        return "individualized_or_current_goal"
    if any(
        token in lowered
        for token in {
            "caution should be exercised",
            "careful decrease",
            "carefully decrease",
            "severe-stage",
            "severe stage",
        }
    ):
        return "cautious_tightening"
    if any(
        token in lowered
        for token in {
            "should not be afraid",
            "optimize glycemic control",
            "target hba1c",
            "target hba1c level",
            "intensive blood-glucose-control",
            "glucose-control strategy",
            "as low as possible",
            "well below those that are currently recommended",
        }
    ):
        return "tighter_control"
    return "neutral"


def normalize_terms(values: list[Any]) -> list[str]:
    return sorted({str(item).strip().lower() for item in values if str(item).strip()})


def extract_comparator_terms(text: str) -> list[str]:
    lowered = text.lower()
    found = [term for term in _COMPARATOR_TERMS if term in lowered]
    return sorted(set(found))


def overlap(
    left_values: list[str] | set[str], right_values: list[str] | set[str]
) -> tuple[list[str], list[str], list[str]]:
    left = {str(item) for item in left_values if str(item).strip()}
    right = {str(item) for item in right_values if str(item).strip()}
    return sorted(left & right), sorted(left - right), sorted(right - left)


def claim_terms(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", text.lower())
        if len(token) > 2 and token not in _STOPWORDS
    }


def excerpt(claim: dict[str, Any], limit: int = 160) -> str:
    text = " ".join(str(claim.get("claim_text") or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."
