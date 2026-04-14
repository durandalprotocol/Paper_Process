from __future__ import annotations

from typing import Any


def apply_semantic_judgement(
    dimension: dict[str, Any], semantic_judgement: dict[str, Any]
) -> None:
    formal_boundary = dimension.get("formal_boundary") or {}
    judgement_status = str(semantic_judgement.get("judgement_status") or "completed")
    if judgement_status != "completed":
        reason = str(semantic_judgement.get("failure_reason") or "cannot_judge")
        formal_boundary["status"] = "cannot_judge"
        formal_boundary["reasons"] = sorted(
            {
                *(formal_boundary.get("reasons") or []),
                *(semantic_judgement.get("judgement_reasons") or []),
            }
        )
        dimension["formal_boundary"] = formal_boundary
        dimension["same_question"] = False
        dimension["difference_reasons"] = sorted(
            {
                *(dimension.get("difference_reasons") or []),
                *(semantic_judgement.get("judgement_reasons") or []),
            }
        )
        dimension["semantic_judgement"] = {
            "question_status": "cannot_judge",
            "relation": None,
            "judgement_reasons": semantic_judgement.get("judgement_reasons") or [],
            "uncertainty_flags": semantic_judgement.get("uncertainty_flags") or [],
            "provider_route": semantic_judgement.get("provider_route") or {},
            "decision_source": semantic_judgement.get("decision_source") or "unknown",
            "failure_reason": reason,
        }
        return
    final_same_question = bool(semantic_judgement.get("same_question"))
    formal_boundary["status"] = (
        "same_question" if final_same_question else "different_question"
    )
    formal_boundary["reasons"] = sorted(
        {
            *(formal_boundary.get("reasons") or []),
            *(semantic_judgement.get("judgement_reasons") or []),
        }
    )
    formal_boundary["refinement_axes"] = sorted(
        {
            *(formal_boundary.get("refinement_axes") or []),
            *(semantic_judgement.get("refinement_axes") or []),
        }
    )
    dimension["formal_boundary"] = formal_boundary
    dimension["same_question"] = final_same_question
    dimension["difference_reasons"] = sorted(
        {
            *(dimension.get("difference_reasons") or []),
            *(semantic_judgement.get("judgement_reasons") or []),
        }
    )
    dimension["semantic_judgement"] = {
        "question_status": "same_question"
        if final_same_question
        else "different_question",
        "relation": semantic_judgement.get("relation"),
        "judgement_reasons": semantic_judgement.get("judgement_reasons") or [],
        "uncertainty_flags": semantic_judgement.get("uncertainty_flags") or [],
        "provider_route": semantic_judgement.get("provider_route") or {},
        "decision_source": semantic_judgement.get("decision_source") or "unknown",
        "failure_reason": "",
    }


def infer_outcomes(text: str) -> list[str]:
    lowered = text.lower()
    inferred: set[str] = set()
    if "weight" in lowered or "obesity" in lowered:
        inferred.add("weight_loss")
    if any(
        term in lowered for term in {"hba1c", "glycemic", "blood glucose", "glucose"}
    ):
        inferred.add("glycemic_control")
    if any(
        term in lowered for term in {"adverse", "ae", "nausea", "vomiting", "safety"}
    ):
        inferred.add("adverse_events")
    return sorted(inferred)


def generalized_intervention_overlap(
    left_interventions: list[str], right_interventions: list[str]
) -> bool:
    left_general = any(
        is_generalized_intervention_term(item) for item in left_interventions
    )
    right_general = any(
        is_generalized_intervention_term(item) for item in right_interventions
    )
    return (left_general and bool(right_interventions)) or (
        right_general and bool(left_interventions)
    )


def is_generalized_intervention_term(value: str) -> bool:
    lowered = str(value or "").lower()
    return any(
        token in lowered
        for token in {
            "medication",
            "medications",
            "therapy",
            "therapies",
            "agonist",
            "agents",
            "drug class",
        }
    )
