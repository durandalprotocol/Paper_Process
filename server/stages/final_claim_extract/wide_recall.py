from __future__ import annotations

import re
from typing import Any
from uuid import uuid4


_ENTITY_PATTERNS: tuple[tuple[str, str], ...] = (
    (r"\bHbA1c\b|hemoglobin a1c|A1c", "outcome"),
    (r"microvascular|macrovascular|cardiovascular|mortality|frailty", "outcome"),
    (r"intensive|individuali[sz]ed|personalized|target", "strategy"),
    (r"older adults|veterans|adults", "population"),
)


def build_wide_recall_outputs(
    *,
    run_id: str,
    fused_chunks: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    raw_claims: list[dict[str, Any]] = []
    evidences: list[dict[str, Any]] = []
    mentions: list[dict[str, Any]] = []
    statistics: list[dict[str, Any]] = []
    for chunk in fused_chunks:
        chunk_id = str(chunk.get("chunk_id") or "")
        paper_id = str(chunk.get("paper_id") or "")
        chunk_text = str(chunk.get("chunk_text") or "").strip()
        if not chunk_id or not paper_id or not chunk_text:
            continue
        for sentence_index, sentence in enumerate(
            _split_sentences(chunk_text), start=1
        ):
            if not _looks_like_claim(sentence):
                continue
            raw_claim_id = str(uuid4())
            claim_type = _claim_type(sentence)
            direction = _direction(sentence)
            exact_quote = sentence.strip()
            raw_claims.append(
                {
                    "raw_claim_id": raw_claim_id,
                    "run_id": run_id,
                    "paper_id": paper_id,
                    "chunk_id": chunk_id,
                    "claim_text": _normalize_sentence(sentence),
                    "claim_type": claim_type,
                    "direction": direction,
                    "sig_flag": "reported" if _has_number(sentence) else "not_reported",
                    "exact_quote": exact_quote,
                    "section_type": str(chunk.get("section_type") or "unknown"),
                    "provider_tier": "rule_based",
                    "quality_flags": []
                    if chunk.get("provenance_refs")
                    else ["missing_provenance"],
                    "claim_order": sentence_index,
                }
            )
            evidence_id = str(uuid4())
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
                    "quality_flags": []
                    if chunk.get("provenance_refs")
                    else ["missing_provenance"],
                }
            )
            mention_count = 0
            for pattern, entity_type in _ENTITY_PATTERNS:
                for match in re.finditer(pattern, sentence, flags=re.I):
                    mention_count += 1
                    mentions.append(
                        {
                            "mention_id": str(uuid4()),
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
                    "stat_id": str(uuid4()),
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
    return [item.strip() for item in re.split(r"(?<=[.;!?])\s+", text) if item.strip()]


def _looks_like_claim(sentence: str) -> bool:
    lowered = sentence.lower()
    trigger_words = (
        "reduced",
        "increased",
        "lower",
        "higher",
        "target",
        "control",
        "outcome",
        "associated",
        "risk",
        "benefit",
        "intensive",
        "individualized",
        "management",
        "frailty",
    )
    return len(sentence.split()) >= 6 and any(word in lowered for word in trigger_words)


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
    return re.sub(r"\s+", " ", sentence).strip(" .;")


def _canonical_entity(surface: str) -> str:
    return re.sub(r"\s+", " ", surface.strip()).lower()
