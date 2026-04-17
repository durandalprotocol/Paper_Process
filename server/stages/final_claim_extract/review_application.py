from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import defaultdict
from typing import Any

from server.core.stable_ids import stable_uuid
from server.stages.claim_relation_build.provider_gateway import (
    build_claim_relation_provider_context,
)
from server.stages.final_claim_extract.claim_normalization import is_split_parent_claim
from server.stages.final_claim_extract.claim_semantics import generic_claim_family_id
from server.stages.final_claim_extract.l2_review_judgement import review_claim_with_l2
from server.stages.final_claim_extract.review_contract import canonical_review_decision
from server.stages.final_claim_extract.review_application_rules import (
    atomicity_check,
    claim_evidence_ready_for_final,
    claim_role,
    compact_chunk_context,
    compact_cross_source_flag,
    compact_evidence_row,
    compact_gap_row,
    compact_recall_row,
    compact_table_or_image_row,
    context_preservable_only,
    dedupe_list,
    blocking_final_quality_flags,
    has_contextual_ownership_signals,
    needs_recall_for_final,
    references_external_ownership,
    source_scope,
    topic_relevance_ready,
    transformation_actions as build_transformation_actions,
)


_REVIEW_L2_CONCURRENCY = 1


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
    normalized_claims = sorted(normalized_claims, key=_normalized_claim_sort_key)
    evidence_candidates = sorted(evidence_candidates, key=_evidence_sort_key)
    entity_links = sorted(entity_links, key=_entity_link_sort_key)
    cluster_recalls = sorted(cluster_recalls, key=_recall_sort_key)
    coverage_gaps = sorted(coverage_gaps, key=_coverage_gap_sort_key)
    cross_source_flags = sorted(cross_source_flags, key=_cross_source_flag_sort_key)
    fused_chunks = sorted(fused_chunks, key=_fused_chunk_sort_key)
    clean_tables = sorted(clean_tables, key=_support_asset_sort_key)
    clean_images = sorted(clean_images, key=_support_asset_sort_key)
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
    heuristic_claim_role = claim_role(normalized=normalized, paper_genre=paper_genre)
    heuristic_source_scope = source_scope(
        claim_text=normalized["claim_text"],
        claim_role=heuristic_claim_role,
        paper_genre=paper_genre,
    )
    atomicity = atomicity_check(normalized)
    candidate_evidences = sorted(candidate_evidences, key=_evidence_sort_key)
    recall_rows = sorted(recall_rows, key=_recall_sort_key)
    coverage_gaps = sorted(coverage_gaps, key=_coverage_gap_sort_key)
    clean_tables = sorted(clean_tables, key=_support_asset_sort_key)
    clean_images = sorted(clean_images, key=_support_asset_sort_key)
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
        compact_cross_source_flag(item)
        for chunk_id in chunk_ids
        for item in cross_source_flags_by_chunk.get(chunk_id, [])[:3]
    ]
    fused_chunk_context = [
        compact_chunk_context(fused_chunk_by_id.get(chunk_id, {}))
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
                compact_evidence_row(item) for item in candidate_evidences[:4]
            ],
            "cluster_recall_summary": [
                compact_recall_row(item) for item in recall_rows[:4]
            ],
            "coverage_gap_summary": [
                compact_gap_row(item) for item in coverage_gaps[:3]
            ],
            "cross_source_summary": cross_source_context,
            "fused_chunk_context": fused_chunk_context,
            "table_context": [
                compact_table_or_image_row(item) for item in clean_tables[:2]
            ],
            "image_context": [
                compact_table_or_image_row(item) for item in clean_images[:2]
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
    model_role = str(l2_result.get("model_role") or "L2")
    reviewer_model = str(
        (l2_result.get("provider_route") or {}).get("model") or model_role
    )
    canonical_review = canonical_review_decision(
        candidate=candidate, l2_result=l2_result
    )
    verdict = str(canonical_review["verdict"] or "reject")
    claim_role = str(
        canonical_review["claim_role"] or candidate["heuristic_claim_role"]
    )
    source_scope = str(
        canonical_review["source_scope"] or candidate["heuristic_source_scope"]
    )
    transformed_claim_text = str(
        canonical_review["claim_text"] or normalized.get("claim_text") or ""
    )
    suggested_release_status = str(
        l2_result.get("release_status") or "blocked_not_ready_for_final"
    )
    rewritten_claim_text = ""
    transformation_actions = build_transformation_actions(normalized) + [
        item for item in (l2_result.get("transformation_actions") or []) if item
    ]
    if canonical_review.get("rewrite_suppressed"):
        transformation_actions.append(
            {
                "action": "rewrite_suppressed_for_rerun_stability",
                "before_text": normalized.get("claim_text"),
                "after_text": str(l2_result.get("rewritten_claim_text") or "").strip(),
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
    ownership_notes = [
        *list(normalized.get("conflict_notes") or []),
        *list(normalized.get("validation_notes") or []),
        *[str(item) for item in (l2_result.get("judgement_reasons") or [])],
        *[str(item) for item in (l2_result.get("quality_flags") or [])],
        *[str(item) for item in (candidate.get("candidate_flags") or [])],
    ]
    ownership_blocked = has_contextual_ownership_signals(
        claim_text=transformed_claim_text,
        claim_role=claim_role,
        notes=ownership_notes,
    ) or not topic_relevance_ready(candidate)
    if ownership_blocked:
        source_scope = "context_only"
    reviewed_claim_id = stable_uuid(
        "reviewed_claim",
        normalized_claim_id,
        transformed_claim_text,
        claim_role,
        source_scope,
    )
    review_id = stable_uuid("review", reviewed_claim_id)
    role_allowed = claim_role in set(candidate["allowed_final_claim_roles"])
    evidence_mode_ready = (
        candidate["paper_primary_evidence_mode"] != "full_text_blocked"
    )
    claim_evidence_ready = claim_evidence_ready_for_final(
        normalized=normalized,
        paper_primary_evidence_mode=candidate["paper_primary_evidence_mode"],
        has_evidence=has_evidence,
        has_provenance=has_provenance,
        has_exact_quote=has_exact_quote,
    )
    semantic_role_ready = claim_role in {"primary_finding", "recommendation"}
    topic_relevance_gate_ready = topic_relevance_ready(candidate)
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
    if ownership_blocked:
        gate_quality_flags.append("ownership_context_blocked")
    if not role_allowed:
        gate_quality_flags.append(f"claim_role_blocked:{claim_role}")
    if source_scope != "current_paper":
        gate_quality_flags.append("not_current_paper_scope")
    blocking_authoritative_flags = blocking_final_quality_flags(
        flags=gate_quality_flags,
        claim_text=transformed_claim_text,
    )
    needs_recall = needs_recall_for_final(
        candidate=candidate,
        l2_result=l2_result,
        has_evidence=has_evidence,
        has_provenance=has_provenance,
        has_exact_quote=has_exact_quote,
        blocking_quality_flags=blocking_authoritative_flags,
    )
    if needs_recall:
        gate_quality_flags.append("needs_recall")
    gate_quality_flags.extend(blocking_authoritative_flags)
    gate_quality_flags = dedupe_list(gate_quality_flags)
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
        and release_ready
        and not ownership_blocked
        and source_scope == "current_paper"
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
    preserve_as_context = bool(
        verdict in {"pass", "revise"}
        and (
            source_scope != "current_paper"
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
            or context_preservable_only(
                flags=gate_quality_flags,
                claim_text=transformed_claim_text,
            )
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
                "review_recall_id": stable_uuid(
                    "review_recall",
                    normalized_claim_id,
                    recall.get("source_type") or "cluster_recall",
                    recall.get("source_id") or normalized.get("raw_claim_id"),
                ),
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
                "review_recall_id": stable_uuid(
                    "review_recall",
                    normalized_claim_id,
                    "normalized_claim",
                    normalized.get("raw_claim_id"),
                ),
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
            "quality_flags": dedupe_list(gate_quality_flags),
        }
    )
    review_notes.append(
        {
            "note_id": stable_uuid("review_note", review_id, "summary"),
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
            "conflict_notes": dedupe_list(
                list(normalized.get("conflict_notes") or [])
                + [str(item) for item in (l2_result.get("judgement_reasons") or [])]
            ),
            "entity_refs": candidate["entity_refs"],
            "quality_flags": dedupe_list(gate_quality_flags),
            "paper_genre": candidate["paper_genre"],
            "claim_role": claim_role,
            "source_scope": source_scope,
            "provider_tier": model_role,
            "merged_claim_id": normalized.get("merged_claim_id"),
        }
    )
    final_checks.append(
        {
            "final_release_check_id": stable_uuid(
                "final_release_check", reviewed_claim_id
            ),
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
                    "name": "ownership_current_paper",
                    "passed": not ownership_blocked,
                    "detail": ownership_notes[:6],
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
                    "passed": topic_relevance_gate_ready,
                },
                {
                    "name": "final_scope_not_contextual",
                    "passed": not ownership_blocked and source_scope == "current_paper",
                },
                {"name": "needs_recall_false", "passed": not needs_recall},
                {
                    "name": "authoritative_quality_flags_clear",
                    "passed": not blocking_authoritative_flags,
                    "detail": blocking_authoritative_flags,
                },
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
            "reviewed_evidence_id": stable_uuid(
                "reviewed_evidence",
                reviewed_claim_id,
                evidence["evidence_id"],
            ),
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
            "quality_flags": dedupe_list(gate_quality_flags),
            "is_supplementary": False,
        }
        reviewed_evidences.append(reviewed_evidence)
        if preserve_as_context and not ready_for_final:
            context_evidences.append(
                {
                    "context_evidence_id": stable_uuid(
                        "context_evidence",
                        reviewed_claim_id,
                        evidence["evidence_id"],
                    ),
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
                "claim_family_id": generic_claim_family_id(
                    claim_text=transformed_claim_text,
                    claim_role=claim_role,
                    outcomes=normalized.get("outcomes") or [],
                    drugs=normalized.get("drugs") or [],
                    populations=normalized.get("populations") or [],
                ),
                "granularity_level": "atomic",
                "exact_quote": normalized["exact_quote"],
                "source_papers": normalized["source_papers"],
                "linked_final_candidate_id": None,
                "quality_flags": dedupe_list(gate_quality_flags),
            }
        )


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


def _normalized_claim_sort_key(row: dict[str, Any]) -> tuple[str, ...]:
    return (
        str(row.get("paper_id") or ""),
        str(row.get("normalized_claim_id") or ""),
        " ".join(str(row.get("claim_text") or "").lower().split()),
    )


def _evidence_sort_key(row: dict[str, Any]) -> tuple[str, ...]:
    return (
        str(row.get("raw_claim_id") or ""),
        str(row.get("chunk_id") or ""),
        str(row.get("source_type") or ""),
        str(row.get("source_id") or ""),
        " ".join(str(row.get("content") or "").lower().split()),
    )


def _entity_link_sort_key(row: dict[str, Any]) -> tuple[str, ...]:
    return (
        str(row.get("normalized_claim_id") or ""),
        str(row.get("registry_id") or ""),
    )


def _recall_sort_key(row: dict[str, Any]) -> tuple[str, ...]:
    return (
        str(row.get("source_id") or ""),
        str(row.get("source_type") or ""),
        str(row.get("recall_type") or ""),
        f"{-float(row.get('score') or 0.0):.6f}",
    )


def _coverage_gap_sort_key(row: dict[str, Any]) -> tuple[str, ...]:
    return (
        str(row.get("paper_id") or ""),
        str(row.get("gap_type") or ""),
        str(row.get("target_area") or ""),
        str(row.get("severity") or ""),
    )


def _cross_source_flag_sort_key(row: dict[str, Any]) -> tuple[str, ...]:
    return (
        str(row.get("chunk_ref") or ""),
        str(row.get("data_point") or ""),
        str(row.get("status") or ""),
        str(row.get("flag_id") or ""),
    )


def _fused_chunk_sort_key(row: dict[str, Any]) -> tuple[str, ...]:
    return (
        str(row.get("paper_id") or ""),
        f"{int(row.get('chunk_order') or 0):08d}",
        str(row.get("chunk_id") or ""),
    )


def _support_asset_sort_key(row: dict[str, Any]) -> tuple[str, ...]:
    return (
        str(row.get("paper_id") or ""),
        str(
            row.get("clean_table_id")
            or row.get("clean_image_id")
            or row.get("canonical_table_bundle_id")
            or row.get("canonical_image_bundle_id")
            or ""
        ),
    )
