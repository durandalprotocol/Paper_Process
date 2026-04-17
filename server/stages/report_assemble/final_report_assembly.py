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
    cluster_blockers: list[dict[str, Any]],
    cluster_members: list[dict[str, Any]],
    cluster_details: list[dict[str, Any]],
    matrix_rows: list[dict[str, Any]],
    controversies: list[dict[str, Any]],
    controversy_blockers: list[dict[str, Any]],
    final_evidences: list[dict[str, Any]],
    confidence_scores: list[dict[str, Any]],
    report_status_override: str | None = None,
    failure_reason_override: str | None = None,
) -> dict[str, list[dict[str, Any]]]:
    report_id = str(uuid4())
    settings = load_settings()
    report_dir = settings.runs_root / run_id / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    paper_by_id = {str(paper.get("paper_id") or ""): paper for paper in papers}
    evidence_by_claim: dict[str, list[dict[str, Any]]] = {}
    paper_ids_by_claim: dict[str, set[str]] = {}
    for evidence in final_evidences:
        claim_id = str(evidence.get("final_claim_id") or "")
        evidence_by_claim.setdefault(claim_id, []).append(evidence)
        paper_id = str(evidence.get("paper_id") or "")
        if paper_id:
            paper_ids_by_claim.setdefault(claim_id, set()).add(paper_id)
    unstable_confidences = [
        row for row in confidence_scores if not bool(row.get("confidence_stable", True))
    ]
    members_by_cluster: dict[str, list[str]] = {}
    cluster_by_claim: dict[str, str] = {}
    for row in cluster_members:
        cluster_id = str(row.get("cluster_id") or "")
        claim_id = str(row.get("final_claim_id") or "")
        members_by_cluster.setdefault(cluster_id, []).append(claim_id)
        cluster_by_claim[claim_id] = cluster_id
    detail_by_cluster = {row["cluster_id"]: row for row in cluster_details}
    representative_failures = [
        row
        for row in cluster_details
        if str(row.get("representative_claim") or "").strip()
        == "Representative claim unavailable: representative_generation_failed"
        or "representative_generation_failed" in (row.get("quality_flags") or [])
    ]
    matrix_by_cluster: dict[str, list[dict[str, Any]]] = {}
    for row in matrix_rows:
        matrix_by_cluster.setdefault(str(row.get("cluster_id") or ""), []).append(row)
    cluster_rank = {
        row["cluster_id"]: index
        for index, row in enumerate(
            sorted(
                clusters,
                key=lambda item: (
                    -item["aggregate_confidence"],
                    str(item.get("stable_member_signature") or item["cluster_id"]),
                ),
            ),
            start=1,
        )
    }
    report_status = "completed"
    failure_reason = None
    if not confidence_scores:
        report_status = "failed"
        failure_reason = "no_authoritative_final_claims_after_release_gate"
    elif not clusters:
        report_status = "blocked"
        failure_reason = "no_claim_clusters_generated"
    elif not matrix_rows:
        report_status = "blocked"
        failure_reason = "comparison_matrix_missing"
    elif unstable_confidences:
        report_status = "blocked"
        failure_reason = "confidence_propagation_unstable"
    elif representative_failures:
        report_status = "blocked"
        failure_reason = "representative_generation_failed"
    elif cluster_blockers:
        report_status = "blocked"
        failure_reason = str(
            cluster_blockers[0].get("failure_reason") or "cluster_build_blocked"
        )
    elif controversy_blockers:
        report_status = "blocked"
        failure_reason = str(
            controversy_blockers[0].get("failure_reason") or "controversy_not_auditable"
        )
    elif _contains_non_auditable_controversy(controversies):
        report_status = "blocked"
        failure_reason = "controversy_not_auditable"
    if report_status_override:
        report_status = report_status_override
    if failure_reason_override:
        failure_reason = failure_reason_override
    executive_summary_lines = [
        f"- papers: {len(papers)}",
        f"- final claims: {len(confidence_scores)}",
        f"- final evidences: {len(final_evidences)}",
        f"- controversy clusters: {len(controversies)}",
        f"- report_status: {report_status}",
        "- note: every listed report section carries claim/evidence/paper refs for audit back-linking.",
    ]
    if failure_reason:
        executive_summary_lines.append(f"- failure_reason: {failure_reason}")
    if representative_failures:
        executive_summary_lines.append(
            f"- representative_failures: {len(representative_failures)} clusters missing authoritative representative claims"
        )
    if unstable_confidences:
        executive_summary_lines.append(
            f"- uncertainty: {len(unstable_confidences)}/{len(confidence_scores)} "
            "claims remain confidence_stable=false and must be reviewed as unresolved."
        )
    lines = [
        f"# Final report for {run_id}",
        "",
        "## Executive summary",
        *executive_summary_lines,
        "",
    ]
    section_rows: list[dict[str, Any]] = []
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
                "final_claim_ids": [
                    str(row.get("final_claim_id") or "") for row in confidence_scores
                ],
                "final_evidence_ids": [
                    row["final_evidence_id"] for row in final_evidences
                ],
                "cluster_ids": [row["cluster_id"] for row in clusters],
            },
        }
    )
    if unstable_confidences:
        uncertainty_lines = [
            "The following authoritative final claims remain unstable after confidence propagation; treat this final report as blocked rather than completed.",
        ]
        uncertainty_claim_ids: list[str] = []
        uncertainty_paper_ids: list[str] = []
        for row in unstable_confidences:
            claim_id = str(row.get("final_claim_id") or "")
            cluster_id = cluster_by_claim.get(claim_id, "")
            detail = detail_by_cluster.get(cluster_id, {})
            representative_claim = str(detail.get("representative_claim") or "n/a")
            linked_paper_ids = sorted(paper_ids_by_claim.get(claim_id, set()))
            paper_label = (
                ", ".join(
                    str(paper_by_id.get(paper_id, {}).get("title") or paper_id)
                    for paper_id in linked_paper_ids
                )
                or "unknown paper"
            )
            uncertainty_lines.append(
                "- "
                f"{paper_label}: "
                f"final_claim_id={claim_id} "
                f"(cluster_representative={representative_claim}) "
                f"(global_confidence={row.get('global_confidence', 'n/a')}, "
                f"score_explanation={row.get('score_explanation') or 'n/a'})"
            )
            uncertainty_claim_ids.append(claim_id)
            uncertainty_paper_ids.extend(linked_paper_ids)
        lines.extend(
            [
                "## Uncertainty and blocking conditions",
                *uncertainty_lines,
                "",
            ]
        )
        section_rows.append(
            {
                "section_id": str(uuid4()),
                "report_id": report_id,
                "section_type": "uncertainty",
                "section_order": 2,
                "title": "Uncertainty and blocking conditions",
                "body": "\n".join(uncertainty_lines),
                "refs": {
                    "final_claim_ids": uncertainty_claim_ids,
                    "paper_ids": sorted(set(uncertainty_paper_ids)),
                },
            }
        )
    if cluster_blockers or controversy_blockers:
        blocker_lines = [
            "The current run contains report-layer blockers, so the final report is not a completed authoritative delivery.",
        ]
        for blocker in [*cluster_blockers, *controversy_blockers]:
            blocker_lines.append(
                "- "
                f"status={blocker.get('blocker_status')} "
                f"reason={blocker.get('failure_reason')} "
                f"cluster_id={blocker.get('cluster_id')}"
            )
        lines.extend(["## Blocking conditions", *blocker_lines, ""])
        section_rows.append(
            {
                "section_id": str(uuid4()),
                "report_id": report_id,
                "section_type": "blocking_conditions",
                "section_order": 3,
                "title": "Blocking conditions",
                "body": "\n".join(blocker_lines),
                "refs": {
                    "cluster_ids": sorted(
                        {
                            str(blocker.get("cluster_id") or "")
                            for blocker in [*cluster_blockers, *controversy_blockers]
                            if str(blocker.get("cluster_id") or "")
                        }
                    )
                },
            }
        )
    lines.append("## Cluster summaries")
    for order, cluster in enumerate(
        sorted(
            clusters,
            key=lambda item: (
                -item["aggregate_confidence"],
                str(item.get("stable_member_signature") or item["cluster_id"]),
            ),
        ),
        start=1,
    ):
        detail = detail_by_cluster.get(cluster["cluster_id"], {})
        representative_claim = str(detail.get("representative_claim") or "n/a")
        if (
            representative_claim
            == "Representative claim unavailable: representative_generation_failed"
        ):
            representative_claim = "Representative claim generation failed; see report_status/failure_reason and cluster refs."
        body = (
            f"Representative claim: {representative_claim}\n"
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
                str(row.get("paper_id") or "")
                for row in matrix_by_cluster.get(cluster["cluster_id"], [])
                if str(row.get("paper_id") or "")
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
    if controversies:
        lines.append("## Controversies")
        for order, controversy in enumerate(
            sorted(
                controversies,
                key=lambda item: str(
                    item.get("stable_controversy_signature") or item["controversy_id"]
                ),
            ),
            start=1,
        ):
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
                                str(row.get("paper_id") or "")
                                for row in matrix_by_cluster.get(
                                    controversy["cluster_id"], []
                                )
                                if str(row.get("paper_id") or "")
                            }
                        ),
                    },
                }
            )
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
                },
                "report_status": report_status,
                "failure_reason": failure_reason,
            }
        ],
    }


def _contains_non_auditable_controversy(controversies: list[dict[str, Any]]) -> bool:
    for controversy in controversies:
        side_basis = controversy.get("side_basis") or {}
        for side_name in ("side_a", "side_b"):
            side = side_basis.get(side_name) or {}
            if not side.get("claim_ids"):
                return True
        if not controversy.get("evidence_refs"):
            return True
        resolution = " ".join(
            str(controversy.get("current_resolution") or "").lower().split()
        )
        if any(
            marker in resolution
            for marker in (
                "not logically incompatible",
                "contradict is not justified",
                "better captured as refine",
                "directionally compatible",
                "not directionally incompatible",
            )
        ):
            return True
    return False
