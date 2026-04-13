from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from server.core.json_io import write_json
from server.core.settings import load_settings
from server.core.db_runtime import connect_database
from server.infrastructure.db.models.analysis_results import (
    analysis_results_table_specs,
)
from server.stages.claim_relation_build.service import ClaimRelationBuildService
from server.stages.report_assemble.service import ReportAssembleService


_SPEC_BY_OUTPUT = {spec.output_name: spec for spec in analysis_results_table_specs()}


def _fetch_run_rows(output_name: str, run_id: str) -> list[dict[str, Any]]:
    spec = _SPEC_BY_OUTPUT[output_name]
    order_clause = " ORDER BY order_index" if spec.include_order_index else ""
    with connect_database() as conn, conn.cursor() as cur:
        cur.execute(
            f"SELECT payload FROM {spec.qualified_name} WHERE run_id = %s::uuid{order_clause}",
            (run_id,),
        )
        return [dict(row[0]) for row in cur.fetchall()]


def _fetch_source_papers(run_id: str) -> list[dict[str, Any]]:
    with connect_database() as conn, conn.cursor() as cur:
        cur.execute(
            """
            select p.paper_id::text, p.pmid, p.title, p.journal, p.publication_date, c.source_basis
            from public.run_paper_links_paper_retrieval r
            join public.papers_paper_retrieval p on p.paper_id = r.paper_id
            left join public.paper_contents_content_acquisition c on c.paper_id = r.paper_id
            where r.run_id = %s::uuid
            order by p.title
            """,
            (run_id,),
        )
        return [
            {
                "paper_id": row[0],
                "pmid": row[1],
                "title": row[2],
                "journal": row[3],
                "publication_date": row[4],
                "source_basis": row[5],
            }
            for row in cur.fetchall()
        ]


def _clone_rows_for_target(
    rows: list[dict[str, Any]], target_run_id: str
) -> list[dict[str, Any]]:
    cloned: list[dict[str, Any]] = []
    for row in rows:
        cloned_row = dict(row)
        cloned_row["run_id"] = target_run_id
        cloned.append(cloned_row)
    return cloned


def _normalize_claim_role(value: Any) -> str:
    lowered = str(value or "").lower()
    if "recommend" in lowered:
        return "recommendation"
    if "primary" in lowered or "finding" in lowered:
        return "primary_finding"
    return lowered or "primary_finding"


def _normalize_direction(value: Any) -> str:
    lowered = str(value or "").lower()
    if lowered in {"positive", "support", "supports", "supportive"}:
        return "supportive"
    if lowered in {"negative", "contradict", "contradictory", "harm"}:
        return "contradictory"
    return "mixed"


def _normalize_evidence_level(claim: dict[str, Any]) -> str:
    if claim.get("exact_quote"):
        return "quoted_result"
    return "structured_full_text"


def _normalize_study_design(claim: dict[str, Any]) -> str:
    if claim.get("study_design"):
        return str(claim["study_design"])
    if claim.get("paper_genre"):
        return str(claim["paper_genre"])
    return "full_text_inference"


def _normalize_strength(value: Any) -> str:
    if isinstance(value, (int, float)):
        if value >= 3:
            return "high"
        if value >= 2:
            return "moderate"
        return "low"
    lowered = str(value or "").lower()
    if lowered in {"high", "strong"}:
        return "high"
    if lowered in {"moderate", "medium"}:
        return "moderate"
    return "low"


def _normalize_stance(value: Any) -> str:
    lowered = str(value or "").lower()
    if lowered in {"support", "supports", "supportive"}:
        return "supports"
    if lowered in {"contradict", "contradicts", "contradictory"}:
        return "contradicts"
    return "supports"


def _normalize_final_claims(
    rows: list[dict[str, Any]], target_run_id: str
) -> list[dict[str, Any]]:
    normalized_rows: list[dict[str, Any]] = []
    for row in rows:
        normalized = dict(row)
        normalized["run_id"] = target_run_id
        normalized["claim_role"] = _normalize_claim_role(row.get("claim_role"))
        normalized["direction"] = _normalize_direction(row.get("direction"))
        normalized["evidence_level"] = _normalize_evidence_level(row)
        normalized["study_design"] = _normalize_study_design(row)
        normalized.setdefault("source_scope", "current_paper")
        normalized.setdefault("quality_flags", [])
        normalized.setdefault("entity_refs", [])
        normalized.setdefault("drugs", row.get("drugs") or [])
        normalized.setdefault("outcomes", row.get("outcomes") or [])
        normalized.setdefault("populations", row.get("populations") or [])
        normalized.setdefault(
            "source_papers", row.get("source_papers") or [row.get("paper_id")]
        )
        normalized.setdefault("conflict_notes", row.get("conflict_notes") or [])
        normalized.setdefault(
            "granularity_level", row.get("granularity_level") or "atomic"
        )
        normalized.setdefault("normalized_claim_id", row.get("normalized_claim_id"))
        normalized_rows.append(normalized)
    return normalized_rows


def _normalize_final_evidences(
    rows: list[dict[str, Any]],
    *,
    target_run_id: str,
    paper_by_claim_id: dict[str, str],
) -> list[dict[str, Any]]:
    normalized_rows: list[dict[str, Any]] = []
    for row in rows:
        normalized = dict(row)
        normalized["run_id"] = target_run_id
        normalized["paper_id"] = row.get("paper_id") or paper_by_claim_id.get(
            str(row.get("final_claim_id") or row.get("claim_id") or "")
        )
        normalized["stance"] = _normalize_stance(row.get("stance"))
        normalized["strength"] = _normalize_strength(row.get("strength"))
        normalized.setdefault("quality_flags", [])
        normalized.setdefault("provenance_refs", row.get("provenance_refs") or [])
        normalized_rows.append(normalized)
    return normalized_rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-run-id", required=True)
    parser.add_argument("--target-run-id", required=True)
    args = parser.parse_args()

    source_papers = _fetch_source_papers(args.source_run_id)
    if not source_papers:
        raise SystemExit("source run has no papers")
    if not any(
        str(paper.get("source_basis") or "") == "full_text" for paper in source_papers
    ):
        raise SystemExit(
            "source run is not suitable for positive validation: no full_text papers"
        )

    source_final_claims = _fetch_run_rows(
        "final_claims_semantic_deduplication", args.source_run_id
    )
    normalized_final_claims = _normalize_final_claims(
        source_final_claims, args.target_run_id
    )
    paper_by_claim_id = {
        str(row.get("final_claim_id") or ""): str(row.get("paper_id") or "")
        for row in normalized_final_claims
    }
    final_claim_extract_outputs = {
        "final_claims_semantic_deduplication": normalized_final_claims,
        "final_evidences_semantic_deduplication": _normalize_final_evidences(
            _fetch_run_rows(
                "final_evidences_semantic_deduplication", args.source_run_id
            ),
            target_run_id=args.target_run_id,
            paper_by_claim_id=paper_by_claim_id,
        ),
        "entity_registry_claim_normalization": _clone_rows_for_target(
            _fetch_run_rows("entity_registry_claim_normalization", args.source_run_id),
            args.target_run_id,
        ),
        "entity_registry_claim_links_claim_normalization": _clone_rows_for_target(
            _fetch_run_rows(
                "entity_registry_claim_links_claim_normalization", args.source_run_id
            ),
            args.target_run_id,
        ),
    }
    if not final_claim_extract_outputs["final_claims_semantic_deduplication"]:
        raise SystemExit("source run has no authoritative final claims")

    claim_relation_outputs = ClaimRelationBuildService().run(
        run_id=args.target_run_id,
        papers=source_papers,
        final_claim_extract_outputs=final_claim_extract_outputs,
    )
    report_outputs = ReportAssembleService().run(
        run_id=args.target_run_id,
        papers=source_papers,
        final_claim_extract_outputs=final_claim_extract_outputs,
        claim_relation_outputs=claim_relation_outputs,
    )
    debug_dir = load_settings().runs_root / args.target_run_id / "debug"
    debug_dir.mkdir(parents=True, exist_ok=True)
    validation_summary_path = write_json(
        debug_dir / "targeted-relation-report-validation.json",
        {
            "validation_scope": "targeted_relation_report_validation",
            "full_acceptance_eligible": False,
            "full_chain_authoritative_input": False,
            "persists_authoritative_analysis_tables": False,
            "source_run_id": args.source_run_id,
            "target_run_id": args.target_run_id,
            "reused_authoritative_source_outputs": [
                "final_claims_semantic_deduplication",
                "final_evidences_semantic_deduplication",
                "entity_registry_claim_normalization",
                "entity_registry_claim_links_claim_normalization",
            ],
            "rerun_scope": [
                "ClaimRelationBuild",
                "ReportAssemble",
            ],
            "note": (
                "This script reuses authoritative final objects from source_run_id in memory and "
                "only rebuilds ClaimRelationBuild -> ReportAssemble for targeted validation. "
                "It does not persist authoritative analysis tables for target_run_id and must not "
                "be used as full acceptance evidence."
            ),
            "render_only_final_report_path": report_outputs[
                "final_reports_final_report_assembly"
            ][0]["output_path"],
        },
    )
    payload = {
        "validation_scope": "targeted_relation_report_validation",
        "full_acceptance_eligible": False,
        "full_chain_authoritative_input": False,
        "persists_authoritative_analysis_tables": False,
        "source_run_id": args.source_run_id,
        "target_run_id": args.target_run_id,
        "reused_authoritative_source_outputs": [
            "final_claims_semantic_deduplication",
            "final_evidences_semantic_deduplication",
            "entity_registry_claim_normalization",
            "entity_registry_claim_links_claim_normalization",
        ],
        "rerun_scope": [
            "ClaimRelationBuild",
            "ReportAssemble",
        ],
        "note": (
            "This script reuses authoritative final objects from source_run_id in memory and only "
            "rebuilds ClaimRelationBuild -> ReportAssemble for targeted validation. "
            "It does not persist authoritative analysis tables for target_run_id and must not be "
            "used as full acceptance evidence."
        ),
        "paper_count": len(source_papers),
        "final_claims": len(
            final_claim_extract_outputs["final_claims_semantic_deduplication"]
        ),
        "relations": len(
            claim_relation_outputs[
                "cross_paper_relations_cross_paper_relation_judgement"
            ]
        ),
        "confidence_scores": len(
            claim_relation_outputs["confidence_scores_confidence_propagation"]
        ),
        "clusters": len(report_outputs["claim_clusters_claim_cluster_building"]),
        "matrix_rows": len(
            report_outputs["comparison_matrix_comparison_matrix_building"]
        ),
        "controversies": len(
            report_outputs["controversy_reports_controversy_report_writing"]
        ),
        "final_report_path": report_outputs["final_reports_final_report_assembly"][0][
            "output_path"
        ],
        "validation_summary_path": str(validation_summary_path),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
