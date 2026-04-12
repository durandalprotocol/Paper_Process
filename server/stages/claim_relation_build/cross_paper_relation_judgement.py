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
                "model_role": "formal_semantic_cross_paper_relation_judgement",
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
    left_profile = _claim_profile(left, entity_refs_by_claim)
    right_profile = _claim_profile(right, entity_refs_by_claim)

    shared_entities, left_only_entities, right_only_entities = _overlap(
        left_profile["entity_refs"], right_profile["entity_refs"]
    )
    shared_outcomes, left_only_outcomes, right_only_outcomes = _overlap(
        left_profile["outcome_anchors"], right_profile["outcome_anchors"]
    )
    shared_drugs, left_only_drugs, right_only_drugs = _overlap(
        left_profile["normalized_drugs"], right_profile["normalized_drugs"]
    )
    shared_therapy_classes, left_only_therapy_classes, right_only_therapy_classes = (
        _overlap(left_profile["therapy_classes"], right_profile["therapy_classes"])
    )
    shared_populations, left_only_populations, right_only_populations = _overlap(
        left_profile["populations"], right_profile["populations"]
    )
    shared_semantic_families, _, _ = _overlap(
        left_profile["semantic_families"], right_profile["semantic_families"]
    )
    shared_theme_buckets, _, _ = _overlap(
        left_profile["theme_buckets"], right_profile["theme_buckets"]
    )
    shared_surface_roles, _, _ = _overlap(
        left_profile["surface_roles"], right_profile["surface_roles"]
    )
    shared_terms, _, _ = _overlap(left_profile["terms"], right_profile["terms"])
    text_similarity = _jaccard(left_profile["terms"], right_profile["terms"])
    same_study_design = left_profile["study_design"] == right_profile["study_design"]
    same_evidence_level = (
        left_profile["evidence_level"] == right_profile["evidence_level"]
    )
    direction_pair = sorted({left_profile["direction"], right_profile["direction"]})
    authoritative_pair = (
        left_profile["authority_included"] and right_profile["authority_included"]
    )

    basis_bits: list[str] = []
    basis_strength = 0.0
    if shared_outcomes:
        basis_strength += 0.35
        basis_bits.append(f"shared_outcomes={shared_outcomes[:3]}")
    if shared_drugs:
        basis_strength += 0.25
        basis_bits.append(f"shared_drugs={shared_drugs[:3]}")
    if shared_therapy_classes:
        basis_strength += 0.2
        basis_bits.append(f"shared_therapy_classes={shared_therapy_classes[:3]}")
    if shared_semantic_families:
        basis_strength += 0.15
        basis_bits.append(f"shared_semantic_families={shared_semantic_families[:3]}")
    if shared_populations:
        basis_strength += 0.1
        basis_bits.append(f"shared_populations={shared_populations[:3]}")
    if shared_entities:
        basis_strength += 0.1
        basis_bits.append("shared_entities")
    if shared_theme_buckets:
        basis_strength += 0.1
        basis_bits.append(f"theme_bucket={shared_theme_buckets[0]}")
    basis_strength += min(0.15, text_similarity * 0.3)
    basis_strength = round(min(basis_strength, 1.0), 3)

    comparable_surface = bool(
        shared_surface_roles and set(shared_surface_roles) == {"outcome"}
    )
    explicit_same_question = bool(
        shared_outcomes
        and (shared_drugs or shared_therapy_classes)
        or shared_outcomes
        and shared_semantic_families
        and shared_theme_buckets
        or shared_drugs
        and shared_semantic_families
    )
    question_signature = _question_signature(
        shared_outcomes=shared_outcomes,
        shared_drugs=shared_drugs,
        shared_therapy_classes=shared_therapy_classes,
        shared_semantic_families=shared_semantic_families,
        shared_theme_buckets=shared_theme_buckets,
    )
    candidate_pair = bool(
        authoritative_pair
        and comparable_surface
        and basis_strength >= 0.55
        and explicit_same_question
        and question_signature != "generic-topic"
    )
    same_question = bool(candidate_pair and basis_strength >= 0.65)
    overlap_score = round(
        min(
            1.0,
            0.5 * basis_strength
            + min(0.3, len(shared_outcomes) * 0.1)
            + min(0.2, len(shared_drugs + shared_therapy_classes) * 0.08),
        ),
        3,
    )

    difference_reasons: list[str] = []
    if left_only_populations or right_only_populations:
        difference_reasons.append("population scope differs")
    if left_only_drugs or right_only_drugs:
        difference_reasons.append("intervention frame differs")
    if not same_study_design:
        difference_reasons.append("study design differs")
    if not same_evidence_level:
        difference_reasons.append("evidence level differs")
    if left_profile["direction"] != right_profile["direction"]:
        difference_reasons.append("claim direction differs")

    return {
        "authoritative_pair": authoritative_pair,
        "candidate_pair": candidate_pair,
        "same_question": same_question,
        "question_signature": question_signature,
        "semantic_anchor": question_signature,
        "comparable_surface": comparable_surface,
        "basis_strength": basis_strength,
        "question_fit": basis_strength,
        "overlap_score": overlap_score,
        "basis_evidence": basis_bits,
        "shared_entities": shared_entities,
        "left_only_entities": left_only_entities,
        "right_only_entities": right_only_entities,
        "shared_outcomes": shared_outcomes,
        "left_only_outcomes": left_only_outcomes,
        "right_only_outcomes": right_only_outcomes,
        "shared_drugs": shared_drugs,
        "left_only_drugs": left_only_drugs,
        "right_only_drugs": right_only_drugs,
        "shared_therapy_classes": shared_therapy_classes,
        "left_only_therapy_classes": left_only_therapy_classes,
        "right_only_therapy_classes": right_only_therapy_classes,
        "shared_populations": shared_populations,
        "left_only_populations": left_only_populations,
        "right_only_populations": right_only_populations,
        "shared_semantic_families": shared_semantic_families,
        "shared_theme_buckets": shared_theme_buckets,
        "shared_surface_roles": shared_surface_roles,
        "shared_terms": shared_terms[:12],
        "text_similarity": round(text_similarity, 3),
        "same_study_design": same_study_design,
        "same_evidence_level": same_evidence_level,
        "left_claim_role": left.get("claim_role"),
        "right_claim_role": right.get("claim_role"),
        "left_study_design": left_profile["study_design"],
        "right_study_design": right_profile["study_design"],
        "left_evidence_level": left_profile["evidence_level"],
        "right_evidence_level": right_profile["evidence_level"],
        "left_direction": left_profile["direction"],
        "right_direction": right_profile["direction"],
        "direction_pair": direction_pair,
        "difference_reasons": difference_reasons,
        "left_claim_excerpt": _excerpt(left),
        "right_claim_excerpt": _excerpt(right),
        "left_authority": _authority_snapshot(left_profile),
        "right_authority": _authority_snapshot(right_profile),
    }


def _claim_profile(
    claim: dict[str, Any], entity_refs_by_claim: dict[str, set[str]]
) -> dict[str, Any]:
    semantics = claim.get("relation_semantics") or {}
    normalized_drugs = (
        semantics.get("normalized_drugs")
        or semantics.get("canonical_drugs")
        or claim.get("canonical_drugs")
        or claim.get("drugs")
        or []
    )
    therapy_classes = (
        semantics.get("therapy_classes") or claim.get("therapy_classes") or []
    )
    outcome_anchors = semantics.get("outcome_anchors") or claim.get("outcomes") or []
    semantic_families = semantics.get("semantic_families") or []
    theme_bucket = semantics.get("theme_bucket") or ""
    surface_role = semantics.get("surface_role") or ""
    study_design = str(claim.get("study_design") or claim.get("paper_genre") or "")
    evidence_level = str(claim.get("evidence_level") or "")
    claim_id = str(claim.get("final_claim_id") or "")
    return {
        "claim_id": claim_id,
        "authority_included": bool(claim.get("relation_authority_included")),
        "authority_category": str(claim.get("relation_authority_category") or ""),
        "authority_lane": str(claim.get("relation_authority_lane") or ""),
        "authority_reason": str(claim.get("relation_authority_reason") or ""),
        "paper_id": str(claim.get("paper_id") or ""),
        "study_design": study_design or "unknown",
        "evidence_level": evidence_level or "unknown",
        "direction": _direction_bucket(claim.get("direction")),
        "entity_refs": entity_refs_by_claim.get(claim_id, set()),
        "outcome_anchors": {str(item) for item in outcome_anchors if str(item).strip()},
        "normalized_drugs": {
            str(item) for item in normalized_drugs if str(item).strip()
        },
        "therapy_classes": {str(item) for item in therapy_classes if str(item).strip()},
        "populations": {
            str(item) for item in (claim.get("populations") or []) if str(item).strip()
        },
        "semantic_families": {
            str(item) for item in semantic_families if str(item).strip()
        },
        "theme_buckets": {theme_bucket} if theme_bucket else set(),
        "surface_roles": {surface_role} if surface_role else set(),
        "terms": _claim_terms(claim),
    }


def _direction_bucket(value: Any) -> str:
    lowered = str(value or "").lower()
    if lowered in {"positive", "supportive", "support", "supports"}:
        return "supportive"
    if lowered in {"negative", "contradictory", "contradict", "harm"}:
        return "contradictory"
    return "mixed"


def _authority_snapshot(profile: dict[str, Any]) -> dict[str, Any]:
    return {
        "authority_included": profile["authority_included"],
        "authority_category": profile["authority_category"],
        "authority_lane": profile["authority_lane"],
        "authority_reason": profile["authority_reason"],
    }


def _question_signature(
    *,
    shared_outcomes: list[str],
    shared_drugs: list[str],
    shared_therapy_classes: list[str],
    shared_semantic_families: list[str],
    shared_theme_buckets: list[str],
) -> str:
    if shared_outcomes and shared_drugs:
        return f"outcome:{shared_outcomes[0]}|drug:{shared_drugs[0]}"
    if shared_outcomes and shared_therapy_classes:
        return f"outcome:{shared_outcomes[0]}|class:{shared_therapy_classes[0]}"
    if shared_outcomes and shared_semantic_families:
        return f"outcome:{shared_outcomes[0]}|family:{shared_semantic_families[0]}"
    if shared_outcomes:
        return f"outcome:{shared_outcomes[0]}"
    if shared_theme_buckets:
        return f"theme:{shared_theme_buckets[0]}"
    return "generic-topic"


def _relation(dimension: dict[str, Any]) -> str:
    if not dimension["candidate_pair"] or not dimension["same_question"]:
        return "INDEPENDENT"
    if _is_contradiction(dimension):
        return "CONTRADICT"
    if _is_refinement(dimension):
        return "REFINE"
    return "AGREE"


def _is_contradiction(dimension: dict[str, Any]) -> bool:
    return set(dimension["direction_pair"]) == {"contradictory", "supportive"}


def _is_refinement(dimension: dict[str, Any]) -> bool:
    return bool(
        dimension["left_only_populations"]
        or dimension["right_only_populations"]
        or dimension["left_only_drugs"]
        or dimension["right_only_drugs"]
        or dimension["left_only_therapy_classes"]
        or dimension["right_only_therapy_classes"]
        or not dimension["same_study_design"]
        or not dimension["same_evidence_level"]
    )


def _contradiction_type(relation: str, dimension: dict[str, Any]) -> str | None:
    if relation != "CONTRADICT":
        return None
    if "population scope differs" in dimension["difference_reasons"]:
        return "population_scope_conflict"
    if "intervention frame differs" in dimension["difference_reasons"]:
        return "intervention_frame_conflict"
    return "outcome_direction_conflict"


def _explanation(
    left: dict[str, Any],
    right: dict[str, Any],
    relation: str,
    dimension: dict[str, Any],
) -> str:
    basis_text = ", ".join(dimension["basis_evidence"]) or "no formal overlap basis"
    difference_text = (
        ", ".join(dimension["difference_reasons"]) or "no major structural difference"
    )
    if relation == "CONTRADICT":
        judgement = "make formally incompatible statements about the same question"
    elif relation == "REFINE":
        judgement = (
            "stay on the same question, but one claim narrows or conditions the other"
        )
    else:
        judgement = "remain semantically aligned on the same question"
    return (
        f"Relation {relation} because both authoritative claims share {basis_text} and therefore map to {dimension['question_signature']}. "
        f"Claim A ({left.get('paper_id')}, {left.get('study_design')}, direction={dimension['left_direction']}): '{dimension['left_claim_excerpt']}'. "
        f"Claim B ({right.get('paper_id')}, {right.get('study_design')}, direction={dimension['right_direction']}): '{dimension['right_claim_excerpt']}'. "
        f"They {judgement}. Structured differences: {difference_text}."
    )


def _overlap(
    left_values: list[str] | set[str], right_values: list[str] | set[str]
) -> tuple[list[str], list[str], list[str]]:
    left = {str(item) for item in left_values if str(item).strip()}
    right = {str(item) for item in right_values if str(item).strip()}
    return sorted(left & right), sorted(left - right), sorted(right - left)


def _claim_terms(claim: dict[str, Any]) -> set[str]:
    text = " ".join(
        [
            str(claim.get("claim_text") or ""),
            str((claim.get("relation_semantics") or {}).get("normalized_text") or ""),
        ]
    )
    return {
        token
        for token in re.findall(r"[a-z0-9]+", text.lower())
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
