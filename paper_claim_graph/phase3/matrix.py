from __future__ import annotations

from collections import Counter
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
    absence_reason_counts: Counter[str] = Counter()
    for cluster in clusters["clusters"]:
        values = {
            paper_id: {
                "stance": "ABSENT",
                "confidence": None,
                "reason_code": "not_in_cluster",
                "reason": "This paper does not participate in the current cluster.",
            }
            for paper_id in columns
        }
        for item in (
            cluster.get("section_contract", {}).get("unrelated_or_absent_papers", [])
            or []
        ):
            paper_id = item.get("paper_id")
            if paper_id not in values:
                continue
            reason_code = str(item.get("reason_code") or "absence")
            values[paper_id] = {
                "stance": "ABSENT",
                "confidence": None,
                "reason_code": reason_code,
                "reason": str(item.get("reason") or ""),
            }
            absence_reason_counts[reason_code] += 1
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
            "absence_reason_counts": dict(sorted(absence_reason_counts.items())),
        },
    }
