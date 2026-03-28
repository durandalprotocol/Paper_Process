from __future__ import annotations

from difflib import SequenceMatcher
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


def _is_similar(left: dict[str, Any], right: dict[str, Any]) -> bool:
    left_text = _normalize_text(left["claim_text"])
    right_text = _normalize_text(right["claim_text"])
    if left_text == right_text:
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
