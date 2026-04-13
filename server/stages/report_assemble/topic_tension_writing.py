from __future__ import annotations

from typing import Any
from uuid import uuid4


def build_topic_tension_sections(
    *,
    report_id: str,
    start_order: int,
    topic_groups: list[dict[str, Any]],
) -> tuple[list[str], list[dict[str, Any]]]:
    lines = ["## Topic-level tensions"]
    section_rows = [
        {
            "section_id": str(uuid4()),
            "report_id": report_id,
            "section_type": "topic_level_tensions_overview",
            "section_order": start_order,
            "title": "Topic-level tensions",
            "body": (
                "Derived overlay only. These groups are assembled from formal clusters plus "
                "topic-overlay relation edges and do not alter formal controversy clusters or pass/block decisions."
            ),
            "refs": {
                "topic_group_ids": [row["topic_group_id"] for row in topic_groups],
            },
        }
    ]
    if not topic_groups:
        lines.extend(
            [
                "No derived topic-level tension groups were identified in this run.",
                "",
            ]
        )
        return lines, section_rows
    for order, group in enumerate(topic_groups, start=1):
        signatures = ", ".join(group.get("topic_signatures") or []) or "n/a"
        reasons = "; ".join(group.get("topic_reasons") or []) or "n/a"
        cluster_lines = [
            (
                f"- cluster_id={summary['cluster_id']} "
                f"type={summary['cluster_type']} "
                f"claim_ids={', '.join(summary['claim_ids']) or 'none'} "
                f"representative={summary['representative_claim']}"
            )
            for summary in group.get("cluster_summaries") or []
        ]
        body_lines = [
            "Derived overlay only; formal clusters remain unchanged.",
            f"Topic signatures: {signatures}",
            f"Cluster ids: {', '.join(group.get('cluster_ids') or []) or 'none'}",
            f"Relation ids: {', '.join(group.get('relation_ids') or []) or 'none'}",
            f"Final claim ids: {', '.join(group.get('final_claim_ids') or []) or 'none'}",
            f"Paper ids: {', '.join(group.get('paper_ids') or []) or 'none'}",
            f"Topic reasons: {reasons}",
            "Cluster trace:",
            *cluster_lines,
        ]
        body = "\n".join(body_lines)
        lines.extend([f"### Topic tension group {order}", body, ""])
        section_rows.append(
            {
                "section_id": str(uuid4()),
                "report_id": report_id,
                "section_type": "topic_tension",
                "section_order": start_order + order,
                "title": f"Topic tension group {order}",
                "body": body,
                "refs": {
                    "topic_group_id": group["topic_group_id"],
                    "cluster_ids": group.get("cluster_ids") or [],
                    "relation_ids": group.get("relation_ids") or [],
                    "final_claim_ids": group.get("final_claim_ids") or [],
                    "paper_ids": group.get("paper_ids") or [],
                    "topic_signatures": group.get("topic_signatures") or [],
                },
            }
        )
    return lines, section_rows
