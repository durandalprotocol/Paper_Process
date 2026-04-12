from __future__ import annotations

from itertools import combinations
from typing import Any
from uuid import uuid4


def build_cross_paper_relations(
    *,
    run_id: str,
    final_claims: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    sorted_claims = sorted(final_claims, key=lambda item: item["final_claim_id"])
    for left, right in combinations(sorted_claims, 2):
        if left["paper_id"] == right["paper_id"]:
            continue
        relation = _relation(left["claim_text"], right["claim_text"])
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
                "contradiction_type": "target_strategy_conflict"
                if relation == "CONTRADICT"
                else None,
                "explanation": _explanation(
                    left["claim_text"], right["claim_text"], relation
                ),
                "dimension_comparison": {
                    "left_family": left["claim_family_id"],
                    "right_family": right["claim_family_id"],
                },
                "model_role": "rule_based_cross_paper_relation_judgement",
            }
        )
    return {"cross_paper_relations_cross_paper_relation_judgement": rows}


def _relation(left: str, right: str) -> str:
    left_lower = left.lower()
    right_lower = right.lower()
    shared_focus = any(
        token in left_lower and token in right_lower
        for token in (
            "glycemic",
            "glucose",
            "hba1c",
            "target",
            "microvascular",
            "cardiovascular",
        )
    )
    if not shared_focus:
        return "INDEPENDENT"
    left_intensive = any(
        token in left_lower for token in ("intensive", "lower", "reduced")
    )
    right_intensive = any(
        token in right_lower for token in ("intensive", "lower", "reduced")
    )
    left_individual = any(
        token in left_lower
        for token in ("individualized", "personalized", "frailty", "older adults")
    )
    right_individual = any(
        token in right_lower
        for token in ("individualized", "personalized", "frailty", "older adults")
    )
    left_harm = any(
        token in left_lower for token in ("higher", "harm", "mortality", "risk")
    )
    right_harm = any(
        token in right_lower for token in ("higher", "harm", "mortality", "risk")
    )
    if (left_harm and right_intensive) or (right_harm and left_intensive):
        return "CONTRADICT"
    if (left_individual and right_intensive) or (right_individual and left_intensive):
        return "REFINE"
    if (left_intensive and right_intensive) or (left_individual and right_individual):
        return "AGREE"
    return "REFINE"


def _explanation(left: str, right: str, relation: str) -> str:
    if relation == "CONTRADICT":
        return "claims describe materially different outcome directions for intensive glycemic control"
    if relation == "REFINE":
        return "claims discuss the same glycemic-target topic with different population or strategy constraints"
    return "claims converge on a similar glycemic-target direction"
