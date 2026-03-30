from __future__ import annotations

from paper_claim_graph.db.base import BaseRepository, RepositorySurface, TableBinding


class Phase3Repository(BaseRepository):
    surface = RepositorySurface(
        repository="Phase3Repository",
        tables=(
            TableBinding("phase3", "claim_clusters", "Phase3 claim clusters"),
            TableBinding("phase3", "cluster_details", "Phase3 cluster details"),
            TableBinding("phase3", "comparison_matrix", "Phase3 matrix output"),
            TableBinding("phase3", "controversy_report", "Phase3 controversy report"),
            TableBinding("phase3", "review_report", "Phase3 review report"),
            TableBinding("phase3", "final_output", "Phase3 final output"),
        ),
        notes=(
            "G1 only establishes the target output substrate contract, not final-output implementation.",
        ),
    )
