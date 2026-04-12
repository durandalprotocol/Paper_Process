from __future__ import annotations

import re
from itertools import combinations
from typing import Any
from uuid import uuid4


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
    "was",
    "were",
    "with",
}


def build_cross_paper_relations(
    *,
    run_id: str,
    graph_nodes: list[dict[str, Any]],
    graph_edges: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    entity_refs_by_claim = _entity_refs_from_graph(graph_nodes, graph_edges)
    sorted_claims = sorted(final_claims, key=lambda item: item["final_claim_id"])
    for left, right in combinations(sorted_claims, 2):
        if left["paper_id"] == right["paper_id"]:
            continue
        dimension = _dimension_comparison(left, right, entity_refs_by_claim)
        if not dimension["candidate_pair"]:
            continue
        relation = _relation(dimension)
        if relation == "INDEPENDENT":
            continue
        claim_a_id, claim_b_id = sorted(
            [left["final_claim_id"], right["final_claim_id"]]
        )
        rows.append(
            {
                "relation_id": str(uuid4()),
                "run_id": run_id,
                "claim_a_id": claim_a_id,
                "claim_b_id": claim_b_id,
                "relation": relation,
                "contradiction_type": _contradiction_type(relation, dimension),
                "explanation": _explanation(left, right, relation, dimension),
                "dimension_comparison": dimension,
                "model_role": "semantic_rule_based_cross_paper_relation_judgement",
            }
        )
    return {"cross_paper_relations_cross_paper_relation_judgement": rows}


def _entity_refs_from_graph(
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


def _dimension_comparison(
    left: dict[str, Any],
    right: dict[str, Any],
    entity_refs_by_claim: dict[str, set[str]],
) -> dict[str, Any]:
    shared_entities, left_only_entities, right_only_entities = _overlap(
        entity_refs_by_claim.get(left["final_claim_id"], set()),
        entity_refs_by_claim.get(right["final_claim_id"], set()),
    )
    shared_outcomes, left_only_outcomes, right_only_outcomes = _overlap(
        left.get("outcomes") or [], right.get("outcomes") or []
    )
    shared_drugs, left_only_drugs, right_only_drugs = _overlap(
        left.get("drugs") or [], right.get("drugs") or []
    )
    shared_populations, left_only_populations, right_only_populations = _overlap(
        left.get("populations") or [], right.get("populations") or []
    )
    left_terms = _claim_terms(left)
    right_terms = _claim_terms(right)
    shared_terms, _, _ = _overlap(left_terms, right_terms)
    text_similarity = _jaccard(left_terms, right_terms)
    left_position = _semantic_position(left)
    right_position = _semantic_position(right)
    same_family = left.get("claim_family_id") == right.get("claim_family_id")
    semantic_anchor = _semantic_anchor(
        left=left,
        right=right,
        shared_outcomes=shared_outcomes,
        shared_drugs=shared_drugs,
        shared_entities=shared_entities,
        shared_terms=shared_terms,
    )
    role_comparable = {
        str(left.get("claim_role") or ""),
        str(right.get("claim_role") or ""),
    } <= {"primary_finding", "recommendation"}
    candidate_pair = bool(
        role_comparable
        and (
            shared_outcomes
            or shared_entities
            or shared_populations
            or (shared_drugs and text_similarity >= 0.12)
            or (same_family and text_similarity >= 0.22)
            or text_similarity >= 0.32
        )
    )
    same_question = bool(
        semantic_anchor != "generic-topic"
        or shared_outcomes
        or shared_drugs
        or shared_entities
        or text_similarity >= 0.18
    )
    difference_reasons: list[str] = []
    if left_only_populations or right_only_populations:
        difference_reasons.append("population scope differs")
    if str(left.get("study_design") or "") != str(right.get("study_design") or ""):
        difference_reasons.append("study design differs")
    if str(left.get("evidence_level") or "") != str(right.get("evidence_level") or ""):
        difference_reasons.append("evidence level differs")
    if left_position["target_strategy"] != right_position["target_strategy"]:
        difference_reasons.append("target strategy differs")
    if left_position["outcome_polarity"] != right_position["outcome_polarity"]:
        difference_reasons.append("outcome polarity differs")
    if str(left.get("claim_role") or "") != str(right.get("claim_role") or ""):
        difference_reasons.append("claim role differs")
    return {
        "semantic_anchor": semantic_anchor,
        "question_signature": semantic_anchor,
        "candidate_pair": candidate_pair,
        "same_question": same_question,
        "text_similarity": round(text_similarity, 3),
        "shared_entities": shared_entities,
        "left_only_entities": left_only_entities,
        "right_only_entities": right_only_entities,
        "shared_outcomes": shared_outcomes,
        "left_only_outcomes": left_only_outcomes,
        "right_only_outcomes": right_only_outcomes,
        "shared_drugs": shared_drugs,
        "left_only_drugs": left_only_drugs,
        "right_only_drugs": right_only_drugs,
        "shared_populations": shared_populations,
        "left_only_populations": left_only_populations,
        "right_only_populations": right_only_populations,
        "shared_terms": shared_terms[:12],
        "same_family": same_family,
        "role_comparable": role_comparable,
        "left_claim_role": left.get("claim_role"),
        "right_claim_role": right.get("claim_role"),
        "left_study_design": left.get("study_design"),
        "right_study_design": right.get("study_design"),
        "left_evidence_level": left.get("evidence_level"),
        "right_evidence_level": right.get("evidence_level"),
        "left_position": left_position,
        "right_position": right_position,
        "left_direction": str(left.get("direction") or "mixed"),
        "right_direction": str(right.get("direction") or "mixed"),
        "difference_reasons": difference_reasons,
        "left_claim_excerpt": _excerpt(left),
        "right_claim_excerpt": _excerpt(right),
    }


def _semantic_position(claim: dict[str, Any]) -> dict[str, str]:
    lowered = str(claim.get("claim_text") or "").lower()
    target_strategy = "mixed"
    if any(
        token in lowered
        for token in (
            "individualized",
            "personalized",
            "less stringent",
            "avoid intensive",
            "deintens",
            "frail",
            "older adult",
        )
    ):
        target_strategy = "individualized"
    elif any(
        token in lowered
        for token in (
            "intensive",
            "tight control",
            "strict target",
            "lower hba1c",
            "aggressive control",
        )
    ):
        target_strategy = "intensive"
    outcome_polarity = "neutral"
    direction = str(claim.get("direction") or "")
    if any(
        token in lowered
        for token in (
            "higher mortality",
            "no benefit",
            "did not reduce",
            "harm",
            "risk increased",
            "severe hypoglycemia",
        )
    ):
        outcome_polarity = "negative"
    elif any(
        token in lowered
        for token in (
            "reduced",
            "improved",
            "benefit",
            "lower risk",
            "recommended",
            "recommend",
            "should",
        )
    ):
        outcome_polarity = "positive"
    elif direction == "supportive":
        outcome_polarity = "positive"
    elif direction == "contradictory":
        outcome_polarity = "negative"
    return {
        "target_strategy": target_strategy,
        "outcome_polarity": outcome_polarity,
        "direction": direction or "mixed",
    }


def _semantic_anchor(
    *,
    left: dict[str, Any],
    right: dict[str, Any],
    shared_outcomes: list[str],
    shared_drugs: list[str],
    shared_entities: list[str],
    shared_terms: list[str],
) -> str:
    if shared_outcomes:
        return f"outcome:{shared_outcomes[0]}"
    if shared_entities:
        return f"entity:{shared_entities[0]}"
    family = left.get("claim_family_id") or right.get("claim_family_id")
    if family and shared_terms:
        return f"family:{family}"
    if shared_drugs:
        return f"strategy:{shared_drugs[0]}"
    if shared_terms:
        return f"text:{shared_terms[0]}"
    return "generic-topic"


def _relation(dimension: dict[str, Any]) -> str:
    if not dimension["candidate_pair"] or not dimension["same_question"]:
        return "INDEPENDENT"
    if _is_contradiction(dimension):
        return "CONTRADICT"
    if _is_agreement(dimension):
        return "AGREE"
    return "REFINE"


def _is_contradiction(dimension: dict[str, Any]) -> bool:
    left_position = dimension["left_position"]
    right_position = dimension["right_position"]
    strategy_conflict = {
        left_position["target_strategy"],
        right_position["target_strategy"],
    } == {"individualized", "intensive"}
    polarity_conflict = {
        left_position["outcome_polarity"],
        right_position["outcome_polarity"],
    } == {"positive", "negative"}
    return bool(dimension["same_question"] and (strategy_conflict or polarity_conflict))


def _is_agreement(dimension: dict[str, Any]) -> bool:
    left_position = dimension["left_position"]
    right_position = dimension["right_position"]
    return bool(
        dimension["same_question"]
        and left_position["target_strategy"] == right_position["target_strategy"]
        and left_position["outcome_polarity"] == right_position["outcome_polarity"]
        and not dimension["left_only_populations"]
        and not dimension["right_only_populations"]
    )


def _contradiction_type(relation: str, dimension: dict[str, Any]) -> str | None:
    if relation != "CONTRADICT":
        return None
    if "target strategy differs" in dimension["difference_reasons"]:
        return "target_strategy_conflict"
    if "population scope differs" in dimension["difference_reasons"]:
        return "population_scope_conflict"
    return "outcome_direction_conflict"


def _explanation(
    left: dict[str, Any],
    right: dict[str, Any],
    relation: str,
    dimension: dict[str, Any],
) -> str:
    anchor = dimension["semantic_anchor"]
    overlap = []
    if dimension["shared_outcomes"]:
        overlap.append(f"shared outcomes={', '.join(dimension['shared_outcomes'])}")
    if dimension["shared_drugs"]:
        overlap.append(f"shared strategies={', '.join(dimension['shared_drugs'])}")
    if dimension["shared_populations"]:
        overlap.append(
            f"shared populations={', '.join(dimension['shared_populations'])}"
        )
    if not overlap:
        overlap.append(f"anchor={anchor}")
    difference_text = (
        ", ".join(dimension["difference_reasons"]) or "no major structural difference"
    )
    left_position = dimension["left_position"]
    right_position = dimension["right_position"]
    if relation == "CONTRADICT":
        return (
            f"Both claims address {anchor} ({'; '.join(overlap)}), but they make incompatible statements. "
            f"Claim A ({left.get('claim_role')}, {left.get('study_design')}, direction={dimension['left_direction']}): '{dimension['left_claim_excerpt']}'. "
            f"Claim B ({right.get('claim_role')}, {right.get('study_design')}, direction={dimension['right_direction']}): '{dimension['right_claim_excerpt']}'. "
            f"Structured differences: {difference_text}."
        )
    if relation == "AGREE":
        return (
            f"Both claims address {anchor} ({'; '.join(overlap)}) and stay semantically compatible. "
            f"Claim A ({left.get('claim_role')}, {left.get('study_design')}): '{dimension['left_claim_excerpt']}'. "
            f"Claim B ({right.get('claim_role')}, {right.get('study_design')}): '{dimension['right_claim_excerpt']}'. "
            f"Residual differences: {difference_text}."
        )
    return (
        f"Both claims address {anchor} ({'; '.join(overlap)}), but one adds a narrower condition or evidence frame rather than directly opposing the other. "
        f"Claim A ({left.get('claim_role')}, {left.get('study_design')}): '{dimension['left_claim_excerpt']}'. "
        f"Claim B ({right.get('claim_role')}, {right.get('study_design')}): '{dimension['right_claim_excerpt']}'. "
        f"Refinement signals: {difference_text}."
    )


def _overlap(
    left_values: list[str] | set[str], right_values: list[str] | set[str]
) -> tuple[list[str], list[str], list[str]]:
    left = {str(item) for item in left_values if str(item).strip()}
    right = {str(item) for item in right_values if str(item).strip()}
    return sorted(left & right), sorted(left - right), sorted(right - left)


def _claim_terms(claim: dict[str, Any]) -> set[str]:
    return {
        token
        for token in re.findall(
            r"[a-z0-9]+", str(claim.get("claim_text") or "").lower()
        )
        if len(token) > 2 and token not in _STOPWORDS
    }


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _excerpt(claim: dict[str, Any], limit: int = 160) -> str:
    text = " ".join(str(claim.get("claim_text") or "").split())
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."
