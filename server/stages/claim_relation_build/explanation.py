from __future__ import annotations

from typing import Any


def build_relation_explanation(
    left: dict[str, Any],
    right: dict[str, Any],
    relation: str,
    dimension: dict[str, Any],
) -> str:
    formal_boundary = dimension.get("formal_boundary") or {}
    semantic_judgement = dimension.get("semantic_judgement") or {}
    reasons = ", ".join(formal_boundary.get("reasons") or []) or "same formal question"
    semantic_reasons = (
        ", ".join(semantic_judgement.get("judgement_reasons") or [])
        or "no additional semantic reasoning"
    )
    refinement_axes = ", ".join(formal_boundary.get("refinement_axes") or []) or "none"
    if relation == "CONTRADICT":
        judgement = "make incompatible directional claims inside the same formal question boundary"
    elif relation == "REFINE":
        judgement = "stay on the same formal question but differ on important conditioning dimensions"
    elif relation == "INDEPENDENT":
        judgement = "do not stay on the same formal question and must remain independent rather than controversy-linked"
    else:
        judgement = "stay aligned on the same formal question with no material boundary difference"
    return (
        f"Relation {relation} because the pair followed candidate pair generation into L2 semantic relation judgment. "
        f"Question signature={dimension['question_signature']}. Boundary decision: {reasons}. "
        f"Semantic judgement: {semantic_reasons}. "
        f"Claim A ({left.get('paper_id')}, {left.get('study_design')}, direction={dimension['left_direction']}): '{dimension['left_claim_excerpt']}'. "
        f"Claim B ({right.get('paper_id')}, {right.get('study_design')}, direction={dimension['right_direction']}): '{dimension['right_claim_excerpt']}'. "
        f"They {judgement}. Refinement axes: {refinement_axes}."
    )
