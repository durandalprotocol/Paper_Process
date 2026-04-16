from __future__ import annotations

import re
from typing import Any


_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "between",
    "by",
    "for",
    "from",
    "in",
    "into",
    "is",
    "it",
    "its",
    "more",
    "most",
    "no",
    "not",
    "of",
    "on",
    "or",
    "that",
    "the",
    "their",
    "there",
    "these",
    "this",
    "those",
    "to",
    "was",
    "were",
    "with",
}
_GENERIC_TERMS = {
    "achieve",
    "associated",
    "benefit",
    "benefits",
    "claim",
    "clinical",
    "consider",
    "control",
    "data",
    "demonstrated",
    "effect",
    "effects",
    "evidence",
    "found",
    "goal",
    "goals",
    "improved",
    "improves",
    "level",
    "levels",
    "patients",
    "positive",
    "reasonable",
    "recommendation",
    "recommendations",
    "reported",
    "result",
    "results",
    "risk",
    "showed",
    "significant",
    "study",
    "support",
    "supports",
    "target",
    "targets",
    "therapy",
    "treatment",
}


def generic_focus_signature(claim_text: str) -> str:
    keywords = _semantic_keywords(claim_text)
    if not keywords:
        return "focus:general"
    return "focus:" + "-".join(keywords[:3])


def generic_claim_family_id(
    *,
    claim_text: str,
    claim_role: str = "",
    outcomes: list[Any] | None = None,
    drugs: list[Any] | None = None,
    populations: list[Any] | None = None,
) -> str:
    parts: list[str] = []
    for bucket in (
        [claim_role],
        outcomes or [],
        drugs or [],
        populations or [],
    ):
        for value in bucket:
            slug = _slug(value)
            if slug and slug not in parts:
                parts.append(slug)
            if len(parts) >= 4:
                break
        if len(parts) >= 4:
            break
    for keyword in _semantic_keywords(claim_text):
        if keyword not in parts:
            parts.append(keyword)
        if len(parts) >= 4:
            break
    if not parts:
        return "family:general"
    return "family:" + "-".join(parts[:4])


def _semantic_keywords(text: str) -> list[str]:
    normalized = _normalize_text(text)
    ordered: list[str] = []
    seen: set[str] = set()
    for token in re.findall(r"[a-z0-9]+", normalized):
        if len(token) <= 2 or token in _STOPWORDS or token in _GENERIC_TERMS:
            continue
        if token in seen:
            continue
        seen.add(token)
        ordered.append(token)
    return ordered


def _slug(value: Any) -> str:
    normalized = _normalize_text(value)
    if not normalized:
        return ""
    cleaned = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")
    return cleaned[:48]


def _normalize_text(value: Any) -> str:
    normalized = str(value or "").strip().lower()
    replacements = {
        "glycaemic": "glycemic",
        "haemoglobin": "hemoglobin",
        "individualised": "individualized",
        "personalised": "personalized",
        "type 2 diabetes mellitus": "t2dm",
        "type 2 diabetes": "t2dm",
    }
    for before, after in replacements.items():
        normalized = normalized.replace(before, after)
    return normalized
