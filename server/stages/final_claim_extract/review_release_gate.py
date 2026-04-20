from __future__ import annotations

from typing import Any

from server.stages.final_claim_extract.review_application_rules import (
    dedupe_list,
    normalize_signal_codes,
)
from server.stages.final_claim_extract.warning_signal_contract import (
    signal_family_for_code,
    warning_signal_codes,
)


_FAMILY_CATEGORY_MAP = {
    "ownership_scope": "ownership",
    "claim_role_release": "semantic_role",
    "evidence_traceability": "evidence_traceability",
    "content_integrity": "content_integrity",
    "merge_integrity": "merge_integrity",
    "topic_or_document_context": "relevance",
}

_CATEGORY_BLOCKING_SIGNAL_CODES = {
    "paper_profile_missing",
    "needs_recall",
    "ownership_context_blocked",
    "not_current_paper_scope",
    "not_current_paper_finding",
    "not_current_paper_primary_finding",
    "ownership_uncertain",
    "heuristic_context_scope",
    "external_study_summary",
    "possible_external_literature_summary",
    "review_or_contextual_summary",
    "intro_section_background",
    "intro_section_background_context",
    "claim_role_blocked:recommendation",
    "claim_role_blocked:cited_background",
    "not_a_primary_finding",
    "role_mismatch_with_primary_finding",
    "interpretive_practice_implication",
    "not_direct_outcome_result",
    "not_a_direct_result_statement",
    "paper_evidence_mode:abstract_only",
    "abstract_only_source",
    "claim_abstract_only",
    "provenance_needs_recall",
    "provenance_mismatch_with_excerpt",
    "cross_source_review_required",
    "cross_source_flag_present",
    "multisource_context_available",
    "boilerplate_contamination",
    "fragmentary_quote",
    "garbled_quote",
    "incomplete_statement",
    "weak_claim_integrity",
    "needs_full_statement_recall",
    "section_type_intro",
    "merge_unresolved:no_publishable_anchor",
    "merge_unresolved:heterogeneous_focus",
    "non_atomic_claim",
    "topic_drift_risk:blood_pressure_context",
    "guideline_paper",
    "guideline_recommendation",
    "derived_from_review_of_other_guidelines",
    "review_article_context",
    "paper_title_suggests_review_or_commentary",
    "current-paper_ownership_for_primary_finding_not_established",
    "ownership_is_background_synthesis",
    "external_study_design_description",
}

_ADVISORY_SIGNAL_CODES = {
    "cross_source_review_required",
    "cross_source_flag_present",
    "multisource_context_available",
}


def build_final_release_gate(
    *,
    verdict: str,
    l2_review_status: str,
    candidate: dict[str, Any],
    normalized: dict[str, Any],
    claim_role: str,
    source_scope: str,
    ownership_notes: list[str],
    ownership_blocked: bool,
    role_allowed: bool,
    evidence_mode_ready: bool,
    claim_evidence_ready: bool,
    semantic_role_ready: bool,
    topic_relevance_gate_ready: bool,
    has_evidence: bool,
    has_provenance: bool,
    has_exact_quote: bool,
    needs_recall: bool,
    blocking_authoritative_flags: list[str],
    atomicity: dict[str, Any],
    cluster_recalls_consumed: bool,
    coverage_gaps_consumed: bool,
    support_context_consumed: bool,
) -> dict[str, Any]:
    upstream_signal_codes = warning_signal_codes(candidate.get("upstream_warning_signals") or [])
    gate_quality_flags = dedupe_list(
        [
            *upstream_signal_codes,
            *list(candidate.get("candidate_flags") or []),
            *list(blocking_authoritative_flags),
            *(["needs_recall"] if needs_recall else []),
        ]
    )
    derived_signal_codes = normalize_signal_codes(
        flags=gate_quality_flags,
        notes=[],
        claim_text=str(candidate.get("normalized", {}).get("claim_text") or ""),
    )
    triggered_signal_codes = dedupe_list([*upstream_signal_codes, *derived_signal_codes])
    contextual_blocked = bool(
        {
            "ownership_context_blocked",
            "not_current_paper_scope",
            "not_current_paper_finding",
            "not_current_paper_primary_finding",
            "heuristic_context_scope",
            "external_study_summary",
            "possible_external_literature_summary",
            "review_or_contextual_summary",
            "intro_section_background",
            "intro_section_background_context",
            "current-paper_ownership_for_primary_finding_not_established",
            "ownership_is_background_synthesis",
        }
        & set(triggered_signal_codes)
    )
    role_blocked = bool(
        {
            "claim_role_blocked:recommendation",
            "claim_role_blocked:cited_background",
            "not_a_primary_finding",
            "role_mismatch_with_primary_finding",
            "interpretive_practice_implication",
            "not_direct_outcome_result",
            "not_a_direct_result_statement",
        }
        & set(triggered_signal_codes)
    )
    ownership_check_passed = (
        not ownership_blocked
        and source_scope == "current_paper"
        and not contextual_blocked
    )
    base_checks = [
        _final_gate_check(
            "l2_review_completed",
            category="review_status",
            blocking=True,
            passed=l2_review_status == "completed",
            detail={"review_status": l2_review_status},
        ),
        _final_gate_check(
            "has_evidence",
            category="evidence",
            blocking=True,
            passed=has_evidence,
            detail={"evidence_count": len(candidate.get("candidate_evidences") or [])},
        ),
        _final_gate_check(
            "provenance_available",
            category="evidence",
            blocking=True,
            passed=has_provenance,
            detail={"evidence_count": len(candidate.get("candidate_evidences") or [])},
        ),
        _final_gate_check(
            "exact_quote_available",
            category="evidence",
            blocking=True,
            passed=has_exact_quote,
            detail={"evidence_count": len(candidate.get("candidate_evidences") or [])},
        ),
        _final_gate_check(
            "source_scope_current_paper",
            category="ownership",
            blocking=True,
            passed=source_scope == "current_paper" and not contextual_blocked,
            detail={
                "source_scope": source_scope,
                "triggered_signal_codes": triggered_signal_codes,
            },
        ),
        _final_gate_check(
            "ownership_current_paper",
            category="ownership",
            blocking=True,
            passed=ownership_check_passed,
            detail={
                "ownership_notes": ownership_notes[:6],
                "triggered_signal_codes": triggered_signal_codes,
            },
        ),
        _final_gate_check(
            "claim_role_allowed",
            category="semantic_role",
            blocking=True,
            passed=role_allowed and not role_blocked,
            detail={
                "claim_role": claim_role,
                "allowed_final_claim_roles": candidate.get("allowed_final_claim_roles")
                or [],
                "triggered_signal_codes": triggered_signal_codes,
            },
        ),
        _final_gate_check(
            "paper_primary_evidence_mode_ready_for_final",
            category="evidence_mode",
            blocking=True,
            passed=evidence_mode_ready,
            detail={
                "paper_primary_evidence_mode": candidate.get(
                    "paper_primary_evidence_mode"
                ),
                "profile_present": candidate.get("profile_present"),
            },
        ),
        _final_gate_check(
            "claim_evidence_level_not_abstract_only",
            category="evidence_mode",
            blocking=True,
            passed=claim_evidence_ready,
            detail={"evidence_level": normalized.get("evidence_level")},
        ),
        _final_gate_check(
            "claim_role_is_final_semantic_role",
            category="semantic_role",
            blocking=True,
            passed=semantic_role_ready,
            detail={"claim_role": claim_role},
        ),
        _final_gate_check(
            "topic_relevance_ready",
            category="relevance",
            blocking=True,
            passed=topic_relevance_gate_ready,
            detail={"candidate_flags": candidate.get("candidate_flags") or []},
        ),
        _final_gate_check(
            "final_scope_not_contextual",
            category="ownership",
            blocking=True,
            passed=ownership_check_passed,
            detail={
                "source_scope": source_scope,
                "ownership_blocked": ownership_blocked,
                "triggered_signal_codes": triggered_signal_codes,
            },
        ),
        _final_gate_check(
            "needs_recall_false",
            category="recall",
            blocking=True,
            passed=not needs_recall,
            detail={"needs_recall": needs_recall},
        ),
        _final_gate_check(
            "claim_atomic",
            category="atomicity",
            blocking=True,
            passed=atomicity["is_atomic"],
            detail=atomicity["detail"],
        ),
        _final_gate_check(
            "split_lineage_present_when_needed",
            category="lineage",
            blocking=True,
            passed=(
                not atomicity["requires_split_lineage"]
                or atomicity["has_split_lineage"]
            ),
            detail={
                "requires_split_lineage": atomicity["requires_split_lineage"],
                "has_split_lineage": atomicity["has_split_lineage"],
            },
        ),
        _final_gate_check(
            "cluster_recalls_consumed",
            category="audit_trace",
            blocking=False,
            passed=cluster_recalls_consumed,
            detail={"recall_count": len(candidate.get("recall_rows") or [])},
        ),
        _final_gate_check(
            "coverage_gaps_consumed",
            category="audit_trace",
            blocking=False,
            passed=coverage_gaps_consumed,
            detail={"coverage_gap_count": len(candidate.get("coverage_gaps") or [])},
        ),
        _final_gate_check(
            "cross_source_flags_consumed",
            category="audit_trace",
            blocking=False,
            passed=bool(candidate.get("cross_source_context")),
            detail={
                "cross_source_flag_count": len(
                    candidate.get("cross_source_context") or []
                )
            },
        ),
        _final_gate_check(
            "fused_chunks_consumed",
            category="audit_trace",
            blocking=False,
            passed=bool(candidate.get("fused_chunk_context")),
            detail={
                "fused_chunk_count": len(candidate.get("fused_chunk_context") or [])
            },
        ),
        _final_gate_check(
            "clean_tables_or_images_available",
            category="audit_trace",
            blocking=False,
            passed=support_context_consumed,
            detail={
                "clean_tables": len(candidate.get("clean_tables") or []),
                "clean_images": len(candidate.get("clean_images") or []),
            },
        ),
    ]
    blocking_signal_codes = _blocking_signal_codes_for_checks(
        triggered_signal_codes=triggered_signal_codes,
        base_checks=base_checks,
        blocking_authoritative_flags=blocking_authoritative_flags,
    )
    checks = [
        *base_checks[:13],
        _final_gate_check(
            "authoritative_quality_flags_clear",
            category="content_integrity",
            blocking=True,
            passed=not blocking_signal_codes,
            detail={
                "blocking_authoritative_flags": blocking_authoritative_flags,
                "blocking_signal_codes": blocking_signal_codes,
                "advisory_signal_codes": [
                    code
                    for code in triggered_signal_codes
                    if code not in set(blocking_signal_codes)
                ],
            },
        ),
        *base_checks[13:],
    ]
    release_ready = bool(all(check["passed"] for check in checks if check["blocking"]))
    ready_for_final = bool(verdict in {"pass", "revise"} and release_ready)
    return {
        "release_ready": release_ready,
        "ready_for_final": ready_for_final,
        "triggered_signal_codes": triggered_signal_codes,
        "blocking_signal_codes": dedupe_list(blocking_signal_codes),
        "checks": checks,
    }


def _blocking_signal_codes_for_checks(
    *,
    triggered_signal_codes: list[str],
    base_checks: list[dict[str, Any]],
    blocking_authoritative_flags: list[str],
) -> list[str]:
    failed_categories = {
        str(check.get("category") or "")
        for check in base_checks
        if bool(check.get("blocking")) and not bool(check.get("passed"))
    }
    blocking: list[str] = []
    seen: set[str] = set()
    for code in triggered_signal_codes:
        if code in _ADVISORY_SIGNAL_CODES and not failed_categories & {
            "evidence_traceability",
            "content_integrity",
            "merge_integrity",
            "recall",
        }:
            continue
        family = signal_family_for_code(code)
        category = _FAMILY_CATEGORY_MAP.get(family)
        if category == "evidence_traceability":
            category = "evidence_traceability" if failed_categories & {
                "evidence",
                "evidence_mode",
                "recall",
            } else ""
        elif category == "content_integrity":
            category = "content_integrity" if failed_categories & {
                "content_integrity",
                "evidence",
                "recall",
            } else ""
        elif category == "merge_integrity":
            category = "merge_integrity" if failed_categories & {
                "atomicity",
                "lineage",
                "content_integrity",
            } else ""
        elif category == "semantic_role":
            category = "semantic_role" if failed_categories & {"semantic_role"} else ""
        elif category == "ownership":
            category = "ownership" if failed_categories & {"ownership"} else ""
        elif category == "relevance":
            category = "relevance" if failed_categories & {"relevance"} else ""
        if code in _CATEGORY_BLOCKING_SIGNAL_CODES and (category or code in {"paper_profile_missing", "needs_recall"}):
            if code not in seen:
                blocking.append(code)
                seen.add(code)
    for code in blocking_authoritative_flags:
        if code not in seen and code not in _ADVISORY_SIGNAL_CODES:
            blocking.append(code)
            seen.add(code)
    if "semantic_role" in failed_categories and "not_a_primary_finding" not in seen:
        blocking.append("not_a_primary_finding")
        seen.add("not_a_primary_finding")
    return sorted(blocking)


def _final_gate_check(
    name: str,
    *,
    category: str,
    blocking: bool,
    passed: bool,
    detail: Any,
) -> dict[str, Any]:
    return {
        "name": name,
        "category": category,
        "blocking": blocking,
        "passed": bool(passed),
        "detail": detail,
    }
