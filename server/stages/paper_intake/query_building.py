from __future__ import annotations

import re
from dataclasses import dataclass


_CJK_EXPANSIONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("2型糖尿病", ("type 2 diabetes", "t2dm")),
    ("糖尿病", ("diabetes",)),
    ("血糖", ("glycemic", "glucose")),
    ("糖化血红蛋白", ("hemoglobin a1c", "hba1c")),
    ("控制目标", ("glycemic target", "treatment target")),
    ("强化降糖", ("intensive glucose control", "intensive glycemic control")),
    ("强化", ("intensive",)),
    ("个体化管理", ("individualized management", "individualized target")),
    ("个体化", ("individualized", "personalized")),
    ("管理", ("management",)),
    ("争议", ("controversy", "conflict", "debate")),
    ("循证", ("evidence", "trial", "guidance")),
)

_TOKEN_SYNONYMS: dict[str, tuple[str, ...]] = {
    "diabetes": ("type 2 diabetes", "t2dm"),
    "glycemic": ("glycemic control", "glucose control", "hemoglobin a1c", "hba1c"),
    "target": ("glycemic target", "target", "goal"),
    "intensive": (
        "intensive",
        "intensive glucose control",
        "intensive glycemic control",
    ),
    "individualized": ("individualized", "personalized", "patient-centered"),
    "management": ("management", "therapy"),
    "controversy": ("controversy", "debate", "conflict"),
}


@dataclass(frozen=True)
class RetrievalQueryPlan:
    normalized_question: str
    normalized_keywords: list[str]
    pubmed_query: str


def build_retrieval_query(question: str) -> RetrievalQueryPlan:
    normalized_question = re.sub(r"\s+", " ", question.strip())
    lowered = normalized_question.lower()
    keywords: list[str] = []
    for source, expansions in _CJK_EXPANSIONS:
        if source in normalized_question:
            keywords.extend(expansions)
    ascii_tokens = re.findall(r"[a-z0-9][a-z0-9\-]+", lowered)
    for token in ascii_tokens:
        if token in _TOKEN_SYNONYMS:
            keywords.extend(_TOKEN_SYNONYMS[token])
        elif len(token) > 2:
            keywords.append(token)
    if "type 2 diabetes" not in keywords:
        keywords.extend(["type 2 diabetes", "t2dm"])
    if not any("glycemic" in item or "glucose" in item for item in keywords):
        keywords.extend(["glycemic control", "glucose control", "hemoglobin a1c"])
    if not any("intensive" in item for item in keywords):
        keywords.append("intensive glycemic control")
    if not any("individual" in item or "personal" in item for item in keywords):
        keywords.append("individualized management")
    unique_keywords = _dedupe_preserve_order(keywords)
    groups = [
        _quoted_group(unique_keywords, ("type 2 diabetes", "t2dm", "diabetes")),
        _quoted_group(
            unique_keywords,
            (
                "glycemic control",
                "glucose control",
                "hemoglobin a1c",
                "hba1c",
                "glycemic target",
            ),
        ),
        _quoted_group(
            unique_keywords,
            (
                "intensive glycemic control",
                "intensive glucose control",
                "intensive",
                "individualized management",
                "individualized target",
                "personalized",
            ),
        ),
    ]
    group_parts = [part for part in groups if part]
    pubmed_query = " AND ".join(group_parts) if group_parts else normalized_question
    return RetrievalQueryPlan(
        normalized_question=normalized_question,
        normalized_keywords=unique_keywords,
        pubmed_query=pubmed_query,
    )


def _quoted_group(keywords: list[str], candidates: tuple[str, ...]) -> str:
    matched = [candidate for candidate in candidates if candidate in keywords]
    if not matched:
        return ""
    return "(" + " OR ".join(f'"{item}"' for item in matched) + ")"


def _dedupe_preserve_order(values: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        normalized = value.strip().lower()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        ordered.append(normalized)
    return ordered
