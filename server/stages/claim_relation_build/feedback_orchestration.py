from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import uuid4


def build_feedback_orchestration_outputs(
    *,
    run_id: str,
    graph_nodes: list[dict[str, Any]],
    graph_edges: list[dict[str, Any]],
    relations: list[dict[str, Any]],
    confidence_scores: list[dict[str, Any]],
    coverage_gaps: list[dict[str, Any]],
    cross_source_flags: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    tasks: list[dict[str, Any]] = []
    paper_ids_by_claim = _paper_ids_by_claim(graph_nodes)
    relation_counts: dict[str, int] = defaultdict(int)
    for relation in relations:
        claim_a_id = str(relation.get("claim_a_id") or "")
        claim_b_id = str(relation.get("claim_b_id") or "")
        if claim_a_id:
            relation_counts[claim_a_id] += 1
        if claim_b_id:
            relation_counts[claim_b_id] += 1

    for gap in coverage_gaps:
        paper_id = str(gap.get("paper_id") or "")
        tasks.append(
            _feedback_task(
                run_id=run_id,
                target_module="EmbeddingClusterRecall",
                target_paper_ids=[paper_id] if paper_id else [],
                target_claim_ids=[],
                trigger_type=f"coverage_gap:{gap.get('gap_type') or 'unknown'}",
                trigger_evidence={
                    "gap_id": gap.get("gap_id"),
                    "target_area": gap.get("target_area"),
                    "severity": gap.get("severity"),
                    "evidence_hint": gap.get("evidence_hint"),
                },
                suggested_scope="paper_targeted_recluster",
                priority=_gap_priority(str(gap.get("severity") or "")),
            )
        )

    for flag in cross_source_flags:
        paper_id = str(flag.get("paper_id") or "")
        tasks.append(
            _feedback_task(
                run_id=run_id,
                target_module="ReviewApplication",
                target_paper_ids=[paper_id] if paper_id else [],
                target_claim_ids=[],
                trigger_type=f"cross_source_flag:{flag.get('status') or 'unknown'}",
                trigger_evidence={
                    "flag_id": flag.get("flag_id"),
                    "chunk_ref": flag.get("chunk_ref"),
                    "data_point": flag.get("data_point"),
                    "note": flag.get("note"),
                },
                suggested_scope="targeted_review_with_cross_source_recheck",
                priority=90,
            )
        )

    for score in confidence_scores:
        final_claim_id = str(score.get("final_claim_id") or score.get("claim_id") or "")
        if not final_claim_id:
            continue
        if relation_counts.get(final_claim_id, 0) != 0:
            continue
        if float(score.get("global_confidence") or 0.0) < 0.7:
            continue
        tasks.append(
            _feedback_task(
                run_id=run_id,
                target_module="WideRecall",
                target_paper_ids=paper_ids_by_claim.get(final_claim_id, []),
                target_claim_ids=[final_claim_id],
                trigger_type="isolated_high_confidence_claim",
                trigger_evidence={
                    "final_claim_id": final_claim_id,
                    "global_confidence": score.get("global_confidence"),
                    "relation_count": 0,
                },
                suggested_scope="claim_neighbor_recall",
                priority=70,
            )
        )

    return {
        "feedback_tasks_feedback_orchestration": _dedupe_tasks(tasks),
    }


def _paper_ids_by_claim(graph_nodes: list[dict[str, Any]]) -> dict[str, list[str]]:
    mapping: dict[str, list[str]] = {}
    for node in graph_nodes:
        if str(node.get("node_type") or "") != "final_claim":
            continue
        claim_id = str(node.get("ref_id") or "")
        paper_id = str((node.get("properties") or {}).get("paper_id") or "")
        if claim_id:
            mapping[claim_id] = [paper_id] if paper_id else []
    return mapping


def _feedback_task(
    *,
    run_id: str,
    target_module: str,
    target_paper_ids: list[str],
    target_claim_ids: list[str],
    trigger_type: str,
    trigger_evidence: dict[str, Any],
    suggested_scope: str,
    priority: int,
) -> dict[str, Any]:
    return {
        "feedback_task_id": str(uuid4()),
        "run_id": run_id,
        "target_phase": "FinalClaimExtract",
        "target_module": target_module,
        "target_paper_ids": sorted(
            {paper_id for paper_id in target_paper_ids if paper_id}
        ),
        "target_claim_ids": sorted(
            {claim_id for claim_id in target_claim_ids if claim_id}
        ),
        "trigger_type": trigger_type,
        "trigger_evidence": trigger_evidence,
        "suggested_scope": suggested_scope,
        "priority": priority,
        "status": "open",
    }


def _gap_priority(severity: str) -> int:
    return {"high": 100, "medium": 80, "low": 60}.get(severity, 70)


def _dedupe_tasks(tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    deduped: dict[
        tuple[str, str, tuple[str, ...], tuple[str, ...]], dict[str, Any]
    ] = {}
    for task in tasks:
        key = (
            str(task.get("trigger_type") or ""),
            str(task.get("target_module") or ""),
            tuple(task.get("target_paper_ids") or []),
            tuple(task.get("target_claim_ids") or []),
        )
        existing = deduped.get(key)
        if existing is None or int(task.get("priority") or 0) > int(
            existing.get("priority") or 0
        ):
            deduped[key] = task
    return list(deduped.values())
