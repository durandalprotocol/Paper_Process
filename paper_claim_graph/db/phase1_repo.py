from __future__ import annotations

from paper_claim_graph.db.base import BaseRepository, RepositorySurface, TableBinding


class Phase1Repository(BaseRepository):
    surface = RepositorySurface(
        repository="Phase1Repository",
        tables=(
            TableBinding("phase1", "raw_claims", "Phase1A raw claims"),
            TableBinding("phase1", "supplement_claims", "Phase1B supplement claims"),
            TableBinding("phase1", "intra_clusters", "Phase1B intra-paper clusters"),
            TableBinding("phase1", "cross_clusters", "Phase1B cross-paper clusters"),
            TableBinding("phase1", "cluster_recalls", "Phase1B ANN recall results"),
            TableBinding("phase1", "coverage_gaps", "Phase1B coverage gaps"),
            TableBinding("phase1", "merged_claims", "Phase1C merged claims"),
            TableBinding("phase1", "evidences", "Phase1C evidence set"),
            TableBinding("phase1", "entities", "Phase1C entities"),
            TableBinding("phase1", "review_results", "Phase1D review decisions"),
            TableBinding("phase1", "review_notes", "Phase1D review notes"),
            TableBinding("phase1", "final_claims", "Phase1D final claims"),
            TableBinding("phase1", "final_evidences", "Phase1D final evidences"),
            TableBinding("phase1", "final_entities", "Phase1D final entities"),
        ),
        notes=(
            "G1 creates repository surfacing only; later groups must implement staged writes and queries.",
        ),
    )
