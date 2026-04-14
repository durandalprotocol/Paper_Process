from __future__ import annotations

from typing import Any


def apply_topic_overlay(dimension: dict[str, Any], relation: str) -> None:
    formal_boundary = dimension.get("formal_boundary") or {}
    intervention = formal_boundary.get("intervention") or {}
    outcome = formal_boundary.get("outcome") or {}
    comparator = formal_boundary.get("comparator") or {}
    focus_left = str((formal_boundary.get("focus") or {}).get("left_focus") or "")
    focus_right = str((formal_boundary.get("focus") or {}).get("right_focus") or "")
    focus_anchor = (
        focus_left if focus_left == focus_right and focus_left else "mixed_focus"
    )
    shared_outcome_anchor = (outcome.get("shared_outcomes") or [None])[0]
    shared_entity_anchor = (outcome.get("shared_entities") or [None])[0]
    outcome_anchor = (
        shared_outcome_anchor
        or (f"entity:{shared_entity_anchor}" if shared_entity_anchor else None)
        or "unspecified_outcome_topic"
    )
    intervention_anchor = (
        (intervention.get("shared_interventions") or [None])[0]
        or (intervention.get("shared_therapy_classes") or [None])[0]
        or "mixed_intervention_topic"
    )
    comparator_anchor = (comparator.get("shared_comparators") or [None])[
        0
    ] or "mixed_comparator_topic"
    topic_same_topic = bool(
        dimension.get("candidate_pair")
        and focus_anchor != "mixed_focus"
        and (
            outcome_anchor != "unspecified_outcome_topic"
            or intervention_anchor != "mixed_intervention_topic"
        )
    )
    topic_reasons: list[str] = []
    if topic_same_topic:
        topic_reasons.append(f"shared focus={focus_anchor}")
        if outcome_anchor != "unspecified_outcome_topic":
            topic_reasons.append(f"shared topic outcome anchor={outcome_anchor}")
        if intervention_anchor != "mixed_intervention_topic":
            topic_reasons.append(
                f"shared topic intervention anchor={intervention_anchor}"
            )
        if not dimension.get("same_question"):
            topic_reasons.append(
                "formal same-question boundary stayed closed while broader topic remained aligned"
            )
        if relation == "CONTRADICT":
            topic_reasons.append("formal contradiction inside the broader shared topic")
    topic_tension = bool(
        topic_same_topic
        and (relation == "CONTRADICT" or not dimension.get("same_question"))
    )
    dimension["topic_same_topic"] = topic_same_topic
    dimension["topic_signature"] = (
        f"focus:{focus_anchor}|outcome:{outcome_anchor}|intervention:{intervention_anchor}|comparator:{comparator_anchor}"
        if topic_same_topic
        else None
    )
    dimension["topic_reasons"] = topic_reasons
    dimension["topic_tension"] = topic_tension
