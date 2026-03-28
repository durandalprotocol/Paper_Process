from __future__ import annotations

from typing import Any


def build_matrix(
    run_id: str,
    generated_at: str,
    manifest: dict[str, Any],
    clusters: dict[str, Any],
) -> dict[str, Any]:
    columns = [paper["paper_id"] for paper in manifest["papers"]]
    rows = []
    paper_contributions = {paper_id: 0 for paper_id in columns}
    for cluster in clusters["clusters"]:
        values = {
            paper_id: {"stance": "--", "confidence": None} for paper_id in columns
        }
        for item in cluster.get("by_paper", []):
            symbol = {
                "AGREE": "✓",
                "CONTRADICT": "✗",
                "REFINE": "~",
            }.get(item.get("stance"), "✓")
            values[item["paper_id"]] = {
                "stance": symbol,
                "confidence": round(float(item.get("local_confidence") or 0.0), 3),
            }
            paper_contributions[item["paper_id"]] += 1
        rows.append(
            {
                "cluster_id": int(cluster["cluster_id"]),
                "representative": cluster["representative"],
                "values": values,
            }
        )
    paper_no_contribution = [
        paper_id for paper_id, count in paper_contributions.items() if count == 0
    ]
    quality_flags = ["paper_no_contribution"] if paper_no_contribution else []
    return {
        "run_id": run_id,
        "phase": "phase3",
        "generated_at": generated_at,
        "columns": columns,
        "rows": rows,
        "quality_flags": quality_flags,
        "summary": {
            "row_count": len(rows),
            "column_count": len(columns),
            "paper_no_contribution": paper_no_contribution,
        },
    }
