from __future__ import annotations

from paper_claim_graph.db.base import BaseRepository, RepositorySurface, TableBinding


class VectorRepository(BaseRepository):
    surface = RepositorySurface(
        repository="VectorRepository",
        tables=(
            TableBinding("vectors", "claim_embeddings", "claim embeddings substrate"),
            TableBinding("vectors", "chunk_embeddings", "chunk embeddings substrate"),
            TableBinding("vectors", "table_embeddings", "table embeddings substrate"),
            TableBinding("vectors", "image_embeddings", "image embeddings substrate"),
        ),
        notes=(
            "G1 does not enable pgvector yet; this repository is a truthful placeholder surface for later ANN cutover.",
        ),
    )
