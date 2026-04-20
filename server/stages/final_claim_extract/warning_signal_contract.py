from __future__ import annotations

from typing import Any
import re


_SIGNAL_FAMILY_PREFIXES: tuple[tuple[str, str], ...] = (
    ("claim_role_blocked:", "claim_role_release"),
    ("merge_unresolved:", "merge_integrity"),
    ("topic_drift_risk:", "topic_or_document_context"),
    ("paper_evidence_mode:", "evidence_traceability"),
)

_SIGNAL_FAMILY_CODES: dict[str, str] = {
    "ownership_context_blocked": "ownership_scope",
    "not_current_paper_scope": "ownership_scope",
    "not_current_paper_finding": "ownership_scope",
    "not_current_paper_primary_finding": "ownership_scope",
    "ownership_uncertain": "ownership_scope",
    "heuristic_context_scope": "ownership_scope",
    "external_study_summary": "ownership_scope",
    "possible_external_literature_summary": "ownership_scope",
    "review_or_contextual_summary": "ownership_scope",
    "intro_section_background": "ownership_scope",
    "intro_section_background_context": "ownership_scope",
    "not_a_primary_finding": "claim_role_release",
    "role_mismatch_with_primary_finding": "claim_role_release",
    "interpretive_practice_implication": "claim_role_release",
    "not_direct_outcome_result": "claim_role_release",
    "not_a_direct_result_statement": "claim_role_release",
    "paper_evidence_mode:abstract_only": "evidence_traceability",
    "abstract_only_source": "evidence_traceability",
    "claim_abstract_only": "evidence_traceability",
    "provenance_needs_recall": "evidence_traceability",
    "provenance_mismatch_with_excerpt": "evidence_traceability",
    "cross_source_review_required": "evidence_traceability",
    "cross_source_flag_present": "evidence_traceability",
    "multisource_context_available": "evidence_traceability",
    "boilerplate_contamination": "content_integrity",
    "fragmentary_quote": "content_integrity",
    "garbled_quote": "content_integrity",
    "incomplete_statement": "content_integrity",
    "weak_claim_integrity": "content_integrity",
    "needs_full_statement_recall": "content_integrity",
    "section_type_intro": "content_integrity",
    "non_atomic_claim": "merge_integrity",
    "guideline_paper": "topic_or_document_context",
    "guideline_recommendation": "topic_or_document_context",
    "derived_from_review_of_other_guidelines": "topic_or_document_context",
    "review_article_context": "topic_or_document_context",
    "paper_title_suggests_review_or_commentary": "topic_or_document_context",
}


def signal_family_for_code(signal_code: str) -> str:
    code = str(signal_code or "").strip()
    if not code:
        return "unclassified"
    for prefix, family in _SIGNAL_FAMILY_PREFIXES:
        if code.startswith(prefix):
            return family
    return _SIGNAL_FAMILY_CODES.get(code, "unclassified")


def warning_signal_row(
    *,
    signal_code: str,
    source_module: str,
    source_object_type: str,
    source_object_id: Any,
    blocking_candidate: bool,
    detail: str = "",
    evidence_refs: list[Any] | None = None,
) -> dict[str, Any]:
    code = str(signal_code or "").strip()
    if not code:
        raise ValueError("signal_code is required")
    refs = [str(item) for item in (evidence_refs or []) if str(item)]
    return {
        "signal_code": code,
        "signal_family": signal_family_for_code(code),
        "source_module": source_module,
        "source_object_type": source_object_type,
        "source_object_id": str(source_object_id or ""),
        "blocking_candidate": bool(blocking_candidate),
        "detail": str(detail or ""),
        "evidence_refs": refs,
    }


def normalize_warning_signals(
    raw_signals: list[Any] | None,
    *,
    source_module: str,
    source_object_type: str,
    source_object_id: Any,
    default_blocking_candidate: bool = True,
    evidence_refs: list[Any] | None = None,
) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str]] = set()
    for raw_signal in raw_signals or []:
        if isinstance(raw_signal, dict):
            signal_code = str(raw_signal.get("signal_code") or raw_signal.get("code") or "").strip()
            if not signal_code:
                continue
            row = warning_signal_row(
                signal_code=signal_code,
                source_module=str(raw_signal.get("source_module") or source_module),
                source_object_type=str(raw_signal.get("source_object_type") or source_object_type),
                source_object_id=raw_signal.get("source_object_id") or source_object_id,
                blocking_candidate=bool(
                    raw_signal.get("blocking_candidate", default_blocking_candidate)
                ),
                detail=str(raw_signal.get("detail") or raw_signal.get("note") or ""),
                evidence_refs=list(raw_signal.get("evidence_refs") or evidence_refs or []),
            )
        else:
            signal_code = str(raw_signal or "").strip()
            if not signal_code:
                continue
            row = warning_signal_row(
                signal_code=signal_code,
                source_module=source_module,
                source_object_type=source_object_type,
                source_object_id=source_object_id,
                blocking_candidate=default_blocking_candidate,
                detail="",
                evidence_refs=evidence_refs,
            )
        dedupe_key = (
            row["signal_code"],
            row["source_module"],
            row["source_object_type"],
            row["source_object_id"],
        )
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        normalized.append(row)
    return normalized


def merge_warning_signals(*signal_groups: list[Any] | None) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str]] = set()
    for signal_group in signal_groups:
        for signal in signal_group or []:
            if not isinstance(signal, dict):
                continue
            dedupe_key = (
                str(signal.get("signal_code") or "").strip(),
                str(signal.get("source_module") or "").strip(),
                str(signal.get("source_object_type") or "").strip(),
                str(signal.get("source_object_id") or "").strip(),
            )
            if not dedupe_key[0] or dedupe_key in seen:
                continue
            seen.add(dedupe_key)
            merged.append(signal)
    return merged


def warning_signal_codes(signals: list[dict[str, Any]] | None) -> list[str]:
    codes: list[str] = []
    seen: set[str] = set()
    for signal in signals or []:
        signal_code = str(signal.get("signal_code") or "").strip()
        if not signal_code or signal_code in seen:
            continue
        seen.add(signal_code)
        codes.append(signal_code)
    return codes


def derived_claim_normalization_signal_codes(
    *,
    claim_text: str,
    ownership_risk_notes: list[str],
    publishability: dict[str, Any],
) -> list[str]:
    derived: list[str] = []
    for note in ownership_risk_notes:
        if note in {"named_external_study_reference", "explicit_citation_reference"}:
            derived.extend(["external_study_summary", "ownership_uncertain"])
        elif note == "epidemiology_background_frame":
            derived.extend(["review_or_contextual_summary", "ownership_context_blocked"])
        elif note == "blood_pressure_side_topic":
            derived.append("topic_drift_risk:blood_pressure_context")
        elif note == "narrative_placeholder_fragment":
            derived.extend(["fragmentary_quote", "needs_full_statement_recall"])
    cleaned_text = str(publishability.get("cleaned_text") or "")
    if not publishability.get("publishable"):
        if publishability.get("multiple_assertions"):
            derived.append("non_atomic_claim")
        if publishability.get("continuation_noise") or publishability.get("trailing_residue"):
            derived.extend(["fragmentary_quote", "needs_full_statement_recall"])
        if cleaned_text and len(cleaned_text.split()) < 8:
            derived.append("weak_claim_integrity")
    return list(dict.fromkeys(item for item in derived if item))


def paper_profile_review_signals(
    *,
    profile: dict[str, Any],
    normalized_claim: dict[str, Any],
) -> list[dict[str, Any]]:
    profile_id = profile.get("paper_profile_id")
    claim_text = str(normalized_claim.get("claim_text") or "")
    lowered_claim = " ".join(claim_text.lower().split())
    evidence_refs = list(normalized_claim.get("l1_raw_claim_ids") or [])
    signal_codes: list[str] = []
    paper_genre = str(profile.get("paper_genre") or "")
    typing_notes = profile.get("typing_notes") or {}
    genre_evidence = [str(item or "") for item in (typing_notes.get("genre_evidence") or [])]
    if paper_genre == "clinical_discussion":
        signal_codes.append("review_article_context")
    if any(
        marker in evidence
        for evidence in genre_evidence
        for marker in (
            "title:commentary",
            "title:perspective",
            "title:review article",
            "title:moving practice toward evidence-based strategies",
            "title:we here report the results of",
            "title:recently published randomized controlled trials",
            "paper:review_like_signal",
        )
    ):
        signal_codes.append("paper_title_suggests_review_or_commentary")
    if _claim_text_looks_like_external_study_summary(lowered_claim):
        signal_codes.append("external_study_summary")
    if paper_genre == "clinical_discussion" and signal_codes:
        signal_codes.append("review_or_contextual_summary")
    return normalize_warning_signals(
        signal_codes,
        source_module="DocumentTyping",
        source_object_type="paper_profiles_document_typing",
        source_object_id=profile_id or normalized_claim.get("normalized_claim_id"),
        default_blocking_candidate=True,
        evidence_refs=evidence_refs,
    )


def _claim_text_looks_like_external_study_summary(lowered_claim: str) -> bool:
    if not lowered_claim:
        return False
    if re.search(r"\[[0-9,\-\s]+\]", lowered_claim):
        return True
    return bool(
        re.search(r"\b(?:has|have) been shown\b", lowered_claim)
        or re.search(r"\brandomi[sz]ed controlled trials?\b", lowered_claim)
        or re.search(r"\b(?:other|prior|previous|recently published) trials?\b", lowered_claim)
        or re.search(r"\baccording to\b", lowered_claim)
    )
