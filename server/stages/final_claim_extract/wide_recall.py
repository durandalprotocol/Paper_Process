from __future__ import annotations

import re
from typing import Any

from server.core.stable_ids import stable_uuid
from server.stages.final_claim_extract.claim_semantics import canonical_claim_surface


_ENTITY_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\bHbA1c\b|hemoglobin a1c|A1c", "outcome"),
    (r"microvascular|macrovascular|cardiovascular|mortality|frailty", "outcome"),
    (r"intensive|individuali[sz]ed|personalized|target", "strategy"),
    (r"older adults|veterans|adults", "population"),
)

_CITATION_BOUNDARY_PATTERN = re.compile(
    r"(?<=[.!?])(?:\[[^\]]+\]|\([^\)]+\))\s+(?=[A-Z])"
)
_NUMERIC_CITATION_BOUNDARY_PATTERN = re.compile(
    r"(?<=[.!?])\s+\d+(?:[,-]\d+)*(?:,\d+)*\s+(?=[A-Z])"
)
_PLAIN_SENTENCE_BOUNDARY_PATTERN = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")
_LOWERCASE_SENTENCE_START_PATTERN = re.compile(
    r"(?<=[.!?])\s+(?=(?:from|after|before|however|thus|therefore|the|patients|clinicians|current|more|several|it|for|in)\b)",
    flags=re.I,
)


def build_wide_recall_outputs(
    *,
    run_id: str,
    fused_chunks: list[dict[str, Any]],
    clean_tables: list[dict[str, Any]],
    clean_images: list[dict[str, Any]],
    cross_source_flags: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    raw_claims: list[dict[str, Any]] = []
    evidences: list[dict[str, Any]] = []
    mentions: list[dict[str, Any]] = []
    statistics: list[dict[str, Any]] = []
    cross_source_flags_by_chunk: dict[str, list[dict[str, Any]]] = {}
    for flag in cross_source_flags:
        chunk_ref = str(flag.get("chunk_ref") or "")
        if chunk_ref:
            cross_source_flags_by_chunk.setdefault(chunk_ref, []).append(flag)
    tables_by_paper: dict[str, list[dict[str, Any]]] = {}
    for row in clean_tables:
        paper_id = str(row.get("paper_id") or "")
        if paper_id:
            tables_by_paper.setdefault(paper_id, []).append(row)
    images_by_paper: dict[str, list[dict[str, Any]]] = {}
    for row in clean_images:
        paper_id = str(row.get("paper_id") or "")
        if paper_id:
            images_by_paper.setdefault(paper_id, []).append(row)
    for chunk in fused_chunks:
        chunk_id = str(chunk.get("chunk_id") or "")
        paper_id = str(chunk.get("paper_id") or "")
        chunk_text = str(chunk.get("chunk_text") or "").strip()
        section_type = str(chunk.get("section_type") or "unknown")
        has_provenance = bool(chunk.get("provenance_refs"))
        chunk_flags = cross_source_flags_by_chunk.get(chunk_id, [])
        if not chunk_id or not paper_id or not chunk_text:
            continue
        for sentence_index, sentence in enumerate(
            split_claim_candidates(chunk_text), start=1
        ):
            if not _looks_like_claim(
                sentence,
                section_type,
                chunk_type=str(chunk.get("chunk_type") or "text"),
            ):
                continue
            normalized_sentence = _normalize_sentence(sentence)
            raw_claim_id = stable_uuid(
                "raw_claim",
                paper_id,
                chunk_id,
                sentence_index,
                normalized_sentence,
            )
            claim_type = _claim_type(sentence)
            direction = _direction(sentence)
            exact_quote = sentence.strip()
            provider_tier = _provider_tier(
                sentence=sentence,
                section_type=section_type,
                has_provenance=has_provenance,
            )
            topic_risk_flags = _topic_risk_flags(
                sentence=sentence,
                section_type=section_type,
                chunk_flags=chunk_flags,
                supporting_tables=tables_by_paper.get(paper_id, []),
                supporting_images=images_by_paper.get(paper_id, []),
            )
            raw_claims.append(
                {
                    "raw_claim_id": raw_claim_id,
                    "run_id": run_id,
                    "paper_id": paper_id,
                    "chunk_id": chunk_id,
                    "claim_text": normalized_sentence,
                    "claim_type": claim_type,
                    "direction": direction,
                    "sig_flag": "reported" if _has_number(sentence) else "not_reported",
                    "exact_quote": exact_quote,
                    "section_type": section_type,
                    "provider_tier": provider_tier,
                    "warning_signals": topic_risk_flags,
                    "quality_flags": ([] if has_provenance else ["missing_provenance"])
                    + topic_risk_flags,
                    "claim_order": sentence_index,
                }
            )
            evidence_id = stable_uuid(
                "evidence_candidate", raw_claim_id, chunk_id, exact_quote
            )
            evidences.append(
                {
                    "evidence_id": evidence_id,
                    "run_id": run_id,
                    "paper_id": paper_id,
                    "raw_claim_id": raw_claim_id,
                    "chunk_id": chunk_id,
                    "content": exact_quote,
                    "exact_quote": exact_quote,
                    "source_type": "chunk",
                    "source_id": chunk_id,
                    "stance": "supports",
                    "evidence_type": claim_type,
                    "stats": _extract_stats(sentence),
                    "strength": "moderate" if _has_number(sentence) else "low",
                    "provenance_refs": list(chunk.get("provenance_refs") or []),
                    "warning_signals": topic_risk_flags,
                    "quality_flags": ([] if has_provenance else ["missing_provenance"])
                    + topic_risk_flags,
                }
            )
            mention_count = 0
            for pattern, entity_type in _ENTITY_PATTERNS:
                for match in re.finditer(pattern, sentence, flags=re.I):
                    mention_count += 1
                    mentions.append(
                        {
                            "mention_id": stable_uuid(
                                "entity_mention",
                                raw_claim_id,
                                entity_type,
                                match.group(0).lower(),
                                match.start(),
                            ),
                            "run_id": run_id,
                            "paper_id": paper_id,
                            "raw_claim_id": raw_claim_id,
                            "surface_form": match.group(0),
                            "canonical_name": _canonical_entity(match.group(0)),
                            "entity_type": entity_type,
                            "chunk_id": chunk_id,
                            "quality_flags": [],
                        }
                    )
            statistics.append(
                {
                    "stat_id": stable_uuid(
                        "wide_recall_stat", raw_claim_id, "entities_detected"
                    ),
                    "run_id": run_id,
                    "paper_id": paper_id,
                    "metric": "entities_detected",
                    "metric_value": mention_count,
                    "note": raw_claim_id,
                }
            )
    return {
        "raw_claims_wide_recall": raw_claims,
        "evidence_candidates_wide_recall": evidences,
        "entity_mentions_wide_recall": mentions,
        "claim_statistics_wide_recall": statistics,
    }


def _split_sentences(text: str) -> list[str]:
    prepared = _CITATION_BOUNDARY_PATTERN.sub(
        lambda match: match.group(0).rstrip() + "\n",
        text,
    )
    prepared = _NUMERIC_CITATION_BOUNDARY_PATTERN.sub(
        lambda match: match.group(0).rstrip() + "\n",
        prepared,
    )
    prepared = _PLAIN_SENTENCE_BOUNDARY_PATTERN.sub("\n", prepared)
    prepared = _LOWERCASE_SENTENCE_START_PATTERN.sub("\n", prepared)
    return [item.strip() for item in prepared.splitlines() if item.strip()]


def split_claim_candidates(text: str) -> list[str]:
    return [
        _normalize_sentence(item) for item in _split_sentences(text) if item.strip()
    ]


def _looks_like_claim(sentence: str, section_type: str, *, chunk_type: str) -> bool:
    lowered = sentence.lower()
    section_lower = section_type.lower()
    if _looks_like_metadata_or_method(sentence):
        return False
    if _looks_like_context_or_setup(sentence):
        return False
    if _looks_like_external_background(sentence):
        return False
    if _looks_like_fragment(sentence):
        return False
    if section_lower in {"methods", "method", "materials", "protocol", "appendix"}:
        return False
    if section_lower in {
        "introduction",
        "background",
    } and not _has_recommendation_or_result_signal(lowered):
        return False
    trigger_words = (
        "reduced",
        "increased",
        "lower",
        "higher",
        "difference",
        "differences",
        "equivalent",
        "tolerated",
        "adverse",
        "recommended",
        "recommend",
        "suggest",
        "showed",
        "demonstrated",
        "observed",
        "guidance",
        "goal",
        "outcome",
        "associated",
        "risk",
        "benefit",
        "intensive",
        "individualized",
        "management",
        "frailty",
        "recommended",
        "should",
        "less stringent",
        "personalized",
    )
    if len(sentence.split()) < 6:
        return False
    if not any(word in lowered for word in trigger_words):
        return False
    if chunk_type in {"table", "figure"}:
        return True
    return _has_number(sentence) or _has_recommendation_or_result_signal(lowered)


def _looks_like_metadata_or_method(sentence: str) -> bool:
    lowered = sentence.lower()
    metadata_markers = (
        "submit your manuscript here",
        "dovepress",
        "trial registration",
        "current controlled trials number",
        "clinicaltrials.gov",
        "registered at",
        "we searched",
        "we systematically searched",
        "we did a meta-analysis",
        "methods and results",
        "authors' conclusions",
        "copyright",
    )
    objective_markers = (
        "each study was designed to evaluate",
        "each trial was designed to evaluate",
        "designed to evaluate the effect",
        "primary outcome endpoint was",
        "primary endpoint was",
        "participants were grouped into",
        "patients were grouped into",
        "the objective of this",
        "our objective was",
        "the aim of this",
        "the purpose of this",
        "developed this guidance statement to",
    )
    return any(marker in lowered for marker in metadata_markers + objective_markers)


def _looks_like_context_or_setup(sentence: str) -> bool:
    lowered = sentence.lower()
    setup_markers = (
        "it is noteworthy that",
        "conventional wisdom",
        "to guide clinicians",
        "this guidance statement",
        "this consensus statement",
        "this review summarizes",
        "this article reviews",
        "the purpose of this guidance",
        "the purpose of this statement",
        "was developed to",
        "was intended to",
        "background",
        "has been controversial",
        "remains controversial",
    )
    if any(marker in lowered for marker in setup_markers):
        return True
    return bool(
        re.match(
            r"^(objective|aim|purpose|background)\b",
            lowered,
            flags=re.I,
        )
    )


def _looks_like_external_background(sentence: str) -> bool:
    lowered = sentence.lower()
    if re.search(r"\b(?:compared with|compared to) the general population\b", lowered):
        return True
    if re.search(r"\b(?:epidemiologic|epidemiological|historically)\b", lowered):
        return True
    if re.search(r"\b(?:framingham|ukpds|accord|advance|vadt|dcct)\b", lowered):
        return True
    if re.search(r"\b[A-Z]{3,8}\b", sentence) and re.search(
        r"\b(?:trial|study|cohort|arm|post-trial)\b", lowered
    ):
        return True
    if re.search(r"\bet al\.?\b", lowered):
        return True
    return False


def _looks_like_fragment(sentence: str) -> bool:
    lowered = sentence.lower().strip(" .;")
    if "in summary," in lowered and not lowered.startswith("in summary,"):
        return True
    if re.match(r"^compared to the standard group, the use of\b", lowered):
        return True
    if re.match(r"^compared with the standard group, the use of\b", lowered):
        return True
    if re.match(r"^the results of .* are discussed further below$", lowered):
        return True
    if re.match(r"^we recommend particularly\b", lowered):
        return True
    if re.match(r"^recommend particularly\b", lowered):
        return True
    if re.match(r"^there were no significant differences .* at baseline", lowered):
        return True
    if re.match(r"^participants were grouped into\b", lowered):
        return True
    if re.match(r"^patients were grouped into\b", lowered):
        return True
    if re.match(r"^primary (?:outcome )?endpoint was\b", lowered):
        return True
    if lowered in {"9]", "[5", "[5,10]"}:
        return True
    return False


def _topic_risk_flags(
    *,
    sentence: str,
    section_type: str,
    chunk_flags: list[dict[str, Any]],
    supporting_tables: list[dict[str, Any]],
    supporting_images: list[dict[str, Any]],
) -> list[str]:
    lowered = sentence.lower()
    flags: list[str] = []
    if any(token in lowered for token in ("blood pressure", " bp ", "bp-")):
        flags.append("topic_drift_risk:blood_pressure_context")
    if _looks_like_external_background(sentence):
        flags.append("ownership_risk:external_background")
    if section_type.lower() in {"introduction", "background"}:
        flags.append("section_context_risk:introduction_background")
    if chunk_flags:
        flags.append("cross_source_review_required")
    if supporting_tables or supporting_images:
        flags.append("multisource_context_available")
    return flags


def _has_recommendation_or_result_signal(lowered: str) -> bool:
    return any(
        token in lowered
        for token in (
            "should",
            "recommended",
            "less stringent",
            "reduced",
            "increased",
            "lower",
            "higher",
            "benefit",
            "risk",
        )
    )


def _provider_tier(*, sentence: str, section_type: str, has_provenance: bool) -> str:
    lowered = sentence.lower()
    if not has_provenance:
        return "rule_based"
    if _has_number(sentence) and _has_recommendation_or_result_signal(lowered):
        return "quote_grounded"
    if section_type.lower() in {
        "results",
        "discussion",
        "conclusion",
        "body",
        "abstract",
    } and (_has_number(sentence) or _has_recommendation_or_result_signal(lowered)):
        return "quote_grounded"
    if section_type.lower() in {"guideline", "recommendation", "practice_points"}:
        return "quote_grounded"
    if any(
        token in lowered
        for token in (
            "should",
            "is recommended",
            "recommend",
            "less stringent",
            "individualized",
            "personalized",
        )
    ):
        return "quote_grounded"
    return "rule_based"


def _claim_type(sentence: str) -> str:
    lowered = sentence.lower()
    if any(
        token in lowered
        for token in ("mortality", "cardiovascular", "microvascular", "risk", "outcome")
    ):
        return "finding"
    if any(
        token in lowered for token in ("target", "recommend", "guidance", "consensus")
    ):
        return "recommendation"
    return "finding"


def _direction(sentence: str) -> str:
    lowered = sentence.lower()
    if any(token in lowered for token in ("reduced", "lower", "benefit", "improved")):
        return "supportive"
    if any(token in lowered for token in ("increased", "higher", "harm", "worse")):
        return "contradictory"
    return "mixed"


def _extract_stats(sentence: str) -> list[str]:
    return re.findall(r"\b\d+(?:\.\d+)?%?\b", sentence)


def _has_number(sentence: str) -> bool:
    return bool(_extract_stats(sentence))


def _normalize_sentence(sentence: str) -> str:
    return canonical_claim_surface(sentence)


def _canonical_entity(surface: str) -> str:
    return re.sub(r"\s+", " ", surface.strip()).lower()
