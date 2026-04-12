from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import uuid4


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
        normalized_claim_id = normalized["normalized_claim_id"]
        raw_claim_id = normalized["raw_claim_id"]
        profile = profile_by_paper.get(normalized["paper_id"], {})
        paper_genre = str(profile.get("paper_genre") or "clinical_research")
        claim_role = _claim_role(normalized["claim_text"], paper_genre)
        source_scope = (
            "current_paper"
            if claim_role in {"primary_finding", "recommendation"}
            else "context_only"
        )
        candidate_evidences = evidence_by_raw_claim.get(raw_claim_id, [])
        needs_recall = not candidate_evidences
        has_provenance = all(
            item.get("provenance_refs") for item in candidate_evidences
        )
        verdict = "pass" if not needs_recall else "revise"
        ready_for_final = bool(
            not needs_recall
            and has_provenance
            and source_scope == "current_paper"
            and claim_role in {"primary_finding", "recommendation"}
        )
        review_quality_flags: list[str] = []
        if not candidate_evidences:
            review_quality_flags.append("missing_evidence")
        if candidate_evidences and not has_provenance:
            review_quality_flags.append("missing_provenance")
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
        review_results.append(
            {
                "review_id": review_id,
                "run_id": run_id,
                "normalized_claim_id": normalized_claim_id,
                "verdict": verdict,
                "transformation_actions": [],
                "reject_reason": None,
                "reviewer_model": "rule_based_review_application",
                "needs_recall": needs_recall,
                "release_status": "ready_for_final"
                if ready_for_final
                else "context_only",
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
                "note_text": "rule-based review using evidence presence, provenance, claim role, and paper profile",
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
                "conflict_notes": normalized["conflict_notes"],
                "entity_refs": links_by_claim.get(normalized_claim_id, []),
                "quality_flags": list(review_quality_flags),
                "paper_genre": paper_genre,
                "claim_role": claim_role,
                "source_scope": source_scope,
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
                        "name": "claim_role_allowed",
                        "passed": claim_role in {"primary_finding", "recommendation"},
                    },
                ],
            }
        )
        for evidence in candidate_evidences:
            reviewed_evidence = {
                "reviewed_evidence_id": str(uuid4()),
                "run_id": run_id,
                "reviewed_claim_id": reviewed_claim_id,
                "original_evidence_id": evidence["evidence_id"],
                "content": evidence["content"],
                "source_type": evidence["source_type"],
                "source_id": evidence["source_id"],
                "chunk_id": evidence["chunk_id"],
                "location": f"chunk:{evidence['chunk_id']}",
                "exact_quote": evidence["exact_quote"],
                "provenance_refs": evidence["provenance_refs"],
                "stance": evidence["stance"],
                "evidence_type": evidence["evidence_type"],
                "strength": evidence["strength"],
                "paper_id": evidence["paper_id"],
                "quality_flags": list(review_quality_flags),
                "is_supplementary": False,
            }
            reviewed_evidences.append(reviewed_evidence)
            if ready_for_final:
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
        if not ready_for_final:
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


def _claim_role(claim_text: str, paper_genre: str) -> str:
    lowered = claim_text.lower()
    if paper_genre == "guideline":
        return "recommendation"
    if any(
        token in lowered
        for token in ("should", "target", "goal", "individualized", "personalized")
    ):
        return "recommendation"
    if any(token in lowered for token in ("background", "prior", "historical")):
        return "cited_background"
    return "primary_finding"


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
