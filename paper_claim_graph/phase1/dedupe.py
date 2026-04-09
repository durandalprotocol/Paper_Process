from __future__ import annotations

from difflib import SequenceMatcher
import re
from typing import Any


SECTION_PRIORITY = {
    "RESULTS": 5,
    "CONCLUSION": 4,
    "ABSTRACT": 3,
    "DISCUSSION": 2,
    "INTRO": 1,
    "OTHER": 0,
}


def _normalize_text(text: str) -> str:
    return " ".join(text.lower().split())


def _token_set(text: str) -> set[str]:
    return {token for token in _normalize_text(text).split() if len(token) > 2}


OUTCOME_SIGNATURES = [
    "non-fatal cardiovascular events",
    "fatal cardiovascular events",
    "combined cardiovascular events",
    "combined cvd events",
    "medication adherence",
    "low-density lipoprotein cholesterol",
    "ldl cholesterol",
    "systolic blood pressure",
    "diastolic blood pressure",
    "blood pressure",
    "heart rate",
]


def _outcome_signature(item: dict[str, Any]) -> str:
    text = _normalize_text(
        " ".join(
            [
                str(item.get("claim_text") or ""),
                str(item.get("exact_quote") or ""),
            ]
        )
    )
    for outcome in OUTCOME_SIGNATURES:
        if outcome in text:
            return outcome
    return ""


def _normalize_stat(stat: str) -> str:
    normalized = _normalize_text(stat)
    replacements = {
        "odds ratio": "or",
        "risk ratio": "rr",
        "mean difference": "md",
        "standardized mean difference": "smd",
        "confidence interval": "ci",
    }
    for source, target in replacements.items():
        normalized = normalized.replace(source, target)
    normalized = normalized.replace("very low-certainty evidence", "verylowcertainty")
    normalized = normalized.replace("low-certainty evidence", "lowcertainty")
    normalized = normalized.replace("moderate-certainty evidence", "moderatecertainty")
    return re.sub(r"[^a-z0-9.]+", "", normalized)


def _effect_stat_tokens(item: dict[str, Any]) -> set[str]:
    stats = {
        _normalize_stat(str(stat))
        for stat in item.get("stats", [])
        if str(stat).strip()
    }
    return {
        stat
        for stat in stats
        if stat.startswith(("or", "rr", "md", "smd", "hr", "95ci", "p"))
    }


def _same_outcome_duplicate(left: dict[str, Any], right: dict[str, Any]) -> bool:
    left_outcome = _outcome_signature(left)
    right_outcome = _outcome_signature(right)
    if not left_outcome or left_outcome != right_outcome:
        return False
    if left.get("direction") != right.get("direction"):
        return False
    left_effects = _effect_stat_tokens(left)
    right_effects = _effect_stat_tokens(right)
    if left_effects and right_effects:
        return left_effects == right_effects
    if left_effects or right_effects:
        ratio = SequenceMatcher(
            None,
            _normalize_text(left.get("claim_text", "")),
            _normalize_text(right.get("claim_text", "")),
        ).ratio()
        return ratio >= 0.55
    return False


def _is_similar(left: dict[str, Any], right: dict[str, Any]) -> bool:
    left_text = _normalize_text(left["claim_text"])
    right_text = _normalize_text(right["claim_text"])
    if left_text == right_text:
        return True
    if _same_outcome_duplicate(left, right):
        return True
    ratio = SequenceMatcher(None, left_text, right_text).ratio()
    if ratio >= 0.88:
        return True
    left_tokens = _token_set(left_text)
    right_tokens = _token_set(right_text)
    if not left_tokens or not right_tokens:
        return False
    overlap = len(left_tokens & right_tokens) / max(1, len(left_tokens | right_tokens))
    return overlap >= 0.72 and (
        left.get("claim_type") == right.get("claim_type")
        or set(left.get("drugs", [])) == set(right.get("drugs", []))
    )


def _item_rank(item: dict[str, Any]) -> tuple[int, int, int, float, int]:
    return (
        SECTION_PRIORITY.get(str(item.get("section_type") or "OTHER"), 0),
        1 if item.get("provider_tier") == "L2" else 0,
        len(item.get("stats", [])),
        float(item.get("score") or 0.0),
        len(_normalize_text(item.get("claim_text", ""))),
    )


def dedupe_claim_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    deduped: list[dict[str, Any]] = []
    for item in items:
        replaced = False
        for index, kept in enumerate(deduped):
            if not _is_similar(item, kept):
                continue
            if _item_rank(item) > _item_rank(kept):
                deduped[index] = item
            replaced = True
            break
        if not replaced:
            deduped.append(item)
    return deduped
