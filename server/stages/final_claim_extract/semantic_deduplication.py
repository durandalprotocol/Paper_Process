from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

from server.core.stable_ids import stable_uuid
from server.stages.final_claim_extract.review_application_rules import (
    has_blocking_authoritative_quality_flags,
    has_contextual_ownership_signals,
)
from server.stages.final_claim_extract.claim_semantics import generic_claim_family_id


def build_semantic_deduplication_outputs(
    *,
    run_id: str,
    reviewed_claims: list[dict[str, Any]],
    reviewed_evidences: list[dict[str, Any]],
    final_release_checks: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    reviewed_claims = sorted(reviewed_claims, key=_reviewed_claim_sort_key)
    reviewed_evidences = sorted(reviewed_evidences, key=_reviewed_evidence_sort_key)
    final_release_checks = sorted(final_release_checks, key=_final_check_sort_key)
    final_check_by_claim = {
        str(row.get("reviewed_claim_id") or ""): row for row in final_release_checks
    }
    evidences_by_claim: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for evidence in reviewed_evidences:
        evidences_by_claim[str(evidence.get("reviewed_claim_id") or "")].append(
            evidence
        )
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for claim in reviewed_claims:
        final_check = final_check_by_claim.get(claim["reviewed_claim_id"])
        if not final_check or not _final_contract_passed(claim, final_check):
            continue
        grouped[_semantic_group_key(claim)].append(claim)
    dedup_candidates: list[dict[str, Any]] = []
    dedup_actions: list[dict[str, Any]] = []
    dedup_groups: list[dict[str, Any]] = []
    dedup_group_members: list[dict[str, Any]] = []
    dedup_decisions: list[dict[str, Any]] = []
    dedup_removals: list[dict[str, Any]] = []
    final_claims: list[dict[str, Any]] = []
    final_evidences: list[dict[str, Any]] = []
    group_index = 0
    for _, claims in grouped.items():
        group_index += 1
        group_id = stable_uuid(
            "dedup_group",
            run_id,
            group_index,
            [item["reviewed_claim_id"] for item in claims],
        )
        dedup_groups.append(
            {"group_id": group_id, "run_id": run_id, "group_index": group_index}
        )
        keeper = _select_keeper(claims, evidences_by_claim)
        for claim in claims:
            dedup_group_members.append(
                {"group_id": group_id, "reviewed_claim_id": claim["reviewed_claim_id"]}
            )
        if len(claims) > 1:
            for duplicate in claims[1:]:
                candidate_id = stable_uuid(
                    "dedup_candidate",
                    keeper["reviewed_claim_id"],
                    duplicate["reviewed_claim_id"],
                )
                dedup_candidates.append(
                    {
                        "candidate_id": candidate_id,
                        "run_id": run_id,
                        "claim_a_id": keeper["reviewed_claim_id"],
                        "claim_b_id": duplicate["reviewed_claim_id"],
                        "similarity": 1.0,
                        "candidate_reason": "same_paper_normalized_signature",
                    }
                )
                dedup_actions.append(
                    {
                        "dedup_action_id": stable_uuid("dedup_action", candidate_id),
                        "run_id": run_id,
                        "candidate_id": candidate_id,
                        "action": "merge",
                        "kept_final_claim_id": None,
                        "removed_final_claim_id": duplicate["reviewed_claim_id"],
                        "warning_signal_snapshot": list(
                            (
                                final_check_by_claim.get(
                                    duplicate["reviewed_claim_id"], {}
                                )
                                or {}
                            ).get("triggered_signal_codes")
                            or []
                        ),
                        "reasoning": "same semantic final signature within the same paper",
                    }
                )
                dedup_decisions.append(
                    {
                        "group_id": group_id,
                        "claim_a_id": keeper["reviewed_claim_id"],
                        "claim_b_id": duplicate["reviewed_claim_id"],
                        "relation": "duplicate",
                        "reason": "same semantic final signature within same paper",
                    }
                )
                dedup_removals.append(
                    {
                        "group_id": group_id,
                        "removed_claim_id": duplicate["reviewed_claim_id"],
                        "absorbed_by": keeper["reviewed_claim_id"],
                        "removal_reason": "same semantic final signature within same paper",
                    }
                )
        final_claim_id = stable_uuid(
            "final_claim",
            keeper.get("paper_id"),
            keeper.get("claim_role"),
            keeper.get("source_scope"),
            keeper.get("direction"),
            _signature(str(keeper.get("claim_text") or "")),
        )
        final_claims.append(
            {
                "final_claim_id": final_claim_id,
                "run_id": run_id,
                "reviewed_claim_id": keeper["reviewed_claim_id"],
                "claim_text": keeper["claim_text"],
                "claim_type": keeper["claim_type"],
                "claim_role": keeper["claim_role"],
                "source_scope": keeper["source_scope"],
                "claim_family_id": keeper.get("claim_family_id")
                or generic_claim_family_id(
                    claim_text=keeper["claim_text"],
                    claim_role=str(keeper.get("claim_role") or ""),
                    outcomes=keeper.get("outcomes") or [],
                    drugs=keeper.get("drugs") or [],
                    populations=keeper.get("populations") or [],
                ),
                "granularity_level": keeper.get("granularity_level") or "atomic",
                "direction": keeper["direction"],
                "strength": keeper["strength"],
                "sig_flag": keeper["sig_flag"],
                "evidence_level": keeper["evidence_level"],
                "study_design": keeper["study_design"],
                "paper_genre": keeper["paper_genre"],
                "exact_quote": keeper["exact_quote"],
                "drugs": keeper["drugs"],
                "outcomes": keeper["outcomes"],
                "populations": keeper["populations"],
                "source_papers": keeper["source_papers"],
                "conflict_notes": keeper["conflict_notes"],
                "dedup_group_id": group_id,
                "absorbed_claim_ids": [
                    item["reviewed_claim_id"] for item in claims[1:]
                ],
                "normalized_claim_id": keeper["normalized_claim_id"],
                "merged_claim_id": keeper.get("merged_claim_id"),
                "raw_claim_ids": keeper.get("raw_claim_ids") or [],
                "warning_signal_snapshot": {
                    "triggered_signal_codes": list(
                        (
                            final_check_by_claim.get(keeper["reviewed_claim_id"], {})
                            or {}
                        ).get("triggered_signal_codes")
                        or []
                    ),
                    "blocking_signal_codes": list(
                        (
                            final_check_by_claim.get(keeper["reviewed_claim_id"], {})
                            or {}
                        ).get("blocking_signal_codes")
                        or []
                    ),
                },
                "quality_flags": keeper["quality_flags"],
                "paper_id": keeper["paper_id"],
                "entity_refs": keeper.get("entity_refs") or [],
            }
        )
        for evidence in evidences_by_claim.get(keeper["reviewed_claim_id"], []):
            final_evidences.append(
                {
                    "final_evidence_id": stable_uuid(
                        "final_evidence",
                        final_claim_id,
                        evidence["original_evidence_id"],
                    ),
                    "run_id": run_id,
                    "final_claim_id": final_claim_id,
                    "original_evidence_id": evidence["original_evidence_id"],
                    "content": evidence["content"],
                    "source_type": evidence["source_type"],
                    "source_id": evidence["source_id"],
                    "chunk_id": evidence["chunk_id"],
                    "location": evidence["location"],
                    "exact_quote": evidence["exact_quote"],
                    "provenance_refs": evidence["provenance_refs"],
                    "stance": evidence["stance"],
                    "strength": evidence["strength"],
                    "paper_id": evidence["paper_id"],
                    "quality_flags": evidence["quality_flags"],
                }
            )
    return {
        "dedup_candidates_semantic_deduplication": dedup_candidates,
        "dedup_actions_semantic_deduplication": dedup_actions,
        "dedup_groups_semantic_deduplication": dedup_groups,
        "dedup_group_members_semantic_deduplication": dedup_group_members,
        "dedup_decisions_semantic_deduplication": dedup_decisions,
        "dedup_removals_semantic_deduplication": dedup_removals,
        "final_claims_semantic_deduplication": final_claims,
        "final_evidences_semantic_deduplication": final_evidences,
    }


def _signature(text: str) -> str:
    normalized = text.lower()
    replacements = {
        "type 2 diabetes mellitus": "t2dm",
        "type 2 dm": "t2dm",
        "t 2 dm": "t2dm",
        "glycaemic": "glycemic",
        "haemoglobin": "hemoglobin",
    }
    for before, after in replacements.items():
        normalized = normalized.replace(before, after)
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized)
    return " ".join(
        token
        for token in normalized.split()
        if token not in {"the", "a", "an", "and", "of", "to", "in", "for", "with"}
    )


def _semantic_group_key(claim: dict[str, Any]) -> tuple[str, ...]:
    return (
        str(claim.get("paper_id") or ""),
        str(claim.get("claim_role") or ""),
        str(claim.get("source_scope") or ""),
        str(claim.get("direction") or ""),
        ",".join(
            sorted(
                str(item).lower()
                for item in (claim.get("drugs") or [])
                if str(item).strip()
            )
        ),
        ",".join(
            sorted(
                str(item).lower()
                for item in (claim.get("outcomes") or [])
                if str(item).strip()
            )
        ),
        ",".join(
            sorted(
                str(item).lower()
                for item in (claim.get("populations") or [])
                if str(item).strip()
            )
        ),
        _signature(str(claim.get("claim_text") or "")),
    )


def _select_keeper(
    claims: list[dict[str, Any]],
    evidences_by_claim: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    return sorted(
        claims,
        key=lambda claim: (
            -len(evidences_by_claim.get(str(claim.get("reviewed_claim_id") or ""), [])),
            -len(str(claim.get("exact_quote") or "").strip()),
            -len(str(claim.get("claim_text") or "").strip()),
            str(claim.get("reviewed_claim_id") or ""),
        ),
    )[0]


def _reviewed_claim_sort_key(row: dict[str, Any]) -> tuple[str, ...]:
    return (
        str(row.get("paper_id") or ""),
        str(row.get("reviewed_claim_id") or ""),
        _signature(str(row.get("claim_text") or "")),
    )


def _reviewed_evidence_sort_key(row: dict[str, Any]) -> tuple[str, ...]:
    return (
        str(row.get("reviewed_claim_id") or ""),
        str(row.get("original_evidence_id") or ""),
        str(row.get("chunk_id") or ""),
    )


def _final_check_sort_key(row: dict[str, Any]) -> tuple[str, ...]:
    return (
        str(row.get("reviewed_claim_id") or ""),
        str(row.get("review_id") or ""),
    )


def _mandatory_final_gate_passed(final_release_check: dict[str, Any]) -> bool:
    checks = list(final_release_check.get("checks") or [])
    if not checks:
        return False
    return all(
        bool(item.get("passed")) for item in checks if bool(item.get("blocking"))
    )


def _final_contract_passed(
    reviewed_claim: dict[str, Any], final_release_check: dict[str, Any]
) -> bool:
    if not bool(final_release_check.get("ready_for_final")):
        return False
    if list(final_release_check.get("blocking_signal_codes") or []):
        return False
    if str(final_release_check.get("source_scope") or "") != "current_paper":
        return False
    if str(final_release_check.get("claim_role") or "") not in {
        "primary_finding",
        "recommendation",
    }:
        return False
    if not _mandatory_final_gate_passed(final_release_check):
        return False
    required_gate_checks = {
        "source_scope_current_paper",
        "ownership_current_paper",
        "claim_role_allowed",
        "claim_role_is_final_semantic_role",
        "final_scope_not_contextual",
        "authoritative_quality_flags_clear",
        "claim_atomic",
    }
    checks_by_name = {
        str(item.get("name") or ""): item
        for item in (final_release_check.get("checks") or [])
    }
    if any(not bool((checks_by_name.get(name) or {}).get("passed")) for name in required_gate_checks):
        return False
    notes = [
        *list(reviewed_claim.get("conflict_notes") or []),
        *list(reviewed_claim.get("quality_flags") or []),
    ]
    lowered_notes = [str(item).lower() for item in notes]
    if any(
        marker in note
        for note in lowered_notes
        for marker in (
            "non_atomic_claim",
            "wording_truncated_or_incomplete",
            "missing_split_lineage",
        )
    ):
        return False
    if has_blocking_authoritative_quality_flags(
        flags=[str(item) for item in notes],
        claim_text=str(reviewed_claim.get("claim_text") or ""),
    ):
        return False
    atomicity_check = checks_by_name.get("claim_atomic") or {}
    atomicity_detail = dict(atomicity_check.get("detail") or {})
    if bool(atomicity_detail.get("bundle_detected")):
        return False
    return not has_contextual_ownership_signals(
        claim_text=str(reviewed_claim.get("claim_text") or ""),
        claim_role=str(reviewed_claim.get("claim_role") or ""),
        notes=[str(item) for item in notes],
    )
