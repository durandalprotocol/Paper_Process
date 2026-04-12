from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import uuid4


def build_claim_normalization_outputs(
    *,
    run_id: str,
    papers: list[dict[str, Any]],
    raw_claims: list[dict[str, Any]],
    mentions: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    paper_profiles: list[dict[str, Any]] = []
    merged_claims: list[dict[str, Any]] = []
    normalized_claims: list[dict[str, Any]] = []
    entity_registry: list[dict[str, Any]] = []
    entity_links: list[dict[str, Any]] = []
    registry_ids: dict[tuple[str, str], str] = {}
    mentions_by_claim: dict[str, list[dict[str, Any]]] = defaultdict(list)
    raw_claims_by_paper: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for mention in mentions:
        mentions_by_claim[str(mention.get("raw_claim_id") or "")].append(mention)
    for raw_claim in raw_claims:
        raw_claims_by_paper[str(raw_claim.get("paper_id") or "")].append(raw_claim)
    for paper in papers:
        paper_id = str(paper.get("paper_id") or "")
        paper_claims = raw_claims_by_paper.get(paper_id, [])
        paper_genre = _paper_genre(str(paper.get("title") or ""), paper_claims)
        paper_primary_evidence_mode = _paper_primary_evidence_mode(
            paper_claims,
            str(paper.get("source_basis") or ""),
        )
        paper_profiles.append(
            {
                "paper_profile_id": str(uuid4()),
                "run_id": run_id,
                "paper_id": paper_id,
                "paper_genre": paper_genre,
                "paper_primary_evidence_mode": paper_primary_evidence_mode,
                "allowed_final_claim_roles": _allowed_final_claim_roles(paper_genre),
                "background_claim_policy": "retain_as_context",
                "typing_confidence": 0.7,
                "typing_notes": {
                    "title": paper.get("title"),
                    "source_basis": paper.get("source_basis"),
                    "paper_primary_evidence_mode": paper_primary_evidence_mode,
                    "raw_claim_count": len(paper_claims),
                },
            }
        )
    for raw_claim in raw_claims:
        merged_claim_id = str(uuid4())
        normalized_claim_id = str(uuid4())
        evidence_level = _evidence_level(raw_claim)
        merged_claims.append(
            {
                "merged_claim_id": merged_claim_id,
                "run_id": run_id,
                "paper_id": raw_claim["paper_id"],
                "merged_claim_text": raw_claim["claim_text"],
                "claim_type": raw_claim["claim_type"],
                "direction": raw_claim["direction"],
                "evidence_level": evidence_level,
                "source_signature": f"{raw_claim['paper_id']}::{raw_claim['chunk_id']}::{raw_claim['claim_order']}",
                "raw_claim_id": raw_claim["raw_claim_id"],
            }
        )
        claim_mentions = mentions_by_claim.get(raw_claim["raw_claim_id"], [])
        normalized_claims.append(
            {
                "normalized_claim_id": normalized_claim_id,
                "run_id": run_id,
                "merged_claim_id": merged_claim_id,
                "claim_text": raw_claim["claim_text"],
                "claim_type": raw_claim["claim_type"],
                "direction": raw_claim["direction"],
                "strength": "moderate"
                if raw_claim["sig_flag"] == "reported"
                else "low",
                "sig_flag": raw_claim["sig_flag"],
                "evidence_level": evidence_level,
                "study_design": _study_design(raw_claim["claim_text"]),
                "exact_quote": raw_claim["exact_quote"],
                "drugs": [
                    item["canonical_name"]
                    for item in claim_mentions
                    if item["entity_type"] == "strategy"
                ],
                "outcomes": [
                    item["canonical_name"]
                    for item in claim_mentions
                    if item["entity_type"] == "outcome"
                ],
                "populations": [
                    item["canonical_name"]
                    for item in claim_mentions
                    if item["entity_type"] == "population"
                ],
                "source_papers": [raw_claim["paper_id"]],
                "l1_raw_claim_ids": [raw_claim["raw_claim_id"]],
                "conflict_notes": [],
                "validation_notes": [],
                "split_from": None,
                "split_siblings": [],
                "normalization_uncertain": False,
                "raw_claim_id": raw_claim["raw_claim_id"],
                "paper_id": raw_claim["paper_id"],
                "provider_tier": raw_claim.get("provider_tier"),
                "section_type": raw_claim.get("section_type"),
            }
        )
        for mention in claim_mentions:
            key = (mention["canonical_name"], mention["entity_type"])
            registry_id = registry_ids.get(key)
            if registry_id is None:
                registry_id = str(uuid4())
                registry_ids[key] = registry_id
                entity_registry.append(
                    {
                        "registry_id": registry_id,
                        "run_id": run_id,
                        "canonical_name": mention["canonical_name"],
                        "entity_type": mention["entity_type"],
                    }
                )
            entity_links.append(
                {
                    "registry_id": registry_id,
                    "normalized_claim_id": normalized_claim_id,
                }
            )
    return {
        "paper_profiles_document_typing": paper_profiles,
        "merged_claims_merge_refinement": merged_claims,
        "normalized_claims_claim_normalization": normalized_claims,
        "entity_registry_claim_normalization": entity_registry,
        "entity_registry_claim_links_claim_normalization": entity_links,
    }


def _paper_genre(title: str, raw_claims: list[dict[str, Any]]) -> str:
    lowered = title.lower()
    if any(
        token in lowered
        for token in (
            "guidance statement",
            "consensus statement",
            "consensus",
            "guidance",
        )
    ):
        return "guideline"
    if "grand rounds" in lowered:
        return "clinical_discussion"
    if "follow-up" in lowered:
        return "follow_up_study"
    if any(
        str(item.get("claim_type") or "") == "recommendation" for item in raw_claims
    ) and any(
        "should" in str(item.get("claim_text") or "").lower()
        or "recommended" in str(item.get("claim_text") or "").lower()
        for item in raw_claims
    ):
        return "guideline"
    if any(
        token in lowered
        for token in ("trial", "randomised", "randomized", "effects of", "outcomes")
    ):
        return "rct_result"
    return "clinical_research"


def _study_design(claim_text: str) -> str:
    lowered = claim_text.lower()
    if any(token in lowered for token in ("trial", "randomized", "randomised")):
        return "randomized_trial"
    if any(token in lowered for token in ("guidance", "consensus", "statement")):
        return "guideline"
    return "abstract_inference"


def _paper_primary_evidence_mode(
    raw_claims: list[dict[str, Any]], source_basis: str
) -> str:
    if source_basis.strip().lower() == "abstract_only":
        return "abstract_only"
    chunk_ids = {str(item.get("chunk_id") or "") for item in raw_claims if item}
    section_types = {
        str(item.get("section_type") or "").lower() for item in raw_claims if item
    }
    provider_tiers = {
        str(item.get("provider_tier") or "").lower() for item in raw_claims if item
    }
    if any(
        str(item.get("provider_tier") or "").lower() == "quote_grounded"
        and str(item.get("section_type") or "").lower()
        in {
            "results",
            "discussion",
            "conclusion",
            "body",
            "guideline",
            "recommendation",
            "practice_points",
        }
        for item in raw_claims
    ):
        return "structured_full_text"
    if not section_types:
        return "abstract_only"
    if len({item for item in chunk_ids if item}) <= 1:
        return "abstract_only"
    if section_types <= {"abstract", "summary", "unknown"}:
        return "abstract_only"
    if provider_tiers == {"rule_based"} and section_types <= {
        "abstract",
        "summary",
        "unknown",
        "introduction",
        "background",
    }:
        return "abstract_only"
    return "structured_full_text"


def _allowed_final_claim_roles(paper_genre: str) -> list[str]:
    if paper_genre == "guideline":
        return ["recommendation"]
    if paper_genre == "clinical_discussion":
        return ["primary_finding", "recommendation"]
    return ["primary_finding"]


def _evidence_level(raw_claim: dict[str, Any]) -> str:
    section_type = str(raw_claim.get("section_type") or "").lower()
    provider_tier = str(raw_claim.get("provider_tier") or "").lower()
    if provider_tier != "quote_grounded":
        return "abstract_only"
    if section_type in {"results", "discussion", "conclusion", "body"}:
        return "structured_full_text"
    if section_type in {"guideline", "recommendation", "practice_points"}:
        return "quoted_result"
    if raw_claim.get("sig_flag") == "reported":
        return "quoted_result"
    if section_type == "abstract":
        return "abstract_only"
    return "summary_only"
