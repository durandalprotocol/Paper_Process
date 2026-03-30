from __future__ import annotations

from paper_claim_graph.db.base import BaseRepository, RepositorySurface, TableBinding


class Phase0Repository(BaseRepository):
    surface = RepositorySurface(
        repository="Phase0Repository",
        tables=(
            TableBinding("phase0", "text_blocks", "0A raw text blocks"),
            TableBinding("phase0", "raw_tables", "0A raw table captures"),
            TableBinding("phase0", "raw_images", "0A raw image captures"),
            TableBinding("phase0", "block_index", "0A block/image/table linkage"),
            TableBinding("phase0", "clean_texts", "0B cleaned text outputs"),
            TableBinding("phase0", "clean_images", "0C cleaned image outputs"),
            TableBinding("phase0", "clean_tables", "0D cleaned table outputs"),
            TableBinding("phase0", "fused_chunks", "0E fused chunk outputs"),
        ),
        notes=(
            "G1 only registers the surface contract; later groups add concrete phase0 tables and writes.",
        ),
    )
