from __future__ import annotations

import re
from typing import Any


def stable_relation_decision(
    *,
    left: dict[str, Any],
    right: dict[str, Any],
    dimension: dict[str, Any],
    semantic_judgement: dict[str, Any],
) -> dict[str, Any]:
    same_question = bool(dimension.get("same_question"))
    if not same_question:
        return {
            "same_question": False,
            "relation": "INDEPENDENT",
            "contradiction_type": None,
            "decision_source": "stable_boundary_contract",
        }
    if _numeric_target_conflict(left, right):
        return {
            "same_question": True,
            "relation": "CONTRADICT",
            "contradiction_type": "population_scope_conflict",
            "decision_source": "stable_numeric_target_conflict",
        }
    directions = {
        str(dimension.get("left_direction") or ""),
        str(dimension.get("right_direction") or ""),
    }
    if "supportive" in directions and "contradictory" in directions:
        return {
            "same_question": True,
            "relation": "CONTRADICT",
            "contradiction_type": "outcome_direction_conflict",
            "decision_source": "stable_direction_contract",
        }
    if _has_refinement_signal(dimension):
        return {
            "same_question": True,
            "relation": "REFINE",
            "contradiction_type": None,
            "decision_source": "stable_refinement_contract",
        }
    provider_relation = str(semantic_judgement.get("relation") or "").upper()
    if provider_relation in {"AGREE", "REFINE", "CONTRADICT"}:
        return {
            "same_question": True,
            "relation": provider_relation,
            "contradiction_type": semantic_judgement.get("contradiction_type"),
            "decision_source": "stable_provider_passthrough",
        }
    return {
        "same_question": True,
        "relation": "AGREE",
        "contradiction_type": None,
        "decision_source": "stable_default_agree",
    }


def has_stable_semantic_anchor(
    left_profile: dict[str, Any], right_profile: dict[str, Any]
) -> bool:
    shared = [
        set(left_profile.get("outcomes") or [])
        & set(right_profile.get("outcomes") or []),
        set(left_profile.get("interventions") or [])
        & set(right_profile.get("interventions") or []),
        set(left_profile.get("entity_refs") or [])
        & set(right_profile.get("entity_refs") or []),
    ]
    if any(shared_set for shared_set in shared):
        return True
    term_overlap = set(left_profile.get("terms") or set()) & set(
        right_profile.get("terms") or set()
    )
    return len(term_overlap) >= 4


def _has_refinement_signal(dimension: dict[str, Any]) -> bool:
    reasons = [str(item) for item in (dimension.get("difference_reasons") or [])]
    formal_boundary = dict(dimension.get("formal_boundary") or {})
    refinement_axes = [
        str(item) for item in (formal_boundary.get("refinement_axes") or [])
    ]
    return bool(
        reasons
        or refinement_axes
        or str(dimension.get("left_claim_role") or "")
        != str(dimension.get("right_claim_role") or "")
    )


def _numeric_target_conflict(left: dict[str, Any], right: dict[str, Any]) -> bool:
    left_ranges = _extract_numeric_ranges(str(left.get("claim_text") or ""))
    right_ranges = _extract_numeric_ranges(str(right.get("claim_text") or ""))
    if not left_ranges or not right_ranges:
        return False
    return all(not _ranges_overlap(a, b) for a in left_ranges for b in right_ranges)


def _extract_numeric_ranges(text: str) -> list[tuple[float, float]]:
    lowered = " ".join(text.lower().split())
    ranges: list[tuple[float, float]] = []
    for match in re.finditer(
        r"(?:between|from)\s+(\d+(?:\.\d+)?)%?\s+(?:and|to)\s+(\d+(?:\.\d+)?)%",
        lowered,
    ):
        low = float(match.group(1))
        high = float(match.group(2))
        ranges.append((min(low, high), max(low, high)))
    for match in re.finditer(
        r"(?:less than|below|under|<)\s*(\d+(?:\.\d+)?)%", lowered
    ):
        value = float(match.group(1))
        ranges.append((float("-inf"), value))
    for match in re.finditer(
        r"(?:greater than|more than|above|over|>)\s*(\d+(?:\.\d+)?)%", lowered
    ):
        value = float(match.group(1))
        ranges.append((value, float("inf")))
    return ranges


def _ranges_overlap(left: tuple[float, float], right: tuple[float, float]) -> bool:
    return max(left[0], right[0]) < min(left[1], right[1])
