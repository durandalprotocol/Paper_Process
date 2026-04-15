from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from server.core.db_runtime import connect_database
from server.core.json_io import write_json
from server.core.settings import load_settings
from server.infrastructure.clients.local_retrieval import LocalPaperAssetRetrievalClient
from server.infrastructure.db.models.analysis_results import (
    AnalysisTableSpec,
    analysis_results_table_specs,
)
from server.orchestrator.pipeline import ArchitectAdditionPipeline


_SPEC_BY_OUTPUT = {spec.output_name: spec for spec in analysis_results_table_specs()}
_FORMAL_ANALYSIS_OUTPUTS = (
    "cross_paper_relations_cross_paper_relation_judgement",
    "confidence_scores_confidence_propagation",
    "robustness_checks",
    "claim_clusters_claim_cluster_building",
    "comparison_matrix_comparison_matrix_building",
    "controversy_reports_controversy_report_writing",
    "final_reports_final_report_assembly",
    "report_sections_final_report_assembly",
)
_PHASE1_OUTPUT_NAMES = tuple(
    spec.output_name
    for spec in analysis_results_table_specs()
    if spec.schema == "phase1"
)


def _build_pipeline() -> ArchitectAdditionPipeline:
    pipeline = ArchitectAdditionPipeline.build(
        repository_mode="postgres",
        retrieval_client=LocalPaperAssetRetrievalClient(),
    )
    if type(pipeline.analysis_repository).__name__ != "PostgresAnalysisRepository":
        raise SystemExit("authoritative acceptance requires PostgresAnalysisRepository")
    if type(pipeline.repository).__name__ != "PostgresUpstreamAuthorityRepository":
        raise SystemExit(
            "authoritative acceptance requires PostgresUpstreamAuthorityRepository"
        )
    return pipeline


def _fetch_source_run_paper_ids(source_run_id: str) -> list[str]:
    with connect_database() as conn, conn.cursor() as cur:
        cur.execute(
            """
            select paper_id::text
            from public.run_paper_links_paper_retrieval
            where run_id = %s::uuid
            order by retrieval_rank asc, paper_id asc
            """,
            (source_run_id,),
        )
        return [str(row[0]) for row in cur.fetchall() if str(row[0]).strip()]


def _fetch_source_run_papers(source_run_id: str) -> list[dict[str, Any]]:
    with connect_database() as conn, conn.cursor() as cur:
        cur.execute(
            """
            select row_to_json(t)
            from (
                select
                    links.paper_id::text as paper_id,
                    papers.pmid,
                    papers.title,
                    papers.journal,
                    papers.publication_date,
                    contents.source_basis
                from public.run_paper_links_paper_retrieval as links
                join public.papers_paper_retrieval as papers
                  on papers.paper_id = links.paper_id
                left join public.paper_contents_content_acquisition as contents
                  on contents.paper_id = links.paper_id
                where links.run_id = %s::uuid
                order by links.retrieval_rank asc, links.paper_id asc
            ) as t
            """,
            (source_run_id,),
        )
        return [dict(row[0]) for row in cur.fetchall() if row and row[0]]


def _fetch_formal_counts(run_id: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    with connect_database() as conn, conn.cursor() as cur:
        for output_name in _FORMAL_ANALYSIS_OUTPUTS:
            spec = _SPEC_BY_OUTPUT[output_name]
            cur.execute(
                f"SELECT COUNT(*)::int FROM {spec.qualified_name} WHERE run_id = %s::uuid",
                (run_id,),
            )
            counts[output_name] = int(cur.fetchone()[0])
    return counts


def _fetch_single_payload(output_name: str, run_id: str) -> dict[str, Any] | None:
    spec = _SPEC_BY_OUTPUT[output_name]
    order_clause = " ORDER BY order_index" if spec.include_order_index else ""
    with connect_database() as conn, conn.cursor() as cur:
        cur.execute(
            f"SELECT payload FROM {spec.qualified_name} WHERE run_id = %s::uuid{order_clause}",
            (run_id,),
        )
        row = cur.fetchone()
    if row is None:
        return None
    return dict(row[0])


def _fetch_output_rows(spec: AnalysisTableSpec, run_id: str) -> list[dict[str, Any]]:
    order_clause = " ORDER BY order_index" if spec.include_order_index else ""
    with connect_database() as conn, conn.cursor() as cur:
        cur.execute(
            f"SELECT payload FROM {spec.qualified_name} WHERE run_id = %s::uuid{order_clause}",
            (run_id,),
        )
        return [dict(row[0]) for row in cur.fetchall() if row and row[0]]


def _fetch_run_outputs(
    run_id: str,
    *,
    output_names: tuple[str, ...] | list[str] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    names = output_names or tuple(_SPEC_BY_OUTPUT)
    return {
        output_name: _fetch_output_rows(_SPEC_BY_OUTPUT[output_name], run_id)
        for output_name in names
    }


def _clone_rows_with_run_id(
    rows: list[dict[str, Any]], target_run_id: str
) -> list[dict[str, Any]]:
    cloned: list[dict[str, Any]] = []
    for row in rows:
        payload = dict(row)
        payload["run_id"] = target_run_id
        cloned.append(payload)
    return cloned


def _clone_outputs_with_run_id(
    outputs: dict[str, list[dict[str, Any]]],
    target_run_id: str,
) -> dict[str, list[dict[str, Any]]]:
    return {
        output_name: _clone_rows_with_run_id(rows, target_run_id)
        for output_name, rows in outputs.items()
    }


def _bounded_authoritative_rerun(
    *,
    source_run_id: str,
    target_run_id: str,
    query: str,
) -> dict[str, Any]:
    source_papers = _fetch_source_run_papers(source_run_id)
    if not source_papers:
        raise SystemExit("source run has no authoritative paper rows")
    source_phase1_outputs = _fetch_run_outputs(
        source_run_id,
        output_names=_PHASE1_OUTPUT_NAMES,
    )
    source_relations = _fetch_output_rows(
        _SPEC_BY_OUTPUT["cross_paper_relations_cross_paper_relation_judgement"],
        source_run_id,
    )
    required_outputs = (
        "final_claims_semantic_deduplication",
        "final_evidences_semantic_deduplication",
        "entity_registry_claim_normalization",
        "entity_registry_claim_links_claim_normalization",
    )
    missing_required = [
        output_name
        for output_name in required_outputs
        if not source_phase1_outputs.get(output_name)
    ]
    if missing_required:
        raise SystemExit(
            "source run missing authoritative formal inputs: "
            + ", ".join(missing_required)
        )
    if not source_relations:
        raise SystemExit(
            "source run missing authoritative cross_paper_relations_cross_paper_relation_judgement"
        )

    pipeline = _build_pipeline()

    target_phase1_outputs = _clone_outputs_with_run_id(
        source_phase1_outputs,
        target_run_id,
    )
    target_relations = _clone_rows_with_run_id(source_relations, target_run_id)
    claim_relation_outputs = pipeline.claim_relation_build_service.run(
        run_id=target_run_id,
        papers=source_papers,
        final_claim_extract_outputs=target_phase1_outputs,
        coverage_gaps=target_phase1_outputs["coverage_gaps_embedding_cluster_recall"],
        cross_source_flags=[],
        authoritative_relations=target_relations,
    )
    report_outputs = pipeline.report_assemble_service.run(
        run_id=target_run_id,
        papers=source_papers,
        final_claim_extract_outputs=target_phase1_outputs,
        claim_relation_outputs=claim_relation_outputs,
    )
    analysis_outputs = {
        **target_phase1_outputs,
        **claim_relation_outputs,
        **report_outputs,
    }
    ensure_context = getattr(pipeline.analysis_repository, "ensure_context", None)
    if callable(ensure_context):
        ensure_context(target_run_id, source_papers)
    pipeline.analysis_repository.replace_run_outputs(target_run_id, analysis_outputs)
    return {
        "papers": source_papers,
        "source_phase1_outputs": source_phase1_outputs,
        "analysis_outputs": analysis_outputs,
        "source_relation_count": len(source_relations),
        "analysis_table_counts": pipeline.analysis_repository.count_rows_by_table(
            target_run_id
        ),
    }


def _full_chain_authoritative_run(
    *,
    source_run_id: str,
    target_run_id: str,
    query: str,
) -> dict[str, Any]:
    source_paper_ids = _fetch_source_run_paper_ids(source_run_id)
    if not source_paper_ids:
        raise SystemExit("source run has no authoritative paper ids")
    pipeline = _build_pipeline()
    return pipeline.run_topic_research(
        run_id=target_run_id,
        query=query,
        paper_limit=len(source_paper_ids),
        paper_ids=source_paper_ids,
        retrieval_source="local_paper_assets",
    )


def _read_report_markers(report_path: str) -> dict[str, Any]:
    path = Path(report_path)
    if not path.exists():
        return {
            "report_file_exists": False,
            "topic_level_tensions_present": False,
            "topic_tension_groups_line": None,
        }
    lines = path.read_text(encoding="utf-8").splitlines()
    return {
        "report_file_exists": True,
        "topic_level_tensions_present": any(
            line.strip() == "## Topic-level tensions" for line in lines
        ),
        "topic_tension_groups_line": next(
            (
                line.strip()
                for line in lines
                if line.strip().startswith("- topic tension groups:")
            ),
            None,
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-run-id", required=True)
    parser.add_argument("--target-run-id", required=True)
    parser.add_argument("--query", required=True)
    parser.add_argument(
        "--mode",
        choices=("full_acceptance", "bounded_targeted_rerun"),
        default="full_acceptance",
    )
    args = parser.parse_args()

    source_paper_ids = _fetch_source_run_paper_ids(args.source_run_id)
    if not source_paper_ids:
        raise SystemExit("source run has no authoritative paper ids")

    if args.mode == "full_acceptance":
        run_payload = _full_chain_authoritative_run(
            source_run_id=args.source_run_id,
            target_run_id=args.target_run_id,
            query=args.query,
        )
        validation_scope = "full_chain_authoritative_run"
        full_chain_authoritative_input = True
        upstream_snapshot = {
            "validation_scope": validation_scope,
            "source_run_id": args.source_run_id,
            "target_run_id": args.target_run_id,
            "stage_boundary": "same target run executes authoritative full chain from PaperIntake through ReportAssemble",
            "source_paper_ids": source_paper_ids,
            "retrieved_papers": run_payload.get("retrieved_papers") or [],
            "upstream_authoritative_input_summary": run_payload.get(
                "upstream_authoritative_input_summary"
            )
            or {},
        }
    else:
        run_payload = _bounded_authoritative_rerun(
            source_run_id=args.source_run_id,
            target_run_id=args.target_run_id,
            query=args.query,
        )
        validation_scope = "authoritative_stage_boundary_rerun"
        full_chain_authoritative_input = False
        target_snapshot = _fetch_run_outputs(args.target_run_id)
        upstream_snapshot = {
            "validation_scope": validation_scope,
            "source_run_id": args.source_run_id,
            "target_run_id": args.target_run_id,
            "stage_boundary": "reuse authoritative formal inputs through cross_paper_relations_cross_paper_relation_judgement, rerun confidence/report outputs",
            "papers": run_payload["papers"],
            "authoritative_inputs": _clone_outputs_with_run_id(
                run_payload["source_phase1_outputs"],
                args.target_run_id,
            ),
            "cross_paper_relations_cross_paper_relation_judgement": target_snapshot[
                "cross_paper_relations_cross_paper_relation_judgement"
            ],
        }

    target_snapshot = _fetch_run_outputs(args.target_run_id)
    formal_counts = _fetch_formal_counts(args.target_run_id)
    final_report_row = _fetch_single_payload(
        "final_reports_final_report_assembly", args.target_run_id
    )
    report_path = str(
        (final_report_row or {}).get("output_path")
        or (
            report_outputs[0].get("output_path")
            if (
                report_outputs := target_snapshot["final_reports_final_report_assembly"]
            )
            else ""
        )
        or ""
    )
    report_markers = _read_report_markers(report_path)

    debug_dir = load_settings().runs_root / args.target_run_id / "debug"
    debug_dir.mkdir(parents=True, exist_ok=True)
    upstream_snapshot_path = write_json(
        debug_dir / "upstream-snapshot.json", upstream_snapshot
    )
    analysis_snapshot_path = write_json(
        debug_dir / "analysis-snapshot.json", target_snapshot
    )

    summary_payload = {
        "validation_scope": validation_scope,
        "full_acceptance_eligible": validation_scope == "full_chain_authoritative_run",
        "full_chain_authoritative_input": full_chain_authoritative_input,
        "persists_authoritative_analysis_tables": True,
        "mode": args.mode,
        "source_run_id": args.source_run_id,
        "target_run_id": args.target_run_id,
        "query": args.query,
        "source_paper_ids": source_paper_ids,
        "paper_count": len(source_paper_ids),
        "pipeline_analysis_table_counts": run_payload["analysis_table_counts"],
        "formal_analysis_table_counts": formal_counts,
        "source_cross_paper_relation_count": (
            run_payload.get("source_relation_count")
            if isinstance(run_payload, dict)
            else None
        ),
        "final_report_path": report_path,
        "final_report_row_present": final_report_row is not None,
        "final_report_degraded": (final_report_row or {}).get("degraded"),
        "topic_overlay_report_markers": report_markers,
        "note": (
            "This path runs the same target run through the authoritative full chain and "
            "treats runs/debug output only as derived audit evidence."
            if validation_scope == "full_chain_authoritative_run"
            else "This bounded targeted path reuses authoritative formal DB objects from "
            "the source run through cross_paper_relations_cross_paper_relation_judgement, "
            "reruns confidence/report assembly for the target run, persists target-run "
            "formal analysis tables, and is not full_acceptance."
        ),
        "snapshot_paths": {
            "upstream": str(upstream_snapshot_path),
            "analysis": str(analysis_snapshot_path),
        },
    }

    summary_path = write_json(
        debug_dir / "authoritative-topic-acceptance-summary.json",
        summary_payload,
    )
    summary_payload["summary_path"] = str(summary_path)
    print(json.dumps(summary_payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
