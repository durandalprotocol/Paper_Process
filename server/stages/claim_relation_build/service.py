from __future__ import annotations

from typing import Any

from server.stages.claim_relation_build.confidence_propagation import (
    build_confidence_outputs,
)
from server.stages.claim_relation_build.cross_paper_relation_judgement import (
    build_cross_paper_relations,
)
from server.stages.claim_relation_build.graph_construction import build_graph_outputs
from server.stages.claim_relation_build.provider_gateway import (
    build_claim_relation_provider_context,
)


class ClaimRelationBuildService:
    def run(
        self,
        *,
        run_id: str,
        papers: list[dict[str, Any]],
        final_claim_extract_outputs: dict[str, list[dict[str, Any]]],
    ) -> dict[str, list[dict[str, Any]]]:
        provider_context = build_claim_relation_provider_context()
        graph = build_graph_outputs(
            run_id=run_id,
            papers=papers,
            final_claims=final_claim_extract_outputs[
                "final_claims_semantic_deduplication"
            ],
            final_evidences=final_claim_extract_outputs[
                "final_evidences_semantic_deduplication"
            ],
            entity_registry=final_claim_extract_outputs[
                "entity_registry_claim_normalization"
            ],
            entity_links=final_claim_extract_outputs[
                "entity_registry_claim_links_claim_normalization"
            ],
        )
        relations = build_cross_paper_relations(
            run_id=run_id,
            graph_nodes=graph["graph_nodes_graph_construction"],
            graph_edges=graph["graph_edges_graph_construction"],
            final_claims=final_claim_extract_outputs[
                "final_claims_semantic_deduplication"
            ],
            final_evidences=final_claim_extract_outputs[
                "final_evidences_semantic_deduplication"
            ],
            provider_context=provider_context,
        )
        confidence = build_confidence_outputs(
            run_id=run_id,
            graph_edges=graph["graph_edges_graph_construction"],
            final_claims=final_claim_extract_outputs[
                "final_claims_semantic_deduplication"
            ],
            final_evidences=final_claim_extract_outputs[
                "final_evidences_semantic_deduplication"
            ],
            relations=relations["cross_paper_relations_cross_paper_relation_judgement"],
        )
        return {**graph, **relations, **confidence}
