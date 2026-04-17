from __future__ import annotations

from collections import defaultdict
import json
import re
from typing import Any
from uuid import uuid4

from server.core.canonical_adjudication_cache import (
    load_canonical_adjudication,
    save_canonical_adjudication,
)
from server.stages.claim_relation_build.provider_gateway import (
    ClaimRelationBuildProviderContext,
    ProviderCallError,
    sanitized_provider_error,
)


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
_REPRESENTATIVE_ADJUDICATION_VERSION = "v42"


def build_cluster_details(
    *,
    run_id: str,
    clusters: list[dict[str, Any]],
    cluster_members: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
    final_evidences: list[dict[str, Any]],
    confidence_scores: list[dict[str, Any]],
    entity_registry: list[dict[str, Any]],
    provider_context: ClaimRelationBuildProviderContext,
) -> dict[str, list[dict[str, Any]]]:
    claim_by_id = {row["final_claim_id"]: row for row in final_claims}
    confidence_by_claim = {row["final_claim_id"]: row for row in confidence_scores}
    entity_by_registry_id = {
        str(row.get("registry_id") or ""): row for row in entity_registry
    }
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
            key=lambda row: (
                -confidence_by_claim[row["final_claim_id"]]["global_confidence"],
                _stable_claim_order_key(row),
            ),
        )
        if not ranked_claims:
            continue
        anchor_claim_signature = str(cluster.get("anchor_claim_signature") or "")
        anchor_claim_id = str(
            cluster.get("anchor_claim_id") or ranked_claims[0]["final_claim_id"]
        )
        anchor_claim = next(
            (
                row
                for row in ranked_claims
                if row["final_claim_id"] == anchor_claim_id
                or _stable_claim_order_key(row) == anchor_claim_signature
            ),
            ranked_claims[0],
        )
        representative_claim, representative_source_claim_id, representative_flags = (
            _generate_representative_claim(
                provider_context=provider_context,
                cluster=cluster,
                ranked_claims=ranked_claims,
                anchor_claim=anchor_claim,
                evidence_by_claim=evidence_by_claim,
                confidence_by_claim=confidence_by_claim,
                entity_by_registry_id=entity_by_registry_id,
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
                "key_entities": _cluster_key_entities(
                    representative_claim_row, entity_by_registry_id
                ),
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


def _generate_representative_claim(
    *,
    provider_context: ClaimRelationBuildProviderContext,
    cluster: dict[str, Any],
    ranked_claims: list[dict[str, Any]],
    anchor_claim: dict[str, Any],
    evidence_by_claim: dict[str, list[dict[str, Any]]],
    confidence_by_claim: dict[str, dict[str, Any]],
    entity_by_registry_id: dict[str, dict[str, Any]],
) -> tuple[str | None, str | None, list[str]]:
    cache_identity = _representative_cache_identity(
        cluster=cluster,
        ranked_claims=ranked_claims,
        anchor_claim=anchor_claim,
        route_summary=provider_context.l2_route_summary(),
    )
    local_fallback = _fallback_representative_from_authoritative_claims(
        ranked_claims=ranked_claims,
        anchor_claim=anchor_claim,
        evidence_by_claim=evidence_by_claim,
        entity_by_registry_id=entity_by_registry_id,
    )
    if local_fallback[0]:
        return (
            local_fallback[0],
            local_fallback[1],
            _dedupe_flags(
                [*local_fallback[2], "representative_local_authoritative_passthrough"]
            ),
        )
    cached = load_canonical_adjudication(
        namespace="representative_claim_writing",
        version=_REPRESENTATIVE_ADJUDICATION_VERSION,
        identity=cache_identity,
    )
    if cached is not None:
        return (
            cached.get("representative_claim"),
            cached.get("selected_final_claim_id"),
            list(cached.get("quality_flags") or []),
        )
    route_summary = provider_context.l2_route_summary()
    if not route_summary.get("available"):
        result = {
            "representative_claim": None,
            "selected_final_claim_id": None,
            "quality_flags": [
                "representative_generation_failed",
                "provider_unavailable",
            ],
        }
        save_canonical_adjudication(
            namespace="representative_claim_writing",
            version=_REPRESENTATIVE_ADJUDICATION_VERSION,
            identity=cache_identity,
            adjudication=result,
        )
        return None, None, list(result["quality_flags"])
    try:
        payload, provider_meta = provider_context.call_l2_json(
            system_prompt=_representative_system_prompt(),
            user_content=_representative_user_prompt(
                cluster=cluster,
                anchor_claim=anchor_claim,
                ranked_claims=ranked_claims,
                evidence_by_claim=evidence_by_claim,
                confidence_by_claim=confidence_by_claim,
            ),
            expected_json_keys=(
                "selected_final_claim_id",
                "representative_claim",
                "judgement_reasons",
                "quality_flags",
            ),
            max_tokens=700,
            retry_attempts=3,
        )
        selected_final_claim_id = str(
            payload.get("selected_final_claim_id") or ""
        ).strip()
        representative_claim = _clean_candidate_surface(
            _normalize_text(payload.get("representative_claim"))
        )
        selected_claim = next(
            (
                claim
                for claim in ranked_claims
                if claim["final_claim_id"] == selected_final_claim_id
            ),
            None,
        )
        if selected_claim is None or not representative_claim:
            raise ValueError("representative provider returned missing selected claim")
        if not _is_scientific_claim(representative_claim):
            fallback = _fallback_representative_from_authoritative_claims(
                ranked_claims=ranked_claims,
                anchor_claim=selected_claim,
                evidence_by_claim=evidence_by_claim,
                entity_by_registry_id=entity_by_registry_id,
            )
            if fallback[0]:
                result = {
                    "representative_claim": fallback[0],
                    "selected_final_claim_id": fallback[1],
                    "quality_flags": _dedupe_flags(
                        [
                            *fallback[2],
                            "representative_provider_fallback:non_scientific",
                        ]
                    ),
                }
                save_canonical_adjudication(
                    namespace="representative_claim_writing",
                    version=_REPRESENTATIVE_ADJUDICATION_VERSION,
                    identity=cache_identity,
                    adjudication=result,
                )
                return (
                    result["representative_claim"],
                    result["selected_final_claim_id"],
                    list(result["quality_flags"]),
                )
            raise ValueError("representative provider returned non-scientific claim")
        if not _claim_text_matches_entity_contract(
            selected_claim, representative_claim, entity_by_registry_id
        ):
            fallback = _fallback_representative_from_authoritative_claims(
                ranked_claims=ranked_claims,
                anchor_claim=selected_claim,
                evidence_by_claim=evidence_by_claim,
                entity_by_registry_id=entity_by_registry_id,
            )
            if fallback[0]:
                result = {
                    "representative_claim": fallback[0],
                    "selected_final_claim_id": fallback[1],
                    "quality_flags": _dedupe_flags(
                        [
                            *fallback[2],
                            "representative_provider_fallback:entity_contract",
                        ]
                    ),
                }
                save_canonical_adjudication(
                    namespace="representative_claim_writing",
                    version=_REPRESENTATIVE_ADJUDICATION_VERSION,
                    identity=cache_identity,
                    adjudication=result,
                )
                return (
                    result["representative_claim"],
                    result["selected_final_claim_id"],
                    list(result["quality_flags"]),
                )
            raise ValueError("representative provider violated entity contract")
        flags = [
            str(item).strip()
            for item in (payload.get("quality_flags") or [])
            if str(item).strip()
        ]
        if selected_final_claim_id != anchor_claim["final_claim_id"]:
            flags.append("representative_anchor_replaced")
        route = provider_meta.get("route") or route_summary
        flags.append(f"representative_provider:{route.get('provider') or 'unknown'}")
        result = {
            "representative_claim": representative_claim,
            "selected_final_claim_id": selected_final_claim_id,
            "quality_flags": _dedupe_flags(flags),
        }
        save_canonical_adjudication(
            namespace="representative_claim_writing",
            version=_REPRESENTATIVE_ADJUDICATION_VERSION,
            identity=cache_identity,
            adjudication=result,
        )
        return representative_claim, selected_final_claim_id, _dedupe_flags(flags)
    except (
        ProviderCallError,
        ValueError,
        TypeError,
        KeyError,
        json.JSONDecodeError,
    ) as exc:
        detail = sanitized_provider_error(exc)
        fallback = _fallback_representative_from_authoritative_claims(
            ranked_claims=ranked_claims,
            anchor_claim=anchor_claim,
            evidence_by_claim=evidence_by_claim,
            entity_by_registry_id=entity_by_registry_id,
        )
        if fallback[0]:
            result = {
                "representative_claim": fallback[0],
                "selected_final_claim_id": fallback[1],
                "quality_flags": _dedupe_flags(
                    [
                        *fallback[2],
                        "representative_provider_fallback:authoritative_claim",
                        f"representative_provider_error:{detail}",
                    ]
                ),
            }
            save_canonical_adjudication(
                namespace="representative_claim_writing",
                version=_REPRESENTATIVE_ADJUDICATION_VERSION,
                identity=cache_identity,
                adjudication=result,
            )
            return (
                result["representative_claim"],
                result["selected_final_claim_id"],
                list(result["quality_flags"]),
            )
        result = {
            "representative_claim": None,
            "selected_final_claim_id": None,
            "quality_flags": [
                "representative_generation_failed",
                f"representative_provider_error:{detail}",
            ],
        }
        save_canonical_adjudication(
            namespace="representative_claim_writing",
            version=_REPRESENTATIVE_ADJUDICATION_VERSION,
            identity=cache_identity,
            adjudication=result,
        )
        return None, None, list(result["quality_flags"])


def _representative_cache_identity(
    *,
    cluster: dict[str, Any],
    ranked_claims: list[dict[str, Any]],
    anchor_claim: dict[str, Any],
    route_summary: dict[str, Any],
) -> dict[str, Any]:
    top_claims = [
        {
            "paper_id": claim.get("paper_id"),
            "claim_role": claim.get("claim_role"),
            "source_scope": claim.get("source_scope"),
            "direction": claim.get("direction"),
            "claim_text": claim.get("claim_text"),
        }
        for claim in ranked_claims[:5]
    ]
    return {
        "provider": route_summary.get("provider") or "none",
        "model": route_summary.get("model") or "",
        "stable_member_signature": cluster.get("stable_member_signature") or "",
        "question_signatures": cluster.get("question_signatures") or [],
        "cluster_type": cluster.get("cluster_type") or "",
        "anchor_claim_signature": _stable_claim_order_key(anchor_claim),
        "anchor_claim_text": anchor_claim.get("claim_text"),
        "top_claims": top_claims,
    }


def _representative_system_prompt() -> str:
    return (
        "You are the formal L2 representative claim writer for medical claim clusters. "
        "Return exactly one JSON object and no markdown. "
        "Select one provided final claim as the scientific anchor and rewrite it into one concise representative scientific claim that preserves the original meaning and uncertainty. "
        "Do not invent facts, do not merge incompatible claims, and do not output headings or placeholder text. "
        "Required keys: selected_final_claim_id, representative_claim, judgement_reasons, quality_flags."
    )


def _representative_user_prompt(
    *,
    cluster: dict[str, Any],
    anchor_claim: dict[str, Any],
    ranked_claims: list[dict[str, Any]],
    evidence_by_claim: dict[str, list[dict[str, Any]]],
    confidence_by_claim: dict[str, dict[str, Any]],
) -> str:
    return json.dumps(
        {
            "task": "write_cluster_representative_claim",
            "cluster": {
                "cluster_id": cluster.get("cluster_id"),
                "stable_member_signature": cluster.get("stable_member_signature"),
                "cluster_type": cluster.get("cluster_type"),
                "question_signatures": cluster.get("question_signatures") or [],
                "anchor_claim_id": anchor_claim.get("final_claim_id"),
            },
            "claims": [
                {
                    "final_claim_id": claim.get("final_claim_id"),
                    "paper_id": claim.get("paper_id"),
                    "claim_text": claim.get("claim_text"),
                    "claim_role": claim.get("claim_role"),
                    "source_scope": claim.get("source_scope"),
                    "evidence_level": claim.get("evidence_level"),
                    "study_design": claim.get("study_design"),
                    "direction": claim.get("direction"),
                    "global_confidence": confidence_by_claim.get(
                        claim.get("final_claim_id"), {}
                    ).get("global_confidence"),
                    "evidence_quotes": [
                        str(item.get("exact_quote") or item.get("content") or "")[:240]
                        for item in evidence_by_claim.get(
                            claim.get("final_claim_id"), []
                        )[:2]
                    ],
                }
                for claim in ranked_claims[:5]
            ],
        },
        ensure_ascii=False,
    )


def _fallback_representative_from_authoritative_claims(
    *,
    ranked_claims: list[dict[str, Any]],
    anchor_claim: dict[str, Any],
    evidence_by_claim: dict[str, list[dict[str, Any]]],
    entity_by_registry_id: dict[str, dict[str, Any]],
) -> tuple[str | None, str | None, list[str]]:
    for claim in [anchor_claim, *ranked_claims]:
        candidate_text, candidate_flags = _representative_candidate_text(
            claim=claim,
            evidences=evidence_by_claim.get(claim["final_claim_id"], []),
            entity_by_registry_id=entity_by_registry_id,
        )
        if candidate_text:
            flags = list(candidate_flags)
            if claim["final_claim_id"] != anchor_claim["final_claim_id"]:
                flags.append("representative_anchor_replaced")
            return candidate_text, claim["final_claim_id"], _dedupe_flags(flags)
    return None, None, ["representative_generation_failed"]


def _representative_candidate_text(
    *,
    claim: dict[str, Any],
    evidences: list[dict[str, Any]],
    entity_by_registry_id: dict[str, dict[str, Any]],
) -> tuple[str | None, list[str]]:
    flags: list[str] = []
    claim_text = _clean_candidate_surface(_normalize_text(claim.get("claim_text")))
    if _is_scientific_claim(claim_text) and _claim_text_matches_entity_contract(
        claim, claim_text, entity_by_registry_id
    ):
        return claim_text, flags
    salvaged_claim_surface = _salvage_scientific_surface(
        claim=claim,
        candidate_text=claim_text,
        entity_by_registry_id=entity_by_registry_id,
    )
    if salvaged_claim_surface:
        return salvaged_claim_surface, [*flags, "representative_salvaged_from_claim"]
    for evidence in evidences:
        evidence_text = _clean_candidate_surface(
            _normalize_text(evidence.get("exact_quote") or evidence.get("content"))
        )
        if _is_scientific_claim(evidence_text) and _claim_text_matches_entity_contract(
            claim, evidence_text, entity_by_registry_id
        ):
            return evidence_text, [*flags, "representative_from_authoritative_evidence"]
        salvaged_evidence_surface = _salvage_scientific_surface(
            claim=claim,
            candidate_text=evidence_text,
            entity_by_registry_id=entity_by_registry_id,
        )
        if salvaged_evidence_surface:
            return salvaged_evidence_surface, [
                *flags,
                "representative_from_authoritative_evidence",
                "representative_salvaged_from_evidence",
            ]
    return None, [*flags, "representative_generation_failed"]


def _claim_text_matches_entity_contract(
    claim: dict[str, Any],
    candidate_text: str,
    entity_by_registry_id: dict[str, dict[str, Any]],
) -> bool:
    return _matches_claim_entity_contract(
        claim,
        _strip_citation_artifacts(candidate_text),
        entity_by_registry_id,
    )


def _matches_claim_entity_contract(
    claim: dict[str, Any],
    candidate_text: str,
    entity_by_registry_id: dict[str, dict[str, Any]],
) -> bool:
    expected_entities = {
        _normalize_text(entity_by_registry_id[registry_id].get("canonical_name"))
        for registry_id in claim.get("entity_refs") or []
        if registry_id in entity_by_registry_id
        and _normalize_text(entity_by_registry_id[registry_id].get("canonical_name"))
    }
    claim_field_entities = {
        _normalize_text(item)
        for key in ("drugs", "outcomes", "populations")
        for item in (claim.get(key) or [])
        if _normalize_text(item)
    }
    expected_terms = expected_entities | claim_field_entities
    if not expected_terms:
        return True
    lowered_candidate = candidate_text.lower()
    mentioned_entities = {
        entity_name
        for entity_name in expected_terms
        if entity_name.lower() in lowered_candidate
    }
    if mentioned_entities:
        return True
    normalized_claim_text = _strip_citation_artifacts(
        _normalize_text(claim.get("claim_text"))
    ).lower()
    if bool(normalized_claim_text) and normalized_claim_text in lowered_candidate:
        return True
    return _token_overlap_ratio(normalized_claim_text, lowered_candidate) >= 0.6


def _salvage_scientific_surface(
    *,
    claim: dict[str, Any],
    candidate_text: str,
    entity_by_registry_id: dict[str, dict[str, Any]],
) -> str | None:
    sentences = _candidate_sentences(candidate_text)
    if not sentences:
        return None
    for sentence in sentences:
        if _is_scientific_claim(sentence) and _claim_text_matches_entity_contract(
            claim, sentence, entity_by_registry_id
        ):
            return sentence
    for sentence in sentences:
        if _is_scientific_claim(sentence) and _token_overlap_ratio(
            _strip_citation_artifacts(_normalize_text(claim.get("claim_text"))).lower(),
            sentence.lower(),
        ) >= 0.6:
            return sentence
    return None


def _candidate_sentences(text: str) -> list[str]:
    cleaned = _strip_citation_artifacts(text)
    sentences = [
        _clean_candidate_surface(fragment)
        for fragment in re.split(r"(?<=[.!?])\s+", cleaned)
        if _clean_candidate_surface(fragment)
    ]
    if sentences:
        return sentences
    return [_clean_candidate_surface(cleaned)] if _clean_candidate_surface(cleaned) else []


def _token_overlap_ratio(left: str, right: str) -> float:
    left_tokens = _informative_tokens(left)
    right_tokens = _informative_tokens(right)
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / max(1, len(left_tokens))


def _informative_tokens(text: str) -> set[str]:
    return {
        token
        for token in re.sub(r"[^a-z0-9]+", " ", text.lower()).split()
        if token
        and token
        not in {
            "the",
            "a",
            "an",
            "and",
            "or",
            "of",
            "to",
            "in",
            "for",
            "with",
            "on",
            "by",
            "is",
            "was",
            "were",
            "be",
            "been",
            "being",
        }
    }


def _cluster_key_entities(
    claim: dict[str, Any], entity_by_registry_id: dict[str, dict[str, Any]]
) -> list[str]:
    resolved = [
        _normalize_text(entity_by_registry_id[registry_id].get("canonical_name"))
        for registry_id in claim.get("entity_refs") or []
        if registry_id in entity_by_registry_id
        and _normalize_text(entity_by_registry_id[registry_id].get("canonical_name"))
    ]
    if resolved:
        return list(dict.fromkeys(resolved))
    return (
        _list_field(claim, "outcomes")
        + _list_field(claim, "drugs")
        + _list_field(claim, "populations")
    )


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
        "is associated",
        "persisted",
        "occurred",
        "suggest",
        "would be",
        "should be",
        "is a reasonable goal",
        "showed",
        "demonstrated",
        "resulted",
        "led to",
        "did not",
        "had",
        "achieved",
        "appropriate",
        "compared",
        "versus",
        "associated with",
        "not associated with",
        "no significant difference",
        "similar to",
        "recommended",
        "recommend",
        "may be appropriate",
    )
    if not any(verb in lower for verb in scientific_verbs):
        return False
    if not re.search(r"\b(?:[0-9]|risk|outcome|target|therapy|control|patients|population|compared|associated|recommended|appropriate)\b", lower):
        return False
    if (
        lower.startswith("compared to the standard group, the use of")
        and " was " not in lower
    ):
        return False
    return True


def _strip_citation_artifacts(text: str) -> str:
    cleaned = re.sub(r"\[(?:\d+,?\s*)+\]", "", text)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip(" ,.;")


def _normalize_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _clean_candidate_surface(text: str) -> str:
    cleaned = text
    cleaned = re.sub(
        r"^(?:abstract:|in this context, it is important to emphasize that|in summary,|however,|notably,|therefore,|thus,)\s+",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,.;")
    return cleaned


def _dedupe_flags(flags: list[str]) -> list[str]:
    return list(dict.fromkeys(flag for flag in flags if flag))


def _list_field(row: dict[str, Any], key: str) -> list[str]:
    value = row.get(key) or []
    if isinstance(value, list):
        return [str(item) for item in value if str(item)]
    return []


def _stable_claim_order_key(claim: dict[str, Any]) -> str:
    normalized_text = re.sub(
        r"[^a-z0-9]+", " ", str(claim.get("claim_text") or "").lower()
    ).strip()
    return "|".join(
        [
            str(claim.get("paper_id") or ""),
            str(claim.get("claim_role") or ""),
            str(claim.get("source_scope") or ""),
            str(claim.get("direction") or ""),
            normalized_text,
        ]
    )
