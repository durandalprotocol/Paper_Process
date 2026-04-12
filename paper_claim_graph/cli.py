from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from threading import Lock
from time import perf_counter
from typing import Any

from logs import finalize_logs, log_data, log_step, setup_loggers
from validators import validate_file, validate_input, validate_prepared_markdown

from paper_claim_graph.controlled_enums import ALLOWED_CLAIM_TYPES
from paper_claim_graph.config import (
    describe_runtime_binding,
    load_config,
    manifest_provider_summary,
)
from paper_claim_graph.db.connection import (
    connect_database,
    summarize_database_runtime_config,
)
from paper_claim_graph.db.meta_repo import MetaRepository
from paper_claim_graph.db.migrations import apply_migrations, build_migration_plan
from paper_claim_graph.db.phase0_repo import Phase0Repository
from paper_claim_graph.db.phase1_repo import Phase1Repository
from paper_claim_graph.db.phase2_repo import Phase2Repository
from paper_claim_graph.db.phase3_repo import Phase3Repository
from paper_claim_graph.db.run_control import (
    get_run_control_status,
    get_run_resume_plan,
    sync_manifest_run_control,
)
from paper_claim_graph.db.snapshot import (
    build_legacy_manifest_snapshot_metadata,
    build_phase0_paper_snapshot_projection,
)
from paper_claim_graph.db.vector_repo import VectorRepository
from paper_claim_graph.phase0.chunking import build_chunks
from paper_claim_graph.phase0.clean import normalize_markdown
from paper_claim_graph.phase0.figures import extract_figures
from paper_claim_graph.phase0.sectioning import extract_sections
from paper_claim_graph.phase0.tables import extract_tables
from paper_claim_graph.phase1.architecture_pipeline import (
    EmbeddingQualityError,
    embed_texts,
    run_architecture_pipeline,
)
from paper_claim_graph.phase1.extract_claims import extract_claims
from paper_claim_graph.phase1.extract_entities import extract_entities
from paper_claim_graph.phase1.extract_evidence import extract_evidences
from paper_claim_graph.phase2.build_graph import build_graph
from paper_claim_graph.phase2.confidence import build_confidence
from paper_claim_graph.phase2.relation_resolution import (
    explain_candidate_seed,
    explain_relation_viability,
    resolve_cross_paper_relations,
    score_claim_pair,
)
from paper_claim_graph.phase3.cluster import build_clusters
from paper_claim_graph.phase3.final_report import (
    _render_matrix,
    build_final_report_text,
    render_cluster_section_text,
)
from paper_claim_graph.phase3.final_output import build_final_output
from paper_claim_graph.phase3.matrix import build_matrix
from paper_claim_graph.phase3.report import build_report
from paper_claim_graph.phase3.review_report import build_review_report
from paper_claim_graph.providers.llm_router import resolve_llm_route
from paper_claim_graph.providers.llm_router import build_llm_tier_route
from paper_claim_graph.providers.ocr_router import resolve_ocr_route
from paper_claim_graph.relation_contract import build_claim_record
from paper_claim_graph.run_manifest import (
    create_manifest,
    ensure_run_workspace,
    load_manifest,
    merge_manifest_telemetry,
    new_run_id,
    now_iso,
    save_json,
    save_manifest,
    update_execution_controls,
    update_paper_phase,
    update_run_phase,
)


def _as_posix(path: Path) -> str:
    return path.as_posix()


def _log_artifact_writes(
    label: str,
    artifact_paths: list[str],
    *,
    paper_id: str | None = None,
    provider_tier: str,
    degraded: bool,
):
    for artifact_path in artifact_paths:
        log_data(
            label,
            {"artifact_name": Path(artifact_path).name},
            paper_id=paper_id,
            provider_tier=provider_tier,
            degraded=degraded,
            artifact_path=artifact_path,
        )


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _decode_jsonish_payload(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if value is None:
        return None
    return json.loads(str(value))


def _safe_print(text: str) -> None:
    try:
        print(text)
    except UnicodeEncodeError:
        if getattr(sys.stdout, "buffer", None) is not None:
            sys.stdout.buffer.write((text + "\n").encode("utf-8", errors="replace"))
        else:
            print(text.encode("ascii", errors="replace").decode("ascii"))


def _canonical_sha256(payload: Any) -> str:
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _canonical_clean_text_structural_view(
    payload: dict[str, Any],
) -> list[dict[str, Any]]:
    rows = payload.get("paragraphs") or payload.get("items") or []
    canonical: list[dict[str, Any]] = []
    for row in rows:
        cleaned_text = str(row.get("cleaned_text") or "")
        canonical.append(
            {
                "order": int(row.get("order") or 0),
                "section_type": str(row.get("section_type") or "OTHER"),
                "priority": int(row.get("priority") or 0),
                "section_heading": str(row.get("section_heading") or ""),
                "cleaned_text_sha256": _canonical_sha256(cleaned_text),
            }
        )
    return canonical


def _canonical_fused_chunks_view(payload: dict[str, Any]) -> list[dict[str, Any]]:
    rows = payload.get("items") or []
    canonical: list[dict[str, Any]] = []
    for index, row in enumerate(rows, start=1):
        source_ref = row.get("source_ref") or {}
        canonical.append(
            {
                "chunk_order": int(row.get("chunk_order") or index),
                "chunk_type": str(row.get("chunk_type") or ""),
                "section_type": str(
                    source_ref.get("section_type") or row.get("section_type") or "OTHER"
                ),
                "source_heading": str(
                    source_ref.get("heading_norm") or source_ref.get("heading") or ""
                ),
                "text_sha256": _canonical_sha256(
                    str(row.get("text") or row.get("fused_text") or "")
                ),
            }
        )
    return canonical


def _canonical_phase1_claims_view(payload: dict[str, Any]) -> list[dict[str, Any]]:
    rows = (
        payload.get("final_claims")
        or payload.get("phase1d", {}).get("final_claims")
        or payload.get("claims")
        or payload.get("items")
        or []
    )
    canonical = [
        {
            "claim_text": str(row.get("claim_text") or ""),
            "exact_quote": str(row.get("exact_quote") or ""),
            "section_type": str(row.get("section_type") or "OTHER"),
            "claim_type": str(row.get("claim_type") or ""),
            "direction": str(row.get("direction") or ""),
            "strength": str(row.get("strength") or ""),
            "sig_flag": str(row.get("sig_flag") or ""),
            "outcomes": sorted(str(item) for item in (row.get("outcomes") or [])),
            "drugs": sorted(str(item) for item in (row.get("drugs") or [])),
            "stats": sorted(str(item) for item in (row.get("stats") or [])),
            "provider_tier": str(row.get("provider_tier") or ""),
        }
        for row in rows
    ]
    canonical.sort(
        key=lambda item: (
            item["claim_text"],
            item["exact_quote"],
            item["section_type"],
            item["claim_type"],
        )
    )
    return canonical


def _canonical_phase1_raw_claims_view(payload: dict[str, Any]) -> list[dict[str, Any]]:
    rows = (
        payload.get("raw_claims") or payload.get("claims") or payload.get("items") or []
    )
    canonical = [
        {
            "claim_id": str(row.get("claim_id") or ""),
            "chunk_id": str(row.get("chunk_id") or ""),
            "section_id": str(row.get("section_id") or ""),
            "claim_text": str(row.get("claim_text") or ""),
            "exact_quote": str(row.get("exact_quote") or ""),
            "claim_type": str(row.get("claim_type") or ""),
            "direction": str(row.get("direction") or ""),
            "strength": str(row.get("strength") or ""),
            "sig_flag": str(row.get("sig_flag") or ""),
            "section_type": str(row.get("section_type") or "OTHER"),
            "provider_tier": str(row.get("provider_tier") or ""),
            "drugs": sorted(str(item) for item in (row.get("drugs") or [])),
            "stats": sorted(str(item) for item in (row.get("stats") or [])),
            "score": round(float(row.get("score") or 0.0), 3),
            "char_start": int(row.get("char_start") or 0),
            "char_end": int(row.get("char_end") or 0),
            "degraded": bool(row.get("degraded")),
        }
        for row in rows
    ]
    canonical.sort(
        key=lambda item: (
            item["chunk_id"],
            item["claim_text"],
            item["exact_quote"],
            item["claim_type"],
        )
    )
    return canonical


def _formalize_phase1_raw_claim_row(row: dict[str, Any]) -> dict[str, Any]:
    formal_row = dict(row)
    formal_row.pop("extraction_method", None)
    formal_row.pop("debug_candidate_sentence_indexes", None)
    formal_row.pop("debug_primary_candidate_sentence_index", None)
    return formal_row


def _canonical_phase1c_merged_claims_view(
    payload: dict[str, Any],
) -> list[dict[str, Any]]:
    rows = payload.get("phase1c", {}).get("merged_claims") or []
    canonical = [
        {
            "merged_claim_id": str(row.get("merged_claim_id") or ""),
            "phase1b_cluster_id": str(row.get("phase1b_cluster_id") or ""),
            "claim_text": str(row.get("claim_text") or ""),
            "exact_quote": str(row.get("exact_quote") or ""),
            "claim_type": str(row.get("claim_type") or ""),
            "direction": str(row.get("direction") or ""),
            "strength": str(row.get("strength") or ""),
            "sig_flag": str(row.get("sig_flag") or ""),
            "score": round(float(row.get("score") or 0.0), 3),
            "source_papers": sorted(
                str(item) for item in (row.get("source_papers") or [])
            ),
            "l1_raw_claim_ids": sorted(
                str(item) for item in (row.get("l1_raw_claim_ids") or [])
            ),
            "validation_notes": [
                str(item) for item in (row.get("validation_notes") or [])
            ],
            "merge_used_live_route": bool(row.get("merge_used_live_route")),
        }
        for row in rows
    ]
    canonical.sort(key=lambda item: (item["merged_claim_id"], item["claim_text"]))
    return canonical


def _canonical_phase1d_review_results_view(
    payload: dict[str, Any],
) -> list[dict[str, Any]]:
    rows = payload.get("phase1d", {}).get("review_results") or []
    canonical = [
        {
            "review_id": str(row.get("review_id") or ""),
            "merged_claim_id": str(row.get("merged_claim_id") or ""),
            "phase1b_cluster_id": str(row.get("phase1b_cluster_id") or ""),
            "decision": str(row.get("decision") or ""),
            "used_live_route": bool(row.get("used_live_route")),
            "quality_flags": sorted(
                str(item) for item in (row.get("quality_flags") or [])
            ),
        }
        for row in rows
    ]
    canonical.sort(key=lambda item: item["review_id"])
    return canonical


def _canonical_phase1d_review_notes_view(
    payload: dict[str, Any],
) -> list[dict[str, Any]]:
    rows = payload.get("phase1d", {}).get("review_notes") or []
    canonical = [
        {
            "review_id": str(row.get("review_id") or ""),
            "merged_claim_id": str(row.get("merged_claim_id") or ""),
            "phase1b_cluster_id": str(row.get("phase1b_cluster_id") or ""),
            "decision": str(row.get("decision") or ""),
            "note": str(row.get("note") or ""),
            "final_claim_text": str(row.get("final_claim_text") or ""),
            "source_papers": sorted(
                str(item) for item in (row.get("source_papers") or [])
            ),
        }
        for row in rows
    ]
    canonical.sort(key=lambda item: item["review_id"])
    return canonical


def _canonical_phase1_debug_claim_rows(
    rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    canonical = [
        {
            "chunk_id": str(row.get("chunk_id") or ""),
            "section_type": str(row.get("section_type") or "OTHER"),
            "claim_text": str(row.get("claim_text") or ""),
            "exact_quote": str(row.get("exact_quote") or ""),
            "claim_type": str(row.get("claim_type") or ""),
            "direction": str(row.get("direction") or ""),
            "strength": str(row.get("strength") or ""),
            "sig_flag": str(row.get("sig_flag") or ""),
            "stats": sorted(str(item) for item in (row.get("stats") or [])),
            "drugs": sorted(str(item) for item in (row.get("drugs") or [])),
            "provider_tier": str(row.get("provider_tier") or ""),
            "extraction_method": str(row.get("extraction_method") or ""),
            "candidate_sentence_indexes": [
                int(value) for value in (row.get("candidate_sentence_indexes") or [])
            ],
            "primary_candidate_sentence_index": row.get(
                "primary_candidate_sentence_index"
            ),
        }
        for row in rows
    ]
    canonical.sort(
        key=lambda item: (
            item["chunk_id"],
            item["claim_text"],
            item["exact_quote"],
            item["claim_type"],
        )
    )
    return canonical


def _canonical_phase1_debug_chunk_rows(
    rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    canonical: list[dict[str, Any]] = []
    for row in rows:
        canonical.append(
            {
                "chunk_order": int(row.get("chunk_order") or 0),
                "chunk_id": str(row.get("chunk_id") or ""),
                "section_type": str(row.get("section_type") or "OTHER"),
                "branch_mode": str(row.get("branch_mode") or ""),
                "live_success": bool(row.get("live_success")),
                "fallback_activated": bool(row.get("fallback_activated")),
                "candidate_sentences": [
                    {
                        "candidate_index": int(candidate.get("candidate_index") or 0),
                        "text_sha256": str(candidate.get("text_sha256") or ""),
                        "text": str(candidate.get("text") or ""),
                    }
                    for candidate in (row.get("candidate_sentences") or [])
                ],
                "live_payload_claims": _canonical_phase1_debug_claim_rows(
                    row.get("live_payload_claims") or []
                ),
                "pre_dedupe_raw_claims": _canonical_phase1_debug_claim_rows(
                    row.get("pre_dedupe_raw_claims") or []
                ),
            }
        )
    canonical.sort(key=lambda item: (item["chunk_order"], item["chunk_id"]))
    return canonical


def _canonical_phase1_dedupe_decisions(
    rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    return [
        {
            "action": str(row.get("action") or ""),
            "input_row": _canonical_phase1_debug_claim_rows(
                [row.get("input_row") or {}]
            )[0],
            "matched_kept_row": _canonical_phase1_debug_claim_rows(
                [row.get("matched_kept_row") or {}]
            )[0]
            if row.get("matched_kept_row")
            else None,
        }
        for row in rows
    ]


def run_phase1_debug_compare(
    run_id: str,
    other_run_id: str,
    paper_id: str,
    output_path: str | None = None,
) -> dict[str, Any]:
    left_run_dir = Path("runs") / run_id
    right_run_dir = Path("runs") / other_run_id
    left_extraction = _load_json(
        left_run_dir / "papers" / paper_id / "phase1" / "extraction.json"
    )
    right_extraction = _load_json(
        right_run_dir / "papers" / paper_id / "phase1" / "extraction.json"
    )
    left_debug = left_extraction.get("debug") or {}
    right_debug = right_extraction.get("debug") or {}
    left_route = left_debug.get("route_branch_summary") or {}
    right_route = right_debug.get("route_branch_summary") or {}
    left_chunks = _canonical_phase1_debug_chunk_rows(
        left_debug.get("chunk_claims") or []
    )
    right_chunks = _canonical_phase1_debug_chunk_rows(
        right_debug.get("chunk_claims") or []
    )
    left_raw_claims = _canonical_phase1_debug_claim_rows(
        left_debug.get("paper_raw_claims_pre_dedupe") or []
    )
    right_raw_claims = _canonical_phase1_debug_claim_rows(
        right_debug.get("paper_raw_claims_pre_dedupe") or []
    )
    left_dedupe = _canonical_phase1_dedupe_decisions(
        left_debug.get("dedupe_decisions") or []
    )
    right_dedupe = _canonical_phase1_dedupe_decisions(
        right_debug.get("dedupe_decisions") or []
    )
    comparisons = {
        "route_branch_summary": _compare_debug_stage([left_route], [right_route]),
        "chunk_claims": _compare_debug_stage(left_chunks, right_chunks),
        "paper_raw_claims_pre_dedupe": _compare_debug_stage(
            left_raw_claims,
            right_raw_claims,
        ),
        "dedupe_decisions": _compare_debug_stage(left_dedupe, right_dedupe),
    }
    earliest_divergent_chunk = next(
        (
            mismatch
            for mismatch in [comparisons["chunk_claims"].get("first_mismatch")]
            if mismatch
        ),
        None,
    )
    payload = {
        "run_ids": [run_id, other_run_id],
        "paper_id": paper_id,
        "comparisons": comparisons,
        "earliest_divergent_chunk": earliest_divergent_chunk,
        "all_match": all(item.get("match", False) for item in comparisons.values()),
    }
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    if output_path:
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered + "\n", encoding="utf-8")
    _safe_print(rendered)
    return payload


def _first_mismatch(
    left: list[dict[str, Any]], right: list[dict[str, Any]]
) -> dict[str, Any] | None:
    for index, (left_row, right_row) in enumerate(zip(left, right), start=1):
        if left_row != right_row:
            return {"index": index, "left": left_row, "right": right_row}
    if len(left) != len(right):
        return {
            "index": min(len(left), len(right)) + 1,
            "left": left[min(len(left), len(right))]
            if len(left) > len(right)
            else None,
            "right": right[min(len(left), len(right))]
            if len(right) > len(left)
            else None,
        }
    return None


def run_repro_compare(
    run_id: str,
    other_run_id: str,
    paper_id: str,
    output_path: str | None = None,
) -> dict[str, Any]:
    left_run_dir = Path("runs") / run_id
    right_run_dir = Path("runs") / other_run_id
    left_clean = _load_json(
        left_run_dir / "phase0" / "papers" / paper_id / "clean_texts.json"
    )
    right_clean = _load_json(
        right_run_dir / "phase0" / "papers" / paper_id / "clean_texts.json"
    )
    left_chunks = _load_json(
        left_run_dir / "phase0" / "papers" / paper_id / "fused_chunks.json"
    )
    right_chunks = _load_json(
        right_run_dir / "phase0" / "papers" / paper_id / "fused_chunks.json"
    )
    left_claims = _load_json(
        left_run_dir / "papers" / paper_id / "phase1" / "extraction.json"
    )
    right_claims = _load_json(
        right_run_dir / "papers" / paper_id / "phase1" / "extraction.json"
    )

    clean_left = _canonical_clean_text_structural_view(left_clean)
    clean_right = _canonical_clean_text_structural_view(right_clean)
    chunks_left = _canonical_fused_chunks_view(left_chunks)
    chunks_right = _canonical_fused_chunks_view(right_chunks)
    raw_claims_left = _canonical_phase1_raw_claims_view(left_claims)
    raw_claims_right = _canonical_phase1_raw_claims_view(right_claims)
    claims_left = _canonical_phase1_claims_view(left_claims)
    claims_right = _canonical_phase1_claims_view(right_claims)
    phase1c_left = _canonical_phase1c_merged_claims_view(left_claims)
    phase1c_right = _canonical_phase1c_merged_claims_view(right_claims)
    phase1d_results_left = _canonical_phase1d_review_results_view(left_claims)
    phase1d_results_right = _canonical_phase1d_review_results_view(right_claims)
    phase1d_notes_left = _canonical_phase1d_review_notes_view(left_claims)
    phase1d_notes_right = _canonical_phase1d_review_notes_view(right_claims)

    payload = {
        "run_ids": [run_id, other_run_id],
        "paper_id": paper_id,
        "comparisons": {
            "clean_text_structural_view": {
                "left_count": len(clean_left),
                "right_count": len(clean_right),
                "left_sha256": _canonical_sha256(clean_left),
                "right_sha256": _canonical_sha256(clean_right),
                "match": clean_left == clean_right,
                "first_mismatch": _first_mismatch(clean_left, clean_right),
            },
            "fused_chunks": {
                "left_count": len(chunks_left),
                "right_count": len(chunks_right),
                "left_sha256": _canonical_sha256(chunks_left),
                "right_sha256": _canonical_sha256(chunks_right),
                "match": chunks_left == chunks_right,
                "first_mismatch": _first_mismatch(chunks_left, chunks_right),
            },
            "raw_claims": {
                "left_count": len(raw_claims_left),
                "right_count": len(raw_claims_right),
                "left_sha256": _canonical_sha256(raw_claims_left),
                "right_sha256": _canonical_sha256(raw_claims_right),
                "match": raw_claims_left == raw_claims_right,
                "first_mismatch": _first_mismatch(raw_claims_left, raw_claims_right),
            },
            "phase1_claims": {
                "left_count": len(claims_left),
                "right_count": len(claims_right),
                "left_sha256": _canonical_sha256(claims_left),
                "right_sha256": _canonical_sha256(claims_right),
                "match": claims_left == claims_right,
                "first_mismatch": _first_mismatch(claims_left, claims_right),
            },
            "phase1c_merged_claims": {
                "left_count": len(phase1c_left),
                "right_count": len(phase1c_right),
                "left_sha256": _canonical_sha256(phase1c_left),
                "right_sha256": _canonical_sha256(phase1c_right),
                "match": phase1c_left == phase1c_right,
                "first_mismatch": _first_mismatch(phase1c_left, phase1c_right),
            },
            "phase1d_review_results": {
                "left_count": len(phase1d_results_left),
                "right_count": len(phase1d_results_right),
                "left_sha256": _canonical_sha256(phase1d_results_left),
                "right_sha256": _canonical_sha256(phase1d_results_right),
                "match": phase1d_results_left == phase1d_results_right,
                "first_mismatch": _first_mismatch(
                    phase1d_results_left, phase1d_results_right
                ),
            },
            "phase1d_review_notes": {
                "left_count": len(phase1d_notes_left),
                "right_count": len(phase1d_notes_right),
                "left_sha256": _canonical_sha256(phase1d_notes_left),
                "right_sha256": _canonical_sha256(phase1d_notes_right),
                "match": phase1d_notes_left == phase1d_notes_right,
                "first_mismatch": _first_mismatch(
                    phase1d_notes_left, phase1d_notes_right
                ),
            },
        },
    }
    payload["all_match"] = all(
        item.get("match", False) for item in payload["comparisons"].values()
    )
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    if output_path:
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered + "\n", encoding="utf-8")
    _safe_print(rendered)
    return payload


def run_chunk_fusion_debug_compare(
    run_id: str,
    other_run_id: str,
    paper_id: str,
    output_path: str | None = None,
) -> dict[str, Any]:
    left_run_dir = Path("runs") / run_id
    right_run_dir = Path("runs") / other_run_id
    left_debug = _load_json(
        left_run_dir / "phase0" / "papers" / paper_id / "chunk_fusion_debug.json"
    )
    right_debug = _load_json(
        right_run_dir / "phase0" / "papers" / paper_id / "chunk_fusion_debug.json"
    )
    left_ordered_units = _canonical_chunk_fusion_ordered_units(
        left_debug.get("ordered_units") or []
    )
    right_ordered_units = _canonical_chunk_fusion_ordered_units(
        right_debug.get("ordered_units") or []
    )
    left_skipped_units = _canonical_chunk_fusion_ordered_units(
        left_debug.get("skipped_units") or []
    )
    right_skipped_units = _canonical_chunk_fusion_ordered_units(
        right_debug.get("skipped_units") or []
    )
    left_pre_merge_rows = _canonical_chunk_fusion_rows(
        left_debug.get("pre_merge_rows") or []
    )
    right_pre_merge_rows = _canonical_chunk_fusion_rows(
        right_debug.get("pre_merge_rows") or []
    )
    left_post_merge_rows = _canonical_chunk_fusion_rows(
        left_debug.get("post_merge_rows") or []
    )
    right_post_merge_rows = _canonical_chunk_fusion_rows(
        right_debug.get("post_merge_rows") or []
    )
    comparisons = {
        "ordered_units": _compare_debug_stage(
            left_ordered_units,
            right_ordered_units,
        ),
        "skipped_units": _compare_debug_stage(
            left_skipped_units,
            right_skipped_units,
        ),
        "pre_merge_rows": _compare_debug_stage(
            left_pre_merge_rows,
            right_pre_merge_rows,
        ),
        "post_merge_rows": _compare_debug_stage(
            left_post_merge_rows,
            right_post_merge_rows,
        ),
    }
    earliest_divergence = next(
        (
            {"stage": stage_name, **stage_payload}
            for stage_name, stage_payload in comparisons.items()
            if not stage_payload.get("match", False)
        ),
        None,
    )
    payload = {
        "run_ids": [run_id, other_run_id],
        "paper_id": paper_id,
        "comparisons": comparisons,
        "earliest_divergence": earliest_divergence,
        "all_match": all(item.get("match", False) for item in comparisons.values()),
    }
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    if output_path:
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered + "\n", encoding="utf-8")
    _safe_print(rendered)
    return payload


def _compare_debug_stage(
    left: list[dict[str, Any]], right: list[dict[str, Any]]
) -> dict[str, Any]:
    return {
        "left_count": len(left),
        "right_count": len(right),
        "left_sha256": _canonical_sha256(left),
        "right_sha256": _canonical_sha256(right),
        "match": left == right,
        "first_mismatch": _first_mismatch(left, right),
    }


def _canonical_chunk_fusion_ordered_units(
    rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    return [
        {
            "unit_order": int(row.get("unit_order") or 0),
            "block_index": row.get("block_index"),
            "section_type": str(row.get("section_type") or "OTHER"),
            "priority": int(row.get("priority") or 0),
            "heading": str(row.get("heading") or ""),
            "is_heading_only": bool(row.get("is_heading_only")),
            "skip_metadata_like": bool(row.get("skip_metadata_like")),
            "table_ref_count": len(row.get("table_refs") or []),
            "image_ref_count": len(row.get("image_refs") or []),
            "base_text_sha256": str(row.get("base_text_sha256") or ""),
            "fused_text_sha256": str(row.get("fused_text_sha256") or ""),
            "text_preview": str(row.get("text_preview") or ""),
        }
        for row in rows
    ]


def _canonical_chunk_fusion_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "step": str(row.get("step") or ""),
            "chunk_order": int(row.get("chunk_order") or 0),
            "chunk_type": str(row.get("chunk_type") or ""),
            "section_type": str(row.get("section_type") or "OTHER"),
            "source_heading": str(row.get("source_heading") or ""),
            "source_headings": list(row.get("source_headings") or []),
            "text_sha256": str(row.get("text_sha256") or ""),
            "text_preview": str(row.get("text_preview") or ""),
        }
        for row in rows
    ]


def _artifact_path_exists(path_str: str) -> bool:
    path = Path(path_str)
    return path.exists()


def _phase_is_reusable(manifest: dict[str, Any], phase: str) -> bool:
    if bool(manifest.get("invalid_run")):
        return False
    blocked_after_phase = str(manifest.get("blocked_after_phase") or "")
    phase_order = {"phase0": 0, "phase1": 1, "phase2": 2, "phase3": 3}
    if blocked_after_phase and phase_order.get(
        blocked_after_phase, -1
    ) >= phase_order.get(phase, -1):
        return False
    phase_entry = manifest.get("run_phases", {}).get(phase, {})
    artifact_paths = phase_entry.get("artifact_paths") or []
    return (
        phase_entry.get("status") == "completed"
        and bool(artifact_paths)
        and all(_artifact_path_exists(path_str) for path_str in artifact_paths)
    )


def _emit_phase_resume_skip(run_id: str, phase: str, artifact_paths: list[str]) -> None:
    run_dir = Path("runs") / run_id
    setup_loggers(
        run_dir=str(run_dir),
        log_id=run_id,
        context={"phase": phase, "run_id": run_id},
    )
    log_step(f"{phase}:resume_skip", run_id=run_id, artifact_count=len(artifact_paths))
    log_data(
        f"{phase}:resume_skip",
        {
            "reason": "phase already completed; reusing authoritative snapshot",
            "artifact_paths": artifact_paths,
        },
        provider_tier="resume",
        degraded=False,
    )
    finalize_logs()


def _summarize_claim_mappings(
    *,
    claims: list[dict[str, Any]],
    relations: dict[str, Any],
    claim_ids: list[str],
) -> dict[str, Any]:
    claims_by_id = {claim.get("claim_id"): claim for claim in claims}
    mappings: dict[str, Any] = {}
    relation_items = relations.get("items", []) or []
    paper_pairs = relations.get("candidate_coverage", {}).get("paper_pairs", []) or []
    for claim_id in claim_ids:
        claim = claims_by_id.get(claim_id)
        mapping: dict[str, Any] = {
            "present": claim is not None,
            "selected_relations": [],
            "blocked_examples": [],
        }
        if claim is not None:
            mapping.update(
                {
                    "paper_id": claim.get("paper_id"),
                    "claim_text": claim.get("claim_text"),
                    "claim_type": claim.get("claim_type"),
                    "relation_authority_lane": claim.get("relation_authority_lane"),
                    "relation_authority_category": claim.get(
                        "relation_authority_category"
                    ),
                    "relation_authority_phase2_reviewable": claim.get(
                        "relation_authority_phase2_reviewable"
                    ),
                }
            )
        for item in relation_items:
            if claim_id not in {
                item.get("source_claim_id"),
                item.get("target_claim_id"),
            }:
                continue
            mapping["selected_relations"].append(
                {
                    "pair_id": item.get("pair_id"),
                    "relation": item.get("relation"),
                    "paper_pair": item.get("paper_pair"),
                    "counterpart_claim_id": item.get("target_claim_id")
                    if item.get("source_claim_id") == claim_id
                    else item.get("source_claim_id"),
                }
            )
        for pair in paper_pairs:
            blocked_examples = pair.get("blocked_examples", {}) or {}
            for blocked_reason, examples in blocked_examples.items():
                for example in examples or []:
                    source = example.get("source", {}) or {}
                    target = example.get("target", {}) or {}
                    if claim_id not in {source.get("claim_id"), target.get("claim_id")}:
                        continue
                    other = target if source.get("claim_id") == claim_id else source
                    mapping["blocked_examples"].append(
                        {
                            "blocked_reason": blocked_reason,
                            "paper_pair": pair.get("paper_pair"),
                            "pair_id": example.get("pair_id"),
                            "counterpart_claim_id": other.get("claim_id"),
                            "counterpart_authority_lane": other.get("authority_lane"),
                            "counterpart_authority_category": other.get(
                                "authority_category"
                            ),
                        }
                    )
        mapping["selected_relation_count"] = len(mapping["selected_relations"])
        mapping["blocked_example_count"] = len(mapping["blocked_examples"])
        mappings[claim_id] = mapping
    return mappings


def _paper_pair_key(left_paper_id: str, right_paper_id: str) -> str:
    return " <-> ".join(sorted((left_paper_id, right_paper_id)))


def _is_nearest_pair_reviewable(claim: dict[str, Any]) -> bool:
    lane = str(claim.get("relation_authority_lane") or "")
    category = str(claim.get("relation_authority_category") or "")
    return lane in {"authoritative_included", "triage_reviewable"} or category in {
        "authoritative_included",
        "needs_authoritative_triage",
    }


def _build_nearest_pair_audit(
    claims: list[dict[str, Any]],
    *,
    limit_per_paper_pair: int = 5,
) -> dict[str, Any]:
    records = [
        build_claim_record(str(claim.get("paper_id") or ""), claim)
        for claim in claims
        if _is_nearest_pair_reviewable(claim)
    ]
    by_paper_pair: dict[str, list[dict[str, Any]]] = {}
    for index, left in enumerate(records):
        for right in records[index + 1 :]:
            if left["paper_id"] == right["paper_id"]:
                continue
            paper_pair = _paper_pair_key(left["paper_id"], right["paper_id"])
            seed_ok, seed_detail = explain_candidate_seed(left, right)
            viable, viability_detail = explain_relation_viability(left, right)
            similarity = score_claim_pair(left, right)
            by_paper_pair.setdefault(paper_pair, []).append(
                {
                    "pair_id": " <-> ".join(
                        sorted((left["claim_id"], right["claim_id"]))
                    ),
                    "source": {
                        "claim_id": left["claim_id"],
                        "paper_id": left["paper_id"],
                        "claim_type": left["claim"].get("claim_type"),
                        "direction": left["claim"].get("direction"),
                        "authority_lane": left.get("relation_authority_lane", ""),
                        "authority_category": left.get(
                            "relation_authority_category", ""
                        ),
                        "theme_bucket": left["theme_bucket"],
                        "claim_text": left["claim"].get("claim_text"),
                    },
                    "target": {
                        "claim_id": right["claim_id"],
                        "paper_id": right["paper_id"],
                        "claim_type": right["claim"].get("claim_type"),
                        "direction": right["claim"].get("direction"),
                        "authority_lane": right.get("relation_authority_lane", ""),
                        "authority_category": right.get(
                            "relation_authority_category", ""
                        ),
                        "theme_bucket": right["theme_bucket"],
                        "claim_text": right["claim"].get("claim_text"),
                    },
                    "shared_surface": {
                        "shared_drugs": seed_detail.get("shared_drugs", []),
                        "shared_anchors": seed_detail.get("shared_anchors", []),
                        "shared_topics": seed_detail.get("shared_topics", []),
                        "same_theme": bool(seed_detail.get("same_theme")),
                        "token_overlap": float(seed_detail.get("token_overlap") or 0.0),
                        "sequence_score": float(
                            seed_detail.get("sequence_score") or 0.0
                        ),
                        "similarity": round(similarity, 3),
                    },
                    "candidate_seed": {
                        "reviewable": seed_ok,
                        "blocked_reason": str(
                            seed_detail.get("blocked_reason")
                            or ("" if seed_ok else "candidate_seed_failed")
                        ),
                    },
                    "relation_viability": {
                        "viable": viable,
                        "blocked_reason": str(
                            viability_detail.get("blocked_reason")
                            or ("" if viable else "relation_viability_failed")
                        ),
                    },
                }
            )
    ordered_pairs = {}
    for paper_pair, items in sorted(by_paper_pair.items()):
        ordered = sorted(
            items,
            key=lambda item: (
                -float(item["shared_surface"]["similarity"]),
                -float(item["shared_surface"]["token_overlap"]),
                -float(item["shared_surface"]["sequence_score"]),
                item["pair_id"],
            ),
        )
        ordered_pairs[paper_pair] = {
            "reviewable_claim_pair_count": len(items),
            "nearest_pairs": ordered[:limit_per_paper_pair],
        }
    return {
        "reviewable_claim_count": len(records),
        "paper_pairs": ordered_pairs,
    }


def run_authoritative_snapshot(
    run_id: str,
    claim_ids: list[str] | None = None,
    output_path: str | None = None,
    nearest_pair_limit: int = 5,
) -> dict[str, Any]:
    manifest = load_manifest(run_id)
    with connect_database() as connection:
        phase1_snapshot = Phase1Repository.load_authoritative_phase1_snapshot(
            connection,
            run_id=run_id,
            paper_ids=[paper["paper_id"] for paper in manifest.get("papers", [])],
        )
        _graph, relations, _confidence = Phase2Repository.load_phase2_authority(
            connection, run_id=run_id
        )
        phase3_clusters, _matrix, _controversy = Phase3Repository.load_phase3_authority(
            connection, run_id=run_id
        )
        final_output = (
            Phase3Repository.load_final_report(connection, run_id=run_id) or {}
        )
    claims = phase1_snapshot.get("final_claims", [])
    category_counts: dict[str, int] = {}
    lane_counts: dict[str, int] = {}
    for claim in claims:
        category = str(claim.get("relation_authority_category") or "unknown")
        lane = str(claim.get("relation_authority_lane") or "unknown")
        category_counts[category] = category_counts.get(category, 0) + 1
        lane_counts[lane] = lane_counts.get(lane, 0) + 1
    payload = {
        "run_id": run_id,
        "snapshot_binding": {
            "run_manifest_updated_at": manifest.get("updated_at"),
            "phase2_generated_at": relations.get("generated_at"),
            "phase3_generated_at": phase3_clusters.get("generated_at"),
            "final_output_generated_at": final_output.get("generated_at"),
            "artifact_paths": {
                "run_manifest": str(manifest.get("workspace_root") or "")
                + "/run_manifest.json",
                "db_phase1_authority": "phase1.final_claims_semantic_deduplication",
                "db_phase2_authority": "phase2.cross_paper_relations_cross_paper_relation_judgement",
                "db_phase3_authority": "phase3.final_reports_final_report_assembly",
            },
        },
        "counts": {
            "final_claim_count": len(claims),
            "context_claim_count": len(phase1_snapshot.get("context_claims", [])),
            "final_release_check_count": len(
                phase1_snapshot.get("final_release_checks", [])
            ),
            "relation_authority_category_counts": category_counts,
            "relation_authority_lane_counts": lane_counts,
            "candidate_pair_count": relations.get("summary", {}).get(
                "candidate_pair_count", 0
            ),
            "relation_count": relations.get("summary", {}).get("relation_count", 0),
            "cluster_count": phase3_clusters.get("summary", {}).get("cluster_count", 0),
            "linked_relation_count": phase3_clusters.get("summary", {}).get(
                "linked_relation_count", 0
            ),
            "independent_relation_count": phase3_clusters.get("summary", {}).get(
                "independent_relation_count", 0
            ),
            "multi_paper_cluster_ratio": phase3_clusters.get("summary", {}).get(
                "multi_paper_cluster_ratio", 0.0
            ),
            "authoritative_synthesis_coverage_ratio": phase3_clusters.get(
                "gate_summary", {}
            ).get("authoritative_synthesis_coverage_ratio", 0.0),
            "authoritative_linked_claim_count": phase3_clusters.get(
                "gate_summary", {}
            ).get("authoritative_linked_claim_count", 0),
            "authoritative_unlinked_claim_count": phase3_clusters.get(
                "gate_summary", {}
            ).get("authoritative_unlinked_claim_count", 0),
        },
        "paper_pair_blocked_reasons": {
            pair.get("paper_pair"): {
                "selected_candidate_count": pair.get("selected_candidate_count", 0),
                "reviewable_candidate_count": pair.get("reviewable_candidate_count", 0),
                "blocked_reasons": pair.get("blocked_reasons", {}),
            }
            for pair in relations.get("candidate_coverage", {}).get("paper_pairs", [])
            or []
        },
        "cross_paper_contract": final_output.get("cross_paper_contract", {}),
        "nearest_pair_audit": _build_nearest_pair_audit(
            claims,
            limit_per_paper_pair=nearest_pair_limit,
        ),
        "claim_mappings": _summarize_claim_mappings(
            claims=claims,
            relations=relations,
            claim_ids=claim_ids or [],
        ),
    }
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    if output_path:
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered + "\n", encoding="utf-8")
    _safe_print(rendered)
    return payload


def run_provider_summary() -> dict[str, Any]:
    payload = manifest_provider_summary(load_config())
    _safe_print(json.dumps(payload, ensure_ascii=False, indent=2))
    return payload


def run_embedding_live_probe(
    sample_text: str = "embedding live probe",
) -> dict[str, Any]:
    config = load_config()
    group_payload = config.get("groups", {}).get("EMBEDDING", {})
    payload = {
        "group": "EMBEDDING",
        "binding": describe_runtime_binding(group_payload),
    }
    try:
        vectors, route, stats = embed_texts(
            [sample_text],
            config_groups=config.get("groups"),
            timeout_sec=30,
            batch_size=1,
            allow_hash_fallback=False,
        )
        payload.update(
            {
                "ok": True,
                "route": route,
                "stats": stats,
                "vector_dimensions": len(vectors[0]) if vectors else 0,
            }
        )
    except EmbeddingQualityError as exc:
        payload.update(
            {
                "ok": False,
                "error": str(exc),
                "route": exc.route,
                "stats": exc.stats,
            }
        )
    _safe_print(json.dumps(payload, ensure_ascii=False, indent=2))
    return payload


def run_db_check_config() -> dict[str, Any]:
    payload = summarize_database_runtime_config()
    validate_input(payload, "db-runtime-config", strict=True)
    _safe_print(json.dumps(payload, ensure_ascii=False, indent=2))
    return payload


def run_db_migrations(*, apply: bool = False) -> dict[str, Any]:
    payload = build_migration_plan()
    if apply:
        with connect_database() as connection:
            payload = {**payload, "applied_versions": apply_migrations(connection)}
    validate_input(
        {key: value for key, value in payload.items() if key != "applied_versions"},
        "db-migration-plan",
        strict=True,
    )
    _safe_print(json.dumps(payload, ensure_ascii=False, indent=2))
    return payload


def run_db_foundation_status() -> dict[str, Any]:
    migration_plan = build_migration_plan()
    validate_input(migration_plan, "db-migration-plan", strict=True)
    payload = {
        "group": "G1 db-foundation",
        "database_config": summarize_database_runtime_config(),
        "migration_plan": migration_plan,
        "repository_surfaces": [
            MetaRepository.describe_surface(),
            Phase0Repository.describe_surface(),
            Phase1Repository.describe_surface(),
            VectorRepository.describe_surface(),
            Phase2Repository.describe_surface(),
            Phase3Repository.describe_surface(),
        ],
        "snapshot_inversion": {
            "runtime_source_of_truth_target": "PostgreSQL only",
            "current_run_manifest_role": "run manifest is a debug snapshot/resume projection only; authoritative phase transfer must use PostgreSQL object tables",
            "db_projection_helper": "paper_claim_graph.db.snapshot.build_run_snapshot_projection",
            "legacy_bridge_helper": "paper_claim_graph.db.snapshot.build_legacy_manifest_snapshot_metadata",
        },
    }
    validate_input(payload, "db-foundation-status", strict=True)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return payload


def _write_phase0_artifacts(
    *,
    paper_dir: Path,
    text_payload: dict[str, Any],
    visuals_payload: dict[str, Any],
    prepared_markdown: str,
) -> list[str]:
    text_path = paper_dir / "text.json"
    visuals_path = paper_dir / "visuals.json"
    prepared_path = paper_dir / "prepared.md"
    _write_validated_json(text_path, text_payload, "phase0-text")
    _write_validated_json(visuals_path, visuals_payload, "phase0-visuals")
    _write_validated_markdown(prepared_path, prepared_markdown)
    return [_as_posix(text_path), _as_posix(visuals_path), _as_posix(prepared_path)]


def _ensure_phase0_artifacts_available(
    *, run_id: str, run_dir: Path, paper_id: str
) -> tuple[Path, Path, Path]:
    paper_dir = run_dir / "papers" / paper_id / "phase0"
    text_path = paper_dir / "text.json"
    visuals_path = paper_dir / "visuals.json"
    prepared_path = paper_dir / "prepared.md"
    if text_path.exists() and visuals_path.exists() and prepared_path.exists():
        return text_path, visuals_path, prepared_path

    with connect_database() as connection:
        projection = Phase0Repository.load_phase0_projection(
            connection, run_id=run_id, paper_id=paper_id
        )
    if projection is None:
        missing = [
            str(path)
            for path in (text_path, visuals_path, prepared_path)
            if not path.exists()
        ]
        raise FileNotFoundError(
            f"Phase0 artifacts missing and DB projection unavailable for run_id={run_id} paper_id={paper_id}: {missing}"
        )

    text_payload = dict(projection.get("text_payload") or {})
    visuals_payload = dict(projection.get("visuals_payload") or {})
    prepared_markdown = str(projection.get("prepared_markdown") or "")
    chunk_payload = dict(projection.get("chunk_payload") or {})
    _write_phase0_artifacts(
        paper_dir=paper_dir,
        text_payload=text_payload,
        visuals_payload=visuals_payload,
        prepared_markdown=prepared_markdown,
    )
    _export_phase0_prd_tree(
        run_dir,
        paper_id=paper_id,
        text_payload=text_payload,
        visuals_payload=visuals_payload,
        chunk_payload=chunk_payload,
    )
    return text_path, visuals_path, prepared_path


def _persist_phase0_db_projection(
    *,
    text_payload: dict[str, Any],
    visuals_payload: dict[str, Any],
    chunk_payload: dict[str, Any],
    prepared_markdown: str,
    phase0_gate: dict[str, Any],
    artifact_paths: list[str],
) -> dict[str, Any]:
    with connect_database() as connection:
        Phase0Repository.store_phase0_paper(
            connection,
            text_payload=text_payload,
            visuals_payload=visuals_payload,
            chunk_payload=chunk_payload,
            prepared_markdown=prepared_markdown,
            phase0_gate=phase0_gate,
            artifact_paths=artifact_paths,
        )
        projection = Phase0Repository.load_phase0_projection(
            connection,
            run_id=text_payload["run_id"],
            paper_id=text_payload["paper_id"],
        )
        if projection is None:
            raise RuntimeError(
                f"Phase0 DB projection missing after write for paper_id={text_payload['paper_id']}"
            )
        snapshot_payload = build_phase0_paper_snapshot_projection(
            run_id=text_payload["run_id"],
            paper_id=text_payload["paper_id"],
            generated_at=str(text_payload.get("generated_at") or ""),
            artifact_paths=artifact_paths,
            text_payload=projection["text_payload"],
            visuals_payload=projection["visuals_payload"],
            prepared_markdown=str(projection.get("prepared_markdown") or ""),
            phase0_gate=projection.get("phase0_gate") or {},
            chunk_summary=(projection.get("chunk_payload") or {}).get("summary") or {},
        )
        with connection.cursor() as cursor:
            cursor.execute(
                MetaRepository.record_snapshot_sql(),
                {
                    "run_id": text_payload["run_id"],
                    "snapshot_name": f"phase0/{text_payload['paper_id']}",
                    "snapshot_root": str(Path(artifact_paths[0]).parents[2].as_posix())
                    if artifact_paths
                    else f"runs/{text_payload['run_id']}",
                    "authority_mode": "snapshot_only",
                    "projection_source": "structured_preprocess_tables",
                    "payload": json.dumps(snapshot_payload, ensure_ascii=False),
                },
            )
        connection.commit()
        return projection


def _phase0_authority_summary(
    *,
    paper_count: int,
    formal_db_paper_count: int,
    snapshot_paper_count: int,
    db_configured: bool,
) -> tuple[str, str]:
    if formal_db_paper_count <= 0:
        if not db_configured:
            return (
                "legacy_phase0_files",
                "DATABASE_URL is not configured; only legacy phase0 file artifacts are currently available.",
            )
        if snapshot_paper_count > 0:
            return (
                "phase0_debug_snapshots_only",
                "Per-paper phase0 debug snapshots exist, but StructuredPreprocess formal DB rows were not proven for this run; treat snapshots and runs/ files as debug projections only.",
            )
        return (
            "legacy_phase0_files",
            "Database is configured but StructuredPreprocess formal rows were not proven for this run; keep treating runs/ files as legacy outputs.",
        )
    if paper_count > 0 and formal_db_paper_count == paper_count:
        return (
            "structured_preprocess_db_authority",
            "StructuredPreprocess formal rows are present in PostgreSQL for every paper in this run; any listed snapshots or runs/ phase0 files are debug projections only.",
        )
    return (
        "mixed_phase0_authority",
        "Only part of this run is backed by proven StructuredPreprocess formal DB rows; snapshots remain debug-only and papers without formal rows stay on legacy file authority.",
    )


_PHASE0_LEGACY_DEBUG_ARTIFACT_ALIASES = {
    "text_blocks.json": "text.json",
    "raw_tables.json": "tables.json",
    "raw_images.json": "visuals.json",
}

_PHASE0_DEBUG_ONLY_OPTIONAL_ARTIFACTS = {
    "tables.json",
    "block_index.json",
    "clean_texts.json",
    "clean_images.json",
    "clean_tables.json",
    "fused_chunks.json",
    "chunk_fusion_debug.json",
    "cross_source_flags.json",
}


def _phase0_artifact_logical_name(path_value: str) -> str:
    artifact_name = Path(str(path_value or "")).name
    return _PHASE0_LEGACY_DEBUG_ARTIFACT_ALIASES.get(artifact_name, artifact_name)


def _classify_phase0_artifact_alignment(
    *, projected_artifact_paths: list[str], file_artifact_paths: list[str]
) -> dict[str, Any]:
    projected_names = {
        _phase0_artifact_logical_name(path) for path in projected_artifact_paths
    }
    file_names = {_phase0_artifact_logical_name(path) for path in file_artifact_paths}
    missing_from_snapshot = sorted(file_names - projected_names)
    extra_in_snapshot = sorted(projected_names - file_names)
    if sorted(projected_artifact_paths) == sorted(file_artifact_paths):
        return {
            "match": True,
            "status": "exact_match",
            "missing_from_snapshot": missing_from_snapshot,
            "extra_in_snapshot": extra_in_snapshot,
        }
    if not extra_in_snapshot and not missing_from_snapshot:
        return {
            "match": True,
            "status": "legacy_name_normalized",
            "missing_from_snapshot": missing_from_snapshot,
            "extra_in_snapshot": extra_in_snapshot,
        }
    if not extra_in_snapshot and set(missing_from_snapshot).issubset(
        _PHASE0_DEBUG_ONLY_OPTIONAL_ARTIFACTS
    ):
        return {
            "match": True,
            "status": "historical_debug_projection_partial",
            "missing_from_snapshot": missing_from_snapshot,
            "extra_in_snapshot": extra_in_snapshot,
        }
    return {
        "match": False,
        "status": "mismatch",
        "missing_from_snapshot": missing_from_snapshot,
        "extra_in_snapshot": extra_in_snapshot,
    }


def _phase0_artifact_match_flag(status: str | None) -> bool | None:
    if status == "exact_match":
        return True
    if status == "mismatch":
        return False
    return None


def run_phase0_status(run_id: str) -> dict[str, Any]:
    manifest_path = Path("runs") / run_id / "run_manifest.json"
    manifest = load_manifest(run_id) if manifest_path.exists() else None
    manifest_phase0_artifacts = []
    if manifest is not None:
        manifest_phase0_artifacts = [
            str(path)
            for paper in manifest.get("papers", [])
            for path in ((paper.get("phases") or {}).get("phase0") or {}).get(
                "artifact_paths", []
            )
        ]
    db_runtime = {
        **summarize_database_runtime_config(),
        "reachable": False,
        "last_error": "",
    }
    row_counts = {
        "canonical_text_nodes_physical_splitting": 0,
        "canonical_table_bundles_physical_splitting": 0,
        "canonical_image_bundles_physical_splitting": 0,
        "block_index_physical_splitting": 0,
        "clean_texts_text_cleaning": 0,
        "clean_images_image_understanding": 0,
        "clean_tables_table_structuring": 0,
        "fused_chunks_chunk_fusion": 0,
        "cross_source_flags_cross_source_validation": 0,
    }
    snapshot_names: list[str] = []
    paper_payloads: dict[str, dict[str, Any]] = {}
    snapshot_authority_modes: dict[str, str] = {}
    required_formal_tables = tuple(row_counts.keys())
    paper_table_presence: dict[str, dict[str, bool]] = {}
    formal_row_papers: set[str] = set()
    if db_runtime["configured"]:
        try:
            with connect_database() as connection:
                db_runtime["reachable"] = True
                with connection.cursor() as cursor:
                    for table_name in row_counts:
                        cursor.execute(
                            f"SELECT COUNT(*)::int FROM {table_name} WHERE run_id = %s::uuid",
                            (run_id,),
                        )
                        row_counts[table_name] = int(cursor.fetchone()[0])
                    per_table_papers: dict[str, set[str]] = {}
                    for table_name in required_formal_tables:
                        cursor.execute(
                            f"SELECT DISTINCT paper_id::text FROM {table_name} WHERE run_id = %s::uuid",
                            (run_id,),
                        )
                        per_table_papers[table_name] = {
                            str(row[0]) for row in cursor.fetchall() if row[0]
                        }
                    all_candidate_papers = sorted(
                        {
                            paper_id
                            for paper_ids in per_table_papers.values()
                            for paper_id in paper_ids
                        }
                    )
                    for paper_id in all_candidate_papers:
                        paper_table_presence[paper_id] = {
                            table_name: paper_id
                            in per_table_papers.get(table_name, set())
                            for table_name in required_formal_tables
                        }
                    formal_row_papers = {
                        paper_id
                        for paper_id, table_presence in paper_table_presence.items()
                        if all(
                            table_presence.get(table_name, False)
                            for table_name in required_formal_tables
                        )
                    }
                with connection.cursor() as cursor:
                    cursor.execute(
                        MetaRepository.load_run_snapshots_sql(), {"run_id": run_id}
                    )
                    for (
                        snapshot_name,
                        _snapshot_root,
                        authority_mode,
                        _projection_source,
                        payload,
                        _created_at,
                    ) in cursor.fetchall():
                        snapshot_names.append(str(snapshot_name))
                        if str(snapshot_name).startswith("phase0/"):
                            snapshot_payload = _decode_jsonish_payload(payload)
                            paper_id = str(snapshot_payload.get("paper_id") or "")
                            paper_payloads[paper_id] = snapshot_payload
                            snapshot_authority_modes[paper_id] = str(
                                authority_mode or ""
                            )
        except Exception as exc:  # pragma: no cover - local DB dependent
            db_runtime["last_error"] = str(exc)
    paper_ids = sorted(
        {
            *[
                str(paper.get("paper_id") or "")
                for paper in (manifest or {}).get("papers", [])
            ],
            *[paper_id for paper_id in paper_payloads if paper_id],
        }
    )
    papers = []
    artifact_path_mismatch_papers: list[str] = []
    legacy_name_normalized_papers: list[str] = []
    historical_debug_projection_partial_papers: list[str] = []
    for paper_id in paper_ids:
        manifest_entry = next(
            (
                paper
                for paper in (manifest or {}).get("papers", [])
                if str(paper.get("paper_id") or "") == paper_id
            ),
            {},
        )
        file_artifact_paths = [
            str(path)
            for path in ((manifest_entry.get("phases") or {}).get("phase0") or {}).get(
                "artifact_paths", []
            )
        ]
        snapshot_payload = paper_payloads.get(paper_id, {})
        projected_artifact_paths = [
            str(item) for item in snapshot_payload.get("artifact_paths", [])
        ]
        artifact_alignment = (
            _classify_phase0_artifact_alignment(
                projected_artifact_paths=projected_artifact_paths,
                file_artifact_paths=file_artifact_paths,
            )
            if snapshot_payload
            else None
        )
        artifact_alignment_status = (
            artifact_alignment["status"] if artifact_alignment is not None else None
        )
        artifact_paths_match = _phase0_artifact_match_flag(artifact_alignment_status)
        if artifact_alignment_status == "legacy_name_normalized":
            legacy_name_normalized_papers.append(paper_id)
        if artifact_alignment_status == "historical_debug_projection_partial":
            historical_debug_projection_partial_papers.append(paper_id)
        if artifact_alignment_status == "mismatch":
            artifact_path_mismatch_papers.append(paper_id)
        formal_rows_present = paper_id in formal_row_papers
        formal_table_presence = paper_table_presence.get(
            paper_id,
            {table_name: False for table_name in required_formal_tables},
        )
        papers.append(
            {
                "paper_id": paper_id,
                "authority_mode": (
                    "structured_preprocess_db_authority"
                    if formal_rows_present
                    else "phase0_debug_snapshots_only"
                    if snapshot_payload
                    else "legacy_phase0_files"
                ),
                "formal_rows_present": formal_rows_present,
                "formal_table_presence": formal_table_presence,
                "snapshot_present": bool(snapshot_payload),
                "snapshot_name": f"phase0/{paper_id}" if snapshot_payload else None,
                "snapshot_authority_mode": snapshot_authority_modes.get(paper_id)
                or None,
                "projected_artifact_paths": projected_artifact_paths,
                "file_artifact_paths": file_artifact_paths,
                "artifact_paths_match": artifact_paths_match,
                "artifact_path_alignment": artifact_alignment_status,
                "missing_artifact_logical_names": (
                    artifact_alignment["missing_from_snapshot"]
                    if artifact_alignment is not None
                    else []
                ),
                "extra_artifact_logical_names": (
                    artifact_alignment["extra_in_snapshot"]
                    if artifact_alignment is not None
                    else []
                ),
                "phase0_gate_failures": [
                    str(item)
                    for item in (snapshot_payload.get("phase0_gate") or {}).get(
                        "failures", []
                    )
                ],
            }
        )
    formal_db_paper_count = sum(1 for paper in papers if paper["formal_rows_present"])
    snapshot_paper_count = sum(1 for paper in papers if paper["snapshot_present"])
    authority_mode, authority_reason = _phase0_authority_summary(
        paper_count=len(papers),
        formal_db_paper_count=formal_db_paper_count,
        snapshot_paper_count=snapshot_paper_count,
        db_configured=bool(db_runtime["configured"]),
    )
    payload = {
        "group": "G6 structured-preprocess-db-first",
        "run_id": run_id,
        "authority_mode": authority_mode,
        "authority_reason": authority_reason,
        "db_runtime": db_runtime,
        "manifest_runtime": {
            "present": manifest is not None,
            "path": manifest_path.as_posix(),
            "phase0_artifact_paths": manifest_phase0_artifacts,
        },
        "phase0_db": {
            "row_counts": row_counts,
            "snapshot_names": snapshot_names,
            "paper_count": len(papers),
            "formal_db_paper_count": formal_db_paper_count,
            "snapshot_paper_count": snapshot_paper_count,
            "legacy_file_paper_count": len(papers) - snapshot_paper_count,
            "formal_db_coverage_ratio": (
                formal_db_paper_count / len(papers) if papers else 0.0
            ),
            "snapshot_coverage_ratio": (
                snapshot_paper_count / len(papers) if papers else 0.0
            ),
            "artifact_path_mismatch_papers": artifact_path_mismatch_papers,
            "legacy_name_normalized_papers": legacy_name_normalized_papers,
            "historical_debug_projection_partial_papers": historical_debug_projection_partial_papers,
            "papers": papers,
        },
        "remaining_truth_boundary": [
            "Current proof covers StructuredPreprocess formal rows plus debug snapshot projection.",
            "This does not prove FinalClaimExtract, ClaimRelationBuild, ReportAssemble, or quality acceptance.",
            "If no StructuredPreprocess snapshot is present, do not claim runs/ phase0 files are formal authority.",
        ],
    }
    validate_input(payload, "phase0-db-status", strict=True)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return payload


def run_create(
    run_id: str | None,
    input_root: str,
    paper_limit: int | None,
    paper_id: str | None,
    paper_ids_file: str | None = None,
    paper_concurrency_limit: int | None = None,
    l1_timeout_sec: int | None = None,
    visual_timeout_sec: int | None = None,
    network_worker_limit: int | None = None,
) -> dict[str, Any]:
    run_id = run_id or new_run_id()
    papers = _load_or_seed_db_indexed_phase0_papers(
        run_id=run_id,
        input_root=input_root,
        paper_limit=paper_limit,
        paper_id=paper_id,
        paper_ids=_load_paper_ids_file(paper_ids_file),
    )
    config = load_config()
    run_dir = ensure_run_workspace(run_id)
    paper_manifest = build_paper_manifest(run_id, input_root, papers)
    paper_manifest_path = run_dir / "paper-manifest.json"
    _write_validated_json(paper_manifest_path, paper_manifest, "paper-manifest")
    manifest = create_manifest(
        run_id=run_id,
        input_root=input_root,
        provider_summary=manifest_provider_summary(config),
        paper_manifest_path=_as_posix(paper_manifest_path),
        papers=papers,
    )
    update_execution_controls(
        manifest,
        "phase0",
        {
            "paper_concurrency_limit": paper_concurrency_limit,
            "paper_ids_file": paper_ids_file,
            "l1_timeout_sec": l1_timeout_sec,
            "visual_timeout_sec": visual_timeout_sec,
            "network_worker_limit": network_worker_limit,
        },
    )
    sync_manifest_run_control(manifest)
    save_manifest(manifest)
    payload = get_run_control_status(run_id)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return payload


def _seed_upstream_authority_for_phase0(
    *,
    run_id: str,
    input_root: str,
    paper_limit: int | None,
    paper_id: str | None,
    paper_ids: list[str] | None,
) -> dict[str, Any]:
    from server.orchestrator.pipeline import ArchitectAdditionPipeline

    pipeline = ArchitectAdditionPipeline.build(
        paper_assets_root=Path(input_root), repository_mode="postgres"
    )
    query = paper_id or (paper_ids[0] if paper_ids else "")
    return pipeline.seed_upstream_authority(
        run_id=run_id,
        query=query,
        paper_limit=paper_limit,
        prefer_paper_id=paper_id,
        paper_ids=paper_ids,
    )


def _load_db_indexed_phase0_papers(
    *,
    run_id: str,
    paper_limit: int | None,
    paper_id: str | None,
    paper_ids: list[str] | None,
) -> list[dict[str, Any]]:
    from server.infrastructure.clients.mineru_client import LocalMineruBundleClient
    from server.infrastructure.storage.paper_assets import PaperAssetWorkspace

    workspace = PaperAssetWorkspace.from_settings()
    bundle_client = LocalMineruBundleClient(workspace)
    filters = ["links.run_id = %s::uuid"]
    params: list[Any] = [run_id]
    if paper_id:
        filters.append("links.paper_id = %s::uuid")
        params.append(paper_id)
    if paper_ids:
        filters.append("links.paper_id::text = ANY(%s)")
        params.append(paper_ids)
    limit_sql = ""
    if paper_limit:
        limit_sql = " LIMIT %s"
        params.append(paper_limit)
    sql = f"""
        SELECT
            links.paper_id::text,
            bundles.workspace_path,
            COALESCE(contents.pdf_object_key, '') AS content_path,
            COALESCE(bundles.image_count, 0) AS image_count
        FROM run_paper_links_paper_retrieval AS links
        JOIN parse_bundles_mineru_structured_extraction AS bundles
          ON bundles.paper_id = links.paper_id
        LEFT JOIN paper_contents_content_acquisition AS contents
          ON contents.paper_id = links.paper_id
        WHERE {" AND ".join(filters)}
        ORDER BY links.retrieval_rank ASC, links.created_at ASC
        {limit_sql}
    """
    with connect_database() as connection, connection.cursor() as cursor:
        cursor.execute(sql, params)
        rows = cursor.fetchall()
    papers: list[dict[str, Any]] = []
    for paper_id_value, workspace_path, content_path, image_count in rows:
        parse_root = Path(str(workspace_path))
        paper_root = parse_root.parent.parent
        bundle_client.inspect_bundle(str(paper_id_value))
        papers.append(
            {
                "paper_id": str(paper_id_value),
                "parse_bundle": {
                    "workspace_path": _as_posix(parse_root),
                    "content_path": str(content_path or ""),
                },
                "input_paths": {
                    "content_path": str(
                        content_path
                        or _as_posix(paper_root / "content" / "content.json")
                    ),
                    "markdown_path": _as_posix(parse_root / "full.md"),
                    "layout_path": _as_posix(parse_root / "layout.json"),
                    "parse_manifest_path": _as_posix(
                        workspace.parse_manifest_path(str(paper_id_value))
                    ),
                    "images_dir": _as_posix(parse_root / "images"),
                },
                "image_count": int(image_count or 0),
            }
        )
    return papers


def _load_or_seed_db_indexed_phase0_papers(
    *,
    run_id: str,
    input_root: str,
    paper_limit: int | None,
    paper_id: str | None,
    paper_ids: list[str] | None,
) -> list[dict[str, Any]]:
    papers = _load_db_indexed_phase0_papers(
        run_id=run_id,
        paper_limit=paper_limit,
        paper_id=paper_id,
        paper_ids=paper_ids,
    )
    if papers:
        return papers
    _seed_upstream_authority_for_phase0(
        run_id=run_id,
        input_root=input_root,
        paper_limit=paper_limit,
        paper_id=paper_id,
        paper_ids=paper_ids,
    )
    papers = _load_db_indexed_phase0_papers(
        run_id=run_id,
        paper_limit=paper_limit,
        paper_id=paper_id,
        paper_ids=paper_ids,
    )
    if not papers:
        raise FileNotFoundError(
            f"No DB-indexed parse authority found for run_id={run_id}"
        )
    return papers


def run_status(run_id: str) -> dict[str, Any]:
    payload = get_run_control_status(run_id)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return payload


def run_resume_plan(run_id: str) -> dict[str, Any]:
    payload = get_run_resume_plan(run_id)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return payload


def _write_validated_json(path: Path, payload: Any, schema_name: str):
    validate_input(payload, schema_name, strict=True)
    save_json(path, payload)
    validate_file(path, schema_name, strict=True)


def _write_validated_markdown(path: Path, markdown_text: str):
    validate_prepared_markdown(markdown_text, strict=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(markdown_text, encoding="utf-8")


def _write_text(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _safe_filename(value: Any) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", str(value or "")).strip("_") or "item"


def _export_phase0_prd_tree(
    run_dir: Path,
    *,
    paper_id: str,
    text_payload: dict[str, Any],
    visuals_payload: dict[str, Any],
    chunk_payload: dict[str, Any],
    chunk_fusion_debug_payload: dict[str, Any] | None = None,
    block_index_items: list[dict[str, Any]] | None = None,
    cross_source_flag_items: list[dict[str, Any]] | None = None,
) -> list[str]:
    phase0_paper_dir = run_dir / "phase0" / "papers" / paper_id
    text_path = phase0_paper_dir / "text.json"
    tables_path = phase0_paper_dir / "tables.json"
    visuals_path = phase0_paper_dir / "visuals.json"
    block_index_path = phase0_paper_dir / "block_index.json"
    clean_texts_path = phase0_paper_dir / "clean_texts.json"
    clean_images_path = phase0_paper_dir / "clean_images.json"
    clean_tables_path = phase0_paper_dir / "clean_tables.json"
    fused_chunks_path = phase0_paper_dir / "fused_chunks.json"
    chunk_fusion_debug_path = phase0_paper_dir / "chunk_fusion_debug.json"
    cross_source_flags_path = phase0_paper_dir / "cross_source_flags.json"
    _write_validated_json(text_path, text_payload, "phase0-text")
    save_json(
        tables_path,
        {
            "run_id": text_payload["run_id"],
            "paper_id": paper_id,
            "items": text_payload.get("tables", []),
        },
    )
    _write_validated_json(visuals_path, visuals_payload, "phase0-visuals")
    save_json(
        block_index_path,
        {
            "run_id": text_payload["run_id"],
            "paper_id": paper_id,
            "items": block_index_items or [],
        },
    )
    _write_validated_json(clean_texts_path, text_payload, "phase0-text")
    _write_validated_json(clean_images_path, visuals_payload, "phase0-visuals")
    save_json(
        clean_tables_path,
        {
            "run_id": text_payload["run_id"],
            "paper_id": paper_id,
            "items": text_payload.get("tables", []),
        },
    )
    save_json(fused_chunks_path, chunk_payload)
    if chunk_fusion_debug_payload is not None:
        save_json(chunk_fusion_debug_path, chunk_fusion_debug_payload)
    save_json(
        cross_source_flags_path,
        {
            "run_id": text_payload["run_id"],
            "paper_id": paper_id,
            "items": cross_source_flag_items or [],
        },
    )
    return [
        _as_posix(text_path),
        _as_posix(tables_path),
        _as_posix(visuals_path),
        _as_posix(block_index_path),
        _as_posix(clean_texts_path),
        _as_posix(clean_images_path),
        _as_posix(clean_tables_path),
        _as_posix(fused_chunks_path),
        *(
            [_as_posix(chunk_fusion_debug_path)]
            if chunk_fusion_debug_payload is not None
            else []
        ),
        _as_posix(cross_source_flags_path),
    ]


def _export_phase1_prd_tree(
    run_dir: Path,
    manifest: dict[str, Any],
    dumped_extraction_payloads: dict[str, dict[str, Any]],
    dumped_phase1_artifacts: dict[str, dict[str, Any]],
) -> list[str]:
    artifact_paths: list[str] = []
    phase1a_root = run_dir / "phase1a"
    all_raw_claims: list[dict[str, Any]] = []
    for paper in manifest["papers"]:
        paper_id = paper["paper_id"]
        payload = dumped_extraction_payloads[paper_id]
        raw_claims_path = phase1a_root / "papers" / paper_id / "raw_claims.json"
        raw_claims_payload = {
            "run_id": manifest["run_id"],
            "paper_id": paper_id,
            "phase": "phase1a",
            "generated_at": payload.get("generated_at"),
            "items": [
                _formalize_phase1_raw_claim_row(row)
                for row in (payload.get("raw_claims") or payload.get("claims") or [])
            ],
            "summary": {
                "claim_count": len(
                    payload.get("raw_claims") or payload.get("claims") or []
                )
            },
            "authority": payload.get("authority"),
        }
        save_json(raw_claims_path, raw_claims_payload)
        artifact_paths.append(_as_posix(raw_claims_path))
        all_raw_claims.extend(raw_claims_payload["items"])
    all_raw_claims_path = phase1a_root / "all_raw_claims.json"
    save_json(
        all_raw_claims_path,
        {
            "run_id": manifest["run_id"],
            "phase": "phase1a",
            "items": all_raw_claims,
            "summary": {"claim_count": len(all_raw_claims)},
        },
    )
    artifact_paths.append(_as_posix(all_raw_claims_path))

    phase1b = dumped_phase1_artifacts["phase1b"]
    save_json(
        run_dir / "phase1b" / "cross_clusters.json", phase1b.get("cross_clusters", [])
    )
    save_json(run_dir / "phase1b" / "cross_arbitration.json", phase1b)
    save_json(
        run_dir / "phase1b" / "coverage" / "gap_chunks.json",
        phase1b.get("coverage_gaps", []),
    )
    save_json(
        run_dir / "phase1b" / "coverage" / "supplement_claims.json",
        phase1b.get("supplement_claims", []),
    )
    for recall in phase1b.get("cluster_recalls", []):
        save_json(
            run_dir
            / "phase1b"
            / "cluster_recalls"
            / f"cluster_{_safe_filename(recall.get('cluster_id', 'unknown'))}.json",
            recall,
        )
    artifact_paths.extend(
        [
            _as_posix(run_dir / "phase1b" / "cross_clusters.json"),
            _as_posix(run_dir / "phase1b" / "cross_arbitration.json"),
        ]
    )

    phase1c = dumped_phase1_artifacts["phase1c"]
    save_json(
        run_dir / "phase1c" / "merged_claims.json", phase1c.get("merged_claims", [])
    )
    save_json(
        run_dir / "phase1c" / "evidences.json",
        {
            paper["paper_id"]: dumped_extraction_payloads[paper["paper_id"]].get(
                "raw_evidences", []
            )
            for paper in manifest["papers"]
        },
    )
    save_json(
        run_dir / "phase1c" / "entities.json",
        {
            paper["paper_id"]: dumped_extraction_payloads[paper["paper_id"]].get(
                "raw_entities", []
            )
            for paper in manifest["papers"]
        },
    )
    artifact_paths.extend([_as_posix(run_dir / "phase1c" / "merged_claims.json")])

    phase1n = dumped_phase1_artifacts.get("phase1n") or {}
    phase1d = dumped_phase1_artifacts["phase1d"]
    required_phase1n_keys = ["normalized_claims", "entity_registry"]
    missing_phase1n_keys = [key for key in required_phase1n_keys if key not in phase1n]
    if missing_phase1n_keys:
        raise RuntimeError(
            "Phase1 PRD export missing normalization lifecycle layers: "
            f"{missing_phase1n_keys}"
        )
    required_phase1d_keys = ["reviewed_claims", "reviewed_evidences", "final_claims"]
    missing_phase1d_keys = [key for key in required_phase1d_keys if key not in phase1d]
    if missing_phase1d_keys:
        raise RuntimeError(
            "Phase1 PRD export missing review/final lifecycle layers: "
            f"{missing_phase1d_keys}"
        )
    reviewed_claims = phase1d.get("reviewed_claims", [])
    reviewed_evidences = phase1d.get("reviewed_evidences", [])
    final_claims_only = phase1d.get("final_claims", [])
    entity_registry = phase1n.get("entity_registry", [])
    save_json(
        run_dir / "phase1n" / "normalized_claims.json",
        {
            "items": phase1n.get("normalized_claims", []),
            "generated_at": phase1n.get("generated_at"),
            "summary": {"claim_count": len(phase1n.get("normalized_claims", []))},
        },
    )
    save_json(
        run_dir / "phase1n" / "entity_registry.json",
        {"items": entity_registry, "summary": {"entity_count": len(entity_registry)}},
    )
    save_json(
        run_dir / "phase1n" / "normalization_log.json",
        {
            "items": phase1n.get("normalization_log", []),
            "summary": {"count": len(phase1n.get("normalization_log", []))},
        },
    )

    save_json(
        run_dir / "phase1d" / "review_results.json", phase1d.get("review_results", [])
    )
    save_json(
        run_dir / "phase1d" / "reviewed_claims.json",
        {
            "items": reviewed_claims,
            "generated_at": phase1d.get("authority", {}).get("generated_at"),
            "summary": {"claim_count": len(reviewed_claims)},
        },
    )
    save_json(
        run_dir / "phase1d" / "reviewed_evidences.json",
        {
            "items": reviewed_evidences,
            "generated_at": phase1d.get("generated_at"),
            "summary": {"evidence_count": len(reviewed_evidences)},
        },
    )
    save_json(
        run_dir / "phase1d" / "review_notes.json", phase1d.get("review_notes", [])
    )
    save_json(
        run_dir / "phase1d" / "paper_profiles.json",
        {
            "items": phase1d.get("paper_profiles", []),
            "summary": {"paper_count": len(phase1d.get("paper_profiles", []))},
        },
    )
    save_json(
        run_dir / "phase1d" / "final_release_checks.json",
        {
            "items": phase1d.get("final_release_checks", []),
            "summary": {
                "count": len(phase1d.get("final_release_checks", [])),
                "ready_count": sum(
                    1
                    for item in phase1d.get("final_release_checks", [])
                    if item.get("ready_for_final")
                ),
            },
        },
    )
    save_json(
        run_dir / "phase1d" / "context_claims.json",
        {
            "items": phase1d.get("context_claims", []),
            "summary": {"claim_count": len(phase1d.get("context_claims", []))},
        },
    )
    save_json(
        run_dir / "phase1d" / "context_evidences.json",
        {
            "items": phase1d.get("context_evidences", []),
            "summary": {"evidence_count": len(phase1d.get("context_evidences", []))},
        },
    )
    artifact_paths.extend([_as_posix(run_dir / "phase1d" / "reviewed_claims.json")])

    save_json(
        run_dir / "phase1f" / "final_claims.json",
        {
            "items": final_claims_only,
            "generated_at": phase1d.get("authority", {}).get("generated_at"),
            "authority": phase1d.get("authority", {}),
            "summary": {"claim_count": len(final_claims_only)},
        },
    )
    save_json(run_dir / "phase1f" / "dedup_candidates.json", [])
    save_json(run_dir / "phase1f" / "dedup_decisions.json", [])
    save_json(run_dir / "phase1f" / "deduplication_log.json", [])
    artifact_paths.append(_as_posix(run_dir / "phase1f" / "final_claims.json"))
    return artifact_paths


def _export_phase2_prd_tree(
    run_dir: Path, dumped_phase2_artifacts: dict[str, dict[str, Any]]
) -> list[str]:
    graph = dumped_phase2_artifacts["graph"]
    relations = dumped_phase2_artifacts["relations"]
    confidence = dumped_phase2_artifacts["confidence"]
    nodes_path = run_dir / "phase2" / "graph" / "nodes.json"
    edges_path = run_dir / "phase2" / "graph" / "edges.json"
    graphml_path = run_dir / "phase2" / "graph" / "graph.graphml"
    relations_path = run_dir / "phase2" / "cross_paper_relations.json"
    confidence_path = run_dir / "phase2" / "confidence_scores.json"
    propagation_log_path = run_dir / "phase2" / "propagation_log.json"
    robustness_path = run_dir / "phase2" / "robustness_check.json"
    save_json(nodes_path, graph.get("nodes", []))
    save_json(edges_path, graph.get("edges", []))
    _write_text(graphml_path, "<graphml><!-- projection placeholder --></graphml>\n")
    save_json(relations_path, relations)
    save_json(confidence_path, confidence)
    save_json(propagation_log_path, confidence.get("propagation", {}))
    save_json(robustness_path, confidence.get("robustness_checks", {}))
    return [
        _as_posix(nodes_path),
        _as_posix(edges_path),
        _as_posix(relations_path),
        _as_posix(confidence_path),
    ]


def _export_phase3_prd_tree(
    run_dir: Path,
    *,
    manifest: dict[str, Any],
    dumped_phase3_artifacts: dict[str, dict[str, Any]],
    final_report_text: str,
) -> list[str]:
    clusters = dumped_phase3_artifacts["clusters"]
    matrix = dumped_phase3_artifacts["matrix"]
    report = dumped_phase3_artifacts["controversy-report"]
    review_report = dumped_phase3_artifacts["review-report"]
    final_output = dumped_phase3_artifacts["final-output"]
    claim_clusters_path = run_dir / "phase3" / "claim_clusters.json"
    comparison_matrix_path = run_dir / "phase3" / "comparison_matrix.txt"
    summary_path = run_dir / "phase3" / "summary.txt"
    final_report_path = run_dir / "phase3" / "final_report.txt"
    relation_lookup: dict[str, list[dict[str, Any]]] = {}
    for relation in final_output.get("cross_paper_relations", []):
        cluster_id = next(
            (
                cluster.get("cluster_id")
                for cluster in clusters.get("clusters", [])
                if relation.get("source_claim_id") in (cluster.get("claim_ids") or [])
                or relation.get("target_claim_id") in (cluster.get("claim_ids") or [])
            ),
            None,
        )
        relation_lookup.setdefault(str(cluster_id or "unlinked"), []).append(relation)
    save_json(claim_clusters_path, clusters)
    for cluster in clusters.get("clusters", []):
        detail_path = (
            run_dir
            / "phase3"
            / "cluster_details"
            / f"cluster_{cluster.get('cluster_id')}.json"
        )
        save_json(detail_path, cluster)
        section_path = (
            run_dir
            / "phase3"
            / "report_sections"
            / f"section_{cluster.get('cluster_id')}.txt"
        )
        _write_text(
            section_path,
            render_cluster_section_text(cluster, relation_lookup) + "\n",
        )
    for controversy in report.get("controversies", []):
        controversy_path = (
            run_dir
            / "phase3"
            / "controversy_sections"
            / f"controversy_{controversy.get('controversy_id')}.txt"
        )
        _write_text(
            controversy_path, json.dumps(controversy, ensure_ascii=False, indent=2)
        )
    _write_text(
        comparison_matrix_path,
        _render_matrix(
            matrix, [paper["paper_id"] for paper in manifest.get("papers", [])]
        )
        + "\n",
    )
    _write_text(
        summary_path,
        json.dumps(final_output.get("summary", {}), ensure_ascii=False, indent=2)
        + "\n",
    )
    _write_text(
        final_report_path,
        final_report_text,
    )
    return [
        _as_posix(claim_clusters_path),
        _as_posix(comparison_matrix_path),
        _as_posix(summary_path),
        _as_posix(final_report_path),
    ]


def _attach_db_projection_metadata(
    payload: dict[str, Any],
    *,
    run_id: str,
    phase: str,
    artifact_name: str,
    projection_source: str,
    generated_at: str,
    upstream_snapshots: dict[str, str] | None = None,
) -> dict[str, Any]:
    projected = dict(payload)
    authority = dict(projected.get("authority") or {})
    authority.update(
        {
            "mode": "db_projection",
            "run_id": run_id,
            "phase": phase,
            "artifact_name": artifact_name,
            "projection_source": projection_source,
            "generated_at": generated_at,
        }
    )
    if upstream_snapshots:
        authority["upstream_snapshots"] = dict(upstream_snapshots)
    projected["authority"] = authority
    return projected


def _persist_phase1_db_projection(
    *,
    run_id: str,
    generated_at: str,
    extraction_payloads_by_paper: dict[str, dict[str, Any]],
    phase1_artifacts: dict[str, dict[str, Any]],
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    with connect_database() as connection:
        Phase1Repository.store_phase1_run(
            connection,
            run_id=run_id,
            extraction_payloads_by_paper=extraction_payloads_by_paper,
            phase1_artifacts=phase1_artifacts,
        )
        connection.commit()
        dumped_extractions: dict[str, dict[str, Any]] = {}
        for paper_id in sorted(extraction_payloads_by_paper):
            payload = Phase1Repository.load_paper_extraction(
                connection, run_id=run_id, paper_id=paper_id
            )
            if payload is None:
                raise RuntimeError(
                    f"Phase1 DB projection missing after write for run_id={run_id} paper_id={paper_id}"
                )
            dumped_extractions[paper_id] = _attach_db_projection_metadata(
                payload,
                run_id=run_id,
                phase="phase1",
                artifact_name=f"paper/{paper_id}/extraction",
                projection_source="phase1.paper_extractions",
                generated_at=generated_at,
            )
        dumped_artifacts: dict[str, dict[str, Any]] = {}
        for artifact_name in sorted(phase1_artifacts):
            payload = Phase1Repository.load_graph_artifact(
                connection, run_id=run_id, artifact_name=artifact_name
            )
            if payload is None:
                raise RuntimeError(
                    f"Phase1 DB graph artifact missing after write for run_id={run_id} artifact={artifact_name}"
                )
            dumped_artifacts[artifact_name] = _attach_db_projection_metadata(
                payload,
                run_id=run_id,
                phase="phase1",
                artifact_name=f"graph/{artifact_name}",
                projection_source="phase1.graph_artifacts",
                generated_at=generated_at,
            )
        return dumped_extractions, dumped_artifacts


def _phase1_authority_failures(
    manifest: dict[str, Any], paper_routes: list[dict[str, Any]]
) -> list[str]:
    failures = [
        failure
        for paper in manifest["papers"]
        for failure in paper.get("phases", {})
        .get("phase1", {})
        .get("gate", {})
        .get("failures", [])
    ]
    if any(bool(route_result.get("degraded")) for route_result in paper_routes):
        failures.append("P1-AUTH-DEGRADED-RERUN")
    return sorted(set(failures))


def _persist_phase2_db_projection(
    *,
    run_id: str,
    generated_at: str,
    artifacts: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    with connect_database() as connection:
        Phase2Repository.store_phase2_artifacts(
            connection, run_id=run_id, artifacts=artifacts
        )
        connection.commit()
        dumped_artifacts: dict[str, dict[str, Any]] = {}
        for artifact_name in sorted(artifacts):
            payload = Phase2Repository.load_artifact(
                connection, run_id=run_id, artifact_name=artifact_name
            )
            if payload is None:
                raise RuntimeError(
                    f"Phase2 DB projection missing after write for run_id={run_id} artifact={artifact_name}"
                )
            dumped_artifacts[artifact_name] = _attach_db_projection_metadata(
                payload,
                run_id=run_id,
                phase="phase2",
                artifact_name=artifact_name,
                projection_source=(
                    "phase2.graph_nodes_graph_construction+phase2.graph_edges_graph_construction"
                    if artifact_name == "graph"
                    else (
                        "phase2.cross_paper_relations_cross_paper_relation_judgement"
                        if artifact_name == "relations"
                        else "phase2.confidence_scores_confidence_propagation"
                    )
                ),
                generated_at=generated_at,
                upstream_snapshots={
                    "phase1": "phase1.final_claims_semantic_deduplication"
                },
            )
        return dumped_artifacts


def _load_phase2_from_db(
    run_id: str,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    with connect_database() as connection:
        return Phase2Repository.load_phase2_authority(connection, run_id=run_id)


def _persist_phase3_db_projection(
    *,
    run_id: str,
    generated_at: str,
    artifacts: dict[str, dict[str, Any]],
    final_report_payload: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    with connect_database() as connection:
        Phase3Repository.store_phase3_artifacts(
            connection,
            run_id=run_id,
            artifacts=artifacts,
            final_report_payload=final_report_payload,
        )
        connection.commit()
        dumped_artifacts: dict[str, dict[str, Any]] = {}
        for artifact_name in sorted(artifacts):
            payload = Phase3Repository.load_artifact(
                connection, run_id=run_id, artifact_name=artifact_name
            )
            if payload is None:
                raise RuntimeError(
                    f"Phase3 DB projection missing after write for run_id={run_id} artifact={artifact_name}"
                )
            dumped_artifacts[artifact_name] = _attach_db_projection_metadata(
                payload,
                run_id=run_id,
                phase="phase3",
                artifact_name=artifact_name,
                projection_source=(
                    "phase3.claim_clusters_claim_cluster_building"
                    if artifact_name == "clusters"
                    else (
                        "phase3.comparison_matrix_comparison_matrix_building"
                        if artifact_name == "matrix"
                        else (
                            "phase3.controversy_reports_controversy_report_writing"
                            if artifact_name == "controversy-report"
                            else "phase3.final_reports_final_report_assembly"
                        )
                    )
                ),
                generated_at=generated_at,
                upstream_snapshots={
                    "phase1": "phase1.final_claims_semantic_deduplication",
                    "phase2": "phase2.cross_paper_relations_cross_paper_relation_judgement",
                },
            )
        return dumped_artifacts


def _split_section_paragraphs(section: dict[str, Any]) -> list[dict[str, Any]]:
    text = str(section.get("text") or "").strip()
    if not text:
        return []
    paragraphs = [item.strip() for item in re.split(r"\n\s*\n", text) if item.strip()]
    items: list[dict[str, Any]] = []
    cursor = 0
    for order, paragraph in enumerate(paragraphs, start=1):
        start = text.find(paragraph, cursor)
        if start < 0:
            start = cursor
        end = start + len(paragraph)
        cursor = end
        items.append(
            {
                "order": order,
                "cleaned_text": paragraph,
                "char_start": start,
                "char_end": end,
            }
        )
    return items


def _build_text_artifact(
    *,
    run_id: str,
    paper: dict[str, Any],
    generated_at: str,
    sections: dict[str, Any],
    tables: dict[str, Any],
) -> dict[str, Any]:
    paragraph_items: list[dict[str, Any]] = []
    section_items: list[dict[str, Any]] = []
    paragraph_counter = 0
    for section_order, section in enumerate(sections["items"], start=1):
        section_paragraph_ids: list[str] = []
        for paragraph in _split_section_paragraphs(section):
            paragraph_counter += 1
            paragraph_id = f"{paper['paper_id']}:paragraph:{paragraph_counter:04d}"
            section_paragraph_ids.append(paragraph_id)
            paragraph_items.append(
                {
                    "paragraph_id": paragraph_id,
                    "section_id": section["section_id"],
                    "section_heading": section.get("heading", ""),
                    "section_type": section.get("section_type", "OTHER"),
                    "priority": int(section.get("priority", 0) or 0),
                    "order": paragraph_counter,
                    "cleaned_text": paragraph["cleaned_text"],
                    "char_start": paragraph["char_start"],
                    "char_end": paragraph["char_end"],
                    "source_lines": list(
                        range(
                            int(section.get("start_line") or 1),
                            int(
                                section.get("end_line")
                                or section.get("start_line")
                                or 1
                            )
                            + 1,
                        )
                    ),
                }
            )
        section_items.append(
            {
                "section_id": section["section_id"],
                "heading": section.get("heading", ""),
                "heading_norm": section.get("heading_norm", ""),
                "section_type": section.get("section_type", "OTHER"),
                "priority": int(section.get("priority", 0) or 0),
                "order": section_order,
                "text": section.get("text", ""),
                "paragraph_ids": section_paragraph_ids,
                "start_line": section.get("start_line"),
                "end_line": section.get("end_line"),
                "skip_reason": section.get("skip_reason"),
            }
        )
    return {
        "run_id": run_id,
        "paper_id": paper["paper_id"],
        "phase": "phase0",
        "generated_at": generated_at,
        "source_paths": paper["input_paths"],
        "paper_meta": {
            "title": section_items[0]["heading"]
            if section_items
            else paper["paper_id"],
            "section_count": len(section_items),
        },
        "paragraphs": paragraph_items,
        "sections": section_items,
        "tables": tables["items"],
        "summary": {
            "paragraph_count": len(paragraph_items),
            "section_count": len(section_items),
            "priority_section_count": sum(
                1 for item in section_items if int(item.get("priority", 0) or 0) > 0
            ),
            "table_count": len(tables["items"]),
            "canonical_path": "text.json + visuals.json -> prepared.md",
        },
    }


def _build_visuals_artifact(
    *,
    run_id: str,
    paper: dict[str, Any],
    generated_at: str,
    figures: dict[str, Any],
) -> dict[str, Any]:
    return {
        "run_id": run_id,
        "paper_id": paper["paper_id"],
        "phase": "phase0",
        "generated_at": generated_at,
        "source_paths": {"images_dir": paper["input_paths"].get("images_dir", "")},
        "route": figures["route"],
        "items": figures["items"],
        "summary": {**figures["summary"], "canonical_role": "visuals.json"},
    }


def _build_structured_phase0_payloads(
    *, run_id: str, paper: dict[str, Any], generated_at: str, outputs
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], str]:
    from server.stages.structured_preprocess.text_normalization import (
        normalize_text_surface,
    )

    text_rows_by_block = {
        row.canonical_text_node_id: row for row in outputs.clean_texts
    }
    canonical_tables_by_id = {
        row.canonical_table_bundle_id: row for row in outputs.canonical_table_bundles
    }
    canonical_images_by_id = {
        row.canonical_image_bundle_id: row for row in outputs.canonical_image_bundles
    }
    page_text_positions: dict[int, list[tuple[int, str]]] = {}
    for index_row in outputs.block_index:
        if index_row.ref_type != "canonical_text_node":
            continue
        page_index = index_row.page_index or index_row.payload.get("page_index")
        if page_index is None:
            continue
        page_text_positions.setdefault(int(page_index), []).append(
            (int(index_row.position), index_row.ref_id)
        )
    for items in page_text_positions.values():
        items.sort(key=lambda item: item[0])

    def _section_strength(block_id: str | None) -> tuple[int, int]:
        row = text_rows_by_block.get(str(block_id or ""))
        if row is None:
            return (-1, -1)
        section_type = str(row.section_type or "OTHER")
        priority = int(row.priority or 0)
        if section_type in {
            "RESULTS",
            "METHODS",
            "DISCUSSION",
            "CONCLUSION",
            "ABSTRACT",
            "INTRO",
        }:
            return (3, priority)
        if section_type == "OTHER" and priority > 0:
            return (2, priority)
        if section_type == "TITLE":
            return (0, priority)
        return (1 if priority > 0 else 0, priority)

    global_text_candidates = sorted(
        text_rows_by_block,
        key=lambda block_id: (
            -_section_strength(block_id)[0],
            -_section_strength(block_id)[1],
            str(block_id),
        ),
    )

    def _fallback_section_anchor() -> tuple[str | None, str, bool]:
        best_block_id = next(iter(global_text_candidates), None)
        if best_block_id and best_block_id in text_rows_by_block:
            return best_block_id, "UNRESOLVED", True
        return None, "UNRESOLVED", True

    def _resolve_section_anchor(
        *,
        source_block_id: str | None,
        page_index: int | None,
        position_hint: int | None,
    ) -> tuple[str | None, str, bool]:
        if source_block_id and _section_strength(source_block_id) >= (2, 1):
            return (
                source_block_id,
                text_rows_by_block[source_block_id].section_type,
                False,
            )
        if page_index is None:
            if source_block_id and source_block_id in text_rows_by_block:
                return (
                    source_block_id,
                    text_rows_by_block[source_block_id].section_type,
                    True,
                )
            return _fallback_section_anchor()
        candidates = page_text_positions.get(int(page_index)) or []
        if not candidates:
            if source_block_id and source_block_id in text_rows_by_block:
                return (
                    source_block_id,
                    text_rows_by_block[source_block_id].section_type,
                    True,
                )
            return _fallback_section_anchor()
        ranked: list[tuple[tuple[int, int, int], str]] = []
        for position, candidate_block_id in candidates:
            strength, priority = _section_strength(candidate_block_id)
            distance = abs(
                (position_hint if position_hint is not None else position) - position
            )
            ranked.append(((-strength, distance, -priority), candidate_block_id))
        ranked.sort(key=lambda item: item[0])
        best_block_id = ranked[0][1] if ranked else None
        if best_block_id and best_block_id in text_rows_by_block:
            best_row = text_rows_by_block[best_block_id]
            degraded = _section_strength(best_block_id) < (2, 1)
            return (
                best_block_id,
                best_row.section_type if not degraded else "UNRESOLVED",
                degraded,
            )
        return _fallback_section_anchor()

    paragraphs = []
    sections = []
    for order, row in enumerate(outputs.clean_texts, start=1):
        heading = normalize_text_surface(
            str((row.payload or {}).get("raw_heading") or row.cleaned_text[:80])
        )
        section_text = normalize_text_surface(row.cleaned_text)
        section_id = row.canonical_text_node_id
        paragraphs.append(
            {
                "paragraph_id": row.canonical_text_node_id,
                "section_id": section_id,
                "section_heading": heading,
                "section_type": row.section_type,
                "priority": row.priority,
                "order": order,
                "cleaned_text": section_text,
                "char_start": (row.payload or {}).get("char_start"),
                "char_end": (row.payload or {}).get("char_end"),
                "source_lines": [],
                "provider_tier": (row.payload or {}).get("provider_tier"),
                "extraction_method": (row.payload or {}).get("extraction_method"),
                "quality_flags": list((row.payload or {}).get("quality_flags") or []),
                "model_backed": bool((row.payload or {}).get("model_backed")),
            }
        )
        sections.append(
            {
                "section_id": section_id,
                "heading": heading,
                "heading_norm": heading.lower(),
                "section_type": row.section_type,
                "priority": row.priority,
                "order": order,
                "text": section_text,
                "paragraph_ids": [row.canonical_text_node_id],
                "start_line": None,
                "end_line": None,
                "skip_reason": None,
                "provider_tier": (row.payload or {}).get("provider_tier"),
                "extraction_method": (row.payload or {}).get("extraction_method"),
                "quality_flags": list((row.payload or {}).get("quality_flags") or []),
                "model_backed": bool((row.payload or {}).get("model_backed")),
            }
        )
    tables = []
    for row in outputs.clean_tables:
        payload = row.payload or {}
        structured_data = row.structured_data or {}
        canonical_table = canonical_tables_by_id.get(row.canonical_table_bundle_id)
        source_block_id = payload.get("source_text_node_id") or (
            canonical_table.source_text_node_id if canonical_table else None
        )
        page_index = payload.get("page_index") or (
            canonical_table.page_index if canonical_table else None
        )
        table_position = next(
            (
                index_row.position
                for index_row in outputs.block_index
                if index_row.ref_type == "canonical_table_bundle"
                and index_row.ref_id == row.canonical_table_bundle_id
            ),
            None,
        )
        section_id, section_type, degraded_section = _resolve_section_anchor(
            source_block_id=source_block_id,
            page_index=page_index,
            position_hint=table_position,
        )
        headers = [
            normalize_text_surface(str(item))
            for item in structured_data.get("headers", [])
            if str(item).strip()
        ]
        rows = [
            [normalize_text_surface(str(cell)) for cell in item if str(cell).strip()]
            for item in structured_data.get("rows", [])
            if isinstance(item, list)
        ]
        rows = [item for item in rows if item]
        table_summary = normalize_text_surface(
            row.text_rendering or row.summary or row.caption or "table"
        )
        tables.append(
            {
                "table_id": row.clean_table_id,
                "caption": normalize_text_surface(row.caption or "table"),
                "headers": headers,
                "rows": rows,
                "section_id": section_id,
                "section_type": section_type,
                "text_summary": table_summary,
                "degraded": degraded_section,
                "source_lines": [],
                "provider_tier": payload.get("provider_tier"),
                "extraction_method": payload.get("extraction_method"),
                "quality_flags": list(payload.get("quality_flags") or []),
                "model_backed": bool(payload.get("model_backed")),
            }
        )
    figures = []
    for row in outputs.clean_images:
        payload = row.payload or {}
        structured_data = row.structured_data or {}
        canonical_image = canonical_images_by_id.get(row.canonical_image_bundle_id)
        source_block_id = payload.get("source_text_node_id") or (
            canonical_image.source_text_node_id if canonical_image else None
        )
        page_index = payload.get("page_index") or (
            canonical_image.page_index if canonical_image else None
        )
        image_position = next(
            (
                index_row.position
                for index_row in outputs.block_index
                if index_row.ref_type == "canonical_image_bundle"
                and index_row.ref_id == row.canonical_image_bundle_id
            ),
            None,
        )
        section_id, section_type, degraded_section = _resolve_section_anchor(
            source_block_id=source_block_id,
            page_index=page_index,
            position_hint=image_position,
        )
        image_path = str(
            structured_data.get("relative_path")
            or structured_data.get("image_path")
            or (canonical_image.payload.get("relative_path") if canonical_image else "")
            or (canonical_image.image_path if canonical_image else "")
            or ""
        )
        caption = normalize_text_surface(
            str(structured_data.get("caption") or row.description or "")
        )
        description = normalize_text_surface(
            row.description or row.text_rendering or caption
        )
        figures.append(
            {
                "figure_id": row.clean_image_id,
                "image_id": row.canonical_image_bundle_id,
                "file": image_path,
                "label": row.figure_type,
                "caption": caption,
                "section_id": section_id,
                "section_type": section_type,
                "image_paths": [image_path],
                "figure_type": row.figure_type,
                "description": description,
                "data_points": [
                    normalize_text_surface(str(item)) for item in row.key_datapoints
                ],
                "conclusion": description,
                "extraction_method": payload.get(
                    "extraction_method", "structured_preprocess_image_understanding"
                ),
                "provider_tier": payload.get("provider_tier", "structured_preprocess"),
                "degraded": bool(payload.get("quality_flags")) or degraded_section,
                "quality_flags": list(payload.get("quality_flags") or []),
                "model_backed": bool(payload.get("model_backed")),
            }
        )
    text_payload = {
        "run_id": run_id,
        "paper_id": paper["paper_id"],
        "phase": "phase0",
        "generated_at": generated_at,
        "source_paths": paper["input_paths"],
        "paper_meta": {
            "title": sections[0]["heading"] if sections else paper["paper_id"],
            "section_count": len(sections),
        },
        "paragraphs": paragraphs,
        "sections": sections,
        "tables": tables,
        "summary": {
            "paragraph_count": len(paragraphs),
            "section_count": len(sections),
            "priority_section_count": sum(
                1 for item in sections if int(item.get("priority", 0) or 0) > 0
            ),
            "table_count": len(tables),
            "canonical_path": "structured_preprocess formal tables -> debug artifacts",
        },
    }
    visuals_payload = {
        "run_id": run_id,
        "paper_id": paper["paper_id"],
        "phase": "phase0",
        "generated_at": generated_at,
        "source_paths": {"images_dir": paper["input_paths"].get("images_dir", "")},
        "route": {
            **(
                dict(
                    (outputs.clean_images[0].payload or {}).get("provider_route") or {}
                )
                if outputs.clean_images
                else {
                    "mode": "structured_preprocess_db_first",
                    "provider_tier": "structured_preprocess",
                    "degraded": False,
                    "request_mode": "db_authority",
                    "config_source": "parse_bundles_mineru_structured_extraction",
                }
            ),
        },
        "items": figures,
        "summary": {
            "figure_count": len(figures),
            "live_figure_count": len(figures),
            "canonical_role": "visuals.json",
        },
    }
    chunk_payload = {
        "run_id": run_id,
        "paper_id": paper["paper_id"],
        "phase": "phase0",
        "generated_at": generated_at,
        "items": [
            {
                "chunk_id": row.chunk_id,
                "section_id": row.primary_text_node_id,
                "source_type": "section",
                "chunk_type": row.chunk_type,
                "text": normalize_text_surface(row.chunk_text),
                "char_start": 0,
                "char_end": len(normalize_text_surface(row.chunk_text)),
                "word_count": len(normalize_text_surface(row.chunk_text).split()),
                "source_ref": {
                    "section_id": row.primary_text_node_id,
                    "merged_section_ids": list(
                        row.payload.get("source_block_ids")
                        or [row.primary_text_node_id]
                    ),
                    "heading": next(
                        (
                            section["heading"]
                            for section in sections
                            if section["section_id"] == row.primary_text_node_id
                        ),
                        "",
                    ),
                    "heading_norm": next(
                        (
                            section["heading_norm"]
                            for section in sections
                            if section["section_id"] == row.primary_text_node_id
                        ),
                        "",
                    ),
                    "section_type": row.section_type,
                    "priority": row.priority,
                },
            }
            for row in outputs.fused_chunks
        ],
        "summary": {
            "chunk_count": len(outputs.fused_chunks),
            "by_source_type": {
                "section": len(outputs.fused_chunks),
                "table": 0,
                "figure": 0,
            },
            "priority_chunk_count": sum(
                1 for row in outputs.fused_chunks if row.priority > 0
            ),
        },
    }
    prepared_markdown = _build_prepared_markdown(text_payload, visuals_payload)
    return text_payload, visuals_payload, chunk_payload, prepared_markdown


def _render_markdown_table(headers: list[str], rows: list[list[str]]) -> str:
    if not headers:
        return ""
    safe_headers = [header or "" for header in headers]
    lines = [
        "| " + " | ".join(safe_headers) + " |",
        "| " + " | ".join(["---"] * len(safe_headers)) + " |",
    ]
    for row in rows[:8]:
        padded = [
            row[index] if index < len(row) else "" for index in range(len(safe_headers))
        ]
        lines.append("| " + " | ".join(padded) + " |")
    return "\n".join(lines)


LOW_SIGNAL_PREPARED_OTHER_TOKENS = (
    "intervention review",
    "a b s t r a c t",
    "r e s u l t s",
    "measures of treatment",
    "development of sms",
)


def _should_skip_prepared_section(
    section: dict[str, Any],
    *,
    section_id: str,
    tables_by_section: dict[str, list[dict[str, Any]]],
    figures_by_section: dict[str, list[dict[str, Any]]],
) -> bool:
    excluded_types = {"TITLE", "METHODS", "REFERENCES", "METADATA"}
    if (
        section.get("section_type") in excluded_types
        or int(section.get("priority", 0) or 0) <= 0
    ):
        return True
    section_text = str(section.get("text") or "").strip()
    if (
        not section_text
        and not tables_by_section.get(section_id)
        and not figures_by_section.get(section_id)
    ):
        return True
    heading_norm = str(section.get("heading_norm") or "").lower()
    return section.get("section_type") == "OTHER" and any(
        token in heading_norm for token in LOW_SIGNAL_PREPARED_OTHER_TOKENS
    )


def _build_prepared_markdown(
    text_payload: dict[str, Any], visuals_payload: dict[str, Any]
) -> str:
    tables_by_section: dict[str, list[dict[str, Any]]] = {}
    for table in text_payload.get("tables", []):
        tables_by_section.setdefault(str(table.get("section_id") or ""), []).append(
            table
        )
    figures_by_section: dict[str, list[dict[str, Any]]] = {}
    for figure in visuals_payload.get("items", []):
        figures_by_section.setdefault(str(figure.get("section_id") or ""), []).append(
            figure
        )

    blocks = [
        "<paper>",
        "<meta>",
        f"paper_id: {text_payload['paper_id']}",
        f"title: {text_payload.get('paper_meta', {}).get('title', text_payload['paper_id'])}",
        f"canonical_path: {text_payload.get('summary', {}).get('canonical_path', '')}",
        "</meta>",
        "",
    ]
    for section in text_payload.get("sections", []):
        section_id = str(section.get("section_id") or "")
        if _should_skip_prepared_section(
            section,
            section_id=section_id,
            tables_by_section=tables_by_section,
            figures_by_section=figures_by_section,
        ):
            continue
        blocks.append(
            f'<section id="{section_id}" type="{section.get("section_type", "OTHER")}">'
        )
        heading = str(section.get("heading") or "").strip()
        if heading:
            blocks.append(f"## {heading}")
            blocks.append("")
        blocks.append(str(section.get("text") or "").strip())
        for table in tables_by_section.get(section_id, []):
            blocks.extend(
                [
                    "",
                    f'<table id="{table["table_id"]}">',
                    f"caption: {table.get('caption', '')}",
                    _render_markdown_table(
                        table.get("headers", []), table.get("rows", [])
                    ),
                    "</table>",
                ]
            )
        for figure in figures_by_section.get(section_id, []):
            blocks.extend(
                [
                    "",
                    f'<figure id="{figure["figure_id"]}">',
                    f"file: {figure.get('file', '')}",
                    f"type: {figure.get('figure_type', 'other')}",
                    f"caption: {figure.get('caption', '')}",
                    f"description: {figure.get('description', '')}",
                    "</figure>",
                ]
            )
        blocks.extend(["", "</section>", ""])
    blocks.append("</paper>")
    return "\n".join(blocks).strip() + "\n"


def _stable_section_anchor(section: dict[str, Any], *, fallback_index: int) -> str:
    payload = {
        "order": int(section.get("order") or fallback_index),
        "section_type": str(section.get("section_type") or "OTHER"),
        "heading_norm": str(
            section.get("heading_norm") or section.get("heading") or ""
        ),
        "text_sha256": _canonical_sha256(str(section.get("text") or "")),
    }
    digest = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()[:12]
    return f"section:{payload['order']:04d}:{digest}"


def _canonicalize_phase1_section_ids(
    sections: dict[str, Any],
    tables: dict[str, Any],
    figures: dict[str, Any],
    chunks: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    section_id_map: dict[str, str] = {}
    canonical_sections: list[dict[str, Any]] = []
    for index, section in enumerate(sections.get("items", []), start=1):
        original_id = str(section.get("section_id") or "")
        stable_id = _stable_section_anchor(section, fallback_index=index)
        if original_id:
            section_id_map[original_id] = stable_id
        canonical_sections.append({**section, "section_id": stable_id})

    def _mapped_section_id(value: Any) -> Any:
        text = str(value or "")
        return section_id_map.get(text, value) if text else value

    canonical_tables = [
        {**item, "section_id": _mapped_section_id(item.get("section_id"))}
        for item in tables.get("items", [])
    ]
    canonical_figures = [
        {**item, "section_id": _mapped_section_id(item.get("section_id"))}
        for item in figures.get("items", [])
    ]
    canonical_chunks = []
    for item in chunks.get("items", []):
        source_ref = dict(item.get("source_ref") or {})
        merged_section_ids = [
            _mapped_section_id(section_id)
            for section_id in (source_ref.get("merged_section_ids") or [])
        ]
        canonical_chunks.append(
            {
                **item,
                "section_id": _mapped_section_id(item.get("section_id")),
                "source_ref": {
                    **source_ref,
                    "section_id": _mapped_section_id(source_ref.get("section_id")),
                    "merged_section_ids": merged_section_ids,
                },
            }
        )
    return (
        {**sections, "items": canonical_sections},
        {**tables, "items": canonical_tables},
        {**figures, "items": canonical_figures},
        {**chunks, "items": canonical_chunks},
    )


def _rebuild_phase0_runtime_inputs(
    text_payload: dict[str, Any], visuals_payload: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    sections = {
        "run_id": text_payload["run_id"],
        "paper_id": text_payload["paper_id"],
        "phase": "phase0",
        "generated_at": text_payload["generated_at"],
        "items": text_payload["sections"],
        "summary": {"section_count": len(text_payload.get("sections", []))},
    }
    tables = {
        "run_id": text_payload["run_id"],
        "paper_id": text_payload["paper_id"],
        "phase": "phase0",
        "generated_at": text_payload["generated_at"],
        "items": text_payload.get("tables", []),
        "summary": {"table_count": len(text_payload.get("tables", []))},
    }
    figures = {
        "run_id": visuals_payload["run_id"],
        "paper_id": visuals_payload["paper_id"],
        "phase": "phase0",
        "generated_at": visuals_payload["generated_at"],
        "route": visuals_payload["route"],
        "items": visuals_payload.get("items", []),
        "summary": visuals_payload.get("summary", {}),
    }
    chunks = build_chunks(
        text_payload["paper_id"],
        text_payload["run_id"],
        text_payload["generated_at"],
        sections,
        tables,
        figures,
    )
    return _canonicalize_phase1_section_ids(sections, tables, figures, chunks)


def _load_paper_ids_file(paper_ids_file: str | None) -> list[str] | None:
    if not paper_ids_file:
        return None
    raw = Path(paper_ids_file).read_text(encoding="utf-8").strip()
    if not raw:
        return []
    if raw.startswith("["):
        payload = json.loads(raw)
        return [str(item).strip() for item in payload if str(item).strip()]
    return [line.strip() for line in raw.splitlines() if line.strip()]


def _paper_phase_entry(
    manifest: dict[str, Any], paper_id: str, phase: str
) -> dict[str, Any]:
    for paper in manifest["papers"]:
        if paper["paper_id"] == paper_id:
            return paper.setdefault("phases", {}).setdefault(phase, {})
    raise KeyError(f"unknown paper_id: {paper_id}")


def _mark_invalid_run(
    manifest: dict[str, Any],
    *,
    blocked_after_phase: str,
    failures: list[str],
    message: str,
):
    manifest["invalid_run"] = bool(failures)
    manifest["blocked_after_phase"] = blocked_after_phase if failures else None
    manifest["gate_failures"] = sorted(set(failures))
    manifest["gate_message"] = message


def _mark_phase1_authority_rejection(
    manifest: dict[str, Any],
    *,
    phase1_failures: list[str],
    paper_routes: list[dict[str, Any]],
    phase1_gates_by_paper: dict[str, dict[str, Any]] | None = None,
):
    rejection_message = (
        "Phase1 authority boundary rejected rerun payloads: "
        + ", ".join(phase1_failures)
    )
    for paper, paper_route in zip(manifest.get("papers", []), paper_routes):
        paper_id = str(paper.get("paper_id") or "")
        update_paper_phase(
            manifest,
            paper_id,
            "phase1",
            "blocked",
            [],
            degraded=bool(paper_route.get("degraded")),
            provider_tier=str(paper_route.get("provider_tier") or "L1"),
            message=rejection_message,
        )
        _paper_phase_entry(manifest, paper_id, "phase1")["gate"] = (
            phase1_gates_by_paper or {}
        ).get(paper_id, {})
    update_run_phase(
        manifest,
        "phase1",
        "blocked",
        [],
        degraded=any(
            bool(route_result.get("degraded")) for route_result in paper_routes
        ),
        provider_tier=str(
            (paper_routes[0] if paper_routes else {}).get("provider_tier") or "L1"
        ),
        message=rejection_message,
    )


def _round_metric(value: float) -> float:
    return round(float(value), 3)


def _resolve_paper_concurrency_limit(
    requested_limit: int | None, paper_count: int
) -> int:
    if paper_count <= 0:
        return 0
    if requested_limit is None:
        return min(5, paper_count)
    return max(1, min(requested_limit, paper_count))


def _average_concurrency(
    transitions: list[tuple[float, int]], *, started_at: float, ended_at: float
) -> float:
    if ended_at <= started_at:
        return 0.0
    total_weighted_concurrency = 0.0
    previous_time = started_at
    previous_level = 0
    for timestamp, level in sorted(transitions, key=lambda item: item[0]):
        bounded_timestamp = min(max(timestamp, started_at), ended_at)
        total_weighted_concurrency += (
            max(0.0, bounded_timestamp - previous_time) * previous_level
        )
        previous_time = bounded_timestamp
        previous_level = level
    total_weighted_concurrency += max(0.0, ended_at - previous_time) * previous_level
    return _round_metric(total_weighted_concurrency / max(ended_at - started_at, 0.001))


def _percentile_int(values: list[int], percentile: int) -> int:
    if not values:
        return 0
    ordered = sorted(int(value) for value in values)
    index = max(
        0,
        min(
            len(ordered) - 1,
            int(round(((percentile / 100) * (len(ordered) - 1)))),
        ),
    )
    return ordered[index]


def _phase0_coverage_metrics(
    sections: dict[str, Any], chunks: dict[str, Any]
) -> dict[str, Any]:
    section_chunks = [
        item for item in chunks["items"] if item.get("source_type") == "section"
    ]
    priority_sections = [
        item for item in sections["items"] if item.get("priority", 0) > 0
    ]
    covered_section_ids: set[str] = set()
    for item in section_chunks:
        section_id = item.get("section_id")
        if section_id:
            covered_section_ids.add(str(section_id))
        source_ref = item.get("source_ref") or {}
        covered_section_ids.update(
            str(section_id)
            for section_id in source_ref.get("merged_section_ids") or []
            if section_id
        )
    uncovered_priority_sections = [
        item
        for item in priority_sections
        if item["section_id"] not in covered_section_ids
    ]
    total_priority_char_count = sum(
        len(str(item.get("text") or "").strip()) for item in priority_sections
    )
    covered_priority_char_count = sum(
        len(str(item.get("text") or "").strip())
        for item in priority_sections
        if item["section_id"] in covered_section_ids
    )
    short_chunks = [
        item for item in section_chunks if len(item.get("text") or "") < 200
    ]
    long_chunks = [
        item for item in section_chunks if len(item.get("text") or "") > 2500
    ]
    lengths = [len(item.get("text") or "") for item in section_chunks]
    return {
        "section_chunks": section_chunks,
        "priority_sections": priority_sections,
        "short_chunks": short_chunks,
        "long_chunks": long_chunks,
        "priority_section_count": len(priority_sections),
        "covered_priority_section_count": len(priority_sections)
        - len(uncovered_priority_sections),
        "uncovered_priority_section_count": len(uncovered_priority_sections),
        "uncovered_priority_headings": [
            str(item.get("heading_norm") or "")
            for item in uncovered_priority_sections[:20]
        ],
        "total_priority_char_count": total_priority_char_count,
        "covered_priority_char_count": covered_priority_char_count,
        "priority_char_coverage_ratio": _round_metric(
            covered_priority_char_count / total_priority_char_count
            if total_priority_char_count
            else 0.0
        ),
        "short_chunk_count": len(short_chunks),
        "short_chunk_examples": [
            {
                "chunk_id": item.get("chunk_id"),
                "heading_norm": item.get("source_ref", {}).get("heading_norm", ""),
                "length": len(item.get("text") or ""),
            }
            for item in short_chunks[:10]
        ],
        "long_chunk_count": len(long_chunks),
        "long_chunk_examples": [
            {
                "chunk_id": item.get("chunk_id"),
                "heading_norm": item.get("source_ref", {}).get("heading_norm", ""),
                "length": len(item.get("text") or ""),
            }
            for item in long_chunks[:10]
        ],
        "min_section_chunk_length": min(lengths) if lengths else 0,
        "max_section_chunk_length": max(lengths) if lengths else 0,
    }


def _evaluate_phase0_gate(
    sections: dict[str, Any],
    chunks: dict[str, Any],
    tables: dict[str, Any],
    figures: dict[str, Any],
) -> dict[str, Any]:
    failures: list[str] = []
    coverage_metrics = _phase0_coverage_metrics(sections, chunks)
    section_chunks = coverage_metrics["section_chunks"]
    all_texts = [item.get("text", "") for item in chunks["items"]]
    all_texts.extend(item.get("text_summary", "") for item in tables["items"])
    all_texts.extend(item.get("caption", "") for item in figures["items"])
    joined = "\n".join(all_texts)
    if any(token in joined for token in ["$", "\\math", "\\text", "\\%"]):
        failures.append("P0-G01")
    if re.search(r"GLP-\s+1|SGLT-\s+2|HbA-\s+1c", joined, re.IGNORECASE):
        failures.append("P0-G02")
    if not all(
        "section_type" in item and "priority" in item and "heading_norm" in item
        for item in sections["items"]
    ):
        failures.append("P0-G03")
    if any(item["source_ref"].get("priority", 0) <= 0 for item in section_chunks):
        failures.append("P0-G04")
    if coverage_metrics["short_chunk_count"] or coverage_metrics["long_chunk_count"]:
        failures.append("P0-G05")
    if sections["summary"]["section_count"] > 3 and len(section_chunks) < 6:
        failures.append("P0-G05")
    if tables["items"] and any(
        not all(
            key in item and item.get(key) not in [None, ""]
            for key in [
                "table_id",
                "caption",
                "headers",
                "rows",
                "section_id",
                "text_summary",
            ]
        )
        for item in tables["items"]
    ):
        failures.append("P0-G06")
    if figures["items"] and any(
        not all(
            key in item and item.get(key) not in [None, ""]
            for key in [
                "figure_id",
                "image_id",
                "file",
                "caption",
                "section_id",
                "figure_type",
            ]
        )
        for item in figures["items"]
    ):
        failures.append("P0-G07")
    return {
        "passed": not failures,
        "failures": sorted(set(failures)),
        "metrics": {
            "section_chunk_count": len(section_chunks),
            "table_count": len(tables["items"]),
            "figure_count": len(figures["items"]),
            "priority_section_count": coverage_metrics["priority_section_count"],
            "covered_priority_section_count": coverage_metrics[
                "covered_priority_section_count"
            ],
            "uncovered_priority_section_count": coverage_metrics[
                "uncovered_priority_section_count"
            ],
            "uncovered_priority_headings": coverage_metrics[
                "uncovered_priority_headings"
            ],
            "total_priority_char_count": coverage_metrics["total_priority_char_count"],
            "covered_priority_char_count": coverage_metrics[
                "covered_priority_char_count"
            ],
            "priority_char_coverage_ratio": coverage_metrics[
                "priority_char_coverage_ratio"
            ],
            "short_chunk_count": coverage_metrics["short_chunk_count"],
            "short_chunk_examples": coverage_metrics["short_chunk_examples"],
            "long_chunk_count": coverage_metrics["long_chunk_count"],
            "long_chunk_examples": coverage_metrics["long_chunk_examples"],
            "min_section_chunk_length": coverage_metrics["min_section_chunk_length"],
            "max_section_chunk_length": coverage_metrics["max_section_chunk_length"],
        },
    }


def _evaluate_phase1_gate(
    sections: dict[str, Any],
    chunks: dict[str, Any],
    claims: dict[str, Any],
    evidences: dict[str, Any],
    entities: dict[str, Any],
) -> dict[str, Any]:
    failures: list[str] = []
    section_lookup = {item["section_id"]: item for item in sections["items"]}
    priority_chunks = [
        item
        for item in chunks["items"]
        if item["source_type"] == "section"
        and section_lookup.get(item.get("section_id") or "", {}).get("priority", 0) > 0
    ]
    route = claims.get("route", {})
    effective_priority_chunk_count = int(
        claims.get("summary", {}).get("priority_chunk_count", len(priority_chunks)) or 0
    )
    attempted = int(route.get("attempted_live_calls", 0) or 0)
    successful = int(route.get("successful_live_calls", 0) or 0)
    _ = effective_priority_chunk_count
    _ = attempted
    _ = successful
    if claims["summary"].get("claim_count", 0) < 8:
        failures.append("P1-G03")
    required_claim = {
        "claim_id",
        "chunk_id",
        "section_id",
        "claim_text",
        "claim_type",
        "direction",
        "exact_quote",
        "drugs",
        "stats",
        "strength",
        "sig_flag",
        "extraction_method",
        "provider_tier",
        "char_start",
        "char_end",
    }
    if any(required_claim - set(item.keys()) for item in claims["items"]):
        failures.append("P1-G04")
    if any(
        item["char_end"] <= item["char_start"]
        or item["claim_type"] not in ALLOWED_CLAIM_TYPES
        for item in claims["items"]
    ):
        failures.append("P1-G04")
    meaningful_rejected_count = sum(
        1
        for item in claims.get("rejected_claims", [])
        if item.get("reason") not in {"background_low_salience", "too_short"}
    )
    total_claims = len(claims["items"]) + meaningful_rejected_count
    if total_claims and meaningful_rejected_count / total_claims > 0.5:
        failures.append("P1-G06")
    if any(
        item.get("sig_flag") == "non_significant" and item.get("strength") == "strong"
        for item in claims["items"]
    ):
        failures.append("P1-G07")
    required_evidence = {
        "evidence_id",
        "claim_id",
        "chunk_id",
        "text_span",
        "exact_quote",
        "stance",
        "type",
        "strength",
        "char_start",
        "char_end",
        "confidence",
    }
    evidence_by_claim = {item["claim_id"]: 0 for item in claims["items"]}
    for item in evidences["items"]:
        if required_evidence - set(item.keys()):
            failures.append("P1-G09")
            break
        if any(
            token in item.get("text_span", "")
            for token in ["$", "\\math", "\\text", "\\%"]
        ):
            failures.append("P1-G09")
            break
        if item["claim_id"] in evidence_by_claim:
            evidence_by_claim[item["claim_id"]] += 1
    if any(count < 1 for count in evidence_by_claim.values()):
        failures.append("P1-G10")
    reject_entities = {
        "abstract",
        "1. introduction",
        "2. materials and methods",
        "2.1. study design",
        "2.2. data collection",
        "2.3. statistical analysis",
        "2.4. ethics",
        "glp-",
        "open access",
        "highlights",
        "creative commons",
        "funding information",
        "research",
        "study",
        "weight",
        "loss",
        "lower",
        "higher",
    }
    canonical_seen: set[str] = set()
    for item in entities["items"]:
        canonical = str(item.get("canonical_name") or "")
        if canonical.lower() in reject_entities or canonical.lower() in canonical_seen:
            failures.append("P1-G12")
            break
        canonical_seen.add(canonical.lower())
    return {
        "passed": not failures,
        "failures": sorted(set(failures)),
        "metrics": {
            "priority_chunk_count": effective_priority_chunk_count,
            "claim_count": len(claims["items"]),
            "evidence_count": len(evidences["items"]),
            "entity_count": len(entities["items"]),
        },
    }


def _evaluate_phase2_gate(
    manifest: dict[str, Any],
    claims_by_paper: dict[str, dict[str, Any]],
    evidences_by_paper: dict[str, dict[str, Any]],
    graph: dict[str, Any],
    relations: dict[str, Any],
    confidence: dict[str, Any],
) -> dict[str, Any]:
    failures: list[str] = []
    warnings: list[str] = []
    expected_paper_count = len(manifest["papers"])
    expected_claim_count = sum(
        len(payload.get("items", [])) for payload in claims_by_paper.values()
    )
    expected_evidence_count = sum(
        len(payload.get("items", [])) for payload in evidences_by_paper.values()
    )
    if (
        graph["summary"].get("paper_count") != expected_paper_count
        or graph["summary"].get("claim_count") != expected_claim_count
        or graph["summary"].get("evidence_count") != expected_evidence_count
    ):
        failures.append("P2-G01")
    evidence_edges = [
        edge
        for edge in graph["edges"]
        if edge.get("edge_type") in {"SUPPORTS", "CONTRADICTS"}
    ]
    claim_evidence_counts: dict[str, int] = {}
    for edge in evidence_edges:
        claim_evidence_counts[edge["target"]] = (
            claim_evidence_counts.get(edge["target"], 0) + 1
        )
        if not (0 < float(edge.get("weight") or 0.0) <= 1.0):
            failures.append("P2-G03")
        components = edge.get("weight_components") or {}
        if components:
            recomputed = (
                float(components.get("strength") or 0.0)
                * float(components.get("type_w") or 0.0)
                * float(components.get("section_w") or 0.0)
                * float(components.get("sig_modifier") or 0.0)
            )
            if abs(recomputed - float(edge.get("weight") or 0.0)) > 0.011:
                failures.append("P2-G03")
    if len(evidence_edges) != graph["summary"].get("evidence_count"):
        failures.append("P2-G02")
    paper_lookup = {paper["paper_id"]: paper for paper in graph.get("papers", [])}
    for node in graph["nodes"]:
        if node.get("node_type") != "claim":
            continue
        paper_id = node.get("paper_id")
        if paper_lookup.get(paper_id, {}).get("is_abstract_only"):
            continue
        if claim_evidence_counts.get(node["node_id"], 0) < 1:
            failures.append("P2-G02")
            break
    abstract_only_papers = [
        paper for paper in graph.get("papers", []) if paper.get("is_abstract_only")
    ]
    if any(
        abs(float(paper.get("paper_weight") or 1.0) - 0.6) > 0.001
        for paper in abstract_only_papers
    ):
        warnings.append("P2-G04")
    if expected_paper_count > 1:
        candidate_pair_count = int(
            relations.get("summary", {}).get("candidate_pair_count", 0)
        )
        relation_count = int(relations.get("summary", {}).get("relation_count", 0))
        empty_relation_truth = _assess_empty_relation_truth(relations)
        if (
            candidate_pair_count <= 0
            or not relations.get("items")
            or relation_count <= 0
        ):
            if empty_relation_truth["honest_sparse"]:
                warnings.append("P2-G05-honest-sparse-no-candidates")
            else:
                failures.append("P2-G05")
        elif any(
            item.get("edge_type") == "SIMILAR"
            and item.get("relation")
            not in {"AGREE", "CONTRADICT", "REFINE", "INDEPENDENT"}
            for item in relations["items"]
        ):
            failures.append("P2-G05")
    if not confidence.get("propagation", {}).get("converged"):
        warnings.append("P2-G06")
    feedback_checks = confidence.get("feedback_checks", [])
    if len(feedback_checks) != graph["summary"].get("claim_count"):
        failures.append("P2-G08")
    else:
        for item in feedback_checks:
            checks = item.get("checks", {})
            if not checks or not all(check.get("checked") for check in checks.values()):
                failures.append("P2-G08")
                break
            if checks.get("contradiction_cluster", {}).get(
                "triggered"
            ) and not relations.get("contradiction_analyses"):
                failures.append("P2-G08")
                break
    return {
        "passed": not failures,
        "failures": sorted(set(failures)),
        "warnings": sorted(set(warnings)),
        "metrics": {
            "relation_count": len(relations.get("items", [])),
            "contradiction_count": len(relations.get("contradiction_analyses", [])),
            "claim_count": graph["summary"].get("claim_count", 0),
            "converged": bool(confidence.get("propagation", {}).get("converged")),
        },
    }


def _evaluate_phase3_gate(
    manifest: dict[str, Any],
    relations: dict[str, Any],
    clusters: dict[str, Any],
    matrix: dict[str, Any],
    report: dict[str, Any],
    review_report: dict[str, Any],
    final_output: dict[str, Any],
) -> dict[str, Any]:
    def _assess_independent_only_truth() -> dict[str, Any]:
        suspicious_reasons: list[str] = []
        allowed_relations = {"AGREE", "CONTRADICT", "REFINE", "INDEPENDENT"}
        allowed_blocked_reasons = {
            "disjoint_outcomes",
            "disjoint_drugs",
            "theme_mismatch",
            "drug_only_without_outcome_alignment",
            "insufficient_semantic_overlap",
        }
        relation_items = relations.get("items", [])
        candidate_coverage = relations.get("candidate_coverage") or {}
        selected_target_claim_counts = candidate_coverage.get(
            "selected_target_claim_counts"
        )
        paper_pairs = candidate_coverage.get("paper_pairs")
        selected_examples = []
        for paper_pair in paper_pairs or []:
            selected_examples.extend(paper_pair.get("selected_examples") or [])
        if not isinstance(candidate_coverage, dict) or not candidate_coverage:
            suspicious_reasons.append("missing_candidate_coverage")
        if not isinstance(paper_pairs, list) or not paper_pairs:
            suspicious_reasons.append("missing_candidate_coverage_paper_pairs")
        if (
            not isinstance(selected_target_claim_counts, dict)
            or not selected_target_claim_counts
        ):
            suspicious_reasons.append("missing_selected_target_claim_counts")
        if not selected_examples:
            suspicious_reasons.append("missing_selected_examples")
        for item in relation_items:
            relation = str(item.get("relation") or "")
            if relation not in allowed_relations:
                suspicious_reasons.append("illegal_relation_value")
                continue
            quality_flags = {str(flag) for flag in item.get("quality_flags", [])}
            if "suspicious_independent" in quality_flags:
                suspicious_reasons.append("suspicious_independent")
            if relation != "INDEPENDENT":
                suspicious_reasons.append("non_independent_relation_present")
                continue
            classification_basis = item.get("classification_basis") or {}
            seed_basis = classification_basis.get("seed") or {}
            viability = seed_basis.get("viability") or {}
            blocked_reason = str(viability.get("blocked_reason") or "")
            if blocked_reason not in allowed_blocked_reasons:
                suspicious_reasons.append("missing_or_illegal_viability_reason")
            live_suggestion = classification_basis.get("live_suggestion") or {}
            if (
                live_suggestion
                and str(live_suggestion.get("relation") or "") != "INDEPENDENT"
            ):
                suspicious_reasons.append("live_suggestion_disagrees_with_independent")
        suspicious_reasons = sorted(set(suspicious_reasons))
        return {
            "honest_sparse": not suspicious_reasons,
            "suspicious_reasons": suspicious_reasons,
            "selected_example_count": len(selected_examples),
            "candidate_pair_count": int(
                relations.get("summary", {}).get("candidate_pair_count", 0)
            ),
            "selected_target_claim_count": len(selected_target_claim_counts or {}),
        }

    def _matrix_row_has_support(row_values: dict[str, Any]) -> bool:
        for value in row_values.values():
            stance = str(value.get("stance") or "").strip().upper()
            if stance in {"✓", "AGREE", "~", "REFINE"}:
                return True
        return False

    failures: list[str] = []
    warnings: list[str] = []
    paper_count = len(manifest["papers"])
    cluster_items = clusters.get("clusters", [])
    gate_summary = clusters.get("gate_summary", {}) or {}
    independent_only = bool(clusters.get("summary", {}).get("independent_only"))
    relation_count = int(clusters.get("summary", {}).get("relation_count", 0))
    linked_relation_count = int(
        clusters.get("summary", {}).get("linked_relation_count", 0)
    )
    authoritative_multi_paper_cluster_count = int(
        gate_summary.get("authoritative_multi_paper_cluster_count", 0)
    )
    authoritative_synthesis_coverage_ratio = float(
        gate_summary.get(
            "authoritative_synthesis_coverage_ratio",
            clusters.get("summary", {}).get("multi_paper_cluster_ratio", 0.0),
        )
    )
    if paper_count > 1:
        multi_paper_clusters = [
            item for item in cluster_items if len(item.get("paper_ids", [])) >= 2
        ]
        independent_only_assessment = _assess_independent_only_truth()
        if relation_count == 0 and not multi_paper_clusters:
            warnings.append("P3-G01-no-semantic-links")
        elif independent_only and not multi_paper_clusters:
            if independent_only_assessment["honest_sparse"]:
                warnings.append("P3-G01-honest-sparse-independent-only")
            else:
                failures.append("P3-G01-independent-only")
        elif linked_relation_count > 0 and authoritative_multi_paper_cluster_count <= 0:
            failures.append("P3-G01")
        elif (
            authoritative_multi_paper_cluster_count > 0
            and authoritative_synthesis_coverage_ratio < 0.3
        ):
            failures.append("P3-G01")
    if final_output.get("summary", {}).get("claims_without_cluster_count", 0) > 0:
        failures.append("P3-G10")
    for item in cluster_items:
        representative = str(item.get("representative") or "").strip()
        if len(representative) < 30 or representative.lower() in {
            "research",
            "study",
            "analysis",
            "results",
            "methods",
            "funding information",
            "star★methods",
            "highlights",
            "open access",
            "primary outcomes",
            "secondary outcomes",
            "introduction",
            "recommendation",
        }:
            failures.append("P3-G02")
            break
        if not item.get("by_paper") or "cross_paper_stats" not in item:
            warnings.append("P3-G03")
        for paper_view in item.get("by_paper", []):
            provenance = paper_view.get("provenance") or {}
            if not (
                provenance.get("source_type")
                and provenance.get("source_id")
                and provenance.get("precise_location")
            ):
                failures.append("P3-G11")
                break
            if not paper_view.get("evidences"):
                failures.append("P3-G11")
                break
            for evidence in paper_view.get("evidences", []):
                evidence_provenance = evidence.get("provenance") or {}
                if not (
                    evidence_provenance.get("source_type")
                    and evidence_provenance.get("source_id")
                    and evidence_provenance.get("precise_location")
                ):
                    failures.append("P3-G11")
                    break
            if "P3-G11" in failures:
                break
        if "P3-G11" in failures:
            break
    if (
        matrix.get("summary", {}).get("row_count") != len(cluster_items)
        or matrix.get("summary", {}).get("column_count") != paper_count
    ):
        warnings.append("P3-G04")
    for row in matrix.get("rows", []):
        row_values = row.get("values", {})
        if not _matrix_row_has_support(row_values):
            warnings.append("P3-G04")
            break
    for controversy in report.get("controversies", []):
        topic = str(controversy.get("topic") or "").strip().lower()
        if not topic or topic in {"funding information", "research", "study"}:
            failures.append("P3-G05")
            break
        side_a = controversy.get("side_a", {})
        side_b = controversy.get("side_b", {})
        overlap = set(side_a.get("papers", [])) & set(side_b.get("papers", []))
        if overlap or not side_a.get("papers") or not side_b.get("papers"):
            failures.append("P3-G05")
            break
    if report.get("degraded") and report.get("quality_flag") != "degraded_controversy":
        failures.append("P3-G06")
    if review_report.get("summary", {}).get("claims_without_evidence_count", 0) > 0:
        failures.append("P3-G07")
    if not final_output.get("summary", {}).get("closed_loop_passed"):
        failures.append("P3-G08")
    if final_output.get("summary", {}).get("claim_count", 0) <= 0:
        failures.append("P3-G09")
    return {
        "passed": not failures,
        "failures": sorted(set(failures)),
        "warnings": sorted(set(warnings)),
        "metrics": {
            "cluster_count": len(cluster_items),
            "controversy_count": len(report.get("controversies", [])),
            "review_rejected_claim_count": review_report.get("summary", {}).get(
                "rejected_claim_count", 0
            ),
            "final_output_claim_count": final_output.get("summary", {}).get(
                "claim_count", 0
            ),
            "closed_loop_passed": bool(
                final_output.get("summary", {}).get("closed_loop_passed")
            ),
            "independent_only_honest_sparse": independent_only_assessment.get(
                "honest_sparse", False
            )
            if paper_count > 1
            else False,
            "independent_only_suspicious_reasons": independent_only_assessment.get(
                "suspicious_reasons", []
            )
            if paper_count > 1
            else [],
            "authoritative_multi_paper_cluster_count": authoritative_multi_paper_cluster_count,
            "authoritative_synthesis_coverage_ratio": authoritative_synthesis_coverage_ratio,
            "report_multi_paper_cluster_ratio": float(
                clusters.get("summary", {}).get("multi_paper_cluster_ratio", 0.0)
            ),
        },
    }


def _assess_empty_relation_truth(relations: dict[str, Any]) -> dict[str, Any]:
    allowed_blocked_reasons = {
        "claim_surface_role_mismatch",
        "relation_authority_excluded",
        "no_reviewable_domain_overlap",
        "shared_drug_without_comparable_outcome",
        "below_similarity_threshold",
    }
    candidate_coverage = relations.get("candidate_coverage") or {}
    paper_pairs = candidate_coverage.get("paper_pairs")
    suspicious_reasons: list[str] = []
    if not isinstance(candidate_coverage, dict) or not candidate_coverage:
        suspicious_reasons.append("missing_candidate_coverage")
    if not isinstance(paper_pairs, list) or not paper_pairs:
        suspicious_reasons.append("missing_candidate_coverage_paper_pairs")
        paper_pairs = []
    blocked_reason_count = 0
    blocked_example_count = 0
    for paper_pair in paper_pairs:
        blocked_reasons = paper_pair.get("blocked_reasons") or {}
        blocked_examples = paper_pair.get("blocked_examples") or {}
        if int(paper_pair.get("selected_candidate_count", 0) or 0) != 0:
            suspicious_reasons.append(
                "selected_candidates_present_despite_zero_relations"
            )
        if int(paper_pair.get("reviewable_candidate_count", 0) or 0) != 0:
            suspicious_reasons.append(
                "reviewable_candidates_present_despite_zero_relations"
            )
        if not blocked_reasons:
            suspicious_reasons.append("missing_blocked_reasons")
            continue
        for reason, count in blocked_reasons.items():
            if str(reason) not in allowed_blocked_reasons:
                suspicious_reasons.append("illegal_blocked_reason")
                continue
            blocked_reason_count += int(count or 0)
            examples = blocked_examples.get(reason) or []
            if examples:
                blocked_example_count += len(examples)
    if blocked_reason_count <= 0:
        suspicious_reasons.append("missing_blocked_reason_counts")
    if blocked_example_count <= 0:
        suspicious_reasons.append("missing_blocked_examples")
    suspicious_reasons = sorted(set(suspicious_reasons))
    return {
        "honest_sparse": not suspicious_reasons,
        "suspicious_reasons": suspicious_reasons,
        "paper_pair_count": len(paper_pairs),
        "blocked_reason_count": blocked_reason_count,
        "blocked_example_count": blocked_example_count,
    }


def discover_papers(
    input_root: str,
    paper_limit: int | None = None,
    paper_id: str | None = None,
    paper_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    from server.infrastructure.clients.mineru_client import LocalMineruBundleClient
    from server.core.settings import load_settings
    from server.infrastructure.storage.paper_assets import PaperAssetWorkspace

    root = Path(input_root)
    settings = load_settings()
    runtime_root = (
        settings.paper_assets_runtime_root
        if root.resolve() == settings.paper_assets_root.resolve()
        else None
    )
    workspace = PaperAssetWorkspace(root, runtime_root=runtime_root)
    bundle_client = LocalMineruBundleClient(workspace)
    candidate_dirs = sorted(
        [path for path in root.iterdir() if path.is_dir()], key=lambda item: item.name
    )
    if paper_id:
        candidate_dirs = [path for path in candidate_dirs if path.name == paper_id]
    if paper_ids is not None:
        allowlist = {item for item in paper_ids if item}
        candidate_dirs = [path for path in candidate_dirs if path.name in allowlist]
    papers: list[dict[str, Any]] = []
    for paper_dir in candidate_dirs:
        content_path = paper_dir / "content" / "content.json"
        markdown_path = paper_dir / "parse" / "mineru" / "full.md"
        layout_path = paper_dir / "parse" / "mineru" / "layout.json"
        parse_manifest_path = workspace.parse_manifest_path(paper_dir.name)
        images_dir = paper_dir / "parse" / "mineru" / "images"
        required = [content_path, markdown_path, layout_path]
        if not all(path.exists() for path in required):
            continue
        inspection = bundle_client.inspect_bundle(paper_dir.name)
        if not inspection.parse_structured_ready or not parse_manifest_path.exists():
            continue
        papers.append(
            {
                "paper_id": paper_dir.name,
                "input_paths": {
                    "content_path": _as_posix(content_path),
                    "markdown_path": _as_posix(markdown_path),
                    "layout_path": _as_posix(layout_path),
                    "parse_manifest_path": _as_posix(parse_manifest_path),
                    "images_dir": _as_posix(images_dir),
                },
                "image_count": len(list(images_dir.glob("*")))
                if images_dir.exists()
                else 0,
            }
        )
        if paper_limit and len(papers) >= paper_limit:
            break
    if not papers:
        raise FileNotFoundError(f"No valid papers found under {input_root}")
    return papers


def run_runtime_legacy_cleanup(input_root: str, *, apply: bool) -> dict[str, Any]:
    from server.core.settings import load_settings
    from server.infrastructure.storage.paper_assets import PaperAssetWorkspace

    root = Path(input_root)
    settings = load_settings()
    runtime_root = (
        settings.paper_assets_runtime_root
        if root.resolve() == settings.paper_assets_root.resolve()
        else None
    )
    workspace = PaperAssetWorkspace(root, runtime_root=runtime_root)
    legacy_entries = workspace.list_legacy_runtime_entries()
    cleanup_allowed = not workspace.using_legacy_runtime_root()
    removed_entries: list[str] = []
    skipped_reason = None
    if apply and cleanup_allowed:
        removed_entries = workspace.clear_legacy_runtime_entries()
    elif apply and not cleanup_allowed:
        skipped_reason = "legacy_runtime_root_is_active"
    payload = {
        "input_root": _as_posix(root),
        "active_runtime_root": _as_posix(workspace.runtime_assets_root()),
        "legacy_runtime_root": _as_posix(workspace.legacy_runtime_root()),
        "cleanup_allowed": cleanup_allowed,
        "apply": apply,
        "legacy_entries_before": legacy_entries,
        "removed_entries": removed_entries,
        "legacy_entries_after": workspace.list_legacy_runtime_entries()
        if apply and cleanup_allowed
        else legacy_entries,
        "skipped_reason": skipped_reason,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return payload


def build_paper_manifest(
    run_id: str, input_root: str, papers: list[dict[str, Any]]
) -> dict[str, Any]:
    payload = {
        "run_id": run_id,
        "input_root": input_root,
        "paper_count": len(papers),
        "papers": [
            {
                "paper_id": paper["paper_id"],
                "content_path": paper["input_paths"]["content_path"],
                "markdown_path": paper["input_paths"]["markdown_path"],
                "layout_path": paper["input_paths"]["layout_path"],
                "parse_manifest_path": paper["input_paths"]["parse_manifest_path"],
                "image_count": paper["image_count"],
            }
            for paper in papers
        ],
    }
    validate_input(payload, "paper-manifest", strict=True)
    return payload


def run_phase0(
    run_id: str | None,
    input_root: str,
    paper_limit: int | None,
    paper_id: str | None,
    paper_concurrency_limit: int | None = None,
    paper_ids_file: str | None = None,
    l1_timeout_sec: int | None = None,
    visual_timeout_sec: int | None = None,
    network_worker_limit: int | None = None,
) -> str:
    run_id = run_id or new_run_id()
    phase_started_perf = perf_counter()
    config = load_config()
    papers = _load_or_seed_db_indexed_phase0_papers(
        run_id=run_id,
        input_root=input_root,
        paper_limit=paper_limit,
        paper_id=paper_id,
        paper_ids=_load_paper_ids_file(paper_ids_file),
    )
    resolved_paper_concurrency_limit = _resolve_paper_concurrency_limit(
        paper_concurrency_limit, len(papers)
    )
    run_dir = ensure_run_workspace(run_id)
    setup_loggers(
        run_dir=str(run_dir),
        log_id=run_id,
        context={"phase": "phase0", "run_id": run_id},
    )
    log_step(
        "phase0:start",
        run_id=run_id,
        input_root=input_root,
        paper_limit=paper_limit,
        paper_id=paper_id,
        paper_ids_file=paper_ids_file,
        paper_count=len(papers),
        paper_concurrency_limit=resolved_paper_concurrency_limit,
        l1_timeout_sec=l1_timeout_sec,
        visual_timeout_sec=visual_timeout_sec,
        network_worker_limit=network_worker_limit,
    )
    paper_manifest = build_paper_manifest(run_id, input_root, papers)
    paper_manifest_path = run_dir / "paper-manifest.json"
    _write_validated_json(paper_manifest_path, paper_manifest, "paper-manifest")
    manifest = create_manifest(
        run_id=run_id,
        input_root=input_root,
        provider_summary=manifest_provider_summary(config),
        paper_manifest_path=_as_posix(paper_manifest_path),
        papers=papers,
    )
    update_execution_controls(
        manifest,
        "phase0",
        {
            "paper_concurrency_limit": resolved_paper_concurrency_limit,
            "paper_ids_file": paper_ids_file,
            "l1_timeout_sec": l1_timeout_sec,
            "visual_timeout_sec": visual_timeout_sec,
            "network_worker_limit": network_worker_limit,
        },
    )
    sync_manifest_run_control(manifest)
    ocr_route = resolve_ocr_route(config)
    from server.stages.structured_preprocess.provider_gateway import (
        build_structured_preprocess_provider_context,
    )

    structured_provider_context = build_structured_preprocess_provider_context(
        config,
        l1_timeout_sec=l1_timeout_sec,
        visual_timeout_sec=visual_timeout_sec,
    )
    log_data(
        "phase0:route",
        {
            "mode": ocr_route["mode"],
            "sdk_family": ocr_route.get("sdk_family", "none"),
            "request_mode": ocr_route.get("request_mode", "none"),
            "request_path": ocr_route.get("request_path", ""),
            "config_source": ocr_route.get("config_source", "none"),
            "reason": ocr_route["reason"],
        },
        provider_tier=ocr_route["provider_tier"],
        degraded=ocr_route["degraded"],
    )

    phase_artifacts: list[str] = []
    paper_routes: list[dict[str, Any]] = []
    paper_durations_sec: list[float] = []
    paper_concurrency_transitions: list[tuple[float, int]] = [(phase_started_perf, 0)]
    concurrency_lock = Lock()
    active_papers = 0
    completed_papers = 0

    def _mark_paper_started() -> dict[str, int]:
        nonlocal active_papers
        with concurrency_lock:
            active_papers += 1
            paper_concurrency_transitions.append((perf_counter(), active_papers))
            return {
                "active_papers": active_papers,
                "queued_papers": max(0, len(papers) - active_papers - completed_papers),
            }

    def _mark_paper_finished() -> dict[str, int]:
        nonlocal active_papers, completed_papers
        with concurrency_lock:
            active_papers = max(0, active_papers - 1)
            completed_papers += 1
            paper_concurrency_transitions.append((perf_counter(), active_papers))
            return {
                "active_papers": active_papers,
                "queued_papers": max(0, len(papers) - active_papers - completed_papers),
            }

    def _run_phase0_for_paper(paper: dict[str, Any]) -> dict[str, Any]:
        paper_started_perf = perf_counter()
        generated_at = now_iso()
        start_snapshot = _mark_paper_started()
        log_step(
            "phase0:paper_start",
            run_id=run_id,
            paper_id=paper["paper_id"],
            active_papers=start_snapshot["active_papers"],
            queued_papers=start_snapshot["queued_papers"],
            paper_concurrency_limit=resolved_paper_concurrency_limit,
        )
        artifact_paths: list[str] = []
        phase0_gate: dict[str, Any] = {
            "passed": False,
            "failures": ["P0-RUNTIME"],
            "warnings": [],
            "metrics": {},
        }
        content_provider = "unknown"
        figures_summary = {"figure_count": 0, "live_figure_count": 0}
        paper_route = {
            "provider_tier": ocr_route["provider_tier"],
            "degraded": True,
            "mode": "phase0-runtime-failure",
            "sdk_family": ocr_route.get("sdk_family", "none"),
            "request_mode": ocr_route.get("request_mode", "none"),
            "config_source": ocr_route.get("config_source", "none"),
        }
        paper_status = "failed"
        paper_error = ""
        paper_message = "Phase0 runtime failed before per-paper gate completion."
        try:
            paper_dir = run_dir / "papers" / paper["paper_id"] / "phase0"
            from server.domain.models.upstream import (
                PaperParsesMineruStructuredExtractionRecord,
                ParseBundlesMineruStructuredExtractionRecord,
            )
            from server.infrastructure.clients.mineru_client import (
                LocalMineruBundleClient,
            )
            from server.core.settings import load_settings
            from server.stages.paper_parse.service import PaperParseService
            from server.infrastructure.db.repositories.structured_preprocess import (
                PostgresStructuredPreprocessRepository,
            )
            from server.infrastructure.db.repositories.upstream_authority import (
                InMemoryUpstreamAuthorityRepository,
            )
            from server.infrastructure.storage.paper_assets import PaperAssetWorkspace
            from server.stages.structured_preprocess.consumer import (
                StructuredPreprocessConsumer,
            )

            settings = load_settings()
            workspace_root = Path(input_root)
            runtime_root = (
                settings.paper_assets_runtime_root
                if workspace_root.resolve() == settings.paper_assets_root.resolve()
                else None
            )
            workspace = PaperAssetWorkspace(workspace_root, runtime_root=runtime_root)
            inspection = LocalMineruBundleClient(workspace).inspect_bundle(
                paper["paper_id"]
            )
            workspace.write_parse_manifest(
                paper["paper_id"], PaperParseService._manifest_payload(inspection)
            )
            inspection = LocalMineruBundleClient(workspace).inspect_bundle(
                paper["paper_id"]
            )
            bundle = ParseBundlesMineruStructuredExtractionRecord(
                paper_id=paper["paper_id"],
                parse_provider="mineru",
                parse_task_id=inspection.parse_task_id,
                parse_batch_id=inspection.parse_batch_id,
                parse_markdown_ready=inspection.parse_markdown_ready,
                parse_structured_ready=inspection.parse_structured_ready,
                bundle_root=inspection.bundle_root,
                result_zip_path=inspection.result_zip_path,
                workspace_path=inspection.workspace_path,
                files=inspection.files,
                structured_files=inspection.structured_files,
                image_count=inspection.image_count,
                table_object_count=inspection.table_object_count,
                block_object_count=inspection.block_object_count,
            )
            upstream_repository = InMemoryUpstreamAuthorityRepository()
            upstream_repository.upsert_paper_parses_mineru_structured_extraction(
                PaperParsesMineruStructuredExtractionRecord(
                    id=f"phase0-parse::{paper['paper_id']}",
                    paper_id=paper["paper_id"],
                    parse_provider="mineru",
                    parse_task_id=inspection.parse_task_id,
                    parse_batch_id=inspection.parse_batch_id,
                    parse_markdown_ready=inspection.parse_markdown_ready,
                    parse_structured_ready=inspection.parse_structured_ready,
                    bundle_root=inspection.bundle_root,
                    result_zip_path=inspection.result_zip_path,
                    workspace_path=inspection.workspace_path,
                    files=inspection.files,
                    structured_files=inspection.structured_files,
                )
            )
            upstream_repository.upsert_parse_bundles_mineru_structured_extraction(
                bundle
            )
            outputs = StructuredPreprocessConsumer().run(
                run_id=run_id,
                paper_id=paper["paper_id"],
                upstream_repository=upstream_repository,
                repository=PostgresStructuredPreprocessRepository(),
                provider_context=structured_provider_context,
            )
            from server.stages.structured_preprocess.chunk_fusion import (
                build_chunk_fusion_debug_artifact,
            )

            chunk_fusion_debug_payload = build_chunk_fusion_debug_artifact(
                run_id=run_id,
                paper_id=paper["paper_id"],
                canonical_text_nodes=outputs.canonical_text_nodes,
                block_index=outputs.block_index,
                clean_texts=outputs.clean_texts,
                clean_tables=outputs.clean_tables,
                clean_images=outputs.clean_images,
            )
            text_payload, visuals_payload, chunk_payload, prepared_markdown = (
                _build_structured_phase0_payloads(
                    run_id=run_id,
                    paper=paper,
                    generated_at=generated_at,
                    outputs=outputs,
                )
            )
            sections = {
                "items": text_payload["sections"],
                "summary": text_payload["summary"],
            }
            tables = {
                "items": text_payload["tables"],
                "summary": {"table_count": len(text_payload["tables"])},
            }
            figures = {
                "items": visuals_payload["items"],
                "summary": visuals_payload["summary"],
                "route": visuals_payload["route"],
            }
            chunks = {
                "items": chunk_payload["items"],
                "summary": chunk_payload["summary"],
            }
            content_provider = bundle.parse_provider
            log_data(
                "phase0:paragraph_clean",
                {
                    "section_count": sections["summary"].get("section_count", 0),
                    "l1_timeout_sec": l1_timeout_sec,
                },
                paper_id=paper["paper_id"],
                provider_tier="structured_preprocess",
                degraded=False,
                timeout_sec=l1_timeout_sec,
            )
            figures_summary = figures["summary"]
            paper_route = figures["route"]
            phase0_gate = _evaluate_phase0_gate(sections, chunks, tables, figures)
            artifact_paths = [
                _as_posix(paper_dir / "text.json"),
                _as_posix(paper_dir / "visuals.json"),
                _as_posix(paper_dir / "prepared.md"),
            ]
            artifact_paths = _write_phase0_artifacts(
                paper_dir=paper_dir,
                text_payload=text_payload,
                visuals_payload=visuals_payload,
                prepared_markdown=prepared_markdown,
            )
            artifact_paths.extend(
                _export_phase0_prd_tree(
                    run_dir,
                    paper_id=paper["paper_id"],
                    text_payload=text_payload,
                    visuals_payload=visuals_payload,
                    chunk_payload=chunk_payload,
                    chunk_fusion_debug_payload=chunk_fusion_debug_payload,
                    block_index_items=[row.to_dict() for row in outputs.block_index],
                    cross_source_flag_items=[
                        row.to_dict() for row in outputs.cross_source_flags
                    ],
                )
            )
            if (
                (manifest.get("run_control") or {})
                .get("db_runtime", {})
                .get("configured")
            ):
                snapshot_payload = build_phase0_paper_snapshot_projection(
                    run_id=run_id,
                    paper_id=paper["paper_id"],
                    generated_at=generated_at,
                    artifact_paths=artifact_paths,
                    text_payload=text_payload,
                    visuals_payload=visuals_payload,
                    prepared_markdown=prepared_markdown,
                    phase0_gate=phase0_gate,
                    chunk_summary=chunk_payload.get("summary") or {},
                )
                with connect_database() as connection, connection.cursor() as cursor:
                    cursor.execute(
                        MetaRepository.record_snapshot_sql(),
                        {
                            "run_id": run_id,
                            "snapshot_name": f"phase0/{paper['paper_id']}",
                            "snapshot_root": str(
                                Path(artifact_paths[0]).parents[2].as_posix()
                            )
                            if artifact_paths
                            else f"runs/{run_id}",
                            "authority_mode": "snapshot_only",
                            "projection_source": "structured_preprocess_tables",
                            "payload": json.dumps(snapshot_payload, ensure_ascii=False),
                        },
                    )
                    connection.commit()
            log_data(
                "phase0:visual_extract",
                {
                    "figure_count": figures_summary.get("figure_count", 0),
                    "live_figure_count": figures_summary.get("live_figure_count", 0),
                    "visual_timeout_sec": visual_timeout_sec,
                },
                paper_id=paper["paper_id"],
                provider_tier=paper_route["provider_tier"],
                degraded=paper_route["degraded"],
                timeout_sec=visual_timeout_sec,
            )
            log_data(
                "phase0:assemble_prepared",
                {
                    "prepared_markdown_chars": len(prepared_markdown),
                    "network_worker_limit": network_worker_limit,
                },
                paper_id=paper["paper_id"],
                provider_tier="phase0-assembler",
                degraded=False,
                artifact_path=artifact_paths[2] if len(artifact_paths) > 2 else "",
            )
            _log_artifact_writes(
                "phase0:artifact",
                artifact_paths,
                paper_id=paper["paper_id"],
                provider_tier=paper_route["provider_tier"],
                degraded=paper_route["degraded"],
            )
            paper_status = "completed"
            paper_message = (
                f"content provider={content_provider} figure_mode={paper_route['mode']} "
                f"sdk_family={paper_route.get('sdk_family', 'none')} "
                f"live_figures={figures_summary.get('live_figure_count', 0)} "
                f"phase0_authority={'structured_preprocess_tables' if (manifest.get('run_control') or {}).get('db_runtime', {}).get('configured') else 'legacy_files'}"
            )
        except Exception as exc:
            paper_error = f"{type(exc).__name__}: {exc}"

        paper_duration_sec = _round_metric(perf_counter() - paper_started_perf)
        finish_snapshot = _mark_paper_finished()
        log_data(
            "phase0:paper",
            {
                "status": paper_status,
                "duration_sec": paper_duration_sec,
                "artifact_count": len(artifact_paths),
                "image_count": paper["image_count"],
                "figure_count": figures_summary.get("figure_count", 0),
                "live_figure_count": figures_summary.get("live_figure_count", 0),
                "sdk_family": paper_route.get("sdk_family", "none"),
                "request_mode": paper_route.get("request_mode", "none"),
                "config_source": paper_route.get("config_source", "none"),
                "paper_concurrency_limit": resolved_paper_concurrency_limit,
                "active_papers_at_start": start_snapshot["active_papers"],
                "active_papers_after_finish": finish_snapshot["active_papers"],
                "queued_papers_after_finish": finish_snapshot["queued_papers"],
                "section_chunk_count": phase0_gate["metrics"].get(
                    "section_chunk_count", 0
                ),
                "priority_section_count": phase0_gate["metrics"].get(
                    "priority_section_count", 0
                ),
                "covered_priority_section_count": phase0_gate["metrics"].get(
                    "covered_priority_section_count", 0
                ),
                "covered_priority_char_count": phase0_gate["metrics"].get(
                    "covered_priority_char_count", 0
                ),
                "priority_char_coverage_ratio": phase0_gate["metrics"].get(
                    "priority_char_coverage_ratio", 0.0
                ),
                "short_chunk_count": phase0_gate["metrics"].get("short_chunk_count", 0),
                "long_chunk_count": phase0_gate["metrics"].get("long_chunk_count", 0),
                "gate_failures": phase0_gate.get("failures", []),
                "error": paper_error,
            },
            paper_id=paper["paper_id"],
            provider_tier=paper_route["provider_tier"],
            degraded=paper_route["degraded"],
        )
        return {
            "paper": paper,
            "artifact_paths": artifact_paths,
            "phase0_gate": phase0_gate,
            "paper_route": paper_route,
            "paper_duration_sec": paper_duration_sec,
            "status": paper_status,
            "message": paper_message
            if not paper_error
            else f"{paper_message} error={paper_error}",
        }

    paper_results: list[tuple[int, dict[str, Any]]] = []
    if resolved_paper_concurrency_limit <= 1:
        for index, paper in enumerate(papers):
            paper_results.append((index, _run_phase0_for_paper(paper)))
    else:
        with ThreadPoolExecutor(
            max_workers=resolved_paper_concurrency_limit
        ) as executor:
            future_map = {
                executor.submit(_run_phase0_for_paper, paper): index
                for index, paper in enumerate(papers)
            }
            for future in as_completed(future_map):
                paper_results.append((future_map[future], future.result()))

    for _, paper_result in sorted(paper_results, key=lambda item: item[0]):
        paper = paper_result["paper"]
        paper_routes.append(paper_result["paper_route"])
        paper_durations_sec.append(paper_result["paper_duration_sec"])
        phase_artifacts.extend(paper_result["artifact_paths"])
        update_paper_phase(
            manifest,
            paper["paper_id"],
            "phase0",
            status=paper_result["status"],
            artifact_paths=paper_result["artifact_paths"],
            degraded=paper_result["paper_route"]["degraded"],
            provider_tier=paper_result["paper_route"]["provider_tier"],
            message=paper_result["message"],
        )
        _paper_phase_entry(manifest, paper["paper_id"], "phase0")["gate"] = (
            paper_result["phase0_gate"]
        )

    phase0_failures = [
        failure
        for paper in manifest["papers"]
        for failure in paper.get("phases", {})
        .get("phase0", {})
        .get("gate", {})
        .get("failures", [])
    ]
    _mark_invalid_run(
        manifest,
        blocked_after_phase="phase0",
        failures=phase0_failures,
        message="Phase0 hard gate evaluation completed.",
    )

    update_run_phase(
        manifest,
        "phase0",
        status="completed",
        artifact_paths=phase_artifacts,
        degraded=any(route["degraded"] for route in paper_routes)
        if paper_routes
        else ocr_route["degraded"],
        provider_tier=ocr_route["provider_tier"],
        message=(
            f"{ocr_route['reason']} live_papers="
            f"{sum(1 for route in paper_routes if route.get('successful_live_calls', 0) > 0)}/{len(paper_routes)}"
        ),
    )
    phase0_failed_papers = sum(
        1
        for paper in manifest["papers"]
        if paper.get("phases", {}).get("phase0", {}).get("gate", {}).get("failures")
    )
    phase_finished_perf = perf_counter()
    phase0_duration_sec = _round_metric(phase_finished_perf - phase_started_perf)
    paper_max = max((level for _, level in paper_concurrency_transitions), default=0)
    paper_avg = _average_concurrency(
        paper_concurrency_transitions,
        started_at=phase_started_perf,
        ended_at=phase_finished_perf,
    )
    merge_manifest_telemetry(
        manifest,
        phase_stats={
            "phase0": {
                "duration_sec": phase0_duration_sec,
                "paper_count": len(papers),
                "papers_completed": len(papers),
                "papers_failed_gate": phase0_failed_papers,
            }
        },
        concurrency_stats={
            "paper_max": paper_max,
            "paper_avg": paper_avg,
            "chunk_max": 0,
            "chunk_avg": 0.0,
            "llm_peak_inflight": 0,
        },
        llm_stats={
            "attempted": 0,
            "success": 0,
            "failed": 0,
            "retried": 0,
            "p95_latency_ms": 0,
        },
        embedding_stats={
            "attempted": 0,
            "batched_calls": 0,
            "single_calls": 0,
        },
    )
    log_data(
        "run:telemetry",
        {
            "phase_stats": manifest["phase_stats"],
            "concurrency_stats": manifest["concurrency_stats"],
            "llm_stats": manifest["llm_stats"],
            "embedding_stats": manifest["embedding_stats"],
            "paper_durations_sec": paper_durations_sec,
            "paper_concurrency_limit": resolved_paper_concurrency_limit,
        },
        provider_tier=ocr_route["provider_tier"],
        degraded=any(route["degraded"] for route in paper_routes)
        if paper_routes
        else ocr_route["degraded"],
    )
    sync_manifest_run_control(manifest)
    save_manifest(manifest)
    finalize_logs()
    print(run_id)
    return run_id


def _load_phase_artifacts(
    run_dir: Path, paper_id: str, phase: str, names: list[str], schema_prefix: str
) -> dict[str, Any]:
    payloads = {}
    for name in names:
        path = run_dir / "papers" / paper_id / phase / f"{name}.json"
        validate_file(path, f"{schema_prefix}-{name}", strict=True)
        payloads[name] = _load_json(path)
    return payloads


def run_phase1(
    run_id: str,
    chunk_concurrency_limit_per_paper: int | None = None,
    global_llm_call_limit: int | None = None,
    retry_budget_per_call: int | None = None,
    timeout_per_call_sec: int | None = None,
    phase1_timeout_sec: int | None = None,
    force: bool = False,
) -> str:
    config = load_config()
    l1_group = config["groups"].get("L1", {})
    route = (
        build_llm_tier_route("L1", l1_group)
        if l1_group.get("live_ready")
        else {
            "provider_tier": "L1",
            "provider": l1_group.get("provider") or "none-configured",
            "model": l1_group.get("model") or "",
            "configured": bool(l1_group.get("configured")),
            "degraded": True,
            "mode": "heuristic-fallback",
            "sdk_family": "none",
            "sdk_reason": "Phase1 is L1-only and no live L1 route is configured.",
            "request_mode": "none",
            "request_path": "",
            "config_source": l1_group.get("config_source", "none"),
            "reason": "Phase1 is L1-only and no live L1 route is configured.",
        }
    )
    manifest = load_manifest(run_id)
    if not force and _phase_is_reusable(manifest, "phase1"):
        _emit_phase_resume_skip(
            run_id,
            "phase1",
            manifest.get("run_phases", {}).get("phase1", {}).get("artifact_paths")
            or [],
        )
        print(run_id)
        return run_id
    manifest["provider_summary"] = manifest_provider_summary(config)
    update_execution_controls(
        manifest,
        "phase1",
        {
            "chunk_concurrency_limit_per_paper": chunk_concurrency_limit_per_paper,
            "global_llm_call_limit": global_llm_call_limit,
            "retry_budget_per_call": retry_budget_per_call,
            "timeout_per_call_sec": timeout_per_call_sec,
            "phase1_timeout_sec": phase1_timeout_sec,
        },
    )
    if manifest.get("invalid_run") and manifest.get("blocked_after_phase") == "phase0":
        raise RuntimeError(
            "Phase1 blocked because Phase0 hard gates failed: "
            + ", ".join(manifest.get("gate_failures", []))
        )
    phase_started_perf = perf_counter()
    run_dir = Path(manifest["workspace_root"])
    setup_loggers(
        run_dir=str(run_dir),
        log_id=run_id,
        context={"phase": "phase1", "run_id": run_id},
    )
    log_step(
        "phase1:start",
        run_id=run_id,
        paper_count=len(manifest["papers"]),
        chunk_concurrency_limit_per_paper=chunk_concurrency_limit_per_paper,
        global_llm_call_limit=global_llm_call_limit,
        retry_budget_per_call=retry_budget_per_call,
        timeout_per_call_sec=timeout_per_call_sec,
    )
    log_data(
        "phase1:route",
        {
            "mode": route["mode"],
            "sdk_family": route.get("sdk_family", "none"),
            "request_mode": route.get("request_mode", "none"),
            "request_path": route.get("request_path", ""),
            "config_source": route.get("config_source", "none"),
            "reason": route["reason"],
            "chunk_concurrency_limit_per_paper": chunk_concurrency_limit_per_paper,
            "global_llm_call_limit": global_llm_call_limit,
            "retry_budget_per_call": retry_budget_per_call,
            "timeout_per_call_sec": timeout_per_call_sec,
            "queue_backpressure_enabled": True,
        },
        provider_tier=route["provider_tier"],
        degraded=route["degraded"],
    )
    phase_artifacts: list[str] = []
    paper_routes: list[dict[str, Any]] = []
    phase1_latency_values_ms: list[int] = []
    phase1_paper_durations_sec: list[float] = []
    raw_claims_by_paper: dict[str, Any] = {}
    raw_evidences_by_paper: dict[str, Any] = {}
    raw_entities_by_paper: dict[str, Any] = {}
    phase0_by_paper: dict[str, Any] = {}
    extraction_payloads_by_paper: dict[str, Any] = {}
    extraction_paths_by_paper: dict[str, Path] = {}
    paper_routes_by_paper: dict[str, dict[str, Any]] = {}
    phase1_gates_by_paper: dict[str, dict[str, Any]] = {}
    for paper in manifest["papers"]:
        paper_started_perf = perf_counter()
        generated_at = now_iso()
        text_path, visuals_path, prepared_path = _ensure_phase0_artifacts_available(
            run_id=run_id,
            run_dir=run_dir,
            paper_id=paper["paper_id"],
        )
        validate_file(text_path, "phase0-text", strict=True)
        validate_file(visuals_path, "phase0-visuals", strict=True)
        validate_prepared_markdown(
            prepared_path.read_text(encoding="utf-8"), strict=True
        )
        text_payload = _load_json(text_path)
        visuals_payload = _load_json(visuals_path)
        phase0_sections, phase0_tables, phase0_figures, phase0_chunks = (
            _rebuild_phase0_runtime_inputs(text_payload, visuals_payload)
        )
        phase0_by_paper[paper["paper_id"]] = {
            "sections": phase0_sections,
            "tables": phase0_tables,
            "figures": phase0_figures,
            "chunks": phase0_chunks,
        }
        paper_dir = run_dir / "papers" / paper["paper_id"] / "phase1"
        claims = extract_claims(
            phase0_chunks,
            phase0_sections,
            paper["paper_id"],
            run_id,
            generated_at,
            route,
            config_groups=config["groups"],
            chunk_concurrency_limit_per_paper=chunk_concurrency_limit_per_paper,
            global_llm_call_limit=global_llm_call_limit,
            retry_budget_per_call=retry_budget_per_call,
            timeout_per_call_sec=phase1_timeout_sec or timeout_per_call_sec,
        )
        paper_route = claims["route"]
        paper_telemetry = paper_route.get("telemetry", {})
        phase1_latency_values_ms.extend(
            paper_telemetry.pop("api_latency_ms_values", [])
        )
        paper_telemetry.pop("queue_wait_ms_values", None)
        paper_routes.append(paper_route)
        paper_routes_by_paper[paper["paper_id"]] = paper_route
        evidences = extract_evidences(
            claims, phase0_chunks, paper["paper_id"], run_id, generated_at
        )
        entities = extract_entities(
            claims, phase0_sections, paper["paper_id"], run_id, generated_at
        )
        raw_claims_by_paper[paper["paper_id"]] = claims
        raw_evidences_by_paper[paper["paper_id"]] = evidences
        raw_entities_by_paper[paper["paper_id"]] = entities
        extraction_payload = {
            "run_id": run_id,
            "paper_id": paper["paper_id"],
            "phase": "phase1",
            "generated_at": generated_at,
            "prepared_input_path": _as_posix(prepared_path),
            "route": claims["route"],
            "claims": claims["items"],
            "evidences": evidences["items"],
            "entities": entities["items"],
            "raw_claims": claims["items"],
            "raw_evidences": evidences["items"],
            "raw_entities": entities["items"],
            "final_claims": [],
            "final_evidences": [],
            "final_entities": [],
            "rejected_claims": claims.get("rejected_claims", []),
            "debug": claims.get("debug", {}),
            "summary": {
                "claim_count": len(claims["items"]),
                "evidence_count": len(evidences["items"]),
                "entity_count": len(entities["items"]),
                "priority_chunk_count": claims["summary"].get(
                    "priority_chunk_count", 0
                ),
                "reference_loop_closed": True,
                "degraded": claims["summary"].get("degraded", False),
                "phase1_timeout_sec": phase1_timeout_sec or timeout_per_call_sec,
            },
        }
        extraction_path = paper_dir / "extraction.json"
        extraction_payloads_by_paper[paper["paper_id"]] = extraction_payload
        extraction_paths_by_paper[paper["paper_id"]] = extraction_path
        phase1_gate = _evaluate_phase1_gate(
            phase0_sections, phase0_chunks, claims, evidences, entities
        )
        phase1_gates_by_paper[paper["paper_id"]] = phase1_gate
        artifact_paths = [_as_posix(extraction_path)]
        phase_artifacts.extend(artifact_paths)
        paper_duration_sec = _round_metric(perf_counter() - paper_started_perf)
        phase1_paper_durations_sec.append(paper_duration_sec)
        paper_telemetry["paper_duration_sec"] = paper_duration_sec
        _log_artifact_writes(
            "phase1:artifact",
            artifact_paths,
            paper_id=paper["paper_id"],
            provider_tier=paper_route["provider_tier"],
            degraded=paper_route["degraded"],
        )
        pending_paper_phase = {
            "status": "completed",
            "degraded": paper_route["degraded"],
            "provider_tier": paper_route["provider_tier"],
            "message": paper_route["reason"],
            "artifact_paths": artifact_paths,
            "gate": phase1_gate,
        }
        _paper_phase_entry(manifest, paper["paper_id"], "phase1").update(
            pending_paper_phase
        )
        log_data(
            "phase1:paper",
            {
                "claim_count": len(claims["items"]),
                "evidence_count": len(evidences["items"]),
                "entity_count": len(entities["items"]),
                "attempted_live_calls": paper_route.get("attempted_live_calls", 0),
                "successful_live_calls": paper_route.get("successful_live_calls", 0),
                "skipped_chunk_count": len(paper_route.get("skipped_chunk_ids", [])),
                "sdk_family": paper_route.get("sdk_family", "none"),
                "request_mode": paper_route.get("request_mode", "none"),
                "config_source": paper_route.get("config_source", "none"),
                "duration_sec": paper_duration_sec,
                "chunk_max_inflight": paper_telemetry.get("chunk_max_inflight", 0),
                "chunk_avg_inflight": paper_telemetry.get("chunk_avg_inflight", 0.0),
                "queued_chunk_max": paper_telemetry.get("queued_chunk_max", 0),
                "llm_peak_inflight": paper_telemetry.get("llm_peak_inflight", 0),
                "queue_wait_ms_p95": paper_telemetry.get("queue_wait_ms_p95", 0),
                "retried_chunk_count": paper_telemetry.get("retried_chunk_count", 0),
                "retry_count_total": paper_telemetry.get("retry_count_total", 0),
                "queue_backpressure_enabled": paper_telemetry.get(
                    "queue_backpressure_enabled", True
                ),
                "phase1_timeout_sec": phase1_timeout_sec or timeout_per_call_sec,
            },
            paper_id=paper["paper_id"],
            provider_tier=paper_route["provider_tier"],
            degraded=paper_route["degraded"],
        )
        log_data(
            "phase1:paper_extract",
            {
                "prepared_input_path": _as_posix(prepared_path),
                "extraction_path": _as_posix(extraction_path),
                "phase1_timeout_sec": phase1_timeout_sec or timeout_per_call_sec,
            },
            paper_id=paper["paper_id"],
            provider_tier=paper_route["provider_tier"],
            degraded=paper_route["degraded"],
            artifact_path=_as_posix(extraction_path),
        )

    phase1_architecture = run_architecture_pipeline(
        run_id=run_id,
        generated_at=generated_at,
        raw_claims_by_paper=raw_claims_by_paper,
        raw_evidences_by_paper=raw_evidences_by_paper,
        raw_entities_by_paper=raw_entities_by_paper,
        phase0_by_paper=phase0_by_paper,
        config_groups=config["groups"],
    )
    phase1_graph_dir = run_dir / "graph" / "phase1"
    phase1_graph_dir.mkdir(parents=True, exist_ok=True)
    phase1b_path = phase1_graph_dir / "phase1b.json"
    phase1c_path = phase1_graph_dir / "phase1c.json"
    phase1n_path = phase1_graph_dir / "phase1n.json"
    phase1d_path = phase1_graph_dir / "phase1d.json"
    phase_artifacts.extend(
        [
            _as_posix(phase1b_path),
            _as_posix(phase1c_path),
            _as_posix(phase1n_path),
            _as_posix(phase1d_path),
        ]
    )
    for paper in manifest["papers"]:
        paper_id = paper["paper_id"]
        extraction_payload = extraction_payloads_by_paper[paper_id]
        projected = phase1_architecture["by_paper"].get(paper_id, {})
        final_claims = projected.get("phase1d", {}).get("final_claims", [])
        final_evidences = projected.get("phase1d", {}).get("final_evidences", [])
        final_entities = projected.get("phase1d", {}).get("final_entities", [])
        context_claims = projected.get("phase1d", {}).get("context_claims", [])
        context_evidences = projected.get("phase1d", {}).get("context_evidences", [])
        normalized_claims = projected.get("phase1n", {}).get("normalized_claims", [])
        entity_registry = projected.get("phase1n", {}).get("entity_registry", [])
        extraction_payload.update(
            {
                "claims": extraction_payload.get("raw_claims", []),
                "evidences": extraction_payload.get("raw_evidences", []),
                "entities": extraction_payload.get("raw_entities", []),
                "paper_profile": projected.get("phase1d", {}).get("paper_profile", {}),
                "final_claims": final_claims,
                "final_evidences": final_evidences,
                "final_entities": final_entities,
                "context_claims": context_claims,
                "context_evidences": context_evidences,
                "phase1b": projected.get("phase1b", {}),
                "phase1c": projected.get("phase1c", {}),
                "phase1n": projected.get("phase1n", {}),
                "phase1d": projected.get("phase1d", {}),
                "summary": {
                    **extraction_payload.get("summary", {}),
                    "raw_claim_count": len(extraction_payload.get("raw_claims", [])),
                    "raw_evidence_count": len(
                        extraction_payload.get("raw_evidences", [])
                    ),
                    "raw_entity_count": len(extraction_payload.get("raw_entities", [])),
                    "final_claim_count": len(final_claims),
                    "final_evidence_count": len(final_evidences),
                    "final_entity_count": len(final_entities),
                    "context_claim_count": len(context_claims),
                    "normalized_claim_count": len(normalized_claims),
                    "entity_registry_count": len(entity_registry),
                    "phase1b_cluster_count": len(
                        projected.get("phase1b", {}).get("clusters", [])
                    ),
                    "review_note_count": len(
                        projected.get("phase1d", {}).get("review_notes", [])
                    ),
                    "final_release_check_count": len(
                        projected.get("phase1d", {}).get("final_release_checks", [])
                    ),
                },
            }
        )

    phase1_failures = _phase1_authority_failures(manifest, paper_routes)
    if phase1_failures:
        _mark_phase1_authority_rejection(
            manifest,
            phase1_failures=phase1_failures,
            paper_routes=paper_routes,
            phase1_gates_by_paper=phase1_gates_by_paper,
        )
        _mark_invalid_run(
            manifest,
            blocked_after_phase="phase1",
            failures=phase1_failures,
            message="Phase1 authority boundary rejected degraded or gate-failing rerun results.",
        )
        sync_manifest_run_control(manifest)
        save_manifest(manifest)
        finalize_logs()
        raise RuntimeError(
            "Phase1 authority boundary rejected rerun payloads: "
            + ", ".join(phase1_failures)
        )

    for paper_id, extraction_path in extraction_paths_by_paper.items():
        paper_route = paper_routes_by_paper.get(paper_id)
        update_paper_phase(
            manifest,
            paper_id,
            "phase1",
            "completed",
            [_as_posix(extraction_path)],
            degraded=bool((paper_route or {}).get("degraded")),
            provider_tier=str(
                (paper_route or {}).get("provider_tier") or route["provider_tier"]
            ),
            message=str((paper_route or {}).get("reason") or route["reason"]),
        )
        _paper_phase_entry(manifest, paper_id, "phase1")["gate"] = (
            phase1_gates_by_paper.get(paper_id, {})
        )

    dumped_extraction_payloads, dumped_phase1_artifacts = _persist_phase1_db_projection(
        run_id=run_id,
        generated_at=generated_at,
        extraction_payloads_by_paper=extraction_payloads_by_paper,
        phase1_artifacts={
            "phase1b": phase1_architecture["phase1b"],
            "phase1c": phase1_architecture["phase1c"],
            "phase1n": phase1_architecture["phase1n"],
            "phase1d": phase1_architecture["phase1d"],
        },
    )
    save_json(phase1b_path, dumped_phase1_artifacts["phase1b"])
    save_json(phase1c_path, dumped_phase1_artifacts["phase1c"])
    save_json(phase1n_path, dumped_phase1_artifacts["phase1n"])
    save_json(phase1d_path, dumped_phase1_artifacts["phase1d"])
    for paper_id, extraction_path in extraction_paths_by_paper.items():
        _write_validated_json(
            extraction_path,
            dumped_extraction_payloads[paper_id],
            "phase1-extraction",
        )
    phase_artifacts.extend(
        _export_phase1_prd_tree(
            run_dir,
            manifest,
            dumped_extraction_payloads,
            dumped_phase1_artifacts,
        )
    )
    _mark_invalid_run(
        manifest,
        blocked_after_phase="phase1",
        failures=phase1_failures,
        message="Phase1 hard gate evaluation completed.",
    )

    update_run_phase(
        manifest,
        "phase1",
        "completed",
        phase_artifacts,
        degraded=any(route_result["degraded"] for route_result in paper_routes)
        if paper_routes
        else route["degraded"],
        provider_tier=route["provider_tier"],
        message=(
            f"{route['reason']} live_papers="
            f"{sum(1 for route_result in paper_routes if route_result.get('successful_live_calls', 0) > 0)}/{len(paper_routes)}"
        ),
    )
    phase1_failed_papers = sum(
        1
        for paper in manifest["papers"]
        if paper.get("phases", {}).get("phase1", {}).get("gate", {}).get("failures")
    )
    phase_finished_perf = perf_counter()
    phase1_duration_sec = _round_metric(phase_finished_perf - phase_started_perf)
    weighted_chunk_avg_numerator = sum(
        float(route_result.get("telemetry", {}).get("chunk_avg_inflight", 0.0) or 0.0)
        * float(route_result.get("telemetry", {}).get("paper_duration_sec", 0.0) or 0.0)
        for route_result in paper_routes
    )
    weighted_chunk_avg_denominator = sum(
        float(route_result.get("telemetry", {}).get("paper_duration_sec", 0.0) or 0.0)
        for route_result in paper_routes
    )
    chunk_avg = _round_metric(
        weighted_chunk_avg_numerator / weighted_chunk_avg_denominator
        if weighted_chunk_avg_denominator
        else 0.0
    )
    merge_manifest_telemetry(
        manifest,
        phase_stats={
            "phase1": {
                "duration_sec": phase1_duration_sec,
                "paper_count": len(manifest["papers"]),
                "papers_completed": len(manifest["papers"]),
                "papers_failed_gate": phase1_failed_papers,
            }
        },
        concurrency_stats={
            "chunk_max": max(
                (
                    int(route_result.get("telemetry", {}).get("chunk_max_inflight", 0))
                    for route_result in paper_routes
                ),
                default=0,
            ),
            "chunk_avg": chunk_avg,
            "llm_peak_inflight": max(
                (
                    int(route_result.get("telemetry", {}).get("llm_peak_inflight", 0))
                    for route_result in paper_routes
                ),
                default=0,
            ),
        },
        llm_stats={
            "attempted": sum(
                int(route_result.get("attempted_live_calls", 0))
                for route_result in paper_routes
            ),
            "success": sum(
                int(route_result.get("successful_live_calls", 0))
                for route_result in paper_routes
            ),
            "failed": sum(
                int(route_result.get("failed_live_calls", 0))
                for route_result in paper_routes
            ),
            "retried": sum(
                int(route_result.get("telemetry", {}).get("retry_count_total", 0))
                for route_result in paper_routes
            ),
            "p95_latency_ms": _percentile_int(phase1_latency_values_ms, 95),
        },
        embedding_stats=phase1_architecture.get("embedding_stats", {}),
    )
    log_data(
        "run:telemetry",
        {
            "phase_stats": manifest["phase_stats"],
            "concurrency_stats": manifest["concurrency_stats"],
            "llm_stats": manifest["llm_stats"],
            "embedding_stats": manifest["embedding_stats"],
            "phase1_paper_durations_sec": phase1_paper_durations_sec,
            "phase1_controls": {
                "chunk_concurrency_limit_per_paper": chunk_concurrency_limit_per_paper,
                "global_llm_call_limit": global_llm_call_limit,
                "retry_budget_per_call": retry_budget_per_call,
                "timeout_per_call_sec": timeout_per_call_sec,
                "queue_backpressure_enabled": True,
            },
        },
        provider_tier=route["provider_tier"],
        degraded=any(route_result["degraded"] for route_result in paper_routes)
        if paper_routes
        else route["degraded"],
    )
    sync_manifest_run_control(manifest)
    save_manifest(manifest)
    finalize_logs()
    print(run_id)
    return run_id


def _load_phase1_by_paper(
    run_id: str, manifest: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    paper_ids = [paper["paper_id"] for paper in manifest["papers"]]
    with connect_database() as connection:
        return Phase1Repository.load_claim_surface_by_paper(
            connection, run_id=run_id, paper_ids=paper_ids
        )


def _validate_phase1_for_phase2(manifest: dict[str, Any], run_dir: Path):
    failures: list[str] = []
    with connect_database() as connection:
        for paper in manifest["papers"]:
            paper_id = paper["paper_id"]
            text_path, visuals_path, _ = _ensure_phase0_artifacts_available(
                run_id=manifest["run_id"],
                run_dir=run_dir,
                paper_id=paper_id,
            )
            validate_file(text_path, "phase0-text", strict=True)
            validate_file(visuals_path, "phase0-visuals", strict=True)
            text_payload = _load_json(text_path)
            visuals_payload = _load_json(visuals_path)
            phase0_sections, _, _, phase0_chunks = _rebuild_phase0_runtime_inputs(
                text_payload, visuals_payload
            )
            extraction = Phase1Repository.load_paper_extraction(
                connection, run_id=manifest["run_id"], paper_id=paper_id
            )
            if extraction is None:
                raise RuntimeError(
                    f"Phase1 DB authority missing for run_id={manifest['run_id']} paper_id={paper_id}"
                )
            validate_input(extraction, "phase1-extraction", strict=True)
            raw_claims = extraction.get("raw_claims") or extraction.get("claims", [])
            raw_evidences = extraction.get("raw_evidences") or extraction.get(
                "evidences", []
            )
            raw_entities = extraction.get("raw_entities") or extraction.get(
                "entities", []
            )
            phase1 = {
                "claims": {
                    "items": raw_claims,
                    "summary": {
                        "claim_count": len(raw_claims),
                        "priority_chunk_count": extraction.get("summary", {}).get(
                            "priority_chunk_count", 0
                        ),
                    },
                    "rejected_claims": extraction.get("rejected_claims", []),
                },
                "evidences": {
                    "items": raw_evidences,
                    "summary": {"evidence_count": len(raw_evidences)},
                },
                "entities": {
                    "items": raw_entities,
                    "summary": {"entity_count": len(raw_entities)},
                },
            }
            gate = _evaluate_phase1_gate(
                phase0_sections,
                phase0_chunks,
                phase1["claims"],
                phase1["evidences"],
                phase1["entities"],
            )
            _paper_phase_entry(manifest, paper_id, "phase1")["gate"] = gate
            failures.extend(gate["failures"])
    if failures:
        _mark_invalid_run(
            manifest,
            blocked_after_phase="phase1",
            failures=failures,
            message="Phase2 blocked by Phase1 hard gate failures.",
        )
        sync_manifest_run_control(manifest)
        save_manifest(manifest)
        raise RuntimeError(
            "Phase2 blocked because Phase1 hard gates failed: "
            + ", ".join(sorted(set(failures)))
        )


def run_phase2(
    run_id: str,
    relation_timeout_sec: int | None = None,
    feedback_timeout_sec: int | None = None,
    l2_concurrency_limit: int | None = None,
    force: bool = False,
) -> str:
    config = load_config()
    manifest = load_manifest(run_id)
    if not force and _phase_is_reusable(manifest, "phase2"):
        _emit_phase_resume_skip(
            run_id,
            "phase2",
            manifest.get("run_phases", {}).get("phase2", {}).get("artifact_paths")
            or [],
        )
        print(run_id)
        return run_id
    update_execution_controls(
        manifest,
        "phase2",
        {
            "relation_timeout_sec": relation_timeout_sec,
            "feedback_timeout_sec": feedback_timeout_sec,
            "l2_concurrency_limit": l2_concurrency_limit,
        },
    )
    run_dir = Path(manifest["workspace_root"])
    setup_loggers(
        run_dir=str(run_dir),
        log_id=run_id,
        context={"phase": "phase2", "run_id": run_id},
    )
    log_step(
        "phase2:start",
        run_id=run_id,
        paper_count=len(manifest["papers"]),
        relation_timeout_sec=relation_timeout_sec,
        feedback_timeout_sec=feedback_timeout_sec,
        l2_concurrency_limit=l2_concurrency_limit,
    )
    try:
        _validate_phase1_for_phase2(manifest, run_dir)
        claims_by_paper, evidences_by_paper, entities_by_paper = _load_phase1_by_paper(
            run_id, manifest
        )
    except Exception as exc:
        _mark_invalid_run(
            manifest,
            blocked_after_phase="phase1",
            failures=manifest.get("gate_failures", []) or ["phase1-artifacts"],
            message=str(exc),
        )
        sync_manifest_run_control(manifest)
        save_manifest(manifest)
        raise
    generated_at = now_iso()
    relations = resolve_cross_paper_relations(
        run_id,
        generated_at,
        claims_by_paper,
        config_groups=config["groups"],
        relation_timeout_sec=relation_timeout_sec or 90,
        feedback_timeout_sec=feedback_timeout_sec or 90,
        l2_concurrency_limit=l2_concurrency_limit,
    )
    graph = build_graph(
        run_id,
        generated_at,
        claims_by_paper,
        evidences_by_paper,
        entities_by_paper,
        relations,
    )
    confidence = build_confidence(
        run_id, generated_at, claims_by_paper, graph, relations
    )
    phase2_gate = _evaluate_phase2_gate(
        manifest,
        claims_by_paper,
        evidences_by_paper,
        graph,
        relations,
        confidence,
    )
    degraded = bool(relations.get("route", {}).get("degraded")) or not confidence.get(
        "propagation", {}
    ).get("converged", False)
    if phase2_gate["failures"]:
        manifest.setdefault("run_phases", {}).setdefault("phase2", {})["gate"] = (
            phase2_gate
        )
        _mark_invalid_run(
            manifest,
            blocked_after_phase="phase2",
            failures=phase2_gate["failures"],
            message="Phase2 authority boundary rejected empty or gate-failing relation outputs.",
        )
        sync_manifest_run_control(manifest)
        save_manifest(manifest)
        log_data(
            "phase2:summary",
            {**graph["summary"], "gate": phase2_gate},
            provider_tier=str(
                relations.get("route", {}).get("provider_tier") or "aggregated"
            ),
            degraded=degraded,
        )
        finalize_logs()
        raise RuntimeError(
            "Phase2 hard gates failed: " + ", ".join(phase2_gate["failures"])
        )
    graph_dir = run_dir / "graph" / "phase2"
    graph_path = graph_dir / "graph.json"
    relations_path = graph_dir / "relations.json"
    confidence_path = graph_dir / "confidence.json"
    dumped_phase2_artifacts = _persist_phase2_db_projection(
        run_id=run_id,
        generated_at=generated_at,
        artifacts={
            "graph": graph,
            "relations": relations,
            "confidence": confidence,
        },
    )
    _write_validated_json(graph_path, dumped_phase2_artifacts["graph"], "phase2-graph")
    _write_validated_json(
        relations_path, dumped_phase2_artifacts["relations"], "phase2-relations"
    )
    artifact_paths = [
        _as_posix(graph_path),
        _as_posix(relations_path),
        _as_posix(confidence_path),
    ]
    _write_validated_json(
        confidence_path,
        dumped_phase2_artifacts["confidence"],
        "phase2-confidence",
    )
    artifact_paths.extend(_export_phase2_prd_tree(run_dir, dumped_phase2_artifacts))
    _log_artifact_writes(
        "phase2:artifact",
        artifact_paths,
        provider_tier=str(
            relations.get("route", {}).get("provider_tier") or "aggregated"
        ),
        degraded=degraded,
    )
    log_data(
        "phase2:route",
        relations.get("route", {}),
        provider_tier=str(
            relations.get("route", {}).get("provider_tier") or "aggregated"
        ),
        degraded=degraded,
    )
    log_data(
        "phase2:relation_check",
        {
            "relation_count": relations.get("summary", {}).get("relation_count", 0),
            "relation_timeout_sec": relation_timeout_sec or 90,
            "l2_concurrency_limit": l2_concurrency_limit,
        },
        provider_tier=str(
            relations.get("route", {}).get("provider_tier") or "aggregated"
        ),
        degraded=degraded,
    )
    log_data(
        "phase2:feedback_retry",
        {
            "contradiction_count": relations.get("summary", {}).get(
                "contradiction_count", 0
            ),
            "feedback_timeout_sec": feedback_timeout_sec or 90,
            "successful_feedback_calls": relations.get("route", {}).get(
                "successful_feedback_calls", 0
            ),
        },
        provider_tier=str(
            relations.get("route", {}).get("provider_tier") or "aggregated"
        ),
        degraded=degraded,
    )
    update_run_phase(
        manifest,
        "phase2",
        "completed",
        artifact_paths,
        degraded=degraded,
        provider_tier=str(
            relations.get("route", {}).get("provider_tier") or "aggregated"
        ),
        message="Phase2 graph, cross-paper relations, and confidence propagation completed.",
    )
    manifest.setdefault("run_phases", {}).setdefault("phase2", {})["gate"] = phase2_gate
    _mark_invalid_run(
        manifest,
        blocked_after_phase="phase2",
        failures=phase2_gate["failures"],
        message="Phase2 hard gate evaluation completed.",
    )
    sync_manifest_run_control(manifest)
    save_manifest(manifest)
    log_data(
        "phase2:summary",
        {**graph["summary"], "gate": phase2_gate},
        provider_tier=str(
            relations.get("route", {}).get("provider_tier") or "aggregated"
        ),
        degraded=degraded,
        artifact_path=_as_posix(graph_path),
    )
    finalize_logs()
    if phase2_gate["failures"]:
        raise RuntimeError(
            "Phase2 hard gates failed: " + ", ".join(phase2_gate["failures"])
        )
    print(run_id)
    return run_id


def run_phase3(
    run_id: str,
    report_timeout_sec: int | None = None,
    force: bool = False,
) -> str:
    config = load_config()
    manifest = load_manifest(run_id)
    if not force and _phase_is_reusable(manifest, "phase3"):
        _emit_phase_resume_skip(
            run_id,
            "phase3",
            manifest.get("run_phases", {}).get("phase3", {}).get("artifact_paths")
            or [],
        )
        print(run_id)
        return run_id
    update_execution_controls(
        manifest,
        "phase3",
        {"report_timeout_sec": report_timeout_sec},
    )
    run_dir = Path(manifest["workspace_root"])
    setup_loggers(
        run_dir=str(run_dir),
        log_id=run_id,
        context={"phase": "phase3", "run_id": run_id},
    )
    log_step(
        "phase3:start",
        run_id=run_id,
        paper_count=len(manifest["papers"]),
        report_timeout_sec=report_timeout_sec,
    )
    if manifest.get("invalid_run") and manifest.get("blocked_after_phase") in {
        "phase0",
        "phase1",
        "phase2",
    }:
        raise RuntimeError(
            "Phase3 blocked because the run is invalid after "
            + str(manifest.get("blocked_after_phase"))
        )
    claims_by_paper, evidences_by_paper, entities_by_paper = _load_phase1_by_paper(
        run_id, manifest
    )
    _ = evidences_by_paper
    graph_path = run_dir / "graph" / "phase2" / "graph.json"
    relations_path = run_dir / "graph" / "phase2" / "relations.json"
    confidence_path = run_dir / "graph" / "phase2" / "confidence.json"
    graph, relations, confidence = _load_phase2_from_db(run_id)
    generated_at = now_iso()
    clusters = build_clusters(
        run_id,
        generated_at,
        manifest,
        claims_by_paper,
        evidences_by_paper,
        relations,
        confidence,
    )
    matrix = build_matrix(run_id, generated_at, manifest, clusters)
    report = build_report(
        run_id,
        generated_at,
        clusters,
        config_groups=config["groups"],
        report_timeout_sec=report_timeout_sec or 90,
    )
    review_report = build_review_report(
        run_id,
        generated_at,
        manifest,
        claims_by_paper,
        evidences_by_paper,
        entities_by_paper,
    )
    final_output = build_final_output(
        run_id,
        generated_at,
        manifest,
        claims_by_paper,
        evidences_by_paper,
        entities_by_paper,
        relations,
        confidence,
        clusters,
        matrix,
        report,
        review_report,
    )
    final_report_text = build_final_report_text(
        manifest=manifest,
        final_output=final_output,
        clusters=clusters,
        matrix=matrix,
        report=report,
        review_report=review_report,
    )
    final_report_payload = {
        "report_id": f"{run_id}:final-report",
        "run_id": run_id,
        "generated_at": generated_at,
        "full_report": final_report_text,
        "final_output": final_output,
        "comparison_matrix": matrix,
        "controversy_report": report,
        "authoritative_surface": clusters.get("authoritative_surface", {}),
        "cross_paper_contract": clusters.get("cross_paper_contract", {}),
        "summary": final_output.get("summary", {}),
        "degraded": bool(report.get("degraded")),
    }
    reports_dir = run_dir / "reports" / "phase3"
    clusters_path = reports_dir / "clusters.json"
    matrix_path = reports_dir / "matrix.json"
    report_path = reports_dir / "controversy-report.json"
    review_report_path = reports_dir / "review-report.json"
    final_output_path = reports_dir / "final-output.json"
    dumped_phase3_artifacts = _persist_phase3_db_projection(
        run_id=run_id,
        generated_at=generated_at,
        artifacts={
            "clusters": clusters,
            "matrix": matrix,
            "controversy-report": report,
            "review-report": review_report,
            "final-output": final_output,
        },
        final_report_payload=final_report_payload,
    )
    _write_validated_json(
        clusters_path, dumped_phase3_artifacts["clusters"], "phase3-clusters"
    )
    _write_validated_json(
        matrix_path, dumped_phase3_artifacts["matrix"], "phase3-matrix"
    )
    _write_validated_json(
        report_path, dumped_phase3_artifacts["controversy-report"], "phase3-report"
    )
    _write_validated_json(
        review_report_path,
        dumped_phase3_artifacts["review-report"],
        "phase3-review-report",
    )
    _write_validated_json(
        final_output_path,
        dumped_phase3_artifacts["final-output"],
        "phase3-final-output",
    )
    artifact_paths = [
        _as_posix(clusters_path),
        _as_posix(matrix_path),
        _as_posix(report_path),
        _as_posix(review_report_path),
        _as_posix(final_output_path),
    ]
    artifact_paths.extend(
        _export_phase3_prd_tree(
            run_dir,
            manifest=manifest,
            dumped_phase3_artifacts=dumped_phase3_artifacts,
            final_report_text=final_report_text,
        )
    )
    phase3_gate = _evaluate_phase3_gate(
        manifest, relations, clusters, matrix, report, review_report, final_output
    )
    degraded = bool(report.get("degraded"))
    _log_artifact_writes(
        "phase3:artifact",
        artifact_paths,
        provider_tier=str(report.get("route", {}).get("provider_tier") or "aggregated"),
        degraded=degraded,
    )
    log_data(
        "phase3:route",
        report.get("route", {}),
        provider_tier=str(report.get("route", {}).get("provider_tier") or "aggregated"),
        degraded=degraded,
    )
    log_data(
        "phase3:controversy",
        {
            "controversy_count": report.get("summary", {}).get("controversy_count", 0),
            "report_timeout_sec": report_timeout_sec or 90,
        },
        provider_tier=str(report.get("route", {}).get("provider_tier") or "aggregated"),
        degraded=degraded,
    )
    update_run_phase(
        manifest,
        "phase3",
        "completed",
        artifact_paths,
        degraded=degraded,
        provider_tier=str(report.get("route", {}).get("provider_tier") or "aggregated"),
        message="Phase3 cluster, matrix, controversy, and final report outputs completed.",
    )
    manifest.setdefault("run_phases", {}).setdefault("phase3", {})["gate"] = phase3_gate
    _mark_invalid_run(
        manifest,
        blocked_after_phase="phase3",
        failures=phase3_gate["failures"],
        message="Phase3 hard gate evaluation completed.",
    )
    sync_manifest_run_control(manifest)
    save_manifest(manifest)
    log_data(
        "phase3:summary",
        {
            "clusters": clusters["summary"],
            "matrix": matrix["summary"],
            "report": report["summary"],
            "review_report": review_report["summary"],
            "final_output": final_output["summary"],
            "gate": phase3_gate,
        },
        provider_tier=str(report.get("route", {}).get("provider_tier") or "aggregated"),
        degraded=degraded,
        artifact_path=_as_posix(report_path),
    )
    finalize_logs()
    if phase3_gate["failures"]:
        raise RuntimeError(
            "Phase3 hard gates failed: " + ", ".join(phase3_gate["failures"])
        )
    print(run_id)
    return run_id


def run_all(
    run_id: str | None,
    input_root: str,
    paper_limit: int | None,
    paper_id: str | None,
    paper_concurrency_limit: int | None = None,
    paper_ids_file: str | None = None,
    l1_timeout_sec: int | None = None,
    visual_timeout_sec: int | None = None,
    network_worker_limit: int | None = None,
    chunk_concurrency_limit_per_paper: int | None = None,
    global_llm_call_limit: int | None = None,
    retry_budget_per_call: int | None = None,
    timeout_per_call_sec: int | None = None,
    phase1_timeout_sec: int | None = None,
    relation_timeout_sec: int | None = None,
    feedback_timeout_sec: int | None = None,
    l2_concurrency_limit: int | None = None,
    report_timeout_sec: int | None = None,
) -> str:
    run_id = run_phase0(
        run_id=run_id,
        input_root=input_root,
        paper_limit=paper_limit,
        paper_id=paper_id,
        paper_concurrency_limit=paper_concurrency_limit,
        paper_ids_file=paper_ids_file,
        l1_timeout_sec=l1_timeout_sec,
        visual_timeout_sec=visual_timeout_sec,
        network_worker_limit=network_worker_limit,
    )
    run_phase1(
        run_id,
        chunk_concurrency_limit_per_paper=chunk_concurrency_limit_per_paper,
        global_llm_call_limit=global_llm_call_limit,
        retry_budget_per_call=retry_budget_per_call,
        timeout_per_call_sec=timeout_per_call_sec,
        phase1_timeout_sec=phase1_timeout_sec,
    )
    run_phase2(
        run_id,
        relation_timeout_sec=relation_timeout_sec,
        feedback_timeout_sec=feedback_timeout_sec,
        l2_concurrency_limit=l2_concurrency_limit,
    )
    run_phase3(run_id, report_timeout_sec=report_timeout_sec)
    return run_id


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Paper claim graph CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("provider-summary")
    parser_embedding_probe = subparsers.add_parser("embedding-live-probe")
    parser_embedding_probe.add_argument(
        "--text", default="embedding live probe", help="Probe text payload"
    )
    subparsers.add_parser("db-check-config")
    parser_db_migrations = subparsers.add_parser("db-migrations")
    parser_db_migrations.add_argument("--apply", action="store_true")
    subparsers.add_parser("db-foundation-status")
    parser_phase0_status = subparsers.add_parser("phase0-status")
    parser_phase0_status.add_argument("--run-id", required=True)
    parser_run_create = subparsers.add_parser("run-create")
    parser_run_create.add_argument("--input-root", default="paper-assets")
    parser_run_create.add_argument("--paper-limit", type=int, default=None)
    parser_run_create.add_argument("--paper-id", default=None)
    parser_run_create.add_argument("--paper-ids-file", default=None)
    parser_run_create.add_argument("--run-id", default=None)
    parser_run_create.add_argument("--paper-concurrency-limit", type=int, default=None)
    parser_run_create.add_argument("--l1-timeout-sec", type=int, default=None)
    parser_run_create.add_argument("--visual-timeout-sec", type=int, default=None)
    parser_run_create.add_argument("--network-worker-limit", type=int, default=None)
    parser_run_status = subparsers.add_parser("run-status")
    parser_run_status.add_argument("--run-id", required=True)
    parser_run_resume_plan = subparsers.add_parser("run-resume-plan")
    parser_run_resume_plan.add_argument("--run-id", required=True)
    parser_runtime_legacy_cleanup = subparsers.add_parser("runtime-legacy-cleanup")
    parser_runtime_legacy_cleanup.add_argument("--input-root", default="paper-assets")
    parser_runtime_legacy_cleanup.add_argument("--apply", action="store_true")

    parser_phase0 = subparsers.add_parser("phase0")
    parser_phase0.add_argument("--input-root", default="paper-assets")
    parser_phase0.add_argument("--paper-limit", type=int, default=None)
    parser_phase0.add_argument("--paper-id", default=None)
    parser_phase0.add_argument("--paper-ids-file", default=None)
    parser_phase0.add_argument("--run-id", default=None)
    parser_phase0.add_argument("--paper-concurrency-limit", type=int, default=None)
    parser_phase0.add_argument("--l1-timeout-sec", type=int, default=None)
    parser_phase0.add_argument("--visual-timeout-sec", type=int, default=None)
    parser_phase0.add_argument("--network-worker-limit", type=int, default=None)

    parser_phase1 = subparsers.add_parser("phase1")
    parser_phase1.add_argument("--run-id", required=True)
    parser_phase1.add_argument(
        "--chunk-concurrency-limit-per-paper", type=int, default=None
    )
    parser_phase1.add_argument("--global-llm-call-limit", type=int, default=None)
    parser_phase1.add_argument("--retry-budget-per-call", type=int, default=None)
    parser_phase1.add_argument("--timeout-per-call-sec", type=int, default=None)
    parser_phase1.add_argument("--phase1-timeout-sec", type=int, default=None)
    parser_phase1.add_argument("--force", action="store_true")

    parser_phase2 = subparsers.add_parser("phase2")
    parser_phase2.add_argument("--run-id", required=True)
    parser_phase2.add_argument("--relation-timeout-sec", type=int, default=None)
    parser_phase2.add_argument("--feedback-timeout-sec", type=int, default=None)
    parser_phase2.add_argument("--l2-concurrency-limit", type=int, default=None)
    parser_phase2.add_argument("--force", action="store_true")

    parser_phase3 = subparsers.add_parser("phase3")
    parser_phase3.add_argument("--run-id", required=True)
    parser_phase3.add_argument("--report-timeout-sec", type=int, default=None)
    parser_phase3.add_argument("--force", action="store_true")

    parser_authoritative_snapshot = subparsers.add_parser("authoritative-snapshot")
    parser_authoritative_snapshot.add_argument("--run-id", required=True)
    parser_authoritative_snapshot.add_argument(
        "--claim-id", dest="claim_ids", action="append", default=[]
    )
    parser_authoritative_snapshot.add_argument(
        "--nearest-pair-limit", type=int, default=5
    )
    parser_authoritative_snapshot.add_argument("--output", default=None)

    parser_repro_compare = subparsers.add_parser("repro-compare")
    parser_repro_compare.add_argument("--run-id", required=True)
    parser_repro_compare.add_argument("--other-run-id", required=True)
    parser_repro_compare.add_argument("--paper-id", required=True)
    parser_repro_compare.add_argument("--output", default=None)

    parser_chunk_fusion_debug_compare = subparsers.add_parser(
        "chunk-fusion-debug-compare"
    )
    parser_chunk_fusion_debug_compare.add_argument("--run-id", required=True)
    parser_chunk_fusion_debug_compare.add_argument("--other-run-id", required=True)
    parser_chunk_fusion_debug_compare.add_argument("--paper-id", required=True)
    parser_chunk_fusion_debug_compare.add_argument("--output", default=None)

    parser_phase1_debug_compare = subparsers.add_parser("phase1-debug-compare")
    parser_phase1_debug_compare.add_argument("--run-id", required=True)
    parser_phase1_debug_compare.add_argument("--other-run-id", required=True)
    parser_phase1_debug_compare.add_argument("--paper-id", required=True)
    parser_phase1_debug_compare.add_argument("--output", default=None)

    parser_run_all = subparsers.add_parser("run-all")
    parser_run_all.add_argument("--input-root", default="paper-assets")
    parser_run_all.add_argument("--paper-limit", type=int, default=None)
    parser_run_all.add_argument("--paper-id", default=None)
    parser_run_all.add_argument("--paper-ids-file", default=None)
    parser_run_all.add_argument("--run-id", default=None)
    parser_run_all.add_argument("--paper-concurrency-limit", type=int, default=None)
    parser_run_all.add_argument("--l1-timeout-sec", type=int, default=None)
    parser_run_all.add_argument("--visual-timeout-sec", type=int, default=None)
    parser_run_all.add_argument("--network-worker-limit", type=int, default=None)
    parser_run_all.add_argument(
        "--chunk-concurrency-limit-per-paper", type=int, default=None
    )
    parser_run_all.add_argument("--global-llm-call-limit", type=int, default=None)
    parser_run_all.add_argument("--retry-budget-per-call", type=int, default=None)
    parser_run_all.add_argument("--timeout-per-call-sec", type=int, default=None)
    parser_run_all.add_argument("--phase1-timeout-sec", type=int, default=None)
    parser_run_all.add_argument("--relation-timeout-sec", type=int, default=None)
    parser_run_all.add_argument("--feedback-timeout-sec", type=int, default=None)
    parser_run_all.add_argument("--l2-concurrency-limit", type=int, default=None)
    parser_run_all.add_argument("--report-timeout-sec", type=int, default=None)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.command == "provider-summary":
        run_provider_summary()
    elif args.command == "embedding-live-probe":
        run_embedding_live_probe(args.text)
    elif args.command == "db-check-config":
        run_db_check_config()
    elif args.command == "db-migrations":
        run_db_migrations(apply=args.apply)
    elif args.command == "db-foundation-status":
        run_db_foundation_status()
    elif args.command == "phase0-status":
        run_phase0_status(args.run_id)
    elif args.command == "run-create":
        run_create(
            args.run_id,
            args.input_root,
            args.paper_limit,
            args.paper_id,
            args.paper_ids_file,
            args.paper_concurrency_limit,
            args.l1_timeout_sec,
            args.visual_timeout_sec,
            args.network_worker_limit,
        )
    elif args.command == "run-status":
        run_status(args.run_id)
    elif args.command == "run-resume-plan":
        run_resume_plan(args.run_id)
    elif args.command == "runtime-legacy-cleanup":
        run_runtime_legacy_cleanup(args.input_root, apply=args.apply)
    elif args.command == "phase0":
        run_phase0(
            args.run_id,
            args.input_root,
            args.paper_limit,
            args.paper_id,
            args.paper_concurrency_limit,
            args.paper_ids_file,
            args.l1_timeout_sec,
            args.visual_timeout_sec,
            args.network_worker_limit,
        )
    elif args.command == "phase1":
        run_phase1(
            args.run_id,
            chunk_concurrency_limit_per_paper=args.chunk_concurrency_limit_per_paper,
            global_llm_call_limit=args.global_llm_call_limit,
            retry_budget_per_call=args.retry_budget_per_call,
            timeout_per_call_sec=args.timeout_per_call_sec,
            phase1_timeout_sec=args.phase1_timeout_sec,
            force=args.force,
        )
    elif args.command == "phase2":
        run_phase2(
            args.run_id,
            relation_timeout_sec=args.relation_timeout_sec,
            feedback_timeout_sec=args.feedback_timeout_sec,
            l2_concurrency_limit=args.l2_concurrency_limit,
            force=args.force,
        )
    elif args.command == "phase3":
        run_phase3(
            args.run_id,
            report_timeout_sec=args.report_timeout_sec,
            force=args.force,
        )
    elif args.command == "authoritative-snapshot":
        run_authoritative_snapshot(
            args.run_id,
            claim_ids=args.claim_ids,
            output_path=args.output,
            nearest_pair_limit=args.nearest_pair_limit,
        )
    elif args.command == "repro-compare":
        run_repro_compare(
            args.run_id,
            args.other_run_id,
            args.paper_id,
            output_path=args.output,
        )
    elif args.command == "chunk-fusion-debug-compare":
        run_chunk_fusion_debug_compare(
            args.run_id,
            args.other_run_id,
            args.paper_id,
            output_path=args.output,
        )
    elif args.command == "phase1-debug-compare":
        run_phase1_debug_compare(
            args.run_id,
            args.other_run_id,
            args.paper_id,
            output_path=args.output,
        )
    elif args.command == "run-all":
        run_all(
            args.run_id,
            args.input_root,
            args.paper_limit,
            args.paper_id,
            args.paper_concurrency_limit,
            args.paper_ids_file,
            args.l1_timeout_sec,
            args.visual_timeout_sec,
            args.network_worker_limit,
            args.chunk_concurrency_limit_per_paper,
            args.global_llm_call_limit,
            args.retry_budget_per_call,
            args.timeout_per_call_sec,
            args.phase1_timeout_sec,
            args.relation_timeout_sec,
            args.feedback_timeout_sec,
            args.l2_concurrency_limit,
            args.report_timeout_sec,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
