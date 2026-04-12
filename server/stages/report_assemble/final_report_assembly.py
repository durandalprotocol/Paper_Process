from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import uuid4

from server.core.settings import load_settings


def build_final_report(
    *,
    run_id: str,
    papers: list[dict[str, Any]],
    clusters: list[dict[str, Any]],
    cluster_details: list[dict[str, Any]],
    matrix_rows: list[dict[str, Any]],
    controversies: list[dict[str, Any]],
    final_claims: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    report_id = str(uuid4())
    settings = load_settings()
    report_dir = settings.runs_root / run_id / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Final report for {run_id}",
        "",
        "## Executive summary",
        f"- papers: {len(papers)}",
        f"- final claims: {len(final_claims)}",
        f"- controversy clusters: {len(controversies)}",
        "- note: current run uses abstract-backed parse bundles when full text is unavailable.",
        "",
        "## Cluster summaries",
    ]
    section_rows: list[dict[str, Any]] = []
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
            f"Matrix rows: {len(matrix_by_cluster.get(cluster['cluster_id'], []))}"
        )
        lines.extend([f"### Cluster {order}", body, ""])
        section_rows.append(
            {
                "section_id": str(uuid4()),
                "report_id": report_id,
                "section_type": "cluster_summary",
                "section_order": order,
                "title": f"Cluster {order}",
                "body": body,
                "refs": {"cluster_id": cluster["cluster_id"]},
            }
        )
    if controversies:
        lines.append("## Controversies")
        for order, controversy in enumerate(controversies, start=1):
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
                    "section_order": 100 + order,
                    "title": f"Controversy {order}",
                    "body": body,
                    "refs": {"controversy_id": controversy["controversy_id"]},
                }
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
                "executive_summary": "\n".join(lines[3:7]),
                "full_report": full_report,
                "output_path": str(output_path),
                "matrix_ref": {"row_count": len(matrix_rows)},
                "degraded": False,
                "degradation_reason": None,
            }
        ],
    }
