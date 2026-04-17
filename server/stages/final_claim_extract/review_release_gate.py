from __future__ import annotations

from typing import Any

from server.stages.final_claim_extract.review_application_rules import (
    dedupe_list,
    normalize_signal_codes,
)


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
    gate_quality_flags = dedupe_list(
        [
            *list(candidate.get("candidate_flags") or []),
            *list(blocking_authoritative_flags),
            *(["needs_recall"] if needs_recall else []),
        ]
    )
    triggered_signal_codes = normalize_signal_codes(
        flags=gate_quality_flags,
        notes=ownership_notes,
        claim_text=str(candidate.get("normalized", {}).get("claim_text") or ""),
    )
    blocking_signal_codes = [
        signal_code
        for signal_code in triggered_signal_codes
        if signal_code in set(blocking_authoritative_flags)
        or signal_code in {"paper_profile_missing", "needs_recall"}
    ]
    checks = [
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
            passed=source_scope == "current_paper",
            detail={"source_scope": source_scope},
        ),
        _final_gate_check(
            "ownership_current_paper",
            category="ownership",
            blocking=True,
            passed=not ownership_blocked,
            detail=ownership_notes[:6],
        ),
        _final_gate_check(
            "claim_role_allowed",
            category="semantic_role",
            blocking=True,
            passed=role_allowed,
            detail={
                "claim_role": claim_role,
                "allowed_final_claim_roles": candidate.get("allowed_final_claim_roles")
                or [],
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
            passed=not ownership_blocked and source_scope == "current_paper",
            detail={
                "source_scope": source_scope,
                "ownership_blocked": ownership_blocked,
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
            "authoritative_quality_flags_clear",
            category="content_integrity",
            blocking=True,
            passed=not blocking_authoritative_flags,
            detail=blocking_authoritative_flags,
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
    release_ready = bool(
        source_scope == "current_paper"
        and role_allowed
        and evidence_mode_ready
        and claim_evidence_ready
        and semantic_role_ready
        and topic_relevance_gate_ready
        and has_provenance
        and has_exact_quote
        and not needs_recall
        and not blocking_authoritative_flags
        and atomicity["ready_for_final"]
    )
    ready_for_final = bool(
        verdict in {"pass", "revise"}
        and all(check["passed"] for check in checks if check["blocking"])
    )
    return {
        "release_ready": release_ready,
        "ready_for_final": ready_for_final,
        "triggered_signal_codes": triggered_signal_codes,
        "blocking_signal_codes": dedupe_list(blocking_signal_codes),
        "checks": checks,
    }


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
