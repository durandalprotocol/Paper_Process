from __future__ import annotations

from collections import defaultdict
import re
from typing import Any
from uuid import uuid4

from server.stages.final_claim_extract.claim_normalization import (
    assess_claim_text_publishability,
    detect_parallel_claim_bundle,
    is_split_parent_claim,
)


def build_review_outputs(
    *,
    run_id: str,
    paper_profiles: list[dict[str, Any]],
    normalized_claims: list[dict[str, Any]],
    evidence_candidates: list[dict[str, Any]],
    entity_links: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    profile_by_paper = {row["paper_id"]: row for row in paper_profiles}
    evidence_by_raw_claim: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for evidence in evidence_candidates:
        evidence_by_raw_claim[str(evidence.get("raw_claim_id") or "")].append(evidence)
    links_by_claim: dict[str, list[str]] = defaultdict(list)
    for link in entity_links:
        links_by_claim[str(link.get("normalized_claim_id") or "")].append(
            str(link.get("registry_id") or "")
        )
    review_recalls: list[dict[str, Any]] = []
    review_results: list[dict[str, Any]] = []
    review_notes: list[dict[str, Any]] = []
    reviewed_claims: list[dict[str, Any]] = []
    reviewed_evidences: list[dict[str, Any]] = []
    final_checks: list[dict[str, Any]] = []
    context_claims: list[dict[str, Any]] = []
    context_evidences: list[dict[str, Any]] = []
    for normalized in normalized_claims:
        if is_split_parent_claim(normalized):
            continue
        normalized_claim_id = normalized["normalized_claim_id"]
        raw_claim_id = normalized["raw_claim_id"]
        profile = profile_by_paper.get(normalized["paper_id"], {})
        paper_genre = str(profile.get("paper_genre") or "clinical_research")
        allowed_final_claim_roles = list(profile.get("allowed_final_claim_roles") or [])
        paper_primary_evidence_mode = str(
            profile.get("paper_primary_evidence_mode") or "abstract_only"
        )
        claim_role = _claim_role(normalized=normalized, paper_genre=paper_genre)
        source_scope = _source_scope(
            claim_text=normalized["claim_text"],
            claim_role=claim_role,
            paper_genre=paper_genre,
        )
        atomicity = _atomicity_check(normalized)
        candidate_evidences = evidence_by_raw_claim.get(raw_claim_id, [])
        needs_recall = not candidate_evidences
        has_provenance = bool(candidate_evidences) and all(
            item.get("provenance_refs") for item in candidate_evidences
        )
        has_exact_quote = bool(candidate_evidences) and all(
            str(item.get("exact_quote") or "").strip() for item in candidate_evidences
        )
        evidence_level = str(normalized.get("evidence_level") or "abstract_only")
        provider_tier = str(normalized.get("provider_tier") or "rule_based")
        role_allowed = claim_role in set(allowed_final_claim_roles)
        evidence_mode_ready = paper_primary_evidence_mode == "structured_full_text"
        claim_evidence_ready = evidence_level in {
            "quoted_result",
            "structured_full_text",
        }
        heuristic_only = provider_tier == "rule_based"
        semantic_role_ready = claim_role in {"primary_finding", "recommendation"}
        ready_for_final = bool(
            not needs_recall
            and has_provenance
            and has_exact_quote
            and source_scope == "current_paper"
            and role_allowed
            and evidence_mode_ready
            and claim_evidence_ready
            and semantic_role_ready
            and not heuristic_only
            and atomicity["ready_for_final"]
        )
        review_quality_flags: list[str] = []
        if not candidate_evidences:
            review_quality_flags.append("missing_evidence")
        if candidate_evidences and not has_provenance:
            review_quality_flags.append("missing_provenance")
        if candidate_evidences and not has_exact_quote:
            review_quality_flags.append("missing_exact_quote")
        if paper_primary_evidence_mode == "abstract_only":
            review_quality_flags.append("paper_abstract_only")
        elif not evidence_mode_ready:
            review_quality_flags.append(
                f"paper_evidence_mode_blocked:{paper_primary_evidence_mode}"
            )
        if evidence_level == "abstract_only":
            review_quality_flags.append("claim_abstract_only")
        if heuristic_only:
            review_quality_flags.append("rule_based_candidate")
        if not semantic_role_ready:
            review_quality_flags.append(f"context_claim_role:{claim_role}")
        if source_scope != "current_paper":
            review_quality_flags.append("not_current_paper_scope")
        if not role_allowed:
            review_quality_flags.append(f"claim_role_blocked:{claim_role}")
        if not atomicity["is_atomic"]:
            review_quality_flags.append("non_atomic_claim")
        if atomicity["requires_split_lineage"] and not atomicity["has_split_lineage"]:
            review_quality_flags.append("missing_split_lineage")
        preserve_as_context = source_scope != "current_paper"
        verdict = "pass" if not needs_recall and atomicity["is_atomic"] else "revise"
        if ready_for_final:
            release_status = "ready_for_final"
        elif preserve_as_context:
            release_status = "context_only"
        else:
            release_status = "blocked_not_ready_for_final"
        reviewed_claim_id = str(uuid4())
        review_id = str(uuid4())
        review_recalls.append(
            {
                "review_recall_id": str(uuid4()),
                "run_id": run_id,
                "normalized_claim_id": normalized_claim_id,
                "source_type": "heuristic_review",
                "source_id": raw_claim_id,
                "score": 0.7 if candidate_evidences else 0.3,
                "content_snapshot": normalized["claim_text"],
            }
        )
        transformation_actions = _transformation_actions(normalized)
        review_results.append(
            {
                "review_id": review_id,
                "run_id": run_id,
                "normalized_claim_id": normalized_claim_id,
                "verdict": verdict,
                "transformation_actions": transformation_actions,
                "reject_reason": None,
                "reviewer_model": "rule_based_review_application",
                "needs_recall": needs_recall,
                "release_status": release_status,
                "quality_flags": review_quality_flags,
            }
        )
        review_notes.append(
            {
                "note_id": str(uuid4()),
                "run_id": run_id,
                "review_id": review_id,
                "normalized_claim_id": normalized_claim_id,
                "note_type": "review_summary",
                "note_text": "rule-based review using evidence presence, provenance, claim role, paper profile, and atomicity gate",
                "evidence_refs": [item["evidence_id"] for item in candidate_evidences],
                "suggested_fix": None,
            }
        )
        reviewed_claims.append(
            {
                "reviewed_claim_id": reviewed_claim_id,
                "run_id": run_id,
                "paper_id": normalized["paper_id"],
                "normalized_claim_id": normalized_claim_id,
                "review_id": review_id,
                "claim_text": normalized["claim_text"],
                "claim_type": normalized["claim_type"],
                "direction": normalized["direction"],
                "strength": normalized["strength"],
                "sig_flag": normalized["sig_flag"],
                "evidence_level": normalized["evidence_level"],
                "study_design": normalized["study_design"],
                "exact_quote": normalized["exact_quote"],
                "drugs": normalized["drugs"],
                "outcomes": normalized["outcomes"],
                "populations": normalized["populations"],
                "source_papers": normalized["source_papers"],
                "l1_raw_claim_ids": normalized.get("l1_raw_claim_ids") or [],
                "conflict_notes": normalized["conflict_notes"],
                "entity_refs": links_by_claim.get(normalized_claim_id, []),
                "quality_flags": list(review_quality_flags),
                "paper_genre": paper_genre,
                "claim_role": claim_role,
                "source_scope": source_scope,
                "provider_tier": provider_tier,
                "merged_claim_id": normalized.get("merged_claim_id"),
            }
        )
        final_checks.append(
            {
                "final_release_check_id": str(uuid4()),
                "run_id": run_id,
                "review_id": review_id,
                "reviewed_claim_id": reviewed_claim_id,
                "paper_genre": paper_genre,
                "claim_role": claim_role,
                "source_scope": source_scope,
                "ready_for_final": ready_for_final,
                "checks": [
                    {"name": "has_evidence", "passed": bool(candidate_evidences)},
                    {
                        "name": "source_scope_current_paper",
                        "passed": source_scope == "current_paper",
                    },
                    {
                        "name": "provenance_available",
                        "passed": has_provenance,
                    },
                    {
                        "name": "exact_quote_available",
                        "passed": has_exact_quote,
                    },
                    {
                        "name": "claim_role_allowed",
                        "passed": role_allowed,
                    },
                    {
                        "name": "paper_primary_evidence_mode_ready_for_final",
                        "passed": evidence_mode_ready,
                        "detail": paper_primary_evidence_mode,
                    },
                    {
                        "name": "claim_evidence_level_not_abstract_only",
                        "passed": claim_evidence_ready,
                    },
                    {
                        "name": "claim_role_is_final_semantic_role",
                        "passed": semantic_role_ready,
                    },
                    {
                        "name": "needs_recall_false",
                        "passed": not needs_recall,
                    },
                    {
                        "name": "provider_tier_not_rule_based",
                        "passed": not heuristic_only,
                        "detail": provider_tier,
                    },
                    {
                        "name": "claim_atomic",
                        "passed": atomicity["is_atomic"],
                        "detail": atomicity["detail"],
                    },
                    {
                        "name": "split_lineage_present_when_needed",
                        "passed": (
                            not atomicity["requires_split_lineage"]
                            or atomicity["has_split_lineage"]
                        ),
                    },
                ],
            }
        )
        for evidence in candidate_evidences:
            evidence_content = (
                normalized["claim_text"]
                if transformation_actions
                else evidence["content"]
            )
            evidence_exact_quote = (
                normalized["exact_quote"]
                if transformation_actions
                else evidence["exact_quote"]
            )
            reviewed_evidence = {
                "reviewed_evidence_id": str(uuid4()),
                "run_id": run_id,
                "reviewed_claim_id": reviewed_claim_id,
                "original_evidence_id": evidence["evidence_id"],
                "content": evidence_content,
                "source_type": evidence["source_type"],
                "source_id": evidence["source_id"],
                "chunk_id": evidence["chunk_id"],
                "location": f"chunk:{evidence['chunk_id']}",
                "exact_quote": evidence_exact_quote,
                "provenance_refs": evidence["provenance_refs"],
                "stance": evidence["stance"],
                "evidence_type": evidence["evidence_type"],
                "strength": evidence["strength"],
                "paper_id": evidence["paper_id"],
                "quality_flags": list(review_quality_flags),
                "is_supplementary": False,
            }
            reviewed_evidences.append(reviewed_evidence)
            if ready_for_final or not preserve_as_context:
                continue
            context_evidences.append(
                {
                    "context_evidence_id": str(uuid4()),
                    "run_id": run_id,
                    "context_claim_id": reviewed_claim_id,
                    "content": reviewed_evidence["content"],
                    "source_type": reviewed_evidence["source_type"],
                    "source_id": reviewed_evidence["source_id"],
                    "chunk_id": reviewed_evidence["chunk_id"],
                    "location": reviewed_evidence["location"],
                    "exact_quote": reviewed_evidence["exact_quote"],
                    "provenance_refs": reviewed_evidence["provenance_refs"],
                    "stance": reviewed_evidence["stance"],
                    "paper_id": reviewed_evidence["paper_id"],
                    "quality_flags": reviewed_evidence["quality_flags"],
                }
            )
        if not ready_for_final and preserve_as_context:
            context_claims.append(
                {
                    "context_claim_id": reviewed_claim_id,
                    "run_id": run_id,
                    "paper_id": normalized["paper_id"],
                    "claim_text": normalized["claim_text"],
                    "claim_type": normalized["claim_type"],
                    "claim_role": claim_role,
                    "source_scope": source_scope,
                    "claim_family_id": _claim_family_id(normalized["claim_text"]),
                    "granularity_level": "atomic",
                    "exact_quote": normalized["exact_quote"],
                    "source_papers": normalized["source_papers"],
                    "linked_final_candidate_id": None,
                    "quality_flags": list(review_quality_flags),
                }
            )
    return {
        "review_recalls_review_application": review_recalls,
        "review_results_review_application": review_results,
        "review_notes_review_application": review_notes,
        "reviewed_claims_review_application": reviewed_claims,
        "reviewed_evidences_review_application": reviewed_evidences,
        "final_release_checks_review_application": final_checks,
        "context_claims_reference_context": context_claims,
        "context_evidences_reference_context": context_evidences,
    }


def _claim_role(*, normalized: dict[str, Any], paper_genre: str) -> str:
    claim_text = str(normalized.get("claim_text") or "")
    section_type = str(normalized.get("section_type") or "").lower()
    lowered = claim_text.lower()
    if any(
        token in lowered
        for token in (
            "previous studies",
            "earlier studies",
            "other studies",
            "historically",
            "prior trials",
            "prior evidence",
        )
    ):
        return "cited_background"
    if section_type in {"methods", "method", "materials", "protocol", "appendix"}:
        return "method_design"
    if any(
        token in lowered
        for token in (
            "we searched",
            "we did a meta-analysis",
            "methods and results",
            "trial registration",
            "current controlled trials number",
            "clinicaltrials.gov",
            "registered",
        )
    ):
        return "method_design"
    if paper_genre == "guideline":
        if any(
            token in lowered
            for token in (
                "should",
                "recommended",
                "recommend",
                "less stringent",
                "individualized",
                "personalized",
                "target of",
                "goals should",
            )
        ):
            return "recommendation"
        return "guideline_context"
    if any(
        token in lowered
        for token in (
            "guidelines recommend",
            "guideline recommends",
            "current recommendations indicate",
            "ada has advised",
            "medical societies",
            "skyler et al",
        )
    ):
        return "guideline_context"
    if any(
        token in lowered
        for token in (
            "should",
            "recommended",
            "recommend",
            "must",
            "consideration should",
            "clinicians should",
            "future research should",
            "appropriate for patients",
            "goals should",
            "targets should",
        )
    ):
        return "recommendation"
    if any(
        token in lowered
        for token in (
            "objective",
            "aim",
            "purpose",
            "to guide clinicians",
            "to provide clinicians",
            "guidance statement to",
        )
    ):
        return "objective"
    if any(token in lowered for token in ("hypothesis", "hypothesized")):
        return "hypothesis"
    if any(token in lowered for token in ("statistical analysis", "power calculation")):
        return "statistical_plan"
    if any(
        token in lowered
        for token in (
            "background",
            "prior",
            "historical",
            "previous studies",
            "earlier studies",
            "other studies",
            "guidelines recommend",
        )
    ):
        return "cited_background"
    if section_type in {"introduction", "background"}:
        return "cited_background"
    return "primary_finding"


def _source_scope(*, claim_text: str, claim_role: str, paper_genre: str) -> str:
    if claim_role in {
        "cited_background",
        "guideline_context",
        "method_design",
        "objective",
        "hypothesis",
        "statistical_plan",
    }:
        return "context_only"
    lowered = claim_text.lower()
    if _references_external_ownership(lowered):
        return "context_only"
    if paper_genre == "guideline" and claim_role != "recommendation":
        return "context_only"
    return "current_paper"


def _references_external_ownership(lowered_claim_text: str) -> bool:
    if any(
        token in lowered_claim_text
        for token in (
            "previous studies",
            "earlier studies",
            "other studies",
            "prior trials",
            "historically",
            "according to",
            "as reported by",
            "x et al",
            "et al.",
        )
    ):
        return True
    if any(
        token in lowered_claim_text
        for token in (
            "guidelines recommend",
            "the guideline recommends",
            "consensus recommends",
            "prior evidence suggests",
            "meta-analysis showed",
            "meta analysis showed",
        )
    ):
        return True
    return False


def _claim_family_id(claim_text: str) -> str:
    lowered = claim_text.lower()
    if "microvascular" in lowered:
        return "microvascular-outcomes"
    if "cardiovascular" in lowered or "macrovascular" in lowered:
        return "cardiovascular-outcomes"
    if "frailty" in lowered or "older adult" in lowered:
        return "older-adults-targets"
    if any(token in lowered for token in ("individualized", "personalized", "target")):
        return "glycemic-targets"
    return "intensive-vs-standard-control"


def _atomicity_check(normalized: dict[str, Any]) -> dict[str, Any]:
    claim_text = str(normalized.get("claim_text") or "")
    publishability = assess_claim_text_publishability(claim_text)
    sentence_boundary_count = _sentence_boundary_count(claim_text)
    citation_marker_count = claim_text.count("[") + claim_text.count(") ")
    heuristic_non_atomic = (
        (len(claim_text) > 320 and sentence_boundary_count > 1)
        or sentence_boundary_count > 2
        or citation_marker_count > 3
    )
    split_from = normalized.get("split_from")
    split_siblings = list(normalized.get("split_siblings") or [])
    has_split_lineage = bool(split_from or split_siblings)
    candidate_fragments = [publishability["cleaned_text"] or claim_text.strip()]
    bundle_detected = (
        detect_parallel_claim_bundle(claim_text)
        or publishability["multiple_assertions"]
        or heuristic_non_atomic
    )
    is_atomic = publishability["publishable"] and not bundle_detected
    requires_split_lineage = bundle_detected
    return {
        "is_atomic": is_atomic,
        "ready_for_final": is_atomic,
        "requires_split_lineage": requires_split_lineage,
        "has_split_lineage": has_split_lineage,
        "detail": {
            "candidate_fragments": candidate_fragments,
            "sentence_boundary_count": sentence_boundary_count,
            "citation_marker_count": citation_marker_count,
            "split_from": split_from,
            "split_siblings": split_siblings,
            "bundle_detected": bundle_detected,
            "publishability": publishability,
        },
    }


def _sentence_boundary_count(claim_text: str) -> int:
    text = " ".join(str(claim_text or "").split())
    if not text:
        return 0
    boundaries = [
        item for item in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text) if item.strip()
    ]
    return max(1, len(boundaries))


def _transformation_actions(normalized: dict[str, Any]) -> list[dict[str, Any]]:
    split_from = normalized.get("split_from")
    split_siblings = list(normalized.get("split_siblings") or [])
    if not split_from and not split_siblings:
        return []
    child_claim_ids = [split_from] if split_from else []
    child_claim_ids.extend(
        [normalized.get("normalized_claim_id")]
        if normalized.get("normalized_claim_id")
        else []
    )
    child_claim_ids.extend(split_siblings)
    return [
        {
            "action": "split",
            "split_from": split_from,
            "split_siblings": split_siblings,
            "child_claim_ids": [item for item in child_claim_ids if item != split_from],
        }
    ]
