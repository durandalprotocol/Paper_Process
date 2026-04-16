from __future__ import annotations

from collections import defaultdict
import re
from typing import Any
from uuid import uuid4

from server.core.stable_ids import stable_uuid
from server.stages.final_claim_extract.wide_recall import split_claim_candidates


_SPLIT_PARENT_NOTE_PREFIX = "atomization_parent_for:"
_ATOMIZED_FROM_PARENT_NOTE_PREFIX = "atomized_from_parent:"


def is_split_parent_claim(row: dict[str, Any]) -> bool:
    for note in row.get("validation_notes") or []:
        if str(note).startswith(_SPLIT_PARENT_NOTE_PREFIX):
            return True
    return False


def detect_parallel_claim_bundle(claim_text: str) -> bool:
    text = " ".join(str(claim_text or "").strip().split())
    if len(text.split()) < 12:
        return False
    if len(_split_parallel_claim_bundle(text)) > 1:
        return True
    if _has_multi_outcome_result_bundle(text):
        return True
    if "such as" in text.lower():
        return False
    comma_count = text.count(",")
    conjunction_count = len(re.findall(r"\b(?:and|or)\b", text, flags=re.IGNORECASE))
    if comma_count < 2 or conjunction_count < 1:
        return _has_multi_outcome_result_bundle(text)
    return bool(
        re.search(
            r"\b(?:should|must|recommend|recommended|focus on|include|emphasize|prioritize|provide|providing|promote|maintain|avoid|management of|control of|cessation of|use of)\b",
            text,
            flags=re.IGNORECASE,
        )
    )


def build_claim_normalization_outputs(
    *,
    run_id: str,
    papers: list[dict[str, Any]],
    merged_claims: list[dict[str, Any]],
    mentions: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    paper_profiles: list[dict[str, Any]] = []
    normalized_claims: list[dict[str, Any]] = []
    entity_registry: list[dict[str, Any]] = []
    entity_links: list[dict[str, Any]] = []
    registry_ids: dict[tuple[str, str], str] = {}
    mentions_by_claim: dict[str, list[dict[str, Any]]] = defaultdict(list)
    merged_claims_by_paper: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for mention in mentions:
        mentions_by_claim[str(mention.get("raw_claim_id") or "")].append(mention)
    for merged_claim in merged_claims:
        merged_claims_by_paper[str(merged_claim.get("paper_id") or "")].append(
            merged_claim
        )
    for paper in papers:
        paper_id = str(paper.get("paper_id") or "")
        paper_claims = merged_claims_by_paper.get(paper_id, [])
        paper_genre = _paper_genre(
            title=str(paper.get("title") or ""),
            raw_claims=paper_claims,
            source_basis=str(paper.get("source_basis") or ""),
        )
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
    for merged_claim in merged_claims:
        source_raw_claim_ids = [
            str(raw_claim_id)
            for raw_claim_id in (merged_claim.get("source_raw_claim_ids") or [])
            if str(raw_claim_id)
        ]
        claim_mentions = [
            mention
            for raw_claim_id in source_raw_claim_ids
            for mention in mentions_by_claim.get(raw_claim_id, [])
        ]
        normalized_rows = _build_normalized_claim_rows(
            run_id=run_id,
            merged_claim=merged_claim,
            claim_mentions=claim_mentions,
            paper_primary_evidence_mode=next(
                (
                    row.get("paper_primary_evidence_mode")
                    for row in paper_profiles
                    if row.get("paper_id") == merged_claim.get("paper_id")
                ),
                "abstract_only",
            ),
        )
        normalized_claims.extend(normalized_rows)
        for normalized_row in normalized_rows:
            if is_split_parent_claim(normalized_row):
                continue
            for mention in _select_mentions_for_fragment(
                claim_mentions=claim_mentions,
                claim_text=normalized_row["claim_text"],
                allow_fallback=len(normalized_rows) == 1,
            ):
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
                        "link_id": str(uuid4()),
                        "registry_id": registry_id,
                        "normalized_claim_id": normalized_row["normalized_claim_id"],
                    }
                )
    return {
        "paper_profiles_document_typing": paper_profiles,
        "normalized_claims_claim_normalization": normalized_claims,
        "entity_registry_claim_normalization": entity_registry,
        "entity_registry_claim_links_claim_normalization": entity_links,
    }


def _paper_genre(
    *, title: str, raw_claims: list[dict[str, Any]], source_basis: str
) -> str:
    lowered = title.lower()
    if any(
        token in lowered
        for token in (
            "systematic review",
            "meta-analysis",
            "meta analysis",
        )
    ):
        return "meta_analysis"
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
    if any(
        token in lowered
        for token in (
            "implications of recent clinical trials",
            "benefits and harms",
            "individualizing glycemic targets",
            "optimal hemoglobin a1c targets",
        )
    ):
        return "clinical_discussion"
    if "follow-up" in lowered:
        return "follow_up_study"
    if any(
        token in lowered
        for token in ("trial", "randomised", "randomized", "effects of", "outcomes")
    ):
        return "rct_result"
    if any(
        token in lowered
        for token in (
            "study",
            "cohort",
            "observational",
            "prospective",
            "retrospective",
            "meta-analysis",
            "meta analysis",
        )
    ):
        return "clinical_research"
    if source_basis.strip().lower() == "full_text" and any(
        _raw_claim_has_authoritative_result_signal(item) for item in raw_claims
    ):
        return "clinical_research"
    return "clinical_research"


def _raw_claim_has_authoritative_result_signal(raw_claim: dict[str, Any]) -> bool:
    section_type = str(raw_claim.get("section_type") or "").strip().lower()
    provider_tier = str(raw_claim.get("provider_tier") or "").strip().lower()
    evidence_level = str(raw_claim.get("evidence_level") or "").strip().lower()
    claim_type = str(raw_claim.get("claim_type") or "").strip().lower()
    claim_text = str(
        raw_claim.get("claim_text") or raw_claim.get("merged_claim_text") or ""
    ).lower()
    if section_type in {"results", "discussion", "conclusion", "body", "other"} and (
        provider_tier == "quote_grounded"
        or evidence_level in {"structured_full_text", "quoted_result"}
    ):
        return True
    return claim_type == "finding" and any(
        token in claim_text
        for token in (
            "hazard ratio",
            "odds ratio",
            "relative risk",
            "confidence interval",
            "p=",
            "p <",
            "p<",
        )
    )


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
    normalized_source_basis = source_basis.strip().lower()
    if normalized_source_basis == "abstract_only":
        return "abstract_only"
    if not raw_claims:
        return "full_text_blocked"
    section_types = {
        str(item.get("section_type") or "").lower() for item in raw_claims if item
    }
    provider_tiers = {
        str(item.get("provider_tier") or "").lower() for item in raw_claims if item
    }
    evidence_levels = {
        str(item.get("evidence_level") or "").lower() for item in raw_claims if item
    }
    if any(_raw_claim_has_authoritative_result_signal(item) for item in raw_claims):
        return "structured_full_text"
    if any(
        str(item.get("exact_quote") or "").strip()
        and str(item.get("section_type") or "").lower()
        not in {"introduction", "background", "abstract", "summary", "unknown", ""}
        for item in raw_claims
    ):
        return "structured_full_text"
    if any(
        str(item.get("sig_flag") or "") == "reported"
        and str(item.get("section_type") or "").lower()
        in {"results", "discussion", "conclusion", "body", "other"}
        for item in raw_claims
    ):
        return "structured_full_text"
    if evidence_levels & {"structured_full_text", "quoted_result"}:
        return "structured_full_text"
    if section_types & {
        "results",
        "discussion",
        "conclusion",
        "body",
        "methods",
        "other",
    } and provider_tiers != {"rule_based"}:
        return "structured_full_text"
    if section_types <= {"abstract", "summary", "unknown", ""}:
        return "full_text_blocked"
    return "full_text_blocked"


def _allowed_final_claim_roles(paper_genre: str) -> list[str]:
    if paper_genre == "guideline":
        return ["recommendation"]
    if paper_genre == "clinical_discussion":
        return ["primary_finding", "recommendation"]
    if paper_genre == "meta_analysis":
        return ["primary_finding", "recommendation"]
    return ["primary_finding"]


def _evidence_level(raw_claim: dict[str, Any]) -> str:
    section_type = str(raw_claim.get("section_type") or "").lower()
    provider_tier = str(raw_claim.get("provider_tier") or "").lower()
    exact_quote = str(raw_claim.get("exact_quote") or "").strip()
    if exact_quote and section_type in {
        "results",
        "discussion",
        "conclusion",
        "body",
        "other",
    }:
        return "structured_full_text"
    if exact_quote and raw_claim.get("sig_flag") == "reported":
        return "quoted_result"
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


def _build_normalized_claim_rows(
    *,
    run_id: str,
    merged_claim: dict[str, Any],
    claim_mentions: list[dict[str, Any]],
    paper_primary_evidence_mode: str,
) -> list[dict[str, Any]]:
    merged_claim_id = str(merged_claim["merged_claim_id"])
    merged_claim_text = str(merged_claim.get("merged_claim_text") or "")
    source_raw_claim_ids = [
        str(raw_claim_id)
        for raw_claim_id in (merged_claim.get("source_raw_claim_ids") or [])
        if str(raw_claim_id)
    ]
    evidence_level = _finalize_claim_evidence_level(
        evidence_level=str(merged_claim.get("evidence_level") or "abstract_only"),
        merged_claim=merged_claim,
        paper_primary_evidence_mode=paper_primary_evidence_mode,
    )
    atomized_claim_texts = _atomize_claim_text(merged_claim_text)
    parent_normalized_claim_id = (
        stable_uuid("normalized_claim_parent", merged_claim_id, merged_claim_text)
        if len(atomized_claim_texts) > 1
        else None
    )
    child_normalized_claim_ids = [
        stable_uuid("normalized_claim", merged_claim_id, index, claim_text)
        for index, claim_text in enumerate(atomized_claim_texts, start=1)
    ]
    rows: list[dict[str, Any]] = []
    if parent_normalized_claim_id:
        rows.append(
            {
                "normalized_claim_id": parent_normalized_claim_id,
                "run_id": run_id,
                "merged_claim_id": merged_claim_id,
                "claim_text": merged_claim_text,
                "claim_type": merged_claim["claim_type"],
                "direction": merged_claim["direction"],
                "strength": "moderate"
                if merged_claim.get("sig_flag") == "reported"
                else "low",
                "sig_flag": merged_claim.get("sig_flag") or "not_reported",
                "evidence_level": evidence_level,
                "study_design": _study_design(merged_claim_text),
                "exact_quote": str(
                    merged_claim.get("exact_quote") or merged_claim_text
                ),
                "drugs": [],
                "outcomes": [],
                "populations": [],
                "source_papers": [merged_claim["paper_id"]],
                "l1_raw_claim_ids": source_raw_claim_ids,
                "conflict_notes": [],
                "validation_notes": [
                    f"atomized_from_merged_claim:{merged_claim_id}",
                    f"{_SPLIT_PARENT_NOTE_PREFIX}{','.join(child_normalized_claim_ids)}",
                ],
                "split_from": None,
                "split_siblings": child_normalized_claim_ids,
                "normalization_uncertain": False,
                "raw_claim_id": source_raw_claim_ids[0]
                if source_raw_claim_ids
                else None,
                "paper_id": merged_claim["paper_id"],
                "provider_tier": merged_claim.get("provider_tier"),
                "section_type": merged_claim.get("section_type"),
            }
        )
    for normalized_claim_id, claim_text in zip(
        child_normalized_claim_ids, atomized_claim_texts
    ):
        fragment_mentions = _select_mentions_for_fragment(
            claim_mentions=claim_mentions,
            claim_text=claim_text,
            allow_fallback=len(atomized_claim_texts) == 1,
        )
        ownership_risk_notes = _ownership_risk_notes(claim_text)
        rows.append(
            {
                "normalized_claim_id": normalized_claim_id,
                "run_id": run_id,
                "merged_claim_id": merged_claim_id,
                "claim_text": claim_text,
                "claim_type": merged_claim["claim_type"],
                "direction": merged_claim["direction"],
                "strength": "moderate"
                if merged_claim.get("sig_flag") == "reported"
                else "low",
                "sig_flag": merged_claim.get("sig_flag") or "not_reported",
                "evidence_level": evidence_level,
                "study_design": _study_design(claim_text),
                "exact_quote": str(merged_claim.get("exact_quote") or claim_text),
                "drugs": _unique_values(
                    item["canonical_name"]
                    for item in fragment_mentions
                    if item["entity_type"] == "strategy"
                ),
                "outcomes": _unique_values(
                    item["canonical_name"]
                    for item in fragment_mentions
                    if item["entity_type"] == "outcome"
                ),
                "populations": _unique_values(
                    item["canonical_name"]
                    for item in fragment_mentions
                    if item["entity_type"] == "population"
                ),
                "source_papers": [merged_claim["paper_id"]],
                "l1_raw_claim_ids": source_raw_claim_ids,
                "conflict_notes": ownership_risk_notes,
                "validation_notes": (
                    [
                        f"atomized_from_merged_claim:{merged_claim_id}",
                        f"{_ATOMIZED_FROM_PARENT_NOTE_PREFIX}{parent_normalized_claim_id}",
                    ]
                    if parent_normalized_claim_id
                    else []
                )
                + [f"ownership_risk:{note}" for note in ownership_risk_notes],
                "split_from": parent_normalized_claim_id,
                "split_siblings": [
                    item
                    for item in child_normalized_claim_ids
                    if item != normalized_claim_id
                ],
                "normalization_uncertain": bool(ownership_risk_notes),
                "raw_claim_id": source_raw_claim_ids[0]
                if source_raw_claim_ids
                else None,
                "paper_id": merged_claim["paper_id"],
                "provider_tier": merged_claim.get("provider_tier"),
                "section_type": merged_claim.get("section_type"),
            }
        )
    return rows


def _finalize_claim_evidence_level(
    *,
    evidence_level: str,
    merged_claim: dict[str, Any],
    paper_primary_evidence_mode: str,
) -> str:
    normalized_level = str(evidence_level or "abstract_only")
    if paper_primary_evidence_mode != "structured_full_text":
        return normalized_level
    section_type = str(merged_claim.get("section_type") or "").strip().lower()
    provider_tier = str(merged_claim.get("provider_tier") or "").strip().lower()
    claim_type = str(merged_claim.get("claim_type") or "").strip().lower()
    claim_text = str(merged_claim.get("merged_claim_text") or "").lower()
    if section_type in {"results", "discussion", "conclusion", "body", "other"}:
        return "structured_full_text"
    if (
        normalized_level == "abstract_only"
        and provider_tier == "quote_grounded"
        and (
            claim_type in {"finding", "recommendation"}
            or any(
                token in claim_text
                for token in (
                    "hazard ratio",
                    "odds ratio",
                    "relative risk",
                    "confidence interval",
                    "p=",
                    "p <",
                    "reduced",
                    "increased",
                    "no significant difference",
                    "recommended",
                    "should",
                )
            )
        )
    ):
        return "quoted_result"
    return normalized_level


def _atomize_claim_text(claim_text: str) -> list[str]:
    fallback_parent = _normalize_claim_surface(claim_text) or claim_text.strip()
    sentence_fragments = split_claim_candidates(claim_text)
    atomized: list[str] = []
    split_attempted = len(sentence_fragments) > 1
    for fragment in sentence_fragments:
        connector_fragments = _split_on_multi_assertion_connectors(fragment)
        split_attempted = split_attempted or len(connector_fragments) > 1
        for connector_fragment in connector_fragments:
            parallel_fragments = _split_parallel_claim_bundle(connector_fragment)
            if parallel_fragments:
                split_attempted = True
                if not _parallel_fragments_are_publishable(parallel_fragments):
                    return [fallback_parent]
                atomized.extend(parallel_fragments)
                continue
            atomized.append(connector_fragment)
    cleaned = [
        normalized
        for item in atomized
        if (normalized := _normalize_claim_surface(item))
    ]
    if not split_attempted:
        return cleaned or [fallback_parent]
    if len(cleaned) <= 1:
        return [fallback_parent]
    if not _atomic_fragments_are_publishable(cleaned):
        return [fallback_parent]
    return cleaned


def assess_claim_text_publishability(claim_text: str) -> dict[str, Any]:
    cleaned = _normalize_claim_surface(claim_text)
    predicate_present = _has_publishable_predicate(cleaned)
    question_like = _is_question_like(cleaned)
    continuation_noise = _has_continuation_noise(claim_text)
    leading_residue = _has_leading_residue(cleaned)
    trailing_residue = _has_trailing_residue(cleaned)
    malformed_action_chain = _has_malformed_action_chain(cleaned)
    multiple_assertions = _has_multiple_assertions(cleaned)
    publishable = bool(
        cleaned
        and len(cleaned.split()) >= 6
        and predicate_present
        and not question_like
        and not continuation_noise
        and not leading_residue
        and not trailing_residue
        and not malformed_action_chain
        and not multiple_assertions
    )
    return {
        "cleaned_text": cleaned,
        "publishable": publishable,
        "predicate_present": predicate_present,
        "question_like": question_like,
        "continuation_noise": continuation_noise,
        "leading_residue": leading_residue,
        "trailing_residue": trailing_residue,
        "malformed_action_chain": malformed_action_chain,
        "multiple_assertions": multiple_assertions,
        "word_count": len(cleaned.split()),
    }


def _normalize_claim_surface(claim_text: str) -> str:
    cleaned = " ".join(str(claim_text or "").strip().split())
    cleaned = re.sub(r"^(?:[.·…]+\s*)+", "", cleaned)
    cleaned = re.sub(
        r"^(?:conclusions?|summary|statement\s+\d+\s*:?)\s+",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s+(?:[.·…]\s*)+", " ... ", cleaned)
    return cleaned.strip(" .;,:-—")


def _is_question_like(claim_text: str) -> bool:
    lowered = claim_text.lower()
    if "?" in claim_text:
        return True
    return bool(
        re.match(
            r"^(?:thus|therefore|however|so|then)?\s*,?\s*(?:(?:is|are|was|were|do|does|did|can|could|should|would|will|may|might|must)\s+(?:the|there|this|that|these|those|we|you|they|he|she)|(?:how|why|what|whether|which|who|whom|whose))\b",
            lowered,
        )
    )


def _has_continuation_noise(claim_text: str) -> bool:
    return bool(
        re.search(
            r"(?:continued\)|\bcontinued\b|\.\.\.|…|\bidentification of\b)",
            claim_text,
            flags=re.IGNORECASE,
        )
    )


def _has_leading_residue(claim_text: str) -> bool:
    lowered = claim_text.lower()
    if re.match(r"^(?:and|or)\b", lowered):
        return True
    if re.match(r"^(?:also|additionally|furthermore)\b", lowered):
        return True
    if re.match(r"^(?:however|in addition|moreover|therefore),?\b", lowered):
        return True
    if re.match(r"^as it is agreed that\b", lowered):
        return True
    if re.match(
        r"^to\s+(?:further\s+)?(?:reduce|improve|increase|decrease|achieve|focus|avoid|lower|maintain)\b",
        lowered,
    ):
        return True
    return bool(
        re.match(
            r"^(?:thus|therefore|however|consequently|meanwhile)\b.*(?:\.\.\.|…)",
            lowered,
        )
    )


def _has_trailing_residue(claim_text: str) -> bool:
    if not claim_text:
        return True
    if re.search(
        r"\b(?:with\s+the\s+use\s+of|use\s+of)\s+strateg(?:y|ies)$",
        claim_text.lower(),
    ):
        return True
    if (
        "including all in the context of the overall clinical setting"
        in claim_text.lower()
    ):
        return True
    return bool(
        re.search(
            r"\b(?:and|or|of|to|for|with|by|vs|versus|than|that|which|while|because|including|such as|compared with)$",
            claim_text.lower(),
        )
    )


def _has_publishable_predicate(claim_text: str) -> bool:
    return bool(
        re.search(
            r"\b(?:should|must|may|can|could|would|will|is|are|was|were|has|have|had|recommended|suggested|suggests|showed|shows|demonstrated|demonstrates|found|finds|improves|improved|reduces|reduced|increases|increased|decreases|decreased|targets|focused|avoided|achieves|achieved|associated|resulted|results|led|occurred|occurs|persisted|persists|compared|compare|investigated|investigate|assigned|assign|received|receive|defined|define|classified|classify)\b|(?<!to\s)\b(?:recommend|suggest|show|demonstrate|find|improve|reduce|increase|decrease|target|focus|avoid|achieve|result|lead|occur|persist|compare|investigate|assign|receive|define|classify)\b",
            claim_text,
            flags=re.IGNORECASE,
        )
    )


def _has_malformed_action_chain(claim_text: str) -> bool:
    lowered = claim_text.lower()
    return bool(
        re.search(
            r"\b(?:reduce|improve|increase|decrease|lower|maintain|achieve)\s+(?:using|with\b|most\s+of\b|the\s+[a-z0-9-]+\s+study\b)",
            lowered,
        )
    )


def _has_multiple_assertions(claim_text: str) -> bool:
    lowered = claim_text.lower()
    modal_chain = re.search(
        r"\b(?:should|must|may|can|could|would|will)\b.*\b(?:and|or|but)\b.*\b(?:should|must|may|can|could|would|will)\b",
        claim_text,
        flags=re.IGNORECASE,
    )
    finite_chain = re.search(
        r"\b(?:is|are|was|were|has|have|had|showed|demonstrated|found|supports?|suggests?|indicates?|improved|reduced|increased|decreased|resulted|led)\b.*\b(?:and|or|but|whereas|however)\b.*\b(?:there\s+(?:is|are|was|were)|is|are|was|were|has|have|had|showed|demonstrated|found|supports?|suggests?|indicates?|improved|reduced|increased|decreased|resulted|led)\b",
        claim_text,
        flags=re.IGNORECASE,
    )
    coordinated_action_chain = re.search(
        r"\b(?:should|must|may|can|could|would|will|to)\b.*\b(?:minimi(?:ze|zing)|avoid(?:ing)?|incur(?:s|red|ring)?|reduc(?:e|ing|es|ed)|improv(?:e|ing|es|ed)|treat(?:ing)?|deintensif(?:y|ying|ies|ied)|achiev(?:e|ing|es|ed))\b.*\band\b.*\b(?:minimi(?:ze|zing)|avoid(?:ing)?|incur(?:s|red|ring)?|reduc(?:e|ing|es|ed)|improv(?:e|ing|es|ed)|treat(?:ing)?|deintensif(?:y|ying|ies|ied)|achiev(?:e|ing|es|ed))\b",
        claim_text,
        flags=re.IGNORECASE,
    )
    repeated_stat_chain = bool(
        (claim_text.count("%") >= 2 or len(re.findall(r"\bP\s*[=<]", claim_text)) >= 2)
        and lowered.count(" and ") >= 2
    )
    difference_chain = " and no difference in " in lowered
    burden_chain = any(
        marker in lowered
        for marker in (
            "increase the risk of",
            "increases the risk of",
            "increased the risk of",
        )
    ) and any(
        marker in lowered
        for marker in (" and incurs ", " and incur ", " and increases burden ")
    )
    return bool(
        modal_chain
        or finite_chain
        or coordinated_action_chain
        or repeated_stat_chain
        or difference_chain
        or burden_chain
        or _has_multi_outcome_result_bundle(claim_text)
    )


def _has_multi_outcome_result_bundle(claim_text: str) -> bool:
    lowered = " ".join(str(claim_text or "").lower().split())
    if not lowered:
        return False
    cue_count = sum(
        1
        for pattern in (
            r"\bbenefit(?:s)?\b",
            r"\bwithout increasing\b",
            r"\bwithout reducing\b",
            r"\bno (?:effect|influence|difference) on\b",
            r"\bno significant (?:effect|difference)\b",
            r"\breduc(?:ed|tion) of\b",
            r"\bincreas(?:ed|e) the risk of\b",
        )
        if re.search(pattern, lowered)
    )
    if cue_count >= 2 and any(
        token in lowered for token in (" but ", " while ", " without ")
    ):
        return True
    outcome_markers = len(
        re.findall(
            r"\b(?:microvascular|macrovascular|hypoglyc(?:emia|emic)|cardiovascular|mortality|adverse events?|complications?)\b",
            lowered,
        )
    )
    return outcome_markers >= 2 and cue_count >= 2


def _split_on_multi_assertion_connectors(claim_text: str) -> list[str]:
    text = claim_text.strip()
    if len(text.split()) < 18:
        return [text]
    connector_pattern = re.compile(
        r"\s+(?:(?i:however|conversely|meanwhile|whereas),?\s+|but\s+)(?=(?:[A-Z0-9]|there\b|was\b|were\b|did\b|is\b|are\b|has\b|have\b|had\b|should\b|may\b|can\b|could\b|would\b|will\b))",
    )
    parts = [
        item.strip(" .;") for item in connector_pattern.split(text) if item.strip()
    ]
    if len(parts) <= 1:
        return [text]
    if any(len(item.split()) < 6 for item in parts):
        return [text]
    return parts


def _split_parallel_claim_bundle(claim_text: str) -> list[str]:
    text = " ".join(claim_text.strip().split())
    if len(text.split()) < 12:
        return []
    comma_count = text.count(",")
    conjunction_count = len(re.findall(r"\b(?:and|or)\b", text, flags=re.IGNORECASE))
    if comma_count == 0 and conjunction_count < 2:
        return []
    prefix_match = re.match(
        r"^(?P<prefix>.+?\b(?:focus on|focus|include|includes|including|recommend|recommended|emphasize|emphasizes|prioritize|prioritizes|provide|providing|promote|promoting|maintain|maintaining|avoid|avoiding|reduce|reducing|improve|improving|management of|control of|cessation of|use of)\b)\s+(?P<items>.+)$",
        text,
        flags=re.IGNORECASE,
    )
    if prefix_match:
        prefix = prefix_match.group("prefix").strip()
        raw_items = _parse_parallel_items(prefix_match.group("items"))
        expanded_items = _expand_parallel_items(raw_items)
        if len(expanded_items) > 1 and not _looks_like_recommendation_metadata_bundle(
            prefix=prefix,
            items=expanded_items,
        ):
            return [f"{prefix} {item}".strip(" .;") for item in expanded_items]
    return []


def _atomic_fragments_are_publishable(fragments: list[str]) -> bool:
    if len(fragments) <= 1:
        return False
    return all(_atomic_fragment_is_publishable(fragment) for fragment in fragments)


def _atomic_fragment_is_publishable(fragment: str) -> bool:
    return assess_claim_text_publishability(fragment)["publishable"]


def _parallel_fragments_are_publishable(fragments: list[str]) -> bool:
    if len(fragments) <= 1:
        return False
    malformed_pattern = re.compile(
        r"\b(?:management|control|cessation|use)\s+of\s+(?:management|control|cessation|use)\s+of\b",
        flags=re.IGNORECASE,
    )
    for fragment in fragments:
        detail = assess_claim_text_publishability(fragment)
        if not detail["publishable"]:
            return False
        if malformed_pattern.search(detail["cleaned_text"]):
            return False
    return True


def _looks_like_recommendation_metadata_bundle(
    *, prefix: str, items: list[str]
) -> bool:
    metadata_pattern = re.compile(
        r"\b(?:guideline|recommendation|level of evidence|class\s+[ivx]+|ada|acc/a?ha|aace|acp|grade\s+[a-e]|[a-e]-level)\b",
        flags=re.IGNORECASE,
    )
    if metadata_pattern.search(prefix):
        return True
    return sum(1 for item in items if metadata_pattern.search(item)) >= 1


def _parse_parallel_items(items_text: str) -> list[str]:
    text = items_text.strip(" .;")
    if not text:
        return []
    if "," in text:
        text = re.sub(
            r",\s*(?:and|or)\s+",
            ", ",
            text,
            flags=re.IGNORECASE,
        )
    else:
        conjunction_count = len(
            re.findall(r"\b(?:and|or)\b", text, flags=re.IGNORECASE)
        )
        if conjunction_count != 1:
            return []
        text = re.sub(
            r"\s+(?:and|or)\s+",
            ", ",
            text,
            count=1,
            flags=re.IGNORECASE,
        )
    items = []
    for item in text.split(","):
        cleaned = re.sub(r"^(?:and|or)\s+", "", item.strip(" .;"), flags=re.IGNORECASE)
        if cleaned:
            items.append(cleaned)
    return items if len(items) > 1 else []


def _expand_parallel_items(items: list[str]) -> list[str]:
    expanded: list[str] = []
    inherited_prefix = ""
    for item in items:
        current = item.strip(" .;")
        if not current:
            continue
        inferred_prefix = _shared_item_prefix(current)
        if inferred_prefix:
            inherited_prefix = inferred_prefix
        elif inherited_prefix and not _looks_like_self_contained_item(current):
            current = f"{inherited_prefix} {current}".strip()
        expanded.extend(_split_compound_item(current, inherited_prefix))
    unique_items: list[str] = []
    seen: set[str] = set()
    for item in expanded:
        normalized = item.strip(" .;")
        if not normalized:
            continue
        key = normalized.lower()
        if key in seen:
            continue
        seen.add(key)
        unique_items.append(normalized)
    return unique_items


def _shared_item_prefix(item: str) -> str:
    match = re.search(
        r"(?P<prefix>(?:aggressive\s+)?(?:management|control|cessation|use|monitoring|reduction)\s+of)\s+.+$",
        item,
        flags=re.IGNORECASE,
    )
    if match:
        return match.group("prefix").strip()
    return ""


def _looks_like_self_contained_item(item: str) -> bool:
    lowered = item.lower()
    return bool(
        re.search(
            r"\b(?:focus|include|recommend|emphasize|prioritize|provide|promote|maintain|avoid|reduce|improve|management of|control of|cessation of|use of|providing|should|must|may|can|could|would|will|is|are|was|were|has|have|had)\b",
            lowered,
        )
    )


def _split_compound_item(item: str, inherited_prefix: str) -> list[str]:
    text = item.strip(" .;")
    if not text:
        return []
    if inherited_prefix and inherited_prefix.lower().endswith(" of"):
        pieces = [
            part.strip() for part in re.split(r"\s+(?:and|or)\s+", text) if part.strip()
        ]
        if len(pieces) > 1 and all(" " not in part for part in pieces):
            return [f"{inherited_prefix} {part}" for part in pieces]
    return [text]


def _select_mentions_for_fragment(
    *,
    claim_mentions: list[dict[str, Any]],
    claim_text: str,
    allow_fallback: bool,
) -> list[dict[str, Any]]:
    lowered = claim_text.lower()
    matched = [
        mention
        for mention in claim_mentions
        if str(mention.get("surface_form") or "").lower() in lowered
        or str(mention.get("canonical_name") or "").lower() in lowered
    ]
    if matched or not allow_fallback:
        return matched
    return claim_mentions


def _ownership_risk_notes(claim_text: str) -> list[str]:
    lowered = claim_text.lower()
    notes: list[str] = []
    if re.search(r"\b(?:framingham|ukpds|accord|advance|vadt|dcct)\b", lowered):
        notes.append("named_external_study_reference")
    if re.search(r"\bet al\.?\b", lowered):
        notes.append("explicit_citation_reference")
    if re.search(r"\b(?:compared with|compared to) the general population\b", lowered):
        notes.append("epidemiology_background_frame")
    if re.search(r"\bblood pressure\b", lowered):
        notes.append("blood_pressure_side_topic")
    if re.search(r"\bthe results of .* are discussed further below\b", lowered):
        notes.append("narrative_placeholder_fragment")
    return notes


def _unique_values(values: Any) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        ordered.append(text)
    return ordered
