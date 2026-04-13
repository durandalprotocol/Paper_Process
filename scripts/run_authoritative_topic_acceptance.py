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
    analysis_results_table_specs,
)
from server.orchestrator.pipeline import ArchitectAdditionPipeline


_SPEC_BY_OUTPUT = {spec.output_name: spec for spec in analysis_results_table_specs()}
_FORMAL_ANALYSIS_OUTPUTS = (
    "cross_paper_relations_cross_paper_relation_judgement",
    "confidence_scores_confidence_propagation",
    "claim_clusters_claim_cluster_building",
    "comparison_matrix_comparison_matrix_building",
    "controversy_reports_controversy_report_writing",
    "final_reports_final_report_assembly",
    "report_sections_final_report_assembly",
)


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
    args = parser.parse_args()

    source_paper_ids = _fetch_source_run_paper_ids(args.source_run_id)
    if not source_paper_ids:
        raise SystemExit("source run has no authoritative paper ids")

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

    pipeline_payload = pipeline.run_topic_research(
        run_id=args.target_run_id,
        query=args.query,
        paper_limit=len(source_paper_ids),
        paper_ids=source_paper_ids,
    )

    formal_counts = _fetch_formal_counts(args.target_run_id)
    final_report_row = _fetch_single_payload(
        "final_reports_final_report_assembly", args.target_run_id
    )
    report_path = str(
        (final_report_row or {}).get("output_path")
        or pipeline_payload.get("final_report_output_path")
        or ""
    )
    report_markers = _read_report_markers(report_path)

    summary_payload = {
        "validation_scope": "full_acceptance_authoritative_rerun",
        "full_acceptance_eligible": True,
        "full_chain_authoritative_input": bool(
            pipeline_payload.get("full_chain_authoritative_input")
        ),
        "persists_authoritative_analysis_tables": True,
        "source_run_id": args.source_run_id,
        "target_run_id": args.target_run_id,
        "query": args.query,
        "source_paper_ids": source_paper_ids,
        "paper_count": len(source_paper_ids),
        "pipeline_analysis_table_counts": pipeline_payload.get("analysis_table_counts")
        or {},
        "formal_analysis_table_counts": formal_counts,
        "final_report_path": report_path,
        "final_report_row_present": final_report_row is not None,
        "final_report_degraded": (final_report_row or {}).get("degraded"),
        "topic_overlay_report_markers": report_markers,
        "note": (
            "This path executes the authoritative pipeline with Postgres repositories, "
            "persists target-run formal analysis tables, and only treats runs/debug output "
            "as a derived audit aid."
        ),
    }

    debug_dir = load_settings().runs_root / args.target_run_id / "debug"
    debug_dir.mkdir(parents=True, exist_ok=True)
    summary_path = write_json(
        debug_dir / "authoritative-topic-acceptance-summary.json",
        summary_payload,
    )
    summary_payload["summary_path"] = str(summary_path)
    print(json.dumps(summary_payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
