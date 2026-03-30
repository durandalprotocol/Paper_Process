from __future__ import annotations

from paper_claim_graph.db.base import BaseRepository, RepositorySurface, TableBinding


class Phase2Repository(BaseRepository):
    surface = RepositorySurface(
        repository="Phase2Repository",
        tables=(
            TableBinding("phase2", "graph_nodes", "final-claim graph nodes"),
            TableBinding("phase2", "graph_edges", "final-claim graph edges"),
            TableBinding(
                "phase2", "cross_paper_relations", "cross-paper relation outputs"
            ),
            TableBinding(
                "phase2", "confidence_scores", "confidence propagation outputs"
            ),
        ),
        notes=(
            "G1 only reserves the final-claim graph surface; extraction-driven phase2 remains legacy runtime behavior.",
        ),
    )
