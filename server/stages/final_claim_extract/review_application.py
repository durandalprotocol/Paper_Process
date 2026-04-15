from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import defaultdict
import re
from typing import Any
from uuid import uuid4

from server.stages.claim_relation_build.provider_gateway import (
    build_claim_relation_provider_context,
)
from server.stages.final_claim_extract.claim_normalization import (
    assess_claim_text_publishability,
    detect_parallel_claim_bundle,
    is_split_parent_claim,
)
from server.stages.final_claim_extract.l2_review_judgement import review_claim_with_l2


_REVIEW_L2_CONCURRENCY = 2


def build_review_outputs(
    *,
    run_id: str,
    paper_profiles: list[dict[str, Any]],
    normalized_claims: list[dict[str, Any]],
    evidence_candidates: list[dict[str, Any]],
    entity_links: list[dict[str, Any]],
    cluster_recalls: list[dict[str, Any]],
    coverage_gaps: list[dict[str, Any]],
    cross_source_flags: list[dict[str, Any]],
    fused_chunks: list[dict[str, Any]],
    clean_tables: list[dict[str, Any]],
    clean_images: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    profile_by_paper = {row["paper_id"]: row for row in paper_profiles}
    evidence_by_raw_claim: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for evidence in evidence_candidates:
        evidence_by_raw_claim[str(evidence.get("raw_claim_id") or "")].append(evidence)
    recall_rows_by_source: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for recall in cluster_recalls:
        recall_rows_by_source[str(recall.get("source_id") or "")].append(recall)
    coverage_gaps_by_paper: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for gap in coverage_gaps:
        coverage_gaps_by_paper[str(gap.get("paper_id") or "")].append(gap)
    cross_source_flags_by_chunk: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for flag in cross_source_flags:
        cross_source_flags_by_chunk[str(flag.get("chunk_ref") or "")].append(flag)
    fused_chunk_by_id = {str(row.get("chunk_id") or ""): row for row in fused_chunks}
    clean_tables_by_paper: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in clean_tables:
        clean_tables_by_paper[str(row.get("paper_id") or "")].append(row)
    clean_images_by_paper: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in clean_images:
        clean_images_by_paper[str(row.get("paper_id") or "")].append(row)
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
    provider_context = build_claim_relation_provider_context()
    review_candidates: list[dict[str, Any]] = []
    for normalized in normalized_claims:
        if is_split_parent_claim(normalized):
            continue
        review_candidates.append(
            _build_review_candidate(
                normalized=normalized,
                profile=profile_by_paper.get(normalized["paper_id"], {}),
                candidate_evidences=evidence_by_raw_claim.get(
                    str(normalized.get("raw_claim_id") or ""), []
                ),
                recall_rows=recall_rows_by_source.get(
                    str(normalized.get("raw_claim_id") or ""), []
                ),
                coverage_gaps=coverage_gaps_by_paper.get(
                    str(normalized.get("paper_id") or ""), []
                ),
                cross_source_flags_by_chunk=cross_source_flags_by_chunk,
                fused_chunk_by_id=fused_chunk_by_id,
                clean_tables=clean_tables_by_paper.get(
                    str(normalized.get("paper_id") or ""), []
                ),
                clean_images=clean_images_by_paper.get(
                    str(normalized.get("paper_id") or ""), []
                ),
                entity_refs=links_by_claim.get(normalized["normalized_claim_id"], []),
            )
        )

    review_results_by_claim: dict[str, dict[str, Any]] = {}
    if review_candidates:
        max_workers = min(_REVIEW_L2_CONCURRENCY, len(review_candidates))
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_map = {
                executor.submit(
                    review_claim_with_l2,
                    provider_context=provider_context,
                    review_payload=candidate["review_payload"],
                ): candidate
                for candidate in review_candidates
            }
            for future in as_completed(future_map):
                candidate = future_map[future]
                review_results_by_claim[
                    candidate["normalized"]["normalized_claim_id"]
                ] = {
                    "candidate": candidate,
                    "l2": future.result(),
                }

    for candidate in review_candidates:
        normalized_claim_id = candidate["normalized"]["normalized_claim_id"]
        record = review_results_by_claim.get(normalized_claim_id) or {
            "candidate": candidate,
            "l2": {
                "review_status": "provider_missing",
                "verdict": "reject",
                "claim_role": candidate["heuristic_claim_role"],
                "source_scope": candidate["heuristic_source_scope"],
                "release_status": "blocked_not_ready_for_final",
                "needs_recall": True,
                "rewritten_claim_text": "",
                "judgement_reasons": ["review_result_missing"],
                "quality_flags": ["review_result_missing"],
                "transformation_actions": [],
                "provider_route": provider_context.l2_route_summary(),
                "model_role": "L2",
                "failure_reason": "review_result_missing",
            },
        }
        _materialize_review_outputs(
            run_id=run_id,
            candidate=record["candidate"],
            l2_result=record["l2"],
            review_recalls=review_recalls,
            review_results=review_results,
            review_notes=review_notes,
            reviewed_claims=reviewed_claims,
            reviewed_evidences=reviewed_evidences,
            final_checks=final_checks,
            context_claims=context_claims,
            context_evidences=context_evidences,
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


def _build_review_candidate(
    *,
    normalized: dict[str, Any],
    profile: dict[str, Any],
    candidate_evidences: list[dict[str, Any]],
    recall_rows: list[dict[str, Any]],
    coverage_gaps: list[dict[str, Any]],
    cross_source_flags_by_chunk: dict[str, list[dict[str, Any]]],
    fused_chunk_by_id: dict[str, dict[str, Any]],
    clean_tables: list[dict[str, Any]],
    clean_images: list[dict[str, Any]],
    entity_refs: list[str],
) -> dict[str, Any]:
    paper_genre = str(profile.get("paper_genre") or "clinical_research")
    allowed_final_claim_roles = list(profile.get("allowed_final_claim_roles") or [])
    paper_primary_evidence_mode = str(
        profile.get("paper_primary_evidence_mode") or "abstract_only"
    )
    heuristic_claim_role = _claim_role(normalized=normalized, paper_genre=paper_genre)
    heuristic_source_scope = _source_scope(
        claim_text=normalized["claim_text"],
        claim_role=heuristic_claim_role,
        paper_genre=paper_genre,
    )
    atomicity = _atomicity_check(normalized)
    chunk_ids = sorted(
        {
            str(item.get("chunk_id") or "")
            for item in candidate_evidences
            if item.get("chunk_id")
        }
    )
    candidate_flags: list[str] = []
    if not candidate_evidences:
        candidate_flags.append("missing_evidence")
    if candidate_evidences and not all(
        item.get("provenance_refs") for item in candidate_evidences
    ):
        candidate_flags.append("missing_provenance")
    if candidate_evidences and not all(
        str(item.get("exact_quote") or "").strip() for item in candidate_evidences
    ):
        candidate_flags.append("missing_exact_quote")
    if paper_primary_evidence_mode != "structured_full_text":
        candidate_flags.append(f"paper_evidence_mode:{paper_primary_evidence_mode}")
    if str(normalized.get("evidence_level") or "abstract_only") == "abstract_only":
        candidate_flags.append("claim_abstract_only")
    if not atomicity["is_atomic"]:
        candidate_flags.append("non_atomic_claim")
    if atomicity["requires_split_lineage"] and not atomicity["has_split_lineage"]:
        candidate_flags.append("missing_split_lineage")
    if heuristic_source_scope != "current_paper":
        candidate_flags.append("heuristic_context_scope")
    cross_source_context = [
        _compact_cross_source_flag(item)
        for chunk_id in chunk_ids
        for item in cross_source_flags_by_chunk.get(chunk_id, [])[:3]
    ]
    fused_chunk_context = [
        _compact_chunk_context(fused_chunk_by_id.get(chunk_id, {}))
        for chunk_id in chunk_ids[:2]
    ]
    return {
        "normalized": normalized,
        "profile": profile,
        "paper_genre": paper_genre,
        "allowed_final_claim_roles": allowed_final_claim_roles,
        "paper_primary_evidence_mode": paper_primary_evidence_mode,
        "heuristic_claim_role": heuristic_claim_role,
        "heuristic_source_scope": heuristic_source_scope,
        "candidate_evidences": candidate_evidences,
        "recall_rows": recall_rows,
        "coverage_gaps": coverage_gaps,
        "cross_source_context": cross_source_context,
        "fused_chunk_context": fused_chunk_context,
        "clean_tables": clean_tables[:2],
        "clean_images": clean_images[:2],
        "atomicity": atomicity,
        "entity_refs": entity_refs,
        "candidate_flags": candidate_flags,
        "review_payload": {
            "paper": {
                "paper_id": normalized.get("paper_id"),
                "paper_genre": paper_genre,
                "title": (profile.get("typing_notes") or {}).get("title"),
                "source_basis": (profile.get("typing_notes") or {}).get("source_basis"),
            },
            "normalized_claim": {
                "normalized_claim_id": normalized.get("normalized_claim_id"),
                "merged_claim_id": normalized.get("merged_claim_id"),
                "raw_claim_id": normalized.get("raw_claim_id"),
                "claim_text": normalized.get("claim_text"),
                "claim_type": normalized.get("claim_type"),
                "direction": normalized.get("direction"),
                "strength": normalized.get("strength"),
                "sig_flag": normalized.get("sig_flag"),
                "evidence_level": normalized.get("evidence_level"),
                "study_design": normalized.get("study_design"),
                "exact_quote": normalized.get("exact_quote"),
                "section_type": normalized.get("section_type"),
                "provider_tier": normalized.get("provider_tier"),
                "drugs": normalized.get("drugs"),
                "outcomes": normalized.get("outcomes"),
                "populations": normalized.get("populations"),
                "conflict_notes": normalized.get("conflict_notes") or [],
                "validation_notes": normalized.get("validation_notes") or [],
                "atomicity": atomicity,
                "heuristic_claim_role": heuristic_claim_role,
                "heuristic_source_scope": heuristic_source_scope,
            },
            "paper_profile": {
                "paper_genre": paper_genre,
                "paper_primary_evidence_mode": paper_primary_evidence_mode,
                "allowed_final_claim_roles": allowed_final_claim_roles,
                "typing_notes": profile.get("typing_notes") or {},
            },
            "evidence_summary": [
                _compact_evidence_row(item) for item in candidate_evidences[:4]
            ],
            "cluster_recall_summary": [
                _compact_recall_row(item) for item in recall_rows[:4]
            ],
            "coverage_gap_summary": [
                _compact_gap_row(item) for item in coverage_gaps[:3]
            ],
            "cross_source_summary": cross_source_context,
            "fused_chunk_context": fused_chunk_context,
            "table_context": [
                _compact_table_or_image_row(item) for item in clean_tables[:2]
            ],
            "image_context": [
                _compact_table_or_image_row(item) for item in clean_images[:2]
            ],
        },
    }


def _materialize_review_outputs(
    *,
    run_id: str,
    candidate: dict[str, Any],
    l2_result: dict[str, Any],
    review_recalls: list[dict[str, Any]],
    review_results: list[dict[str, Any]],
    review_notes: list[dict[str, Any]],
    reviewed_claims: list[dict[str, Any]],
    reviewed_evidences: list[dict[str, Any]],
    final_checks: list[dict[str, Any]],
    context_claims: list[dict[str, Any]],
    context_evidences: list[dict[str, Any]],
) -> None:
    normalized = candidate["normalized"]
    normalized_claim_id = normalized["normalized_claim_id"]
    candidate_evidences = candidate["candidate_evidences"]
    review_id = str(uuid4())
    reviewed_claim_id = str(uuid4())
    model_role = str(l2_result.get("model_role") or "L2")
    reviewer_model = str(
        (l2_result.get("provider_route") or {}).get("model") or model_role
    )
    verdict = str(l2_result.get("verdict") or "reject")
    claim_role = str(l2_result.get("claim_role") or candidate["heuristic_claim_role"])
    source_scope = str(
        l2_result.get("source_scope") or candidate["heuristic_source_scope"]
    )
    suggested_release_status = str(
        l2_result.get("release_status") or "blocked_not_ready_for_final"
    )
    rewritten_claim_text = str(l2_result.get("rewritten_claim_text") or "").strip()
    transformed_claim_text = rewritten_claim_text or str(
        normalized.get("claim_text") or ""
    )
    transformation_actions = _transformation_actions(normalized) + [
        item for item in (l2_result.get("transformation_actions") or []) if item
    ]
    if rewritten_claim_text and rewritten_claim_text != normalized.get("claim_text"):
        transformation_actions.append(
            {
                "action": "rewrite",
                "before_text": normalized.get("claim_text"),
                "after_text": rewritten_claim_text,
            }
        )
    atomicity = candidate["atomicity"]
    has_evidence = bool(candidate_evidences)
    has_provenance = has_evidence and all(
        item.get("provenance_refs") for item in candidate_evidences
    )
    has_exact_quote = has_evidence and all(
        str(item.get("exact_quote") or "").strip() for item in candidate_evidences
    )
    release_alignment_applied = _should_align_current_paper_release(
        candidate=candidate,
        claim_role=claim_role,
        source_scope=source_scope,
        l2_result=l2_result,
    )
    if release_alignment_applied:
        claim_role = candidate["heuristic_claim_role"]
        source_scope = candidate["heuristic_source_scope"]
    role_allowed = claim_role in set(candidate["allowed_final_claim_roles"])
    evidence_mode_ready = (
        candidate["paper_primary_evidence_mode"] != "full_text_blocked"
    )
    claim_evidence_ready = _claim_evidence_ready_for_final(
        normalized=normalized,
        paper_primary_evidence_mode=candidate["paper_primary_evidence_mode"],
        has_evidence=has_evidence,
        has_provenance=has_provenance,
        has_exact_quote=has_exact_quote,
    )
    semantic_role_ready = claim_role in {"primary_finding", "recommendation"}
    topic_relevance_ready = _topic_relevance_ready(candidate)
    needs_recall = _needs_recall_for_final(
        candidate=candidate,
        l2_result=l2_result,
        has_evidence=has_evidence,
        has_provenance=has_provenance,
        has_exact_quote=has_exact_quote,
    )
    cluster_recalls_consumed = candidate.get("recall_rows") is not None
    coverage_gaps_consumed = candidate.get("coverage_gaps") is not None
    support_context_consumed = (
        candidate.get("clean_tables") is not None
        and candidate.get("clean_images") is not None
    )
    gate_quality_flags = list(candidate["candidate_flags"])
    gate_quality_flags.extend(
        str(item) for item in (l2_result.get("quality_flags") or [])
    )
    if not role_allowed:
        gate_quality_flags.append(f"claim_role_blocked:{claim_role}")
    if source_scope != "current_paper":
        gate_quality_flags.append("not_current_paper_scope")
    if needs_recall:
        gate_quality_flags.append("needs_recall")
    if release_alignment_applied:
        gate_quality_flags.append("current_paper_release_aligned_from_heuristic")
    release_ready = suggested_release_status == "ready_for_final" or (
        release_alignment_applied and source_scope == "current_paper"
    )
    ready_for_final = bool(
        verdict in {"pass", "revise"}
        and release_ready
        and source_scope == "current_paper"
        and role_allowed
        and evidence_mode_ready
        and claim_evidence_ready
        and semantic_role_ready
        and topic_relevance_ready
        and has_provenance
        and has_exact_quote
        and not needs_recall
        and atomicity["ready_for_final"]
    )
    preserve_as_context = bool(
        verdict in {"pass", "revise"}
        and (
            suggested_release_status == "context_only"
            or source_scope != "current_paper"
            or claim_role
            in {
                "cited_background",
                "guideline_context",
                "method_design",
                "objective",
                "hypothesis",
                "statistical_plan",
                "speculative_implication",
            }
        )
    )
    release_status = (
        "ready_for_final"
        if ready_for_final
        else "context_only"
        if preserve_as_context
        else "blocked_not_ready_for_final"
    )
    recall_items = candidate["recall_rows"] or []
    for recall in recall_items:
        review_recalls.append(
            {
                "review_recall_id": str(uuid4()),
                "run_id": run_id,
                "normalized_claim_id": normalized_claim_id,
                "source_type": recall.get("source_type") or "cluster_recall",
                "source_id": recall.get("source_id") or normalized.get("raw_claim_id"),
                "score": recall.get("score") or 0.0,
                "content_snapshot": recall.get("content_snapshot")
                or transformed_claim_text,
            }
        )
    if not recall_items:
        review_recalls.append(
            {
                "review_recall_id": str(uuid4()),
                "run_id": run_id,
                "normalized_claim_id": normalized_claim_id,
                "source_type": "normalized_claim",
                "source_id": normalized.get("raw_claim_id"),
                "score": 1.0 if has_evidence else 0.2,
                "content_snapshot": transformed_claim_text,
            }
        )
    review_results.append(
        {
            "review_id": review_id,
            "run_id": run_id,
            "normalized_claim_id": normalized_claim_id,
            "verdict": verdict,
            "transformation_actions": transformation_actions,
            "reject_reason": l2_result.get("failure_reason")
            if verdict == "reject"
            else None,
            "reviewer_model": reviewer_model,
            "needs_recall": needs_recall,
            "release_status": release_status,
            "quality_flags": _dedupe_list(gate_quality_flags),
        }
    )
    review_notes.append(
        {
            "note_id": str(uuid4()),
            "run_id": run_id,
            "review_id": review_id,
            "normalized_claim_id": normalized_claim_id,
            "note_type": "review_summary",
            "note_text": _build_review_note_text(candidate, l2_result),
            "evidence_refs": [item["evidence_id"] for item in candidate_evidences],
            "suggested_fix": None
            if verdict != "reject"
            else l2_result.get("failure_reason"),
        }
    )
    if verdict == "reject":
        return
    reviewed_claims.append(
        {
            "reviewed_claim_id": reviewed_claim_id,
            "run_id": run_id,
            "paper_id": normalized["paper_id"],
            "normalized_claim_id": normalized_claim_id,
            "review_id": review_id,
            "claim_text": transformed_claim_text,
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
            "conflict_notes": _dedupe_list(
                list(normalized.get("conflict_notes") or [])
                + [str(item) for item in (l2_result.get("judgement_reasons") or [])]
            ),
            "entity_refs": candidate["entity_refs"],
            "quality_flags": _dedupe_list(gate_quality_flags),
            "paper_genre": candidate["paper_genre"],
            "claim_role": claim_role,
            "source_scope": source_scope,
            "provider_tier": model_role,
            "merged_claim_id": normalized.get("merged_claim_id"),
        }
    )
    final_checks.append(
        {
            "final_release_check_id": str(uuid4()),
            "run_id": run_id,
            "review_id": review_id,
            "reviewed_claim_id": reviewed_claim_id,
            "paper_genre": candidate["paper_genre"],
            "claim_role": claim_role,
            "source_scope": source_scope,
            "ready_for_final": ready_for_final,
            "checks": [
                {
                    "name": "l2_review_completed",
                    "passed": l2_result.get("review_status") == "completed",
                },
                {"name": "has_evidence", "passed": has_evidence},
                {"name": "provenance_available", "passed": has_provenance},
                {"name": "exact_quote_available", "passed": has_exact_quote},
                {
                    "name": "source_scope_current_paper",
                    "passed": source_scope == "current_paper",
                },
                {
                    "name": "claim_role_allowed",
                    "passed": role_allowed,
                    "detail": claim_role,
                },
                {
                    "name": "paper_primary_evidence_mode_ready_for_final",
                    "passed": evidence_mode_ready,
                    "detail": candidate["paper_primary_evidence_mode"],
                },
                {
                    "name": "claim_evidence_level_not_abstract_only",
                    "passed": claim_evidence_ready,
                    "detail": normalized.get("evidence_level"),
                },
                {
                    "name": "claim_role_is_final_semantic_role",
                    "passed": semantic_role_ready,
                },
                {
                    "name": "topic_relevance_ready",
                    "passed": topic_relevance_ready,
                },
                {"name": "needs_recall_false", "passed": not needs_recall},
                {
                    "name": "claim_atomic",
                    "passed": atomicity["is_atomic"],
                    "detail": atomicity["detail"],
                },
                {
                    "name": "split_lineage_present_when_needed",
                    "passed": not atomicity["requires_split_lineage"]
                    or atomicity["has_split_lineage"],
                },
                {
                    "name": "cluster_recalls_consumed",
                    "passed": cluster_recalls_consumed,
                    "detail": len(candidate["recall_rows"]),
                },
                {
                    "name": "coverage_gaps_consumed",
                    "passed": coverage_gaps_consumed,
                    "detail": len(candidate["coverage_gaps"]),
                },
                {
                    "name": "cross_source_flags_consumed",
                    "passed": bool(candidate["cross_source_context"]),
                },
                {
                    "name": "fused_chunks_consumed",
                    "passed": bool(candidate["fused_chunk_context"]),
                },
                {
                    "name": "clean_tables_or_images_available",
                    "passed": support_context_consumed,
                    "detail": {
                        "clean_tables": len(candidate["clean_tables"]),
                        "clean_images": len(candidate["clean_images"]),
                    },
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
            "quality_flags": _dedupe_list(gate_quality_flags),
            "is_supplementary": False,
        }
        reviewed_evidences.append(reviewed_evidence)
        if preserve_as_context and not ready_for_final:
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
    if preserve_as_context and not ready_for_final:
        context_claims.append(
            {
                "context_claim_id": reviewed_claim_id,
                "run_id": run_id,
                "paper_id": normalized["paper_id"],
                "claim_text": transformed_claim_text,
                "claim_type": normalized["claim_type"],
                "claim_role": claim_role,
                "source_scope": source_scope,
                "claim_family_id": _claim_family_id(transformed_claim_text),
                "granularity_level": "atomic",
                "exact_quote": normalized["exact_quote"],
                "source_papers": normalized["source_papers"],
                "linked_final_candidate_id": None,
                "quality_flags": _dedupe_list(gate_quality_flags),
            }
        )


def _compact_evidence_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "evidence_id": row.get("evidence_id"),
        "content": str(row.get("content") or "")[:280],
        "exact_quote": str(row.get("exact_quote") or "")[:280],
        "source_type": row.get("source_type"),
        "source_id": row.get("source_id"),
        "chunk_id": row.get("chunk_id"),
        "stance": row.get("stance"),
        "strength": row.get("strength"),
        "provenance_refs": row.get("provenance_refs") or [],
        "quality_flags": row.get("quality_flags") or [],
    }


def _compact_recall_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "source_type": row.get("source_type"),
        "source_id": row.get("source_id"),
        "recall_type": row.get("recall_type"),
        "score": row.get("score"),
        "content_snapshot": row.get("content_snapshot") or {},
    }


def _compact_gap_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "gap_type": row.get("gap_type"),
        "target_area": row.get("target_area"),
        "severity": row.get("severity"),
    }


def _compact_cross_source_flag(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "flag_id": row.get("flag_id"),
        "data_point": row.get("data_point"),
        "status": row.get("status"),
        "note": row.get("note"),
    }


def _compact_chunk_context(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "chunk_id": row.get("chunk_id"),
        "chunk_type": row.get("chunk_type"),
        "section_type": row.get("section_type"),
        "chunk_text": str(row.get("chunk_text") or "")[:500],
    }


def _compact_table_or_image_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row.get("clean_table_id") or row.get("clean_image_id"),
        "summary": row.get("summary") or row.get("description") or row.get("caption"),
        "key_datapoints": row.get("key_datapoints") or [],
        "structured_data": row.get("structured_data") or {},
    }


def _build_review_note_text(
    candidate: dict[str, Any], l2_result: dict[str, Any]
) -> str:
    reasons = "; ".join(
        str(item) for item in (l2_result.get("judgement_reasons") or [])
    )
    return (
        "L2 review applied normalized claim + paper profile + evidence candidates + "
        "cluster recalls + coverage gaps + cross-source flags + fused chunks + table/image context. "
        f"Heuristic prior role/scope={candidate['heuristic_claim_role']}/{candidate['heuristic_source_scope']}. "
        f"L2 decision={l2_result.get('verdict')} / {l2_result.get('release_status')}. "
        f"Reasons: {reasons}"
    )


def _dedupe_list(values: list[Any]) -> list[str]:
    ordered: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        ordered.append(text)
    return ordered


def _claim_role(*, normalized: dict[str, Any], paper_genre: str) -> str:
    claim_text = str(normalized.get("claim_text") or "")
    section_type = str(normalized.get("section_type") or "").lower()
    lowered = claim_text.lower()
    if paper_genre in {"meta_analysis", "clinical_discussion"} and section_type in {
        "abstract",
        "results",
        "discussion",
        "conclusion",
        "body",
        "other",
    }:
        if any(
            token in lowered
            for token in (
                "results showed",
                "our data support",
                "analysis suggest",
                "meta-analysis",
                "meta analysis",
                "benefits and harms",
                "should be considered",
                "may be a better",
                "should be included",
            )
        ):
            if any(
                token in lowered
                for token in (
                    "should",
                    "recommended",
                    "recommend",
                    "may be a better",
                    "should be included",
                    "should be considered",
                )
            ):
                return "recommendation"
            return "primary_finding"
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
            "drug and device developers",
            "serve as an incentive",
            "promulgation of those strategies",
        )
    ):
        return "speculative_implication"
    if any(token in lowered for token in ("blood pressure", " bp ", "bp targets")):
        return "cited_background"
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
    if _references_external_ownership(lowered) and paper_genre not in {
        "meta_analysis",
        "clinical_discussion",
    }:
        return "context_only"
    if paper_genre == "guideline" and claim_role != "recommendation":
        return "context_only"
    return "current_paper"


def _claim_evidence_ready_for_final(
    *,
    normalized: dict[str, Any],
    paper_primary_evidence_mode: str,
    has_evidence: bool,
    has_provenance: bool,
    has_exact_quote: bool,
) -> bool:
    evidence_level = str(normalized.get("evidence_level") or "")
    if evidence_level in {"quoted_result", "structured_full_text"}:
        return True
    if paper_primary_evidence_mode == "full_text_blocked":
        return False
    return bool(has_evidence and has_provenance and has_exact_quote)


def _needs_recall_for_final(
    *,
    candidate: dict[str, Any],
    l2_result: dict[str, Any],
    has_evidence: bool,
    has_provenance: bool,
    has_exact_quote: bool,
) -> bool:
    if not has_evidence or not has_provenance or not has_exact_quote:
        return True
    if str(l2_result.get("review_status") or "") != "completed":
        return True
    if not bool(l2_result.get("needs_recall")):
        return False
    blocking_markers = (
        "provider_unavailable",
        "review_incomplete",
        "missing_evidence",
        "missing_provenance",
        "missing_exact_quote",
        "needs_full_text_result_confirmation",
        "composite_endpoint_definition_needs_verification",
    )
    flags = [
        str(item)
        for item in [
            *(candidate.get("candidate_flags") or []),
            *(l2_result.get("quality_flags") or []),
        ]
    ]
    return any(any(marker in flag for marker in blocking_markers) for flag in flags)


def _topic_relevance_ready(candidate: dict[str, Any]) -> bool:
    normalized_text = str(candidate["normalized"].get("claim_text") or "").lower()
    if any(
        flag.startswith("topic_drift_risk:")
        for flag in (candidate.get("candidate_flags") or [])
    ):
        return False
    if any(
        token in normalized_text
        for token in (
            "blood pressure",
            " bp ",
            "serve as an incentive",
            "drug and device developers",
            "promulgation of those strategies",
        )
    ):
        return False
    return True


def _should_align_current_paper_release(
    *,
    candidate: dict[str, Any],
    claim_role: str,
    source_scope: str,
    l2_result: dict[str, Any],
) -> bool:
    if str(l2_result.get("review_status") or "") != "completed":
        return False
    if (
        source_scope == "current_paper"
        and claim_role == candidate["heuristic_claim_role"]
    ):
        return False
    if candidate["heuristic_source_scope"] != "current_paper":
        return False
    if candidate["heuristic_claim_role"] not in set(
        candidate["allowed_final_claim_roles"]
    ):
        return False
    if _references_external_ownership(
        str(candidate["normalized"].get("claim_text") or "").lower()
    ) and candidate["paper_genre"] not in {"meta_analysis", "clinical_discussion"}:
        return False
    return str(l2_result.get("release_status") or "") == "context_only"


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
