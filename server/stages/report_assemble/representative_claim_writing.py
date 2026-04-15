from __future__ import annotations

from collections import defaultdict
import re
from typing import Any
from uuid import uuid4


FAILED_REPRESENTATIVE_TEXT = (
    "Representative claim unavailable: representative_generation_failed"
)
TRANSITIONAL_PHRASES = (
    "discussed further below",
    "described further below",
    "shown below",
    "reported elsewhere",
)
FRAGMENT_PATTERNS = (
    re.compile(
        r"^Compared to the standard group, the use of\s+(?:\d+\]|weight gain)\.?$",
        re.IGNORECASE,
    ),
    re.compile(r"^The results of .* are discussed further below\.?$", re.IGNORECASE),
)


def build_cluster_details(
    *,
    run_id: str,
    clusters: list[dict[str, Any]],
    cluster_members: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
    final_evidences: list[dict[str, Any]],
    confidence_scores: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    claim_by_id = {row["final_claim_id"]: row for row in final_claims}
    confidence_by_claim = {row["final_claim_id"]: row for row in confidence_scores}
    evidence_by_claim: dict[str, list[dict[str, Any]]] = defaultdict(list)
    members_by_cluster: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for evidence in final_evidences:
        evidence_by_claim[str(evidence.get("final_claim_id") or "")].append(evidence)
    for member in cluster_members:
        members_by_cluster[str(member.get("cluster_id") or "")].append(member)
    details: list[dict[str, Any]] = []
    paper_details: list[dict[str, Any]] = []
    for cluster in clusters:
        cluster_id = cluster["cluster_id"]
        members = members_by_cluster.get(cluster_id, [])
        ranked_claims = sorted(
            (claim_by_id[item["final_claim_id"]] for item in members),
            key=lambda row: confidence_by_claim[row["final_claim_id"]][
                "global_confidence"
            ],
            reverse=True,
        )
        if not ranked_claims:
            continue
        anchor_claim_id = str(
            cluster.get("anchor_claim_id") or ranked_claims[0]["final_claim_id"]
        )
        anchor_claim = next(
            (row for row in ranked_claims if row["final_claim_id"] == anchor_claim_id),
            ranked_claims[0],
        )
        representative_claim, representative_source_claim_id, representative_flags = (
            _select_representative_claim(
                ranked_claims=ranked_claims,
                evidence_by_claim=evidence_by_claim,
                anchor_claim=anchor_claim,
            )
        )
        representative_claim = representative_claim or FAILED_REPRESENTATIVE_TEXT
        representative_claim_id = (
            representative_source_claim_id or anchor_claim["final_claim_id"]
        )
        representative_claim_row = claim_by_id.get(
            representative_claim_id, anchor_claim
        )
        side_map = dict(cluster.get("side_map") or {})
        supporting_papers = sorted(
            {
                row["paper_id"]
                for row in ranked_claims
                if side_map.get(row["final_claim_id"], "side_a") == "side_a"
            }
        )
        contradicting_papers = sorted(
            {
                row["paper_id"]
                for row in ranked_claims
                if side_map.get(row["final_claim_id"], "side_a") == "side_b"
            }
        )
        details.append(
            {
                "cluster_id": cluster_id,
                "run_id": run_id,
                "representative_claim": representative_claim,
                "summary_type": cluster["cluster_type"],
                "direction": representative_claim_row["direction"],
                "aggregate_confidence": cluster["aggregate_confidence"],
                "supporting_papers": supporting_papers,
                "contradicting_papers": contradicting_papers,
                "representative_evidence_refs": [
                    row["final_evidence_id"]
                    for row in evidence_by_claim.get(representative_claim_id, [])
                ],
                "key_entities": _list_field(representative_claim_row, "outcomes")
                + _list_field(representative_claim_row, "drugs")
                + _list_field(representative_claim_row, "populations"),
                "quality_flags": list(cluster.get("quality_flags") or [])
                + representative_flags,
            }
        )
        best_claim_by_paper: dict[str, dict[str, Any]] = {}
        for claim in ranked_claims:
            paper_id = claim["paper_id"]
            current_best = best_claim_by_paper.get(paper_id)
            if (
                current_best is None
                or confidence_by_claim[claim["final_claim_id"]]["global_confidence"]
                > confidence_by_claim[current_best["final_claim_id"]][
                    "global_confidence"
                ]
            ):
                best_claim_by_paper[paper_id] = claim
        for claim in best_claim_by_paper.values():
            paper_details.append(
                {
                    "id": str(uuid4()),
                    "run_id": run_id,
                    "cluster_id": cluster_id,
                    "paper_id": claim["paper_id"],
                    "claim_text": claim.get("claim_text"),
                    "exact_quote": claim.get("exact_quote"),
                    "study_design": claim.get("study_design"),
                    "evidence_level": claim.get("evidence_level"),
                    "final_claim_id": claim["final_claim_id"],
                }
            )
    return {
        "cluster_details_representative_claim_writing": details,
        "cluster_paper_details_representative_claim_writing": paper_details,
    }


def _select_representative_claim(
    *,
    ranked_claims: list[dict[str, Any]],
    evidence_by_claim: dict[str, list[dict[str, Any]]],
    anchor_claim: dict[str, Any],
) -> tuple[str | None, str | None, list[str]]:
    for claim in [anchor_claim, *ranked_claims]:
        candidate_text, candidate_flags = _representative_candidate_text(
            claim=claim,
            evidence_by_claim=evidence_by_claim,
        )
        if candidate_text:
            flags = list(candidate_flags)
            if claim["final_claim_id"] != anchor_claim["final_claim_id"]:
                flags.append("representative_anchor_replaced")
            return candidate_text, claim["final_claim_id"], _dedupe_flags(flags)
    return None, None, ["representative_generation_failed"]


def _representative_candidate_text(
    *, claim: dict[str, Any], evidence_by_claim: dict[str, list[dict[str, Any]]]
) -> tuple[str | None, list[str]]:
    flags: list[str] = []
    claim_text = _normalize_text(claim.get("claim_text"))
    if _is_scientific_claim(claim_text):
        return claim_text, flags
    if claim_text:
        flags.append("representative_claim_rewritten")
    rewritten_from_quote = _rewrite_from_exact_quote(claim, evidence_by_claim)
    if rewritten_from_quote:
        return rewritten_from_quote, flags
    return None, flags


def _rewrite_from_exact_quote(
    claim: dict[str, Any], evidence_by_claim: dict[str, list[dict[str, Any]]]
) -> str | None:
    quote_candidates: list[str] = []
    exact_quote = _normalize_text(claim.get("exact_quote"))
    if exact_quote:
        quote_candidates.append(exact_quote)
    for evidence in evidence_by_claim.get(claim["final_claim_id"], []):
        for key in ("exact_quote", "content"):
            text = _normalize_text(evidence.get(key))
            if text:
                quote_candidates.append(text)
    for quote in quote_candidates:
        for sentence in _split_sentences(_strip_citation_artifacts(quote)):
            if _is_scientific_claim(sentence):
                return sentence
    return None


def _is_scientific_claim(text: str) -> bool:
    if not text:
        return False
    normalized = text.strip()
    if len(normalized) < 25:
        return False
    lower = normalized.lower()
    if any(phrase in lower for phrase in TRANSITIONAL_PHRASES):
        return False
    if any(pattern.match(normalized) for pattern in FRAGMENT_PATTERNS):
        return False
    if normalized.count("[") != normalized.count("]"):
        return False
    if re.search(r"\b(figure|table|section|appendix)\s+\d+$", lower):
        return False
    scientific_verbs = (
        "reduced",
        "increased",
        "improved",
        "decreased",
        "lowered",
        "raised",
        "was associated",
        "were associated",
        "showed",
        "demonstrated",
        "resulted",
        "led to",
        "did not",
        "had",
        "achieved",
    )
    if not any(verb in lower for verb in scientific_verbs):
        return False
    if (
        lower.startswith("compared to the standard group, the use of")
        and " was " not in lower
    ):
        return False
    return True


def _split_sentences(text: str) -> list[str]:
    return [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+", text)
        if sentence.strip()
    ]


def _strip_citation_artifacts(text: str) -> str:
    cleaned = re.sub(r"\[(?:\d+,?\s*)+\]", "", text)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip(" ,.;")


def _normalize_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _dedupe_flags(flags: list[str]) -> list[str]:
    return list(dict.fromkeys(flag for flag in flags if flag))


def _list_field(row: dict[str, Any], key: str) -> list[str]:
    value = row.get(key) or []
    if isinstance(value, list):
        return [str(item) for item in value if str(item)]
    return []
