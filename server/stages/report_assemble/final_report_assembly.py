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
    context_claims: list[dict[str, Any]],
    context_evidences: list[dict[str, Any]],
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
    context_claims_by_paper: dict[str, list[dict[str, Any]]] = {}
    for row in context_claims:
        context_claims_by_paper.setdefault(str(row.get("paper_id") or ""), []).append(row)
    context_evidences_by_claim: dict[str, list[dict[str, Any]]] = {}
    for row in context_evidences:
        context_evidences_by_claim.setdefault(str(row.get("context_claim_id") or ""), []).append(
            row
        )
    context_section_bundle = _build_context_sections(
        report_id=report_id,
        papers=papers,
        context_claims=context_claims,
        context_claims_by_paper=context_claims_by_paper,
        context_evidences=context_evidences,
        context_evidences_by_claim=context_evidences_by_claim,
        matrix_rows=matrix_rows,
    )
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
    elif (context_claims or context_evidences) and not context_section_bundle["consumed"]:
        report_status = "blocked"
        failure_reason = "formal_context_inputs_not_consumed"
    if report_status_override:
        report_status = report_status_override
    if failure_reason_override:
        failure_reason = failure_reason_override
    executive_summary_lines = [
        f"- papers: {len(papers)}",
        f"- final claims: {len(confidence_scores)}",
        f"- final evidences: {len(final_evidences)}",
        f"- context claims: {len(context_claims)}",
        f"- context evidences: {len(context_evidences)}",
        f"- context sections: {len(context_section_bundle['sections'])}",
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
                "context_claim_ids": [
                    str(row.get("context_claim_id") or "") for row in context_claims
                ],
                "context_evidence_ids": [
                    str(row.get("context_evidence_id") or "") for row in context_evidences
                ],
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
    if context_section_bundle["sections"]:
        lines.extend(context_section_bundle["lines"])
        lines.append("")
        section_rows.extend(context_section_bundle["sections"])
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
                    "context_row_count": len(context_claims),
                    "context_section_count": len(context_section_bundle["sections"]),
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


def _build_context_sections(
    *,
    report_id: str,
    papers: list[dict[str, Any]],
    context_claims: list[dict[str, Any]],
    context_claims_by_paper: dict[str, list[dict[str, Any]]],
    context_evidences: list[dict[str, Any]],
    context_evidences_by_claim: dict[str, list[dict[str, Any]]],
    matrix_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    if not context_claims and not context_evidences:
        return {"lines": [], "sections": [], "consumed": True}
    paper_by_id = {str(paper.get("paper_id") or ""): paper for paper in papers}
    matrix_row_ids_by_paper: dict[str, list[str]] = {}
    for row in matrix_rows:
        paper_id = str(row.get("paper_id") or "")
        row_id = str(row.get("row_id") or "")
        if paper_id and row_id:
            matrix_row_ids_by_paper.setdefault(paper_id, []).append(row_id)
    paper_ids = sorted(
        {
            *[str(row.get("paper_id") or "") for row in context_claims],
            *[str(row.get("paper_id") or "") for row in context_evidences],
        }
        - {""}
    )
    if not paper_ids:
        return {"lines": [], "sections": [], "consumed": False}

    all_context_claim_ids = sorted(
        str(row.get("context_claim_id") or "")
        for row in context_claims
        if str(row.get("context_claim_id") or "")
    )
    all_context_evidence_ids = sorted(
        str(row.get("context_evidence_id") or "")
        for row in context_evidences
        if str(row.get("context_evidence_id") or "")
    )

    background_lines = [
        "## Background context",
        "Context claims are preserved as background/context-only material and are not part of the authoritative final cluster summaries.",
    ]
    comparison_lines = [
        "## Comparison supplements",
        "The following paper-level context inventory supplements matrix interpretation without changing final stances.",
    ]
    supplement_lines = [
        "## Supplementary context evidence",
        "Representative context claims and evidence excerpts remain auditable through the refs attached to these sections.",
    ]

    supplement_claim_ids: list[str] = []
    supplement_evidence_ids: list[str] = []
    comparison_matrix_row_ids: list[str] = []
    for paper_id in paper_ids:
        title = str(paper_by_id.get(paper_id, {}).get("title") or paper_id)
        paper_context_claims = sorted(
            context_claims_by_paper.get(paper_id, []),
            key=lambda row: (
                str(row.get("claim_role") or ""),
                str(row.get("claim_text") or ""),
            ),
        )
        paper_context_claim_ids = [
            str(row.get("context_claim_id") or "")
            for row in paper_context_claims
            if str(row.get("context_claim_id") or "")
        ]
        paper_context_evidences = [
            evidence
            for claim in paper_context_claims
            for evidence in context_evidences_by_claim.get(
                str(claim.get("context_claim_id") or ""), []
            )
        ]
        paper_context_evidence_ids = [
            str(row.get("context_evidence_id") or "")
            for row in paper_context_evidences
            if str(row.get("context_evidence_id") or "")
        ]
        background_lines.append(
            f"- {title}: {len(paper_context_claim_ids)} context claims, {len(paper_context_evidence_ids)} context evidences preserved outside authoritative final."
        )
        comparison_matrix_row_ids.extend(matrix_row_ids_by_paper.get(paper_id, []))
        comparison_lines.append(
            f"- {title}: matrix_rows={len(matrix_row_ids_by_paper.get(paper_id, []))}, context_claims={len(paper_context_claim_ids)}."
        )
        for claim in paper_context_claims[:3]:
            claim_id = str(claim.get("context_claim_id") or "")
            supplement_claim_ids.append(claim_id)
            claim_text = " ".join(str(claim.get("claim_text") or "").split())
            claim_role = str(claim.get("claim_role") or "")
            supplement_lines.append(f"- {title} [{claim_role}]: {claim_text}")
            for evidence in context_evidences_by_claim.get(claim_id, [])[:2]:
                evidence_id = str(evidence.get("context_evidence_id") or "")
                supplement_evidence_ids.append(evidence_id)
                quote = " ".join(
                    str(
                        evidence.get("exact_quote")
                        or evidence.get("content")
                        or ""
                    ).split()
                )
                location = str(evidence.get("location") or "")
                supplement_lines.append(
                    f"  - evidence ({location or 'location:unknown'}): {quote[:280]}"
                )

    sections = [
        {
            "section_id": str(uuid4()),
            "report_id": report_id,
            "section_type": "background_context",
            "section_order": 4,
            "title": "Background context",
            "body": "\n".join(background_lines[1:]),
            "refs": {
                "paper_ids": paper_ids,
                "context_claim_ids": all_context_claim_ids,
                "context_evidence_ids": all_context_evidence_ids,
            },
        },
        {
            "section_id": str(uuid4()),
            "report_id": report_id,
            "section_type": "comparison_context",
            "section_order": 5,
            "title": "Comparison supplements",
            "body": "\n".join(comparison_lines[1:]),
            "refs": {
                "paper_ids": paper_ids,
                "context_claim_ids": all_context_claim_ids,
                "context_evidence_ids": all_context_evidence_ids,
                "matrix_row_ids": sorted(set(comparison_matrix_row_ids)),
            },
        },
        {
            "section_id": str(uuid4()),
            "report_id": report_id,
            "section_type": "supplement_context",
            "section_order": 6,
            "title": "Supplementary context evidence",
            "body": "\n".join(supplement_lines[1:]),
            "refs": {
                "paper_ids": paper_ids,
                "context_claim_ids": all_context_claim_ids,
                "context_evidence_ids": all_context_evidence_ids,
                "highlight_context_claim_ids": sorted(set(supplement_claim_ids)),
                "highlight_context_evidence_ids": sorted(set(supplement_evidence_ids)),
            },
        },
    ]
    consumed = bool(
        sections
        and {
            *sections[0]["refs"]["context_claim_ids"],
            *sections[1]["refs"]["context_claim_ids"],
            *sections[2]["refs"]["context_claim_ids"],
        }
        == set(all_context_claim_ids)
        and {
            *sections[0]["refs"]["context_evidence_ids"],
            *sections[1]["refs"]["context_evidence_ids"],
            *sections[2]["refs"]["context_evidence_ids"],
        }
        == set(all_context_evidence_ids)
    )
    return {
        "lines": [*background_lines, "", *comparison_lines, "", *supplement_lines],
        "sections": sections,
        "consumed": consumed,
    }
