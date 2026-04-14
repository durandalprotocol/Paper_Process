from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import uuid4

from server.core.settings import load_settings
from server.stages.report_assemble.topic_tension_writing import (
    build_topic_tension_sections,
)


def build_final_report(
    *,
    run_id: str,
    papers: list[dict[str, Any]],
    clusters: list[dict[str, Any]],
    cluster_members: list[dict[str, Any]],
    cluster_details: list[dict[str, Any]],
    matrix_rows: list[dict[str, Any]],
    controversies: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
    final_evidences: list[dict[str, Any]],
    confidence_scores: list[dict[str, Any]],
    topic_groups: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    report_id = str(uuid4())
    settings = load_settings()
    report_dir = settings.runs_root / run_id / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    paper_by_id = {str(paper.get("paper_id") or ""): paper for paper in papers}
    claim_by_id = {row["final_claim_id"]: row for row in final_claims}
    evidence_by_claim: dict[str, list[dict[str, Any]]] = {}
    for evidence in final_evidences:
        evidence_by_claim.setdefault(
            str(evidence.get("final_claim_id") or ""), []
        ).append(evidence)
    confidence_by_claim = {row["final_claim_id"]: row for row in confidence_scores}
    members_by_cluster: dict[str, list[str]] = {}
    for row in cluster_members:
        members_by_cluster.setdefault(str(row.get("cluster_id") or ""), []).append(
            str(row.get("final_claim_id") or "")
        )
    cluster_rank = {
        row["cluster_id"]: index
        for index, row in enumerate(
            sorted(
                clusters, key=lambda item: item["aggregate_confidence"], reverse=True
            ),
            start=1,
        )
    }
    executive_summary_lines = [
        f"- papers: {len(papers)}",
        f"- final claims: {len(final_claims)}",
        f"- final evidences: {len(final_evidences)}",
        f"- controversy clusters: {len(controversies)}",
        f"- topic tension groups: {len(topic_groups)}",
        "- note: every listed claim section carries claim/evidence/paper refs for audit back-linking.",
        "- note: topic-level tensions are derived overlay only and never rewrite formal controversy clusters.",
    ]
    lines = [
        f"# Final report for {run_id}",
        "",
        "## Executive summary",
        *executive_summary_lines,
        "",
        "## Cluster summaries",
    ]
    section_rows: list[dict[str, Any]] = []
    report_status = "completed"
    failure_reason = None
    if not final_claims:
        report_status = "failed"
        failure_reason = "no_authoritative_final_claims_after_release_gate"
    elif not clusters:
        report_status = "blocked"
        failure_reason = "no_claim_clusters_generated"
    elif not matrix_rows:
        report_status = "blocked"
        failure_reason = "comparison_matrix_missing"
    section_rows.append(
        {
            "section_id": str(uuid4()),
            "report_id": report_id,
            "section_type": "executive_summary",
            "section_order": 1,
            "title": "Executive summary",
            "body": "\n".join(executive_summary_lines),
            "refs": {
                "paper_ids": sorted(paper_by_id),
                "final_claim_ids": [row["final_claim_id"] for row in final_claims],
                "final_evidence_ids": [
                    row["final_evidence_id"] for row in final_evidences
                ],
                "cluster_ids": [row["cluster_id"] for row in clusters],
                "topic_group_count": len(topic_groups),
            },
        }
    )
    detail_by_cluster = {row["cluster_id"]: row for row in cluster_details}
    matrix_by_cluster = {}
    for row in matrix_rows:
        matrix_by_cluster.setdefault(row["cluster_id"], []).append(row)
    for order, cluster in enumerate(
        sorted(clusters, key=lambda item: item["aggregate_confidence"], reverse=True),
        start=1,
    ):
        detail = detail_by_cluster.get(cluster["cluster_id"], {})
        body = (
            f"Representative claim: {detail.get('representative_claim', 'n/a')}\n"
            f"Aggregate confidence: {cluster['aggregate_confidence']}\n"
            f"Cluster type: {cluster['cluster_type']}\n"
            f"Matrix rows: {len(matrix_by_cluster.get(cluster['cluster_id'], []))}\n"
            f"Final claims in cluster: {len(members_by_cluster.get(cluster['cluster_id'], []))}"
        )
        lines.extend([f"### Cluster {order}", body, ""])
        cluster_claim_ids = members_by_cluster.get(cluster["cluster_id"], [])
        cluster_evidence_ids = [
            evidence["final_evidence_id"]
            for claim_id in cluster_claim_ids
            for evidence in evidence_by_claim.get(claim_id, [])
        ]
        cluster_paper_ids = sorted(
            {
                claim_by_id[claim_id]["paper_id"]
                for claim_id in cluster_claim_ids
                if claim_id in claim_by_id
            }
        )
        section_rows.append(
            {
                "section_id": str(uuid4()),
                "report_id": report_id,
                "section_type": "cluster_summary",
                "section_order": 10 + order,
                "title": f"Cluster {order}",
                "body": body,
                "refs": {
                    "cluster_id": cluster["cluster_id"],
                    "final_claim_ids": cluster_claim_ids,
                    "final_evidence_ids": cluster_evidence_ids,
                    "paper_ids": cluster_paper_ids,
                    "matrix_row_ids": [
                        row["row_id"]
                        for row in matrix_by_cluster.get(cluster["cluster_id"], [])
                    ],
                },
            }
        )
    lines.append("## Final claim inventory")
    ordered_claims = sorted(
        final_claims,
        key=lambda row: confidence_by_claim.get(row["final_claim_id"], {}).get(
            "global_confidence", 0.0
        ),
        reverse=True,
    )
    for order, claim in enumerate(ordered_claims, start=1):
        claim_evidences = evidence_by_claim.get(claim["final_claim_id"], [])
        paper = paper_by_id.get(claim["paper_id"], {})
        confidence = confidence_by_claim.get(claim["final_claim_id"], {})
        body = (
            f"Paper: {paper.get('title', claim['paper_id'])}\n"
            f"Claim: {claim['claim_text']}\n"
            f"Direction: {claim['direction']}\n"
            f"Confidence: {confidence.get('global_confidence', 'n/a')}\n"
            f"Evidence count: {len(claim_evidences)}\n"
            f"Exact quote: {claim.get('exact_quote') or 'n/a'}"
        )
        lines.extend([f"### Claim {order}", body, ""])
        section_rows.append(
            {
                "section_id": str(uuid4()),
                "report_id": report_id,
                "section_type": "final_claim",
                "section_order": 200 + order,
                "title": f"Claim {order}",
                "body": body,
                "refs": {
                    "cluster_id": next(
                        (
                            cluster_id
                            for cluster_id, claim_ids in members_by_cluster.items()
                            if claim["final_claim_id"] in claim_ids
                        ),
                        None,
                    ),
                    "final_claim_ids": [claim["final_claim_id"]],
                    "final_evidence_ids": [
                        row["final_evidence_id"] for row in claim_evidences
                    ],
                    "paper_ids": [claim["paper_id"]],
                },
            }
        )
    if controversies:
        lines.append("## Controversies")
        for order, controversy in enumerate(controversies, start=1):
            cluster_claim_ids = members_by_cluster.get(controversy["cluster_id"], [])
            body = (
                f"{controversy['side_a_summary']}\n{controversy['side_b_summary']}\n"
                f"Current resolution: {controversy['current_resolution']}"
            )
            lines.extend([f"### Controversy {order}", body, ""])
            section_rows.append(
                {
                    "section_id": str(uuid4()),
                    "report_id": report_id,
                    "section_type": "controversy",
                    "section_order": 500 + order,
                    "title": f"Controversy {order}",
                    "body": body,
                    "refs": {
                        "controversy_id": controversy["controversy_id"],
                        "cluster_id": controversy["cluster_id"],
                        "final_claim_ids": cluster_claim_ids,
                        "paper_ids": sorted(
                            {
                                claim_by_id[claim_id]["paper_id"]
                                for claim_id in cluster_claim_ids
                                if claim_id in claim_by_id
                            }
                        ),
                    },
                }
            )
    topic_lines, topic_sections = build_topic_tension_sections(
        report_id=report_id,
        start_order=700,
        topic_groups=topic_groups,
    )
    lines.extend([*topic_lines, ""])
    section_rows.extend(topic_sections)
    if report_status != "completed":
        lines.extend(
            [
                "## Report assembly status",
                f"report_status: {report_status}",
                f"failure_reason: {failure_reason}",
                "",
            ]
        )
    full_report = "\n".join(lines).strip() + "\n"
    output_path = report_dir / "final_report.txt"
    output_path.write_text(full_report, encoding="utf-8")
    return {
        "report_sections_final_report_assembly": section_rows,
        "final_reports_final_report_assembly": [
            {
                "report_id": report_id,
                "run_id": run_id,
                "executive_summary": "\n".join(executive_summary_lines),
                "full_report": full_report,
                "output_path": str(output_path),
                "matrix_ref": {
                    "row_count": len(matrix_rows),
                    "cluster_rank": cluster_rank,
                    "topic_overlay": {"group_count": len(topic_groups)},
                },
                "report_status": report_status,
                "failure_reason": failure_reason,
            }
        ],
    }
